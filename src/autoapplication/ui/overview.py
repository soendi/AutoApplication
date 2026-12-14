"""Uebersicht: Kennzahlen, naechster Lauf und letzte Ereignisse."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QPropertyAnimation,
    QTimer,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QLabel,
    QListWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.pipeline import next_hour_at, next_run_at
from ..core.text import format_date, format_datetime
from .jobs import passende_jobs

# Ab dieser Breite bleibt eine Kachel lesbar; darunter bricht die Reihe um.
CARD_MIN_WIDTH = 150
CARD_SPACING = 10

# Kennzahl, Beschriftung und Zielansicht
CARDS = (
    ("neu", "Neue Stellen", "jobs"),
    ("passend", "Passende Stellen", "jobs"),
    ("nachfrage", "Nachfragen fällig", "applications"),
    ("entwurf", "Entwürfe", "applications"),
    ("wartet", "Wartet auf Antwort", "applications"),
    ("einladung", "Einladungen", "applications"),
    ("zusage", "Zusagen", "applications"),
    ("antwort", "Ungelesene Antworten", "applications"),
)

# Eingefärbte Kacheln, sobald etwas zu tun ist: Neues hellgrün, Passendes
# hellblau, Entwürfe hellgrau, Wartendes hellgelb, Einladungen helltürkis,
# Zusagen hellviolett, ungelesene Antworten hellrot. Der Text wird dunkel,
# damit er auf der hellen Fläche lesbar bleibt.
CARD_FILLS = {
    "neu": ("#c8e9d2", "#8dcfa4", "#10261a"),
    "passend": ("#cfdffb", "#93b9ec", "#0e2140"),
    "nachfrage": ("#f7dfec", "#d9a6c8", "#3d122c"),
    "entwurf": ("#e6e6e6", "#bfbfbf", "#1f1f1f"),
    "wartet": ("#fbeec2", "#e8cf7d", "#3d3200"),
    "einladung": ("#c6ecec", "#83d3d3", "#0d3030"),
    "zusage": ("#e2dcf8", "#b2a3e8", "#231a45"),
    "antwort": ("#fadcdc", "#e9a8a8", "#4a1616"),
}

# Ungelesene Antworten atmen zwischen dem hellen Rot und einem kräftigeren Ton.
PULSE_FILLS = {
    "antwort": ("#f3bcbc", "#dd8a8a"),
}


def run_report_parts(report: dict[str, Any]) -> list[str]:
    """Zahlen des letzten Laufs als kurze Stuecke; Nullen fallen weg."""
    if not report:
        return []
    parts: list[str] = []
    for key, label in (
        ("found", "gefunden"),
        ("new", "neu"),
        ("matched", "passend"),
        ("not_matching", "nicht passend"),
        ("duplicates", "doppelt"),
    ):
        try:
            number = int(report.get(key) or 0)
        except (TypeError, ValueError):
            continue
        if number:
            parts.append(f"{number} {label}")
    try:
        errors = len(report.get("errors") or [])
    except TypeError:
        errors = 0
    if errors:
        parts.append(f"{errors} Fehler")
    return parts


def run_report_time(report: dict[str, Any]) -> str:
    """Uhrzeit des Laufs aus dem ISO-Zeitpunkt, sofern vorhanden."""
    at = str(report.get("at") or "")
    if len(at) >= 16 and at[10] == "T":
        return at[11:16]
    return ""


def _blend(first: str, second: str, share: float) -> str:
    """Zwei Farbtöne mischen: share 0 gibt den ersten, 1 den zweiten Ton."""
    start, end = QColor(first), QColor(second)
    share = min(1.0, max(0.0, share))
    return QColor(
        round(start.red() + (end.red() - start.red()) * share),
        round(start.green() + (end.green() - start.green()) * share),
        round(start.blue() + (end.blue() - start.blue()) * share),
    ).name()


class ClickableCard(QFrame):
    """Kennzahl-Kachel, die per Klick in die passende Ansicht wechselt."""

    clicked = Signal()

    def __init__(self, title: str) -> None:
        super().__init__()
        self.setObjectName("Card")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f"Zur Ansicht „{title}“ wechseln")
        self._fill: tuple[str, str, str] | None = None
        self._pulse_fill: tuple[str, str] | None = None
        self._pulse = 0.0

    def mouseReleaseEvent(self, event: Any) -> None:  # noqa: N802 - Qt-Namensschema
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def set_fill(
        self,
        fill: tuple[str, str, str] | None,
        pulse_fill: tuple[str, str] | None = None,
    ) -> None:
        """Kachel einfärben; pulse_fill lässt sie zwischen zwei Tönen atmen."""
        self._fill = fill
        self._pulse_fill = pulse_fill
        self._pulse = 0.0
        self._paint_fill()

    def set_pulse(self, value: float) -> None:
        self._pulse = min(1.0, max(0.0, value))
        self._paint_fill()

    # Eigenschaft fuer die Animation: 0 ist der ruhige, 1 der kräftige Ton.
    def _get_pulse(self) -> float:
        return self._pulse

    pulse = Property(float, _get_pulse, set_pulse)

    def _paint_fill(self) -> None:
        if self._fill is None:
            self.setStyleSheet("")
            return
        background, border, text = self._fill
        if self._pulse_fill is not None and self._pulse > 0.0:
            warm_background, warm_border = self._pulse_fill
            background = _blend(background, warm_background, self._pulse)
            border = _blend(border, warm_border, self._pulse)
        self.setStyleSheet(
            "QFrame#Card { background: %s; border: 1px solid %s;"
            " border-radius: 10px; }"
            " QLabel { background: transparent; color: %s; }"
            % (background, border, text)
        )


class CardGrid(QWidget):
    """Kacheln der Uebersicht, die bei wenig Platz umbrechen.

    Eine Reihe bei viel Platz, sonst vier, zwei oder eine Kachel je Reihe -
    immer so viele Spalten, dass jede Kachel ``CARD_MIN_WIDTH`` behaelt und
    keine Beschriftung abgeschnitten wird.
    """

    def __init__(self) -> None:
        super().__init__()
        self._frames: list[QWidget] = []
        self._columns = 0
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(CARD_SPACING)

    def add_card(self, frame: QWidget) -> None:
        if frame.minimumWidth() < CARD_MIN_WIDTH:
            frame.setMinimumWidth(CARD_MIN_WIDTH)
        self._frames.append(frame)
        index = len(self._frames) - 1
        if self._columns <= 0 or self.columns_for(self.width()) != self._columns:
            self._reflow(self.width())
        else:
            # Gleiche Spaltenzahl wie zuvor: die neue Kachel direkt einsetzen.
            self.grid.addWidget(
                frame, index // self._columns, index % self._columns
            )

    def resizeEvent(self, event: Any) -> None:  # noqa: N802 - Qt-Namensschema
        super().resizeEvent(event)
        self._reflow(event.size().width())

    def min_card_width(self) -> int:
        """Breite, die auch die breiteste Beschriftung braucht."""
        return max(
            [CARD_MIN_WIDTH] + [frame.minimumWidth() for frame in self._frames]
        )

    def columns_for(self, width: int) -> int:
        """Spaltenzahl fuer diese Breite - nie unter der Mindestbreite."""
        count = len(self._frames)
        if count <= 1:
            return 1
        minimum = self.min_card_width()
        fit = max(
            1,
            (max(width, 0) + CARD_SPACING) // (minimum + CARD_SPACING),
        )
        for candidate in (count, 4, 2, 1):
            if candidate <= fit:
                return candidate
        return 1

    def _reflow(self, width: int) -> None:
        columns = self.columns_for(width)
        if columns == self._columns:
            return
        self._columns = columns
        for frame in self._frames:
            self.grid.removeWidget(frame)
        for index, frame in enumerate(self._frames):
            self.grid.addWidget(frame, index // columns, index % columns)
        for column in range(len(self._frames)):
            self.grid.setColumnStretch(column, 1 if column < columns else 0)


class OverviewPage(QWidget):
    def __init__(self, window: Any) -> None:
        super().__init__()
        self.window = window
        self.values: dict[str, QLabel] = {}
        self.captions: dict[str, QLabel] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(14)

        title = QLabel("Übersicht")
        title.setObjectName("CardTitle")
        layout.addWidget(title)

        self.card_grid = CardGrid()
        self.frames: dict[str, ClickableCard] = {}
        self._pulsing = False
        for key, label, page in CARDS:
            frame = ClickableCard(label)
            if key == "neu":
                # Die Zahl zeigt den jüngsten Zugang; der Klick öffnet genau
                # diese Stellen ohne die beiden Ausblendungen.
                frame.clicked.connect(
                    lambda: self._open_card(
                        "neu",
                        "jobs",
                        self.window.show_new_jobs,
                        self.window.jobs.clear_filters,
                    )
                )
            elif key == "passend":
                # Gleiche Stelle, Filter «Passend», ohne die Ausblendungen.
                frame.clicked.connect(
                    lambda: self._open_card(
                        "passend",
                        "jobs",
                        self.window.show_passend_jobs,
                        self.window.jobs.clear_filters,
                    )
                )
            elif key == "nachfrage":
                # Nur die fälligen Nachfragen: die Zahl der Kachel ist die Liste.
                frame.clicked.connect(
                    lambda: self._open_card(
                        "nachfrage",
                        "applications",
                        self.window.show_follow_ups,
                        self.window.applications.clear_spotlight,
                    )
                )
            elif key == "entwurf":
                # Nur die Entwürfe: die Zahl der Kachel ist die Liste.
                frame.clicked.connect(
                    lambda: self._open_card(
                        "entwurf",
                        "applications",
                        self.window.show_draft_applications,
                        self.window.applications.clear_spotlight,
                    )
                )
            elif key == "wartet":
                # Nur, was auf Antwort wartet - gleiche Stati wie die Zahl.
                frame.clicked.connect(
                    lambda: self._open_card(
                        "wartet",
                        "applications",
                        self.window.show_waiting_applications,
                        self.window.applications.clear_spotlight,
                    )
                )
            else:
                frame.clicked.connect(
                    lambda target=page: self.window.show_page(target)
                )
            self.frames[key] = frame
            inner = QVBoxLayout(frame)
            inner.setContentsMargins(14, 12, 14, 12)
            inner.setSpacing(2)
            number = QLabel("0")
            number.setObjectName("CardNumber")
            caption = QLabel(label)
            caption.setObjectName("Hint")
            # Keine Kachel schmaler als ihre eigene Beschriftung, damit nichts
            # abgeschnitten wird - 28 px fuer den Innenabstand links und rechts.
            frame.setMinimumWidth(
                max(CARD_MIN_WIDTH, caption.sizeHint().width() + 28)
            )
            inner.addWidget(number)
            inner.addWidget(caption)
            self.values[key] = number
            self.captions[key] = caption
            self.card_grid.add_card(frame)
        layout.addWidget(self.card_grid)

        # Solange ungelesene Antworten da sind, atmet die Kachel hellrot.
        self.pulse = QPropertyAnimation(self.frames["antwort"], b"pulse", self)
        self.pulse.setDuration(1600)
        self.pulse.setLoopCount(-1)
        self.pulse.setEasingCurve(QEasingCurve.Type.InOutSine)
        self.pulse.setKeyValueAt(0.0, 0.0)
        self.pulse.setKeyValueAt(0.5, 1.0)
        self.pulse.setKeyValueAt(1.0, 0.0)

        # Läuft eine Suche, zählen die Kacheln im kurzen Takt nach: die Zahl
        # «Neue Stellen» wächst mit jedem Fund, nicht erst am Ende des Laufs.
        self._live_timer = QTimer(self)
        self._live_timer.setInterval(1200)
        self._live_timer.timeout.connect(self._tick_live)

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
    def _open_card(self, key: str, page: str, show: Any, clear: Any) -> None:
        """Klick auf eine Kachel, deren Zahl einen Filter meint.

        Steht auf der Kachel eine 0, gibt es nichts zu filtern: die Zielseite
        öffnet sich ohne Filter und eine frühere Kachel-Auswahl fällt weg.
        Erst ab 1 zeigt der Klick genau die Zeilen der Kachel.
        """
        if self.values[key].text().strip() in {"", "0"}:
            clear()
            self.window.show_page(page)
            return
        show()

    def _fill_card(self, key: str, count: int) -> None:
        """Kachel hervorheben, solange es etwas anzuzeigen gibt."""
        frame = self.frames.get(key)
        fill = CARD_FILLS.get(key)
        if frame is None:
            return
        if count <= 0 or fill is None:
            frame.set_fill(None)
            return
        frame.set_fill(fill, PULSE_FILLS.get(key))

    # ------------------------------------------------------------------
    def watch_run(self) -> None:
        """Zahlen der Kacheln beobachten, solange ein Suchlauf läuft."""
        if not self._live_timer.isActive():
            self._live_timer.start()

    def _run_active(self) -> bool:
        """Läuft gerade eine Suche - von Hand oder als Tageslauf?"""
        return bool(
            getattr(self.window, "_search_running", False)
            or getattr(self.window, "_daily_running", False)
        )

    def _tick_live(self) -> None:
        """Während des Laufs die Zahlen nachziehen; danach einmal ganz."""
        if not self._run_active():
            self._live_timer.stop()
            self.refresh()
            return
        try:
            self._fill_counts()
        except Exception:  # noqa: BLE001 - die nächste Runde zählt neu
            return

    def _fill_counts(self) -> None:
        """Zahlen und Farben der Kacheln setzen."""
        store = self.window.store
        applications = store.application_counts()
        waiting = (
            applications.get("gesendet", 0)
            + applications.get("nachgefasst", 0)
            + applications.get("info", 0)
        )
        # Nur ungelesene Antworten zaehlen - gelesene fallen aus der Zahl.
        unread = store.unseen_total()
        # «Neue Stellen» meint die heute neu dazugekommenen, noch offenen
        # Anzeigen - über alle Läufe des Tages, egal ob «passend» oder «ohne
        # Passung». Wird eine davon beworben, ignoriert oder archiviert,
        # schrumpft die Zahl; sie steht dann nur noch unter «Alle» und in
        # ihrer eigenen Ansicht.
        newest = store.newest_job_count()
        # «Passend» folgt der Trefferquote - dieselbe Regel wie die Liste unter
        # dem Filter «Passend»; der gespeicherte Status allein zählt nicht.
        passend = len(passende_jobs(store.list_jobs(), self.window.settings))
        # «Nachfragen fällig» zählt dieselben Bewerbungen, die der Punkt in
        # «Bewerbungen» zeigt: Frist ab Versand bzw. ab der letzten Antwort.
        days = int(
            self.window.settings.number("automation.follow_up_days", 14) or 14
        )
        due = len(store.due_follow_ups(days))
        self.values["neu"].setText(str(newest))
        self.values["nachfrage"].setText(str(due))
        self.values["passend"].setText(str(passend))
        self.values["entwurf"].setText(str(applications.get("entwurf", 0)))
        self.values["wartet"].setText(str(waiting))
        # Nur Antworten, die als Einladung oder Zusage eingeordnet wurden.
        einladungen = applications.get("einladung", 0)
        zusagen = applications.get("zusage", 0)
        self.values["einladung"].setText(str(einladungen))
        self.values["zusage"].setText(str(zusagen))
        self.values["antwort"].setText(str(unread))
        self._fill_card("neu", newest)
        self._fill_card("passend", passend)
        self._fill_card("nachfrage", due)
        self._fill_card("entwurf", int(applications.get("entwurf", 0)))
        self._fill_card("wartet", waiting)
        self._fill_card("einladung", int(einladungen))
        self._fill_card("zusage", int(zusagen))
        self._fill_card("antwort", unread)
        if unread > 0 and not self._pulsing:
            self._pulsing = True
            self.pulse.start()
        elif unread <= 0 and self._pulsing:
            self._pulsing = False
            self.pulse.stop()

    # ------------------------------------------------------------------
    def refresh(self) -> None:
        self._fill_counts()
        store = self.window.store
        if self.window.settings.flag("automation.hourly", False):
            upcoming = next_hour_at()
        else:
            daily = self.window.settings.text("automation.daily_time", "07:30")
            upcoming = next_run_at(daily)
        last = self.window.store.meta_get("letzter_lauf", "")
        report = self.window.store.run_report()
        parts = []
        if not self.window.settings.flag("search.api_enabled", False):
            parts.append("Stellen-API ausgeschaltet (Einstellungen > Suche)")
        if upcoming:
            parts.append(
                f"Nächster automatischer Lauf: {upcoming.strftime('%d.%m.%Y %H:%M')}"
            )
        # Der nächste bestätigte Gesprächstermin – aus einer Einladung
        # übernommen, nicht automatisch eingetragen.
        appointments = store.upcoming_appointments(1)
        if appointments:
            appointment = appointments[0]
            start = str(appointment.get("start_at") or "")
            try:
                when = datetime.fromisoformat(start).strftime("%d.%m.%Y %H:%M")
            except ValueError:
                when = format_datetime(start)
            parts.append(
                f"Nächster Termin: {when} – {appointment.get('company') or 'Firma'}"
            )
        if last:
            stamp = format_date(last)
            clock = run_report_time(report)
            if clock:
                stamp = f"{stamp} {clock}"
            parts.append(f"Letzte Suche: {stamp}")
            parts.extend(run_report_parts(report))
        self.next_label.setText(" · ".join(parts))

        self.events.clear()
        for event in store.events(20):
            kind = str(event.get("kind") or "").strip()
            message = str(event.get("message") or "").strip()
            # Datum und Uhrzeit stehen vor dem Ereignis: wann es passiert ist.
            prefix = format_datetime(str(event.get("at") or ""))
            item = f"{prefix}  {message}".strip()
            if kind in {"fehler", "hinweis"}:
                item = f"⚠ {item}"
            self.events.addItem(item)
