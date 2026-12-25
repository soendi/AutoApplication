"""Stellen von JobScout24 holen.

JobScout24 gehoert zu JobCloud und zeigt dieselben Inserate wie jobs.ch - oft
unter derselben Kennung. Die Suchseite ``/de/jobs/`` und die Detailseite
``/de/job/<id>/`` sind laut ``robots.txt`` fuer den Abruf erlaubt. Gesperrt
sind Konten, Bewerbungs- und Profilseiten sowie gefilterte Suchadressen mit
``employment_grade_*``, ``page_size``, ``publication_date`` und
``work_languages``. Deshalb wird nur mit ``term``, ``location`` und ``page``
gesucht; Pensum, Arbeitsweg, Kantone, Ausschluss-Stichworte und Alter filtert
das Programm selbst - wie bei ostjob.ch.

Die Suchseite liefert je Treffer Titel, Firma, Ort, Pensum, Vertragsart und
das Alter der Anzeige, aber keinen Text. Den vollen Inseratstext, die Adresse
mit Strasse und PLZ, die Koordinaten, das Publikationsdatum und die Frist
nennt die Detailseite als schema.org-``JobPosting``. Erst damit stehen
dieselben Angaben bereit wie bei ostjob.ch (Beschreibung, Kontakt,
Bewerbungsweg, Arbeitsweg).
"""

from __future__ import annotations

import html as html_module
import json
import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable

from . import geocode
from .config import Settings
from .models import Job
from .routing import workplace_missing
from .ostjob import (
    bracket_street,
    clean_place,
    clean_zip,
    contact_address_from_text,
    distance_limit_km,
    home_coordinates,
    job_matches,
    merge_address_parts,
    reconcile_addresses,
)
from .text import (
    canton_name,
    contact_name,
    contact_person,
    emails,
    format_workload,
    haversine_km,
    normalize,
    parse_date,
    strip_html,
)

log = logging.getLogger(__name__)

BASE = "https://www.jobscout24.ch"
SEARCH_PATH = "/de/jobs/"
DETAIL_PATH = "/de/job/{source_id}/"
# Höflich bleiben: eine Anfrage im Abstand von rund einer Sekunde.
DELAY = 0.9
HEADERS = {
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "de-CH,de;q=0.9,en;q=0.8",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
}

