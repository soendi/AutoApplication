"""Bewerbungen-Ansicht: Kachel-Auswahl, fällige Nachfragen, Entwurf nachholen."""

from __future__ import annotations

from pathlib import Path

import pytest

try:  # Qt braucht je nach Rechner zusätzliche Systembibliotheken
    from PySide6.QtWidgets import QApplication

    from autoapplication.ui.applications import TITLE_COLUMN, ApplicationsPage
except ImportError as exc:  # pragma: no cover - nur ohne Qt-Laufzeit
    pytest.skip(f"Qt nicht lauffähig: {exc}", allow_module_level=True)


STAMP = "2026-12-04T08:00:00+00:00"
DAYS = 14


def _application(
    number: int,
    *,
    status: str,
    draft_id: str = "",
    company: str = "",
    title: str = "",
) -> dict:
    return {
        "id": number,
        "job_id": f"ostjob:{number}",
        "status": status,
        "draft_id": draft_id,
        "company": company or f"Firma {number}",
        "title": title or f"Stelle {number}",
        "template_id": "spedition",
        "created_at": STAMP,
        "sent_at": STAMP if status in {"gesendet", "nachgefasst"} else "",
        "last_reply_at": "",
        "follow_up_at": "",
        "follow_up_sent_at": "",
        "reply_kind": "",
        "web_link": "",
        "letter": "Sehr geehrte Damen und Herren",
        "body": "Kurze Mail",
        "subject": "Bewerbung",
        "tracking": "",
    }


class _Store:
    def __init__(self, applications: list[dict], due: list[dict] | None = None) -> None:
        self.applications = list(applications)
        self.due = list(due or [])
        self.due_calls: list[int] = []

    def list_applications(self, *args, **kwargs) -> list[dict]:
        return [dict(row) for row in self.applications]

    def due_follow_ups(self, days: int = DAYS, reference=None) -> list[dict]:
        self.due_calls.append(days)
        return [dict(row) for row in self.due]

    def unseen_by_application(self) -> dict[int, int]:
        return {}

    def reply_counts(self) -> dict[int, int]:
        return {}

    def unclassified_by_application(self) -> dict[int, int]:
        return {}


class _Settings:
    def number(self, key: str, default=0):
        return {
            "matching.min_percent": 50,
            "matching.min_score": 2,
            "automation.follow_up_days": DAYS,
        }.get(key, default)


class _Pipeline:
    templates_file = Path("vorlagen.json")


class _Window:
    def __init__(self, store: _Store) -> None:
        self.store = store
        self.settings = _Settings()
        self.pipeline = _Pipeline()
        self.retried: list[int] = []
        self.follow_ups: list[int] = []

    def retry_draft(self, application_id: int) -> None:
        self.retried.append(application_id)

    def prepare_follow_up(self, application_id: int) -> None:
        self.follow_ups.append(application_id)

    def refresh_all(self) -> None:
        pass

    def open_url(self, url: str) -> None:
        pass

    def check_mail(self) -> None:
        pass


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _checked(page: ApplicationsPage) -> list[bool]:
    """Zustand aller Häkchen - darf sich durch Kacheln nie ändern."""
    return [box.isChecked() for section in page.sections for box in section.boxes.values()]


def test_show_follow_ups_shows_only_due_rows(app) -> None:
    due = _application(1, status="gesendet")
    store = _Store(
        [due, _application(2, status="gesendet"), _application(3, status="entwurf")],
        due=[due],
    )
    page = ApplicationsPage(_Window(store))

    page.show_follow_ups()

    assert [row["id"] for row in page.sections[0].rows()] == [1]
    assert page.hint.text() == "1 Nachfrage fällig"
    assert not page.chip.isHidden()
    assert page.chip.text() == "Kachel: Nachfragen fällig ×"
    assert store.due_calls == [DAYS]


def test_show_follow_ups_without_due_rows(app) -> None:
    store = _Store([_application(1, status="gesendet")], due=[])
    page = ApplicationsPage(_Window(store))

    page.show_follow_ups()

    assert page.sections[0].rows() == []
    assert page.hint.text() == "Keine Nachfrage fällig"


