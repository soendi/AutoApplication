"""Adressdaten ueber das amtliche Schweizer Geoportal holen.

Die Suche auf ostjob.ch braucht die Koordinaten des Wohnorts fuer Umkreis und
Arbeitsweg. Sie stehen in keinem Feld der privaten Adresse, deshalb sucht das
Geoportal (api3.geo.admin.ch) sie zu Strasse, PLZ und Ort heraus - ohne
Schluessel und ohne Konto. Dieselbe Quelle nennt zu einer PLZ den Ort und zu
Strasse und Ort die moeglichen PLZ. Ohne Treffer bleibt es beim leeren Feld,
statt eine falsche Stelle einzusetzen.
"""

from __future__ import annotations

import difflib
import json
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable

from . import address_text as address_text_module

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


def places_match(
    left: str | None, right: str | None, tolerance: float = 0.85
) -> bool:
    """Meinen zwei Ortsangaben dieselbe Gemeinde - auch bei Tippfehlern?

    «Jona» gehoert zu «Rapperswil-Jona», und «Rapperswi-Jona» ist nur ein
    Schreibfehler der amtlichen Schreibweise. Verglichen wird ohne Akzente
    und Satzzeichen; ein einzelner fehlender Buchstabe faellt nicht auf, ein
    anderer Ort schon.
    """
    a = _fold_text(left).replace(" ", "")
    b = _fold_text(right).replace(" ", "")
    if not a or not b:
        return False
    if a == b or a in b or b in a:
        return True
    if abs(len(a) - len(b)) > 3:
        return False
    return difflib.SequenceMatcher(None, a, b).ratio() >= tolerance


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


def official_place(
    name: str,
    fetch: Callable[[str, float], bytes] | None = None,
    timeout: float = 10.0,
) -> str | None:
    """Amtliche Schreibweise einer Ortschaft; ohne Treffer ``None``.

    Das Geoportal sucht auch bei Schreibfehlern richtig («Rapperswi-Jona»
    findet «Rapperswil-Jona»). Uebernommen wird nur ein Gemeindetreffer,
    der dem eingegebenen Namen aehnlich genug ist - sonst waere es geraten.
    """
    text = " ".join(str(name or "").split())
    if not text:
        return None
    params = urllib.parse.urlencode(
        {
            "searchText": text,
            "type": "locations",
            "limit": 10,
        }
    )
    results = _load_results(f"{GEOCODE_URL}?{params}", fetch, timeout)
    wanted = _fold_text(text).replace(" ", "")
    for entry in results:
        attrs = entry.get("attrs") if isinstance(entry, dict) else None
        if not isinstance(attrs, dict) or attrs.get("origin") != "gg25":
            continue
        label = _plain_label(attrs.get("label"))
        candidate = re.sub(r"\s*\([A-Z]{2}\)\s*$", "", label).strip()
        if not candidate:
            continue
        found = _fold_text(candidate).replace(" ", "")
        if _place_matches(wanted, found):
            return candidate
        ratio = difflib.SequenceMatcher(None, wanted, found).ratio()
        if ratio >= 0.75:
            return candidate
    return None


