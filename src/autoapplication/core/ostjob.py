"""Stellen von ostjob.ch holen.

Die offizielle JSON-Schnittstelle des Portals ist erreichbar unter
``https://api.ostjob.ch/frontend/vacancy/search``. Sie verlangt die Herkunft
der Webseite (Origin/Referer), deshalb setzt der Client diese Kopfzeilen.
Gefiltert wird anschliessend im Programm: Pensum, Arbeitsweg, Kanton,
Ausschluss-Stichworte und Alter der Anzeige.
"""

from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable

from . import geocode
from .config import Settings
from .models import Job
from .names import gender_of, is_first_name, is_last_name, last_name
from .text import (
    CANTONS,
    contact_name,
    contact_person,
    emails,
    format_workload,
    haversine_km,
    normalize,
    parse_date,
    split_terms,
    strip_html,
)

log = logging.getLogger(__name__)

BASE = "https://api.ostjob.ch/frontend"
SEARCH_PATH = "/vacancy/search"
# Ortsvorschlaege: liefert Ort, Kennung, Ortswert und Koordinaten zu einem
# Suchwort; die Suchfelder der Einstellungen fuellen sich daraus.
PLACE_PATH = "/autocomplete/place"
# Eine einzelne Anzeige; die Antwort schreibt die Felder snake_case.
DETAIL_PATH = "/vacancy/{source_id}"
WEB_BASE = "https://www.ostjob.ch"
HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
    "Origin": WEB_BASE,
    "Referer": f"{WEB_BASE}/",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/157.0.0.0 Safari/537.36"
    ),
}


class OstjobError(RuntimeError):
    """Stellenabruf fehlgeschlagen - Meldung fuer die Oberflaeche."""


# Ortsangaben der Portale tragen Zusaetze, die in der Spalte «Ort» nichts
# verloren haben: «Vilters-Wang + 2 Standorte», «Region St. Gallen».
_EXTRA_SITES = re.compile(
    r"\s*(?:\+|,|/|und)?\s*\d+\s*(?:weitere[nr]?\s+)?"
    r"(?:standorte?|filialen?|niederlassungen?|stellen)\b.*$",
    re.IGNORECASE,
)
_PLACE_SUFFIX = re.compile(
    r"\s*,?\s*(?:CH-)?\d{4}(?:\s*\([A-Za-z]{2}\))?\s*$"
)
_PLACE_SUFFIX_CANTON = re.compile(r"\s*\([A-Za-z]{2}\)\s*$")
# «Buchs (Sankt Gallen)»: der Kanton steht ausgeschrieben in der Klammer.
_BRACKETS = re.compile(r"\s*\(([^()]*)\)\s*$")
_REGION_PREFIX = re.compile(
    r"^(?:region|kanton|bezirk|amt|gemeinde)\s+", re.IGNORECASE
)
# «Buchs SG» bleibt stehen: der Kantonszusatz unterscheidet Orte gleichen
# Namens und ist Teil der Ortsangabe. Nur der Regionsname faellt weg.
_CANTON_NAMES = {normalize(name) for name in CANTONS.values()}


def bracket_canton(value: str | None) -> str:
    """Kanton aus der Klammer: «Buchs (Sankt Gallen)» ergibt «SG».

    Erkannt werden der ausgeschriebene Name und das Kürzel. Sonst leer.
    """
    match = _BRACKETS.search(str(value or ""))
    if match is None:
        return ""
    word = normalize(match.group(1))
    # «Sankt Gallen» und «St. Gallen» meinen denselben Kanton.
    words = {word, word.replace("sankt ", "st. "), word.replace("st. ", "sankt ")}
    for short, name in CANTONS.items():
        if words & {normalize(name), normalize(short)}:
            return short
    return ""


# Hausnummer in der Klammer: «Neumarkt 4», «Bahnhofstrasse 12a».
_HOUSE_NUMBER = re.compile(r"^.{2,60}?\s+\d{1,4}\s*[a-zA-Z]?$")


