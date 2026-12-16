from __future__ import annotations

import json
import urllib.error
import urllib.parse
from datetime import date, datetime

import pytest

from autoapplication.core import jobscout24
from autoapplication.core.config import Settings
from autoapplication.core.jobscout24 import (
    Jobscout24Client,
    Jobscout24Error,
    detail_job,
    parse_detail,
    parse_relative_date,
    parse_results,
    search_jobs,
    split_city,
    town,
    workload_range,
)

FIRST = "11111111-1111-1111-1111-111111111111"
SECOND = "22222222-2222-2222-2222-222222222222"


def card(
    source_id: str,
    title: str,
    company: str,
    place: str,
    snippet: str,
    workload: str,
    age: str,
) -> str:
    """Eine Trefferkarte der Suchseite, im Aufbau der echten Seite."""
    return f"""
<div data-testid="vacancy-search-result" class="card">
  <div class="grid-area_companydetails">
    <p class="text c_fg.default"> {company}</p>
    <p class="text c_fg.subtle"> {place}<!-- --> </p>
  </div>
  <div class="grid-area_jobtitle">
    <a href="/de/job/{source_id}/"><h2 data-slot="title" class="card__title">{title}</h2></a>
  </div>
  <div data-slot="body">
    <div data-slot="description" class="card__description">{snippet}</div>
    <ul>
      <li><div class="d_flex badge badge--size_default badge--variant_default"><svg></svg>{workload}</div></li>
      <li><div class="d_flex badge badge--size_default badge--variant_default"><svg></svg>Festanstellung</div></li>
      <li><div class="d_flex badge badge--size_default badge--variant_default"><svg></svg>{age}</div></li>
    </ul>
  </div>
</div>
"""


RESULTS = (
    card(
        FIRST,
        "Lagermitarbeiter (m/w/d)",
        "Muster AG",
        "Wangen SZ",
        "Für unser Lager in Wil.",
        "100%",
        "Vor 2 Wochen",
    )
    + card(
        SECOND,
        "Speditionsfachmann",
        "Beispiel Logistik AG",
        "St. Gallen",
        "Führung der Spedition in St. Gallen.",
        "80-100%",
        "Gestern",
    )
)

DETAIL = """<!doctype html>
<html><head>
<script type="application/ld+json">
{"@context": "https://schema.org", "@graph": [
  {"@type": "WebSite", "name": "JobScout24"},
  {"@type": "JobPosting",
   "title": "Lagermitarbeiter",
   "description": "Für unser Lager in Wil.\\nKontakt: Frau Meier, personal@muster.ch",
   "datePosted": "2026-12-01",
   "validThrough": "2027-01-15",
   "employmentType": "FULL_TIME",
   "workHours": "80-100%",
   "industry": "Logistics",
   "occupationalCategory": "Warehousing",
   "skills": ["Staplerausweis"],
   "hiringOrganization": {"@type": "Organization", "name": "Muster AG"},
   "jobLocation": {"@type": "Place",
     "address": {"@type": "PostalAddress", "addressCountry": "CH",
                 "streetAddress": "Bahnhofstrasse 1", "postalCode": "9500",
                 "addressLocality": "Wil"},
     "geo": {"@type": "GeoCoordinates", "latitude": 47.46, "longitude": 9.04}},
   "identifier": {"@type": "PropertyValue", "value": "__ID__"},
   "url": "https://www.jobscout24.ch/de/job/__ID__/"}
]}
</script></head><body></body></html>
""".replace("__ID__", FIRST)

SECOND_DETAIL = (
    DETAIL.replace(FIRST, SECOND)
    .replace('"title": "Lagermitarbeiter"', '"title": "Speditionsfachmann"')
    .replace('"description": "Für unser Lager in Wil.', '"description": "Führung der Spedition.')
)


class FakeClient:
    """Client-Attrappe: liefert feste Seiten und merkt sich die Aufrufe."""

    def __init__(self, results: str = RESULTS, detail: str = DETAIL) -> None:
        self.results = results
        self.detail = detail
        self.calls: list[tuple[str, ...]] = []

    def search_page(self, term: str = "", location: str = "", page: int = 1) -> str:
        self.calls.append(("search", term, location, str(page)))
        if isinstance(self.results, Exception):
            raise self.results
        return self.results

    def detail_page(self, source_id: str) -> str:
        self.calls.append(("detail", source_id))
        if isinstance(self.detail, Exception):
            raise self.detail
        if source_id == SECOND and "__ID__" not in self.detail:
            return SECOND_DETAIL
        return self.detail


