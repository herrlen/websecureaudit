"""E-Mail-Fassung des Reports: kurze Zusammenfassung zum Versand.

Zwei Ausgaben, immer beide: eine HTML-Mail und die Nur-Text-Alternative.
Die HTML-Mail folgt den Regeln, die E-Mail-Clients erzwingen:

  * Tabellen-Layout statt Flexbox oder Grid – Outlook kennt beides nicht
  * alle Stile inline am Element, kein <style>-Block und keine Klassen
  * keine Webfonts, keine externen Bilder, kein JavaScript
  * feste Breite 600 px, alles darunter fließend
  * Farbe trägt nie allein die Bedeutung: jede Zahl hat ihr Wort daneben
"""
from __future__ import annotations

import html as html_mod
from typing import Any

from ..models import ScanResult, Severity

VERDICT = {
    "PASS": ("#0ca30c", "#e7f6e7", "Freigabe erteilt"),
    "REVIEW_REQUIRED": ("#b8860b", "#fdf3dd", "Freigabe nach Prüfung"),
    "BLOCKED": ("#d03b3b", "#fbeceb", "Freigabe blockiert"),
}
SEV_COLOR = {"blocker": "#d03b3b", "critical": "#d03b3b", "high": "#c2601f",
             "medium": "#8a6100", "low": "#1a4f92", "conditional": "#4a3aa7"}

FONT = ("-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,"
        "'Helvetica Neue',Arial,sans-serif")


def _e(text: Any) -> str:
    return html_mod.escape(str(text))


def _money(v: float) -> str:
    return f"{v:,.0f}".replace(",", ".")


def render_email_html(result: ScanResult, summary: dict, plan: dict,
                      claude: dict, report_url: str = "",
                      absender: str = "") -> str:
    gate = result.gate
    verdict = gate.verdict if gate else "REVIEW_REQUIRED"
    farbe, hintergrund, kurz = VERDICT.get(verdict, VERDICT["REVIEW_REQUIRED"])
    counts = summary["counts"]
    host = result.target.replace("https://", "").replace("http://", "").rstrip("/")
    ziel = result.meta.get("site_name") or host

    top = sorted([f for f in result.issues], key=lambda f: -f.severity.weight)[:5]

    def zeile(label: str, wert: str, farbe_wert: str = "#0b0b0b") -> str:
        return (f'<tr>'
                f'<td style="padding:7px 0;border-bottom:1px solid #eceae4;'
                f'font-size:14px;color:#52514e;">{_e(label)}</td>'
                f'<td style="padding:7px 0;border-bottom:1px solid #eceae4;'
                f'font-size:14px;font-weight:600;text-align:right;'
                f'color:{farbe_wert};white-space:nowrap;">{wert}</td></tr>')

    befund_zeilen = "".join(
        f'<tr><td style="padding:9px 12px;border-bottom:1px solid #eceae4;">'
        f'<span style="display:inline-block;font-size:11px;font-weight:700;'
        f'color:{SEV_COLOR.get(f.severity.key, "#52514e")};text-transform:uppercase;'
        f'letter-spacing:.04em;">{_e(f.severity.label_de)}</span><br>'
        f'<span style="font-size:14px;color:#0b0b0b;">{_e(f.title)}</span><br>'
        f'<span style="font-size:12px;color:#898781;">'
        f'{_e(f.category.label_de)} · {f.effort_hours[0]}–{f.effort_hours[1]} h</span>'
        f'</td></tr>'
        for f in top)

    cta = ""
    if report_url:
        cta = f'''
      <tr><td style="padding:6px 28px 26px;">
        <a href="{_e(report_url)}" style="display:inline-block;background:#1a1a19;
           color:#ffffff;text-decoration:none;font-size:15px;font-weight:600;
           padding:13px 26px;border-radius:8px;">Vollständigen Report öffnen</a>
      </td></tr>'''

    return f"""<!DOCTYPE html>
<html lang="de"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="x-apple-disable-message-reformatting">
<title>Go-Live-Audit {_e(ziel)}</title>
</head>
<body style="margin:0;padding:0;background:#f4f4f1;">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;">
{_e(kurz)}: {counts['blocker']} Blocker, {counts['high']} Befunde mit hoher
Priorität. Gesamtnote {summary['overall']} von 100.
</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"
       style="background:#f4f4f1;padding:24px 12px;">
<tr><td align="center">
  <table role="presentation" width="600" cellpadding="0" cellspacing="0"
         style="width:600px;max-width:100%;background:#ffffff;border-radius:14px;
                overflow:hidden;font-family:{FONT};
                border:1px solid #e3e1da;">

    <tr><td style="padding:26px 28px 6px;">
      <div style="font-size:12px;letter-spacing:.1em;text-transform:uppercase;
                  color:#898781;font-weight:600;">Go-Live-Audit</div>
      <div style="font-size:21px;font-weight:700;color:#0b0b0b;margin-top:4px;">
        {_e(ziel)}</div>
      <div style="font-size:13px;color:#898781;margin-top:2px;">
        {_e(host)} · {_e(result.started_at[:10])} ·
        {result.meta.get('pages_scanned', 0)} Seiten geprüft</div>
    </td></tr>

    <tr><td style="padding:14px 28px 0;">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0"
             style="background:{hintergrund};border-left:4px solid {farbe};
                    border-radius:0 10px 10px 0;">
        <tr><td style="padding:16px 18px;">
          <div style="font-size:12px;font-weight:700;color:{farbe};
                      text-transform:uppercase;letter-spacing:.08em;">
            Freigabeentscheidung</div>
          <div style="font-size:19px;font-weight:700;color:#0b0b0b;margin-top:3px;">
            {_e(gate.label if gate else 'Prüfung erforderlich')}</div>
          <div style="font-size:13.5px;color:#52514e;margin-top:7px;line-height:1.5;">
            {_e(gate.reasons[0] if gate and gate.reasons else '')}</div>
        </td></tr>
      </table>
    </td></tr>

    <tr><td style="padding:22px 28px 4px;">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
        {zeile("Gesamtnote", f"{summary['overall']} / 100 &nbsp;· Note {summary['grade']}")}
        {zeile("Go-Live-Blocker", str(counts['blocker']),
               SEV_COLOR['blocker'] if counts['blocker'] else '#0ca30c')}
        {zeile("Hohe Priorität", str(counts['high']), SEV_COLOR['high'])}
        {zeile("Mittel / Niedrig", f"{counts['medium']} / {counts['low']}")}
        {zeile("Offene Rückfragen", str(len(gate.open_scope) if gate else 0))}
        {zeile("Aufwand gesamt",
               f"{plan['hours']['min']:.0f}–{plan['hours']['max']:.0f} h")}
        {zeile("Kostenindikation",
               f"{_money(plan['cost']['total_min'])}–"
               f"{_money(plan['cost']['total_max'])} {plan['currency']}")}
        {zeile("davon automatisierbar",
               f"{plan['automation']['share']} % ({claude['task_count']} Aufgaben)",
               "#0ca30c")}
      </table>
    </td></tr>

    <tr><td style="padding:24px 28px 6px;">
      <div style="font-size:13px;font-weight:700;color:#0b0b0b;
                  text-transform:uppercase;letter-spacing:.05em;">
        Die fünf dringendsten Punkte</div>
    </td></tr>
    <tr><td style="padding:0 16px 8px;">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0"
             style="border:1px solid #eceae4;border-radius:10px;">
        {befund_zeilen}
      </table>
    </td></tr>
{cta}
    <tr><td style="padding:4px 28px 24px;">
      <div style="font-size:12.5px;color:#898781;line-height:1.55;">
        Alle Prüfungen erfolgten passiv: lesende Anfragen und ein TLS-Handshake.
        Es wurden keine Schwachstellen ausgenutzt und keine Zugangsdaten geraten.
        Aufwands- und Kostenangaben sind Schätzungen zur Budgetplanung und
        ersetzen kein Angebot; rechtliche Einordnungen sind technische
        Indikatoren und ersetzen keine Rechtsberatung.
      </div>
    </td></tr>
  </table>

  <div style="font-family:{FONT};font-size:11.5px;color:#898781;
              margin-top:14px;text-align:center;">
    {_e(absender) if absender else 'Erstellt mit webaudit'}
  </div>
</td></tr>
</table>
</body></html>"""


