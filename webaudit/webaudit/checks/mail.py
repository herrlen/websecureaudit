"""E-Mail-Zustellbarkeit und Schutz vor Absenderfälschung (SPF, DKIM, DMARC).

Ohne DMARC kann jeder Mails im Namen der Domain verschicken – Rechnungen,
Passwort-Rücksetzungen, Zahlungsaufforderungen an die eigenen Kunden. Das
ist der billigste Angriff auf eine Marke, den es gibt, und die Abwehr sind
drei DNS-Einträge.

Zur Ehrlichkeit bei DKIM: Selektoren sind frei wählbar und stehen nirgends
im DNS zum Auflisten. Wir probieren die verbreiteten durch. Findet sich
keiner, heißt das **nicht** „kein DKIM" – es heißt „nicht feststellbar".
Alles andere wäre eine Behauptung über etwas, das wir nicht gesehen haben.
"""
from __future__ import annotations

import re
import urllib.parse as up

from ..context import Context
from ..models import Category, Finding, Severity

C = Category.SECURITY

# Verbreitete DKIM-Selektoren grosser Versender und Hoster. Die Liste ist
# bewusst kurz: Jeder Eintrag ist eine DNS-Abfrage, und Vollstaendigkeit ist
# hier ohnehin nicht zu erreichen.
SELEKTOREN = [
    "default", "mail", "dkim", "s1", "s2", "k1", "k2",
    "google", "selector1", "selector2",       # Google Workspace, Microsoft 365
    "mandrill", "sendgrid", "mailjet", "sm",  # Versanddienste
    "everlytickey1", "dkim1",
]

# SPF erlaubt hoechstens zehn DNS-Abfragen. Wer darueber liegt, dessen SPF
# wird von der Gegenstelle als "permerror" verworfen – die Auswertung bricht
# ab, und der Schutz ist weg, ohne dass es irgendwo auffaellt.
SPF_LOOKUPS = ("include:", "a:", "mx:", "ptr:", "exists:", "redirect=")


def _host(ctx: Context) -> str:
    return up.urlparse(ctx.base).hostname or ""


def _txt(name: str) -> list[str]:
    """TXT-Einträge eines Namens. Leere Liste heißt „nichts gefunden"."""
    try:
        import dns.resolver
    except ImportError:
        return []
    try:
        antwort = dns.resolver.resolve(name, "TXT", lifetime=6.0)
    except Exception:  # noqa: BLE001 - jede DNS-Stoerung heisst hier „nicht da"
        return []
    # Ein TXT-Eintrag kann in mehrere Zeichenketten zerfallen; DNS liefert sie
    # getrennt, gemeint ist die Verkettung.
    return ["".join(t.decode("utf-8", "replace") for t in e.strings)
            for e in antwort]


def _hat_eintrag(name: str, typ: str) -> bool:
    try:
        import dns.resolver
    except ImportError:
        return False
    try:
        dns.resolver.resolve(name, typ, lifetime=6.0)
        return True
    except Exception:  # noqa: BLE001
        return False


def _dns_verfuegbar() -> bool:
    try:
        import dns.resolver  # noqa: F401
        return True
    except ImportError:
        return False


