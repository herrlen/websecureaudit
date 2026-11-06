"""Zentrales Krypto-Modul: Format v1, Kontext, Rotation, Altformat."""
from __future__ import annotations

import pytest

import geheimnis

KONTEXT = "zugang.geheim_chiffre:domain=1"


@pytest.fixture()
def schluessel(monkeypatch):
    k = geheimnis.schluessel_erzeugen()
    monkeypatch.setenv("ZUGANG_SCHLUESSEL", k)
    return k


def test_roundtrip_und_format(schluessel):
    chiffre = geheimnis.verschluesseln("shpat_geheim", KONTEXT)
    version, key_id, nutzlast = chiffre.split(":")
    assert version == "v1" and key_id == geheimnis.aktuelle_key_id()
    assert len(key_id) == 8 and "shpat" not in chiffre
    assert geheimnis.entschluesseln(chiffre, KONTEXT) == "shpat_geheim"


def test_gleicher_klartext_andere_nonce(schluessel):
    a = geheimnis.verschluesseln("gleich", KONTEXT)
    b = geheimnis.verschluesseln("gleich", KONTEXT)
    assert a != b
    assert geheimnis._entb64(a.split(":")[2])[:12] != \
        geheimnis._entb64(b.split(":")[2])[:12]


def test_manipulation_wird_erkannt(schluessel):
    chiffre = geheimnis.verschluesseln("wert", KONTEXT)
    roh = bytearray(geheimnis._entb64(chiffre.split(":")[2]))
    roh[-1] ^= 1
    kaputt = "v1:" + chiffre.split(":")[1] + ":" + geheimnis._b64(bytes(roh))
    with pytest.raises(geheimnis.GeheimnisFehler):
        geheimnis.entschluesseln(kaputt, KONTEXT)


def test_falscher_kontext_schlaegt_fehl(schluessel):
    chiffre = geheimnis.verschluesseln("wert", KONTEXT)
    with pytest.raises(geheimnis.GeheimnisFehler):
        geheimnis.entschluesseln(chiffre, "zugang.geheim_chiffre:domain=2")
    with pytest.raises(geheimnis.GeheimnisFehler):
        geheimnis.verschluesseln("wert", "")


def test_rotation_alter_schluessel_bleibt_lesbar(monkeypatch):
    alt = geheimnis.schluessel_erzeugen()
    monkeypatch.setenv("ZUGANG_SCHLUESSEL", alt)
    chiffre = geheimnis.verschluesseln("wert", KONTEXT)
    alte_id = geheimnis.aktuelle_key_id()

    neu = geheimnis.schluessel_erzeugen()
    monkeypatch.setenv("ZUGANG_SCHLUESSEL", f"{neu},{alt}")
    assert geheimnis.entschluesseln(chiffre, KONTEXT) == "wert"
    assert geheimnis.braucht_neuverschluesselung(chiffre)
    gehoben = geheimnis.neu_verschluesseln(chiffre, KONTEXT)
    assert gehoben.split(":")[1] != alte_id
    assert not geheimnis.braucht_neuverschluesselung(gehoben)

    monkeypatch.setenv("ZUGANG_SCHLUESSEL", neu)
    assert geheimnis.entschluesseln(gehoben, KONTEXT) == "wert"
    with pytest.raises(geheimnis.GeheimnisFehler):
        geheimnis.entschluesseln(chiffre, KONTEXT)


def test_fernet_altformat_bleibt_lesbar(schluessel):
    from cryptography.fernet import Fernet
    alt = Fernet(schluessel.encode()).encrypt(b"aus-der-zeit-davor").decode()
    assert geheimnis.entschluesseln(alt, KONTEXT) == "aus-der-zeit-davor"
    assert geheimnis.braucht_neuverschluesselung(alt)
    neu = geheimnis.neu_verschluesseln(alt, KONTEXT)
    assert geheimnis.ist_v1(neu)
    assert geheimnis.entschluesseln(neu, KONTEXT) == "aus-der-zeit-davor"


def test_ohne_schluessel_nicht_konfiguriert(monkeypatch):
    monkeypatch.delenv("ZUGANG_SCHLUESSEL", raising=False)
    assert not geheimnis.konfiguriert()
    monkeypatch.setenv("ZUGANG_SCHLUESSEL", "zu-kurz")
    assert not geheimnis.konfiguriert()


