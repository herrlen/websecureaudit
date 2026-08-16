<?php
define('DB_PASSWORD', getenv('WP_DB_PASSWORD'));
define('WP_DEBUG', false);
define('DISALLOW_FILE_EDIT', true);

function meine_suche() {
    global $wpdb;
    $q = sanitize_text_field( wp_unslash( $_GET['q'] ?? '' ) );
    $rows = $wpdb->get_results( $wpdb->prepare(
        "SELECT * FROM produkte WHERE name LIKE %s", '%' . $wpdb->esc_like($q) . '%'
    ) );
    echo esc_html( $rows[0]->name ?? '' );
    return $rows;
}

add_action('wp_ajax_speichern', 'meine_speicherung');
function meine_speicherung() {
    check_ajax_referer('meine_speicherung', '_wpnonce');
    if ( ! current_user_can('manage_options') ) {
        wp_send_json_error('keine Berechtigung', 403);
    }
    $wert = sanitize_text_field( wp_unslash( $_POST['wert'] ?? '' ) );
    update_option('mein_setting', $wert);
    wp_send_json_success();
}

function lade_vorlage( $name ) {
    $erlaubt = ['home', 'kontakt', 'produkte'];
    if ( in_array($name, $erlaubt, true) ) {
        include __DIR__ . "/views/{$name}.php";
    }
    $daten = json_decode( wp_unslash( $_POST['payload'] ?? '{}' ), true );
    return $daten;
}
