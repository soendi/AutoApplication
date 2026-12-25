"""Weg bis zum Haus statt bis zur Ortsmitte - an fuenf echten Stellen.

Adressen, Koordinaten und Hausnummern stammen aus dem Geoportal des Bundes,
die Portalkoordinate von Heerbrugg aus ostjob.ch (Stand Dezember 2026).
"""

from __future__ import annotations

import json
from urllib.parse import parse_qs, urlsplit

import pytest

from autoapplication.core.addresses import AddressLookup
from autoapplication.core.config import Settings
from autoapplication.core.models import Job
from autoapplication.core.pipeline import Pipeline
from autoapplication.core.routing import Route, RoutingError, is_driven, way_hint
from autoapplication.core.store import Store
from autoapplication.core.text import haversine_km

try:
    from autoapplication.ui.jobs import route_url
except ImportError as exc:  # pragma: no cover - nur ohne Qt-Laufzeit
    pytest.skip(f"Qt nicht lauffähig: {exc}", allow_module_level=True)

HOME = (47.4055, 9.6087)  # Beispiel aus dem README
CENTRE = (47.414227, 9.629346)  # «Heerbrugg» laut Portal

HOUSES = [
    ("Nebengrabenstrasse 5 9430 St. Margrethen SG", 47.45930, 9.61276),
    ("Transportstrasse 1 9450 Altstätten SG", 47.37535, 9.55990),
    ("Rosenbergsaustrasse 8 9435 Heerbrugg", 47.41594, 9.63624),
    ("Heinrich-Wild-Strasse 201 9435 Heerbrugg", 47.40913, 9.61798),
    ("Heinrich-Wild-Strasse 203 9435 Heerbrugg", 47.40864, 9.61799),
    ("Heinrich-Wild-Strasse 209 9435 Heerbrugg", 47.40770, 9.61890),
    ("Heinrich-Wild-Strasse 210 9435 Heerbrugg", 47.40690, 9.61730),
    ("Heinrich-Wild-Strasse 211 9435 Heerbrugg", 47.40730, 9.62000),
]
ZIPS = {
    "9430": ("9430 - St. Margrethen SG", 47.45516, 9.62552),
    "9435": ("9435 - Heerbrugg", 47.41270, 9.62570),
    "9450": ("9450 - Altstätten SG", 47.36940, 9.54670),
    "9451": ("9451 - Kriessern", 47.36272, 9.60407),
}


def _entry(label: str, lat: float, lon: float, weight: int) -> dict[str, object]:
    return {"weight": weight, "attrs": {"label": label, "lat": lat, "lon": lon}}


def _fetch(url: str, timeout: float) -> bytes:
    params = parse_qs(urlsplit(url).query)
    text = params.get("searchText", [""])[0]
    origins = params.get("origins", [""])[0]
    results = []
    if origins == "zipcode":
        for code, (label, lat, lon) in ZIPS.items():
            if code in text:
                results.append(_entry(label, lat, lon, 100))
    elif origins == "address":
        # Das echte Portal unterscheidet Bindestrich und Leerzeichen nicht.
        name = text.split(" 9")[0].rstrip(",").replace("Wild Str", "Wild-Str")
        exact = [h for h in HOUSES if h[0].startswith(name + " 9")]
        # Wie das echte Portal: Ohne Treffer kommen Nachbarn mit hohem Gewicht.
        weight = 1 if exact else (4 if not name[-1].isdigit() else 1580)
        street = name.rstrip("0123456789 ")
        for house in exact or [h for h in HOUSES if h[0].startswith(street)]:
            results.append(_entry(*house, weight))
    return json.dumps({"results": results}).encode()


class FakeRouting:
    """Fahrstrecke = Luftlinie mal 1,5; ``online`` schaltet den Dienst ab."""

    online = True
    calls = 0

    def drive(self, start, end):
        self.calls += 1
        if not self.online:
            raise RoutingError("aus")
        km = haversine_km(*start, *end) * 1.5
        return Route(round(km, 1), max(1, round(km * 1.5)))


