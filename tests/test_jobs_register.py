"""Spalte «Register»: Quelle und die vom Abgleich ergänzten Felder."""

from __future__ import annotations

import json

from autoapplication.ui.jobs import (
    COLUMNS,
    _sort_value,
    format_uid,
    register_detail,
)


def _row(info=None, **extra):
    raw = {"company": {"name": "Muster Logistik AG"}}
    if info is not None:
        raw["register"] = info
    return {
        "id": "ostjob:1",
        "source": "ostjob",
        "source_id": "1",
        "title": "Speditionskaufmann",
        "company": "Muster Logistik AG",
        "raw": json.dumps(raw),
        **extra,
    }


def test_column_shows_source_and_what_was_added() -> None:
    label, tip = register_detail(
        _row(
            {
                "uid": "CHE105801551",
                "legal_seat": "Kriens",
                "canton": "Luzern",
                "source": "lindas",
                "added": ["street", "canton"],
            }
        )
    )
    assert label == "LINDAS"
    assert "Handelsregister: LINDAS" in tip
    assert "UID: CHE-105.801.551" in tip
    assert "Sitz: Kriens" in tip
    assert "Kanton: Luzern" in tip
    assert "Ergänzt: Adresse, Kanton" in tip


def test_zefix_is_named_as_source() -> None:
    label, tip = register_detail(
        _row({"uid": "CHE475198431", "source": "zefix", "added": ["company", "zip"]})
    )
    assert label == "Zefix"
    assert "Handelsregister: Zefix" in tip
    assert "Ergänzt: Name, PLZ" in tip


def test_row_without_register_stays_empty() -> None:
    assert register_detail(_row()) == ("", "")


def test_row_without_the_added_list_only_names_the_source() -> None:
    # Ältere Zeilen kennen noch nicht, welche Felder ergänzt wurden.
    label, tip = register_detail(
        _row({"uid": "CHE102753938", "source": "lindas", "legal_seat": "Bern"})
    )
    assert label == "LINDAS"
    assert "Abgleich gespeichert" in tip
    assert "Sitz: Bern" in tip


def test_no_change_is_stated_plainly() -> None:
    _label, tip = register_detail(
        _row({"uid": "CHE102753938", "source": "lindas", "added": []})
    )
    assert "Keine Ergänzung nötig" in tip


def test_lidas_address_is_only_information_when_the_zip_does_not_match() -> None:
    _label, tip = register_detail(
        _row(
            {
                "uid": "CHE105801551",
                "legal_seat": "Aarau",
                "canton": "Aargau",
                "source": "lindas",
                "matched": False,
                "address": {
                    "street": "Bahnhofstrasse 29",
                    "zip": "5000",
                    "city": "Aarau",
                    "canton": "Aargau",
                },
                "added": [],
            }
        )
    )
    assert "Adresse (LINDAS): Bahnhofstrasse 29, 5000 Aarau" in tip
    assert "Nicht übernommen" in tip


def test_a_matching_lidas_address_is_shown_without_a_warning() -> None:
    _label, tip = register_detail(
        _row(
            {
                "uid": "CHE105801551",
                "source": "lindas",
                "matched": True,
                "address": {
                    "street": "Spühlstrasse 4",
                    "zip": "9016",
                    "city": "St. Gallen",
                    "canton": "St. Gallen",
                },
                "added": ["street"],
            }
        )
    )
    assert "Adresse (LINDAS): Spühlstrasse 4, 9016 St. Gallen" in tip
    assert "Nicht übernommen" not in tip


def test_uid_is_formatted_for_reading() -> None:
    assert format_uid("CHE105801551") == "CHE-105.801.551"
    assert format_uid("CHE-105.801.551") == "CHE-105.801.551"
    assert format_uid("") == ""


def test_register_column_is_sortable() -> None:
    column = COLUMNS.index("Register")
    row = _row({"uid": "CHE105801551", "source": "lindas", "added": ["street"]})
    assert _sort_value((row, [], [], 50), column) == "lindas"
    assert _sort_value((_row(), [], [], 50), column) == ""
