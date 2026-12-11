"""Statusfenster der Stellensuche: Schritte zeigen und abbrechen."""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication

from autoapplication.ui.dialogs import SearchProgressDialog


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_each_step_is_shown_and_kept_in_the_log(app) -> None:
    dialog = SearchProgressDialog()
    dialog.show_step("Anzeige 1 von 2: Solution Engineer bei Muster AG")

    assert "Solution Engineer" in dialog.step.text()
    assert "Anzeige 1 von 2" in dialog.log.toPlainText()

    dialog.show_step("Adresse und PLZ: Solution Engineer (1 von 2)")
    log = dialog.log.toPlainText()
    assert "Anzeige 1 von 2" in log
    assert "Adresse und PLZ" in log
    dialog.finish()


def test_cancel_asks_once_and_disables_the_button(app) -> None:
    dialog = SearchProgressDialog()
    asked: list[bool] = []
    dialog.cancel_requested.connect(lambda: asked.append(True))

    dialog.cancel_button.click()

    assert asked == [True]
    assert dialog.cancel_button.isEnabled() is False
    assert "abgebrochen" in dialog.step.text()
    dialog.finish()


def test_the_window_does_not_close_while_the_search_runs(app) -> None:
    dialog = SearchProgressDialog()
    dialog.show()
    # Das Kreuz waehrend des Laufs: nichts passiert.
    assert dialog.close() is False
    assert dialog.isVisible() is True
    dialog.finish()
