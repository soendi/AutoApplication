"""Hauptfenster von AutoApplication."""

from __future__ import annotations

import logging
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QEvent, QRect, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSystemTrayIcon,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, APP_TAGLINE, APP_VERSION
from ..core import updater
from ..core.config import Settings, database_path
from ..core.pipeline import Pipeline, hourly_due, local_day
from ..core.store import Store
from ..core.text import format_date, now_iso
from .applications import ApplicationsPage
from .branding import app_icon, logo_pixmap
from .dialogs import (
    ContactChoiceDialog,
    ContactDialog,
    DraftPreviewDialog,
    SearchProgressDialog,
)
from .jobs import JobsPage
from .log_page import LogPage
from .overview import OverviewPage
from .settings_page import SettingsPage
from .statistics import StatisticsPage
from .templates_page import TemplatesPage
from .workers import Task, wait_for_tasks

log = logging.getLogger(__name__)


# Abstand der stillen Postfach-Prüfung im Hintergrund.
MAIL_CHECK_MINUTES = 5

# Im Leerlauf prueft die Software jede Minute eine faellige Adresse per OSM.
OSM_IDLE_INTERVAL_MS = 60_000

# Nach einem Klick auf «Nach Updates suchen» bleibt der Knopf zehn Sekunden
# passiv und pulsiert dabei orange: man sieht, dass etwas läuft, und ein
# zweiter Klick startet nichts doppelt.
UPDATE_LOCK_MS = 10_000
UPDATE_PULSE_MS = 450
UPDATE_PULSE_COLORS = ("#c46a00", "#ff9a2e")

# Grösse, Position und Zustand des Fensters sowie der zuletzt gewählte
# Reiter. Beim Start werden sie wiederhergestellt - auch nach einem Update,
# weil sie in den Einstellungen und nicht im Fenstersystem liegen.
WINDOW_STATE_KEY = "ansicht.fenster"
TAB_STATE_KEY = "ansicht.reiter"
# Kleinste sinnvolle Fenstergrösse beim Wiederherstellen.
MIN_WINDOW_WIDTH = 800
MIN_WINDOW_HEIGHT = 520

# Entwickleroptionen: fünf Klicks auf das Logo, ein Klick zählt nur, wenn er
# innerhalb dieser Pause auf den vorigen folgt.
DEV_MODE_KEY = "entwickler.aktiv"
LOGO_TAPS = 5
LOGO_TAP_WINDOW_MS = 1500


class LogoTapLabel(QLabel):
    """Logo im Kopf; jeder Linksklick meldet sich beim Fenster."""

    clicked = Signal()

    def mousePressEvent(self, event: Any) -> None:  # noqa: N802 - Qt-Name
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


def mail_countdown_text(upcoming: datetime, now: datetime | None = None) -> str:
    """Kurztext fuer die Statusleiste: wie lange bis zum Postfach-Abruf."""
    seconds = int((upcoming - (now or datetime.now())).total_seconds())
    if seconds < 60:
        return "Postfach-Abruf in Kürze"
    minutes = seconds // 60
    if minutes < 60:
        return f"Postfach-Abruf in {minutes} Min."
    hours, rest = divmod(minutes, 60)
    if hours < 24:
        return f"Postfach-Abruf in {hours} Std. {rest:02d} Min."
    days, hours = divmod(hours, 24)
    return f"Postfach-Abruf in {days} Tg. {hours:02d} Std."