@pytest.fixture()
def pipeline(tmp_path):
    settings = Settings(tmp_path / "einstellungen.json")
    settings.set("search.home_lat", str(HOME[0]))
    settings.set("search.home_lng", str(HOME[1]))
    store = Store(tmp_path / "daten.db")
    pipe = Pipeline(settings, store, page_fetcher=lambda url: "")
    pipe._home_point = lambda: HOME
    pipe._routing = FakeRouting()
    pipe._addresses = AddressLookup(fetch=_fetch, phone_fetch=lambda *_: b"")
    return pipe


def _job(street: str, code: str, city: str, distance: float | None) -> Job:
    return Job(
        id="ostjob:1",
        source="ostjob",
        source_id="1",
        title="Stelle",
        company="Muster AG",
        street=street,
        zip=code,
        city=city,
        canton="St. Gallen",
        distance_km=distance,
    )


def _run(pipe: Pipeline, job: Job) -> dict:
    pipe.store.upsert_job(job)
    pipe._complete_address(Job.from_row(pipe.store.get_job(job.id)))
    return pipe.store.get_job(job.id)


def _km(lat: float, lon: float) -> float:
    return round(haversine_km(*HOME, lat, lon) * 1.5, 1)


@pytest.mark.parametrize(
    ("street", "code", "city", "lat", "lon"),
    [
        ("Nebengrabenstrasse 5", "9430", "St. Margrethen", 47.45930, 9.61276),
        ("Transportstrasse 1", "9450", "Altstätten", 47.37535, 9.55990),
        ("Rosenbergsaustrasse 8", "9435", "Heerbrugg", 47.41594, 9.63624),
    ],
)
def test_portal_distance_is_replaced_by_the_house(
    pipeline, street, code, city, lat, lon
) -> None:
    row = _run(pipeline, _job(street, code, city, 9.9))
    assert row["distance_km"] == _km(lat, lon)
    assert row["street"] == street
    assert row["canton"] == "SG"


def test_unknown_number_uses_the_street_and_says_why(pipeline) -> None:
    row = _run(
        pipeline, _job("Heinrich-Wild Strasse 220", "9435", "Heerbrugg", _km(*CENTRE))
    )
    # Die Nummer wird nicht erraten, nur die Schreibweise ist amtlich.
    assert row["street"] == "Heinrich-Wild-Strasse 220"
    assert row["distance_km"] == pytest.approx(_km(47.408, 9.6184), abs=0.1)
    assert row["distance_km"] < _km(*CENTRE)
    check = json.loads(row["raw"])["address_check"]
    assert check["status"] == "wrong"
    assert "Hausnummer 220" in check["reason"]
    assert "209, 210, 211" in check["reason"]


def test_place_without_street_drives_to_the_town(pipeline) -> None:
    # Adecco nennt nur «9451 Kriessern»: gefahren wird bis zur Ortsmitte.
    row = _run(pipeline, _job("", "9451", "Kriessern", 4.8))
    assert row["distance_km"] == _km(47.36272, 9.60407)
    assert row["street"] == ""
    assert json.loads(row["raw"])["way"]["kind"] == "Ort"
    # Der naechste Suchlauf bringt wieder die Luftlinie; sie zaehlt nicht mehr.
    pipeline.store.upsert_job(_job("", "9451", "Kriessern", 4.8))
    assert pipeline.store.get_job("ostjob:1")["distance_km"] == row["distance_km"]


def test_without_routing_the_air_line_stays_and_is_replaced_later(pipeline) -> None:
    pipeline._routing.online = False
    job = _job("Rosenbergsaustrasse 8", "9435", "Heerbrugg", 2.2)
    row = _run(pipeline, job)
    assert row["distance_km"] == 2.2
    assert not is_driven(row["raw"], row["distance_km"])
    pipeline._routing.online = True
    assert pipeline.osm_check_next() == job.id
    row = pipeline.store.get_job(job.id)
    assert row["distance_km"] == _km(47.41594, 9.63624)
    assert is_driven(row["raw"], row["distance_km"])


