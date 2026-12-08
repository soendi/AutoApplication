"""Stellen: gefundene Anzeigen mit Passung und Aktionen."""

from __future__ import annotations

import re
from typing import Any

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core.matching import (
    fit_status as fit_status_for,
    language_fit_detail,
    personal_fit_detail,
    personal_match,
    priority_key,
)
from ..core.models import Job
from ..core.readiness import check_readiness, readiness_badge
from ..core.store import APPLIED_STATUSES, ARCHIVED_STATUSES, IGNORED_STATUSES
from ..core.templates import choose_template, load_templates, score_template
from ..core.text import format_date, normalize
from .dialogs import BrokerCandidatesDialog

STATUS_LABELS = {
    "neu": "Neu",
    "ohne_passung": "Nicht passend",
    "passend": "Passend",
    "beworben": "Beworben",
    "ignoriert": "Ignoriert",
    "archiviert": "Archiviert",
    "zusage": "Zusage (Stelle)",
}

def is_applied(status: str) -> bool:
    """Ist die Stelle schon beworben (oder zugesagt)?"""
    return str(status or "") in APPLIED_STATUSES


def is_archived(status: str) -> bool:
    """Ist die Stelle mit ihrer Bewerbung archiviert? Sie zählt nicht mehr neu."""
    return str(status or "") in ARCHIVED_STATUSES


def is_ignored(status: str) -> bool:
    """Ist die Stelle ignoriert? Sie steht dann nur noch unter «Alle»."""
    return str(status or "") in IGNORED_STATUSES


def fit_matches(percent: int | None, status: str, min_percent: int) -> bool:
    """Gehoert eine Trefferquote in «Passend» oder «Nicht passend»?

    Beide Punkte folgen der eingestellten Schwelle; ohne Trefferquote (Profil
    ganz ohne Stichworte) steht die Zeile nur unter «Alle».
    """
    if percent is None:
        return False
    if status not in {"passend", "nicht_passend"}:
        return True
    # Dieselbe Einordnung wie im Suchlauf und in der Ablage.
    reached = fit_status_for(percent, min_percent) == "passend"
    return reached if status == "passend" else not reached


def job_status_fits(status: str | None, view: str) -> bool:
    """Gehört die Stelle laut gespeicherter Einteilung in diese Ansicht?

    Eine vom Suchlauf als «passend» oder «Nicht passend» abgelegte Stelle bleibt
    dort sichtbar, auch wenn die persönliche Trefferquote nichts hergibt (etwa
    wenn im Profil keine Stichworte stehen).
    """
    stored = str(status or "")
    if view == "passend":
        return stored == "passend"
    if view == "nicht_passend":
        return stored in {"ohne_passung", "nicht_passend"}
    return False


def passende_jobs(
    jobs: list[dict[str, Any]], settings: Any
) -> list[dict[str, Any]]:
    """Stellen fuer «Passend» - dieselbe Regel wie die Liste.

    Gezaehlt wird nach Trefferquote ab «Mindestens Trefferquote» oder nach der
    gespeicherten Einteilung «passend»; beworbene, ignorierte und archivierte
    Stellen fehlen, weil sie nur unter «Beworben», «Zusage», «Ignoriert»,
    «Archiviert» und «Alle» stehen.
    """
    min_percent = int(settings.number("matching.min_percent", 50))
    interests = settings.interests()
    skills = settings.skills()
    languages = settings.languages()
    found: list[dict[str, Any]] = []
    for job in jobs:
        if (
            is_applied(job.get("status"))
            or is_ignored(job.get("status"))
            or is_archived(job.get("status"))
        ):
            continue
        percent = personal_fit_detail(job, interests, skills, languages)[0]
        if fit_matches(percent, "passend", min_percent) or job_status_fits(
            job.get("status"), "passend"
        ):
            found.append(job)
    return found

# Ab dieser Laenge filtert das Suchfeld; darunter waere fast jede Zeile ein
# Treffer und die Liste wuerde bei jedem Tastendruck neu aufgebaut.
MIN_FILTER_CHARS = 3
FILTER_DELAY_MS = 500

COLUMNS = (
    "",  # Haekchen: mehrere Stellen zusammen ignorieren
    "F",  # Bewerbungsformular
    "Datum",
    "Titel",
    "Pensum",
    "Firma",
    "Adresse",
    "PLZ",
    "Ort",
    "Weg",
    "Ansprechperson",
    "E-Mail",
    "Interessen",
    "Fähigkeiten",
    "Treffer",
    "Reife",
    "Register",
    "Briefvorlage",
    "Quelle",  # ostjob.ch oder JobScout24
)

CHECK_COLUMN = 0
HIT_COLUMN = COLUMNS.index("Treffer")
# Spalten, deren Inhalt mittig steht (Zahlen, Datum, kurze Kennzeichen).
CENTERED = {
    "F",
    "Datum",
    "Pensum",
    "PLZ",
    "Weg",
    "Interessen",
    "Fähigkeiten",
    "Treffer",
    "Reife",
    "Register",
}


def hit_color(percent: int, lowest: int, highest: int) -> QColor:
    """Farbe fuer den Treffer: hoechster Wert gruen, tiefster rot."""
    span = highest - lowest
    ratio = (percent - lowest) / span if span > 0 else percent / 100
    ratio = max(0.0, min(1.0, ratio))
    # Von Rot (0) ueber Gelb nach Gruen (0.38 im HSV-Farbkreis).
    return QColor.fromHsvF(0.38 * ratio, 0.55, 0.95)

# Startbreiten; ab dem ersten Ziehen gilt, was der Benutzer eingestellt hat.
DEFAULT_WIDTHS = {
    "": 34,
    "F": 26,
    "Datum": 85,
    "Titel": 210,
    "Pensum": 70,
    "Firma": 160,
    "Quelle": 95,
    "Adresse": 160,
    "PLZ": 55,
    "Ort": 100,
    "Weg": 55,
    "Ansprechperson": 120,
    "E-Mail": 175,
    "Interessen": 80,
    "Fähigkeiten": 90,
    "Treffer": 70,
    "Reife": 70,
    "Register": 85,
    "Briefvorlage": 170,
}