def bracket_street(value: str | None) -> str:
    """Strasse aus der Klammer: «St. Gallen (Neumarkt 4)» ergibt «Neumarkt 4».

    Als Strasse gilt nur, was einen Namen und eine Hausnummer nennt. Ein
    Kanton («Buchs (SG)»), ein Zusatz ohne Nummer («Buchs (Dorf)») oder eine
    PLZ mit Ort («(9000 St. Gallen)») zaehlt nicht.
    """
    match = _BRACKETS.search(str(value or ""))
    if match is None:
        return ""
    inner = " ".join(match.group(1).replace("\u00a0", " ").split())
    inner = inner.strip(" ,;-")
    if not inner or not re.search(r"[A-Za-zÄÖÜäöüß]", inner):
        return ""
    if re.match(r"^(?:CH-)?\d{4}\b", inner):
        # «(9000 St. Gallen)» ist PLZ und Ort, keine Strasse.
        return ""
    if _HOUSE_NUMBER.match(inner) is None:
        return ""
    return inner


# Titel vor einem Namen («PD Dr.», «Prof. Dr. med.») sind keine Ortschaft.
_TITLE_WORDS = {"dr", "prof", "pd", "med", "dipl", "phd"}


def looks_like_place(value: str | None) -> bool:
    """Kann der Text eine Ortschaft sein? Ein Titel ist keine.

    «PD Dr.» stand schon als Ort in der Liste, entstanden aus einer
    Textzeile wie «2026 PD Dr. med. …». Erkannt werden die ueblichen Titel
    vor einem Personennamen. Geraten wird nichts.
    """
    text = " ".join(str(value or "").split())
    if not text:
        return False
    words = {
        re.sub(r"[^\w]", "", word).lower() for word in text.split() if word
    }
    return not (words & _TITLE_WORDS)


def clean_place(value: str | None) -> str:
    """Ort ohne Zusaetze - hoechstens ein Ort, nie eine Region.

    «Vilters-Wang + 2 Standorte» wird zu «Vilters-Wang», «Region St. Gallen»
    zu leer: der Regionsname ist kein Ort, und geraten wird nichts. Steht der
    Kanton in Klammern oder als Kuerzel am Ende («Wangen SZ»), faellt er weg.
    """
    text = " ".join(str(value or "").replace("\u00a0", " ").split())
    if not text:
        return ""
    text = _EXTRA_SITES.sub("", text).strip(" ,-–+;/")
    # «Balgach 9436 (SG)» nennt PLZ und Kanton; in der Spalte Ort steht nur
    # der Ort.
    text = _PLACE_SUFFIX.sub("", text).strip(" ,-–+;/")
    text = _PLACE_SUFFIX_CANTON.sub("", text).strip(" ,-–+;/")
    # «Buchs (Sankt Gallen)»: der Kanton steht in der Klammer, nicht im Ort.
    # «St. Gallen (Neumarkt 4)»: die Klammer nennt die Strasse.
    if bracket_canton(text) or bracket_street(text):
        text = _BRACKETS.sub("", text).strip(" ,-–+;/")
    # «Region Bern» ist eine Gegend, «Bern» als Ortsangabe dagegen die Stadt.
    # Nur der Regionsname faellt weg, nicht der gleichnamige Ort.
    region = bool(_REGION_PREFIX.match(text))
    text = _REGION_PREFIX.sub("", text).strip(" ,-–")
    if not text or (region and normalize(text) in _CANTON_NAMES):
        return ""
    # «PD Dr.» ist ein Titel, kein Ort.
    return text if looks_like_place(text) else ""


def clean_zip(value: str | None) -> str:
    """Postleitzahl als vier Ziffern («CH-9436» wird zu «9436»)."""
    digits = re.sub(r"\D", "", str(value or ""))
    return digits[:4] if len(digits) >= 4 else ""


def looks_like_street(value: str | None) -> bool:
    """Sieht die Angabe wie eine Strasse mit Hausnummer aus?

    «Breitestrasse 4» und «Spühlstrasse 4» sind Strassen; «Pizolcenter
    Restaurant» ist ein Ortsteil und keine Strasse. Solche Angaben werden
    verworfen und ueber das Telefonbuch gesucht.
    """
    text = " ".join(str(value or "").split())
    if len(text) < 3:
        return False
    return bool(re.search(r"[A-Za-zÄÖÜäöüß]", text) and re.search(r"\d", text))


def _clean_street(value: str | None) -> str:
    return " ".join(str(value or "").replace("\u00a0", " ").split()).strip(" ,;-")