# ------------------------------------------------------------------ SPF
def _spf(domain: str) -> list[Finding]:
    eintraege = [t for t in _txt(domain) if t.lower().startswith("v=spf1")]

    if not eintraege:
        return [Finding(
            id="mail.spf.missing", category=C, severity=Severity.MEDIUM,
            title="Kein SPF-Eintrag",
            summary="Ohne SPF gibt es keine Angabe darüber, welche Server im "
                    "Namen dieser Domain Mails verschicken dürfen. Empfänger "
                    "haben damit kein Kriterium, gefälschte Absender zu "
                    "erkennen.",
            evidence=[f"TXT {domain}: kein Eintrag mit v=spf1"],
            recommendation="TXT-Eintrag anlegen, der die eigenen Versandwege "
                           "aufzählt und mit -all endet, z. B. "
                           "\"v=spf1 include:_spf.example.net -all\".",
            effort_hours=(0.5, 2.0), tags=["dns", "email"],
            frameworks=["NIS2"], claude_fixable=False,
            manual_check="Vor dem Scharfschalten prüfen, über welche Dienste "
                         "tatsächlich Mail verschickt wird (Hoster, Newsletter, "
                         "Shop, CRM) – ein zu enges SPF verwirft eigene Mails.",
            references=["https://www.rfc-editor.org/rfc/rfc7208"])]

    if len(eintraege) > 1:
        return [Finding(
            id="mail.spf.mehrfach", category=C, severity=Severity.HIGH,
            title=f"{len(eintraege)} SPF-Einträge – SPF ist damit unwirksam",
            werte={"anzahl": len(eintraege)},
            summary="Mehr als ein v=spf1-Eintrag ist nach RFC 7208 ein "
                    "permerror. Auswertende Server verwerfen dann die gesamte "
                    "SPF-Prüfung, der Schutz fällt aus.",
            evidence=eintraege,
            recommendation="Die Einträge zu einem einzigen zusammenführen; "
                           "mehrere Versanddienste über include: aufnehmen.",
            effort_hours=(0.5, 2.0), tags=["dns", "email"], frameworks=["NIS2"],
            references=["https://www.rfc-editor.org/rfc/rfc7208#section-4.5"])]

    spf = eintraege[0]
    out: list[Finding] = []
    lookups = sum(spf.lower().count(m) for m in SPF_LOOKUPS)

    schluss = re.search(r"([-~?+])all\b", spf)
    zeichen = schluss.group(1) if schluss else None
    if zeichen in ("+", None):
        out.append(Finding(
            id="mail.spf.offen", category=C, severity=Severity.HIGH,
            title="SPF endet nicht mit -all oder ~all",
            summary="Ohne abschließendes -all (ablehnen) oder ~all (als "
                    "verdächtig markieren) erlaubt der Eintrag im Ergebnis "
                    "jeden Absender. Er sieht aus wie Schutz und ist keiner."
                    if zeichen is None else
                    "+all erlaubt ausdrücklich jedem Server, im Namen dieser "
                    "Domain zu versenden.",
            werte={"variante": "fehlt" if zeichen is None else "plus"},
            evidence=[f"TXT {domain}: {spf}"],
            recommendation="Eintrag mit -all abschließen, nach einer "
                           "Übergangszeit mit ~all und ausgewerteten "
                           "DMARC-Berichten.",
            effort_hours=(0.5, 1.0), tags=["dns", "email"], frameworks=["NIS2"]))
    else:
        out.append(Finding(
            id="mail.spf.ok", category=C, severity=Severity.OK,
            title=f"SPF vorhanden und endet mit {zeichen}all",
            werte={"zeichen": zeichen},
            summary="Die zugelassenen Versandwege sind benannt.",
            evidence=[f"TXT {domain}: {spf}"], effort_hours=(0, 0),
            tags=["dns", "email"]))

    if lookups > 10:
        out.append(Finding(
            id="mail.spf.lookups", category=C, severity=Severity.MEDIUM,
            title=f"SPF überschreitet das DNS-Abfragelimit ({lookups} von 10)",
            werte={"anzahl": lookups},
            summary="RFC 7208 erlaubt höchstens zehn Abfragen. Darüber "
                    "verwerfen Empfänger die Prüfung als permerror – der "
                    "Eintrag steht da, wirkt aber nicht mehr.",
            evidence=[f"TXT {domain}: {spf}",
                      f"gezählte Mechanismen mit DNS-Abfrage: {lookups}"],
            recommendation="Nicht mehr genutzte include: entfernen, mehrere "
                           "Dienste über einen gemeinsamen Eintrag bündeln "
                           "oder auf feste ip4:/ip6: umstellen.",
            effort_hours=(1.0, 4.0), tags=["dns", "email"],
            references=["https://www.rfc-editor.org/rfc/rfc7208#section-4.6.4"]))
    return out


