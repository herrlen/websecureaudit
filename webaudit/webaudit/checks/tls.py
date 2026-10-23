"""Punkt 1: TLS-/Zertifikatsprüfung (passiv, nur Handshake)."""
from __future__ import annotations

import datetime as dt
import socket
import ssl
import urllib.parse as urlparse

from ..context import Context
from ..http import ZielNichtErlaubt, aufloesen
from ..models import Category, Finding, Severity

C = Category.SECURITY

WEAK_PROTOCOLS = {"SSLv2", "SSLv3", "TLSv1", "TLSv1.1"}


def _verbinden(host: str, port: int, timeout: float,
               nur_oeffentlich: bool) -> socket.socket:
    """Öffnet den Socket – mit nur_oeffentlich an die geprüfte Adresse.

    Dieselbe Regel wie im HTTP-Client: Port 443, jede aufgelöste Adresse
    öffentlich, und verbunden wird genau mit der geprüften IP, damit ein
    zweiter DNS-Abruf nicht woanders hinführt. SNI bleibt der Hostname.
    """
    if not nur_oeffentlich:
        return socket.create_connection((host, port), timeout=timeout)
    if port != 443:
        raise ZielNichtErlaubt(f"Port nicht erlaubt: {port}")
    ip = aufloesen(host, port)[0]
    return socket.create_connection((ip, port), timeout=timeout)


def _cert_info(host: str, port: int = 443, timeout: float = 8.0,
               verify: bool = True, nur_oeffentlich: bool = False) -> dict:
    ctx = ssl.create_default_context()
    ctx.check_hostname = verify
    ctx.verify_mode = ssl.CERT_REQUIRED if verify else ssl.CERT_NONE
    info: dict = {}
    with _verbinden(host, port, timeout, nur_oeffentlich) as sock:
        with ctx.wrap_socket(sock, server_hostname=host) as ssock:
            info["cert"] = ssock.getpeercert()
            info["protocol"] = ssock.version()
            info["cipher"] = ssock.cipher()
    return info


def _jetzt() -> dt.datetime:
    """Bezugszeit für die Restlaufzeit – die Wiedergabe setzt die Aufnahmezeit."""
    return dt.datetime.now(dt.timezone.utc)


def _legacy_protocol_supported(host: str, port: int, proto: int,
                               nur_oeffentlich: bool = False) -> bool:
    try:
        ctx = ssl.SSLContext(proto)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        with _verbinden(host, port, 6, nur_oeffentlich) as sock:
            with ctx.wrap_socket(sock, server_hostname=host):
                return True
    except Exception:
        return False


