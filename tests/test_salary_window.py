"""Lohnfenster: was es ohne Bildschirm zeigt."""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication, QLabel, QTableWidget

from autoapplication.core.salary import salary_details, salary_options
from autoapplication.ui.dialogs import SalaryDialog

PROFILE = {
    "geschlecht": "m",
    "ausbildung": "Speditionskaufmann EFZ",
    "geburtsdatum": "01.01.1985",
}
TEXT = "Wir suchen mit Master. Bitte geben Sie Ihre Gehaltsvorstellung an."


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _dialog(note: str = "") -> tuple[SalaryDialog, list[dict]]:
    options = salary_options(PROFILE, "Informatiker", TEXT, canton="SG")
    details = salary_details(PROFILE, canton="SG")
    return (
        SalaryDialog(None, "Informatiker – Firma AG", options, details, note),
        options,
    )


def test_window_shows_every_step_of_the_calculation(app) -> None:
    dialog, options = _dialog()
    table = dialog.findChild(QTableWidget)

    assert table is not None
    labels = [table.item(row, 0).text() for row in range(table.rowCount())]
    # Die vier Schritte der neuen Rechnung stehen im Fenster.
    assert "Median im Monat" in labels
    assert "x 13 Monate" in labels
    assert "Jahreslohn inkl. 13. Monatslohn" in labels
    assert "Monatslohn (Jahreslohn : 13)" in labels
    # Eine Spalte je Betrag, dazu die Spalte «Rechnung».
    assert table.columnCount() == len(options) + 1

    # Beide Beträge stehen in jeder Betragsspalte.
    for column in range(1, table.columnCount()):
        assert table.item(0, column).text().startswith("CHF ")


def test_window_shows_the_amounts_and_the_details(app) -> None:
    dialog, options = _dialog(note="Hinweis zum Fenster.")

    texts = [label.text() for label in dialog.findChildren(QLabel)]
    for option in options:
        assert option["amount"] in texts
    # Die Angaben, die den Betrag bestimmen, stehen unter der Rechnung.
    for label in ("Geschlecht", "Datengrundlage", "Aufrundung"):
        assert label in texts
    assert "Hinweis zum Fenster." in texts
