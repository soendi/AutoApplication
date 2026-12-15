"""Optionale OSM-Gegenprobe ueber Nominatim - auf Klick oder im Leerlauf.

Die Abfrage ist ein Hinweis, kein Beweis: OpenStreetMap ist unvollstaendig.
Ein fehlender Eintrag ist darum kein Fehler. Die oeffentliche Nominatim-API
erlaubt hoechstens eine Anfrage pro Sekunde; zwischen zwei Anfragen wartet
der Client mindestens eine Sekunde. Antworten werden im Aufrufer (Ablage)
zwischengespeichert.
"""

from __future__ import annotations

import json
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

from .. import APP_VERSION
from .geocode import places_match
from .ostjob import clean_place, clean_zip

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
HEADERS = {
    "Accept": "application/json",
    "User-Agent": (
        f"AutoApplication/{APP_VERSION} "
        "(https://github.com/soendi/AutoApplication)"
    ),
}
MIN_INTERVAL = 1.0
# Zwei verschiedene Adressen derselben Stelle nicht im selben Takt abfragen.
DIFFERENT_ADDRESS_INTERVAL = 5.0
TIMEOUT = 10.0
_LEGAL_FORMS = {
    "ag",
    "gmbh",
    "sa",
    "sarl",
    "sagl",
    "kg",
    "co",
    "und",
    "the",
    "group",
    "holding",
    "ltd",
    "llc",
}


class OSMError(RuntimeError):
    """OSM-Abfrage nicht moeglich - Meldung fuer die Oberflaeche."""


def _fold(value: str | None) -> str:
    """Vergleichsform ohne Akzente, Satzzeichen und Gross/Klein."""
    text = unicodedata.normalize("NFKD", str(value or "").lower())
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = text.replace("ß", "ss")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def _street_fold(value: str | None) -> str:
    return _fold(value).replace(" ", "").replace("strasse", "str")


def _tokens(name: str | None) -> set[str]:
    """Bedeutende Woerter eines Firmennamens, ohne Rechtsform."""
    words = re.split(r"[^a-z0-9]+", _fold(name))
    return {word for word in words if len(word) >= 3 and word not in _LEGAL_FORMS}


def _same_company(osm_name: str, company: str) -> bool:
    """Meinen OSM-Name und Firmenname dieselbe Firma?"""
    wanted = _tokens(company)
    found = _tokens(osm_name)
    if not wanted or not found:
        return False
    return wanted <= found or found <= wanted


def _split_street(street: str) -> tuple[str, str]:
    """Strasse in Name und Hausnummer zerlegen: «Schwalbenweg 2»."""
    text = " ".join(str(street or "").split())
    match = re.match(r"^(.*?)\s+(\d+\s*[A-Za-z]?)$", text)
    if match is None:
        return text, ""
    return match.group(1).strip(), match.group(2).replace(" ", "").casefold()


def query_key(company: str, street: str, zip_code: str, city: str) -> str:
    """Schluessel fuer den Cache: Firma und vollstaendige Adresse."""
    return "|".join(
        (
            _fold(company),
            _fold(street),
            clean_zip(zip_code),
            _fold(clean_place(city)),
        )
    )


def query_text(company: str, street: str, zip_code: str, city: str) -> str:
    """Suchtext fuer Nominatim: Firma, Strasse, PLZ Ort, Schweiz."""
    place = " ".join(part for part in (clean_zip(zip_code), clean_place(city)) if part)
    parts = [str(company or "").strip(), str(street or "").strip(), place, "Schweiz"]
    return ", ".join(part for part in parts if part)


def _item_address(item: dict[str, Any]) -> tuple[str, str, str, str]:
    """Strasse, Hausnummer, PLZ und Ort aus dem OSM-Treffer."""
    address = item.get("address") if isinstance(item.get("address"), dict) else {}
    road = str(
        address.get("road")
        or address.get("pedestrian")
        or address.get("path")
        or ""
    )
    house = str(address.get("house_number") or "").replace(" ", "")
    zip_code = clean_zip(address.get("postcode") or "")
    place = str(
        address.get("city")
        or address.get("town")
        or address.get("village")
        or address.get("municipality")
        or ""
    )
    return road, house, zip_code, place


def _address_matches(
    item: dict[str, Any], street: str, zip_code: str, city: str
) -> bool:
    """Stimmen Strasse, Hausnummer, PLZ und Ort exakt ueberein?"""
    road, house, found_zip, found_place = _item_address(item)
    street_name, street_number = _split_street(street)
    if not street_name or not street_number or not house:
        return False
    if _street_fold(road) != _street_fold(street_name):
        return False
    if house.casefold() != street_number.casefold():
        return False
    if found_zip != clean_zip(zip_code):
        return False
    return places_match(found_place, city)


def _item_name(item: dict[str, Any]) -> str:
    name = str(item.get("name") or "").strip()
    if name:
        return name
    # Ohne eigenes Namensfeld steht der Name hoechstens am Anfang der
    # Adresszeile. Ein reines Gebaeude ohne Namen bleibt leer.
    display = str(item.get("display_name") or "").strip()
    return display.split(",", 1)[0].strip() if display else ""


def _item_details(item: dict[str, Any]) -> dict[str, str]:
    osm_type = str(item.get("osm_type") or "")
    osm_id = str(item.get("osm_id") or "")
    url = (
        f"https://www.openstreetmap.org/{osm_type}/{osm_id}"
        if osm_type and osm_id
        else ""
    )
    return {
        "name": _item_name(item),
        "display_name": str(item.get("display_name") or ""),
        "url": url,
    }


