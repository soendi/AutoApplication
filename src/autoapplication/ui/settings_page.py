"""Einstellungen: Person, Suche, KI, E-Mail, Unterlagen, Automatik."""

from __future__ import annotations

import re
from typing import Any

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.ai import (
    ANTHROPIC_BASE,
    ANTHROPIC_MODEL,
    AiClient,
    GROQ_BASE,
    GROQ_MODEL,
    OPENAI_BASE,
    OPENAI_MODEL,
)
from ..core.config import Settings
from ..core.documents import (
    ensure_default_letter_template,
    letter_template_folder,
    list_letter_templates,
    resolve_letter_template,
    write_template_preview,
)
from ..core.cantons import canonical_cantons, resolve_cantons
from ..core.salary import birth_date_problem
from ..core.geocode import (
    GeocodeResult,
    address_ready,
    address_text,
    geocode_address,
    place_for_postal_code,
    postal_codes_for_street,
)
from ..core.imap_mail import GmailImapClient
from ..core.ostjob import OstjobClient, PlaceOption
from ..core.readiness import CAPABILITIES
from ..core.text import (
    ausbildung_text,
    current_station_key,
    parse_date,
    station_key,
    werdegang_rows,
    werdegang_text,
)
from .dialogs import DeviceLoginDialog, PlaceChoiceDialog, PostalCodeChoiceDialog
from .theme import DEFAULT_THEME, apply_theme, normalised_theme
from .workers import Task

# Spalten der Werdegang-Tabelle mit einem Kaestchen.
STATION_AUSBILDUNG = 5
STATION_ABGESCHLOSSEN = 6

MAIL_PROVIDERS = (
    ("Outlook (Microsoft Graph)", "outlook"),
    ("Gmail (IMAP/SMTP, App-Passwort)", "imap"),
    ("Keine – nur im Programm", "none"),
)

AI_PROVIDERS = (
    ("OpenAI oder kompatible Schnittstelle", "openai"),
    ("Groq", "groq"),
    ("Anthropic (Claude)", "anthropic"),
)

AI_DEFAULTS = {
    "openai": (OPENAI_BASE, OPENAI_MODEL),
    "groq": (GROQ_BASE, GROQ_MODEL),
    "anthropic": (ANTHROPIC_BASE, ANTHROPIC_MODEL),
}


def _model_count(count: int) -> str:
    return f"{count} Modell" if count == 1 else f"{count} Modelle"


def _lines(field: QPlainTextEdit, count: int) -> None:
    """Mehrzeiliges Feld auf eine feste Zeilenzahl bringen.

    So sind alle mehrzeiligen Felder gleich hoch, und die Beschriftung kann
    auf derselben Zeile stehen wie der erste Text.
    """
    metrics = field.fontMetrics()
    field.setFixedHeight(
        metrics.lineSpacing() * count + 2 * field.frameWidth() + 8
    )


def _ai_check(client: AiClient) -> dict[str, Any]:
    """Beide Wege getrennt pruefen: Modellliste und echte Anfrage.

    Scheitert die Liste (z. B. an einem Filter dazwischen), kann das Modell
    trotzdem antworten - und umgekehrt. Deshalb wird jeder Weg fuer sich
    gemeldet, statt den ersten Fehler zu zeigen.
    """
    result: dict[str, Any] = {
        "models": [],
        "models_error": "",
        "answered": False,
        "answer_error": "",
    }
    try:
        result["models"] = client.models()
    except Exception as exc:  # noqa: BLE001 - Oberflaeche meldet beide Wege
        result["models_error"] = str(exc) or exc.__class__.__name__
    try:
        client.probe_model()
        result["answered"] = True
    except Exception as exc:  # noqa: BLE001
        result["answer_error"] = str(exc) or exc.__class__.__name__
    return result


def _split_terms(value: str) -> list[str]:
    parts = [part.strip() for part in re.split(r"[\n,;]", value)]
    return [part for part in parts if part]


def _iso_date(value: str) -> str:
    """Datum aus einem Feld als ISO-Text; leer, wenn nichts Brauchbares da steht."""
    parsed = parse_date(value)
    return parsed.isoformat() if parsed is not None else ""


