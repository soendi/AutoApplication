from __future__ import annotations

import json
import urllib.error
from datetime import date, datetime, timezone

from autoapplication.core.config import Settings
from autoapplication.core.models import Job
from autoapplication.core.ostjob import (
    OstjobClient,
    OstjobError,
    PlaceOption,
    SearchQuery,
    build_url,
    bracket_canton,
    bracket_street,
    clean_place,
    looks_like_place,
    clean_zip,
    distance_limit_km,
    job_matches,
    parse_vacancy,
    search_jobs,
    slugify,
    web_url,
    workload_overlaps,
)

ITEM = {
    "id": 1088366,
    "title": "Lehre Kaufmann/-frau Internationale <b class=\"hi\">Speditionslogistik</b>",
    "companyId": 1656,
    "workplaceZip": "9423",
    "workplaceCity": "Altenrhein",
    "activity": "<p>Disposition und <strong>Transport</strong></p>",
    "requirements": "<ul><li>Zoll</li></ul>",
    "offer": "",
    "contact": "<em>Ihr Kontakt</em><br />Frau Volek<br />nadia.volek@example.ch",
    "urlApplication": "https://example.ch/bewerbung",
    "dateFirstPublished": "2026-07-30T15:06:55.000+02:00",
    "dateActualization": "2026-11-06",
    "keywords": "Spedition, Transport, Kaufmann, Kauffrau, Lehre, Altenrhein",
    "typeKey": 3,
    "typeValueMin": 80,
    "typeValueMax": 100,
    "homeOffice": False,
    "coordinates": [{"ort": "Altenrhein", "latitude": 47.491185, "longitude": 9.555511}],
    "cantons": ["St. Gallen"],
    "company": {
        "name": "Gebrüder Weiss AG",
        "homepage": "https://www.gw-world.com/ch/",
        "city": "Altenrhein",
        "zip": "9423",
        "street": "Bahnhofstrasse",
        "houseNumber": "12",
    },
}


def test_places_reads_the_suggestions() -> None:
    calls: list[str] = []
    payload = json.dumps(
        [
            {
                "place": "Balgach 9436 (SG)",
                "placePure": "Balgach",
                "placeCode": "balgach-sg-9436",
                "latitude": 47.405549,
                "longitude": 9.608726,
                "type": "city",
            },
            # Kanton und Bezirk kommen ohne Kennung - fuer die Felder untauglich.
            {"place": "Wil", "placePure": "Wil", "type": "district"},
            {
                "place": "Buchs 9470 (SG)",
                "placeCode": "buchs-sg-9470",
                "type": "city",
            },
        ]
    ).encode("utf-8")

    def fetch(url: str, timeout: float) -> bytes:
        calls.append(url)
        return payload

    places = OstjobClient(fetch=fetch).places("Balgach")

    assert calls and "/autocomplete/place?" in calls[0]
    assert "term=Balgach" in calls[0] and "limit=12" in calls[0]
    assert places == [
        PlaceOption(
            place="Balgach 9436 (SG)",
            code="balgach-sg-9436",
            latitude="47.405549",
            longitude="9.608726",
        ),
        PlaceOption(place="Buchs 9470 (SG)", code="buchs-sg-9470"),
    ]
    assert places[0].value == "Balgach 9436 (SG)"


def test_places_without_term_ask_nothing() -> None:
    def fetch(url: str, timeout: float) -> bytes:
        raise AssertionError("ohne Suchwort darf keine Anfrage laufen")

    assert OstjobClient(fetch=fetch).places("  ") == []


def test_slug_and_web_url() -> None:
    assert slugify("Lehre Kaufmann/-frau Internationale Speditionslogistik") == (
        "lehre-kaufmann-frau-internationale-speditionslogistik"
    )
    assert web_url(1088366, "Lagermitarbeiter Logistik") == (
        "https://www.ostjob.ch/job/lagermitarbeiter-logistik/1088366"
    )
    assert web_url(42) == "https://www.ostjob.ch/job/42"


