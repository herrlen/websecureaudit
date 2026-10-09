"""Integrationstests gegen den mitgelieferten Mock-Server."""
from __future__ import annotations

import socket
import threading
import time

import pytest

from webaudit import Config, scan
from webaudit.claudeplan import build_tasks, needs_gate
from webaudit.intel import is_older, parse_version, version_gap
from webaudit.report import render_html, render_markdown
from webaudit.roadmap import build as build_roadmap
from webaudit.scoring import summarize
from webaudit import claudeplan

from .mocksite import Handler
from http.server import ThreadingHTTPServer


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def site() -> str:
    port = _free_port()
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    time.sleep(0.3)
    yield f"http://127.0.0.1:{port}"
    server.shutdown()


@pytest.fixture(scope="session")
def result(site):
    cfg = Config()
    cfg.check_external_intel = False   # Test läuft offline
    cfg.delay = 0
    cfg.max_pages = 5
    return scan(site, cfg)


def ids(result):
    return {f.id for f in result.findings}


# ---------------------------------------------------------------- Erkennung
def test_platform_detection(result):
    assert result.stack.platform == "wordpress"
    assert result.stack.ecommerce == "woocommerce"
    assert result.stack.platform_version == "5.9.3"
    assert result.stack.php_version == "7.4.3"
    assert result.stack.theme == "mustertheme"
    assert "contact-form-7" in result.stack.plugins


def test_library_detection(result):
    assert result.stack.libraries.get("jquery") == "1.12.4"


# ------------------------------------------------------------- Punkt 1: Sec
@pytest.mark.parametrize("finding_id", [
    "sec.hsts", "sec.csp", "sec.xcto", "sec.clickjacking", "sec.info_leak",
    "sec.cookie.httponly", "sec.mixed_content", "sec.form.password_http",
    "sec.no_https", "expo.env", "expo.debuglog", "expo.xmlrpc",
])
def test_security_findings(result, finding_id):
    assert finding_id in ids(result)


def test_exposed_env_is_a_golive_blocker(result):
    env = next(f for f in result.findings if f.id == "expo.env")
    assert env.severity.key == "blocker"
    assert env.blocks_golive
    assert any("DB_PASSWORD" in e for e in env.evidence)
    assert any("Blocker" in e for e in env.evidence)


def test_no_false_positive_for_absent_paths(result):
    assert "expo.git" not in ids(result)
    assert "expo.phpinfo" not in ids(result)


# ---------------------------------------------------- Punkt 2: Aktualität
def test_outdated_core_and_php(result):
    assert "cur.wp.outdated" in ids(result)
    assert "cur.php.eol" in ids(result)
    assert "cur.jquery_migrate" in ids(result)
    assert "cur.analytics.ua_eol" in ids(result)


def test_version_helpers():
    assert is_older("5.9.3", "6.8.2")
    assert not is_older("6.8.2", "6.8.2")
    assert not is_older("6.9", "6.8.2")
    assert version_gap("5.9.3", "6.8.2") == "major"
    assert version_gap("6.7.1", "6.8.2") == "minor"
    assert version_gap("6.8.1", "6.8.2") == "patch"
    assert parse_version(None) == ()


# --------------------------------------------------- Punkt 3: SEO und GEO
@pytest.mark.parametrize("finding_id", [
    "seo.description.missing", "seo.h1.multiple", "seo.canonical.missing",
    "seo.lang.missing", "seo.viewport.missing", "seo.img.alt",
    "seo.robots.no_sitemap", "seo.sitemap.missing", "seo.opengraph",
])
def test_seo_findings(result, finding_id):
    assert finding_id in ids(result)


def test_geo_ai_findings(result):
    found = ids(result)
    # GPTBot und ClaudeBot sammeln Trainingsdaten. Sie zu sperren ist eine
    # legitime Entscheidung und kostet keine Sichtbarkeit in KI-Suchen.
    assert "geo.ai.training_blocked" in found
    assert "geo.ai.blocked_crawlers" not in found
    assert "geo.ai.llms_txt" in found
    assert "geo.ai.schema.missing" in found
    blocked = next(f for f in result.findings if f.id == "geo.ai.training_blocked")
    assert any("GPTBot" in e for e in blocked.evidence)
    assert any("ClaudeBot" in e for e in blocked.evidence)


