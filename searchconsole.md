# Search Console als Zugangsart

Entwurf, noch nicht gebaut. Stand: 2026-08-24.

Ziel: echte Reichweitenzahlen zur Domain des Kunden im Bericht – Impressionen,
Klicks, Position, die Suchanfragen, über die Leute tatsächlich kommen. Nicht zu
verwechseln mit Similarweb: Das sind Schätzungen für fremde Domains, das hier
sind gemessene Zahlen für die eigene, und sie kosten nichts.

Der Zugang kommt per OAuth mit Refresh-Token, wie am 2026-08-24 entschieden.
Der Kunde stimmt einmal zu, danach ruft jeder Lauf selbstständig ab.

## Zwei Befunde vorweg, die den Entwurf bestimmen

**Die Zustimmung verfällt nach sieben Tagen, solange der Zustimmungsbildschirm
auf „Testing“ steht.** Das ist keine Einstellung am Token, sondern am Projekt in
der Cloud Console: Bei Veröffentlichungsstatus „Testing“ und Nutzertyp „External“
widerruft Google jedes Refresh-Token nach sieben Tagen, unabhängig davon, welche
Gültigkeit man anfordert. Ein Kunde würde also einmal zustimmen, eine Woche
Zahlen bekommen und danach stillschweigend keine mehr. Der Status muss vor dem
ersten echten Kunden auf **„In production“** stehen.

**Das ist billiger, als es klingt.** Der benötigte Scope
`https://www.googleapis.com/auth/webmasters.readonly` wurde 2024 als nicht
sensibel eingestuft. Wer nur ihn anfordert, muss die OAuth-Überprüfung nicht
durchlaufen – kein Wochen dauerndes Verfahren, kein Sicherheitsaudit. Die
Veröffentlichung ist damit ein Formular, kein Projekt. **Der Scope darf dann
aber auch der einzige bleiben:** Sobald GA4 oder ein Schreibrecht dazukommt,
gilt das nicht mehr, und die Rechnung ändert sich vollständig.

## Die eine Entscheidung, die noch offen ist