def settings(tmp_path, **values) -> Settings:
    config = Settings(tmp_path / "einstellungen.json")
    config.set("search.api_enabled", False)
    config.set("search.jobscout24_enabled", True)
    config.set("search.queries", ["Spedition"])
    config.set("search.place", "Balgach 9436 (SG)")
    config.set("search.workload_min", 0)
    config.set("search.workload_max", 100)
    config.set("search.max_pages", 1)
    config.set("search.max_age_days", 90)
    for key, value in values.items():
        config.set(key, value)
    return config


# ----------------------------------------------------------------------
# Karten der Suchseite
# ----------------------------------------------------------------------
def test_results_become_jobs() -> None:
    jobs = parse_results(RESULTS, date(2026, 12, 8))
    assert len(jobs) == 2
    first, second = jobs
    assert first.id == f"jobscout24:{FIRST}"
    assert first.source == "jobscout24"
    assert first.title == "Lagermitarbeiter (m/w/d)"
    assert first.company == "Muster AG"
    assert first.city == "Wangen"
    assert first.canton == "Schwyz"
    assert first.workload == "100 %"
    assert first.published == "2026-11-24"
    assert first.description == "Für unser Lager in Wil."
    assert first.url == f"https://www.jobscout24.ch/de/job/{FIRST}/"
    assert first.raw["urlApplication"] == first.url
    assert second.city == "St. Gallen"
    assert second.canton == ""
    assert second.published == "2026-12-07"
    assert second.workload == "80-100 %"


def test_card_text_is_cleaned() -> None:
    jobs = parse_results(RESULTS, date(2026, 12, 8))
    assert "<" not in jobs[0].description
    assert "  " not in jobs[0].title


def test_empty_page_has_no_jobs() -> None:
    assert parse_results("") == []
    assert parse_results("<html><body>Keine Treffer</body></html>") == []


def test_relative_dates() -> None:
    reference = date(2026, 12, 8)
    assert parse_relative_date("Vor 2 Wochen", reference) == "2026-11-24"
    assert parse_relative_date("vor 3 Tagen", reference) == "2026-12-05"
    assert parse_relative_date("Gestern", reference) == "2026-12-07"
    assert parse_relative_date("Heute", reference) == "2026-12-08"
    assert parse_relative_date("Vor 1 Monat", reference) == "2026-11-08"
    assert parse_relative_date("Promoted", reference) == ""


def test_workload_range() -> None:
    assert workload_range("100%") == (100, 100)
    assert workload_range("80-100%") == (80, 100)
    assert workload_range("100 - 80 %") == (80, 100)
    assert workload_range("Festanstellung") == (0, 0)


def test_split_city_keeps_unknown_text() -> None:
    assert split_city("Wangen SZ") == ("Wangen", "Schwyz")
    assert split_city("St. Gallen") == ("St. Gallen", "")
    assert split_city("Zürich ZH") == ("Zürich", "Zürich")
    assert split_city("Luzern-Littau") == ("Luzern-Littau", "")
    # «AI» ist ein Kanton, «AG» auch - ein Firmenzusatz soll aber nicht greifen.
    assert split_city("Muster AG") == ("Muster", "Aargau")


def test_town_from_the_place_setting(tmp_path) -> None:
    config = Settings(tmp_path / "einstellungen.json")
    config.set("search.place", "Balgach 9436 (SG)")
    assert town(config) == "Balgach"
    config.set("search.place", "St. Gallen")
    assert town(config) == "St. Gallen"
    config.set("search.place", "")
    assert town(config) == ""


# ----------------------------------------------------------------------
# Detailseite
# ----------------------------------------------------------------------
def test_detail_has_the_full_ad() -> None:
    job = parse_detail(DETAIL, FIRST)
    assert job is not None
    assert job.id == f"jobscout24:{FIRST}"
    assert job.title == "Lagermitarbeiter"
    assert job.company == "Muster AG"
    assert job.city == "Wil"
    assert job.zip == "9500"
    assert job.street == "Bahnhofstrasse 1"
    assert job.workload == "80-100 %"
    assert (job.workload_min, job.workload_max) == (80, 100)
    assert job.published == "2026-12-01"
    assert "Für unser Lager in Wil." in job.description
    assert job.contact_email == "personal@muster.ch"
    assert job.raw["jobscout24"]["valid_through"] == "2027-01-15"
    assert "Staplerausweis" in job.keywords


def test_detail_without_company_address_sets_contact_equal_to_work() -> None:
    job = parse_detail(DETAIL, FIRST)
    assert job is not None
    assert (job.contact_street, job.contact_zip, job.contact_city) == (
        job.street,
        job.zip,
        job.city,
    )