# ------------------------------------------------------------------ DMARC
def _dmarc(domain: str) -> list[Finding]:
    eintraege = [t for t in _txt(f"_dmarc.{domain}")
                 if t.lower().startswith("v=dmarc1")]
    if not eintraege:
        return [Finding(
            id="mail.dmarc.missing", category=C, severity=Severity.HIGH,
            title="Kein DMARC-Eintrag",
            summary="DMARC sagt dem Empfänger, was mit Mails geschehen soll, "
                    "die SPF und DKIM nicht bestehen. Ohne den Eintrag bleibt "
                    "die Entscheidung jedem Anbieter selbst überlassen – in "
                    "der Regel: zustellen. Damit kann jeder in Ihrem Namen "
                    "Rechnungen und Passwortmails verschicken.",
            evidence=[f"TXT _dmarc.{domain}: kein Eintrag"],
            recommendation="Mit \"v=DMARC1; p=none; rua=mailto:…\" beginnen, "
                           "die Berichte einige Wochen auswerten und dann auf "
                           "p=quarantine und p=reject hochziehen.",
            effort_hours=(1.0, 6.0), tags=["dns", "email"], frameworks=["NIS2"],
            manual_check="Der Weg zu p=reject führt über die Auswertung der "
                         "rua-Berichte. Direkt auf reject zu springen kann "
                         "eigene Mailwege abschneiden.",
            references=["https://www.rfc-editor.org/rfc/rfc7489"])]

    dmarc = eintraege[0]
    politik = re.search(r"\bp\s*=\s*(none|quarantine|reject)", dmarc, re.I)
    wert = (politik.group(1).lower() if politik else "none")
    hat_rua = "rua=" in dmarc.lower()

    if wert == "reject":
        sev, titel = Severity.OK, "DMARC aktiv mit p=reject"
    elif wert == "quarantine":
        sev, titel = Severity.LOW, "DMARC aktiv, aber nur mit p=quarantine"
    elif hat_rua:
        sev, titel = Severity.MEDIUM, "DMARC steht auf p=none – es wirkt nur beobachtend"
    else:
        # Bis 1.19 stand hier „sammelt nur Berichte“ – ohne rua sammelt der
        # Eintrag nicht einmal das (charcoal24, 09.10.2026).
        wert = "none_ohne_rua"
        sev, titel = Severity.MEDIUM, "DMARC steht auf p=none ohne Berichtsadresse"

    out = [Finding(
        id="mail.dmarc", category=C, severity=sev, title=titel,
        werte={"variante": wert},
        summary={"reject": "Gefälschte Mails werden abgewiesen.",
                 "quarantine": "Gefälschte Mails landen im Spam-Ordner, werden "
                               "aber zugestellt. Der Schritt auf p=reject fehlt "
                               "noch.",
                 "none": "p=none weist nichts ab und sortiert nichts aus. Der "
                         "Eintrag sammelt nur Berichte – als Zwischenschritt "
                         "richtig, als Dauerzustand wirkungslos.",
                 "none_ohne_rua": "p=none ohne rua: weder Schutz noch "
                                  "Berichte. Der Eintrag weist keine "
                                  "gefälschte Mail ab, und weil keine "
                                  "Berichtsadresse hinterlegt ist, kommen auch "
                                  "keine Auswertungen an. Er ist damit "
                                  "wirkungslos."}[wert],
        evidence=[f"TXT _dmarc.{domain}: {dmarc}"],
        recommendation="" if sev is Severity.OK else
                       ("rua=mailto:… ergänzen, die Berichte zwei bis vier "
                        "Wochen auswerten, dann auf p=quarantine und "
                        "p=reject gehen." if wert == "none_ohne_rua" else
                        "Nach Auswertung der Berichte auf die nächste Stufe "
                        "gehen: none → quarantine → reject."),
        effort_hours=(0, 0) if sev is Severity.OK else (1.0, 4.0),
        tags=["dns", "email"], frameworks=["NIS2"])]

    if not hat_rua:
        out.append(Finding(
            id="mail.dmarc.rua", category=C, severity=Severity.LOW,
            title="DMARC ohne Berichtsadresse (rua)",
            summary="Ohne rua kommen keine Auswertungen an. Damit lässt sich "
                    "nicht feststellen, wer im Namen der Domain versendet – "
                    "und der Weg zu p=reject ist ein Blindflug.",
            evidence=[f"TXT _dmarc.{domain}: {dmarc}"],
            recommendation="rua=mailto:dmarc@… ergänzen und die Berichte "
                           "auswerten.",
            effort_hours=(0.5, 1.0), tags=["dns", "email"]))
    return out


