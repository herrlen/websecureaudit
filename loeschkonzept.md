# Lösch- und Aufbewahrungskonzept

Internes Dokument. Es hält fest, was wann verschwindet, wer es auslöst und wo
das im Code steht. Ergänzt das
[Verzeichnis von Verarbeitungstätigkeiten](verarbeitungsverzeichnis.md).

Stand: 2026-10-18

## Grundsatz

Gelöscht wird automatisch, nicht auf Zuruf. Eine Frist, die jemand von Hand
durchsetzen muss, ist keine Frist. Jede Zeile unten hat entweder einen
Auftrag, der sie durchsetzt, oder einen Knopf, den der Nutzer selbst drückt.

## Fristen

| Daten | Frist | Durchgesetzt durch | Fundstelle |
|---|---|---|---|
| Prüfläufe und Ergebnisdateien | 24 Monate ab Lauf | Täglicher Auftrag 3:23 Uhr | `AUFBEWAHRUNG_MONATE` in [datenbank.py](datenbank.py), `bereinigen()` in [speicher.py](speicher.py) |
| Formularanfrage, nie bestätigt (auch „verworfen“) | 48 Stunden | Täglicher Auftrag | `unbestaetigte_entfernen()` in [auftraege.py](auftraege.py) |
| Formularanfrage, bestätigt (`fertig`, `fehlgeschlagen`) | **Keine Frist** – Löschung auf Anfrage | – | offener Punkt unten |
| Sitzung | 30 Tage | Ablauf beim nächsten Zugriff, Bereinigung | `SITZUNG_GUELTIG_TAGE` in [portal/anmeldung.py](portal/anmeldung.py) |
| Bestätigungslink Registrierung | 24 Stunden, Einmalgebrauch | Ablaufprüfung beim Einlösen | `BESTAETIGUNG_GUELTIG_STUNDEN` |
| Link „Passwort vergessen“ | 60 Minuten, Einmalgebrauch | Ablaufprüfung beim Einlösen | `PASSWORT_LINK_GUELTIG_MINUTEN` |
| Sperre nach Fehlversuchen | 15 Minuten | Zeitvergleich bei der Anmeldung | `SPERRE_MINUTEN` |
| IP-Adresse der Missbrauchsgrenze | 1 Stunde | Nur im Arbeitsspeicher, kein Datenträger | [app.py](app.py) |
| Konto | Bis zur Löschung durch den Nutzer | Knopf auf der Kontoseite | `konto_loeschen()` in [portal/anmeldung.py](portal/anmeldung.py) |
| Hinterlegter Backend-Zugang | Sofort bei Entfernen von Zugang, Domain oder Konto | Knopf, Kaskade | `entfernen()` in [zugaenge.py](zugaenge.py) |
| Domain samt Berichten | Sofort bei Entfernen durch den Nutzer | Knopf | `/domains/<id>/entfernen` |
| Messdaten der Reichweitenmessung | 12 Monate | Matomo-Einstellung `delete_logs_older_than`, täglicher Matomo-Cronjob | [matomo.py](matomo.py), Instanz unter analytics.klatxt.de |

**Keine Frist** haben E-Mails im Postausgang. Sie unterliegen der
Postfachverwaltung, nicht der Anwendung. Das ist eine bewusste Lücke und in der
Datenschutzerklärung so benannt.

## Was beim Löschen des Kontos geschieht

`konto_loeschen()` löscht in einer Transaktion:

1. Die Prüfläufe werden **anonymisiert, nicht gelöscht**: `konto_id` und
   `empfaenger` werden auf NULL gesetzt. Danach hängt ein Lauf an einer Domain
   und an keiner Person mehr. Er verschwindet endgültig mit der 24-Monats-Frist.
2. Das Konto wird gelöscht. Daran hängen per Kaskade: Sitzungen, Anmeldelinks,
   Domains und – über die Domains – die hinterlegten Zugänge.

Die Zugänge hängen ausdrücklich als ORM-Beziehung an der Domain und nicht nur
als `ON DELETE CASCADE` in der Datenbank. Grund: Ob ein lebender Schlüssel zu
einer fremden Installation verschwindet, darf nicht davon abhängen, ob der
Treiber Fremdschlüssel durchsetzt – SQLite tut das standardmäßig nicht.

Wer auch die Berichte los werden will, löscht vorher die Domain. Das steht in
Abschnitt 6 der Datenschutzerklärung.

## Reihenfolge bei der Bereinigung

Erst die Datei, dann die Datenbankzeile. Bleibt eine Datei liegen, fällt das
beim nächsten Lauf auf. Eine Zeile ohne Datei wäre dagegen ein toter Verweis,
der im Portal als Fehler erscheint.

## Prüfung des Konzepts

| Wann | Was |
|---|---|
| Nach jeder Änderung an den Fristen | Dieses Dokument und Abschnitt 6 der Datenschutzerklärung angleichen |
| Vierteljährlich | `python auftraege.py bereinigen --trocken` ausführen und prüfen, ob die Zahl plausibel ist |
| Bei jedem neuen Datenfeld | Zeile in der Tabelle oben ergänzen oder begründen, warum keine Frist nötig ist |

## Offene Punkte

- [ ] Erste scharfe Ausführung der Bereinigung steht noch aus – die ältesten
      Läufe sind vom 2026-08 und damit weit vor der Frist. Der Trockenlauf
      sollte trotzdem einmal bewusst ausgeführt werden.
- [ ] Bestätigte Formularanfragen (`Auftrag`, Domain und Empfänger) haben
      keine Frist. Technisch nötig sind sie nur 24 Stunden (Tageskontingent).
      Vorschlag: mit `unbestaetigte_entfernen` nach einer Frist mitlöschen
      und Abschnitt 3 und 6 der Datenschutzerklärung angleichen.
- [ ] Aufbewahrung von Rechnungen und Belegen für kostenpflichtige Leistungen
      ist hier nicht geregelt, weil es sie noch nicht gibt. Sobald abgerechnet
      wird: 10 Jahre nach § 147 AO, § 257 HGB – als eigene Zeile aufnehmen.
