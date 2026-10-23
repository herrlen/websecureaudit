"""Golden-Tests: die Kundentests vom 09.10.2026 (proximaham.com, charcoal24.com).

Grundlage ist der Mitschnitt in fixtures/golden (siehe aufnahme.py). Die
Kriterien stammen aus dem Auftrag für webaudit 1.20.0, Abschnitt K.

`offen("X")` markiert ein Kriterium, das erst Block X erfüllt. Die Markierung
ist strikt: Wird der Test grün, schlägt er als XPASS fehl – der Block muss
die Markierung dann entfernen. So bleibt sichtbar, welcher Block was liefert.

Schnittstellen, die die Blöcke einführen und die Tests schon voraussetzen:
- Finding.root_cause / Finding.related_ids                       (B)
- Finding.klasse ∈ {"befund", "manual_check", "bedingt"}         (C, E)
- result.meta["scope_status"][gebiet] ∈ yes|no|unknown|likely_*  (C)
- result.meta["admin_alarme"]: [{"art": ..., ...}]               (A1)
- plan["kosten"]["umsetzung"|"dokumentation"|"bedingt"]          (G)
"""
from __future__ import annotations

import re

import pytest

from .golden import lauf

PROX, CHAR = "proximaham", "charcoal24"
BEIDE = pytest.mark.parametrize("domain", [PROX, CHAR])


def offen(block: str, grund: str = ""):
    return pytest.mark.xfail(strict=True, reason=f"Block {block}" +
                             (f": {grund}" if grund else ""))


def klasse(f) -> str:
    return getattr(f, "klasse", "befund")


def geplant(l, phase: str | None = None) -> set[str]:
    """IDs der Befunde, die im Phasenplan (und damit in den Kosten) stehen."""
    return {i.finding.id for ph in l.plan["phases"]
            if phase is None or ph.key == phase for i in ph.items}


def bepreist(l) -> list:
    """Befunde, die Note und Umsetzungskosten tragen."""
    return [f for f in l.issues if klasse(f) == "befund"]


# =========================================================================
# Grundlage: der Mitschnitt reicht für den ganzen Lauf
# =========================================================================
@BEIDE
@pytest.mark.parametrize("szenario", ["abgelaufen", "ok"])
def test_mitschnitt_vollstaendig(domain, szenario):
    l = lauf(domain, szenario)
    assert not l.fehlend, f"Nicht aufgezeichnet: {l.fehlend[:5]}"
    assert not l.result.errors


@BEIDE
def test_tls_aus_dem_mitschnitt(domain):
    """Das aufgezeichnete Zertifikat wird geprüft, und zwar mit der Uhr des
    Aufnahmetags – sonst liefe der Test mit dem echten Zertifikat ab."""
    l = lauf(domain)
    assert "sec.tls.unreachable" not in l.ids()
    assert l.befund("sec.tls.expiry").severity.key == "ok"


# =========================================================================
# Echte Befunde bleiben (dürfen in keinem Block verloren gehen)
# =========================================================================
@pytest.mark.parametrize("fid", [
    "mail.dmarc.missing", "expo.wp_users", "mobile.viewport.zoom",
    "sec.csp", "sec.xcto", "seo.description.missing", "seo.h1.missing",
    "seo.title.length",
])
def test_prox_echte_befunde_bleiben(fid):
    assert fid in lauf(PROX).ids()


@pytest.mark.parametrize("fid", [
    "expo.wp_install", "expo.wp_readme", "expo.wp_users", "sec.hsts",
    "sec.csp", "seo.h1.missing", "seo.title.length", "seo.soft404",
    "consent.missing_cmp",
])
def test_char_echte_befunde_bleiben(fid):
    assert fid in lauf(CHAR).ids()


def test_char_rest_benutzerliste_nennt_slug():
    belege = " ".join(lauf(CHAR).befund("expo.wp_users").evidence)
    assert '"slug":"christian"' in belege or "christian" in belege


def test_char_titel_home():
    belege = " ".join(lauf(CHAR).befund("seo.title.length").evidence)
    assert "Home - Charcoal24" in belege


# =========================================================================
# A1 – PageSpeed Insights
# =========================================================================
ADMIN_TEXTE = ("Cloud Console", "IP-Beschränkung", "muss öffentlich erreichbar",
               "API key", "PSI_API_KEY", "PageSpeed-Schnittstelle",
               "Schlüssel abgelehnt", "Kontingent", "HTTP 400")


