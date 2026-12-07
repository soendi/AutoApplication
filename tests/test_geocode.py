from __future__ import annotations

import json
import urllib.error

import pytest

from autoapplication.core.geocode import (
    GeocodeError,
    address_text,
    geocode_address,
)


def _payload() -> bytes:
    return json.dumps(
        {
            "fuzzy": "true",
            "results": [
                # Ein Fuzzy-Treffer nennt eine andere Strasse: untauglich.
                {"weight": 1548, "attrs": {"label": "Wegenstrasse 1 <b>9436 Balgach</b>"}},
                # Ein Treffer ohne Koordinaten wird uebersprungen.
                {"weight": 100, "attrs": {"label": "Ohne Koordinaten"}},
                # Andere Hausnummer derselben Strasse: ebenfalls untauglich.
                {"weight": 4, "attrs": {"label": "Neugasse 10 <b>9436 Balgach</b>"}},
                {
                    "weight": 100,
                    "attrs": {
                        "label": "Neugasse 1 <b>9436 Balgach</b>",
                        "lat": 47.40681838989258,
                        "lon": 9.60814380645752,
                    },
                },
            ],
        }
    ).encode("utf-8")


def test_address_text_joins_what_is_there() -> None:
    assert address_text("Neugasse 1", "9436", "Balgach") == (
        "Neugasse 1, 9436 Balgach"
    )
    assert address_text("", "", "Balgach") == "Balgach"
    assert address_text("", "", "") == ""


def test_geocode_reads_the_first_address_with_coordinates() -> None:
    calls: list[str] = []

    def fetch(url: str, timeout: float) -> bytes:
        calls.append(url)
        return _payload()

    result = geocode_address("Neugasse 1", "9436", "Balgach", fetch=fetch)

    assert calls and "searchText=Neugasse+1%2C+9436+Balgach" in calls[0]
    assert "origins=address" in calls[0] and "type=locations" in calls[0]
    assert result is not None
    assert result.label == "Neugasse 1 9436 Balgach"
    assert result.latitude == "47.406818"
    assert result.longitude == "9.608144"


def test_geocode_without_address_asks_nothing() -> None:
    def fetch(url: str, timeout: float) -> bytes:
        raise AssertionError("ohne Adresse darf keine Anfrage laufen")

    assert geocode_address("", "", "  ", fetch=fetch) is None


def test_geocode_without_match_returns_none() -> None:
    def fetch(url: str, timeout: float) -> bytes:
        return json.dumps({"results": []}).encode("utf-8")

    assert geocode_address("", "", "Nirgendwo", fetch=fetch) is None


def test_geocode_ignores_fuzzy_and_foreign_numbers() -> None:
    def fetch(url: str, timeout: float) -> bytes:
        return json.dumps(
            {
                "results": [
                    {
                        "weight": 1548,
                        "attrs": {
                            "label": "Rietstrasse 1 <b>9436 Balgach</b>",
                            "lat": 47.406818,
                            "lon": 9.608144,
                        },
                    },
                    {
                        "weight": 4,
                        "attrs": {
                            "label": "Rietstrasse 10 <b>9436 Balgach</b>",
                            "lat": 47.406900,
                            "lon": 9.608200,
                        },
                    },
                ]
            }
        ).encode("utf-8")

    assert (
        geocode_address("Rietstrasse 1", "9436", "Balgach", fetch=fetch) is None
    )


def test_geocode_reports_a_failed_request() -> None:
    def fetch(url: str, timeout: float) -> bytes:
        raise urllib.error.HTTPError(url, 503, "Service Unavailable", {}, None)

    with pytest.raises(GeocodeError, match="503"):
        geocode_address("Neugasse 1", "9436", "Balgach", fetch=fetch)
