from __future__ import annotations

import urllib.error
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
    config.set("search.jobscout24_details", 5)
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


def test_search_stops_at_the_detail_budget(tmp_path) -> None:
    fake = FakeClient()
    jobs = search_jobs(
        settings(tmp_path, **{"search.jobscout24_details": 1}),
        client=fake,
        now=datetime(2026, 12, 8, 9, 0),
    )
    # Nur eine Detailseite; die zweite Stelle bleibt mit dem Auszug der Karte.
    assert [call[0] for call in fake.calls] == ["search", "detail"]
    assert len(jobs) == 2
    pending = [job for job in jobs if job.raw["jobscout24"].get("detail_pending")]
    assert len(pending) == 1
    assert pending[0].source_id == SECOND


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
