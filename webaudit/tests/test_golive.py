"""Tests für das Freigabe-Gate, Scope, Consent, Recht und KI."""
from __future__ import annotations

import pytest

from webaudit import golive
from webaudit.config import Config
from webaudit.context import Context
from webaudit.controls import blocker_reason, frameworks_for
from webaudit.http import Client
from webaudit.intel import Intel
from webaudit.models import (Category, Finding, Page, ScanResult, Severity,
                             TechStack)
from webaudit.scope import EVIDENCE_ITEMS, QUESTIONS, Scope, template_yaml


def _page(html: str, headers: dict | None = None,
          url: str = "https://example.test/") -> Page:
    return Page(url=url, status=200, headers=headers or {}, html=html,
                elapsed_ms=50, bytes=len(html), final_url=url)


def _ctx(html: str = "<html></html>", scope: Scope | None = None,
         headers: dict | None = None, **extra) -> Context:
    cfg = Config()
    cfg.check_external_intel = False
    cfg.delay = 0
    client = Client(cfg)
    ctx = Context(base="https://example.test/", config=cfg, client=client,
                  intel=Intel(client, enabled=False), pages=[_page(html, headers)],
                  stack=TechStack(), scope=scope or Scope())
    ctx.extra.update(extra)
    return ctx


def _finding(fid: str, severity: Severity = Severity.HIGH,
             category: Category = Category.SECURITY) -> Finding:
    return Finding(id=fid, title=fid, category=category, severity=severity,
                   effort_hours=(1, 2))


# ---------------------------------------------------------------- Scope
def test_scope_defaults_to_unknown():
    scope = Scope()
    assert len(scope.unknown_keys()) == len(QUESTIONS)
    assert scope.answered_ratio() == 0
    assert scope.is_unknown("nis2_status")
    assert not scope.is_yes("nis2_status")
    assert not scope.is_no("nis2_status")


def test_scope_load_and_tristate(tmp_path):
    path = tmp_path / "scope.yml"
    path.write_text(
        "betreiber_land: DE\nnis2_status: no\nki_einsatz: true\n"
        "zielgruppe: b2c\nmitarbeiterzahl: 42\n"
        "evidence:\n  ropa: vorhanden\n  dpia: null\n"
        "accepted_risks:\n  sec.csp: 'akzeptiert bis 2026-10-01'\n",
        encoding="utf-8")
    scope = Scope.load(path)
    assert scope.betreiber_land == "DE"
    assert scope.is_no("nis2_status")
    assert scope.is_yes("ki_einsatz")          # bool -> yes
    assert scope.mitarbeiterzahl == "42"        # Zahl -> str
    assert scope.has_evidence("ropa")
    assert not scope.has_evidence("dpia")
    assert "sec.csp" in scope.accepted_risks
    assert len(scope.unknown_keys()) < len(QUESTIONS)


def test_scope_evidence_path_must_exist(tmp_path):
    real = tmp_path / "ropa.xlsx"
    real.write_text("x", encoding="utf-8")
    scope = Scope()
    scope.evidence = {"ropa": str(real), "dpia": str(tmp_path / "fehlt.pdf"),
                      "isms": "https://intranet.example/isms"}
    assert scope.has_evidence("ropa")
    assert not scope.has_evidence("dpia")
    assert "DATEI FEHLT" in scope.evidence_detail("dpia")
    assert scope.has_evidence("isms")           # URL zählt als Verweis


def test_scope_template_covers_all_questions_and_evidence():
    text = template_yaml()
    for q in QUESTIONS:
        assert f"{q.key}:" in text, q.key
    for key in EVIDENCE_ITEMS:
        assert f"  {key}:" in text, key


# ----------------------------------------------------------- Gate-Logik
def test_gate_blocks_on_blocker():
    result = ScanResult(target="https://example.test/")
    result.add(_finding("consent.pre_consent_tracking", Severity.HIGH,
                        Category.CONSENT))
    scope = Scope()
    golive.annotate(result, scope)
    gate = golive.evaluate(result, scope)
    assert gate.verdict == golive.BLOCKED
    assert result.findings[0].severity is Severity.BLOCKER
    assert result.findings[0].blocks_golive
    assert any("Blocker" in e for e in result.findings[0].evidence)


