from __future__ import annotations

import pytest

try:  # Qt braucht je nach Rechner zusaetzliche Systembibliotheken
    from PySide6.QtWidgets import QApplication

    from autoapplication.core.pipeline import ContactCandidate, ContactChoice
    from autoapplication.core.ostjob import PlaceOption
    from autoapplication.ui.dialogs import (
        BrokerCandidatesDialog,
        ContactChoiceDialog,
        PlaceChoiceDialog,
        PostalCodeChoiceDialog,
    )
except ImportError as exc:  # pragma: no cover - nur ohne Qt-Laufzeit
    pytest.skip(f"Qt nicht lauffähig: {exc}", allow_module_level=True)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_place_choice_offers_each_field_and_ok_takes_the_pick(app) -> None:
    # Zwei gefundene Orte: jedes Feld bietet seine Werte an.
    dialog = PlaceChoiceDialog(
        None,
        [
            PlaceOption("Buchs 9470 (SG)", "buchs-sg-9470"),
            PlaceOption("Buchs 8107 (ZH)", "buchs-zh-8107"),
        ],
    )
    places = [dialog.place.itemText(i) for i in range(dialog.place.count())]
    codes = [dialog.code.itemText(i) for i in range(dialog.code.count())]
    assert places == ["Buchs 9470 (SG)", "Buchs 8107 (ZH)"]
    assert codes == ["buchs-sg-9470", "buchs-zh-8107"]

    # Mit dem Ort wandern Kennung und Ortswert mit.
    dialog.place.setCurrentIndex(1)
    assert dialog.chosen() == {
        "place": "Buchs 8107 (ZH)",
        "code": "buchs-zh-8107",
        "value": "Buchs 8107 (ZH)",
    }
    # Jedes Feld bleibt einzeln waehlbar.
    dialog.code.setCurrentIndex(0)
    assert dialog.chosen()["code"] == "buchs-sg-9470"


def test_postal_code_dialog_offers_the_found_codes_once(app) -> None:
    dialog = PostalCodeChoiceDialog(None, ["8003", "8004", "8003"])

    assert [dialog.codes.itemText(i) for i in range(dialog.codes.count())] == [
        "8003",
        "8004",
    ]
    dialog.codes.setCurrentIndex(1)
    assert dialog.chosen() == "8004"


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


def test_broker_candidates_dialog_lists_and_returns_checked(app) -> None:
    from PySide6.QtCore import Qt

    dialog = BrokerCandidatesDialog(None, ["Randstad AG", "Adecco AG"])
    assert dialog.selected() == []
    assert dialog.list.item(0).text() == "Randstad AG"
    # Standardmässig ist nichts angehakt - die Firma muss bewusst gewählt sein.
    assert (
        dialog.list.item(0).checkState() == Qt.CheckState.Unchecked
    )
    dialog.list.item(1).setCheckState(Qt.CheckState.Checked)
    assert dialog.selected() == ["Adecco AG"]


def test_draft_preview_shows_the_salary_basis(app) -> None:
    from autoapplication.ui.dialogs import DraftPreviewDialog

    basis = (
        "Ausbildung Berufsausbildung (EFZ/EBA), Median CHF 7'050 im Monat "
        "(Mann), Altersband 40–49, x 13 = CHF 91'650, Jahreslohn "
        "aufgerundet auf CHF 100'000, Monatslohn CHF 7'692."
    )
    dialog = DraftPreviewDialog(
        None, subject="Bewerbung", body="Text.", letter="Text.", salary_basis=basis
    )
    assert dialog.salary_hint.isVisibleTo(dialog) is True
    assert basis in dialog.salary_hint.text()

    # Ohne Lohnvorstellung im Brief bleibt die Zeile weg.
    plain = DraftPreviewDialog(None, subject="Bewerbung", body="Text.", letter="Text.")
    assert plain.salary_hint.isVisibleTo(plain) is False
