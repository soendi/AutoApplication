"""Dunkles Farbschema: Kontraste, Symbole und Wechsel des Schemas."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

try:
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtWidgets import (
        QApplication,
        QStyle,
        QStyleOptionViewItem,
        QTableWidget,
        QTableWidgetItem,
    )

    from autoapplication.ui import theme
    from autoapplication.ui.applications import StatusRowDelegate
except ImportError as exc:  # pragma: no cover - nur ohne Qt-Laufzeit
    pytest.skip(f"Qt nicht lauffähig: {exc}", allow_module_level=True)

TABLE = "#10131a"


@pytest.fixture()
def app():
    app = QApplication.instance() or QApplication([])
    theme.apply_theme(app, "dark")
    yield app
    theme.apply_theme(app, "dark")


def _luminance(color: str) -> float:
    value = QColor(color)
    parts = [
        part / 12.92 if part <= 0.04045 else ((part + 0.055) / 1.055) ** 2.4
        for part in (value.redF(), value.greenF(), value.blueF())
    ]
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


def _contrast(one: str, two: str) -> float:
    high, low = sorted((_luminance(one), _luminance(two)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_dark_tones_are_readable(app) -> None:
    grounds = [TABLE, *theme.address_backgrounds().values()]
    for name in ("good", "bad", "warn"):
        for ground in grounds:
            assert _contrast(theme.tone(name), ground) >= 4.5


def test_dark_fills_stay_dark_with_readable_text(app) -> None:
    for ground in theme.address_backgrounds().values():
        assert _luminance(ground) < 0.03
    for background, _border, number, caption in theme.card_fills().values():
        assert _luminance(background) < 0.05
        assert _contrast(number, background) >= 4.5
        assert _contrast(caption, background) >= 4.5


def test_stylesheet_icons_exist(app) -> None:
    sheet = app.styleSheet()
    assert "@ICONS@" not in sheet
    paths = set(re.findall(r'url\("([^"]+)"\)', sheet))
    assert len(paths) == 5
    for path in paths:
        assert Path(path).is_file()
        for scale in (2, 3):
            assert Path(path.replace(".png", f"@{scale}x.png")).is_file()


def test_legend_names_the_visible_colour(app) -> None:
    assert "Dunkelgrau: Entwurf" in theme.application_legend()
    theme.apply_theme(app, "light")
    assert "Weiss: Entwurf" in theme.application_legend()
    assert theme.application_color_names()["entwurf"] == "Entwurf (weiss)"


def test_selected_row_keeps_its_status_colour(app) -> None:
    table = QTableWidget(1, 1)
    item = QTableWidgetItem("")
    item.setBackground(QColor(theme.application_colors()["gesendet"]))
    table.setItem(0, 0, item)
    image = QImage(80, 28, QImage.Format.Format_RGB32)
    image.fill(QColor(TABLE))
    option = QStyleOptionViewItem()
    option.widget = table
    option.rect = image.rect()
    option.state = QStyle.StateFlag.State_Enabled | QStyle.StateFlag.State_Selected
    painter = QPainter(image)
    StatusRowDelegate(table).paint(painter, option, table.model().index(0, 0))
    painter.end()
    middle = image.pixelColor(40, 14)
    assert middle.green() > middle.red() + 20
    assert middle.green() > middle.blue() + 10


def test_theme_switch_refreshes_coloured_pages(app, tmp_path) -> None:
    from autoapplication.core.config import Settings
    from autoapplication.core.pipeline import Pipeline
    from autoapplication.core.store import Store
    from autoapplication.ui.main_window import MainWindow

    settings = Settings(tmp_path / "einstellungen.json")
    store = Store(tmp_path / "daten.db")
    window = MainWindow(settings, store, Pipeline(settings, store))
    window._stale_pages.clear()
    box = window.settings_page.theme
    box.setCurrentIndex(box.findData("light"))
    assert id(window.jobs) in window._stale_pages
    assert id(window.overview) in window._stale_pages
    # Ungespeicherte Eingaben in den Einstellungen bleiben stehen.
    assert id(window.settings_page) not in window._stale_pages
    window.close()
