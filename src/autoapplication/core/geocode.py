"""Breiten- und Laengengrad zu einer Adresse holen.

Die Suche auf ostjob.ch braucht die Koordinaten des Wohnorts fuer Umkreis und
Arbeitsweg. Sie stehen in keinem Feld der privaten Adresse, deshalb sucht das
amtliche Geoportal der Schweiz (api3.geo.admin.ch) sie zu Strasse, PLZ und Ort
heraus - ohne Schluessel und ohne Konto. Ohne Treffer bleibt es beim leeren
Feld, statt eine falsche Stelle einzusetzen.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable

GEOCODE_URL = "https://api3.geo.admin.ch/rest/services/api/SearchServer"
HEADERS = {
    "Accept": "application/json",
    "User-Agent": "AutoApplication (https://github.com/soendi/AutoApplication)",
}


class GeocodeError(RuntimeError):
    """Adresssuche fehlgeschlagen - Meldung fuer die Oberflaeche."""


@dataclass
class GeocodeResult:
    """Eine gefundene Adresse mit ihren Koordinaten."""

    label: str
    latitude: str
    longitude: str


def _fetch_bytes(url: str, timeout: float) -> bytes:
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def _coordinate(value: Any) -> str:
    """Koordinate als Text, ohne ueberfluessige Nullen; sonst leer."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return ""
    return f"{number:.6f}".rstrip("0").rstrip(".")


def _plain_label(value: Any) -> str:
    """Trefferbeschriftung ohne die Hervorhebung des Portals."""
    text = re.sub(r"<[^>]+>", "", str(value or ""))
    return " ".join(text.split())


def _numbers_match(text: str, label: str) -> bool:
    """Hausnummer und PLZ der Eingabe stehen ganzzahlig in der Beschriftung.

    «Rietstrasse 10» darf nicht als Treffer fuer «Rietstrasse 1» gelten.
    """
    for number in re.findall(r"\d+", text):
        if not re.search(rf"(?<![\d.]){number}(?![\d.])", label):
            return False
    return True


def address_text(street: str, plz: str, place: str) -> str:
    """Die Adresse in einer Zeile, z. B. «Neugasse 1 9436 Balgach»."""
    zip_place = " ".join(part for part in (plz.strip(), place.strip()) if part)
    return ", ".join(part for part in (street.strip(), zip_place) if part)


def geocode_address(
    street: str,
    plz: str,
    place: str,
    fetch: Callable[[str, float], bytes] | None = None,
    timeout: float = 10.0,
) -> GeocodeResult | None:
    """Koordinaten zu Strasse, PLZ und Ort; ohne Treffer ``None``."""
    text = address_text(street, plz, place)
    if not text:
        return None
    params = urllib.parse.urlencode(
        {
            "searchText": text,
            "type": "locations",
            "origins": "address",
            "limit": 5,
        }
    )
    url = f"{GEOCODE_URL}?{params}"
    fetch_bytes = fetch or _fetch_bytes
    try:
        raw = fetch_bytes(url, timeout)
    except urllib.error.HTTPError as exc:
        raise GeocodeError(
            f"Das Geoportal antwortet mit Fehler {exc.code}."
        ) from exc
    except (urllib.error.URLError, OSError) as exc:
        raise GeocodeError(f"Das Geoportal ist nicht erreichbar: {exc}") from exc
    try:
        payload = json.loads(raw.decode("utf-8", errors="replace"))
    except ValueError as exc:
        raise GeocodeError("Das Geoportal lieferte keine verwertbare Antwort.") from exc
    results = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(results, list):
        raise GeocodeError("Das Geoportal lieferte ein unerwartetes Format.")
    for entry in results:
        attrs = entry.get("attrs") if isinstance(entry, dict) else None
        if not isinstance(attrs, dict):
            continue
        # Das Portal sucht auch aehnliche Adressen. Ein Fuzzy-Treffer kann
        # eine ganz andere Strasse sein; solche Angaben taugen nicht.
        try:
            weight = float(entry.get("weight"))
        except (TypeError, ValueError):
            continue
        if weight > 1000:
            continue
        label = _plain_label(attrs.get("label")) or text
        if not _numbers_match(text, label):
            continue
        latitude = _coordinate(attrs.get("lat"))
        longitude = _coordinate(attrs.get("lon"))
        if not latitude or not longitude:
            continue
        if not (-90 <= float(latitude) <= 90 and -180 <= float(longitude) <= 180):
            continue
        return GeocodeResult(
            label=label,
            latitude=latitude,
            longitude=longitude,
        )
    return None
