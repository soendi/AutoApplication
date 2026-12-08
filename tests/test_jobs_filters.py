from __future__ import annotations

from pathlib import Path

import pytest

try:  # Qt braucht je nach Rechner zusätzliche Systembibliotheken
    from PySide6.QtWidgets import QApplication

    from autoapplication.ui.jobs import (
        COLUMNS,
        STATUS_LABELS,
        JobsPage,
        passende_jobs,
    )
except ImportError as exc:  # pragma: no cover - nur ohne Qt-Laufzeit
    pytest.skip(f"Qt nicht lauffähig: {exc}", allow_module_level=True)


STAMP = "2026-12-04T08:00:00+00:00"


class _Store:
    def __init__(self, jobs: list[dict]) -> None:
        self.jobs = jobs

    def list_jobs(self, status=None, search="", first_seen=None):
        rows = [dict(job) for job in self.jobs]
        if status:
            rows = [row for row in rows if row.get("status") == status]
        if first_seen:
            rows = [row for row in rows if row.get("first_seen") == first_seen]
        return rows

    def newest_job_stamp(self) -> str:
        return STAMP

    def job_ids_with_applications(self) -> set[str]:
        return set(getattr(self, "applications", set()))

    def application_by_job(self, job_id):
        return None


class _Settings:
    def number(self, key, default=0):
        return {
            "matching.min_percent": 50,
            "matching.min_score": 2,
        }.get(key, default)

    def flag(self, key, default=False):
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
    def __init__(self, jobs: list[dict], templates: Path) -> None:
        self.settings = _Settings()
        self.store = _Store(jobs)
        self.pipeline = _Pipeline(templates)
        self.unignored: list[str] = []

    def statusBar(self):
        return _Bar()

    def refresh_all(self):
        pass

    def run_search(self):
        pass

    def unignore_jobs(self, job_ids):
        self.unignored.extend(job_ids)


def _job(name: str, status: str, text: str = "Zoll Disposition") -> dict:
    return {
        "id": name,
        "status": status,
        "title": text,
        "company": "Firma",
        "description": text,
        "score": 3,
        "published": "2026-12-01",
        "first_seen": STAMP,
    }


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_ignored_and_applied_jobs_are_not_counted_as_passend(app) -> None:
    jobs = [
        _job("offen", "passend"),
        _job("neu", "neu"),
        _job("ignoriert", "ignoriert"),
        _job("beworben", "beworben"),
        _job("ohne_treffer", "ohne_passung", text="Buchhaltung"),
    ]
    settings = _Settings()
    namen = [job["id"] for job in passende_jobs(jobs, settings)]
    assert namen == ["offen", "neu"]


def test_passend_count_matches_the_list(app, tmp_path) -> None:
    # Die Kachel der Übersicht zählt mit derselben Regel wie der Filter; beide
    # Zahlen müssen übereinstimmen, egal welchen Status die Zeile gespeichert hat.
    jobs = [
        _job("offen", "passend"),
        _job("neu", "neu"),
        _job("ohne_passung", "ohne_passung"),
        _job("ignoriert", "ignoriert"),
        _job("beworben", "beworben"),
        _job("ohne_treffer", "ohne_passung", text="Buchhaltung"),
    ]
    window = _Window(jobs, tmp_path / "vorlagen.json")
    page = JobsPage(window)
    page.status.setCurrentIndex(page.status.findData("passend"))
    page.refresh()
    assert len(page._rows) == len(passende_jobs(jobs, window.settings)) == 3


def test_applied_job_leaves_new_and_passend(app, tmp_path) -> None:
    jobs = [_job("passend", "passend"), _job("neu", "neu")]
    window = _Window(jobs, tmp_path / "vorlagen.json")
    page = JobsPage(window)

    # Nach der Bewerbung trägt die Stelle den Status «beworben».
    window.store.jobs[0]["status"] = "beworben"
    page.status.setCurrentIndex(page.status.findData("passend"))
    page.refresh()
    assert [row["id"] for row in page._rows] == ["neu"]

    page.status.setCurrentIndex(page.status.findData("neu"))
    page.refresh()
    assert [row["id"] for row in page._rows] == ["neu"]

    page.status.setCurrentIndex(page.status.findData("alle"))
    page.refresh()
    assert {row["id"] for row in page._rows} == {"passend", "neu"}


def test_classified_new_job_shows_in_new_and_in_its_category(app, tmp_path) -> None:
    jobs = [
        # «passend» abgelegt, obwohl die Stichworte des Profils nicht greifen.
        _job("passend", "passend", text="Buchhaltung und Lohn"),
        # Ohne Passung - und die Trefferquote läge über der Schwelle.
        _job("ohne", "ohne_passung", text="Zoll Disposition"),
    ]
    window = _Window(jobs, tmp_path / "vorlagen.json")
    page = JobsPage(window)

    page.status.setCurrentIndex(page.status.findData("neu"))
    page.refresh()
    assert {row["id"] for row in page._rows} == {"passend", "ohne"}

    # Die als passend abgelegte Stelle steht auch in «Passend» ...
    page.status.setCurrentIndex(page.status.findData("passend"))
    page.refresh()
    assert "passend" in {row["id"] for row in page._rows}

    # ... die ohne Passung auch in «Nicht passend».
    page.status.setCurrentIndex(page.status.findData("nicht_passend"))
    page.refresh()
    assert "ohne" in {row["id"] for row in page._rows}


