"""Einstellungen: Quellen, Häkchen und erhaltene Freitexte.

Der Reiter «Persönliches» hat das Feld «Ausweise, Bewilligungen» verloren;
die Häkchen prüfen die Ausweise einzeln. Was früher als Freitext dort stand –
etwa «ADR-Schein» –, muss beim Speichern erhalten bleiben und weiter als
Beleg zählen.
"""

from __future__ import annotations

import pytest

try:  # Qt braucht je nach Rechner zusätzliche Systembibliotheken
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    from autoapplication.core.config import Settings
    from autoapplication.ui.settings_page import (
        STATION_ABGESCHLOSSEN,
        STATION_AUSBILDUNG,
        SettingsPage,
    )
except ImportError as exc:  # pragma: no cover - nur ohne Qt-Laufzeit
    pytest.skip(f"Qt nicht lauffähig: {exc}", allow_module_level=True)

TEXT = "ADR-Schein, Führerausweis Kat. B"


class _Store:
    def log(self, *args, **kwargs) -> None:
        pass


class _Window:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.store = _Store()

    def __getattr__(self, name):
        return lambda *args, **kwargs: None

    def statusBar(self):
        class _Bar:
            def showMessage(self, *args, **kwargs) -> None:
                pass

        return _Bar()


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _page(path, app) -> SettingsPage:
    return SettingsPage(_Window(Settings(path).load()))


def test_both_sources_are_off_after_installation(app, tmp_path) -> None:
    page = _page(tmp_path / "einstellungen.json", app)
    assert page.api_enabled.isChecked() is False
    assert page.jobscout24_enabled.isChecked() is False
    assert not any(box.isChecked() for box in page.merkmale_boxes.values())


def test_saved_licence_text_survives_the_removed_field(app, tmp_path) -> None:
    path = tmp_path / "einstellungen.json"
    settings = Settings(path).load()
    settings.set("profile.ausweise", TEXT)
    settings.save()

    page = SettingsPage(_Window(settings))
    # Das Feld gibt es nicht mehr; der gespeicherte Text bleibt trotzdem.
    assert not hasattr(page, "ausweise")
    page.save()

    reloaded = Settings(path).load()
    assert reloaded.text("profile.ausweise") == TEXT
    # Er zählt weiter als Beleg im Bewerbungsreife-Check.
    assert reloaded.profile()["ausweise"] == TEXT


def test_capabilities_round_trip(app, tmp_path) -> None:
    path = tmp_path / "einstellungen.json"
    page = _page(path, app)
    page.merkmale_boxes["kat_c"].setChecked(True)
    page.merkmale_boxes["arbeitsbewilligung"].setChecked(True)
    page.save()

    again = _page(path, app)
    checked = {key for key, box in again.merkmale_boxes.items() if box.isChecked()}
    assert checked == {"kat_c", "arbeitsbewilligung"}


def test_gender_is_saved_and_loaded(app, tmp_path) -> None:
    path = tmp_path / "einstellungen.json"
    page = _page(path, app)
    assert page.gender.currentData() == ""
    page.gender.setCurrentIndex(page.gender.findData("f"))
    page.save()

    assert Settings(path).load().text("profile.geschlecht") == "f"
    again = _page(path, app)
    assert again.gender.currentData() == "f"


def test_capability_grid_is_built_column_by_column(app, tmp_path) -> None:
    page = _page(tmp_path / "einstellungen.json", app)
    assert "pikettdienst" in page.merkmale_boxes
    assert "adr" in page.merkmale_boxes
    grid = page.merkmale_boxes["arbeitsbewilligung"].parentWidget().layout()
    # Spalte 1, Zeilen 0 bis 3: Bewilligung und Bereitschaft untereinander.
    order = ["arbeitsbewilligung", "schicht", "wochenende", "pikettdienst"]
    for row, key in enumerate(order):
        position = grid.getItemPosition(grid.indexOf(page.merkmale_boxes[key]))
        assert position[:2] == (row, 0)
    # Spalte 2: Auto, alle Kategorien, Staplerschein, ADR-Schein.
    position = grid.getItemPosition(grid.indexOf(page.all_categories))
    assert position[:2] == (1, 1)
    assert grid.getItemPosition(grid.indexOf(page.merkmale_boxes["adr"]))[:2] == (
        3,
        1,
    )