def test_blind_index_und_tokens(schluessel):
    a = geheimnis.blind_index(" Lena@Beispiel.de ", "konto.email")
    assert a == geheimnis.blind_index("lena@beispiel.de", "konto.email")
    assert a != geheimnis.blind_index("lena@beispiel.de", "auftrag.email")
    assert len(a) == 64
    t = geheimnis.zufallstoken()
    assert len(t) >= 43 and t != geheimnis.zufallstoken()
    assert geheimnis.token_hash(t) == geheimnis.token_hash(t)
    assert geheimnis.gleich("abc", "abc") and not geheimnis.gleich("abc", "abd")


# ------------------------------------------------------- Migrationsskript
def test_migration_hebt_altdaten_idempotent(db, monkeypatch, tmp_path, schluessel):
    from cryptography.fernet import Fernet

    import migration_v1_felder as migration
    import zugaenge

    monkeypatch.setenv("DATEN_DIR", str(tmp_path))
    with db.sitzung() as s:
        konto = db.Konto(email="m@beispiel.de", benutzername="m")
        s.add(konto)
        s.flush()
        domain = db.Domain(konto_id=konto.id, name="beispiel.de")
        s.add(domain)
        s.flush()
        alt = Fernet(schluessel.encode()).encrypt(b"geheim").decode()
        s.add(db.Zugang(domain_id=domain.id, art="shopify",
                        benutzer="x.myshopify.com", geheim_chiffre=alt))
        s.commit()
        domain_id = domain.id

    assert migration.main(["--dry-run"]) == 0
    with db.sitzung() as s:
        assert s.query(db.Zugang).one().geheim_chiffre == alt   # nichts geschrieben

    assert migration.main([]) == 2          # ohne Backup-Bestätigung kein Lauf
    assert migration.main(["--backup-vorhanden"]) == 0
    with db.sitzung() as s:
        neu = s.query(db.Zugang).one().geheim_chiffre
    assert geheimnis.ist_v1(neu)
    assert geheimnis.entschluesseln(neu, zugaenge.kontext(domain_id)) == "geheim"

    assert migration.heben(trocken=False)["gehoben"] == 0   # idempotent

    datei = next(tmp_path.glob("migration-v1-*.json"))
    assert "geheim\"" not in datei.read_text(encoding="utf-8")
    assert migration.main(["--rueckgaengig", str(datei), "--backup-vorhanden"]) == 0
    with db.sitzung() as s:
        assert s.query(db.Zugang).one().geheim_chiffre == alt


# ------------------------------------------------------------- Passwörter
def test_passwort_argon2id():
    h = geheimnis.passwort_hashen("ein-langes-passwort")
    assert h.startswith("$argon2id$")
    assert "m=19456" in h and "t=2" in h and "p=1" in h
    assert geheimnis.passwort_pruefen("ein-langes-passwort", h)
    assert not geheimnis.passwort_pruefen("falsch", h)
    assert not geheimnis.passwort_pruefen("x", None)
    assert not geheimnis.passwort_pruefen("x", "kaputt")
    assert not geheimnis.passwort_braucht_neuen_hash(h)


def test_pbkdf2_altbestand_wird_erkannt():
    from werkzeug.security import generate_password_hash
    alt = generate_password_hash("ein-langes-passwort", method="pbkdf2:sha256:600000")
    assert geheimnis.passwort_pruefen("ein-langes-passwort", alt)
    assert geheimnis.passwort_braucht_neuen_hash(alt)


def test_rehash_bei_der_anmeldung(db, postfach):
    """Ein Konto mit PBKDF2-Hash hat nach der Anmeldung einen Argon2id-Hash."""
    from datetime import datetime, timezone

    from werkzeug.security import generate_password_hash

    import anmeldung

    with db.sitzung() as s:
        s.add(db.Konto(email="alt@beispiel.de", benutzername="alt",
                       bestaetigt_am=datetime.now(timezone.utc).replace(tzinfo=None),
                       passwort_hash=generate_password_hash("Korrekt-Pferd-42")))
        s.commit()
    assert anmeldung.anmelden("alt@beispiel.de", "Korrekt-Pferd-42")
    with db.sitzung() as s:
        neu = s.query(db.Konto).filter_by(email="alt@beispiel.de").one().passwort_hash
    assert neu.startswith("$argon2id$")
    assert anmeldung.anmelden("alt@beispiel.de", "Korrekt-Pferd-42")