def test_new_list_shows_the_open_jobs_of_the_last_run(app, tmp_path) -> None:
    jobs = [
        _job("offen", "neu"),
        _job("beworben", "beworben"),
        _job("ignoriert", "ignoriert"),
        _job("archiviert", "archiviert"),
        _job("ohne_passung", "ohne_passung"),
    ]
    window = _Window(jobs, tmp_path / "vorlagen.json")
    page = JobsPage(window)
    page.status.setCurrentIndex(page.status.findData("neu"))
    page.refresh()
    # Offene Funde bleiben, bearbeitete Stellen stehen nur noch unter «Alle»
    # und in ihrer eigenen Ansicht.
    assert {row["id"] for row in page._rows} == {"offen", "ohne_passung"}


def test_ohne_passung_is_labelled_nicht_passend(app, tmp_path) -> None:
    # Eine Stelle ist nur noch passend oder nicht passend; der gespeicherte
    # Status heisst darum ueberall «Nicht passend».
    assert STATUS_LABELS["ohne_passung"] == "Nicht passend"
    window = _Window([_job("ohne", "ohne_passung")], tmp_path / "vorlagen.json")
    page = JobsPage(window)
    page.refresh()
    labels = [page.status.itemText(i) for i in range(page.status.count())]
    assert not [text for text in labels if text.startswith("Ohne Passung")]
    assert [text for text in labels if text.startswith("Nicht passend")]
    # Der Tooltip der Briefvorlage nennt nur die Stichworte, den Status nicht.
    cell = page.table.item(0, COLUMNS.index("Briefvorlage"))
    assert cell is not None and cell.toolTip().startswith("Stichworte: ")
    assert "Status:" not in cell.toolTip()
    interest_cell = page.table.item(0, COLUMNS.index("Interessen"))
    assert interest_cell is not None
    assert interest_cell.toolTip() == "Interessen in der Anzeige: Zoll"
    assert "Vorlage" not in interest_cell.toolTip()
    fit_cell = page.table.item(0, COLUMNS.index("Treffer"))
    assert fit_cell is not None
    assert "Interessen: 1 von 1 (Stichworte)" in fit_cell.toolTip()
    assert "Fähigkeiten: 0 von 0 (Stichworte)" in fit_cell.toolTip()


def test_clicking_the_tile_clears_both_hide_boxes(app, tmp_path) -> None:
    window = _Window([_job("offen", "passend")], tmp_path / "vorlagen.json")
    page = JobsPage(window)
    page.hide_forms.setChecked(True)
    page.hide_brokers.setChecked(True)
    page.status.setCurrentIndex(page.status.findData("neu"))
    page.show_passend_jobs()
    assert page.status.currentData() == "passend"
    assert not page.hide_forms.isChecked()
    assert not page.hide_brokers.isChecked()
    assert [row["id"] for row in page._rows] == ["offen"]


def _select(page, job_id: str) -> None:
    row = next(i for i, item in enumerate(page._rows) if item["id"] == job_id)
    page.table.setCurrentCell(row, COLUMNS.index("Titel"))


def test_ignored_job_offers_nicht_mehr_ignorieren(app, tmp_path) -> None:
    jobs = [_job("ignoriert", "ignoriert"), _job("offen", "passend")]
    window = _Window(jobs, tmp_path / "vorlagen.json")
    page = JobsPage(window)
    page.status.setCurrentIndex(page.status.findData("alle"))
    page.refresh()

    _select(page, "ignoriert")
    assert page.ignore_button.text() == "Nicht mehr ignorieren"
    assert page.ignore_button.isEnabled()
    page.ignore_button.click()
    assert window.unignored == ["ignoriert"]

    _select(page, "offen")
    assert page.ignore_button.text() == "Ignorieren"
    assert page.ignore_button.isEnabled()


def test_context_menu_offers_undo_only_for_ignored_jobs(app, tmp_path) -> None:
    jobs = [_job("ignoriert", "ignoriert"), _job("offen", "passend")]
    window = _Window(jobs, tmp_path / "vorlagen.json")
    page = JobsPage(window)

    menu, _fetch, undo = page.context_menu(jobs[0])
    assert "Nicht mehr ignorieren" in [action.text() for action in menu.actions()]
    assert undo is not None
    page.unignore([jobs[0]])
    assert window.unignored == ["ignoriert"]

    # Bei einer offenen Stelle steht der Punkt gar nicht im Menue.
    menu, _fetch, undo = page.context_menu(jobs[1])
    assert "Nicht mehr ignorieren" not in [action.text() for action in menu.actions()]
    assert undo is None