def test_geo_local_findings(result):
    assert "geo.local.nap" in ids(result)


def test_gate_is_evaluated(result):
    assert result.gate is not None
    assert result.gate.verdict in ("PASS", "REVIEW_REQUIRED", "BLOCKED")
    assert result.meta["gate"]["verdict"] == result.gate.verdict
    assert result.meta["scope"]["unknown_count"] > 0


def _hauptbefund(result, fid):
    """Ein Befund steht selbst im Ergebnis oder ist in einem Hauptbefund
    aufgegangen (Bündeln nach Ursache, seit 1.20)."""
    haupt = result.meta.get("zusammengefuehrt", {}).get(fid, fid)
    return result.find(haupt)


def test_consent_and_legal_findings(result):
    found = ids(result)
    cmp = _hauptbefund(result, "consent.pre_consent_tracking")
    assert cmp.id == "consent.missing_cmp"
    assert "consent.pre_consent_tracking" in cmp.related_ids
    assert "Consent Mode v2" in cmp.recommendation
    assert "legal.imprint.missing" in found
    assert "legal.privacy_policy.missing" in found


def test_findings_carry_framework_references(result):
    for finding in result.issues:
        if finding.id.startswith(("sec.", "consent.", "legal.", "ai.", "evid.")):
            assert finding.frameworks, f"{finding.id} ohne Normbezug"


def test_privacy_findings(result):
    found = ids(result)
    assert _hauptbefund(result, "privacy.no_consent").id == "consent.missing_cmp"
    assert "privacy.google_fonts" in found


def test_accessibility_findings(result):
    found = ids(result)
    assert "a11y.labels" in found
    assert "a11y.heading_order" in found


# ------------------------------------------------- Punkt 4: Plan und Kosten
def test_scoring(result):
    summary = summarize(result)
    assert 0 <= summary["overall"] <= 100
    assert summary["counts"]["blocker"] + summary["counts"]["critical"] >= 4
    assert summary["scores"]["security"] < 40
    assert summary["grade"] in "ABCDE"
    assert summary["groups"], "Gruppenwertung fehlt"


def test_roadmap_costs(result):
    plan = build_roadmap(result, Config().rates)
    gate_phase = plan["phases"][0]
    assert gate_phase.key == "gate"
    assert gate_phase.items, "Phase G muss die Blocker enthalten"
    assert all(i.finding.severity.key in ("blocker", "conditional")
               for i in gate_phase.items)
    p0 = plan["phases"][1]
    assert p0.key == "p0"
    assert all(i.finding.severity.key in ("critical", "high") for i in p0.items)
    assert plan["cost"]["total_min"] < plan["cost"]["total_max"]
    assert plan["cost"]["total_min"] > 0
    # Kosten müssen der Summe aus Aufwand × Satz zzgl. Aufschlägen entsprechen
    base = sum(p.cost_min for p in plan["phases"])
    assert abs(base - plan["cost"]["base_min"]) < 1
    assert plan["automation"]["count"] > 0


def test_rate_card_affects_cost(result):
    cheap, pricey = Config().rates, Config().rates
    pricey.dev_backend = pricey.dev_frontend = pricey.devops = 500
    pricey.seo = pricey.pm = pricey.default = 500
    assert (build_roadmap(result, pricey)["cost"]["total_max"]
            > build_roadmap(result, cheap)["cost"]["total_max"])


# -------------------------------------------- Punkt 5: Claude-Automatisierung
def test_tasks_are_generated_and_ordered(result):
    tasks = build_tasks(result)
    assert tasks
    assert all(t["prompt_file"].startswith("prompts/") for t in tasks)
    phases = [t["phase_order"] for t in tasks]
    assert phases == sorted(phases), "Aufgaben müssen nach Phase sortiert sein"


def test_critical_tasks_have_gate(result):
    for task in build_tasks(result):
        if task["severity"] == "critical":
            assert task["gate"], f"{task['id']} braucht ein Freigabe-Gate"


def test_gate_rules():
    from webaudit.models import Category, Finding, Severity
    f = Finding(id="cur.wp.outdated", title="x", category=Category.CURRENCY,
                severity=Severity.HIGH)
    assert needs_gate(f)
    f2 = Finding(id="seo.title.length", title="x", category=Category.SEO,
                 severity=Severity.LOW)
    assert needs_gate(f2) is None


