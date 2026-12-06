from __future__ import annotations

import pytest

try:  # Qt braucht je nach Rechner zusätzliche Systembibliotheken
    from PySide6.QtWidgets import QApplication

    from autoapplication.ui.log_page import LogPage
except ImportError as exc:  # pragma: no cover - nur ohne Qt-Laufzeit
    pytest.skip(f"Qt nicht lauffähig: {exc}", allow_module_level=True)


@pytest.fixture(scope="module")
def app():
    """Eine Anwendung für alle Widgets dieses Moduls."""
    return QApplication.instance() or QApplication([])


class _Store:
    def events(self, limit: int) -> list[dict]:
        return [
            {"at": "2026-12-06T09:46:41", "kind": "lauf", "message": "Fertig"},
            {"at": "", "kind": "hinweis", "message": "Ohne Zeitpunkt"},
        ]


class _Window:
    store = _Store()


def test_log_page_puts_date_before_time(app) -> None:
    # Vor der «Zeit» steht neu das Datum des Eintrags; beide sind gefüllt.
    page = LogPage(_Window())
    page.refresh()

    headers = [
        page.table.horizontalHeaderItem(column).text() for column in range(4)
    ]
    assert headers == ["Datum", "Zeit", "Art", "Meldung"]
    assert page.table.item(0, 0).text() == "06.12.2026"
    assert page.table.item(0, 1).text() == "09:46"
    assert page.table.item(0, 2).text() == "lauf"
    assert page.table.item(0, 3).text() == "Fertig"


def test_log_page_leaves_an_entry_without_time_empty(app) -> None:
    # Alte Einträge ohne Zeitpunkt bleiben leer, statt ein Datum zu erfinden.
    page = LogPage(_Window())
    page.refresh()

    assert page.table.item(1, 0).text() == ""
    assert page.table.item(1, 1).text() == ""
    assert page.table.item(1, 3).text() == "Ohne Zeitpunkt"
