from __future__ import annotations

import pytest

try:  # Qt braucht je nach Rechner zusätzliche Systembibliotheken
    from PySide6.QtWidgets import QApplication, QDialog

    from autoapplication.ui.dialogs import DraftPreviewDialog
except ImportError as exc:  # pragma: no cover - nur ohne Qt-Laufzeit
    pytest.skip(f"Qt nicht lauffähig: {exc}", allow_module_level=True)


@pytest.fixture(scope="module")
def app():
    """Eine Anwendung für alle Widgets dieses Moduls."""
    return QApplication.instance() or QApplication([])


def _bewerbung() -> DraftPreviewDialog:
    return DraftPreviewDialog(
        None,
        email="hr@firma.ch",
        address="Firma AG\nStrasse 1\n9000 Ort",
        salutation="Sehr geehrter Herr Grob",
        subject="Bewerbung als Dispatcher",
        body="Sehr geehrter Herr Grob,\n\nkurz.",
        letter="Sehr geehrter Herr Grob,\n\nDer ganze Brief.",
    )


def test_draft_dialog_returns_six_values(app) -> None:
    dialog = _bewerbung()
    email, anrede, subject, body, letter, files = dialog.values()
    assert email == "hr@firma.ch"
    assert anrede == "Sehr geehrter Herr Grob"
    assert subject == "Bewerbung als Dispatcher"
    assert body.startswith("Sehr geehrter Herr Grob")
    assert letter.endswith("Der ganze Brief.")
    assert files == []


def test_confirm_closes_the_draft_dialog(app) -> None:
    # «Entwurf erstellen» ruft accept(); ein falsch entpacktes values() liess
    # den Dialog früher ohne Meldung offen.
    dialog = _bewerbung()
    dialog.accept()
    assert dialog.result() == QDialog.DialogCode.Accepted


def test_confirm_closes_the_follow_up_dialog(app) -> None:
    dialog = DraftPreviewDialog(
        None,
        email="hr@firma.ch",
        salutation="Sehr geehrte Damen und Herren",
        subject="Nachfrage",
        body="Sehr geehrte Damen und Herren,\n\nkurz.",
        heading="Nachfrage prüfen",
    )
    dialog.accept()
    assert dialog.result() == QDialog.DialogCode.Accepted
