"""Stellen: gefundene Anzeigen mit Passung und Aktionen."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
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
    personal_fit_detail,
    personal_match,
    priority_key,
)
from ..core.models import Job
from ..core.store import APPLIED_STATUSES, ARCHIVED_STATUSES, IGNORED_STATUSES
from ..core.templates import choose_template, load_templates
from ..core.text import format_date, normalize
from .theme import FIT_LABELS, fit_level

STATUS_LABELS = {
    "neu": "Neu",
    "ohne_passung": "Ohne Passung",
    "passend": "Passend",
    "allgemein": "Allgemein",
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
    if status == "passend":
        return percent >= min_percent
    if status == "nicht_passend":
        return percent < min_percent
    return True


def passende_jobs(
    jobs: list[dict[str, Any]], settings: Any
) -> list[dict[str, Any]]:
    """Stellen fuer «Passend» - dieselbe Regel wie die Liste.

    Gezaehlt wird nach Trefferquote ab «Mindestens Trefferquote», nicht nach
    dem gespeicherten Status; beworbene und ignorierte Stellen fehlen, weil
    sie nur unter «Beworben», «Zusage», «Ignoriert» und «Alle» stehen.
    """
    min_percent = int(settings.number("matching.min_percent", 50))
    interests = settings.interests()
    skills = settings.skills()
    core_interests = settings.core_interests()
    core_skills = settings.core_skills()
    found: list[dict[str, Any]] = []
    for job in jobs:
        if is_applied(job.get("status")) or is_ignored(job.get("status")):
            continue
        percent = personal_fit_detail(
            job, interests, skills, core_interests, core_skills
        )[0]
        if fit_matches(percent, "passend", min_percent):
            found.append(job)
    return found

COLUMNS = (
    "",  # Haekchen: mehrere Stellen zusammen ignorieren
    "F",  # Bewerbungsformular
    "Datum",
    "Titel",
    "Ansprechperson",
    "E-Mail",
    "Firma",
    "Ort",
    "Adresse",
    "PLZ",
    "Pensum",
    "Weg",
    "Interesse",
    "Fähigkeit",
    "Treffer",
    "Briefvorlage",
)

CHECK_COLUMN = 0
HIT_COLUMN = 14


def hit_color(percent: int, lowest: int, highest: int) -> QColor:
    """Farbe fuer den Treffer: hoechster Wert gruen, tiefster rot."""
    span = highest - lowest
    ratio = (percent - lowest) / span if span > 0 else percent / 100
    ratio = max(0.0, min(1.0, ratio))
    # Von Rot (0) ueber Gelb nach Gruen (0.38 im HSV-Farbkreis).
    return QColor.fromHsvF(0.38 * ratio, 0.55, 0.95)

# Startbreiten; ab dem ersten Ziehen gilt, was der Benutzer eingestellt hat.
DEFAULT_WIDTHS = (
    34, 26, 85, 210, 120, 175, 160, 100, 160, 55, 70, 55, 70, 75, 70, 170
)


def briefvorlage_name(
    job: dict[str, Any],
    templates: list[Any],
    names: dict[str, str],
    min_score: int = 2,
) -> str:
    """Name der Briefvorlage einer Zeile - nie ein Status wie «Passend».

    Alte Zeilen tragen keine gespeicherte Vorlage. Fuer sie wird die Vorlage
    genannt, die jetzt fuer das Anschreiben gewaehlt wuerde; gespeicherte
    Stichworte zaehlen dabei mit.
    """
    stored = (names or {}).get(str(job.get("template_id") or ""), "")
    if stored:
        return stored
    template, _score, _matches = choose_template(
        templates, Job.from_row(job), [], min_score
    )
    return template.name if template is not None else ""


def _sort_value(
    item: tuple[Any, ...],
    column: int,
    names: dict[str, str] | None = None,
) -> Any:
    """Sortierwert einer Zeile passend zur sichtbaren Spalte."""
    # Die Zeile traegt neben Job und Treffern auch die Kern-Zaehler; fuer die
    # Sortierung zaehlen nur die ersten vier Werte.
    job, interests, skills, percent = item[:4]
    if column == CHECK_COLUMN:
        return ""
    if column == 1:
        return 1 if job.get("has_form") else 0
    if column == 2:
        # ISO-Datum aus der Ablage sortiert richtig, auch wenn dd.mm. steht.
        return str(job.get("published") or job.get("first_seen") or "")
    if column == 3:
        return str(job.get("title") or "").casefold()
    if column == 4:
        return str(job.get("contact_name") or "").casefold()
    if column == 5:
        return str(job.get("contact_email") or "").casefold()
    if column == 6:
        return str(job.get("company") or "").casefold()
    if column == 7:
        return str(job.get("city") or "").casefold()
    if column == 8:
        return str(job.get("street") or "").casefold()
    if column == 9:
        zone = str(job.get("zip") or "")
        return int(zone) if zone.isdigit() else 0
    if column == 10:
        return str(job.get("workload") or "").casefold()
    if column == 11:
        distance = job.get("distance_km")
        # Ohne Angabe steht die Zeile vorne (aufsteigend) bzw. hinten.
        return float(distance) if distance is not None else -1.0
    if column == 12:
        return len(interests)
    if column == 13:
        return len(skills)
    if column == 14:
        return percent if percent is not None else -1
    # Ohne gespeicherte Vorlage bleibt der Wert leer; ein Status wie
    # «Passend» gehoert nicht in die Spalte «Briefvorlage».
    template_name = (names or {}).get(str(job.get("template_id") or ""), "")
    return template_name.casefold()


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
            "In Titel, Firma, Ort, Adresse, PLZ oder Stichworten suchen …"
        )
        self.search.textChanged.connect(self.refresh)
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
            if key == "allgemein":
                # Kein eigener Punkt mehr im Filter; «Alle» zeigt die Zeilen.
                continue
            self.status.addItem(label, key)
            if key == "neu":
                self.status.setItemData(
                    self.status.count() - 1,
                    "Nur die Anzeigen, die zuletzt dazugekommen sind "
                    "(jüngster Suchlauf).",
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
            "Neue Anzeigen von ostjob.ch holen; bekannte Stellen bleiben stehen. "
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
        self.ignore_button.clicked.connect(self.ignore)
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
        widths = self.window.settings.get("ansicht.stellen_spalten", [])
        saved = widths if isinstance(widths, list) else []
        if len(saved) != len(COLUMNS):
            # Andere Spaltenzahl (z. B. vor dem Haekchen): Startbreiten.
            saved = []
        for column, default in enumerate(DEFAULT_WIDTHS):
            width = saved[column] if column < len(saved) else 0
            if not isinstance(width, int) or width < 30:
                width = default
            self.table.setColumnWidth(column, width)
        state = self.window.settings.get("ansicht.stellen_sortierung", {})
        if not isinstance(state, dict):
            return
        column = state.get("column", -1)
        if isinstance(column, int) and 0 <= column < len(COLUMNS):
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
        widths = [
            self.table.columnWidth(column) for column in range(len(COLUMNS))
        ]
        self.window.settings.set("ansicht.stellen_spalten", widths)
        self.window.settings.set(
            "ansicht.stellen_sortierung",
            {"column": self._sort_column, "ascending": self._sort_ascending},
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

    def refresh(self) -> None:
        self._show_fit_threshold()
        status = self.status.currentData() or None
        # «Neu» meint die zuletzt hinzugekommenen Anzeigen: alles, was der
        # jüngste Suchlauf gefunden hat - auch wenn die Stelle inzwischen
        # schon als passend oder allgemein abgelegt wurde.
        newest = self.window.store.newest_job_stamp() if status == "neu" else ""
        jobs = self.window.store.list_jobs(
            status=(
                status
                if status and status not in {"passend", "nicht_passend", "neu"}
                else None
            ),
            search=self.search.text(),
            first_seen=newest or None,
        )
        if status == "neu" and not newest:
            jobs = []
        if status in {"neu", "passend", "nicht_passend"}:
            # Eine beworbene Stelle erscheint nur noch unter «Beworben», «Zusage»
            # und «Alle» - so laesst sie sich nicht ein zweites Mal vorbereiten.
            # Eine ignorierte Stelle steht nur noch unter «Ignoriert» und «Alle».
            # Die Kachel der Übersicht zählt genauso.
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
        interests = self.window.settings.interests()
        skills = self.window.settings.skills()
        core_interests = self.window.settings.core_interests()
        core_skills = self.window.settings.core_skills()
        # Namen der Vorlagen fuer die Spalte «Briefvorlage».
        templates = load_templates(self.window.pipeline.templates_file)
        names = {template.id: template.name for template in templates}
        decorated = []
        for job in jobs:
            hits = personal_match(job, interests, skills)
            detail = personal_fit_detail(
                job, interests, skills, core_interests, core_skills
            )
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
                )
            )
        if status in {"passend", "nicht_passend"}:
            # Beide Punkte folgen der Trefferquote; ohne Trefferquote gibt es
            # keinen Wert, der die Schwelle erreicht oder darunter liegt.
            min_percent = int(
                self.window.settings.number("matching.min_percent", 50)
            )
            decorated = [
                item
                for item in decorated
                if fit_matches(item[3], status, min_percent)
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
        ) in enumerate(decorated):
            level = fit_level(int(job.get("score") or 0), min_score)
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
            briefvorlage = briefvorlage_name(job, templates, names, min_score)
            values = (
                "F" if job.get("has_form") else "",
                format_date(job.get("published") or job.get("first_seen")),
                job.get("title") or "",
                job.get("contact_name") or "–",
                job.get("contact_email") or "–",
                job.get("company") or "",
                job.get("city") or "",
                job.get("street") or "–",
                job.get("zip") or "–",
                job.get("workload") or "",
                (
                    f"{job.get('distance_km'):.0f} km"
                    if job.get("distance_km") is not None
                    else ""
                ),
                str(len(found_interests)) if found_interests else "–",
                str(len(found_skills)) if found_skills else "–",
                "–" if percent is None else f"{percent} %",
                briefvorlage or "–",
            )
            for column, value in enumerate(values, start=CHECK_COLUMN + 1):
                item = QTableWidgetItem(str(value))
                if column == 1:
                    if value:
                        item.setToolTip("Bewerbungsformular")
                elif column == 4:
                    item.setToolTip(
                        "Ansprechperson aus der Anzeige"
                        if value != "–"
                        else "Die Anzeige nennt keine Ansprechperson"
                    )
                elif column == 5:
                    item.setToolTip(
                        "Bewerbungsadresse aus der Anzeige"
                        if value != "–"
                        else "Die Anzeige nennt keine E-Mail-Adresse"
                    )
                elif column in {8, 9}:
                    item.setToolTip(
                        "Adresse der Firma – aus dem Portal oder von der "
                        "Firmenwebsite"
                        if value != "–"
                        else "Adresse noch nicht gefunden"
                    )
                elif column == 12:
                    item.setTextAlignment(Qt.AlignCenter)
                    item.setToolTip(
                        (
                            "Interessen in der Anzeige: "
                            + ", ".join(found_interests)
                            if found_interests
                            else "Kein Interesse aus dem Profil in der Anzeige"
                        )
                        + f"\n\nVorlage: {job.get('template_id') or '—'} "
                        f"({FIT_LABELS[level]}, Schwelle {min_score})\n"
                        f"Stichworte: {job.get('keywords') or ''}"
                    )
                elif column == 13:
                    item.setTextAlignment(Qt.AlignCenter)
                    item.setToolTip(
                        "Fähigkeiten in der Anzeige: " + ", ".join(found_skills)
                        if found_skills
                        else "Keine Fähigkeit aus dem Profil in der Anzeige"
                    )
                elif column == HIT_COLUMN:
                    item.setTextAlignment(Qt.AlignCenter)
                    if percent is not None:
                        item.setForeground(QBrush(hit_color(percent, lowest, highest)))
                    if percent is None:
                        item.setToolTip(
                            "Im Profil sind keine Interessen oder Fähigkeiten "
                            "hinterlegt."
                        )
                    else:
                        item.setToolTip(
                            f"{percent} % gewichteter Treffer "
                            "(Interessen 60 %, Fähigkeiten 40 %).\n"
                            f"Interessen: {interest_hits} von {interest_total} "
                            "Kerngruppen\n"
                            f"Fähigkeiten: {skill_hits} von {skill_total} "
                            "Kerngruppen\n\n"
                            "Es zählen die ersten 8 Stichworte je Liste; "
                            "Synonyme einer Gruppe zählen einmal.\n"
                            "Titel zählt 2×, Portal-Stichworte 1,5×, "
                            "Beschreibung 1×.\n"
                            "Interessen: "
                            + (", ".join(found_interests) or "keine")
                            + "\nFähigkeiten: "
                            + (", ".join(found_skills) or "keine")
                        )
                elif column == 15:
                    item.setToolTip(
                        "Briefvorlage: "
                        + (briefvorlage or "noch keine bestimmt")
                        + "\nStatus: "
                        + STATUS_LABELS.get(
                            str(job.get("status") or ""),
                            str(job.get("status") or ""),
                        )
                    )
                if column in {1, 2, 9, 10, 11, 12, 13, 14}:
                    item.setTextAlignment(Qt.AlignCenter)
                if column == 2:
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
        self.ignore_button.setEnabled(checked or (job is not None and job.get("status") not in {"ignoriert", "beworben"}))

    # ------------------------------------------------------------------
    def show_context_menu(self, position: Any) -> None:
        """Rechtsklick auf eine Zeile: ihre Angaben neu holen."""
        index = self.table.indexAt(position)
        if not index.isValid():
            return
        self.table.setCurrentCell(index.row(), 2)
        job = self._selected()
        if job is None:
            return
        menu = QMenu(self)
        fetch = menu.addAction("Daten neu aus dem Internet holen")
        fetch.setToolTip(
            "Die Anzeige erneut bei ostjob.ch abrufen und die gespeicherten "
            "Angaben - Titel, Firma, Ort, Adresse, Pensum, Beschreibung, "
            "Kontakt - durch die neuen ersetzen."
        )
        chosen = menu.exec(self.table.viewport().mapToGlobal(position))
        if chosen is not fetch:
            return
        self.window.refresh_job(str(job.get("id") or ""))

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
        names = self.window.settings.job_brokers()
        known = {normalize(name) for name in names}
        added: list[str] = []
        skipped = 0
        for job in jobs:
            company = " ".join(str(job.get("company") or "").split())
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
            return
        self.window.settings.set("search.job_brokers", names)
        try:
            self.window.settings.save()
        except OSError as exc:
            QMessageBox.warning(
                self, "Jobvermittler", f"Einstellungen nicht schreibbar: {exc}"
            )
            return
        page = getattr(self.window, "settings_page", None)
        if page is not None:
            page.reload_brokers()
        self.refresh()
        message = f"{len(added)} als Jobvermittler eingetragen: {', '.join(added)}"
        if skipped:
            message += f" ({skipped} bereits vorhanden)"
        self.window.statusBar().showMessage(message, 8000)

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