def test_chip_names_the_tile_and_clears_the_selection(app) -> None:
    store = _Store(
        [
            _application(1, status="entwurf"),
            _application(2, status="gesendet"),
        ]
    )
    page = ApplicationsPage(_Window(store))
    boxes = _checked(page)

    page.show_statuses({"gesendet"}, title="Wartet auf Antwort")

    assert page.chip.text() == "Kachel: Wartet auf Antwort ×"
    assert not page.chip.isHidden()
    assert [row["id"] for row in page.sections[0].rows()] == [2]

    page.chip.click()

    assert page._spotlight is None
    assert page.chip.isHidden()
    assert {row["id"] for row in page.sections[0].rows()} == {1, 2}
    # Die Häkchen gehören dem Nutzer und bleiben unberührt.
    assert _checked(page) == boxes


def test_own_checkbox_clears_the_chip(app) -> None:
    store = _Store([_application(1, status="entwurf"), _application(2, status="gesendet")])
    page = ApplicationsPage(_Window(store))
    page.show_statuses({"gesendet"}, title="Wartet auf Antwort")
    assert not page.chip.isHidden()

    page.sections[0].boxes["gesendet"].setChecked(False)

    assert page._spotlight is None
    assert page.chip.isHidden()
    assert [row["id"] for row in page.sections[0].rows()] == [1]


def test_retry_button_only_for_draft_without_mail(app) -> None:
    store = _Store(
        [
            _application(1, status="entwurf"),
            _application(2, status="entwurf", draft_id="draft-1"),
        ]
    )
    window = _Window(store)
    page = ApplicationsPage(window)
    page.show_statuses({"entwurf"})
    section = page.sections[0]

    assert not page.retry_button.isEnabled()

    section.table.setCurrentCell(0, TITLE_COLUMN)
    assert page.retry_button.isEnabled()
    page.retry_button.click()
    assert window.retried == [1]

    section.table.setCurrentCell(1, TITLE_COLUMN)
    assert not page.retry_button.isEnabled()


class _DeleteStore(_Store):
    """Ablage, die eine Zeile beim Löschen wirklich wegnimmt."""

    def __init__(self, applications: list[dict]) -> None:
        super().__init__(applications)
        self.deleted: list[int] = []

    def delete(self, application_id: int) -> None:
        self.deleted.append(application_id)
        self.applications = [
            row for row in self.applications if int(row["id"]) != application_id
        ]


class _DeletePipeline:
    def __init__(self, store: _DeleteStore, *, error: str = "") -> None:
        self.store = store
        self.error = error
        self.calls: list[int] = []

    def delete_application(self, application_id: int) -> None:
        self.calls.append(application_id)
        # Der Eintrag kann schon weg sein: Dann liegt die Zeile nur noch in
        # der Anzeige, und die Ablage kennt sie nicht mehr.
        if self.error:
            raise ValueError(self.error)
        self.store.delete(application_id)


def _delete_window(store: _DeleteStore, pipeline: _DeletePipeline) -> _Window:
    window = _Window(store)
    window.pipeline = pipeline  # type: ignore[assignment]
    return window


def test_delete_application_removes_the_row(app, monkeypatch) -> None:
    from PySide6.QtWidgets import QMessageBox

    store = _DeleteStore([_application(1, status="gesendet")])
    pipeline = _DeletePipeline(store)
    window = _delete_window(store, pipeline)
    calls: list[int] = []
    window.refresh_all = lambda: calls.append(1)  # type: ignore[method-assign]
    page = ApplicationsPage(window)
    page.refresh()
    assert [row["id"] for row in page.sections[0].rows()] == [1]

    monkeypatch.setattr(
        QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes
    )
    page.delete_application(page.sections[0].rows()[0])

    assert pipeline.calls == [1]
    assert page.sections[0].rows() == []
    assert page.hint.text() == "0 Bewerbungen"
    assert calls == [1]


def test_delete_application_rebuilds_the_list_after_an_error(app, monkeypatch) -> None:
    from PySide6.QtWidgets import QMessageBox

    store = _DeleteStore([_application(1, status="gesendet")])
    pipeline = _DeletePipeline(store, error="Bewerbung nicht gefunden.")
    window = _delete_window(store, pipeline)
    page = ApplicationsPage(window)
    page.refresh()
    row = page.sections[0].rows()[0]
    # Die Ablage kennt die Zeile nicht mehr; nur die Anzeige hält sie noch.
    store.delete(int(row["id"]))
    warnings: list[str] = []

    monkeypatch.setattr(
        QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes
    )
    monkeypatch.setattr(
        QMessageBox, "warning", lambda _parent, _title, text, *a: warnings.append(text)
    )
    page.delete_application(row)

    # Die veraltete Zeile verschwindet trotzdem aus der Liste.
    assert page.sections[0].rows() == []
    assert page.hint.text() == "0 Bewerbungen"
    assert warnings and "nicht löschen" in warnings[0]