class MainWindow(QMainWindow):
    # Hinweise kommen aus Hintergrundaufgaben. Qt darf die Oberflaeche nur im
    # Hauptthread anfassen; das Signal bringt sie dorthin.
    notice = Signal(str, str)

    def __init__(
        self,
        settings: Settings | None = None,
        store: Store | None = None,
        pipeline: Pipeline | None = None,
    ) -> None:
        super().__init__()
        self.notice.connect(self._show_notice)
        self.settings = settings or Settings().load()
        self.store = store or Store(database_path())
        self.pipeline = pipeline or Pipeline(
            self.settings, self.store, notifier=self.notify
        )
        self._tasks: set[Task] = set()
        self._daily_running = False
        self._update_running = False
        self._mail_running = False
        self._expiry_running = False
        self._osm_idle_running = False
        # Puls und Sperre des Update-Knopfs; der Timer laeuft nur nach einem
        # Klick von Hand.
        self._update_pulse_step = 0
        self._update_original_style: str | None = None
        self._update_pulse_timer = QTimer(self)
        self._update_pulse_timer.setInterval(UPDATE_PULSE_MS)
        self._update_pulse_timer.timeout.connect(self._pulse_update_button)
        self._update_lock_timer = QTimer(self)
        self._update_lock_timer.setSingleShot(True)
        self._update_lock_timer.timeout.connect(self._release_update_button)
        # Zähler für die fünf Klicks auf das Logo; die Pause setzt ihn zurück.
        self._logo_taps = 0
        self._logo_tap_timer = QTimer(self)
        self._logo_tap_timer.setSingleShot(True)
        self._logo_tap_timer.setInterval(LOGO_TAP_WINDOW_MS)
        self._logo_tap_timer.timeout.connect(self._reset_logo_taps)

        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.setWindowIcon(app_icon())
        self.resize(1180, 760)
        self._restore_window_state()
        self._build_header()
        self._build_tabs()
        self._build_menu()
        self.statusBar().showMessage("Bereit.")
        self._build_mail_timer()
        self._setup_tray()
        self._start_timer()
        self.refresh_all()
        # Texterkennung erst nach dem Fensterstart prüfen: die Windows-OCR
        # kann auf Rechnern ohne passende Sprache lange blockieren.
        QTimer.singleShot(0, self._probe_ocr)

    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # Fensterzustand: Grösse, Position und Reiter über die Starts hinweg.
    def _restore_window_state(self) -> None:
        """Gespeicherte Grösse, Position und «maximiert» wieder einsetzen.

        Werte ausserhalb des Bildschirms werden nicht übernommen; das Fenster
        erscheint dann mittig. Ohne gespeicherten Zustand bleibt es bei der
        Standardgrösse.
        """
        state = self.settings.get(WINDOW_STATE_KEY, {})
        if not isinstance(state, dict) or not state:
            return
        screen = QApplication.primaryScreen()
        area = screen.availableGeometry() if screen is not None else None
        width = self._window_number(state.get("width"))
        height = self._window_number(state.get("height"))
        if area is not None and width and height:
            self.resize(
                min(max(width, MIN_WINDOW_WIDTH), area.width()),
                min(max(height, MIN_WINDOW_HEIGHT), area.height()),
            )
        elif width and height:
            self.resize(max(width, MIN_WINDOW_WIDTH), max(height, MIN_WINDOW_HEIGHT))
        x = self._window_number(state.get("x"), allow_zero=True)
        y = self._window_number(state.get("y"), allow_zero=True)
        if x is not None and y is not None:
            target = QRect(x, y, self.width(), self.height())
            if area is None or area.intersects(target):
                self.move(x, y)
            elif area is not None:
                # Ausserhalb des Bildschirms (etwa nach einem Monitorwechsel):
                # mittig platzieren statt unerreichbar zu öffnen.
                self.move(
                    area.x() + max(0, (area.width() - self.width()) // 2),
                    area.y() + max(0, (area.height() - self.height()) // 2),
                )
        if bool(state.get("maximized")):
            self.setWindowState(Qt.WindowState.WindowMaximized)

    @staticmethod
    def _window_number(value: Any, allow_zero: bool = False) -> int | None:
        """Ganze Zahl aus den Einstellungen; negative oder kaputte Werte: None."""
        try:
            number = int(value)
        except (TypeError, ValueError):
            return None
        if number < 0 or (number == 0 and not allow_zero):
            return None
        return number

    def _save_window_state(self) -> None:
        """Grösse, Position und Reiter beim Schliessen merken.

        Ein minimiertes Fenster hat keine brauchbare Geometrie; dann bleibt
        der zuletzt gespeicherte Zustand stehen.
        """
        if self.isMinimized():
            return
        maximized = self.isMaximized() or self.isFullScreen()
        geometry = self.normalGeometry() if maximized else self.geometry()
        self.settings.set(
            WINDOW_STATE_KEY,
            {
                "width": int(geometry.width()),
                "height": int(geometry.height()),
                "x": int(geometry.x()),
                "y": int(geometry.y()),
                "maximized": maximized,
            },
        )
        index = self.tabs.currentIndex()
        if index >= 0:
            self.settings.set(TAB_STATE_KEY, self.tabs.tabText(index))
        try:
            self.settings.save()
        except OSError:
            # Eine nicht schreibbare Einstellungsdatei darf das Schliessen
            # nicht aufhalten; beim nächsten Start gilt der alte Stand.
            pass

    def _restore_tab(self) -> None:
        """Zuletzt gewählten Reiter wieder öffnen (ohne doppeltes Laden)."""
        name = str(self.settings.get(TAB_STATE_KEY, "") or "").strip()
        if not name:
            return
        for index in range(self.tabs.count()):
            if self.tabs.tabText(index) == name:
                if index:
                    self.tabs.blockSignals(True)
                    self.tabs.setCurrentIndex(index)
                    self.tabs.blockSignals(False)
                return

    def wait_for_tasks(self, timeout_ms: int = 3000) -> None:
        """Beim Schliessen kurz auf laufende Hintergrundabfragen warten."""
        tasks: list[Task] = list(getattr(self, "_tasks", ()))
        for page in getattr(self, "pages", ()):
            tasks.extend(getattr(page, "_tasks", ()) or ())
        wait_for_tasks(tasks, timeout_ms)

    def closeEvent(self, event: Any) -> None:  # noqa: N802 - Qt-Namensschema
        self._save_window_state()
        self.wait_for_tasks()
        super().closeEvent(event)

    def _build_header(self) -> None:
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QWidget()
        header.setObjectName("Header")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(18, 12, 18, 12)
        header_layout.setSpacing(12)

        logo = LogoTapLabel()
        logo.setPixmap(logo_pixmap(38))
        logo.clicked.connect(self._logo_clicked)
        self.logo = logo
        header_layout.addWidget(logo)

        titles = QVBoxLayout()
        titles.setSpacing(0)
        title = QLabel(APP_NAME)
        title.setObjectName("AppTitle")
        subtitle = QLabel(APP_TAGLINE)
        subtitle.setObjectName("AppSubtitle")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        header_layout.addLayout(titles)
        header_layout.addStretch(1)

        version = QLabel(f"Version {APP_VERSION}")
        version.setObjectName("VersionChip")
        header_layout.addWidget(version)

        self.update_button = QPushButton("Nach Updates suchen")
        self.update_button.setObjectName("Ghost")
        self.update_button.clicked.connect(lambda: self.check_updates(manual=True))
        header_layout.addWidget(self.update_button)

        layout.addWidget(header)

        self.tabs = QTabWidget()
        self.tabs.currentChanged.connect(self._tab_changed)
        layout.addWidget(self.tabs, 1)
        self.setCentralWidget(container)

    def _logo_clicked(self) -> None:
        """Fünf schnelle Klicks auf das Logo schalten die Entwickleroptionen."""
        self._logo_taps += 1
        self._logo_tap_timer.start()
        if self._logo_taps < LOGO_TAPS:
            return
        self._reset_logo_taps()
        enabled = not self.developer_options()
        self.settings.set(DEV_MODE_KEY, enabled)
        try:
            self.settings.save()
        except OSError:
            # Ohne schreibbare Einstellungen gilt der Schalter nur bis zum
            # nächsten Start; das darf die Bedienung nicht aufhalten.
            pass
        self.statusBar().showMessage(
            (
                "Entwickleroptionen eingeschaltet: Rechtsklick auf eine "
                "Stelle zeigt «Adressen prüfen» und «Gehalt prüfen»."
            )
            if enabled
            else "Entwickleroptionen ausgeschaltet.",
            8000,
        )

    def _reset_logo_taps(self) -> None:
        self._logo_taps = 0

    def developer_options(self) -> bool:
        """Sind die Entwickleroptionen freigeschaltet?"""
        return self.settings.flag(DEV_MODE_KEY, False)

    def _build_tabs(self) -> None:
        self.overview = OverviewPage(self)
        self.jobs = JobsPage(self)
        self.applications = ApplicationsPage(self)
        self.statistics = StatisticsPage(self)
        self.templates = TemplatesPage(self)
        self.settings_page = SettingsPage(self)
        self.log_page = LogPage(self)
        self.pages = [
            self.overview,
            self.jobs,
            self.applications,
            self.statistics,
            self.templates,
            self.settings_page,
            self.log_page,
        ]
        for page, name in zip(
            self.pages,
            (
                "Übersicht",
                "Stellen",
                "Bewerbungen",
                "Statistik",
                "Vorlagen",
                "Einstellungen",
                "Protokoll",
            ),
        ):
            self.tabs.addTab(page, name)
        # Jede Seite gilt zuerst als veraltet und wird beim ersten Anzeigen
        # gefüllt; danach nur noch, wenn sich etwas geändert hat.
        self._stale_pages: set[int] = {id(page) for page in self.pages}
        self._restore_tab()

    def _build_menu(self) -> None:
        datei = self.menuBar().addMenu("Datei")
        daily = QAction("Tageslauf jetzt starten", self)
        daily.triggered.connect(self.run_daily)
        datei.addAction(daily)
        settings_action = QAction("Einstellungen", self)
        settings_action.triggered.connect(lambda: self.tabs.setCurrentWidget(self.settings_page))
        datei.addAction(settings_action)
        datei.addSeparator()
        quit_action = QAction("Beenden", self)
        quit_action.triggered.connect(self.close)
        datei.addAction(quit_action)

        hilfe = self.menuBar().addMenu("Hilfe")
        update = QAction("Nach Updates suchen …", self)
        update.triggered.connect(lambda: self.check_updates(manual=True))
        hilfe.addAction(update)
        release = QAction("Release-Seite öffnen", self)
        release.triggered.connect(lambda: self.open_url(updater.release_page()))
        hilfe.addAction(release)
        about = QAction(f"Über {APP_NAME}", self)
        about.triggered.connect(self.show_about)
        hilfe.addAction(about)

    def _setup_tray(self) -> None:
        self.tray: QSystemTrayIcon | None = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        if not self.settings.flag("automation.notify_desktop", True):
            return
        self.tray = QSystemTrayIcon(app_icon(), self)
        self.tray.setToolTip(f"{APP_NAME} {APP_VERSION}")
        self.tray.activated.connect(self._tray_activated)
        self.tray.show()

    def _tray_activated(self, reason: Any) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.showNormal()
            self.raise_()

    def _start_timer(self) -> None:
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(60_000)

        # Alle fünf Minuten Entwürfe und Antworten abgleichen.
        self.mail_check_timer = QTimer(self)
        self.mail_check_timer.setInterval(MAIL_CHECK_MINUTES * 60 * 1000)
        self.mail_check_timer.timeout.connect(self.check_mail_background)
        self.mail_check_timer.start()

        # Abgelaufene Anzeigen im Hintergrund prüfen: kurz nach dem Start und
        # danach stündlich. Geprüft wird, was seit 20 Stunden nicht dran war -
        # so kommt jede Zeile täglich einmal dran, ohne dass der Start der
        # Stellensuche abgewartet wird.
        self.expiry_timer = QTimer(self)
        self.expiry_timer.setInterval(60 * 60 * 1000)
        self.expiry_timer.timeout.connect(self.check_expired_jobs)
        self.expiry_timer.start()
        QTimer.singleShot(10_000, self.check_expired_jobs)

        # Im Leerlauf jede Minute eine faellige Adresse per OSM pruefen.
        # Laeuft eine Aufgabe oder ist ein Fenster offen, wird der Takt
        # ausgelassen und die naechste Minute versucht es erneut.
        self.osm_idle_timer = QTimer(self)
        self.osm_idle_timer.setInterval(OSM_IDLE_INTERVAL_MS)
        self.osm_idle_timer.timeout.connect(self.check_osm_idle)
        self.osm_idle_timer.start()

    def _idle_for_osm(self) -> bool:
        """Ist das Programm gerade im Leerlauf?"""
        if getattr(self, "_osm_idle_running", False):
            return False
        if getattr(self, "_search_running", False):
            return False
        if getattr(self, "_tasks", None):
            return False
        if QApplication.activeModalWidget() is not None:
            return False
        if QApplication.activePopupWidget() is not None:
            return False
        return True

    def check_osm_idle(self) -> None:
        """Im Leerlauf hoechstens eine faellige Adresse je Minute pruefen."""
        if not self._idle_for_osm():
            return
        runner = getattr(self.pipeline, "osm_check_next", None)
        if not callable(runner):
            return
        self._osm_idle_running = True
        task = Task(runner, self)
        self._tasks.add(task)

        def done(job_id: Any) -> None:
            self._osm_idle_running = False
            self._tasks.discard(task)
            if not job_id:
                return
            # Die Markierung sichtbar machen - ausser ein Menue ist offen
            # oder die Suche laeuft; dann wird beim naechsten Anzeigen neu
            # aufgebaut.
            if self._search_running or QApplication.activePopupWidget() is not None:
                stale = getattr(self, "_stale_pages", None)
                if stale is None:
                    self._stale_pages = {
                        id(page) for page in getattr(self, "pages", ())
                    }
                else:
                    stale.update(id(page) for page in getattr(self, "pages", ()))
                return
            self.refresh_all()

        def failed(message: str) -> None:
            self._osm_idle_running = False
            self._tasks.discard(task)
            log.info("OSM-Gegenprobe im Leerlauf fehlgeschlagen: %s", message)

        task.done.connect(done)
        task.failed.connect(failed)
        task.start()

    def _build_mail_timer(self) -> None:
        """Countdown mittig in der Statusleiste: naechster Postfach-Abruf."""
        self.mail_timer_label = QLabel(self.statusBar())
        self.mail_timer_label.setObjectName("StatusTimer")
        self.mail_timer_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.mail_timer_label.hide()
        self.statusBar().installEventFilter(self)
        # Jede Sekunde neu rechnen, damit der Countdown laeuft.
        self.mail_clock = QTimer(self)
        self.mail_clock.setInterval(1000)
        self.mail_clock.timeout.connect(self._update_mail_countdown)
        self.mail_clock.start()
        self._update_mail_countdown()

    def eventFilter(self, watched: Any, event: Any) -> bool:
        if watched is self.statusBar() and event.type() in (
            QEvent.Type.Resize,
            QEvent.Type.Show,
        ):
            self._place_mail_timer()
        return super().eventFilter(watched, event)

    def _place_mail_timer(self) -> None:
        """Die Anzeige in der Mitte der Statusleiste halten."""
        label = getattr(self, "mail_timer_label", None)
        if label is None or not label.isVisible():
            return
        bar = self.statusBar()
        label.adjustSize()
        label.move(
            max(6, (bar.width() - label.width()) // 2),
            max(0, (bar.height() - label.height()) // 2),
        )
        label.raise_()

    def _update_mail_countdown(self) -> None:
        label = getattr(self, "mail_timer_label", None)
        if label is None:
            return
        if not self.pipeline.mail_ready():
            label.hide()
            return
        timer = getattr(self, "mail_check_timer", None)
        remaining = timer.remainingTime() if timer is not None else -1
        if remaining <= 0:
            label.hide()
            return
        label.setText(
            mail_countdown_text(datetime.now() + timedelta(milliseconds=remaining))
        )
        label.setToolTip(
            "Nächster Postfach-Abruf: Entwürfe und Antworten werden alle "
            f"{MAIL_CHECK_MINUTES} Minuten geprüft,\n"
            "solange AutoApplication läuft. Die Antwortprüfung lässt sich "
            "unter Einstellungen > KI & Automatisierung ausschalten."
        )
        label.show()
        self._place_mail_timer()

    def _probe_ocr(self) -> None:
        """Texterkennung im Hintergrund prüfen und ins Protokoll schreiben."""
        from ..core import ocr

        def done(message: Any) -> None:
            text = str(message or "")
            if not text:
                return
            for event in self.store.events(80):
                if event.get("kind") != "ocr":
                    continue
                if event.get("message") == text:
                    return
                break
            self.store.log("ocr", text)

        task = Task(ocr.status_line, self)
        self._tasks.add(task)
        task.done.connect(lambda result: (done(result), self._tasks.discard(task)))
        task.failed.connect(lambda _message: self._tasks.discard(task))
        task.start()

    # ------------------------------------------------------------------
    def refresh_all(self) -> None:
        """Alle Seiten als veraltet markieren, die sichtbare sofort füllen.

        Die übrigen Seiten werden erst beim Wechsel aktualisiert. Das hält
        den Start und den Reiterwechsel flott: die Tabellen, das Protokoll
        und die Statistik entstehen erst, wenn sie wirklich sichtbar sind.
        """
        pages = getattr(self, "pages", [])
        if not hasattr(self, "_stale_pages"):
            self._stale_pages = {id(page) for page in pages}
        else:
            self._stale_pages.update(id(page) for page in pages)
        self._refresh_page(self.tabs.currentWidget())

    def theme_changed(self) -> None:
        """Seiten mit Farben im Inhalt beim naechsten Anzeigen neu fuellen.

        Die Einstellungen bleiben aussen vor: dort stehen vielleicht noch
        ungespeicherte Eingaben.
        """
        stale = getattr(self, "_stale_pages", None)
        if stale is None:
            return
        stale.update(
            id(page)
            for page in (self.overview, self.jobs, self.applications, self.statistics)
        )

    def _refresh_page(self, page: Any) -> None:
        """Eine Seite aktualisieren, wenn sie veraltet ist."""
        if page is None or not hasattr(page, "refresh"):
            return
        stale = getattr(self, "_stale_pages", set())
        if id(page) not in stale:
            return
        try:
            page.refresh()
        except Exception as exc:  # noqa: BLE001 - eine Seite darf nicht alles stoppen
            log.warning("Seite konnte nicht aktualisiert werden: %s", exc)
            return
        stale.discard(id(page))

    def _tab_changed(self, _index: int) -> None:
        self._refresh_page(self.tabs.currentWidget())

    def show_page(self, name: str) -> None:
        """Direkt zu einer Ansicht wechseln (z. B. aus der Übersicht)."""
        pages = {
            "overview": self.overview,
            "jobs": self.jobs,
            "applications": self.applications,
            "statistics": self.statistics,
            "templates": self.templates,
            "settings": self.settings_page,
            "log": self.log_page,
        }
        page = pages.get(name)
        if page is not None:
            self.tabs.setCurrentWidget(page)

    def show_new_jobs(self) -> None:
        """Aus der Übersicht zu den zuletzt gefundenen Stellen wechseln."""
        self.jobs.show_new_jobs()
        self.show_page("jobs")

    def show_passend_jobs(self) -> None:
        """Aus der Übersicht zu den passenden Stellen wechseln."""
        self.jobs.show_passend_jobs()
        self.show_page("jobs")

    def show_follow_ups(self) -> None:
        """Aus der Übersicht zu den fälligen Nachfragen wechseln."""
        self.applications.show_follow_ups()
        self.show_page("applications")

    def show_draft_applications(self) -> None:
        """Aus der Übersicht zu den Entwürfen wechseln."""
        self.applications.show_statuses({"entwurf"}, title="Entwürfe")
        self.show_page("applications")

    def show_waiting_applications(self) -> None:
        """Aus der Übersicht zu den Bewerbungen mit offener Antwort wechseln."""
        self.applications.show_statuses(
            {"gesendet", "nachgefasst", "info"}, title="Wartet auf Antwort"
        )
        self.show_page("applications")

    def reload_settings(self) -> None:
        self.settings_page.load()
        self._setup_tray_visibility()
        self.refresh_all()

    def _setup_tray_visibility(self) -> None:
        if self.tray is None:
            self._setup_tray()
            return
        if self.settings.flag("automation.notify_desktop", True):
            self.tray.show()
        else:
            self.tray.hide()

    # ------------------------------------------------------------------
    def run_task(
        self,
        function: Callable[..., Any],
        done: Callable[[Any], None] | None = None,
        busy: str = "",
        refresh: bool = True,
        passes_status: bool = False,
        on_status: Callable[[str], None] | None = None,
        on_end: Callable[[], None] | None = None,
    ) -> None:
        if busy:
            self.statusBar().showMessage(busy)
        task = Task(function, self, passes_status=passes_status)
        # Zwischenmeldungen der Aufgabe landen direkt in der Statusleiste.
        task.status.connect(self.statusBar().showMessage)
        # Ein eigenes Fenster (etwa das der Stellensuche) liest sie mit.
        if on_status is not None:
            task.status.connect(on_status)
        self._tasks.add(task)

        def finished(result: Any) -> None:
            self._tasks.discard(task)
            if on_end is not None:
                on_end()
            if done is not None:
                done(result)
            if refresh:
                self.refresh_all()
            # Die Meldung der Aufgabe (z. B. das Suchergebnis) stehen lassen.
            # «Fertig.» nur, wenn die Aufgabe selbst nichts gemeldet hat -
            # sonst ueberschreibt es das Ergebnis nach wenigen Sekunden.
            if done is None or self.statusBar().currentMessage() == busy:
                self.statusBar().showMessage("Fertig.", 4000)

        def failed(message: str) -> None:
            self._tasks.discard(task)
            if on_end is not None:
                on_end()
            self.statusBar().showMessage(f"Fehler: {message}", 10_000)
            QMessageBox.warning(self, "Fehler", message)

        task.done.connect(finished)
        task.failed.connect(failed)
        task.start()

    def notify(self, title: str, message: str) -> None:
        """Hinweis anzeigen - aus jedem Thread aufrufbar."""
        self.notice.emit(title, message)

    def _show_notice(self, title: str, message: str) -> None:
        if self.tray is not None and self.tray.isVisible():
            self.tray.showMessage(
                title, message, QSystemTrayIcon.MessageIcon.Information, 8000
            )
        else:
            self.statusBar().showMessage(f"{title}: {message}", 12_000)

    # ------------------------------------------------------------------
    def run_search(self) -> None:
        """Neue Anzeigen holen und die gespeicherten Stellen begrenzt prüfen."""
        self._start_search(full=False)

    def run_full_search(self) -> None:
        """Doppelklick: alle gespeicherten Stellen ohne Begrenzung prüfen."""
        self._start_search(full=True)

    def complete_all_addresses(self) -> None:
        """Rechtsklick: alle Adressen prüfen, Wege rechnen, Ferne ignorieren."""

        def done(message: Any) -> None:
            self.statusBar().showMessage(str(message), 20_000)
            # Die Ampelfarben der Adressen sofort neu anzeigen.
            self.refresh_all()

        self.run_task(
            self.pipeline.complete_all_addresses,
            done=done,
            busy="Adressen und Kontakte werden vervollständigt …",
        )

    def check_osm(self, job_id: str) -> None:
        """Rechtsklick auf eine Stelle: optionale OSM-Gegenprobe als Hinweis."""

        def done(message: Any) -> None:
            self.statusBar().showMessage(str(message), 15_000)
            self.refresh_all()

        self.run_task(
            lambda: self.pipeline.osm_check(job_id),
            done=done,
            busy="OSM-Gegenprobe läuft …",
        )

    def _start_search(self, *, full: bool) -> None:
        if not (
            self.settings.flag("search.api_enabled", False)
            or self.settings.flag("search.jobscout24_enabled", False)
        ):
            QMessageBox.information(
                self,
                "Keine Quelle eingeschaltet",
                "ostjob.ch und JobScout24 sind ausgeschaltet. Unter "
                "Einstellungen > Ostjob lässt sich eine Quelle einschalten.",
            )
            self.show_page("settings")
            return
        if getattr(self, "_daily_running", False):
            # Beide Laeufe teilen sich Abbruch und Statusmeldung.
            self.statusBar().showMessage(
                "Der Tageslauf sucht gerade nach Stellen. Bitte danach erneut "
                "versuchen.",
                8000,
            )
            return
        if getattr(self, "_search_running", False):
            # Zweiter Klick waehrend des Laufs: nur das offene Fenster zeigen.
            running_dialog = getattr(self, "_search_dialog", None)
            if running_dialog is not None:
                running_dialog.raise_()
                running_dialog.activateWindow()
            return
        started = now_iso()
        # Eigenes Fenster mit jedem Schritt und einem Knopf zum Abbrechen:
        # der Lauf dauert oft Minuten, und die Statusleiste genuegt dafuer nicht.
        dialog = SearchProgressDialog(self)
        dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
        dialog.cancel_requested.connect(self.pipeline.cancel_search)
        self._search_running = True
        self._search_dialog = dialog
        # Die Kacheln der Übersicht zählen mit jedem Fund nach.
        self._watch_overview_run()

        def ended() -> None:
            self._search_running = False
            self._search_dialog = None
            dialog.finish()

        def done(summary: Any) -> None:
            self.statusBar().showMessage(summary.as_text(), 20_000)
            # Nach dem Lauf die neu gefundenen Jobvermittler anbieten. Fehlt
            # eine der beiden Seiten (ältere Fassung), bleibt es still.
            self._offer_new_brokers(started)

        def work(status: Any = None) -> Any:
            # Der Lauf meldet seine Stufen, etwa den Adressabgleich.
            self.pipeline.progress = status
            try:
                if full:
                    return self.pipeline.run_search(full=True)
                return self.pipeline.run_search()
            finally:
                self.pipeline.progress = None

        self.run_task(
            work,
            done=done,
            passes_status=True,
            on_status=dialog.show_step,
            on_end=ended,
            busy=(
                "Alle gespeicherten Stellen werden geprüft …"
                if full
                else "Stellen werden gesucht …"
            ),
        )
        dialog.show()

    def _watch_overview_run(self) -> None:
        """Die Übersicht den laufenden Suchlauf mitzählen lassen."""
        watcher = getattr(self.overview, "watch_run", None)
        if callable(watcher):
            watcher()

    def _offer_new_brokers(self, since: str) -> None:
        """Neu gefundene Jobvermittler nach dem Lauf zur Auswahl anbieten."""
        finder = getattr(self.pipeline, "new_broker_candidates", None)
        offer = getattr(self.jobs, "offer_new_brokers", None)
        if not callable(finder) or not callable(offer):
            return
        try:
            candidates = list(finder(since) or [])
        except Exception as exc:  # noqa: BLE001 - der Lauf ist durch
            log.warning("Jobvermittler konnten nicht ermittelt werden: %s", exc)
            return
        if not candidates:
            return
        try:
            offer(candidates)
        except Exception as exc:  # noqa: BLE001 - die Liste bleibt nutzbar
            log.warning("Jobvermittler-Auswahl nicht geöffnet: %s", exc)

    def check_mail(self) -> None:
        if not self.pipeline.mail_ready():
            provider = self.pipeline.mail_provider()
            name = "Gmail" if provider == "imap" else "Outlook"
            QMessageBox.information(
                self,
                "E-Mail-Anbindung",
                f"{name} ist noch nicht eingerichtet. Unter Einstellungen die "
                "Zugangsdaten eintragen – danach werden Entwürfe, "
                "Versand und Antworten automatisch verfolgt.",
            )
            self.show_page("settings")
            return

        if self._mail_running:
            self.statusBar().showMessage("Das Postfach wird gerade geprüft.", 6000)
            return
        self._mail_running = True

        def ended() -> None:
            self._mail_running = False

        def work(report: Callable[[str], None]) -> tuple[int, int]:
            sent = self.pipeline.check_drafts(report=report)
            replies = self.pipeline.check_replies(report=report)
            return sent, len(replies)

        def done(result: tuple[int, int]) -> None:
            sent, replies = result
            self.statusBar().showMessage(
                f"{sent} verschickte Mail(s) erkannt, {replies} Antworten ausgewertet.",
                15_000,
            )
            # Fehlte ein Entwurf im Postfach, ist die Bewerbung weg: die
            # Listen muessen den Eintrag loslassen.
            self.refresh_all()

        self.run_task(
            work,
            done=done,
            busy="Prüfe gesendete E-Mails …",
            passes_status=True,
            on_end=ended,
        )

    def check_mail_background(self) -> None:
        """Entwürfe und Antworten abgleichen (alle fünf Minuten, still)."""
        if self._mail_running or not self.pipeline.mail_ready():
            return
        self._mail_running = True

        def work() -> tuple[int, int]:
            sent = self.pipeline.check_drafts()
            # «Posteingang regelmässig prüfen» lässt sich abschalten; die
            # Versandkontrolle läuft unabhängig davon weiter.
            replies = (
                len(self.pipeline.check_replies())
                if self.settings.flag("automation.check_replies", True)
                else 0
            )
            return sent, replies

        def done(result: tuple[int, int]) -> None:
            self._mail_running = False
            sent, replies = result
            removed = int(getattr(self.pipeline, "draft_removals", 0) or 0)
            parts = []
            if sent:
                parts.append(f"{sent} verschickte Mail(s) erkannt")
            if replies:
                parts.append(
                    f"{replies} neue Antwort{'en' if replies != 1 else ''} ausgewertet"
                )
            if removed:
                wort = "Entwurf" if removed == 1 else "Entwürfe"
                parts.append(f"{removed} {wort} im Postfach fehlt – Stelle wieder frei")
            if parts:
                self.statusBar().showMessage(" · ".join(parts), 12_000)
                self.refresh_all()

        def failed(message: str) -> None:
            self._mail_running = False
            log.warning("Postfach-Prüfung fehlgeschlagen: %s", message)

        task = Task(work, self)
        self._tasks.add(task)
        task.done.connect(lambda result: (done(result), self._tasks.discard(task)))
        task.failed.connect(
            lambda message: (failed(message), self._tasks.discard(task))
        )
        task.start()

    def save_manual_address(self, job_id: str, values: dict[str, Any]) -> None:
        """Rechtsklick: Adresse von Hand speichern und vor dem Netz schützen."""

        def done(message: Any) -> None:
            self.statusBar().showMessage(str(message), 15_000)
            self.refresh_all()

        self.run_task(
            lambda: self.pipeline.save_manual_address(job_id, **values),
            done=done,
            busy="Adresse wird gespeichert …",
        )

    def refresh_job(self, job_id: str) -> None:
        """Angaben einer Stelle neu beim Portal holen und die Zeile ersetzen.

        Der Lauf braucht Netz und geht im Hintergrund; die Tabelle wird danach
        mit den neuen Angaben gefüllt.
        """
        if not job_id:
            return
        self.run_task(
            lambda: self.pipeline.refresh_job(job_id),
            done=self._job_refreshed,
            busy="Anzeige wird neu aus dem Internet geholt …",
        )

    def unignore_jobs(self, job_ids: list[str]) -> None:
        """Ignorierte Stellen wieder öffnen und ihren Status neu bestimmen.

        Die Bewertung liest Vorlagen und Profil; sie läuft im Hintergrund,
        damit die Tabelle währenddessen bedienbar bleibt.
        """
        ids = [str(job_id) for job_id in job_ids if job_id]
        if not ids:
            return
        self.run_task(
            lambda: self.pipeline.unignore_jobs(ids),
            done=lambda result: self.statusBar().showMessage(str(result), 8000),
            busy="Ignoranz wird aufgehoben …",
        )

    def _job_refreshed(self, result: Any) -> None:
        """Meldung zeigen und bei mehreren Kontaktfunden auswaehlen lassen."""
        self.statusBar().showMessage(str(result), 15_000)
        contact = getattr(result, "contact", None)
        if contact is None or not contact.unsure:
            return
        dialog = ContactChoiceDialog(
            self,
            choice=contact,
            label=str(getattr(result, "label", "")),
            stored_email=str(getattr(result, "stored_email", "")),
            stored_name=str(getattr(result, "stored_name", "")),
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        email, name = dialog.values()
        job_id = str(getattr(result, "job_id", ""))
        self.run_task(
            lambda: self.pipeline.apply_contact(job_id, email, name),
            done=lambda message: self.statusBar().showMessage(str(message), 15_000),
            busy="Kontakt wird übernommen …",
        )

    def check_expired(self, job_id: str) -> None:
        """Nach dem Oeffnen einer Stelle nachsehen, ob es sie noch gibt.

        Meldet die Seite die Anzeige als abgelaufen (oder antwortet sie mit
        HTTP 404/410), verschwindet die Zeile sofort aus der Liste. Ein
        Fehler bleibt still: es ist nur ein Hintergrundcheck.
        """
        if not job_id:
            return
        task = Task(lambda: self.pipeline.drop_if_expired(job_id), self)
        self._tasks.add(task)

        def done(removed: Any) -> None:
            self._tasks.discard(task)
            if not removed:
                return
            self.refresh_all()
            self.statusBar().showMessage(
                "Die Anzeige ist abgelaufen und wurde aus der Liste entfernt.",
                10_000,
            )

        def failed(_message: str) -> None:
            self._tasks.discard(task)

        task.done.connect(done)
        task.failed.connect(failed)
        task.start()

    def check_expired_jobs(self) -> None:
        """Gespeicherte Anzeigen im Hintergrund auf «abgelaufen» prüfen.

        Läuft ohne Stellensuche: meldet eine Anzeige «Das gesuchte Inserat ist
        abgelaufen oder wurde deaktiviert» oder antwortet sie mit HTTP 404/410,
        verschwindet die Zeile. Eine vorhandene Bewerbung bleibt erhalten.
        """
        if self._expiry_running:
            return
        self._expiry_running = True
        task = Task(
            lambda: self.pipeline.check_expired_jobs(
                limit=None, max_age_hours=20
            ),
            self,
        )
        self._tasks.add(task)

        def done(removed: Any) -> None:
            self._expiry_running = False
            self._tasks.discard(task)
            count = int(removed or 0)
            if not count:
                return
            self.refresh_all()
            self.statusBar().showMessage(
                f"{count} abgelaufene Anzeige(n) aus der Liste entfernt.",
                12_000,
            )

        def failed(message: str) -> None:
            self._expiry_running = False
            self._tasks.discard(task)
            # Nur ein Hintergrundlauf; ein Netzfehler darf still bleiben.
            log.info("Ablaufprüfung fehlgeschlagen: %s", message)

        task.done.connect(done)
        task.failed.connect(failed)
        task.start()

    def prepare_follow_ups(self) -> None:
        self.run_task(
            self.pipeline.prepare_follow_ups,
            done=lambda count: self.statusBar().showMessage(
                f"{count} Nachfragen vorbereitet.", 12_000
            ),
            busy="Nachfragen werden vorbereitet …",
        )

    def prepare_application(self, job_id: str) -> None:
        """Erst Kontakt und Anrede klaeren, dann den Entwurf erstellen."""
        self.run_task(
            lambda: self.pipeline.contact_check(job_id),
            done=lambda gaps: self._prepare_with_contact(job_id, list(gaps or [])),
            busy="Kontaktdaten werden geprüft …",
        )

    def _prepare_with_contact(self, job_id: str, gaps: list[str]) -> None:
        self._duplicate_ok = ""
        # Dieselbe Stelle steht oft als Portal-Anzeige und auf der Firmenseite.
        # Vor dem zweiten Anschreiben nachfragen statt still zu doppeln.
        duplicate = self.pipeline.duplicate_application(job_id)
        if duplicate is not None:
            row = self.store.get_job(job_id) or {}
            answer = QMessageBox.question(
                self,
                "Bewerbung schon vorhanden",
                f"Für «{row.get('title') or ''}» bei {row.get('company') or ''} "
                "gibt es bereits eine Bewerbung "
                f"(angelegt am {format_date(str(duplicate.get('created_at') or ''))})\n\n"
                "Trotzdem eine zweite vorbereiten?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                self.statusBar().showMessage("Bewerbung nicht vorbereitet.", 8000)
                return
            self._duplicate_ok = job_id
        if gaps:
            row = self.store.get_job(job_id) or {}
            dialog = ContactDialog(
                self,
                title=str(row.get("title") or ""),
                company=str(row.get("company") or ""),
                email=str(row.get("contact_email") or ""),
                person=str(row.get("contact_name") or ""),
                need_email="email" in gaps,
                need_person="anrede" in gaps,
            )
            if not dialog.exec():
                self.statusBar().showMessage("Bewerbung nicht vorbereitet.", 8000)
                return
            email_value, person_value = dialog.values()
            self.store.update_job(
                job_id, contact_email=email_value, contact_name=person_value
            )
            self.refresh_all()
        self.run_task(
            lambda: self.pipeline.draft_preview(job_id),
            done=lambda preview: self._show_draft_preview(job_id, preview),
            busy="Bewerbung wird vorbereitet …",
        )

    def _show_draft_preview(self, job_id: str, preview: Any) -> None:
        """Mail zeigen, rechtschreiben lassen und erst dann den Entwurf anlegen."""
        row = self.store.get_job(job_id) or {}
        dialog = DraftPreviewDialog(
            self,
            email=str(preview.get("email") or ""),
            address=str(preview.get("address") or ""),
            warnings=[str(item) for item in preview.get("warnings") or []],
            salutation=str(preview.get("salutation") or ""),
            subject=str(preview.get("subject") or ""),
            body=str(preview.get("body") or ""),
            letter=str(preview.get("letter") or ""),
            documents=[
                dict(item)
                for item in preview.get("documents") or []
                if isinstance(item, dict)
            ],
            letter_pdf="Anschreiben" in (preview.get("attachments") or []),
            title=str(preview.get("title") or row.get("title") or ""),
            company=str(row.get("company") or ""),
            company_source=str(preview.get("company_source") or ""),
            salary_basis=str(preview.get("salary_basis") or ""),
            salary_statement=str(preview.get("salary_statement") or ""),
            salary_sentence=str(preview.get("salary_sentence") or ""),
            salary_amount=str(preview.get("salary_amount") or ""),
        )
        # Rechtschreibprüfung nur auf Knopfdruck: so werden auch die eigenen
        # Änderungen geprüft, und ohne Klick fallen keine Kosten an.
        dialog.proofreadRequested.connect(
            lambda: self._start_proofreading(dialog)
        )
        dialog.rewriteRequested.connect(
            lambda: self._start_rewriting(dialog)
        )
        if not dialog.exec():
            self.statusBar().showMessage("Bewerbung nicht angelegt.", 8000)
            return
        email_value, _anrede, subject_value, body_value, letter_value, files = (
            dialog.values()
        )
        # Nur die im Hinweis bestätigte Doppelbewerbung geht durch.
        allow_duplicate = getattr(self, "_duplicate_ok", "") == job_id
        self._duplicate_ok = ""
        self.run_task(
            lambda: self.pipeline.create_draft(
                job_id,
                email=email_value,
                subject=subject_value,
                body=body_value,
                letter=letter_value,
                files=files,
                allow_duplicate=allow_duplicate,
            ),
            done=lambda _result: self._draft_created(
                "Bewerbung als Entwurf vorbereitet."
            ),
            busy="Entwurf wird angelegt …",
        )

    def retry_draft(self, application_id: int) -> None:
        """Entwurf im Mailkonto nachholen - die Bewerbung steht schon."""
        self.run_task(
            lambda: self.pipeline.retry_draft(application_id),
            done=lambda _result: self._draft_created("Entwurf angelegt."),
            busy="Entwurf wird angelegt …",
        )

    def _draft_created(self, message: str) -> None:
        """Entwurf melden und fehlende Anhänge deutlich nennen."""
        self.statusBar().showMessage(message, 12_000)
        missing = list(getattr(self.pipeline, "missing_attachments", None) or [])
        if missing:
            QMessageBox.warning(
                self,
                "Anhang fehlt",
                "Der Entwurf ist angelegt, aber diese Dateien fehlen darin:\n\n"
                + "\n".join(f"• {name}" for name in missing)
                + "\n\nBitte vor dem Senden von Hand anhängen.",
            )

    def prepare_follow_up(self, application_id: int) -> None:
        """Erst die Nachfrage zeigen, dann den Entwurf anlegen."""
        self.run_task(
            lambda: self.pipeline.follow_up_preview(application_id),
            done=lambda preview: self._show_follow_up_preview(application_id, preview),
            busy="Nachfrage wird vorbereitet …",
        )

    def _start_proofreading(self, dialog: DraftPreviewDialog) -> None:
        """Rechtschreibprüfung im Hintergrund starten und Ergebnis einsetzen.

        Geprüft werden Mail und Anschreiben getrennt. Die Texte werden im
        Hauptthread abgeholt: der Auftrag läuft in einem eigenen Thread und
        darf kein Widget anfassen.
        """
        if not self.pipeline.proofread_available():
            dialog.set_status("Ohne KI keine Rechtschreibprüfung.")
            return
        texts = dialog.proofread_texts()
        if not texts:
            dialog.set_status("Keine Texte zum Prüfen.")
            return
        dialog.set_status("Rechtschreibung wird geprüft …")
        for kind, text in texts:
            task = Task(lambda value=text: self.pipeline.proofread(value), self)
            task.done.connect(
                lambda corrected, area=kind: dialog.apply_correction(
                    area, corrected
                )
            )
            task.failed.connect(
                lambda message: dialog.set_status(
                    f"Rechtschreibprüfung fehlgeschlagen: {message}"
                )
            )
            dialog.track(task)
            task.start()

    def _start_rewriting(self, dialog: DraftPreviewDialog) -> None:
        """Nur den markierten Text neu formulieren, an derselben Stelle einsetzen.

        Der markierte Bereich wird im Hauptthread abgeholt; der Auftrag läuft
        in einem eigenen Thread und darf kein Widget anfassen.
        """
        if not self.pipeline.rewrite_available():
            dialog.set_status("Ohne KI kein Umformulieren.")
            return
        selected = dialog.rewrite_selection()
        if selected is None:
            return
        _kind, text = selected
        dialog.set_status("Markierter Text wird neu formuliert …")
        task = Task(lambda: self.pipeline.rewrite(text), self)
        task.done.connect(dialog.apply_rewrite)
        task.failed.connect(
            lambda message: dialog.set_status(
                f"Umformulieren fehlgeschlagen: {message}"
            )
        )
        dialog.track(task)
        task.start()

    def _show_follow_up_preview(self, application_id: int, preview: Any) -> None:
        """Nachfrage zeigen, rechtschreiben lassen und erst dann anlegen."""
        dialog = DraftPreviewDialog(
            self,
            email=str(preview.get("email") or ""),
            salutation=str(preview.get("salutation") or ""),
            subject=str(preview.get("subject") or ""),
            body=str(preview.get("body") or ""),
            title=str(preview.get("title") or ""),
            company=str(preview.get("company") or ""),
            heading="Nachfrage prüfen",
            intro=(
                "Empfänger, Anrede, Betreff und Text der Nachfrage lassen sich "
                "hier noch ändern. Erst mit „Entwurf erstellen“ entsteht die "
                "Mail im Mailkonto."
            ),
        )
        dialog.proofreadRequested.connect(
            lambda: self._start_proofreading(dialog)
        )
        dialog.rewriteRequested.connect(
            lambda: self._start_rewriting(dialog)
        )
        if not dialog.exec():
            self.statusBar().showMessage("Nachfrage nicht angelegt.", 8000)
            return
        email_value, _anrede, subject_value, body_value, _letter, _files = (
            dialog.values()
        )
        self.run_task(
            lambda: self.pipeline.create_follow_up_draft(
                application_id,
                email=email_value,
                subject=subject_value,
                body=body_value,
            ),
            done=lambda _result: self.statusBar().showMessage(
                "Nachfrage als Entwurf vorbereitet.", 12_000
            ),
            busy="Nachfrage wird angelegt …",
        )

    def run_daily(self) -> None:
        if self._daily_running:
            self.statusBar().showMessage("Der Tageslauf läuft bereits.", 6000)
            return
        if getattr(self, "_search_running", False):
            self.statusBar().showMessage("Die Stellensuche läuft bereits.", 6000)
            return
        self._daily_running = True
        # Auch der Tageslauf füllt die Kacheln der Übersicht laufend.
        self._watch_overview_run()

        def done(summary: Any) -> None:
            self._daily_running = False
            self.statusBar().showMessage(f"Tageslauf: {summary.as_text()}", 20_000)

        def failed(message: str) -> None:
            self._daily_running = False
            QMessageBox.warning(self, "Tageslauf", message)

        def work(status: Any = None) -> Any:
            # Zwischenmeldungen der Pipeline - etwa der Adressabgleich -
            # landen in der Statusleiste.
            self.pipeline.progress = status
            try:
                return self.pipeline.run_daily()
            finally:
                self.pipeline.progress = None

        task = Task(work, self, passes_status=True)
        self._tasks.add(task)
        task.done.connect(lambda result: (done(result), self._tasks.discard(task)))
        task.failed.connect(lambda message: (failed(message), self._tasks.discard(task)))
        self.statusBar().showMessage("Tageslauf läuft …")
        task.start()

    # ------------------------------------------------------------------
    def _tick(self) -> None:
        if self._daily_running or getattr(self, "_search_running", False):
            return
        now = datetime.now()
        if self.settings.flag("automation.hourly", False):
            # Volle Stunde statt fester Uhrzeit; hoechstens einmal je Stunde.
            last = self.store.meta_get("letzter_tageslauf", "")
            if hourly_due(last, now):
                self.run_daily()
            return
        daily = self.settings.text("automation.daily_time", "07:30")
        try:
            hour, minute = (int(part) for part in daily.split(":", 1))
        except ValueError:
            return
        if (now.hour, now.minute) < (hour, minute):
            return
        last = self.store.meta_get("letzter_tageslauf", "")
        if local_day(last) == now.date().isoformat():
            return
        self.run_daily()

    def maybe_start_daily(self) -> None:
        """Beim Start einmal am Tag suchen, wenn die Automatik das will."""
        if not self.settings.flag("automation.auto_on_start", True):
            return
        last = self.store.meta_get("letzter_tageslauf", "")
        if local_day(last) == datetime.now().date().isoformat():
            return
        self.run_daily()

    # ------------------------------------------------------------------
    def open_url(self, url: str) -> None:
        text = (url or "").strip()
        if text.startswith(("http://", "https://")):
            QDesktopServices.openUrl(QUrl(text))

    def show_about(self) -> None:
        QMessageBox.about(
            self,
            f"Über {APP_NAME}",
            f"<b>{APP_NAME}</b> {APP_VERSION}<br>{APP_TAGLINE}<br><br>"
            "Stellen von ostjob.ch, Bewerbungen als Entwurf in Outlook oder "
            "Antworten und Nachfragen an einem Ort.<br><br>"
            "Alle Angaben liegen unter "
            f"<code>{Path.home() / 'AutoApplication'}</code>.",
        )

    # ------------------------------------------------------------------
    def _lock_update_button(self) -> None:
        """Den Update-Knopf zehn Sekunden passiv und orange pulsieren lassen."""
        if self._update_original_style is None:
            self._update_original_style = self.update_button.styleSheet()
        self.update_button.setEnabled(False)
        self._update_pulse_step = 0
        self._pulse_update_button()
        self._update_pulse_timer.start()
        self._update_lock_timer.start(UPDATE_LOCK_MS)

    def _pulse_update_button(self) -> None:
        """Zwischen zwei Orangetoenen wechseln - der sichtbare Puls."""
        color = UPDATE_PULSE_COLORS[
            self._update_pulse_step % len(UPDATE_PULSE_COLORS)
        ]
        self._update_pulse_step += 1
        self.update_button.setStyleSheet(
            "QPushButton {"
            f" background: {color}; border: 1px solid #ffb04d;"
            " color: #14161b; font-weight: 600;"
            "}"
        )

    def _release_update_button(self) -> None:
        """Puls beenden und den Knopf wieder freigeben."""
        self._update_pulse_timer.stop()
        self.update_button.setStyleSheet(self._update_original_style or "")
        self.update_button.setEnabled(True)

    # ------------------------------------------------------------------
    def check_updates(self, manual: bool = False) -> None:
        if self._update_running:
            return
        self._update_running = True
        if manual:
            # Ein Klick von Hand sperrt den Knopf sichtbar fuer zehn Sekunden.
            self._lock_update_button()

        def work() -> tuple[Any, bool, Any]:
            release = updater.fetch_latest()
            if release is None:
                return None, False, None
            if not updater.is_newer(APP_VERSION, release.version):
                return release, False, None
            if not updater.can_install():
                return release, False, None
            asset = updater.asset_for(release)
            if asset is None:
                return release, False, None
            name, url = asset
            target = Path(tempfile.gettempdir()) / name
            updater.download(
                url, target, digest=release.digests.get(name, "")
            )
            return release, True, updater.install(target)

        def done(result: tuple[Any, bool, Any]) -> None:
            self._update_running = False
            release, installing, outcome = result
            if release is None:
                if manual:
                    QMessageBox.information(
                        self,
                        "Update",
                        "Die Update-Abfrage hat keine Antwort geliefert. Bitte "
                        f"später erneut versuchen oder {updater.release_page()} öffnen.",
                    )
                return
            if not installing:
                if manual:
                    if updater.is_newer(APP_VERSION, release.version):
                        QMessageBox.information(
                            self,
                            "Update",
                            f"Version {release.version} ist verfügbar. Die "
                            "automatische Installation gibt es nur für die "
                            "Windows-Fassung; bitte von der Release-Seite "
                            "installieren.",
                        )
                    else:
                        QMessageBox.information(
                            self,
                            "Update",
                            f"Sie verwenden die neueste Fassung ({APP_VERSION}).",
                        )
                return
            if outcome is not None and outcome.ok:
                QMessageBox.information(self, "Update", outcome.message)
                QApplication.quit()
            elif manual:
                QMessageBox.warning(
                    self,
                    "Update",
                    outcome.message if outcome else "Das Update liess sich nicht starten.",
                )

        def failed(message: str) -> None:
            self._update_running = False
            if manual:
                QMessageBox.warning(self, "Update", message)

        task = Task(work, self)
        self._tasks.add(task)
        task.done.connect(lambda result: (done(result), self._tasks.discard(task)))
        task.failed.connect(lambda message: (failed(message), self._tasks.discard(task)))
        task.start()

    def start_auto_update(self) -> None:
        if os.environ.get("AUTOAPPLICATION_NO_UPDATE") == "1":
            return
        if "--no-update" in sys.argv:
            return
        if not updater.can_install():
            return
        self.check_updates(manual=False)