def test_gate_review_when_scope_unknown():
    result = ScanResult(target="https://example.test/")
    result.add(_finding("seo.title.length", Severity.LOW, Category.SEO))
    scope = Scope()
    # Wie im Scanner: Die Scope-Auflösung erzeugt die Klärungen (hier NIS2)
    from webaudit import scope_resolver
    status = scope_resolver.aufloesen(scope)
    result.findings = scope_resolver.einordnen(result.findings, status)
    golive.annotate(result, scope)
    gate = golive.evaluate(result, scope)
    assert gate.verdict == golive.REVIEW
    assert "nis2_status" in gate.open_scope
    assert any("NIS2" in g for g in gate.reasons)


def _full_scope() -> Scope:
    scope = Scope()
    for q in QUESTIONS:
        setattr(scope, q.key, "no")
    scope.betreiber_land = "DE"
    scope.zielgruppe = "b2b"
    scope.mitarbeiterzahl = "5"
    scope.evidence = {key: True for key in EVIDENCE_ITEMS}
    return scope


def test_gate_pass_when_everything_answered_and_clean():
    result = ScanResult(target="https://example.test/")
    result.add(_finding("seo.title.length", Severity.LOW, Category.SEO))
    scope = _full_scope()
    golive.annotate(result, scope)
    gate = golive.evaluate(result, scope)
    assert gate.verdict == golive.PASS, gate.reasons


def test_gate_review_when_high_open():
    result = ScanResult(target="https://example.test/")
    result.add(_finding("sec.csp", Severity.HIGH))
    scope = _full_scope()
    golive.annotate(result, scope)
    gate = golive.evaluate(result, scope)
    assert gate.verdict == golive.REVIEW
    assert gate.high


def test_accepted_risk_unblocks_but_stays_visible():
    result = ScanResult(target="https://example.test/")
    result.add(_finding("sec.csp", Severity.HIGH))
    scope = _full_scope()
    scope.accepted_risks = {"sec.csp": "Freigabe M. Muster, befristet bis 2026-10"}
    golive.annotate(result, scope)
    gate = golive.evaluate(result, scope)
    assert gate.verdict == golive.PASS
    assert gate.accepted and gate.accepted[0].id == "sec.csp"
    assert any("Formal akzeptiert" in e for e in result.findings[0].evidence)


def test_accepted_risk_also_neutralises_blocker():
    result = ScanResult(target="https://example.test/")
    result.add(_finding("expo.env", Severity.CRITICAL))
    scope = _full_scope()
    scope.accepted_risks = {"expo.env": "Datei entfernt, Nachweis liegt vor"}
    golive.annotate(result, scope)
    gate = golive.evaluate(result, scope)
    assert not gate.blockers
    assert gate.verdict == golive.PASS


# --------------------------------------------------- Scope-abhängige Blocker
@pytest.mark.parametrize("finding_id,key,value,expected", [
    ("auth.admin.no_mfa", "nis2_status", "yes", True),
    ("auth.admin.no_mfa", "nis2_status", "no", False),
    ("nis2.measures.missing", "nis2_status", "yes", True),
    ("nis2.measures.missing", "nis2_status", "no", False),
    ("ai.transparency.missing", "ki_einsatz", "yes", True),
    ("ai.agent.excessive_agency", "ki_agenten", "yes", True),
    ("ai.agent.excessive_agency", "ki_agenten", "no", False),
])
def test_scope_dependent_blockers(finding_id, key, value, expected):
    scope = Scope()
    setattr(scope, key, value)
    assert bool(blocker_reason(finding_id, scope)) is expected


def test_ai_blocker_needs_hard_observation_or_declaration():
    """Ein nur vermuteter KI-Einsatz darf nichts blockieren."""
    suspected = _finding("ai.transparency.missing", Severity.HIGH,
                         Category.AI_GOVERNANCE)
    suspected.scope_dependent = True          # nur Live-Chat gesehen
    assert blocker_reason(suspected, Scope()) is None

    confirmed = _finding("ai.transparency.missing", Severity.HIGH,
                         Category.AI_GOVERNANCE)
    confirmed.scope_dependent = False         # Provider-Endpunkt gefunden
    assert blocker_reason(confirmed, Scope())

    declared = _finding("ai.transparency.missing", Severity.HIGH,
                        Category.AI_GOVERNANCE)
    declared.scope_dependent = True
    scope = Scope()
    scope.ki_einsatz = "yes"
    assert blocker_reason(declared, scope)


