from __future__ import annotations

from datetime import datetime

from autoapplication.core import sources
from autoapplication.core.config import Settings
from autoapplication.core.sources import (
    active_sources,
    duplicates,
    identity_key,
    search_all,
)


def test_identity_ignores_gender_marks_and_case() -> None:
    first = identity_key(
        {"title": "Lagermitarbeiter (m/w/d)", "company": "Muster AG", "city": "Wil"}
    )
    second = identity_key(
        {"title": "Lagermitarbeiter", "company": "muster ag", "city": "wil"}
    )
    assert first == second
    assert first != identity_key(
        {"title": "Lagermitarbeiter", "company": "Muster AG", "city": "Uzwil"}
    )


def test_identity_needs_company_and_title() -> None:
    assert identity_key({"title": "", "company": "Muster AG"}) == ""
    assert identity_key({"title": "Lager", "company": ""}) == ""


def test_duplicates_finds_the_same_job_from_another_source() -> None:
    from autoapplication.core.models import Job

    job = Job(
        id="jobscout24:1",
        source="jobscout24",
        source_id="1",
        title="Lagermitarbeiter",
        company="Muster AG",
        city="Wil",
    )
    known = {
        identity_key(
            {"title": "Lagermitarbeiter", "company": "Muster AG", "city": "Wil"}
        ): "ostjob:4711"
    }
    assert duplicates([job], known) == {job.id: "ostjob:4711"}


def test_only_enabled_sources_are_asked(tmp_path) -> None:
    settings = Settings(tmp_path / "einstellungen.json")
    assert [source.key for source in active_sources(settings)] == []
    settings.set("search.api_enabled", False)
    settings.set("search.jobscout24_enabled", True)
    assert [source.key for source in active_sources(settings)] == ["jobscout24"]
    settings.set("search.api_enabled", True)
    assert [source.key for source in active_sources(settings)] == [
        "ostjob",
        "jobscout24",
    ]


def test_search_all_keeps_the_loaded_detail_pages(tmp_path, monkeypatch) -> None:
    # Die Anzeigeseiten der Quelle gehen in den Zwischenspeicher der Pipeline.
    url = "https://www.jobscout24.ch/de/job/1/"

    class FakeSource:
        key = "jobscout24"
        label = "JobScout24"
        pages = {url: "<html>Anzeige</html>"}

        def enabled(self, settings) -> bool:
            return True

        def search(self, settings, now, home):
            return []

    monkeypatch.setattr(sources, "active_sources", lambda *a, **k: [FakeSource()])
    pages: dict[str, str] = {}
    search_all(Settings(tmp_path / "einstellungen.json"), pages=pages)
    assert pages == {url: "<html>Anzeige</html>"}


def test_search_all_without_a_source_reports_it(tmp_path) -> None:
    settings = Settings(tmp_path / "einstellungen.json")
    jobs, errors, answered = search_all(settings, now=datetime(2026, 12, 8, 9, 0))
    assert jobs == []
    assert answered == []
    assert errors and "Keine Stellenquelle" in errors[0]