def postal_codes_for_place(
    name: str,
    fetch: Callable[[str, float], bytes] | None = None,
    timeout: float = 10.0,
) -> list[str]:
    """Moegliche PLZ zu einer Ortschaft, in der Reihenfolge des Portals.

    Gelesen wird das amtliche Adressverzeichnis: dort steht zu jeder Adresse
    «PLZ Ort». Eine Ortschaft mit mehreren PLZ liefert mehrere Eintraege;
    die Wahl trifft der Aufrufer (Telefonbuch oder Strasse).
    """
    text = " ".join(str(name or "").split())
    if not text:
        return []

    def codes_for(search: str) -> list[str]:
        """PLZ aus dem Adressverzeichnis fuer einen Suchtext."""
        params = urllib.parse.urlencode(
            {
                "searchText": search,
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
            matches = re.findall(r"(?<![\d.])(\d{4})\s+([^\d]{2,})$", label)
            if not matches:
                continue
            code, place = matches[-1]
            place = place.strip()
            # Auch ein Schreibfehler («Rapperswi-Jona») gehoert zu seinem Ort;
            # sonst bliebe die PLZ leer und die Schreibweise falsch.
            if not places_match(search, place):
                continue
            code = code.strip()
            if code not in codes:
                codes.append(code)
        return codes

    codes = codes_for(text)
    if codes:
        return codes
    # Das Adressverzeichnis findet die falsche Schreibweise nicht. Dann gilt
    # die amtliche: «Rapperswi-Jona» wird zu «Rapperswil-Jona», und dazu gibt
    # es die PLZ.
    official = official_place(text, fetch=fetch, timeout=timeout)
    if official and _fold_text(official) != _fold_text(text):
        return codes_for(official)
    return codes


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


@dataclass
class House:
    """Eine amtlich erfasste Hausadresse."""

    street: str
    number: str
    latitude: float
    longitude: float


def street_houses(
    street_name: str,
    plz: str,
    place: str,
    fetch: Callable[[str, float], bytes] | None = None,
    timeout: float = 10.0,
) -> list[House]:
    """Erfasste Haeuser einer Strasse in dieser PLZ (hoechstens 50).

    ``street_name`` steht ohne Hausnummer. Aehnliche Strassen und andere
    Postleitzahlen zaehlen nicht.
    """
    code = re.sub(r"\D", "", str(plz or ""))[:4]
    wanted = address_text_module.street_key(street_name)
    if not wanted or not code:
        return []
    params = urllib.parse.urlencode(
        {
            "searchText": f"{street_name} {code} {place}".strip(),
            "type": "locations",
            "origins": "address",
            "limit": 50,
        }
    )
    houses: list[House] = []
    for entry in _load_results(f"{GEOCODE_URL}?{params}", fetch, timeout):
        attrs = entry.get("attrs") if isinstance(entry, dict) else None
        if not isinstance(attrs, dict):
            continue
        label = _plain_label(attrs.get("label"))
        match = re.match(r"^(.*?)\s+(\d+[a-zA-Z]?(?:\.\d+)?)\s+(\d{4})\s", label)
        if match is None or match.group(3) != code:
            continue
        if address_text_module.street_key(match.group(1)) != wanted:
            continue
        latitude = _coordinate(attrs.get("lat"))
        longitude = _coordinate(attrs.get("lon"))
        if not latitude or not longitude:
            continue
        houses.append(
            House(match.group(1), match.group(2), float(latitude), float(longitude))
        )
    return houses


def town_coordinates(
    plz: str,
    place: str,
    fetch: Callable[[str, float], bytes] | None = None,
    timeout: float = 10.0,
) -> GeocodeResult | None:
    """Mittelpunkt einer Ortschaft - fuer Stellen ohne Strasse.

    Ohne Strasse gibt es keine Hausadresse. Statt den Arbeitsweg offen zu
    lassen, gilt der Mittelpunkt der PLZ (sonst der Ortschaft): er genuegt,
    um zu entscheiden, ob eine Stelle im Arbeitsweg liegt.
    """
    code = re.sub(r"\D", "", str(plz or ""))[:4]
    name = " ".join(str(place or "").split())
    text = code or name
    if not text:
        return None
    params = urllib.parse.urlencode(
        {
            "searchText": text,
            "type": "locations",
            "origins": "zipcode" if code else "gazetteer",
            "limit": 5,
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
        if code:
            found = re.match(r"^(\d{4})", label)
            if found is None or found.group(1) != code:
                continue
        elif not _place_matches(name, label):
            continue
        latitude = _coordinate(attrs.get("lat"))
        longitude = _coordinate(attrs.get("lon"))
        if not latitude or not longitude:
            continue
        if not (-90 <= float(latitude) <= 90 and -180 <= float(longitude) <= 180):
            continue
        return GeocodeResult(
            label=label or text,
            latitude=latitude,
            longitude=longitude,
        )
    return None
