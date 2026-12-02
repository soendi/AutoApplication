"""Uebersicht: Kennzahlen, naechster Lauf und letzte Ereignisse."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.pipeline import next_run_at
from ..core.text import format_date

# Kennzahl, Beschriftung und Zielansicht
CARDS = (
    ("neu", "Neue Stellen", "jobs"),
    ("passend", "Passende Stellen", "jobs"),
    ("entwurf", "Entwürfe", "applications"),
    ("wartet", "Wartet auf Antwort", "applications"),
    ("antwort", "Ungelesene Antworten", "applications"),
)


class ClickableCard(QFrame):
    """Kennzahl-Kachel, die per Klick in die passende Ansicht wechselt."""

    clicked = Signal()

    def __init__(self, title: str) -> None:
        super().__init__()
        self.setObjectName("Card")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f"Zur Ansicht „{title}“ wechseln")

    def mouseReleaseEvent(self, event: Any) -> None:  # noqa: N802 - Qt-Namensschema
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class OverviewPage(QWidget):
    def __init__(self, window: Any) -> None:
        super().__init__()
        self.window = window
        self.values: dict[str, QLabel] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(14)

        title = QLabel("Übersicht")
        title.setObjectName("CardTitle")
        layout.addWidget(title)

        cards = QHBoxLayout()
        cards.setSpacing(10)
        for key, label, page in CARDS:
            frame = ClickableCard(label)
            if key == "neu":
                # Die Zahl zeigt den jüngsten Zugang; der Klick öffnet genau
                # diese Stellen ohne die beiden Ausblendungen.
                frame.clicked.connect(self.window.show_new_jobs)
            else:
                frame.clicked.connect(
                    lambda target=page: self.window.show_page(target)
                )
            inner = QVBoxLayout(frame)
            inner.setContentsMargins(14, 12, 14, 12)
            inner.setSpacing(2)
            number = QLabel("0")
            number.setObjectName("CardNumber")
            caption = QLabel(label)
            caption.setObjectName("Hint")
            inner.addWidget(number)
            inner.addWidget(caption)
            self.values[key] = number
            cards.addWidget(frame, 1)
        layout.addLayout(cards)

        self.next_label = QLabel("")
        self.next_label.setObjectName("Hint")
        layout.addWidget(self.next_label)

        events_title = QLabel("Letzte Ereignisse")
        events_title.setObjectName("SectionLabel")
        layout.addWidget(events_title)

        self.events = QListWidget()
        self.events.setAlternatingRowColors(False)
        layout.addWidget(self.events, 1)

    # ------------------------------------------------------------------
    def refresh(self) -> None:
        store = self.window.store
        jobs = store.job_counts()
        applications = store.application_counts()
        waiting = (
            applications.get("gesendet", 0)
            + applications.get("nachgefasst", 0)
            + applications.get("info", 0)
        )
        # Nur ungelesene Antworten zaehlen - gelesene fallen aus der Zahl.
        unread = store.unseen_total()
        # «Neue Stellen» meint die beim letzten Lauf gefundenen Anzeigen -
        # der Status «neu» ist nach der Auswertung meist schon weiter.
        self.values["neu"].setText(str(store.newest_job_count()))
        self.values["passend"].setText(str(jobs.get("passend", 0)))
        self.values["entwurf"].setText(str(applications.get("entwurf", 0)))
        self.values["wartet"].setText(str(waiting))
        self.values["antwort"].setText(str(unread))

        daily = self.window.settings.text("automation.daily_time", "07:30")
        upcoming = next_run_at(daily)
        last = self.window.store.meta_get("letzter_lauf", "")
        parts = []
        if not self.window.settings.flag("search.api_enabled", False):
            parts.append("Stellen-API ausgeschaltet (Einstellungen > Suche)")
        if upcoming:
            parts.append(
                f"Nächster automatischer Lauf: {upcoming.strftime('%d.%m.%Y %H:%M')}"
            )
        if last:
            parts.append(f"Letzte Suche: {format_date(last)}")
        self.next_label.setText(" · ".join(parts))

        self.events.clear()
        for event in store.events(20):
            kind = str(event.get("kind") or "").strip()
            message = str(event.get("message") or "").strip()
            stamp = str(event.get("at") or "")[11:16]
            prefix = f"{format_date(str(event.get('at') or ''))} {stamp}".strip()
            item = f"{prefix}  {message}"
            if kind in {"fehler", "hinweis"}:
                item = f"⚠ {item}"
            self.events.addItem(item)
