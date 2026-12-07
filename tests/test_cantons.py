from __future__ import annotations

from autoapplication.core.cantons import (
    CANTON_CODES,
    CANTONS,
    canonical_cantons,
    resolve_cantons,
)


def test_every_code_maps_to_a_known_canton() -> None:
    assert len(CANTONS) == 26
    assert set(CANTON_CODES.values()) == set(CANTONS)


def test_codes_and_names_become_the_spelling_of_ostjob() -> None:
    assert resolve_cantons("SG, ZH") == (["St. Gallen", "Zürich"], [])
    assert resolve_cantons("st. gallen, appenzell ausserrhoden") == (
        ["St. Gallen", "Appenzell Ausserrhoden"],
        [],
    )


def test_tessin_is_called_ticino_at_ostjob() -> None:
    assert canonical_cantons("Tessin") == "Ticino"
    assert canonical_cantons("TI") == "Ticino"


def test_other_languages_and_accents_are_understood() -> None:
    assert canonical_cantons("Genève, Vaud, Grigioni") == "Genf, Waadt, Graubünden"
    assert canonical_cantons("zurich") == "Zürich"


def test_brackets_do_not_disturb_the_lookup() -> None:
    assert canonical_cantons("St. Gallen (SG)") == "St. Gallen"


def test_duplicates_are_removed() -> None:
    assert canonical_cantons("Zürich, ZH, zurich") == "Zürich"


def test_unknown_parts_are_kept_and_reported() -> None:
    names, unknown = resolve_cantons("SG, Atlantis, Genf")
    assert names == ["St. Gallen", "Genf"]
    assert unknown == ["Atlantis"]
    assert canonical_cantons("SG, Atlantis") == "St. Gallen, Atlantis"


def test_empty_input_stays_empty() -> None:
    assert resolve_cantons("  ,  ") == ([], [])
    assert canonical_cantons("") == ""
