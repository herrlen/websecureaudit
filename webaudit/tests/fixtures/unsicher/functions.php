<?php
define('DB_PASSWORD', 'Sommer2026Geheim!');
define('WP_DEBUG', true);

function meine_suche() {
    global $wpdb;
    $q = $_GET['q'];
    $rows = $wpdb->get_results("SELECT * FROM produkte WHERE name LIKE '$q'");
    echo $rows[0]->name;
    return $rows;
}

add_action('wp_ajax_speichern', 'meine_speicherung');
function meine_speicherung() {
    update_option('mein_setting', $_POST['wert']);
    wp_send_json_success();
}

function lade_vorlage() {
    include $_GET['seite'] . '.php';
    $daten = unserialize($_POST['payload']);
    shell_exec('convert ' . $_FILES['bild']['tmp_name']);
    wp_remote_get($url, ['sslverify' => false]);
    var_dump($daten);
}
