# Sicherheitsstatus – webaudit

**100/100 · Note A – Sehr gut**

53 Dateien geprüft · ⛔ 0 kritisch · 🟠 0 hoch · 🟡 0 mittel · 🔵 0 niedrig

Keine Regelverstöße gefunden.

## Manuell zu bestätigen

| ID | Regel | Beschreibung |
|---|---|---|
| WS-M01 | Zugänge mit MFA | Hosting, Domainverwaltung, Git, CI, Shop-Backend und Zahlungsanbieter sind mit phishingresistenter MFA (Passkey) geschützt; kein geteiltes Admin-Konto. |
| WS-M02 | Getestetes Backup | Dateien und Datenbank werden automatisch gesichert, liegen getrennt vom Produktivsystem – und die Wiederherstellung wurde mindestens einmal tatsächlich durchgeführt. |
| WS-M03 | Staging vor Produktion | Kein Update und kein Deployment geht ohne vorherigen Test auf einer produktionsähnlichen Umgebung live. |
| WS-M04 | Update-Zyklus | Fester Termin pro Monat für Core-, Plugin-, Theme- und Paket-Updates; Sicherheitsupdates innerhalb von 72 Stunden. |
| WS-M05 | Least Privilege | Jeder Zugang hat die kleinstmögliche Rolle. Ausgeschiedene Konten werden am Austrittstag entzogen, nicht 'demnächst'. |
| WS-M06 | Rollback-Plan | Für jedes Release ist vorher schriftlich festgelegt, wie es zurückgenommen wird und wer das entscheidet. |
| WS-M07 | Auftragsverarbeitung | Für jeden eingebundenen Dienst existiert ein AV-Vertrag; die Liste ist mit der Datenschutzerklärung identisch. |
| WS-M08 | Meldeprozess | Wer wird bei einem Vorfall wann informiert? 72-Stunden-Frist der DSGVO ist eingeplant, Kontaktwege sind dokumentiert. |
