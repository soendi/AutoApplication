from __future__ import annotations

import pytest

try:  # Qt braucht je nach Rechner zusaetzliche Systembibliotheken
    from PySide6.QtWidgets import QApplication

    from autoapplication.core.pipeline import ContactCandidate, ContactChoice
    from autoapplication.core.ostjob import PlaceOption
    from autoapplication.ui.dialogs import (
        AddressDialog,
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


def test_address_dialog_offers_found_addresses_left_and_right_separately(app) -> None:
    dialog = AddressDialog(
        None,
        label="Muster AG – Lagermitarbeiter",
        candidates=[
            {
                "label": "Telefonbuch",
                "street": "Bahnhofstrasse 2",
                "zip": "9542",
                "city": "Münchwilen",
            },
            {
                "label": "Handelsregister (LINDAS)",
                "street": "Hauptstrasse 1",
                "zip": "9436",
                "city": "Balgach",
            },
        ],
        street="Alte Strasse 1",
        zip_code="9542",
        city="Münchwilen",
        contact_street="Alte Strasse 1",
        contact_zip="9542",
        contact_city="Münchwilen",
    )
    # Beide Seiten bieten die gefundenen Adressen an.
    assert dialog.work_candidates.count() == 2
    assert dialog.company_candidates.count() == 2
    assert "Telefonbuch" in dialog.work_candidates.item(0).text()
    assert "Telefonbuch" in dialog.company_candidates.item(0).text()

    # Ein Klick links füllt nur die Firma.
    dialog._pick_company_candidate(dialog.company_candidates.item(1))
    assert (
        dialog.contact_street.text(),
        dialog.contact_zip.text(),
        dialog.contact_city.text(),
    ) == ("Hauptstrasse 1", "9436", "Balgach")
    assert (dialog.street.text(), dialog.zip_code.text(), dialog.city.text()) == (
        "Alte Strasse 1",
        "9542",
        "Münchwilen",
    )

    # Ein Klick rechts füllt nur den Arbeitsort.
    dialog._pick_work_candidate(dialog.work_candidates.item(0))
    assert (dialog.street.text(), dialog.zip_code.text(), dialog.city.text()) == (
        "Bahnhofstrasse 2",
        "9542",
        "Münchwilen",
    )
    assert (
        dialog.contact_street.text(),
        dialog.contact_zip.text(),
        dialog.contact_city.text(),
    ) == ("Hauptstrasse 1", "9436", "Balgach")

    # Felder lassen sich von Hand überschreiben; beide Seiten bleiben getrennt.
    dialog.street.setText("Murgtalstrasse 61")
    dialog.zip_code.setText("9542")
    dialog.city.setText("Münchwilen")
    assert dialog.values() == {
        "street": "Murgtalstrasse 61",
        "zip_code": "9542",
        "city": "Münchwilen",
        "contact_street": "Hauptstrasse 1",
        "contact_zip": "9436",
        "contact_city": "Balgach",
    }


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


def test_draft_preview_checkbox_toggles_the_salary_line(app) -> None:
    from autoapplication.ui.dialogs import DraftPreviewDialog

    satz = (
        "Meine Lohnvorstellung liegt bei CHF 90'000 (Jahreslohn inklusive "
        "13. Monatslohn)."
    )
    brief = (
        "Sehr geehrte Damen und Herren\n\n"
        f"Gerne bewerbe ich mich.\n\n{satz}\n\n"
        "Freundliche Grüsse\nMax Muster"
    )
    dialog = DraftPreviewDialog(
        None, subject="Bewerbung", body="Text.", letter=brief, salary_sentence=satz
    )
    assert dialog.salary_check.isChecked() is True
    assert dialog.salary_check.isEnabled() is True
    # Abwählen nimmt den Satz aus dem Brief.
    dialog.salary_check.setChecked(False)
    assert satz not in dialog.letter.toPlainText()
    # Wieder anhaken setzt ihn zurück.
    dialog.salary_check.setChecked(True)
    assert satz in dialog.letter.toPlainText()
    # Löschen von Hand: Haken und Zeile folgen dem Brieftext.
    dialog.letter.setPlainText(brief.replace(f"{satz}\n\n", ""))
    assert dialog.salary_check.isChecked() is False
    assert "nicht im Brief" in dialog.salary_statement.text()
    # Einfügen von Hand: wieder angehakt.
    dialog.letter.setPlainText(brief)
    assert dialog.salary_check.isChecked() is True
    assert "steht im Brief" in dialog.salary_statement.text()
    # Ein Lohn von Hand im Brief: Der Haken bleibt aus, ist aber bedienbar.
    dialog.letter.setPlainText("Ich verlange CHF 95'000.\n\nFreundliche Grüsse")
    assert dialog.salary_check.isChecked() is False
    assert dialog.salary_check.isEnabled() is True
    # Ohne berechneten Satz bleibt der Haken aus, ist aber bedienbar.
    plain = DraftPreviewDialog(None, subject="Bewerbung", body="Text.", letter=brief)
    assert plain.salary_check.isChecked() is False
    assert plain.salary_check.isEnabled() is True


def test_draft_preview_shows_the_wage_and_refuses_without_it(app, monkeypatch) -> None:
    from PySide6.QtWidgets import QDialog, QMessageBox

    from autoapplication.ui.dialogs import DraftPreviewDialog

    warnings: list[str] = []
    monkeypatch.setattr(
        QMessageBox,
        "warning",
        lambda _parent, _title, text, *a, **k: warnings.append(text),
    )
    brief = (
        "Sehr geehrte Damen und Herren\n\nGerne bewerbe ich mich.\n\n"
        "Freundliche Grüsse\nMax Muster"
    )
    # Ohne Lohnwert bleibt das Feld leer.
    dialog = DraftPreviewDialog(
        None,
        email="bewerbung@firma.ch",
        subject="Bewerbung",
        body="Text.",
        letter=brief,
    )
    assert dialog.salary_amount.text() == ""
    assert dialog.salary_check.isEnabled() is True
    # Angehakt ohne Lohnwert: kein Entwurf, dafür ein Hinweis.
    dialog.salary_check.setChecked(True)
    assert "Lohnwert fehlt" in dialog.salary_statement.text()
    dialog.accept()
    assert dialog.result() != QDialog.DialogCode.Accepted
    assert warnings and "Lohnwert fehlt" in warnings[0]
    # Ohne Haken entsteht der Entwurf.
    dialog.salary_check.setChecked(False)
    dialog.accept()
    assert dialog.result() == QDialog.DialogCode.Accepted
    # Mit Lohnwert steht er im Feld, und der Entwurf entsteht.
    satz = "Meine Lohnvorstellung liegt bei CHF 90'000."
    full = (
        "Sehr geehrte Damen und Herren\n\n"
        f"Gerne bewerbe ich mich.\n\n{satz}\n\n"
        "Freundliche Grüsse\nMax Muster"
    )
    with_wage = DraftPreviewDialog(
        None,
        email="bewerbung@firma.ch",
        subject="Bewerbung",
        body="Text.",
        letter=full,
        salary_sentence=satz,
        salary_amount="CHF 90'000",
    )
    assert with_wage.salary_amount.text() == "CHF 90'000"
    assert with_wage.salary_check.isChecked() is True
    with_wage.accept()
    assert with_wage.result() == QDialog.DialogCode.Accepted


def test_draft_preview_says_when_the_letter_has_no_wage(app) -> None:
    from autoapplication.ui.dialogs import DraftPreviewDialog

    statement = (
        "Die Anzeige fragt nicht nach dem Lohn. Darum steht keine "
        "Lohnvorstellung im Brief."
    )
    dialog = DraftPreviewDialog(
        None,
        subject="Bewerbung",
        body="Text.",
        letter="Text.",
        salary_statement=statement,
    )
    assert dialog.salary_statement.isVisibleTo(dialog) is True
    assert "fragt nicht nach dem Lohn" in dialog.salary_statement.text()
    # Ohne Angabe bleibt die Zeile weg.
    plain = DraftPreviewDialog(None, subject="Bewerbung", body="Text.", letter="Text.")
    assert plain.salary_statement.isVisibleTo(plain) is False
