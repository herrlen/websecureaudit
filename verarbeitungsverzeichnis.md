# Verzeichnis von Verarbeitungstätigkeiten

Nach Art. 30 Abs. 1 DSGVO. Internes Dokument – gehört nicht auf die Website,
sondern wird der Aufsichtsbehörde auf Anfrage vorgelegt.

Stand: 2026-10-17 · Bei jeder Änderung an der Verarbeitung fortzuschreiben.

## Verantwortlicher

| | |
|---|---|
| Name | Len Messerschmidt e.K. |
| Inhaber | Len Messerschmidt |
| Handelsregister | Amtsgericht Hamburg, HRA 131627 |
| Anschrift | Norderreihe 21, 22767 Hamburg |
| E-Mail | info@websecureaudit.de |
| Datenschutzbeauftragter | Nicht bestellt – Voraussetzungen des Art. 37 DSGVO und § 38 BDSG liegen nicht vor |
| Zuständige Aufsicht | Der Hamburgische Beauftragte für Datenschutz und Informationsfreiheit, Ludwig-Erhard-Straße 22, 20459 Hamburg |

---

## V1 – Kostenlose Einzelprüfung über das Formular

| | |
|---|---|
| Zweck | Automatisierte Prüfung einer Website und Zustellung des Berichts |
| Betroffene | Personen, die das Formular auf websecureaudit.de absenden |
| Datenkategorien | E-Mail-Adresse, angefragte Domain, IP-Adresse des Absenders |
| Rechtsgrundlage | Art. 6 Abs. 1 lit. a DSGVO (Einwilligung); IP-Adresse: lit. f (Missbrauchsgrenze) |
| Empfänger | Mittwald CM Service GmbH & Co. KG (Hosting, Postfach) – Auftragsverarbeiter |
| Drittland | Die Prüfung ruft die PageSpeed-Insights-Schnittstelle von Google auf und übermittelt dabei die Adresse der zu prüfenden, öffentlich erreichbaren Seite. Keine personenbezogenen Daten der absendenden Person, keine E-Mail-Adresse, keine Besucher-IP. Aktiv seit 2026-08-21 (`PSI_API_KEY` in der `.env` der Verkaufsseite) |
| Löschfrist | Domain und Ergebnis: nach Versand verworfen. IP-Adresse: 1 Stunde, nur im Arbeitsspeicher. E-Mail-Adresse: verbleibt im Postausgang |
| TOM | Siehe Abschnitt „Technische und organisatorische Maßnahmen“ |

## V2 – Kundenkonto im Portal

| | |
|---|---|
| Zweck | Führung eines Kontos, Anmeldung, Verwaltung eigener Domains |
| Betroffene | Registrierte Nutzer des Portals |
| Datenkategorien | E-Mail-Adresse, Benutzername (freiwillig), Passwort-Prüfwert (PBKDF2), Zeitpunkte von Registrierung, Bestätigung und letzter Anmeldung, Anzahl fehlgeschlagener Anmeldeversuche, Sitzungs-Prüfwerte, Einmal-Token-Prüfwerte, Sprache der Oberfläche (de/en) |
| Rechtsgrundlage | Art. 6 Abs. 1 lit. b DSGVO (Vertrag); Fehlversuchszähler und Sperre: lit. f (Kontoschutz) |
| Empfänger | Mittwald (Hosting, Datenbank, Postfach) – Auftragsverarbeiter |
| Drittland | Keines |
| Löschfrist | Bis zur Löschung durch den Nutzer. Sitzung 30 Tage, Bestätigungslink 24 Stunden, Link zum Festlegen/Zurücksetzen des Passworts 60 Minuten (auch automatisch bei einem Anmeldeversuch mit Passwort an einem Konto ohne Passwort; höchstens 3 Mails mit Link pro Stunde und Konto), Sperre 15 Minuten. Auf dem Gerät: Cookie `wsa_sitzung` 30 Tage, Cookie `wsa_sprache` (nur „de“/„en“) 1 Jahr – beide Secure, HttpOnly, SameSite=Lax |
| TOM | Siehe unten |

## V3 – Domains und Domain-Nachweis

| | |
|---|---|
| Zweck | Zuordnung einer Domain zu einem Konto und Nachweis der Berechtigung, bevor wiederholt geprüft wird |
| Betroffene | Registrierte Nutzer |
| Datenkategorien | Domainname, Nachweisverfahren, Nachweiswert (DNS-TXT-Wert oder Dateiname), Zeitpunkt der Bestätigung, Prüfintervall |
| Rechtsgrundlage | Art. 6 Abs. 1 lit. b DSGVO; Nachweispflicht zusätzlich lit. f (Schutz Dritter vor unbefugter Prüfung) |
| Empfänger | Mittwald – Auftragsverarbeiter |
| Drittland | Keines |
| Löschfrist | Bis der Nutzer die Domain oder das Konto löscht |