def test_known_way_is_not_asked_again(pipeline) -> None:
    job = _job("Rosenbergsaustrasse 8", "9435", "Heerbrugg", 2.2)
    _run(pipeline, job)
    calls = pipeline._routing.calls
    pipeline._complete_address(Job.from_row(pipeline.store.get_job(job.id)))
    assert pipeline._routing.calls == calls == 1


def test_next_search_keeps_the_exact_way(pipeline) -> None:
    job = _job("Heinrich-Wild Strasse 203", "9435", "Heerbrugg", 1.8)
    exact = _run(pipeline, job)
    # Der naechste Lauf bringt wieder die Ortsmitte und die alte Schreibweise.
    pipeline.store.upsert_job(job)
    again = pipeline.store.get_job(job.id)
    assert again["street"] == "Heinrich-Wild-Strasse 203"
    assert again["distance_km"] == exact["distance_km"] == _km(47.40864, 9.61799)
    # Zieht der Betrieb um, gilt die neue Angabe des Portals.
    moved = _job("Rosenbergsaustrasse 8", "9435", "Heerbrugg", 1.8)
    pipeline.store.upsert_job(moved)
    assert pipeline.store.get_job(job.id)["street"] == "Rosenbergsaustrasse 8"
    assert pipeline.store.get_job(job.id)["distance_km"] == 1.8


def test_new_home_recalculates_the_way(pipeline) -> None:
    job = _job("Rosenbergsaustrasse 8", "9435", "Heerbrugg", None)
    before = _run(pipeline, job)["distance_km"]
    pipeline._home_point = lambda: (47.3694, 9.5467)
    pipeline._complete_address(Job.from_row(pipeline.store.get_job(job.id)))
    assert pipeline.store.get_job(job.id)["distance_km"] > before


WINKELN = ("Piccardstrasse 1", "9015", "St. Gallen")


def test_way_goes_to_the_workplace_not_to_the_contact(pipeline) -> None:
    # Auto-Zentrum West: Arbeitsort St. Margrethen, Kontakt in St. Gallen.
    job = _job("Nebengrabenstrasse 5", "9430", "St. Margrethen", None)
    job.contact_street, job.contact_zip, job.contact_city = WINKELN
    row = _run(pipeline, job)
    assert row["distance_km"] == _km(47.45930, 9.61276)
    assert row["contact_street"] == "Piccardstrasse 1"


def test_missing_workplace_never_uses_the_contact(pipeline) -> None:
    job = _job("Rosenbergsaustrasse 8", "9435", "Heerbrugg", 7.7)
    job.raw = {"workplace_city": "", "workplace_zip": ""}
    row = _run(pipeline, job)
    assert row["distance_km"] is None
    assert "keinen Arbeitsort" in way_hint(row["raw"], None)
    assert route_url({}, row) == ""
    assert pipeline._routing.calls == 0
    # Kennt das Portal den Punkt auf der Karte, gilt dieser.
    pipeline.store.update_job(
        job.id,
        raw=json.dumps(
            {
                "workplace_city": "",
                "coordinates": [{"latitude": CENTRE[0], "longitude": CENTRE[1]}],
            }
        ),
    )
    pipeline._complete_address(Job.from_row(pipeline.store.get_job(job.id)))
    assert pipeline.store.get_job(job.id)["distance_km"] == _km(*CENTRE)


def test_broker_office_is_not_the_workplace(pipeline) -> None:
    job = _job("Rosenbergsaustrasse 8", "9435", "Heerbrugg", 2.2)
    job.company = "Adecco"  # auch ohne Eintrag in der Vermittlerliste
    row = _run(pipeline, job)
    assert row["distance_km"] == _km(47.41270, 9.62570)  # Ortsmitte
    assert "Jobvermittler" in way_hint(row["raw"], row["distance_km"])
    assert "Rosenbergsau" not in route_url({}, row)


def test_manual_workplace_wins(pipeline) -> None:
    job = _job("Rosenbergsaustrasse 8", "9435", "Heerbrugg", None)
    job.raw = {"workplace_city": "", "address_manual": True}
    pipeline._broker_company = lambda job: True
    assert _run(pipeline, job)["distance_km"] == _km(47.41594, 9.63624)
