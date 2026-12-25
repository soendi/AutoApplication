"""Farbschema fuer AutoApplication: dunkel (Standard) oder hell."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

ACCENT = "#4d8dff"

# Gewaehltes Farbschema; apply_theme setzt es.
_ACTIVE = "dark"

THEME_LABELS = {"dark": "Dunkel", "light": "Hell"}
DEFAULT_THEME = "dark"

# Passungsfarben fuer die Stellenliste. Der Text bleibt hell, deshalb dunkle
# Toene mit genug Kontrast.
FIT_COLORS = {
    "gut": "#24513a",
    "mittel": "#5a4d16",
    "schwach": "#6b3a16",
    "kein": "#5c2326",
}
# Dieselben Toene fuer den hellen Modus: helle Flaechen, dunkler Text.
FIT_COLORS_LIGHT = {
    "gut": "#d7f0e1",
    "mittel": "#fdf0cc",
    "schwach": "#fde3cf",
    "kein": "#fbdadd",
}
FIT_LABELS = {
    "gut": "passt gut",
    "mittel": "weniger gut",
    "schwach": "noch weniger gut",
    "kein": "passt gar nicht",
}

# Farben der Bewerbungen nach Status:
# Entwurf weiss/neutral, Gesendet gruen, Nachgefragt orange,
# Antwort orange, Einladung und Zusage gruen, Absage rot, Archiviert grau.
APPLICATION_COLORS = {
    "entwurf": "#2a2e36",
    "gesendet": FIT_COLORS["gut"],
    "nachgefasst": FIT_COLORS["schwach"],
    "info": FIT_COLORS["schwach"],
    "zusage": FIT_COLORS["gut"],
    "einladung": FIT_COLORS["gut"],
    "absage": FIT_COLORS["kein"],
    "archiviert": "#3b414b",
}
APPLICATION_COLORS_LIGHT = {
    "entwurf": "#f1f4f8",
    "gesendet": FIT_COLORS_LIGHT["gut"],
    "nachgefasst": FIT_COLORS_LIGHT["schwach"],
    "info": FIT_COLORS_LIGHT["schwach"],
    "zusage": FIT_COLORS_LIGHT["gut"],
    "einladung": FIT_COLORS_LIGHT["gut"],
    "absage": FIT_COLORS_LIGHT["kein"],
    "archiviert": "#e4e8ee",
}
APPLICATION_COLOR_NAMES = {
    "entwurf": "Entwurf (weiss)",
    "gesendet": "Gesendet (grün)",
    "nachgefasst": "Nachgefragt (orange)",
    "info": "Antwort (orange)",
    "zusage": "Zusage Stelle (grün)",
    "einladung": "Einladung Gespräch (grün)",
    "absage": "Absage (rot)",
    "archiviert": "Archiviert (grau)",
}
# Im dunklen Schema ist die Flaeche eines Entwurfs nicht weiss.
_DRAFT_NAME_DARK = "Entwurf (dunkelgrau)"


def active_theme() -> str:
    """Das gewaehlte Farbschema: «dark» oder «light»."""
    return _ACTIVE


def fit_colors() -> dict[str, str]:
    """Passungsfarben des gewaehlten Farbschemas."""
    return FIT_COLORS if _ACTIVE == "dark" else FIT_COLORS_LIGHT


def application_colors() -> dict[str, str]:
    """Statusfarben der Bewerbungen im gewaehlten Farbschema."""
    return APPLICATION_COLORS if _ACTIVE == "dark" else APPLICATION_COLORS_LIGHT


def application_color_names() -> dict[str, str]:
    """Status mit dem Namen der Farbe, die im aktiven Schema zu sehen ist."""
    if _ACTIVE == "dark":
        return {**APPLICATION_COLOR_NAMES, "entwurf": _DRAFT_NAME_DARK}
    return APPLICATION_COLOR_NAMES


def application_legend() -> str:
    """Farblegende der Bewerbungen im aktiven Schema."""
    draft = "Dunkelgrau" if _ACTIVE == "dark" else "Weiss"
    return (
        "Farbe der Zeile nach Status:\n"
        f"{draft}: Entwurf\n"
        "Grün: Gesendet, Einladung, Zusage\n"
        "Orange: Nachgefragt, Antwort\n"
        "Rot: Absage\n"
        "Grau: Archiviert"
    )


# Kacheln der Uebersicht, sobald etwas zu tun ist: Flaeche, Rand, Zahl und
# Beschriftung. Hell: Pastell mit dunkler Schrift. Dunkel: Flaeche nur leicht
# getoent, Rand und Zahl tragen die Farbe.
CARD_FILLS = {
    "neu": ("#c8e9d2", "#8dcfa4", "#10261a", "#10261a"),
    "passend": ("#cfdffb", "#93b9ec", "#0e2140", "#0e2140"),
    "nachfrage": ("#f7dfec", "#d9a6c8", "#3d122c", "#3d122c"),
    "entwurf": ("#e6e6e6", "#bfbfbf", "#1f1f1f", "#1f1f1f"),
    "wartet": ("#fbeec2", "#e8cf7d", "#3d3200", "#3d3200"),
    "einladung": ("#c6ecec", "#83d3d3", "#0d3030", "#0d3030"),
    "zusage": ("#e2dcf8", "#b2a3e8", "#231a45", "#231a45"),
    "antwort": ("#fadcdc", "#e9a8a8", "#4a1616", "#4a1616"),
}
CARD_FILLS_DARK = {
    "neu": ("#17241f", "#2f6b4b", "#7ddba3", "#c3cad6"),
    "passend": ("#172133", "#33588f", "#8ab4ff", "#c3cad6"),
    "nachfrage": ("#261a25", "#7a4369", "#eea3d2", "#c3cad6"),
    "entwurf": ("#1f2229", "#4b5361", "#d5dae2", "#c3cad6"),
    "wartet": ("#242117", "#6e5c26", "#ecca67", "#c3cad6"),
    "einladung": ("#152527", "#2d686b", "#72d4d6", "#c3cad6"),
    "zusage": ("#1f1c30", "#594b96", "#b9a8f5", "#c3cad6"),
    "antwort": ("#3a1b1f", "#b84d54", "#ff9fa4", "#f0d5d7"),
}
# Ungelesene Antworten atmen zwischen dem ruhigen und einem kraeftigeren Ton.
PULSE_FILLS = {"antwort": ("#f3bcbc", "#dd8a8a")}
PULSE_FILLS_DARK = {"antwort": ("#542329", "#e8686f")}


def card_fills() -> dict[str, tuple[str, str, str, str]]:
    """Kachelfarben des gewaehlten Farbschemas."""
    return CARD_FILLS_DARK if _ACTIVE == "dark" else CARD_FILLS


def pulse_fills() -> dict[str, tuple[str, str]]:
    """Pulsfarben (Flaeche, Rand) des gewaehlten Farbschemas."""
    return PULSE_FILLS_DARK if _ACTIVE == "dark" else PULSE_FILLS


# Feine Hintergruende der Adressspalten: Arbeitsstelle gelblich, Kontakt
# blaeulich. Dunkel nur ein Hauch ueber der Tabellenflaeche.
_ADDRESS_BACKGROUNDS = {
    "dark": {"work": "#1f1e18", "contact": "#151f2c"},
    "light": {"work": "#fffbea", "contact": "#eef7ff"},
}


def address_backgrounds() -> dict[str, str]:
    """Hintergrund der Adressspalten («work», «contact») im aktiven Schema."""
    return _ADDRESS_BACKGROUNDS[_ACTIVE]


def fit_level(score: int, min_score: int) -> str:
    """Passung einordnen - von deutlich über der Schwelle bis kein Treffer."""
    threshold = max(1, int(min_score))
    if score >= threshold + 1:
        return "gut"
    if score >= threshold:
        return "mittel"
    if score >= 1:
        return "schwach"
    return "kein"

STYLESHEET = """
QMainWindow, QDialog { background: #14161b; }
QWidget { color: #e6e8ec; }
QWidget#Header { background: #171a20; border-bottom: 1px solid #23272f; }
QWidget#Toolbar { background: #14161b; border-bottom: 1px solid #23272f; }
QFrame#Card { background: #191c23; border: 1px solid #262b34; border-radius: 10px; }
QLabel { background: transparent; }
QLabel#AppTitle { font-size: 16px; font-weight: 700; }
QLabel#AppSubtitle { color: #8b95a5; font-size: 11px; }
QLabel#SectionLabel {
    color: #7f8794; font-size: 10px; font-weight: 700; letter-spacing: 1px;
}
QLabel#CardTitle { font-size: 13px; font-weight: 600; }
QLabel#CardNumber { font-size: 26px; font-weight: 700; color: #ffffff; }
QLabel#Hint { color: #7f8794; font-size: 11px; }
QLabel#Ok { color: #63d9a8; font-size: 11px; }
QLabel#Danger { color: #ff8a8f; font-size: 11px; }
QLabel#VersionChip {
    color: #9aa3b2; background: #1d2027; border: 1px solid #2b313c;
    border-radius: 9px; padding: 2px 9px; font-size: 11px;
}
QPushButton {
    background: #23272f; border: 1px solid #303643; border-radius: 8px;
    padding: 8px 14px; font-weight: 500;
}
QPushButton:hover { background: #2b303a; border-color: #3a4150; }
QPushButton:pressed { background: #1d2028; }
QPushButton:disabled { color: #5b6472; background: #1a1d24; border-color: #242832; }
QPushButton#Primary {
    background: #4d8dff; border: 1px solid #6aa1ff; color: #ffffff; font-weight: 600;
}
QPushButton#Primary:hover { background: #6aa1ff; }
QPushButton#Primary:pressed { background: #3567d8; }
QPushButton#Primary:disabled { background: #22314c; border-color: #26364f; color: #6b7c94; }
QPushButton#Ghost { background: transparent; border: 1px solid #2b313c; color: #9aa3b2; }
QPushButton#Ghost:hover { background: #1d2027; color: #e6e8ec; }
QPushButton#BigButton {
    background: #1b2029; border: 1px solid #303643; border-radius: 10px;
    padding: 14px 18px; font-size: 12.5px; font-weight: 600;
}
QPushButton#BigButton:hover { background: #232b36; border-color: #3a4150; }
QPushButton#BigPrimary {
    background: #4d8dff; border: 1px solid #6aa1ff; color: #ffffff;
    border-radius: 10px; padding: 14px 18px; font-size: 12.5px; font-weight: 700;
}
QPushButton#BigPrimary:hover { background: #6aa1ff; }
QPushButton#BigPrimary:pressed { background: #3567d8; }
QPushButton#Mini {
    background: transparent; border: 1px solid #2b313c; color: #9aa3b2;
    border-radius: 6px; padding: 1px 9px; font-size: 11px;
}
QPushButton#Mini:hover { background: #1d2027; color: #e6e8ec; border-color: #3a4150; }
QPushButton#FilterChip {
    border: 1px solid #3d5c8f; border-radius: 10px; padding: 3px 10px;
    background: #1b2a42; color: #b9d0fb;
}
QPushButton#FilterChip:hover { background: #243757; color: #e6eefc; }
/* Eingabefelder liegen heller als Fenster (#14161b) und Karten (#191c23)
   und haben einen eigenen Rahmen, damit sie ohne Fokus sichtbar sind. */
QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit,
QTimeEdit {
    background: #252b36; border: 1px solid #4f5a6b; border-radius: 7px;
    padding: 6px 8px; color: #eef1f5;
    selection-background-color: #4d8dff; selection-color: #ffffff;
}
QLineEdit:hover, QPlainTextEdit:hover, QComboBox:hover, QSpinBox:hover,
QDoubleSpinBox:hover, QDateEdit:hover, QTimeEdit:hover { border-color: #66738a; }
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus,
QDoubleSpinBox:focus, QDateEdit:focus, QTimeEdit:focus {
    background: #2a3140; border: 1px solid #6aa1ff;
}
QLineEdit:disabled, QPlainTextEdit:disabled, QComboBox:disabled,
QSpinBox:disabled, QDoubleSpinBox:disabled {
    color: #7d8694; background: #1d222b; border-color: #353d4a;
}
QTextBrowser {
    background: #10131a; border: 1px solid #262b34; border-radius: 8px;
    padding: 8px;
}
QComboBox QAbstractItemView {
    background: #1b1e25; border: 1px solid #2b313c; selection-background-color: #4d8dff;
}
QCheckBox { spacing: 8px; }
/* Haken und Pfeile mit eigenem Rahmen: Die Standardzeichnung verschwindet auf
   den dunklen Flaechen. */
QCheckBox::indicator, QTableWidget::indicator, QListWidget::indicator {
    width: 14px; height: 14px; background: #1d222b;
    border: 1px solid #7a879c; border-radius: 4px;
}
QCheckBox::indicator:hover { border-color: #a7b3c6; }
QCheckBox:focus::indicator { border-color: #6aa1ff; }
QCheckBox::indicator:checked, QTableWidget::indicator:checked,
QListWidget::indicator:checked {
    background: #3f78e0; border-color: #6aa1ff;
    image: url("@ICONS@/ui-check.png");
}
QCheckBox::indicator:disabled { background: #1a1d24; border-color: #3f4856; }
QCheckBox::indicator:checked:disabled { background: #2c3f63; border-color: #3f5580; }
QRadioButton::indicator {
    width: 12px; height: 12px; background: #1d222b;
    border: 1px solid #7a879c; border-radius: 7px;
}
QRadioButton::indicator:hover { border-color: #a7b3c6; }
QRadioButton::indicator:checked {
    width: 6px; height: 6px; background: #ffffff;
    border: 4px solid #3f78e0;
}
QSpinBox, QDoubleSpinBox { padding-right: 24px; }
QSpinBox::up-button, QDoubleSpinBox::up-button {
    subcontrol-origin: border; subcontrol-position: top right;
    width: 22px; border: none; border-left: 1px solid #4f5a6b;
    border-top-right-radius: 6px; background: transparent; margin: 1px 1px 0 0;
}
QSpinBox::down-button, QDoubleSpinBox::down-button {
    subcontrol-origin: border; subcontrol-position: bottom right;
    width: 22px; border: none; border-left: 1px solid #4f5a6b;
    border-bottom-right-radius: 6px; background: transparent; margin: 0 1px 1px 0;
}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover { background: #3a4456; }
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {
    image: url("@ICONS@/ui-arrow-up.png"); width: 10px; height: 8px;
}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow, QComboBox::down-arrow,
QDateTimeEdit::down-arrow {
    image: url("@ICONS@/ui-arrow-down.png"); width: 10px; height: 8px;
}
QSpinBox::up-arrow:disabled, QSpinBox::up-arrow:off,
QDoubleSpinBox::up-arrow:disabled, QDoubleSpinBox::up-arrow:off {
    image: url("@ICONS@/ui-arrow-up-off.png");
}
QSpinBox::down-arrow:disabled, QSpinBox::down-arrow:off,
QDoubleSpinBox::down-arrow:disabled, QDoubleSpinBox::down-arrow:off,
QComboBox::down-arrow:disabled {
    image: url("@ICONS@/ui-arrow-down-off.png");
}
QComboBox::drop-down, QDateTimeEdit::drop-down {
    subcontrol-origin: border; subcontrol-position: center right;
    width: 24px; border: none; background: transparent;
}
QGroupBox {
    border: 1px solid #262b34; border-radius: 9px; margin-top: 14px;
    padding: 12px 10px 10px 10px; font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin; left: 12px; padding: 0 6px; color: #9aa3b2;
}
QTableWidget {
    background: #10131a; border: 1px solid #262b34; border-radius: 8px;
    gridline-color: #1d222b; selection-background-color: #262c36;
}
QTableWidget::item { padding: 4px 6px; }
QListWidget {
    background: #10131a; border: 1px solid #262b34; border-radius: 8px;
    padding: 4px; outline: none;
}
QListWidget::item { padding: 6px; border-radius: 5px; }
QListWidget::item:hover { background: #1d222b; }
QListWidget::item:selected { background: #262c36; color: #ffffff; }
QTabWidget::pane { border: none; }
QTabBar::tab {
    background: transparent; color: #8b95a5; padding: 8px 14px;
    border-bottom: 2px solid transparent; font-weight: 500;
}
QTabBar::tab:hover { color: #e6e8ec; }
QTabBar::tab:selected { color: #ffffff; border-bottom: 2px solid #4d8dff; }
QHeaderView::section {
    background: #191c23; color: #8b95a5; border: none;
    border-bottom: 1px solid #262b34; padding: 6px; font-size: 11px;
}
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #333a46; border-radius: 4px; min-height: 32px; }
QScrollBar::handle:vertical:hover { background: #414a59; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: #333a46; border-radius: 4px; min-width: 32px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QStatusBar { background: #10131a; color: #8b95a5; border-top: 1px solid #23272f; }
QStatusBar::item { border: none; }
QLabel#StatusTimer {
    background: #171a20; color: #a7b0bf; border: 1px solid #262b34;
    border-radius: 9px; padding: 1px 10px;
}
QMenuBar { background: #171a20; border-bottom: 1px solid #23272f; }
QMenuBar::item { padding: 5px 10px; background: transparent; }
QMenuBar::item:selected { background: #262b34; border-radius: 5px; }
QMenu { background: #1b1e25; border: 1px solid #2b313c; padding: 5px; }
QMenu::item { padding: 6px 22px; border-radius: 5px; }
QMenu::item:selected { background: #4d8dff; color: #ffffff; }
QMenu::separator { height: 1px; background: #2b313c; margin: 5px 8px; }
QToolTip {
    background: #1b1e25; color: #e6e8ec; border: 1px solid #303643; padding: 4px;
}
QProgressBar {
    background: #1d2027; border: 1px solid #2b313c; border-radius: 6px;
    height: 8px; text-align: center;
}
QProgressBar::chunk { background: #4d8dff; border-radius: 5px; }
QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: none; }
"""

# Helles Farbschema: helle Flaechen, dunkle Schrift, blauer Akzent.
LIGHT_STYLESHEET = """
QMainWindow, QDialog { background: #f4f5f7; }
QWidget { color: #1c2128; }
QWidget#Header { background: #ffffff; border-bottom: 1px solid #dfe3ea; }
QWidget#Toolbar { background: #f4f5f7; border-bottom: 1px solid #dfe3ea; }
QFrame#Card { background: #ffffff; border: 1px solid #dfe3ea; border-radius: 10px; }
QLabel { background: transparent; }
QLabel#AppTitle { font-size: 16px; font-weight: 700; }
QLabel#AppSubtitle { color: #5d6673; font-size: 11px; }
QLabel#SectionLabel {
    color: #6b7280; font-size: 10px; font-weight: 700; letter-spacing: 1px;
}
QLabel#CardTitle { font-size: 13px; font-weight: 600; }
QLabel#CardNumber { font-size: 26px; font-weight: 700; color: #10141a; }
QLabel#Hint { color: #6b7280; font-size: 11px; }
QLabel#Ok { color: #157347; font-size: 11px; }
QLabel#Danger { color: #b42318; font-size: 11px; }
QLabel#VersionChip {
    color: #4b5563; background: #eef0f4; border: 1px solid #d8dce3;
    border-radius: 9px; padding: 2px 9px; font-size: 11px;
}
QPushButton {
    background: #ffffff; border: 1px solid #cfd5df; border-radius: 8px;
    padding: 8px 14px; font-weight: 500;
}
QPushButton:hover { background: #f1f4f8; border-color: #b9c2cf; }
QPushButton:pressed { background: #e9edf3; }
QPushButton:disabled { color: #9aa3b2; background: #f2f4f7; border-color: #e2e6ec; }
QPushButton#Primary {
    background: #2f6fe0; border: 1px solid #2a63ca; color: #ffffff; font-weight: 600;
}
QPushButton#Primary:hover { background: #4b84e8; }
QPushButton#Primary:pressed { background: #2359b8; }
QPushButton#Primary:disabled { background: #d5e1f5; border-color: #c7d5ec; color: #55617a; }
QPushButton#Ghost { background: transparent; border: 1px solid #d3d8e0; color: #4b5563; }
QPushButton#Ghost:hover { background: #eef0f4; color: #1c2128; }
QPushButton#BigButton {
    background: #ffffff; border: 1px solid #d3d8e0; border-radius: 10px;
    padding: 14px 18px; font-size: 12.5px; font-weight: 600;
}
QPushButton#BigButton:hover { background: #f1f4f8; border-color: #bfc8d4; }
QPushButton#BigPrimary {
    background: #2f6fe0; border: 1px solid #2a63ca; color: #ffffff;
    border-radius: 10px; padding: 14px 18px; font-size: 12.5px; font-weight: 700;
}
QPushButton#BigPrimary:hover { background: #4b84e8; }
QPushButton#BigPrimary:pressed { background: #2359b8; }
QPushButton#Mini {
    background: transparent; border: 1px solid #d3d8e0; color: #4b5563;
    border-radius: 6px; padding: 1px 9px; font-size: 11px;
}
QPushButton#Mini:hover { background: #eef0f4; color: #1c2128; border-color: #bfc8d4; }
QPushButton#FilterChip {
    border: 1px solid #b9c2cf; border-radius: 10px; padding: 3px 10px;
    background: #eef2f8; color: #1f2937;
}
QPushButton#FilterChip:hover { background: #e2e9f4; color: #111827; }
/* Eingabefelder sind weiss, damit sie sich von den grauen Flaechen abheben. */
QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit,
QTimeEdit {
    background: #ffffff; border: 1px solid #c3cad6; border-radius: 7px;
    padding: 6px 8px; color: #1c2128;
    selection-background-color: #2f6fe0; selection-color: #ffffff;
}
QLineEdit:hover, QPlainTextEdit:hover, QComboBox:hover, QSpinBox:hover,
QDoubleSpinBox:hover, QDateEdit:hover, QTimeEdit:hover { border-color: #a9b3c2; }
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus,
QDoubleSpinBox:focus, QDateEdit:focus, QTimeEdit:focus {
    background: #ffffff; border: 1px solid #2f6fe0;
}
QLineEdit:disabled, QPlainTextEdit:disabled, QComboBox:disabled,
QSpinBox:disabled, QDoubleSpinBox:disabled {
    color: #9aa3b2; background: #f2f4f7; border-color: #dde2ea;
}
QTextBrowser {
    background: #ffffff; border: 1px solid #dfe3ea; border-radius: 8px;
    padding: 8px;
}
QComboBox QAbstractItemView {
    background: #ffffff; border: 1px solid #d8dce3; selection-background-color: #2f6fe0;
}
QCheckBox { spacing: 8px; }
QGroupBox {
    border: 1px solid #dfe3ea; border-radius: 9px; margin-top: 14px;
    padding: 12px 10px 10px 10px; font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin; left: 12px; padding: 0 6px; color: #4b5563;
}
QTableWidget {
    background: #ffffff; border: 1px solid #dfe3ea; border-radius: 8px;
    gridline-color: #e8ecf1; selection-background-color: #dfe8f8;
    selection-color: #10141a;
}
QTableWidget::item { padding: 4px 6px; }
/* Markierte Zeile: hellblau unterlegt, darum dunkle Schrift. */
QTableWidget::item:selected { background: #dfe8f8; color: #10141a; }
QListWidget {
    background: #ffffff; border: 1px solid #dfe3ea; border-radius: 8px;
    padding: 4px; outline: none;
}
QListWidget::item { padding: 6px; border-radius: 5px; }
QListWidget::item:hover { background: #eef2f8; }
QListWidget::item:selected { background: #dfe8f8; color: #10141a; }
QTabWidget::pane { border: none; }
QTabBar::tab {
    background: transparent; color: #5d6673; padding: 8px 14px;
    border-bottom: 2px solid transparent; font-weight: 500;
}
QTabBar::tab:hover { color: #1c2128; }
QTabBar::tab:selected { color: #10141a; border-bottom: 2px solid #2f6fe0; }
QHeaderView::section {
    background: #eef0f4; color: #5d6673; border: none;
    border-bottom: 1px solid #dde2ea; padding: 6px; font-size: 11px;
}
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #c1c8d3; border-radius: 4px; min-height: 32px; }
QScrollBar::handle:vertical:hover { background: #a9b3c2; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: #c1c8d3; border-radius: 4px; min-width: 32px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QStatusBar { background: #eef0f4; color: #5d6673; border-top: 1px solid #dde2ea; }
QStatusBar::item { border: none; }
QLabel#StatusTimer {
    background: #ffffff; color: #4b5563; border: 1px solid #d8dce3;
    border-radius: 9px; padding: 1px 10px;
}
QMenuBar { background: #eef0f4; border-bottom: 1px solid #dde2ea; }
QMenuBar::item { padding: 5px 10px; background: transparent; }
QMenuBar::item:selected { background: #dfe8f8; border-radius: 5px; }
QMenu { background: #ffffff; border: 1px solid #d8dce3; padding: 5px; }
QMenu::item { padding: 6px 22px; border-radius: 5px; }
QMenu::item:selected { background: #2f6fe0; color: #ffffff; }
QMenu::separator { height: 1px; background: #e1e5eb; margin: 5px 8px; }
QToolTip {
    background: #ffffff; color: #1c2128; border: 1px solid #cfd5df; padding: 4px;
}
QProgressBar {
    background: #eef0f4; border: 1px solid #d8dce3; border-radius: 6px;
    height: 8px; text-align: center;
}
QProgressBar::chunk { background: #2f6fe0; border-radius: 5px; }
QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: none; }
"""

_STYLESHEETS = {"dark": STYLESHEET, "light": LIGHT_STYLESHEET}

# Paletten je Farbschema: Fenster, Fenstertext, Eingabeflaeche, Wechselflaeche,
# Text, Knopf, Knopftext, Hervorhebung, Hinweisflaeche, Hinweistext, Platzhalter,
# Verweis, deaktivierter Text.
_PALETTES = {
    "dark": {
        "window": "#14161b",
        "window_text": "#e6e8ec",
        "base": "#252b36",
        "alternate": "#1d222b",
        "text": "#e6e8ec",
        "button": "#23272f",
        "button_text": "#e6e8ec",
        "highlight": ACCENT,
        "highlight_text": "#ffffff",
        "tooltip_base": "#1b1e25",
        "tooltip_text": "#e6e8ec",
        "placeholder": "#8b95a5",
        "link": "#8ab4ff",
        "disabled": "#5b6472",
    },
    "light": {
        "window": "#f4f5f7",
        "window_text": "#1c2128",
        "base": "#ffffff",
        "alternate": "#f0f2f5",
        "text": "#1c2128",
        "button": "#eef0f4",
        "button_text": "#1c2128",
        "highlight": "#2f6fe0",
        "highlight_text": "#ffffff",
        "tooltip_base": "#ffffff",
        "tooltip_text": "#1c2128",
        "placeholder": "#6b7280",
        "link": "#1f5fbf",
        "disabled": "#9aa3b2",
    },
}


# Farbtoene fuer Hinweise, die in beiden Schemata lesbar bleiben: gut,
# schlecht, unsicher und blass. Im hellen Schema sind sie dunkel, sonst waeren sie auf
# Weiss kaum zu sehen.
_TONES = {
    "dark": {
        "good": "#7dd48a",
        "bad": "#e0837a",
        "warn": "#e5b457",
        "hint": "#8a919c",
    },
    "light": {
        "good": "#1e8449",
        "bad": "#c0392b",
        "warn": "#b9770e",
        "hint": "#6b7280",
    },
}


def tone(name: str) -> str:
    """Farbwert fuer «good», «bad», «warn» oder «hint» im aktiven Schema."""
    return _TONES.get(_ACTIVE, _TONES[DEFAULT_THEME]).get(name, "")


def _icon_dir() -> str:
    """Ordner der Symbole, so geschrieben, wie Stylesheets ihn erwarten."""
    return (Path(__file__).resolve().parent.parent / "data").as_posix()


def normalised_theme(name: str) -> str:
    """Nur «dark» und «light» gelten; alles andere wird dunkel."""
    return "light" if str(name).strip().lower() == "light" else DEFAULT_THEME


def apply_theme(app: QApplication, theme: str = DEFAULT_THEME) -> None:
    """Farbschema setzen - sofort, ohne Neustart."""
    global _ACTIVE
    _ACTIVE = normalised_theme(theme)
    colors = _PALETTES[_ACTIVE]
    app.setStyle("Fusion")
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(colors["window"]))
    palette.setColor(QPalette.WindowText, QColor(colors["window_text"]))
    palette.setColor(QPalette.Base, QColor(colors["base"]))
    palette.setColor(QPalette.AlternateBase, QColor(colors["alternate"]))
    palette.setColor(QPalette.Text, QColor(colors["text"]))
    palette.setColor(QPalette.Button, QColor(colors["button"]))
    palette.setColor(QPalette.ButtonText, QColor(colors["button_text"]))
    palette.setColor(QPalette.Highlight, QColor(colors["highlight"]))
    palette.setColor(QPalette.HighlightedText, QColor(colors["highlight_text"]))
    palette.setColor(QPalette.ToolTipBase, QColor(colors["tooltip_base"]))
    palette.setColor(QPalette.ToolTipText, QColor(colors["tooltip_text"]))
    palette.setColor(QPalette.PlaceholderText, QColor(colors["placeholder"]))
    palette.setColor(QPalette.Link, QColor(colors["link"]))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        palette.setColor(QPalette.Disabled, role, QColor(colors["disabled"]))
    app.setPalette(palette)

    font = QFont()
    font.setPointSizeF(9.8)
    app.setFont(font)
    app.setStyleSheet(_STYLESHEETS[_ACTIVE].replace("@ICONS@", _icon_dir()))