def test_build_url_contains_filters() -> None:
    query = SearchQuery(
        query="Spedition",
        place="Balgach 9436 (SG)",
        place_code="balgach-sg-9436",
        place_value="Balgach 9436 (SG)",
        radius_km=15,
        lat="47.4055",
        lng="9.6087",
        page=2,
        page_size=10,
        order="by_relevance",
    )
    url = build_url(query)
    assert "api.ostjob.ch/frontend/vacancy/search?" in url
    assert "search=Spedition" in url
    assert "placeCode=balgach-sg-9436" in url
    assert "radius=15" in url
    assert "page=2" in url
    assert "pageSize=10" in url
    assert "lat=47.4055" in url


def test_parse_vacancy_cleans_html_and_distance() -> None:
    job = parse_vacancy(ITEM, home=(47.4055, 9.6087))
    assert job.id == "ostjob:1088366"
    assert job.company == "Gebrüder Weiss AG"
    assert "<b" not in job.title
    assert "Speditionslogistik" in job.title
    assert job.workload == "80-100 %"
    assert job.canton == "St. Gallen"
    assert job.street == "Bahnhofstrasse 12"
    assert job.zip == "9423"
    assert job.keywords[0] == "Spedition"
    assert "nadia.volek@example.ch" in job.contact_address()
    assert "gw-world.com" in job.domained()
    assert job.distance_km is not None and 0 < job.distance_km < 20
    assert job.published == "2026-07-30"
    assert job.apply_url.endswith("/bewerbung")
    assert "Zoll" in job.description
    assert "<li>" not in job.description


def test_parse_vacancy_without_coordinates() -> None:
    item = dict(ITEM)
    item.pop("coordinates")
    job = parse_vacancy(item)
    assert job.distance_km is None


def test_workload_overlap() -> None:
    job = Job(id="x", source="ostjob", source_id="1", title="t", company="c", workload_min=80, workload_max=100)
    assert workload_overlaps(job, 60, 100) is True
    assert workload_overlaps(job, 20, 40) is False
    assert workload_overlaps(job, 90, 90) is True
    unknown = Job(id="y", source="ostjob", source_id="2", title="t", company="c")
    assert workload_overlaps(unknown, 80, 100) is True


def _settings(tmp_path) -> Settings:
    settings = Settings(tmp_path / "e.json")
    settings.set("search.queries", ["Spedition"])
    settings.set("search.workload_min", 70)
    settings.set("search.workload_max", 100)
    settings.set("search.max_commute_km", 40)
    settings.set("search.max_age_days", 400)
    settings.set("search.exclude", "Lehre")
    return settings


def test_job_matches_exclusions(tmp_path) -> None:
    settings = _settings(tmp_path)
    job = parse_vacancy(ITEM, home=(47.4055, 9.6087))
    assert job_matches(job, settings, date(2026, 11, 18)) is False  # "Lehre" ausgeschlossen

    settings.set("search.exclude", "")
    assert job_matches(job, settings, date(2026, 11, 18)) is True

    settings.set("search.max_commute_km", 1)
    assert job_matches(job, settings, date(2026, 11, 18)) is False

    settings.set("search.max_commute_km", 40)
    settings.set("search.max_age_days", 5)
    assert job_matches(job, settings, date(2026, 11, 18)) is False

    settings.set("search.max_age_days", 400)
    settings.set("search.workload_min", 20)
    settings.set("search.workload_max", 40)
    assert job_matches(job, settings, date(2026, 11, 18)) is False


class FakeClient:
    def __init__(self, pages: dict[int, tuple[list[Job], int]]) -> None:
        self.pages = pages
        self.queries: list[SearchQuery] = []

    def vacancies(self, query: SearchQuery, home=None):
        self.queries.append(query)
        return self.pages.get(query.page, ([], 1))


def _job(identifier: str, title: str = "Speditionskaufmann") -> Job:
    return Job(
        id=f"ostjob:{identifier}",
        source="ostjob",
        source_id=identifier,
        title=title,
        company="Muster AG",
        city="Balgach",
        workload="80-100 %",
        workload_min=80,
        workload_max=100,
        published="2026-11-10",
        description="Disposition",
        keywords=["Spedition"],
    )


