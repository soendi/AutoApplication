"""Bewerbungen: drei Tabellen für Entwürfe/Versand, Antworten und Absagen."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from PySide6.QtCore import QAbstractAnimation, QEasingCurve, QPointF, QPropertyAnimation
from PySide6.QtCore import QRectF, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core.appointments import (
    NextSteps,
    calendar_name,
    calendar_text,
    find_date,
    next_steps_from_replies,
)
from ..core.config import app_home
from ..core.pipeline import due_label, follow_up_due, reply_summary
from ..core.text import format_date, format_datetime, now_iso
from .dialogs import NextStepsDialog
from .flow_layout import FlowLayout
from .theme import (
    ACCENT,
    active_theme,
    application_color_names,
    application_colors,
    application_legend,
)

log = logging.getLogger(__name__)

STATUS_LABELS = {
    "entwurf": "Entwurf",
    "gesendet": "Gesendet",
    "nachgefasst": "Nachgefragt",
    "einladung": "Einladung (Gespräch)",
    "zusage": "Zusage (Stelle)",
    "absage": "Absage",
    "archiviert": "Archiviert",
    "info": "Antwort",
}

# Eine Tabelle je Gruppe: was noch läuft, was geantwortet hat, was erledigt ist.
GROUPS = (
    ("Entwurf, Gesendet, Nachgefragt", ("entwurf", "gesendet", "nachgefasst")),
    ("Antworten", ("info", "einladung", "zusage")),
    ("Absagen und Archiv", ("absage", "archiviert")),
)

COLUMNS = ("", "Datum", "Firma", "Stelle", "Vorlage", "Status", "Gesendet", "Nachfrage")
MAIL_COLUMN = 0
TITLE_COLUMN = 3

NEW_MAIL_COLOR = "#ffa53d"
SEEN_MAIL_COLOR = "#8a919c"

# Einteilung einer Antwort von Hand, in dieser Reihenfolge angeboten.
REPLY_KINDS = (
    ("zusage", "Zusage"),
    ("einladung", "Einladung"),
    ("absage", "Absage"),
)


def write_calendar(application: dict[str, Any], values: dict[str, Any]) -> Path:
    """Kalenderdatei mit Erinnerung im Benutzerordner ablegen."""
    folder = app_home() / "termine"
    folder.mkdir(parents=True, exist_ok=True)
    steps = NextSteps(
        start=str(values.get("start_at") or ""),
        location=str(values.get("location") or ""),
        video_url=str(values.get("video_url") or ""),
        contact=str(values.get("contact") or ""),
        documents=tuple(values.get("documents") or ()),
        deadline=str(values.get("deadline") or ""),
    )
    company = str(application.get("company") or "Firma")
    text = calendar_text(
        steps,
        company=company,
        title=str(application.get("title") or ""),
        reminder_days=2,
        uid=f"aa-{application.get('id')}-{steps.start}",
    )
    path = folder / calendar_name(company, steps)
    path.write_text(text, encoding="utf-8")
    return path


def envelope_pixmap(opened: bool, color: str, size: int = 18) -> QPixmap:
    """Kleiner Briefumschlag: offen oder geschlossen."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color))
    pen.setWidthF(1.6)
    painter.setPen(pen)
    width = float(size)
    top = 7.0 if opened else 4.0
    body = QRectF(2.0, top, width - 4.0, width - top - 3.0)
    painter.drawRoundedRect(body, 2.0, 2.0)
    centre = QPointF(width / 2.0, body.center().y())
    if opened:
        # Geöffnete Klappe: zwei Linien nach oben, Brief liegt sichtbar darin.
        painter.drawLine(QPointF(body.left(), body.top()), QPointF(width / 2.0, body.top() - 4.0))
        painter.drawLine(
            QPointF(body.right(), body.top()), QPointF(width / 2.0, body.top() - 4.0)
        )
        painter.drawLine(QPointF(body.left(), body.top()), QPointF(width / 2.0, centre.y()))
        painter.drawLine(
            QPointF(body.right(), body.top()), QPointF(width / 2.0, centre.y())
        )
    else:
        painter.drawLine(QPointF(body.left(), body.top()), centre)
        painter.drawLine(QPointF(body.right(), body.top()), centre)
    painter.end()
    return pixmap