def classify(
    company: str,
    street: str,
    zip_code: str,
    city: str,
    items: list[Any],
) -> dict[str, Any]:
    """OSM-Treffer als Hinweis einordnen.

    ``found``: Firma und Adresse stimmen ueberein.
    ``address_only``: Adresse steht in OSM, Firma nicht.
    ``other_address``: Firma steht in OSM, aber an anderer Adresse.
    ``not_found``: kein passender Eintrag.
    """
    address_hit = False
    other_company: dict[str, str] | None = None
    for raw in items:
        if not isinstance(raw, dict):
            continue
        name = _item_name(raw)
        address_match = _address_matches(raw, street, zip_code, city)
        if address_match:
            address_hit = True
        if name and _same_company(name, company):
            details = _item_details(raw)
            if address_match:
                return {"status": "found", **details}
            if other_company is None:
                other_company = details
    if other_company is not None:
        return {"status": "other_address", **other_company}
    if address_hit:
        return {"status": "address_only"}
    return {"status": "not_found"}


def hint_text(result: dict[str, Any]) -> str:
    """Kurzer Hinweis fuer Statusleiste und Mauszeiger."""
    status = str(result.get("status") or "")
    name = str(result.get("name") or result.get("display_name") or "").strip()
    suffix = f" ({name})" if name else ""
    if status == "found":
        return f"OSM: Firma und Adresse gefunden{suffix}. Hinweis, kein Registerbeweis."
    if status == "address_only":
        return (
            "OSM: Adresse gefunden, Firma an dieser Adresse nicht eingetragen. "
            "Das ist kein Fehler."
        )
    if status == "other_address":
        return (
            f"OSM: Firma nur an anderer Adresse gefunden{suffix}. "
            "Das ist kein Fehler."
        )
    if status == "not_found":
        return "OSM: kein Eintrag gefunden. Das ist kein Fehler."
    if status == "incomplete":
        return "OSM: Adresse unvollständig – keine Abfrage."
    detail = str(result.get("detail") or "").strip()
    extra = f": {detail}" if detail else ""
    return f"OSM: Abfrage nicht möglich{extra}. Kein Fehler; später erneut versuchen."


def _fetch_bytes(url: str, timeout: float) -> bytes:
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


class OSMClient:
    """Nominatim-Abfrage mit mindestens einer Sekunde Abstand."""

    def __init__(
        self,
        fetch: Callable[[str, float], bytes] | None = None,
        timeout: float = TIMEOUT,
        min_interval: float = MIN_INTERVAL,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._fetch = fetch or _fetch_bytes
        self.timeout = float(timeout)
        self.min_interval = max(0.0, float(min_interval))
        self._monotonic = monotonic
        self._sleep = sleep
        self._last_request: float | None = None
        # Auch zwei gleichzeitige Klicks halten den Abstand ein.
        self._lock = threading.Lock()

    def _request(self, url: str, min_interval: float | None = None) -> bytes:
        interval = max(
            self.min_interval,
            float(min_interval) if min_interval is not None else 0.0,
        )
        with self._lock:
            now = self._monotonic()
            if self._last_request is not None:
                wait = interval - (now - self._last_request)
                if wait > 0:
                    self._sleep(wait)
            try:
                return self._fetch(url, self.timeout)
            finally:
                # Der Abstand gilt ab dem Ende der letzten Anfrage.
                self._last_request = self._monotonic()

    def check(
        self,
        company: str,
        street: str,
        zip_code: str,
        city: str,
        min_interval: float | None = None,
    ) -> dict[str, Any]:
        """Eine Adresse samt Firma in OSM suchen; ohne Netz bei Luecken."""
        street = " ".join(str(street or "").split())
        zip_code = clean_zip(zip_code)
        city = clean_place(city)
        if not street or not zip_code or not city:
            return {"status": "incomplete"}
        params = urllib.parse.urlencode(
            {
                "q": query_text(company, street, zip_code, city),
                "format": "jsonv2",
                "addressdetails": "1",
                "countrycodes": "ch",
                "accept-language": "de",
                "limit": "10",
            }
        )
        url = f"{NOMINATIM_URL}?{params}"
        try:
            raw = self._request(url, min_interval=min_interval)
        except urllib.error.HTTPError as exc:
            raise OSMError(f"OSM antwortet mit Fehler {exc.code}.") from exc
        except (urllib.error.URLError, OSError, ValueError) as exc:
            raise OSMError(f"OSM ist nicht erreichbar: {exc}") from exc
        try:
            payload = json.loads(raw.decode("utf-8", errors="replace"))
        except ValueError as exc:
            raise OSMError("OSM lieferte keine verwertbare Antwort.") from exc
        if not isinstance(payload, list):
            raise OSMError("OSM lieferte ein unerwartetes Format.")
        result = classify(company, street, zip_code, city, payload)
        result["query"] = query_text(company, street, zip_code, city)
        return result


__all__ = [
    "DIFFERENT_ADDRESS_INTERVAL",
    "HEADERS",
    "MIN_INTERVAL",
    "NOMINATIM_URL",
    "OSMClient",
    "OSMError",
    "classify",
    "hint_text",
    "query_key",
    "query_text",
]