def test_low_confidence_never_blocks():
    """Eine 50-%-Heuristik darf keine Freigabe verhindern."""
    weak = _finding("consent.no_reject", Severity.HIGH, Category.CONSENT)
    weak.confidence = 0.55
    assert blocker_reason(weak, Scope()) is None

    strong = _finding("consent.no_reject", Severity.HIGH, Category.CONSENT)
    strong.confidence = 0.9
    assert blocker_reason(strong, Scope())


def test_latent_blocker_is_flagged_in_manual_check():
    result = ScanResult(target="https://example.test/")
    weak = _finding("consent.no_reject", Severity.HIGH, Category.CONSENT)
    weak.confidence = 0.55
    result.add(weak)
    golive.annotate(result, Scope())
    assert weak.severity is Severity.HIGH
    assert "Wird zum Blocker" in weak.manual_check


def test_live_chat_alone_does_not_block():
    """Eine Firmenseite mit Zendesk-Chat darf nicht BLOCKED werden."""
    from webaudit.checks import ai_systems
    html = ('<html><body><script src="https://static.zdassets.com/ekr/'
            'snippet.js"></script></body></html>')
    result = ScanResult(target="https://example.test/")
    for f in ai_systems.run(_ctx(html)):
        result.add(f)
    scope = Scope()
    golive.annotate(result, scope)
    gate = golive.evaluate(result, scope)
    assert not gate.blockers, [f.id for f in gate.blockers]
    assert "ai.chat.unclear" in {f.id for f in result.findings}


def test_admin_path_needs_login_markers():
    """Eine hübsche 404-Seite unter /admin ist kein erreichbares Backend."""
    from webaudit.checks import authn
    ctx = _ctx()
    soft404 = ("<html><body><h1>Seite nicht gefunden</h1>"
               + "<p>Schauen Sie sich unsere Produkte an.</p>" * 20
               + "</body></html>")
    ctx.client.get = lambda url, **kw: _page(soft404, url=url)
    assert authn._admin_exposure(ctx) == []


def test_unconditional_blockers_ignore_scope():
    scope = Scope()
    for fid in ("sec.no_https", "expo.env", "expo.git", "consent.preselected",
                "legal.imprint.missing", "ai.key_exposed"):
        assert blocker_reason(fid, scope), fid


def test_bfsg_blocker_depends_on_company_size():
    scope = Scope()
    scope.zielgruppe = "b2c"
    scope.mitarbeiterzahl = "4"
    assert not blocker_reason("a11y.statement", scope)
    scope.mitarbeiterzahl = "40"
    assert blocker_reason("a11y.statement", scope)


def test_frameworks_mapping():
    assert "TDDDG-§25" in frameworks_for("consent.pre_consent_tracking")
    assert "DDG-§5" in frameworks_for("legal.imprint.missing")
    assert "GDPR-Art-13" in frameworks_for("legal.privacy_policy.missing")
    assert "RFC-9700" in frameworks_for("auth.oauth.weak_parameters")
    assert "OWASP-GenAI-2026-LLM01" in frameworks_for("ai.injection.unprotected")
    assert frameworks_for("seo.title.missing") == []


# ------------------------------------------------------------- Consent
def test_consent_detects_pre_consent_tracking(monkeypatch):
    from webaudit.checks import consent
    html = ('<html><head>'
            '<script src="https://www.googletagmanager.com/gtag/js?id=G-X"></script>'
            '</head><body>Hallo</body></html>')
    ctx = _ctx(html)
    monkeypatch.setattr(consent, "_fresh_fetch", lambda ctx: _page(
        html, {"set-cookie": "_ga=GA1.2.123; Path=/, PHPSESSID=abc; Path=/"}))
    ids = {f.id for f in consent.run(ctx)}
    assert "consent.pre_consent_tracking" in ids
    assert "consent.missing_cmp" in ids