def test_detail_keeps_a_different_hiring_organization_address_as_contact() -> None:
    html = DETAIL.replace(
        '"hiringOrganization": {"@type": "Organization", "name": "Muster AG"}',
        '"hiringOrganization": {"@type": "Organization", "name": "Muster AG", '
        '"address": {"@type": "PostalAddress", '
        '"streetAddress": "Personalweg 5", "postalCode": "9000", '
        '"addressLocality": "St. Gallen"}}',
    )
    job = parse_detail(html, FIRST)
    assert job is not None
    assert (job.street, job.zip, job.city) == (
        "Bahnhofstrasse 1",
        "9500",
        "Wil",
    )
    assert (job.contact_street, job.contact_zip, job.contact_city) == (
        "Personalweg 5",
        "9000",
        "St. Gallen",
    )


def _detail_from_posting(description: str, organization: dict | None = None) -> str:
    posting = {
        "@context": "https://schema.org",
        "@type": "JobPosting",
        "title": "Lagermitarbeiter",
        "description": description,
        "datePosted": "2026-12-01",
        "hiringOrganization": organization
        or {"@type": "Organization", "name": "Muster AG"},
        "jobLocation": {
            "@type": "Place",
            "address": {
                "@type": "PostalAddress",
                "addressCountry": "CH",
                "streetAddress": "Bahnhofstrasse 1",
                "postalCode": "9500",
                "addressLocality": "Wil",
            },
        },
        "identifier": {"@type": "PropertyValue", "value": FIRST},
    }
    return (
        '<script type="application/ld+json">'
        + json.dumps(posting, ensure_ascii=False)
        + "</script>"
    )


def test_detail_reads_contact_address_from_the_contact_block() -> None:
    # Das Inserat nennt als Arbeitsort Wil, die Bewerbung geht aber an die
    # Personalabteilung in Berneck. Die Organisationsadresse fehlt im JSON-LD.
    page = _detail_from_posting(
        "Für unser Lager in Wil.\n\nKontakt\nMuster AG\nFrau Meier\n"
        "Personalweg 5\nCH-9442 Berneck"
    )
    job = parse_detail(page, FIRST)
    assert job is not None
    assert (job.street, job.zip, job.city) == ("Bahnhofstrasse 1", "9500", "Wil")
    assert (job.contact_street, job.contact_zip, job.contact_city) == (
        "Personalweg 5",
        "9442",
        "Berneck",
    )


def test_contact_block_wins_over_the_organization_address() -> None:
    page = _detail_from_posting(
        "Für unser Lager in Wil.\n\nKontakt\nMuster AG\nFrau Meier\n"
        "Personalweg 5\n\n9442 Berneck",
        {
            "@type": "Organization",
            "name": "Muster AG",
            "address": {
                "@type": "PostalAddress",
                "streetAddress": "Zentrumsweg 2",
                "postalCode": "9500",
                "addressLocality": "Wil",
            },
        },
    )
    job = parse_detail(page, FIRST)
    assert job is not None
    assert (job.contact_street, job.contact_zip, job.contact_city) == (
        "Personalweg 5",
        "9442",
        "Berneck",
    )


def test_address_in_the_body_without_contact_heading_is_not_contact() -> None:
    page = _detail_from_posting(
        "Unsere Filiale: Personalweg 5, CH-9442 Berneck.\n\n"
        "Kontakt: Frau Meier, personal@muster.ch"
    )
    job = parse_detail(page, FIRST)
    assert job is not None
    assert (job.contact_street, job.contact_zip, job.contact_city) == (
        "Bahnhofstrasse 1",
        "9500",
        "Wil",
    )


def test_application_request_in_prose_sets_the_contact_address() -> None:
    page = _detail_from_posting(
        "Für unser Lager in Wil.\n\nBitte schicken Sie Ihre Bewerbung an "
        "Frau Meier, Muster AG, Personalweg 5, CH-9442 Berneck. "
        "Wir freuen uns auf Sie."
    )
    job = parse_detail(page, FIRST)
    assert job is not None
    assert (job.street, job.zip, job.city) == (
        "Bahnhofstrasse 1",
        "9500",
        "Wil",
    )
    assert (job.contact_street, job.contact_zip, job.contact_city) == (
        "Personalweg 5",
        "9442",
        "Berneck",
    )


