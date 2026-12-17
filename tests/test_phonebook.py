"""Tests fuer das Telefonbuch: Suchtext und Adresszeilen lesen."""

from __future__ import annotations

from urllib.parse import parse_qs, urlsplit

import pytest

from autoapplication.core import phonebook


def atom(entries: list[str]) -> bytes:
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<feed xmlns="http://www.w3.org/2005/Atom" '
        'xmlns:tel="http://tel.search.ch/1.0">' + "".join(entries) + "</feed>"
    ).encode()


def test_special_characters_do_not_reach_the_phonebook():
    assert (
        phonebook.clean_query("Müller & Söhne AG, St. Gallen")
        == "Müller Söhne AG St Gallen"
    )


def test_street_zip_and_city_from_the_address_line():
    assert phonebook.content_address(
        "Telefon 044 123 45 67, Bahnhofstrasse 1, 8001 Zürich"
    ) == ("Bahnhofstrasse 1", "8001", "Zürich")


def test_multiline_content_is_read_from_the_feed():
    entries = phonebook.parse_entries(
        atom(
            [
                "<entry><title>SFS Group Schweiz AG</title><content>"
                "SFS Group Schweiz AG\nRosenbergsaustrasse 4\n"
                "9435 Heerbrugg SG\n*071 727 51 51</content></entry>"
            ]
        )
    )
    assert entries[0].street == "Rosenbergsaustrasse 4"
    assert entries[0].zip == "9435"
    assert entries[0].city == "Heerbrugg"


def test_multiline_address_line_with_canton_code():
    assert phonebook.content_address(
        "SFS Group Schweiz AG\nDistribution & Logistics\n"
        "Rosenbergsaustrasse 4\n9435 Heerbrugg SG\n*071 727 51 51"
    ) == ("Rosenbergsaustrasse 4", "9435", "Heerbrugg")


def test_address_line_after_the_city_and_without_street():
    assert phonebook.content_address(
        "Hauptstrasse 5, 9469 Haag (Rheintal)"
    ) == ("Hauptstrasse 5", "9469", "Haag (Rheintal)")
    assert phonebook.content_address(
        "Telefon 044 123 45 67, 8001 Zürich"
    ) == ("", "8001", "Zürich")


def test_structured_fields_with_api_key_are_read():
    entries = phonebook.parse_entries(
        atom(
            [
                "<entry><title>Muster AG</title>"
                "<tel:street>Bahnhofstrasse</tel:street>"
                "<tel:streetno>1</tel:streetno>"
                "<tel:zip>8001</tel:zip>"
                "<tel:city>Zürich</tel:city></entry>"
            ]
        )
    )
    assert len(entries) == 1
    assert entries[0].street == "Bahnhofstrasse 1"
    assert entries[0].zip == "8001"
    assert entries[0].city == "Zürich"
    assert entries[0].ready


def test_lookup_needs_the_company_name_in_the_hit():
    def fetch(url: str, timeout: float) -> bytes:
        return atom(
            [
                "<entry><title>Andere Firma AG</title>"
                "<content>Bahnhofstrasse 1, 8001 Zürich</content></entry>"
            ]
        )

    assert phonebook.lookup_company("Muster AG", fetch=fetch) is None


def test_lookup_returns_the_matching_company():
    def fetch(url: str, timeout: float) -> bytes:
        return atom(
            [
                "<entry><title>Andere Firma AG</title>"
                "<content>Bahnhofstrasse 1, 8001 Zürich</content></entry>",
                "<entry><title>Muster AG</title>"
                "<content>Telefon 044 123 45 67, Seestrasse 9, "
                "8004 Zürich</content></entry>",
            ]
        )

    entry = phonebook.lookup_company("Muster AG", "Zürich", fetch=fetch)
    assert entry is not None
    assert (entry.street, entry.zip) == ("Seestrasse 9", "8004")


def test_lookup_respects_the_place():
    def fetch(url: str, timeout: float) -> bytes:
        return atom(
            [
                "<entry><title>Muster AG</title>"
                "<content>Seestrasse 9, 8004 Zürich</content></entry>"
            ]
        )

    assert phonebook.lookup_company("Muster AG", "Bern", fetch=fetch) is None


def test_lookup_without_place_finds_town_with_the_same_postal_code():
    calls: list[dict[str, list[str]]] = []

    def fetch(url: str, timeout: float) -> bytes:
        params = parse_qs(urlsplit(url).query)
        calls.append(params)
        if params.get("wo"):
            return atom([])
        return atom(
            [
                "<entry><title>Muster AG</title>"
                "<content>Bahnhofstrasse 1, 9000 St. Gallen</content></entry>",
                "<entry><title>Muster AG</title>"
                "<content>Werkstrasse 7, 9450 Lüchingen</content></entry>",
            ]
        )

    entry = phonebook.lookup_company(
        "Muster AG", "Altstätten", fetch=fetch, zip_code="9450"
    )

    assert entry is not None
    assert (entry.street, entry.zip, entry.city) == (
        "Werkstrasse 7",
        "9450",
        "Lüchingen",
    )
    assert any(call.get("wo") == ["Altstätten"] for call in calls)
    assert any("wo" not in call for call in calls)


def test_unreadable_answer_raises_phonebook_error():
    with pytest.raises(phonebook.PhonebookError):
        phonebook.parse_entries(b"kein xml")