def test_consent_accepts_blocked_tags(monkeypatch):
    from webaudit.checks import consent
    html = ('<html><head>'
            '<script src="https://consent.cookiebot.com/uc.js"></script>'
            '<script type="text/plain" data-cookieconsent="statistics" '
            'src="https://www.googletagmanager.com/gtag/js?id=G-X"></script>'
            '</head><body><button>Alle akzeptieren</button>'
            '<button>Alle ablehnen</button>'
            '<a href="/cookie-einstellungen">Cookie-Einstellungen</a>'
            '</body></html>')
    ctx = _ctx(html)
    monkeypatch.setattr(consent, "_fresh_fetch", lambda ctx: _page(html))
    findings = consent.run(ctx)
    ids = {f.id for f in findings}
    assert "consent.pre_consent_tracking" not in ids
    assert "consent.cmp_detected" in ids
    assert "consent.no_reject" not in ids
    assert "consent.no_withdraw" not in ids


def test_consent_flags_missing_reject(monkeypatch):
    from webaudit.checks import consent
    html = ('<html><head><script src="https://consent.cookiebot.com/uc.js"></script>'
            '</head><body><button>Alle akzeptieren</button></body></html>')
    ctx = _ctx(html)
    monkeypatch.setattr(consent, "_fresh_fetch", lambda ctx: _page(html))
    findings = {f.id: f for f in consent.run(ctx)}
    assert "consent.no_reject" in findings
    # niedrige Konfidenz, weil Buttons oft per JS gerendert werden
    assert findings["consent.no_reject"].confidence < 0.7
    assert findings["consent.no_reject"].manual_check


# ------------------------------------------------------------------ KI
def test_ai_detects_provider_and_missing_transparency():
    html = ('<html><body><script>fetch("https://api.openai.com/v1/chat")'
            '</script><div id="chat"></div></body></html>')
    from webaudit.checks import ai_systems
    ids = {f.id for f in ai_systems.run(_ctx(html))}
    assert "ai.inventory.detected" in ids
    assert "ai.transparency.missing" in ids
    assert "ai.provenance.missing" in ids
    assert "ai.injection.unprotected" in ids


def test_ai_key_in_client_is_critical():
    from webaudit.checks import ai_systems
    html = ('<html><body><script>const k="sk-ant-'
            + "a" * 40 + '";</script></body></html>')
    findings = {f.id: f for f in ai_systems.run(_ctx(html))}
    assert "ai.key_exposed" in findings
    assert findings["ai.key_exposed"].severity is Severity.CRITICAL


def test_ai_scope_contradiction():
    from webaudit.checks import ai_systems
    scope = Scope()
    scope.ki_einsatz = "no"
    html = '<html><body><script src="https://cdn.botpress.cloud/w.js"></script></body></html>'
    ids = {f.id for f in ai_systems.run(_ctx(html, scope=scope))}
    assert "ai.scope.contradiction" in ids


def test_no_ai_no_noise():
    from webaudit.checks import ai_systems
    scope = Scope()
    scope.ki_einsatz = "no"
    findings = ai_systems.run(_ctx("<html><body>Nur Text</body></html>", scope=scope))
    assert findings == []


# --------------------------------------------------------------- Nachweise
def test_evidence_controls_respect_scope():
    from webaudit.checks import evidence
    scope = Scope()
    scope.nis2_status = "no"
    scope.kritis = "no"
    ctx = _ctx(scope=scope)
    findings = {f.id: f for f in evidence.run(ctx)}
    assert "evid.ropa" in findings                # immer erforderlich
    assert "evid.isms.na" in findings             # ohne NIS2 nicht erforderlich
    assert findings["evid.ropa"].automated is False


def test_evidence_present_marks_evidenced():
    """`true` ist eine Selbstauskunft, eine URL ein belegter Nachweis."""
    from webaudit.checks import evidence
    scope = Scope()
    scope.evidence = {"ropa": True, "loeschkonzept": "https://intranet.test/lk"}
    findings = {f.id: f for f in evidence.run(_ctx(scope=scope))}
    assert findings["evid.ropa.ok"].status == "declared"
    assert findings["evid.ropa.ok"].severity is Severity.OK
    assert findings["evid.loeschkonzept.ok"].status == "evidenced"
    assert findings["evid.loeschkonzept.ok"].severity is Severity.OK