SOURCE_LABELS = {"ostjob": "ostjob.ch", "jobscout24": "JobScout24"}


def source_label(job: dict[str, Any] | Job) -> str:
    """Die Stellequelle in der Schreibweise der Oberfläche."""
    key = str(
        job.get("source") if isinstance(job, dict) else getattr(job, "source", "")
    ).strip().lower()
    if not key:
        return ""
    return SOURCE_LABELS.get(key, key.title())


def briefvorlage_detail(
    job: dict[str, Any],
    templates: list[Any],
    names: dict[str, str],
    min_score: int = 2,
) -> tuple[str, list[str]]:
    """Name der Briefvorlage und die Stichworte, die fuer sie sprachen.

    Alte Zeilen tragen keine gespeicherte Vorlage. Fuer sie wird die Vorlage
    genannt, die jetzt fuer das Anschreiben gewaehlt wuerde; gespeicherte
    Stichworte zaehlen dabei mit.
    """
    row = Job.from_row(job)
    stored = (names or {}).get(str(job.get("template_id") or ""), "")
    if stored:
        template = next(
            (
                item
                for item in templates
                if str(getattr(item, "id", "")) == str(job.get("template_id") or "")
            ),
            None,
        )
        if template is None:
            return stored, []
        _score, matches = score_template(template, row, [])
        return stored, matches
    template, _score, matches = choose_template(templates, row, [], min_score)
    return (template.name if template is not None else ""), matches


def briefvorlage_name(
    job: dict[str, Any],
    templates: list[Any],
    names: dict[str, str],
    min_score: int = 2,
) -> str:
    """Name der Briefvorlage einer Zeile - nie ein Status wie «Passend»."""
    return briefvorlage_detail(job, templates, names, min_score)[0]


REGISTER_SOURCES = {"lindas": "LINDAS", "zefix": "Zefix"}
REGISTER_FIELDS = {
    "company": "Name",
    "city": "Ort",
    "zip": "PLZ",
    "street": "Adresse",
    "canton": "Kanton",
}


def format_uid(value: str) -> str:
    """CHE105801551 als CHE-105.801.551, sonst unveraendert."""
    text = re.sub(r"[^A-Za-z0-9]", "", str(value or "")).upper()
    match = re.fullmatch(r"CHE(\d{3})(\d{3})(\d{3})", text)
    if not match:
        return str(value or "")
    return f"CHE-{match.group(1)}.{match.group(2)}.{match.group(3)}"


def register_detail(job: dict[str, Any]) -> tuple[str, str]:
    """Spalte «Register»: Quelle und was der Abgleich ergänzt hat.

    Ohne Handelsregister-Abgleich bleibt die Spalte leer. Ältere Zeilen
    tragen noch nicht, welche Felder ergänzt wurden; sie nennen nur die
    Quelle.
    """
    row = Job.from_row(job)
    info = row.raw.get("register") if isinstance(row.raw, dict) else None
    if not isinstance(info, dict) or not info:
        return "", ""
    source = str(info.get("source") or "").strip().lower()
    label = REGISTER_SOURCES.get(source, source.title() or "Handelsregister")
    lines = [f"Handelsregister: {label}"]
    uid = format_uid(str(info.get("uid") or ""))
    if uid:
        lines.append(f"UID: {uid}")
    if info.get("legal_seat"):
        lines.append(f"Sitz: {info['legal_seat']}")
    if info.get("canton"):
        lines.append(f"Kanton: {info['canton']}")
    added = info.get("added")
    if isinstance(added, list) and added:
        names = [REGISTER_FIELDS.get(str(field), str(field)) for field in added]
        lines.append("Ergänzt: " + ", ".join(names))
    elif isinstance(added, list):
        lines.append("Keine Ergänzung nötig – die Angaben stimmten.")
    else:
        lines.append("Abgleich gespeichert")
    return label, "\n".join(lines)


def _sort_value(
    item: tuple[Any, ...],
    column: int,
    names: dict[str, str] | None = None,
) -> Any:
    """Sortierwert einer Zeile passend zur sichtbaren Spalte."""
    # Die Zeile traegt neben Job und Treffern auch die Kern-Zaehler; fuer die
    # Sortierung zaehlen nur die ersten vier Werte.
    job, interests, skills, percent = item[:4]
    header = COLUMNS[column] if 0 <= column < len(COLUMNS) else ""
    if header == "F":
        return 1 if job.get("has_form") else 0
    if header == "Datum":
        # ISO-Datum aus der Ablage sortiert richtig, auch wenn dd.mm. steht.
        return str(job.get("published") or job.get("first_seen") or "")
    if header == "Titel":
        return str(job.get("title") or "").casefold()
    if header == "Pensum":
        return str(job.get("workload") or "").casefold()
    if header == "Firma":
        return str(job.get("company") or "").casefold()
    if header == "Quelle":
        return source_label(job).casefold()
    if header == "Adresse":
        return str(job.get("street") or "").casefold()
    if header == "PLZ":
        zone = str(job.get("zip") or "")
        return int(zone) if zone.isdigit() else 0
    if header == "Ort":
        return str(job.get("city") or "").casefold()
    if header == "Weg":
        distance = job.get("distance_km")
        # Ohne Angabe steht die Zeile vorne (aufsteigend) bzw. hinten.
        return float(distance) if distance is not None else -1.0
    if header == "Ansprechperson":
        return str(job.get("contact_name") or "").casefold()
    if header == "E-Mail":
        return str(job.get("contact_email") or "").casefold()
    if header == "Interessen":
        return len(interests)
    if header == "Fähigkeiten":
        return len(skills)
    if header == "Treffer":
        return percent if percent is not None else -1
    if header == "Register":
        return register_detail(job)[0].casefold()
    if header == "Reife":
        state = item[8] if len(item) > 8 else None
        return {"offen": 0, "pruefen": 1, "reif": 2}.get(
            str(getattr(state, "level", "")), 3
        )
    if header == "Briefvorlage":
        # Ohne gespeicherte Vorlage bleibt der Wert leer; ein Status wie
        # «Passend» gehoert nicht in die Spalte «Briefvorlage».
        template_name = (names or {}).get(str(job.get("template_id") or ""), "")
        return template_name.casefold()
    return ""


