"""Telefonbuch (search.ch): Adresse zu einer Firma oder einem Ort suchen.

Die offene Abfrage ``search.ch/tel/api`` antwortet ohne Schluessel als
Atom-Feed mit Titel und Adresszeile; mit Schluessel liefert sie zusaetzlich
Strasse, Hausnummer, PLZ und Ort in eigenen Feldern. Beides wird gelesen -
ohne Treffer bleibt es beim leeren Feld, statt eine Adresse zu erfinden.

Sonderzeichen im Suchtext fallen weg («Müller & Söhne AG» wird zu
«Müller Söhne AG»), Umlaute bleiben: das Telefonbuch findet sie so am
zuverlaessigsten.
"""

from __future__ import annotations

import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Callable

PHONEBOOK_URL = "https://search.ch/tel/api/"
HEADERS = {
    "Accept": "application/atom+xml, application/xml, text/xml",
    "User-Agent": "AutoApplication (https://github.com/soendi/AutoApplication)",
}

# «9469 Haag» oder «8645 - Jona» am Ende einer Adresszeile.
_ZIP_CITY_RE = re.compile(r"^\s*(\d{4})\s*(?:[-–]\s*)?(.{2,})$")
_STREET_RE = re.compile(r"^[A-Za-zÄÖÜäöüß][\wäöüß.'’\- ]*\s+\d+\s*[a-zA-Z]?$")
_PHONE_RE = re.compile(
    r"^(?:tel|telefon|fax|mobile|natel|e-?mail|web|www)\b", re.IGNORECASE
)
_CANTON_SUFFIX = re.compile(r"\s*\((?:[A-Z]{2})\)\s*$")
_CANTON_CODE = re.compile(r"\s+[A-Z]{2}$")
_LEGAL_FORMS = {
    "ag",
    "gmbh",
    "sa",
    "sarl",
    "sagl",
    "kg",
    "co",
    "und",
    "group",
    "holding",
    "the",
}


class PhonebookError(RuntimeError):
    """Telefonbuch nicht erreichbar oder Antwort unlesbar."""


@dataclass(frozen=True)
class PhoneEntry:
    """Ein Treffer aus dem Telefonbuch."""

    name: str = ""
    street: str = ""
    zip: str = ""
    city: str = ""
    phone: str = ""

    @property
    def ready(self) -> bool:
        """Sind Strasse, PLZ und Ort bekannt?"""
        return bool(self.street and self.zip and self.city)


def clean_query(value: str | None) -> str:
    """Suchtext ohne Sonderzeichen; Buchstaben, Umlaute und Ziffern bleiben."""
    text = str(value or "").replace("&", " ")
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    return " ".join(text.split())


def _fold(value: str | None) -> str:
    """Vergleichsform eines Orts- oder Firmennamens."""
    text = str(value or "").lower()
    text = text.replace("sankt", "st").replace("saint", "st")
    return re.sub(r"[^a-z0-9]+", "", text)


def same_place(left: str | None, right: str | None) -> bool:
    """Meinen zwei Ortsangaben dieselbe Ortschaft?"""
    a, b = _fold(left), _fold(right)
    if not a or not b:
        return False
    return a == b or a in b or b in a


def _tokens(value: str | None) -> set[str]:
    """Bedeutende Woerter eines Namens, ohne Rechtsform."""
    words = re.split(r"[^\wäöüß]+", str(value or "").lower())
    return {word for word in words if len(word) >= 3 and word not in _LEGAL_FORMS}


def _same_company(entry_name: str, query: str) -> bool:
    """Gehoert der Treffer zur gesuchten Firma?

    Der Eintrag darf kuerzer sein («Coop» fuer «Coop Restaurant») oder das
    gesuchte Wort enthalten («Flexsis St. Gallen» fuer «Flexsis»). In beiden
    Faellen meinen sie dieselbe Firma; der Ort muss ohnehin passen.
    """
    wanted = _tokens(query)
    entry = _tokens(entry_name)
    if not wanted or not entry:
        return False
    return wanted <= entry or entry <= wanted


def _fetch_bytes(url: str, timeout: float) -> bytes:
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def _local(tag: str) -> str:
    """Feldname ohne Namensraum («{…}street» wird zu «street»)."""
    return tag.rsplit("}", 1)[-1]


def _text(element: ET.Element, name: str, keep_lines: bool = False) -> str:
    """Erster Text eines Feldes, auch mit Namensraum.

    ``keep_lines`` laesst die Zeilenumbrueche stehen: die Adresszeile im
    ``content`` ist zeilenweise aufgebaut, nicht mit Kommas.
    """
    for node in element.iter():
        if _local(node.tag) == name and node.text:
            if keep_lines:
                return node.text
            return " ".join(node.text.split())
    return ""


def content_address(content: str) -> tuple[str, str, str]:
    """Strasse, PLZ und Ort aus der Adresszeile des Treffers lesen."""
    # Die Adresszeile steht je nach Antwort durch Kommas oder Zeilen getrennt:
    # «SFS Group Schweiz AG\nRosenbergsaustrasse 4\n9435 Heerbrugg SG».
    parts = [
        " ".join(part.split())
        for part in re.split(r"[,;\n]+", str(content or ""))
    ]
    parts = [part for part in parts if part]
    for index, part in enumerate(parts):
        match = _ZIP_CITY_RE.match(part)
        if match is None:
            continue
        zip_code = match.group(1)
        city = _CANTON_SUFFIX.sub("", match.group(2)).strip()
        city = _CANTON_CODE.sub("", city).strip()
        street = ""
        if index:
            candidate = parts[index - 1]
            if _STREET_RE.match(candidate) and not _PHONE_RE.match(candidate):
                street = candidate
        return street, zip_code, city
    return "", "", ""


