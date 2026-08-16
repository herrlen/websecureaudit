"""Regressionstests für konkret behobene Fehler."""
from __future__ import annotations

import json

import pytest

from webaudit.config import Config
from webaudit.context import Context
from webaudit.http import Client
from webaudit.intel import Intel
from webaudit.models import Category, Finding, Page, ScanResult, Severity, TechStack
from webaudit.report import render_html
from webaudit.roadmap import build as build_roadmap
from webaudit.scoring import summarize
from webaudit import claudeplan


def _page(html: str, url: str = "https://example.test/",
          headers: dict | None = None) -> Page:
    return Page(url=url, status=200, headers=headers or {}, html=html,
                elapsed_ms=100, bytes=len(html), final_url=url)


def _ctx(html: str, **kw) -> Context:
    cfg = Config()
    cfg.check_external_intel = False
    client = Client(cfg)
    page = _page(html, **kw)
    return Context(base="https://example.test/", config=cfg, client=client,
                   intel=Intel(client, enabled=False), pages=[page],
                   stack=TechStack())


# 1 – summarize() darf an einer BACKEND-Kategorie nicht scheitern
def test_summarize_handles_backend_category():
    result = ScanResult(target="https://example.test/")
    result.add(Finding(id="backend.wp.plugins.inventory", title="Inventar",
                       category=Category.BACKEND, severity=Severity.INFO))
    result.add(Finding(id="sec.hsts", title="HSTS fehlt",
                       category=Category.SECURITY, severity=Severity.HIGH))
    summary = summarize(result)
    assert "backend" in summary["categories_present"]
    assert 0 <= summary["overall"] <= 100


# 2 – Inhalte der geprüften Seite dürfen im Report kein HTML werden
def test_report_escapes_hostile_content(tmp_path):
    result = ScanResult(target="https://example.test/",
                        started_at="2026-08-16T10:00:00",
                        finished_at="2026-08-16T10:00:05")
    result.meta.update({"pages_scanned": 1, "requests": 3, "intel_notes": []})
    result.add(Finding(
        id="expo.env", title="<script>alert('titel')</script>",
        category=Category.SECURITY, severity=Severity.CRITICAL,
        summary="</div><script>alert('summary')</script>",
        evidence=["DB_PASSWORD=x</div><script>alert('evidence')</script>"],
        recommendation="<img src=x onerror=alert(1)>",
        effort_hours=(1.0, 2.0), claude_fixable=True, fix_prompt="x"))
    plan = build_roadmap(result, Config().rates)
    info = claudeplan.generate(result, plan, tmp_path)
    html = render_html(result, summarize(result), plan, info)
    assert "<script>alert(" not in html
    assert "<img src=x" not in html          # kein unescaptes Tag
    assert "&lt;script&gt;alert(" in html
    assert "&lt;img src=x onerror=alert(1)&gt;" in html


def test_md_filter_cannot_inject_attributes():
    from webaudit.report.html import _md
    out = str(_md('siehe https://a.tld" onmouseover="alert(1) und **fett**'))
    assert 'onmouseover="alert' not in out
    assert '<strong>fett</strong>' in out
    assert out.count('<a href="https://a.tld">') == 1


# 3 – Backup-Archive werden über Content-Length erkannt (HEAD hat keinen Body)
def test_backup_detection_uses_content_length(monkeypatch):
    from webaudit.checks import exposure
    ctx = _ctx("<html></html>")

    def fake_head(url, **kw):
        if url.endswith("/backup.sql"):
            return Page(url=url, status=200,
                        headers={"content-length": "5000000",
                                 "content-type": "application/sql"},
                        html="", elapsed_ms=5, bytes=0, final_url=url)
        return Page(url=url, status=404, headers={}, html="", elapsed_ms=1,
                    bytes=0, final_url=url)

    monkeypatch.setattr(ctx.client, "head", fake_head)
    monkeypatch.setattr(ctx.client, "get", lambda url, **kw: Page(
        url=url, status=404, headers={}, html="", elapsed_ms=1, bytes=0,
        final_url=url))
    findings = exposure.run(ctx)
    backup = next(f for f in findings if f.id == "expo.backup_archive")
    assert backup.severity is Severity.CRITICAL
    assert "5000000" in backup.evidence[0]


# 4 – leere YAML-Schlüssel dürfen Defaults nicht zerstören
def test_config_tolerates_empty_yaml_keys(tmp_path):
    path = tmp_path / "c.yml"
    path.write_text("max_pages: 5\nignore:\nauth:\n  mode: none\n  headers:\n",
                    encoding="utf-8")
    cfg = Config.load(path)
    assert cfg.ignore == []
    assert cfg.auth.headers == {}
    assert list(cfg.ignore) == []
    assert cfg.max_pages == 5


# 5 – einsprachige Seiten dürfen keinen hreflang-Befund erzeugen
def test_no_false_multilingual_finding():
    from webaudit.checks import geo
    html = """<html lang="de"><head><meta http-equiv="content-language"
      content="de"></head><body><script>var l = navigator.language;</script>
      <a href="/produkte">Produkte</a><a href="/de/impressum">Impressum</a>
      </body></html>"""
    ctx = _ctx(html)
    findings = geo._geo_targeting(ctx)
    assert "geo.local.hreflang.missing" not in {f.id for f in findings}


