"""Datenmodell des Kundenportals (AP 2 im Projektplan).

Die Tabellen halten Konten, Domains, Aufträge und den Verlauf der Läufe.
Das Ergebnis eines Laufs bleibt bewusst als JSON-Datei liegen und steht
nicht in der Datenbank: Es ist 100–400 KB gross und wird immer ganz gelesen,
nie gefiltert oder sortiert. In der Tabelle steht nur, was der Verlauf
braucht – Zeitpunkt, Note, Zählwerte und der Verweis auf die Datei.

Zugangsdaten kommen aus der Umgebung, nie aus dem Code. Fehlen sie, meldet
`ist_konfiguriert()` False und der Dienst fällt auf die Dateiablage zurück;
so laufen Tests und lokale Starts ohne Datenbank weiter.
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from urllib.parse import quote_plus

from sqlalchemy import (BigInteger, Boolean, DateTime, ForeignKey, Index,
                        Integer, String, Text, UniqueConstraint, create_engine,
                        text)
from sqlalchemy.orm import (DeclarativeBase, Mapped, mapped_column,
                            relationship, sessionmaker)

# Wie lange Läufe aufbewahrt werden. Entscheidung vom 2026-08-17; gehört ins
# Löschkonzept und wird von der Bereinigung durchgesetzt.
AUFBEWAHRUNG_MONATE = 24


def _url() -> str | None:
    """Baut die Verbindungs-URL aus Einzelteilen.

    Absichtlich nicht als fertige URL in der Umgebung: Das Passwort enthält
    Sonderzeichen, die in einer URL kodiert werden müssen – das geht beim
    Abtippen zuverlässig schief.
    """
    host = os.getenv("DB_HOST")
    name = os.getenv("DB_NAME")
    user = os.getenv("DB_USER")
    passwort = os.getenv("DB_PASSWORD")
    if not all((host, name, user, passwort)):
        return None
    return (f"mysql+pymysql://{quote_plus(user)}:{quote_plus(passwort)}"
            f"@{host}/{name}?charset=utf8mb4")


def _tls_argumente() -> dict:
    """TLS zur Datenbank mit Zertifikatsprüfung, wenn `DB_TLS=true`.

    Auf mittwald liegt die Datenbank im internen Netz des Projekts; dort ist
    TLS Kür. Liegt sie anderswo (externer Host, Umzug), gehört es dazu – und
    dann nur mit geprüftem Zertifikat. `DB_TLS_CA` nennt eine eigene
    CA-Datei, sonst gilt der Zertifikatsspeicher des Systems.
    """
    if (os.getenv("DB_TLS") or "").lower() not in ("1", "true", "ja"):
        return {}
    import ssl

    kontext = ssl.create_default_context(cafile=os.getenv("DB_TLS_CA") or None)
    return {"ssl": kontext}


def ist_konfiguriert() -> bool:
    return _url() is not None


class Basis(DeclarativeBase):
    pass


def _jetzt() -> datetime:
    return datetime.now(timezone.utc)


class Konto(Basis):
    """Ein Kundenkonto.

    Die Anmeldung laeuft ueber E-Mail und Passwort. Die Adresse ist der
    eindeutige Schluessel, der Benutzername nur Anzeigename – sonst muesste
    sich der Nutzer zwei Kennungen merken und wir zwei auf Eindeutigkeit
    pruefen.

    `passwort_hash` darf leer sein: Konten aus der Zeit der Einmal-Links
    haben keins. Sie kommen ueber „Passwort vergessen“ an eins, und der Weg
    dorthin geht wieder ueber ihr Postfach – also ueber genau den Nachweis,
    mit dem sie sich frueher angemeldet haben.

    `gesperrt` ist die Sperre von Hand, `gesperrt_bis` die vom System nach
    zu vielen Fehlversuchen. Zwei Felder, weil eine abgelaufene Zeitsperre
    das Konto wieder freigeben soll, eine Sperre von Hand aber nicht.
    """
    __tablename__ = "konto"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    benutzername: Mapped[str | None] = mapped_column(String(64), nullable=True)
    passwort_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    bestaetigt_am: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    fehlversuche: Mapped[int] = mapped_column(Integer, default=0)
    gesperrt_bis: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    angelegt_am: Mapped[datetime] = mapped_column(DateTime, default=_jetzt)
    letzte_anmeldung: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    gesperrt: Mapped[bool] = mapped_column(Boolean, default=False)
    # Fehlversuche beim zweiten Faktor, ueber alle Sitzungen des Kontos.
    # Sonst holte sich ein Angreifer mit bekanntem Passwort fuer jeden
    # fuenften Versuch einfach eine neue Sitzung.
    mfa_fehlversuche: Mapped[int] = mapped_column(Integer, default=0,
                                                  server_default="0")
    mfa_gesperrt_bis: Mapped[datetime | None] = mapped_column(DateTime,
                                                              nullable=True)
    # Die Sprache gehoert ans Konto und nicht in die Sitzung: Bericht und
    # Mail entstehen im Hintergrund, lange nachdem die Sitzung zu ist.
    sprache: Mapped[str] = mapped_column(String(5), default="de",
                                         server_default="de")

    domains: Mapped[list["Domain"]] = relationship(
        back_populates="konto", cascade="all, delete-orphan")


class Anmeldelink(Basis):
    """Einmal-Link per Mail – zur Bestaetigung oder fuers neue Passwort.

    Gespeichert wird nur der Hash des Tokens: Wer die Tabelle liest, kann
    damit nichts anfangen.

    `zweck` trennt die beiden Faelle. Ohne die Trennung koennte ein
    Bestaetigungslink ein Passwort setzen – zwei verschiedene Rechte am
    selben Token, und das faellt frueher oder spaeter jemandem auf.
    """
    __tablename__ = "anmeldelink"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    konto_id: Mapped[int] = mapped_column(ForeignKey("konto.id", ondelete="CASCADE"))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    # bestaetigung | passwort
    zweck: Mapped[str] = mapped_column(String(20), default="bestaetigung")
    # Das Passwort, das genau dieser Link setzen soll – bei der Bestaetigung
    # das aus dem Registrierungsformular. Es gehoert an den Link und nicht
    # ans Konto: Sonst koennte eine zweite Registrierung auf dieselbe, noch
    # unbestaetigte Adresse das Passwort unterschieben, das der Inhaber mit
    # seinem eigenen Link dann festschreibt.
    passwort_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    angelegt_am: Mapped[datetime] = mapped_column(DateTime, default=_jetzt)
    gueltig_bis: Mapped[datetime] = mapped_column(DateTime)
    verbraucht_am: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Sitzung(Basis):
    """Eine Anmeldung.

    `mfa_offen` ist der Zwischenstand: Das Passwort stimmte, der zweite
    Faktor fehlt noch. Die Sitzung existiert dann schon – sie muss, denn der
    WebAuthn-Ablauf braucht einen Ort für die Challenge –, gibt aber keinen
    Zugriff. Ohne diesen Zwischenstand müsste man das Passwort im Browser
    zwischenlagern, und das wäre schlechter.
    """
    __tablename__ = "sitzung"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    konto_id: Mapped[int] = mapped_column(ForeignKey("konto.id", ondelete="CASCADE"))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    angelegt_am: Mapped[datetime] = mapped_column(DateTime, default=_jetzt)
    gueltig_bis: Mapped[datetime] = mapped_column(DateTime)
    letzter_zugriff: Mapped[datetime] = mapped_column(DateTime, default=_jetzt)
    mfa_offen: Mapped[bool] = mapped_column(Boolean, default=False)
    # Die Challenge des laufenden WebAuthn-Vorgangs. Sie ist einmalig und
    # kurzlebig; ohne Bindung an die Sitzung liesse sich eine abgefangene
    # Antwort andernorts einspielen.
    mfa_challenge: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Fehlversuche beim zweiten Faktor in dieser Sitzung; nach fuenf ist sie weg.
    mfa_fehlversuche: Mapped[int] = mapped_column(Integer, default=0,
                                                  server_default="0")


class MfaFaktor(Basis):
    """Ein zweiter Faktor eines Kontos – Passkey oder Authenticator-App.

    Beide Arten in einer Tabelle: Sie werden an denselben Stellen abgefragt,
    und getrennte Tabellen hiessen jede Abfrage zweimal zu schreiben.

    Beim Passkey liegt nur der **öffentliche** Schlüssel hier. Er taugt zum
    Prüfen einer Signatur und zu nichts sonst – wer die Tabelle liest, kann
    sich damit nicht anmelden. Beim TOTP steht das gemeinsame Geheimnis
    verschlüsselt (`geheimnis.py`), weil es dort anders nicht geht: Prüfen
    und Erzeugen brauchen denselben Wert.
    """
    __tablename__ = "mfa_faktor"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    konto_id: Mapped[int] = mapped_column(ForeignKey("konto.id", ondelete="CASCADE"))
    # passkey | totp
    art: Mapped[str] = mapped_column(String(10))
    name: Mapped[str] = mapped_column(String(64))
    # Passkey
    credential_id: Mapped[str | None] = mapped_column(String(255), nullable=True,
                                                      unique=True)
    public_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Zaehlt der Authenticator mit, faellt ein geklonter Schluessel auf.
    sign_count: Mapped[int] = mapped_column(Integer, default=0)
    # TOTP
    geheim_chiffre: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Die Zeitscheibe des zuletzt angenommenen Codes. Ein Code gilt genau
    # einmal: Wer ihn mitliest (Schulterblick, Phishing-Proxy), kann ihn
    # innerhalb der 90 Sekunden nicht noch einmal einsetzen.
    totp_letzter_schritt: Mapped[int | None] = mapped_column(BigInteger,
                                                             nullable=True)
    # Erst nach einem erfolgreichen Probecode aktiv. Sonst sperrt sich aus,
    # wer den QR-Code falsch abfotografiert hat.
    bestaetigt_am: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    angelegt_am: Mapped[datetime] = mapped_column(DateTime, default=_jetzt)
    zuletzt_benutzt: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Wiederherstellungscode(Basis):
    """Einmalcodes für den Fall, dass alle Faktoren weg sind.

    Gespeichert wird nur der Prüfwert – wie bei Sitzungen und Anmeldelinks.
    Wer die Tabelle liest, kann sich damit nicht anmelden.

    Ohne diese Codes wäre ein verlorenes Telefon gleichbedeutend mit einem
    verlorenen Konto, und die einzige Rettung wäre ein Weg, der den zweiten
    Faktor aushebelt – also genau das, was er verhindern soll.
    """
    __tablename__ = "wiederherstellungscode"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    konto_id: Mapped[int] = mapped_column(ForeignKey("konto.id", ondelete="CASCADE"))
    code_hash: Mapped[str] = mapped_column(String(64), unique=True)
    angelegt_am: Mapped[datetime] = mapped_column(DateTime, default=_jetzt)
    verbraucht_am: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Domain(Basis):
    """Eine Domain eines Kontos.

    Wiederholte Läufe gibt es erst nach bestätigtem Nachweis – die E-Mail an
    die Domain reicht für einen Einmal-Bericht, nicht für ein Dauerrecht.
    """
    __tablename__ = "domain"
    __table_args__ = (UniqueConstraint("konto_id", "name", name="uq_konto_domain"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    konto_id: Mapped[int] = mapped_column(ForeignKey("konto.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(253))
    nachweis_verfahren: Mapped[str] = mapped_column(String(20), default="offen")
    nachweis_wert: Mapped[str | None] = mapped_column(String(128), nullable=True)
    nachweis_bestaetigt_am: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    angelegt_am: Mapped[datetime] = mapped_column(DateTime, default=_jetzt)
    # aus | woechentlich | monatlich
    intervall: Mapped[str] = mapped_column(String(20), default="aus")
    naechste_pruefung: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    konto: Mapped["Konto"] = relationship(back_populates="domains")
    # Ausdruecklich als Beziehung, nicht nur als ON DELETE CASCADE in der
    # Datenbank: Hier haengt ein lebender Zugangsschluessel zu einer fremden
    # Installation dran. Ob er beim Loeschen des Kontos verschwindet, darf
    # nicht davon abhaengen, ob der Datenbanktreiber Fremdschluessel
    # durchsetzt – SQLite tut das standardmaessig nicht.
    zugaenge: Mapped[list["Zugang"]] = relationship(
        back_populates="domain", cascade="all, delete-orphan",
        passive_deletes=False)

    @property
    def nachgewiesen(self) -> bool:
        return self.nachweis_bestaetigt_am is not None


class Zugang(Basis):
    """Ein hinterlegter Backend-Zugang zu einer Domain.

    Nur fuer nachgewiesene Domains: Wer keinen Nachweis erbracht hat, darf
    hier auch keinen Zugang ablegen – sonst waere das Formular ein Weg,
    fremde Zugangsdaten unter der eigenen Kennung zu parken.

    Das Geheimnis steht ausschliesslich verschluesselt in `geheim_chiffre`;
    der Schluessel dazu liegt in der Umgebung. `benutzer` bleibt im Klartext
    – ein Benutzername oder eine Shopdomain ist kein Geheimnis, und im
    Fehlerfall muss man sehen koennen, mit welchem Konto es versucht wurde.

    Ein Zugang je Domain. Mehrere Systeme an einer Domain kommen in der
    Praxis nicht vor, und die Eindeutigkeit erspart die Frage, welcher
    genommen wird.
    """
    __tablename__ = "zugang"
    __table_args__ = (UniqueConstraint("domain_id", name="uq_zugang_domain"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    domain_id: Mapped[int] = mapped_column(
        ForeignKey("domain.id", ondelete="CASCADE"))
    # wordpress_app | wordpress_passwort | shopify
    art: Mapped[str] = mapped_column(String(30))
    benutzer: Mapped[str] = mapped_column(String(255))
    geheim_chiffre: Mapped[str] = mapped_column(Text)
    angelegt_am: Mapped[datetime] = mapped_column(DateTime, default=_jetzt)
    geaendert_am: Mapped[datetime] = mapped_column(DateTime, default=_jetzt)
    # Ergebnis des letzten Anmeldeversuchs beim Scan – damit der Kunde sieht,
    # dass sein Zugang nicht mehr funktioniert, bevor der Bericht leer bleibt.
    zuletzt_geprueft_am: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True)
    letzter_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    letzte_meldung: Mapped[str | None] = mapped_column(String(255), nullable=True)

    domain: Mapped["Domain"] = relationship(back_populates="zugaenge")


class Guthaben(Basis):
    """Bezahlte Prüfungen für eine Domain.

    Das Guthaben hängt an der Domain und nicht an einer Person: Geprüft wird
    eine Website, bezahlt wird für deren Prüfung, und die Adresse des
    Absenders muss ohnehin zur Domain gehören. Wer zwei Domains prüfen
    lassen will, zahlt zweimal – das ist die Entscheidung vom 2026-08-22.

    `verbleibend` ist der Zählerstand, `gekauft_gesamt` die Historie. Zwei
    Felder, weil sich aus dem Zählerstand allein nicht mehr ablesen lässt,
    ob jemand einmal oder fünfmal gekauft hat.
    """
    __tablename__ = "guthaben"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    domain_name: Mapped[str] = mapped_column(String(253), unique=True)
    verbleibend: Mapped[int] = mapped_column(Integer, default=0)
    gekauft_gesamt: Mapped[int] = mapped_column(Integer, default=0)
    angelegt_am: Mapped[datetime] = mapped_column(DateTime, default=_jetzt)
    geaendert_am: Mapped[datetime] = mapped_column(DateTime, default=_jetzt)


class Zahlung(Basis):
    """Eine Bestellung bei PayPal – angelegt, bezahlt oder verfallen.

    Die Zeile entsteht **vor** der Weiterleitung zu PayPal, nicht erst bei
    der Rückkehr: Sonst gäbe es keinen Anker, an dem sich eine Zahlung
    wiederfinden liesse, deren Käufer den Rücksprung abgebrochen hat. Der
    Webhook findet sie über `order_id`.

    `status` geht nur vorwärts: angelegt → bezahlt. Die Gutschrift hängt am
    Übergang und passiert genau einmal – Rücksprung und Webhook treffen
    beide ein, und zweimal fünf Prüfungen wären ein Geschenk.
    """
    __tablename__ = "zahlung"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    order_id: Mapped[str] = mapped_column(String(64), unique=True)
    domain_name: Mapped[str] = mapped_column(String(253))
    empfaenger: Mapped[str | None] = mapped_column(String(254), nullable=True)
    betrag_cent: Mapped[int] = mapped_column(Integer)
    waehrung: Mapped[str] = mapped_column(String(3), default="EUR")
    pruefungen: Mapped[int] = mapped_column(Integer, default=0)
    # angelegt | bezahlt | abgebrochen
    status: Mapped[str] = mapped_column(String(20), default="angelegt")
    capture_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    angelegt_am: Mapped[datetime] = mapped_column(DateTime, default=_jetzt)
    bezahlt_am: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Auftrag(Basis):
    """Ein wartender oder laufender Prüfauftrag.

    In der Tabelle statt im Arbeitsspeicher, damit ein Neustart keine
    Aufträge verliert – auf diesem Hosting startet nichts von selbst neu.
    """
    __tablename__ = "auftrag"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    domain_name: Mapped[str] = mapped_column(String(253))
    empfaenger: Mapped[str] = mapped_column(String(254))
    konto_id: Mapped[int | None] = mapped_column(
        ForeignKey("konto.id", ondelete="SET NULL"), nullable=True)
    # unbestaetigt (Formular, wartet auf den Klick im Postfach) | wartend |
    # laeuft | fertig | fehlgeschlagen | zurueckgehalten | verworfen
    status: Mapped[str] = mapped_column(String(20), default="wartend")
    # SHA-256 des Bestaetigungstokens (Double-Opt-in des Formulars). Nur
    # solange der Auftrag unbestaetigt ist; danach NULL.
    bestaetigung_hash: Mapped[str | None] = mapped_column(String(64),
                                                          nullable=True,
                                                          index=True)
    # formular | portal | plan – steht im Protokoll und entscheidet, ob bei
    # unveraendertem Ergebnis ueberhaupt eine Mail rausgeht.
    art: Mapped[str] = mapped_column(String(20), default="formular")
    # Wer den Auftrag abgeholt hat. Zwei gleichzeitige Laeufe der Bereinigung
    # duerfen nicht denselben Auftrag zweimal ausfuehren.
    bearbeiter: Mapped[str | None] = mapped_column(String(64), nullable=True)
    versuche: Mapped[int] = mapped_column(Integer, default=0)
    # Wurde fuer diesen Auftrag eine bezahlte Pruefung verbraucht? Nur dann
    # gibt es sie bei einem Fehlschlag zurueck. Ohne die Spalte waere beim
    # Scheitern nicht mehr zu unterscheiden, ob jemand dafuer gezahlt hat.
    bezahlt: Mapped[bool] = mapped_column(Boolean, default=False)
    fehler: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Berichtsmodus, Module und Scope-Antworten aus dem Formular (JSON).
    # NULL heißt: Standard.
    optionen: Mapped[str | None] = mapped_column(Text, nullable=True)
    angelegt_am: Mapped[datetime] = mapped_column(DateTime, default=_jetzt)
    gestartet_am: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    beendet_am: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Lauf(Basis):
    """Ein abgeschlossener Prüflauf – der Verlaufseintrag zur Ergebnisdatei."""
    __tablename__ = "lauf"
    __table_args__ = (
        Index("ix_lauf_domain_zeit", "domain_name", "zeitpunkt"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    lauf_id: Mapped[str] = mapped_column(String(40), unique=True)
    domain_name: Mapped[str] = mapped_column(String(253))
    konto_id: Mapped[int | None] = mapped_column(
        ForeignKey("konto.id", ondelete="SET NULL"), nullable=True)
    empfaenger: Mapped[str | None] = mapped_column(String(254), nullable=True)
    zeitpunkt: Mapped[datetime] = mapped_column(DateTime, default=_jetzt)
    punkte: Mapped[int | None] = mapped_column(Integer, nullable=True)
    note: Mapped[str | None] = mapped_column(String(2), nullable=True)
    urteil: Mapped[str | None] = mapped_column(String(20), nullable=True)
    befunde: Mapped[int | None] = mapped_column(Integer, nullable=True)
    blocker: Mapped[int] = mapped_column(Integer, default=0)
    hoch: Mapped[int] = mapped_column(Integer, default=0)
    mittel: Mapped[int] = mapped_column(Integer, default=0)
    niedrig: Mapped[int] = mapped_column(Integer, default=0)
    # Relativer Pfad zur Ergebnisdatei, damit ein Umzug des Datenordners
    # keine Zeile anfassen muss.
    ergebnis_pfad: Mapped[str] = mapped_column(String(255))

    @property
    def loeschen_ab(self) -> datetime:
        return self.zeitpunkt + timedelta(days=AUFBEWAHRUNG_MONATE * 30)


_engine = None
_Sitzungsfabrik = None


def engine():
    global _engine
    if _engine is None:
        url = _url()
        if url is None:
            raise RuntimeError("Keine Datenbank konfiguriert (DB_HOST, DB_NAME, "
                               "DB_USER, DB_PASSWORD)")
        # pool_pre_ping: Der Dienst laeuft lange und still; MySQL wirft
        # Verbindungen nach einer Weile weg. Ohne den Test scheitert der
        # erste Zugriff nach einer Pause.
        _engine = create_engine(url, pool_pre_ping=True, pool_recycle=1800,
                                future=True, connect_args=_tls_argumente())
    return _engine


def sitzung():
    """Eine Datenbanksitzung als Kontextmanager."""
    global _Sitzungsfabrik
    if _Sitzungsfabrik is None:
        _Sitzungsfabrik = sessionmaker(bind=engine(), future=True,
                                       expire_on_commit=False)
    return _Sitzungsfabrik()


def anlegen() -> None:
    """Legt fehlende Tabellen an – für den ersten Start und für Tests.

    Der reguläre Weg sind die Migrationen unter migrationen/.
    """
    Basis.metadata.create_all(engine())