def render_email_text(result: ScanResult, summary: dict, plan: dict,
                      claude: dict, report_url: str = "") -> str:
    gate = result.gate
    counts = summary["counts"]
    host = result.target.replace("https://", "").replace("http://", "").rstrip("/")
    ziel = result.meta.get("site_name") or host
    top = sorted(result.issues, key=lambda f: -f.severity.weight)[:5]

    zeilen = [
        f"GO-LIVE-AUDIT · {ziel}",
        f"{host} · {result.started_at[:10]} · {result.meta.get('pages_scanned', 0)} Seiten geprüft",
        "=" * 62,
        "",
        f"FREIGABEENTSCHEIDUNG: {gate.verdict if gate else 'REVIEW_REQUIRED'}",
        f"{gate.label if gate else ''}",
        "",
    ]
    if gate:
        zeilen += [f"  - {r}" for r in gate.reasons]
        zeilen.append("")
    zeilen += [
        f"Gesamtnote          {summary['overall']}/100 (Note {summary['grade']})",
        f"Go-Live-Blocker     {counts['blocker']}",
        f"Hohe Priorität      {counts['high']}",
        f"Mittel / Niedrig    {counts['medium']} / {counts['low']}",
        f"Offene Rückfragen   {len(gate.open_scope) if gate else 0}",
        f"Aufwand             {plan['hours']['min']:.0f}-{plan['hours']['max']:.0f} h",
        f"Kostenindikation    {_money(plan['cost']['total_min'])}-"
        f"{_money(plan['cost']['total_max'])} {plan['currency']}",
        f"Automatisierbar     {plan['automation']['share']} % "
        f"({claude['task_count']} Aufgaben)",
        "",
        "DIE FÜNF DRINGENDSTEN PUNKTE",
        "-" * 62,
    ]
    for i, f in enumerate(top, 1):
        zeilen += [f"{i}. [{f.severity.label_de}] {f.title}",
                   f"   {f.category.label_de} · {f.effort_hours[0]}-{f.effort_hours[1]} h"
                   f" · {f.id}"]
    zeilen.append("")
    if report_url:
        zeilen += [f"Vollständiger Report: {report_url}", ""]
    zeilen += [
        "-" * 62,
        "Alle Prüfungen erfolgten passiv (lesende Anfragen, TLS-Handshake).",
        "Es wurden keine Schwachstellen ausgenutzt und keine Zugangsdaten geraten.",
        "Aufwands- und Kostenangaben sind Schätzungen zur Budgetplanung und",
        "ersetzen kein Angebot; rechtliche Einordnungen ersetzen keine",
        "Rechtsberatung.",
    ]
    return "\n".join(zeilen)