def _street_with_number(street: Any, number: Any) -> str:
    name = _clean_street(str(street or ""))
    extra = str(number or "").strip()
    if name and extra and extra not in name.split():
        return f"{name} {extra}"
    return name


def _contact_street_line(value: str) -> str:
    """Strasse mit Hausnummer aus einer Zeile des Kontaktblocks.

    Telefon-, Fax- und E-Mail-Zeilen sind keine Strasse.
    """
    text = _clean_street(value)
    if not looks_like_street(text) or _HOUSE_NUMBER.match(text) is None:
        return ""
    if re.search(r"@|https?://|www\.", text, re.IGNORECASE):
        return ""
    if re.match(
        r"^(?:tel|telefon|telephone|phone|fax|mobil|mobile|e-?mail)\b",
        text,
        re.IGNORECASE,
    ):
        return ""
    return text


_CONTACT_ZIP_LINE = re.compile(
    r"(?<![\d])(?:CH-)?([1-9]\d{3})\s+([A-Za-zÄÖÜäöüß].*)$"
)
_CONTACT_PLACE_ABBREVIATION = re.compile(
    r"\b(St|str|Str|Nr|b|c|v|z|Dr|Prof|Dipl|Ing|AG|SA|GmbH|Co)\.(?=\s|$)"
)
_CONTACT_AFTER_PLACE = re.compile(
    r"\s+(?:Tel|Telefon|Phone|Fax|Mobil|E-?Mail|Web|Internet|www)\b\.?\s*:?",
    re.IGNORECASE,
)


def _last_contact_street(value: str) -> str:
    """Strasse mit Hausnummer aus dem Text vor der PLZ holen.

    Im Fliesstext steht vor der Strasse oft «Frau Meier, Firma AG,».
    Dann gilt das letzte Stueck, das wie eine Strasse aussieht.
    """
    text = _clean_street(value).strip(" ,;:-–—")
    for part in reversed(re.split(r"[,;]", text)):
        candidate = _contact_street_line(part.strip(" ,;:-–—"))
        if candidate:
            return candidate
    return ""


def _contact_place(value: str) -> str:
    """Ort aus dem Rest der Zeile lesen, ohne Satz oder Telefon danach."""
    text = " ".join(str(value or "").replace("\u00a0", " ").split())
    if not text:
        return ""
    protected = _CONTACT_PLACE_ABBREVIATION.sub(
        lambda match: match.group(0)[:-1] + "\u0000", text
    )
    protected = re.split(r"[,;]", protected, maxsplit=1)[0]
    protected = _CONTACT_AFTER_PLACE.split(protected, maxsplit=1)[0]
    protected = re.split(r"(?<=[.!?])\s+", protected, maxsplit=1)[0]
    return clean_place(
        protected.replace("\u0000", ".").strip(" .,;:-–—!?")
    )


def contact_address_from_text(value: str | None) -> tuple[str, str, str]:
    """Anschrift fuer die Bewerbung aus einem Text lesen.

    Gesucht wird eine PLZ mit Ort und - direkt davor - eine Strasse mit
    Hausnummer. Das funktioniert in einem Kontaktblock und in einem Satz wie
    «Bitte senden Sie Ihre Bewerbung an Frau Meier, Firma AG, Weg 1, 9000
    St. Gallen.» Fehlt die Strasse, bleibt sie leer; geraten wird nichts.
    """
    plain = strip_html(value)
    if not plain:
        return "", "", ""
    lines = [
        " ".join(line.replace("\u00a0", " ").split()).strip(" ,;-")
        for line in plain.splitlines()
    ]
    lines = [line for line in lines if line]
    for index, line in enumerate(lines):
        match = _CONTACT_ZIP_LINE.search(line)
        if match is None:
            continue
        zip_code = match.group(1)
        place = _contact_place(match.group(2))
        if not place:
            continue
        prefix = line[: match.start()].strip()
        street = _last_contact_street(prefix)
        if not street:
            for back in range(index - 1, max(-1, index - 4), -1):
                street = _last_contact_street(lines[back])
                if street:
                    break
        if street:
            return street, zip_code, place
        if re.match(r"^\s*(?:CH-)?\d{4}\b", line):
            return "", zip_code, place
    return "", "", ""