def run(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    parsed = urlparse.urlparse(ctx.home.final_url or ctx.base)
    if parsed.scheme != "https":
        return out
    host = parsed.hostname or ""
    port = parsed.port or 443

    verify = ctx.config.verify_tls
    if not verify:
        out.append(Finding(
            id="sec.tls.verification_off", category=C, severity=Severity.INFO,
            title="Zertifikatsprüfung für diesen Scan deaktiviert",
            summary="Der Scan lief mit --insecure. Aussagen zur Gültigkeit der "
                    "Zertifikatskette sind deshalb nicht belastbar.",
            effort_hours=(0, 0)))
    try:
        info = _cert_info(host, port, verify=verify,
                          nur_oeffentlich=ctx.config.nur_oeffentliche_ziele)
    except ssl.SSLCertVerificationError as exc:
        return [Finding(
            id="sec.tls.invalid_cert", category=C, severity=Severity.CRITICAL,
            title="TLS-Zertifikat ist ungültig",
            summary="Browser zeigen eine Sicherheitswarnung – Vertrauens- und "
                    "Conversion-Killer, für Shops geschäftskritisch.",
            evidence=[str(exc)],
            recommendation="Zertifikatskette und Hostnamen prüfen, Zertifikat "
                           "neu ausstellen (z.B. Let's Encrypt mit Auto-Renewal).",
            effort_hours=(1.0, 4.0), tags=["devops"], claude_fixable=True,
            fix_prompt="Analysiere und repariere die TLS-Zertifikatskonfiguration "
                       "(Kette, SAN-Einträge, Auto-Renewal).",
        )]
    except Exception as exc:
        return [Finding(
            id="sec.tls.unreachable", category=C, severity=Severity.INFO,
            title="TLS-Prüfung nicht möglich",
            werte={"host": host, "port": port},
        summary=f"Verbindung zu {host}:{port} fehlgeschlagen.",
            evidence=[str(exc)], effort_hours=(0, 0))]

    cert = info.get("cert") or {}
    protocol = info.get("protocol") or "?"
    cipher = info.get("cipher") or ("?", "?", 0)

    # Ablaufdatum
    not_after = cert.get("notAfter")
    if not_after:
        try:
            expires = dt.datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z").replace(
                tzinfo=dt.timezone.utc)
            days = (expires - _jetzt()).days
            # Die Variante steht neben dem Titel, damit die englische
            # Fassung dieselbe Unterscheidung treffen kann.
            if days < 0:
                sev, title = Severity.CRITICAL, "TLS-Zertifikat ist abgelaufen"
                stufe = "abgelaufen"
            elif days < 14:
                sev, title = Severity.HIGH, "TLS-Zertifikat läuft in Kürze ab"
                stufe = "kuerze"
            elif days < 30:
                sev, title = Severity.MEDIUM, "TLS-Zertifikat läuft bald ab"
                stufe = "bald"
            else:
                sev, title = Severity.OK, "TLS-Zertifikat gültig"
                stufe = "ok"
            out.append(Finding(
                id="sec.tls.expiry", category=C, severity=sev, title=title,
                werte={"tage": days, "bis": not_after, "variante": stufe},
                summary=f"Restlaufzeit: {days} Tage (gültig bis {not_after}).",
                evidence=[f"Aussteller: {_issuer(cert)}", f"Gültig bis: {not_after}"],
                recommendation=("Automatische Erneuerung (certbot/ACME) einrichten "
                                "und Monitoring auf Restlaufzeit < 21 Tage.")
                if sev is not Severity.OK else "",
                effort_hours=(0.5, 3.0) if sev is not Severity.OK else (0, 0),
                tags=["devops"], claude_fixable=sev is not Severity.OK,
                fix_prompt="Richte automatische Zertifikatserneuerung inkl. "
                           "Ablauf-Monitoring ein.",
            ))
        except Exception:
            pass

    # Protokollversion
    if protocol in WEAK_PROTOCOLS:
        out.append(Finding(
            id="sec.tls.weak_protocol", category=C, severity=Severity.HIGH,
            title=f"Veraltetes TLS-Protokoll ({protocol})",
            werte={"protokoll": protocol},
            summary="Alte TLS-Versionen gelten als unsicher und werden von "
                    "PCI-DSS nicht mehr akzeptiert.",
            evidence=[f"Ausgehandelt: {protocol}"],
            recommendation="Nur TLS 1.2 und 1.3 zulassen.",
            effort_hours=(0.5, 2.0), tags=["devops"], claude_fixable=True,
            fix_prompt="Deaktiviere TLS < 1.2 in der Serverkonfiguration.",
        ))
    else:
        out.append(Finding(
            id="sec.tls.protocol", category=C, severity=Severity.OK,
            title=f"TLS-Protokoll aktuell ({protocol})",
        werte={"protokoll": protocol, "cipher": cipher[0], "bits": cipher[2]},
            summary=f"Cipher: {cipher[0]} ({cipher[2]} Bit)",
            evidence=[f"{protocol} / {cipher[0]}"], effort_hours=(0, 0)))

    # Legacy-Protokolle aktiv?
    legacy = []
    for name, const in (("TLSv1.0", getattr(ssl, "PROTOCOL_TLSv1", None)),
                        ("TLSv1.1", getattr(ssl, "PROTOCOL_TLSv1_1", None))):
        if const and _legacy_protocol_supported(
                host, port, const, ctx.config.nur_oeffentliche_ziele):
            legacy.append(name)
    if legacy:
        out.append(Finding(
            id="sec.tls.legacy_enabled", category=C, severity=Severity.MEDIUM,
            title="Veraltete TLS-Versionen sind weiterhin aktiviert",
            werte={"versionen": ", ".join(legacy)},
            summary="Der Server akzeptiert " + ", ".join(legacy) +
                    " – Downgrade-Angriffe und Compliance-Verstoß (PCI-DSS).",
            evidence=legacy,
            recommendation="In nginx/Apache nur `TLSv1.2 TLSv1.3` erlauben.",
            effort_hours=(0.5, 2.0), tags=["devops"], claude_fixable=True,
            fix_prompt="Schalte TLS 1.0/1.1 serverseitig ab und teste mit "
                       "openssl s_client nach.",
        ))
    return out


def _issuer(cert: dict) -> str:
    try:
        parts = dict(x[0] for x in cert.get("issuer", []))
        return parts.get("organizationName") or parts.get("commonName") or "?"
    except Exception:
        return "?"