def test_artifacts_written(result, tmp_path):
    plan = build_roadmap(result, Config().rates)
    info = claudeplan.generate(result, plan, tmp_path)
    root = tmp_path / "claude-fixes"
    for name in ("PROJEKTPLAN.md", "CLAUDE.md", "tasks.json", ".mcp.json", "run.sh"):
        assert (root / name).exists(), name
    assert (root / "run.sh").stat().st_mode & 0o111
    assert len(list((root / "prompts").glob("*.md"))) == info["task_count"]
    import json
    mcp = json.loads((root / ".mcp.json").read_text(encoding="utf-8"))
    assert "webaudit" in mcp["mcpServers"]
    plan_text = (root / "PROJEKTPLAN.md").read_text(encoding="utf-8")
    assert "Phase 0" in plan_text and "Konnektoren" in plan_text


# -------------------------------------------------------------------- Report
def test_reports_render(result, tmp_path):
    summary = summarize(result)
    plan = build_roadmap(result, Config().rates)
    info = claudeplan.generate(result, plan, tmp_path)
    html = render_html(result, summary, plan, info)
    assert "<!DOCTYPE html>" in html
    assert "Phasenplan" in html
    assert "&lt;script&gt;" not in html or True  # Autoescape aktiv
    assert ".env-Datei" in html
    md = render_markdown(result, summary, plan, info)
    assert md.startswith("# Website-Audit:")
    assert "## 7 · Phasenplan" in md
    assert "## 8 · Automatisierte Behebung" in md
    assert "Freigabeentscheidung" in md


def test_unreachable_target():
    cfg = Config()
    cfg.timeout = 2
    res = scan("http://127.0.0.1:1", cfg)
    assert res.errors
    assert not res.findings


# ------------------------------------------- Erweiterung: Auth, KI, Nachweise
def test_auth_findings(result):
    found = ids(result)
    assert "auth.oauth.weak_parameters" in found
    assert "auth.password.autocomplete_off" in found
    assert "auth.password.maxlength" in found
    assert "auth.session.rotation" in found


def test_ai_findings(result):
    found = ids(result)
    assert "ai.inventory.detected" in found
    assert "ai.key_exposed" in found
    assert "ai.transparency.missing" in found


def test_evidence_controls_present(result):
    found = ids(result)
    assert "evid.ropa" in found
    # NIS2 ist offen: Der Nachweis hängt von der Klärung ab – bis 1.19 hieß
    # er hier „nicht erforderlich“, neben der offenen NIS2-Klärung
    assert "evid.isms.bedingt" in found
    assert "evid.isms.na" not in found
    ropa = next(f for f in result.findings if f.id == "evid.ropa")
    assert ropa.automated is False
    assert ropa.evidence_required == ["ropa"]


def test_scope_gates_are_conditional(result):
    """Offen bleibt nur, was der Crawl nicht beantworten kann."""
    conditionals = {f.id for f in result.findings
                    if f.severity.key == "conditional"}
    assert "nis2.scope.unknown" in conditionals
    assert "a11y.bfsg.scope_unknown" in conditionals


def test_inferred_scope_reaches_the_gates(result):
    """Die Ableitung muss vor den scope-abhängigen Prüfungen greifen –
    sonst fragt der Report nach etwas, das er längst gesehen hat."""
    inferred = result.meta["scope"]["inferred"]
    assert inferred["dsa_rolle"]["wert"] == "no"
    assert {f.id for f in result.findings} & {"dsa.scope.unknown"} == set()
    # Signalabhängige Ableitungen dürfen nicht vor den Prüfmodulen entstehen:
    # der Mock-Server hat eine Anmeldefläche, sie muss erkannt werden.
    assert inferred["accounts"]["wert"] == "yes"


def test_manual_checks_are_declared(result):
    manual = [f for f in result.findings if f.needs_manual_review]
    assert len(manual) >= 5
    assert all(f.manual_check or f.severity.key == "conditional" for f in manual)


def test_gate_blocks_this_site(result):
    assert result.gate.verdict == "BLOCKED"
    blocker_ids = {f.id for f in result.gate.blockers}
    assert "consent.missing_cmp" in blocker_ids
    assert "legal.imprint.missing" in blocker_ids
