"""Tests für den Regel-Scanner: Erkennung, Fehlalarme, Dokumenten-Konsistenz."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from websecure import MANUAL_RULES, RULES, scan
from websecure.cli import main, render_markdown, render_text
from websecure.rules import SEVERITY_ORDER, by_id
from websecure.scanner import read_baseline, write_baseline

FIXTURES = Path(__file__).parent / "fixtures"
UNSICHER = FIXTURES / "unsicher"
SAUBER = FIXTURES / "sauber"
DOKUMENT = Path(__file__).resolve().parents[1] / "WEBSECURE.md"


@pytest.fixture(scope="module")
def unsicher():
    return scan(UNSICHER)


@pytest.fixture(scope="module")
def sauber():
    return scan(SAUBER)


def ids(report) -> set[str]:
    return {f.rule.id for f in report.findings}


# ----------------------------------------------------------- Katalog-Integrität
def test_rule_ids_are_unique_and_wellformed():
    seen = [r.id for r in RULES]
    assert len(seen) == len(set(seen)), "doppelte Regel-ID"
    for rule in RULES:
        assert re.fullmatch(r"WS-\d{3}", rule.id), rule.id
        assert rule.severity in SEVERITY_ORDER
        assert rule.why and rule.fix, f"{rule.id} ohne Begründung/Fix"
        assert rule.globs, f"{rule.id} ohne Dateizuordnung"


def test_every_rule_has_an_example_or_is_file_level():
    for rule in RULES:
        if rule.pattern is not None and not rule.require:
            assert rule.example_bad or rule.example_good, rule.id


def test_manual_rules_are_distinct():
    ids_ = [m[0] for m in MANUAL_RULES]
    assert len(ids_) == len(set(ids_))
    assert all(i.startswith("WS-M") for i in ids_)


# ------------------------------------------------------------------- Erkennung
ERWARTET = [
    "WS-101", "WS-102", "WS-103",                       # Geheimnisse
    "WS-201", "WS-202", "WS-203", "WS-204", "WS-205",   # PHP/WordPress
    "WS-206", "WS-207", "WS-208", "WS-209", "WS-210",
    "WS-301", "WS-302", "WS-303", "WS-304",             # Shopify/Liquid
    "WS-401", "WS-402", "WS-403", "WS-404", "WS-405", "WS-406",
    "WS-501", "WS-502", "WS-503",                       # Datenschutz
    "WS-601", "WS-602", "WS-603",                       # Abhängigkeiten
    "WS-701", "WS-702", "WS-703", "WS-704",             # Konfiguration
]


@pytest.mark.parametrize("rule_id", ERWARTET)
def test_vulnerable_fixture_triggers_every_rule(unsicher, rule_id):
    assert rule_id in ids(unsicher), f"{rule_id} wurde nicht erkannt"


def test_all_rules_are_covered_by_the_fixture():
    """Jede Regel im Katalog muss im Fixture belegt sein – sonst ist sie
    ungetestet und kann still kaputtgehen."""
    assert {r.id for r in RULES} == set(ERWARTET)


def test_clean_fixture_has_no_findings(sauber):
    assert sauber.findings == [], [f"{f.rule.id} {f.path}:{f.line} {f.excerpt}"
                                   for f in sauber.findings]
    assert sauber.score == 100
    assert sauber.grade[0] == "A"


def test_scoring_and_grade(unsicher):
    assert unsicher.score == 0
    assert unsicher.grade[0] == "E"
    assert unsicher.counts["critical"] >= 4


def test_single_critical_finding_forces_grade_e(tmp_path):
    (tmp_path / "x.js").write_text(
        'const k = "sk-ant-' + "a" * 40 + '";', encoding="utf-8")
    report = scan(tmp_path)
    assert report.grade[0] == "E"
    assert report.counts["critical"] == 1


# ------------------------------------------------------------------ Fehlalarme
@pytest.mark.parametrize("code,dateiname", [
    ('echo esc_html( $produkt->name );', "a.php"),
    ('echo esc_attr($wert); print esc_url($url);', "a.php"),
    ('$id = absint( $_GET["id"] ?? 0 );', "a.php"),
    ('if ( isset($_POST["feld"]) ) { }', "a.php"),
    ('$wpdb->get_results( $wpdb->prepare("SELECT %d", $id) );', "a.php"),
    ('define("DB_PASSWORD", getenv("WP_DB_PASSWORD"));', "a.php"),
    ('el.textContent = antwort.nachricht;', "a.js"),
    ('el.innerHTML = "";', "a.js"),
    ('el.innerHTML = DOMPurify.sanitize(html);', "a.js"),
    ('<a href="https://x.example" target="_blank" rel="noopener">x</a>', "a.html"),
    ('<script src="https://x.example/a.js" integrity="sha384-x" crossorigin="anonymous"></script>', "a.html"),
    ('{{ comment.content | escape }}', "a.liquid"),
    ('<script>var t = {{ product.title | json }};</script>', "a.liquid"),
    ('password_verify($eingabe, $hash);', "a.php"),
    ('<input type="password" name="pass" autocomplete="current-password">', "a.html"),
    ('const key = process.env.OPENAI_API_KEY;', "a.js"),
    ('localStorage.setItem("theme", "dark");', "a.js"),
    ('console.log("Bestellung gespeichert", id);', "a.js"),
])
def test_no_false_positive(tmp_path, code, dateiname):
    (tmp_path / dateiname).write_text(code, encoding="utf-8")
    report = scan(tmp_path)
    assert report.findings == [], (
        f"Fehlalarm: {[f.rule.id for f in report.findings]} bei {code!r}")


def test_liquid_variable_outside_script_is_fine(tmp_path):
    (tmp_path / "a.liquid").write_text(
        "<h1>{{ product.title }}</h1>\n<p>{{ product.description }}</p>",
        encoding="utf-8")
    assert "WS-301" not in ids(scan(tmp_path))


def test_liquid_variable_inside_script_is_flagged(tmp_path):
    (tmp_path / "a.liquid").write_text(
        "<script>\nvar t = '{{ product.title }}';\n</script>", encoding="utf-8")
    assert "WS-301" in ids(scan(tmp_path))


def test_nonce_check_in_handler_prevents_finding(tmp_path):
    (tmp_path / "a.php").write_text(
        "<?php\nadd_action('wp_ajax_x', 'x');\nfunction x() {\n"
        "    check_ajax_referer('x', '_wpnonce');\n}\n", encoding="utf-8")
    assert "WS-204" not in ids(scan(tmp_path))


def test_capability_check_prevents_finding(tmp_path):
    (tmp_path / "a.php").write_text(
        "<?php\nif ( current_user_can('manage_options') ) {\n"
        "    update_option('x', 1);\n}\n", encoding="utf-8")
    assert "WS-205" not in ids(scan(tmp_path))


# ---------------------------------------------------------------- Unterdrückung
def test_inline_suppression(tmp_path):
    (tmp_path / "a.js").write_text(
        "el.innerHTML = html; // websecure:ignore WS-401 serverseitig escaped",
        encoding="utf-8")
    report = scan(tmp_path)
    assert report.findings == []
    assert report.suppressed == 1


def test_suppression_is_rule_specific(tmp_path):
    (tmp_path / "a.js").write_text(
        "el.innerHTML = html; // websecure:ignore WS-999", encoding="utf-8")
    assert "WS-401" in ids(scan(tmp_path))


def test_suppression_on_previous_line(tmp_path):
    (tmp_path / "a.js").write_text(
        "// websecure:ignore WS-401 begruendung\nel.innerHTML = html;",
        encoding="utf-8")
    assert scan(tmp_path).findings == []


# --------------------------------------------------------------------- Baseline
def test_baseline_hides_known_findings(tmp_path):
    projekt = tmp_path / "p"
    projekt.mkdir()
    (projekt / "a.js").write_text("el.innerHTML = html;", encoding="utf-8")
    erst = scan(projekt)
    assert erst.findings

    datei = tmp_path / "baseline.json"
    write_baseline(erst, datei)
    zweit = scan(projekt, baseline=read_baseline(datei))
    assert zweit.findings == []
    assert zweit.baselined == 1

    # neuer Fund taucht trotz Baseline auf
    (projekt / "b.js").write_text("eval(daten);", encoding="utf-8")
    dritt = scan(projekt, baseline=read_baseline(datei))
    assert {f.rule.id for f in dritt.findings} == {"WS-206"}


def test_baseline_fingerprint_is_stable_against_whitespace(tmp_path):
    (tmp_path / "a.js").write_text("el.innerHTML   =    html;", encoding="utf-8")
    a = scan(tmp_path).findings[0]
    (tmp_path / "a.js").write_text("el.innerHTML = html;", encoding="utf-8")
    b = scan(tmp_path).findings[0]
    assert a.fingerprint == b.fingerprint


# ------------------------------------------------------------------ Ausschlüsse
def test_vendor_and_build_dirs_are_skipped(tmp_path):
    for ordner in ("node_modules", "vendor", "dist", ".git"):
        d = tmp_path / ordner
        d.mkdir()
        (d / "x.js").write_text("eval(boese);", encoding="utf-8")
    assert scan(tmp_path).findings == []


def test_minified_files_are_skipped(tmp_path):
    (tmp_path / "app.min.js").write_text("eval(x);", encoding="utf-8")
    assert scan(tmp_path).findings == []


def test_websecureignore_is_respected(tmp_path):
    (tmp_path / ".websecureignore").write_text("legacy\n", encoding="utf-8")
    alt = tmp_path / "legacy"
    alt.mkdir()
    (alt / "x.js").write_text("eval(boese);", encoding="utf-8")
    assert scan(tmp_path).findings == []


def test_example_files_are_not_secret_files(tmp_path):
    (tmp_path / ".env.example").write_text("KEY=changeme", encoding="utf-8")
    assert "WS-103" not in ids(scan(tmp_path))


# ------------------------------------------------------------------------- CLI
def test_cli_exit_codes(tmp_path, capsys):
    (tmp_path / "a.js").write_text("el.innerHTML = x;", encoding="utf-8")
    assert main(["check", str(tmp_path)]) == 0
    assert main(["check", str(tmp_path), "--fail-on", "high"]) == 1
    assert main(["check", str(tmp_path), "--fail-on", "critical"]) == 0
    assert main(["check", "/pfad/gibt/es/nicht"]) == 2


def test_cli_filters(tmp_path):
    (tmp_path / "a.js").write_text(
        'el.innerHTML = x;\nconst k = "sk-ant-' + "a" * 40 + '";',
        encoding="utf-8")
    assert len(scan(tmp_path, rules=[by_id("WS-401")]).findings) == 1
    assert main(["check", str(tmp_path), "--only", "WS-401",
                 "--fail-on", "critical"]) == 0


def test_cli_json_and_markdown(tmp_path, capsys):
    (tmp_path / "a.php").write_text("<?php echo $wert;", encoding="utf-8")
    main(["check", str(tmp_path), "--format", "json"])
    data = json.loads(capsys.readouterr().out)
    assert data["findings"][0]["rule"] == "WS-202"
    assert data["manual"]

    report = scan(tmp_path)
    md = render_markdown(report)
    assert "# Sicherheitsstatus" in md and "WS-202" in md
    assert "Manuell zu bestätigen" in md
    text = render_text(report, verbose=True)
    assert "WS-202" in text and "Warum:" in text


def test_cli_rules_output(capsys):
    assert main(["rules"]) == 0
    assert "WS-201" in capsys.readouterr().out
    assert main(["rules", "WS-201"]) == 0
    assert "prepare" in capsys.readouterr().out.lower()
    assert main(["rules", "WS-999"]) == 2


def test_cli_init_creates_hook_and_workflow(tmp_path):
    (tmp_path / ".git").mkdir()
    assert main(["init", str(tmp_path)]) == 0
    hook = tmp_path / ".git" / "hooks" / "pre-commit"
    assert hook.exists() and hook.stat().st_mode & 0o111
    assert (tmp_path / ".github" / "workflows" / "websecure.yml").exists()
    assert (tmp_path / ".websecureignore").exists()


# ------------------------------------------------- Konsistenz mit dem Dokument
@pytest.mark.skipif(not DOKUMENT.exists(), reason="WEBSECURE.md nicht vorhanden")
def test_document_and_catalog_agree():
    text = DOKUMENT.read_text(encoding="utf-8")
    im_dokument = set(re.findall(r"\bWS-\d{3}\b", text))
    im_katalog = {r.id for r in RULES}
    assert im_katalog <= im_dokument, (
        f"Regeln fehlen im Dokument: {sorted(im_katalog - im_dokument)}")
    assert im_dokument <= im_katalog, (
        f"Dokument nennt unbekannte Regeln: {sorted(im_dokument - im_katalog)}")


@pytest.mark.skipif(not DOKUMENT.exists(), reason="WEBSECURE.md nicht vorhanden")
def test_document_lists_manual_rules():
    text = DOKUMENT.read_text(encoding="utf-8")
    for rid, _, _, _ in MANUAL_RULES:
        assert rid in text, f"{rid} fehlt in WEBSECURE.md"


def test_ignore_supports_path_prefixes(tmp_path):
    """Regression: `tests/fixtures` in .websecureignore muss den ganzen
    Unterbaum ausschließen, nicht nur eine gleichnamige Datei."""
    (tmp_path / ".websecureignore").write_text("tests/fixtures\n", encoding="utf-8")
    tief = tmp_path / "tests" / "fixtures" / "unsicher"
    tief.mkdir(parents=True)
    (tief / "x.js").write_text("eval(boese);", encoding="utf-8")
    (tmp_path / "echt.js").write_text("eval(boese);", encoding="utf-8")
    report = scan(tmp_path)
    assert [f.path for f in report.findings] == ["echt.js"]


def test_ignore_glob_on_full_path(tmp_path):
    (tmp_path / ".websecureignore").write_text("**/legacy/*.js\nalt/**\n",
                                               encoding="utf-8")
    for ordner in ("legacy", "alt"):
        d = tmp_path / ordner
        d.mkdir()
        (d / "x.js").write_text("eval(boese);", encoding="utf-8")
    assert scan(tmp_path).findings == []


def test_html_comment_suppression(tmp_path):
    (tmp_path / "a.html").write_text(
        '<!-- websecure:ignore WS-405 bewusst -->\n<button onclick="x()">x</button>',
        encoding="utf-8")
    assert scan(tmp_path).findings == []
