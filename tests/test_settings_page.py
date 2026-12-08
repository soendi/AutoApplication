"""Einstellungen: Quellen, Häkchen und erhaltene Freitexte.

Der Reiter «Persönliches» hat das Feld «Ausweise, Bewilligungen» verloren;
die Häkchen prüfen die Ausweise einzeln. Was früher als Freitext dort stand –
etwa «ADR-Schein» –, muss beim Speichern erhalten bleiben und weiter als
Beleg zählen.
"""

from __future__ import annotations

import pytest

try:  # Qt braucht je nach Rechner zusätzliche Systembibliotheken
    from PySide6.QtWidgets import QApplication

    from autoapplication.core.config import Settings
    from autoapplication.ui.settings_page import SettingsPage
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