class SearchButton(QPushButton):
    """Knopf der Stellensuche; ein Doppelklick prueft alle Datensaetze."""

    double_clicked = Signal()

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 - Qt-Name
        self.double_clicked.emit()
        event.accept()


class JobsPage(QWidget):
    def __init__(self, window: Any) -> None:
        super().__init__()
        self.window = window

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        filters = QHBoxLayout()
        filters.setSpacing(8)
        self.search = QLineEdit()
        self.search.setPlaceholderText(
            "Ab 3 Zeichen in Titel, Firma, Ort, Adresse, PLZ oder Stichworten "
            "suchen …"
        )
        self.search.setToolTip(
            "Gesucht wird ab drei Zeichen, eine halbe Sekunde nach der letzten "
            "Eingabe – so wird beim Tippen nicht für jeden Buchstaben neu "
            "gefiltert."
        )
        # Erst nach der Pause filtern; die angewandte Suche steht in
        # _filter_text, damit ein Tastendruck ohne Wirkung nichts nachlädt.
        self._filter_text = ""
        self._filter_timer = QTimer(self)
        self._filter_timer.setSingleShot(True)
        self._filter_timer.setInterval(FILTER_DELAY_MS)
        self._filter_timer.timeout.connect(self._apply_filter)
        self.search.textChanged.connect(self._filter_changed)
        self.status = QComboBox()
        self.status.addItem("Alle", "")
        for key, label in STATUS_LABELS.items():
            if key == "ohne_passung":
                # «Nicht passend» richtet sich nach der Trefferquote statt
                # nach dem gespeicherten Status.
                self.status.addItem("Nicht passend", "nicht_passend")
                self.status.setItemData(
                    self.status.count() - 1,
                    "Alle Anzeigen, deren Trefferquote unter der Einstellung "
                    "«Mindestens Trefferquote» liegt (Einstellungen → "
                    "Bewerbungen).",
                    Qt.ItemDataRole.ToolTipRole,
                )
                continue
            self.status.addItem(label, key)
            if key == "neu":
                self.status.setItemData(
                    self.status.count() - 1,
                    "Nur die Anzeigen, die zuletzt dazugekommen sind "
                    "(jüngster Suchlauf).",
                    Qt.ItemDataRole.ToolTipRole,
                )
        # Prüfliste: offene Stellen mit offenen Pflichtanforderungen.
        self.status.addItem("Prüfliste", "pruefliste")
        self.status.setItemData(
            self.status.count() - 1,
            "Stellen, deren Pflichtanforderungen noch unklar oder nicht "
            "erfüllt sind (Spalte «Reife»).",
            Qt.ItemDataRole.ToolTipRole,
        )
        self.status.currentIndexChanged.connect(self.refresh)
        # Zuerst die passenden Stellen zeigen; fremde Branchen stehen unter
        # "Nicht passend" und lassen sich bewusst einblenden.
        # Noch keine Aktualisierung ausloesen: die Tabelle entsteht erst unten.
        self.status.blockSignals(True)
        index = self.status.findData("passend")
        if index >= 0:
            self.status.setCurrentIndex(index)
        self.status.blockSignals(False)
        # Stellen mit Bewerbungsformular (F) ausblenden. Der Zustand wird beim
        # Umschalten gespeichert und gilt beim naechsten Start wieder.
        self.hide_forms = QCheckBox("ohne Bewerbungsformulare")
        self.hide_forms.setToolTip(
            "Stellen mit einem Bewerbungsformular (F in der Spalte F) "
            "in der Tabelle ausblenden."
        )
        self.hide_forms.setChecked(
            self.window.settings.flag("search.hide_forms", False)
        )
        self.hide_forms.toggled.connect(self._hide_forms_changed)
        # Firmen aus der Jobvermittler-Liste ausblenden. Der Zustand wird
        # beim Umschalten gespeichert und gilt beim naechsten Start wieder.
        self.hide_brokers = QCheckBox("ohne Jobvermittler")
        self.hide_brokers.setToolTip(
            "Firmen aus der Liste «Jobvermittler» in der Tabelle ausblenden "
            "(Einstellungen → Ostjob)."
        )
        self.hide_brokers.setChecked(
            self.window.settings.flag("search.hide_job_brokers", False)
        )
        self.hide_brokers.toggled.connect(self._hide_brokers_changed)
        filters.addWidget(self.search, 1)
        filters.addWidget(self.hide_forms)
        filters.addWidget(self.hide_brokers)
        filters.addWidget(self.status)
        self.search_button = SearchButton("Jetzt Stellen neu suchen")
        self.search_button.setToolTip(
            "Neue Anzeigen von ostjob.ch und JobScout24 holen; bekannte Stellen "
            "bleiben stehen. "
            "Doppelklick: alle gespeicherten Stellen ohne Begrenzung prüfen."
        )
        # Ein einzelner Klick startet die Suche erst nach der Doppelklick-Zeit,
        # damit ein Doppelklick nicht zwei Laeufe ausloest.
        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(QApplication.doubleClickInterval())
        self._search_timer.timeout.connect(self.window.run_search)
        self.search_button.clicked.connect(self._search_timer.start)
        self.search_button.double_clicked.connect(self._full_search)
        filters.addWidget(self.search_button)
        layout.addLayout(filters)

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(list(COLUMNS))
        self.table.horizontalHeaderItem(HIT_COLUMN).setToolTip(
            "Treffer in Prozent. Grün ist der höchste Wert der Liste, "
            "rot der tiefste."
        )
        self.table.horizontalHeaderItem(COLUMNS.index("Quelle")).setToolTip(
            "Woher die Anzeige stammt: ostjob.ch oder JobScout24."
        )
        self.table.horizontalHeaderItem(COLUMNS.index("Register")).setToolTip(
            "Handelsregister: Quelle des Abgleichs (LINDAS oder Zefix).\n"
            "Zeile mit Eintrag: UID, Sitz und Kanton stehen im Tooltip, "
            "dazu die Felder, die der Abgleich ergänzt hat."
        )
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        self._rows: list[dict[str, Any]] = []
        self._filling = False
        self._sort_column = -1
        self._sort_ascending = True
        # Breiten von Hand ziehbar. Sortiert wird in refresh(): die eingebaute
        # Tabellensortierung wuerde die Zeilen unter self._rows verdrehen.
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setSortIndicatorShown(True)
        header.setToolTip("Spaltenbreite ziehen · Klick auf den Kopf sortiert")
        header.sectionClicked.connect(self._sort_by_column)
        header.sectionResized.connect(self._queue_view_save)
        self._view_timer = QTimer(self)
        self._view_timer.setSingleShot(True)
        self._view_timer.setInterval(400)
        self._view_timer.timeout.connect(self._save_view_state)
        self._restore_view_state()
        self.table.setToolTip(
            "Rechtsklick auf eine Zeile: Angaben der Stelle neu aus dem "
            "Internet holen."
        )
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.show_context_menu)
        self.table.itemSelectionChanged.connect(self._update_buttons)
        self.table.itemChanged.connect(self._item_changed)
        self.table.cellDoubleClicked.connect(lambda *_: self.open_job())
        layout.addWidget(self.table, 1)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.prepare_button = QPushButton("E-Mail vorbereiten")
        self.prepare_button.setObjectName("Primary")
        self.prepare_button.clicked.connect(self.prepare)
        self.open_button = QPushButton("Stelle öffnen")
        self.open_button.clicked.connect(self.open_job)
        self.ignore_button = QPushButton("Ignorieren")
        self.ignore_button.setToolTip(
            "Die markierte - oder alle angehakten - Stellen ausblenden. "
            "Eine bereits ignorierte Stelle lässt sich damit wieder öffnen."
        )
        self.ignore_button.clicked.connect(self.toggle_ignore)
        self.broker_button = QPushButton("Als Jobvermittler eintragen")
        self.broker_button.setToolTip(
            "Firma der markierten Zeile - oder aller angehakten Zeilen - in die "
            "Liste der Jobvermittler aufnehmen. Doppelte Eintraege werden "
            "uebersprungen."
        )
        self.broker_button.clicked.connect(self.mark_broker)
        for button in (
            self.prepare_button,
            self.open_button,
            self.ignore_button,
            self.broker_button,
        ):
            buttons.addWidget(button)
        buttons.addStretch(1)
        self.hint = QLabel("")
        self.hint.setObjectName("Hint")
        self.hint.setToolTip(
            "Trefferquote in der Spalte Treffer:\n"
            "Grün: höchster Wert in der Liste\n"
            "Rot: tiefster Wert in der Liste"
        )
        buttons.addWidget(self.hint)
        layout.addLayout(buttons)

    # ------------------------------------------------------------------
    # Spaltenbreiten und Sortierung: beim naechsten Start wieder so.
    # ------------------------------------------------------------------
    def _restore_view_state(self) -> None:
        # Die Breiten haengen am Spaltennamen, nicht an der Position: eine
        # geänderte Reihenfolge verschiebt sie nicht.
        widths = self.window.settings.get("ansicht.stellen_breiten", {})
        saved = widths if isinstance(widths, dict) else {}
        for column, header in enumerate(COLUMNS):
            width = saved.get(header)
            if not isinstance(width, int) or width < 30:
                width = DEFAULT_WIDTHS.get(header, 80)
            self.table.setColumnWidth(column, width)
        state = self.window.settings.get("ansicht.stellen_sortierung", {})
        if not isinstance(state, dict):
            return
        # Die Spalte steht als Name in den Einstellungen; ältere Fassungen
        # speicherten eine Nummer, die nach dem Umbau nicht mehr passt.
        header = state.get("column", "")
        column = COLUMNS.index(header) if header in COLUMNS else -1
        if column >= 0:
            self._sort_column = column
            self._sort_ascending = bool(state.get("ascending", True))
            self.table.horizontalHeader().setSortIndicator(
                column, self._sort_order()
            )

    def _sort_order(self) -> Qt.SortOrder:
        return (
            Qt.SortOrder.AscendingOrder
            if self._sort_ascending
            else Qt.SortOrder.DescendingOrder
        )

    def _queue_view_save(self, *_args: Any) -> None:
        """Beim Ziehen nicht bei jedem Pixel schreiben, sondern kurz danach."""
        self._view_timer.start()

    def _save_view_state(self) -> None:
        widths = {
            header: self.table.columnWidth(column)
            for column, header in enumerate(COLUMNS)
        }
        self.window.settings.set("ansicht.stellen_breiten", widths)
        header = (
            COLUMNS[self._sort_column]
            if 0 <= self._sort_column < len(COLUMNS)
            else ""
        )
        self.window.settings.set(
            "ansicht.stellen_sortierung",
            {"column": header, "ascending": self._sort_ascending},
        )
        try:
            self.window.settings.save()
        except OSError:
            # Eine nicht schreibbare Einstellungsdatei darf die Ansicht nicht
            # blockieren; beim naechsten Start gelten dann die Startbreiten.
            pass

    def _sort_by_column(self, column: int) -> None:
        """Klick auf den Spaltenkopf: nach dieser Spalte sortieren."""
        if column == CHECK_COLUMN:
            return
        if column == self._sort_column:
            self._sort_ascending = not self._sort_ascending
        else:
            self._sort_column = column
            self._sort_ascending = True
        self.table.horizontalHeader().setSortIndicator(
            column, self._sort_order()
        )
        self._save_view_state()
        self.refresh()

    # ------------------------------------------------------------------
    def _hide_forms_changed(self, checked: bool) -> None:
        """Haekchen sofort merken - auch ohne «Speichern» in den Einstellungen."""
        self.window.settings.set("search.hide_forms", checked)
        try:
            self.window.settings.save()
        except OSError:
            # Eine nicht schreibbare Einstellungsdatei darf die Ansicht nicht
            # blockieren; dann gilt beim naechsten Start wieder der alte Wert.
            pass
        self.refresh()

    def _hide_brokers_changed(self, checked: bool) -> None:
        """Haekchen sofort merken - auch ohne «Speichern» in den Einstellungen."""
        self.window.settings.set("search.hide_job_brokers", checked)
        try:
            self.window.settings.save()
        except OSError:
            # Eine nicht schreibbare Einstellungsdatei darf die Ansicht nicht
            # blockieren; dann gilt beim naechsten Start wieder der alte Wert.
            pass
        self.refresh()

    def _show_fit_threshold(self) -> None:
        """Die Schwelle aus den Einstellungen an den beiden Punkten zeigen."""
        threshold = int(self.window.settings.number("matching.min_percent", 50))
        below = max(threshold - 1, 0)
        index = self.status.findData("nicht_passend")
        if index >= 0:
            self.status.setItemText(index, f"Nicht passend (-{below}%)")
        index = self.status.findData("passend")
        if index >= 0:
            self.status.setItemText(index, f"Passend ({threshold}%+)")

    def _filter_changed(self, text: str) -> None:
        """Beim Tippen warten; unter drei Zeichen gar nicht filtern."""
        if len((text or "").strip()) < MIN_FILTER_CHARS:
            self._filter_timer.stop()
            if self._filter_text:
                # Aus dem gefilterten Zustand zurück zur vollen Liste.
                self._filter_text = ""
                self.refresh()
            return
        self._filter_timer.start()

    def _apply_filter(self) -> None:
        """Den Suchtext nach der Pause anwenden - einmal, nicht je Zeichen."""
        text = self.search.text().strip()
        if len(text) < MIN_FILTER_CHARS or text == self._filter_text:
            return
        self._filter_text = text
        self.refresh()

    def refresh(self) -> None:
        # Ein ausdrücklicher Neuaufbau (Statuswechsel, Knopf) übernimmt den
        # stehenden Suchtext sofort; das Tippen allein wartet auf die Pause.
        typed = self.search.text().strip()
        if len(typed) >= MIN_FILTER_CHARS:
            self._filter_text = typed
        self._show_fit_threshold()
        status = self.status.currentData() or None
        # «Neu» meint die zuletzt hinzugekommenen, noch offenen Anzeigen: alles,
        # was der jüngste Suchlauf gefunden hat, egal ob passend oder nicht
        # passend eingeteilt.
        newest = self.window.store.newest_job_stamp() if status == "neu" else ""
        jobs = self.window.store.list_jobs(
            status=(
                status
                if status
                and status not in {"passend", "nicht_passend", "neu", "pruefliste"}
                else None
            ),
            search=self._filter_text,
            first_seen=newest or None,
        )
        if status == "neu" and not newest:
            jobs = []
        if status in {"neu", "passend", "nicht_passend", "pruefliste"}:
            # Eine beworbene Stelle erscheint nur noch unter «Beworben», «Zusage»
            # und «Alle» - so laesst sie sich nicht ein zweites Mal vorbereiten.
            # Eine ignorierte oder archivierte Stelle steht nur noch unter
            # «Ignoriert» bzw. «Archiviert» und unter «Alle». Damit verlässt sie
            # auch «Neu»; die Kachel der Übersicht zählt genauso.
            jobs = [
                job
                for job in jobs
                if not is_applied(job.get("status"))
                and not is_ignored(job.get("status"))
                and not is_archived(job.get("status"))
            ]
        if self.hide_forms.isChecked():
            jobs = [job for job in jobs if not job.get("has_form")]
        if self.hide_brokers.isChecked():
            brokers = {
                normalize(name) for name in self.window.settings.job_brokers()
            }
            if brokers:
                jobs = [
                    job
                    for job in jobs
                    if normalize(str(job.get("company") or "")) not in brokers
                ]
        # Bewerbungsreife je Zeile: Pflichtanforderungen aus der Anzeige gegen
        # Profil, Werdegang und Sprachtabelle.
        profile = self.window.settings.profile()
        max_commute = self.window.settings.number("search.max_commute_km", 0)
        capabilities = self.window.settings.capabilities()
        readiness = {
            str(job.get("id") or ""): check_readiness(
                job,
                profile,
                max_commute_km=max_commute,
                capabilities=capabilities,
            )
            for job in jobs
        }
        if status == "pruefliste":
            jobs = [
                job
                for job in jobs
                if readiness[str(job.get("id") or "")].open_findings
            ]
        interests = self.window.settings.interests()
        skills = self.window.settings.skills()
        languages = self.window.settings.languages()
        # Namen der Vorlagen fuer die Spalte «Briefvorlage».
        templates = load_templates(self.window.pipeline.templates_file)
        names = {template.id: template.name for template in templates}
        decorated = []
        for job in jobs:
            hits = personal_match(job, interests, skills)
            detail = personal_fit_detail(job, interests, skills, languages)
            decorated.append(
                (
                    job,
                    hits[0],
                    hits[1],
                    detail[0],
                    detail[1],
                    detail[2],
                    detail[3],
                    detail[4],
                    readiness[str(job.get("id") or "")],
                )
            )
        if status in {"passend", "nicht_passend"}:
            # Beide Punkte folgen der Trefferquote; ohne Trefferquote gibt es
            # keinen Wert, der die Schwelle erreicht oder darunter liegt.
            min_percent = int(
                self.window.settings.number("matching.min_percent", 50)
            )
            # Neu gefundene Stellen stehen in «Neu» und zusätzlich in ihrer
            # Einteilung; eine als passend abgelegte Stelle bleibt also auch
            # dann in «Passend», wenn die Trefferquote allein sie nicht dorthin
            # brächte.
            decorated = [
                item
                for item in decorated
                if fit_matches(item[3], status, min_percent)
                or job_status_fits(item[0].get("status"), status)
            ]
        # Interessen zuerst, dann Faehigkeiten, dann die Passung der Vorlage.
        decorated.sort(
            key=lambda item: priority_key(
                item[1],
                item[2],
                int(item[0].get("score") or 0),
                str(item[0].get("published") or ""),
            ),
            reverse=True,
        )
        if self._sort_column >= 0:
            # Nach der geklickten Spalte; der Titel bleibt als ruhiger
            # zweiter Wert, damit gleiche Werte nicht springen.
            decorated.sort(
                key=lambda item: (
                    _sort_value(item, self._sort_column, names),
                    str(item[0].get("title") or "").casefold(),
                ),
                reverse=not self._sort_ascending,
            )
        self._rows = [item[0] for item in decorated]
        min_score = int(self.window.settings.number("matching.min_score", 2) or 2)
        # Waehrend des Fuellens keine Rueckmeldung je Zelle auswerten.
        self._filling = True
        self.table.setRowCount(len(decorated))
        percents = [item[3] for item in decorated if item[3] is not None]
        lowest = min(percents) if percents else 0
        highest = max(percents) if percents else 0
        for row, (
            job,
            found_interests,
            found_skills,
            percent,
            interest_hits,
            interest_total,
            skill_hits,
            skill_total,
            readiness_state,
        ) in enumerate(decorated):
            check = QTableWidgetItem("")
            check.setFlags(
                Qt.ItemFlag.ItemIsEnabled
                | Qt.ItemFlag.ItemIsUserCheckable
                | Qt.ItemFlag.ItemIsSelectable
            )
            check.setCheckState(Qt.CheckState.Unchecked)
            check.setToolTip(
                "Anhaken, um diese Stelle zusammen mit anderen zu ignorieren."
            )
            check.setData(Qt.UserRole, job.get("id"))
            self.table.setItem(row, CHECK_COLUMN, check)
            briefvorlage, vorlage_stichworte = briefvorlage_detail(
                job, templates, names, min_score
            )
            language_score, language_total = language_fit_detail(job, languages)
            badge, badge_tip = readiness_badge(readiness_state)
            register_label, register_tip = register_detail(job)
            values = {
                "F": "F" if job.get("has_form") else "",
                "Datum": format_date(job.get("published") or job.get("first_seen")),
                "Titel": job.get("title") or "",
                "Pensum": job.get("workload") or "",
                "Firma": job.get("company") or "",
                "Quelle": source_label(job),
                "Adresse": job.get("street") or "–",
                "PLZ": job.get("zip") or "–",
                "Ort": job.get("city") or "",
                "Weg": (
                    f"{job.get('distance_km'):.0f} km"
                    if job.get("distance_km") is not None
                    else ""
                ),
                "Ansprechperson": job.get("contact_name") or "–",
                "E-Mail": job.get("contact_email") or "–",
                "Interessen": str(len(found_interests)) if found_interests else "–",
                "Fähigkeiten": str(len(found_skills)) if found_skills else "–",
                "Treffer": "–" if percent is None else f"{percent} %",
                "Reife": badge,
                "Register": register_label,
                "Briefvorlage": briefvorlage or "–",
            }
            for column in range(CHECK_COLUMN + 1, len(COLUMNS)):
                header = COLUMNS[column]
                value = values.get(header, "")
                item = QTableWidgetItem(str(value))
                if header == "F":
                    if value:
                        item.setToolTip("Bewerbungsformular")
                elif header == "Ansprechperson":
                    item.setToolTip(
                        "Ansprechperson aus der Anzeige"
                        if value != "–"
                        else "Die Anzeige nennt keine Ansprechperson"
                    )
                elif header == "E-Mail":
                    item.setToolTip(
                        "Bewerbungsadresse aus der Anzeige"
                        if value != "–"
                        else "Die Anzeige nennt keine E-Mail-Adresse"
                    )
                elif header in {"Adresse", "PLZ"}:
                    item.setToolTip(
                        "Adresse der Firma – aus dem Portal oder von der "
                        "Firmenwebsite"
                        if value != "–"
                        else "Adresse noch nicht gefunden"
                    )
                elif header == "Interessen":
                    item.setTextAlignment(Qt.AlignCenter)
                    item.setToolTip(
                        "Interessen in der Anzeige: "
                        + ", ".join(found_interests)
                        if found_interests
                        else "Kein Interesse aus dem Profil in der Anzeige"
                    )
                elif header == "Fähigkeiten":
                    item.setTextAlignment(Qt.AlignCenter)
                    item.setToolTip(
                        "Fähigkeiten in der Anzeige: " + ", ".join(found_skills)
                        if found_skills
                        else "Keine Fähigkeit aus dem Profil in der Anzeige"
                    )
                elif header == "Treffer":
                    item.setTextAlignment(Qt.AlignCenter)
                    if percent is not None:
                        item.setForeground(QBrush(hit_color(percent, lowest, highest)))
                    if percent is None:
                        item.setToolTip(
                            "Im Profil sind keine Interessen oder Fähigkeiten "
                            "hinterlegt, und die Anzeige fordert keine "
                            "eingetragene Sprache."
                        )
                    else:
                        tooltip = (
                            f"{percent} % Treffer\n"
                            f"Interessen: {interest_hits} von {interest_total} "
                            "(Stichworte)\n"
                            f"Fähigkeiten: {skill_hits} von {skill_total} "
                            "(Stichworte)"
                        )
                        if language_total:
                            language_percent = round(
                                100 * language_score / language_total
                            )
                            tooltip += (
                                f"\nSprachen: {language_total} gefordert, "
                                f"{language_percent} % gewichtet"
                            )
                        item.setToolTip(tooltip)
                elif header == "Reife":
                    item.setTextAlignment(Qt.AlignCenter)
                    item.setToolTip(badge_tip)
                    if readiness_state.level == "offen":
                        item.setForeground(QBrush(QColor("#c0392b")))
                    elif readiness_state.level == "pruefen":
                        item.setForeground(QBrush(QColor("#b9770e")))
                    else:
                        item.setForeground(QBrush(QColor("#1e8449")))
                elif header == "Quelle":
                    item.setToolTip(
                        f"Stelle von {value}" if value else "Quelle unbekannt"
                    )
                    item.setData(
                        Qt.ItemDataRole.AccessibleTextRole,
                        f"Quelle: {value}" if value else "Quelle unbekannt",
                    )
                elif header == "Register":
                    item.setToolTip(register_tip)
                elif header == "Briefvorlage":
                    item.setToolTip(
                        "Stichworte: " + ", ".join(vorlage_stichworte)
                        if vorlage_stichworte
                        else "Keine passenden Stichworte"
                    )
                if header in CENTERED:
                    item.setTextAlignment(Qt.AlignCenter)
                if header == "Titel":
                    item.setData(Qt.UserRole, job.get("id"))
                self.table.setItem(row, column, item)
            self.table.setRowHeight(row, 28)
        self._filling = False
        self.hint.setText(f"{len(self._rows)} Stellen")
        self._update_buttons()

    def _selected(self) -> dict[str, Any] | None:
        row = self.table.currentRow()
        if 0 <= row < len(self._rows):
            return self._rows[row]
        return None

    def _checked_jobs(self) -> list[dict[str, Any]]:
        """Alle angehakten Stellen, in der Reihenfolge der Tabelle."""
        checked: list[dict[str, Any]] = []
        for row in range(self.table.rowCount()):
            item = self.table.item(row, CHECK_COLUMN)
            if item is None or item.checkState() != Qt.CheckState.Checked:
                continue
            if row < len(self._rows):
                checked.append(self._rows[row])
        return checked

    def _item_changed(self, _item: QTableWidgetItem) -> None:
        if not self._filling:
            self._update_buttons()

    def _update_buttons(self) -> None:
        job = self._selected()
        checked = bool(self._checked_jobs())
        exists = (
            job is not None
            and self.window.store.application_by_job(str(job.get("id")))
        )
        self.prepare_button.setEnabled(job is not None and not exists)
        self.open_button.setEnabled(bool(job and job.get("url")))
        self.broker_button.setEnabled(job is not None or checked)
        # Der Knopf heisst «Nicht mehr ignorieren», sobald die Auswahl nur aus
        # ignorierten Stellen besteht - dann nimmt er die Ignoranz zurueck.
        targets = self._checked_jobs() or ([job] if job is not None else [])
        all_ignored = bool(targets) and all(
            is_ignored(str(item.get("status") or "")) for item in targets
        )
        self.ignore_button.setText(
            "Nicht mehr ignorieren" if all_ignored else "Ignorieren"
        )
        self.ignore_button.setEnabled(
            all_ignored
            or any(
                str(item.get("status") or "") not in {"ignoriert", "beworben"}
                for item in targets
            )
        )

    # ------------------------------------------------------------------
    def show_context_menu(self, position: Any) -> None:
        """Rechtsklick auf eine Zeile: Angaben neu holen oder Ignoranz loesen."""
        index = self.table.indexAt(position)
        if not index.isValid():
            return
        self.table.setCurrentCell(index.row(), 2)
        job = self._selected()
        if job is None:
            return
        menu, fetch, undo = self.context_menu(job)
        chosen = menu.exec(self.table.viewport().mapToGlobal(position))
        if chosen is fetch:
            self.window.refresh_job(str(job.get("id") or ""))
        elif undo is not None and chosen is undo:
            self.unignore([job])

    def context_menu(self, job: dict[str, Any]) -> tuple[QMenu, Any, Any]:
        """Menue einer Zeile mit «neu holen» und «Ignoranz zuruecknehmen»."""
        menu = QMenu(self)
        fetch = menu.addAction("Daten neu aus dem Internet holen")
        fetch.setToolTip(
            "Die Anzeige erneut bei der Quelle abrufen und die gespeicherten "
            "Angaben - Titel, Firma, Ort, Adresse, Pensum, Beschreibung, "
            "Kontakt - durch die neuen ersetzen."
        )
        # «Nicht mehr ignorieren» gehoert nur zu einer ignorierten Stelle.
        undo = None
        if is_ignored(str(job.get("status") or "")):
            menu.addSeparator()
            undo = menu.addAction("Nicht mehr ignorieren")
            undo.setToolTip(
                "Die Stelle wieder als offen führen. Ihr Status wird neu "
                "bestimmt (passend oder nicht passend); eine vorhandene "
                "Bewerbung bleibt «beworben»."
            )
        return menu, fetch, undo

    def prepare(self) -> None:
        job = self._selected()
        if job is None:
            return
        self.window.prepare_application(str(job.get("id")))

    def open_job(self) -> None:
        job = self._selected()
        if job is None:
            return
        apply_url = str(job.get("url") or "")
        if not apply_url:
            return
        self.window.open_url(apply_url)
        # Gleich nachsehen, ob die Anzeige noch existiert; abgelaufene
        # Stellen verschwinden damit ohne naechsten Suchlauf.
        self.window.check_expired(str(job.get("id") or ""))

    def show_new_jobs(self) -> None:
        """Die zuletzt gefundenen Stellen zeigen (aus der Übersicht)."""
        # Beide Ausblendungen aus, damit der jüngste Zugang vollständig ist.
        self.hide_forms.setChecked(False)
        self.hide_brokers.setChecked(False)
        index = self.status.findData("neu")
        if index >= 0:
            self.status.setCurrentIndex(index)
        self.refresh()

    def clear_filters(self) -> None:
        """Alle Filter aus: die Stelle zeigt wieder alle gespeicherten Anzeigen."""
        self.search.clear()
        self.hide_forms.setChecked(False)
        self.hide_brokers.setChecked(False)
        index = self.status.findData("")
        if index >= 0:
            self.status.setCurrentIndex(index)
        self.refresh()

    def show_passend_jobs(self) -> None:
        """Die passenden Stellen zeigen (aus der Übersicht)."""
        # Beide Ausblendungen aus, damit die Zahl der Übersicht aufgeht.
        self.hide_forms.setChecked(False)
        self.hide_brokers.setChecked(False)
        index = self.status.findData("passend")
        if index >= 0:
            self.status.setCurrentIndex(index)
        self.refresh()

    def _full_search(self) -> None:
        """Doppelklick: alle gespeicherten Stellen ohne Begrenzung pruefen."""
        self._search_timer.stop()
        self.window.run_full_search()

    def mark_broker(self) -> None:
        """Firmen der markierten oder angehakten Stellen als Vermittler merken."""
        jobs = self._checked_jobs()
        if not jobs:
            job = self._selected()
            if job is None:
                return
            jobs = [job]
        self._add_brokers([str(job.get("company") or "") for job in jobs])

    def _add_brokers(self, new_names: list[str]) -> tuple[list[str], int]:
        """Firmennamen zur Liste «Jobvermittler» hinzufügen.

        Rueckgabe: die wirklich ergaenzten Namen und die Zahl der bereits
        eingetragenen. Doppelte (auch in anderer Schreibweise) bleiben weg;
        die Einstellungen werden sofort gespeichert.
        """
        names = self.window.settings.job_brokers()
        known = {normalize(name) for name in names}
        added: list[str] = []
        skipped = 0
        for raw in new_names:
            company = " ".join(str(raw or "").split())
            if not company:
                continue
            key = normalize(company)
            if key in known:
                skipped += 1
                continue
            known.add(key)
            names.append(company)
            added.append(company)
        if not added:
            self.window.statusBar().showMessage(
                "Bereits als Jobvermittler eingetragen – nichts geändert.", 6000
            )
            return [], skipped
        self.window.settings.set("search.job_brokers", names)
        try:
            self.window.settings.save()
        except OSError as exc:
            QMessageBox.warning(
                self, "Jobvermittler", f"Einstellungen nicht schreibbar: {exc}"
            )
            return [], skipped
        page = getattr(self.window, "settings_page", None)
        if page is not None:
            page.reload_brokers()
        self.refresh()
        message = f"{len(added)} als Jobvermittler eingetragen: {', '.join(added)}"
        if skipped:
            message += f" ({skipped} bereits vorhanden)"
        self.window.statusBar().showMessage(message, 8000)
        return added, skipped

    def offer_new_brokers(self, candidates: list[str] | None) -> int:
        """Nach dem Suchlauf neue Jobvermittler zum Anhaken anbieten.

        Nur die Firmen, die noch nicht in der Liste stehen. Ohne Kandidaten
        erscheint kein Fenster. Rueckgabe: Zahl der uebernommenen Firmen.
        """
        known = self.window.settings.job_brokers()
        blocked = {normalize(name) for name in known}
        fresh: list[str] = []
        for raw in candidates or []:
            company = " ".join(str(raw or "").split())
            key = normalize(company)
            if not company or not key or key in blocked:
                continue
            blocked.add(key)
            fresh.append(company)
        if not fresh:
            return 0
        dialog = BrokerCandidatesDialog(self, fresh)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return 0
        chosen = dialog.selected()
        if not chosen:
            return 0
        added, _skipped = self._add_brokers(chosen)
        return len(added)

    def toggle_ignore(self) -> None:
        """Ignorieren - oder die Ignoranz einer markierten Stelle zuruecknehmen."""
        jobs = self._checked_jobs()
        if not jobs:
            job = self._selected()
            if job is None:
                return
            jobs = [job]
        if all(is_ignored(str(job.get("status") or "")) for job in jobs):
            self.unignore(jobs)
        else:
            self.ignore()

    def unignore(self, jobs: list[dict[str, Any]]) -> None:
        """Die Ignoranz der uebergebenen Stellen zuruecknehmen."""
        ids = [str(job.get("id") or "") for job in jobs if job.get("id")]
        if not ids:
            return
        self.window.unignore_jobs(ids)

    def ignore(self) -> None:
        # Angehakte Stellen zuerst; ohne Haekchen gilt die ausgewaehlte Zeile.
        jobs = self._checked_jobs()
        if not jobs:
            job = self._selected()
            if job is None:
                return
            jobs = [job]
        if len(jobs) == 1:
            question = (
                f"„{jobs[0].get('title')}“ ausblenden? Es wird keine Bewerbung "
                "vorbereitet."
            )
        else:
            question = (
                f"{len(jobs)} Stellen ausblenden? Es wird keine Bewerbung "
                "vorbereitet."
            )
        answer = QMessageBox.question(self, "Stellen ignorieren", question)
        if answer != QMessageBox.Yes:
            return
        for job in jobs:
            self.window.store.update_job(str(job.get("id")), status="ignoriert")
            self.window.store.log(
                "stelle",
                f"Ignoriert: {job.get('title')} bei {job.get('company')}",
            )
        self.refresh()
        self.window.refresh_all()