def test_real_multilingual_is_detected():
    from webaudit.checks import geo
    html = """<html lang="de"><body>
      <a href="/de/produkte">DE</a><a href="/en/products">EN</a>
      <a href="/fr/produits">FR</a></body></html>"""
    findings = geo._geo_targeting(_ctx(html))
    assert "geo.local.hreflang.missing" in {f.id for f in findings}


# 6 – ein normaler Link auf http:// ist kein Mixed Content
def test_plain_http_link_is_not_mixed_content():
    from webaudit.checks import security_headers
    html = """<html><head>
      <link rel="profile" href="http://gmpg.org/xfn/11">
      </head><body><a href="http://partner.example/seite">Partner</a>
      </body></html>"""
    assert security_headers.check_mixed_content(_ctx(html)) == []


def test_real_mixed_content_is_detected():
    from webaudit.checks import security_headers
    html = ('<html><body><script src="http://cdn.example/t.js"></script>'
            '<img src="http://cdn.example/b.jpg"></body></html>')
    findings = security_headers.check_mixed_content(_ctx(html))
    assert findings and findings[0].id == "sec.mixed_content"
    assert len(findings[0].evidence) >= 2


# 7 – robots.txt wird beim Crawlen tatsächlich ausgewertet
def test_robots_rules_are_applied(monkeypatch):
    cfg = Config()
    client = Client(cfg)
    monkeypatch.setattr(client, "robots_txt",
                        lambda base: "User-agent: *\nDisallow: /intern/\n")
    base = "https://example.test/"
    assert client.allowed("https://example.test/oeffentlich", base)
    assert not client.allowed("https://example.test/intern/geheim", base)

    cfg.follow_robots = False
    client2 = Client(cfg)
    monkeypatch.setattr(client2, "robots_txt",
                        lambda base: "User-agent: *\nDisallow: /intern/\n")
    assert client2.allowed("https://example.test/intern/geheim", base)


# 9 – WebP über srcset/<picture> zählt als modernes Format
def test_modern_image_formats_via_srcset():
    from webaudit.checks import performance
    html = """<html><body><picture>
      <source type="image/webp" srcset="/bild.webp 1x, /bild@2x.webp 2x">
      <img src="/bild.jpg" width="800" height="600" loading="lazy">
      </picture></body></html>"""
    findings = performance._basics(_ctx(html))
    assert "perf.img.format" not in {f.id for f in findings}


def test_legacy_only_images_are_flagged():
    from webaudit.checks import performance
    html = "<html><body>" + "".join(
        f'<img src="/b{i}.jpg" width="10" height="10">' for i in range(10)
    ) + "</body></html>"
    findings = performance._basics(_ctx(html))
    assert "perf.img.format" in {f.id for f in findings}


# 8 – EOL-Zyklen mit einstelliger Kennung werden gefunden
def test_eol_cycle_lookup_handles_single_digit_cycles(monkeypatch):
    cfg = Config()
    intel = Intel(Client(cfg), enabled=True)
    monkeypatch.setattr(intel, "eol_cycles",
                        lambda product: ({"cycle": "10", "eol": "2020-01-01"},))
    assert intel.eol_for("nginx", "10.0")["eol"] == "2020-01-01"
    assert intel.eol_for("nginx", "11.2") is None


@pytest.mark.parametrize("version,expected", [
    ("8.1.2", "2025-12-31"), ("7.4.33", "2022-11-28"), (None, None)])
def test_php_baseline_lookup(version, expected):
    cfg = Config()
    intel = Intel(Client(cfg), enabled=False)
    cycle = intel.eol_for("php", version)
    assert (cycle or {}).get("eol") == expected if expected else cycle is None


def test_json_report_is_serialisable(tmp_path):
    result = ScanResult(target="https://example.test/")
    result.add(Finding(id="sec.hsts", title="x", category=Category.SECURITY,
                       severity=Severity.HIGH, effort_hours=(1, 2)))
    payload = json.dumps(result.to_dict(), ensure_ascii=False)
    assert '"severity": "high"' in payload
    assert '"category": "security"' in payload


def test_report_css_is_not_html_escaped(tmp_path):
    """Regression: Autoescaping hat Anführungszeichen im eingebetteten CSS
    ersetzt – damit brachen Schriftnamen und der Attributselektor für den
    Dunkelmodus."""
    from webaudit import claudeplan, golive
    from webaudit.config import Config
    from webaudit.report import render_html
    from webaudit.roadmap import build as build_roadmap
    from webaudit.scope import Scope
    from webaudit.scoring import summarize

    result = ScanResult(target="https://example.test/",
                        started_at="2026-08-16T09:00:00",
                        finished_at="2026-08-16T09:00:10")
    result.meta.update({"pages_scanned": 1, "requests": 2, "intel_notes": []})
    result.add(Finding(id="sec.hsts", title="x", category=Category.SECURITY,
                       severity=Severity.HIGH, effort_hours=(1, 2)))
    scope = Scope()
    golive.annotate(result, scope)
    result.gate = golive.evaluate(result, scope)
    summary = summarize(result)
    plan = build_roadmap(result, Config().rates)
    info = claudeplan.generate(result, plan, tmp_path)
    html = render_html(result, summary, plan, info)

    kopf = html[:html.index("</style>")]
    assert "&#34;" not in kopf and "&quot;" not in kopf, "CSS wurde escaped"
    assert ':root[data-theme="dark"]' in kopf
    assert '"Segoe UI"' in kopf
    assert "&amp;" not in kopf
