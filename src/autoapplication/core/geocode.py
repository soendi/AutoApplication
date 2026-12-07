"""Adressdaten ueber das amtliche Schweizer Geoportal holen.

Die Suche auf ostjob.ch braucht die Koordinaten des Wohnorts fuer Umkreis und
Arbeitsweg. Sie stehen in keinem Feld der privaten Adresse, deshalb sucht das
Geoportal (api3.geo.admin.ch) sie zu Strasse, PLZ und Ort heraus - ohne
Schluessel und ohne Konto. Dieselbe Quelle nennt zu einer PLZ den Ort und zu
Strasse und Ort die moeglichen PLZ. Ohne Treffer bleibt es beim leeren Feld,
statt eine falsche Stelle einzusetzen.
"""

from __future__ import annotations

import json
import re
import unicodedata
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


def _load_results(
    url: str,
    fetch: Callable[[str, float], bytes] | None,
    timeout: float,
) -> list[Any]:
    """Antwort des Geoportals lesen und die Trefferliste zurueckgeben."""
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
    return results


def _fold_text(value: str) -> str:
    """Vergleichsform ohne Akzente, Satzzeichen und doppelte Leerzeichen."""
    text = unicodedata.normalize("NFKD", str(value).lower())
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = text.replace("ß", "ss")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def _place_matches(wanted: str, found: str) -> bool:
    """Meint der Treffer die eingegebene Ortschaft?"""
    left = _fold_text(wanted)
    right = _fold_text(found)
    if not left or not right:
        return False
    return left == right or left in right or right in left


def address_text(street: str, plz: str, place: str) -> str:
    """Die Adresse in einer Zeile, z. B. «Neugasse 1 9436 Balgach»."""
    zip_place = " ".join(part for part in (plz.strip(), place.strip()) if part)
    return ", ".join(part for part in (street.strip(), zip_place) if part)


def address_ready(street: str, plz: str, place: str) -> bool:
    """Reicht die Adresse fuer eine Suche?

    Erst mit Strasse und PLZ oder Ort laesst sich eine Stelle eindeutig
    finden; eine Strasse allein gibt es in vielen Gemeinden.
    """
    return bool(street.strip() and (plz.strip() or place.strip()))


def place_for_postal_code(
    plz: str,
    fetch: Callable[[str, float], bytes] | None = None,
    timeout: float = 10.0,
) -> str | None:
    """Ort zu einer vierstelligen PLZ; ohne Treffer ``None``."""
    code = re.sub(r"\s+", "", str(plz or ""))
    if not re.fullmatch(r"\d{4}", code):
        return None
    params = urllib.parse.urlencode(
        {
            "searchText": code,
            "type": "locations",
            "origins": "zipcode",
            "limit": 10,
        }
    )
    results = _load_results(f"{GEOCODE_URL}?{params}", fetch, timeout)
    for entry in results:
        attrs = entry.get("attrs") if isinstance(entry, dict) else None
        if not isinstance(attrs, dict):
            continue
        try:
            if float(entry.get("weight")) > 1000:
                continue
        except (TypeError, ValueError):
            continue
        label = _plain_label(attrs.get("label"))
        match = re.match(r"^(\d{4})\s*[-–]\s*(.+)$", label)
        if match is None or match.group(1) != code:
            continue
        place = match.group(2).strip()
        if place:
            return place
    return None


def postal_codes_for_street(
    street: str,
    place: str,
    fetch: Callable[[str, float], bytes] | None = None,
    timeout: float = 10.0,
) -> list[str]:
    """Moegliche PLZ zu Strasse und Ortschaft, in der Reihenfolge des Portals.

    Eine Strasse kann ueber eine Gemeindegrenze laufen und deshalb zu mehreren
    Postleitzahlen gehoeren; dann entscheidet der Nutzer.
    """
    street = street.strip()
    place = place.strip()
    if not street or not place:
        return []
    params = urllib.parse.urlencode(
        {
            "searchText": f"{street} {place}",
            "type": "locations",
            "origins": "address",
            "limit": 50,
        }
    )
    results = _load_results(f"{GEOCODE_URL}?{params}", fetch, timeout)
    codes: list[str] = []
    for entry in results:
        attrs = entry.get("attrs") if isinstance(entry, dict) else None
        if not isinstance(attrs, dict):
            continue
        try:
            if float(entry.get("weight")) > 1000:
                continue
        except (TypeError, ValueError):
            continue
        label = _plain_label(attrs.get("label"))
        # Beschriftung endet mit «PLZ Ortschaft», z. B. «9436 Balgach».
        match = re.search(r"(\d{4})\s+([^\d]+)$", label)
        if match is None:
            continue
        code, found_place = match.group(1), match.group(2).strip()
        if not _place_matches(place, found_place):
            continue
        if not _numbers_match(street, label):
            continue
        if code not in codes:
            codes.append(code)
    return codes


def geocode_address(
    street: str,
    plz: str,
    place: str,
    fetch: Callable[[str, float], bytes] | None = None,
    timeout: float = 10.0,
) -> GeocodeResult | None:
    """Koordinaten zu Strasse, PLZ und Ort; ohne Treffer ``None``."""
    if not address_ready(street, plz, place):
        return None
    text = address_text(street, plz, place)
    params = urllib.parse.urlencode(
        {
            "searchText": text,
            "type": "locations",
            "origins": "address",
            "limit": 5,
        }
    )
    results = _load_results(f"{GEOCODE_URL}?{params}", fetch, timeout)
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
