"""Adressen einer Stelle pruefen und vervollstaendigen.

Die Reihenfolge folgt dem Alltag der Inserate:

1. «Haag, St. Gallen, CH» ist ein Ort mit Kanton und Land. Uebernommen
   werden nur Ortschaft und PLZ.
2. PLZ und Ort werden gegeneinander geprueft. Ein Schreibfehler im Ort wird
   nach der amtlichen Schreibweise korrigiert («Rapperswi-Jona» wird zu
   «Rapperswil-Jona»); passt die PLZ zu einem anderen Ort, entscheidet die
   PLZ des Ortes.
3. Fehlt die PLZ, wird sie zum Ort gesucht. Gibt es mehrere, entscheidet
   das Telefonbuch anhand der Firma.
4. Fehlt die Strasse, wird sie im Telefonbuch gesucht - ohne Sonderzeichen
   im Suchtext. Bleibt sie unklar, bleibt sie leer; erfunden wird nichts.

Alle Abfragen laufen ueber das amtliche Geoportal und das Telefonbuch.
Ohne Netz oder ohne Treffer bleibt der bisherige Wert stehen.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Callable

from . import address_text, geocode, osm, phonebook
from .ostjob import (
    bracket_canton,
    bracket_street,
    clean_place,
    clean_zip,
    looks_like_street,
)
from .salary import canton_for_zip


ADDRESS_VERIFIED = "verified"
ADDRESS_WRONG = "wrong"
ADDRESS_UNSURE = "unsure"
ADDRESS_STATUS_LABELS = {
    ADDRESS_VERIFIED: "Adresse verifiziert",
    ADDRESS_WRONG: "Adresse offensichtlich falsch",
    ADDRESS_UNSURE: "Adresse nicht sicher verifiziert",
}


@dataclass(frozen=True)
class Address:
    """Strasse, PLZ und Ort einer Stelle."""

    street: str = ""
    zip: str = ""
    city: str = ""

    @property
    def ready(self) -> bool:
        """Sind alle drei Angaben vorhanden?"""
        return bool(self.street and self.zip and self.city)


def address_key(street: str, zip_code: str, city: str) -> str:
    """Schluessel einer Adresse: aendert sie sich, gilt ein alter Befund nicht."""
    return "|".join(
        (
            " ".join(str(street or "").split()).casefold(),
            clean_zip(zip_code),
            clean_place(city).casefold(),
        )
    )


def address_parts(
    job: dict[str, Any], *, contact: bool = False
) -> tuple[str, str, str]:
    """Strasse, PLZ (roh) und Ort einer gespeicherten Adresse.

    Ist keine eigene Kontaktadresse gespeichert, gilt die Arbeitsadresse.
    """
    street = " ".join(str(job.get("street") or "").split())
    raw_zip = str(job.get("zip") or "").strip()
    city = clean_place(job.get("city") or "")
    if contact:
        contact_street = " ".join(
            str(job.get("contact_street") or "").split()
        )
        contact_zip = str(job.get("contact_zip") or "").strip()
        contact_city = clean_place(job.get("contact_city") or "")
        if contact_street or contact_zip or contact_city:
            return contact_street, contact_zip, contact_city
    return street, raw_zip, city


def same_address(
    one: tuple[str, str, str], two: tuple[str, str, str]
) -> bool:
    """Sind Strasse, PLZ und Ort dieselbe Adresse?"""
    if not address_text.same_street(one[0], two[0]):
        return False
    if clean_zip(one[1]) != clean_zip(two[1]):
        return False
    city_a = clean_place(one[2])
    city_b = clean_place(two[2])
    if city_a == city_b:
        return True
    return bool(city_a and city_b and same_place(city_a, city_b))


def _address_verdict(
    job: dict[str, Any], *, contact: bool = False
) -> tuple[str, str]:
    street, raw_zip, city = address_parts(job, contact=contact)
    zip_code = clean_zip(raw_zip)
    raw = job.get("raw")
    if isinstance(raw, str):
        try:
            raw = json.loads(raw or "{}")
        except ValueError:
            raw = {}
    if not isinstance(raw, dict):
        raw = {}
    key = address_key(street, zip_code, city)
    # Eine von Hand gepflegte Adresse gilt als geprueft und wird nie durch
    # Internetdaten ersetzt. Sie bleibt deshalb immer gruen.
    manual = bool(raw.get("contact_address_manual" if contact else "address_manual"))
    if contact and not manual and raw.get("address_manual"):
        work = address_parts(job, contact=False)
        if address_key(work[0], clean_zip(work[1]), work[2]) == key:
            manual = True
    if manual:
        return ADDRESS_VERIFIED, "\n".join(
            (
                ADDRESS_STATUS_LABELS[ADDRESS_VERIFIED],
                "Manuell geprüft und eingetragen.",
                "Wird nicht mehr aus dem Internet überschrieben.",
            )
        )
    check_key = "contact_address_check" if contact else "address_check"
    osm_key = "contact_osm_check" if contact else "osm_check"
    check = raw.get(check_key)
    if not isinstance(check, dict):
        check = None
    osm_check = raw.get(osm_key)
    if not isinstance(osm_check, dict):
        osm_check = None
    if contact:
        work = address_parts(job, contact=False)
        work_key = address_key(work[0], clean_zip(work[1]), work[2])
        if work_key == key:
            if check is None or str(check.get("key") or "") != key:
                fallback = raw.get("address_check")
                if isinstance(fallback, dict):
                    check = fallback
            if osm_check is None or str(osm_check.get("key") or "") != key:
                fallback_osm = raw.get("osm_check")
                if isinstance(fallback_osm, dict):
                    osm_check = fallback_osm
    status = ""
    lines: list[str] = []
    if check is not None and str(check.get("key") or "") == key:
        status = str(check.get("status") or "")
        if status not in ADDRESS_STATUS_LABELS:
            status = ""
        else:
            lines.append(ADDRESS_STATUS_LABELS[status])
            reason = str(check.get("reason") or "").strip()
            if reason:
                lines.append(reason)
            for source in check.get("sources") or []:
                text = str(source).strip()
                if text:
                    lines.append(f"• {text}")
            for note in check.get("notes") or []:
                text = str(note).strip()
                if text:
                    lines.append(f"• {text}")
            checked = str(check.get("checked_at") or "").strip()
            if checked:
                lines.append(f"Geprüft: {checked[:16].replace('T', ' ')}")
            if (
                status == ADDRESS_VERIFIED
                and osm_check is not None
                and str(osm_check.get("key") or "") == key
                and str(osm_check.get("status") or "") == "other_address"
            ):
                # Zwei Quellen widersprechen sich: nicht mehr gruen.
                status = ADDRESS_UNSURE
                lines[0] = ADDRESS_STATUS_LABELS[status]
                lines.append(
                    "OSM nennt die Firma an anderer Adresse – Widerspruch."
                )
    if not status:
        if not street and not zip_code and not city:
            status = ADDRESS_UNSURE
            label = (
                "Keine Kontaktadresse gespeichert."
                if contact
                else "Keine Adresse gespeichert."
            )
            lines = [ADDRESS_STATUS_LABELS[status], label]
        elif raw_zip and not re.fullmatch(r"\d{4}", raw_zip):
            status = ADDRESS_WRONG
            lines = [ADDRESS_STATUS_LABELS[status], "PLZ hat nicht vier Ziffern."]
        elif re.search(r"[/|]", city):
            status = ADDRESS_WRONG
            lines = [ADDRESS_STATUS_LABELS[status], "Ort nennt mehrere Orte."]
        elif not (street and zip_code and city):
            status = ADDRESS_UNSURE
            lines = [
                ADDRESS_STATUS_LABELS[status],
                "Adresse unvollständig – noch nicht verifiziert.",
            ]
        elif not looks_like_street(street):
            status = ADDRESS_UNSURE
            lines = [
                ADDRESS_STATUS_LABELS[status],
                "Keine Hausnummer – noch nicht verifiziert.",
            ]
        else:
            status = ADDRESS_UNSURE
            lines = [
                ADDRESS_STATUS_LABELS[status],
                "Noch nicht geprüft. Im Leerlauf wird jede Minute eine "
                "Adresse geprüft; oder Rechtsklick → «Alle Adressen prüfen».",
            ]
    if osm_check is not None and str(osm_check.get("key") or "") == key:
        hint = osm.hint_text(osm_check)
        if hint:
            lines.append(hint)
    return status, "\n".join(line for line in lines if line)


def address_verdict(job: dict[str, Any]) -> tuple[str, str]:
    """Farbstufe und Begruendung der Arbeitsadresse."""
    return _address_verdict(job, contact=False)


def contact_address_verdict(job: dict[str, Any]) -> tuple[str, str]:
    """Farbstufe und Begruendung der Kontaktadresse fuer das Anschreiben."""
    return _address_verdict(job, contact=True)


def _label_confirms(
    label: str, street: str, zip_code: str, city: str
) -> bool:
    """Nennt das Geoportal genau diese Hausadresse?"""
    match = re.search(r"(?<!\d)(\d{4})\s+(.+)$", label)
    if match is None or match.group(1) != zip_code:
        return False
    # Ganze Hausnummer vergleichen: «Weg 1» ist nicht «Weg 11».
    if not address_text.same_street(
        label[: match.start()], address_text.official_street(street)
    ):
        return False
    found_place = match.group(2).strip()
    return bool(
        geocode.places_match(city, found_place)
        or geocode._fold_text(city) in geocode._fold_text(found_place)
    )


def parse_place(value: str | None) -> tuple[str, str, str]:
    """«Haag, St. Gallen, CH» in Ortschaft, Kanton und Land zerlegen."""
    parts = [part.strip() for part in str(value or "").split(",")]
    place = parts[0] if parts else ""
    canton = parts[1] if len(parts) > 1 else ""
    country = parts[2] if len(parts) > 2 else ""
    return place, canton, country


def same_place(left: str | None, right: str | None) -> bool:
    """Meinen zwei Angaben dieselbe Ortschaft - auch bei Schreibfehlern?

    «Jona» und «Rapperswil-Jona» sind dieselbe Gemeinde, und
    «Rapperswi-Jona» ist nur ein Tippfehler der amtlichen Schreibweise.
    """
    return geocode.places_match(left, right)


class AddressLookup:
    """PLZ, Ort und Strasse ueber Geoportal und Telefonbuch ergaenzen."""

    def __init__(
        self,
        fetch: Callable[[str, float], bytes] | None = None,
        phone_fetch: Callable[[str, float], bytes] | None = None,
        phonebook_key: str = "",
        timeout: float = 10.0,
    ) -> None:
        self.fetch = fetch
        # Das Telefonbuch hat einen eigenen Fetcher, damit Tests beide
        # Quellen getrennt bedienen koennen.
        self.phone_fetch = phone_fetch or fetch
        self.phonebook_key = str(phonebook_key or "")
        self.timeout = timeout
        self._places: dict[str, str] = {}
        self._spellings: dict[str, str] = {}
        self._codes: dict[str, list[str]] = {}
        self._street_codes: dict[tuple[str, str], list[str]] = {}
        self._houses: dict[tuple[str, str], list[geocode.House]] = {}
        self._phones: dict[tuple[str, str], phonebook.PhoneEntry | None] = {}
        self._address_coordinates: dict[
            tuple[str, str, str], geocode.GeocodeResult | None
        ] = {}
        self._address_checks: dict[tuple[str, str, str], dict[str, Any]] = {}
        self._centres: dict[
            tuple[str, str], geocode.GeocodeResult | None
        ] = {}

    # ------------------------------------------------------------------
    def place_for_zip(self, code: str) -> str:
        """Ort zu einer PLZ; leer ohne Treffer."""
        key = clean_zip(code)
        if not key:
            return ""
        if key not in self._places:
            try:
                found = geocode.place_for_postal_code(
                    key, fetch=self.fetch, timeout=self.timeout
                )
            except (geocode.GeocodeError, OSError):
                found = None
            self._places[key] = clean_place(found or "")
        return self._places[key]

    def official_place(self, name: str) -> str:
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
                found = ""
            self._spellings[key] = clean_place(found or "")
        return self._spellings[key]

    def zips_for_place(self, name: str) -> list[str]:
        """PLZ zu einer Ortschaft; leer ohne Treffer."""
        key = clean_place(name)
        if not key:
            return []
        if key not in self._codes:
            try:
                found = geocode.postal_codes_for_place(
                    key, fetch=self.fetch, timeout=self.timeout
                )
            except (geocode.GeocodeError, OSError):
                found = []
            self._codes[key] = [clean_zip(code) for code in found if clean_zip(code)]
        return self._codes[key]

    def zips_for_street(self, street: str, city: str) -> list[str]:
        """PLZ, die zu Strasse und Ort passen."""
        key = (" ".join(str(street or "").split()), clean_place(city))
        if not key[0] or not key[1]:
            return []
        if key not in self._street_codes:
            try:
                found = geocode.postal_codes_for_street(
                    address_text.official_street(key[0]),
                    key[1],
                    fetch=self.fetch, timeout=self.timeout
                )
            except (geocode.GeocodeError, OSError):
                found = []
            self._street_codes[key] = [
                clean_zip(code) for code in found if clean_zip(code)
            ]
        return self._street_codes[key]

    def address_check(
        self, street: str, code: str, city: str
    ) -> dict[str, Any]:
        """Amtliche Hausadresse pruefen: bestaetigt, nicht gefunden, unklar.

        Die genaue Beschriftung muss Strasse, Hausnummer, PLZ und Ort
        nennen. Ein Netzfehler ist «unavailable» und kein falscher Befund.
        """
        key = (
            " ".join(str(street or "").split()),
            clean_zip(code),
            clean_place(city),
        )
        cached = self._address_checks.get(key)
        if cached is not None:
            return cached
        try:
            found = geocode.geocode_address(
                address_text.official_street(key[0]),
                key[1],
                key[2],
                fetch=self.fetch, timeout=self.timeout
            )
        except (geocode.GeocodeError, OSError) as exc:
            result: dict[str, Any] = {
                "status": "unavailable",
                "detail": str(exc),
            }
        else:
            if found is None:
                result = {"status": "not_found"}
            elif _label_confirms(found.label, key[0], key[1], key[2]):
                result = {
                    "status": "confirmed",
                    "label": found.label,
                    "result": found,
                }
            else:
                result = {"status": "not_found", "label": found.label}
        self._address_checks[key] = result
        if result.get("result") is not None:
            self._address_coordinates[key] = result["result"]
        return result

    def street_houses(self, street: str, code: str, city: str) -> list[geocode.House]:
        """Amtlich erfasste Haeuser der Strasse, ohne Ruecksicht auf die Nummer."""
        name = address_text.split_street(address_text.official_street(street))[0]
        key = (address_text.street_key(name), clean_zip(code))
        if not key[0] or not key[1]:
            return []
        if key not in self._houses:
            try:
                self._houses[key] = geocode.street_houses(
                    name,
                    key[1],
                    clean_place(city),
                    fetch=self.fetch,
                    timeout=self.timeout,
                )
            except (geocode.GeocodeError, OSError):
                # Kein Netz ist kein Befund; beim naechsten Mal neu fragen.
                return []
        return self._houses[key]

    def street_centre(
        self, street: str, code: str, city: str
    ) -> geocode.GeocodeResult | None:
        """Mitte der Strasse, wenn das Register die Hausnummer nicht kennt."""
        houses = self.street_houses(street, code, city)
        if not houses:
            return None
        count = len(houses)
        return geocode.GeocodeResult(
            label=f"{houses[0].street}, {clean_zip(code)} {clean_place(city)}",
            latitude=str(sum(house.latitude for house in houses) / count),
            longitude=str(sum(house.longitude for house in houses) / count),
        )

    def nearest_numbers(
        self, street: str, code: str, city: str, limit: int = 3
    ) -> list[str]:
        """Die naechsten erfassten Hausnummern zu einer unbekannten Nummer."""
        number = re.match(r"\d+", address_text.split_street(street)[1])
        houses = [
            house.number
            for house in self.street_houses(street, code, city)
            if "." not in house.number
        ]
        if number is None or not houses:
            return []
        wanted = int(number.group(0))

        def value(item: str) -> int:
            return int(re.match(r"\d+", item).group(0))

        near = sorted(set(houses), key=lambda item: (abs(value(item) - wanted), item))
        return sorted(near[:limit], key=value)

    def official_spelling(self, street: str, code: str, city: str) -> str:
        """Strasse in amtlicher Schreibweise; die Hausnummer bleibt.

        «Heinrich-Wild Strasse 220» wird zu «Heinrich-Wild-Strasse 220». Ohne
        Treffer bleibt die Angabe, wie sie ist.
        """
        text = " ".join(str(street or "").split())
        name, number = address_text.split_street(text)
        if not number:
            return text
        official = ""
        check = self.address_check(text, code, city)
        if check.get("status") == "confirmed":
            before = re.split(r"\s\d{4}\s", str(check.get("label") or ""), maxsplit=1)[0]
            official = address_text.split_street(before)[0]
        elif check.get("status") == "not_found":
            houses = self.street_houses(text, code, city)
            official = houses[0].street if houses else ""
        if (
            not official
            or official == name
            or address_text.street_key(official) != address_text.street_key(name)
        ):
            return text
        return f"{official} {text[len(name):].strip()}"

    def address_coordinates(
        self, street: str, code: str, city: str
    ) -> geocode.GeocodeResult | None:
        """Koordinaten einer vollstaendigen Adresse."""
        key = (" ".join(str(street or "").split()), clean_zip(code), clean_place(city))
        if key not in self._address_checks:
            self.address_check(key[0], key[1], key[2])
        found = self._address_checks[key].get("result")
        if isinstance(found, geocode.GeocodeResult):
            return found
        return self._address_coordinates.get(key)

    def town_centre(
        self, code: str, city: str
    ) -> geocode.GeocodeResult | None:
        """Mittelpunkt einer Ortschaft - fuer Stellen ohne Strasse."""
        key = (clean_zip(code), clean_place(city))
        if key not in self._centres:
            try:
                found = geocode.town_coordinates(
                    key[0], key[1], fetch=self.fetch, timeout=self.timeout
                )
            except (geocode.GeocodeError, OSError):
                found = None
            self._centres[key] = found
        return self._centres[key]

    def _entry_fits(
        self, entry: phonebook.PhoneEntry, place: str, code: str
    ) -> bool:
        """Gehoert der Telefonbuch-Eintrag zu Ort und PLZ der Stelle?

        Ein Vermittler hat seine eigene Adresse, die Stelle einen anderen Ort.
        Sein Eintrag gilt nur, wenn beide dieselbe Gemeinde meinen. Zwei
        Ortschaften mit derselben PLZ (9450 Altstaetten und Luechingen) sind
        derselbe Postkreis; dann entscheidet die PLZ.
        """
        entry_place = clean_place(entry.city)
        entry_code = clean_zip(entry.zip)
        if place and entry_place and same_place(place, entry_place):
            return True
        if code and entry_code:
            return entry_code == clean_zip(code)
        if place and entry_place:
            return False
        return not (code and entry_code and entry_code != code)

    def foreign_code(self, code: str, place: str) -> bool:
        """Gehoert die PLZ zu einer anderen Gemeinde als der Ort?"""
        official = self.place_for_zip(code)
        return bool(official and place and not same_place(official, place))

    def phone_entry(
        self, company: str, place: str = "", code: str = ""
    ) -> phonebook.PhoneEntry | None:
        """Adresse einer Firma im Telefonbuch; hoechstens einmal je Firma."""
        name = str(company or "").strip()
        if not name:
            return None
        raw_place = " ".join(str(place or "").split())
        zip_code = clean_zip(code)
        if re.fullmatch(r"\d{4}", raw_place):
            # Als Ort wurde eine PLZ uebergeben.
            zip_code = zip_code or raw_place
            lookup_place = ""
        else:
            lookup_place = raw_place
        key = (
            name,
            clean_place(raw_place) or zip_code or clean_zip(raw_place),
        )
        if key not in self._phones:
            try:
                self._phones[key] = phonebook.lookup_company(
                    name,
                    lookup_place,
                    fetch=self.phone_fetch,
                    timeout=self.timeout,
                    key=self.phonebook_key,
                    zip_code=zip_code,
                )
            except (phonebook.PhonebookError, OSError):
                self._phones[key] = None
        return self._phones[key]

    # ------------------------------------------------------------------
    def complete(
        self,
        *,
        company: str = "",
        street: str = "",
        zip_code: str = "",
        city: str = "",
    ) -> Address:
        """Strasse, PLZ und Ort nach den Regeln des Suchlaufs ergaenzen."""
        street = " ".join(str(street or "").split())
        # «St. Gallen (Neumarkt 4)»: fehlt die Strasse, steht sie in der
        # Klammer des Ortes.
        if not street:
            street = bracket_street(city)
        # Eine Angabe ohne Hausnummer ist keine Strasse («Pizolcenter
        # Restaurant»). Dann entscheidet das Telefonbuch.
        if street and not looks_like_street(street):
            street = ""
        code = clean_zip(zip_code)
        place, canton, country = parse_place(city)
        # «Buchs (Sankt Gallen)» nennt den Kanton in der Klammer; er
        # unterscheidet gleichnamige Orte und wählt die richtige PLZ.
        bracketed = bracket_canton(place)
        place = clean_place(place)
        # «Horgen / Lyss / St. Gallen» nennt mehrere Standorte. Es gilt der
        # eine Ort, zu dem die PLZ gehoert.
        listed = bool(re.search(r"[/|]", place))
        place = self._one_place_for_code(code, place, street, company)
        if listed and not place:
            # Keiner der genannten Orte passt zur PLZ: PLZ und Strasse gehoeren
            # zu einer anderen Gemeinde. Beides faellt weg, geraten wird nichts.
            code = ""
            street = ""
        # Bei «Ort, Kanton, Land» bleibt der Ort, wie er dasteht; der Kanton
        # dient nur der Abgrenzung und wird nicht uebernommen.
        fix_spelling = not (canton or country)

        if not code and place:
            code = self._zip_for_place(company, place, bracketed)
        # PLZ und Ort muessen zusammenpassen. Passt die PLZ zu einer anderen
        # Gemeinde, gehoeren PLZ und Strasse zu ihr: beides faellt weg, der
        # Ort der Anzeige bleibt. Gemischt wird nie.
        if code and place and self.foreign_code(code, place):
            code = ""
            street = ""
        if not code and place:
            code = self._zip_for_place(company, place, bracketed)
        if code and place:
            code, place = self._agree(code, place, street, company, fix_spelling)
        elif code and not place:
            place = self.place_for_zip(code)
        elif place and fix_spelling:
            # Ohne PLZ bleibt der Ort stehen; die Schreibweise wird trotzdem
            # amtlich («Rapperswi-Jona» wird zu «Rapperswil-Jona»).
            place = self.official_place(place) or place

        # Die Strasse bestimmt die PLZ: Passt die bisherige PLZ nicht zur
        # Strasse (etwa «Spühlstrasse 4, 9000 St. Gallen»), gilt die PLZ der
        # Strasse.
        if street and code and place:
            street_codes = self.zips_for_street(street, place)
            if street_codes and clean_zip(code) not in street_codes:
                code = street_codes[0]
        if not street and company:
            entry = self.phone_entry(company, place, code)
            if entry is not None and not self._entry_fits(entry, place, code):
                # Der Eintrag gehoert zu einer anderen Ortschaft: untauglich.
                entry = None
            if entry is not None and entry.street:
                street = entry.street
                # Die Telefonbuch-Adresse der Firma ist vollstaendig: Sie
                # liefert auch die genaue PLZ (aus «9000 St. Gallen» wird
                # «9016 St. Gallen» an der Spühlstrasse). Teilt die bisherige
                # Ortschaft die PLZ mit einer anderen Ortschaft, gilt die
                # Ortschaft des Telefonbuch-Eintrags.
                entry_code = clean_zip(entry.zip)
                entry_city = clean_place(entry.city)
                same_code = bool(
                    code and entry_code and entry_code == clean_zip(code)
                )
                fits_city = not (
                    place
                    and entry_city
                    and not same_place(place, entry_city)
                    and not same_code
                )
                if entry_code and fits_city:
                    code = entry_code
                if entry_city and fits_city:
                    place = entry_city
        return Address(street=street, zip=code, city=place)

    def _one_place_for_code(
        self, code: str, place: str, street: str = "", company: str = ""
    ) -> str:
        """Ort aus einer Liste: der eine Teil, der zur PLZ gehoert.

        «Horgen / Lyss / St. Gallen» mit «9000» ergibt «St. Gallen». Kennt das
        Verzeichnis die PLZ nicht (9006 ist eine Postfach-PLZ), entscheiden
        Strasse und Firmensitz. Bleibt der Ort unklar, bleibt er leer: in der
        Spalte «Ort» steht nie eine Liste.
        """
        parts = [part.strip() for part in re.split(r"[/|]", place or "")]
        parts = [part for part in parts if part]
        if len(parts) < 2:
            return place
        official = self.place_for_zip(code) if code else ""
        if official:
            for part in parts:
                if same_place(part, official):
                    return self.official_place(part) or official
            # Die PLZ gehoert zu keiner der genannten Ortschaften. Dann
            # entscheiden die anderen Quellen, nicht die PLZ.
        if street:
            fitting = [part for part in parts if self.zips_for_street(street, part)]
            if len(fitting) == 1:
                return self.official_place(fitting[0]) or fitting[0]
        if company:
            found = []
            for part in parts:
                entry = self.phone_entry(company, part, code)
                if entry is not None and entry.city and (
                    same_place(part, entry.city)
                    or (
                        code
                        and clean_zip(entry.zip)
                        and clean_zip(entry.zip) == clean_zip(code)
                    )
                ) and entry not in found:
                    found.append(entry)
            if len(found) == 1:
                return clean_place(found[0].city)
        # Keine Quelle belegt einen der Orte: dann bleibt der Ort leer.
        return ""

    # ------------------------------------------------------------------
    def _zip_for_place(
        self, company: str, place: str, canton: str = ""
    ) -> str:
        """PLZ zum Ort; bei mehreren entscheidet der Kanton, dann das Telefonbuch."""
        codes = self.zips_for_place(place)
        if len(codes) > 1 and canton:
            # «Buchs (Sankt Gallen)»: nur die PLZ dieses Kantons gilt.
            codes = [
                code for code in codes if canton_for_zip(code) == canton
            ] or codes
        if len(codes) == 1:
            return codes[0]
        if len(codes) > 1 and company:
            entry = self.phone_entry(company, place)
            if entry is not None and entry.zip and self._entry_fits(entry, place, ""):
                return clean_zip(entry.zip)
        return ""

    def _agree(
        self,
        code: str,
        place: str,
        street: str,
        company: str,
        fix_spelling: bool,
    ) -> tuple[str, str]:
        """PLZ und Ort gegeneinander pruefen und ein stimmiges Paar liefern."""
        official = self.place_for_zip(code)
        spelling = self.official_place(place) if fix_spelling else place
        spelling = spelling or place
        if official and same_place(official, spelling):
            # Gleiche Gemeinde: die amtliche Schreibweise gilt, die PLZ bleibt.
            return code, spelling or official
        # Die beiden Angaben gehoeren nicht zusammen. Zuerst die PLZ zum Ort
        # suchen, dann das Telefonbuch fragen.
        codes = self.zips_for_street(street, spelling) if street else []
        if len(codes) == 1:
            return codes[0], spelling
        codes = self.zips_for_place(spelling)
        if len(codes) == 1:
            return codes[0], spelling
        if len(codes) > 1 and company:
            entry = self.phone_entry(company, spelling)
            if entry is not None and entry.zip and self._entry_fits(entry, spelling, ""):
                return clean_zip(entry.zip), clean_place(entry.city) or spelling
        if official:
            # Die PLZ ist die genauere Angabe: der Ort richtet sich danach.
            return code, official
        return code, spelling
