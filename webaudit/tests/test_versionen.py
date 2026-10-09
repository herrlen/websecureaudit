"""Versionserkennung: eine Version je Komponente, aus der besten Quelle.

Anlass: charcoal24.com am 09.10.2026. `jquery.blockUI.min.js?ver=2.7.0-wc.11.1.1`
wurde als WooCommerce 2.7.0 gelesen, MailPoet bekam die WordPress-Version.
"""
from __future__ import annotations

from webaudit import fingerprint
from webaudit.models import Page, TechStack


def _seite(html: str) -> Page:
    return Page(url="https://shop.de/", status=200, headers={}, html=html,
                elapsed_ms=1.0, bytes=len(html), final_url="https://shop.de/")


def _stack(*skripte: str, generator: str = "WordPress 7.0.1") -> TechStack:
    kopf = f'<meta name="generator" content="{generator}" />' if generator else ""
    html = kopf + "".join(f'<script src="https://shop.de{s}"></script>'
                          for s in skripte)
    return fingerprint.detect([_seite(html)])


WOO = "/wp-content/plugins/woocommerce/assets/js/"


def test_bundle_suffix_ist_nicht_die_pluginversion():
    stack = _stack(WOO + "jquery-blockui/jquery.blockUI.min.js?ver=2.7.0-wc.11.1.1",
                   WOO + "frontend/add-to-cart.min.js?ver=11.1.1",
                   WOO + "frontend/woocommerce.min.js?ver=11.1.1")
    assert stack.plugins["woocommerce"] == "11.1.1"
    assert stack.ecommerce_version == "11.1.1"
    assert any("2.7.0" in k for k in stack.versionskonflikte)


def test_nur_bundle_suffix_liefert_die_pluginversion():
    stack = _stack(WOO + "jquery-blockui/jquery.blockUI.min.js?ver=2.7.0-wc.11.1.1")
    assert stack.ecommerce_version == "11.1.1"
    assert stack.versionsquellen["woocommerce"] == "bundle"


def test_wordpress_standardversion_ist_keine_pluginversion():
    """Ohne eigene Version hängt WordPress seine an das Asset."""
    stack = _stack("/wp-content/plugins/mailpoet/assets/dist/css/p.css?ver=7.0.1",
                   "/wp-content/plugins/mailpoet/assets/dist/js/public.min.js?ver=5.38.1")
    assert stack.plugins["mailpoet"] == "5.38.1"


def test_mitgelieferte_bibliothek_und_hash_zaehlen_nicht():
    stack = _stack("/wp-content/plugins/wpforms-lite/assets/lib/jquery.validate.min.js?ver=1.21.0",
                   "/wp-content/plugins/wpforms-lite/assets/js/wpforms.min.js?ver=2.0.2",
                   "/wp-content/plugins/wpforms-lite/assets/js/x.js?ver=5aaaf14ec5c83732a54c")
    assert stack.plugins["wpforms-lite"] == "2.0.2"


def test_ohne_brauchbare_angabe_keine_version():
    stack = _stack("/wp-content/plugins/mollie/blocks.js?ver=8ee48e469e9da2765c64")
    assert stack.plugins["mollie"] is None


def test_wordpress_kern_nicht_aus_jquery():
    """Ohne Generator war der erste wp-includes-Treffer oft jQuery 3.7.1."""
    stack = _stack("/wp-includes/js/jquery/jquery.min.js?ver=3.7.1",
                   "/wp-includes/js/wp-emoji-release.min.js?ver=7.0.1",
                   "/wp-includes/js/wp-util.min.js?ver=7.0.1", generator="")
    assert stack.platform_version == "7.0.1"


def test_generator_meta_eines_plugins():
    html = ('<meta name="generator" content="WordPress 7.1.3" />'
            '<meta name="generator" content="Site Kit by Google 1.82.0" />'
            '<link href="https://x.de/wp-content/themes/t/style.css">')
    stack = fingerprint.detect([_seite(html)])
    assert stack.plugins["google-site-kit"] == "1.82.0"
    assert stack.versionsquellen["google-site-kit"] == "generator"


class _Client:
    def __init__(self, readmes: dict[str, str]):
        self.readmes = readmes

    def get(self, url, **kw):
        slug = url.split("/plugins/")[1].split("/")[0]
        text = self.readmes.get(slug, "")
        return Page(url=url, status=200 if text else 404, headers={},
                    html=text, elapsed_ms=1.0, bytes=len(text))


def test_readme_fuellt_nur_luecken():
    stack = TechStack(platform="wordpress", ecommerce="woocommerce",
                      ecommerce_version="11.1.1",
                      plugins={"woocommerce": "11.1.1", "mollie": None})
    fingerprint.readme_versionen(_Client({
        "woocommerce": "=== WooCommerce ===\nStable tag: 11.1.0\n",
        "mollie": "Stable tag: 8.0.4\n"}), "https://shop.de/", stack)
    assert stack.plugins == {"woocommerce": "11.1.1", "mollie": "8.0.4"}
    assert stack.ecommerce_version == "11.1.1"
    assert stack.versionsquellen["mollie"] == "readme"
    assert any("11.1.0" in k for k in stack.versionskonflikte)


def test_woocommerce_nicht_zusaetzlich_in_der_pluginliste():
    from webaudit.checks import currency

    class Intel:
        def latest_wp_plugin(self, slug):
            return {"version": {"woocommerce": "11.2.1", "x": "2.0"}[slug],
                    "last_updated": ""}

    class Ctx:
        stack = TechStack(platform="wordpress", ecommerce="woocommerce",
                          ecommerce_version="11.1.1",
                          plugins={"woocommerce": "11.1.1", "x": "1.0"})
        intel = Intel()

    befunde = currency._wp_plugins(Ctx())
    belege = [e for b in befunde for e in b.evidence]
    assert belege == ["x: 1.0 → 2.0"]
