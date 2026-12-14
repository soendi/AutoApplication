"""Übersicht: Jede Kachel zeigt beim Klick genau die Zeilen ihrer Zahl."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

try:  # Qt braucht je nach Rechner zusätzliche Systembibliotheken
    from PySide6.QtWidgets import QApplication

    from autoapplication.core.models import Job
    from autoapplication.core.store import Store
    from autoapplication.ui.applications import ApplicationsPage
    from autoapplication.ui.jobs import JobsPage
    from autoapplication.ui.overview import OverviewPage
except ImportError as exc:  # pragma: no cover - nur ohne Qt-Laufzeit
    pytest.skip(f"Qt nicht lauffähig: {exc}", allow_module_level=True)


class _Settings:
    def number(self, key, default=0):
        return {
            "matching.min_percent": 50,
            "matching.min_score": 2,
            "automation.follow_up_days": 14,
        }.get(key, default)

    def flag(self, key, default=False):
        return default

    def text(self, key, default=""):
        return default

    def job_brokers(self):
        return []

    def interests(self):
        return ["Zoll"]

    def skills(self):
        return []

    def languages(self):
        return []

    def profile(self):
        return {
            "werdegang": "",
            "ausbildung": "",
            "ausweise": "",
            "sprachen_liste": [],
        }

    def capabilities(self):
        return {}

    def core_interests(self):
        return ["Zoll"]

    def core_skills(self):
        return []

    def get(self, key, default=None):
        return default

    def set(self, key, value):
        pass

    def save(self):
        pass


class _Pipeline:
    def __init__(self, path: Path) -> None:
        self.templates_file = path


class _Bar:
    def showMessage(self, *args):
        pass


class _Window:
    """Fenster wie im Programm: Klicks delegieren an die Seiten."""

    def __init__(self, store: Store, templates: Path) -> None:
        self.store = store
        self.settings = _Settings()
        self.pipeline = _Pipeline(templates)
        self.jobs: JobsPage | None = None
        self.applications: ApplicationsPage | None = None
        self.calls: list[str] = []

    def __getattr__(self, name):
        # Alles, was die Seiten sonst vom Fenster brauchen, bleibt wirkungslos.
        return lambda *args, **kwargs: None

    def statusBar(self) -> _Bar:
        return _Bar()

    def refresh_all(self) -> None:
        pass

    def show_new_jobs(self) -> None:
        self.calls.append("neu")
        assert self.jobs is not None
        self.jobs.show_new_jobs()

    def show_passend_jobs(self) -> None:
        self.calls.append("passend")
        assert self.jobs is not None
        self.jobs.show_passend_jobs()

    def show_draft_applications(self) -> None:
        self.calls.append("entwurf")
        assert self.applications is not None
        self.applications.show_statuses({"entwurf"})

    def show_waiting_applications(self) -> None:
        self.calls.append("wartet")
        assert self.applications is not None
        self.applications.show_statuses({"gesendet", "nachgefasst", "info"})

    def show_follow_ups(self) -> None:
        self.calls.append("nachfrage")
        if self.applications is not None and hasattr(
            self.applications, "show_follow_ups"
        ):
            self.applications.show_follow_ups()

    def show_page(self, name: str) -> None:
        self.calls.append(name)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _store(tmp_path: Path) -> Store:
    store = Store(tmp_path / "daten.db")
    for number, status in (
        ("1", "passend"),
        ("2", "passend"),
        ("3", "beworben"),
        ("4", "ignoriert"),
        ("5", "ohne_passung"),
        ("6", "neu"),
    ):
        store.upsert_job(
            Job(
                id=f"ostjob:{number}",
                source="ostjob",
                source_id=number,
                title="Disponent Zoll",
                company="Firma",
                url=f"https://example.org/{number}",
                keywords="Zoll",
            ),
            # Heute: die Kachel «Neu» zählt die Funde des heutigen Tages.
            now=datetime.now().isoformat(timespec="seconds"),
        )
        store.update_job(f"ostjob:{number}", status=status, score=3)
    for number, status in (
        ("1", "entwurf"),
        ("2", "gesendet"),
        ("3", "nachgefasst"),
        ("4", "info"),
        ("5", "einladung"),
        ("6", "absage"),
    ):
        store.add_application(
            f"ostjob:{number}",
            "standard",
            "Betreff",
            "Text",
            status=status,
            created_at="2026-12-04T09:00:00+00:00",
        )
    return store


def _window(tmp_path: Path) -> tuple[_Window, OverviewPage]:
    window = _Window(_store(tmp_path), tmp_path / "vorlagen.json")
    window.jobs = JobsPage(window)
    window.applications = ApplicationsPage(window)
    overview = OverviewPage(window)
    return window, overview


def _shown_statuses(window: _Window) -> dict[str, int]:
    counts: dict[str, int] = {}
    assert window.applications is not None
    for section in window.applications.sections:
        for row in section.rows():
            key = str(row.get("status") or "")
            counts[key] = counts.get(key, 0) + 1
    return counts


def test_draft_card_shows_exactly_its_rows(app, tmp_path) -> None:
    window, overview = _window(tmp_path)
    overview.refresh()

    overview.frames["entwurf"].clicked.emit()

    shown = _shown_statuses(window)
    assert window.calls[-1] == "entwurf"
    assert shown == {"entwurf": 1}
    assert sum(shown.values()) == int(overview.values["entwurf"].text())


def test_waiting_card_shows_exactly_its_rows(app, tmp_path) -> None:
    window, overview = _window(tmp_path)
    overview.refresh()

    overview.frames["wartet"].clicked.emit()

    shown = _shown_statuses(window)
    assert window.calls[-1] == "wartet"
    assert shown == {"gesendet": 1, "nachgefasst": 1, "info": 1}
    assert sum(shown.values()) == int(overview.values["wartet"].text())


def test_card_shows_its_rows_even_after_a_status_was_unchecked(app, tmp_path) -> None:
    window, overview = _window(tmp_path)
    overview.refresh()
    # Von Hand gefiltert: «Antwort» war ausgeblendet. Der Klick auf die Kachel
    # zeigt trotzdem genau die Zeilen der Zahl.
    assert window.applications is not None
    answers = next(
        section for section in window.applications.sections if "info" in section.boxes
    )
    answers.boxes["info"].setChecked(False)
    assert "info" not in _shown_statuses(window)

    overview.frames["wartet"].clicked.emit()

    assert sum(_shown_statuses(window).values()) == int(
        overview.values["wartet"].text()
    ) == 3


def test_follow_up_card_counts_due_applications(app, tmp_path) -> None:
    window, overview = _window(tmp_path)
    store = window.store
    overview.refresh()
    before = {
        key: overview.values[key].text()
        for key in ("neu", "passend", "entwurf", "wartet", "einladung", "zusage", "antwort")
    }
    sent = next(
        item for item in store.list_applications() if item["status"] == "gesendet"
    )
    old = (date.today() - timedelta(days=30)).isoformat() + "T08:00:00+00:00"
    store.update_application(int(sent["id"]), sent_at=old)
    overview.refresh()

    # Die neue Kachel zählt genau die fälligen Nachfragen ...
    assert int(overview.values["nachfrage"].text()) == len(store.due_follow_ups(14))
    assert int(overview.values["nachfrage"].text()) == 1
    # ... und ändert keine der anderen Zahlen.
    assert {
        key: overview.values[key].text()
        for key in before
    } == before

    overview.frames["nachfrage"].clicked.emit()
    assert window.calls[-1] == "nachfrage"


def test_new_card_shrinks_after_a_job_is_handled(app, tmp_path) -> None:
    window, overview = _window(tmp_path)
    assert window.applications is not None
    store = window.store
    # Die Ablage bringt eigene Funde mit: die Zahlen unten zählen den Zuwachs.
    overview.refresh()
    before = int(overview.values["neu"].text())
    stamp = datetime.now().isoformat(timespec="seconds")
    for number in ("71", "72", "73"):
        store.upsert_job(
            Job(
                id=f"ostjob:{number}",
                source="ostjob",
                source_id=number,
                title="Disponent Zoll",
                company="Firma",
                url=f"https://example.org/{number}",
                keywords="Zoll",
            ),
            now=stamp,
        )
    overview.refresh()
    assert int(overview.values["neu"].text()) == before + 3

    # Beworben, ignoriert und archiviert verlassen die Zahl; die Kachel
    # entspricht der Liste unter «Neu».
    store.update_job("ostjob:71", status="beworben")
    overview.refresh()
    assert int(overview.values["neu"].text()) == before + 2

    store.update_job("ostjob:72", status="ignoriert")
    overview.refresh()
    assert int(overview.values["neu"].text()) == before + 1

    store.update_job("ostjob:73", status="archiviert")
    overview.refresh()
    assert int(overview.values["neu"].text()) == before
    assert overview.values["neu"].text() == str(store.newest_job_count())


def _checked_statuses(window: _Window) -> dict[str, bool]:
    checked: dict[str, bool] = {}
    assert window.applications is not None
    for section in window.applications.sections:
        for key, box in section.boxes.items():
            checked[key] = box.isChecked()
    return checked


def test_info_reply_shows_the_new_follow_up_date(app, tmp_path) -> None:
    window, overview = _window(tmp_path)
    assert window.applications is not None
    store = window.store
    row = next(item for item in store.list_applications() if item["status"] == "info")
    store.update_application(int(row["id"]), last_reply_at="2026-12-01T08:00:00+00:00")
    window.applications.refresh()

    section = next(
        part for part in window.applications.sections if "info" in part.boxes
    )
    index = next(
        number
        for number, item in enumerate(section.rows())
        if item["id"] == row["id"]
    )
    # Spalte «Nachfrage»: Eingang der Antwort + 14 Tage.
    assert section.table.item(index, 7).text() == "15.12.2026"


def test_cards_never_touch_the_filter_checkboxes(app, tmp_path) -> None:
    window, overview = _window(tmp_path)
    overview.refresh()
    before = _checked_statuses(window)
    assert before and all(before.values())

    for key in ("entwurf", "wartet", "antwort"):
        overview.frames[key].clicked.emit()
        assert _checked_statuses(window) == before

    # Auch ausgeblendete Stati bleiben aus, wenn eine Kachel angeklickt wird.
    assert window.applications is not None
    answers = next(
        section for section in window.applications.sections if "info" in section.boxes
    )
    answers.boxes["info"].setChecked(False)
    overview.frames["wartet"].clicked.emit()
    after = _checked_statuses(window)
    assert after["info"] is False
    assert {key: value for key, value in after.items() if key != "info"} == {
        key: value for key, value in before.items() if key != "info"
    }


def test_passend_card_shows_exactly_its_rows(app, tmp_path) -> None:
    window, overview = _window(tmp_path)
    overview.refresh()

    overview.frames["passend"].clicked.emit()

    assert window.calls[-1] == "passend"
    assert window.jobs is not None
    assert len(window.jobs._rows) == int(overview.values["passend"].text())
    assert len(window.jobs._rows) == 4


def test_zero_follow_up_card_opens_without_a_filter(app, tmp_path) -> None:
    window, overview = _window(tmp_path)
    overview.refresh()
    assert overview.values["nachfrage"].text() == "0"
    # Vorher eine Kachel-Auswahl setzen, damit ein alter Filter auffiele.
    overview.frames["entwurf"].clicked.emit()
    assert _shown_statuses(window) == {"entwurf": 1}

    overview.frames["nachfrage"].clicked.emit()

    assert window.calls[-1] == "applications"
    assert window.applications is not None
    assert window.applications.chip.isHidden()
    assert sum(_shown_statuses(window).values()) == 6


def test_zero_new_card_clears_the_job_filter(app, tmp_path) -> None:
    window, overview = _window(tmp_path)
    assert window.jobs is not None
    store = window.store
    jobs = window.jobs
    # Von Hand filtern: nur «Beworben», mit Suchtext.
    jobs.status.setCurrentIndex(jobs.status.findData("beworben"))
    jobs.search.setText("Disponent")
    jobs.refresh()
    # Alles Neueste erledigt: die Kachel steht auf 0.
    for job in store.list_jobs():
        store.update_job(str(job["id"]), status="archiviert")
    overview.refresh()
    assert overview.values["neu"].text() == "0"

    overview.frames["neu"].clicked.emit()

    assert window.calls[-1] == "jobs"
    assert jobs.status.currentData() == ""
    assert jobs.search.text() == ""
    assert not jobs.hide_brokers.isChecked()
    assert len(jobs._rows) == 6


def test_clear_filters_shows_every_stored_job(app, tmp_path) -> None:
    window, _ = _window(tmp_path)
    assert window.jobs is not None
    jobs = window.jobs
    jobs.status.setCurrentIndex(jobs.status.findData("beworben"))
    jobs.search.setText("Schlosser")
    jobs.refresh()
    assert not jobs._rows

    jobs.clear_filters()

    assert jobs.status.currentData() == ""
    assert jobs.search.text() == ""
    assert len(jobs._rows) == 6