def test_all_categories_ticks_every_licence(app, tmp_path) -> None:
    page = _page(tmp_path / "einstellungen.json", app)
    categories = [
        box for key, box in page.merkmale_boxes.items() if key.startswith("kat_")
    ]
    page.all_categories.click()
    assert categories and all(box.isChecked() for box in categories)
    # Einzelne Kategorie abwählen: das Sammel-Häkchen geht mit aus.
    page.merkmale_boxes["kat_c"].setChecked(False)
    assert page.all_categories.isChecked() is False
    # Ein Klick ergänzt wieder alle, der nächste nimmt alle zurück.
    page.all_categories.click()
    assert all(box.isChecked() for box in categories)
    page.all_categories.click()
    assert not any(box.isChecked() for box in categories)


def test_database_tab_counts_and_deletes_after_confirmation(
    app, tmp_path, monkeypatch
) -> None:
    from PySide6.QtWidgets import QMessageBox

    from autoapplication.core.models import Job
    from autoapplication.core.store import Store

    window = _Window(Settings(tmp_path / "e.json").load())
    window.store = Store(tmp_path / "daten.db")
    job = Job(
        id="jobscout24:1",
        source="jobscout24",
        source_id="1",
        title="Lagerist",
        company="Muster AG",
        city="Balgach",
        description="Lager",
    )
    window.store.upsert_job(job, now="2026-11-01T10:00:00+00:00")
    page = SettingsPage(window)

    page.delete_source.setCurrentIndex(page.delete_source.findData("jobscout24"))
    assert "1 Stelle betroffen" in page.delete_count.text()

    asked: list[str] = []
    monkeypatch.setattr(
        QMessageBox, "question", lambda *args, **kwargs: QMessageBox.StandardButton.No
    )
    page.delete_filtered_jobs()
    assert window.store.count_jobs() == 1

    monkeypatch.setattr(
        QMessageBox, "question", lambda *args, **kwargs: QMessageBox.StandardButton.Yes
    )
    monkeypatch.setattr(
        QMessageBox, "information", lambda *args, **kwargs: asked.append(args[2])
    )
    page.delete_filtered_jobs()
    assert window.store.count_jobs() == 0
    assert "Keine Stelle betroffen" in page.delete_count.text()
    assert asked and "gelöscht" in asked[0]


def test_invalid_birth_date_warns_and_saves_nothing(app, tmp_path, monkeypatch) -> None:
    from PySide6.QtWidgets import QMessageBox

    path = tmp_path / "einstellungen.json"
    page = _page(path, app)
    hints: list[str] = []
    monkeypatch.setattr(
        QMessageBox, "warning", lambda *args, **kwargs: hints.append(args[2])
    )

    page.vorname.setText("Erika")
    page.geburtstag.setText("31.02.1985")
    page.save()
    assert hints and "kein gültiges Datum" in hints[0]
    assert Settings(path).load().text("profile.vorname") == ""
    assert Settings(path).load().text("profile.geburtsdatum") == ""

    page.geburtstag.setText("01.01.2030")
    page.save()
    assert "liegt in der Zukunft" in hints[-1]

    page.geburtstag.setText("14.03.1985")
    page.save()
    assert Settings(path).load().text("profile.geburtsdatum") == "14.03.1985"
    assert Settings(path).load().text("profile.vorname") == "Erika"



def test_the_salary_rounding_is_saved_as_a_number(app, tmp_path) -> None:
    path = tmp_path / "einstellungen.json"
    page = _page(path, app)
    # Das Feld steht zwischen Ausbildung und Interessen; ohne Wert ist es leer.
    assert page.gehalt_rundung.text() == ""
    page.gehalt_rundung.setText("5'000")
    page.save()
    assert Settings(path).load().text("profile.gehalt_rundung") == "5000"
    # Ein leeres Feld bleibt leer: Dann wird nicht aufgerundet.
    page.gehalt_rundung.setText("")
    page.save()
    assert Settings(path).load().text("profile.gehalt_rundung") == ""