@BEIDE
def test_a1_kein_admintext_im_kundenbericht(domain):
    l = lauf(domain, "abgelaufen")
    for text in ADMIN_TEXTE:
        assert text not in l.kundentext, text


@BEIDE
def test_a1_admin_alarm_bei_abgelaufenem_schluessel(domain):
    alarme = lauf(domain, "abgelaufen").result.meta.get("admin_alarme") or []
    assert any(a["art"] == "psi_config_error" for a in alarme)


@BEIDE
def test_a1_kunde_liest_nachreichung(domain):
    assert "wird nachgereicht" in lauf(domain, "abgelaufen").pdf_text


def test_a1_lcp_prox_text_und_blockierende_dateien():
    """Echte Messung: Das größte Element ist ein Textabsatz, die Zeit geht
    in der Render-Verzögerung verloren – nicht im Titelbild."""
    f = lauf(PROX, "ok").befund("perf.lcp")
    assert f is not None and f.severity.key == "high"
    assert "Großhandelspartner" in f.summary and "(Text)" in " ".join(f.evidence)
    assert "Render-blockierende" in f.recommendation
    assert "Google Fonts lokal" in f.recommendation
    assert "srcset" not in f.recommendation


def test_a1_lcp_char_bild_zu_gross():
    f = lauf(CHAR, "ok").befund("perf.lcp")
    assert f is not None and f.severity.key == "high"
    assert "Charcoal24-BBQ-Tisch" in " ".join(f.evidence)
    assert "srcset" in f.recommendation and "2560 px" in f.recommendation


def test_a1_lcp_keine_erledigte_massnahme():
    f = lauf(CHAR, "ok").befund("perf.lcp")
    assert 'fetchpriority="high"' not in f.recommendation


# =========================================================================
# A2 – Versionen
# =========================================================================
def test_a2_kein_woocommerce_270():
    l = lauf(CHAR)
    assert "2.7.0" not in " ".join(f.title + " ".join(f.evidence)
                                   for f in l.befunde("cur."))
    assert l.result.stack.ecommerce_version == "11.1.1"


def test_a2_woocommerce_ein_befund():
    l = lauf(CHAR)
    treffer = [f for f in l.befunde("cur.") if f.is_issue and (
        "WooCommerce" in f.title
        or any(e.startswith("woocommerce:") for e in f.evidence))]
    assert len(treffer) == 1
    assert "11.1.1" in treffer[0].title + " ".join(treffer[0].evidence)


def test_e_wordpress_zweig_getrennt():
    """7.0.1 ist laut WordPress.org unsicher, der Zweig 7.0 aber gepflegt
    (7.0.7): ein Sicherheitsupdate im Zweig fehlt, der Wechsel auf 7.1 ist
    eine eigene, ruhige Frage."""
    l = lauf(CHAR)
    sicherheit = l.befund("cur.wp.outdated")
    assert sicherheit.severity.key == "high"
    assert "Zweig 7.0" in sicherheit.title and "7.0.7" in sicherheit.title
    zweig = l.befund("cur.wp.branch_update")
    assert zweig is not None and zweig.severity.key in ("info", "medium")


# =========================================================================
# A3 – Listen nie kürzen
# =========================================================================
def test_a3_plugin_liste_vollstaendig():
    l = lauf(CHAR)
    f = next(f for f in l.issues if "Plugin" in f.title and "veraltet" in f.title)
    n = int(re.search(r"\d+", f.title).group())
    assert n == len([e for e in f.evidence if "→" in e])
    assert any("germanized-pro" in e and "manuell" in e.lower()
               for x in l.issues for e in x.evidence)


def test_a3_pdf_listet_alle_plugins():
    text = lauf(CHAR).pdf_text
    for plugin in ("flexible-shipping", "woocommerce-germanized:", "wpforms-lite"):
        assert plugin in text, plugin


def test_a3_citability_fehlt_im_pdf_sichtbar():
    text = lauf(CHAR).pdf_text
    abschnitt = text[text.find("schlecht zitierfähig"):][:900]
    assert "Fehlt:" in abschnitt


@pytest.mark.parametrize("domain", [CHAR])
def test_a3_zaehler_gleich_eintraegen(domain):
    """Titel mit Zahl n: Belege listen n Einträge oder sagen „und X weitere“."""
    for f in lauf(domain).issues:
        m = re.match(r"(\d+) ", f.title)
        if not m or not f.evidence:
            continue
        n = int(m.group(1))
        weitere = re.search(r"und (\d+) weitere", " ".join(f.evidence))
        gelistet = len([e for e in f.evidence if not e.startswith("und ")])
        assert gelistet == n or (weitere and gelistet + int(weitere.group(1)) == n), f.id