## V4 – Prüfaufträge und Prüfergebnisse

| | |
|---|---|
| Zweck | Durchführung wiederholter Prüfungen, Verlauf und Vergleich zweier Läufe |
| Betroffene | Registrierte Nutzer; mittelbar Personen, deren Daten auf der geprüften Seite öffentlich stehen (z. B. Kontaktangaben im Impressum) |
| Datenkategorien | Domainname, Empfängeradresse, Zeitpunkt, Note, Zählwerte, vollständiges Ergebnis als Datei |
| Rechtsgrundlage | Art. 6 Abs. 1 lit. b DSGVO |
| Empfänger | Mittwald – Auftragsverarbeiter |
| Drittland | Bei aktivierter PageSpeed-Insights-Schnittstelle wird die Adresse der öffentlich erreichbaren Seite an Google übermittelt. Keine personenbezogenen Daten des Nutzers. Aktiv seit 2026-08-21 (`PSI_API_KEY` in der `.env` der Verkaufsseite) |
| Löschfrist | **24 Monate** ab dem Zeitpunkt des Laufs, danach automatisch durch täglichen Auftrag |

## V5 – Hinterlegte Backend-Zugänge

**Die kritischste Verarbeitung. Hier sind wir Auftragsverarbeiter, nicht
Verantwortlicher.**

| | |
|---|---|
| Rolle | Auftragsverarbeiter nach Art. 28 DSGVO. Verantwortlicher ist der Kontoinhaber |
| Zweck | Anmeldung an der Installation des Kunden, um Erweiterungsversionen, ausstehende Updates und Benutzerrollen auszulesen |
| Betroffene | Beschäftigte, Redakteure und sonstige Nutzer mit Benutzerkonto in der Installation des Kunden |
| Datenkategorien | *Gespeichert bei uns:* Art des Zugangs, Benutzername im Klartext, Geheimnis ausschließlich verschlüsselt, Zeitpunkt und Ergebnis des letzten Anmeldeversuchs. *Verarbeitet beim Prüflauf:* Benutzernamen, Anzeigenamen, E-Mail-Adressen, Rollen und Berechtigungen aus der Installation |
| Nicht verarbeitet | Keine Inhaltsdaten – keine Bestellungen, Kundendatensätze, Zahlungsdaten oder Nachrichten |
| Rechtsgrundlage | Verarbeitung auf dokumentierte Weisung des Verantwortlichen, Art. 28 Abs. 3 lit. a DSGVO. Vertragsschluss durch Bestätigung im Formular |
| Empfänger | Mittwald – Unterauftragsverarbeiter |
| Drittland | Keines |
| Löschfrist | Sofort bei Entfernen des Zugangs, der Domain oder des Kontos |
| Besondere TOM | Fernet-Verschlüsselung (AES-128/CBC mit HMAC-SHA256), Schlüssel in der Serverumgebung getrennt von der Datenbank, kein Rücklesen über die Oberfläche, nicht im Datenexport, nur für nachgewiesene Domains |

## V7 – Reichweitenmessung (Matomo)

| | |
|---|---|
| Zweck | Nachvollziehen, welche Seiten aufgerufen werden, um die Website bedarfsgerecht zu gestalten |
| Betroffene | Besucher von websecureaudit.de |
| Datenkategorien | Gekürzte IP-Adresse (IPv4 zwei Blöcke, IPv6 48 Bit), aufgerufene Seite, Verweisquelle, Zeitpunkt, Browsertyp, Betriebssystem, Bildschirmgröße |
| Rechtsgrundlage | Art. 6 Abs. 1 lit. f DSGVO (berechtigtes Interesse). **Keine Einwilligung nötig**, weil im cookiefreien Betrieb nichts auf dem Endgerät gespeichert oder ausgelesen wird – § 25 TDDDG greift nicht |
| Empfänger | Keine. Matomo wird selbst betrieben, auf eigener Infrastruktur bei Mittwald (Auftragsverarbeiter). Der Browser des Besuchers spricht ausschließlich mit websecureaudit.de; die Weitergabe an die Auswertung erfolgt serverseitig |
| Drittland | Keines |
| Löschfrist | **12 Monate** für die Rohdaten, danach automatische Löschung durch Matomo |
| Besonderheit | Die IP-Kürzung erfolgt in `matomo.py` auf unserem Webserver, **bevor** die Daten die Auswertung erreichen – nicht erst durch Matomos eigene Anonymisierung. Damit hängt die Zusage nicht an einer Einstellung in der Oberfläche |
| Widerspruch | Do-Not-Track im Browser wird beachtet; formlose E-Mail genügt ebenfalls |

