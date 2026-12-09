"""Farbschema fuer AutoApplication: dunkel (Standard) oder hell."""

from __future__ import annotations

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


def active_theme() -> str:
    """Das gewaehlte Farbschema: «dark» oder «light»."""
    return _ACTIVE


def fit_colors() -> dict[str, str]:
    """Passungsfarben des gewaehlten Farbschemas."""
    return FIT_COLORS if _ACTIVE == "dark" else FIT_COLORS_LIGHT


def application_colors() -> dict[str, str]:
    """Statusfarben der Bewerbungen im gewaehlten Farbschema."""
    return APPLICATION_COLORS if _ACTIVE == "dark" else APPLICATION_COLORS_LIGHT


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
# schlecht und blass. Im hellen Schema sind sie dunkel, sonst waeren sie auf
# Weiss kaum zu sehen.
_TONES = {
    "dark": {"good": "#7dd48a", "bad": "#e0837a", "hint": "#8a919c"},
    "light": {"good": "#1e8449", "bad": "#c0392b", "hint": "#6b7280"},
}


def tone(name: str) -> str:
    """Farbwert fuer «good», «bad» oder «hint» im aktiven Schema."""
    return _TONES.get(_ACTIVE, _TONES[DEFAULT_THEME]).get(name, "")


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
    app.setStyleSheet(_STYLESHEETS[_ACTIVE])