def test_theme_choice_is_saved(app, tmp_path) -> None:
    from autoapplication.ui.theme import apply_theme

    path = tmp_path / "einstellungen.json"
    page = _page(path, app)

    labels = [page.theme.itemText(index) for index in range(page.theme.count())]
    assert labels == ["Dunkel", "Hell"]

    page.theme.setCurrentIndex(page.theme.findData("light"))
    page.save()
    assert Settings(path).load().text("ansicht.theme") == "light"

    # Zurueck auf dunkel, damit die weiteren Tests wie gewohnt aussehen.
    apply_theme(QApplication.instance(), "dark")


def test_light_theme_keeps_marked_table_rows_readable(app) -> None:
    from autoapplication.ui.theme import apply_theme

    apply_theme(QApplication.instance(), "light")
    sheet = QApplication.instance().styleSheet()

    # Die markierte Zeile ist hellblau unterlegt; weisse Schrift waere dort
    # nicht lesbar.
    assert "selection-color: #10141a" in sheet
    assert "QTableWidget::item:selected" in sheet

    apply_theme(QApplication.instance(), "dark")


def test_light_tones_are_dark(app) -> None:
    from autoapplication.ui.theme import apply_theme, tone

    apply_theme(QApplication.instance(), "light")
    # Hinweis, gut und schlecht: auf Weiss nur dunkel lesbar.
    assert tone("hint") == "#6b7280"
    assert tone("good") == "#1e8449"
    assert tone("bad") == "#c0392b"

    apply_theme(QApplication.instance(), "dark")
    assert tone("hint") == "#8a919c"


def test_station_checkboxes_give_the_education(app, tmp_path) -> None:
    path = tmp_path / "einstellungen.json"
    page = _page(path, app)
    page.werdegang.setRowCount(0)
    page._add_station_row(
        ("2014", "2018", "Muster AG", "Speditionskaufmann EFZ", "Zoll"),
        ausbildung=True,
        abgeschlossen=True,
    )
    page._add_station_row(("2019", "", "Andere AG", "Lagerist", ""))
    page.save()

    # Das Textfeld «Ausbildung» gibt es nicht mehr.
    assert not hasattr(page, "ausbildung")

    reloaded = Settings(path).load()
    # Die abgeschlossene Ausbildung kommt aus dem Häkchen.
    assert reloaded.text("profile.ausbildung") == "Speditionskaufmann EFZ"
    assert reloaded.get("profile.werdegang_ausbildung") == [
        "2014|2018|Muster AG|Speditionskaufmann EFZ"
    ]

    # Nach dem Neuladen stehen die Haekchen an derselben Station.
    again = SettingsPage(_Window(reloaded))
    assert again._station_checked(0, STATION_AUSBILDUNG) is True
    assert again._station_checked(0, STATION_ABGESCHLOSSEN) is True
    assert again._station_checked(1, STATION_AUSBILDUNG) is False


def test_completed_station_counts_as_education(app, tmp_path) -> None:
    page = _page(tmp_path / "einstellungen.json", app)
    page.werdegang.setRowCount(0)
    page._add_station_row(("2020", "2021", "Muster AG", "Lagerist", ""))

    # Ein Haken bei «Abgeschlossen» setzt «Ausbildung» mit.
    page.werdegang.item(0, STATION_ABGESCHLOSSEN).setCheckState(
        Qt.CheckState.Checked
    )

    assert page._station_checked(0, STATION_AUSBILDUNG) is True


def test_removing_the_mark_clears_the_education(app, tmp_path) -> None:
    path = tmp_path / "einstellungen.json"
    page = _page(path, app)
    page.werdegang.setRowCount(0)
    page._add_station_row(
        ("2014", "2018", "Muster AG", "Speditionskaufmann EFZ", ""),
        ausbildung=True,
        abgeschlossen=True,
    )
    page.save()
    assert Settings(path).load().text("profile.ausbildung") == "Speditionskaufmann EFZ"

    again = SettingsPage(_Window(Settings(path).load()))
    for column in (STATION_AUSBILDUNG, STATION_ABGESCHLOSSEN):
        again.werdegang.item(0, column).setCheckState(Qt.CheckState.Unchecked)
    again.save()

    # Kein Häkchen mehr: die Ausbildung ist leer.
    assert Settings(path).load().text("profile.ausbildung") == ""