# =========================================================================
# B – Bündeln nach Ursache
# =========================================================================
def test_b_prox_google_fonts_ein_cluster_lokal_hosten():
    l = lauf(PROX)
    fonts = [f for f in l.issues if getattr(f, "root_cause", "") == "vendor:google_fonts"]
    assert len(fonts) == 1
    assert "lokal" in fonts[0].recommendation
    assert "CMP" not in fonts[0].recommendation
    assert not any(f.severity.key == "blocker" for f in l.issues)


def test_b_prox_freigabe_nicht_wegen_fonts_blockiert():
    assert lauf(PROX).result.gate.verdict != "BLOCKED"


def test_b_char_consent_ein_cluster_mit_consent_mode():
    l = lauf(CHAR)
    cmp = [f for f in l.issues if getattr(f, "root_cause", "") == "consent:no_cmp"]
    assert len(cmp) == 1 and cmp[0].severity.key == "blocker"
    assert "Consent Mode v2" in cmp[0].recommendation
    assert "consent.no_proof" in cmp[0].related_ids
    gtm = [f for f in l.issues
           if "tag manager" in (f.title + f.summary + " ".join(f.evidence)).lower()]
    assert len(gtm) <= 1


@BEIDE
def test_b_jquery_migrate_einmal(domain):
    l = lauf(domain)
    assert len([f for f in l.issues if "migrate" in f.id]) == 1


def test_b_prox_dmarc_fehlt_ein_befund():
    dmarc = [f for f in lauf(PROX).issues if f.id.startswith("mail.dmarc")]
    assert [f.id for f in dmarc] == ["mail.dmarc.missing"]


def test_b_char_dmarc_ein_befund():
    dmarc = [f for f in lauf(CHAR).issues if f.id.startswith("mail.dmarc")]
    assert len(dmarc) == 1
    assert "sammelt nur Berichte" not in dmarc[0].summary
    assert "weder Schutz noch Berichte" in dmarc[0].summary


@BEIDE
def test_b_related_ids_nicht_bepreist(domain):
    l = lauf(domain)
    aufgegangen = {r for f in l.issues for r in getattr(f, "related_ids", [])}
    assert aufgegangen
    assert not aufgegangen & {f.id for f in bepreist(l)}


# =========================================================================
# C – Scope: eine Wahrheit, drei Zustände
# =========================================================================
def test_c_prox_b2b_erkannt():
    l = lauf(PROX)
    assert l.result.meta["scope_status"]["zielgruppe"] == "likely_b2b"
    assert l.result.meta["scope_status"]["bfsg"] == "likely_no"


def test_c_char_beides_und_eigener_shop():
    status = lauf(CHAR).result.meta["scope_status"]
    assert status["zielgruppe"] == "likely_beides"
    assert status["rolle"] == "likely_eigener_shop"
    assert status["dsa"] == "likely_no"


def test_e_prox_keine_shoptexte():
    l = lauf(PROX)
    assert "B2C-Onlineshop" not in l.kundentext
    assert "Kreditkarten-Skimmer" not in l.kundentext


@BEIDE
def test_c_bfsg_widerspruchsfrei(domain):
    l = lauf(domain)
    assert l.befund("a11y.statement") is None or klasse(l.befund("a11y.statement")) == "bedingt"
    assert l.befund("evid.bfsg_erklaerung.na") is None


def test_c_char_keine_dsa():
    l = lauf(CHAR)
    assert not [f for f in l.result.findings if f.id.startswith("dsa.")]
    assert not [f for f in l.befunde("evid.dsa_prozess") if f.is_issue]


@BEIDE
def test_c_kein_widerspruch_mangel_und_na(domain):
    l = lauf(domain)
    ids = l.ids()
    for fid in ids:
        if fid.startswith("evid.") and fid.endswith(".na"):
            schluessel = fid[len("evid."):-len(".na")]
            gegen = {"consent_log": "consent.no_proof", "dpia": "privacy.dpia.trigger",
                     "scc_tia": "privacy.transfer.undocumented",
                     "bfsg_erklaerung": "a11y.statement",
                     "dsa_prozess": "dsa.notice_action.missing"}.get(schluessel)
            assert not gegen or gegen not in ids, (fid, gegen)