class MailBadge(QLabel):
    """Umschlag je Zeile: blinkt bei unklarer Antwort, sonst ruhig."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(24, 20)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._effect = QGraphicsOpacityEffect(self)
        self._effect.setOpacity(1.0)
        self.setGraphicsEffect(self._effect)
        self._animation = QPropertyAnimation(self._effect, b"opacity", self)
        self._animation.setDuration(1400)
        self._animation.setLoopCount(-1)
        self._animation.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._animation.setKeyValueAt(0.0, 1.0)
        self._animation.setKeyValueAt(0.5, 0.25)
        self._animation.setKeyValueAt(1.0, 1.0)
        self._animation.setDirection(QAbstractAnimation.Direction.Forward)
        self.set_state(new=False, unseen=0, total=0)

    def set_state(
        self, *, new: bool, unseen: int, total: int, blink: bool = False
    ) -> None:
        if new:
            self._animation.stop()
            self.setPixmap(envelope_pixmap(False, NEW_MAIL_COLOR))
            self._effect.setOpacity(1.0)
            # Nur eine Antwort, die weder Zusage, Einladung noch Absage ist,
            # braucht die Aufmerksamkeit. Angeschaut heisst: hoert auf.
            if blink:
                self.setToolTip(
                    f"{unseen} neue Antwort{'en' if unseen != 1 else ''} ohne "
                    "Zuordnung – im Antwortfenster als Zusage, Einladung oder "
                    "Absage einteilen."
                )
                self._animation.start()
            else:
                self.setToolTip(
                    f"{unseen} neue Antwort{'en' if unseen != 1 else ''} – "
                    "Doppelklick zeigt sie an."
                )
            return
        self._animation.stop()
        self._effect.setOpacity(1.0)
        if total:
            self.setPixmap(envelope_pixmap(True, SEEN_MAIL_COLOR))
            self.setToolTip("Antwort gelesen – Doppelklick zeigt sie erneut an.")
        else:
            self.clear()
            self.setToolTip("Noch keine Antwort.")

    def stop(self) -> None:
        self._animation.stop()


class StatusRowDelegate(QStyledItemDelegate):
    """Markierte Zeile im dunklen Schema: Statusfarbe bleibt, nur heller.

    Das Stylesheet wuerde die Statusfarbe mit dem Grau der Auswahl
    ueberdecken. Eine Linie oben und unten zeigt die Auswahl zusaetzlich.
    """

    def _marked(self, option: QStyleOptionViewItem, index: Any) -> bool:
        return (
            active_theme() == "dark"
            and bool(option.state & QStyle.StateFlag.State_Selected)
            and index.data(Qt.ItemDataRole.BackgroundRole) is not None
        )

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: Any) -> None:
        if not self._marked(option, index):
            super().paint(painter, option, index)
            return
        plain = QStyleOptionViewItem(option)
        plain.state &= ~QStyle.StateFlag.State_Selected
        super().paint(painter, plain, index)
        painter.save()
        rect = option.rect
        painter.fillRect(rect, QColor(255, 255, 255, 30))
        painter.setPen(QPen(QColor(ACCENT)))
        painter.drawLine(rect.topLeft(), rect.topRight())
        painter.drawLine(rect.bottomLeft(), rect.bottomRight())
        painter.restore()


class ApplicationSection(QWidget):
    """Eine Tabelle mit eigenen Status-Häkchen darüber."""

    def __init__(self, page: "ApplicationsPage", title: str, statuses: tuple[str, ...]) -> None:
        super().__init__(page)
        self.page = page
        self.title = title
        self.statuses = statuses
        self._rows: list[dict[str, Any]] = []
        self._badges: list[MailBadge] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        header = QHBoxLayout()
        header.setSpacing(10)
        self.caption = QLabel(title)
        self.caption.setStyleSheet("font-weight: 600;")
        header.addWidget(self.caption)
        self.boxes: dict[str, QCheckBox] = {}
        for key in statuses:
            box = QCheckBox(STATUS_LABELS.get(key, key))
            box.setChecked(True)
            box.setToolTip(
                "Nur Bewerbungen mit diesem Status zeigen; ohne Häkchen ist "
                "diese Statusgruppe ausgeblendet."
            )
            box.toggled.connect(page._on_filter_changed)
            self.boxes[key] = box
        flow_host = QWidget()
        flow = FlowLayout(flow_host, spacing=10)
        for box in self.boxes.values():
            flow.addWidget(box)
        header.addWidget(flow_host, 1)
        layout.addLayout(header)

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(list(COLUMNS))
        self.table.setItemDelegate(StatusRowDelegate(self.table))
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(
            TITLE_COLUMN, QHeaderView.ResizeMode.Stretch
        )
        self.table.setColumnWidth(MAIL_COLUMN, 26)
        self.table.itemSelectionChanged.connect(lambda: page.set_current(self))
        self.table.cellDoubleClicked.connect(
            lambda row, _column: page.open_row(self, row)
        )
        # Rechtsklick auf eine Zeile: Bewerbung löschen und die Stelle wieder
        # in die Stellenliste geben.
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(
            lambda position: page.show_context_menu(self, position)
        )
        layout.addWidget(self.table, 1)

    # ------------------------------------------------------------------
    def selected_statuses(self) -> list[str]:
        return [key for key, box in self.boxes.items() if box.isChecked()]

    def rows(self) -> list[dict[str, Any]]:
        return self._rows

    def fill(
        self,
        rows: list[dict[str, Any]],
        unseen: dict[int, int],
        totals: dict[int, int],
        days: int,
        unclassified: dict[int, int] | None = None,
    ) -> None:
        unclassified = unclassified or {}
        for badge in self._badges:
            badge.stop()
        self._badges = []
        self._rows = rows
        self.caption.setText(f"{self.title} ({len(rows)})")
        # Auf 0 setzen entfernt auch die alten Umschlag-Symbole der Zeilen.
        self.table.setRowCount(0)
        self.table.setRowCount(len(rows))
        for row, application in enumerate(rows):
            status = str(application.get("status") or "")
            due = due_label(application, days)
            if application.get("follow_up_sent_at"):
                due = (
                    "Nachfrage "
                    f"{format_datetime(application.get('follow_up_sent_at'))}"
                )
            elif application.get("follow_up_at"):
                due = "vorbereitet"
            elif status == "info":
                # Antwort ohne Zusage, Einladung oder Absage: ab dem Eingang
                # läuft die Nachfrist, hier steht der neue Tag.
                when = follow_up_due(application, days)
                due = format_date(when.isoformat()) if when else reply_summary(application)
            elif reply_summary(application):
                due = reply_summary(application)
            values = (
                format_date(application.get("created_at")),
                application.get("company") or "",
                application.get("title") or "",
                application.get("template_id") or "",
                STATUS_LABELS.get(status, status),
                format_datetime(application.get("sent_at")),
                due,
            )
            colours = application_colors()
            names = application_color_names()
            tint = QColor(colours[status]) if status in colours else None
            for column, value in enumerate(values, start=MAIL_COLUMN + 1):
                item = QTableWidgetItem(str(value))
                if tint is not None:
                    item.setBackground(tint)
                if column == 5:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    if status in names:
                        item.setToolTip(f"Status: {names[status]}")
                self.table.setItem(row, column, item)
            application_id = int(application["id"])
            unseen_count = unseen.get(application_id, 0)
            total_count = totals.get(application_id, 0)
            mail_item = QTableWidgetItem("")
            if tint is not None:
                mail_item.setBackground(tint)
            self.table.setItem(row, MAIL_COLUMN, mail_item)
            if unseen_count or total_count:
                badge = MailBadge()
                badge.set_state(
                    new=unseen_count > 0,
                    unseen=unseen_count,
                    total=total_count,
                    blink=unclassified.get(application_id, 0) > 0,
                )
                if tint is not None:
                    # Die Zelle darunter traegt die Farbe, auch wenn die Zeile
                    # markiert ist.
                    badge.setStyleSheet("background: transparent;")
                self.table.setCellWidget(row, MAIL_COLUMN, badge)
                self._badges.append(badge)
            self.table.setRowHeight(row, 28)


class ApplicationsPage(QWidget):
    def __init__(self, window: Any) -> None:
        super().__init__()
        self.window = window
        self.sections: list[ApplicationSection] = []
        self._current: ApplicationSection | None = None
        # Stati aus einem Klick auf der Übersicht. Sie zeigen genau die Zeilen
        # der Kachel, ohne an den Häkchen zu drehen.
        self._spotlight: set[str] | None = None
        self._spotlight_title = ""
        # Nur die fälligen Nachfragen zeigen (Klick auf die Kachel).
        self._due_only = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(8)

        self.hint = QLabel("")
        self.hint.setObjectName("Hint")
        self.hint.setToolTip(application_legend())
        layout.addWidget(self.hint)

        # Zeigt die aktive Kachel-Auswahl an. Der Klick hebt sie auf; die
        # Häkchen darunter bleiben unberührt.
        chip_row = QHBoxLayout()
        chip_row.setSpacing(6)
        self.chip = QPushButton("")
        self.chip.setCursor(Qt.CursorShape.PointingHandCursor)
        self.chip.setObjectName("FilterChip")
        self.chip.setToolTip(
            "Kachel-Auswahl aufheben; danach gelten wieder die Häkchen."
        )
        self.chip.clicked.connect(self.clear_spotlight)
        self.chip.setVisible(False)
        chip_row.addWidget(self.chip)
        chip_row.addStretch(1)
        layout.addLayout(chip_row)

        for title, statuses in GROUPS:
            section = ApplicationSection(self, title, statuses)
            self.sections.append(section)
            layout.addWidget(section, 1)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.letter_button = QPushButton("Anschreiben anzeigen")
        self.letter_button.clicked.connect(self.show_letter)
        self.draft_button = QPushButton("Entwurf im Mailkonto öffnen")
        self.draft_button.clicked.connect(self.open_draft)
        self.retry_button = QPushButton("Entwurf erneut anlegen")
        self.retry_button.setToolTip(
            "Der Entwurf im Mailkonto fehlt; hier erneut anlegen."
        )
        self.retry_button.clicked.connect(self.retry_draft)
        self.sent_button = QPushButton("Als gesendet markieren")
        self.sent_button.clicked.connect(self.mark_sent)
        self.follow_button = QPushButton("Nachfrage vorbereiten")
        self.follow_button.clicked.connect(self.follow_up)
        self.archive_button = QPushButton("Archivieren")
        self.archive_button.clicked.connect(self.archive)
        self.mail_button = QPushButton("E-Mail-Eingang jetzt prüfen")
        self.mail_button.setToolTip(
            "Gesendete Bewerbungen und eingegangene Antworten sofort abgleichen."
        )
        self.mail_button.clicked.connect(self.window.check_mail)
        self.next_steps_button = QPushButton("Nächste Schritte")
        self.next_steps_button.setToolTip(
            "Termin, Ort, Ansprechperson und Unterlagen aus der Antwort "
            "prüfen, als Termin übernehmen und als Kalenderdatei speichern."
        )
        self.next_steps_button.clicked.connect(self.show_next_steps)
        for button in (
            self.letter_button,
            self.draft_button,
            self.retry_button,
            self.sent_button,
            self.follow_button,
            self.next_steps_button,
            self.archive_button,
            self.mail_button,
        ):
            buttons.addWidget(button)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        self._set_current(self.sections[0])

    # ------------------------------------------------------------------
    def set_current(self, section: ApplicationSection) -> None:
        self._set_current(section)

    def _set_current(self, section: ApplicationSection | None) -> None:
        self._current = section
        self._update_buttons()

    def selected_statuses(self) -> list[str]:
        """Alle angehakten Status über alle drei Tabellen."""
        statuses: list[str] = []
        for section in self.sections:
            statuses.extend(section.selected_statuses())
        return statuses

    def show_statuses(self, statuses: set[str], title: str = "") -> None:
        """Genau diese Stati zeigen (aus der Übersicht).

        Die Liste zeigt nur die Zeilen der Kachel. Die Häkchen bleiben dabei
        unberührt: sie gehören dem Nutzer und werden weder aus- noch
        umgeschaltet. ``title`` benennt die Kachel im Hinweis über der Liste.
        """
        self._spotlight = set(statuses)
        self._spotlight_title = str(title or "")
        self._due_only = False
        self.refresh()

    def show_follow_ups(self) -> None:
        """Genau die fälligen Nachfragen zeigen (Klick auf die Kachel)."""
        self._spotlight = {"gesendet", "info"}
        self._spotlight_title = "Nachfragen fällig"
        self._due_only = True
        self.refresh()

    def clear_spotlight(self) -> None:
        """Kachel-Auswahl aufheben; es gelten wieder die Häkchen."""
        self._spotlight = None
        self._spotlight_title = ""
        self._due_only = False
        self.refresh()

    def _on_filter_changed(self) -> None:
        """Der Nutzer setzt ein Häkchen selbst; die Kachel-Auswahl gilt nicht mehr."""
        self._spotlight = None
        self._spotlight_title = ""
        self._due_only = False
        self.refresh()

    def refresh(self) -> None:
        self.hint.setToolTip(application_legend())
        applications = self.window.store.list_applications()
        days = int(self.window.settings.number("automation.follow_up_days", 14) or 14)
        try:
            unseen = self.window.store.unseen_by_application()
            totals = self.window.store.reply_counts()
            unclassified = self.window.store.unclassified_by_application()
        except Exception:  # noqa: BLE001 - Anzeige darf nicht scheitern
            unseen, totals, unclassified = {}, {}, {}
        due_ids: set[int] | None = None
        if self._due_only:
            try:
                due = self.window.store.due_follow_ups(days)
                due_ids = {int(item["id"]) for item in due}
            except Exception:  # noqa: BLE001 - die Anzeige darf nicht scheitern
                due_ids = set()
        shown = 0
        for section in self.sections:
            wanted = set(section.selected_statuses())
            if self._spotlight is not None:
                # Nur die Stati der Kachel, unabhängig von den Häkchen.
                wanted = self._spotlight & set(section.statuses)
            rows = [
                application
                for application in applications
                if str(application.get("status") or "") in wanted
            ]
            if due_ids is not None:
                rows = [row for row in rows if int(row["id"]) in due_ids]
            section.fill(rows, unseen, totals, days, unclassified)
            shown += len(rows)
        if self._due_only:
            if shown:
                wort = "Nachfrage" if shown == 1 else "Nachfragen"
                self.hint.setText(f"{shown} {wort} fällig")
            else:
                self.hint.setText("Keine Nachfrage fällig")
        else:
            self.hint.setText(f"{shown} Bewerbungen")
        if self._spotlight is not None:
            label = self._spotlight_title or "Auswahl"
            self.chip.setText(f"Kachel: {label} ×")
            self.chip.setVisible(True)
        else:
            self.chip.setVisible(False)
        self._update_buttons()

    def _selected(self) -> dict[str, Any] | None:
        section = self._current
        if section is None:
            return None
        row = section.table.currentRow()
        rows = section.rows()
        if 0 <= row < len(rows):
            return rows[row]
        return None

    def _update_buttons(self) -> None:
        application = self._selected()
        advanced = application is not None
        self.letter_button.setEnabled(advanced)
        self.draft_button.setEnabled(
            bool(advanced and (application.get("web_link") or application.get("draft_id")))
        )
        self.sent_button.setEnabled(
            bool(advanced and application.get("status") == "entwurf")
        )
        self.follow_button.setEnabled(
            bool(
                advanced
                and application.get("status") in {"gesendet", "info"}
                and not application.get("follow_up_at")
            )
        )
        self.archive_button.setEnabled(
            bool(advanced and application.get("status") not in {"archiviert", "absage"})
        )
        # Der Entwurf fehlt im Mailkonto: die Bewerbung steht schon, also lässt
        # er sich hier nachholen, ohne eine zweite Bewerbung anzulegen.
        self.retry_button.setEnabled(
            bool(
                advanced
                and application.get("status") == "entwurf"
                and not application.get("draft_id")
            )
        )
        # Nächste Schritte brauchen eine Antwort mit Termin oder Unterlagen.
        self.next_steps_button.setEnabled(
            bool(
                advanced
                and self.window.store.replies_for(int(application["id"]))
            )
        )

    # ------------------------------------------------------------------
    def show_context_menu(
        self, section: ApplicationSection, position: Any
    ) -> None:
        """Rechtsklick-Menü einer Bewerbungszeile."""
        index = section.table.indexAt(position)
        if not index.isValid():
            return
        section.table.setCurrentCell(index.row(), TITLE_COLUMN)
        self._set_current(section)
        application = self._selected()
        if application is None:
            return
        menu = QMenu(self)
        delete = menu.addAction("Bewerbung löschen")
        delete.setToolTip(
            "Eintrag aus den Bewerbungen entfernen; die Stelle erscheint "
            "danach wieder in der Stellenliste."
        )
        chosen = menu.exec(section.table.viewport().mapToGlobal(position))
        if chosen is delete:
            self.delete_application(application)

    def delete_application(self, application: dict[str, Any]) -> None:
        """Bewerbung löschen und die Stelle wieder freigeben."""
        company = str(application.get("company") or "diese Firma")
        answer = QMessageBox.question(
            self,
            "Bewerbung löschen",
            f"Bewerbung bei {company} löschen?\n\n"
            "Der Eintrag verschwindet aus den Bewerbungen, und die Stelle "
            "steht wieder in der Stellenliste – Sie können sich erneut "
            "darauf bewerben.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        error = ""
        try:
            self.window.pipeline.delete_application(int(application["id"]))
        except Exception as exc:  # noqa: BLE001 - die Liste muss neu aufgebaut werden
            # Auch wenn das Loeschen scheitert, wird die Liste neu gelesen: eine
            # Zeile, die in der Ablage nicht mehr steht, verschwindet damit.
            error = str(exc) or type(exc).__name__
            log.warning("Bewerbung nicht gelöscht: %s", error)
        finally:
            self.refresh()
            self.window.refresh_all()
        if error:
            QMessageBox.warning(
                self,
                "Bewerbung löschen",
                f"Die Bewerbung bei {company} liess sich nicht löschen: {error}\n\n"
                "Die Liste wurde neu eingelesen.",
            )

    def open_row(self, section: ApplicationSection, row: int) -> None:
        """Doppelklick je Tabelle: eigene Mail, Antworten oder Absage."""
        section.table.setCurrentCell(row, TITLE_COLUMN)
        self._set_current(section)
        if section is self.sections[0]:
            self.show_letter()
        elif section is self.sections[1]:
            self.show_replies()
        else:
            self.show_replies(only_absage=True)

    def show_letter(self) -> None:
        application = self._selected()
        if application is None:
            return
        # Im Fenster steht der Brief; ältere Bewerbungen haben nur den Text.
        body = str(application.get("letter") or application.get("body") or "")
        text = (
            f"An: {application.get('company') or 'Firma'}\n"
            f"Betreff: {application.get('subject') or ''}\n\n"
            f"{body}"
        )
        if application.get("follow_up_subject"):
            text += "\n\n— Nachfrage —\n"
            if application.get("follow_up_sent_at"):
                text += (
                    "Verschickt am "
                    f"{format_date(application.get('follow_up_sent_at'))}\n"
                )
            text += (
                f"Betreff: {application.get('follow_up_subject')}\n\n"
                f"{application.get('follow_up_body') or ''}"
            )
        dialog = LetterDialog(
            self,
            str(application.get("subject") or "Anschreiben"),
            text,
            tracking=str(application.get("tracking") or ""),
        )
        dialog.exec()

    def show_replies(self, *, only_absage: bool = False) -> None:
        """Alle Antworten einer Bewerbung in einem Fenster zeigen."""
        application = self._selected()
        if application is None:
            return
        application_id = int(application["id"])
        replies = self.window.store.replies_for(application_id)
        if only_absage:
            rejections = [r for r in replies if str(r.get("kind") or "") == "absage"]
            replies = rejections or replies
        if not replies:
            QMessageBox.information(
                self,
                "Absage" if only_absage else "Antworten",
                "Für diese Bewerbung ist noch keine Antwort gespeichert.",
            )
            return
        blocks: list[tuple[str, str]] = []
        for reply in replies:
            header = " · ".join(
                part
                for part in (
                    format_date(reply.get("received_at")),
                    str(reply.get("sender") or ""),
                    str(reply.get("subject") or ""),
                    STATUS_LABELS.get(str(reply.get("kind") or ""), ""),
                )
                if part
            )
            body = str(reply.get("body") or reply.get("snippet") or "")
            blocks.append((header, body))
        title = f"{'Absage' if only_absage else 'Antworten'} – {application.get('company') or 'Firma'}"
        classified = False

        def classify(kind: str) -> None:
            nonlocal classified
            self.window.pipeline.set_reply_kind(application_id, kind)
            classified = True

        dialog = MailDialog(
            self,
            title,
            blocks,
            on_classify=classify,
            current_kind=str(replies[-1].get("kind") or ""),
        )
        # Geoeffnet heisst angeschaut: der Umschlag hoert sofort auf zu blinken.
        self.window.store.mark_replies_seen(application_id)
        self.refresh()
        self.window.overview.refresh()
        dialog.exec()
        if classified:
            # Status, Stelle und Farbe koennen sich geaendert haben.
            self.window.refresh_all()

    def show_next_steps(self) -> None:
        """Angaben aus der Einladung prüfen und übernehmen."""
        application = self._selected()
        if application is None:
            return
        application_id = int(application["id"])
        replies = self.window.store.replies_for(application_id)
        if not replies:
            QMessageBox.information(
                self,
                "Nächste Schritte",
                "Für diese Bewerbung ist noch keine Antwort gespeichert.",
            )
            return
        steps = next_steps_from_replies(replies)
        existing = self.window.store.appointments_for(application_id)
        dialog = NextStepsDialog(self, application, steps, existing)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        deadline = find_date(values["deadline"]) or values["deadline"].strip()
        fields = {
            "start_at": values["start_at"],
            "location": values["location"],
            "contact": values["contact"],
            "documents": json.dumps(values["documents"], ensure_ascii=False),
            "deadline": deadline,
            "confirmed": 1,
        }
        if values["save_event"]:
            if existing:
                self.window.store.update_appointment(
                    int(existing[-1]["id"]), **fields
                )
            else:
                self.window.store.add_appointment(
                    application_id,
                    str(application.get("job_id") or ""),
                    source="antwort",
                    note=values["video_url"],
                    **fields,
                )
            self.window.store.log(
                "termin",
                f"Termin bestätigt: {application.get('company') or 'Firma'} – "
                f"{values['start_at'] or 'ohne Uhrzeit'}",
            )
        if values["calendar"]:
            if not values["start_at"]:
                QMessageBox.warning(
                    self,
                    "Kalender",
                    "Ohne Termin lässt sich keine Kalenderdatei schreiben.",
                )
            else:
                try:
                    path = write_calendar(application, values)
                except OSError as exc:
                    QMessageBox.warning(
                        self, "Kalender", f"Datei nicht schreibbar: {exc}"
                    )
                else:
                    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
                    self.window.statusBar().showMessage(
                        f"Kalenderdatei gespeichert: {path}", 8000
                    )
        self.refresh()
        self.window.refresh_all()

    def open_draft(self) -> None:
        application = self._selected()
        if application is None:
            return
        link = str(application.get("web_link") or application.get("follow_up_web_link") or "")
        if link:
            self.window.open_url(link)
            return
        QMessageBox.information(
            self,
            "Entwurf",
            "Für diesen Entwurf gibt es keinen Link. Der Text steht unter "
            "„Anschreiben anzeigen“ und lässt sich von dort kopieren.",
        )

    def mark_sent(self) -> None:
        application = self._selected()
        if application is None:
            return
        self.window.store.update_application(
            int(application["id"]), status="gesendet", sent_at=now_iso()
        )
        self.window.store.update_job(
            str(application.get("job_id") or ""), status="beworben"
        )
        self.window.store.log(
            "versand",
            f"Von Hand als gesendet markiert: {application.get('company') or ''}",
        )
        self.refresh()
        self.window.refresh_all()

    def follow_up(self) -> None:
        application = self._selected()
        if application is None:
            return
        self.window.prepare_follow_up(int(application["id"]))

    def retry_draft(self) -> None:
        """Entwurf im Mailkonto erneut anlegen lassen."""
        application = self._selected()
        if application is None:
            return
        self.window.retry_draft(int(application["id"]))

    def archive(self) -> None:
        application = self._selected()
        if application is None:
            return
        answer = QMessageBox.question(
            self,
            "Bewerbung archivieren",
            "Diese Bewerbung aus der aktiven Liste nehmen?",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.window.store.update_application(
            int(application["id"]), status="archiviert", archived_at=now_iso()
        )
        self.window.store.update_job(
            str(application.get("job_id") or ""), status="archiviert"
        )
        self.window.store.log(
            "archiv", f"Archiviert: {application.get('company') or ''}"
        )
        self.refresh()
        self.window.refresh_all()


class MailDialog(QDialog):
    """Antworten einer Bewerbung – alle in einem Fenster."""

    def __init__(
        self,
        parent: QWidget,
        title: str,
        blocks: list[tuple[str, str]],
        *,
        on_classify: Any = None,
        current_kind: str = "",
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(760, 600)
        self._on_classify = on_classify
        layout = QVBoxLayout(self)
        parts: list[str] = []
        for index, (header, body) in enumerate(blocks):
            if index:
                parts.append("─" * 60)
            parts.append(header)
            parts.append("")
            parts.append(body.strip() or "(kein Text gespeichert)")
            parts.append("")
        text = "\n".join(parts).strip()
        view = QPlainTextEdit()
        view.setPlainText(text)
        view.setReadOnly(True)
        view.setToolTip("Antwort der Firma; mit „Kopieren“ in die Zwischenablage.")
        layout.addWidget(view, 1)
        if self._on_classify is not None:
            # Ohne klare Erkennung bleibt die Antwort offen; hier entscheidet
            # der Benutzer, was sie ist - der Status zieht mit.
            classify = QHBoxLayout()
            classify.setSpacing(6)
            hint = QLabel("Antwort einteilen:")
            hint.setObjectName("Hint")
            classify.addWidget(hint)
            for key, label in REPLY_KINDS:
                button = QPushButton(label)
                button.setToolTip(
                    f"Diese Antwort als {label} einteilen – der Status der "
                    "Bewerbung wird übernommen."
                )
                if key == current_kind:
                    button.setObjectName("Primary")
                button.clicked.connect(
                    lambda _checked=False, kind=key: self._classify(kind)
                )
                classify.addWidget(button)
            classify.addStretch(1)
            layout.addLayout(classify)
        buttons = QHBoxLayout()
        copy = QPushButton("Kopieren")
        copy.setObjectName("Primary")
        copy.clicked.connect(lambda: self._copy(text))
        close = QPushButton("Schließen")
        close.clicked.connect(self.accept)
        buttons.addStretch(1)
        buttons.addWidget(copy)
        buttons.addWidget(close)
        layout.addLayout(buttons)

    def _copy(self, text: str) -> None:
        from PySide6.QtWidgets import QApplication

        QApplication.clipboard().setText(text)

    def _classify(self, kind: str) -> None:
        if self._on_classify is None:
            return
        self._on_classify(kind)
        self.accept()


class LetterDialog(QDialog):
    def __init__(
        self,
        parent: QWidget,
        title: str,
        text: str,
        *,
        tracking: str = "",
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(680, 560)
        layout = QVBoxLayout(self)
        if tracking:
            # Zum Nachschauen: mit dieser Kennung wird eine Antwort zugeordnet.
            code = QLabel(f"Kennung dieser Bewerbung: {tracking}")
            code.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            code.setStyleSheet(
                "background:#252b36; border:1px solid #4f5a6b; border-radius:6px;"
                "padding:6px; letter-spacing:1px;"
            )
            code.setToolTip(
                "Diese Kennung reist unsichtbar in der Mail mit; Antworten werden "
                "darüber zugeordnet. Text markieren und kopieren genügt."
            )
            layout.addWidget(code)
        view = QPlainTextEdit()
        view.setPlainText(text)
        view.setReadOnly(True)
        layout.addWidget(view, 1)
        buttons = QHBoxLayout()
        copy = QPushButton("Kopieren")
        copy.setObjectName("Primary")
        copy.clicked.connect(lambda: self._copy(text))
        close = QPushButton("Schließen")
        close.clicked.connect(self.accept)
        buttons.addStretch(1)
        buttons.addWidget(copy)
        buttons.addWidget(close)
        layout.addLayout(buttons)

    def _copy(self, text: str) -> None:
        from PySide6.QtWidgets import QApplication

        QApplication.clipboard().setText(text)