def test_search_jobs_pages_and_dedupe(tmp_path) -> None:
    settings = _settings(tmp_path)
    settings.set("search.exclude", "")
    settings.set("search.max_pages", 3)
    settings.set("search.queries", ["Spedition", "Logistik"])
    client = FakeClient(
        {
            1: ([_job("1"), _job("2")], 2),
            2: ([_job("2"), _job("3")], 2),
        }
    )
    jobs = search_jobs(
        settings, client=client, now=datetime(2026, 11, 18, tzinfo=timezone.utc)
    )
    assert [job.source_id for job in jobs] == ["1", "2", "3"]
    assert len(client.queries) == 4  # zwei Begriffe, je zwei Seiten
    assert client.queries[0].page == 1
    assert client.queries[1].page == 2


DETAIL = {
    "id": 1135850,
    "title": "Chauffeur Kat. CE 100% (m/w/d)",
    "workplace_zip": "9470",
    "workplace_city": "Buchs SG",
    "company": {
        "id": 38608,
        "name": "Universal-Job AG",
        "street": "Bahnhofstrasse",
        "house_number": "7",
    },
    "activity": "<ul><li><p>Baustellen beliefern</p></li></ul>",
    "requirements": "<p>Führerausweis CE</p>",
    "contact": (
        "Herr Luca Biedermann<br />\n"
        '<a href="mailto:l.biedermann@universaljob.ch">'
        "l.biedermann@universaljob.ch</a>"
    ),
    "url_application": "https://universaljob.ch/de/job-frame/VA-LL3-4HM",
    "type_value_min": 100,
    "type_value_max": 100,
    "date_first_published": "2026-12-03 12:49:02.093173+0100",
    "home_office": False,
    "categories": [{"id": 48, "title": "Einkauf, Logistik, Transport, Verkehr"}],
}


def test_parse_vacancy_reads_single_vacancy_answer() -> None:
    """Die Detailantwort schreibt snake_case - dieselben Angaben kommen an."""
    job = parse_vacancy(DETAIL)
    assert job.id == "ostjob:1135850"
    assert job.title == "Chauffeur Kat. CE 100% (m/w/d)"
    assert job.company == "Universal-Job AG"
    assert job.city == "Buchs SG"
    assert job.zip == "9470"
    assert job.street == "Bahnhofstrasse 7"
    assert job.workload_min == 100
    assert "Baustellen beliefern" in job.description
    assert "Führerausweis CE" in job.description
    assert job.contact_email == "l.biedermann@universaljob.ch"
    assert job.keywords == ["Einkauf, Logistik, Transport, Verkehr"]


def test_the_head_office_address_is_no_address_for_the_job() -> None:
    # Die Stelle ist in Altstätten, der Firmensitz in Sursee. Strasse und PLZ
    # des Sitzes machten daraus «Wassermatte 3, 6210 Altstätten» mit Kanton LU.
    item = {
        "id": 1141435,
        "title": "Verkaufsmitarbeiter:in Food/Non-Food",
        "workplace_city": "Altstätten",
        "company": {
            "name": "OTTO'S AG",
            "street": "Wassermatte",
            "house_number": "3",
            "zip": "6210",
            "city": "Sursee",
        },
        "type_value_min": 100,
        "type_value_max": 100,
    }
    job = parse_vacancy(item)
    assert job.city == "Altstätten"
    assert (job.street, job.zip) == ("", "")


def test_contact_block_reads_the_name_in_last_name_first_order() -> None:
    # ostjob.ch schreibt im Kontaktblock «Halter Reto» (Nachname zuerst).
    item = {
        "id": 1134939,
        "title": "Fertigungsplaner AVOR (a)",
        "company": {
            "name": "Halter Personal Consulting GmbH",
            "street": "Schwalbenweg",
            "house_number": "2",
            "zip": "9436",
            "city": "Balgach",
        },
        "contact": (
            "Halter Personal Consulting GmbH\nHalter Reto\n"
            "Schwalbenweg 2\nCH-9436 Balgach"
        ),
    }
    job = parse_vacancy(item)
    assert job.contact_name == "Herr Halter"
    assert job.contact_email == ""
    assert (job.street, job.zip, job.city) == ("Schwalbenweg 2", "9436", "Balgach")