# ------------------------------------------------------------------ Recht
def test_imprint_missing_is_detected(monkeypatch):
    from webaudit.checks import legal
    ctx = _ctx("<html><body><a href='/kontakt'>Kontakt</a></body></html>")
    monkeypatch.setattr(ctx.client, "get", lambda url, **kw: Page(
        url=url, status=404, headers={}, html="", elapsed_ms=1, bytes=0,
        final_url=url))
    ids = {f.id for f in legal.run(ctx)}
    assert "legal.imprint.missing" in ids
    assert "legal.privacy_policy.missing" in ids


def test_vendor_disclosure_gap(monkeypatch):
    from webaudit.checks import legal
    policy = ("<html><body>Verantwortlicher: Muster GmbH. Zwecke, "
              "Rechtsgrundlage Art. 6, Empfänger, Drittland USA, Speicherdauer, "
              "Auskunft Berichtigung Löschung Widerspruch, Beschwerde "
              "Aufsichtsbehörde, Widerruf, Profiling, Datenschutzbeauftragter, "
              "kontakt@example.test. Wir nutzen Matomo.</body></html>")
    ctx = _ctx("<html><body><a href='/datenschutz'>Datenschutz</a>"
               "<a href='/impressum'>Impressum</a></body></html>",
               third_party={"connect.facebook.net": 3, "matomo.example": 1})

    def fake_get(url, **kw):
        return _page(policy, url=url)
    monkeypatch.setattr(ctx.client, "get", fake_get)
    findings = {f.id: f for f in legal._privacy_policy(ctx)}
    assert "legal.vendor_disclosure_gap" in findings
    gap = findings["legal.vendor_disclosure_gap"]
    assert any("facebook" in e for e in gap.evidence)
    assert not any("matomo" in e.lower() for e in gap.evidence)


# ------------------------------------------------------------- Scope-Gates
def test_dsa_gate_unknown_is_conditional():
    from webaudit.checks import scope_gates
    findings = {f.id: f for f in scope_gates.run(_ctx("<html></html>"))}
    assert "dsa.scope.unknown" in findings
    assert findings["dsa.scope.unknown"].severity is Severity.CONDITIONAL


def test_dsa_gate_skipped_when_denied():
    from webaudit.checks import scope_gates
    scope = Scope()
    scope.dsa_rolle = "no"
    ids = {f.id for f in scope_gates.run(_ctx("<html></html>", scope=scope))}
    assert not any(i.startswith("dsa.") for i in ids)


def test_dsa_elements_present_is_reported_as_ok():
    """Eine bejahte DSA-Rolle mit vorhandenen Einstiegspunkten darf nicht
    einfach schweigen – sonst liest sich der Abschnitt wie ungeprüft."""
    from webaudit.checks import scope_gates
    scope = Scope()
    scope.dsa_rolle = "yes"
    scope.minderjaehrige = "no"
    html = ("<html><body><a href='/melden'>Illegale Inhalte melden</a>"
            "<a href='/kontaktstelle'>Kontaktstelle für Behörden</a>"
            "</body></html>")
    findings = {f.id: f for f in scope_gates.run(_ctx(html, scope=scope))}
    assert findings["dsa.elements.ok"].severity is Severity.OK
    assert "dsa.notice_action.missing" not in findings
    assert "dsa.contact_point.missing" not in findings
    # Die nicht von außen prüfbaren Pflichten bleiben sichtbar.
    assert findings["dsa.transparency.manual"].severity is Severity.INFO
    assert findings["dsa.transparency.manual"].automated is False


def test_dsa_missing_elements_still_flagged():
    from webaudit.checks import scope_gates
    scope = Scope()
    scope.dsa_rolle = "yes"
    scope.minderjaehrige = "no"
    findings = {f.id: f for f in scope_gates.run(_ctx("<html><body>Shop</body></html>",
                                                      scope=scope))}
    assert findings["dsa.notice_action.missing"].severity is Severity.HIGH
    assert findings["dsa.contact_point.missing"].severity is Severity.MEDIUM
    assert "dsa.elements.ok" not in findings


def test_nis2_measures_required_when_in_scope():
    from webaudit.checks import scope_gates
    scope = Scope()
    scope.nis2_status = "yes"
    findings = {f.id: f for f in scope_gates.run(_ctx(scope=scope))}
    assert "nis2.measures.missing" in findings
    assert findings["nis2.measures.missing"].automated is False