def _entry(node: ET.Element) -> PhoneEntry:
    """Ein Feed-Eintrag als Adresse."""
    street = _text(node, "street")
    number = _text(node, "streetno")
    if street and number and number not in street.split():
        street = f"{street} {number}"
    zip_code = _text(node, "zip")
    city = _CANTON_SUFFIX.sub("", _text(node, "city")).strip()
    city = _CANTON_CODE.sub("", city).strip()
    content = _text(node, "content", keep_lines=True)
    if not street:
        found_street, found_zip, found_city = content_address(content)
        street = found_street
        zip_code = zip_code or found_zip
        city = city or found_city
    return PhoneEntry(
        name=_text(node, "title") or _text(node, "org"),
        street=street,
        zip=zip_code,
        city=city,
        phone=_text(node, "phone"),
    )


def parse_entries(raw: bytes) -> list[PhoneEntry]:
    """Atom-Antwort des Telefonbuchs in Adressen uebersetzen."""
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:  # kaputte oder leere Antwort
        raise PhonebookError(f"Telefonbuch-Antwort unlesbar: {exc}") from exc
    return [
        _entry(node) for node in root.iter() if _local(node.tag) == "entry"
    ]


def search_company(
    name: str,
    place: str = "",
    *,
    fetch: Callable[[str, float], bytes] | None = None,
    timeout: float = 10.0,
    key: str = "",
    limit: int = 5,
) -> list[PhoneEntry]:
    """Treffer zu einer Firma, nach Relevanz des Telefonbuchs."""
    query = clean_query(name)
    if not query:
        return []
    params = {
        "was": query,
        "firma": "1",
        "privat": "0",
        "maxnum": str(max(1, min(20, int(limit)))),
        "lang": "de",
    }
    town = clean_query(place)
    if town:
        params["wo"] = town
    if str(key or "").strip():
        params["key"] = str(key).strip()
    url = f"{PHONEBOOK_URL}?{urllib.parse.urlencode(params)}"
    fetch_bytes = fetch or _fetch_bytes
    try:
        raw = fetch_bytes(url, timeout)
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise PhonebookError(str(exc)) from exc
    return parse_entries(raw)


def lookup_company(
    name: str,
    place: str = "",
    *,
    fetch: Callable[[str, float], bytes] | None = None,
    timeout: float = 10.0,
    key: str = "",
    limit: int = 10,
    zip_code: str = "",
) -> PhoneEntry | None:
    """Erste Adresse, die zur Firma (und zum Ort) passt; sonst ``None``.

    Ohne passenden Namen bleibt es beim leeren Ergebnis: eine fremde Adresse
    waere schlimmer als keine.

    Zwei Ortschaften koennen sich eine PLZ teilen (9450 Altstaetten und 9450
    Luechingen). Findet die Suche mit Ort nichts, wird sie einmal ohne Ort
    wiederholt und ueber die PLZ eingegrenzt. So kommt die richtige Ortschaft
    aus dem Telefonbuch.
    """
    wanted_place = clean_query(place)
    wanted_zip = re.sub(r"\D", "", str(zip_code or ""))
    if not re.fullmatch(r"\d{4}", wanted_zip):
        wanted_zip = ""
    if not wanted_zip and re.fullmatch(r"\d{4}", wanted_place):
        # Die PLZ wurde als Ort uebergeben: ohne Ort suchen, nur mit PLZ.
        wanted_zip = wanted_place

    def find(
        search_place: str, require_place: bool, require_zip: bool
    ) -> PhoneEntry | None:
        seen: set[str] = set()
        for query in _search_variants(name):
            if query in seen:
                continue
            seen.add(query)
            try:
                entries = search_company(
                    query,
                    search_place,
                    fetch=fetch,
                    timeout=timeout,
                    key=key,
                    limit=limit,
                )
            except PhonebookError:
                continue
            for entry in entries:
                if not entry.zip or not entry.city:
                    continue
                if not _same_company(entry.name, query):
                    continue
                if (
                    require_place
                    and wanted_place
                    and not same_place(entry.city, wanted_place)
                ):
                    continue
                if (
                    require_zip
                    and wanted_zip
                    and re.sub(r"\D", "", entry.zip) != wanted_zip
                ):
                    continue
                return entry
        return None

    entry = find(place, True, not bool(wanted_place))
    if entry is None and wanted_place and wanted_zip:
        # Zweite Suche: Ortschaft weglassen, ueber die PLZ eingrenzen.
        entry = find("", False, True)
    return entry


def _search_variants(name: str) -> list[str]:
    """Suchwoerter fuers Telefonbuch, das genaueste zuerst.

    «Flexsis AG, St. Gallen» findet mit «AG» und Ortszusatz nichts; «Flexsis»
    schon. «Coop Restaurant» findet den Eintrag «Coop» ueber das erste Wort.
    """
    cleaned = clean_query(name)
    if not cleaned:
        return []
    words = cleaned.split()
    without_legal = [word for word in words if word.lower() not in _LEGAL_FORMS]
    variants = [cleaned]
    if without_legal:
        joined = " ".join(without_legal)
        if joined and joined not in variants:
            variants.append(joined)
        first = without_legal[0]
        if len(first) >= 3 and first not in variants:
            variants.append(first)
    return variants
