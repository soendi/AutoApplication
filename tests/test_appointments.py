from __future__ import annotations

from datetime import datetime

from autoapplication.core.appointments import (
    NextSteps,
    calendar_name,
    calendar_text,
    extract_next_steps,
    find_date,
    find_time,
    next_steps_from_replies,
)

EINLADUNG = """Guten Tag

Wir laden Sie herzlich zu einem Vorstellungsgespräch ein.

Termin: Montag, 12. Januar 2026, 14:00 Uhr
Ort: Muster AG, Hauptstrasse 1, 9500 Wil
Ihre Ansprechpartnerin: Frau Meier
Bitte bringen Sie Ihren Lebenslauf und die Zeugnisse mit.
Für die Zusage gilt eine Frist: bis 20.12.2026.
"""


def test_next_steps_are_read_from_an_invitation() -> None:
    steps = extract_next_steps(EINLADUNG)
    assert steps.start == "2026-01-12T14:00"
    assert steps.when_text == "12.01.2026 14:00"
    assert steps.location == "Muster AG, Hauptstrasse 1, 9500 Wil"
    assert steps.contact == "Frau Meier"
    assert "Lebenslauf" in steps.documents
    assert "Zeugnisse" in steps.documents
    assert steps.deadline == "2026-12-20"
    assert steps.found


def test_date_does_not_take_the_time_from_a_date() -> None:
    assert find_time("Termin am 20.12.2026") == ""
    assert find_time("um 14.30 Uhr") == "14:30"
    assert find_time("um 9 Uhr") == "09:00"
    assert find_date("am 20.12.2026 und am 12.01.2027") == "2026-12-20"


def test_video_link_is_recognised() -> None:
    steps = extract_next_steps(
        "Das Gespräch findet am 3. Februar 2026 um 10:00 statt: "
        "https://teams.microsoft.com/l/meetup-join/abc"
    )
    assert steps.start == "2026-02-03T10:00"
    assert steps.video_url.startswith("https://teams.microsoft.com/")


def test_empty_mail_has_nothing_to_confirm() -> None:
    steps = extract_next_steps("Vielen Dank für Ihre Bewerbung.")
    assert not steps.found


def test_calendar_file_contains_reminder() -> None:
    steps = NextSteps(
        start="2026-01-12T14:00",
        location="Muster AG, Wil",
        contact="Frau Meier",
        documents=("Lebenslauf", "Zeugnisse"),
    )
    text = calendar_text(
        steps,
        company="Muster AG",
        title="Sachbearbeiter",
        now=datetime(2026, 1, 2, 9, 0),
    )
    assert "BEGIN:VEVENT" in text
    assert "DTSTART:20260112T140000" in text
    assert "DTEND:20260112T150000" in text
    assert "TRIGGER:-P2D" in text
    assert "SUMMARY:Vorstellungsgespräch" in text
    assert "LOCATION:Muster AG\\, Wil" in text
    # Lange Zeilen faltet RFC 5545; fuer die Pruefung die Faltung aufloesen.
    unfolded = text.replace("\r\n ", "")
    assert "Mitbringen: Lebenslauf\\, Zeugnisse" in unfolded
    assert "Videolink" not in unfolded
    assert text.count("END:VEVENT") == 1
    assert calendar_name("Muster AG", steps) == "termin-2026-01-12-Muster-AG.ics"


def test_newest_invitation_wins() -> None:
    replies = [
        {
            "received_at": "2026-01-02T10:00:00",
            "kind": "absage",
            "body": "Leider müssen wir absagen.",
        },
        {
            "received_at": "2026-01-03T10:00:00",
            "kind": "einladung",
            "body": EINLADUNG,
        },
    ]
    steps = next_steps_from_replies(replies)
    assert steps.start == "2026-01-12T14:00"