def test_multiline_application_request_sets_the_contact_address() -> None:
    page = _detail_from_posting(
        "Für unser Lager in Wil.\n\nSenden Sie Ihre vollständigen "
        "Bewerbungsunterlagen an:\nFrau Meier\nMuster AG\nPersonalweg 5\n"
        "9442 Berneck"
    )
    job = parse_detail(page, FIRST)
    assert job is not None
    assert (job.contact_street, job.contact_zip, job.contact_city) == (
        "Personalweg 5",
        "9442",
        "Berneck",
    )


def test_detail_sets_the_commute() -> None:
    job = detail_job(DETAIL, FIRST, home=(47.5, 9.0))
    assert job is not None
    assert job.distance_km is not None
    assert 0 < job.distance_km < 20


def test_detail_without_jobposting_is_none() -> None:
    assert parse_detail("<html><body>Anzeige entfernt</body></html>", FIRST) is None


def test_detail_reads_the_region_when_present() -> None:
    html = DETAIL.replace('"addressLocality": "Wil"', '"addressLocality": "Wil", "addressRegion": "SG"')
    job = parse_detail(html, FIRST)
    assert job is not None
    assert job.canton == "St. Gallen"


# ----------------------------------------------------------------------
# Suche
# ----------------------------------------------------------------------
def test_search_loads_details_for_candidates(tmp_path) -> None:
    fake = FakeClient()
    jobs = search_jobs(settings(tmp_path), client=fake, now=datetime(2026, 12, 8, 9, 0))
    # Beide Karten passen; der volle Text kommt von der Detailseite.
    assert [job.title for job in jobs] == ["Lagermitarbeiter", "Speditionsfachmann"]
    assert [call[0] for call in fake.calls] == ["search", "detail", "detail"]
    assert jobs[0].zip == "9500"
    assert "detail_pending" not in jobs[0].raw["jobscout24"]


def test_search_keeps_the_loaded_detail_pages(tmp_path) -> None:
    # Die Pipeline liest die Anzeige aus diesem Zwischenspeicher. Sonst holt
    # sie dieselbe Seite ein zweites Mal - und der zweite Abruf kann als
    # «nicht mehr vorhanden» zurueckkommen.
    pages: dict[str, str] = {}
    jobs = search_jobs(
        settings(tmp_path), client=FakeClient(), now=datetime(2026, 12, 8, 9, 0), pages=pages
    )
    assert len(jobs) == 2
    assert pages[jobs[0].url] == DETAIL
    assert pages[jobs[1].url] == SECOND_DETAIL


def test_search_loads_every_detail_page_even_with_an_old_limit(tmp_path) -> None:
    # Frueher brach der Abruf nach 40 Detailseiten ab; die uebrigen Stellen
    # hatten keine Adresse. Jede passende Anzeige wird jetzt vollstaendig
    # geladen - auch wenn in alten Einstellungen noch eine kleine Zahl steht.
    fake = FakeClient()
    jobs = search_jobs(
        settings(tmp_path, **{"search.jobscout24_details": 1}),
        client=fake,
        now=datetime(2026, 12, 8, 9, 0),
    )
    assert [call[0] for call in fake.calls] == ["search", "detail", "detail"]
    assert len(jobs) == 2
    assert all(not job.raw["jobscout24"].get("detail_pending") for job in jobs)
    assert jobs[0].street == "Bahnhofstrasse 1"
    assert jobs[0].zip == "9500"


def test_search_keeps_cards_when_the_detail_fails(tmp_path) -> None:
    fake = FakeClient()
    fake.detail = Jobscout24Error("Die Anzeige ist nicht mehr vorhanden.")
    jobs = search_jobs(settings(tmp_path), client=fake, now=datetime(2026, 12, 8, 9, 0))
    assert jobs
    assert all(job.raw["jobscout24"].get("detail_pending") for job in jobs)


def test_search_applies_the_usual_filters(tmp_path) -> None:
    fake = FakeClient()
    jobs = search_jobs(
        settings(tmp_path, **{"search.exclude": "Spedition"}),
        client=fake,
        now=datetime(2026, 12, 8, 9, 0),
    )
    # Die zweite Karte nennt «Spedition» im Titel und faellt weg, bevor die
    # Detailseite gelesen wird.
    assert [call[1] for call in fake.calls if call[0] == "detail"] == [FIRST]
    assert [job.source_id for job in jobs] == [FIRST]


def test_search_respects_the_workload(tmp_path) -> None:
    fake = FakeClient()
    jobs = search_jobs(
        settings(tmp_path, **{"search.workload_max": 80}),
        client=fake,
        now=datetime(2026, 12, 8, 9, 0),
    )
    # «Bis 80 %» schliesst die reine 100-%-Stelle aus; 80-100 % bleibt möglich.
    assert [call[1] for call in fake.calls if call[0] == "detail"] == [SECOND]
    assert [job.title for job in jobs] == ["Speditionsfachmann"]


