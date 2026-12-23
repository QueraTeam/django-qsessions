from unittest.mock import MagicMock

import pytest

from qsessions.geoip import ip_to_location_info
from qsessions.models import Session


@pytest.fixture
def lite(settings, monkeypatch, tmp_path):
    settings.QSESSIONS_IPINFO_LITE_PATH = tmp_path / "ipinfo_lite.mmdb"
    reader = MagicMock()
    monkeypatch.setattr("maxminddb.open_database", reader)
    return reader


@pytest.mark.parametrize("ip", ["192.0.2.1", "2001:db8::1"])
def test_lite_location(lite, ip, settings, monkeypatch):
    monkeypatch.setattr("qsessions.geoip.HAS_GEOIP2", False)
    db = lite.return_value.__enter__.return_value
    db.get.return_value = {
        "country": "Canada",
        "country_code": "CA",
        "continent": "North America",
        "continent_code": "NA",
        "asn": "AS64500",
        "as_name": "Example",
        "as_domain": "example.org",
    }
    session = Session(ip=ip)
    assert session.location_info == {
        "country_name": "Canada",
        "country_code": "CA",
        "continent_name": "North America",
        "continent_code": "NA",
        "asn": "AS64500",
        "as_name": "Example",
        "as_domain": "example.org",
    }
    lite.assert_called_once_with(settings.QSESSIONS_IPINFO_LITE_PATH)
    db.get.assert_called_once_with(ip)
    lite.return_value.__exit__.assert_called_once()
    assert session.location == "Canada"


def test_lite_without_asn(lite):
    lite.return_value.__enter__.return_value.get.return_value = {"country": "Japan", "country_code": "JP"}
    assert ip_to_location_info("192.0.2.1") == {"country_name": "Japan", "country_code": "JP"}


def test_lite_no_match_does_not_mix_providers(lite):
    lite.return_value.__enter__.return_value.get.return_value = None
    assert Session(ip="89.160.20.112").location is None


@pytest.mark.parametrize("ip", [None, "", "not-an-ip"])
def test_lite_invalid_address(lite, ip):
    assert ip_to_location_info(ip) is None
    lite.assert_not_called()


@pytest.mark.parametrize("contents", [None, b"invalid"])
def test_lite_unavailable(settings, tmp_path, contents):
    path = tmp_path / "lite.mmdb"
    if contents:
        path.write_bytes(contents)
    settings.QSESSIONS_IPINFO_LITE_PATH = path
    with pytest.warns(UserWarning, match="IPinfo Lite"):
        assert Session(ip="89.160.20.112").location is None


def test_lite_missing_dependency(settings, monkeypatch):
    import sys

    settings.QSESSIONS_IPINFO_LITE_PATH = "lite.mmdb"
    monkeypatch.setitem(sys.modules, "maxminddb", None)
    with pytest.warns(UserWarning, match="django-qsessions\\[ipinfo\\]"):
        assert ip_to_location_info("192.0.2.1") is None
