"""Optionale OSM-Gegenprobe und Ampel der Adressprüfung."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from autoapplication.core import addresses, osm
from autoapplication.core import pipeline as pipeline_module
from autoapplication.core.addresses import (
    ADDRESS_UNSURE,
    ADDRESS_VERIFIED,
    ADDRESS_WRONG,
    AddressLookup,
    address_key,
    address_verdict,
    contact_address_verdict,
)
from autoapplication.core.config import Settings
from autoapplication.core.models import Job
from autoapplication.core.osm import OSMClient, OSMError
from autoapplication.core.phonebook import PhoneEntry
from autoapplication.core.pipeline import Pipeline
from autoapplication.core.store import Store


def _item(
    name: str,
    road: str = "Schwalbenweg",
    house: str = "2",
    postcode: str = "9436",
    city: str = "Balgach",
) -> dict:
    return {
        "name": name,
        "display_name": f"{name}, {road} {house}, {postcode} {city}, Schweiz",
        "osm_type": "node",
        "osm_id": "123",
        "address": {
            "road": road,
            "house_number": house,
            "postcode": postcode,
            "city": city,
        },
    }


def _payload(items: list[dict]) -> bytes:
    return json.dumps(items).encode("utf-8")


def test_osm_check_finds_company_and_address() -> None:
    urls: list[str] = []

    def fetch(url: str, timeout: float) -> bytes:
        urls.append(url)
        return _payload([_item("Halter Personal Consulting GmbH")])

    client = OSMClient(fetch=fetch, sleep=lambda seconds: None)
    result = client.check(
        "Halter Personal Consulting GmbH", "Schwalbenweg 2", "9436", "Balgach"
    )

    assert result["status"] == "found"
    assert result["name"] == "Halter Personal Consulting GmbH"
    assert result["url"] == "https://www.openstreetmap.org/node/123"
    params = urllib.parse.parse_qs(urllib.parse.urlsplit(urls[0]).query)
    assert "Halter Personal Consulting" in params["q"][0]
    assert params["format"] == ["jsonv2"]
    assert params["addressdetails"] == ["1"]
    assert params["countrycodes"] == ["ch"]
    assert "AutoApplication/" in osm.HEADERS["User-Agent"]


def test_osm_address_only_is_a_hint_and_not_a_match() -> None:
    client = OSMClient(
        fetch=lambda url, timeout: _payload([_item("ewohnen")]),
        sleep=lambda seconds: None,
    )
    result = client.check(
        "Halter Personal Consulting GmbH", "Schwalbenweg 2", "9436", "Balgach"
    )
    assert result["status"] == "address_only"
    assert "kein Fehler" in osm.hint_text(result)


def test_missing_osm_entry_is_not_an_error() -> None:
    client = OSMClient(fetch=lambda url, timeout: b"[]", sleep=lambda s: None)
    result = client.check("Muster AG", "Schwalbenweg 2", "9436", "Balgach")
    assert result["status"] == "not_found"
    hint = osm.hint_text(result)
    assert "kein Eintrag gefunden" in hint
    assert "kein Fehler" in hint


def test_osm_company_at_another_address_is_only_a_hint() -> None:
    item = _item("Halter Personal Consulting", road="Bahnhofstrasse", house="1")
    client = OSMClient(fetch=lambda url, timeout: _payload([item]), sleep=lambda s: None)
    result = client.check(
        "Halter Personal Consulting GmbH", "Schwalbenweg 2", "9436", "Balgach"
    )
    assert result["status"] == "other_address"
    assert "kein Fehler" in osm.hint_text(result)


def test_osm_waits_at_least_one_second_between_requests() -> None:
    clock = [0.0]
    sleeps: list[float] = []

    def monotonic() -> float:
        return clock[0]

    def sleep(seconds: float) -> None:
        sleeps.append(seconds)
        clock[0] += seconds

    client = OSMClient(
        fetch=lambda url, timeout: b"[]", monotonic=monotonic, sleep=sleep
    )
    client.check("Muster AG", "Schwalbenweg 2", "9436", "Balgach")
    assert sleeps == []
    clock[0] += 0.25
    client.check("Muster AG", "Schwalbenweg 2", "9436", "Balgach")
    assert len(sleeps) == 1
    assert sleeps[0] == pytest.approx(0.75)
    # Nach langer Pause wird nicht gewartet.
    clock[0] += 5.0
    client.check("Muster AG", "Schwalbenweg 2", "9436", "Balgach")
    assert len(sleeps) == 1


def test_osm_network_error_is_reported_as_osm_error() -> None:
    def fetch(url: str, timeout: float) -> bytes:
        raise urllib.error.URLError("offline")

    client = OSMClient(fetch=fetch, sleep=lambda s: None)
    with pytest.raises(OSMError):
        client.check("Muster AG", "Schwalbenweg 2", "9436", "Balgach")


def _pipeline(tmp_path: Path) -> tuple[Pipeline, Store]:
    settings = Settings(tmp_path / "einstellungen.json")
    store = Store(tmp_path / "daten.db")
    pipeline = Pipeline(
        settings,
        store,
        templates_file=tmp_path / "vorlagen.json",
        address_fetcher=lambda url, timeout: b'{"results": []}',
    )
    return pipeline, store


def _job(**values) -> Job:
    data = {
        "id": "ostjob:osm",
        "source": "ostjob",
        "source_id": "osm",
        "title": "Fertigungsplaner",
        "company": "Halter Personal Consulting GmbH",
        "street": "Schwalbenweg 2",
        "zip": "9436",
        "city": "Balgach",
        "description": "Fertigung planen.",
        "raw": {"company": {"homepage": "https://halterpersonal.ch"}},
    }
    data.update(values)
    return Job(**data)


class FakeOSM:
    def __init__(self, result=None, error=None) -> None:
        self.calls: list[tuple[str, str, str, str]] = []
        self.result = result or {"status": "not_found"}
        self.error = error

    def check(self, company: str, street: str, zip_code: str, city: str) -> dict:
        self.calls.append((company, street, zip_code, city))
        if self.error is not None:
            raise self.error
        return dict(self.result)


def test_pipeline_osm_check_caches_and_does_not_log_an_error(tmp_path) -> None:
    pipeline, store = _pipeline(tmp_path)
    store.upsert_job(_job())
    fake = FakeOSM({"status": "not_found"})
    pipeline._osm_client = fake

    first = pipeline.osm_check("ostjob:osm")
    second = pipeline.osm_check("ostjob:osm")

    assert len(fake.calls) == 1
    assert "kein Eintrag gefunden" in first
    assert "kein Fehler" in first
    assert "aus Cache" in second
    # Die leere OSM-Antwort ist ein Hinweis, kein Fehler.
    assert not [event for event in store.events() if event["kind"] == "fehler"]

    # Der Zwischenspeicher liegt in der Ablage und gilt auch nach einem Neustart.
    other = Pipeline(
        Settings(tmp_path / "einstellungen.json"),
        Store(tmp_path / "daten.db"),
        templates_file=tmp_path / "vorlagen.json",
    )
    fresh = FakeOSM({"status": "found", "name": "Halter Personal Consulting"})
    other._osm_client = fresh
    third = other.osm_check("ostjob:osm")
    assert fresh.calls == []
    assert "aus Cache" in third


def test_pipeline_osm_check_retries_after_network_error(tmp_path) -> None:
    pipeline, store = _pipeline(tmp_path)
    store.upsert_job(_job())
    fake = FakeOSM(error=OSMError("Zeitüberschreitung"))
    pipeline._osm_client = fake

    message = pipeline.osm_check("ostjob:osm")
    assert len(fake.calls) == 1
    assert "nicht möglich" in message
    assert "Kein Fehler" in message
    row = store.get_job("ostjob:osm")
    raw = json.loads(row["raw"])
    assert raw["osm_check"]["status"] == "unavailable"
    # Ein Fehler wird nicht dauerhaft gespeichert.
    pipeline.osm_check("ostjob:osm")
    assert len(fake.calls) == 2


def test_pipeline_osm_check_needs_no_request_for_incomplete_address(tmp_path) -> None:
    pipeline, store = _pipeline(tmp_path)
    store.upsert_job(_job(street="", zip="", city=""))
    fake = FakeOSM()
    pipeline._osm_client = fake

    message = pipeline.osm_check("ostjob:osm")

    assert fake.calls == []
    assert "Adresse unvollständig" in message


def _raw_with_check(
    street: str = "Schwalbenweg 2",
    status: str = ADDRESS_VERIFIED,
    osm_result: dict | None = None,
) -> dict:
    raw: dict = {
        "address_check": {
            "key": address_key(street, "9436", "Balgach"),
            "status": status,
            "reason": "Befund",
        }
    }
    if osm_result is not None:
        raw["osm_check"] = osm_result
    return raw


def test_idle_osm_checks_one_address_per_call_and_marks_it(tmp_path) -> None:
    pipeline, store = _pipeline(tmp_path)
    store.upsert_job(_job(id="ostjob:a", source_id="a", street="Schwalbenweg 2"))
    store.upsert_job(
        _job(id="ostjob:b", source_id="b", street="Bahnhofstrasse 1")
    )
    fake = FakeOSM({"status": "not_found"})
    pipeline._osm_client = fake
    pipeline._addresses = _VerifyLookup("confirmed")
    pipeline._page_fetcher = lambda url: ""

    first = pipeline.osm_check_next()
    assert first in {"ostjob:a", "ostjob:b"}
    assert len(fake.calls) == 1
    first_row = store.get_job(first)
    first_raw = json.loads(first_row["raw"])
    assert first_raw["osm_check"]["status"] == "not_found"
    assert first_raw["address_check"]["status"] == ADDRESS_UNSURE

    second = pipeline.osm_check_next()
    assert {first, second} == {"ostjob:a", "ostjob:b"}
    assert len(fake.calls) == 2

    # Beide haben jetzt ein frisches Ergebnis und einen Ampelbefund.
    assert pipeline.osm_check_next() == ""
    assert len(fake.calls) == 2
    assert not [event for event in store.events() if event["kind"] == "fehler"]


def test_idle_osm_copies_cached_result_without_a_request(tmp_path) -> None:
    pipeline, store = _pipeline(tmp_path)
    key = osm.query_key("Halter Personal Consulting GmbH", "Schwalbenweg 2", "9436", "Balgach")
    store.meta_set(
        "osm_cache",
        json.dumps(
            {
                key: {
                    "key": key,
                    "status": "found",
                    "name": "Halter Personal Consulting GmbH",
                    "checked_at": "2026-12-15T10:00:00+00:00",
                }
            }
        ),
    )
    store.upsert_job(_job(raw=_raw_with_check()))
    fake = FakeOSM(error=AssertionError("darf nicht abgefragt werden"))
    pipeline._osm_client = fake

    checked = pipeline.osm_check_next()

    assert checked == "ostjob:osm"
    assert fake.calls == []
    raw = json.loads(store.get_job("ostjob:osm")["raw"])
    assert raw["osm_check"]["status"] == "found"
    assert raw["osm_check"]["key"] == key


def test_idle_osm_waits_after_network_error_before_retry(tmp_path) -> None:
    pipeline, store = _pipeline(tmp_path)
    key = osm.query_key("Halter Personal Consulting GmbH", "Schwalbenweg 2", "9436", "Balgach")
    recent = datetime.now(timezone.utc).isoformat(timespec="seconds")
    store.upsert_job(
        _job(
            raw=_raw_with_check(
                osm_result={"key": key, "status": "unavailable", "checked_at": recent}
            )
        )
    )
    fake = FakeOSM({"status": "not_found"})
    pipeline._osm_client = fake
    assert pipeline.osm_check_next() == ""
    assert fake.calls == []

    old = (datetime.now(timezone.utc) - timedelta(minutes=11)).isoformat(
        timespec="seconds"
    )
    store.update_job(
        "ostjob:osm",
        raw=json.dumps(
            _raw_with_check(
                osm_result={"key": key, "status": "unavailable", "checked_at": old}
            )
        ),
    )
    assert pipeline.osm_check_next() == "ostjob:osm"
    assert len(fake.calls) == 1


def test_idle_osm_rechecks_old_result_and_ignores_old_cache(tmp_path) -> None:
    pipeline, store = _pipeline(tmp_path)
    key = osm.query_key("Halter Personal Consulting GmbH", "Schwalbenweg 2", "9436", "Balgach")
    old = (datetime.now(timezone.utc) - timedelta(days=31)).isoformat(
        timespec="seconds"
    )
    store.meta_set(
        "osm_cache",
        json.dumps(
            {key: {"key": key, "status": "not_found", "checked_at": old}}
        ),
    )
    store.upsert_job(
        _job(
            raw=_raw_with_check(
                osm_result={"key": key, "status": "not_found", "checked_at": old}
            )
        )
    )
    fake = FakeOSM({"status": "found", "name": "Halter Personal Consulting"})
    pipeline._osm_client = fake

    assert pipeline.osm_check_next() == "ostjob:osm"
    assert len(fake.calls) == 1
    raw = json.loads(store.get_job("ostjob:osm")["raw"])
    assert raw["osm_check"]["status"] == "found"
    age = datetime.now(timezone.utc) - datetime.fromisoformat(
        raw["osm_check"]["checked_at"]
    )
    assert age < timedelta(minutes=1)


def test_idle_osm_verifies_address_with_fresh_osm_but_no_verdict(tmp_path) -> None:
    pipeline, store = _pipeline(tmp_path)
    key = osm.query_key("Halter Personal Consulting GmbH", "Schwalbenweg 2", "9436", "Balgach")
    recent = datetime.now(timezone.utc).isoformat(timespec="seconds")
    store.upsert_job(
        _job(
            raw={
                "company": {"homepage": "https://halterpersonal.ch"},
                "osm_check": {"key": key, "status": "found", "checked_at": recent},
            }
        )
    )
    fake = FakeOSM(error=AssertionError("OSM darf nicht erneut gefragt werden"))
    pipeline._osm_client = fake
    pipeline._addresses = _VerifyLookup(
        "confirmed",
        PhoneEntry(
            name="Halter Personal Consulting GmbH",
            street="Schwalbenweg 2",
            zip="9436",
            city="Balgach",
        ),
    )
    pipeline._page_fetcher = lambda url: ""

    assert pipeline.osm_check_next() == "ostjob:osm"
    assert fake.calls == []
    row = store.get_job("ostjob:osm")
    check = json.loads(row["raw"])["address_check"]
    assert check["status"] == ADDRESS_VERIFIED
    assert address_verdict(row)[0] == ADDRESS_VERIFIED


def test_idle_osm_skips_incomplete_addresses(tmp_path) -> None:
    pipeline, store = _pipeline(tmp_path)
    store.upsert_job(_job(id="ostjob:leer", source_id="leer", street="", zip="", city=""))
    store.upsert_job(
        _job(
            id="ostjob:ohne-nr",
            source_id="ohne-nr",
            street="Pizolcenter Restaurant",
        )
    )
    fake = FakeOSM()
    pipeline._osm_client = fake
    assert pipeline.osm_check_next() == ""
    assert fake.calls == []


# ---------------------------------------------------------------------------
# Ampel der Adresse


def test_address_verdict_needs_matching_saved_check() -> None:
    key = address_key("Schwalbenweg 2", "9436", "Balgach")
    check = {
        "key": key,
        "status": ADDRESS_VERIFIED,
        "reason": "Adresse durch Geoportal und Firmenquelle bestätigt.",
        "sources": ["Geoportal: Hausadresse bestätigt"],
        "checked_at": "2026-12-15T10:00:00+00:00",
    }
    row = {
        "street": "Schwalbenweg 2",
        "zip": "9436",
        "city": "Balgach",
        "raw": json.dumps({"address_check": check}),
    }
    status, tip = address_verdict(row)
    assert status == ADDRESS_VERIFIED
    assert "Adresse verifiziert" in tip
    assert "Geoportal" in tip

    # Andere Adresse: der alte Befund zählt nicht mehr.
    row["street"] = "Bahnhofstrasse 1"
    status, tip = address_verdict(row)
    assert status == ADDRESS_UNSURE
    assert "Noch nicht geprüft" in tip


def test_address_verdict_marks_missing_zip_or_wrong_zip() -> None:
    assert address_verdict({"street": "", "zip": "", "city": ""})[0] == ADDRESS_UNSURE
    assert (
        address_verdict({"street": "Weg 1", "zip": "", "city": "Balgach"})[0]
        == ADDRESS_UNSURE
    )
    assert (
        address_verdict({"street": "Weg 1", "zip": "12", "city": "Balgach"})[0]
        == ADDRESS_WRONG
    )


def test_address_verdict_stored_wrong_is_red() -> None:
    key = address_key("Weg 1", "9436", "Balgach")
    row = {
        "street": "Weg 1",
        "zip": "9436",
        "city": "Balgach",
        "raw": json.dumps(
            {
                "address_check": {
                    "key": key,
                    "status": ADDRESS_WRONG,
                    "reason": "Amtliche Hausadresse im Geoportal nicht gefunden.",
                }
            }
        ),
    }
    status, tip = address_verdict(row)
    assert status == ADDRESS_WRONG
    assert "offensichtlich falsch" in tip


def test_missing_osm_entry_keeps_green_and_is_only_a_hint() -> None:
    key = address_key("Schwalbenweg 2", "9436", "Balgach")
    row = {
        "street": "Schwalbenweg 2",
        "zip": "9436",
        "city": "Balgach",
        "raw": json.dumps(
            {
                "address_check": {
                    "key": key,
                    "status": ADDRESS_VERIFIED,
                    "reason": "Adresse durch Geoportal und Firmenquelle bestätigt.",
                },
                "osm_check": {"key": key, "status": "not_found"},
            }
        ),
    }
    status, tip = address_verdict(row)
    assert status == ADDRESS_VERIFIED
    assert "kein Eintrag gefunden" in tip
    assert "kein Fehler" in tip


def test_conflicting_osm_address_turns_green_to_orange() -> None:
    key = address_key("Schwalbenweg 2", "9436", "Balgach")
    row = {
        "street": "Schwalbenweg 2",
        "zip": "9436",
        "city": "Balgach",
        "raw": json.dumps(
            {
                "address_check": {"key": key, "status": ADDRESS_VERIFIED},
                "osm_check": {
                    "key": key,
                    "status": "other_address",
                    "name": "Halter Personal Consulting",
                },
            }
        ),
    }
    status, tip = address_verdict(row)
    assert status == ADDRESS_UNSURE
    assert "Widerspruch" in tip


def test_address_lookup_confirms_exact_official_address() -> None:
    def fetch(url: str, timeout: float) -> bytes:
        params = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        text = params["searchText"][0]
        if text == "Schwalbenweg 2, 9436 Balgach":
            results = [
                {
                    "weight": 5,
                    "attrs": {
                        "label": "Schwalbenweg 2 <b>9436 Balgach</b>",
                        "lat": 47.404533,
                        "lon": 9.600813,
                    },
                }
            ]
        else:
            results = []
        return json.dumps({"results": results}).encode("utf-8")

    lookup = AddressLookup(fetch=fetch)
    confirmed = lookup.address_check("Schwalbenweg 2", "9436", "Balgach")
    assert confirmed["status"] == "confirmed"
    assert confirmed["label"] == "Schwalbenweg 2 9436 Balgach"
    assert lookup.address_check("Weg 9", "9436", "Balgach")["status"] == "not_found"

    def offline(url: str, timeout: float) -> bytes:
        raise OSError("offline")

    unavailable = AddressLookup(fetch=offline).address_check(
        "Schwalbenweg 2", "9436", "Balgach"
    )
    assert unavailable["status"] == "unavailable"


class _VerifyLookup:
    def __init__(self, official="confirmed", entry=None) -> None:
        self.official = official
        self.entry = entry

    def complete(self, **kwargs):
        return addresses.Address(
            street=kwargs["street"], zip=kwargs["zip_code"], city=kwargs["city"]
        )

    def address_check(self, street: str, code: str, city: str) -> dict:
        if self.official == "unavailable":
            return {"status": "unavailable", "detail": "offline"}
        if self.official == "not_found":
            return {"status": "not_found"}
        return {"status": "confirmed", "label": f"{street} {code} {city}"}

    def phone_entry(self, company: str, place: str = "", code: str = ""):
        return self.entry

    def address_coordinates(self, *args):
        return None

    def town_centre(self, *args):
        return None


def _verified_page(url: str) -> str:
    if "halterpersonal.ch" in url:
        return "Halter Personal Consulting GmbH\nSchwalbenweg 2\n9436 Balgach\n"
    return ""


def test_complete_address_stores_green_with_geoportal_and_website(tmp_path) -> None:
    pipeline, store = _pipeline(tmp_path)
    pipeline._page_fetcher = _verified_page
    store.upsert_job(_job())
    pipeline._addresses = _VerifyLookup("confirmed")

    pipeline._complete_address(Job.from_row(store.get_job("ostjob:osm")))

    row = store.get_job("ostjob:osm")
    raw = json.loads(row["raw"])
    check = raw["address_check"]
    assert check["status"] == ADDRESS_VERIFIED
    assert any("Geoportal" in source for source in check["sources"])
    assert any("Firmenwebsite" in source for source in check["sources"])
    assert address_verdict(row)[0] == ADDRESS_VERIFIED


def test_complete_address_stores_green_with_phonebook_entry(tmp_path) -> None:
    pipeline, store = _pipeline(tmp_path)
    pipeline._page_fetcher = lambda url: ""
    pipeline._addresses = _VerifyLookup(
        "confirmed",
        PhoneEntry(
            name="Halter Personal Consulting GmbH",
            street="Schwalbenweg 2",
            zip="9436",
            city="Balgach",
        ),
    )
    store.upsert_job(_job())

    pipeline._complete_address(Job.from_row(store.get_job("ostjob:osm")))

    row = store.get_job("ostjob:osm")
    check = json.loads(row["raw"])["address_check"]
    assert check["status"] == ADDRESS_VERIFIED
    assert any("Telefonbuch" in source for source in check["sources"])


def test_complete_address_marks_unknown_official_address_red(tmp_path) -> None:
    pipeline, store = _pipeline(tmp_path)
    pipeline._page_fetcher = lambda url: ""
    pipeline._addresses = _VerifyLookup("not_found")
    store.upsert_job(_job())

    pipeline._complete_address(Job.from_row(store.get_job("ostjob:osm")))

    row = store.get_job("ostjob:osm")
    check = json.loads(row["raw"])["address_check"]
    assert check["status"] == ADDRESS_WRONG
    assert "nicht gefunden" in check["reason"]
    assert address_verdict(row)[0] == ADDRESS_WRONG


def test_complete_address_stays_orange_on_geoportal_error(tmp_path) -> None:
    pipeline, store = _pipeline(tmp_path)
    pipeline._page_fetcher = lambda url: ""
    pipeline._addresses = _VerifyLookup("unavailable")
    store.upsert_job(_job())

    pipeline._complete_address(Job.from_row(store.get_job("ostjob:osm")))

    row = store.get_job("ostjob:osm")
    check = json.loads(row["raw"])["address_check"]
    assert check["status"] == ADDRESS_UNSURE
    assert "nicht erreichbar" in check["reason"]
    assert address_verdict(row)[0] == ADDRESS_UNSURE


def test_complete_address_without_company_source_stays_orange(tmp_path) -> None:
    pipeline, store = _pipeline(tmp_path)
    pipeline._page_fetcher = lambda url: ""
    pipeline._addresses = _VerifyLookup("confirmed", None)
    store.upsert_job(_job())

    pipeline._complete_address(Job.from_row(store.get_job("ostjob:osm")))

    row = store.get_job("ostjob:osm")
    check = json.loads(row["raw"])["address_check"]
    assert check["status"] == ADDRESS_UNSURE
    assert "nicht bestätigt" in check["reason"]
    assert address_verdict(row)[0] == ADDRESS_UNSURE


def test_conflicting_phonebook_address_stays_orange(tmp_path) -> None:
    pipeline, store = _pipeline(tmp_path)
    pipeline._page_fetcher = _verified_page
    pipeline._addresses = _VerifyLookup(
        "confirmed",
        PhoneEntry(
            name="Halter Personal Consulting GmbH",
            street="Bahnhofstrasse 1",
            zip="9436",
            city="Balgach",
        ),
    )
    store.upsert_job(_job())

    pipeline._complete_address(Job.from_row(store.get_job("ostjob:osm")))

    row = store.get_job("ostjob:osm")
    check = json.loads(row["raw"])["address_check"]
    assert check["status"] == ADDRESS_UNSURE
    assert any("widersprechen" in note or "Telefonbuch" in note for note in check["notes"])


def test_contact_address_verdict_uses_its_own_saved_check() -> None:
    work_key = address_key("Schwalbenweg 2", "9436", "Balgach")
    contact_key = address_key("Bahnhofstrasse 1", "9000", "St. Gallen")
    row = {
        "street": "Schwalbenweg 2",
        "zip": "9436",
        "city": "Balgach",
        "contact_street": "Bahnhofstrasse 1",
        "contact_zip": "9000",
        "contact_city": "St. Gallen",
        "raw": json.dumps(
            {
                "address_check": {
                    "key": work_key,
                    "status": ADDRESS_VERIFIED,
                    "reason": "Arbeit bestätigt",
                },
                "contact_address_check": {
                    "key": contact_key,
                    "status": ADDRESS_WRONG,
                    "reason": "Kontakt falsch",
                },
            }
        ),
    }
    assert address_verdict(row)[0] == ADDRESS_VERIFIED
    status, tip = contact_address_verdict(row)
    assert status == ADDRESS_WRONG
    assert "Kontakt falsch" in tip
    # Ohne eigene Kontaktfelder gilt dieselbe Adresse und derselbe Befund.
    work_only = {
        "street": "Schwalbenweg 2",
        "zip": "9436",
        "city": "Balgach",
        "raw": row["raw"],
    }
    old = json.loads(work_only["raw"])
    old.pop("contact_address_check")
    work_only["raw"] = json.dumps(old)
    assert contact_address_verdict(work_only)[0] == ADDRESS_VERIFIED


def test_pipeline_osm_check_queries_differing_addresses_five_seconds_apart(
    tmp_path,
) -> None:
    pipeline, store = _pipeline(tmp_path)
    store.upsert_job(
        _job(
            contact_street="Bahnhofstrasse 1",
            contact_zip="9000",
            contact_city="St. Gallen",
        )
    )
    now = [0.0]
    sleeps: list[float] = []
    fetch_times: list[float] = []

    def clock() -> float:
        return now[0]

    def sleep(seconds: float) -> None:
        sleeps.append(seconds)
        now[0] += seconds

    def fetch(url: str, timeout: float) -> bytes:
        fetch_times.append(now[0])
        return b"[]"

    pipeline._osm_client = OSMClient(fetch=fetch, monotonic=clock, sleep=sleep)
    message = pipeline.osm_check("ostjob:osm")

    assert len(fetch_times) == 2
    assert fetch_times[1] - fetch_times[0] >= 5.0
    assert sleeps == [5.0]
    assert "Arbeitsadresse" in message and "Kontaktadresse" in message
    row = store.get_job("ostjob:osm")
    raw = json.loads(row["raw"])
    assert raw["osm_check"]["key"] == osm.query_key(
        "Halter Personal Consulting GmbH",
        "Schwalbenweg 2",
        "9436",
        "Balgach",
    )
    assert raw["contact_osm_check"]["key"] == osm.query_key(
        "Halter Personal Consulting GmbH",
        "Bahnhofstrasse 1",
        "9000",
        "St. Gallen",
    )


def test_pipeline_osm_check_same_address_queries_once(tmp_path) -> None:
    pipeline, store = _pipeline(tmp_path)
    store.upsert_job(
        _job(
            contact_street="Schwalbenweg 2",
            contact_zip="9436",
            contact_city="Balgach",
        )
    )
    fake = FakeOSM({"status": "not_found"})
    pipeline._osm_client = fake

    pipeline.osm_check("ostjob:osm")

    assert len(fake.calls) == 1
    raw = json.loads(store.get_job("ostjob:osm")["raw"])
    assert "osm_check" in raw
    assert "contact_osm_check" not in raw


def test_complete_address_verifies_work_and_contact_separately(tmp_path) -> None:
    pipeline, store = _pipeline(tmp_path)
    pipeline._page_fetcher = lambda url: ""
    pipeline._addresses = _VerifyLookup("confirmed", None)
    store.upsert_job(
        _job(
            contact_street="Bahnhofstrasse 1",
            contact_zip="9000",
            contact_city="St. Gallen",
        )
    )

    pipeline._complete_address(Job.from_row(store.get_job("ostjob:osm")))

    row = store.get_job("ostjob:osm")
    raw = json.loads(row["raw"])
    assert raw["address_check"]["key"] == address_key(
        "Schwalbenweg 2", "9436", "Balgach"
    )
    assert raw["contact_address_check"]["key"] == address_key(
        "Bahnhofstrasse 1", "9000", "St. Gallen"
    )
    assert raw["address_check"]["key"] != raw["contact_address_check"]["key"]


def test_postal_address_and_pdf_use_contact_address(tmp_path, monkeypatch) -> None:
    pipeline, store = _pipeline(tmp_path)
    job = _job(
        contact_street="Bahnhofstrasse 1",
        contact_zip="9000",
        contact_city="St. Gallen",
    )
    assert pipeline._postal_address(job) == (
        "Halter Personal Consulting GmbH\n"
        "Bahnhofstrasse 1\n"
        "9000 St. Gallen"
    )
    # Ohne eigene Kontaktadresse gilt die Arbeitsadresse.
    only_work = _job()
    assert pipeline._postal_address(only_work).endswith(
        "Schwalbenweg 2\n9436 Balgach"
    )

    captured: dict[str, object] = {}

    def fake_letter(profile, title, company, text, **kwargs):
        captured.update(kwargs)
        return tmp_path / "brief.pdf"

    monkeypatch.setattr(pipeline_module, "write_cover_letter", fake_letter)
    pipeline._attachments(
        job,
        SimpleNamespace(contact_name=""),
        "Anschreiben",
        files=[],
    )
    assert captured["street"] == "Bahnhofstrasse 1"
    assert captured["zip_code"] == "9000"
    assert captured["city"] == "St. Gallen"