def test_search_reports_a_broken_search(tmp_path) -> None:
    fake = FakeClient()
    fake.results = Jobscout24Error("JobScout24 antwortet mit Fehler 503.")
    with pytest.raises(Jobscout24Error):
        search_jobs(settings(tmp_path), client=fake, now=datetime(2026, 12, 8, 9, 0))


def test_search_without_terms_asks_once(tmp_path) -> None:
    fake = FakeClient()
    search_jobs(
        settings(tmp_path, **{"search.queries": []}),
        client=fake,
        now=datetime(2026, 12, 8, 9, 0),
    )
    assert fake.calls[0] == ("search", "", "Balgach", "1")


def test_client_maps_404_to_a_readable_error() -> None:
    def missing(_url: str, _timeout: float) -> str:
        raise urllib.error.HTTPError(_url, 404, "not found", None, None)

    client = Jobscout24Client(fetch=missing)
    with pytest.raises(Jobscout24Error) as error:
        client.detail_page(FIRST)
    assert "nicht mehr vorhanden" in str(error.value)


def test_client_builds_allowed_urls() -> None:
    seen: list[str] = []

    def fetch(url: str, _timeout: float) -> str:
        seen.append(url)
        return RESULTS

    client = Jobscout24Client(fetch=fetch)
    client.search_page("Spedition", "Wil", 2)
    assert seen[0] == (
        "https://www.jobscout24.ch/de/jobs/?term=Spedition&location=Wil&page=2"
    )
    client.search_page("", "", 1)
    assert seen[1] == "https://www.jobscout24.ch/de/jobs/"
    # Keine gefilterten Suchadressen: robots.txt sperrt employment_grade_*,
    # page_size und publication_date.
    for url in seen:
        assert "employment_grade" not in url
        assert "page_size" not in url
        assert "publication_date" not in url


# ----------------------------------------------------------------------
# Reichweite, PLZ und Ort
# ----------------------------------------------------------------------
def geo_fetch(places: dict[str, str], coordinates: dict[str, tuple[float, float]]):
    """Ersetzt den Abruf beim Geoportal."""

    def fetch(url: str, timeout: float = 10.0) -> bytes:
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        text = query.get("searchText", [""])[0]
        origins = query.get("origins", [""])[0]
        results = []
        if origins == "address":
            results = [
                {
                    "weight": 100,
                    "attrs": {"label": "Bahnhofstrasse 1 8887 Mels"},
                }
            ]
        elif origins == "zipcode":
            # Wie das echte Geoportal: nur die PLZ allein findet etwas.
            if text.isdigit() and len(text) == 4:
                place = places.get(text, "")
                if place:
                    attrs: dict[str, object] = {"label": f"{text} - {place}"}
                    if place in coordinates:
                        latitude, longitude = coordinates[place]
                        attrs["lat"] = latitude
                        attrs["lon"] = longitude
                    results = [{"weight": 100, "attrs": attrs}]
        else:
            for place, (latitude, longitude) in coordinates.items():
                if text.casefold() == place.casefold():
                    results = [
                        {
                            "weight": 100,
                            "attrs": {
                                "label": f"<i>Ort</i> {place}",
                                "lat": latitude,
                                "lon": longitude,
                            },
                        }
                    ]
                    break
        return json.dumps({"results": results}).encode("utf-8")

    return fetch


class FakePlaces:
    """Ortsauskunft ohne Netz - wie PlaceLookup, nur mit festen Werten."""

    def __init__(
        self,
        places: dict[str, str] | None = None,
        coordinates: dict[str, tuple[float, float]] | None = None,
    ) -> None:
        self.places = places or {}
        self.coordinates_by_city = coordinates or {}

    def place(self, zip_code: str) -> str:
        return self.places.get(zip_code, "")

    def coordinates(self, zip_code: str, city: str):
        return self.coordinates_by_city.get(city)

    def align(self, zip_code, city, street="", verify=False):
        code = zip_code.strip()
        place = city.strip()
        if not code:
            return "", place
        if not place:
            return code, self.places.get(code, "")
        return code, place


def test_lookup_fills_the_place_from_the_postal_code() -> None:
    lookup = jobscout24.PlaceLookup(fetch=geo_fetch({"3123": "Belp"}, {}))
    assert lookup.align("3123", "") == ("3123", "Belp")


def test_lookup_drops_a_postal_code_of_another_place() -> None:
    # 3123 gehört zu Belp, nicht zu Mels: «3123 Mels» entsteht nicht.
    lookup = jobscout24.PlaceLookup(fetch=geo_fetch({"3123": "Belp"}, {}))
    assert lookup.align("3123", "Mels") == ("", "Mels")


