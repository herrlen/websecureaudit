"""Schweregrade und Texte nach Sachlage (Block E)."""
from __future__ import annotations

from webaudit import wp_standard
from webaudit.checks import currency, exposure
from webaudit.models import Page, Severity

STATUS = {"7.0.1": "insecure", "7.0.7": "outdated", "7.1": "insecure",
          "7.1.3": "latest", "6.2.9": "insecure", "6.2.10": "insecure"}


def test_install_php_installiert_ist_niedrig():
    f = exposure._install("https://x.de/wp-admin/install.php", "/wp-admin/install.php",
                          "<h1>Bereits installiert</h1><p>Du scheinst WordPress "
                          "bereits installiert zu haben.</p>")
    assert f.severity is Severity.LOW


def test_install_php_mit_formular_ist_kritisch():
    f = exposure._install("https://x.de/wp-admin/install.php", "/wp-admin/install.php",
                          '<form id="setup"><input name="weblog_title"></form>')
    assert f.severity is Severity.CRITICAL


def test_zweig_sicherheitsupdate_und_wechsel_getrennt():
    funde = {f.id: f for f in currency._wordpress_zweig("7.0.1", "7.1.3", STATUS)}
    assert funde["cur.wp.outdated"].severity is Severity.HIGH
    assert "7.0.7" in funde["cur.wp.outdated"].title
    assert funde["cur.wp.branch_update"].severity is Severity.INFO


def test_neueste_im_zweig_nur_wechsel_als_info():
    funde = {f.id: f for f in currency._wordpress_zweig("7.0.7", "7.1.3", STATUS)}
    assert "cur.wp.outdated" not in funde
    assert funde["cur.wp.ok"].severity is Severity.OK
    assert funde["cur.wp.branch_update"].severity is Severity.INFO


def test_ungepflegter_zweig_macht_den_wechsel_dringend():
    funde = {f.id: f for f in currency._wordpress_zweig("6.2.10", "7.1.3", STATUS)}
    assert funde["cur.wp.branch_update"].severity is Severity.MEDIUM
    assert funde["cur.wp.outdated"].severity is Severity.HIGH     # unsicher


def test_major_heisst_bei_wordpress_zwei_stellen():
    assert currency._zweig("7.0.1") == "7.0"
    assert currency._zweig("7.1") == "7.1"


class _Client:
    def __init__(self, antworten):
        self.antworten = antworten

    def get(self, url, **kw):
        html = self.antworten.get(url, "")
        return Page(url=url, status=200 if html else 404, headers={}, html=html,
                    elapsed_ms=1, bytes=len(html), final_url=url)


def test_beispielseite_am_text_nicht_am_status():
    """Soft-404: Jede Adresse liefert die Startseite mit 200."""
    start = "<h1>Willkommen im Shop</h1>"
    client = _Client({f"https://x.de{p}": start for p in wp_standard.PFADE})
    assert wp_standard.finden(client, "https://x.de/", []) == []
    client.antworten["https://x.de/beispiel-seite/"] = (
        "<p>Dies ist eine Beispiel-Seite. Sie unterscheidet sich von Beiträgen</p>")
    funde = wp_standard.finden(client, "https://x.de/", [])
    assert [(u, a) for u, a, _ in funde] == [("https://x.de/beispiel-seite/",
                                              "Beispiel-Seite")]
