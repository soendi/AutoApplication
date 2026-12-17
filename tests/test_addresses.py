"""Tests fuer den Adressabgleich: PLZ, Ort und Strasse ergaenzen."""

from __future__ import annotations

import json
from urllib.parse import parse_qs, urlsplit

from autoapplication.core import phonebook
from autoapplication.core.addresses import (
    ADDRESS_VERIFIED,
    AddressLookup,
    address_verdict,
    contact_address_verdict,
    parse_place,
    same_place,
)

ZIP_PLACES = {
    "8001": "Zürich",
    "8004": "Zürich",
    "8645": "Jona",
    "9000": "St. Gallen",
    "9016": "St. Gallen",
    "8887": "Mels",
    "9532": "Rickenbach b. Wil",
    "9469": "Haag (Rheintal)",
}

SPELLINGS = {
    "Haag": "Haag (Rheintal)",
    "Jona": "Jona",
    "Rapperswil-Jona": "Rapperswil-Jona",
    "Rapperswi-Jona": "Rapperswil-Jona",
    "St. Gallen": "St. Gallen",
    "Zürich": "Zürich",
}

ADDRESSES = {
    "Haag": [("9469", "Haag (Rheintal)")],
    "Jona": [("8645", "Jona")],
    "Rapperswil-Jona": [("8645", "Jona")],
    "Zürich": [("8001", "Zürich"), ("8004", "Zürich")],
    # «Standort(e)» einer Anzeige: die Strasse gibt es nur in St. Gallen.
    "Rorschacher Strasse 154 St. Gallen": [("9000", "St. Gallen")],
    "Schuppisstrasse 7 St. Gallen": [("9016", "St. Gallen")],
}


def make_geo():
    """Geoportal nachbilden: PLZ, Ortsnamen und Adressen."""
    calls: list[tuple[str, str]] = []

    def fetch(url: str, timeout: float) -> bytes:
        params = parse_qs(urlsplit(url).query)
        text = params["searchText"][0]
        origins = params.get("origins", [""])[0]
        calls.append((text, origins))
        results: list[dict[str, object]] = []
        if origins == "zipcode":
            place = ZIP_PLACES.get(text)
            if place:
                results = [
                    {
                        "attrs": {
                            "label": f"<b>{text} - {place}</b>",
                            "origin": "zipcode",
                        },
                        "weight": 100,
                    }
                ]
        elif origins == "address":
            results = [
                {
                    "attrs": {
                        "label": f"{text} <b>{code} {place}</b>",
                        "origin": "address",
                    },
                    "weight": 9,
                }
                for code, place in ADDRESSES.get(text, [])
            ]
        else:
            spelling = SPELLINGS.get(text)
            if spelling:
                results = [
                    {
                        "attrs": {
                            "label": f"<b>{spelling} (SG)</b>",
                            "origin": "gg25",
                        },
                        "weight": 100,
                    }
                ]
        return json.dumps({"results": results}).encode()

    return fetch, calls


def atom(entries: list[dict[str, str]]) -> bytes:
    """Atom-Antwort des Telefonbuchs nachbilden."""
    parts = [
        '<?xml version="1.0" encoding="utf-8"?>',
        '<feed xmlns="http://www.w3.org/2005/Atom">',
    ]
    for entry in entries:
        parts.append(
            "<entry><title>{}</title><content>{}</content></entry>".format(
                entry.get("name", ""), entry.get("content", "")
            )
        )
    parts.append("</feed>")
    return "".join(parts).encode()


def make_phone(entries):
    """Telefonbuch nachbilden; ``entries`` ordnet Suchtext den Treffern zu."""
    calls: list[dict[str, list[str]]] = []

    def fetch(url: str, timeout: float) -> bytes:
        params = parse_qs(urlsplit(url).query)
        calls.append(params)
        return atom(entries.get(params["was"][0], []))

    return fetch, calls


def test_manual_address_stays_green_and_is_never_overwritten():
    job = {
        "street": "Murgtalstrasse 61",
        "zip": "9542",
        "city": "Münchwilen",
        "raw": json.dumps(
            {
                "address_manual": True,
                "contact_address_manual": True,
                "address_check": {
                    "key": "murgtalstrasse 61|9542|münchwilen",
                    "status": "wrong",
                    "reason": "Amtliche Hausadresse im Geoportal nicht gefunden.",
                },
            }
        ),
    }
    status, tip = address_verdict(job)
    assert status == ADDRESS_VERIFIED
    assert "Manuell geprüft" in tip
    assert "nicht mehr aus dem Internet" in tip
    contact_status, contact_tip = contact_address_verdict(job)
    assert contact_status == ADDRESS_VERIFIED
    assert "Manuell geprüft" in contact_tip