def test_lookup_uses_the_postal_code_of_the_advertised_place() -> None:
    lookup = jobscout24.PlaceLookup(fetch=geo_fetch({"3123": "Belp"}, {}))
    assert lookup.align("3123", "Mels", "Bahnhofstrasse 1") == ("8887", "Mels")


def test_lookup_corrects_a_typo_and_keeps_the_postal_code(monkeypatch) -> None:
    # «8645 Rapperswi-Jona» ist nur ein Schreibfehler der amtlichen
    # Schreibweise; die PLZ bleibt stehen, statt wegzufallen.
    monkeypatch.setattr(
        jobscout24.geocode,
        "official_place",
        lambda name, fetch=None, timeout=10.0: "Rapperswil-Jona",
    )
    lookup = jobscout24.PlaceLookup(fetch=geo_fetch({"8645": "Jona"}, {}))
    assert lookup.align("8645", "Rapperswi-Jona") == ("8645", "Rapperswil-Jona")


def test_lookup_keeps_matching_zip_and_place() -> None:
    lookup = jobscout24.PlaceLookup(fetch=geo_fetch({"9500": "Wil"}, {}))
    assert lookup.align("9500", "Wil") == ("9500", "Wil")


def test_lookup_reads_coordinates_of_a_postal_code() -> None:
    calls: list[str] = []
    fetch = geo_fetch({"9436": "Balgach"}, {"Balgach": (47.4, 9.58)})

    def spy(url: str, timeout: float = 10.0) -> bytes:
        calls.append(url)
        return fetch(url, timeout)

    lookup = jobscout24.PlaceLookup(fetch=spy)
    assert lookup.coordinates("9436", "Balgach") == (47.4, 9.58)
    # Nur die PLZ: «9436 Balgach» liefert bei origins=zipcode keine Treffer.
    assert "searchText=9436" in calls[-1]
    assert "origins=zipcode" in calls[-1]
    assert "Balgach" not in calls[-1]


def test_lookup_coordinates_ignore_a_differently_written_city() -> None:
    lookup = jobscout24.PlaceLookup(
        fetch=geo_fetch({"8645": "Jona"}, {"Jona": (47.23, 8.84)})
    )
    # Das Inserat nennt die Gemeinde, die PLZ gehoert zur Ortschaft Jona.
    assert lookup.coordinates("8645", "Rapperswil-Jona") == (47.23, 8.84)


def test_lookup_coordinates_without_postal_code_use_the_place() -> None:
    lookup = jobscout24.PlaceLookup(
        fetch=geo_fetch({}, {"Balgach": (47.4, 9.58)})
    )
    assert lookup.coordinates("", "Balgach") == (47.4, 9.58)


def test_search_drops_jobs_outside_the_commute(tmp_path) -> None:
    # Ohne Detailseite bleibt die Karte mit ihrem Ort stehen; so laesst sich
    # die Entfernung aus dem Ort der Karte pruefen.
    fake = FakeClient(detail=Jobscout24Error("Detailseite fehlt."))
    places = FakePlaces(
        coordinates={"Wangen": (47.18, 8.81), "St. Gallen": (47.42, 9.37)}
    )
    config = settings(tmp_path, **{"search.max_commute_km": 30})
    jobs = search_jobs(
        config,
        client=fake,
        now=datetime(2026, 12, 8, 9, 0),
        home=(47.4, 9.58),
        lookup=places,
    )
    # Wangen SZ liegt rund 60 km entfernt, St. Gallen rund 16 km.
    assert [job.city for job in jobs] == ["St. Gallen"]
    assert jobs[0].distance_km is not None


def test_search_keeps_jobs_without_a_distance(tmp_path) -> None:
    fake = FakeClient(detail=Jobscout24Error("Detailseite fehlt."))
    config = settings(tmp_path, **{"search.max_commute_km": 30})
    jobs = search_jobs(
        config,
        client=fake,
        now=datetime(2026, 12, 8, 9, 0),
        home=(47.4, 9.58),
        lookup=FakePlaces(),
    )
    # Ohne ermittelbare Entfernung wird nichts stillschweigend verworfen.
    assert len(jobs) == 2
    assert all(job.distance_km is None for job in jobs)