class SettingsPage(QWidget):
    def __init__(self, window: Any) -> None:
        super().__init__()
        self.window = window
        self._tasks: list[Task] = []
        # Ortsabfrage: der zuletzt gesuchte Text verhindert Doppelabfragen.
        self._ostjob = OstjobClient()
        self._place_term = ""
        # Private Adresse: der zuletzt gesuchte Stand verhindert Doppelabfragen.
        self._address_key: tuple[str, str, str] = ("", "", "")
        # Adresse, deren Koordinaten nach dem Speichern noch nachgetragen werden.
        self._persist_key: tuple[str, str, str] | None = None
        # Laufende Anfragen je Adresse; True = Ergebnis nachtragen.
        self._address_pending: dict[tuple[str, str, str], bool] = {}
        # Adresse, zu der die aktuellen Koordinaten gehoeren.
        self._coordinates_key: tuple[str, str, str] | None = None
        # PLZ-Abfragen: zuletzt gesuchte PLZ bzw. Strasse mit Ort.
        self._zip_term = ""
        self._zip_place_term: tuple[str, str] | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 10, 18, 12)
        outer.setSpacing(8)
        # Vier Reiter statt einer langen Seite: Persönliches, Jobbörsen,
        # E-Mail samt Unterlagen sowie KI und Automatik.
        self.tabs = QTabWidget()
        outer.addWidget(self.tabs, 1)
        personal = self._tab("Persönliches")
        view_tab = self._tab("Ansicht")
        ostjob = self._tab("Jobbörsen")
        mail_tab = self._tab("E-Mail und Anhänge (Unterlagen)")
        # «&&» zeigt einen einzelnen «&» an; sonst deutet Qt ihn als Tastenkürzel.
        automation_tab = self._tab("KI && Automatisierung")
        database_tab = self._tab("Datenbank")

        # ------------------------------------------------------------------
        # Ansicht: Farbschema der ganzen Anwendung.
        view = QGroupBox("Farbschema")
        view_form = QFormLayout(view)
        self.theme = QComboBox()
        self.theme.addItem("Dunkel", "dark")
        self.theme.addItem("Hell", "light")
        self.theme.setToolTip(
            "Farbschema der ganzen Anwendung. Die Auswahl gilt sofort und "
            "beim nächsten Start wieder."
        )
        self.theme.currentIndexChanged.connect(self._theme_changed)
        view_form.addRow("Farbschema", self.theme)
        theme_hint = QLabel(
            "«Dunkel» ist das bisherige Farbschema. «Hell» zeigt helle "
            "Flächen mit dunkler Schrift."
        )
        theme_hint.setObjectName("Hint")
        theme_hint.setWordWrap(True)
        view_form.addRow("", theme_hint)
        view_tab.addWidget(view)
        view_tab.addStretch(1)

        # ------------------------------------------------------------------
        person = QGroupBox("Person")
        person_form = QFormLayout(person)
        # Beschriftung links, Feld direkt daneben - auch bei mehrzeiligen
        # Feldern. Sonst rutscht das Feld unter die Beschriftung.
        person_form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.DontWrapRows)
        person_form.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow
        )
        person_form.setLabelAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.vorname = QLineEdit()
        self.nachname = QLineEdit()
        self.strasse = QLineEdit()
        self.plz = QLineEdit()
        self.wohnort = QLineEdit()
        self.telefon = QLineEdit()
        self.email = QLineEdit()
        # Anrede in Mail und Anschreiben: «m» oder «f». Ohne Angabe bleibt die
        # Formulierung offen (etwa «Exportleiter/in»).
        self.gender = QComboBox()
        self.gender.addItem("keine Angabe", "")
        self.gender.addItem("männlich", "m")
        self.gender.addItem("weiblich", "f")
        self.gender.setToolTip(
            "Steuert die Anrede im Betrieb: «Exportleiter/in Seefracht» wird "
            "zu «Exportleiter Seefracht» oder «Exportleiterin Seefracht». "
            "Steht im Titel nur die Fachrichtung, etwa «Verkauf "
            "Bahnspedition», wird daraus «Verkäufer» oder «Verkäuferin»."
        )
        # Geburtsdatum: daraus kommt das Alter für die Lohnvorstellung
        # (Medianlöhne des BFS nach Altersband).
        self.geburtstag = QLineEdit()
        self.geburtstag.setPlaceholderText("z. B. 14.03.1985")
        self.geburtstag.setToolTip(
            "Geburtsdatum als TT.MM.JJJJ. Das Alter bestimmt den Medianlohn, "
            "den AutoApplication als Lohnvorstellung vorschlägt, wenn die "
            "Anzeige danach fragt."
        )
        self.verfuegbar = QLineEdit()
        self.verfuegbar.setPlaceholderText("z. B. sofort oder ab 1. März")
        # Für den Bewerbungsreife-Check: Ausweise. Die Ausbildung entsteht aus
        # den Häkchen im Werdegang.
        # Schrittweite der Lohnvorstellung: Der Jahreslohn wird auf diesen
        # Betrag aufgerundet. Ohne Eintrag wird nicht aufgerundet.
        self.gehalt_rundung = QLineEdit()
        self.gehalt_rundung.setPlaceholderText("z. B. 10000 – leer = keine Aufrundung")
        self.gehalt_rundung.setToolTip(
            "Betrag in Franken, auf den der Jahreslohn aufgerundet wird. "
            "Bei 5000 wird aus CHF 82 300 zum Beispiel CHF 85 000. "
            "Bleibt das Feld leer, wird nicht aufgerundet."
        )
        # Aus der privaten Adresse werden die Koordinaten fuer die Suche
        # geholt; der Hinweis nennt die gefundene Adresse.
        self.address_hint = QLabel("")
        self.address_hint.setObjectName("Hint")
        self.address_hint.setWordWrap(True)
        for field in (self.strasse, self.plz, self.wohnort):
            field.editingFinished.connect(self._lookup_address)
        # PLZ und Ortschaft ergaenzen sich gegenseitig.
        self.plz.editingFinished.connect(self._lookup_place_for_zip)
        self.wohnort.editingFinished.connect(self._lookup_zip_for_place)
        # Mehrzeilige Felder: Beschriftung links, drei Zeilen Text daneben;
        # Stichworte mit Komma getrennt.
        self.interessen = QPlainTextEdit()
        self.interessen.setPlaceholderText(
            "Stichworte, z. B. Logistik, Nachhaltigkeit, Kundenkontakt"
        )
        self.faehigkeiten = QPlainTextEdit()
        self.faehigkeiten.setPlaceholderText(
            "Stichworte, z. B. Disposition, SAP, Staplerschein"
        )
        # Sprachen stehen unter den Faehigkeiten: eine Zeile je Sprache mit
        # freiem Niveau. Das Niveau bestimmt das Gewicht in der Trefferquote.
        self.sprachen = QTableWidget(0, 2)
        self.sprachen.setHorizontalHeaderLabels(["Sprache", "Niveau"])
        self.sprachen.verticalHeader().setVisible(False)
        self.sprachen.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.sprachen.setMinimumHeight(110)
        language_header = self.sprachen.horizontalHeader()
        language_header.setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        language_header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.add_language_button = QPushButton("Sprache hinzufügen")
        self.add_language_button.clicked.connect(self._add_language_row)
        self.remove_language_button = QPushButton("Zeile löschen")
        self.remove_language_button.clicked.connect(self._remove_language_row)
        # Der Werdegang ist eine Tabelle: Zeitraum, Firma, Jobbezeichnung,
        # Kernaufgaben und zwei Kaestchen je Zeile. Eine Zeile ohne «Bis» ist
        # die aktuelle Stelle.
        self.werdegang = QTableWidget(0, 7)
        self.werdegang.setHorizontalHeaderLabels(
            [
                "Von",
                "Bis",
                "Firma",
                "Jobbezeichnung",
                "Kernaufgaben",
                "Ausbildung",
                "Abgeschlossen",
            ]
        )
        self.werdegang.verticalHeader().setVisible(False)
        for column, tip in enumerate(
            (
                "Beginn der Station, z. B. 07/2026 oder 2020",
                "Ende der Station; leer lassen, wenn die Stelle noch läuft",
                "Arbeitgeber, z. B. Muster AG",
                "Funktion, z. B. Techniker",
                "Was Sie dort gemacht haben, mit Komma getrennt",
                "Anhaken, wenn diese Station eine Ausbildung war. Ihre "
                "Jobbezeichnung fliesst dann in das Feld «Ausbildung». "
                "Ausbildung",
                "Anhaken, wenn die Ausbildung abgeschlossen ist. Ist das "
                "Kaestchen leer, steht «(nicht abgeschlossen)» beim Eintrag."
                " Abgeschlossen",
            )
        ):
            item = self.werdegang.horizontalHeaderItem(column)
            if item is not None:
                item.setToolTip(tip.strip())
        self.werdegang.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.werdegang.setMinimumHeight(160)
        # Ein Kaestchen setzt «Ausbildung» mit: «Abgeschlossen» gilt nur fuer
        # eine Ausbildung.
        self._station_guard = False
        self.werdegang.itemChanged.connect(self._station_changed)
        header = self.werdegang.horizontalHeader()
        for column in (0, 1, STATION_AUSBILDUNG, STATION_ABGESCHLOSSEN):
            header.setSectionResizeMode(
                column, QHeaderView.ResizeMode.ResizeToContents
            )
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.werdegang.setColumnWidth(2, 210)
        self.werdegang.setColumnWidth(3, 170)
        self.add_station_button = QPushButton("Station hinzufügen")
        self.add_station_button.clicked.connect(self._add_station_row)
        self.remove_station_button = QPushButton("Zeile löschen")
        self.remove_station_button.clicked.connect(self._remove_station_row)
        # Interessen und Faehigkeiten haben viel Platz: dort stehen meist
        # mehrere Stichworte.
        _lines(self.interessen, 6)
        _lines(self.faehigkeiten, 6)
        # Alle einzeiligen Felder so hoch wie das erste (Vorname).
        line_height = self.vorname.sizeHint().height()
        for field in (
            self.vorname,
            self.nachname,
            self.strasse,
            self.plz,
            self.wohnort,
            self.telefon,
            self.email,
            self.geburtstag,
            self.verfuegbar,
            self.gehalt_rundung,
        ):
            field.setFixedHeight(line_height)
        # Kurze Beschriftung: Ein langer Knopf wuerde die Felder schmal druecken.
        self.interessen_button = QPushButton("KI-Synonyme")
        self.faehigkeiten_button = QPushButton("KI-Synonyme")
        for button, kind in (
            (self.interessen_button, "Interessen"),
            (self.faehigkeiten_button, "Fähigkeiten"),
        ):
            # Gleiche Höhe wie eine Textzeile: der Knopf steht damit auf
            # derselben Linie wie der erste Text im Feld daneben.
            button.setFixedHeight(line_height)
            button.setToolTip(
                "Mit KI Synonyme einfügen: ergänzt die Liste um verwandte "
                "Begriffe, damit Stellenanzeigen mit anderer Wortwahl ebenfalls "
                "als Treffer zählen."
            )
        self.interessen_button.clicked.connect(
            lambda: self._add_synonyms(
                self.interessen, self.interessen_button, "Interessen"
            )
        )
        self.faehigkeiten_button.clicked.connect(
            lambda: self._add_synonyms(
                self.faehigkeiten, self.faehigkeiten_button, "Fähigkeiten"
            )
        )
        for label, field, button in (
            ("Vorname", self.vorname, None),
            ("Nachname", self.nachname, None),
            ("Strasse", self.strasse, None),
            ("PLZ", self.plz, None),
            ("Ort", self.wohnort, None),
            ("Telefon", self.telefon, None),
            ("E-Mail", self.email, None),
            ("Geschlecht", self.gender, None),
            ("Geburtsdatum", self.geburtstag, None),
            ("Verfügbar", self.verfuegbar, None),
            ("Gehalt (aufrunden auf)", self.gehalt_rundung, None),
            ("Interessen (Stichworte)", self.interessen, self.interessen_button),
            ("Fähigkeiten (Stichworte)", self.faehigkeiten, self.faehigkeiten_button),
        ):
            row: QWidget = field
            if button is not None:
                row = QWidget()
                row_layout = QHBoxLayout(row)
                row_layout.setContentsMargins(0, 0, 0, 0)
                row_layout.setSpacing(8)
                row_layout.addWidget(field, 1)
                row_layout.addWidget(button, 0, Qt.AlignmentFlag.AlignTop)
            if isinstance(field, QPlainTextEdit):
                # Beschriftung und Knopf stehen auf der ersten Textzeile des
                # Feldes, nicht darüber: Titel, Eingabe und Knopf bilden eine
                # Linie.
                caption = QLabel(label)
                caption.setAlignment(
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                )
                caption.setFixedHeight(line_height)
                caption.setContentsMargins(0, 4, 0, 0)
                caption.setBuddy(field)
                person_form.addRow(caption, row)
            else:
                person_form.addRow(label, row)
            if field is self.wohnort:
                # Direkt unter Strasse, PLZ und Ort: dort steht das Ergebnis.
                person_form.addRow("", self.address_hint)
            if field is self.gender:
                # Luft nach dem Geschlecht: die beiden Angaben darunter
                # (Verfügbar, Ausbildung) gehoeren zusammen.
                gap = QWidget()
                gap.setFixedHeight(14)
                person_form.addRow(gap)
            if field is self.gehalt_rundung:
                # Luft zwischen dem Gehalt und den Interessen: die beiden
                # Angaben gehoeren nicht zusammen.
                salary_gap = QWidget()
                salary_gap.setFixedHeight(14)
                person_form.addRow(salary_gap)
        # Unter den Faehigkeiten folgen die Sprachen als eigene Tabelle.
        languages_caption = QLabel("Sprachen")
        languages_caption.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop
        )
        languages_caption.setContentsMargins(0, 4, 0, 0)
        languages_caption.setBuddy(self.sprachen)
        languages = QWidget()
        languages_layout = QVBoxLayout(languages)
        languages_layout.setContentsMargins(0, 0, 0, 0)
        languages_layout.setSpacing(6)
        languages_layout.addWidget(self.sprachen)
        language_buttons = QHBoxLayout()
        language_buttons.setContentsMargins(0, 0, 0, 0)
        language_buttons.setSpacing(6)
        language_buttons.addWidget(self.add_language_button)
        language_buttons.addWidget(self.remove_language_button)
        language_buttons.addStretch(1)
        languages_layout.addLayout(language_buttons)
        # Luft zwischen den Faehigkeiten und den Sprachen: die Sprachen sind
        # eine eigene Angabe.
        skills_gap = QWidget()
        skills_gap.setFixedHeight(14)
        person_form.addRow(skills_gap)
        person_form.addRow(languages_caption, languages)
        languages_hint = QLabel(
            "Beispiel: Deutsch / Muttersprache, Englisch / gute mündliche und "
            "schriftliche Kommunikation, Französisch / Grundkenntnisse. Das "
            "Niveau steuert das Gewicht in der Trefferquote: Muttersprache "
            "100 %, sehr gut 90 %, gut 70 %, Grundkenntnisse 40 %."
        )
        languages_hint.setObjectName("Hint")
        languages_hint.setWordWrap(True)
        person_form.addRow("", languages_hint)
        languages_gap = QWidget()
        languages_gap.setFixedHeight(14)
        person_form.addRow(languages_gap)
        # Der Werdegang bekommt seine eigene Zeile: Beschriftung oben, darunter
        # die Tabelle und die Knoepfe dafuer.
        stations_caption = QLabel("Werdegang (Stationen)")
        stations_caption.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop
        )
        stations_caption.setContentsMargins(0, 4, 0, 0)
        stations_caption.setBuddy(self.werdegang)
        stations = QWidget()
        stations_layout = QVBoxLayout(stations)
        stations_layout.setContentsMargins(0, 0, 0, 0)
        stations_layout.setSpacing(6)
        stations_layout.addWidget(self.werdegang)
        station_buttons = QHBoxLayout()
        station_buttons.setContentsMargins(0, 0, 0, 0)
        station_buttons.setSpacing(6)
        station_buttons.addWidget(self.add_station_button)
        station_buttons.addWidget(self.remove_station_button)
        station_buttons.addStretch(1)
        stations_layout.addLayout(station_buttons)
        person_form.addRow(stations_caption, stations)
        station_examples = QLabel(
            "Beispiel: Von 03/2023, Bis 06/2023, Firma Restaurant Leckerei, "
            "Jobbezeichnung Küchenchef, Kernaufgaben Küche, Menüplanung, "
            "Einkauf. Datum als MM/YYYY oder JJJJ; ohne «Bis» oder mit "
            "«heute» gilt die Station als aktuelle Stelle.\n"
            "Die zwei letzten Spalten sind Kästchen: «Ausbildung» markiert "
            "eine Lehr- oder Studienstation, «Abgeschlossen» sagt, ob sie "
            "fertig ist. Die Jobbezeichnung der markierten Stationen ist Ihre "
            "Ausbildung; eine offene Ausbildung erhält den Zusatz "
            "«(nicht abgeschlossen)»."
        )
        station_examples.setObjectName("Hint")
        station_examples.setWordWrap(True)
        person_form.addRow("", station_examples)
        person_hint = QLabel(
            "Interessen und Fähigkeiten werden getrennt gespeichert und müssen "
            "sich nicht decken: Sie können etwas, interessieren sich aber eher "
            "für etwas anderes. Beides fliesst in die KI-Auswertung ein.\n"
            "Für die Trefferquote zählen je Liste alle Stichworte; Synonyme "
            "einer Gruppe zählen einmal. Sprachen zählen mit ihrem Niveau."
            "\n"
            "Der Werdegang gibt der KI die Stationen mit Zeitraum und Aufgabe vor; "
            "Firmen und Jahre im Mailtext und im Anschreiben stammen nur von dort."
        )
        person_hint.setWordWrap(True)
        person_hint.setObjectName("Hint")
        person_form.addRow("", person_hint)
        personal.addWidget(person)

        # ------------------------------------------------------------------
        # Ausstattung und Ausweise: Häkchen statt Freitext, damit der
        # Bewerbungsreife-Check sie einzeln prüfen kann. Drei Spalten: Die
        # Erklärung in der Klammer braucht Platz, fünf Spalten würden den
        # Reiter breiter als das Fenster machen.
        # Von oben nach unten aufgebaut, nicht von links nach rechts: In
        # jeder Spalte stehen die Angaben einer Gruppe untereinander, damit
        # die Kategorien als Block lesbar sind.
        devices = QGroupBox("Ausstattung, Ausweise und Bereitschaft")
        devices_grid = QGridLayout(devices)
        devices_grid.setHorizontalSpacing(24)
        devices_grid.setVerticalSpacing(6)
        self.merkmale_boxes: dict[str, QCheckBox] = {}
        captions = dict(CAPABILITIES)
        captions["wochenende"] = "Bereitschaft zur Wochenendarbeit"
        captions["pikettdienst"] = "Bereitschaft zum Pikettdienst"
        captions["adr"] = "ADR-Schein"

        def add_box(key: str, column: int, row: int) -> QCheckBox:
            box = QCheckBox(captions.get(key, key))
            self.merkmale_boxes[key] = box
            devices_grid.addWidget(box, row, column)
            return box

        # Spalte 1: Bewilligung und Bereitschaft.
        for row, key in enumerate(
            ("arbeitsbewilligung", "schicht", "wochenende", "pikettdienst")
        ):
            add_box(key, 0, row)
        # Spalte 2: Ausstattung samt allen Kategorien auf einmal.
        add_box("auto", 1, 0)
        self.all_categories = QCheckBox("Alle Kategorien")
        self.all_categories.setToolTip(
            "Hakt alle Führerausweis-Kategorien in einem Schritt an oder ab; "
            "einzeln wählbar bleiben sie in den Spalten rechts."
        )
        self.all_categories.setTristate(True)
        devices_grid.addWidget(self.all_categories, 1, 1)
        add_box("staplerschein", 1, 2)
        add_box("adr", 1, 3)
        # Spalten 3 und 4: die Kategorien, jede Spalte von oben nach unten.
        category_keys = [
            key for key, _caption in CAPABILITIES if key.startswith("kat_")
        ]
        half = (len(category_keys) + 1) // 2
        for index, key in enumerate(category_keys):
            add_box(key, 2 + index // half, index % half)
        for key in category_keys:
            self.merkmale_boxes[key].toggled.connect(self._sync_all_categories)
        # Ein Klick auf das Sammel-Häkchen wirkt, auch wenn es wegen einer
        # einzelnen abgewählten Kategorie gerade ungehakt aussieht.
        self.all_categories.clicked.connect(self._toggle_all_categories)

        devices_hint = QLabel(
            "Der Bewerbungsreife-Check vergleicht diese Häkchen mit den "
            "Pflichtanforderungen der Anzeige: Fordert sie etwas davon, gilt "
            "nur ein gesetztes Häkchen als Beleg. Was nicht angehakt ist, "
            "zählt als Lücke."
        )
        devices_hint.setObjectName("Hint")
        devices_hint.setWordWrap(True)
        devices_grid.addWidget(devices_hint, half, 0, 1, 4)
        personal.addWidget(devices)

        # ------------------------------------------------------------------
        search = QGroupBox("Suche auf den Jobbörsen")
        search_form = QFormLayout(search)
        self.api_enabled = QCheckBox("Ostjob (Standard: aus)")
        self.api_enabled.setToolTip(
            "Stellen über die API von ostjob.ch abrufen. Bei der Installation "
            "ist die Abfrage aus und wird hier eingeschaltet."
        )
        self.jobscout24_enabled = QCheckBox("JobScout24 (Standard: aus)")
        self.jobscout24_enabled.setToolTip(
            "JobScout24 zeigt dieselben Inserate wie jobs.ch. Gelesen werden "
            "nur die Such- und Detailseiten, die robots.txt erlaubt – ohne "
            "Anmeldung und höchstens eine Anfrage pro Sekunde."
        )
        boards_row = QWidget()
        boards_layout = QHBoxLayout(boards_row)
        boards_layout.setContentsMargins(0, 0, 0, 0)
        boards_layout.setSpacing(22)
        boards_layout.addWidget(self.api_enabled)
        boards_layout.addWidget(self.jobscout24_enabled)
        boards_layout.addStretch(1)
        search_form.addRow("Jobbörsen", boards_row)
        self.queries = QPlainTextEdit()
        self.queries.setFixedHeight(68)
        self.queries.setPlaceholderText("Ein Suchbegriff pro Zeile, z. B. Spedition")
        self.place = QLineEdit()
        self.place.setPlaceholderText("z. B. Balgach 9436 (SG)")
        self.place_code = QLineEdit()
        self.place_code.setPlaceholderText("z. B. balgach-sg-9436")
        self.place_value = QLineEdit()
        self.place_value.setPlaceholderText("leer lassen = wie Ort")
        self.lat = QLineEdit()
        self.lat.setPlaceholderText("47.4055")
        self.lng = QLineEdit()
        self.lng.setPlaceholderText("9.6087")
        # Beim Verlassen des Ortsfelds werden Ort, Kennung, Ortswert und
        # Koordinaten bei ostjob.ch gesucht und eingetragen.
        self.place_hint = QLabel("")
        self.place_hint.setObjectName("Hint")
        self.place_hint.setWordWrap(True)
        self.place.editingFinished.connect(self._lookup_place)
        self.radius = QSpinBox()
        self.radius.setRange(0, 200)
        self.radius.setSuffix(" km")
        self.commute = QSpinBox()
        self.commute.setRange(0, 300)
        self.commute.setSuffix(" km")
        self.commute.setToolTip(
            "Fahrstrecke mit dem Auto ab Ihrer Adresse (OpenStreetMap). Solange "
            "sie noch nicht berechnet ist, zählt die Luftlinie."
        )
        self.workload_min = QSpinBox()
        self.workload_min.setRange(0, 100)
        self.workload_min.setSingleStep(10)
        self.workload_min.setSuffix(" %")
        self.workload_max = QSpinBox()
        self.workload_max.setRange(0, 100)
        self.workload_max.setSingleStep(10)
        self.workload_max.setSuffix(" %")
        self.cantons = QLineEdit()
        self.cantons.setPlaceholderText("z. B. St. Gallen, Appenzell Ausserrhoden")
        self.cantons_hint = QLabel("")
        self.cantons_hint.setObjectName("Hint")
        self.cantons_hint.setWordWrap(True)
        self.cantons.editingFinished.connect(self._check_cantons)
        self.exclude = QLineEdit()
        self.order = QComboBox()
        self.order.setEditable(True)
        for value in ("by_relevance", "by_date", "by_distance"):
            self.order.addItem(value, value)
        self.page_size = QSpinBox()
        self.page_size.setRange(5, 100)
        self.max_pages = QSpinBox()
        self.max_pages.setRange(1, 20)
        self.max_age = QSpinBox()
        self.max_age.setRange(0, 365)
        self.max_age.setSuffix(" Tage")
        for label, field in (
            ("Suchbegriffe", self.queries),
            ("Ort", self.place),
            ("Ortskennung (placeCode)", self.place_code),
            ("Ortswert (placeValue)", self.place_value),
            ("Breitengrad", self.lat),
            ("Längengrad", self.lng),
            ("Umkreis der Suche", self.radius),
            ("Arbeitsweg höchstens", self.commute),
            ("Pensum von", self.workload_min),
            ("Pensum bis", self.workload_max),
            ("Kantone (leer = alle)", self.cantons),
            ("Nicht anzeigen (Komma)", self.exclude),
            ("Sortierung", self.order),
            ("Treffer pro Seite", self.page_size),
            ("Seiten je Suchbegriff", self.max_pages),
            ("Anzeigen höchstens alt", self.max_age),
        ):
            search_form.addRow(label, field)
            if field is self.cantons:
                search_form.addRow("", self.cantons_hint)
            if field is self.place_value:
                # Der Hinweis zur Ortsabfrage steht direkt unter den Ortsfeldern.
                search_form.addRow("", self.place_hint)
        hint = QLabel(
            "Ohne Häkchen oben fragt AutoApplication die Stellen-API nicht ab – "
            "weder beim Start noch beim täglichen Lauf noch über „Jetzt Stellen "
            "suchen“. Ort, Ortskennung und Koordinaten stehen in der Adresszeile "
            "von ostjob.ch, wenn dort eine Umkreissuche läuft. Ohne Koordinaten "
            "entfällt die Entfernungsangabe."
        )
        hint.setWordWrap(True)
        hint.setObjectName("Hint")
        search_form.addRow("", hint)
        ostjob.addWidget(search)

        # ------------------------------------------------------------------
        brokers = QGroupBox("Jobvermittler")
        brokers_layout = QVBoxLayout(brokers)
        self.brokers = QListWidget()
        self.brokers.setToolTip(
            "Firmen, die nur vermitteln. In der Stellenübersicht mit "
            "«ohne Jobvermittler» ausblendbar."
        )
        brokers_layout.addWidget(self.brokers)
        broker_actions = QHBoxLayout()
        self.broker_remove = QPushButton("Aus Liste entfernen")
        self.broker_remove.clicked.connect(self.remove_broker)
        broker_actions.addWidget(self.broker_remove)
        broker_actions.addStretch(1)
        brokers_layout.addLayout(broker_actions)
        broker_hint = QLabel(
            "Eintragen in der Stellenübersicht: Zeile markieren oder Zeilen "
            "anhaken und unten «Als Jobvermittler eintragen» wählen. Doppelte "
            "Firmen werden nicht eingetragen. Der Haken «ohne Jobvermittler» "
            "in der Stellenübersicht blendet diese Firmen aus."
        )
        broker_hint.setWordWrap(True)
        broker_hint.setObjectName("Hint")
        brokers_layout.addWidget(broker_hint)
        ostjob.addWidget(brokers)

        # ------------------------------------------------------------------
        matching = QGroupBox("Bewerbungen")
        matching_form = QFormLayout(matching)
        self.min_score = QSpinBox()
        self.min_score.setRange(1, 10)
        matching_form.addRow("Mindestens Stichworte einer Vorlage", self.min_score)
        self.min_percent = QSpinBox()
        self.min_percent.setRange(0, 100)
        self.min_percent.setSuffix(" %")
        matching_form.addRow("Mindestens Trefferquote", self.min_percent)
        self.readiness_gate = QCheckBox(
            "Automatik nur bei erfüllten Pflichtanforderungen"
        )
        self.readiness_gate.setToolTip(
            "Ist eingeschaltet: Die Automatik legt nur dann einen Entwurf an, "
            "wenn keine Pflichtanforderung offen ist. Unklare oder fehlende "
            "Anforderungen gelten als offen."
        )
        matching_form.addRow("", self.readiness_gate)
        matching_hint = QLabel(
            "Gefundene Stellen werden nur vorgemerkt. Den Entwurf bereiten Sie "
            "in der Stellenliste mit einem Klick vor – erst dann entsteht eine "
            "E-Mail. Als passend gilt eine Stelle, wenn ihre Trefferquote aus "
            "Interessen und Fähigkeiten diesen Wert erreicht; die Quote zählt, "
            "wie viele der Stichworte aus dem Profil in der Anzeige vorkommen. "
            "Die Stichworte der Vorlagen bestimmen nur, welcher Text für das "
            "Anschreiben entsteht."
        )
        matching_hint.setWordWrap(True)
        matching_hint.setObjectName("Hint")
        matching_form.addRow("", matching_hint)
        ostjob.addWidget(matching)

        # ------------------------------------------------------------------
        sources = QGroupBox("Firmenregister")
        sources_layout = QVBoxLayout(sources)
        sources_form = QFormLayout()
        self.zefix_enabled = QCheckBox(
            "Firmenname, UID, Sitz, Adresse und Kanton im Handelsregister prüfen"
        )
        sources_form.addRow("", self.zefix_enabled)
        self.company_source = QComboBox()
        self.company_source.addItem(
            "Automatisch: Zefix nur mit Zugang, sonst offene Daten", "auto"
        )
        self.company_source.addItem(
            "Offene Daten des Bundes (LINDAS), ohne Zugangsdaten", "lindas"
        )
        self.company_source.addItem("Zefix-Zugang (nur mit Zugangsdaten)", "zefix")
        sources_form.addRow("Quelle", self.company_source)
        self.zefix_user = QLineEdit()
        self.zefix_user.setPlaceholderText("Benutzername (E-Mail), optional")
        self.zefix_password = QLineEdit()
        self.zefix_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.zefix_password.setPlaceholderText("Passwort, optional")
        sources_form.addRow("Zefix-Benutzer", self.zefix_user)
        sources_form.addRow("Zefix-Passwort", self.zefix_password)
        company_hint = QLabel(
            "Ohne Zugangsdaten läuft der Abgleich über die offenen Daten des "
            "Bundes (LINDAS, täglich aktualisiert, keine Anmeldung). Ein "
            "Zefix-Zugang auf Anfrage bei zefix@bj.admin.ch bleibt optional; "
            "dann wird die REST-Schnittstelle befragt. Quelle und UID stehen "
            "im Protokoll."
        )
        company_hint.setObjectName("Hint")
        company_hint.setWordWrap(True)
        sources_form.addRow("", company_hint)
        sources_layout.addLayout(sources_form)
        ostjob.addWidget(sources)

        # ------------------------------------------------------------------
        ai = QGroupBox("KI (optional)")
        ai_form = QFormLayout(ai)
        self.ai_enabled = QCheckBox("KI für Stichworte und Antworten verwenden")
        self.ai_provider = QComboBox()
        for label, value in AI_PROVIDERS:
            self.ai_provider.addItem(label, value)
        self.ai_provider.currentIndexChanged.connect(self._ai_provider_changed)
        self.ai_url = QLineEdit()
        self.ai_url.setPlaceholderText(OPENAI_BASE)
        # Auswahlliste statt Freitext: «Verbindung prüfen» holt die Modelle,
        # die der Anbieter mit diesem Schlüssel wirklich anbietet. Ein eigenes
        # Modell lässt sich weiterhin eintippen.
        self.ai_model = QComboBox()
        self.ai_model.setEditable(True)
        self.ai_model.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.ai_model.lineEdit().setPlaceholderText(OPENAI_MODEL)
        self.ai_check_button = QPushButton("Verbindung prüfen")
        self.ai_check_button.clicked.connect(self.test_ai)
        model_row = QWidget()
        model_layout = QHBoxLayout(model_row)
        model_layout.setContentsMargins(0, 0, 0, 0)
        model_layout.addWidget(self.ai_model, 1)
        model_layout.addWidget(self.ai_check_button)
        self.ai_status = QLabel("")
        self.ai_status.setObjectName("Hint")
        self.ai_status.setWordWrap(True)
        self.ai_key = QLineEdit()
        self.ai_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.ai_key.setPlaceholderText("API-Schlüssel")
        for label, field in (
            ("", self.ai_enabled),
            ("Anbieter", self.ai_provider),
            ("Adresse der Schnittstelle", self.ai_url),
            ("Modell", model_row),
            ("", self.ai_status),
            ("Schlüssel", self.ai_key),
        ):
            ai_form.addRow(label, field)
        ai_hint = QLabel(
            "OpenAI und Groq nutzen dieselbe Schnittstelle. Claude von "
            "Anthropic hat eine eigene: Anbieter «Anthropic (Claude)» wählen "
            "und den Schlüssel von Anthropic eintragen. «Verbindung prüfen» "
            "fragt beim Anbieter nach und trägt die Modelle ein, die dieser "
            "Schlüssel nutzen kann – daraus das gewünschte auswählen. Ohne KI "
            "arbeitet AutoApplication mit den Stichworten des Portals und den "
            "Stichworten der Vorlagen weiter. Der Schlüssel lässt sich auch "
            "über die Umgebungsvariable AUTOAPPLICATION_AI_KEY, "
            "OPENAI_API_KEY, GROQ_API_KEY oder ANTHROPIC_API_KEY setzen."
        )
        ai_hint.setWordWrap(True)
        ai_hint.setObjectName("Hint")
        ai_form.addRow("", ai_hint)
        automation_tab.addWidget(ai)

        # ------------------------------------------------------------------
        mail = QGroupBox("E-Mail-Anbindung")
        mail_form = QFormLayout(mail)
        self.mail_provider = QComboBox()
        for label, value in MAIL_PROVIDERS:
            self.mail_provider.addItem(label, value)
        mail_form.addRow("Bewerbungen ablegen mit", self.mail_provider)
        mail_hint = QLabel(
            "Der Entwurf landet im Ordner Entwürfe des gewählten Kontos und wird "
            "von Hand versendet. Ohne Anbindung bleibt der Text nur im Programm."
        )
        mail_hint.setWordWrap(True)
        mail_hint.setObjectName("Hint")
        mail_form.addRow("", mail_hint)
        mail_tab.addWidget(mail)

        # ------------------------------------------------------------------
        outlook = QGroupBox("Outlook (Microsoft Graph)")
        outlook_form = QFormLayout(outlook)
        self.client_id = QLineEdit()
        self.client_id.setPlaceholderText("Client-ID der App-Registrierung")
        self.tenant = QLineEdit()
        self.tenant.setPlaceholderText("common")
        self.account = QLineEdit()
        self.account.setPlaceholderText("Ihre Outlook-Adresse (optional)")
        self.outlook_status = QLabel("")
        self.outlook_status.setObjectName("Hint")
        connect_row = QWidget()
        connect_layout = QHBoxLayout(connect_row)
        connect_layout.setContentsMargins(0, 0, 0, 0)
        self.connect_button = QPushButton("Anmelden")
        self.connect_button.setObjectName("Primary")
        self.connect_button.clicked.connect(self.connect_outlook)
        self.disconnect_button = QPushButton("Trennen")
        self.disconnect_button.clicked.connect(self.disconnect_outlook)
        connect_layout.addWidget(self.connect_button)
        connect_layout.addWidget(self.disconnect_button)
        connect_layout.addWidget(self.outlook_status, 1)
        outlook_form.addRow("Client-ID", self.client_id)
        outlook_form.addRow("Mandant", self.tenant)
        outlook_form.addRow("Konto", self.account)
        outlook_form.addRow("", connect_row)
        outlook_hint = QLabel(
            "Anmeldung ohne Passwort im Programm. In der App-Registrierung "
            "(Microsoft Entra) muss „Mobile and desktop applications“ gewählt "
            "sein; Berechtigungen: Mail.ReadWrite, Mail.Send, User.Read."
        )
        outlook_hint.setWordWrap(True)
        outlook_hint.setObjectName("Hint")
        outlook_form.addRow("", outlook_hint)
        mail_tab.addWidget(outlook)

        # ------------------------------------------------------------------
        imap = QGroupBox("Gmail (IMAP/SMTP)")
        imap_form = QFormLayout(imap)
        self.imap_email = QLineEdit()
        self.imap_email.setPlaceholderText("ihre.adresse@gmail.com")
        self.imap_password = QLineEdit()
        self.imap_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.imap_password.setPlaceholderText("16-stelliges App-Passwort")
        self.imap_status = QLabel("")
        self.imap_status.setObjectName("Hint")
        imap_row = QWidget()
        imap_layout = QHBoxLayout(imap_row)
        imap_layout.setContentsMargins(0, 0, 0, 0)
        self.imap_test_button = QPushButton("Verbindung testen")
        self.imap_test_button.clicked.connect(self.test_imap)
        imap_layout.addWidget(self.imap_test_button)
        imap_layout.addWidget(self.imap_status, 1)
        imap_form.addRow("Gmail-Adresse", self.imap_email)
        imap_form.addRow("App-Passwort", self.imap_password)
        imap_form.addRow("", imap_row)
        imap_hint = QLabel(
            "Im Google-Konto die 2-Faktor-Authentifizierung aktivieren, dann "
            "unter Sicherheit > App-Passwörter eines für AutoApplication "
            "erzeugen und hier eintragen. Entwürfe landen in Gmail unter "
            "Entwürfe, gesendet wird über smtp.gmail.com. Das App-Passwort "
            "bleibt lokal in den Einstellungen."
        )
        imap_hint.setWordWrap(True)
        imap_hint.setObjectName("Hint")
        imap_form.addRow("", imap_hint)
        mail_tab.addWidget(imap)

        # ------------------------------------------------------------------
        documents = QGroupBox("Unterlagen")
        documents_form = QFormLayout(documents)
        folder_row = QWidget()
        folder_layout = QHBoxLayout(folder_row)
        folder_layout.setContentsMargins(0, 0, 0, 0)
        self.documents_folder = QLineEdit()
        choose = QPushButton("Ordner wählen …")
        choose.clicked.connect(self.choose_folder)
        folder_layout.addWidget(self.documents_folder, 1)
        folder_layout.addWidget(choose)
        self.attach = QCheckBox("Unterlagen an jede Bewerbung anhängen")
        self.cover_letter = QCheckBox(
            "Anschreiben als PDF anhängen (von der KI geschrieben)"
        )
        self.max_mb = QSpinBox()
        self.max_mb.setRange(1, 40)
        self.max_mb.setSuffix(" MB")
        documents_form.addRow("Ordner", folder_row)
        documents_form.addRow("", self.attach)
        documents_form.addRow("", self.cover_letter)
        documents_form.addRow("Anhänge höchstens", self.max_mb)
        documents_hint = QLabel(
            "Alle PDF-, Word- und Bilddateien im Ordner werden angehängt – "
            "Lebenslauf und Zeugnisse zuerst, wenn sie so heissen. Das "
            "Anschreiben entsteht aus der KI und wird als PDF vorangestellt; "
            "ohne KI wird der Vorlagentext verwendet."
        )
        documents_hint.setWordWrap(True)
        documents_hint.setObjectName("Hint")
        documents_form.addRow("", documents_hint)
        mail_tab.addWidget(documents)

        # ------------------------------------------------------------------
        letter = QGroupBox("Anschreiben-Vorlage")
        letter_form = QFormLayout(letter)
        self.letter_template = QComboBox()
        letter_form.addRow("Vorlage", self.letter_template)
        letter_row = QWidget()
        letter_layout = QHBoxLayout(letter_row)
        letter_layout.setContentsMargins(0, 0, 0, 0)
        self.letter_folder_button = QPushButton("Ordner öffnen")
        self.letter_folder_button.clicked.connect(self.open_letter_folder)
        self.letter_sample_button = QPushButton("Beispielvorlage anlegen")
        self.letter_sample_button.clicked.connect(self.create_letter_sample)
        self.letter_preview_button = QPushButton("Vorschau als PDF")
        self.letter_preview_button.clicked.connect(self.preview_letter_template)
        for button in (
            self.letter_folder_button,
            self.letter_sample_button,
            self.letter_preview_button,
        ):
            letter_layout.addWidget(button)
        letter_layout.addStretch(1)
        letter_form.addRow("", letter_row)
        letter_hint = QLabel(
            "Das Anschreiben entsteht aus einer Textvorlage im Ordner "
            "„briefvorlagen“. Jede .txt-Datei dort steht in der Liste; sie "
            "enthält den ganzen Brief, und die Platzhalter in geschweiften "
            "Klammern werden ersetzt. „Vorschau als PDF“ zeigt jeden "
            "Platzhalter an seinem Platz – so lässt sich die Vorlage "
            "gestalten. Änderungen an einer Datei gelten ab dem nächsten "
            "Anschreiben."
        )
        letter_hint.setWordWrap(True)
        letter_hint.setObjectName("Hint")
        letter_form.addRow("", letter_hint)
        mail_tab.addWidget(letter)

        # ------------------------------------------------------------------
        automation = QGroupBox("Automatik")
        automation_form = QFormLayout(automation)
        self.daily_time = QLineEdit()
        self.daily_time.setPlaceholderText("07:30")
        self.daily_time_label = QLabel("Täglicher Lauf um")
        self.hourly = QCheckBox("Lauf immer zur vollen Stunde")
        self.hourly.toggled.connect(self._hourly_toggled)
        self.auto_on_start = QCheckBox("Beim Start einen Tageslauf ausführen")
        self.check_replies = QCheckBox("Posteingang regelmässig prüfen")
        self.follow_up_days = QSpinBox()
        self.follow_up_days.setRange(1, 90)
        self.follow_up_days.setSuffix(" Tage")
        self.notify_desktop = QCheckBox("Hinweise als Windows-Benachrichtigung")
        self.auto_prepare = QCheckBox(
            "Bewerbungen automatisch vorbereiten für neue passende Stellen"
        )
        self.auto_prepare.toggled.connect(self._confirm_auto_prepare)
        for label, field in (
            (self.daily_time_label, self.daily_time),
            ("", self.hourly),
            ("", self.auto_on_start),
            ("", self.check_replies),
            ("Nachfrage ohne Antwort nach", self.follow_up_days),
            ("", self.notify_desktop),
            ("", self.auto_prepare),
        ):
            automation_form.addRow(label, field)
        auto_prepare_hint = QLabel(
            "Ist die Option an, sucht AutoApplication zuerst die Stellen, dann "
            "gleicht sie Adressen und Kontakte ab und prüft danach die "
            "AutoBewerbung. Für jede passende Stelle entsteht eine Bewerbung "
            "mit E-Mail-Entwurf. Jobvermittler und Stellen mit "
            "Online-Bewerbungsformular werden übersprungen. Die Entwürfe sind "
            "vor dem Senden zu prüfen."
        )
        auto_prepare_hint.setWordWrap(True)
        auto_prepare_hint.setObjectName("Hint")
        automation_form.addRow("", auto_prepare_hint)
        hourly_hint = QLabel(
            "Mit «Lauf immer zur vollen Stunde» sucht AutoApplication jede "
            "Stunde zur vollen Stunde; die Uhrzeit für den täglichen Lauf ist "
            "dann ausgeschaltet. Aktiv ist immer nur eine der beiden "
            "Varianten."
        )
        hourly_hint.setWordWrap(True)
        hourly_hint.setObjectName("Hint")
        automation_form.addRow("", hourly_hint)
        automation_tab.addWidget(automation)

        # ------------------------------------------------------------------
        # Datenbank: fehlerhaft gelesene Stellen wieder loswerden, damit sie
        # beim naechsten Lauf neu eingelesen werden. Gelöscht wird nach
        # Aufnahmedatum, Herkunft und Status - nie ohne Rückfrage.
        database = QGroupBox("Stellen löschen")
        database_form = QFormLayout(database)
        self.delete_from = QLineEdit()
        self.delete_from.setPlaceholderText("z. B. 01.11.2026 – leer = von Anfang")
        self.delete_to = QLineEdit()
        self.delete_to.setPlaceholderText("z. B. 08.12.2026 – leer = bis heute")
        date_row = QWidget()
        date_layout = QHBoxLayout(date_row)
        date_layout.setContentsMargins(0, 0, 0, 0)
        date_layout.setSpacing(8)
        date_layout.addWidget(self.delete_from, 1)
        date_layout.addWidget(QLabel("bis"), 0)
        date_layout.addWidget(self.delete_to, 1)
        database_form.addRow("Aufnahmedatum von", date_row)
        self.delete_source = QComboBox()
        self.delete_source.addItem("Alle Herkünfte", "")
        self.delete_source.addItem("Ostjob", "ostjob")
        self.delete_source.addItem("JobScout24", "jobscout24")
        self.delete_status = QComboBox()
        self.delete_status.addItem("Alle Stellen", "")
        self.delete_status.addItem("Ignoriert", "ignoriert")
        self.delete_status.addItem("Archiviert", "archiviert")
        self.delete_status.addItem("Ohne Passung", "ohne_passung")
        self.delete_status.addItem("Passend", "passend")
        database_form.addRow("Herkunft", self.delete_source)
        database_form.addRow("Filter", self.delete_status)
        self.delete_count = QLabel("")
        self.delete_count.setObjectName("Hint")
        self.delete_count.setWordWrap(True)
        database_form.addRow("Betroffen", self.delete_count)
        for combo in (self.delete_source, self.delete_status):
            combo.currentIndexChanged.connect(self._update_delete_count)
        for field in (self.delete_from, self.delete_to):
            field.editingFinished.connect(self._update_delete_count)
        count_button = QPushButton("Betroffene Stellen zählen")
        count_button.clicked.connect(self._update_delete_count)
        self.delete_button = QPushButton("Gefilterte Stellen endgültig löschen …")
        self.delete_button.setObjectName("Danger")
        self.delete_button.clicked.connect(self.delete_filtered_jobs)
        database_buttons = QHBoxLayout()
        database_buttons.setSpacing(8)
        database_buttons.addWidget(count_button)
        database_buttons.addWidget(self.delete_button)
        database_buttons.addStretch(1)
        database_form.addRow("", database_buttons)
        database_hint = QLabel(
            "Beim Löschen werden die Stellen sofort entfernt. Beim nächsten "
            "Lauf liest das Programm sie erneut ein, falls sie in der Anzeige "
            "noch stehen. Bewerbungen zu gelöschten Stellen verschwinden mit; "
            "das Protokoll bleibt erhalten. Das Aufnahmedatum ist der Tag, an "
            "dem die Stelle eingelesen wurde – leer heisst: keine Grenze."
        )
        database_hint.setObjectName("Hint")
        database_hint.setWordWrap(True)
        database_form.addRow("", database_hint)
        database_tab.addWidget(database)
        self._update_delete_count()

        save_row = QHBoxLayout()
        self.save_button = QPushButton("Einstellungen speichern")
        self.save_button.setObjectName("Primary")
        self.save_button.clicked.connect(self.save)
        save_row.addWidget(self.save_button)
        save_row.addStretch(1)
        outer.addLayout(save_row)

        self.load()

    # ------------------------------------------------------------------
    def _tab(self, title: str) -> QVBoxLayout:
        """Eigener, scrollbarer Reiter für eine Gruppe von Einstellungen."""
        body = QWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)
        self.tabs.addTab(scroll, title)
        return layout

    def _load_letter_templates(self) -> None:
        current = self.window.settings.text("documents.letter_template")
        self.letter_template.blockSignals(True)
        self.letter_template.clear()
        self.letter_template.addItem("Eingebaute Standardvorlage", "")
        for path in list_letter_templates():
            self.letter_template.addItem(path.name, path.name)
        index = self.letter_template.findData(current)
        self.letter_template.setCurrentIndex(index if index >= 0 else 0)
        self.letter_template.blockSignals(False)

    def open_letter_folder(self) -> None:
        folder = letter_template_folder()
        try:
            ensure_default_letter_template(folder)
        except OSError as exc:
            QMessageBox.warning(self, "Vorlagen", f"Ordner nicht schreibbar: {exc}")
            return
        self._load_letter_templates()
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def create_letter_sample(self) -> None:
        folder = letter_template_folder()
        try:
            ensure_default_letter_template(folder)
        except OSError as exc:
            QMessageBox.warning(self, "Vorlage", f"Vorlage nicht schreibbar: {exc}")
            return
        self._load_letter_templates()
        self.window.statusBar().showMessage(
            f"Vorlage im Ordner {folder} angelegt.", 6000
        )

    def preview_letter_template(self) -> None:
        name = self.letter_template.currentData() or ""
        try:
            path = write_template_preview(resolve_letter_template(name))
        except OSError as exc:
            QMessageBox.warning(self, "Vorlage", f"Vorschau nicht möglich: {exc}")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    # ------------------------------------------------------------------
    def refresh(self) -> None:
        """Beim Seitenwechsel nur den Verbindungsstatus nachfuehren.

        Die Eingabefelder bleiben stehen, damit ein halb ausgefuelltes
        Formular nicht verloren geht.
        """
        self._refresh_outlook_status()
        self._refresh_imap_status()

    def _add_station_row(
        self,
        values: tuple[str, str, str, str, str] | None = None,
        ausbildung: bool = False,
        abgeschlossen: bool = False,
    ) -> None:
        """Eine Zeile fuer eine Station anhaengen; ohne Werte leer zum Fuellen."""
        row = self.werdegang.rowCount()
        self._station_guard = True
        self.werdegang.insertRow(row)
        for column, value in enumerate(values or ("", "", "", "", "")):
            self.werdegang.setItem(
                row, column, QTableWidgetItem(str(value or ""))
            )
        # Ohne «Ausbildung» gibt es kein «Abgeschlossen».
        self.werdegang.setItem(row, STATION_AUSBILDUNG, self._station_box(ausbildung))
        self.werdegang.setItem(
            row,
            STATION_ABGESCHLOSSEN,
            self._station_box(ausbildung and abgeschlossen),
        )
        self._station_guard = False
        if values is None:
            self.werdegang.setCurrentCell(row, 0)

    def _station_box(self, checked: bool) -> QTableWidgetItem:
        """Kaestchen der Spalten «Ausbildung» und «Abgeschlossen»."""
        item = QTableWidgetItem("")
        item.setFlags(
            Qt.ItemFlag.ItemIsEnabled
            | Qt.ItemFlag.ItemIsSelectable
            | Qt.ItemFlag.ItemIsUserCheckable
        )
        item.setCheckState(
            Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        )
        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        return item

    def _station_checked(self, row: int, column: int) -> bool:
        item = self.werdegang.item(row, column)
        return bool(item and item.checkState() == Qt.CheckState.Checked)

    def _station_changed(self, item: QTableWidgetItem) -> None:
        """«Abgeschlossen» setzt «Ausbildung» mit; ohne Ausbildung gilt es nicht."""
        if self._station_guard or item.column() != STATION_ABGESCHLOSSEN:
            return
        if item.checkState() != Qt.CheckState.Checked:
            return
        self._station_guard = True
        box = self.werdegang.item(item.row(), STATION_AUSBILDUNG)
        if box is not None:
            box.setCheckState(Qt.CheckState.Checked)
        self._station_guard = False

    def _remove_station_row(self) -> None:
        """Markierte Zeilen entfernen; bleibt keine, bleibt eine leere."""
        rows = sorted(
            {index.row() for index in self.werdegang.selectedIndexes()},
            reverse=True,
        )
        if not rows and self.werdegang.currentRow() >= 0:
            rows = [self.werdegang.currentRow()]
        for row in rows:
            self.werdegang.removeRow(row)
        if self.werdegang.rowCount() == 0:
            self._add_station_row()

    def _add_language_row(
        self, values: tuple[str, str] | None = None
    ) -> None:
        """Eine Zeile fuer eine Sprache anhaengen; ohne Werte leer zum Fuellen."""
        row = self.sprachen.rowCount()
        self.sprachen.insertRow(row)
        for column, value in enumerate(values or ("", "")):
            self.sprachen.setItem(
                row, column, QTableWidgetItem(str(value or ""))
            )
        if values is None:
            self.sprachen.setCurrentCell(row, 0)

    def _remove_language_row(self) -> None:
        """Markierte Sprachen entfernen; bleibt keine, bleibt eine leere."""
        rows = sorted(
            {index.row() for index in self.sprachen.selectedIndexes()},
            reverse=True,
        )
        if not rows and self.sprachen.currentRow() >= 0:
            rows = [self.sprachen.currentRow()]
        for row in rows:
            self.sprachen.removeRow(row)
        if self.sprachen.rowCount() == 0:
            self._add_language_row()

    def _language_rows(self) -> list[dict[str, str]]:
        """Alle ausgefuellten Zeilen der Sprachtabelle."""
        rows: list[dict[str, str]] = []
        for index in range(self.sprachen.rowCount()):
            name_item = self.sprachen.item(index, 0)
            level_item = self.sprachen.item(index, 1)
            name = name_item.text().strip() if name_item else ""
            if not name:
                continue
            rows.append(
                {
                    "sprache": name,
                    "niveau": level_item.text().strip() if level_item else "",
                }
            )
        return rows

    def _load_languages(self, languages: list[dict[str, str]]) -> None:
        """Sprachtabelle mit den gespeicherten Eintraegen fuellen."""
        self.sprachen.setRowCount(0)
        for entry in languages:
            self._add_language_row(
                (entry.get("sprache", ""), entry.get("niveau", ""))
            )
        if self.sprachen.rowCount() == 0:
            self._add_language_row()

    def _station_rows(self) -> list[dict[str, Any]]:
        """Alle Zeilen der Tabelle als Stationen mit ihren Kaestchen."""
        rows: list[dict[str, Any]] = []
        for index in range(self.werdegang.rowCount()):
            values = []
            for column in range(STATION_AUSBILDUNG):
                item = self.werdegang.item(index, column)
                values.append(item.text().strip() if item else "")
            row: dict[str, Any] = dict(
                zip(("von", "bis", "firma", "job", "aufgaben"), values)
            )
            row["ausbildung"] = self._station_checked(index, STATION_AUSBILDUNG)
            row["abgeschlossen"] = self._station_checked(
                index, STATION_ABGESCHLOSSEN
            )
            row["key"] = station_key(row)
            rows.append(row)
        return rows

    def _load_stations(self, werdegang: str) -> None:
        """Tabelle mit den gespeicherten Stationen fuellen."""
        settings = self.window.settings
        marked = {
            current_station_key(key)
            for key in settings.get("profile.werdegang_ausbildung", []) or []
        }
        done = {
            current_station_key(key)
            for key in settings.get("profile.werdegang_abgeschlossen", []) or []
        }
        self.werdegang.setRowCount(0)
        for entry in werdegang_rows(werdegang):
            key = station_key(entry)
            self._add_station_row(
                (
                    entry["von"],
                    entry["bis"],
                    entry["firma"],
                    entry["job"],
                    entry["aufgaben"],
                ),
                ausbildung=key in marked,
                abgeschlossen=key in done,
            )
        if self.werdegang.rowCount() == 0:
            self._add_station_row()

    def _check_cantons(self) -> None:
        """Kantone auf die Schreibweise von ostjob.ch bringen.

        Das Portal selbst bekommt keine Kantonsliste; der Filter im Programm
        vergleicht aber mit den Namen in den Stellen. Kuerzel wie «SG» und
        Schreibweisen wie «Tessin» wuerden sonst nie treffen.
        """
        text = self.cantons.text().strip()
        if not text:
            self.cantons_hint.setText("")
            return
        names, unknown = resolve_cantons(text)
        corrected = canonical_cantons(text)
        if corrected != text:
            self.cantons.setText(corrected)
        if unknown:
            quoted = ", ".join(f"«{item}»" for item in unknown)
            if names:
                self.cantons_hint.setText(
                    f"Nicht erkannt: {quoted}. Bitte den Namen oder das "
                    "Kürzel prüfen; die übrigen Angaben wurden angepasst."
                )
            else:
                self.cantons_hint.setText(
                    f"Kein Kanton erkannt: {quoted}. Bitte den Namen oder ein "
                    "Kürzel wie SG, ZH oder TI eintragen."
                )
        elif corrected != text:
            self.cantons_hint.setText(f"Angepasst an ostjob.ch: {corrected}")
        else:
            self.cantons_hint.setText("")

    def _address_key_now(self) -> tuple[str, str, str]:
        return (
            self.strasse.text().strip(),
            self.plz.text().strip(),
            self.wohnort.text().strip(),
        )

    def _lookup_place_for_zip(self) -> None:
        """Ort zu einer eingetragenen PLZ nachschlagen."""
        code = self.plz.text().strip()
        if not re.fullmatch(r"\d{4}", code) or code == self._zip_term:
            return
        self._zip_term = code
        task = Task(lambda: place_for_postal_code(code), self)
        self._tasks.append(task)
        task.done.connect(lambda place: self._zip_place_found(code, place))
        task.failed.connect(lambda message: self._zip_failed(code, message))
        task.finished.connect(
            lambda: self._tasks.remove(task) if task in self._tasks else None
        )
        task.start()

    def _zip_place_found(self, code: str, place: Any) -> None:
        if code != self.plz.text().strip():
            return
        name = str(place or "").strip()
        if not name:
            self.address_hint.setText(f"Zu PLZ {code} wurde kein Ort gefunden.")
            return
        if self.wohnort.text().strip() != name:
            self.wohnort.setText(name)
        self.address_hint.setText(f"Ort zu PLZ {code}: {name}.")

    def _zip_failed(self, code: str, message: str) -> None:
        if code != self.plz.text().strip():
            return
        self.address_hint.setText(f"Ort zur PLZ nicht abrufbar: {message}")

    def _lookup_zip_for_place(self) -> None:
        """PLZ zu Strasse und Ortschaft suchen, wenn noch keine PLZ steht."""
        if self.plz.text().strip():
            return
        street = self.strasse.text().strip()
        place = self.wohnort.text().strip()
        if not street or not place:
            return
        key = (street, place)
        if key == self._zip_place_term:
            return
        self._zip_place_term = key
        self.address_hint.setText(f"Suche PLZ zu «{street}, {place}» …")
        task = Task(lambda: postal_codes_for_street(street, place), self)
        self._tasks.append(task)
        task.done.connect(lambda codes: self._zip_codes_found(key, codes))
        task.failed.connect(lambda message: self._zip_codes_failed(key, message))
        task.finished.connect(
            lambda: self._tasks.remove(task) if task in self._tasks else None
        )
        task.start()

    def _zip_codes_found(
        self, key: tuple[str, str], codes: Any
    ) -> None:
        current = (self.strasse.text().strip(), self.wohnort.text().strip())
        if key != current or self.plz.text().strip():
            return
        found = [
            str(code).strip()
            for code in codes or []
            if re.fullmatch(r"\d{4}", str(code).strip())
        ]
        street, place = key
        if not found:
            self.address_hint.setText(
                f"Keine PLZ zu «{street}, {place}» gefunden."
            )
            return
        if len(found) == 1:
            self.plz.setText(found[0])
            self._zip_term = found[0]
            self.address_hint.setText(
                f"PLZ zu «{street}, {place}»: {found[0]}."
            )
            return
        dialog = PostalCodeChoiceDialog(self, found)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            code = dialog.chosen()
            if code:
                self.plz.setText(code)
                self._zip_term = code
                self.address_hint.setText(f"PLZ {code} übernommen.")
                return
        self.address_hint.setText(
            f"{len(found)} PLZ gefunden – Auswahl abgebrochen."
        )

    def _zip_codes_failed(self, key: tuple[str, str], message: str) -> None:
        current = (self.strasse.text().strip(), self.wohnort.text().strip())
        if key != current:
            return
        self.address_hint.setText(f"PLZ nicht abrufbar: {message}")

    def _lookup_address(self, persist: bool = False) -> None:
        """Koordinaten zur privaten Adresse im Hintergrund holen.

        ``persist`` traegt das Ergebnis nach, sobald es da ist. Beim Speichern
        wird nicht darauf gewartet: Die Oberflaeche bleibt bedienbar, und die
        Koordinaten landen erst danach in den Einstellungen.
        """
        key = self._address_key_now()
        if persist:
            if self._persist_key == key:
                return
        elif key == self._address_key:
            return
        self._address_key = key
        street, plz, place = key
        text = address_text(street, plz, place)
        if not text:
            self.address_hint.setText("")
            return
        if not address_ready(street, plz, place):
            # Ohne Strasse und PLZ oder Ort wird nicht gesucht.
            missing = "die Strasse" if not street else "PLZ oder Ort"
            self.address_hint.setText(
                f"Für die Koordinaten fehlt noch {missing}."
            )
            return
        if persist:
            self._persist_key = key
        if key in self._address_pending:
            # Schon eine Anfrage unterwegs: nur das Nachtragen vormerken,
            # statt die Adresse ein zweites Mal zu suchen.
            if persist:
                self._address_pending[key] = True
            return
        self._address_pending[key] = persist
        self.address_hint.setText(f"Suche Koordinaten zu «{text}» …")
        task = Task(lambda: geocode_address(street, plz, place), self)
        self._tasks.append(task)
        task.done.connect(lambda result: self._address_done(key, result))
        task.failed.connect(lambda message: self._address_failed(key, message))
        task.finished.connect(lambda: self._address_pending.pop(key, None))
        task.finished.connect(
            lambda: self._tasks.remove(task) if task in self._tasks else None
        )
        task.start()

    def _address_done(
        self, key: tuple[str, str, str], result: GeocodeResult | None
    ) -> None:
        """Ergebnis uebernehmen; ein spaeteres Speichern traegt es nach."""
        persist = self._address_pending.pop(key, False)
        self._address_found(key, result, persist)

    def _address_found(
        self,
        key: tuple[str, str, str],
        result: GeocodeResult | None,
        persist: bool = False,
    ) -> None:
        if key != self._address_key_now():
            # Inzwischen wurde die Adresse geaendert: Antwort ist veraltet.
            if self._persist_key == key:
                self._persist_key = None
            return
        text = address_text(*key)
        if result is None:
            if self._persist_key == key:
                self._persist_key = None
            self.address_hint.setText(
                f"Keine Koordinaten zu «{text}» gefunden – Breiten- und "
                "Längengrad bitte von Hand eintragen."
            )
            return
        self._apply_geocode(key, result)
        if persist:
            self._persist_geocode(key, result)
            return
        self.address_hint.setText(
            f"Koordinaten aus «{result.label}» eingetragen – mit "
            "«Einstellungen speichern» sichern."
        )

    def _persist_geocode(
        self, key: tuple[str, str, str], result: GeocodeResult
    ) -> None:
        """Koordinaten in die schon gespeicherten Einstellungen nachtragen."""
        settings = getattr(self.window, "settings", None)
        stored = settings is not None
        if stored:
            settings.set("search.lat", result.latitude)
            settings.set("search.lng", result.longitude)
            settings.save()
        if self._persist_key == key:
            self._persist_key = None
        if stored:
            self.address_hint.setText(
                f"Koordinaten aus «{result.label}» nachgetragen und gespeichert."
            )
        else:
            self.address_hint.setText(f"Koordinaten aus «{result.label}» eingetragen.")

    def _address_failed(self, key: tuple[str, str, str], message: str) -> None:
        self._address_pending.pop(key, None)
        if self._persist_key == key:
            self._persist_key = None
        if key != self._address_key_now():
            return
        self.address_hint.setText(f"Koordinaten nicht abrufbar: {message}")

    def _apply_geocode(
        self, key: tuple[str, str, str], result: GeocodeResult
    ) -> None:
        self.lat.setText(result.latitude)
        self.lng.setText(result.longitude)
        self._coordinates_key = key

    def _lookup_place(self) -> None:
        """Ort bei ostjob.ch nachschlagen, sobald das Feld verlassen wird."""
        term = self.place.text().strip()
        if not term:
            self.place_hint.setText("")
            return
        if term == self._place_term:
            return
        self._place_term = term
        self.place_hint.setText(f"Suche «{term}» auf ostjob.ch …")
        client = self._ostjob
        task = Task(lambda: client.places(term), self)
        self._tasks.append(task)
        task.done.connect(lambda options: self._place_found(term, options))
        task.failed.connect(lambda message: self._place_failed(message))
        task.finished.connect(
            lambda: self._tasks.remove(task) if task in self._tasks else None
        )
        task.start()

    def _place_found(self, term: str, options: Any) -> None:
        """Einen Treffer gleich eintragen, mehrere zur Auswahl stellen."""
        if term != self._place_term:
            # Inzwischen wurde ein anderer Ort eingetippt: Antwort ist veraltet.
            return
        found = [item for item in options or [] if isinstance(item, PlaceOption)]
        if not found:
            self.place_hint.setText(f"Kein Ort für «{term}» gefunden.")
            return
        if len(found) == 1:
            self._apply_place(found[0])
            self.place_hint.setText(
                f"Übernommen: {found[0].place} · {found[0].code}"
            )
            return
        dialog = PlaceChoiceDialog(self, found)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._apply_place_choice(dialog.chosen(), found)
            self.place_hint.setText("Ort aus der Auswahl übernommen.")
        else:
            self.place_hint.setText(
                f"{len(found)} Orte gefunden – Auswahl abgebrochen."
            )

    def _place_failed(self, message: str) -> None:
        self.place_hint.setText(f"Ortsabfrage fehlgeschlagen: {message}")

    def _apply_place(self, option: PlaceOption) -> None:
        """Ort, Kennung, Ortswert und Koordinaten eines Vorschlags setzen."""
        self.place.setText(option.place)
        self.place_code.setText(option.code)
        self.place_value.setText(option.value)
        if option.latitude and option.longitude:
            self.lat.setText(option.latitude)
            self.lng.setText(option.longitude)

    def _apply_place_choice(
        self, chosen: dict[str, str], options: list[PlaceOption]
    ) -> None:
        """Die je Feld gewaehlten Werte setzen; Koordinaten vom passenden Ort."""
        place = (chosen.get("place") or "").strip()
        code = (chosen.get("code") or "").strip()
        value = (chosen.get("value") or "").strip()
        if place:
            self.place.setText(place)
        if code:
            self.place_code.setText(code)
        if value:
            self.place_value.setText(value)
        match = next(
            (item for item in options if item.code == code),
            next((item for item in options if item.place == place), None),
        )
        if match is not None and match.latitude and match.longitude:
            self.lat.setText(match.latitude)
            self.lng.setText(match.longitude)

    def _fill_brokers(self, names: list[str]) -> None:
        self.brokers.clear()
        for name in names:
            self.brokers.addItem(name)

    def reload_brokers(self) -> None:
        """Liste nach dem Eintragen in der Stellenübersicht nachführen."""
        self._fill_brokers(self.window.settings.job_brokers())

    def remove_broker(self) -> None:
        """Markierte Firmen aus der Liste nehmen (wirksam mit «Speichern»)."""
        for item in self.brokers.selectedItems():
            self.brokers.takeItem(self.brokers.row(item))

    # ------------------------------------------------------------------
    def _toggle_all_categories(self, _checked: bool = False) -> None:
        """«Alle Kategorien»: alle Führerausweis-Häkchen auf einmal setzen.

        Sind schon alle gesetzt, nimmt ein Klick sie alle zurück; sonst
        setzt er alle. So bleibt der Klick auch dann wirksam, wenn das
        Häkchen wegen einer einzelnen Kategorie «aus» zeigt.
        """
        boxes = [
            box
            for key, box in self.merkmale_boxes.items()
            if key.startswith("kat_")
        ]
        target = not all(box.isChecked() for box in boxes)
        for box in boxes:
            box.blockSignals(True)
            box.setChecked(target)
            box.blockSignals(False)
        self._sync_all_categories()

    def _sync_all_categories(self, *_args: Any) -> None:
        """Das Sammel-Häkchen zeigt «an», sobald wirklich alle Kategorien an sind."""
        boxes = [
            box
            for key, box in self.merkmale_boxes.items()
            if key.startswith("kat_")
        ]
        self.all_categories.blockSignals(True)
        self.all_categories.setChecked(bool(boxes) and all(box.isChecked() for box in boxes))
        self.all_categories.blockSignals(False)

    # ------------------------------------------------------------------
    def _delete_filters(self) -> dict[str, str]:
        """Was der Löschfilter gerade auswählt."""
        return {
            "source": self.delete_source.currentData() or "",
            "status": self.delete_status.currentData() or "",
            "start": _iso_date(self.delete_from.text()),
            "end": _iso_date(self.delete_to.text()),
        }

    def _update_delete_count(self) -> None:
        """Zahl der betroffenen Stellen im Reiter «Datenbank» nachführen."""
        store = getattr(self.window, "store", None)
        if store is None or not hasattr(store, "count_jobs"):
            self.delete_count.setText("")
            return
        count = int(store.count_jobs(**self._delete_filters()))
        if count == 0:
            text = "Keine Stelle betroffen."
        elif count == 1:
            text = "1 Stelle betroffen."
        else:
            text = f"{count} Stellen betroffen."
        self.delete_count.setText(text)
        self.delete_button.setEnabled(count > 0)

    def delete_filtered_jobs(self) -> None:
        """Gefilterte Stellen nach Rückfrage endgültig löschen."""
        store = getattr(self.window, "store", None)
        if store is None or not hasattr(store, "delete_jobs"):
            return
        for label, field in (
            ("Aufnahmedatum von", self.delete_from),
            ("Aufnahmedatum bis", self.delete_to),
        ):
            value = field.text().strip()
            if value and not _iso_date(value):
                QMessageBox.warning(
                    self,
                    "Datum",
                    f"{label}: «{value}» ist kein Datum. "
                    "Bitte als TT.MM.JJJJ oder JJJJ-MM-TT eingeben.",
                )
                return
        filters = self._delete_filters()
        count = int(store.count_jobs(**filters))
        if count <= 0:
            QMessageBox.information(
                self,
                "Stellen löschen",
                "Zu diesem Filter gibt es keine Stelle.",
            )
            return
        plural = "1 Stelle wird" if count == 1 else f"{count} Stellen werden"
        answer = QMessageBox.question(
            self,
            "Stellen endgültig löschen",
            f"{plural} endgültig gelöscht. Die Daten sind danach weg; "
            "beim nächsten Lauf liest das Programm sie erneut ein, falls die "
            "Anzeigen noch bestehen. Bewerbungen zu diesen Stellen werden "
            "ebenfalls entfernt.\n\nWirklich löschen?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        removed = int(store.delete_jobs(**filters))
        message = (
            "1 Stelle gelöscht."
            if removed == 1
            else f"{removed} Stellen gelöscht."
        )
        store.log(
            "datenbank",
            f"Datenbank: {message} "
            f"(Herkunft {filters['source'] or 'alle'}, "
            f"Filter {filters['status'] or 'alle'}, "
            f"Aufnahmedatum {filters['start'] or 'offen'}–{filters['end'] or 'offen'})",
        )
        self._update_delete_count()
        refresh = getattr(self.window, "refresh_all", None)
        if callable(refresh):
            refresh()
        self.window.statusBar().showMessage(message, 6000)
        QMessageBox.information(self, "Stellen gelöscht", message)

    def load(self) -> None:
        settings = self.window.settings
        theme = normalised_theme(settings.text("ansicht.theme", DEFAULT_THEME))
        self.theme.blockSignals(True)
        index = self.theme.findData(theme)
        self.theme.setCurrentIndex(index if index >= 0 else 0)
        self.theme.blockSignals(False)
        self.vorname.setText(settings.text("profile.vorname"))
        self.nachname.setText(settings.text("profile.nachname"))
        self.strasse.setText(settings.text("profile.strasse"))
        self.plz.setText(settings.text("profile.plz"))
        self.wohnort.setText(settings.text("profile.wohnort"))
        self.telefon.setText(settings.text("profile.telefon"))
        self.email.setText(settings.text("profile.email"))
        gender_index = self.gender.findData(settings.text("profile.geschlecht"))
        self.gender.setCurrentIndex(gender_index if gender_index >= 0 else 0)

        self.geburtstag.setText(settings.text("profile.geburtsdatum"))
        self.verfuegbar.setText(settings.text("profile.verfuegbar"))
        self.gehalt_rundung.setText(settings.text("profile.gehalt_rundung"))
        merkmale = settings.capabilities()
        for key, box in self.merkmale_boxes.items():
            box.blockSignals(True)
            box.setChecked(bool(merkmale.get(key)))
            box.blockSignals(False)
        self._sync_all_categories()
        self.interessen.setPlainText(", ".join(settings.interests()))
        self.faehigkeiten.setPlainText(", ".join(settings.skills()))
        self._load_languages(settings.languages())
        self._load_stations(settings.text("profile.werdegang"))

        self.api_enabled.setChecked(settings.flag("search.api_enabled", False))
        self.queries.setPlainText("\n".join(settings.search_terms()))
        self.place.setText(settings.text("search.place"))
        self.place_code.setText(settings.text("search.place_code"))
        self.place_value.setText(settings.text("search.place_value"))
        self.lat.setText(settings.text("search.lat"))
        self.lng.setText(settings.text("search.lng"))
        if self.lat.text().strip() and self.lng.text().strip():
            # Die gespeicherten Koordinaten gehoeren zur gespeicherten Adresse;
            # aendert sich die Adresse, merkt das Speichern den Unterschied.
            self._coordinates_key = self._address_key_now()
        else:
            # Adresse schon gespeichert, Koordinaten fehlen noch: nachholen.
            self._lookup_address()
        self.radius.setValue(int(settings.number("search.radius_km", 25)))
        self.commute.setValue(int(settings.number("search.max_commute_km", 45)))
        self.workload_min.setValue(int(settings.number("search.workload_min", 60)))
        self.workload_max.setValue(int(settings.number("search.workload_max", 100)))
        self.cantons.setText(settings.text("search.cantons"))
        # Alte Kürzel und Schreibweisen gleich in die Form von ostjob.ch bringen.
        self._check_cantons()
        self.exclude.setText(settings.text("search.exclude"))
        index = self.order.findData(settings.text("search.order", "by_relevance"))
        self.order.setCurrentIndex(index if index >= 0 else 0)
        self.page_size.setValue(int(settings.number("search.page_size", 25)))
        self.max_pages.setValue(int(settings.number("search.max_pages", 3)))
        self.max_age.setValue(int(settings.number("search.max_age_days", 45)))
        self._fill_brokers(settings.job_brokers())

        self.min_score.setValue(int(settings.number("matching.min_score", 2)))
        self.min_percent.setValue(int(settings.number("matching.min_percent", 50)))
        self.readiness_gate.setChecked(
            settings.flag("matching.readiness_gate", True)
        )
        self.jobscout24_enabled.setChecked(
            settings.flag("search.jobscout24_enabled", False)
        )
        self.zefix_enabled.setChecked(
            settings.flag("company.zefix_enabled", False)
        )
        index = self.company_source.findData(
            settings.text("company.source", "auto").strip().lower()
        )
        self.company_source.setCurrentIndex(index if index >= 0 else 0)
        self.zefix_user.setText(settings.text("company.zefix_user"))
        self.zefix_password.setText(settings.text("company.zefix_password"))

        self.ai_enabled.setChecked(settings.flag("ai.enabled"))
        provider = settings.text("ai.provider", "openai").strip().lower()
        ai_index = self.ai_provider.findData(provider)
        self.ai_provider.blockSignals(True)
        self.ai_provider.setCurrentIndex(ai_index if ai_index >= 0 else 0)
        self.ai_provider.blockSignals(False)
        self.ai_url.setText(settings.text("ai.base_url"))
        self._set_ai_model(settings.text("ai.model"))
        self.ai_key.setText(settings.text("ai.api_key"))

        provider = settings.mail_provider()
        mail_index = self.mail_provider.findData(provider)
        self.mail_provider.setCurrentIndex(mail_index if mail_index >= 0 else 0)
        self.client_id.setText(settings.text("outlook.client_id"))
        self.tenant.setText(settings.text("outlook.tenant", "common"))
        self.account.setText(settings.text("outlook.account"))
        self.imap_email.setText(settings.text("imap.email"))
        self.imap_password.setText(settings.text("imap.password"))

        self.documents_folder.setText(settings.text("documents.folder"))
        self.attach.setChecked(settings.flag("documents.attach", True))
        self.cover_letter.setChecked(settings.flag("documents.cover_letter", True))
        self.max_mb.setValue(int(settings.number("documents.max_mb", 20)))
        self._load_letter_templates()

        self.daily_time.setText(settings.text("automation.daily_time", "07:30"))
        self.hourly.blockSignals(True)
        self.hourly.setChecked(settings.flag("automation.hourly", False))
        self.hourly.blockSignals(False)
        self._hourly_toggled(self.hourly.isChecked())
        self.auto_on_start.setChecked(settings.flag("automation.auto_on_start", True))
        self.check_replies.setChecked(settings.flag("automation.check_replies", True))
        self.follow_up_days.setValue(int(settings.number("automation.follow_up_days", 14)))
        self.notify_desktop.setChecked(settings.flag("automation.notify_desktop", True))
        # Beim Laden nicht nachfragen: Die Bestätigung gilt beim Einschalten.
        self.auto_prepare.blockSignals(True)
        self.auto_prepare.setChecked(settings.flag("automation.auto_prepare", False))
        self.auto_prepare.blockSignals(False)
        self._refresh_outlook_status()
        self._refresh_imap_status()

    # ------------------------------------------------------------------
    def save(self) -> None:
        time_text = self.daily_time.text().strip()
        if (
            not self.hourly.isChecked()
            and time_text
            and not re.fullmatch(r"([01]?\d|2[0-3]):[0-5]\d", time_text)
        ):
            QMessageBox.warning(
                self, "Uhrzeit", "Bitte die Uhrzeit als HH:MM angeben, z. B. 07:30."
            )
            return
        problem = birth_date_problem(self.geburtstag.text())
        if problem:
            QMessageBox.warning(self, "Geburtsdatum", problem)
            self.geburtstag.setFocus()
            return
        settings = self.window.settings
        settings.set("ansicht.theme", self.theme.currentData() or DEFAULT_THEME)
        settings.set("profile.vorname", self.vorname.text().strip())
        settings.set("profile.nachname", self.nachname.text().strip())
        settings.set("profile.strasse", self.strasse.text().strip())
        settings.set("profile.plz", self.plz.text().strip())
        settings.set("profile.wohnort", self.wohnort.text().strip())
        settings.set("profile.telefon", self.telefon.text().strip())
        settings.set("profile.email", self.email.text().strip())
        settings.set("profile.geschlecht", self.gender.currentData() or "")
        settings.set("profile.geburtsdatum", self.geburtstag.text().strip())
        settings.set("profile.verfuegbar", self.verfuegbar.text().strip())
        # Leeres Feld heisst: nicht aufrunden. Darum steht hier kein Ersatzwert.
        settings.set(
            "profile.gehalt_rundung",
            re.sub(r"\D", "", self.gehalt_rundung.text()),
        )
        settings.set(
            "profile.merkmale",
            {key: box.isChecked() for key, box in self.merkmale_boxes.items()},
        )
        settings.set("profile.interessen", _split_terms(self.interessen.toPlainText()))
        settings.set(
            "profile.faehigkeiten", _split_terms(self.faehigkeiten.toPlainText())
        )
        settings.set("profile.sprachen", self._language_rows())
        stations = self._station_rows()
        settings.set("profile.werdegang", werdegang_text(stations).strip())
        # Die Haekchen stehen als Schluessel je Station, nicht als Zeilennummer:
        # eine verschobene Zeile behaelt ihr Haekchen.
        from_stations = bool(
            settings.get("profile.werdegang_ausbildung", []) or []
        )
        settings.set(
            "profile.werdegang_ausbildung",
            [row["key"] for row in stations if row["ausbildung"]],
        )
        settings.set(
            "profile.werdegang_abgeschlossen",
            [row["key"] for row in stations if row["abgeschlossen"]],
        )
        # Die markierten Ausbildungen ergeben die Ausbildung. Ohne Haekchen
        # bleibt ein alter Freitext stehen, solange er nicht aus dem Werdegang
        # stammt; sonst wird die Ausbildung leer.
        learned = ausbildung_text(stations)
        if learned or from_stations:
            settings.set("profile.ausbildung", learned)

        terms = [
            part.strip()
            for part in re.split(r"[\n,;]", self.queries.toPlainText())
            if part.strip()
        ]
        settings.set("search.api_enabled", self.api_enabled.isChecked())
        settings.set("search.queries", terms or [""])
        settings.set("search.place", self.place.text().strip())
        settings.set("search.place_code", self.place_code.text().strip())
        settings.set("search.place_value", self.place_value.text().strip())
        address_key = self._address_key_now()
        if address_text(*address_key) and address_key != self._coordinates_key:
            # Adresse geaendert: Die alten Koordinaten gehoeren nicht mehr
            # dazu und werden nicht mitgespeichert; die neuen folgen unten.
            self.lat.clear()
            self.lng.clear()
        settings.set("search.lat", self.lat.text().strip().replace(",", "."))
        settings.set("search.lng", self.lng.text().strip().replace(",", "."))
        settings.set("search.radius_km", self.radius.value())
        settings.set("search.max_commute_km", self.commute.value())
        settings.set("search.workload_min", self.workload_min.value())
        settings.set("search.workload_max", self.workload_max.value())
        self._check_cantons()
        settings.set("search.cantons", self.cantons.text().strip())
        settings.set("search.exclude", self.exclude.text().strip())
        settings.set("search.order", self.order.currentData() or self.order.currentText())
        settings.set("search.page_size", self.page_size.value())
        settings.set("search.max_pages", self.max_pages.value())
        settings.set("search.max_age_days", self.max_age.value())
        settings.set(
            "search.job_brokers",
            [
                self.brokers.item(index).text().strip()
                for index in range(self.brokers.count())
                if self.brokers.item(index).text().strip()
            ],
        )

        settings.set("matching.min_score", self.min_score.value())
        settings.set("matching.min_percent", self.min_percent.value())
        settings.set(
            "matching.readiness_gate", self.readiness_gate.isChecked()
        )
        settings.set(
            "search.jobscout24_enabled", self.jobscout24_enabled.isChecked()
        )
        settings.set("company.zefix_enabled", self.zefix_enabled.isChecked())
        settings.set(
            "company.source", self.company_source.currentData() or "auto"
        )
        settings.set("company.zefix_user", self.zefix_user.text().strip())
        settings.set("company.zefix_password", self.zefix_password.text().strip())

        settings.set("ai.enabled", self.ai_enabled.isChecked())
        settings.set("ai.provider", self.ai_provider.currentData() or "openai")
        settings.set("ai.base_url", self.ai_url.text().strip())
        settings.set("ai.model", self.ai_model.currentText().strip())
        settings.set("ai.api_key", self.ai_key.text().strip())

        provider = self.mail_provider.currentData() or "outlook"
        settings.set("mail.provider", provider)
        settings.set("outlook.enabled", provider == "outlook")
        settings.set("outlook.client_id", self.client_id.text().strip())
        settings.set("outlook.tenant", self.tenant.text().strip() or "common")
        settings.set("outlook.account", self.account.text().strip())
        settings.set("imap.email", self.imap_email.text().strip())
        settings.set("imap.password", self.imap_password.text())

        settings.set("documents.folder", self.documents_folder.text().strip())
        settings.set("documents.attach", self.attach.isChecked())
        settings.set("documents.cover_letter", self.cover_letter.isChecked())
        settings.set("documents.max_mb", self.max_mb.value())
        settings.set(
            "documents.letter_template", self.letter_template.currentData() or ""
        )

        settings.set("automation.daily_time", time_text or "07:30")
        settings.set("automation.hourly", self.hourly.isChecked())
        settings.set("automation.auto_on_start", self.auto_on_start.isChecked())
        settings.set("automation.check_replies", self.check_replies.isChecked())
        settings.set("automation.follow_up_days", self.follow_up_days.value())
        settings.set("automation.notify_desktop", self.notify_desktop.isChecked())
        settings.set("automation.auto_prepare", self.auto_prepare.isChecked())
        settings.save()
        address_key = self._address_key_now()
        has_coordinates = bool(
            self.lat.text().strip() and self.lng.text().strip()
        )
        if address_text(*address_key) and (
            not has_coordinates or address_key != self._coordinates_key
        ):
            # _lookup_address sucht erst mit Strasse und PLZ oder Ort.
            # Neue oder noch nicht bestimmte Adresse: nicht warten, sondern
            # im Hintergrund suchen und die Koordinaten nachtragen. So bleiben
            # keine Koordinaten der alten Adresse gespeichert.
            self._lookup_address(persist=True)
        self.window.reload_settings()
        self._refresh_outlook_status()
        self._refresh_imap_status()
        self.window.store.log("einstellungen", "Einstellungen gespeichert.")
        self.window.statusBar().showMessage("Einstellungen gespeichert.", 6000)

    # ------------------------------------------------------------------
    def choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Ordner mit Unterlagen wählen", self.documents_folder.text()
        )
        if folder:
            self.documents_folder.setText(folder)

    def _ai_provider_changed(self) -> None:
        provider = self.ai_provider.currentData() or "openai"
        base, model = AI_DEFAULTS.get(provider, AI_DEFAULTS["openai"])
        current = self.ai_url.text().strip().rstrip("/")
        if not current or current in {OPENAI_BASE, GROQ_BASE, ANTHROPIC_BASE}:
            self.ai_url.setText(base)
        self.ai_model.lineEdit().setPlaceholderText(model)
        current_model = self.ai_model.currentText().strip()
        # Modelle des anderen Anbieters gelten hier nicht: Liste leeren und den
        # Vorschlag des gewählten Anbieters einsetzen. Eigene Namen bleiben.
        self.ai_model.blockSignals(True)
        self.ai_model.clear()
        known = {"", GROQ_MODEL, OPENAI_MODEL, ANTHROPIC_MODEL}
        keep = current_model if current_model not in known else model
        self.ai_model.addItem(keep)
        self.ai_model.setCurrentIndex(0)
        self.ai_model.blockSignals(False)
        self._set_ai_status("", ok=False)

    def _set_ai_model(self, value: str) -> None:
        value = (value or "").strip()
        self.ai_model.blockSignals(True)
        self.ai_model.clear()
        if value:
            self.ai_model.addItem(value)
            self.ai_model.setCurrentIndex(0)
        else:
            self.ai_model.setCurrentIndex(-1)
            self.ai_model.setEditText("")
        self.ai_model.blockSignals(False)

    def _ai_probe(self) -> AiClient:
        """Client mit den Werten aus den Feldern - auch ungespeichert."""
        probe = Settings()
        probe.set("ai.enabled", True)
        probe.set("ai.provider", self.ai_provider.currentData() or "openai")
        probe.set("ai.base_url", self.ai_url.text().strip())
        probe.set("ai.model", self.ai_model.currentText().strip())
        probe.set("ai.api_key", self.ai_key.text().strip())
        return AiClient(probe)

    def _add_synonyms(
        self, field: QPlainTextEdit, button: QPushButton, kind: str
    ) -> None:
        """Die Stichwortliste per KI um verwandte Begriffe ergaenzen."""
        terms = _split_terms(field.toPlainText())
        if not terms:
            QMessageBox.information(
                self,
                "KI-Synonyme",
                f"Bitte zuerst {kind} als Stichworte eintragen.",
            )
            return
        try:
            client = self._ai_probe()
        except Exception as exc:  # noqa: BLE001 - Fehler sichtbar machen
            QMessageBox.warning(
                self, "KI-Synonyme", f"Die KI ist nicht bereit: {exc}"
            )
            return
        if not client.settings.ai_key():
            QMessageBox.warning(
                self,
                "KI-Synonyme",
                "Bitte zuerst im Reiter «KI & Automatisierung» den API-Schlüssel "
                "des Anbieters eintragen.",
            )
            return
        button.setEnabled(False)
        self.window.statusBar().showMessage("KI ergänzt Synonyme …")
        task = Task(lambda: client.synonyms(terms, kind), self)
        self._tasks.append(task)
        task.done.connect(lambda result: self._synonyms_done(result, field, button))
        task.failed.connect(lambda message: self._synonyms_failed(message, button))
        task.finished.connect(
            lambda: self._tasks.remove(task) if task in self._tasks else None
        )
        task.start()

    def _synonyms_done(
        self, result: Any, field: QPlainTextEdit, button: QPushButton
    ) -> None:
        button.setEnabled(True)
        found = result if isinstance(result, list) else []
        existing = _split_terms(field.toPlainText())
        known = {term.casefold() for term in existing}
        added: list[str] = []
        for value in found:
            term = str(value).strip()
            if not term or term.casefold() in known:
                continue
            known.add(term.casefold())
            added.append(term)
        if not added:
            self.window.statusBar().showMessage(
                "Die KI hat keine neuen Synonyme geliefert.", 6000
            )
            QMessageBox.information(
                self,
                "KI-Synonyme",
                "Die KI hat keine neuen Synonyme geliefert. Bitte die Stichworte "
                "prüfen oder die Anfrage wiederholen.",
            )
            return
        field.setPlainText(", ".join(existing + added))
        self.window.statusBar().showMessage(
            f"{len(added)} Synonyme ergänzt – mit «Speichern» übernehmen.", 8000
        )
        QMessageBox.information(
            self,
            "KI-Synonyme",
            f"{len(added)} Synonyme ergänzt. Mit «Speichern» übernehmen.",
        )

    def _synonyms_failed(self, message: str, button: QPushButton) -> None:
        button.setEnabled(True)
        self.window.statusBar().showMessage("Synonyme nicht ergänzt.", 6000)
        QMessageBox.warning(
            self, "KI-Synonyme", f"Synonyme konnten nicht ergänzt werden: {message}"
        )

    def test_ai(self) -> None:
        client = self._ai_probe()
        if not client.settings.ai_key():
            QMessageBox.warning(
                self, "KI", "Bitte zuerst den API-Schlüssel des Anbieters eintragen."
            )
            return
        self.ai_check_button.setEnabled(False)
        self._set_ai_status("Prüfe Verbindung …", ok=False)
        task = Task(lambda: _ai_check(client), self)
        self._tasks.append(task)
        task.done.connect(self._ai_check_done)
        task.failed.connect(self._ai_check_failed)
        task.finished.connect(
            lambda: self._tasks.remove(task) if task in self._tasks else None
        )
        task.start()

    def _ai_check_done(self, result: Any) -> None:
        self.ai_check_button.setEnabled(True)
        data = result if isinstance(result, dict) else {}
        names = [str(name).strip() for name in data.get("models") or [] if str(name).strip()]
        models_error = str(data.get("models_error") or "")
        answer_error = str(data.get("answer_error") or "")
        answered = bool(data.get("answered"))
        model = self.ai_model.currentText().strip()
        listed = bool(names) and model in names
        if names:
            self._fill_ai_models(names)
        if answered and listed:
            self._set_ai_status(
                f"● verbunden – «{model}» antwortet, {_model_count(len(names))} "
                "zur Auswahl",
                ok=True,
            )
            return
        if answered and not names:
            self._set_ai_status(
                f"● verbunden – «{model}» antwortet; die Modellliste liess sich "
                "nicht abrufen",
                ok=True,
            )
            return
        if answered and model and not listed:
            self._set_ai_status(
                f"● verbunden – «{model}» antwortet, steht aber nicht in der "
                f"Modellliste ({_model_count(len(names))}). Bitte ein anderes "
                "Modell wählen.",
                ok=False,
            )
            return
        if answered:
            self._set_ai_status(
                f"● verbunden – {len(names)} Modelle, das erste ist eingetragen",
                ok=True,
            )
            return
        # Das Modell antwortet nicht: das ist der entscheidende Fehler.
        self._set_ai_status(f"○ keine Verbindung – {answer_error}", ok=False)
        parts = [answer_error]
        if models_error and models_error != answer_error:
            parts.append(f"Modellliste nicht abrufbar: {models_error}")
        if names:
            parts.append(
                f"Der Anbieter nennt {_model_count(len(names))} – bitte eines aus "
                "der Liste wählen."
            )
        QMessageBox.warning(self, "KI", "\n\n".join(parts))

    def _fill_ai_models(self, names: list[str]) -> None:
        """Modellliste eintragen und das bisherige Modell behalten."""
        current = self.ai_model.currentText().strip()
        self.ai_model.blockSignals(True)
        self.ai_model.clear()
        self.ai_model.addItems(names)
        self.ai_model.blockSignals(False)
        if current in names:
            self.ai_model.setCurrentIndex(names.index(current))
        elif current:
            # Eigenes Modell behalten; die Statuszeile sagt, dass es fehlt.
            self.ai_model.insertItem(0, current)
            self.ai_model.setCurrentIndex(0)
        else:
            self.ai_model.setCurrentIndex(0)

    def _ai_check_failed(self, message: str) -> None:
        self.ai_check_button.setEnabled(True)
        self._set_ai_status("○ keine Verbindung", ok=False)
        QMessageBox.warning(
            self,
            "KI",
            "Die Verbindung liess sich nicht prüfen:\n\n"
            f"{message}\n\n"
            "Bitte Adresse, Schlüssel und Internetverbindung prüfen.",
        )

    def _set_ai_status(self, message: str, ok: bool) -> None:
        self.ai_status.setText(message)
        self.ai_status.setObjectName("Ok" if ok else "Hint")
        self.ai_status.style().unpolish(self.ai_status)
        self.ai_status.style().polish(self.ai_status)

    def _hourly_toggled(self, checked: bool) -> None:
        """Volle Stunde und feste Uhrzeit schliessen sich gegenseitig aus."""
        self.daily_time.setEnabled(not checked)
        self.daily_time_label.setEnabled(not checked)

    AUTO_PREPARE_WARNING = (
        "ACHTUNG: Diese Einstellung erstellt für jede neue passende Stelle "
        "automatisch eine Bewerbung und speichert sie in den Entwürfen. Du "
        "musst die Entwürfe manuell kontrollieren, es könnten falsch "
        "gefundene Namen, E-Mail-Adresse, etc. verwendet werden. E-Mails an "
        "Jobvermittler oder auf Stellen, bei denen ein Online "
        "Bewerbungsformular entdeckt wurde, werden nicht erstellt."
    )

    def _theme_changed(self, *_args: Any) -> None:
        """Farbschema sofort anwenden und gleich merken."""
        theme = normalised_theme(self.theme.currentData() or DEFAULT_THEME)
        app = QApplication.instance()
        if app is not None:
            apply_theme(app, theme)
        # Tabellen und Kacheln tragen feste Farben des alten Schemas.
        notify = getattr(self.window, "theme_changed", None)
        if callable(notify):
            notify()
        self.window.settings.set("ansicht.theme", theme)
        try:
            self.window.settings.save()
        except OSError:
            # Eine nicht schreibbare Datei darf die Ansicht nicht blockieren.
            pass

    def set_auto_prepare(self, enabled: bool) -> bool:
        """Haken «Bewerbungen automatisch vorbereiten» von aussen setzen.

        Der Rechtsklick auf den Knopf «AutoBewerbung» schaltet damit die
        Automatik global ein oder aus. Beim Einschalten fragt die Seite wie
        beim Anhaken nach; ein Nein laesst den Haken aus. Rueckgabe: der
        Stand danach.
        """
        self.auto_prepare.setChecked(enabled)
        if self.auto_prepare.isChecked() != enabled:
            return bool(self.auto_prepare.isChecked())
        self.window.settings.set("automation.auto_prepare", enabled)
        try:
            self.window.settings.save()
        except OSError:
            pass
        self.window.reload_settings()
        return enabled

    def _confirm_auto_prepare(self, checked: bool) -> None:
        """Einschalten nur nach ausdrücklicher Bestätigung des Hinweises."""
        if not checked:
            return
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Bewerbungen automatisch vorbereiten")
        box.setText("Automatik einschalten?")
        box.setInformativeText(self.AUTO_PREPARE_WARNING)
        accept = box.addButton(
            "Verstanden und einschalten", QMessageBox.ButtonRole.AcceptRole
        )
        cancel = box.addButton("Abbrechen", QMessageBox.ButtonRole.RejectRole)
        box.setEscapeButton(cancel)
        box.exec()
        if box.clickedButton() is accept:
            return
        # Abgelehnt: Die Option bleibt aus, ohne erneut nachzufragen.
        self.auto_prepare.blockSignals(True)
        self.auto_prepare.setChecked(False)
        self.auto_prepare.blockSignals(False)

    def _refresh_outlook_status(self) -> None:
        try:
            connected = self.window.pipeline.auth().connected()
        except Exception:  # noqa: BLE001 - Statusanzeige darf nichts stoppen
            connected = False
        self._set_status(self.outlook_status, connected)
        self.disconnect_button.setEnabled(connected)

    def _refresh_imap_status(self) -> None:
        ready = bool(self.imap_email.text().strip() and self.imap_password.text())
        self.imap_status.setText(
            "● App-Passwort gespeichert" if ready else "○ nicht eingerichtet"
        )
        self.imap_status.setObjectName("Ok" if ready else "Hint")
        self.imap_status.style().unpolish(self.imap_status)
        self.imap_status.style().polish(self.imap_status)

    def test_imap(self) -> None:
        email = self.imap_email.text().strip()
        password = self.imap_password.text()
        if not email or not password:
            QMessageBox.warning(
                self,
                "Gmail",
                "Bitte Gmail-Adresse und App-Passwort eintragen.",
            )
            return
        client = GmailImapClient(email, password)
        self.imap_test_button.setEnabled(False)
        self.imap_status.setText("Prüfe Verbindung …")
        task = Task(client.test_connection, self)
        self._tasks.append(task)
        task.done.connect(self._imap_ok)
        task.failed.connect(self._imap_failed)
        task.finished.connect(
            lambda: self._tasks.remove(task) if task in self._tasks else None
        )
        task.start()

    def _imap_ok(self, message: Any) -> None:
        self.imap_test_button.setEnabled(True)
        self.imap_status.setText("● verbunden")
        self.imap_status.setObjectName("Ok")
        self.imap_status.style().unpolish(self.imap_status)
        self.imap_status.style().polish(self.imap_status)
        QMessageBox.information(self, "Gmail", str(message))

    def _imap_failed(self, message: str) -> None:
        self.imap_test_button.setEnabled(True)
        self.imap_status.setText("○ nicht verbunden")
        self.imap_status.setObjectName("Hint")
        self.imap_status.style().unpolish(self.imap_status)
        self.imap_status.style().polish(self.imap_status)
        QMessageBox.warning(self, "Gmail", message)

    @staticmethod
    def _set_status(label: QLabel, connected: bool) -> None:
        label.setText("● verbunden" if connected else "○ nicht verbunden")
        label.setObjectName("Ok" if connected else "Hint")
        label.style().unpolish(label)
        label.style().polish(label)

    def connect_outlook(self) -> None:
        if not self.client_id.text().strip():
            QMessageBox.warning(
                self,
                "Client-ID fehlt",
                "Bitte zuerst die Client-ID der App-Registrierung eintragen und "
                "speichern.",
            )
            return
        self.mail_provider.setCurrentIndex(
            max(0, self.mail_provider.findData("outlook"))
        )
        self.save()
        dialog = DeviceLoginDialog(self.window, self.window.pipeline.auth())
        if dialog.exec():
            self.save()
            self.window.store.log("outlook", "Outlook verbunden.")
            QMessageBox.information(
                self, "Outlook", "Outlook ist verbunden. Entwürfe werden ab jetzt abgelegt."
            )
        else:
            self._refresh_outlook_status()

    def disconnect_outlook(self) -> None:
        answer = QMessageBox.question(
            self, "Outlook trennen", "Die gespeicherte Anmeldung wirklich entfernen?"
        )
        if answer != QMessageBox.Yes:
            return
        self.window.pipeline.auth().disconnect()
        self.window.store.log("outlook", "Outlook getrennt.")
        self._refresh_outlook_status()