def test_nis2_ok_when_evidence_complete():
    from webaudit.checks import scope_gates
    scope = Scope()
    scope.nis2_status = "yes"
    scope.evidence = {k: True for k in EVIDENCE_ITEMS}
    ids = {f.id for f in scope_gates.run(_ctx(scope=scope))}
    assert "nis2.measures.ok" in ids


# ------------------------------------------------------------------ Auth
def test_oauth_flags_implicit_and_missing_pkce():
    from webaudit.checks import authn
    html = ('<html><body><a href="https://idp.example/oauth2/authorize?'
            'response_type=token&client_id=x&redirect_uri=https://a.test/cb">'
            'Login</a></body></html>')
    findings = {f.id: f for f in authn._oauth(_ctx(html))}
    assert "auth.oauth.weak_parameters" in findings
    ev = " ".join(findings["auth.oauth.weak_parameters"].evidence)
    assert "response_type=token" in ev and "state" in ev


def test_oauth_accepts_code_pkce_state():
    from webaudit.checks import authn
    html = ('<html><body><a href="https://idp.example/oauth2/authorize?'
            'response_type=code&code_challenge=abc&state=xyz&client_id=x">'
            'Login</a></body></html>')
    findings = {f.id: f for f in authn._oauth(_ctx(html))}
    assert "auth.oauth.weak_parameters" not in findings
    assert "auth.oauth.detected" in findings


# ------------------------------------------------------------- Roadmap
def test_blockers_land_in_gate_phase():
    from webaudit.roadmap import assign_phase
    f = _finding("consent.pre_consent_tracking", Severity.BLOCKER, Category.CONSENT)
    f.blocks_golive = True
    assert assign_phase(f) == "gate"
    c = _finding("dsa.scope.unknown", Severity.CONDITIONAL, Category.DSA)
    assert assign_phase(c) == "gate"


def test_ai_disclosure_must_be_visible_to_users():
    """Ein Hinweis im HTML-Kommentar ist keine Kennzeichnung – und ein
    beiläufiges „KI" im Fließtext auch nicht."""
    from webaudit.checks import ai_systems
    versteckt = ('<html><body><!-- KI-Assistent im Einsatz -->'
                 '<script src="https://cdn.botpress.cloud/w.js"></script>'
                 '</body></html>')
    assert "ai.transparency.missing" in {f.id for f in ai_systems.run(_ctx(versteckt))}

    sichtbar = ('<html><body><p>Dieser Chat wird von einem KI-Assistenten '
                'beantwortet.</p>'
                '<script src="https://cdn.botpress.cloud/w.js"></script>'
                '</body></html>')
    ids_ = {f.id for f in ai_systems.run(_ctx(sichtbar))}
    assert "ai.transparency.ok" in ids_
    assert "ai.transparency.missing" not in ids_


# --------------------------------------------------- Scope-Inferenz und Report
def test_inference_fills_scope_and_records_evidence():
    from webaudit import infer as infer_mod
    html = ('<html lang="de"><body><a href="/mein-konto">Mein Konto</a>'
            '<button class="single_add_to_cart_button">In den Warenkorb</button>'
            '<p>Preise inkl. MwSt. · Widerrufsrecht 14 Tage</p>'
            '<script src="https://js.stripe.com/v3"></script></body></html>')
    ctx = _ctx(html, third_party={"connect.facebook.net": 2})
    scope = Scope()
    abgeleitet = infer_mod.infer(ctx, scope)
    keys = {a.key for a in abgeleitet}
    assert "zahlungsdaten" in keys and scope.zahlungsdaten == "yes"
    assert "zielgruppe" in keys and scope.zielgruppe == "b2c"
    assert "drittlandtransfer" in keys and scope.drittlandtransfer == "yes"
    for a in abgeleitet:
        assert a.belege, f"{a.key} ohne Beleg"
        assert 0 < a.confidence <= 1
    assert scope.is_inferred("zahlungsdaten")
    assert "zahlungsdaten" not in scope.unknown_keys()


def test_inference_never_overwrites_a_human_answer():
    from webaudit import infer as infer_mod
    scope = Scope()
    scope.zielgruppe = "b2b"          # vom Menschen beantwortet
    infer_mod.infer(_ctx("<html><body>Warenkorb inkl. MwSt.</body></html>"), scope)
    assert scope.zielgruppe == "b2b"
    assert not scope.is_inferred("zielgruppe")


