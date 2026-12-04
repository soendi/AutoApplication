from __future__ import annotations

import pytest

try:  # Qt braucht je nach Rechner zusaetzliche Systembibliotheken
    from PySide6.QtWidgets import QApplication

    from autoapplication.core.pipeline import ContactCandidate, ContactChoice
    from autoapplication.ui.dialogs import ContactChoiceDialog
except ImportError as exc:  # pragma: no cover - nur ohne Qt-Laufzeit
    pytest.skip(f"Qt nicht lauffähig: {exc}", allow_module_level=True)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _values(options) -> list[str]:
    return [value for _button, value in options]


def test_dialog_offers_keine_angabe_when_no_address_was_found(app) -> None:
    # Nach dem Neuabruf ist keine Adresse gefunden und die gespeicherte
    # geloescht: das Fenster bietet nur «keine Angabe» an.
    choice = ContactChoice(
        names=[ContactCandidate("Frau Meier", "Stellenseite")],
    )
    dialog = ContactChoiceDialog(
        None,
        choice=choice,
        label="Neue Firma AG – Neue Stelle",
        stored_email="",
        stored_name="Herr Alt",
    )

    assert _values(dialog._emails) == [""]
    assert dialog._emails[0][0].text() == "keine Angabe"
    assert not [button for button, _value in dialog._emails if "(gespeichert)" in button.text()]


def test_dialog_offers_the_saved_address_while_it_is_still_stored(app) -> None:
    # Bleibt die Adresse gespeichert, darf sie zur Wahl stehen.
    choice = ContactChoice(
        names=[ContactCandidate("Frau Meier", "Stellenseite")],
    )
    dialog = ContactChoiceDialog(
        None,
        choice=choice,
        label="Neue Firma AG – Neue Stelle",
        stored_email="alt@muster.ch",
        stored_name="Herr Alt",
    )

    texts = [button.text() for button, _value in dialog._emails]
    assert _values(dialog._emails) == ["alt@muster.ch"]
    assert texts == ["alt@muster.ch   (gespeichert)"]


def test_draft_preview_shows_the_company_page(app) -> None:
    from PySide6.QtWidgets import QLabel

    from autoapplication.ui.dialogs import DraftPreviewDialog

    dialog = DraftPreviewDialog(
        None,
        subject="Bewerbung",
        body="Sehr geehrte Damen und Herren",
        letter="Sehr geehrte Damen und Herren\n\nText.",
        title="Personalberater",
        company="Kanton St.Gallen",
        company_source="https://www.sg.ch/wirtschaft-arbeit/arbeitslos-arbeit-finden/rav.html",
    )
    texts = [label.text() for label in dialog.findChildren(QLabel)]
    assert any("Firmen-Website gelesen:" in text for text in texts)
    assert any("arbeitslos-arbeit-finden/rav.html" in text for text in texts)
