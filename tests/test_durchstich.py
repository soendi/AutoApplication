"""Durchstich: Suchlauf, Kachel, Liste und Bewerbung greifen ineinander.

Die Filter- und Kacheltests arbeiten mit Attrappen; dieser Test nimmt den
echten Store, den echten Suchlauf und die echten Seiten. Er haelt genau die
Nahtstellen fest, an denen Kachel, Liste und Status auseinanderliefen.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

try:  # Qt braucht je nach Rechner zusätzliche Systembibliotheken
    from PySide6.QtWidgets import QApplication

    from autoapplication.ui.jobs import JobsPage
    from autoapplication.ui.overview import OverviewPage
except ImportError as exc:  # pragma: no cover - nur ohne Qt-Laufzeit
    pytest.skip(f"Qt nicht lauffähig: {exc}", allow_module_level=True)

from test_pipeline import _pipeline

# Zwei Läufe am heutigen Tag und einer am nächsten Tag: die Kachel zählt die
# Funde des Tages, nicht den letzten Lauf. Mittags in UTC liegt in jeder
# gewöhnlichen Zeitzone am selben Tag.
FIRST_RUN = datetime.now(timezone.utc).replace(
    hour=12, minute=0, second=0, microsecond=0
)
EMPTY_RUN = FIRST_RUN.replace(hour=13)
NEXT_DAY_RUN = FIRST_RUN + timedelta(days=1)


class _Window:
    """Fenster wie im Programm; nur die Klicks der Übersicht sind echt."""

    def __init__(self, store, settings, pipeline) -> None:
        self.store = store
        self.settings = settings
        self.pipeline = pipeline
        self.jobs: JobsPage | None = None
        self.applications = None

    def __getattr__(self, name):
        return lambda *args, **kwargs: None

    def statusBar(self):
        class _Bar:
            def showMessage(self, *args, **kwargs) -> None:
                pass

        return _Bar()

    def refresh_all(self) -> None:
        pass

    def show_new_jobs(self) -> None:
        assert self.jobs is not None
        self.jobs.show_new_jobs()

    def show_passend_jobs(self) -> None:
        assert self.jobs is not None
        self.jobs.show_passend_jobs()


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _list_ids(page: JobsPage, key: str) -> set[str]:
    page.status.setCurrentIndex(page.status.findData(key))
    page.refresh()
    return {str(row["id"]) for row in page._rows}


def test_neu_kachel_liste_und_bewerbung_passen_zusammen(app, tmp_path) -> None:
    pipeline, store, _outlook, settings = _pipeline(tmp_path)
    pipeline.run_search(FIRST_RUN)
    window = _Window(store, settings, pipeline)
    window.jobs = JobsPage(window)
    page = window.jobs
    overview = OverviewPage(window)

    overview.refresh()
    assert overview.values["neu"].text() == "2"
    assert _list_ids(page, "neu") == {"ostjob:1", "ostjob:2"}
    assert _list_ids(page, "passend") == {"ostjob:1"}

    # Bewerbung auf die passende Stelle: sie verlaesst «Neu» und «Passend»,
    # die Kachel sinkt, und sie steht nur noch unter «Alle» und «Beworben».
    pipeline.prepare_application("ostjob:1")
    overview.refresh()
    assert overview.values["neu"].text() == "1"
    assert _list_ids(page, "neu") == {"ostjob:2"}
    assert _list_ids(page, "passend") == set()
    assert _list_ids(page, "beworben") == {"ostjob:1"}
    assert _list_ids(page, "alle") == {"ostjob:1", "ostjob:2"}

    # Ein zweiter Lauf am selben Tag ohne neue Anzeigen lässt die Kachel
    # stehen: sie zählt alle Funde des Tages.
    pipeline.run_search(EMPTY_RUN)
    overview.refresh()
    assert overview.values["neu"].text() == "1"
    assert _list_ids(page, "neu") == {"ostjob:2"}

    # Erst der nächste Tag beginnt bei 0.
    pipeline.run_search(NEXT_DAY_RUN)
    overview.refresh()
    assert overview.values["neu"].text() == "0"
    assert _list_ids(page, "neu") == set()
    assert _list_ids(page, "alle") == {"ostjob:1", "ostjob:2"}