def test_contact_block_reads_the_normal_order_too() -> None:
    item = {
        "id": 1,
        "title": "Fertigungsplaner",
        "company": {"name": "Muster AG"},
        "contact": "Muster AG\nReto Halter\nStrasse 1\n9000 Ort",
    }
    assert parse_vacancy(item).contact_name == "Herr Halter"


def test_the_same_town_keeps_the_company_address() -> None:
    item = {
        "id": 1,
        "title": "Verkäufer:in",
        "workplace_city": "Sursee",
        "company": {
            "name": "OTTO'S AG",
            "street": "Wassermatte",
            "house_number": "3",
            "zip": "6210",
            "city": "Sursee",
        },
    }
    job = parse_vacancy(item)
    assert (job.street, job.zip, job.city) == ("Wassermatte 3", "6210", "Sursee")


def test_client_reads_a_single_vacancy() -> None:
    seen: list[str] = []

    def fetch(url: str, timeout: float) -> bytes:
        seen.append(url)
        return json.dumps(DETAIL).encode("utf-8")

    client = OstjobClient(fetch=fetch)
    item = client.vacancy("1135850")
    assert item["title"] == DETAIL["title"]
    assert seen == ["https://api.ostjob.ch/frontend/vacancy/1135850"]


def test_client_reports_a_vacancy_that_is_gone() -> None:
    def fetch(url: str, timeout: float) -> bytes:
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)

    client = OstjobClient(fetch=fetch)
    try:
        client.vacancy("1")
    except OstjobError as exc:
        assert "nicht mehr vorhanden" in str(exc)
    else:  # pragma: no cover - Fehler waere ein Fehlschlag
        raise AssertionError("OstjobError erwartet")


# ----------------------------------------------------------------------
# Ortsangaben
# ----------------------------------------------------------------------
def test_clean_place_removes_site_count_and_region() -> None:
    assert clean_place("Vilters-Wang + 2 Standorte") == "Vilters-Wang"
    assert clean_place("Region St. Gallen") == ""
    assert clean_place("Kanton Bern") == ""
    # Der Ort darf heissen wie der Kanton, und der Kantonszusatz bleibt:
    # «Buchs SG» und «Buchs ZH» sind verschiedene Orte.
    assert clean_place("St. Gallen") == "St. Gallen"
    assert clean_place("Bern") == "Bern"
    assert clean_place("Buchs SG") == "Buchs SG"
    assert clean_place("   ") == ""


def test_a_title_is_no_place() -> None:
    # «2026 PD Dr. med. …» stand als Adresse im Inserat; «PD Dr.» ist ein
    # Titel vor einem Namen und keine Ortschaft.
    assert clean_place("PD Dr.") == ""
    assert clean_place("Prof. Dr. med. Muster") == ""
    assert not looks_like_place("PD Dr.")
    assert not looks_like_place("")
    # Echte Orte bleiben, auch mit Punkt («St. Gallen»).
    assert looks_like_place("St. Gallen")
    assert clean_place("St. Gallen") == "St. Gallen"


def test_street_in_brackets_belongs_to_the_address() -> None:
    # «St. Gallen (Neumarkt 4)»: der Ort nennt die Strasse in der Klammer.
    assert bracket_street("St. Gallen (Neumarkt 4)") == "Neumarkt 4"
    assert bracket_street("St. Gallen (Bahnhofstrasse 12a)") == "Bahnhofstrasse 12a"
    assert clean_place("St. Gallen (Neumarkt 4)") == "St. Gallen"
    # Keine Strasse: Kanton, blosser Zusatz, PLZ mit Ort.
    assert bracket_street("Buchs (SG)") == ""
    assert bracket_street("Buchs (Sankt Gallen)") == ""
    assert bracket_street("Buchs (Dorf)") == ""
    assert bracket_street("St. Gallen (9000)") == ""
    assert bracket_street("St. Gallen") == ""


