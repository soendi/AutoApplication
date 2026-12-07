"""Hintergrundaufgaben: Netz und Datenbank ohne blockierende Oberflaeche."""

from __future__ import annotations

import logging
import traceback
from collections.abc import Iterable
from typing import Any, Callable

from PySide6.QtCore import QThread, Signal

log = logging.getLogger(__name__)


def wait_for_tasks(tasks: Iterable[Any], timeout_ms: int = 3000) -> None:
    """Laufenden Hintergrundaufgaben vor dem Beenden kurz Zeit geben.

    Ein QThread, der beim Zerstoeren noch laeuft, bricht das Programm mit
    «QThread: Destroyed while thread is still running» ab. Antwortet eine
    Aufgabe auch nach der Wartezeit nicht (etwa bei haengender Verbindung),
    wird sie beendet, damit das Schliessen nicht scheitert.
    """
    for task in list(tasks or []):
        try:
            if not task.isRunning():
                continue
            if task.wait(timeout_ms):
                continue
            log.warning("Hintergrundaufgabe antwortet nicht; wird beendet.")
            task.terminate()
            task.wait(1000)
        except RuntimeError:
            # Das Qt-Objekt ist bereits abgebaut - dann laeuft auch nichts mehr.
            continue


class Task(QThread):
    """Fuehrt eine Funktion aus und meldet Ergebnis oder Fehler."""

    done = Signal(object)
    failed = Signal(str)
    # Zwischenmeldungen fuer die Statusleiste (z. B. «Pruefe Posteingang ...»).
    status = Signal(str)

    def __init__(
        self,
        function: Callable[..., Any],
        parent: Any = None,
        *,
        passes_status: bool = False,
    ) -> None:
        super().__init__(parent)
        self.function = function
        self.passes_status = passes_status

    def run(self) -> None:  # pragma: no cover - laeuft im Thread
        try:
            if self.passes_status:
                result = self.function(self.status.emit)
            else:
                result = self.function()
        except Exception as exc:  # noqa: BLE001 - Fehler an die Oberflaeche
            log.error("Hintergrundaufgabe fehlgeschlagen: %s\n%s", exc, traceback.format_exc())
            self.failed.emit(str(exc) or exc.__class__.__name__)
            return
        self.done.emit(result)