def test_search_takes_the_city_from_the_postal_code_not_from_the_card(tmp_path) -> None:
    detail = DETAIL.replace(
        '"postalCode": "9500",\n                 "addressLocality": "Wil"',
        '"postalCode": "9500"',
    )
    fake = FakeClient(detail=detail)
    places = FakePlaces(places={"9500": "Wil"})
    jobs = search_jobs(
        settings(tmp_path),
        client=fake,
        now=datetime(2026, 12, 8, 9, 0),
        lookup=places,
    )
    # Die Karte nennt «Wangen» bzw. «St. Gallen»; die Detailseite hat nur die
    # PLZ. Der Ort kommt aus der PLZ, nicht aus der anderen Quelle.
    assert [job.city for job in jobs] == ["Wil", "Wil"]
    assert [job.zip for job in jobs] == ["9500", "9500"]


def test_card_place_with_sites_is_cleaned() -> None:
    page = card(
        FIRST,
        "Lagermitarbeiter",
        "Muster AG",
        "Vilters-Wang + 2 Standorte",
        "Für unser Lager.",
        "100%",
        "Heute",
    )
    jobs = parse_results(page, date(2026, 12, 8))
    assert jobs[0].city == "Vilters-Wang"


def test_street_in_the_card_place_bracket_is_kept() -> None:
    # «St. Gallen (Neumarkt 4)»: die Klammer nennt die Strasse.
    page = card(
        FIRST,
        "Sachbearbeiter",
        "Muster AG",
        "St. Gallen (Neumarkt 4)",
        "Immobilienbewirtschaftung.",
        "80-100%",
        "Heute",
    )
    jobs = parse_results(page, date(2026, 12, 8))

    assert jobs[0].city == "St. Gallen"
    assert jobs[0].street == "Neumarkt 4"


def test_street_in_the_detail_place_bracket_is_kept() -> None:
    page = DETAIL.replace(
        '"streetAddress": "Bahnhofstrasse 1", ', ""
    ).replace('"addressLocality": "Wil"', '"addressLocality": "St. Gallen (Neumarkt 4)"')
    job = parse_detail(page)

    assert job is not None
    assert job.city == "St. Gallen"
    assert job.street == "Neumarkt 4"


def test_card_place_that_is_only_a_region_stays_empty() -> None:
    page = card(
        FIRST,
        "Lagermitarbeiter",
        "Muster AG",
        "Region St. Gallen",
        "Für unser Lager.",
        "100%",
        "Heute",
    )
    jobs = parse_results(page, date(2026, 12, 8))
    assert jobs[0].city == ""


# ----------------------------------------------------------------------
# Seiten ohne JobPosting: der sichtbare Text
# ----------------------------------------------------------------------
TEXT_ONLY_DETAIL = """
<!DOCTYPE html><html><head>
<title>Trainee SAP Developer (w/m/d) – Job bei Würth IT Switzerland AG in Rorschach | JobScout24</title>
<script type="application/ld+json">{"@context": "https://schema.org", "@graph": [
  {"@type": "WebPage", "name": "SAP Developer FI/CO", "description": "Als Trainee SAP Developer lernst du SAP FI/CO kennen.\\n\\nFür weitere Auskünfte steht dir Herr Ogün Bozkurt zur Verfügung."},
  {"@type": "BreadcrumbList"}
]}</script>
</head><body>
<h1 class="textStyle_title4">Trainee SAP Developer (w/m/d)</h1>
<a class="link" href="/de/company/3a353b4c-wuerth-it-switzerland-ag/">Würth IT Switzerland AG</a>
<p class="text">Standort(e)</p><ul><li class="x"><p class="text grid-c_1">9400</p></li></ul>
<p class="text">Pensum</p><div class="d"><p class="text grid-c_1">100%</p></div>
<p><span class="c">Veröffentlicht vor 4 Stunden</span></p>
<a href="mailto:jobs@wuerth-management.com">E-Mail</a>
<script>self.__next_f=[[1,"{address:{place:\\"Rorschach\\",postalCode:\\"9400\\",street:null}}"]]</script>
</body></html>
"""