def _company_address(company: dict[str, Any]) -> tuple[str, str, str]:
    """Vollstaendige Anschrift der Firma aus dem Portalobjekt."""
    street = _street_with_number(
        company.get("street"),
        company.get("houseNumber") or company.get("house_number"),
    )
    zip_code = clean_zip(company.get("zip") or company.get("postalCode"))
    city_raw = str(company.get("city") or "").strip()
    city = clean_place(city_raw)
    if not street:
        street = bracket_street(city_raw)
    return street, zip_code, city


def _same_street(left: str, right: str) -> bool:
    return normalize(left) == normalize(right)


def addresses_compatible(
    one: tuple[str, str, str], two: tuple[str, str, str]
) -> bool:
    """Widersprechen sich zwei Adressteile?"""
    street_a, zip_a, city_a = one
    street_b, zip_b, city_b = two
    if street_a and street_b and not _same_street(street_a, street_b):
        return False
    if zip_a and zip_b and zip_a != zip_b:
        return False
    if city_a and city_b and not geocode.places_match(city_a, city_b):
        return False
    return True


def merge_address_parts(
    base: tuple[str, str, str], other: tuple[str, str, str]
) -> tuple[str, str, str]:
    """Fehlende Teile ergaenzen - nur wenn die Angaben nicht widersprechen."""
    if not addresses_compatible(base, other):
        return base
    return (
        base[0] or other[0],
        base[1] or other[1],
        base[2] or other[2],
    )


def reconcile_addresses(
    work: tuple[str, str, str], contact: tuple[str, str, str]
) -> tuple[tuple[str, str, str], tuple[str, str, str]]:
    """Arbeits- und Kontaktadresse sauber auseinanderhalten.

    Ist nur eine der beiden Adressen bekannt, gilt sie fuer beide. Sind beide
    bekannt, werden nur widerspruchsfreie Luecken ergaenzt; verschiedene
    Adressen bleiben getrennt.
    """
    def clean(parts: tuple[str, str, str]) -> tuple[str, str, str]:
        return (
            _clean_street(parts[0]),
            clean_zip(parts[1]),
            clean_place(parts[2]),
        )

    work_clean = clean(work)
    contact_clean = clean(contact)
    if not any(contact_clean) and any(work_clean):
        return work_clean, work_clean
    if not any(work_clean) and any(contact_clean):
        return contact_clean, contact_clean
    if any(work_clean) and any(contact_clean):
        contact_clean = merge_address_parts(contact_clean, work_clean)
    return work_clean, contact_clean


def distance_limit_km(settings: Settings) -> float:
    """Hoechste Entfernung fuer Stellen ohne Suchradius beim Portal.

    Der Arbeitsweg ist die harte Grenze. Ist er nicht gesetzt, gilt der
    Umkreis der Suche.
    """
    commute = settings.number("search.max_commute_km", 0)
    if commute > 0:
        return commute
    return settings.number("search.radius_km", 0)


@dataclass
class PlaceOption:
    """Ein Ortsvorschlag von ostjob.ch fuer die Suchfelder."""

    place: str
    code: str = ""
    latitude: str = ""
    longitude: str = ""

    @property
    def value(self) -> str:
        """Der Ortswert (placeValue) ist derselbe Text wie der Ort."""
        return self.place


@dataclass
class SearchQuery:
    """Eine Suche an das Portal."""

    query: str
    place: str = ""
    place_code: str = ""
    place_value: str = ""
    radius_km: int = 25
    lat: str = ""
    lng: str = ""
    page: int = 1
    page_size: int = 25
    order: str = "by_relevance"

    def as_params(self) -> dict[str, str]:
        params: dict[str, str] = {
            "page": str(max(1, int(self.page))),
            "pageSize": str(max(1, min(100, int(self.page_size)))),
            "order": self.order or "by_relevance",
            "radius": str(max(0, int(self.radius_km))),
        }
        if self.query.strip():
            params["search"] = self.query.strip()
        if self.place.strip():
            params["place"] = self.place.strip()
            params["placeValue"] = (self.place_value or self.place).strip()
            if self.place_code.strip():
                params["placeCode"] = self.place_code.strip()
        if self.lat.strip() and self.lng.strip():
            params["lat"] = self.lat.strip()
            params["lng"] = self.lng.strip()
        return params