def test_typo_in_city_is_corrected_with_its_postal_code():
    fetch, _ = make_geo()
    done = AddressLookup(fetch=fetch).complete(
        zip_code="8645", city="Rapperswi-Jona"
    )
    assert done.zip == "8645"
    assert done.city == "Rapperswil-Jona"


def test_place_with_canton_keeps_only_the_place():
    fetch, _ = make_geo()
    done = AddressLookup(fetch=fetch).complete(city="Haag, St. Gallen, CH")
    assert done.zip == "9469"
    assert done.city == "Haag"


def test_missing_postal_code_is_filled_from_the_place():
    fetch, _ = make_geo()
    done = AddressLookup(fetch=fetch).complete(city="Jona")
    assert (done.zip, done.city) == ("8645", "Jona")


def test_several_postal_codes_ask_the_phonebook():
    geo_fetch, _ = make_geo()
    phone_fetch, calls = make_phone(
        {
            "Muster AG": [
                {
                    "name": "Muster AG",
                    "content": "Telefon 044 123 45 67, Bahnhofstrasse 1, "
                    "8001 Zürich",
                }
            ]
        }
    )
    done = AddressLookup(fetch=geo_fetch, phone_fetch=phone_fetch).complete(
        company="Muster AG", city="Zürich"
    )
    assert done.zip == "8001"
    assert calls and calls[0]["wo"] == ["Zürich"]


def test_missing_street_comes_from_the_phonebook():
    geo_fetch, _ = make_geo()
    phone_fetch, calls = make_phone(
        {
            "Muster AG": [
                {
                    "name": "Muster AG",
                    "content": "Telefon 044 123 45 67, Bahnhofstrasse 1, "
                    "8001 Zürich",
                }
            ]
        }
    )
    done = AddressLookup(fetch=geo_fetch, phone_fetch=phone_fetch).complete(
        company="Muster AG", zip_code="8001", city="Zürich"
    )
    assert done.street == "Bahnhofstrasse 1"
    assert done.ready
    assert calls[0]["was"] == ["Muster AG"]


def test_a_place_name_in_the_street_field_is_replaced_from_the_phonebook():
    geo_fetch, _ = make_geo()
    phone_fetch, _ = make_phone(
        {
            "Coop": [
                {
                    "name": "Coop",
                    "content": "Grossfeldstrasse 63, 8887 Mels",
                }
            ]
        }
    )
    done = AddressLookup(fetch=geo_fetch, phone_fetch=phone_fetch).complete(
        company="Coop Restaurant",
        street="Pizolcenter Restaurant",
        zip_code="8887",
        city="Mels",
    )
    assert (done.street, done.zip, done.city) == (
        "Grossfeldstrasse 63",
        "8887",
        "Mels",
    )


def test_phonebook_finds_the_branch_when_the_name_has_a_legal_form():
    geo_fetch, _ = make_geo()
    phone_fetch, calls = make_phone(
        {
            "Flexsis": [
                {
                    "name": "Flexsis St. Gallen",
                    "content": "Spühlstrasse 4, 9016 St. Gallen",
                }
            ]
        }
    )
    done = AddressLookup(fetch=geo_fetch, phone_fetch=phone_fetch).complete(
        company="Flexsis AG, St. Gallen",
        zip_code="9000",
        city="St. Gallen",
    )
    assert (done.street, done.zip, done.city) == (
        "Spühlstrasse 4",
        "9016",
        "St. Gallen",
    )
    assert any(call["was"] == ["Flexsis"] for call in calls)


def test_second_phonebook_search_without_place_uses_other_town_same_zip():
    geo_fetch, _ = make_geo()
    phone_calls: list[dict[str, list[str]]] = []

    def phone_fetch(url: str, timeout: float) -> bytes:
        params = parse_qs(urlsplit(url).query)
        phone_calls.append(params)
        if params.get("wo"):
            return atom([])
        return atom(
            [
                {
                    "name": "Muster AG",
                    "content": "Bahnhofstrasse 1, 9000 St. Gallen",
                },
                {
                    "name": "Muster AG",
                    "content": "Werkstrasse 7, 9450 Lüchingen",
                },
            ]
        )

    done = AddressLookup(fetch=geo_fetch, phone_fetch=phone_fetch).complete(
        company="Muster AG",
        zip_code="9450",
        city="Altstätten",
    )

    assert (done.street, done.zip, done.city) == (
        "Werkstrasse 7",
        "9450",
        "Lüchingen",
    )
    assert any(call.get("wo") == ["Altstätten"] for call in phone_calls)
    assert any("wo" not in call for call in phone_calls)


