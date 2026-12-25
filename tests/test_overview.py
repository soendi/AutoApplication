"""Übersicht: Kacheln färben sich nach ihrer Zahl ein."""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication

from autoapplication.ui.overview import (
    CARD_MIN_WIDTH,
    CARD_SPACING,
    OverviewPage,
)
from autoapplication.ui.theme import card_fills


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

    def languages(self) -> list[dict[str, str]]:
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
        self._due: list[dict] = []
        self._report: dict = {}
        self._meta: dict[str, str] = {}
        self.newest = 0

    def application_counts(self) -> dict[str, int]:
        return self._applications

    def unseen_total(self) -> int:
        return self._unread

    def newest_job_count(self) -> int:
        return self.newest

    def due_follow_ups(self, days: int = 14) -> list[dict]:
        return self._due

    def run_report(self) -> dict:
        return self._report

    def list_jobs(self) -> list[dict]:
        return []

    def upcoming_appointments(self, limit: int = 5) -> list[dict]:
        return []

    def meta_get(self, key: str, default: str = "") -> str:
        return self._meta.get(key, default)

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

    def show_follow_ups(self) -> None:
        """Klickziel der Kachel «Nachfragen fällig»."""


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

    assert card_fills()["entwurf"][0] in page.frames["entwurf"].styleSheet()
    assert card_fills()["wartet"][0] in page.frames["wartet"].styleSheet()
    assert card_fills()["antwort"][0] in page.frames["antwort"].styleSheet()
    # Nur die ungelesenen Antworten pulsieren.
    assert page._pulsing
    assert page.pulse.state().name == "Running"
    assert card_fills()["antwort"][0] not in page.frames["entwurf"].styleSheet()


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
    assert card_fills()["einladung"][0] in page.frames["einladung"].styleSheet()
    assert card_fills()["zusage"][0] in page.frames["zusage"].styleSheet()
    # Die beiden Farben sind neu und unterscheiden sich von allen anderen.
    colors = {key: fill[0] for key, fill in card_fills().items()}
    assert len(set(colors.values())) == len(colors)


def test_the_new_card_fills_while_the_search_runs(app) -> None:
    window = _Window({}, 0)
    window._search_running = True
    page = OverviewPage(window)

    page.watch_run()
    assert page._live_timer.isActive()

    # Der Lauf trägt eine Stelle ein: der nächste Takt zeigt sie sofort.
    window.store.newest = 3
    page._tick_live()
    assert page.values["neu"].text() == "3"
    assert card_fills()["neu"][0] in page.frames["neu"].styleSheet()

    # Nach dem Lauf hält der Takt an; «Fertig» füllt die Seite einmal ganz.
    window._search_running = False
    page._tick_live()
    assert not page._live_timer.isActive()


def test_run_report_shows_the_numbers_of_the_last_run(app) -> None:
    window = _Window({}, 0)
    window.store._meta["letzter_lauf"] = "2026-12-04T07:30:00+00:00"
    window.store._report = {
        "at": "2026-12-04T07:30:00+00:00",
        "found": 42,
        "new": 5,
        "matched": 1,
        "not_matching": 4,
        "errors": [],
    }
    page = OverviewPage(window)
    page.refresh()

    text = page.next_label.text()
    assert "Letzte Suche: 04.12.2026 07:30" in text
    assert "42 gefunden" in text
    assert "5 neu" in text
    assert "1 passend" in text
    assert "4 nicht passend" in text
    assert "Fehler" not in text


def test_run_report_omits_zeros_and_counts_errors(app) -> None:
    window = _Window({}, 0)
    window.store._meta["letzter_lauf"] = "2026-12-04T07:30:00+00:00"
    window.store._report = {
        "at": "2026-12-04T07:30:00+00:00",
        "found": 0,
        "new": 0,
        "matched": 0,
        "not_matching": 0,
        "errors": ["Netzfehler"],
    }
    page = OverviewPage(window)
    page.refresh()

    text = page.next_label.text()
    assert "Letzte Suche: 04.12.2026 07:30" in text
    assert "0 gefunden" not in text and "0 neu" not in text
    assert text.endswith("1 Fehler")