def build_url(query: SearchQuery, base: str = BASE) -> str:
    return f"{base}{SEARCH_PATH}?{urllib.parse.urlencode(query.as_params())}"


def slugify(value: str) -> str:
    """Titel in die Schreibweise der Portaladresse bringen."""
    text = normalize(value)
    text = text.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
    text = text.replace("ß", "ss")
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-")[:80]


def web_url(source_id: str | int, title: str = "") -> str:
    """Oeffentliche Adresse der Anzeige (Slug und Nummer wie im Portal)."""
    slug = slugify(title)
    if slug:
        return f"{WEB_BASE}/job/{slug}/{source_id}"
    return f"{WEB_BASE}/job/{source_id}"


def _pick(item: dict[str, Any], *names: str) -> Any:
    """Erster gesetzter Wert - die Suche schreibt camelCase, die Detailantwort
    snake_case; beide Wege lesen dieselben Angaben."""
    for name in names:
        value = item.get(name)
        if value is not None and value != "":
            return value
    return ""


def _as_int(value: Any) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return 0


def _first_coordinate(item: dict[str, Any]) -> tuple[float | None, float | None]:
    coordinates = item.get("coordinates") or []
    if isinstance(coordinates, list):
        for entry in coordinates:
            if not isinstance(entry, dict):
                continue
            try:
                return float(entry.get("latitude")), float(entry.get("longitude"))
            except (TypeError, ValueError):
                continue
    return None, None


def _contact_block_person(value: str, company: str = "") -> str:
    """Ansprechperson aus dem Kontaktblock auch in der Form «Halter Reto».

    ostjob.ch schreibt Namen im Kontaktblock oft «Nachname Vorname» (etwa
    «Halter Reto»). Bekannte Vor- und Nachnamen ergeben die Anrede; ohne
    klare Namen bleibt das Ergebnis leer.
    """
    plain = strip_html(value)
    if not plain:
        return ""
    company_key = normalize(company)
    for line in plain.splitlines():
        clean = " ".join(line.split()).strip(" ,;:-")
        if not clean:
            continue
        key = normalize(clean)
        if company_key and (
            key == company_key or company_key.startswith(f"{key} ")
        ):
            continue
        tokens = clean.split()
        if len(tokens) != 2:
            continue
        first, second = tokens
        # Normale Schreibweise «Vorname Nachname».
        if is_first_name(first) and is_last_name(second):
            gender = gender_of(first)
            if gender:
                surname = last_name(second) or second
                return f"{'Herr' if gender == 'm' else 'Frau'} {surname}"
        # Vertauschte Schreibweise «Nachname Vorname».
        if is_last_name(first) and is_first_name(second):
            gender = gender_of(second)
            if gender:
                surname = last_name(first) or first
                return f"{'Herr' if gender == 'm' else 'Frau'} {surname}"
    return ""


def _street(company: dict[str, Any], item: dict[str, Any]) -> str:
    """Strasse samt Hausnummer der Firma, wie sie das Portal mitgibt."""
    street = str(
        _pick(item, "workplaceStreet", "workplace_street")
        or company.get("street")
        or ""
    ).strip()
    number = company.get("houseNumber") or company.get("house_number")
    return _street_with_number(street, number)


