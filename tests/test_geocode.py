from __future__ import annotations

import json
import urllib.error
import urllib.parse

import pytest

from autoapplication.core.geocode import (
    GeocodeError,
    address_ready,
    address_text,
    geocode_address,
    place_for_postal_code,
    postal_codes_for_place,
    postal_codes_for_street,
    town_coordinates,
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


def test_address_needs_street_and_zip_or_place() -> None:
    assert address_ready("Rietstrasse 1", "9436", "")
    assert address_ready("Rietstrasse 1", "", "Balgach")
    assert address_ready("Rietstrasse 1", "9436", "Balgach")
    assert not address_ready("Rietstrasse 1", "", "")
    assert not address_ready("", "9436", "Balgach")


def test_street_alone_is_not_geocoded() -> None:
    def fetch(url: str, timeout: float) -> bytes:
        raise AssertionError("nur mit Strasse darf keine Anfrage laufen")

    assert geocode_address("Rietstrasse 1", "", "", fetch=fetch) is None
    assert geocode_address("", "9436", "Balgach", fetch=fetch) is None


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


def test_place_for_postal_code_reads_the_town() -> None:
    calls: list[str] = []

    def fetch(url: str, timeout: float) -> bytes:
        calls.append(url)
        return json.dumps(
            {
                "results": [
                    {"weight": 100, "attrs": {"label": "<b>9436 - Balgach</b>"}}
                ]
            }
        ).encode("utf-8")

    assert place_for_postal_code("9436", fetch=fetch) == "Balgach"
    assert calls and "searchText=9436" in calls[0]
    assert "origins=zipcode" in calls[0]


def test_place_for_postal_code_needs_four_digits() -> None:
    def fetch(url: str, timeout: float) -> bytes:
        raise AssertionError("ohne vierstellige PLZ darf nichts laufen")

    assert place_for_postal_code("943", fetch=fetch) is None
    assert place_for_postal_code("", fetch=fetch) is None


def test_postal_codes_collects_every_code_for_street_and_place() -> None:
    calls: list[str] = []

    def fetch(url: str, timeout: float) -> bytes:
        calls.append(url)
        return json.dumps(
            {
                "results": [
                    {
                        "weight": 7,
                        "attrs": {
                            "label": "Birmensdorferstrasse 1 <b>8003 Zürich</b>"
                        },
                    },
                    {
                        "weight": 7,
                        "attrs": {
                            "label": "Birmensdorferstrasse 1 <b>8004 Zürich</b>"
                        },
                    },
                    {
                        "weight": 4,
                        "attrs": {
                            "label": "Birmensdorferstrasse 1 <b>8003 Zürich</b>"
                        },
                    },
                    # Fuzzy-Treffer in einer anderen Stadt: untauglich.
                    {
                        "weight": 1548,
                        "attrs": {"label": "Dorfstrasse 1 <b>8400 Winterthur</b>"},
                    },
                ]
            }
        ).encode("utf-8")

    codes = postal_codes_for_street(
        "Birmensdorferstrasse 1", "Zürich", fetch=fetch
    )

    assert codes == ["8003", "8004"]
    assert calls and "origins=address" in calls[0]


def test_postal_codes_for_place_forgives_a_typo() -> None:
    # «Rapperswi-Jona» fehlt ein «l»: das ist dieselbe Gemeinde, also 8645.
    def fetch(url: str, timeout: float) -> bytes:
        return json.dumps(
            {
                "results": [
                    {
                        "weight": 7,
                        "attrs": {
                            "label": "Bahnhofstrasse 1 <b>8645 Rapperswil-Jona</b>"
                        },
                    }
                ]
            }
        ).encode("utf-8")

    assert postal_codes_for_place("Rapperswi-Jona", fetch=fetch) == ["8645"]


def test_postal_codes_for_place_retries_with_the_official_spelling() -> None:
    # Das Adressverzeichnis findet den Tippfehler nicht; die amtliche
    # Schreibweise bringt die PLZ.
    calls: list[str] = []

    def fetch(url: str, timeout: float) -> bytes:
        calls.append(url)
        text = urllib.parse.unquote(url)
        # Nur das Adressverzeichnis scheitert am Tippfehler; die Namenssuche
        # findet die amtliche Schreibweise.
        if "origins=address" in text and "Rapperswi-Jona" in text:
            return json.dumps({"results": []}).encode("utf-8")
        return json.dumps(
            {
                "results": [
                    {
                        "weight": 5,
                        "attrs": {
                            "label": "<b>Rapperswil-Jona (SG)</b>",
                            "origin": "gg25",
                        },
                    },
                    {
                        "weight": 7,
                        "attrs": {
                            "label": "Bahnhofstrasse 1 <b>8645 Rapperswil-Jona</b>"
                        },
                    },
                ]
            }
        ).encode("utf-8")

    assert postal_codes_for_place("Rapperswi-Jona", fetch=fetch) == ["8645"]
    # Erste Suche, amtliche Schreibweise, zweite Suche.
    assert len(calls) == 3


def test_postal_codes_need_street_and_place() -> None:
    def fetch(url: str, timeout: float) -> bytes:
        raise AssertionError("ohne Strasse und Ort darf nichts laufen")

    assert postal_codes_for_street("", "Balgach", fetch=fetch) == []
    assert postal_codes_for_street("Rietstrasse 1", "", fetch=fetch) == []


def test_geocode_reports_a_failed_request() -> None:
    def fetch(url: str, timeout: float) -> bytes:
        raise urllib.error.HTTPError(url, 503, "Service Unavailable", {}, None)

    with pytest.raises(GeocodeError, match="503"):
        geocode_address("Neugasse 1", "9436", "Balgach", fetch=fetch)


def test_town_coordinates_use_the_centre_of_the_postal_code() -> None:
    calls: list[str] = []

    def fetch(url: str, timeout: float) -> bytes:
        calls.append(url)
        return json.dumps(
            {
                "results": [
                    {
                        "weight": 100,
                        "attrs": {
                            "label": "<b>9436 - Balgach</b>",
                            "lat": 47.405067443847656,
                            "lon": 9.60626220703125,
                        },
                    }
                ]
            }
        ).encode("utf-8")

    result = town_coordinates("9436", "Balgach", fetch=fetch)

    assert result is not None
    assert float(result.latitude) == pytest.approx(47.405067443847656)
    assert "searchText=9436" in calls[0]
    assert "origins=zipcode" in calls[0]


def test_town_coordinates_without_postal_code_use_the_place() -> None:
    def fetch(url: str, timeout: float) -> bytes:
        return json.dumps(
            {
                "results": [
                    {
                        "weight": 100,
                        "attrs": {
                            "label": "<i>Ort</i> <b>Balgach (SG)</b> - Balgach",
                            "lat": 47.405,
                            "lon": 9.606,
                        },
                    }
                ]
            }
        ).encode("utf-8")

    assert town_coordinates("", "Balgach", fetch=fetch) is not None
    assert town_coordinates("", "", fetch=fetch) is None