`zugang` hat heute `UniqueConstraint("domain_id")` – **ein Zugang je Domain**
([datenbank.py:250](datenbank.py#L250)). Die Begründung im Modell: „Mehrere
Systeme an einer Domain kommen in der Praxis nicht vor.“

Für Backend-Zugänge stimmt das. Search Console ist aber kein zweites CMS,
sondern etwas anderer Art – ein Kunde mit WordPress-Anwendungspasswort will
plausibel *beides*. Mit der heutigen Bedingung schlösse das eine das andere aus,
und zwar wortlos: `speichern` ersetzt den vorhandenen Eintrag.

Ich empfehle, den Schlüssel auf **(`domain_id`, `art`)** zu ziehen. Eine
Migration, ein Codepfad bleibt, und die Aussage wird ehrlicher: ein Zugang je
System je Domain. Der Preis ist, dass `holen`, `entfernen` und `fuer_scan` die
Art mitnehmen müssen und die Domainseite eine Liste statt eines Eintrags zeigt.

Die Alternative – eigene Tabelle nur für Reichweitenquellen – vermeidet die
Migration, verdoppelt aber Verschlüsselung, Statusfelder, Löschkaskade und
Nachweisprüfung. Dafür sehe ich keinen Gegenwert.

## Datenmodell

Kein neues Geheimnisverfahren. Der bestehende Weg trägt das:

| Feld | Inhalt |
|---|---|
| `art` | `google_search_console` |
| `benutzer` | die Property, z. B. `sc-domain:beispiel.de` – kein Geheimnis, und im Fehlerfall muss sichtbar sein, welche gemeint war |
| `geheim_chiffre` | Fernet über `{"refresh_token": "...", "scopes": [...]}` |

**Access-Token werden nicht gespeichert.** Sie gelten eine Stunde, Läufe sind
selten – vor jedem Abruf eines gegen das Refresh-Token zu tauschen ist einfacher
als ein zweites Ablaufdatum in der Tabelle. Weniger Zustand, weniger, was
veralten kann.

Damit bleibt [geheimnis.py](geheimnis.py) unangetastet, die Kaskade beim
Löschen der Domain gilt weiter, und `zuletzt_geprueft_am` / `letzter_status` /
`letzte_meldung` funktionieren wie bei den anderen Arten.

`_eingaben_pruefen` passt hier nicht – es prüft getippte Formularfelder. Der
OAuth-Weg braucht eine eigene Eintrittsstelle `speichern_oauth(konto_id,
domain_id, property, refresh_token, scopes)`, die dieselbe Nachweisprüfung
(`_domain_pruefen`) macht und dann direkt schreibt.

## Ablauf

Zwei Routen neben den bestehenden unter `/domains/<id>/zugang`
([portal/portal.py:572](portal/portal.py#L572)):

```
GET  /domains/<id>/search-console/start     -> Weiterleitung zu Google
GET  /domains/<id>/search-console/rueckruf  -> Google kommt zurück
```

Der `state`-Parameter muss **signiert** sein und Sitzung *und* `domain_id`
binden. Sonst hängt jemand seine eigene Zustimmung an eine fremde Domain –
derselbe Angriff, gegen den `_domain_pruefen` überall sonst schützt. `flask`
bringt `itsdangerous` mit, das reicht dafür; ein HMAC wie `_csrf_token` in
[app.py:201](app.py#L201) täte es genauso.

Angefordert wird `access_type=offline` und `prompt=consent` – ohne das zweite
liefert Google beim wiederholten Zustimmen *kein* neues Refresh-Token, und ein
Kunde, der seinen Zugang erneuert, bekäme einen leeren.

Nach dem Rückruf: Property-Liste abrufen, und wenn die nachgewiesene Domain
nicht darunter ist, mit einer verständlichen Meldung abbrechen statt einen
nutzlosen Zugang zu speichern. Der eigene TXT-Nachweis des Portals autorisiert
bei Google nichts – der Kunde muss die Property dort ebenfalls besitzen.

## Beim Lauf

`fuer_scan` liefert das Refresh-Token, der Lauf tauscht es gegen ein
Access-Token und ruft `searchanalytics.query` ab.

Der interessante Fall ist der Fehlerfall. Antwortet Google mit `invalid_grant`,
ist die Zustimmung widerrufen – vom Kunden, oder weil der
Veröffentlichungsstatus doch auf „Testing“ stand. Dann `status_merken(domain_id,
ok=False, ...)` mit einer Meldung, die den Unterschied benennt. Die Domainseite
zeigt das bereits an ([domain.html:153](portal/vorlagen/domain.html#L153)); der
Kunde sieht also, dass etwas fehlt, statt sich über einen dünnen Bericht zu
wundern. Genau dafür wurden die Statusfelder gebaut.

## Löschen heißt auch bei Google löschen

`entfernen` darf nicht bloß die Zeile wegwerfen. Die Zustimmung stünde sonst
weiter im Google-Konto des Kunden, und wir hätten ein totes Recht auf seine
Daten. Vor dem Löschen ein `POST https://oauth2.googleapis.com/revoke`. Schlägt
der fehl, trotzdem löschen, aber protokollieren – der Kunde soll nicht daran
hängen bleiben, dass Google nicht antwortet.

Dasselbe gilt beim Löschen der Domain und beim Löschen des Kontos. Beide Wege
laufen heute über die Kaskade, die von Google nichts weiß. Das gehört ins
[loeschkonzept.md](loeschkonzept.md) und ist der Punkt, den man beim Bauen am
leichtesten übersieht.

## Datenschutz – und diesmal vorher

Hier liegt der Unterschied zu PageSpeed, und er ist größer, als er wirkt.

Bei PSI geht eine URL raus. Abschnitt 12 der Datenschutzerklärung
([app.py:2427](app.py#L2427)) deckt das ab und sagt zu Recht, eine Übermittlung
personenbezogener Daten finde nicht statt.

Bei Search Console geht ein **Zugriffsrecht auf ein Google-Konto** rein und
kommen **Auswertungsdaten** heraus. Beides ist mehr als eine Adresse. Abschnitt
12 in seiner heutigen Fassung würde damit unzutreffend – er muss erweitert
werden, bevor die erste Zustimmung eingeholt wird. Das ist keine Formalie: Der
Satz „findet nicht statt“ stünde sonst falsch auf einer Seite, die Kunden
gerade wegen Datenschutz lesen.

Dazu ein neuer Eintrag im [verarbeitungsverzeichnis.md](verarbeitungsverzeichnis.md).
Das Refresh-Token ist ein hinterlegter Zugang und gehört unter dasselbe Regime
wie V5, nicht unter V1. **Vor der Aktivierung eintragen** – bei `PSI_API_KEY`
ist genau das schiefgegangen und drei Tage lang unbemerkt geblieben.

Google zeigt beim Zustimmen den Namen der Anwendung sowie Links auf
Datenschutzerklärung und Nutzungsbedingungen. Beide Seiten gibt es.

## Umgebung

In die `.env` des **Portals**, nicht der Verkaufsseite – dort läuft der Flow:

```
GOOGLE_OAUTH_CLIENT_ID=...
GOOGLE_OAUTH_CLIENT_SECRET=...
```

Das ist etwas anderes als `PSI_API_KEY`. Ein API-Schlüssel identifiziert das
Projekt, ein OAuth-Client identifiziert die Anwendung gegenüber einem Nutzer.
Beim Lauf auf der Verkaufsseite werden die Werte ebenfalls gebraucht, weil dort
das Token getauscht wird – also in beide `.env`, wie `ZUGANG_SCHLUESSEL`.

## Reihenfolge

Was **nur du** tun kannst, und was zuerst kommt:

1. In der Cloud Console einen OAuth-Client (Typ Web) anlegen, Rückruf-URI
   `https://app.websecureaudit.de/domains/*/search-console/rueckruf` genau so
   eintragen, wie sie später gesendet wird.
2. Zustimmungsbildschirm auf **„In production“** setzen. Ohne das ist alles
   Weitere nach sieben Tagen wertlos.
3. Nur `webmasters.readonly` eintragen, sonst fällt die Befreiung von der
   Überprüfung weg.

Danach der Bau, in dieser Folge:

4. Migration: Schlüssel auf (`domain_id`, `art`).
5. [zugaenge.py](zugaenge.py): neue Art, `speichern_oauth`, Art als Parameter
   in `holen` / `entfernen` / `fuer_scan`.
6. Portalrouten und Domainseite.
7. Abruf und Token-Tausch im Lauf, Fehlerfall auf `status_merken`.
8. Berichtskapitel.
9. Widerruf beim Löschen, Löschkonzept.
10. Datenschutzerklärung Abschnitt 12, Verarbeitungsverzeichnis.
11. Tests.

Punkt 10 vor der ersten echten Zustimmung, nicht nach der ersten Zeile Code.

## Tests

Die vorhandenen unter [tests/test_zugaenge.py](tests/test_zugaenge.py) sind die
Vorlage – sie prüfen bereits, dass ohne Nachweis kein Zugang entsteht, dass eine
fremde Domain abgewiesen wird und dass `holen` das Geheimnis nicht herausgibt.
Dieselben Fragen stellen sich hier, plus:

- Ein `state`, der auf eine fremde `domain_id` zeigt, wird abgewiesen.
- Ein Rückruf ohne Refresh-Token im Ergebnis speichert nichts.
- `invalid_grant` beim Lauf setzt den Status, statt den Lauf abzubrechen.
- `entfernen` ruft den Widerruf – und löscht auch, wenn der fehlschlägt.

Google wird dabei nicht angesprochen; die Antworten kommen aus Attrappen, wie
[test_performance_psi.py](webaudit/tests/test_performance_psi.py) es für
PageSpeed vormacht.