def test_clean_zip_reads_four_digits() -> None:
    assert clean_zip("9436") == "9436"
    assert clean_zip("CH-9436") == "9436"
    assert clean_zip(" 9500 ") == "9500"
    assert clean_zip("") == ""


def test_distance_limit_prefers_the_commute(tmp_path) -> None:
    config = Settings(tmp_path / "einstellungen.json")
    config.set("search.max_commute_km", 45)
    config.set("search.radius_km", 25)
    assert distance_limit_km(config) == 45
    config.set("search.max_commute_km", 0)
    assert distance_limit_km(config) == 25


def test_vacancy_city_is_cleaned() -> None:
    item = dict(ITEM)
    item["workplaceCity"] = "Vilters-Wang + 2 Standorte"
    job = parse_vacancy(item)
    assert job.city == "Vilters-Wang"


def test_vacancy_in_a_region_has_no_city() -> None:
    item = dict(ITEM)
    item["workplaceCity"] = "Region St. Gallen"
    job = parse_vacancy(item)
    assert job.city == ""


def test_canton_in_brackets_is_not_part_of_the_place() -> None:
    # «Buchs (Sankt Gallen)» nennt den Kanton in der Klammer.
    assert clean_place("Buchs (Sankt Gallen)") == "Buchs"
    assert clean_place("Buchs (St. Gallen)") == "Buchs"
    assert clean_place("Buchs (SG)") == "Buchs"
    assert clean_place("Balgach (AR)") == "Balgach"
    # Eine andere Klammer bleibt stehen.
    assert clean_place("Buchs (Dorf)") == "Buchs (Dorf)"
    assert bracket_canton("Buchs (Sankt Gallen)") == "SG"
    assert bracket_canton("Buchs (SG)") == "SG"
    assert bracket_canton("Buchs") == ""


def test_contact_block_address_is_kept_separate_from_work_address() -> None:
    item = {
        "id": 1,
        "title": "Lagermitarbeiter",
        "workplace_street": "Schwalbenweg 2",
        "workplace_zip": "9436",
        "workplace_city": "Balgach",
        "company": {
            "name": "Muster AG",
            "street": "Zürcherstrasse",
            "house_number": "205",
            "zip": "9014",
            "city": "St. Gallen",
        },
        "contact": (
            "Muster AG\nFrau Meier\nWidnauerstrasse 1\n"
            "CH-9435 Heerbrugg\npersonal@muster.ch"
        ),
    }
    job = parse_vacancy(item)
    assert (job.street, job.zip, job.city) == (
        "Schwalbenweg 2",
        "9436",
        "Balgach",
    )
    assert (job.contact_street, job.contact_zip, job.contact_city) == (
        "Widnauerstrasse 1",
        "9435",
        "Heerbrugg",
    )


def test_company_address_is_the_contact_address_when_it_differs() -> None:
    item = {
        "id": 1,
        "title": "Lagermitarbeiter",
        "workplace_zip": "9422",
        "workplace_city": "Staad SG",
        "company": {
            "name": "Muster AG",
            "street": "Zürcherstrasse",
            "house_number": "205",
            "zip": "9014",
            "city": "St. Gallen",
        },
    }
    job = parse_vacancy(item)
    assert (job.street, job.zip, job.city) == ("", "9422", "Staad SG")
    assert (job.contact_street, job.contact_zip, job.contact_city) == (
        "Zürcherstrasse 205",
        "9014",
        "St. Gallen",
    )


def test_only_one_address_sets_work_and_contact_equal() -> None:
    item = {
        "id": 1,
        "title": "Lagermitarbeiter",
        "workplace_street": "Schwalbenweg 2",
        "workplace_zip": "9436",
        "workplace_city": "Balgach",
        "company": {"name": "Muster AG"},
    }
    job = parse_vacancy(item)
    assert (job.contact_street, job.contact_zip, job.contact_city) == (
        job.street,
        job.zip,
        job.city,
    )
    assert (job.street, job.zip, job.city) == (
        "Schwalbenweg 2",
        "9436",
        "Balgach",
    )