def test_without_a_hit_no_street_is_invented():
    geo_fetch, _ = make_geo()
    phone_fetch, _ = make_phone({})
    done = AddressLookup(fetch=geo_fetch, phone_fetch=phone_fetch).complete(
        company="Niemand AG", zip_code="8001", city="Zürich"
    )
    assert done.street == ""


def test_a_wrong_postal_code_gives_way_to_the_place():
    fetch, _ = make_geo()
    done = AddressLookup(fetch=fetch).complete(zip_code="9000", city="Jona")
    assert (done.zip, done.city) == ("8645", "Jona")


def test_special_characters_are_dropped_in_the_phonebook_query():
    geo_fetch, _ = make_geo()
    urls: list[str] = []

    def phone_fetch(url: str, timeout: float) -> bytes:
        urls.append(url)
        return atom([])

    AddressLookup(fetch=geo_fetch, phone_fetch=phone_fetch).complete(
        company="Müller & Söhne AG, Zürich", zip_code="8001", city="Zürich"
    )
    assert urls and "was=M%C3%BCller+S%C3%B6hne+AG" in urls[0]


def test_phonebook_is_asked_only_once_per_company():
    geo_fetch, _ = make_geo()
    phone_fetch, calls = make_phone(
        {
            "Muster AG": [
                {
                    "name": "Muster AG",
                    "content": "Bahnhofstrasse 1, 8001 Zürich",
                }
            ]
        }
    )
    lookup = AddressLookup(fetch=geo_fetch, phone_fetch=phone_fetch)
    lookup.complete(company="Muster AG", zip_code="8001", city="Zürich")
    lookup.complete(company="Muster AG", zip_code="8001", city="Zürich")
    assert len(calls) == 1


def test_one_place_out_of_a_list_follows_the_postal_code():
    # «Horgen / Lyss / St. Gallen» nennt drei Standorte; die PLZ 9000 gehört
    # zu St. Gallen. Nur dieser eine Ort bleibt stehen.
    fetch, _ = make_geo()
    done = AddressLookup(fetch=fetch).complete(
        zip_code="9000", city="Horgen / Lyss / St. Gallen"
    )

    assert (done.zip, done.city) == ("9000", "St. Gallen")


def test_place_list_with_an_unknown_postal_code_follows_the_street():
    # 9006 ist eine Postfach-PLZ und steht nicht im Adressverzeichnis. Dann
    # belegt die Strasse den Ort: «Rorschacher Strasse 154» gibt es nur in
    # St. Gallen, und dort gilt die PLZ 9000.
    fetch, _ = make_geo()
    done = AddressLookup(fetch=fetch).complete(
        street="Rorschacher Strasse 154",
        zip_code="9006",
        city="Horgen / Lyss / Rotkreuz / St. Gallen",
    )

    assert (done.street, done.zip, done.city) == (
        "Rorschacher Strasse 154",
        "9000",
        "St. Gallen",
    )


def test_place_list_with_an_unknown_postal_code_follows_the_company():
    # Die Strasse des Firmensitzes belegt den Ort; die PLZ kommt aus der
    # Strasse, nicht aus der Postfach-PLZ der Anzeige.
    fetch, _ = make_geo()
    done = AddressLookup(fetch=fetch).complete(
        company="Aproda AG",
        street="Schuppisstrasse 7",
        zip_code="9006",
        city="Horgen / Lyss / Rotkreuz / St. Gallen",
    )

    assert (done.street, done.zip, done.city) == (
        "Schuppisstrasse 7",
        "9016",
        "St. Gallen",
    )


def test_a_place_list_without_a_match_leaves_the_town_empty():
    # Keine Quelle belegt einen der Orte: dann steht dort kein Ort, und die
    # PLZ fällt mit der Strasse weg.
    fetch, _ = make_geo()
    done = AddressLookup(fetch=fetch).complete(
        street="Weg 1", zip_code="8810", city="Horgen / Lyss"
    )

    assert (done.street, done.zip, done.city) == ("", "", "")


