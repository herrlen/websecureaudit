"""Bündeln nach Ursache: eine Ursache, ein Befund, ein Preis."""
from __future__ import annotations

from webaudit import ursachen, vendors
from webaudit.models import Category, Finding, Severity


def _f(fid, sev=Severity.HIGH, evidence=(), aufwand=(8.0, 24.0)):
    return Finding(id=fid, title=fid, category=Category.CONSENT, severity=sev,
                   evidence=list(evidence), effort_hours=aufwand,
                   recommendation="CMP einführen")


def test_vendor_kategorien():
    assert vendors.finde("fonts.googleapis.com").kategorie == "fonts"
    assert vendors.finde("https://www.googletagmanager.com/gtm.js").kategorie == "tag_manager"
    assert vendors.finde("www.google.com/recaptcha/api.js").key == "recaptcha"
    assert vendors.finde("example.org") is None


def _consent_befunde(dienst):
    return [_f("consent.missing_cmp", evidence=[dienst]),
            _f("consent.pre_consent_tracking", evidence=[f"Aktiv eingebunden: {dienst}"]),
            _f("privacy.no_consent", evidence=[dienst]),
            _f("consent.no_proof", aufwand=(4.0, 12.0)),
            _f("privacy.google_fonts", Severity.MEDIUM, aufwand=(1.0, 4.0)),
            _f("privacy.transfer.undocumented", evidence=["fonts.googleapis.com → Google"],
               aufwand=(4.0, 20.0))]


def test_nur_schriften_ein_befund_lokal_hosten_ohne_blocker():
    """proximaham: Ein Font-Embed war zwei Blocker und fünf weitere Befunde."""
    befunde = _consent_befunde("Google Fonts (extern) (fonts.googleapis.com)")
    ursachen.zuordnen(befunde, {"fonts.googleapis.com": 4})
    raus, aufgegangen = ursachen.buendeln(befunde)
    assert [f.id for f in raus] == ["privacy.google_fonts"]
    haupt = raus[0]
    assert haupt.root_cause == "vendor:google_fonts"
    assert "lokal" in haupt.recommendation and "CMP" not in haupt.recommendation
    assert haupt.severity is Severity.HIGH
    assert haupt.effort_hours == (0.5, 1.5)          # eigener Bündelaufwand
    assert set(haupt.related_ids) == set(aufgegangen) == {
        "consent.missing_cmp", "consent.pre_consent_tracking",
        "privacy.no_consent", "consent.no_proof", "privacy.transfer.undocumented"}
    assert any(e.startswith("Teilaspekt: consent.missing_cmp") for e in haupt.evidence)


def test_tag_manager_braucht_cmp_und_consent_mode():
    """charcoal24: GTM ohne Einwilligung – der Blocker ist berechtigt."""
    befunde = _consent_befunde("Google Tag Manager / GA4 (googletagmanager.com)")
    ursachen.zuordnen(befunde, {"www.googletagmanager.com": 8,
                                "fonts.googleapis.com": 3})
    raus, _ = ursachen.buendeln(befunde)
    ids = {f.id for f in raus}
    assert "consent.missing_cmp" in ids and "privacy.google_fonts" in ids
    cmp = next(f for f in raus if f.id == "consent.missing_cmp")
    assert cmp.root_cause == "consent:no_cmp"
    assert "Consent Mode v2" in cmp.recommendation
    assert "consent.no_proof" in cmp.related_ids
    # Aufwand: das Maximum des Bündels, nie die Summe
    assert cmp.effort_hours == (8.0, 24.0)


def test_mit_cmp_ist_es_eine_konfigurationsfrage():
    befunde = [_f("consent.pre_consent_tracking",
                  evidence=["Aktiv eingebunden: googletagmanager.com"])]
    ursachen.zuordnen(befunde, {"www.googletagmanager.com": 1}, cmp_vorhanden=True)
    assert befunde[0].root_cause == "consent:cmp_config"


def test_jquery_migrate_und_dmarc_je_einmal():
    befunde = [_f("cur.jquery_migrate", Severity.LOW, aufwand=(2, 12)),
               _f("cur.lib.deprecated.jquery-migrate", Severity.LOW, aufwand=(2, 12)),
               _f("mail.dmarc", Severity.MEDIUM, aufwand=(1, 4)),
               _f("mail.dmarc.rua", Severity.LOW, aufwand=(0.5, 1))]
    ursachen.zuordnen(befunde)
    raus, _ = ursachen.buendeln(befunde)
    assert [f.id for f in raus] == ["cur.jquery_migrate", "mail.dmarc"]
    assert raus[1].severity is Severity.MEDIUM


def test_klaerungen_und_checkliste_werden_nicht_gebuendelt():
    befunde = _consent_befunde("Google Fonts (fonts.googleapis.com)")
    befunde[3].klasse = "manual_check"               # consent.no_proof
    ursachen.zuordnen(befunde, {"fonts.googleapis.com": 1})
    raus, _ = ursachen.buendeln(befunde)
    assert "consent.no_proof" in {f.id for f in raus}
