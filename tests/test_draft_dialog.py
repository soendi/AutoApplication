from __future__ import annotations

import pytest

try:  # Qt braucht je nach Rechner zusätzliche Systembibliotheken
    from PySide6.QtGui import QTextCursor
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


def test_proofreading_corrects_a_text_the_user_changed(app) -> None:
    # Früher blieb der Text stehen, sobald er vor dem Klick bearbeitet wurde.
    dialog = _bewerbung()
    dialog.text.setPlainText(
        "Sehr geehrter Herr Grob,\n\nich bewerbe mich kurzfristig auf die stelle."
    )
    dialog.proofread_texts()

    dialog.apply_correction(
        "mail",
        "Sehr geehrter Herr Grob,\n\nIch bewerbe mich kurzfristig auf die Stelle.",
    )

    assert dialog.text.toPlainText().endswith("auf die Stelle.")
    assert dialog.status.text() == "Rechtschreibung geprüft."


def test_text_changed_during_the_check_stays(app) -> None:
    dialog = _bewerbung()
    dialog.text.setPlainText("Sehr geehrter Herr Grob,\n\nkurz.")
    dialog.proofread_texts()

    # Während der Prüfung getippt: die alte Korrektur darf das nicht ersetzen.
    dialog.text.setPlainText("Sehr geehrter Herr Grob,\n\nneuer Absatz.")
    dialog.apply_correction("mail", "Sehr geehrter Herr Grob,\n\nKurz.")

    assert dialog.text.toPlainText().endswith("neuer Absatz.")
    assert "während der Prüfung" in dialog.status.text()


def test_proofreading_without_corrections_says_so(app) -> None:
    dialog = _bewerbung()
    text = dialog.text.toPlainText()
    dialog.proofread_texts()

    dialog.apply_correction("mail", text)

    assert dialog.text.toPlainText() == text
    assert dialog.status.text() == "Keine Korrekturen nötig."


def _select(editor, start: int, end: int) -> None:
    """Einen Bereich im Textfeld markieren."""
    cursor = editor.textCursor()
    cursor.setPosition(start)
    cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
    editor.setTextCursor(cursor)


def test_rewrite_replaces_only_the_selected_text(app) -> None:
    # Nur die Markierung wird ersetzt; der Rest des Briefes bleibt Zeichen
    # für Zeichen stehen.
    dialog = _bewerbung()
    original = dialog.text.toPlainText()
    start = original.index("kurz")
    _select(dialog.text, start, start + len("kurz"))

    assert dialog.rewrite_selection() == ("mail", "kurz")
    dialog.apply_rewrite("knapp und freundlich")

    assert (
        dialog.text.toPlainText()
        == "Sehr geehrter Herr Grob,\n\nknapp und freundlich."
    )
    assert dialog.letter.toPlainText() == "Sehr geehrter Herr Grob,\n\nDer ganze Brief."
    assert dialog.status.text() == "Markierter Text neu formuliert."


def test_rewrite_in_the_letter_leaves_the_mail_alone(app) -> None:
    dialog = _bewerbung()
    original = dialog.letter.toPlainText()
    start = original.index("ganze")
    _select(dialog.letter, start, start + len("ganze"))

    assert dialog.rewrite_selection() == ("letter", "ganze")
    dialog.apply_rewrite("vollständige")

    assert dialog.letter.toPlainText().endswith("Der vollständige Brief.")
    assert dialog.text.toPlainText() == "Sehr geehrter Herr Grob,\n\nkurz."


def test_rewrite_without_selection_asks_for_one(app) -> None:
    dialog = _bewerbung()

    assert dialog.rewrite_selection() is None
    assert "markieren" in dialog.status.text()

    # Ohne Markierung darf ein Ergebnis nichts überschreiben.
    dialog.apply_rewrite("etwas")
    assert dialog.text.toPlainText() == "Sehr geehrter Herr Grob,\n\nkurz."


def test_rewrite_keeps_text_typed_during_the_call(app) -> None:
    dialog = _bewerbung()
    original = dialog.text.toPlainText()
    start = original.index("kurz")
    _select(dialog.text, start, start + len("kurz"))
    dialog.rewrite_selection()

    dialog.text.setPlainText("Sehr geehrter Herr Grob,\n\nneuer Absatz.")
    dialog.apply_rewrite("knapp")

    assert dialog.text.toPlainText().endswith("neuer Absatz.")
    assert "während des Umformulierens" in dialog.status.text()


def test_rewrite_selection_lists_every_paragraph(app) -> None:
    # selectedText() liefert U+2029 statt Zeilenumbrüchen; die KI soll echte
    # Umbrüche sehen.
    dialog = _bewerbung()
    start = dialog.letter.toPlainText().index("Der")
    _select(dialog.letter, start, len(dialog.letter.toPlainText()))

    assert dialog.rewrite_selection() == ("letter", "Der ganze Brief.")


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
