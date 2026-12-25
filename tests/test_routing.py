"""Fahrstrecke aus OpenStreetMap: Auswahl, Abstand, Fehler und Anzeige."""

from __future__ import annotations

import json
from urllib.error import HTTPError, URLError

import pytest

from autoapplication.core.routing import (
    Route,
    RoutingClient,
    RoutingError,
    choose,
    way_hint,
    way_label,
)

HOME = (47.39281, 9.61114)
TARGET = (47.45930, 9.61276)
# Echte Antwort fuer St. Margrethen: Autobahn und Landstrasse, je 19 Minuten.
ROUTES = [
    {"distance": 16359.6, "duration": 1112.5},
    {"distance": 11600.0, "duration": 1150.0},
]


class Clock:
    def __init__(self) -> None:
        self.now = 0.0
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


def _client(fetch, clock):
    return RoutingClient(
        fetch=fetch, min_interval=1.1, monotonic=clock, sleep=clock.sleep
    )


def test_shorter_route_wins_when_nearly_as_fast() -> None:
    assert choose(ROUTES) == Route(11.6, 19)
    slow = [ROUTES[0], {"distance": 9000, "duration": 1500}]
    assert choose(slow) == Route(16.4, 19)
    assert choose([]) is None


def test_request_order_pause_and_cache() -> None:
    urls: list[str] = []
    clock = Clock()

    def fetch(url, timeout):
        urls.append(url)
        return json.dumps({"code": "Ok", "routes": ROUTES}).encode()

    client = _client(fetch, clock)
    assert client.drive(HOME, TARGET).km == 11.6
    assert "9.61114,47.39281;9.61276,47.45930" in urls[0]
    client.drive(HOME, TARGET)
    assert len(urls) == 1
    client.drive(HOME, (47.4, 9.6))
    assert clock.slept == [pytest.approx(1.1)]


def test_two_errors_pause_the_service() -> None:
    calls = 0
    clock = Clock()

    def fetch(url, timeout):
        nonlocal calls
        calls += 1
        raise URLError("weg")

    client = _client(fetch, clock)
    for _ in range(4):
        with pytest.raises(RoutingError):
            client.drive(HOME, TARGET)
    assert calls == 2
    clock.now += 601
    with pytest.raises(RoutingError):
        client.drive(HOME, TARGET)
    assert calls == 3


def test_no_road_is_no_error() -> None:
    def fetch(url, timeout):
        raise HTTPError(url, 400, "NoRoute", None, None)

    assert _client(fetch, Clock()).drive(HOME, TARGET) is None


def test_label_marks_the_air_line() -> None:
    raw = {"way": {"mode": "road", "km": 11.6, "minutes": 19, "kind": "Haus"}}
    assert way_label(raw, 11.6) == "12 km"
    assert "19 Min." in way_hint(raw, 11.6)
    assert "OpenStreetMap" in way_hint(json.dumps(raw), 11.6)
    # Der Vermerk gehoert zu einem anderen Wert: wieder nur Luftlinie.
    assert way_label(raw, 5.3) == "~5 km"
    assert "Luftlinie" in way_hint({}, 5.3)
    assert way_label({}, None) == ""