@BEIDE
def test_c_klaerung_einmal_je_gebiet(domain):
    l = lauf(domain)
    gebiete = [f.haengt_ab for f in l.result.findings if klasse(f) == "klaerung"]
    assert gebiete and len(gebiete) == len(set(gebiete))


@BEIDE
def test_c_bedingt_nicht_bepreist(domain):
    l = lauf(domain)
    bedingt = [f for f in l.issues if klasse(f) == "bedingt"]
    if domain == CHAR:              # Barrierefreiheitserklärung hängt am BFSG
        assert [f.id for f in bedingt] == ["a11y.statement"]
    for f in bedingt:
        assert f.id not in geplant(l)


# =========================================================================
# D – Fehlalarme
# =========================================================================
def test_d_char_kein_csrf_fuer_warenkorb():
    assert lauf(CHAR).befund("sec.form.csrf") is None


def test_d_char_kein_gmpg():
    assert "gmpg.org" not in lauf(CHAR).kundentext


def test_d_char_kein_dsb_mangel():
    f = lauf(CHAR).befund("legal.privacy_policy.incomplete")
    assert f is None or "Datenschutzbeauftragt" not in " ".join(f.evidence)


@BEIDE
def test_d_citability_nur_mit_mangel(domain):
    """Beide Seiten haben echte Lücken; die Regel selbst testet Block D einzeln."""
    f = lauf(domain).befund("geo.ai.citability")
    assert f is None or any(e.startswith("Fehlt") for e in f.evidence)


def test_d_char_kein_faqpage_pauschal():
    f = lauf(CHAR).befund("geo.ai.schema.incomplete")
    assert f is None or "FAQPage" not in " ".join(f.evidence)


def test_d_prox_kein_dpia_befund():
    assert lauf(PROX).befund("privacy.dpia.trigger") is None


def test_d_prox_keine_feste_breite_aus_media_queries():
    f = lauf(PROX).befund("mobile.feste_breite")
    assert f is None or not {"width:992px", "width:768px", "width:544px"} & \
        {e.split(": ", 1)[-1] for e in f.evidence}


def test_d_prox_keine_share_links():
    l = lauf(PROX)
    for fid in ("seo.redirect_chains", "seo.broken_links.extern"):
        f = l.befund(fid)
        if f:
            assert not re.search(r"sharer|shareArticle|twitter\.com/share|intent/tweet",
                                 " ".join(f.evidence)), fid


@BEIDE
def test_d_impressum_analysiert(domain):
    l = lauf(domain)
    if l.befund("legal.imprint.missing"):
        assert l.befund("legal.imprint.incomplete") is None
    else:
        assert any("impressum" in p.lower() or "imprint" in p.lower()
                   for p in l.result.pages)


def test_d_char_telefon_konsistent():
    l = lauf(CHAR)
    nap = l.befund("geo.local.nap")
    imp = l.befund("legal.imprint.incomplete")
    telefon_da = nap is None or "Telefonnummer gefunden: ja" in " ".join(nap.evidence)
    telefon_fehlt = imp is not None and "Telefon" in " ".join(imp.evidence)
    assert not (telefon_da and telefon_fehlt)


@BEIDE
def test_d_readme_ohne_versionsbehauptung(domain):
    f = lauf(domain).befund("expo.wp_readme")
    assert f is not None
    assert "verrät Version" not in f.title or re.search(r"\d+\.\d", " ".join(f.evidence))


def test_d_char_opengraph_nur_fehlendes():
    f = lauf(CHAR).befund("seo.opengraph")
    assert "og:image" in f.recommendation
    for tag in ("og:title", "og:description", "og:url"):
        assert tag not in f.recommendation


# =========================================================================
# E – Schweregrade, Texte, Klassen
# =========================================================================
def test_e_char_install_php_niedrig():
    l = lauf(CHAR)
    f = l.befund("expo.wp_install")
    assert f.severity.key == "low"
    assert f.id not in geplant(l, "p0")


def test_e_char_hsts_ohne_preload():
    f = lauf(CHAR).befund("sec.hsts")
    assert "max-age=31536000; includeSubDomains" in f.recommendation
    assert "preload" not in f.recommendation.lower().split("optional")[0]


