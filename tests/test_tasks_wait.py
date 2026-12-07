from __future__ import annotations

import pytest

import time

try:  # Qt braucht je nach Rechner zusaetzliche Systembibliotheken
    from autoapplication.ui.main_window import MainWindow
    from autoapplication.ui.workers import Task, wait_for_tasks
except ImportError as exc:  # pragma: no cover - nur ohne Qt-Laufzeit
    pytest.skip(f"Qt nicht lauffaehig: {exc}", allow_module_level=True)


class _FakeTask:
    def __init__(self, running: bool = True, finishes: bool = True) -> None:
        self.running = running
        self.finishes = finishes
        self.waits: list[int] = []
        self.terminated = False

    def isRunning(self) -> bool:  # noqa: N802 - Qt-Namensschema
        return self.running

    def wait(self, timeout_ms: int) -> bool:
        self.waits.append(timeout_ms)
        if self.finishes:
            self.running = False
            return True
        return False

    def terminate(self) -> None:
        self.terminated = True
        self.running = False


def test_running_tasks_get_time_to_finish() -> None:
    running = _FakeTask()
    finished = _FakeTask(running=False)

    wait_for_tasks([running, finished], timeout_ms=2500)

    assert running.waits == [2500]
    assert not running.running
    assert finished.waits == []
    assert not finished.terminated


def test_a_stuck_task_is_stopped_after_the_wait() -> None:
    stuck = _FakeTask(finishes=False)

    wait_for_tasks([stuck], timeout_ms=100)

    assert stuck.waits == [100, 1000]
    assert stuck.terminated
    assert not stuck.running


def test_a_real_thread_is_finished_before_the_window_closes() -> None:
    task = Task(lambda: time.sleep(0.3) or "fertig")
    task.start()

    wait_for_tasks([task], timeout_ms=3000)

    assert task.isFinished()
    assert not task.isRunning()


def test_window_waits_for_its_own_and_the_page_tasks() -> None:
    own = _FakeTask()
    page_task = _FakeTask()

    class _Page:
        _tasks = [page_task]

    class _Window:
        _tasks = {own}
        pages = [_Page()]

    MainWindow.wait_for_tasks(_Window(), timeout_ms=500)

    assert own.waits == [500]
    assert page_task.waits == [500]