def test_street_in_brackets_fills_a_missing_street():
    fetch, _ = make_geo()
    done = AddressLookup(fetch=fetch).complete(city="St. Gallen (Neumarkt 4)")

    assert done.street == "Neumarkt 4"
    assert done.city == "St. Gallen"


def test_a_given_street_wins_over_the_bracket():
    fetch, _ = make_geo()
    done = AddressLookup(fetch=fetch).complete(
        street="Multergasse 3", city="St. Gallen (Neumarkt 4)"
    )

    assert done.street == "Multergasse 3"
    assert done.city == "St. Gallen"


def test_parse_place_splits_place_canton_and_country():
    assert parse_place("Haag, St. Gallen, CH") == ("Haag", "St. Gallen", "CH")
    assert parse_place("Jona") == ("Jona", "", "")


def test_same_place_knows_the_longer_municipality_name():
    assert same_place("Jona", "Rapperswil-Jona")
    assert not same_place("Jona", "Zürich")


def test_same_place_forgives_a_typo():
    # «Rapperswi-Jona» ist nur ein fehlendes «l»: derselbe Ort, dieselbe PLZ.
    assert same_place("Rapperswi-Jona", "Rapperswil-Jona")
    assert not same_place("Rapperswil", "Zürich")


class _TwoZips(AddressLookup):
    """Zwei Orte gleichen Namens: Buchs im Aargau und Buchs im Kanton SG."""

    def zips_for_place(self, name: str) -> list[str]:
        return ["5033", "9470"]

    def place_for_zip(self, code: str) -> str:
        return {"5033": "Buchs", "9470": "Buchs"}.get(code, "")

    def official_place(self, name: str) -> str:
        return "Buchs"


def test_the_canton_in_brackets_picks_the_postal_code():
    # Ohne Kanton bleibt die PLZ offen; mit «(Sankt Gallen)» gilt 9470.
    assert _TwoZips()._zip_for_place("Muster AG", "Buchs") == ""
    assert _TwoZips()._zip_for_place("Muster AG", "Buchs", "SG") == "9470"

    done = _TwoZips().complete(city="Buchs (Sankt Gallen)")
    assert (done.zip, done.city) == ("9470", "Buchs")


class _SpellingOnly(AddressLookup):
    """Ort ohne auffindbare PLZ: nur die Schreibweise ist zu holen."""

    def zips_for_place(self, name: str) -> list[str]:
        return []

    def official_place(self, name: str) -> str:
        return "Rapperswil-Jona"


class _ForeignCode(AddressLookup):
    """Die PLZ stammt aus der Adresse des Jobvermittlers."""

    def place_for_zip(self, code: str) -> str:
        return {"8400": "Winterthur", "9435": "Heerbrugg"}.get(code, "")

    def zips_for_place(self, name: str) -> list[str]:
        return ["9435"] if same_place(name, "Heerbrugg") else []

    def zips_for_street(self, street: str, city: str) -> list[str]:
        return []

    def official_place(self, name: str) -> str:
        return name


def test_a_foreign_postal_code_goes_away_with_its_street():
    # «Untertor 39, 8400» ist die Adresse des Vermittlers in Winterthur.
    # Die Stelle ist in Heerbrugg: nichts davon darf bleiben.
    done = _ForeignCode().complete(
        street="Untertor 39", zip_code="8400", city="Heerbrugg"
    )

    assert (done.street, done.zip, done.city) == ("", "9435", "Heerbrugg")


class _ForeignPhone(AddressLookup):
    """Das Telefonbuch kennt den Vermittler nur am Sitz in Winterthur."""

    def zips_for_place(self, name: str) -> list[str]:
        return []

    def place_for_zip(self, code: str) -> str:
        return ""

    def phone_entry(self, company: str, place: str = "", code: str = ""):
        return phonebook.PhoneEntry(
            name=company, street="Untertor 39", zip="8400", city="Winterthur"
        )


def test_a_phonebook_entry_of_another_town_is_not_used():
    done = _ForeignPhone().complete(company="Universal-Job AG", city="Heerbrugg")

    assert (done.street, done.zip, done.city) == ("", "", "Heerbrugg")


def test_a_misspelled_place_without_postal_code_gets_the_official_spelling():
    # Ohne PLZ bleibt der Ort; der Tippfehler verschwindet trotzdem.
    done = _SpellingOnly().complete(city="Rapperswi-Jona")

    assert (done.zip, done.city) == ("", "Rapperswil-Jona")
