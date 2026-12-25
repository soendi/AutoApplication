"""Fahrstrecke mit dem Auto aus OpenStreetMap (OSRM-Server der FOSSGIS).

Der Dienst ist ein Vereinsangebot: hoechstens eine Anfrage je Sekunde, mit
eigener Kennung und Quellenangabe. Darum haelt der Client den Abstand ein,
merkt sich jede Strecke und stellt nach zwei Fehlern in Folge eine Weile keine
Fragen mehr. Gesendet werden nur die beiden Koordinaten.
"""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable

from .osm import HEADERS

ROUTE_URL = "https://routing.openstreetmap.de/routed-car/route/v1/driving/"
ATTRIBUTION = "Route: © OpenStreetMap-Mitwirkende, Dienst der FOSSGIS"
MIN_INTERVAL = 1.1
TIMEOUT = 10.0
# Fast gleich schnell: Dann zaehlt die kuerzere Strecke. Nach St. Margrethen
# dauern Autobahn (16 km) und Landstrasse (12 km) gleich lang.
EXTRA_SECONDS = 180.0
PAUSE_AFTER_ERRORS = 600.0

Point = tuple[float, float]


class RoutingError(RuntimeError):
    """Fahrstrecke nicht abrufbar - die Strecke wird spaeter nachgeholt."""


@dataclass(frozen=True)
class Route:
    """Eine Fahrstrecke: Kilometer auf der Strasse und Fahrzeit."""

    km: float
    minutes: int


def _fetch_bytes(url: str, timeout: float) -> bytes:
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def choose(routes: list[Any]) -> Route | None:
    """Kuerzeste Strecke unter denen, die kaum laenger dauern als die schnellste."""
    found: list[tuple[float, float]] = []
    for item in routes:
        try:
            distance = float(item["distance"])
            duration = float(item["duration"])
        except (KeyError, TypeError, ValueError):
            continue
        if distance >= 0 and duration >= 0:
            found.append((distance, duration))
    if not found:
        return None
    fastest = min(duration for _distance, duration in found)
    distance, duration = min(
        item for item in found if item[1] <= fastest + EXTRA_SECONDS
    )
    return Route(round(distance / 1000, 1), max(1, round(duration / 60)))


class RoutingClient:
    """Fahrstrecken holen, mit Abstand, Zwischenspeicher und Fehlerpause."""

    def __init__(
        self,
        fetch: Callable[[str, float], bytes] | None = None,
        timeout: float = TIMEOUT,
        min_interval: float | None = None,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._fetch = fetch
        self.timeout = timeout
        self.min_interval = MIN_INTERVAL if min_interval is None else min_interval
        self._monotonic = monotonic
        self._sleep = sleep
        self._last: float | None = None
        self._errors = 0
        self._paused_until: float | None = None
        self._routes: dict[tuple[Point, Point], Route | None] = {}
        self._lock = threading.Lock()

    def drive(self, start: Point, end: Point) -> Route | None:
        """Strecke von A nach B; ``None``, wenn keine Strasse hinfuehrt."""
        key = (
            (round(start[0], 5), round(start[1], 5)),
            (round(end[0], 5), round(end[1], 5)),
        )
        with self._lock:
            if key in self._routes:
                return self._routes[key]
            now = self._monotonic()
            if self._paused_until is not None:
                if now < self._paused_until:
                    raise RoutingError("Routendienst macht nach Fehlern Pause.")
                self._paused_until = None
                self._errors = 0
            if self._last is not None:
                wait = self.min_interval - (now - self._last)
                if wait > 0:
                    self._sleep(wait)
            try:
                route = self._request(*key)
            except RoutingError:
                self._errors += 1
                if self._errors >= 2:
                    self._paused_until = self._monotonic() + PAUSE_AFTER_ERRORS
                raise
            finally:
                self._last = self._monotonic()
            self._errors = 0
            self._routes[key] = route
            return route

    def _request(self, start: Point, end: Point) -> Route | None:
        # OSRM erwartet zuerst die Laenge, dann die Breite.
        url = (
            f"{ROUTE_URL}{start[1]:.5f},{start[0]:.5f};{end[1]:.5f},{end[0]:.5f}"
            "?overview=false&alternatives=3&steps=false"
        )
        try:
            raw = (self._fetch or _fetch_bytes)(url, self.timeout)
            data = json.loads(raw.decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as exc:
            if exc.code == 400:
                # «NoRoute» und «NoSegment» kommen als Fehler 400.
                return None
            raise RoutingError(f"Routendienst antwortet mit Fehler {exc.code}.") from exc
        except (urllib.error.URLError, OSError, ValueError) as exc:
            raise RoutingError(f"Routendienst nicht erreichbar: {exc}") from exc
        if not isinstance(data, dict) or not isinstance(data.get("routes"), list):
            raise RoutingError("Routendienst lieferte ein unerwartetes Format.")
        return choose(data["routes"])


def workplace_missing(raw: Any) -> bool:
    """Nennt die Anzeige selbst keinen Arbeitsort?

    Dann steht als Adresse der Stelle nur die Kontakt- oder Firmenadresse, und
    zu der wird keine Fahrstrecke gerechnet.
    """
    if not isinstance(raw, dict):
        return False
    portal = raw.get("jobscout24")
    if isinstance(portal, dict) and portal.get("no_workplace"):
        return True
    cities = [raw[key] for key in ("workplaceCity", "workplace_city") if key in raw]
    places = cities + [
        raw.get(key)
        for key in (
            "workplaceZip",
            "workplace_zip",
            "workplaceStreet",
            "workplace_street",
        )
    ]
    return bool(cities) and not any(str(value or "").strip() for value in places)


def portal_point(raw: Any) -> Point | None:
    """Koordinate des Arbeitsorts, wie sie das Portal mitliefert."""
    if not isinstance(raw, dict):
        return None
    sources = raw.get("coordinates")
    entries = list(sources) if isinstance(sources, list) else []
    entries.append(raw.get("jobscout24"))
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        try:
            point = (float(entry["latitude"]), float(entry["longitude"]))
        except (KeyError, TypeError, ValueError):
            continue
        if any(point):
            return point
    return None


def way_of(raw: Any, distance_km: Any) -> dict[str, Any]:
    """Vermerk zum gespeicherten Weg; leer, wenn er nicht dazu gehoert."""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw or "{}")
        except ValueError:
            return {}
    way = raw.get("way") if isinstance(raw, dict) else None
    if not isinstance(way, dict) or distance_km is None:
        return {}
    return way if way.get("km") == distance_km else {}


def no_workplace(raw: Any) -> bool:
    """Wurde kein Weg gerechnet, weil der Arbeitsort fehlt?"""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw or "{}")
        except ValueError:
            return False
    way = raw.get("way") if isinstance(raw, dict) else None
    return isinstance(way, dict) and way.get("mode") == "none"