def test_inferred_scope_does_not_create_blockers():
    """Eine Annahme aus dem Crawl darf keine Freigabe verhindern."""
    scope = Scope()
    scope.nis2_status = "yes"
    scope.inferred["nis2_status"] = {"key": "nis2_status", "wert": "yes",
                                     "confidence": 0.9, "belege": ["geraten"]}
    result = ScanResult(target="https://example.test/")
    f = _finding("nis2.measures.missing", Severity.HIGH, Category.NIS2)
    result.add(f)
    golive.annotate(result, scope)
    assert not f.blocks_golive
    assert "abgeleitete Scope-Angabe bestätigt" in f.manual_check

    # dieselbe Angabe bestätigt -> Blocker
    scope2 = Scope()
    scope2.nis2_status = "yes"
    result2 = ScanResult(target="https://example.test/")
    f2 = _finding("nis2.measures.missing", Severity.HIGH, Category.NIS2)
    result2.add(f2)
    golive.annotate(result2, scope2)
    assert f2.blocks_golive


def test_confirmed_view_strips_inferred_values():
    scope = Scope()
    scope.ki_agenten = "yes"
    scope.inferred["ki_agenten"] = {"key": "ki_agenten", "wert": "yes",
                                    "confidence": 0.8, "belege": []}
    strikt = scope.confirmed()
    assert strikt.is_unknown("ki_agenten")
    assert scope.is_yes("ki_agenten")      # Original bleibt unangetastet


def test_email_and_pdf_outputs(tmp_path):
    from webaudit.report import render_email_html, render_email_text
    from webaudit.roadmap import build as build_roadmap
    from webaudit.scoring import summarize
    from webaudit import claudeplan
    from webaudit.config import Config

    result = ScanResult(target="https://example.test/",
                        started_at="2026-08-16T09:00:00",
                        finished_at="2026-08-16T09:00:20")
    result.meta.update({"pages_scanned": 6, "requests": 40, "intel_notes": []})
    result.add(_finding("consent.pre_consent_tracking", Severity.HIGH,
                        Category.CONSENT))
    scope = Scope()
    golive.annotate(result, scope)
    result.gate = golive.evaluate(result, scope)
    summary = summarize(result)
    plan = build_roadmap(result, Config().rates)
    info = claudeplan.generate(result, plan, tmp_path)

    html = render_email_html(result, summary, plan, info,
                             report_url="https://audit.example/1",
                             absender="Muster GmbH")
    assert "<style" not in html.lower(), "E-Mail darf keinen style-Block haben"
    assert "class=" not in html, "E-Mail darf keine Klassen nutzen"
    assert "https://audit.example/1" in html
    assert "Muster GmbH" in html
    assert 'role="presentation"' in html
    assert "Freigabe blockiert" in html

    text = render_email_text(result, summary, plan, info,
                             report_url="https://audit.example/1")
    assert "WEBSITE-AUDIT" in text and "FREIGABEENTSCHEIDUNG" in text
    assert "https://audit.example/1" in text


def test_report_shows_inferred_section(tmp_path):
    from webaudit.report import render_html
    from webaudit.roadmap import build as build_roadmap
    from webaudit.scoring import summarize
    from webaudit import claudeplan
    from webaudit.config import Config

    result = ScanResult(target="https://example.test/",
                        started_at="2026-08-16T09:00:00",
                        finished_at="2026-08-16T09:00:20")
    result.meta.update({"pages_scanned": 3, "requests": 12, "intel_notes": []})
    result.add(_finding("seo.title.missing", Severity.MEDIUM, Category.SEO))
    scope = Scope()
    scope.zielgruppe = "b2c"
    scope.inferred["zielgruppe"] = {"key": "zielgruppe", "wert": "b2c",
                                    "confidence": 0.75,
                                    "belege": ["12 Verbraucher-Signale"]}
    golive.annotate(result, scope)
    result.gate = golive.evaluate(result, scope)
    result.meta["scope"] = scope.to_dict()
    summary = summarize(result)
    plan = build_roadmap(result, Config().rates)
    info = claudeplan.generate(result, plan, tmp_path)
    html = render_html(result, summary, plan, info, "1.3.0")
    assert "Aus dem Crawl abgeleitete Angaben" in html
    assert "12 Verbraucher-Signale" in html
    assert "75 % sicher" in html