@BEIDE
def test_e_nachweise_nicht_in_note_und_kosten(domain):
    l = lauf(domain)
    for f in l.result.findings:
        if f.id.startswith("evid.") or f.id == "auth.session.rotation":
            assert klasse(f) == "manual_check", f.id
    for f in bepreist(l):
        assert klasse(f) == "befund"


def test_e_prox_beispielseite():
    l = lauf(PROX)
    f = l.befund("cur.wp.default_content")
    assert f is not None and f.severity.key == "low"
    assert any("beispiel-seite" in e for e in f.evidence)


# =========================================================================
# F – Darstellung
# =========================================================================
def test_f_prox_titel_ohne_entity():
    l = lauf(PROX)
    assert "&#8211;" not in l.result.meta["site_name"]
    assert "&#8211;" not in l.kundentext
    assert "&amp;#" not in l.html


@BEIDE
def test_f_ki_werte_konsistent(domain):
    l = lauf(domain)
    text = l.pdf_text
    assert "KI 96" not in text
    # Die Teilnote heißt so wie im Überblickstext und kommt aus derselben Zahl
    m = re.search(r"KI-Sichtbarkeit \(GEO\) (\d+)", text)
    assert m
    satz = re.search(r"(\d+) von 100 Punkten bei der Sichtbarkeit in KI", text)
    if satz:
        assert satz.group(1) == m.group(1)


@BEIDE
def test_f_plurale(domain):
    text = lauf(domain).kundentext
    for falsch in (r"\b1 Pflichtangaben", r"\b1 Pflichtinhalte", r"\b1 tote Links",
                   r"\b1 eingebundene Dienste", r"\b1 Plugins", r"\b1 Links mit"):
        assert not re.search(falsch, text), falsch


def test_f_prox_mfa_urls_einmal():
    f = lauf(PROX).befund("auth.admin.no_mfa")
    urls = re.findall(r"https://\S+?(?=,|$)", " ".join(f.evidence))
    assert len(urls) == len(set(urls))


@pytest.mark.parametrize("domain,name", [(PROX, "WordPress"),
                                         (CHAR, "WordPress / WooCommerce")])
def test_f_plattformnamen(domain, name):
    """Plugin-Slugs wie woocommerce-germanized bleiben klein – der Name der
    Plattform nicht."""
    text = lauf(domain).pdf_text
    assert f"eine {name}-Website" in text
    assert f"Plattform {name}" in text
    assert not re.search(r"eine \*?\*?wordpress|Plattform wordpress", text)


@BEIDE
def test_f_kostenformel(domain):
    text = lauf(domain).pdf_text
    assert "85 €" in text and "Risikozuschlag" in text


# =========================================================================
# G – Kosten
# =========================================================================
@BEIDE
def test_g_umsetzung_niedrig_vierstellig(domain):
    """Vorher 20.070–93.911 € bzw. 22.329–103.734 €. Realistisch sind ein bis
    drei Arbeitstage; die Obergrenze summiert den ungünstigsten Fall je
    Posten und liegt deshalb etwas darüber."""
    k = lauf(domain).plan["kosten"]["umsetzung"]
    assert 500 <= k["min"] and k["max"] <= 5000, k
    assert k["plausibel"], k


@BEIDE
def test_g_dokumentation_getrennt(domain):
    kosten = lauf(domain).plan["kosten"]
    assert kosten["dokumentation"]["optional"] is True
    assert "bedingt" in kosten


@BEIDE
def test_g_kein_aufwand_ohne_mangel(domain):
    for f in bepreist(lauf(domain)):
        if f.effort_hours[1] > 0:
            assert f.evidence or f.summary, f.id
            assert f.automated, f.id


# =========================================================================
# H – Neue Prüfungen
# =========================================================================
@BEIDE
def test_h_crawler_zugang(domain):
    l = lauf(domain)
    status = l.result.meta.get("crawler_zugang") or {}
    for bot in ("Googlebot", "Bingbot", "GPTBot", "ClaudeBot", "PerplexityBot",
                "Google-Extended", "OAI-SearchBot", "ChatGPT-User", "CCBot"):
        assert bot in status


def test_h_char_soft404_mit_ursache():
    f = lauf(CHAR).befund("seo.soft404")
    assert "Plugin" in f.summary + f.recommendation


def test_h_char_description_duplikat():
    l = lauf(CHAR)
    f = l.befund("seo.description.duplicate")
    assert f is not None
    belege = " ".join(f.evidence)
    assert "holzkohle" in belege and "briketts" in belege