## V6 – Kontakt- und Audit-Anfragen

| | |
|---|---|
| Zweck | Beantwortung von Anfragen über das Kontakt- und System-Audit-Formular |
| Betroffene | Anfragende |
| Datenkategorien | Name, E-Mail-Adresse, Inhalt der Anfrage |
| Rechtsgrundlage | Art. 6 Abs. 1 lit. b DSGVO (vorvertraglich) bzw. lit. f (Beantwortung) |
| Empfänger | Mittwald (Postfach) – Auftragsverarbeiter |
| Drittland | Keines |
| Löschfrist | Nach Erledigung; handelsrechtliche Aufbewahrungspflichten bleiben unberührt |

---

## Auftragsverarbeiter

| Auftragsverarbeiter | Leistung | Vertrag |
|---|---|---|
| Mittwald CM Service GmbH & Co. KG, Königsberger Straße 4–6, 32339 Espelkamp | Hosting, Datenbank, Postfach, Sicherung. Serverstandort Deutschland | AV-Vertrag – **im mStudio abzuschließen und abzulegen, siehe offene Punkte** |

## Technische und organisatorische Maßnahmen (Art. 32 DSGVO)

| Bereich | Maßnahme |
|---|---|
| Übertragung | Ausschließlich HTTPS, HSTS, Sicherheits-Header; Cookies des Portals mit Secure, abgeleitet aus `PORTAL_URL` (siehe [mittwald-deploy.md](mittwald-deploy.md), Abschnitt 7) |
| Zugangskontrolle | Anmeldung mit E-Mail und Passwort; PBKDF2 mit Zufallssalz; Sperre nach 5 Fehlversuchen für 15 Minuten; Passwortpflicht für jedes Konto, ohne Passwort nur die Seite zum Festlegen; Passwortwechsel und Neusetzen beenden alle anderen Sitzungen |
| Token | Sitzungs- und Einmal-Token nur als Prüfwert in der Datenbank |
| Verschlüsselung | Hinterlegte Zugänge mit Fernet; Schlüssel getrennt in der Umgebung |
| Eingabekontrolle | CSRF-Token an allen schreibenden Formularen |
| Trennungskontrolle | Jede Abfrage ist auf das angemeldete Konto begrenzt |
| Missbrauchsgrenze | Höchstens 3 Prüfungen pro Stunde und Absender |
| SSRF-Schutz | Ziele, die auf private, Loopback- oder reservierte Adressen auflösen, werden abgewiesen |
| Verfügbarkeit | Tägliche Sicherung durch den Hoster |
| Löschung | Automatischer Auftrag täglich 3:23 Uhr, siehe [loeschkonzept.md](loeschkonzept.md) |
| Protokollierung | Anwendungsprotokoll ohne Zugangsdaten und ohne Chiffretexte; im Zugriffsprotokoll (gunicorn) werden Einmal-Tokens und Passwort-Parameter geschwärzt ([portal/zugriffsprotokoll.py](portal/zugriffsprotokoll.py)) |

## Offene Punkte

- [ ] AV-Vertrag mit mittwald im mStudio abschließen und die Bestätigung ablegen.
      Die Datenschutzerklärung behauptet bereits, dass er besteht.
- [ ] Prüfen, ob die tägliche Projektsicherung um 4:24 Uhr die Portal-Datenbank
      einschließt.
- [ ] Klären, wie lange mittwald die Container-Logs (gunicorn-Zugriffsprotokoll
      auf stdout, mit IP-Adressen) aufbewahrt. Weder Code noch
      Datenschutzerklärung nennen eine Frist.
- [x] `PSI_API_KEY` ist seit 2026-08-21 gesetzt, vermerkt am 2026-08-24 in V1
      und V4. Abschnitt 12 der Datenschutzerklärung war darauf vorbereitet und
      trifft unverändert zu – er nennt die Schnittstelle und beschreibt, was
      übermittelt wird. V4 war dagegen nicht bloß unvollständig, sondern nannte
      die Schnittstelle ausdrücklich als nicht aktiviert. Und V1 fehlte ganz:
      Die kostenlose Prüfung läuft über dieselbe `Config.load`
      ([app.py](app.py)) und ruft PageSpeed mit auf.
