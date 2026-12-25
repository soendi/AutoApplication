"""Briefe nennen nur Erfahrung, die der Benutzer selbst eingetragen hat."""

from __future__ import annotations

import json
from datetime import date

import pytest

from autoapplication.core import templates as templates_module
from autoapplication.core.models import Job
from autoapplication.core.templates import (
    load_defaults,
    load_templates,
    render_mail,
    save_templates,
)
from autoapplication.core.text import career_lines, career_tasks, experience_sentence

TODAY = date(2026, 12, 25)
CAREER = (
    "seit 2024: Koch, Hotel Krone – Menüplanung, Warenbestellung\n"
    "2018–2023: Lagerist, Beta AG – Kommissionierung, Stapler (Kat. B, D), "
    "Inventur\n"
    "2015–2017: Verkäufer, Gamma AG – Kassendienst\n"
    "2010–2014: Kurier, Delta AG – Zustellung"
)
LETTERS = [item for item in load_defaults() if not item.follow_up]


def _job(description: str = "") -> Job:
    return Job(
        id="ostjob:1",
        source="ostjob",
        source_id="1",
        title="Mitarbeiter",
        company="Muster AG",
        city="Balgach",
        description=description,
    )


@pytest.mark.parametrize("template", LETTERS, ids=lambda item: item.id)
def test_templates_claim_no_experience_of_their_own(template) -> None:
    # Reste aus dem Lebenslauf, fuer den die Vorlagen einmal geschrieben waren.
    for claim in (
        "Ich habe ",
        "habe ich",
        "Ich war ",
        "heutigen Tätigkeit",
        "heutigen Stelle",
        "Früher ",
        "Zuvor ",
        "vertraut",
        "seit Jahren",
        "Kassen",
        "Export",
        "Spedition",
        "Gastronomie-",
        "{erfahrung}",
    ):
        assert claim not in template.body, claim
    assert template.body.count("{aufgaben}") == 1


@pytest.mark.parametrize("template", LETTERS, ids=lambda item: item.id)
def test_every_letter_uses_the_own_career(template) -> None:
    _subject, body = render_mail(template, {"werdegang": CAREER}, _job())
    assert "Heute arbeite ich als Koch bei Hotel Krone." in body
    assert "Menüplanung und Warenbestellung" in body
    assert "  " not in body and "{" not in body


def test_tasks_matching_the_ad_go_first() -> None:
    # Erwähnt werden hoechstens zwei der drei juengsten Stationen.
    text = career_tasks(CAREER, "Kommissionierung und Kassendienst", TODAY)
    assert text == (
        "Zu meinen Aufgaben als Lagerist gehörten Kommissionierung, Stapler "
        "(Kat. B, D) und Inventur. Zu meinen Aufgaben als Verkäufer gehörte "
        "Kassendienst."
    )
    assert "Zustellung" not in career_tasks(CAREER, "Zustellung", TODAY)


def test_nothing_is_invented_without_tasks() -> None:
    assert career_tasks("", "Lager", TODAY) == ""
    assert career_tasks("seit 2024: Koch, Hotel Krone", "Koch", TODAY) == ""
    assert career_tasks("1999–2002: Ausbildung zum Koch – Küche", "", TODAY) == ""


def test_own_sentences_stay_as_written() -> None:
    line = "seit 2024: Koch, Hotel Krone – Ich plane die Menüs."
    assert career_tasks(line, "", TODAY) == "Ich plane die Menüs."


def test_stations_are_sorted_whatever_the_order_in_the_table() -> None:
    lines = CAREER.splitlines()
    assert career_lines("\n".join(reversed(lines)), TODAY) == lines
    # Ohne lesbaren Zeitraum bleibt die eigene Reihenfolge.
    assert career_lines("Koch, A\n2010–2014: Kurier, B") == [
        "Koch, A",
        "2010–2014: Kurier, B",
    ]


def test_an_ended_job_is_not_called_the_current_one() -> None:
    template = next(item for item in LETTERS if item.id == "lager")
    _subject, body = render_mail(
        template, {"werdegang": "2018–2023: Lagerist, Beta AG"}, _job()
    )
    assert "Zuletzt arbeitete ich als Lagerist bei Beta AG." in body
    assert "Heute arbeite ich" not in body


def test_experience_comes_from_the_profile() -> None:
    assert experience_sentence("12") == "Ich bringe zwölf Jahre Berufserfahrung mit."
    assert experience_sentence("21") == "Ich bringe 21 Jahre Berufserfahrung mit."
    assert experience_sentence("1") == experience_sentence("") == ""


def test_update_replaces_unchanged_texts_and_keeps_edited_ones(
    tmp_path, monkeypatch
) -> None:
    path = tmp_path / "vorlagen.json"
    old = load_defaults()
    lager = next(item for item in old if item.id == "lager")
    bau = next(item for item in old if item.id == "bau")
    lager.body, lager.keywords, lager.revision = "Alter Text", ["Eigenes"], 15
    bau.body, bau.revision = "Von mir geändert", 15
    save_templates(path, old)
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["version"] = 14
    path.write_text(json.dumps(payload), encoding="utf-8")
    monkeypatch.setattr(
        templates_module,
        "_previous_bodies",
        lambda: {"lager": templates_module._fingerprint("Alter Text")},
    )
    loaded = {item.id: item for item in load_templates(path)}
    assert "{aufgaben}" in loaded["lager"].body
    assert loaded["lager"].keywords == ["Eigenes"]
    assert loaded["bau"].body == "Von mir geändert"