def test_jobposting_locality_drops_the_repeated_street() -> None:
    page = """
<script type="application/ld+json">{"@context": "https://schema.org", "@graph": [
 {"@type": "JobPosting", "title": "Köchin / Koch",
  "description": "Kalte und warme Speisen.",
  "datePosted": "2026-12-01",
  "hiringOrganization": {"@type": "Organization", "name": "Coop Restaurant"},
  "jobLocation": {"@type": "Place", "address": {"@type": "PostalAddress",
    "addressCountry": "CH", "streetAddress": "Breitestrasse 4",
    "addressLocality": "Rickenbach bei Wil - Breitestrasse 4", "postalCode": "9532"}}}
]}</script>
"""
    job = parse_detail(page, FIRST)
    assert job is not None
    assert (job.street, job.zip, job.city) == (
        "Breitestrasse 4",
        "9532",
        "Rickenbach bei Wil",
    )

    page2 = page.replace(
        '"streetAddress": "Breitestrasse 4"',
        '"streetAddress": "Pizolcenter Restaurant"',
    ).replace(
        '"addressLocality": "Rickenbach bei Wil - Breitestrasse 4"',
        '"addressLocality": "Mels Pizolcenter Restaurant"',
    ).replace('"postalCode": "9532"', '"postalCode": "8887"')
    job2 = parse_detail(page2, FIRST)
    assert job2 is not None
    # «Pizolcenter Restaurant» ist keine Strasse; das Telefonbuch sucht sie.
    assert (job2.street, job2.zip, job2.city) == ("", "8887", "Mels")


def test_a_page_without_jobposting_reads_the_visible_text() -> None:
    reference = date(2026, 12, 14)
    assert parse_detail(TEXT_ONLY_DETAIL, FIRST) is None
    job = jobscout24.parse_detail_text(TEXT_ONLY_DETAIL, FIRST, reference)
    assert job is not None
    assert job.title == "Trainee SAP Developer (w/m/d)"
    assert job.company == "Würth IT Switzerland AG"
    assert (job.city, job.zip) == ("Rorschach", "9400")
    assert job.workload == "100 %"
    assert job.published == "2026-12-14"
    assert job.contact_email == "jobs@wuerth-management.com"
    assert "SAP FI/CO" in job.description
    assert job.raw["jobscout24"]["detail_fallback"] is True


def test_fallback_reads_street_city_and_zip_from_the_location_block() -> None:
    page = TEXT_ONLY_DETAIL.replace(
        '<p class="text">Standort(e)</p><ul><li class="x">'
        '<p class="text grid-c_1">9400</p></li></ul>',
        '<p class="text">Standort(e)</p><ul><li class="x">'
        '<p class="text grid-c_1">Breitestrasse 4,</p>'
        '<p class="text grid-c_1">9532 Rickenbach bei Wil - Breitestrasse 4</p>'
        '</li></ul>',
    )
    job = jobscout24.parse_detail_text(page, FIRST, date(2026, 12, 14))
    assert job is not None
    assert (job.street, job.zip, job.city) == (
        "Breitestrasse 4",
        "9532",
        "Rickenbach bei Wil",
    )


def test_fallback_reads_the_contact_block_address() -> None:
    escaped_newline = chr(92) + "n"
    page = TEXT_ONLY_DETAIL.replace(
        "Für weitere Auskünfte steht dir Herr Ogün Bozkurt zur Verfügung.",
        escaped_newline.join(
            [
                "Kontakt",
                "Würth IT Switzerland AG",
                "Frau Meier",
                "Personalweg 5",
                "CH-9442 Berneck",
            ]
        ),
    )
    job = jobscout24.parse_detail_text(page, FIRST, date(2026, 12, 14))
    assert job is not None
    assert (job.street, job.zip, job.city) == ("", "9400", "Rorschach")
    assert (job.contact_street, job.contact_zip, job.contact_city) == (
        "Personalweg 5",
        "9442",
        "Berneck",
    )


def test_the_fallback_needs_a_title() -> None:
    assert jobscout24.parse_detail_text("<html><body>Nichts</body></html>") is None


def test_detail_job_uses_the_fallback() -> None:
    job = detail_job(TEXT_ONLY_DETAIL, FIRST, reference=date(2026, 12, 14))
    assert job is not None
    assert job.title == "Trainee SAP Developer (w/m/d)"


def test_similar_jobs_at_the_end_are_not_read() -> None:
    # Unter «Ähnliche Stellen» stehen fremde Firmen mit eigener Adresse und
    # eigenem Kontakt. Sie gehören nicht zu dieser Anzeige.
    page = TEXT_ONLY_DETAIL.replace(
        "</body></html>",
        '<h2 class="textStyle_title5">Ähnliche Stellen</h2>'
        '<a href="mailto:bewerbungen@beispiel.ch">E-Mail</a>'
        '<a href="/de/company/999-beispiel-ag/">Beispiel AG</a>'
        "</body></html>",
    )
    trimmed = jobscout24.without_similar_jobs(page)
    assert "bewerbungen@beispiel.ch" not in trimmed
    job = jobscout24.parse_detail_text(page, FIRST, date(2026, 12, 14))
    assert job is not None
    assert job.contact_email == "jobs@wuerth-management.com"
    assert job.company == "Würth IT Switzerland AG"