def test_without_a_run_report_only_the_date_is_shown(app) -> None:
    window = _Window({}, 0)
    window.store._meta["letzter_lauf"] = "2026-12-04T07:30:00+00:00"
    page = OverviewPage(window)
    page.refresh()

    assert page.next_label.text().endswith("Letzte Suche: 04.12.2026")


def test_follow_up_card_counts_due_applications(app) -> None:
    window = _Window({}, 0)
    window.store._due = [{"id": 1}, {"id": 2}]
    page = OverviewPage(window)
    page.refresh()

    assert page.values["nachfrage"].text() == "2"
    assert card_fills()["nachfrage"][0] in page.frames["nachfrage"].styleSheet()

    window.store._due = []
    page.refresh()
    assert page.values["nachfrage"].text() == "0"
    assert page.frames["nachfrage"].styleSheet() == ""


def _available(page: OverviewPage, window_width: int) -> int:
    """Breite, die dem Kachel-Raster im Fenster bleibt."""
    margins = page.layout().contentsMargins()
    return window_width - margins.left() - margins.right()


def test_eight_cards_wrap_instead_of_squeezing(app) -> None:
    # Bei 1280 und 1024 px stehen die acht Kacheln in zwei Reihen zu vier; keine
    # ist schmaler als die Mindestbreite, keine Beschriftung wird abgeschnitten.
    # Geprueft wird die Breite, die das Fenster dem Raster gibt - ein echtes
    # Fenster laesst sich nicht breiter als der Bildschirm des Testrechners
    # machen (auf dem Windows-Runner 1024 px).
    page = OverviewPage(_Window({}, 0))
    grid = page.card_grid
    for window_width in (1280, 1024):
        available = _available(page, window_width)
        columns = grid.columns_for(available)
        assert columns == 4, (window_width, columns)
        card_width = (available - (columns - 1) * CARD_SPACING) / columns
        assert card_width >= grid.min_card_width(), (window_width, card_width)
        for key, caption in page.captions.items():
            # 28 px Innenabstand links und rechts je Kachel.
            assert caption.sizeHint().width() + 28 <= card_width, (
                window_width,
                key,
                caption.sizeHint().width(),
                card_width,
            )


def test_cards_have_room_at_1024_pixels(app) -> None:
    # Echtes Rendern bei 1024 px: zwei Reihen, jede Kachel mit Mindestbreite.
    page = OverviewPage(_Window({}, 0))
    page.resize(1024, 720)
    page.show()
    QApplication.processEvents()
    frames = list(page.frames.values())
    grid = page.card_grid
    # Spaltenzahl und Reihen folgen der gemessenen Breite; wichtig ist, dass
    # jede Kachel ihre Mindestbreite behaelt.
    columns = grid.columns_for(grid.width())
    rows = -(-len(frames) // columns)
    assert len({frame.geometry().top() for frame in frames}) == rows
    assert columns >= 4
    assert min(frame.width() for frame in frames) >= grid.min_card_width()
    page.close()


def test_cards_use_one_row_only_when_wide(app) -> None:
    # Eine Reihe erst, wenn alle Kacheln nebeneinander ihre Mindestbreite
    # behalten. Die Mindestbreite haengt von der Schrift ab, darum wird sie
    # gemessen statt eine feste Fensterbreite anzunehmen.
    page = OverviewPage(_Window({}, 0))
    grid = page.card_grid
    needed = grid.min_card_width() * len(page.frames)
    needed += CARD_SPACING * (len(page.frames) - 1)
    assert grid.columns_for(needed) == len(page.frames)
    # Ein Pixel weniger und die Reihe bricht um, statt zu quetschen.
    assert grid.columns_for(needed - 1) < len(page.frames)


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