def parse_vacancy(
    item: dict[str, Any],
    home: tuple[float, float] | None = None,
) -> Job:
    """Eine Anzeige aus der Portalantwort in ein Job-Objekt uebersetzen."""
    company = item.get("company") if isinstance(item.get("company"), dict) else {}
    company = company or {}
    source_id = str(item.get("id") or item.get("externalId") or "").strip()
    lat, lng = _first_coordinate(item)
    distance = None
    if home is not None and lat is not None and lng is not None:
        distance = haversine_km(home[0], home[1], lat, lng)

    parts = [
        strip_html(_pick(item, "aiSummary", "ai_summary")),
        strip_html(_pick(item, "activity")),
        strip_html(_pick(item, "requirements")),
        strip_html(_pick(item, "offer")),
    ]
    description = "\n\n".join(part for part in parts if part).strip()
    if not description:
        description = strip_html(
            _pick(item, "companyDescription", "company_description")
        )

    cantons = _pick(item, "cantons", "canton") or []
    canton = ", ".join(str(part) for part in cantons if part) if isinstance(cantons, list) else str(cantons)
    contact_parts: list[str] = []
    application_parts: list[str] = []
    for key in (
        "contact",
        "applicationContact",
        "application_contact",
        "companyDescription",
        "company_description",
    ):
        value = _pick(item, key)
        if value:
            plain = strip_html(value)
            contact_parts.append(plain)
            if key in {
                "contact",
                "applicationContact",
                "application_contact",
            }:
                application_parts.append(plain)
    contact_block = "\n".join(contact_parts)
    application_block = "\n".join(application_parts)
    contact_email = ""
    for candidate in emails(contact_block):
        contact_email = candidate
        break

    published = _pick(
        item,
        "dateFirstPublished",
        "date_first_published",
        "dateActualization",
        "date_actualization",
        "updatedAt",
        "updated_at",
    )
    parsed = parse_date(str(published))
    if parsed is None:
        parsed = date.today()
    title = strip_html(_pick(item, "title")) or "Ohne Titel"
    keywords = split_terms(_pick(item, "keywords"))
    if not keywords:
        # Die Detailantwort nennt statt Stichworten die Kategorien.
        categories = item.get("categories") or []
        if isinstance(categories, list):
            keywords = [
                strip_html(entry.get("title"))
                for entry in categories
                if isinstance(entry, dict) and entry.get("title")
            ]

    workplace_city_raw = str(
        _pick(item, "workplaceCity", "workplace_city") or ""
    ).strip()
    place_raw = workplace_city_raw or str(company.get("city") or "")
    city = clean_place(place_raw)
    company_city = clean_place(str(company.get("city") or ""))
    # Arbeitsort und Firmensitz: Strasse und PLZ der Firma gehören nur zur
    # Stelle, wenn beide in derselben Gemeinde liegen. Sonst stehen dort die
    # Angaben des Hauptsitzes («Wassermatte 3, 6210 Sursee» bei einer Stelle
    # in Altstätten), und Kanton und Arbeitsweg werden falsch.
    same_place = (
        not city or not company_city or normalize(city) == normalize(company_city)
    )
    street = _clean_street(_pick(item, "workplaceStreet", "workplace_street"))
    zip_code = clean_zip(_pick(item, "workplaceZip", "workplace_zip") or "")
    if not street and same_place:
        street = _street(company, item)
    if not zip_code and same_place:
        zip_code = clean_zip(company.get("zip") or "")
    # «St. Gallen (Neumarkt 4)»: der Ort nennt die Strasse in der Klammer.
    street = street or bracket_street(place_raw)

    work_parts = (street, zip_code, city)
    block_parts = contact_address_from_text(application_block)
    company_parts = _company_address(company)
    if any(block_parts):
        contact_parts = merge_address_parts(block_parts, company_parts)
    else:
        contact_parts = company_parts
    work_parts, contact_parts = reconcile_addresses(work_parts, contact_parts)
    street, zip_code, city = work_parts
    contact_street, contact_zip, contact_city = contact_parts
    company_name = str(
        _pick(item, "companyName", "company_name") or company.get("name") or ""
    ).strip()
    return Job(
        id=f"ostjob:{source_id}",
        source="ostjob",
        source_id=source_id,
        title=title,
        company=company_name,
        city=city,
        zip=zip_code,
        street=street,
        canton=canton,
        workload=format_workload(
            _pick(item, "typeValueMin", "type_value_min"),
            _pick(item, "typeValueMax", "type_value_max"),
        ),
        workload_min=_as_int(_pick(item, "typeValueMin", "type_value_min")),
        workload_max=_as_int(_pick(item, "typeValueMax", "type_value_max")),
        url=web_url(source_id, title),
        apply_url=str(
            _pick(
                item,
                "urlApplication",
                "url_application",
                "urlDescription",
                "url_description",
            )
        ).strip(),
        contact_email=contact_email,
        contact_name=(
            contact_person(contact_block)
            or contact_name(contact_block)
            or _contact_block_person(contact_block, company_name)
        ),
        contact_street=contact_street,
        contact_zip=contact_zip,
        contact_city=contact_city,
        published=parsed.isoformat(),
        description=description,
        keywords=keywords,
        distance_km=distance,
        home_office=bool(_pick(item, "homeOffice", "home_office")),
        raw=item,
    )


