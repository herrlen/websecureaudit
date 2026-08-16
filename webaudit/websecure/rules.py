"""Regelkatalog für WEBSECURE.md.

Jede Regel ist eine prüfbare Aussage über Quellcode. Die IDs sind stabil und
werden im Dokument, in Commit-Nachrichten und in Unterdrückungskommentaren
referenziert.

Grundsätze des Katalogs:
  * Wenige Regeln, die viel verhindern. Kein Style, keine Geschmacksfragen.
  * Jede Regel hat eine Fundstelle im Code – sonst gehört sie in die
    manuelle Checkliste, nicht in den Scanner.
  * Lieber eine Regel weglassen als Fehlalarme erzeugen. Ein Prüfwerkzeug,
    das man wegklickt, prüft nichts.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Pattern

CRITICAL, HIGH, MEDIUM, LOW = "critical", "high", "medium", "low"
SEVERITY_ORDER = {CRITICAL: 4, HIGH: 3, MEDIUM: 2, LOW: 1}
SEVERITY_LABEL = {CRITICAL: "Kritisch", HIGH: "Hoch", MEDIUM: "Mittel",
                  LOW: "Niedrig"}


@dataclass
class Rule:
    id: str
    title: str
    severity: str
    globs: tuple[str, ...]          # auf welche Dateien die Regel zielt
    pattern: Pattern | None         # Fundstelle
    why: str                        # was passiert im Schadensfall
    fix: str                        # was stattdessen zu tun ist
    group: str
    audit_id: str = ""              # Gegenstück im Live-Audit (webaudit)
    exempt: Pattern | None = None   # Zeile ist doch in Ordnung, wenn das passt
    require: bool = False           # True = Regel meldet, wenn Muster FEHLT
    context: Callable | None = None # zusätzliche Prüfung (path, line, text)
    tags: tuple[str, ...] = ()
    example_bad: str = ""
    example_good: str = ""

    def matches_path(self, path: str) -> bool:
        from fnmatch import fnmatch
        return any(fnmatch(path, g) for g in self.globs)


def _r(*args, **kwargs) -> Rule:
    return Rule(*args, **kwargs)


PHP = ("*.php", "*.inc", "*.module", "*.theme")
JS = ("*.js", "*.mjs", "*.cjs", "*.jsx", "*.ts", "*.tsx", "*.vue", "*.svelte")
LIQUID = ("*.liquid",)
MARKUP = ("*.html", "*.htm", "*.twig", "*.liquid", "*.php", "*.jsx", "*.tsx",
          "*.vue", "*.svelte", "*.blade.php")
STYLES = ("*.css", "*.scss", "*.less")
ANY_CODE = PHP + JS + LIQUID + MARKUP + STYLES + ("*.py", "*.rb", "*.go",
                                                  "*.json", "*.yml", "*.yaml",
                                                  "*.env*", "*.sh", "*.txt")

RULES: list[Rule] = [

    # ---------------------------------------------------------------- Secrets
    _r("WS-101", "Zugangsdaten oder API-Schlüssel im Quellcode", CRITICAL,
       ANY_CODE,
       re.compile(
           r"(sk-ant-[A-Za-z0-9_-]{20,}"
           r"|sk-(?:proj-)?[A-Za-z0-9_-]{32,}"
           r"|shpat_[a-fA-F0-9]{32}|shpss_[a-fA-F0-9]{32}|shpca_[a-fA-F0-9]{32}"
           r"|sk_live_[A-Za-z0-9]{20,}|rk_live_[A-Za-z0-9]{20,}"
           r"|AIza[0-9A-Za-z_-]{35}"
           r"|gh[pousr]_[A-Za-z0-9]{36}"
           r"|xox[baprs]-[A-Za-z0-9-]{10,}"
           r"|AKIA[0-9A-Z]{16}"
           r"|hf_[A-Za-z0-9]{20,}"
           r"|eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,})"),
       why="Ein Schlüssel im Repository ist ein Schlüssel in jedem Klon, jedem "
           "Backup und jeder CI-Log-Zeile. Rotation ist danach Pflicht, nicht Option.",
       fix="Schlüssel sofort beim Anbieter rotieren, aus der Historie entfernen "
           "(git filter-repo / BFG), künftig ausschließlich über Umgebungs"
           "variablen oder einen Secret-Store laden.",
       group="Geheimnisse", audit_id="ai.key_exposed",
       exempt=re.compile(r"(beispiel|example|dummy|placeholder|xxxx|<your|test_)", re.I),
       example_bad='const key = "sk-proj-abc123…";',
       example_good='const key = process.env.OPENAI_API_KEY;'),

    _r("WS-102", "Passwort oder Datenbank-Zugangsdaten fest im Code", CRITICAL,
       ANY_CODE,
       re.compile(r"""(?ix)
           \b(db_password|dbpass|db_pass|password|passwd|pwd|secret|token|
              api[_-]?key|auth[_-]?token|private[_-]?key)
           \b(
                 ['"]?\s*(?:[:=]|=>)\s*['"][^'"\s]{8,}['"]   # zuweisung
               | ['"]\s*,\s*['"][^'"\s]{8,}['"]              # define('X_PASSWORD','…')
           )"""),
       why="Statische Zugangsdaten im Code landen in Backups, Kopien und "
           "Repository-Historien und werden praktisch nie rotiert.",
       fix="Über Umgebungsvariablen laden. In WordPress gehören DB-Daten "
           "ausschließlich in die wp-config.php außerhalb der Versionskontrolle.",
       group="Geheimnisse", audit_id="expo.env",
       exempt=re.compile(
           r"(getenv|process\.env|ENV\[|os\.environ|\$_ENV|_SERVER|"
           r"beispiel|example|dummy|placeholder|changeme|your[-_]?password|"
           r"'\s*\.\s*\$|\"\s*\+\s*|password_verify|password_hash|"
           r"type\s*=|label|placeholder=|autocomplete)", re.I),
       example_bad="define('DB_PASSWORD', 'Sommer2026!');",
       example_good="define('DB_PASSWORD', getenv('WP_DB_PASSWORD'));"),

    _r("WS-103", "Geheimnisdatei im Repository", CRITICAL,
       ("*.env", ".env.*", "*.pem", "*.key", "*id_rsa*", "*.p12", "*.pfx",
        "wp-config.php", "*.sql", "*.sql.gz", "*.dump", "auth.json",
        "*credentials*.json", "*serviceaccount*.json"),
       None,
       why="Diese Dateien enthalten regelmäßig produktive Zugangsdaten oder "
           "vollständige Kundendaten. Im Webroot sind sie zusätzlich abrufbar.",
       fix="Datei aus dem Repository und dem Webroot entfernen, in .gitignore "
           "aufnehmen, enthaltene Zugangsdaten rotieren. Beispieldateien nur "
           "als *.example bzw. *.sample führen.",
       group="Geheimnisse", audit_id="expo.env",
       exempt=re.compile(r"\.(example|sample|dist|template)$|/tests?/|fixtures?/"),
       tags=("dateiname",)),

    # ------------------------------------------------------------ PHP / WordPress
    _r("WS-201", "SQL-Abfrage ohne prepare()", CRITICAL, PHP,
       re.compile(r"""(?ix)
           \$wpdb\s*->\s*(query|get_results|get_row|get_var|get_col)\s*\(
           (?!\s*\$wpdb\s*->\s*prepare)
           [^)]*(
               "[^"]*\$[a-z_]           # Variable im doppelt gequoteten SQL
             | '\s*\.\s*\$            # Stringverkettung mit Variable
             | \$_(GET|POST|REQUEST|COOKIE)
             | \{\$
           )"""),
       why="SQL-Injection ist der direkte Weg zu Kundendaten, Passwort-Hashes "
           "und zur Übernahme des Systems.",
       fix="Immer `$wpdb->prepare()` mit Platzhaltern verwenden; Tabellennamen "
           "aus einer Allowlist, niemals aus Nutzereingaben.",
       group="PHP / WordPress", audit_id="sec.injection",
       example_bad='$wpdb->get_results("SELECT * FROM t WHERE id = $_GET[id]");',
       example_good='$wpdb->get_results($wpdb->prepare("SELECT * FROM t WHERE id = %d", $id));'),

    _r("WS-202", "Ausgabe ohne Escaping", HIGH, PHP,
       re.compile(r"""(?ix)
           (^|\s|;|\{|:)\s*(echo|print)\s+\$[a-z_][\w\[\]'"$>-]*
           |<\?=\s*\$[a-z_][\w\[\]'"$>-]*"""),
       why="Ungefiltert ausgegebene Variablen sind der Standardweg für "
           "Cross-Site-Scripting – im Checkout gleichbedeutend mit "
           "Kreditkarten-Skimming.",
       fix="Kontextgerecht escapen: `esc_html()` im Text, `esc_attr()` im "
           "Attribut, `esc_url()` in Links, `wp_kses_post()` für erlaubtes HTML.",
       group="PHP / WordPress", audit_id="sec.csp",
       exempt=re.compile(
           r"(esc_html|esc_attr|esc_url|esc_js|esc_textarea|wp_kses|"
           r"absint|intval|floatval|number_format|sanitize_|wp_json_encode|"
           r"htmlspecialchars|json_encode|\$allowed|__\(|_e\(|_x\()", re.I),
       example_bad="echo $produkt->name;",
       example_good="echo esc_html( $produkt->name );"),

    _r("WS-203", "Superglobal ohne Bereinigung verwendet", HIGH, PHP,
       re.compile(r"\$_(GET|POST|REQUEST|COOKIE)\s*\[[^\]]+\]"),
       why="Rohe Eingaben führen zu XSS, SQL-Injection und Pfad-Traversal. "
           "WordPress fügt zusätzlich Slashes hinzu, die entfernt werden müssen.",
       fix="`wp_unslash()` plus passende `sanitize_*()`-Funktion, danach "
           "typisieren (`absint`, `sanitize_text_field`, `sanitize_email`).",
       group="PHP / WordPress", audit_id="sec.injection",
       exempt=re.compile(
           r"(isset|empty|array_key_exists|unset|sanitize_|wp_unslash|absint|"
           r"intval|filter_input|filter_var|wp_verify_nonce|check_admin_referer|"
           r"check_ajax_referer|!==\s*null|count\()", re.I),
       example_bad="$suche = $_GET['q'];",
       example_good="$suche = sanitize_text_field( wp_unslash( $_GET['q'] ?? '' ) );"),

    _r("WS-204", "Formular- oder AJAX-Verarbeitung ohne Nonce-Prüfung", HIGH, PHP,
       re.compile(r"""(?ix)
           add_action\s*\(\s*['"](wp_ajax_|admin_post_|wp_ajax_nopriv_)"""),
       why="Ohne Nonce kann eine fremde Seite Aktionen im Namen eingeloggter "
           "Nutzer auslösen (CSRF) – bis hin zu Einstellungsänderungen.",
       fix="Im Handler `check_ajax_referer()` bzw. `check_admin_referer()` "
           "aufrufen und im Formular `wp_nonce_field()` ausgeben.",
       group="PHP / WordPress", audit_id="sec.form.csrf",
       context=lambda path, text, idx: not re.search(
           r"(check_ajax_referer|check_admin_referer|wp_verify_nonce)",
           "\n".join(text[idx:idx + 40])),
       example_bad="add_action('wp_ajax_save', 'my_save');  // ohne Nonce-Prüfung",
       example_good="check_ajax_referer('my_save', '_wpnonce');"),

    _r("WS-205", "Privilegierte Aktion ohne Rechteprüfung", HIGH, PHP,
       re.compile(r"""(?ix)
           \b(update_option|delete_option|wp_delete_user|wp_insert_user|
              wp_update_user|wp_delete_post|switch_theme|activate_plugin|
              deactivate_plugins|wp_create_user)\s*\("""),
       why="Ohne Fähigkeitsprüfung darf jeder angemeldete Nutzer – auch ein "
           "Abonnent – die Aktion auslösen. Häufigster Weg zur Rechteausweitung.",
       fix="Vor der Aktion `current_user_can()` mit der passenden Capability "
           "prüfen (z.B. `manage_options`, `edit_posts`).",
       group="PHP / WordPress", audit_id="sec.authz",
       context=lambda path, text, idx: not re.search(
           r"current_user_can|is_admin\(\)|user_can\(",
           "\n".join(text[max(0, idx - 25):idx + 5])),
       example_bad="update_option('meine_einstellung', $wert);",
       example_good="if ( current_user_can('manage_options') ) { update_option(…); }"),

    _r("WS-206", "Code-Ausführung aus Daten", CRITICAL, PHP + JS,
       re.compile(r"""(?ix)
           \b(eval\s*\(|create_function\s*\(|assert\s*\(\s*\$|
              unserialize\s*\(\s*\$|extract\s*\(\s*\$_|
              new\s+Function\s*\(|setTimeout\s*\(\s*['"])"""),
       why="Aus Daten erzeugter Code bedeutet vollständige Übernahme, sobald "
           "ein Angreifer die Daten beeinflusst. `unserialize()` auf "
           "Nutzereingaben ist PHP-Object-Injection.",
       fix="`json_decode()`/`JSON.parse()` statt `unserialize`/`eval`; "
           "Funktionsreferenzen statt Strings an `setTimeout`.",
       group="PHP / WordPress", audit_id="sec.injection",
       exempt=re.compile(r"//\s*websecure|eval\s*\(\s*['\"]\s*['\"]"),
       example_bad="$daten = unserialize($_POST['payload']);",
       example_good="$daten = json_decode( wp_unslash( $_POST['payload'] ), true );"),

    _r("WS-207", "Systembefehl aus der Anwendung heraus", HIGH, PHP,
       re.compile(r"\b(shell_exec|exec|system|passthru|popen|proc_open)\s*\("),
       why="Command Injection macht aus einer Eingabe einen Shell-Befehl auf "
           "dem Server.",
       fix="Vermeiden. Wenn unverzichtbar: feste Kommandoliste, Argumente über "
           "`escapeshellarg()`, niemals Nutzereingaben im Kommandostring.",
       group="PHP / WordPress", audit_id="sec.injection",
       example_bad="shell_exec('convert ' . $_FILES['bild']['tmp_name']);",
       example_good="// Bildkonvertierung über eine PHP-Bibliothek statt Shell"),

    _r("WS-208", "Datei-Einbindung oder -Zugriff mit Variable", HIGH, PHP,
       re.compile(r"""(?ix)
           \b(include|include_once|require|require_once|file_get_contents|
              fopen|readfile|unlink)\s*\(?\s*
              ['"]?[^)'";]*\$(_GET|_POST|_REQUEST|_COOKIE)"""),
       why="Pfad-Traversal und Local File Inclusion: `../../wp-config.php` "
           "genügt, um die Datenbank-Zugangsdaten auszulesen.",
       fix="Allowlist erlaubter Dateien; niemals Nutzereingaben in Pfaden. "
           "Bei Uploads `wp_check_filetype_and_ext()` und Speicherung außerhalb "
           "des Webroots.",
       group="PHP / WordPress", audit_id="expo.lfi",
       example_bad="include $_GET['seite'] . '.php';",
       example_good="$erlaubt = ['home','kontakt']; if (in_array($s, $erlaubt, true)) include \"views/$s.php\";"),

    _r("WS-209", "TLS-Prüfung abgeschaltet", HIGH, PHP + JS,
       re.compile(r"""(?ix)
           (sslverify\s*['"]?\s*(=>|:)\s*(false|0)
            |CURLOPT_SSL_VERIFY(PEER|HOST)\s*,\s*(false|0)
            |rejectUnauthorized\s*:\s*false
            |NODE_TLS_REJECT_UNAUTHORIZED\s*=\s*['"]?0)"""),
       why="Ohne Zertifikatsprüfung ist die Verbindung gegen Man-in-the-Middle "
           "wehrlos – der Aufwand der Verschlüsselung ist dann verschenkt.",
       fix="Zertifikatsprüfung aktiviert lassen. Bei internen Zertifikaten das "
           "CA-Zertifikat hinterlegen statt die Prüfung abzuschalten.",
       group="PHP / WordPress", audit_id="sec.tls.weak_protocol",
       example_bad="wp_remote_get($url, ['sslverify' => false]);",
       example_good="wp_remote_get($url);  // Prüfung aktiv"),

    _r("WS-210", "Debug-Modus im ausgelieferten Code aktiviert", MEDIUM,
       ("wp-config*.php", "*.php", "*.env*", "*.py", "*.yml", "*.yaml", "*.json"),
       re.compile(r"""(?ix)
           (define\s*\(\s*['"]WP_DEBUG(_DISPLAY)?['"]\s*,\s*true
            |WP_DEBUG\s*=\s*true
            |APP_DEBUG\s*=\s*true
            |DEBUG\s*=\s*True
            |display_errors\s*[:=]\s*['"]?(on|1|true))"""),
       why="Debug-Ausgaben verraten Pfade, Datenbankfehler und "
           "Konfigurationsdetails an jeden Besucher.",
       fix="Im Produktivsystem abschalten; Logging in eine Datei außerhalb des "
           "Webroots umleiten.",
       group="PHP / WordPress", audit_id="backend.wp.debug_on",
       exempt=re.compile(
           r"(local|dev|development|staging|\.example|sample|"
           r"example_(bad|good)|beispiel|^\s*[#/*]|docs?/)", re.I),
       example_bad="define('WP_DEBUG', true);",
       example_good="define('WP_DEBUG', false);  // Logging via WP_DEBUG_LOG auf Staging"),

    # ------------------------------------------------------------ Shopify / Liquid
    _r("WS-301", "Liquid-Variable in JavaScript ohne | json", HIGH, LIQUID,
       re.compile(r"\{\{\s*(?!.*\|\s*json)[^}]+\}\}"),
       why="Liquid escaped nicht automatisch. Eine Variable direkt in einem "
           "<script>-Block erlaubt es, aus einem Produkttitel oder einer "
           "Kundeneingabe auszubrechen und eigenes JavaScript auszuführen.",
       fix="Im Skriptkontext immer `{{ variable | json }}` verwenden – das "
           "liefert gültiges, escaptes JSON.",
       group="Shopify / Liquid", audit_id="sec.csp",
       context=lambda path, text, idx: _inside_script_block(text, idx),
       example_bad="<script>var t = '{{ product.title }}';</script>",
       example_good="<script>var t = {{ product.title | json }};</script>"),

    _r("WS-302", "Nutzereingabe in Liquid ohne escape", HIGH, LIQUID,
       re.compile(r"""(?ix)
           \{\{\s*(?!.*\|\s*(escape|json|strip_html|url_encode|handleize|
                             money|date|img_url|image_url|asset_url|t\b))
           [^}]*\b(comment\.(content|author|email)|customer\.(name|first_name|
           last_name|email|note)|cart\.(note|attributes)|
           .*\.metafields\.|request\.(path|host)|
           search\.terms|form\.(name|email|body|message))[^}]*\}\}"""),
       why="Kommentare, Kundennamen, Warenkorbnotizen und Suchbegriffe sind "
           "fremde Eingaben. Ohne `escape` wird daraus HTML im Shop.",
       fix="`{{ wert | escape }}` im Markup, `{{ wert | json }}` im Skript.",
       group="Shopify / Liquid", audit_id="sec.csp",
       example_bad="<p>{{ comment.content }}</p>",
       example_good="<p>{{ comment.content | escape }}</p>"),

    _r("WS-303", "Admin-API oder Storefront-Token im Theme", CRITICAL,
       LIQUID + JS + ("*.json",),
       re.compile(r"""(?ix)
           (/admin/api/\d{4}-\d{2}
            |X-Shopify-Access-Token
            |shopifyAdminApi
            |admin\.shopify\.com/store/[^/]+/api)"""),
       why="Die Admin-API gehört niemals in den Storefront. Ein dort "
           "sichtbarer Token erlaubt Zugriff auf Bestellungen und Kundendaten.",
       fix="Adminzugriffe ausschließlich serverseitig über eine eigene App "
           "bzw. Proxy-Route; im Theme nur die Storefront-API mit "
           "eingeschränktem Scope.",
       group="Shopify / Liquid", audit_id="ai.key_exposed",
       example_bad="fetch('/admin/api/2026-01/orders.json', {headers:{'X-Shopify-Access-Token': t}})",
       example_good="fetch('/apps/mein-proxy/orders')  // App-Proxy, Token bleibt serverseitig"),

    _r("WS-304", "Externes Skript ohne Integritätsprüfung", MEDIUM, MARKUP,
       re.compile(r"<script[^>]+src\s*=\s*['\"]https?://(?!(www\.)?[^'\"]*"
                  r"(myshopify\.com|shopifycdn|cdn\.shopify))[^'\"]+['\"][^>]*>"),
       why="Ein kompromittiertes Fremdskript führt im Kontext deiner Seite aus – "
           "der klassische Magecart-Weg in den Checkout.",
       fix="`integrity`- und `crossorigin`-Attribut setzen (SRI) oder das "
           "Skript selbst hosten und versionieren.",
       group="Shopify / Liquid", audit_id="perf.third_party",
       exempt=re.compile(r"integrity\s*=|type\s*=\s*['\"]text/plain|data-cookieconsent"),
       example_bad='<script src="https://cdn.fremd.example/w.js"></script>',
       example_good='<script src="https://cdn.fremd.example/w.js" integrity="sha384-…" crossorigin="anonymous"></script>'),

    # --------------------------------------------------------------- Frontend / JS
    _r("WS-401", "HTML aus Variablen in das DOM geschrieben", HIGH, JS + MARKUP,
       re.compile(r"""(?ix)
           (\.innerHTML\s*=\s*(?!['"`]\s*['"`])
            |\.outerHTML\s*=\s*(?!['"`]\s*['"`])
            |insertAdjacentHTML\s*\(
            |document\.write\s*\(
            |dangerouslySetInnerHTML)"""),
       why="Der direkte Weg zu DOM-basiertem XSS. Bei einem Shop heißt das im "
           "Zweifel: Skimmer im Checkout.",
       fix="`textContent` statt `innerHTML`; wenn HTML nötig ist, serverseitig "
           "escapen oder mit DOMPurify sanitisieren.",
       group="Frontend / JS", audit_id="sec.csp",
       exempt=re.compile(r"(DOMPurify|sanitiz|\.innerHTML\s*=\s*['\"`]{2})", re.I),
       example_bad="el.innerHTML = antwort.nachricht;",
       example_good="el.textContent = antwort.nachricht;"),

    _r("WS-402", "Zugangsdaten im Browser-Speicher", HIGH, JS,
       re.compile(r"""(?ix)
           (local|session)Storage\s*(\.setItem\s*\(\s*['"]|\[\s*['"])
           [^'"]*\b(token|jwt|auth|passwor|secret|api[_-]?key|session|
                    credit|iban|kunden(nummer|daten))"""),
       why="Alles in localStorage ist per JavaScript lesbar. Ein einziges XSS "
           "genügt, um Sitzungen zu übernehmen.",
       fix="Sitzungen über HttpOnly-Secure-Cookies führen; im Browser nur "
           "unkritische Anzeigezustände speichern.",
       group="Frontend / JS", audit_id="sec.cookie.httponly",
       example_bad="localStorage.setItem('authToken', t);",
       example_good="// Token bleibt im HttpOnly-Cookie, gesetzt vom Server"),

    _r("WS-403", "Externer Link ohne rel=noopener", LOW, MARKUP,
       re.compile(r"<a\b[^>]*target\s*=\s*['\"]_blank['\"][^>]*>"),
       why="Die Zielseite erhält über `window.opener` Zugriff und kann die "
           "Ursprungsseite umleiten (Tabnabbing).",
       fix="`rel=\"noopener noreferrer\"` ergänzen.",
       group="Frontend / JS", audit_id="sec.referrer",
       exempt=re.compile(r"rel\s*=\s*['\"][^'\"]*noopener"),
       example_bad='<a href="https://partner.example" target="_blank">Partner</a>',
       example_good='<a href="https://partner.example" target="_blank" rel="noopener noreferrer">Partner</a>'),

    _r("WS-404", "Unverschlüsselt eingebundene Ressource", MEDIUM,
       MARKUP + STYLES + JS,
       re.compile(r"""(?ix)
           (src|href|action|url)\s*[=(]\s*['"]?http://(?!localhost|127\.|
           \[::1\]|0\.0\.0\.0|schemas?\.|www\.w3\.org|xmlns)"""),
       why="Gemischte Inhalte werden blockiert oder als unsicher markiert und "
           "sind unterwegs manipulierbar.",
       fix="Alle Ressourcen über https:// laden; in der CSP zusätzlich "
           "`upgrade-insecure-requests` setzen.",
       group="Frontend / JS", audit_id="sec.mixed_content",
       example_bad='<script src="http://cdn.example/lib.js"></script>',
       example_good='<script src="https://cdn.example/lib.js"></script>'),

    _r("WS-405", "Inline-Event-Handler im Markup", LOW, MARKUP,
       re.compile(r"<[a-z][^>]*\son(click|load|error|mouseover|submit|change|"
                  r"focus|blur|input)\s*=\s*['\"]", re.I),
       why="Inline-Handler zwingen jede Content-Security-Policy zu "
           "`unsafe-inline` – damit ist der wichtigste XSS-Schutz ausgehebelt.",
       fix="Event-Listener in ausgelagertem JavaScript registrieren.",
       group="Frontend / JS", audit_id="sec.csp.weak",
       example_bad='<button onclick="kaufen()">Kaufen</button>',
       example_good='<button data-action="kaufen">Kaufen</button>'),

    _r("WS-406", "Personenbezogene Daten in der Konsole", MEDIUM, JS,
       re.compile(r"""(?ix)
           console\.(log|info|debug|warn)\s*\([^)]*\b
           (email|e[-_]?mail|passwor|token|jwt|iban|kreditkarte|card|
            kunde|customer|address|adresse|telefon|phone|geburts)"""),
       why="Konsolenausgaben landen in Fehler-Trackern, Support-Screenshots und "
           "Session-Recordings – und damit personenbezogene Daten an Stellen, "
           "die niemand im Verarbeitungsverzeichnis stehen hat.",
       fix="Debug-Ausgaben vor dem Release entfernen; im Fehler-Tracking "
           "Felder maskieren.",
       group="Frontend / JS", audit_id="privacy.no_consent",
       example_bad="console.log('Kunde', kunde.email, token);",
       example_good="// keine personenbezogenen Daten in der Konsole"),

    # ------------------------------------------------------------------ Datenschutz
    _r("WS-501", "Tracking-Skript ohne Consent-Steuerung", HIGH, MARKUP + JS,
       re.compile(r"""(?ix)
           (googletagmanager\.com/(gtag|gtm)|google-analytics\.com|
            connect\.facebook\.net|analytics\.tiktok\.com|
            static\.hotjar\.com|clarity\.ms|snap\.licdn\.com|
            bat\.bing\.com|ct\.pinterest\.com)"""),
       why="§ 25 TDDDG verlangt die Einwilligung vor dem Zugriff auf das "
           "Endgerät. Ein fest eingebundenes Tag lädt immer – auch bei Ablehnung.",
       fix="Tag über das Consent-Tool ausspielen: `type=\"text/plain\"` plus "
           "Consent-Attribut oder Auslieferung erst nach Einwilligung "
           "(Consent Mode v2 mit Default `denied`).",
       group="Datenschutz", audit_id="consent.pre_consent_tracking",
       exempt=re.compile(
           r"(type\s*=\s*['\"]text/plain|data-(cookieconsent|cmp-src|borlabs|"
           r"cookieblock|cookiecategory)|consent|denied|gtag\('consent')", re.I),
       example_bad='<script src="https://www.googletagmanager.com/gtag/js?id=G-X"></script>',
       example_good='<script type="text/plain" data-cookieconsent="statistics" src="…"></script>'),

    _r("WS-502", "Google Fonts extern eingebunden", MEDIUM, MARKUP + STYLES,
       re.compile(r"fonts\.(googleapis|gstatic)\.com"),
       why="Beim externen Laden wird die IP-Adresse jedes Besuchers an Google "
           "übertragen – in Deutschland Gegenstand zahlreicher Abmahnungen.",
       fix="Schriften lokal hosten (WOFF2), `@font-face` selbst deklarieren, "
           "`font-display: swap` setzen.",
       group="Datenschutz", audit_id="privacy.google_fonts",
       example_bad='<link href="https://fonts.googleapis.com/css2?family=Inter" rel="stylesheet">',
       example_good='@font-face { font-family: Inter; src: url(/fonts/inter.woff2); }'),

    _r("WS-503", "YouTube-Einbettung ohne Datenschutzmodus", LOW, MARKUP + JS,
       re.compile(r"youtube\.com/embed"),
       why="youtube.com setzt Cookies vor jeder Interaktion.",
       fix="`youtube-nocookie.com` verwenden oder Zwei-Klick-Lösung mit "
           "Vorschaubild.",
       group="Datenschutz", audit_id="privacy.youtube",
       exempt=re.compile(r"youtube-nocookie"),
       example_bad='<iframe src="https://www.youtube.com/embed/xyz">',
       example_good='<iframe src="https://www.youtube-nocookie.com/embed/xyz">'),

    # ------------------------------------------------------------ Abhängigkeiten
    _r("WS-601", "Unpräzise Versionsangabe in den Abhängigkeiten", MEDIUM,
       ("package.json", "composer.json"),
       re.compile(r""":\s*['"](\*|latest|dev-master|>=?\s*\d)"""),
       why="Ohne feste Versionen kann ein kompromittiertes Update automatisch "
           "in den Build gelangen (Supply-Chain-Angriff).",
       fix="Versionen pinnen bzw. auf Caret-Ranges begrenzen und ein Lockfile "
           "einchecken.",
       group="Abhängigkeiten", audit_id="cur.lib.old",
       example_bad='"swiper": "*"',
       example_good='"swiper": "11.2.4"'),

    _r("WS-602", "Veraltete oder unmaintainte Frontend-Bibliothek", MEDIUM,
       ("package.json", "composer.json") + JS + MARKUP,
       re.compile(r"""(?ix)
           (jquery[.-](1|2)\.\d+
            |jquery["':\s]+[\^~>=\s]*["']?(1|2)\.
            |["']moment["']\s*:
            |slick-carousel
            |["']bootstrap["']\s*:\s*["'][\^~>=\s]*(2|3|4)\.
            |fancybox[.-]?(1|2|3)\.
            |angular[.-]1\.)"""),
       why="Nicht mehr gepflegte Bibliotheken erhalten keine Sicherheitsfixes. "
           "jQuery < 3.5 hat bekannte XSS-Lücken.",
       fix="Auf aktuelle Versionen heben oder ersetzen: moment → Day.js/"
           "date-fns, slick → Splide/Swiper, jQuery möglichst entfernen.",
       group="Abhängigkeiten", audit_id="cur.lib.vuln",
       example_bad='"jquery": "^1.12.4"',
       example_good='"jquery": "^3.7.1"   // oder ganz ohne jQuery'),

    _r("WS-603", "Abhängigkeiten ohne Lockfile", MEDIUM, ("package.json",),
       None,
       why="Ohne Lockfile installiert jeder Build andere Versionen – Fehler "
           "und Schadcode werden unreproduzierbar.",
       fix="`package-lock.json` bzw. `composer.lock` einchecken und im "
           "Deployment `npm ci` statt `npm install` verwenden.",
       group="Abhängigkeiten", audit_id="cur.lib.old",
       tags=("projekt",)),

    # ------------------------------------------------------------- Konfiguration
    _r("WS-701", "Directory-Listing aktiviert", MEDIUM,
       ("*.conf", ".htaccess", "nginx.conf", "*.nginx", "httpd.conf"),
       re.compile(r"(?i)(autoindex\s+on|Options\s+[^\n]*\+Indexes)"),
       why="Offene Verzeichnisse legen Uploads, Backups und interne Dateien "
           "offen.",
       fix="`autoindex off;` bzw. `Options -Indexes` setzen.",
       group="Konfiguration", audit_id="expo.uploads_listing",
       example_bad="autoindex on;",
       example_good="autoindex off;"),

    _r("WS-702", "CORS-Wildcard mit Credentials", HIGH,
       ("*.conf", ".htaccess", "*.php", "*.js", "*.ts", "*.json", "*.yml"),
       re.compile(r"""(?ix)
           Access-Control-Allow-Origin['"\s:,]+\*"""),
       why="In Kombination mit Credentials darf jede fremde Seite "
           "authentifizierte Antworten auslesen.",
       fix="Explizite Origin-Allowlist statt Wildcard; Credentials nur für "
           "freigegebene Origins.",
       group="Konfiguration", audit_id="sec.cors.wildcard_creds",
       example_bad="header('Access-Control-Allow-Origin: *');",
       example_good="$erlaubt = ['https://shop.example']; if (in_array($origin, $erlaubt, true)) …"),

    _r("WS-703", "Sicherheits-Header nicht konfiguriert", HIGH,
       ("nginx.conf", "*.nginx", ".htaccess", "httpd.conf", "vercel.json",
        "netlify.toml", "next.config.js", "next.config.mjs", "_headers"),
       re.compile(r"""(?ix)
           (Strict-Transport-Security|Content-Security-Policy|
            X-Content-Type-Options|X-Frame-Options|Referrer-Policy)"""),
       require=True,
       why="HSTS, CSP, nosniff und Clickjacking-Schutz sind die billigste "
           "Sicherheitsmaßnahme überhaupt – wenige Zeilen Konfiguration.",
       fix="Header setzen: HSTS mit `max-age=31536000; includeSubDomains`, "
           "CSP (erst Report-Only), `X-Content-Type-Options: nosniff`, "
           "`Referrer-Policy: strict-origin-when-cross-origin`, "
           "`X-Frame-Options: SAMEORIGIN`.",
       group="Konfiguration", audit_id="sec.hsts",
       tags=("projekt",),
       example_good='add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;'),

    _r("WS-704", "Entwicklungsartefakt im Auslieferungsstand", LOW,
       MARKUP + JS + PHP,
       re.compile(r"""(?ix)
           (<!--\s*(TODO|FIXME|HACK|XXX)
            |\bphpinfo\s*\(\s*\)
            |\bvar_dump\s*\(
            |\bprint_r\s*\(\s*\$(?!.*true)
            |\bdd\s*\(\s*\$
            |\bdebugger\b)"""),
       why="Debug-Aufrufe und Kommentare verraten Struktur, Pfade und "
           "Absichten – und phpinfo() gleich die halbe Serverkonfiguration.",
       fix="Vor dem Release entfernen; Build-Prozess mit Minifizierung und "
           "Kommentar-Stripping einrichten.",
       group="Konfiguration", audit_id="cur.todo_markers",
       exempt=re.compile(r"(test|spec|fixture|/dev/|\.min\.)", re.I),
       example_bad="var_dump($bestellung);",
       example_good="// Debug-Ausgabe entfernt"),
]


def _inside_script_block(lines: list[str], idx: int) -> bool:
    """Steht die Zeile innerhalb eines <script>-Blocks?"""
    davor = "\n".join(lines[max(0, idx - 80):idx + 1]).lower()
    letzter_open = davor.rfind("<script")
    if letzter_open == -1:
        return False
    return davor.rfind("</script>") < letzter_open


# Regeln, die sich nicht am Code festmachen lassen – sie gehören in die
# Freigabe-Checkliste und werden vom Prüfskript als „manuell" ausgewiesen.
MANUAL_RULES = [
    ("WS-M01", "Zugänge mit MFA", CRITICAL,
     "Hosting, Domainverwaltung, Git, CI, Shop-Backend und Zahlungsanbieter "
     "sind mit phishingresistenter MFA (Passkey) geschützt; kein geteiltes "
     "Admin-Konto."),
    ("WS-M02", "Getestetes Backup", CRITICAL,
     "Dateien und Datenbank werden automatisch gesichert, liegen getrennt vom "
     "Produktivsystem – und die Wiederherstellung wurde mindestens einmal "
     "tatsächlich durchgeführt."),
    ("WS-M03", "Staging vor Produktion", HIGH,
     "Kein Update und kein Deployment geht ohne vorherigen Test auf einer "
     "produktionsähnlichen Umgebung live."),
    ("WS-M04", "Update-Zyklus", HIGH,
     "Fester Termin pro Monat für Core-, Plugin-, Theme- und "
     "Paket-Updates; Sicherheitsupdates innerhalb von 72 Stunden."),
    ("WS-M05", "Least Privilege", HIGH,
     "Jeder Zugang hat die kleinstmögliche Rolle. Ausgeschiedene Konten werden "
     "am Austrittstag entzogen, nicht 'demnächst'."),
    ("WS-M06", "Rollback-Plan", HIGH,
     "Für jedes Release ist vorher schriftlich festgelegt, wie es "
     "zurückgenommen wird und wer das entscheidet."),
    ("WS-M07", "Auftragsverarbeitung", HIGH,
     "Für jeden eingebundenen Dienst existiert ein AV-Vertrag; die Liste ist "
     "mit der Datenschutzerklärung identisch."),
    ("WS-M08", "Meldeprozess", HIGH,
     "Wer wird bei einem Vorfall wann informiert? 72-Stunden-Frist der DSGVO "
     "ist eingeplant, Kontaktwege sind dokumentiert."),
]


def by_id(rule_id: str) -> Rule | None:
    return next((r for r in RULES if r.id == rule_id), None)


def groups() -> list[str]:
    seen: list[str] = []
    for rule in RULES:
        if rule.group not in seen:
            seen.append(rule.group)
    return seen
