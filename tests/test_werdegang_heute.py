"""«heute» unter «Bis»: Die Station ist die aktuelle Stelle."""

from __future__ import annotations

from datetime import date

import pytest

from autoapplication.core.config import Settings
from autoapplication.core.models import Job
from autoapplication.core.templates import load_defaults, render_mail
from autoapplication.core.text import (
    current_station_key,
    experience_years,
    open_stations,
    station_key,
    werdegang_rows,
    werdegang_text,
)

OLD = "01/2015–06/2019: Lagerist, Alt AG – Kommissionierung"
NEW = "Disponent, Neu AG – Tourenplanung"


@pytest.mark.parametrize(
    "word", ["heute", "Heute", "bis heute", "jetzt", "aktuell", "laufend"]
)
def test_open_words_mean_current_station(word) -> None:
    row = {"von": "07/2019", "bis": word, "firma": "Neu AG", "job": "Disponent"}
    assert werdegang_text([row]) == "seit 07/2019: Disponent, Neu AG"
    assert station_key(row) == "07/2019||Neu AG|Disponent"


@pytest.mark.parametrize(
    "span", ["07/2019–heute", "07/2019 - heute", "07/2019 bis heute", "seit 07/2019–jetzt"]
)
def test_stored_text_is_read_as_current(span) -> None:
    assert open_stations(f"{span}: {NEW}") == f"seit 07/2019: {NEW}"
    row = werdegang_rows(f"{span}: {NEW}")[0]
    assert (row["von"], row["bis"], row["job"]) == ("07/2019", "", "Disponent")


def test_other_lines_stay_untouched() -> None:
    text = f"{OLD}\nseit 2020: Heute-Redaktor, TV AG\n2019 Heute AG\n2018–2019: Jetzt-Coach"
    assert open_stations(text) == text


def test_letter_names_the_current_station(tmp_path) -> None:
    settings = Settings(tmp_path / "einstellungen.json")
    settings.set("profile.werdegang", f"{OLD}\n07/2019–heute: {NEW}")
    profile = settings.profile()
    assert "heute" not in profile["werdegang"]
    job = Job(id="1", source="ostjob", source_id="1", title="Disponent", company="Muster AG")
    for template in load_defaults():
        if template.follow_up:
            continue
        _subject, body = render_mail(template, profile, job)
        assert "–heute" not in body
        assert "Zuletzt arbeitete ich" not in body
        if "{letzte_stelle}" in template.body:
            assert "Disponent bei Neu AG" in body


def test_years_count_until_today() -> None:
    today = date(2026, 12, 25)
    assert experience_years(f"01/2017–heute: {NEW}", today) == 10


def test_old_checkbox_keys_still_match() -> None:
    now = station_key({"von": "08/2025", "firma": "Schule", "job": "Lehre"})
    assert current_station_key("08/2025|heute|Schule|Lehre") == now
    assert current_station_key("||Schule|08/2025–heute: Lehre") == now
    assert current_station_key("2010|2013|Schule|Lehre") == "2010|2013|Schule|Lehre"
