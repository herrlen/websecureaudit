"""SPF, DKIM und DMARC.

Das DNS wird ersetzt, nicht befragt: Ein Test, der von fremden Zonen
abhängt, schlägt irgendwann fehl, ohne dass jemand etwas geändert hat.
"""
from __future__ import annotations

import pytest

from webaudit.checks import mail
from webaudit.models import Severity


@pytest.fixture()
def zone(monkeypatch):
    """Eine gefälschte DNS-Zone: {name: [txt, ...]} plus MX-Namen."""
    eintraege: dict[str, list[str]] = {}
    mit_mx: set[str] = set()

    monkeypatch.setattr(mail, "_txt", lambda name: eintraege.get(name, []))
    monkeypatch.setattr(mail, "_hat_eintrag",
                        lambda name, typ: name in mit_mx and typ == "MX")
    monkeypatch.setattr(mail, "_dns_verfuegbar", lambda: True)
    return eintraege, mit_mx


def ids(befunde):
    return {b.id for b in befunde}


def nach_id(befunde, kennung):
    treffer = [b for b in befunde if b.id == kennung]
    assert treffer, f"{kennung} nicht unter {sorted(ids(befunde))}"
    return treffer[0]


# ------------------------------------------------------------------ SPF
def test_spf_fehlt(zone):
    assert nach_id(mail._spf("beispiel.de"), "mail.spf.missing").severity \
        is Severity.MEDIUM


def test_spf_ordentlich(zone):
    eintraege, _ = zone
    eintraege["beispiel.de"] = ["v=spf1 include:_spf.hoster.de -all"]
    befund = nach_id(mail._spf("beispiel.de"), "mail.spf.ok")
    assert befund.severity is Severity.OK
    assert "-all" in befund.title


def test_spf_ohne_all_ist_kein_schutz(zone):
    eintraege, _ = zone
    eintraege["beispiel.de"] = ["v=spf1 include:_spf.hoster.de"]
    assert nach_id(mail._spf("beispiel.de"), "mail.spf.offen").severity \
        is Severity.HIGH


def test_spf_plus_all(zone):
    eintraege, _ = zone
    eintraege["beispiel.de"] = ["v=spf1 +all"]
    assert nach_id(mail._spf("beispiel.de"), "mail.spf.offen").severity \
        is Severity.HIGH


def test_zwei_spf_eintraege_heben_sich_auf(zone):
    eintraege, _ = zone
    eintraege["beispiel.de"] = ["v=spf1 include:a.de -all",
                                "v=spf1 include:b.de -all"]
    befunde = mail._spf("beispiel.de")
    assert ids(befunde) == {"mail.spf.mehrfach"}
    assert befunde[0].severity is Severity.HIGH


def test_spf_ueber_dem_abfragelimit(zone):
    eintraege, _ = zone
    eintraege["beispiel.de"] = [
        "v=spf1 " + " ".join(f"include:d{i}.de" for i in range(11)) + " -all"]
    befund = nach_id(mail._spf("beispiel.de"), "mail.spf.lookups")
    assert befund.severity is Severity.MEDIUM
    assert "11" in befund.title


def test_spf_genau_am_limit_ist_still(zone):
    eintraege, _ = zone
    eintraege["beispiel.de"] = [
        "v=spf1 " + " ".join(f"include:d{i}.de" for i in range(10)) + " -all"]
    assert "mail.spf.lookups" not in ids(mail._spf("beispiel.de"))


# ------------------------------------------------------------------ DMARC
def test_dmarc_fehlt(zone):
    assert nach_id(mail._dmarc("beispiel.de"), "mail.dmarc.missing").severity \
        is Severity.HIGH


@pytest.mark.parametrize("politik,erwartet", [
    ("reject", Severity.OK),
    ("quarantine", Severity.LOW),
    ("none", Severity.MEDIUM),
])
def test_dmarc_politik(zone, politik, erwartet):
    eintraege, _ = zone
    eintraege["_dmarc.beispiel.de"] = [
        f"v=DMARC1; p={politik}; rua=mailto:dmarc@beispiel.de"]
    assert nach_id(mail._dmarc("beispiel.de"), "mail.dmarc").severity is erwartet


def test_dmarc_ohne_berichtsadresse(zone):
    eintraege, _ = zone
    eintraege["_dmarc.beispiel.de"] = ["v=DMARC1; p=reject"]
    assert nach_id(mail._dmarc("beispiel.de"), "mail.dmarc.rua").severity \
        is Severity.LOW


def test_dmarc_mit_berichtsadresse_schweigt(zone):
    eintraege, _ = zone
    eintraege["_dmarc.beispiel.de"] = ["v=DMARC1; p=reject; rua=mailto:a@b.de"]
    assert "mail.dmarc.rua" not in ids(mail._dmarc("beispiel.de"))


# ------------------------------------------------------------------ DKIM
def test_dkim_gefunden(zone):
    eintraege, _ = zone
    eintraege["google._domainkey.beispiel.de"] = ["v=DKIM1; k=rsa; p=MIGf..."]
    befund = nach_id(mail._dkim("beispiel.de"), "mail.dkim.ok")
    assert befund.severity is Severity.OK
    assert "google._domainkey.beispiel.de" in befund.evidence


def test_dkim_unauffindbar_ist_kein_mangel(zone):
    """Wir haben nur die verbreiteten Selektoren probiert – das ist kein Beweis."""
    befund = nach_id(mail._dkim("beispiel.de"), "mail.dkim.unbekannt")
    assert befund.severity is Severity.INFO
    assert befund.automated is False


# ------------------------------------------------------------------ ganzer Lauf
class _Ctx:
    def __init__(self, base):
        self.base = base


def test_run_nimmt_www_weg(zone):
    eintraege, mit_mx = zone
    eintraege["beispiel.de"] = ["v=spf1 -all"]
    eintraege["_dmarc.beispiel.de"] = ["v=DMARC1; p=reject; rua=mailto:a@b.de"]
    mit_mx.add("beispiel.de")
    befunde = mail.run(_Ctx("https://www.beispiel.de/"))
    assert "mail.spf.ok" in ids(befunde)
    assert "mail.mx.fehlt" not in ids(befunde)


def test_run_meldet_fehlenden_mx(zone):
    befunde = mail.run(_Ctx("https://beispiel.de/"))
    assert nach_id(befunde, "mail.mx.fehlt").severity is Severity.INFO


def test_ohne_dnspython_wird_uebersprungen(monkeypatch):
    monkeypatch.setattr(mail, "_dns_verfuegbar", lambda: False)
    befunde = mail.run(_Ctx("https://beispiel.de/"))
    assert ids(befunde) == {"mail.dns.fehlt"}


@pytest.mark.parametrize("ziel", ["http://127.0.0.1:8080/", "http://[::1]/"])
def test_nackte_ip_hat_keine_mailrichtlinie(zone, ziel):
    """Es gibt keine Zone, in der SPF oder DMARC stehen könnte."""
    assert mail.run(_Ctx(ziel)) == []
