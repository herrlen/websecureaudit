"""Hinterlegte Backend-Zugänge.

Der heikelste Datensatz im Portal. Geprüft wird vor allem, was *nicht*
passieren darf: kein Zugang ohne Nachweis, kein Klartext in der Tabelle,
kein Herausgeben des Geheimnisses, keine fremde Domain.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest


@pytest.fixture()
def schluessel(monkeypatch):
    import geheimnis
    monkeypatch.setenv("ZUGANG_SCHLUESSEL", geheimnis.schluessel_erzeugen())
    return geheimnis


@pytest.fixture()
def z(db, schluessel):
    import zugaenge
    return zugaenge


def jetzt():
    return datetime.now(timezone.utc).replace(tzinfo=None)


@pytest.fixture()
def konto_mit_domain(db):
    """Ein Konto mit einer nachgewiesenen und einer offenen Domain."""
    with db.sitzung() as s:
        konto = db.Konto(email="k@beispiel.de", bestaetigt_am=jetzt())
        s.add(konto)
        s.flush()
        fest = db.Domain(konto_id=konto.id, name="beispiel.de",
                         nachweis_verfahren="dns",
                         nachweis_bestaetigt_am=jetzt())
        offen = db.Domain(konto_id=konto.id, name="offen.de",
                          nachweis_verfahren="dns")
        s.add_all([fest, offen])
        s.commit()
        return {"konto": konto.id, "fest": fest.id, "offen": offen.id}


APP_PW = "abcd efgh ijkl mnop qrst uvwx"
K = "zugang.geheim_chiffre:domain=1"


# ------------------------------------------------------------------ Krypto
def test_verschluesseln_und_zurueck(schluessel):
    chiffre = schluessel.verschluesseln("geheime-sache", K)
    assert "geheime-sache" not in chiffre
    assert schluessel.entschluesseln(chiffre, K) == "geheime-sache"


def test_zweimal_verschluesselt_ergibt_zweierlei(schluessel):
    """Gleiche Eingabe, verschiedener Chiffretext – sonst wären Wiederholungen
    in der Tabelle erkennbar."""
    assert schluessel.verschluesseln("x", K) != schluessel.verschluesseln("x", K)


def test_ohne_schluessel_geht_nichts(monkeypatch):
    import geheimnis
    monkeypatch.delenv("ZUGANG_SCHLUESSEL", raising=False)
    assert geheimnis.konfiguriert() is False
    with pytest.raises(geheimnis.GeheimnisFehler):
        geheimnis.verschluesseln("x", K)


def test_schluesselwechsel_mit_altem_schluessel(monkeypatch):
    import geheimnis
    alt = geheimnis.schluessel_erzeugen()
    monkeypatch.setenv("ZUGANG_SCHLUESSEL", alt)
    chiffre = geheimnis.verschluesseln("bestand", K)

    neu = geheimnis.schluessel_erzeugen()
    monkeypatch.setenv("ZUGANG_SCHLUESSEL", f"{neu},{alt}")
    assert geheimnis.entschluesseln(chiffre, K) == "bestand"


def test_schluesselwechsel_ohne_alten_schluessel_meldet_sich(monkeypatch):
    import geheimnis
    monkeypatch.setenv("ZUGANG_SCHLUESSEL", geheimnis.schluessel_erzeugen())
    chiffre = geheimnis.verschluesseln("bestand", K)
    monkeypatch.setenv("ZUGANG_SCHLUESSEL", geheimnis.schluessel_erzeugen())
    with pytest.raises(geheimnis.GeheimnisFehler, match="gewechselt"):
        geheimnis.entschluesseln(chiffre, K)


# ------------------------------------------------------------------ Speichern
def test_speichern_legt_nur_chiffretext_ab(z, db, konto_mit_domain):
    k = konto_mit_domain
    z.speichern(k["konto"], k["fest"], "wordpress_app", "lena", APP_PW)
    with db.sitzung() as s:
        eintrag = s.query(db.Zugang).one()
        assert eintrag.benutzer == "lena"
        assert "abcd" not in eintrag.geheim_chiffre
        assert APP_PW.replace(" ", "") not in eintrag.geheim_chiffre


def test_ohne_nachweis_kein_zugang(z, konto_mit_domain):
    k = konto_mit_domain
    with pytest.raises(z.ZugangFehler, match="Nachweis"):
        z.speichern(k["konto"], k["offen"], "wordpress_app", "lena", APP_PW)


def test_fremde_domain(z, db, konto_mit_domain):
    with db.sitzung() as s:
        fremd = db.Konto(email="fremd@beispiel.de", bestaetigt_am=jetzt())
        s.add(fremd)
        s.commit()
        fremd_id = fremd.id
    with pytest.raises(z.ZugangFehler, match="gehört nicht"):
        z.speichern(fremd_id, konto_mit_domain["fest"], "wordpress_app",
                    "lena", APP_PW)


def test_zweites_speichern_ersetzt(z, db, konto_mit_domain):
    k = konto_mit_domain
    z.speichern(k["konto"], k["fest"], "wordpress_app", "lena", APP_PW)
    z.speichern(k["konto"], k["fest"], "shopify", "laden.myshopify.com",
                "shpat_" + "a" * 20)
    with db.sitzung() as s:
        eintrag = s.query(db.Zugang).one()      # genau einer, nicht zwei
        assert eintrag.art == "shopify"
        assert eintrag.benutzer == "laden.myshopify.com"


def test_neuer_zugang_loescht_den_alten_pruefstand(z, db, konto_mit_domain):
    k = konto_mit_domain
    z.speichern(k["konto"], k["fest"], "wordpress_app", "lena", APP_PW)
    z.status_merken(k["fest"], False, "abgelehnt")
    z.speichern(k["konto"], k["fest"], "wordpress_app", "lena", "z" * 24)
    assert z.holen(k["konto"], k["fest"])["status"] is None


# ------------------------------------------------------------------ Eingaben
@pytest.mark.parametrize("geheim", ["zu kurz", "abcd" * 7, "abcd-efgh" * 3])
def test_ungueltiges_anwendungspasswort(z, konto_mit_domain, geheim):
    k = konto_mit_domain
    with pytest.raises(z.ZugangFehler, match="24 Zeichen"):
        z.speichern(k["konto"], k["fest"], "wordpress_app", "lena", geheim)


def test_leerzeichen_werden_entfernt(z, db, konto_mit_domain, schluessel):
    k = konto_mit_domain
    z.speichern(k["konto"], k["fest"], "wordpress_app", "lena", APP_PW)
    with db.sitzung() as s:
        chiffre = s.query(db.Zugang).one().geheim_chiffre
    assert schluessel.entschluesseln(chiffre, z.kontext(k["fest"])) ==         APP_PW.replace(" ", "")


def test_chiffretext_gilt_nur_in_seiner_zeile(z, db, konto_mit_domain, schluessel):
    """Kopiert jemand mit Schreibzugriff auf die Tabelle den Chiffretext an
    eine andere Domain, laesst er sich dort nicht entschluesseln (AAD)."""
    k = konto_mit_domain
    z.speichern(k["konto"], k["fest"], "wordpress_app", "lena", APP_PW)
    with db.sitzung() as s:
        chiffre = s.query(db.Zugang).one().geheim_chiffre
    assert chiffre.startswith("v1:")
    with pytest.raises(schluessel.GeheimnisFehler):
        schluessel.entschluesseln(chiffre, z.kontext(k["offen"]))


def test_shopify_braucht_die_myshopify_domain(z, konto_mit_domain):
    k = konto_mit_domain
    with pytest.raises(z.ZugangFehler, match="myshopify.com"):
        z.speichern(k["konto"], k["fest"], "shopify", "meinladen.de",
                    "shpat_" + "a" * 20)


def test_shopify_token_muss_shpat_sein(z, konto_mit_domain):
    k = konto_mit_domain
    with pytest.raises(z.ZugangFehler, match="shpat_"):
        z.speichern(k["konto"], k["fest"], "shopify", "laden.myshopify.com",
                    "irgendein-schluessel")


def test_shopify_domain_wird_normalisiert(z, konto_mit_domain):
    k = konto_mit_domain
    z.speichern(k["konto"], k["fest"], "shopify", "HTTPS://Laden.myshopify.com/",
                "shpat_" + "a" * 20)
    assert z.holen(k["konto"], k["fest"])["benutzer"] == "laden.myshopify.com"


def test_unbekannte_art(z, konto_mit_domain):
    k = konto_mit_domain
    with pytest.raises(z.ZugangFehler, match="Unbekannte"):
        z.speichern(k["konto"], k["fest"], "typo3", "lena", "x" * 24)


@pytest.mark.parametrize("benutzer,geheim", [("", APP_PW), ("lena", "")])
def test_leere_felder(z, konto_mit_domain, benutzer, geheim):
    k = konto_mit_domain
    with pytest.raises(z.ZugangFehler):
        z.speichern(k["konto"], k["fest"], "wordpress_app", benutzer, geheim)


# ------------------------------------------------------------------ Lesen
def test_holen_gibt_das_geheimnis_nicht_heraus(z, konto_mit_domain):
    """Ein Formular, das ein gespeichertes Passwort zurückgibt, ist ein
    Auslesekanal für jeden, der eine Sitzung übernimmt."""
    k = konto_mit_domain
    z.speichern(k["konto"], k["fest"], "wordpress_app", "lena", APP_PW)
    daten = z.holen(k["konto"], k["fest"])
    assert "geheim" not in daten and "geheim_chiffre" not in daten
    assert APP_PW.replace(" ", "") not in str(daten)


def test_holen_bei_fremder_domain(z, db, konto_mit_domain):
    k = konto_mit_domain
    z.speichern(k["konto"], k["fest"], "wordpress_app", "lena", APP_PW)
    with db.sitzung() as s:
        fremd = db.Konto(email="f@beispiel.de", bestaetigt_am=jetzt())
        s.add(fremd); s.commit()
        assert z.holen(fremd.id, k["fest"]) is None


def test_fuer_scan_liefert_klartext(z, konto_mit_domain):
    k = konto_mit_domain
    z.speichern(k["konto"], k["fest"], "wordpress_app", "lena", APP_PW)
    zugang = z.fuer_scan("beispiel.de", k["konto"])
    assert zugang["geheim"] == APP_PW.replace(" ", "")
    assert zugang["art"] == "wordpress_app"


def test_fuer_scan_nur_bei_nachgewiesener_domain(z, db, konto_mit_domain):
    k = konto_mit_domain
    z.speichern(k["konto"], k["fest"], "wordpress_app", "lena", APP_PW)
    with db.sitzung() as s:
        s.get(db.Domain, k["fest"]).nachweis_bestaetigt_am = None
        s.commit()
    assert z.fuer_scan("beispiel.de", k["konto"]) is None


def test_fuer_scan_ohne_zugang(z, konto_mit_domain):
    assert z.fuer_scan("beispiel.de", konto_mit_domain["konto"]) is None


def test_fuer_scan_nie_ohne_konto(z, konto_mit_domain):
    """Formular-Läufe haben kein Konto – und bekommen nie einen Zugang."""
    k = konto_mit_domain
    z.speichern(k["konto"], k["fest"], "wordpress_app", "lena", APP_PW)
    assert z.fuer_scan("beispiel.de", None) is None


def test_fuer_scan_nie_fuer_fremdes_konto(z, db, konto_mit_domain):
    """Ein zweites Konto mit derselben (nachgewiesenen) Domain bekommt den
    Zugang des ersten nicht."""
    k = konto_mit_domain
    z.speichern(k["konto"], k["fest"], "wordpress_app", "lena", APP_PW)
    with db.sitzung() as s:
        fremd = db.Konto(email="f@beispiel.de", bestaetigt_am=jetzt())
        s.add(fremd); s.flush()
        s.add(db.Domain(konto_id=fremd.id, name="beispiel.de",
                        nachweis_verfahren="dns",
                        nachweis_bestaetigt_am=jetzt()))
        s.commit()
        fremd_id = fremd.id
    assert z.fuer_scan("beispiel.de", fremd_id) is None
    assert z.fuer_scan("beispiel.de", k["konto"]) is not None


def test_formular_lauf_scannt_ohne_zugang(z, konto_mit_domain, monkeypatch):
    """app._backend_zugang setzt ohne Konto nichts in die Konfiguration."""
    import app
    from webaudit.config import Config
    k = konto_mit_domain
    z.speichern(k["konto"], k["fest"], "wordpress_app", "lena", APP_PW)
    cfg = Config()
    assert app._backend_zugang(cfg, "beispiel.de") is None
    assert cfg.auth.mode == "none" and not cfg.auth.app_password
    assert app._backend_zugang(cfg, "beispiel.de", k["konto"]) is not None
    assert cfg.auth.mode == "wordpress_app"


# ------------------------------------------------------------------ Löschen
def test_entfernen(z, db, konto_mit_domain):
    k = konto_mit_domain
    z.speichern(k["konto"], k["fest"], "wordpress_app", "lena", APP_PW)
    z.entfernen(k["konto"], k["fest"])
    assert z.holen(k["konto"], k["fest"]) is None
    with db.sitzung() as s:
        assert s.query(db.Zugang).count() == 0


def test_konto_loeschen_nimmt_den_zugang_mit(z, db, konto_mit_domain):
    """Art. 17 DSGVO – und ein verwaister Zugang wäre ein Risiko ohne Zweck."""
    import anmeldung
    k = konto_mit_domain
    z.speichern(k["konto"], k["fest"], "wordpress_app", "lena", APP_PW)
    anmeldung.konto_loeschen(k["konto"])
    with db.sitzung() as s:
        assert s.query(db.Zugang).count() == 0


def test_status_merken(z, konto_mit_domain):
    k = konto_mit_domain
    z.speichern(k["konto"], k["fest"], "wordpress_app", "lena", APP_PW)
    z.status_merken(k["fest"], False, "Anwendungspasswort abgelehnt (401)")
    daten = z.holen(k["konto"], k["fest"])
    assert daten["status"] == "fehler"
    assert "401" in daten["meldung"]
    assert daten["zuletzt_geprueft_am"] is not None


def test_domain_entfernen_nimmt_den_zugang_mit(z, db, konto_mit_domain):
    """Ein Zugang ohne zugehörige Domain wäre ein Risiko ohne jeden Zweck."""
    import domains
    k = konto_mit_domain
    z.speichern(k["konto"], k["fest"], "wordpress_app", "lena", APP_PW)
    domains.entfernen(k["konto"], k["fest"])
    with db.sitzung() as s:
        assert s.query(db.Zugang).count() == 0


def test_zugang_der_zweiten_domain_bleibt(z, db, konto_mit_domain):
    """Löschen darf nur den einen treffen."""
    import domains
    k = konto_mit_domain
    with db.sitzung() as s:
        s.get(db.Domain, k["offen"]).nachweis_bestaetigt_am = jetzt()
        s.commit()
    z.speichern(k["konto"], k["fest"], "wordpress_app", "lena", APP_PW)
    z.speichern(k["konto"], k["offen"], "wordpress_app", "lena", "z" * 24)
    domains.entfernen(k["konto"], k["fest"])
    with db.sitzung() as s:
        assert s.query(db.Zugang).count() == 1
    assert z.holen(k["konto"], k["offen"]) is not None