def is_driven(raw: Any, distance_km: Any) -> bool:
    """Ist der gespeicherte Weg eine Fahrstrecke und keine Luftlinie?"""
    return way_of(raw, distance_km).get("mode") == "road"


def way_label(raw: Any, distance_km: Any) -> str:
    """Anzeige in der Spalte «Weg»: «12 km», vorlaeufig «~5 km»."""
    if distance_km is None:
        return ""
    sign = "" if is_driven(raw, distance_km) else "~"
    return f"{sign}{float(distance_km):.0f} km"


def way_hint(raw: Any, distance_km: Any) -> str:
    """Mauszeiger der Spalte «Weg»."""
    if distance_km is None:
        if no_workplace(raw):
            return (
                "Das Inserat nennt keinen Arbeitsort, nur eine Kontaktadresse. "
                "Zu ihr wird keine Strecke gerechnet. Kennen Sie den "
                "Arbeitsort, tragen Sie ihn über Rechtsklick → «Adresse "
                "manuell pflegen» ein."
            )
        return "Noch kein Weg berechnet."
    way = way_of(raw, distance_km)
    if way.get("mode") != "road":
        return (
            f"Vorläufig Luftlinie ({float(distance_km):.1f} km). Die Fahrstrecke "
            "wird nachgeholt; sofort über Rechtsklick auf den Suchknopf → "
            "«Alle Adressen prüfen»."
        )
    lines = [f"Fahrstrecke mit dem Auto: {float(distance_km):.1f} km"]
    if way.get("minutes"):
        lines[0] += f", rund {way['minutes']} Min. ohne Verkehr"
    target = {
        "Haus": "bis zur Hausadresse",
        "Strasse": "bis zur Mitte der Strasse, Hausnummer amtlich unbekannt",
        "Ort": "bis zur Mitte des Arbeitsorts, keine Strasse bekannt",
        "Vermittler": (
            "bis zur Mitte des Arbeitsorts; die Adresse gehört dem Jobvermittler"
        ),
        "Portal": "bis zum Arbeitsort laut Karte des Portals",
    }.get(str(way.get("kind") or ""))
    if target:
        lines.append(f"Gerechnet {target}.")
    lines.append(ATTRIBUTION)
    return "\n".join(lines)