class OstjobClient:
    """Duenner Client fuer die Portalsuche."""

    def __init__(
        self,
        timeout: float = 25.0,
        fetch: Callable[[str, float], bytes] | None = None,
    ) -> None:
        self.timeout = timeout
        self.fetch = fetch or _fetch_bytes

    def search(self, query: SearchQuery) -> dict[str, Any]:
        url = build_url(query)
        try:
            raw = self.fetch(url, self.timeout)
        except urllib.error.HTTPError as exc:
            raise OstjobError(f"ostjob.ch antwortet mit Fehler {exc.code}.") from exc
        except (urllib.error.URLError, OSError) as exc:
            raise OstjobError(f"ostjob.ch ist nicht erreichbar: {exc}") from exc
        try:
            payload = json.loads(raw.decode("utf-8", errors="replace"))
        except ValueError as exc:
            raise OstjobError("ostjob.ch lieferte keine verwertbare Antwort.") from exc
        if not isinstance(payload, dict):
            raise OstjobError("ostjob.ch lieferte ein unerwartetes Format.")
        return payload

    def places(self, term: str, limit: int = 12) -> list[PlaceOption]:
        """Orte zu einem Suchwort holen - fuer Ort, Kennung und Ortswert.

        Kantone und Bezirke nennt das Portal ohne Kennung; sie taugen nicht
        fuer die Suchfelder und fallen weg. Ohne Treffer bleibt die Liste leer.
        """
        text = (term or "").strip()
        if not text:
            return []
        params = urllib.parse.urlencode(
            {"term": text, "limit": max(1, min(50, int(limit)))}
        )
        url = f"{BASE}{PLACE_PATH}?{params}"
        try:
            raw = self.fetch(url, self.timeout)
        except urllib.error.HTTPError as exc:
            raise OstjobError(f"ostjob.ch antwortet mit Fehler {exc.code}.") from exc
        except (urllib.error.URLError, OSError) as exc:
            raise OstjobError(f"ostjob.ch ist nicht erreichbar: {exc}") from exc
        try:
            payload = json.loads(raw.decode("utf-8", errors="replace"))
        except ValueError as exc:
            raise OstjobError("ostjob.ch lieferte keine verwertbare Antwort.") from exc
        if not isinstance(payload, list):
            raise OstjobError("ostjob.ch lieferte ein unerwartetes Format.")
        options: list[PlaceOption] = []
        for item in payload:
            if not isinstance(item, dict):
                continue
            place = str(item.get("place") or "").strip()
            code = str(item.get("placeCode") or "").strip()
            if not place or not code:
                continue
            options.append(
                PlaceOption(
                    place=place,
                    code=code,
                    latitude=_coordinate(item.get("latitude")),
                    longitude=_coordinate(item.get("longitude")),
                )
            )
        return options

    def vacancy(self, source_id: str | int) -> dict[str, Any]:
        """Eine einzelne Anzeige samt Beschreibung und Kontaktblock holen."""
        key = str(source_id or "").strip()
        if not key.isdigit():
            raise OstjobError("Diese Anzeige hat beim Portal keine Nummer.")
        url = f"{BASE}{DETAIL_PATH.format(source_id=key)}"
        try:
            raw = self.fetch(url, self.timeout)
        except urllib.error.HTTPError as exc:
            if exc.code in (404, 410):
                raise OstjobError(
                    "Die Anzeige ist beim Portal nicht mehr vorhanden."
                ) from exc
            raise OstjobError(f"ostjob.ch antwortet mit Fehler {exc.code}.") from exc
        except (urllib.error.URLError, OSError) as exc:
            raise OstjobError(f"ostjob.ch ist nicht erreichbar: {exc}") from exc
        try:
            payload = json.loads(raw.decode("utf-8", errors="replace"))
        except ValueError as exc:
            raise OstjobError("ostjob.ch lieferte keine verwertbare Antwort.") from exc
        if not isinstance(payload, dict) or not payload.get("id"):
            raise OstjobError("Die Anzeige liess sich nicht lesen.")
        return payload

    def vacancies(
        self,
        query: SearchQuery,
        home: tuple[float, float] | None = None,
    ) -> tuple[list[Job], int]:
        payload = self.search(query)
        items = payload.get("items") or []
        jobs = [parse_vacancy(item, home) for item in items if isinstance(item, dict)]
        jobs = [job for job in jobs if job.source_id]
        try:
            total_pages = int(payload.get("pages") or 0)
        except (TypeError, ValueError):
            total_pages = 0
        return jobs, total_pages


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


