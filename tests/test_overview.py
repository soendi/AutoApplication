"""Übersicht: Kacheln färben sich nach ihrer Zahl ein."""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication

from autoapplication.ui.overview import CARD_FILLS, OverviewPage


class _Settings:
    def flag(self, name: str, default: bool = False) -> bool:
        return default

    def text(self, name: str, default: str = "") -> str:
        return default

    def number(self, name: str, default: float = 0) -> float:
        return default

    def interests(self) -> list[str]:
        return []

    def skills(self) -> list[str]:
        return []

    def ignored_words(self) -> list[str]:
        return []

    def core_interests(self) -> list[str]:
        return []

    def core_skills(self) -> list[str]:
        return []


class _Store:
    def __init__(self, applications: dict[str, int], unread: int) -> None:
        self._applications = applications
        self._unread = unread

    def application_counts(self) -> dict[str, int]:
        return self._applications

    def unseen_total(self) -> int:
        return self._unread

    def newest_job_count(self) -> int:
        return 0

    def list_jobs(self) -> list[dict]:
        return []

    def meta_get(self, key: str, default: str = "") -> str:
        return default

    def events(self, limit: int) -> list[dict]:
        return []


class _Window:
    def __init__(self, applications: dict[str, int], unread: int) -> None:
        self.store = _Store(applications, unread)
        self.settings = _Settings()

    def show_new_jobs(self) -> None:
        """Klickziel der Kachel «Neue Stellen»."""

    def show_passend_jobs(self) -> None:
        """Klickziel der Kachel «Passende Stellen»."""

    def show_page(self, name: str) -> None:
        """Klickziel der übrigen Kacheln."""

    def show_draft_applications(self) -> None:
        """Klickziel der Kachel «Entwürfe»."""

    def show_waiting_applications(self) -> None:
        """Klickziel der Kachel «Wartet auf Antwort»."""


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_empty_counts_leave_the_cards_plain(app) -> None:
    page = OverviewPage(_Window({"entwurf": 0}, 0))
    page.refresh()

    assert page.frames["entwurf"].styleSheet() == ""
    assert page.frames["wartet"].styleSheet() == ""
    assert page.frames["antwort"].styleSheet() == ""
    assert not page._pulsing


def test_counts_tint_drafts_waiting_and_unread(app) -> None:
    page = OverviewPage(
        _Window({"entwurf": 2, "gesendet": 1, "nachgefasst": 3}, unread=4)
    )
    page.refresh()

    assert CARD_FILLS["entwurf"][0] in page.frames["entwurf"].styleSheet()
    assert CARD_FILLS["wartet"][0] in page.frames["wartet"].styleSheet()
    assert CARD_FILLS["antwort"][0] in page.frames["antwort"].styleSheet()
    # Nur die ungelesenen Antworten pulsieren.
    assert page._pulsing
    assert page.pulse.state().name == "Running"
    assert "#fadcdc" not in page.frames["entwurf"].styleSheet()


def test_invitations_and_confirmations_have_their_own_cards(app) -> None:
    page = OverviewPage(
        _Window(
            {
                "gesendet": 2,
                "info": 1,
                "einladung": 1,
                "zusage": 2,
                "absage": 3,
            },
            unread=0,
        )
    )
    page.refresh()

    # Gezählt werden nur die als Einladung bzw. Zusage eingeordneten Antworten.
    assert page.values["einladung"].text() == "1"
    assert page.values["zusage"].text() == "2"
    assert page.values["wartet"].text() == "3"
    assert CARD_FILLS["einladung"][0] in page.frames["einladung"].styleSheet()
    assert CARD_FILLS["zusage"][0] in page.frames["zusage"].styleSheet()
    # Die beiden Farben sind neu und unterscheiden sich von allen anderen.
    colors = {key: fill[0] for key, fill in CARD_FILLS.items()}
    assert len(set(colors.values())) == len(colors)


def test_pulse_stops_when_unread_are_read(app) -> None:
    window = _Window({}, unread=1)
    page = OverviewPage(window)
    page.refresh()
    assert page._pulsing

    window.store._unread = 0
    page.refresh()
    assert not page._pulsing
    assert page.pulse.state().name == "Stopped"
    assert page.frames["antwort"].styleSheet() == ""
