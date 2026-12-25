"""Statistik: welche Bewerbungen wirken, welche nicht.

Die Seite zeigt dieselben Zahlen wie die Ablage, nur zusammengezaehlt: wie
viele Bewerbungen verschickt wurden, wie viele Antworten und Einladungen
zurueckkamen - je Briefvorlage, je Trefferquotengruppe und je Firma. Bei
kleinen Fallzahlen steht das offen dabei, statt eine Quote zu behaupten.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core.stats import EffectStats, GroupStat, effect_rows, effect_stats
from .theme import tone


def _percent(value: float | None) -> str:
    if value is None:
        return "–"
    return f"{round(100 * value)} %"


class StatisticsPage(QWidget):
    """Auswertung je Vorlage, Trefferquote und Firma."""

    def __init__(self, window: Any) -> None:
        super().__init__()
        self.window = window
        self.stats: EffectStats | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        head = QHBoxLayout()
        title = QLabel("Wirkung der Bewerbungen")
        title.setObjectName("CardTitle")
        head.addWidget(title)
        head.addStretch(1)
        self.refresh_button = QPushButton("Neu auswerten")
        self.refresh_button.clicked.connect(self.refresh)
        head.addWidget(self.refresh_button)
        layout.addLayout(head)

        self.hint = QLabel("")
        self.hint.setObjectName("Hint")
        self.hint.setWordWrap(True)
        self.hint.setToolTip(
            "Gezählt werden verschickte Bewerbungen. Eine Einladung zählt auch "
            "eine Zusage; Absagen und blosse Antworten zählen als Antwort."
        )
        layout.addWidget(self.hint)

        cards = QGridLayout()
        cards.setSpacing(10)
        self.numbers: dict[str, QLabel] = {}
        for column, (key, caption) in enumerate(
            (
                ("sent", "Verschickt"),
                ("replies", "Antworten"),
                ("invitations", "Einladungen"),
                ("unanswered", "Ohne Rückmeldung"),
            )
        ):
            # Der Rahmen «Card» gilt im Stylesheet nur fuer QFrame.
            box = QFrame()
            box.setObjectName("Card")
            inner = QVBoxLayout(box)
            inner.setContentsMargins(14, 10, 14, 10)
            inner.setSpacing(0)
            value = QLabel("0")
            value.setObjectName("CardNumber")
            label = QLabel(caption)
            label.setObjectName("Hint")
            inner.addWidget(value)
            inner.addWidget(label)
            self.numbers[key] = value
            cards.addWidget(box, 0, column)
            cards.setColumnStretch(column, 1)
        layout.addLayout(cards)

        tables = QHBoxLayout()
        tables.setSpacing(12)
        self.by_template = self._table("Briefvorlage")
        self.by_fit = self._table("Trefferquote")
        self.by_company = self._table("Firma")
        self.by_source = self._table("Quelle")
        for caption, table in (
            ("Nach Briefvorlage", self.by_template),
            ("Nach Trefferquote", self.by_fit),
        ):
            tables.addLayout(self._column(caption, table), 1)
        layout.addLayout(tables, 1)

        lower = QHBoxLayout()
        lower.setSpacing(12)
        for caption, table in (
            ("Nach Firma (Top 10)", self.by_company),
            ("Nach Quelle", self.by_source),
        ):
            lower.addLayout(self._column(caption, table), 1)
        layout.addLayout(lower, 1)

    # ------------------------------------------------------------------
    def _table(self, first: str) -> QTableWidget:
        table = QTableWidget(0, 5)
        table.setHorizontalHeaderLabels(
            [first, "Verschickt", "Antworten", "Einladungen", "Quote"]
        )
        table.verticalHeader().setVisible(False)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setAlternatingRowColors(True)
        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in (1, 2, 3, 4):
            header.setSectionResizeMode(
                column, QHeaderView.ResizeMode.ResizeToContents
            )
        table.setMinimumHeight(150)
        return table

    def _column(self, caption: str, table: QTableWidget) -> QVBoxLayout:
        column = QVBoxLayout()
        column.setSpacing(4)
        label = QLabel(caption)
        label.setObjectName("SectionLabel")
        column.addWidget(label)
        column.addWidget(table, 1)
        return column

    @staticmethod
    def _fill(table: QTableWidget, rows: tuple[GroupStat, ...]) -> None:
        table.setRowCount(len(rows))
        for index, row in enumerate(rows):
            values = (
                row.label,
                str(row.sent),
                str(row.replies),
                str(row.invitations),
                row.percent(),
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if column == 4:
                    if not row.enough:
                        # Blasser Hinweis: im hellen Schema dunkler, sonst
                        # waere die Zahl auf Weiss kaum lesbar.
                        item.setForeground(QBrush(QColor(tone("hint"))))
                        item.setToolTip(row.note)
                table.setItem(index, column, item)
            if row.note:
                first = table.item(index, 0)
                if first is not None:
                    first.setToolTip(row.note)

    def refresh(self) -> None:
        store = self.window.store
        settings = self.window.settings
        applications = store.list_applications(limit=100_000)
        jobs_by_id: dict[str, dict[str, Any]] = {}
        for application in applications:
            job_id = str(application.get("job_id") or "")
            if job_id and job_id not in jobs_by_id:
                job = store.get_job(job_id)
                if job is not None:
                    jobs_by_id[job_id] = job
        names = {
            template.id: template.name
            for template in self.window.pipeline.templates()
        }
        rows = effect_rows(
            applications, jobs_by_id, settings=settings, template_names=names
        )
        stats = effect_stats(rows)
        self.stats = stats
        self.numbers["sent"].setText(str(stats.sent))
        self.numbers["replies"].setText(str(stats.replies))
        self.numbers["invitations"].setText(str(stats.invitations))
        self.numbers["unanswered"].setText(str(stats.unanswered))
        if not stats.sent:
            self.hint.setText(
                "Noch keine verschickte Bewerbung – sobald eine im Ordner "
                "«Gesendet» liegt, erscheinen hier die Zahlen."
            )
        else:
            note = (
                "Antwortquote "
                f"{_percent(stats.answer_rate)}, Einladungsquote "
                f"{_percent(stats.invitation_rate)}."
            )
            if not stats.enough:
                note += (
                    f" Mit {stats.sent} Fällen ist das noch keine belastbare "
                    f"Aussage (ab {stats.min_cases})."
                )
            self.hint.setText(note)
        self._fill(self.by_template, stats.by_template)
        self._fill(self.by_fit, stats.by_fit)
        self._fill(self.by_company, stats.by_company)
        self._fill(self.by_source, stats.by_source)


__all__ = ["StatisticsPage"]