# ------------------------------------------------------------------ DKIM
def _dkim(domain: str) -> list[Finding]:
    gefunden = []
    for selektor in SELEKTOREN:
        for wert in _txt(f"{selektor}._domainkey.{domain}"):
            if "p=" in wert or wert.lower().startswith("v=dkim1"):
                gefunden.append(f"{selektor}._domainkey.{domain}")
                break
        if gefunden:
            break

    if gefunden:
        return [Finding(
            id="mail.dkim.ok", category=C, severity=Severity.OK,
            title="DKIM-Schlüssel gefunden",
            summary="Ausgehende Mails werden signiert; Empfänger können die "
                    "Herkunft prüfen.",
            evidence=gefunden, effort_hours=(0, 0), tags=["dns", "email"])]

    # Bewusst INFO, nicht MEDIUM: Wir haben nur die verbreiteten Selektoren
    # probiert. Ein eigener Selektor bleibt uns verborgen.
    return [Finding(
        id="mail.dkim.unbekannt", category=C, severity=Severity.INFO,
        title="DKIM nicht feststellbar",
        summary="Unter den verbreiteten Selektoren war kein Schlüssel zu "
                "finden. Das ist kein Beweis für fehlendes DKIM: Selektoren "
                "sind frei wählbar und lassen sich im DNS nicht auflisten.",
        evidence=[f"geprüft: {', '.join(SELEKTOREN)} "
                  f"(je ._domainkey.{domain})"],
        recommendation="Im Mailhoster nachsehen, ob DKIM aktiv ist, und den "
                       "Selektor notieren.",
        effort_hours=(0, 0), tags=["dns", "email"], automated=False,
        manual_check="Selektor beim Mailanbieter erfragen und den TXT-Eintrag "
                     "gegenprüfen.")]


def run(ctx: Context) -> list[Finding]:
    domain = _host(ctx)
    if not domain:
        return []
    if not _dns_verfuegbar():
        return [Finding(
            id="mail.dns.fehlt", category=C, severity=Severity.INFO,
            title="E-Mail-Prüfung übersprungen",
            summary="Für SPF, DKIM und DMARC wird DNS-Zugriff benötigt "
                    "(dnspython ist nicht installiert).",
            effort_hours=(0, 0), tags=["dns", "email"], automated=False)]

    # Eine nackte IP kann keine Mailrichtlinie tragen – es gibt keine Zone,
    # in der SPF oder DMARC stehen koennte. Betrifft Scans gegen Staging und
    # gegen die eigenen Tests.
    try:
        import ipaddress
        ipaddress.ip_address(domain.strip("[]"))
        return []
    except ValueError:
        pass

    # www. wegnehmen: Mail haengt an der Hauptdomain, nicht am Webhost.
    if domain.startswith("www."):
        domain = domain[4:]

    out = _spf(domain) + _dkim(domain) + _dmarc(domain)

    if not _hat_eintrag(domain, "MX"):
        out.append(Finding(
            id="mail.mx.fehlt", category=C, severity=Severity.INFO,
            title="Kein MX-Eintrag – die Domain empfängt keine Mail",
            summary="Das ist in Ordnung, wenn hier bewusst keine Postfächer "
                    "liegen. SPF und DMARC bleiben trotzdem nötig: Sie "
                    "verhindern, dass jemand im Namen der Domain *versendet*.",
            evidence=[f"MX {domain}: kein Eintrag"], effort_hours=(0, 0),
            tags=["dns", "email"]))
    return out