_CARD = 'data-testid="vacancy-search-result"'
_LINK = re.compile(r'href="(?:https://www\.jobscout24\.ch)?/de/job/([0-9a-fA-F-]{36})/"')
_TITLE = re.compile(r"<h2[^>]*>(.*?)</h2>", re.S)
_COMPANY_BLOCK = re.compile(r"grid-area_companydetails.*?</div>", re.S)
_PARAGRAPH = re.compile(r"<p[^>]*>(.*?)</p>", re.S)
_SNIPPET = re.compile(r'data-slot="description"[^>]*>(.*?)</div>', re.S)
_BADGE = re.compile(r'badge badge--size_default[^>]*>(.*?)</div>', re.S)
_TAGS = re.compile(r"<[^>]+>")
_LD = re.compile(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', re.S)
# Rückfall ohne JobPosting: Überschrift, Firmenlink und Zusammenfassung.
_H1 = re.compile(r"<h1[^>]*>(.*?)</h1>", re.S)
_COMPANY_LINK = re.compile(
    r'<a[^>]+href="[^"]*/company/[^"]*"[^>]*>(.*?)</a>', re.S
)
_SUMMARY_VALUE = re.compile(r'<p class="text grid-c_1">([^<]{1,60})</p>')
_RSC_PLACE = re.compile(r'place:"([^"]{2,60})",postalCode:"(\d{4})"')
_MAILTO = re.compile(r'href="mailto:([^"?]+)')
_PUBLISHED = re.compile(r"Veröffentlicht\s+([^<·|]{1,40})")
# Ab hier folgen Anzeigen anderer Firmen und Suchvorschläge.
_SIMILAR = re.compile(r"<h2[^>]*>\s*Ähnliche Stellen\s*</h2>", re.IGNORECASE)
_CITY_SUFFIX = re.compile(r"^(.*?)[\s,(]+([A-Z]{2})\)?\s*$")
_RELATIVE = re.compile(
    r"vor\s+(\d+)\s*"
    r"(tag|tage|tagen|woche|wochen|monat|monaten|stunde|stunden)"
)
_WORKLOAD = re.compile(r"(\d{1,3})\s*(?:[-–]\s*(\d{1,3}))?\s*%")
_CONTACT_HEADING = re.compile(
    r"^\s*(?:(?:ihr|ihre)\s+)?"
    r"(?:kontakt|ansprechperson|ansprechpartner(?:in)?|kontaktperson)"
    r"\s*:?\s*$",
    re.IGNORECASE,
)
# Bewerbungs- oder Kontaktaufruf im Fliesstext, etwa «Schicken Sie Ihre
# Bewerbung an Frau Meier, Firma AG, Weg 1, 9000 St. Gallen.»
_PROSE_CONTACT_CUE = re.compile(
    r"\b(?:bewerb\w*|anschreiben|unterlagen|kontakt\w*|ansprech\w*|"
    r"auskunft|auskünfte|fragen|senden|schicken|zusenden|einreichen|"
    r"richten|zustellen|adressieren)\b",
    re.IGNORECASE,
)


class Jobscout24Error(RuntimeError):
    """Abruf bei JobScout24 fehlgeschlagen - Meldung fuer die Oberflaeche."""


def _clean(fragment: str) -> str:
    """HTML-Fragment als reiner Text, Leerraum zusammengefasst."""
    text = _TAGS.sub(" ", fragment or "")
    text = html_module.unescape(text).replace("\u00a0", " ")
    return re.sub(r"\s+", " ", text).strip()


def town(settings: Settings) -> str:
    """Ortsname fuer die Suche - ohne PLZ und Kantonskuerzel.

    In den Einstellungen steht der Ort in der Form von ostjob.ch, etwa
    ``Balgach 9436 (SG)``. JobScout24 kennt nur den Namen.
    """
    raw = settings.text("search.place") or settings.text("search.place_value")
    match = re.match(r"^\s*([^\d(]+)", raw or "")
    value = (match.group(1) if match else raw or "").strip(" ,-–")
    return re.sub(r"\s+", " ", value)


def parse_relative_date(text: str, reference: date | None = None) -> str:
    """«Vor 2 Wochen» in ein Datum uebersetzen; sonst leer."""
    value = _clean(text).casefold()
    if not value:
        return ""
    reference = reference or date.today()
    if "heute" in value or "soeben" in value or "gerade" in value:
        return reference.isoformat()
    if "gestern" in value:
        return (reference - timedelta(days=1)).isoformat()
    match = _RELATIVE.search(value)
    if not match:
        return ""
    number = int(match.group(1))
    unit = match.group(2)
    if unit.startswith(("stunde",)):
        days = 0
    elif unit.startswith(("tag",)):
        days = number
    elif unit.startswith(("woche",)):
        days = number * 7
    else:
        days = number * 30
    return (reference - timedelta(days=days)).isoformat()


def workload_range(text: str) -> tuple[int, int]:
    """Pensum aus «80-100%» oder «100%» lesen; sonst (0, 0)."""
    match = _WORKLOAD.search(text or "")
    if not match:
        return 0, 0
    low = int(match.group(1))
    high = int(match.group(2) or low)
    if low > high:
        low, high = high, low
    return max(0, min(100, low)), max(0, min(100, high))


def split_city(value: str) -> tuple[str, str]:
    """Ort und Kanton trennen.

    Die Suchseite schreibt den Kanton nur bei mehrdeutigen Orten dazu
    (``Wangen SZ``). Steht dort kein bekanntes Kuerzel, bleibt der Kanton
    leer - geraten wird nichts.
    """
    text = _clean(value)
    match = _CITY_SUFFIX.match(text)
    if match:
        code = match.group(2)
        canton = canton_name(code)
        if canton != code:
            city = clean_place(match.group(1).strip(" ,-–"))
            if city:
                return city, canton
    return clean_place(text), ""


def _card_job(block: str, reference: date) -> Job | None:
    """Eine Trefferkarte der Suchseite als Stellenanzeige."""
    link = _LINK.search(block)
    if link is None:
        return None
    source_id = link.group(1)
    title_match = _TITLE.search(block)
    title = _clean(title_match.group(1)) if title_match else ""
    if not title:
        return None
    company = ""
    city = ""
    canton = ""
    street = ""
    company_block = _COMPANY_BLOCK.search(block)
    if company_block is not None:
        paragraphs = [_clean(item) for item in _PARAGRAPH.findall(company_block.group(0))]
        paragraphs = [item for item in paragraphs if item]
        company = paragraphs[0] if paragraphs else ""
        if len(paragraphs) > 1:
            city, canton = split_city(paragraphs[1])
            # «St. Gallen (Neumarkt 4)»: die Klammer nennt die Strasse. Sie
            # wird gleich mitgespeichert; sonst füllt später das Telefonbuch
            # eine fremde Strasse ein.
            street = bracket_street(paragraphs[1])
    snippet_match = _SNIPPET.search(block)
    snippet = _clean(snippet_match.group(1)) if snippet_match else ""
    badges = [_clean(item) for item in _BADGE.findall(block)]
    workload_text = next((item for item in badges if "%" in item), "")
    published = next(
        (found for item in badges if (found := parse_relative_date(item, reference))),
        "",
    )
    low, high = workload_range(workload_text)
    url = f"{BASE}{DETAIL_PATH.format(source_id=source_id)}"
    return Job(
        id=f"jobscout24:{source_id}",
        source="jobscout24",
        source_id=source_id,
        title=title,
        company=company,
        city=city,
        street=street,
        contact_street=street,
        contact_zip="",
        contact_city=city,
        canton=canton,
        workload=format_workload(low, high),
        workload_min=low,
        workload_max=high,
        url=url,
        apply_url=url,
        published=published,
        description=snippet,
        raw={
            "urlApplication": url,
            # Der Text der Karte ist nur ein Auszug; die Detailseite fehlt noch.
            "jobscout24": {"detail_pending": True},
        },
    )


def parse_results(text: str, reference: date | None = None) -> list[Job]:
    """Alle Trefferkarten einer Suchseite in Stellenanzeigen uebersetzen."""
    reference = reference or date.today()
    jobs: list[Job] = []
    for block in (text or "").split(_CARD)[1:]:
        job = _card_job(block, reference)
        if job is not None:
            jobs.append(job)
    return jobs


def _walk(value: Any) -> list[dict[str, Any]]:
    """Alle Objekte eines JSON-LD-Dokuments, auch unter ``@graph``."""
    if isinstance(value, list):
        found: list[dict[str, Any]] = []
        for item in value:
            found.extend(_walk(item))
        return found
    if isinstance(value, dict):
        return [value] + _walk(value.get("@graph"))
    return []


def jobposting(html: str) -> dict[str, Any] | None:
    """Das schema.org-``JobPosting`` einer Detailseite."""
    for block in _LD.findall(html or ""):
        try:
            data = json.loads(html_module.unescape(block))
        except ValueError:
            continue
        for item in _walk(data):
            if item.get("@type") == "JobPosting":
                return item
    return None


def parse_detail(
    html: str, source_id: str = "", reference: date | None = None
) -> Job | None:
    """Die Detailseite als vollstaendige Stellenanzeige."""
    posting = jobposting(html)
    if posting is None:
        return None
    reference = reference or date.today()
    identifier = posting.get("identifier") if isinstance(posting.get("identifier"), dict) else {}
    key = str((identifier or {}).get("value") or source_id or "").strip()
    title = _clean(str(posting.get("title") or ""))
    if not title:
        return None
    description = str(posting.get("description") or "").strip()
    organization = posting.get("hiringOrganization")
    organization = organization if isinstance(organization, dict) else {}
    location = posting.get("jobLocation")
    location = location if isinstance(location, dict) else {}
    address = location.get("address")
    address = address if isinstance(address, dict) else {}
    geo = location.get("geo")
    geo = geo if isinstance(geo, dict) else {}
    raw_city = str(address.get("addressLocality") or "")
    # Fehlt die Strasse im Datensatz, nennt sie oft die Klammer des Ortes.
    street = str(address.get("streetAddress") or "").strip() or bracket_street(
        raw_city
    )
    raw_city = _locality_without_street(raw_city, street)
    street = _real_street(street)
    city, canton = split_city(raw_city)
    work_parts = (street, clean_zip(address.get("postalCode")), city)
    no_workplace = not any(work_parts)

    org_address = organization.get("address")
    org_address = org_address if isinstance(org_address, dict) else {}
    org_locality_raw = str(org_address.get("addressLocality") or "")
    org_street = str(org_address.get("streetAddress") or "").strip()
    if not org_street:
        org_street = bracket_street(org_locality_raw)
    org_street = _real_street(org_street)
    org_locality = _locality_without_street(org_locality_raw, org_street)
    org_city, _ = split_city(org_locality)
    org_parts = (
        org_street,
        clean_zip(org_address.get("postalCode")),
        org_city,
    )
    # Die Anschrift im Kontaktblock steht naeher an der Bewerbung als die
    # Adresse der Organisation. Fehlt der Block, gilt die Organisationsadresse.
    contact_parts = _contact_address_from_description(description)
    if any(contact_parts):
        contact_parts = merge_address_parts(contact_parts, org_parts)
    else:
        contact_parts = org_parts
    if any(contact_parts):
        work_parts, contact_parts = reconcile_addresses(work_parts, contact_parts)
    else:
        contact_parts = work_parts
    street, work_zip, city = work_parts
    contact_street, contact_zip, contact_city = contact_parts
    region = str(address.get("addressRegion") or "").strip()
    if region:
        canton = canton_name(region)
    low, high = workload_range(str(posting.get("workHours") or ""))
    parsed = parse_date(str(posting.get("datePosted") or ""))
    published = (parsed or reference).isoformat()
    url = str(posting.get("url") or "").strip() or (
        f"{BASE}{DETAIL_PATH.format(source_id=key)}" if key else ""
    )
    contact_email = next(iter(emails(description)), "")
    keywords = [
        str(item).strip()
        for item in (
            posting.get("occupationalCategory"),
            posting.get("industry"),
        )
        if item and str(item).strip()
    ]
    skills = posting.get("skills")
    if isinstance(skills, list):
        keywords.extend(str(item).strip() for item in skills if str(item).strip())
    return Job(
        id=f"jobscout24:{key}",
        source="jobscout24",
        source_id=key,
        title=title,
        company=_clean(str(organization.get("name") or "")),
        city=city,
        zip=work_zip,
        street=street,
        contact_street=contact_street,
        contact_zip=contact_zip,
        contact_city=contact_city,
        canton=canton,
        workload=format_workload(low, high),
        workload_min=low,
        workload_max=high,
        url=url,
        apply_url=url,
        contact_email=contact_email,
        contact_name=contact_person(description) or contact_name(description),
        published=published,
        description=description,
        keywords=keywords,
        home_office=bool(
            posting.get("jobLocationType")
            or "homeoffice" in description.casefold()
        ),
        raw={
            "urlApplication": url,
            "jobscout24": {
                "employment_type": posting.get("employmentType") or "",
                "valid_through": posting.get("validThrough") or "",
                "industry": posting.get("industry") or "",
                "category": posting.get("occupationalCategory") or "",
                "no_workplace": no_workplace,
                "latitude": geo.get("latitude"),
                "longitude": geo.get("longitude"),
            },
        },
    )


def without_similar_jobs(html: str) -> str:
    """Die Anzeigeseite ohne «Ähnliche Stellen».

    Darunter stehen Anzeigen anderer Firmen mit eigener Adresse und eigenem
    Kontakt. Wer die ganze Seite liest, übernimmt deren Angaben: Aus einer
    Stelle in Rorschach wurde so schon «Bolligenstrasse 111, 3000 Bern».
    """
    page = html or ""
    match = _SIMILAR.search(page)
    return page[: match.start()] if match else page


def webpage_data(html: str) -> dict[str, Any]:
    """Der schema.org-``WebPage``-Block einer Detailseite."""
    for block in _LD.findall(html or ""):
        try:
            data = json.loads(html_module.unescape(block))
        except ValueError:
            continue
        for item in _walk(data):
            if item.get("@type") == "WebPage":
                return item
    return {}


def _summary_value(page: str, label: str) -> str:
    """Wert der Zusammenfassung: «Pensum» → «100%», «Standort(e)» → «9400»."""
    start = page.find(f">{label}<")
    if start < 0:
        return ""
    match = _SUMMARY_VALUE.search(page[start : start + 700])
    return _clean(match.group(1)) if match else ""


def _real_street(value: str) -> str:
    """Eine Strasse braucht Buchstaben und eine Hausnummer.

    «Pizolcenter Restaurant» ist ein Ortsteil und keine Strasse; solche
    Angaben werden leer gelassen, damit das Telefonbuch die Adresse sucht.
    """
    text = _clean(value)
    if not text:
        return ""
    if not re.search(r"[A-Za-zÄÖÜäöüß]", text) or not re.search(r"\d", text):
        return ""
    return text


def _contact_address_from_description(description: str) -> tuple[str, str, str]:
    """Kontaktanschrift aus Kontaktblock oder Bewerbungssatz lesen.

    Zuerst gilt der Block unter «Kontakt» oder «Ansprechperson». Fehlt er,
    zaehlt ein Bewerbungs- oder Kontaktaufruf im Fliesstext, etwa «Schicken
    Sie Ihre Bewerbung an Frau Meier, Firma AG, Weg 1, 9000 St. Gallen.».
    Eine Adresse ohne solchen Hinweis, etwa ein Standort im Text, bleibt
    aussen vor.
    """
    plain = strip_html(description)
    if not plain:
        return "", "", ""
    lines = plain.splitlines()
    for index in range(len(lines) - 1, -1, -1):
        if _CONTACT_HEADING.match(lines[index]):
            found = contact_address_from_text("\n".join(lines[index:]))
            if all(found):
                return found
    for paragraph in re.split(r"\n\s*\n", plain):
        for cue in _PROSE_CONTACT_CUE.finditer(paragraph):
            window = paragraph[cue.start() : cue.start() + 400]
            found = contact_address_from_text(window)
            if all(found):
                return found
    return "", "", ""


def _locality_without_street(locality: str, street: str) -> str:
    """Ort ohne die Strasse, die das Portal angehaengt hat.

    JobScout24 schreibt bei manchen Anzeigen «Rickenbach bei Wil -
    Breitestrasse 4» oder «Mels Pizolcenter Restaurant» als Ort. Die Strasse
    steht schon im Feld «Strasse» und gehoert nicht in den Ort.
    """
    text = _clean(locality)
    street = _clean(street)
    if not text or not street:
        return text
    low_text = text.casefold()
    low_street = street.casefold()
    if " - " in text:
        left, right = text.split(" - ", 1)
        if low_street in right.casefold() or right.casefold() in low_street:
            text = left.strip(" ,-–")
            low_text = text.casefold()
    if low_text.endswith(low_street):
        shortened = text[: len(text) - len(street)].strip(" ,-–")
        if shortened:
            text = shortened
    return text


def _summary_location(page: str) -> tuple[str, str, str]:
    """Strasse, PLZ und Ort aus der Zusammenfassung «Standort(e)» lesen."""
    start = page.find(">Standort(e)<")
    if start < 0:
        return "", "", ""
    block = page[start : start + 1400]
    end = block.find("</li>")
    if end >= 0:
        block = block[:end]
    parts = [
        _clean(part).strip(" ,-–")
        for part in _SUMMARY_VALUE.findall(block)
    ]
    parts = [part for part in parts if part]
    for index, part in enumerate(parts):
        match = re.search(r"\b(\d{4})\b", part)
        if match is None:
            continue
        zip_code = match.group(1)
        before = part[: match.start()].strip(" ,-–")
        after = part[match.end() :].strip(" ,-–")
        raw_street = before or (parts[index - 1] if index else "")
        street = _real_street(raw_street)
        city = _locality_without_street(after, raw_street)
        return street, zip_code, city
    if parts:
        return "", clean_zip(parts[0]), ""
    return "", "", ""


def _title_place(page: str) -> str:
    """Ort aus dem Seitentitel: «… bei Firma in Rorschach | JobScout24»."""
    match = re.search(r"<title[^>]*>(.*?)</title>", page, re.S)
    text = _clean(match.group(1)) if match else ""
    match = re.search(r"\bin\s+([^|–-]{2,60})\s*\|\s*JobScout24", text)
    return clean_place(match.group(1)) if match else ""


def parse_detail_text(
    html: str, source_id: str = "", reference: date | None = None
) -> Job | None:
    """Anzeige ohne JobPosting aus dem sichtbaren Text lesen.

    Manche Anzeigen liefern keinen schema.org-``JobPosting``-Block. Titel,
    Firma, Standort, Pensum und Text stehen trotzdem auf der Seite: Sie
    kommen aus der Überschrift, dem Firmenlink, der Zusammenfassung und dem
    ``WebPage``-Block. Ohne Titel bleibt es leer; geraten wird nichts.
    """
    reference = reference or date.today()
    page = without_similar_jobs(html or "")
    title_match = _H1.search(page)
    title = _clean(title_match.group(1)) if title_match else ""
    if not title:
        return None
    company_match = _COMPANY_LINK.search(page)
    company = _clean(company_match.group(1)) if company_match else ""
    street, zip_code, summary_city = _summary_location(page)
    if not zip_code:
        zip_code = clean_zip(_summary_value(page, "Standort(e)"))
    place = ""
    for place_match in _RSC_PLACE.finditer(page):
        if not zip_code or place_match.group(2) == zip_code:
            place = place_match.group(1)
            break
    place = place or summary_city or _title_place(page)
    city, canton = split_city(place)
    low, high = workload_range(_summary_value(page, "Pensum"))
    block = webpage_data(page)
    description = str(block.get("description") or "").strip()
    if not description:
        # Ohne WebPage-Block bleibt der sichtbare Text der Seite.
        description = _clean(page)
    contact_street, contact_zip, contact_city = _contact_address_from_description(
        description
    )
    no_workplace = not any((street, zip_code, city))
    if any((contact_street, contact_zip, contact_city)):
        work_parts, contact_parts = reconcile_addresses(
            (street, zip_code, city),
            (contact_street, contact_zip, contact_city),
        )
        street, zip_code, city = work_parts
        contact_street, contact_zip, contact_city = contact_parts
    else:
        contact_street, contact_zip, contact_city = street, zip_code, city
    contact_email = ""
    for match in _MAILTO.finditer(page):
        candidate = html_module.unescape(match.group(1)).strip()
        if candidate and "jobscout24" not in candidate.casefold():
            contact_email = candidate
            break
    published_match = _PUBLISHED.search(page)
    published = ""
    if published_match is not None:
        published = parse_relative_date(published_match.group(1), reference)
    key = (source_id or "").strip()
    url = f"{BASE}{DETAIL_PATH.format(source_id=key)}" if key else ""
    return Job(
        id=f"jobscout24:{key}",
        source="jobscout24",
        source_id=key,
        title=title,
        company=company,
        city=city,
        zip=zip_code,
        street=street,
        contact_street=contact_street,
        contact_zip=contact_zip,
        contact_city=contact_city,
        canton=canton,
        workload=format_workload(low, high),
        workload_min=low,
        workload_max=high,
        url=url,
        apply_url=url,
        contact_email=contact_email or next(iter(emails(description)), ""),
        contact_name=contact_person(description) or contact_name(description),
        published=published or reference.isoformat(),
        description=description,
        home_office=bool("homeoffice" in description.casefold()),
        raw={
            "urlApplication": url,
            # Dieser Datensatz stammt aus dem sichtbaren Text, nicht aus
            # einem JobPosting; der Neuabruf kennt keine Koordinaten.
            "jobscout24": {
                "detail_fallback": True,
                "no_workplace": no_workplace,
            },
        },
    )


def detail_job(
    html: str,
    source_id: str = "",
    home: tuple[float, float] | None = None,
    reference: date | None = None,
) -> Job | None:
    """Detailseite als Anzeige, mit Arbeitsweg ab der eigenen Adresse.

    Fehlt der JobPosting-Block, liest der Rückfall den sichtbaren Text.
    """
    job = parse_detail(html, source_id=source_id, reference=reference)
    if job is None:
        job = parse_detail_text(html, source_id=source_id, reference=reference)
    if job is None or home is None:
        return job
    raw = job.raw.get("jobscout24") if isinstance(job.raw, dict) else {}
    try:
        lat = float((raw or {}).get("latitude"))
        lng = float((raw or {}).get("longitude"))
    except (TypeError, ValueError):
        return job
    return replace(job, distance_km=haversine_km(home[0], home[1], lat, lng))


GEO_URL = "https://api3.geo.admin.ch/rest/services/api/SearchServer"
GEO_HEADERS = {
    "Accept": "application/json",
    "User-Agent": "AutoApplication (https://github.com/soendi/AutoApplication)",
}


def _fold_place(value: str | None) -> str:
    """Vergleichsform einer Ortschaft («St. Gallen» und «Sankt Gallen»)."""
    text = normalize(value).replace("sankt", "st").replace("saint", "st")
    return re.sub(r"[^a-z0-9]+", "", text)


def _same_place(left: str | None, right: str | None) -> bool:
    """Meinen zwei Ortsangaben dieselbe Ortschaft, auch mit Tippfehler?"""
    return geocode.places_match(left, right)


class PlaceLookup:
    """PLZ, Ort und Koordinaten einer Anzeige ueber das Geoportal.

    Die Adresse im Inserat bleibt massgeblich. Die Abfrage dient nur dazu,
    einen fehlenden Ort zur PLZ zu setzen, eine PLZ zu prüfen, die zu einem
    anderen Ort gehört, und den Arbeitsweg zu errechnen, wenn die Anzeige
    keine Koordinaten mitgibt. Ohne Treffer bleibt alles, wie es im Inserat
    steht – geraten wird nichts.
    """

    def __init__(
        self,
        fetch: Callable[[str, float], bytes] | None = None,
        timeout: float = 10.0,
    ) -> None:
        self.fetch = fetch or self._fetch_bytes
        self.timeout = timeout
        self._places: dict[str, str] = {}
        self._spellings: dict[str, str] = {}
        self._postal_codes: dict[tuple[str, str], list[str]] = {}
        self._coordinates: dict[tuple[str, str], tuple[float, float] | None] = {}

    @staticmethod
    def _fetch_bytes(url: str, timeout: float) -> bytes:
        request = urllib.request.Request(url, headers=GEO_HEADERS)
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()

    # ------------------------------------------------------------------
    def place(self, zip_code: str) -> str:
        """Ortschaft zu einer PLZ; leer ohne Treffer."""
        code = clean_zip(zip_code)
        if not code:
            return ""
        if code not in self._places:
            try:
                found = geocode.place_for_postal_code(
                    code, fetch=self.fetch, timeout=self.timeout
                )
            except (geocode.GeocodeError, OSError):
                found = None
            self._places[code] = clean_place(found or "")
        return self._places[code]

    def spelling(self, name: str) -> str:
        """Amtliche Schreibweise eines Ortes, auch bei Schreibfehlern."""
        key = clean_place(name)
        if not key:
            return ""
        if key not in self._spellings:
            try:
                found = geocode.official_place(
                    key, fetch=self.fetch, timeout=self.timeout
                )
            except (geocode.GeocodeError, OSError):
                found = None
            self._spellings[key] = clean_place(found or "")
        return self._spellings[key]

    def postal_codes(self, street: str, city: str) -> list[str]:
        """PLZ, die zu Strasse und Ort passen - die erste gewinnt."""
        key = (" ".join(street.split()), clean_place(city))
        if not key[0] or not key[1]:
            return []
        if key not in self._postal_codes:
            try:
                found = geocode.postal_codes_for_street(
                    key[0], key[1], fetch=self.fetch, timeout=self.timeout
                )
            except (geocode.GeocodeError, OSError):
                found = []
            self._postal_codes[key] = [clean_zip(code) for code in found if clean_zip(code)]
        return self._postal_codes[key]

    def coordinates(
        self, zip_code: str, city: str
    ) -> tuple[float, float] | None:
        """Koordinaten einer Ortschaft - ueber die PLZ, sonst den Ortsnamen.

        Das Geoportal findet mit ``origins=zipcode`` nur die PLZ allein;
        «9436 Balgach» liefert dort keine Treffer. Gesucht wird deshalb mit
        der PLZ, der Ort im Inserat bleibt fuer den Vergleich aussen vor -
        er kann anders geschrieben sein («Rapperswil-Jona» statt «Jona»).
        """
        code = clean_zip(zip_code)
        place = clean_place(city)
        key = (code, _fold_place(place))
        if key in self._coordinates:
            return self._coordinates[key]
        # Nur die PLZ (oder nur der Ort), nie beides: sonst bleibt die
        # Abfrage leer und der Arbeitsweg fehlt.
        text = code or place
        if not text:
            self._coordinates[key] = None
            return None
        origins = "zipcode" if code else "gazetteer"
        params = urllib.parse.urlencode(
            {
                "searchText": text,
                "type": "locations",
                "origins": origins,
                "limit": 5,
            }
        )
        result: tuple[float, float] | None = None
        try:
            raw = self.fetch(f"{GEO_URL}?{params}", self.timeout)
            payload = json.loads(raw.decode("utf-8", errors="replace"))
        except (OSError, ValueError, urllib.error.URLError):
            payload = {}
        entries = payload.get("results") if isinstance(payload, dict) else None
        for entry in entries if isinstance(entries, list) else []:
            attrs = entry.get("attrs") if isinstance(entry, dict) else None
            if not isinstance(attrs, dict):
                continue
            try:
                if float(entry.get("weight")) > 1000:
                    continue
                latitude = float(attrs.get("lat"))
                longitude = float(attrs.get("lon"))
            except (TypeError, ValueError):
                continue
            label = re.sub(r"<[^>]+>", "", str(attrs.get("label") or ""))
            if code:
                # Die PLZ ist die genauere Angabe. Der Ort im Inserat kann
                # anders geschrieben sein («Rapperswil-Jona» vs «Jona») und
                # wird hier deshalb nicht verglichen.
                if code not in label:
                    continue
            elif place and _fold_place(place) not in _fold_place(label):
                # Ohne PLZ muss der Ort in der Beschriftung stehen, sonst ist
                # es eine andere Gemeinde.
                continue
            result = (latitude, longitude)
            break
        self._coordinates[key] = result
        return result

    def align(
        self, zip_code: str, city: str, street: str = "", verify: bool = True
    ) -> tuple[str, str]:
        """PLZ und Ort, die zusammengehoeren.

        Fehlt der Ort, wird er zur PLZ gesetzt. Ist ``verify`` gesetzt, wird
        zuerst die PLZ nachgeschlagen und der Ort daran geprueft - auch mit
        Tippfehler: «8645 Rapperswi-Jona» heisst «8645 Rapperswil-Jona».
        Gehoert die PLZ zu einer ganz anderen Ortschaft, gilt der Ort aus der
        Anzeige mit seiner eigenen PLZ; laesst sich keine finden, bleibt die
        PLZ weg. So entsteht nie «3123 Mels».
        """
        code = clean_zip(zip_code)
        place = clean_place(city)
        if not code:
            return "", place
        if not place:
            return code, self.place(code)
        if not verify:
            return code, place
        expected = self.place(code)
        if not expected:
            return code, place
        if _same_place(expected, place):
            if _fold_place(expected) == _fold_place(place):
                return code, place
            # Gleiche Gemeinde, anderer Wortlaut: der Schreibfehler weicht
            # der amtlichen Schreibweise, die PLZ bleibt stehen.
            return code, self.spelling(place) or place
        codes = self.postal_codes(street, place)
        if codes:
            return codes[0], place
        return "", place


class Jobscout24Client:
    """Duenner Client fuer Such- und Detailseiten."""

    def __init__(
        self,
        timeout: float = 25.0,
        fetch: Callable[[str, float], str] | None = None,
        delay: float | None = None,
    ) -> None:
        self.timeout = timeout
        self.fetch = fetch
        self.delay = DELAY if delay is None else delay

    def _get(self, url: str) -> str:
        try:
            if self.fetch is not None:
                return self.fetch(url, self.timeout)
            if self.delay:
                time.sleep(self.delay)
            request = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return response.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            raise Jobscout24Error(
                f"JobScout24 antwortet mit Fehler {exc.code}."
            ) from exc
        except (urllib.error.URLError, OSError) as exc:
            raise Jobscout24Error(f"JobScout24 ist nicht erreichbar: {exc}") from exc

    def search_page(self, term: str = "", location: str = "", page: int = 1) -> str:
        """Eine Suchseite holen - nur mit den erlaubten Parametern."""
        params: dict[str, str] = {}
        if (term or "").strip():
            params["term"] = term.strip()
        if (location or "").strip():
            params["location"] = location.strip()
        if page > 1:
            params["page"] = str(int(page))
        url = BASE + SEARCH_PATH
        if params:
            url = f"{url}?{urllib.parse.urlencode(params)}"
        return self._get(url)

    def detail_page(self, source_id: str) -> str:
        """Die Detailseite einer Anzeige holen."""
        key = (source_id or "").strip()
        if not key:
            raise Jobscout24Error("Diese Anzeige hat bei JobScout24 keine Kennung.")
        try:
            return self._get(f"{BASE}{DETAIL_PATH.format(source_id=key)}")
        except Jobscout24Error as exc:
            if "404" in str(exc) or "410" in str(exc):
                raise Jobscout24Error(
                    "Die Anzeige ist bei JobScout24 nicht mehr vorhanden."
                ) from exc
            raise


def search_jobs(
    settings: Settings,
    client: Jobscout24Client | None = None,
    now: datetime | None = None,
    home: tuple[float, float] | None = None,
    lookup: PlaceLookup | None = None,
    pages: dict[str, str] | None = None,
) -> list[Job]:
    """Alle Suchbegriffe abarbeiten und die Anzeigen vollstaendig nachladen.

    JobScout24 kennt – anders als ostjob.ch – keinen Suchradius in der
    Adresse (``robots.txt`` erlaubt nur ``term``, ``location`` und ``page``).
    Deshalb gelten hier dieselben Einstellungen wie bei ostjob.ch, aber im
    Programm: Pensum, Kantone, Ausschluss-Stichworte, Hoechstalter und der
    maximale Arbeitsweg. Die Entfernung stammt aus den Koordinaten der
    Anzeige oder aus dem Geoportal (``lookup``); Stellen ausserhalb der
    Reichweite werden verworfen. Ohne ermittelbare Entfernung bleibt die
    Stelle stehen und wird im Protokoll gezaehlt – verworfen wird nur, was
    sicher zu weit weg ist.

    Jede passende Anzeige wird auf ihrer Detailseite nachgeladen - auch bei
    vielen Treffern. Dort stehen die vollstaendige Adresse, der Text und der
    Kontakt; ohne Detailseite hatte die Stellenliste keine Adresse, waehrend
    «Daten neu aus dem Internet holen» sie fand.

    ``pages`` sammelt die geladenen Detailseiten je Adresse. Die Pipeline
    liest sie daraus, statt dieselbe Seite ein zweites Mal zu holen.
    """
    client = client or Jobscout24Client()
    moment = now or datetime.now(timezone.utc)
    reference = moment.date()
    if home is None:
        home = home_coordinates(settings)
    location = town(settings)
    terms = settings.search_terms() or [""]
    max_pages = max(1, int(settings.number("search.max_pages", 1) or 1))
    limit = distance_limit_km(settings)

    def distance_of(job: Job) -> float | None:
        """Entfernung ab der eigenen Adresse – Koordinaten oder Geoportal."""
        if job.distance_km is not None:
            return job.distance_km
        if lookup is None or home is None:
            return None
        if workplace_missing(job.raw):
            # Nur die Kontaktadresse ist bekannt; sie ist kein Arbeitsort.
            return None
        coordinates = lookup.coordinates(job.zip, job.city)
        if coordinates is None:
            return None
        return haversine_km(home[0], home[1], coordinates[0], coordinates[1])

    def ready(job: Job) -> Job:
        """PLZ und Ort glätten und die Entfernung ergänzen."""
        if lookup is not None:
            old_work = (job.street, job.zip, job.city)
            old_contact = (job.contact_street, job.contact_zip, job.contact_city)
            contact_follows = not any(old_contact) or old_contact == old_work
            zip_code, city = lookup.align(
                job.zip,
                job.city,
                job.street,
                verify=job.distance_km is None,
            )
            if (zip_code, city) != (job.zip, job.city):
                job = replace(job, zip=zip_code, city=city)
                if contact_follows:
                    job = replace(
                        job,
                        contact_street=job.street,
                        contact_zip=zip_code,
                        contact_city=city,
                    )
        distance = distance_of(job)
        if distance is not None and distance != job.distance_km:
            job = replace(job, distance_km=distance)
        return job

    seen: set[str] = set()
    candidates: list[Job] = []
    for term in terms:
        for page in range(1, max_pages + 1):
            try:
                html = client.search_page(term, location, page)
            except Jobscout24Error:
                if page == 1:
                    raise  # erste Seite: das ist ein Fehler der Quelle
                break
            cards = parse_results(html, reference)
            if not cards:
                break
            for card in cards:
                if card.id in seen:
                    continue
                seen.add(card.id)
                if job_matches(card, settings, reference):
                    candidates.append(card)

    result: list[Job] = []
    skipped = 0
    too_far = 0
    unknown = 0
    for card in candidates:
        job = card
        html = ""
        try:
            html = client.detail_page(card.source_id)
        except Jobscout24Error as exc:
            log.warning("jobscout24: %s (%s)", exc, card.source_id)
            skipped += 1
        else:
            fresh = detail_job(html, card.source_id, home, reference)
            if fresh is None:
                skipped += 1
            else:
                job = replace(
                    fresh,
                    title=fresh.title or card.title,
                    company=fresh.company or card.company,
                    canton=fresh.canton or card.canton,
                )
                # PLZ und Ort stammen aus derselben Anzeige. Fehlt beides
                # auf der Detailseite, gilt die Karte; fehlt nur der Ort,
                # wird er zur PLZ gesucht und nicht von der Karte
                # danebengesetzt.
                if not fresh.city and not fresh.zip:
                    old_contact = (
                        job.contact_street,
                        job.contact_zip,
                        job.contact_city,
                    )
                    contact_follows = (
                        not any(old_contact)
                        or old_contact == (job.street, job.zip, job.city)
                    )
                    job = replace(job, city=card.city)
                    if contact_follows:
                        job = replace(job, contact_city=card.city)
        job = ready(job)
        distance = job.distance_km
        if limit > 0 and distance is not None and distance > limit:
            too_far += 1
            continue
        if limit > 0 and distance is None:
            unknown += 1
        if job_matches(job, settings, reference):
            result.append(job)
            if pages is not None and html:
                # Die eben geladene Seite gehoert zum Ergebnis - ohne die
                # Anzeigen der Nachbarn am Seitenende.
                trimmed = without_similar_jobs(html)
                for candidate_url in (job.url, job.apply_url):
                    key = (candidate_url or "").strip()
                    if key.lower().startswith(("http://", "https://")):
                        pages[key] = trimmed
    if skipped:
        log.info("jobscout24: %d Anzeige(n) ohne vollstaendigen Text", skipped)
    if too_far:
        log.info(
            "jobscout24: %d Anzeige(n) ausserhalb von %.0f km verworfen",
            too_far,
            limit,
        )
    if unknown:
        log.info(
            "jobscout24: %d Anzeige(n) ohne ermittelbare Entfernung "
            "übernommen",
            unknown,
        )
    result.sort(key=lambda item: item.published or "", reverse=True)
    log.info("jobscout24: %d Stellen nach dem Filtern", len(result))
    return result


__all__ = [
    "BASE",
    "DETAIL_PATH",
    "Jobscout24Client",
    "Jobscout24Error",
    "PlaceLookup",
    "SEARCH_PATH",
    "detail_job",
    "jobposting",
    "parse_detail",
    "parse_detail_text",
    "parse_relative_date",
    "parse_results",
    "search_jobs",
    "split_city",
    "town",
    "without_similar_jobs",
    "workload_range",
]