def home_coordinates(settings: Settings) -> tuple[float, float] | None:
    try:
        lat = float(settings.text("search.lat").replace(",", "."))
        lng = float(settings.text("search.lng").replace(",", "."))
    except ValueError:
        return None
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return None
    return lat, lng


def queries_from_settings(settings: Settings) -> list[SearchQuery]:
    place, code, value = settings.place_params()
    radius = int(settings.number("search.radius_km", 25) or 0)
    page_size = int(settings.number("search.page_size", 25) or 25)
    order = settings.text("search.order", "by_relevance") or "by_relevance"
    lat = settings.text("search.lat")
    lng = settings.text("search.lng")
    terms = settings.search_terms() or [""]
    return [
        SearchQuery(
            query=term,
            place=place,
            place_code=code,
            place_value=value,
            radius_km=radius,
            lat=lat,
            lng=lng,
            page=1,
            page_size=page_size,
            order=order,
        )
        for term in terms
    ]


def workload_overlaps(job: Job, minimum: int, maximum: int) -> bool:
    """Passt das Pensum der Anzeige in den gewuenschten Bereich?"""
    if minimum <= 0 and maximum <= 0:
        return True
    low = job.workload_min or job.workload_max or 0
    high = job.workload_max or job.workload_min or 0
    if low == 0 and high == 0:
        return True  # Angabe fehlt - nicht aussortieren
    if low > high:
        low, high = high, low
    wanted_low = minimum if minimum > 0 else 0
    wanted_high = maximum if maximum > 0 else 100
    return high >= wanted_low and low <= wanted_high


def job_matches(
    job: Job,
    settings: Settings,
    reference: date | None = None,
) -> bool:
    """Alle harten Filter aus den Einstellungen auf eine Anzeige anwenden."""
    reference = reference or date.today()
    minimum = int(settings.number("search.workload_min", 0) or 0)
    maximum = int(settings.number("search.workload_max", 100) or 100)
    if not workload_overlaps(job, minimum, maximum):
        return False

    max_commute = settings.number("search.max_commute_km", 0)
    if max_commute > 0 and job.distance_km is not None:
        if job.distance_km > max_commute:
            return False

    cantons = [normalize(item) for item in settings.canton_filter()]
    if cantons and job.canton:
        if not any(normalize(canton) in job.canton.lower() for canton in cantons):
            return False

    haystack = normalize(job.haystack())
    for term in settings.excluded_terms():
        if normalize(term) in haystack:
            return False

    max_age = int(settings.number("search.max_age_days", 0) or 0)
    if max_age > 0:
        published = parse_date(job.published)
        if published is not None and published < reference - timedelta(days=max_age):
            return False
    return True


def search_jobs(
    settings: Settings,
    client: OstjobClient | None = None,
    now: datetime | None = None,
    *,
    max_queries: int | None = None,
) -> list[Job]:
    """Alle Suchbegriffe abarbeiten und harte Filter anwenden."""
    client = client or OstjobClient()
    moment = now or datetime.now(timezone.utc)
    reference = moment.date()
    home = home_coordinates(settings)
    max_pages = max(1, int(settings.number("search.max_pages", 1) or 1))
    queries = queries_from_settings(settings)
    if max_queries:
        queries = queries[:max_queries]

    seen: set[str] = set()
    result: list[Job] = []
    for base in queries:
        for page in range(1, max_pages + 1):
            query = replace(base, page=page)
            try:
                jobs, total_pages = client.vacancies(query, home)
            except OstjobError:
                if page == 1:
                    raise
                break
            for job in jobs:
                if job.id in seen:
                    continue
                seen.add(job.id)
                if job_matches(job, settings, reference):
                    result.append(job)
            if total_pages and page >= total_pages:
                break
    # Neueste zuerst; bei gleichem Datum bleibt die Reihenfolge des Portals.
    result.sort(key=lambda item: item.published or "", reverse=True)
    log.info("ostjob: %d Stellen nach dem Filtern", len(result))
    return result
