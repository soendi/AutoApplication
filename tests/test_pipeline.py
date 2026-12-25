from __future__ import annotations

import json
from dataclasses import replace
from urllib.parse import parse_qs, urlsplit
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from autoapplication.core.ai import JobDigest, local_digest
from autoapplication.core.config import Settings
from autoapplication.core.models import Job
from autoapplication.core.pipeline import (
    DraftFailedError,
    DuplicateApplicationError,
    Pipeline,
    RunSummary,
    _salary_ask_flag,
    due_label,
    follow_up_due,
    hourly_due,
    looks_like_broker,
    next_hour_at,
    salutation_title,
)
from autoapplication.core.store import Store


def test_next_hour_at_is_the_full_hour() -> None:
    now = datetime(2026, 12, 8, 10, 5)
    assert next_hour_at(now) == datetime(2026, 12, 8, 11, 0)
    assert next_hour_at(datetime(2026, 12, 8, 10, 0)) == datetime(2026, 12, 8, 11, 0)


def test_hourly_run_is_due_once_per_full_hour() -> None:
    now = datetime(2026, 12, 8, 10, 0, 30)
    # Ohne gespeicherten Lauf ist die volle Stunde dran.
    assert hourly_due("", now) is True
    # Lief die Suche in dieser Stunde schon, nicht noch einmal.
    same_hour = now.replace(minute=5)
    assert hourly_due(same_hour.isoformat(), now) is False
    # Der Lauf der letzten Stunde zaehlt nicht mehr.
    earlier = now - timedelta(hours=1)
    assert hourly_due(earlier.isoformat(), now) is True
    # Eine Minute vor der vollen Stunde wird nicht gelaufen.
    assert hourly_due(earlier.isoformat(), now.replace(minute=59)) is False


def _job(identifier: str, title: str, description: str, keywords: list[str]) -> Job:
    return Job(
        id=f"ostjob:{identifier}",
        source="ostjob",
        source_id=identifier,
        title=title,
        company="Muster Logistik AG",
        city="Balgach",
        workload="80-100 %",
        workload_min=80,
        workload_max=100,
        published="2026-11-18",
        description=description,
        keywords=keywords,
        contact_email="bewerbung@muster-logistik.ch",
        raw={"company": {"homepage": "https://muster-logistik.ch"}},
    )


MATCHING = _job("1", "Speditionskaufmann", "Disposition, Transport und Zoll", ["Spedition"])
# Kein Stichwort einer besonderen Vorlage: dafuer greift die Allgemeine Vorlage.
UNRELATED = _job("2", "Augenoptiker", "Brillen, Sehtests und Kontaktlinsen", ["Optik"])


class FakeOstjob:
    def __init__(self, jobs: list[Job]) -> None:
        self.jobs = jobs

    def vacancies(self, query, home=None):
        return list(self.jobs), 1


class FakeAI:
    def keywords(self, job: Job, vocabulary: list[str]) -> list[str]:
        return list(job.keywords)

    def classify(
        self, subject: str, body: str, sender: str = "", context: str = ""
    ) -> str:
        return "absage" if "Absage" in body or "Absage" in subject else "info"

    def job_digest(self, job: Job) -> JobDigest:
        return local_digest(job)

    def write_application(
        self,
        template,
        profile,
        job,
        digest=None,
        attachments="",
        company_info="",
        template_text="",
    ):
        return None

    def cover_letter(
        self, profile, job, digest=None, company_info="", template_text=""
    ):
        return None


class WritingAI(FakeAI):
    """Attrappe, die Mailtext und Anschreiben selbst schreibt."""

    def job_digest(self, job: Job) -> JobDigest:
        if job.source_id != "1":
            return local_digest(job)
        return JobDigest(
            "Speditionskaufmann",
            "Disposition und Zoll",
            "ki@muster-logistik.ch",
        )

    def write_application(
        self,
        template,
        profile,
        job,
        digest=None,
        attachments="",
        company_info="",
        template_text="",
    ):
        return (
            "Bewerbung als Speditionskaufmann",
            "Sehr geehrte Damen und Herren,\n\n" + "Ich disponiere gerne. " * 8,
        )

    def cover_letter(
        self, profile, job, digest=None, company_info="", template_text=""
    ):
        return "Sehr geehrte Damen und Herren,\n\n" + "Anschreiben zur Stelle. " * 12


class FakeOutlook:
    def __init__(self) -> None:
        self.drafts: list[dict] = []
        self.sent_messages: list[dict] = []
        self.sent_limit: int | None = None
        self.messages: list[dict] = []

    def create_draft(
        self, subject, body, to_address="", attachments=None, tracking=""
    ):
        self.drafts.append(
            {
                "subject": subject,
                "body": body,
                "to": to_address,
                "tracking": tracking,
                "attachments": [str(path) for path in attachments or []],
            }
        )
        return {
            "id": f"draft{len(self.drafts)}",
            "conversationId": f"conv{len(self.drafts)}",
            "webLink": "https://outlook.test/draft",
        }

    def draft_exists(self, draft_id: str) -> bool:
        return any(draft.get("id") == draft_id for draft in self.drafts)

    def sent_recent(self, limit: int = 100):
        self.sent_limit = limit
        return list(self.sent_messages)

    def inbox_since(self, since_iso: str, top: int = 50):
        return list(self.messages)


def _pipeline(
    tmp_path,
    *,
    jobs=None,
    outlook=None,
    ai=None,
    imap=None,
    api_enabled=True,
    page_fetcher=None,
    company_fetcher=None,
    address_fetcher=None,
):
    settings = Settings(tmp_path / "einstellungen.json")
    settings.set("search.api_enabled", api_enabled)
    settings.set("search.queries", ["Spedition"])
    settings.set("matching.min_score", 2)
    settings.set("documents.attach", False)
    # Das Programm gibt keinen Werdegang vor; die Tests bringen einen mit.
    settings.set(
        "profile.werdegang",
        "seit 2024: Techniker, Muster AG – Installation\n"
        "2014–2023: Lagerist, Beispiel AG – Versand",
    )
    store = Store(tmp_path / "daten.db")
    outlook = outlook or FakeOutlook()
    pipeline = Pipeline(
        settings,
        store,
        ai_client=ai or FakeAI(),
        outlook_client=outlook,
        imap_client=imap,
        ostjob_client=FakeOstjob(jobs if jobs is not None else [MATCHING, UNRELATED]),
        templates_file=tmp_path / "vorlagen.json",
        # Kein echter Netzzugriff in Tests: Seiten nur, wenn ausdruecklich geliefert.
        page_fetcher=page_fetcher or (lambda url: ""),
        company_fetcher=company_fetcher or (lambda url: ""),
        # Geoportal und Telefonbuch ebenfalls nur, wenn ausdruecklich geliefert.
        address_fetcher=address_fetcher
        or (lambda url, timeout: b'{"results": []}'),
    )
    return pipeline, store, outlook, settings


def test_search_api_off_by_default(tmp_path) -> None:
    pipeline, store, outlook, settings = _pipeline(tmp_path, api_enabled=False)
    summary = pipeline.run_search()
    assert summary.found == 0
    assert summary.drafts == 0
    assert summary.errors and "ausgeschaltet" in summary.errors[0]
    assert store.list_jobs() == []
    assert outlook.drafts == []
    assert settings.flag("search.api_enabled") is False


def test_run_search_marks_jobs_without_draft(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path)
    summary = pipeline.run_search(datetime(2026, 11, 18, 7, 30, tzinfo=timezone.utc))
    assert summary.found == 2
    assert summary.new == 2
    # Auch die Stelle ohne passende Stichworte bekommt die Allgemeine Vorlage,
    # gilt aber als «ohne Passung» - «passend» bleibt echten Treffern vorbehalten.
    assert summary.matched == 1
    assert summary.skipped == 1
    assert summary.drafts == 0
    assert outlook.drafts == []
    assert store.list_applications() == []
    assert store.get_job("ostjob:1")["status"] == "passend"
    assert store.get_job("ostjob:2")["status"] == "ohne_passung"
    assert store.get_job("ostjob:1")["template_id"] == "spedition"
    assert store.get_job("ostjob:2")["template_id"] == "allgemein"
    # Die Kachel «Neue Stellen» zählt beide - auch die ohne Passung.
    assert store.newest_job_count("2026-11-18") == 2

    application_id = pipeline.prepare_application(MATCHING.id)
    assert application_id > 0
    assert len(outlook.drafts) == 1
    draft = outlook.drafts[0]
    assert "Muster Logistik AG" in draft["body"]
    assert draft["to"] == "bewerbung@muster-logistik.ch"
    applications = store.list_applications()
    assert len(applications) == 1
    assert applications[0]["template_id"] == "spedition"
    assert applications[0]["status"] == "entwurf"
    assert store.get_job("ostjob:1")["status"] == "beworben"


def test_the_new_count_fills_during_the_run(tmp_path) -> None:
    """Die Kachel «Neue Stellen» zählt mit jedem Fund, nicht erst am Ende."""
    pipeline, store, _outlook, _settings = _pipeline(tmp_path)
    seen: list[int] = []

    def progress(message: str) -> None:
        # Die Meldung für die zweite Anzeige kommt, nachdem die erste
        # eingetragen ist - und bevor der Lauf endet.
        if message.startswith("Anzeige 2 von 2"):
            seen.append(store.newest_job_count("2026-11-18"))

    pipeline.progress = progress
    try:
        summary = pipeline.run_search(
            datetime(2026, 11, 18, 7, 30, tzinfo=timezone.utc)
        )
    finally:
        pipeline.progress = None

    assert summary.new == 2
    assert seen and seen[0] == 1
    assert store.newest_job_count("2026-11-18") == 2


def test_the_new_count_adds_up_the_runs_of_the_day(tmp_path) -> None:
    """Morgens um 1 und um 6: die Kachel zählt die Funde beider Läufe."""
    pipeline, store, _outlook, _settings = _pipeline(tmp_path)
    pipeline.run_search(datetime(2026, 11, 18, 1, 0, tzinfo=timezone.utc))
    assert store.newest_job_count("2026-11-18") == 2

    late = replace(MATCHING, id="ostjob:8", source_id="8", title="Lagermitarbeiter")
    pipeline._ostjob = FakeOstjob([MATCHING, UNRELATED, late])
    pipeline.run_search(datetime(2026, 11, 18, 6, 0, tzinfo=timezone.utc))

    # Beide Läufe zählen; ein neuer Tag beginnt bei 0.
    assert store.newest_job_count("2026-11-18") == 3
    assert store.newest_job_count("2026-11-19") == 0


def test_search_restores_a_truncated_stored_title(tmp_path) -> None:
    pipeline, store, _outlook, _settings = _pipeline(tmp_path)
    pipeline.run_search()
    # So lag der Titel in der Ablage, nachdem die KI ihn gekürzt hatte.
    store.update_job(MATCHING.id, title="Speditionskaufmann")

    pipeline.run_search()

    assert store.get_job(MATCHING.id)["title"] == MATCHING.title


def test_auto_prepare_creates_draft_for_new_matching_job(tmp_path) -> None:
    pipeline, store, outlook, settings = _pipeline(tmp_path)
    settings.set("automation.auto_prepare", True)

    summary = pipeline.run_search(
        datetime(2026, 11, 18, 7, 30, tzinfo=timezone.utc)
    )

    assert summary.matched == 1
    assert summary.drafts == 1
    assert len(outlook.drafts) == 1
    assert outlook.drafts[0]["to"] == "bewerbung@muster-logistik.ch"
    applications = store.list_applications()
    assert len(applications) == 1
    assert applications[0]["job_id"] == MATCHING.id
    assert applications[0]["status"] == "entwurf"
    assert store.get_job(MATCHING.id)["status"] == "beworben"


def test_auto_prepare_runs_after_the_address_correction(tmp_path) -> None:
    pipeline, store, outlook, settings = _pipeline(tmp_path)
    # Eine schon bekannte Stelle: früher bekam nur eine neue Stelle einen
    # Entwurf, und zwar vor dem Adressabgleich.
    store.upsert_job(MATCHING, now="2026-11-01T08:00:00")
    store.update_job(MATCHING.id, status="passend")
    settings.set("automation.auto_prepare", True)

    summary = pipeline.run_search()

    assert summary.drafts == 1
    assert len(outlook.drafts) == 1
    assert outlook.drafts[0]["to"] == "bewerbung@muster-logistik.ch"
    assert store.get_job(MATCHING.id)["status"] == "beworben"


def test_every_run_checks_the_addresses_of_its_jobs(tmp_path) -> None:
    pipeline, store, outlook, settings = _pipeline(tmp_path)
    calls: list[tuple[object, object]] = []
    original = pipeline._complete_stored_jobs

    def spy(seen, limit=15, statuses=None, only=None):
        result = original(seen, limit=limit, statuses=statuses, only=only)
        calls.append((limit, tuple(sorted(only or ()))))
        return result

    pipeline._complete_stored_jobs = spy
    pipeline.run_search()

    # Ohne Grenze, nur für die Funde des Laufs - auch ohne AutoBewerbung.
    assert (None, tuple(sorted([MATCHING.id, UNRELATED.id]))) in calls
    assert settings.flag("automation.auto_prepare") is False


def test_auto_prepare_pulls_all_matching_addresses_first(tmp_path) -> None:
    pipeline, store, outlook, settings = _pipeline(tmp_path)
    settings.set("automation.auto_prepare", True)
    calls: list[tuple[object, object]] = []
    original = pipeline._complete_stored_jobs

    def spy(seen, limit=15, statuses=None, only=None):
        result = original(seen, limit=limit, statuses=statuses, only=only)
        calls.append((limit, statuses, tuple(sorted(only)) if only else None))
        return result

    pipeline._complete_stored_jobs = spy
    pipeline.run_search()

    # Vor der AutoBewerbung werden alle passenden Stellen ohne Grenze geprüft.
    assert any(limit is None and statuses == {"passend"} for limit, statuses, _ in calls)


def test_without_auto_prepare_no_extra_address_pass(tmp_path) -> None:
    pipeline, store, outlook, settings = _pipeline(tmp_path)
    calls: list[tuple[object, object]] = []
    original = pipeline._complete_stored_jobs

    def spy(seen, limit=15, statuses=None, only=None):
        result = original(seen, limit=limit, statuses=statuses, only=only)
        calls.append((limit, statuses, only))
        return result

    pipeline._complete_stored_jobs = spy
    pipeline.run_search()

    assert all(statuses is None for _limit, statuses, _only in calls)


def test_auto_prepare_skips_job_brokers(tmp_path) -> None:
    pipeline, store, outlook, settings = _pipeline(tmp_path)
    settings.set("automation.auto_prepare", True)
    settings.set("search.job_brokers", ["Muster Logistik AG"])

    summary = pipeline.run_search()

    assert summary.matched == 1
    assert summary.drafts == 0
    assert outlook.drafts == []
    assert store.list_applications() == []


def test_auto_prepare_skips_jobs_with_online_form(tmp_path) -> None:
    pipeline, store, outlook, settings = _pipeline(tmp_path)
    settings.set("automation.auto_prepare", True)
    store.upsert_job(MATCHING, now="2026-11-18T08:00:00")
    store.update_job(MATCHING.id, has_form=1, form_checked=1, status="passend")

    pipeline._auto_prepare_jobs([MATCHING.id], RunSummary())

    assert outlook.drafts == []
    assert store.list_applications() == []


def test_auto_prepare_needs_an_email_address(tmp_path) -> None:
    pipeline, store, outlook, settings = _pipeline(tmp_path)
    settings.set("automation.auto_prepare", True)
    job = replace(
        MATCHING,
        id="ostjob:9",
        source_id="9",
        contact_email="",
        description="Disposition und Zoll",
    )
    store.upsert_job(job, now="2026-11-18T08:00:00")
    store.update_job(job.id, status="passend")

    pipeline._auto_prepare_jobs([job.id], RunSummary())

    assert outlook.drafts == []
    assert store.list_applications() == []


class _Address:
    """Ergebnis der Adressprüfung, wie es der Suchlauf erwartet."""

    def __init__(self, street: str, zip: str, city: str) -> None:
        self.street = street
        self.zip = zip
        self.city = city
        self.ready = True


def test_street_from_the_place_bracket_comes_before_the_lookup(tmp_path) -> None:
    pipeline, store, _outlook, _settings = _pipeline(tmp_path)
    job = _job("41", "Sachbearbeiter", "Immobilienbewirtschaftung", ["Immobilien"])
    # Der Ort nennt die Strasse; das Adressfeld ist noch leer.
    job.city = "St. Gallen (Neumarkt 4)"
    job.street = ""
    job.zip = "9000"
    store.upsert_job(job, now="2026-12-08T08:00:00")
    calls: list[dict] = []

    class Lookup:
        """Adressprüfung: würde ohne Strasse «Ebnatstrasse 91a» einsetzen."""

        def complete(self, **kwargs):
            calls.append(kwargs)
            return _Address(
                street=kwargs["street"] or "Ebnatstrasse 91a",
                zip=kwargs["zip_code"],
                city=kwargs["city"],
            )

    pipeline._addresses = Lookup()
    pipeline._complete_address(job)

    # Die Adressprüfung sieht die Strasse aus der Klammer, nicht eine leere.
    assert calls[0]["street"] == "Neumarkt 4"
    assert calls[0]["city"] == "St. Gallen"
    row = store.get_job(job.id)
    assert (row["street"], row["city"]) == ("Neumarkt 4", "St. Gallen")


def test_a_foreign_address_is_cleared_from_the_row(tmp_path) -> None:
    pipeline, store, _outlook, _settings = _pipeline(tmp_path)
    job = _job("42", "Staplerfahrer", "Logistik", ["Logistik"])
    # Die Adresse des Jobvermittlers in Winterthur steht an der Stelle in
    # Heerbrugg. Die Pruefung wirft PLZ und Strasse weg und sucht die PLZ
    # zum Ort der Stelle.
    job.street = "Untertor 39"
    job.zip = "8400"
    job.city = "Heerbrugg"
    store.upsert_job(job, now="2026-12-08T08:00:00")

    class Lookup:
        def complete(self, **kwargs):
            return _Address(street="", zip="9435", city="Heerbrugg")

    pipeline._addresses = Lookup()
    pipeline._complete_address(job)

    row = store.get_job(job.id)
    assert (row["street"], row["zip"], row["city"]) == ("", "9435", "Heerbrugg")
    assert row["canton"] == "SG"


def test_an_unresolved_place_list_leaves_the_row_empty(tmp_path) -> None:
    # Die Anzeige nennt vier Standorte, und keine Quelle belegt einen davon.
    # Dann bleibt kein Ort stehen - auch keine Liste.
    pipeline, store, _outlook, _settings = _pipeline(tmp_path)
    job = _job("45", "Software Engineer", "Informatik", ["Informatik"])
    job.street = "Schuppisstrasse 7"
    job.zip = "9006"
    job.city = "Horgen / Lyss / Rotkreuz / St. Gallen"
    job.distance_km = 42.0
    store.upsert_job(job, now="2026-12-08T08:00:00")

    class Lookup:
        def complete(self, **kwargs):
            return _Address(street="", zip="", city="")

    pipeline._addresses = Lookup()
    pipeline._complete_address(job)

    row = store.get_job(job.id)
    assert (row["street"], row["zip"], row["city"]) == ("", "", "")
    assert row["distance_km"] is None


def test_an_address_of_another_town_is_not_taken(tmp_path) -> None:
    # Die Firmenseite nennt Winterthur, die Stelle ist in Heerbrugg.
    assert Pipeline._fitting_address(
        "Heerbrugg", "Untertor 39", "8400", "Winterthur"
    ) == ("", "", "")
    assert Pipeline._fitting_address("Heerbrugg", "Rheinstrasse 1", "9435", "")
    assert Pipeline._fitting_address(
        "Rapperswil-Jona", "Bahnhofstrasse 1", "8645", "Jona"
    )[1] == "8645"


def test_street_and_postal_code_must_stand_in_the_same_block() -> None:
    # Die Seite nennt zuerst eine fremde Adresse und weiter unten das Jahr
    # mit einem Titel. Früher entstand daraus «Bolligenstrasse 111, 2026 PD
    # Dr.»; jetzt zählt nur ein Block mit Strasse und PLZ.
    page = (
        "Universitäres Psychiatrisches Zentrum Bern\n"
        "Bolligenstrasse 111\n"
        "3000 Bern\n"
        "(c) 2026 PD Dr. med. Beispiel\n"
    )
    assert Pipeline._address_from_text(page, "Rorschach") == ("", "", "")


def test_address_block_with_street_and_postal_code_is_read() -> None:
    page = (
        "Würth IT Switzerland AG\n"
        "Churerstrasse 10\n"
        "9400 Rorschach\n"
    )
    assert Pipeline._address_from_text(page, "Rorschach") == (
        "Churerstrasse 10",
        "9400",
        "Rorschach",
    )


def test_a_title_as_place_clears_the_whole_address(tmp_path) -> None:
    # Der gespeicherte Ort «PD Dr.» ist kein Ort: Strasse, PLZ, Kanton und
    # Arbeitsweg gehoeren zu keiner Angabe und fallen weg.
    pipeline, store, _outlook, _settings = _pipeline(tmp_path)
    job = _job("47", "Trainee SAP Developer", "Informatik", ["SAP"])
    job.street = "Bolligenstrasse 111"
    job.zip = "2026"
    job.city = "PD Dr."
    job.canton = "NE"
    job.distance_km = 120.0
    store.upsert_job(job, now="2026-12-14T08:00:00")
    seen: list[dict] = []

    class Lookup:
        def complete(self, **kwargs):
            seen.append(kwargs)
            return _Address(street="", zip="", city="")

    pipeline._addresses = Lookup()
    pipeline._complete_address(job)

    assert seen[0]["street"] == ""
    assert seen[0]["zip_code"] == ""
    assert seen[0]["city"] == ""
    row = store.get_job(job.id)
    assert (row["street"], row["zip"], row["city"]) == ("", "", "")
    assert row["canton"] == ""
    assert row["distance_km"] is None


class _Point:
    latitude = "47.408"
    longitude = "9.630"


def test_the_commute_is_recomputed_after_the_address_changed(tmp_path) -> None:
    pipeline, store, _outlook, settings = _pipeline(tmp_path)
    settings.set("search.lat", "47.405067")
    settings.set("search.lng", "9.606262")
    job = _job("43", "Logistiker", "Logistik", ["Logistik"])
    job.street = "Untertor 39"
    job.zip = "8400"
    job.city = "Heerbrugg"
    job.distance_km = 80.0  # aus der falschen Adresse in Winterthur
    store.upsert_job(job, now="2026-12-08T08:00:00")

    class Lookup:
        def complete(self, **kwargs):
            return _Address(street="", zip="9435", city="Heerbrugg")

        def address_coordinates(self, *args):
            return None

        def town_centre(self, code, city):
            return _Point()

    pipeline._addresses = Lookup()
    pipeline._complete_address(job)

    row = store.get_job(job.id)
    # Die neue PLZ 9435 liegt nah: der alte Wert 80 km ist weg.
    assert row["distance_km"] is not None
    assert row["distance_km"] < 5


def test_without_own_coordinates_the_home_town_centre_counts(tmp_path) -> None:
    pipeline, store, _outlook, settings = _pipeline(tmp_path)
    settings.set("search.lat", "")
    settings.set("search.lng", "")
    settings.set("profile.plz", "9436")
    settings.set("profile.wohnort", "Balgach")
    job = _job("44", "Logistiker", "Logistik", ["Logistik"])
    job.street = ""
    job.zip = "9435"
    job.city = "Heerbrugg"
    job.distance_km = None
    store.upsert_job(job, now="2026-12-08T08:00:00")

    class Lookup:
        def complete(self, **kwargs):
            return _Address(street="", zip="9435", city="Heerbrugg")

        def address_coordinates(self, *args):
            return None

        def town_centre(self, code, city):
            return _Point()

    pipeline._addresses = Lookup()
    pipeline._complete_address(job)

    row = store.get_job(job.id)
    assert row["distance_km"] is not None
    assert row["distance_km"] < 5


def test_auto_apply_audit_also_offers_older_jobs(tmp_path) -> None:
    pipeline, store, _outlook, _settings = _pipeline(tmp_path)
    # Ältere Stelle, die nie als «passend» bewertet wurde.
    store.upsert_job(MATCHING, now="2026-01-05T08:00:00")
    store.update_job(MATCHING.id, status="neu", first_seen="2026-01-05T08:00:00")

    # Der Knopf nimmt auch ältere Stellen; im Suchlauf zählt nur «passend».
    assert [entry["id"] for entry in pipeline.auto_apply_audit()["candidates"]] == []
    audit = pipeline.auto_apply_audit(include_all=True)

    assert [entry["id"] for entry in audit["candidates"]] == [MATCHING.id]
    assert any("auch eine ältere" in rule["text"] for rule in audit["rules"])


def test_auto_apply_audit_lists_only_matching_jobs(tmp_path) -> None:
    pipeline, store, outlook, settings = _pipeline(tmp_path)
    pipeline.run_search()

    audit = pipeline.auto_apply_audit()

    assert [entry["id"] for entry in audit["candidates"]] == [MATCHING.id]
    assert audit["skipped"]
    assert audit["mail_ok"] is True
    assert any(rule["text"].startswith("Trefferquote") for rule in audit["rules"])
    # Nur geprüft: es entsteht kein Entwurf.
    assert outlook.drafts == []
    assert store.list_applications() == []


def test_auto_apply_jobs_creates_drafts_without_the_setting(tmp_path) -> None:
    pipeline, store, outlook, settings = _pipeline(tmp_path)
    pipeline.run_search()
    assert settings.flag("automation.auto_prepare") is False

    summary = pipeline.auto_apply_jobs([MATCHING.id])

    assert summary.drafts == 1
    assert len(outlook.drafts) == 1
    assert outlook.drafts[0]["to"] == "bewerbung@muster-logistik.ch"
    assert store.get_job(MATCHING.id)["status"] == "beworben"


def test_auto_apply_jobs_keeps_the_checks(tmp_path) -> None:
    pipeline, store, outlook, settings = _pipeline(tmp_path)
    store.upsert_job(MATCHING, now="2026-11-18T08:00:00")
    store.update_job(MATCHING.id, has_form=1, form_checked=1, status="passend")

    audit = pipeline.auto_apply_audit()
    summary = pipeline.auto_apply_jobs([MATCHING.id])

    assert all(entry["id"] != MATCHING.id for entry in audit["candidates"])
    assert summary.drafts == 0
    assert outlook.drafts == []


def test_old_general_status_becomes_ohne_passung(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    job = Job(
        id="ostjob:3",
        source="ostjob",
        source_id="3",
        title="Augenoptiker",
        company="Optik AG",
        description="Brillen und Sehtests",
    )
    store.upsert_job(job, now="2026-11-18T08:00:00")
    # So lag die Stelle in der Ablage der Fassung davor: «allgemein».
    store.update_job(job.id, status="allgemein", template_id="allgemein")

    # Beim nächsten Start räumt die Ablage die alte Einteilung auf.
    store = Store(tmp_path / "daten.db")
    # Die Einteilung «Allgemein» gibt es nicht mehr.
    assert store.get_job(job.id)["status"] == "ohne_passung"


def test_run_search_fills_address_from_company_website(tmp_path) -> None:
    pages = {
        "https://muster-logistik.ch": (
            "<html><body><p>Muster Logistik AG</p>"
            "<p>Bahnhofstrasse 12</p><p>9436 Balgach</p></body></html>"
        )
    }
    pipeline, store, _, _ = _pipeline(
        tmp_path, page_fetcher=lambda url: pages.get(url.rstrip("/"), "")
    )
    pipeline.run_search(datetime(2026, 11, 18, 7, 30, tzinfo=timezone.utc))
    job = store.get_job("ostjob:1")
    assert job["street"] == "Bahnhofstrasse 12"
    assert job["zip"] == "9436"


def test_head_office_street_is_not_mixed_with_another_workplace_zip(tmp_path) -> None:
    job = replace(
        MATCHING,
        id="ostjob:filiale",
        source_id="filiale",
        city="Münchwilen",
        zip="9542",
        street="",
        raw={
            "company": {
                "name": "Hans Eisenring AG Küchenbau",
                "street": "Pumpwerkstrasse",
                "houseNumber": "4",
                "zip": "8370",
                "city": "Sirnach",
            }
        },
    )
    assert Pipeline._portal_address(job) == ("", "9542")


def test_portal_address_needs_no_web_lookup(tmp_path) -> None:
    from dataclasses import replace

    def boom(url: str) -> str:
        raise AssertionError(f"Portalangaben genuegen, kein Abruf noetig: {url}")

    job = replace(
        MATCHING,
        id="ostjob:3",
        source_id="3",
        raw={
            "company": {
                "homepage": "https://muster-logistik.ch",
                "street": "Industriestrasse",
                "houseNumber": "35",
                "zip": "9101",
            }
        },
    )
    pipeline, store, _, _ = _pipeline(tmp_path, jobs=[job], page_fetcher=boom)
    pipeline.run_search(datetime(2026, 11, 18, 7, 30, tzinfo=timezone.utc))
    row = store.get_job("ostjob:3")
    assert row["street"] == "Industriestrasse 35"
    assert row["zip"] == "9101"


def test_mail_is_short_and_the_letter_goes_into_the_pdf(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path, ai=WritingAI())
    pipeline.run_search(datetime(2026, 11, 18, 7, 30, tzinfo=timezone.utc))
    preview = pipeline.draft_preview(MATCHING.id)
    # Die Mail bleibt kurz; der Brief steht im Anschreiben.
    assert "Ich disponiere" in preview["body"]
    assert "Anschreiben zur Stelle" not in preview["body"]
    assert preview["letter"].startswith("Sehr geehrte")
    assert "Anschreiben zur Stelle" in preview["letter"]
    pipeline.create_draft(MATCHING.id)
    draft = outlook.drafts[0]
    assert draft["subject"] == "Bewerbung als Speditionskaufmann"
    assert draft["to"] == "ki@muster-logistik.ch"
    assert "Ich disponiere" in draft["body"]
    pdfs = [path for path in draft["attachments"] if path.endswith(".pdf")]
    assert pdfs, draft["attachments"]
    data = Path(pdfs[0]).read_bytes()
    assert data.startswith(b"%PDF")
    # Im PDF steht der Brief, nicht die kurze Mail.
    assert b"Anschreiben" in data
    assert b"Ich disponiere" not in data
    application = store.list_applications()[0]
    assert application["subject"] == "Bewerbung als Speditionskaufmann"
    assert "Anschreiben zur Stelle" in application["letter"]
    assert "Ich disponiere" in application["body"]
    assert store.get_job("ostjob:1")["title"] == "Speditionskaufmann"


def test_create_draft_uses_the_edited_letter(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path)
    pipeline.run_search()
    pipeline.draft_preview(MATCHING.id)
    letter = "Sehr geehrte Damen und Herren,\n\neigener Brieftext zur Stelle."
    application_id = pipeline.create_draft(MATCHING.id, letter=letter)
    pdfs = [
        path for path in outlook.drafts[0]["attachments"] if path.endswith(".pdf")
    ]
    assert b"eigener Brieftext" in Path(pdfs[0]).read_bytes()
    assert store.get_application(application_id)["letter"] == letter


def test_short_mail_names_the_attachments(tmp_path) -> None:
    folder = tmp_path / "unterlagen"
    folder.mkdir()
    (folder / "lebenslauf.pdf").write_bytes(b"x")
    (folder / "zeugnis_2024.pdf").write_bytes(b"x")
    pipeline, _store, _outlook, settings = _pipeline(tmp_path)
    settings.set("documents.attach", True)
    settings.set("documents.folder", str(folder))
    pipeline.run_search()
    preview = pipeline.draft_preview(MATCHING.id)
    body = preview["body"]
    assert body.startswith("Sehr geehrte")
    assert "Muster Logistik AG" in body
    # Fundort und Anlass, passende Anforderungen, Anhang, Grussformel.
    assert "Über ostjob.ch bin ich auf Ihre Ausschreibung als" in body
    assert "das Angebot hat mich angesprochen" in body
    assert "Da die Anforderungen meine Fähigkeiten treffen" in body
    assert (
        "Im Anhang finden Sie mein Anschreiben, meinen Lebenslauf und meine "
        "Zeugnisse." in body
    )
    assert "Freundliche Grüsse" in body
    assert preview["attachments"] == ["Anschreiben", "Lebenslauf", "Zeugnisse"]


def test_short_mail_without_papers_and_description_stays_short(tmp_path) -> None:
    pipeline, _store, _outlook, _ = _pipeline(tmp_path)
    body = pipeline._short_mail(
        MATCHING,
        JobDigest("Speditionskaufmann", ""),
        "Sehr geehrte Damen und Herren",
        [],
    )
    # Ohne Beilagen kein Anhang-Satz, ohne Beschreibung keine Behauptung.
    assert "Im Anhang" not in body
    assert "Fähigkeiten treffen" not in body
    assert "Ich bewerbe mich gerne auf diese Stelle." in body


def test_preview_lists_documents_and_only_chosen_files_go_with_it(tmp_path) -> None:
    folder = tmp_path / "unterlagen"
    folder.mkdir()
    cv = folder / "Lebenslauf.pdf"
    cv.write_bytes(b"x")
    zeugnis = folder / "zeugnis_2024.pdf"
    zeugnis.write_bytes(b"x")
    other = folder / "notiz.pdf"
    other.write_bytes(b"x")
    extra = tmp_path / "diplom_extra.pdf"
    extra.write_bytes(b"x")
    text = tmp_path / "notiz.txt"
    text.write_text("kein Anhang", encoding="utf-8")
    pipeline, store, outlook, settings = _pipeline(tmp_path)
    settings.set("documents.attach", True)
    settings.set("documents.folder", str(folder))
    pipeline.run_search()

    preview = pipeline.draft_preview(MATCHING.id)
    kinds = {item["path"]: item["kind"] for item in preview["documents"]}
    assert kinds[str(cv)] == "lebenslauf"
    assert kinds[str(zeugnis)] == "zeugnisse"
    assert kinds[str(other)] == "andere"

    # Nur die gewaehlten Dateien gehen mit - die Zeugnisse bleiben zu Hause,
    # die Datei von aussen kommt dazu, die .txt wird ausgelassen.
    pipeline.create_draft(
        MATCHING.id, files=[str(cv), str(extra), str(text)]
    )
    names = [Path(path).name for path in outlook.drafts[0]["attachments"]]
    assert names[0].startswith("Anschreiben")
    assert names[1:] == ["Lebenslauf.pdf", "diplom_extra.pdf"]
    assert store.list_applications()


def test_create_draft_without_chosen_files_attaches_only_the_letter(
    tmp_path,
) -> None:
    pipeline, _store, outlook, _ = _pipeline(tmp_path)
    pipeline.run_search()
    pipeline.draft_preview(MATCHING.id)
    pipeline.create_draft(MATCHING.id, files=[])
    names = [Path(path).name for path in outlook.drafts[0]["attachments"]]
    assert len(names) == 1 and names[0].startswith("Anschreiben")


def test_eszett_becomes_ss_in_mail_and_letter(tmp_path) -> None:
    class EszettAI(WritingAI):
        def write_application(
            self,
            template,
            profile,
            job,
            digest=None,
            attachments="",
            company_info="",
            template_text="",
        ):
            return (
                "Bewerbung als Speditionskaufmann",
                "Sehr geehrte Damen und Herren,\n\n"
                "Grüße aus Straßburg, ich grüße Sie herzlich. " * 3,
            )

        def cover_letter(
        self, profile, job, digest=None, company_info="", template_text=""
    ):
            return (
                "Sehr geehrte Damen und Herren,\n\n"
                "Grüße aus Straßburg, ich grüße Sie herzlich. " * 5
            )

    pipeline, store, outlook, _ = _pipeline(tmp_path, ai=EszettAI())
    pipeline.run_search()
    pipeline.prepare_application(MATCHING.id)
    draft = outlook.drafts[0]
    assert "ß" not in draft["body"]
    assert "Grüsse aus Strassburg" in draft["body"]
    pdf = Path([p for p in draft["attachments"] if p.endswith(".pdf")][0])
    data = pdf.read_bytes()
    assert b"\xdf" not in data
    assert b"Gr\xfcsse" in data and b"Strassburg" in data


def test_second_run_does_not_duplicate(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path)
    pipeline.run_search()
    pipeline.prepare_application(MATCHING.id)
    pipeline.run_search()
    assert len(outlook.drafts) == 1
    assert len(store.list_applications()) == 1


def test_draft_uses_known_contact_person(tmp_path) -> None:
    job = _job("1", "Speditionskaufmann", "Disposition, Transport und Zoll", ["Spedition"])
    job.contact_name = "Frau Meier"
    pipeline, store, outlook, _ = _pipeline(tmp_path, jobs=[job])
    pipeline.run_search()
    pipeline.prepare_application(job.id)
    body = outlook.drafts[0]["body"]
    assert body.startswith("Sehr geehrte Frau Meier")
    assert "Sehr geehrte Damen und Herren" not in body
    assert store.get_job(job.id)["contact_name"] == "Frau Meier"


def test_sent_check_marks_only_once(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path)
    pipeline.run_search()
    pipeline.prepare_application(MATCHING.id)
    application = store.list_applications()[0]
    store.update_application(
        application["id"],
        created_at=(datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat(),
    )
    outlook.sent_messages.append(
        {
            "id": "s1",
            "conversationId": application["conversation_id"],
            "internetMessageId": "<s1@example.test>",
            "sentDateTime": "2026-11-18T08:15:00+00:00",
            "subject": "Bewerbung",
            "text": "",
        }
    )
    assert pipeline.check_drafts() == 1
    assert pipeline.check_drafts() == 0
    stored = store.list_applications()[0]
    assert stored["status"] == "gesendet"
    assert stored["sent_at"].startswith("2026-11-18")


def test_reply_rejection_archives(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path)
    pipeline.run_search()
    pipeline.prepare_application(MATCHING.id)
    store.update_application(
        store.list_applications()[0]["id"],
        status="gesendet",
        sent_at="2026-11-18T08:15:00+00:00",
    )
    outlook.messages = [
        {
            "id": "inbox1",
            "conversationId": "conv1",
            "receivedDateTime": "2026-11-18T09:00:00Z",
            "subject": "Ihre Bewerbung als Speditionskaufmann – Absage",
            "bodyPreview": "Leider eine Absage",
            "body": {"contentType": "text", "content": "Leider eine Absage."},
            "from": {"emailAddress": {"address": "hr@muster-logistik.ch"}},
        }
    ]
    found = pipeline.check_replies()
    assert len(found) == 1
    assert found[0]["kind"] == "absage"
    application = store.list_applications()[0]
    assert application["status"] == "absage"
    assert application["archived_at"]
    assert store.get_job("ostjob:1")["status"] == "archiviert"
    # Das Protokoll nennt den Weg der Zuordnung.
    assert any(
        "zugeordnet über Unterhaltung" in event["message"]
        for event in store.events()
    )

    # Dieselbe Mail wird nicht ein zweites Mal verbucht.
    assert pipeline.check_replies() == []


def test_reply_invitation_notifies(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path)
    pipeline.run_search()
    pipeline.prepare_application(MATCHING.id)
    application = store.list_applications()[0]
    store.update_application(
        application["id"], status="gesendet", sent_at="2026-11-15T08:00:00+00:00"
    )
    outlook.messages = [
        {
            "id": "inbox2",
            "conversationId": "conv1",
            "receivedDateTime": "2026-11-16T09:00:00Z",
            "subject": "Einladung zum Gespräch",
            "body": {
                "contentType": "text",
                "content": "Gerne laden wir Sie zu einem Vorstellungsgespräch ein.",
            },
        }
    ]
    pipeline._ai = type(
        "AI", (), {"classify": lambda self, subject, body, sender="", context="": "einladung"}
    )()
    found = pipeline.check_replies()
    assert found and found[0]["kind"] == "einladung"
    assert store.list_applications()[0]["status"] == "einladung"


def test_follow_up_after_two_weeks_only_once(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path, jobs=[])
    store.upsert_job(MATCHING)
    application_id = store.add_application(
        MATCHING.id, "spedition", "Betreff", "Text", status="gesendet"
    )
    store.update_application(
        application_id,
        sent_at=(date.today() - timedelta(days=15)).isoformat(),
    )
    assert pipeline.prepare_follow_ups() == 1
    assert len(outlook.drafts) == 1
    assert "Nachfrage" in outlook.drafts[0]["subject"]
    application = store.get_application(application_id)
    assert application["status"] == "nachgefasst"
    assert application["follow_up_at"]
    assert pipeline.prepare_follow_ups() == 0


def test_info_reply_restarts_the_follow_up_period(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path, jobs=[])
    store.upsert_job(MATCHING)
    application_id = store.add_application(
        MATCHING.id, "spedition", "Betreff", "Text", status="gesendet"
    )
    # Antwort ohne Zusage/Einladung/Absage («bitte Geduld»): die Frist läuft
    # ab dem Eingang der Antwort, nicht mehr ab dem Versand.
    store.update_application(
        application_id,
        status="info",
        reply_kind="info",
        sent_at=(date.today() - timedelta(days=40)).isoformat(),
        last_reply_at=(date.today() - timedelta(days=5)).isoformat(),
    )
    application = store.get_application(application_id)
    assert follow_up_due(application, 14) == date.today() + timedelta(days=9)
    assert store.due_follow_ups(14) == []
    assert pipeline.prepare_follow_ups() == 0

    # Nach Ablauf der neuen Frist wird die Nachfrage fällig.
    store.update_application(
        application_id,
        last_reply_at=(date.today() - timedelta(days=15)).isoformat(),
    )
    assert due_label(store.get_application(application_id), 14) == "fällig"
    assert pipeline.prepare_follow_ups() == 1
    assert len(outlook.drafts) == 1


def test_manual_prepare_application(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path, jobs=[])
    store.upsert_job(MATCHING)
    store.upsert_job(UNRELATED)
    application_id = pipeline.prepare_application(MATCHING.id)
    assert application_id > 0
    assert len(outlook.drafts) == 1
    # Ohne passende Stichworte entsteht ein Entwurf mit der Allgemeinen Vorlage.
    general_id = pipeline.prepare_application(UNRELATED.id)
    assert general_id > 0
    assert store.get_application(general_id)["template_id"] == "allgemein"
    with pytest.raises(ValueError):
        pipeline.prepare_application("gibt-es-nicht")


def test_manual_follow_up(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path, jobs=[])
    store.upsert_job(MATCHING)
    application_id = store.add_application(
        MATCHING.id, "spedition", "Betreff", "Text", status="gesendet"
    )
    store.update_application(application_id, sent_at="2026-11-01T08:00:00+00:00")
    assert pipeline.prepare_follow_up(application_id) is True
    assert store.get_application(application_id)["follow_up_subject"]
    with pytest.raises(ValueError):
        pipeline.prepare_follow_up(9999)


def test_imap_provider_uses_imap_client(tmp_path) -> None:
    imap = FakeOutlook()
    pipeline, store, outlook, settings = _pipeline(tmp_path, imap=imap)
    settings.set("mail.provider", "imap")
    pipeline.run_search()
    pipeline.prepare_application(MATCHING.id)
    assert len(imap.drafts) == 1
    assert len(outlook.drafts) == 0


def test_every_application_gets_a_tracking_code(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path)
    pipeline.run_search()
    pipeline.prepare_application(MATCHING.id)
    application = store.list_applications()[0]
    code = application["tracking"]
    assert code.startswith("AA-") and len(code) == 17
    assert outlook.drafts[0]["tracking"] == code
    assert store.application_by_tracking(code)["id"] == application["id"]


def test_reply_is_matched_by_tracking_code(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path)
    pipeline.run_search()
    pipeline.prepare_application(MATCHING.id)
    application = store.list_applications()[0]
    code = application["tracking"]
    store.update_application(
        application["id"],
        status="gesendet",
        sent_at="2026-11-18T08:15:00+00:00",
    )
    # Betreff und Absender passen zu keiner Bewerbung - nur die Kennung tut es.
    outlook.messages = [
        {
            "id": "inbox9",
            "conversationId": "",
            "receivedDateTime": "2026-11-18T09:00:00Z",
            "subject": "Rückfrage zu Ihrer Nachricht",
            "body": {
                "contentType": "Text",
                "content": "Leider eine Absage.\n\n> AutoApplication-Referenz " + code,
            },
        }
    ]
    found = pipeline.check_replies()
    assert len(found) == 1
    assert found[0]["application"]["id"] == application["id"]
    assert any(
        f"zugeordnet über Kennung {code}" in event["message"]
        for event in store.events()
    )


def test_follow_up_reuses_tracking_code(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path, jobs=[])
    store.upsert_job(MATCHING)
    application_id = store.add_application(
        MATCHING.id, "spedition", "Betreff", "Text", status="gesendet"
    )
    store.update_application(
        application_id,
        sent_at=(date.today() - timedelta(days=15)).isoformat(),
        tracking="AA-7K4P-Q9XM-3TRZ",
    )
    assert pipeline.prepare_follow_ups() == 1
    assert outlook.drafts[0]["tracking"] == "AA-7K4P-Q9XM-3TRZ"


def test_ai_greeting_is_replaced_with_contact(tmp_path) -> None:
    job = _job("1", "Speditionskaufmann", "Disposition, Transport und Zoll", ["Spedition"])
    job.contact_name = "Herr Müller"

    class NamedAI(WritingAI):
        def job_digest(self, job):
            digest = local_digest(job)
            digest.contact_name = "Herr Müller"
            return digest

    pipeline, store, outlook, _ = _pipeline(tmp_path, jobs=[job], ai=NamedAI())
    pipeline.run_search()
    pipeline.prepare_application(job.id)
    body = outlook.drafts[0]["body"]
    assert body.startswith("Sehr geehrter Herr Müller")
    assert "Sehr geehrte Damen und Herren" not in body


def test_info_reply_sets_answer_status(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path)
    pipeline.run_search()
    pipeline.prepare_application(MATCHING.id)
    application = store.list_applications()[0]
    store.update_application(
        application["id"], status="gesendet", sent_at="2026-11-16T08:00:00+00:00"
    )
    outlook.messages = [
        {
            "id": "inbox-info",
            "conversationId": "conv1",
            "receivedDateTime": "2026-11-18T09:00:00Z",
            "subject": "Ihre Unterlagen sind eingegangen",
            "body": {
                "contentType": "text",
                "content": "Wir prüfen Ihre Unterlagen und melden uns.",
            },
        }
    ]
    found = pipeline.check_replies()
    assert found and found[0]["kind"] == "info"
    assert store.get_application(application["id"])["status"] == "info"
    # Genau diese Bewerbung zeigt der Filter «Antwort».
    filtered = store.list_applications(statuses=["info"])
    assert [row["id"] for row in filtered] == [application["id"]]


def test_info_reply_keeps_stronger_status(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path)
    pipeline.run_search()
    pipeline.prepare_application(MATCHING.id)
    application = store.list_applications()[0]
    store.update_application(
        application["id"], status="einladung", sent_at="2026-11-16T08:00:00+00:00"
    )
    outlook.messages = [
        {
            "id": "inbox-info2",
            "conversationId": "conv1",
            "receivedDateTime": "2026-11-18T09:00:00Z",
            "subject": "Willkommen im Team",
            "body": {"contentType": "text", "content": "Wir freuen uns auf Sie."},
        }
    ]
    found = pipeline.check_replies()
    assert found and found[0]["kind"] == "info"
    # Eine Einladung wird durch eine blosse Antwort nicht zurückgestuft.
    assert store.get_application(application["id"])["status"] == "einladung"


def test_draft_preview_creates_nothing(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path)
    pipeline.run_search()
    preview = pipeline.draft_preview(MATCHING.id)
    assert preview["email"] == "bewerbung@muster-logistik.ch"
    assert preview["salutation"]
    assert preview["subject"] and preview["body"]
    # Noch kein Entwurf und noch keine Bewerbung.
    assert store.list_applications() == []
    assert outlook.drafts == []


def test_create_draft_uses_edited_text(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path)
    pipeline.run_search()
    pipeline.draft_preview(MATCHING.id)
    application_id = pipeline.create_draft(
        MATCHING.id,
        email="personal@muster-logistik.ch",
        subject="Bewerbung als Speditionskaufmann",
        body="Sehr geehrte Frau Meier,\n\nangepasster Text.",
    )
    assert application_id > 0
    draft = outlook.drafts[0]
    assert draft["to"] == "personal@muster-logistik.ch"
    assert draft["subject"] == "Bewerbung als Speditionskaufmann"
    assert "angepasster Text" in draft["body"]
    stored = store.get_application(application_id)
    assert stored["body"].startswith("Sehr geehrte Frau Meier")


def test_mailto_in_the_ai_address_is_cleaned(tmp_path) -> None:
    class MailtoAI(WritingAI):
        def job_digest(self, job):
            digest = local_digest(job)
            digest.contact_email = "mailto: dominik.kung@hilti.com"
            return digest

    pipeline, store, _outlook, _ = _pipeline(tmp_path, ai=MailtoAI())
    pipeline.run_search()
    assert store.get_job("ostjob:1")["contact_email"] == "dominik.kung@hilti.com"


def test_deleted_application_puts_the_job_back(tmp_path) -> None:
    pipeline, store, _outlook, _ = _pipeline(tmp_path)
    pipeline.run_search()
    pipeline.draft_preview(MATCHING.id)
    application_id = pipeline.create_draft(MATCHING.id)
    assert store.get_job(MATCHING.id)["status"] == "beworben"
    pipeline.delete_application(application_id)
    assert store.get_application(application_id) is None
    assert store.list_applications() == []
    # Die Stelle ist wieder frei und laesst sich erneut vorbereiten.
    assert store.get_job(MATCHING.id)["status"] in {"passend", "ohne_passung", "neu"}
    preview = pipeline.draft_preview(MATCHING.id)
    assert preview["subject"] and preview["body"]


def test_proofread_uses_the_ai(tmp_path) -> None:
    class CorrectingAI(FakeAI):
        def proofread(self, text: str) -> str:
            return text.replace("Sehr geehrte", "Sehr geehrte")

    pipeline, _store, _outlook, _ = _pipeline(tmp_path, ai=CorrectingAI())
    assert pipeline.proofread_available() is True
    assert pipeline.proofread("Hallo Welt") == "Hallo Welt"


def test_proofread_writes_ss_instead_of_eszett(tmp_path) -> None:
    class EszettAI(FakeAI):
        def proofread(self, text: str) -> str:
            return "Grüße aus Straßburg"

    pipeline, _store, _outlook, _ = _pipeline(tmp_path, ai=EszettAI())
    checked = pipeline.proofread("Grüsse aus Strassburg")
    assert checked == "Grüsse aus Strassburg"
    assert "ß" not in checked


def test_proofread_without_ai_keeps_the_text(tmp_path) -> None:
    pipeline, _store, _outlook, _ = _pipeline(tmp_path)
    assert pipeline.proofread_available() is False
    assert pipeline.proofread("Hallo Welt") == "Hallo Welt"


def test_proofread_failure_keeps_the_text(tmp_path) -> None:
    class BrokenAI(FakeAI):
        def proofread(self, text: str) -> str:
            raise RuntimeError("kein Netz")

    pipeline, _store, _outlook, _ = _pipeline(tmp_path, ai=BrokenAI())
    assert pipeline.proofread("Hallo Welt") == "Hallo Welt"


def test_vanished_draft_frees_the_job_again(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path)
    pipeline.run_search()
    pipeline.prepare_application(MATCHING.id)
    application = store.list_applications()[0]
    store.update_application(
        application["id"],
        created_at=(datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat(),
    )
    assert application["status"] == "entwurf"
    # Der Entwurf wurde im Postfach gelöscht und liegt auch nicht in «Gesendet».
    outlook.drafts.clear()
    seen: list[str] = []
    assert pipeline.check_drafts(report=seen.append) == 0
    # Die Oberfläche erfährt von der frei gewordenen Stelle; sonst bliebe die
    # Zeile in der Liste stehen.
    assert pipeline.draft_removals == 1
    assert any("Stelle wieder frei" in line for line in seen)
    # Die Bewerbung verschwindet, die Stelle ist wieder frei für einen neuen
    # Entwurf von Hand.
    assert store.get_application(application["id"]) is None
    assert store.application_by_job(MATCHING.id) is None
    assert store.get_job(MATCHING.id)["status"] != "beworben"
    events = [event["message"] for event in store.events()]
    assert any("Entwurf im Postfach fehlt" in text for text in events)
    assert pipeline.prepare_application(MATCHING.id) > 0
    assert store.application_by_job(MATCHING.id) is not None


def test_application_with_sent_evidence_is_never_deleted(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path, jobs=[])
    store.upsert_job(MATCHING)
    application_id = store.add_application(
        MATCHING.id,
        "spedition",
        "Betreff",
        "Text",
        status="entwurf",
        created_at=(datetime.now(timezone.utc) - timedelta(days=30)).isoformat(),
        tracking="AA-1234-5678-9012",
    )
    # Einmal als gesendet erkannt: auch wenn der Entwurf fehlt und die Mail
    # ausserhalb des Sent-Abrufs liegt, bleibt die Bewerbung bestehen.
    store.update_application(
        application_id,
        sent_at="2026-01-01T08:00:00+00:00",
        internet_message_id="<alt@example.test>",
    )

    assert pipeline.check_drafts() == 0
    assert store.get_application(application_id) is not None
    assert store.application_by_job(MATCHING.id) is not None


def test_sent_folder_marks_application_sent(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path)
    pipeline.run_search()
    pipeline.prepare_application(MATCHING.id)
    application = store.list_applications()[0]
    store.update_application(
        application["id"],
        created_at=(datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat(),
    )
    outlook.drafts.clear()
    # Erst die Mail im Ordner «Gesendet» zählt als Versand.
    outlook.sent_messages.append(
        {
            "id": "s1",
            "conversationId": application["conversation_id"],
            "internetMessageId": "<m1@example.test>",
            "sentDateTime": "2026-11-19T07:36:00+00:00",
            "subject": "Bewerbung",
            "text": f"Kennung {application['tracking']}",
        }
    )
    assert pipeline.check_drafts() == 1
    stored = store.get_application(application["id"])
    assert stored["status"] == "gesendet"
    assert stored["sent_at"] == "2026-11-19T07:36:00+00:00"
    assert stored["internet_message_id"] == "<m1@example.test>"
    assert outlook.sent_limit == 100
    assert any("Gesendet" in event["message"] for event in store.events())


def test_mailbox_check_reports_each_step(tmp_path) -> None:
    pipeline, _store, _outlook, _ = _pipeline(tmp_path)
    seen: list[str] = []

    assert pipeline.check_drafts(report=seen.append) == 0
    pipeline.check_replies(report=seen.append)

    assert seen == [
        "Prüfe gesendete E-Mails …",
        "Prüfe Entwürfe …",
        "Prüfe Posteingang …",
    ]


def test_draft_check_needs_a_tracking_code(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path, jobs=[])
    store.upsert_job(MATCHING)
    store.add_application(MATCHING.id, "spedition", "Betreff", "Text", status="entwurf")
    # Ohne Kennung bleibt der Eintrag unangetastet (kein Fehlalarm).
    assert pipeline.check_drafts() == 0
    assert store.list_applications()[0]["status"] == "entwurf"


def test_fresh_draft_is_not_checked_yet(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path)
    pipeline.run_search()
    pipeline.prepare_application(MATCHING.id)
    # Gerade angelegt: der Entwurf wird beim ersten Lauf noch nicht geprüft.
    outlook.drafts.clear()
    assert pipeline.check_drafts() == 0
    assert store.list_applications()[0]["status"] == "entwurf"


def test_reply_goes_to_the_ai_with_text_and_job(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path)
    pipeline.run_search()
    pipeline.prepare_application(MATCHING.id)
    application = store.list_applications()[0]
    store.update_application(
        application["id"],
        status="gesendet",
        sent_at="2026-11-15T08:00:00+00:00",
    )
    body = (
        "Gerne laden wir Sie zu einem Vorstellungsgespräch ein. Passt Ihnen "
        "Dienstag, 24. November, um 14 Uhr?"
    )
    outlook.messages = [
        {
            "id": "inbox9",
            "conversationId": "conv1",
            "receivedDateTime": "2026-11-16T09:00:00Z",
            "subject": "Ihre Bewerbung",
            "body": {"contentType": "text", "content": body},
        }
    ]
    seen: dict[str, str] = {}

    class CapturingAI:
        def classify(self, subject, body, sender="", context=""):
            seen.update(subject=subject, body=body, sender=sender, context=context)
            return "einladung"

    pipeline._ai = CapturingAI()
    found = pipeline.check_replies()
    assert found and found[0]["kind"] == "einladung"
    assert body in seen["body"]
    assert "Speditionskaufmann" in seen["context"]
    assert store.list_applications()[0]["status"] == "einladung"


def test_reply_is_stored_with_its_whole_text(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path)
    pipeline.run_search()
    pipeline.prepare_application(MATCHING.id)
    application = store.list_applications()[0]
    store.update_application(
        application["id"], status="gesendet", sent_at="2026-11-15T08:00:00+00:00"
    )
    body = "Guten Tag\n\nGerne laden wir Sie zu einem Vorstellungsgespräch ein.\n" + "Zeile\n" * 200
    outlook.messages = [
        {
            "id": "inbox10",
            "conversationId": "conv1",
            "receivedDateTime": "2026-11-16T09:00:00Z",
            "subject": "Einladung",
            "body": {"contentType": "text", "content": body},
        }
    ]
    pipeline._ai = type(
        "AI", (), {"classify": lambda self, subject, body, sender="", context="": "einladung"}
    )()
    assert pipeline.check_replies()
    replies = store.replies_for(int(application["id"]))
    assert len(replies) == 1
    assert replies[0]["body"] == body
    assert replies[0]["seen"] == 0


def test_follow_up_preview_creates_nothing(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path, jobs=[])
    store.upsert_job(MATCHING)
    application_id = store.add_application(
        MATCHING.id, "spedition", "Betreff", "Text", status="gesendet"
    )
    store.update_application(application_id, sent_at="2026-11-01T08:00:00+00:00")
    preview = pipeline.follow_up_preview(application_id)
    assert outlook.drafts == []
    assert store.get_application(application_id)["status"] == "gesendet"
    assert "Nachfrage" in preview["subject"]
    assert preview["body"].strip()
    assert preview["salutation"].startswith("Sehr geehrte")
    assert preview["email"] == "bewerbung@muster-logistik.ch"
    assert preview["company"] == "Muster Logistik AG"
    assert preview["title"] == "Speditionskaufmann"


def test_follow_up_draft_takes_the_edited_values(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path, jobs=[])
    store.upsert_job(MATCHING)
    application_id = store.add_application(
        MATCHING.id, "spedition", "Betreff", "Text", status="gesendet"
    )
    store.update_application(application_id, sent_at="2026-11-01T08:00:00+00:00")
    pipeline.follow_up_preview(application_id)
    subject = "Nachfrage zu meiner Bewerbung als Speditionskaufmann"
    body = "Sehr geehrte Damen und Herren,\n\nich frage nach dem Stand meiner Bewerbung."
    assert pipeline.create_follow_up_draft(
        application_id, email="neu@muster-logistik.ch", subject=subject, body=body
    )
    draft = outlook.drafts[0]
    assert draft["to"] == "neu@muster-logistik.ch"
    assert draft["subject"] == subject
    assert draft["body"] == body
    application = store.get_application(application_id)
    assert application["status"] == "nachgefasst"
    assert application["follow_up_subject"] == subject
    assert application["follow_up_body"] == body
    assert draft["tracking"] == application["tracking"]
    assert store.get_application(application_id)["follow_up_at"]


def test_follow_up_without_preview_still_works(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path, jobs=[])
    store.upsert_job(MATCHING)
    application_id = store.add_application(
        MATCHING.id, "spedition", "Betreff", "Text", status="gesendet"
    )
    store.update_application(application_id, sent_at="2026-11-01T08:00:00+00:00")
    assert pipeline.create_follow_up_draft(application_id)
    assert len(outlook.drafts) == 1
    assert outlook.drafts[0]["to"] == "bewerbung@muster-logistik.ch"
    assert store.get_application(application_id)["status"] == "nachgefasst"


def test_check_drafts_marks_follow_up_as_sent(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path, jobs=[])
    store.upsert_job(MATCHING)
    application_id = store.add_application(
        MATCHING.id, "spedition", "Betreff", "Text", status="gesendet"
    )
    store.update_application(application_id, sent_at="2026-11-01T08:00:00+00:00")
    pipeline.prepare_follow_up(application_id)
    assert outlook.drafts
    old = (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat(
        timespec="seconds"
    )
    store.update_application(application_id, follow_up_at=old)

    # Entwurf liegt noch im Ordner: nichts vermerken.
    assert pipeline.check_drafts() == 0
    assert not store.get_application(application_id)["follow_up_sent_at"]

    # Der verschwundene Entwurf allein genügt nicht.
    outlook.drafts.clear()
    assert pipeline.check_drafts() == 0
    application = store.get_application(application_id)
    assert not application["follow_up_sent_at"]

    # Die alte Bewerbungsmail trägt dieselbe Kennung, ist aber zu früh.
    outlook.sent_messages.append(
        {
            "id": "alt",
            "conversationId": application["conversation_id"],
            "internetMessageId": "<alt@example.test>",
            "sentDateTime": "2026-11-01T08:00:00+00:00",
            "subject": "Bewerbung",
            "text": f"Kennung {application['tracking']}",
        }
    )
    assert pipeline.check_drafts() == 0

    # Erst die Nachfrage selbst im Ordner «Gesendet» zählt.
    sent_time = datetime.now(timezone.utc).isoformat(timespec="seconds")
    outlook.sent_messages.append(
        {
            "id": "f1",
            "conversationId": application["follow_up_conversation_id"],
            "internetMessageId": "<f1@example.test>",
            "sentDateTime": sent_time,
            "subject": "Nachfrage",
            "text": "",
        }
    )
    assert pipeline.check_drafts() == 1
    application = store.get_application(application_id)
    assert application["follow_up_sent_at"] == sent_time
    assert application["status"] == "nachgefasst"
    assert pipeline.check_drafts() == 0
    messages = [entry["message"] for entry in store.events()]
    assert any("Nachfrage" in text and "Gesendet" in text for text in messages)


def test_check_drafts_ignores_follow_up_shortly_after_preparation(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path, jobs=[])
    store.upsert_job(MATCHING)
    application_id = store.add_application(
        MATCHING.id, "spedition", "Betreff", "Text", status="gesendet"
    )
    store.update_application(application_id, sent_at="2026-11-01T08:00:00+00:00")
    pipeline.prepare_follow_up(application_id)
    outlook.drafts.clear()
    # Gerade eben angelegt - Karenzzeit gilt auch fuer Nachfragen.
    assert pipeline.check_drafts() == 0
    assert not store.get_application(application_id)["follow_up_sent_at"]


def test_draft_preview_shows_letter_address(tmp_path) -> None:
    pages = {
        "https://muster-logistik.ch": (
            "<html><body><p>Muster Logistik AG</p>"
            "<p>Bahnhofstrasse 12</p><p>9436 Balgach</p></body></html>"
        )
    }
    pipeline, _, _, _ = _pipeline(
        tmp_path, page_fetcher=lambda url: pages.get(url.rstrip("/"), "")
    )
    pipeline.run_search()
    preview = pipeline.draft_preview(MATCHING.id)
    assert preview["address"] == (
        "Muster Logistik AG\nBahnhofstrasse 12\n9436 Balgach"
    )


def test_draft_preview_warns_about_template_without_address(tmp_path) -> None:
    pages = {
        "https://muster-logistik.ch": (
            "<p>Muster Logistik AG</p><p>Bahnhofstrasse 12</p><p>9436 Balgach</p>"
        )
    }
    template = tmp_path / "alt.txt"
    template.write_text("{firma}\n{ort}\n\n{text}\n\nFreundliche Grüsse\n", encoding="utf-8")
    pipeline, _, _, settings = _pipeline(
        tmp_path, page_fetcher=lambda url: pages.get(url.rstrip("/"), "")
    )
    settings.set("documents.letter_template", str(template))
    pipeline.run_search()
    preview = pipeline.draft_preview(MATCHING.id)
    assert preview["warnings"], "Vorlage ohne Adress-Platzhalter muss gemeldet werden"
    assert "Strasse" in preview["warnings"][0]

    # Mit der eingebauten Standardvorlage gibt es nichts zu melden.
    settings.set("documents.letter_template", "")
    assert pipeline.draft_preview(MATCHING.id)["warnings"] == []


class NoAddressAI(FakeAI):
    """KI, die keine Firmenadresse liefern darf."""

    def company_address(self, *args, **kwargs):
        raise AssertionError("Die KI darf keine Firmenadresse liefern")


def test_address_never_comes_from_the_ai(tmp_path) -> None:
    pipeline, store, _, _ = _pipeline(
        tmp_path,
        ai=NoAddressAI(),
        page_fetcher=lambda url: "<p>Muster Logistik AG</p><p>Willkommen</p>",
    )
    pipeline.run_search()
    row = store.get_job("ostjob:1")
    # Ohne klare Angabe im Portal oder Seitentext bleibt die Adresse leer.
    assert row["street"] == ""
    assert row["zip"] == ""
    preview = pipeline.draft_preview("ostjob:1")
    assert preview["address"] == "Muster Logistik AG\nBalgach"


def test_reply_can_be_classified_by_hand(tmp_path) -> None:
    pipeline, store, _outlook, _ = _pipeline(tmp_path)
    pipeline.run_search()
    pipeline.prepare_application(MATCHING.id)
    application_id = int(store.list_applications()[0]["id"])
    store.update_application(application_id, status="info", reply_kind="info")
    store.add_reply(
        application_id, "m1", "2026-11-16T09:00:00Z", "hr@muster.ch",
        "Ihre Bewerbung", "info", "Kurz", body="Guten Tag",
    )

    pipeline.set_reply_kind(application_id, "einladung")
    row = store.get_application(application_id)
    assert row["status"] == "einladung"
    assert row["reply_kind"] == "einladung"
    assert store.replies_for(application_id)[-1]["kind"] == "einladung"

    pipeline.set_reply_kind(application_id, "absage")
    row = store.get_application(application_id)
    assert row["status"] == "absage"
    assert row["archived_at"]

    # Eine Absage laesst sich korrigieren: die Bewerbung ist wieder aktiv.
    pipeline.set_reply_kind(application_id, "zusage")
    row = store.get_application(application_id)
    assert row["status"] == "zusage"
    assert row["archived_at"] == ""
    assert store.replies_for(application_id)[-1]["kind"] == "zusage"
    assert any("von Hand eingeordnet" in event["message"] for event in store.events())


def test_search_completes_contact_data_right_away(tmp_path) -> None:
    page = "Muster Logistik AG, Bahnhofstrasse 12, 9436 Balgach"
    pipeline, store, _outlook, _ = _pipeline(
        tmp_path, jobs=[UNRELATED], page_fetcher=lambda url: page
    )
    # Ein alter Datensatz, der bei dieser Suche nicht geliefert wird.
    old = Job(
        id="ostjob:alt",
        source="ostjob",
        source_id="alt",
        title="Lagerist",
        company="Muster Logistik AG",
        city="Balgach",
        raw={"company": {"homepage": "https://muster-logistik.ch"}},
    )
    store.upsert_job(old, now="2026-11-01T08:00:00+00:00")
    pipeline.run_search()

    # Auch ohne passende Vorlage ist die Adresse der gefundenen Stelle da.
    fetched = store.get_job(UNRELATED.id)
    assert fetched["street"] == "Bahnhofstrasse 12"
    assert fetched["zip"] == "9436"

    # Der alte, unvollstaendige Datensatz wurde mit nachgezogen.
    stored = store.get_job("ostjob:alt")
    assert stored["street"] == "Bahnhofstrasse 12"
    assert stored["zip"] == "9436"


def test_only_complete_rows_are_skipped(tmp_path) -> None:
    urls: list[str] = []

    def fetch(url: str) -> str:
        urls.append(url)
        return "Muster Logistik AG, Bahnhofstrasse 12, 9436 Balgach"

    pipeline, store, _outlook, _ = _pipeline(tmp_path, jobs=[], page_fetcher=fetch)
    complete = Job(
        id="ostjob:komplett",
        source="ostjob",
        source_id="komplett",
        title="Komplett",
        company="Muster AG",
        city="Balgach",
        street="Bahnhofstrasse 12",
        zip="9436",
        contact_email="hr@muster.ch",
        contact_name="Frau Meier",
        published="2026-11-19",
        raw={"company": {"homepage": "https://komplett.ch"}},
    )
    store.upsert_job(complete, now="2026-11-19T08:00:00+00:00")
    incomplete = Job(
        id="ostjob:offen",
        source="ostjob",
        source_id="offen",
        title="Offen",
        company="Nirgends AG",
        city="Balgach",
        published="2026-11-01",
        raw={"company": {"homepage": "https://nirgends.ch"}},
    )
    store.upsert_job(incomplete, now="2026-11-01T08:00:00+00:00")

    assert pipeline._complete_stored_jobs(set(), limit=1) == 1
    # Die vollstaendige Zeile kostet kein Netz; die offene wurde gesucht.
    assert not any("komplett" in url for url in urls)
    assert any("nirgends" in url for url in urls)
    assert store.get_job("ostjob:komplett")["contact_tried_at"] == ""
    assert store.get_job("ostjob:offen")["contact_tried_at"]


EXPIRED_PAGE = (
    "<html><body><p>Das gesuchte Inserat ist abgelaufen oder wurde "
    "deaktiviert. Unten findest du ähnliche Jobs, die für dich von "
    "Interesse sein könnten.</p>"
    "<p>Frau Meier, meier@beispiel.ch, Bahnhofstrasse 12, 9436 Balgach</p>"
    "</body></html>"
)


def _expired_job() -> Job:
    return Job(
        id="ostjob:1130000",
        source="ostjob",
        source_id="1130000",
        title="Speditionskaufmann",
        company="Muster AG",
        city="Balgach",
        url="https://www.ostjob.ch/job/alt/1130000",
    )


def test_expired_advert_is_removed_from_the_store(tmp_path) -> None:
    pipeline, store, _outlook, _ = _pipeline(
        tmp_path, jobs=[], page_fetcher=lambda url: EXPIRED_PAGE
    )
    store.upsert_job(_expired_job(), now="2026-11-01T08:00:00+00:00")

    assert pipeline.complete_job("ostjob:1130000") is False
    assert store.get_job("ostjob:1130000") is None


def test_gone_advert_is_dropped_right_away(tmp_path) -> None:
    pipeline, store, _outlook, _ = _pipeline(
        tmp_path, jobs=[], page_fetcher=lambda url: EXPIRED_PAGE
    )
    store.upsert_job(_expired_job(), now="2026-11-01T08:00:00+00:00")

    assert pipeline.drop_if_expired("ostjob:1130000") is True
    assert store.get_job("ostjob:1130000") is None


def test_live_advert_stays_after_the_check(tmp_path) -> None:
    pipeline, store, _outlook, _ = _pipeline(
        tmp_path,
        jobs=[],
        page_fetcher=lambda url: "<html><body><p>Die Stelle ist offen.</p></body></html>",
    )
    store.upsert_job(_expired_job(), now="2026-11-01T08:00:00+00:00")

    assert pipeline.drop_if_expired("ostjob:1130000") is False
    assert store.get_job("ostjob:1130000") is not None


def test_gone_advert_with_application_leaves_the_list(tmp_path) -> None:
    pipeline, store, _outlook, _ = _pipeline(
        tmp_path, jobs=[], page_fetcher=lambda url: EXPIRED_PAGE
    )
    job = _expired_job()
    store.upsert_job(job, now="2026-11-01T08:00:00+00:00")
    store.add_application(job.id, "spedition", "Betreff", "Text")

    # Die Bewerbung haelt den Datensatz, die Stelle verschwindet aber.
    assert pipeline.drop_if_expired(job.id) is True
    assert store.get_job(job.id) is not None
    assert store.get_job(job.id)["expired_at"]
    assert [row["id"] for row in store.list_jobs()] == []


def test_http_410_counts_as_expired(monkeypatch) -> None:
    import urllib.error
    import urllib.request

    from autoapplication.core import pipeline as module
    from autoapplication.core.text import normalize, strip_html

    def gone(*_args, **_kwargs):
        raise urllib.error.HTTPError(
            "https://www.ostjob.ch/job/x/1", 410, "Gone", {}, None
        )

    monkeypatch.setattr(urllib.request, "urlopen", gone)
    page = module.fetch_page("https://www.ostjob.ch/job/x/1")
    assert module.EXPIRED_TEXT in normalize(strip_html(page))


def test_search_removes_expired_stored_adverts(tmp_path) -> None:
    old = _expired_job()
    pages = {old.url: EXPIRED_PAGE}
    pipeline, store, _outlook, _ = _pipeline(
        tmp_path, jobs=[MATCHING], page_fetcher=lambda url: pages.get(url, "")
    )
    store.upsert_job(old, now="2026-10-01T08:00:00+00:00")

    pipeline.run_search()

    assert store.get_job(old.id) is None


def test_expiry_check_takes_the_oldest_advert_first(tmp_path) -> None:
    older = _expired_job()
    newer = Job(
        id="ostjob:1130001",
        source="ostjob",
        source_id="1130001",
        title="Speditionskaufmann",
        company="Muster AG",
        city="Balgach",
        published="2026-11-01",
        url="https://www.ostjob.ch/job/alt/1130001",
    )
    pages = {older.url: EXPIRED_PAGE, newer.url: EXPIRED_PAGE}
    pipeline, store, _outlook, _ = _pipeline(
        tmp_path, jobs=[], page_fetcher=lambda url: pages.get(url, "")
    )
    store.upsert_job(older, now="2026-10-01T08:00:00+00:00")
    store.upsert_job(newer, now="2026-10-20T08:00:00+00:00")

    assert pipeline._check_expired_jobs(set(), limit=1) == 1
    assert store.get_job(older.id) is None
    assert store.get_job(newer.id) is not None


def test_expiry_check_keeps_adverts_with_application(tmp_path) -> None:
    job = _expired_job()
    pages = {job.url: EXPIRED_PAGE}
    pipeline, store, _outlook, _ = _pipeline(
        tmp_path, jobs=[], page_fetcher=lambda url: pages.get(url, "")
    )
    store.upsert_job(job, now="2026-10-01T08:00:00+00:00")
    store.add_application(job.id, "spedition", "Betreff", "Text")

    assert pipeline._check_expired_jobs(set()) == 1
    assert store.get_job(job.id) is not None
    assert store.get_job(job.id)["expired_at"]
    # Aus der Stellenliste ist die Zeile weg, die Bewerbung bleibt.
    assert store.list_jobs() == []
    assert store.application_by_job(job.id) is not None


def test_unreachable_page_keeps_the_advert_unchecked(tmp_path) -> None:
    job = _expired_job()
    pipeline, store, _outlook, _ = _pipeline(
        tmp_path, jobs=[], page_fetcher=lambda url: ""
    )
    store.upsert_job(job, now="2026-10-01T08:00:00+00:00")

    assert pipeline._check_expired_jobs(set()) == 0
    assert store.get_job(job.id) is not None
    # Kein Netz: die Zeile bleibt fuer den naechsten Lauf offen.
    assert store.get_job(job.id)["expiry_checked_at"] == ""


def test_full_search_checks_every_stored_advert(tmp_path) -> None:
    olds: list[Job] = []
    pages: dict[str, str] = {}
    for number in range(20):
        job = Job(
            id=f"ostjob:9{number:03d}",
            source="ostjob",
            source_id=f"9{number:03d}",
            title="Speditionskaufmann",
            company="Muster AG",
            city="Balgach",
            published=f"2026-10-{number + 1:02d}",
            url=f"https://www.ostjob.ch/job/alt/9{number:03d}",
            # Kontaktdaten vollstaendig: nur die Ablaufpruefung greift.
            contact_email="bewerbung@muster.ch",
            contact_name="Frau Meier",
            street="Bahnhofstrasse 1",
            zip="9436",
            form_checked=True,
        )
        pages[job.url] = EXPIRED_PAGE
        olds.append(job)
    pipeline, store, _outlook, _ = _pipeline(
        tmp_path, jobs=[MATCHING], page_fetcher=lambda url: pages.get(url, "")
    )
    for job in olds:
        store.upsert_job(job, now="2026-10-01T08:00:00+00:00")
        store.update_job(job.id, form_checked=1)

    # Der normale Lauf prueft nur eine begrenzte Zahl.
    pipeline.run_search()
    left = [job for job in olds if store.get_job(job.id) is not None]
    assert 0 < len(left) < len(olds)

    # Der volle Lauf nimmt alle Datensaetze ohne Grenze dran.
    pipeline.run_search(full=True)
    assert [job.id for job in olds if store.get_job(job.id) is not None] == []


def test_full_search_checks_forms_again(tmp_path) -> None:
    job = Job(
        id="ostjob:500",
        source="ostjob",
        source_id="500",
        title="Speditionskaufmann",
        company="Muster AG",
        city="Balgach",
        published="2026-11-01",
        url="https://www.ostjob.ch/job/alt/500",
    )
    pages = {
        job.url: (
            '<form action="/apply" enctype="multipart/form-data">'
            '<input type="text" name="name">'
            '<input type="file" name="cv">'
            "<p>Bewerbung</p></form>"
        )
    }
    pipeline, store, _outlook, _ = _pipeline(
        tmp_path, jobs=[MATCHING], page_fetcher=lambda url: pages.get(url, "")
    )
    store.upsert_job(job, now="2026-10-01T08:00:00+00:00")
    store.update_job(job.id, form_checked=1, has_form=0)

    pipeline.run_search()
    assert store.get_job(job.id)["has_form"] == 0

    pipeline.run_search(full=True)
    assert store.get_job(job.id)["has_form"] == 1


def test_normal_search_checks_every_open_form(tmp_path) -> None:
    # Nach dem Update muessen alle offenen Stellen im naechsten Lauf drankommen,
    # nicht nur 15 je Lauf.
    olds: list[Job] = []
    pages: dict[str, str] = {}
    for number in range(20):
        job = Job(
            id=f"ostjob:8{number:03d}",
            source="ostjob",
            source_id=f"8{number:03d}",
            title="Speditionskaufmann",
            company="Muster AG",
            city="Balgach",
            published=f"2026-10-{number + 1:02d}",
            url=f"https://www.ostjob.ch/job/offen/8{number:03d}",
            contact_email="bewerbung@muster.ch",
            contact_name="Frau Meier",
            street="Bahnhofstrasse 1",
            zip="9436",
        )
        pages[job.url] = (
            '<form action="/apply" enctype="multipart/form-data">'
            '<input type="text" name="name">'
            '<input type="file" name="cv">'
            "<p>Bewerbung</p></form>"
        )
        olds.append(job)
    pipeline, store, _outlook, _ = _pipeline(
        tmp_path, jobs=[MATCHING], page_fetcher=lambda url: pages.get(url, "")
    )
    for job in olds:
        store.upsert_job(job, now="2026-10-01T08:00:00+00:00")

    pipeline.run_search()

    rows = [store.get_job(job.id) for job in olds]
    assert all(row["form_checked"] == 1 for row in rows)
    assert all(row["has_form"] == 1 for row in rows)


def test_expired_advert_leaves_an_application_alone(tmp_path) -> None:
    pipeline, store, _outlook, _ = _pipeline(
        tmp_path, jobs=[], page_fetcher=lambda url: EXPIRED_PAGE
    )
    job = _expired_job()
    store.upsert_job(job, now="2026-11-01T08:00:00+00:00")
    store.add_application(job.id, "spedition", "Betreff", "Text")

    pipeline.complete_job("ostjob:1130000")
    # An der Stelle haengt die Bewerbung; sie bleibt erhalten.
    assert store.get_job("ostjob:1130000") is not None


def test_expired_advert_during_search_is_skipped(tmp_path) -> None:
    job = Job(
        id="ostjob:2",
        source="ostjob",
        source_id="2",
        title="Buchhalter Treuhand",
        company="Muster AG",
        city="Balgach",
        description="Belege und Jahresabschluss",
        keywords=["Buchhaltung"],
        url="https://www.ostjob.ch/job/alt/2",
    )
    pipeline, store, _outlook, _ = _pipeline(
        tmp_path, jobs=[job], page_fetcher=lambda url: EXPIRED_PAGE
    )

    summary = pipeline.run_search()
    assert summary.found == 1
    assert store.get_job("ostjob:2") is None


class ContactAI(FakeAI):
    """KI-Attrappe, die den Kontakt aus dem Seitentext ergaenzt."""

    def __init__(self) -> None:
        self.calls = 0

    def contact_from_page(self, text, portal="", company=""):
        self.calls += 1
        return "sandra.keller@firma.ch", "Frau Keller"


def test_ai_reads_contact_when_local_text_is_unclear(tmp_path) -> None:
    page = "<p>Kontakt: sandra.keller@firma.ch</p>"
    ai = ContactAI()
    pipeline, store, _outlook, _ = _pipeline(
        tmp_path, jobs=[], ai=ai, page_fetcher=lambda url: page
    )
    job = Job(
        id="ostjob:5",
        source="ostjob",
        source_id="5",
        title="Sachbearbeiterin",
        company="Firma AG",
        city="Balgach",
        url="https://www.ostjob.ch/job/x/5",
    )
    store.upsert_job(job, now="2026-11-01T08:00:00+00:00")

    assert pipeline.complete_job("ostjob:5") is True
    row = store.get_job("ostjob:5")
    assert row["contact_email"] == "sandra.keller@firma.ch"
    assert row["contact_name"] == "Frau Keller"
    assert ai.calls == 1


def test_background_check_removes_expired_advert_without_search(tmp_path) -> None:
    job = _expired_job()
    pipeline, store, _outlook, _ = _pipeline(
        tmp_path, jobs=[], page_fetcher=lambda url: EXPIRED_PAGE
    )
    store.upsert_job(job, now="2026-11-01T08:00:00+00:00")

    # Ohne Suchlauf: nur die Ablaufpruefung im Hintergrund.
    assert pipeline.check_expired_jobs(max_age_hours=20) == 1
    assert store.get_job(job.id) is None


def test_background_check_leaves_freshly_checked_adverts_alone(tmp_path) -> None:
    fetched: list[str] = []

    def fetch(url: str) -> str:
        fetched.append(url)
        return "<html><body><p>Die Stelle ist offen.</p></body></html>"

    pipeline, store, _outlook, _ = _pipeline(tmp_path, jobs=[], page_fetcher=fetch)
    job = _expired_job()
    store.upsert_job(job, now="2026-11-01T08:00:00+00:00")

    assert pipeline.check_expired_jobs(max_age_hours=20) == 0
    assert len(fetched) == 1
    assert store.get_job(job.id)["expiry_checked_at"]
    # Innert 20 Stunden kein zweiter Abruf derselben Seite.
    assert pipeline.check_expired_jobs(max_age_hours=20) == 0
    assert len(fetched) == 1


def test_expired_text_is_recognised_across_tags() -> None:
    from autoapplication.core.pipeline import is_expired_page

    page = (
        "<html><body><h2>Das gesuchte Inserat ist <strong>abgelaufen</strong> "
        "oder wurde deaktiviert.</h2></body></html>"
    )
    assert is_expired_page(page) is True


def test_full_search_cleans_up_even_when_the_portal_fails(tmp_path) -> None:
    from autoapplication.core.ostjob import OstjobError

    class FailingOstjob:
        def vacancies(self, query, home=None):
            raise OstjobError("Portal nicht erreichbar")

    job = _expired_job()
    pages = {job.url: EXPIRED_PAGE}
    pipeline, store, _outlook, _ = _pipeline(
        tmp_path, jobs=[], page_fetcher=lambda url: pages.get(url, "")
    )
    pipeline._ostjob = FailingOstjob()
    store.upsert_job(job, now="2026-11-13T08:00:00+00:00")

    summary = pipeline.run_search(full=True)

    assert summary.errors
    # Der Doppelklick raeumt auch ohne Antwort des Portals auf.
    assert store.get_job(job.id) is None


def _fit_pipeline(tmp_path, **settings_values):
    pipeline, store, _outlook, settings = _pipeline(tmp_path)
    for key, value in settings_values.items():
        settings.set(key.replace("__", "."), value)
    return pipeline, store, settings


def test_passend_follows_personal_fit(tmp_path) -> None:
    pipeline, store, _settings = _fit_pipeline(
        tmp_path,
        profile__interessen=["Spedition", "Pflege"],
        profile__faehigkeiten=["Zoll"],
        matching__min_percent=50,
    )

    summary = pipeline.run_search()

    assert summary.matched == 1
    assert store.get_job("ostjob:1")["status"] == "passend"
    assert store.get_job("ostjob:2")["status"] == "ohne_passung"


def test_fit_threshold_decides_between_passend_and_ohne_passung(tmp_path) -> None:
    pipeline, store, settings = _fit_pipeline(
        tmp_path,
        profile__interessen=["Spedition", "Pflege", "Buchhaltung"],
        profile__faehigkeiten=["Zoll"],
        matching__min_percent=60,
    )
    # Trefferquote der Stelle: 50 % (zwei von vier Stichworten).
    pipeline.run_search()
    assert store.get_job("ostjob:1")["status"] == "ohne_passung"

    settings.set("matching.min_percent", 50)
    pipeline.run_search()
    assert store.get_job("ostjob:1")["status"] == "passend"


def test_startup_reclassifies_old_status_by_fit(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    job = Job(
        id="ostjob:9",
        source="ostjob",
        source_id="9",
        title="Augenoptiker",
        company="Optik AG",
        description="Brillen und Sehtests",
    )
    store.upsert_job(job, now="2026-11-01T08:00:00+00:00")
    # Frueher nach der Vorlagenpassung als «passend» abgelegt.
    store.update_job(job.id, status="passend", template_id="allgemein")
    settings = Settings(tmp_path / "einstellungen.json")
    settings.set("profile.interessen", ["Spedition"])
    settings.set("matching.min_percent", 50)

    Pipeline(
        settings,
        store,
        ai_client=FakeAI(),
        templates_file=tmp_path / "vorlagen.json",
    )

    # Kein Interesse in der Anzeige: die Zeile gilt nicht mehr als passend.
    assert store.get_job(job.id)["status"] == "ohne_passung"


def test_startup_promotes_ohne_passung_when_threshold_drops(tmp_path) -> None:
    pipeline, store, settings = _fit_pipeline(
        tmp_path,
        profile__interessen=["Spedition", "Pflege", "Buchhaltung"],
        profile__faehigkeiten=["Zoll"],
        matching__min_percent=60,
    )
    # Trefferquote der Stelle: 50 %, also unter der Schwelle.
    pipeline.run_search()
    assert store.get_job("ostjob:1")["status"] == "ohne_passung"

    # Schwelle senken: beim naechsten Start wird die Zeile wieder passend.
    settings.set("matching.min_percent", 50)
    Pipeline(
        settings,
        store,
        ai_client=FakeAI(),
        templates_file=tmp_path / "vorlagen.json",
    )
    assert store.get_job("ostjob:1")["status"] == "passend"


def test_same_job_on_another_ad_is_recognised(tmp_path) -> None:
    pipeline, store, _outlook, _ = _pipeline(tmp_path)
    pipeline.run_search()
    first = pipeline.create_draft(MATCHING.id)
    stored = store.get_job(MATCHING.id)
    # Dieselbe Stelle, andere Kennung - etwa die Anzeige auf der Firmenseite.
    other = _job(
        "8",
        str(stored["title"]),
        "Disposition, Transport und Zoll",
        ["Spedition"],
    )
    store.upsert_job(other, now="2026-11-19T08:00:00+00:00")
    store.update_job(other.id, status="passend")

    duplicate = pipeline.duplicate_application(other.id)
    assert duplicate is not None and int(duplicate["id"]) == first
    with pytest.raises(DuplicateApplicationError):
        pipeline.create_draft(other.id)

    # Nach der Rueckfrage laesst sich die zweite Bewerbung bewusst anlegen.
    second = pipeline.create_draft(other.id, allow_duplicate=True)
    assert second != first
    assert len(store.list_applications()) == 2


class FailingOutlook(FakeOutlook):
    """Mailkonto, das den Entwurf einmal nicht anlegen kann."""

    def __init__(self) -> None:
        super().__init__()
        self.fail = True

    def create_draft(self, *args, **kwargs):
        if self.fail:
            raise RuntimeError("Mailkonto nicht erreichbar")
        return super().create_draft(*args, **kwargs)


def test_failed_draft_stays_and_can_be_retried(tmp_path) -> None:
    outlook = FailingOutlook()
    pipeline, store, _outlook, _ = _pipeline(tmp_path, outlook=outlook)
    pipeline.run_search()
    pipeline.draft_preview(MATCHING.id)

    with pytest.raises(DraftFailedError):
        pipeline.create_draft(MATCHING.id)
    # Die Bewerbung steht in der Ablage - ohne Entwurf, aber auffindbar.
    applications = store.list_applications()
    assert len(applications) == 1
    assert applications[0]["draft_id"] == ""
    assert store.get_job(MATCHING.id)["status"] == "beworben"

    outlook.fail = False
    assert pipeline.retry_draft(int(applications[0]["id"])) is True
    stored = store.get_application(int(applications[0]["id"]))
    assert stored["draft_id"]
    assert len(store.list_applications()) == 1


class DetailOstjob:
    """Antwort auf den Einzelabruf einer Anzeige."""

    def __init__(self, item: dict) -> None:
        self.item = item
        self.calls: list[str] = []

    def vacancy(self, source_id: str) -> dict:
        self.calls.append(str(source_id))
        return self.item

    def vacancies(self, query, home=None):
        return [], 1


def test_save_manual_address_protects_it_from_internet_data(tmp_path) -> None:
    pipeline, store, _, _ = _pipeline(tmp_path)
    job = _job("90", "Lagermitarbeiter", "Zoll und Lager", ["Spedition"])
    job.street = "Alte Strasse 1"
    job.zip = "9000"
    job.city = "St. Gallen"
    store.upsert_job(job, now="2026-11-18T07:00:00+00:00")

    message = pipeline.save_manual_address(
        "ostjob:90",
        street="Murgtalstrasse 61",
        zip_code="9542",
        city="Münchwilen",
        contact_street="Murgtalstrasse 61",
        contact_zip="9542",
        contact_city="Münchwilen",
    )

    assert "gespeichert" in message
    row = store.get_job("ostjob:90")
    assert (row["street"], row["zip"], row["city"]) == (
        "Murgtalstrasse 61",
        "9542",
        "Münchwilen",
    )
    assert row["contact_street"] == "Murgtalstrasse 61"
    raw = json.loads(row["raw"])
    assert raw["address_manual"] is True
    assert raw["contact_address_manual"] is True

    # Adressabgleich, Kontaktsuche, Register und erneute Suche lassen die
    # manuell gepflegte Adresse stehen.
    stored = store.get_job("ostjob:90")
    stored_raw = json.loads(stored["raw"])
    stored_raw["company"] = {
        "street": "Bahnhofstrasse",
        "houseNumber": "7",
        "zip": "9000",
        "city": "St. Gallen",
    }
    store.update_job("ostjob:90", raw=json.dumps(stored_raw, ensure_ascii=False))
    pipeline._complete_job(Job.from_row(store.get_job("ostjob:90")), retry=True)
    pipeline._complete_address(Job.from_row(store.get_job("ostjob:90")))
    pipeline.settings.set("company.zefix_enabled", True)
    pipeline.settings.set("company.source", "lindas")
    pipeline._lindas = FakeLindas(
        {
            "company": "Muster Logistik AG",
            "uid": "CHE123456789",
            "city": "Balgach",
            "zip": "9436",
            "street": "Hauptstrasse 1",
            "canton": "St. Gallen",
            "status": "",
            "source": "lindas",
        }
    )
    pipeline._register_identity(Job.from_row(store.get_job("ostjob:90")))
    fresh = Job(
        id="ostjob:90",
        source="ostjob",
        source_id="90",
        title="Lagermitarbeiter",
        company="Muster Logistik AG",
        street="Bahnhofstrasse 7",
        zip="9000",
        city="St. Gallen",
    )
    store.upsert_job(fresh, now="2026-11-19T07:00:00+00:00")

    row = store.get_job("ostjob:90")
    assert (row["street"], row["zip"], row["city"]) == (
        "Murgtalstrasse 61",
        "9542",
        "Münchwilen",
    )
    assert (row["contact_street"], row["contact_zip"], row["contact_city"]) == (
        "Murgtalstrasse 61",
        "9542",
        "Münchwilen",
    )


def test_save_manual_address_updates_same_old_address_at_same_company(tmp_path) -> None:
    pipeline, store, _, _ = _pipeline(tmp_path)
    old = ("Alte Strasse 1", "9000", "St. Gallen")
    primary = _job("101", "Lagermitarbeiter", "Zoll und Lager", ["Spedition"])
    primary.street, primary.zip, primary.city = old
    store.upsert_job(primary, now="2026-11-18T07:00:00+00:00")
    twin = _job("102", "Kommissionierer", "Zoll und Lager", ["Spedition"])
    twin.street, twin.zip, twin.city = old
    store.upsert_job(twin, now="2026-11-18T07:00:00+00:00")
    other_address = _job("103", "Chauffeur", "Zoll und Lager", ["Spedition"])
    other_address.street, other_address.zip, other_address.city = (
        "Andere Strasse 9",
        "9000",
        "St. Gallen",
    )
    store.upsert_job(other_address, now="2026-11-18T07:00:00+00:00")
    other_company = _job("104", "Lagermitarbeiter", "Zoll und Lager", ["Spedition"])
    other_company.company = "Andere Firma AG"
    other_company.street, other_company.zip, other_company.city = old
    store.upsert_job(other_company, now="2026-11-18T07:00:00+00:00")
    own_contact = _job("105", "Versandarbeiter", "Zoll und Lager", ["Spedition"])
    own_contact.street, own_contact.zip, own_contact.city = old
    own_contact.contact_street = "Kontaktweg 5"
    own_contact.contact_zip = "9000"
    own_contact.contact_city = "St. Gallen"
    store.upsert_job(own_contact, now="2026-11-18T07:00:00+00:00")

    message = pipeline.save_manual_address(
        "ostjob:101",
        street="Murgtalstrasse 61",
        zip_code="9542",
        city="Münchwilen",
    )

    assert "2 weitere Stellen" in message
    new = ("Murgtalstrasse 61", "9542", "Münchwilen")
    for identifier in ("101", "102", "105"):
        row = store.get_job(f"ostjob:{identifier}")
        assert (row["street"], row["zip"], row["city"]) == new
        raw = json.loads(row["raw"])
        assert raw["address_manual"] is True
        assert raw["address_check"]["reason"] == "Manuell geprüft und eingetragen."
    twin_row = store.get_job("ostjob:102")
    assert (
        twin_row["contact_street"],
        twin_row["contact_zip"],
        twin_row["contact_city"],
    ) == new
    assert json.loads(twin_row["raw"])["contact_address_manual"] is True
    # Eine eigene Kontaktadresse bleibt erhalten.
    own_row = store.get_job("ostjob:105")
    assert (
        own_row["contact_street"],
        own_row["contact_zip"],
        own_row["contact_city"],
    ) == ("Kontaktweg 5", "9000", "St. Gallen")
    assert not json.loads(own_row["raw"]).get("contact_address_manual")
    # Andere Adresse oder andere Firma bleiben unveraendert.
    assert store.get_job("ostjob:103")["street"] == "Andere Strasse 9"
    assert json.loads(store.get_job("ostjob:103")["raw"]).get("address_manual") is None
    assert store.get_job("ostjob:104")["street"] == "Alte Strasse 1"


def test_refresh_job_keeps_a_manual_address(tmp_path) -> None:
    pipeline, store, _, _ = _pipeline(tmp_path)
    old = _job("91", "Alter Titel", "Alte Beschreibung", ["Spedition"])
    store.upsert_job(old, now="2026-11-18T07:00:00+00:00")
    pipeline.save_manual_address(
        "ostjob:91",
        street="Murgtalstrasse 61",
        zip_code="9542",
        city="Münchwilen",
    )
    pipeline._ostjob = DetailOstjob(
        {
            "id": 91,
            "title": "Neuer Titel",
            "workplace_zip": "9000",
            "workplace_city": "St. Gallen",
            "company": {
                "name": "Neue Firma AG",
                "street": "Bahnhofstrasse",
                "house_number": "7",
            },
            "activity": "<p>Neue Beschreibung</p>",
        }
    )

    pipeline.refresh_job("ostjob:91")

    row = store.get_job("ostjob:91")
    assert row["title"] == "Neuer Titel"
    assert (row["street"], row["zip"], row["city"]) == (
        "Murgtalstrasse 61",
        "9542",
        "Münchwilen",
    )
    raw = json.loads(row["raw"])
    assert raw["address_manual"] is True
    assert raw["address_check"]["reason"] == "Manuell geprüft und eingetragen."


def test_address_candidates_list_found_sources(tmp_path) -> None:
    pipeline, store, _, _ = _pipeline(tmp_path)
    job = _job("92", "Lagermitarbeiter", "Zoll und Lager", ["Spedition"])
    job.street = "Murgtalstrasse 61"
    job.zip = "9542"
    job.city = "Münchwilen"
    job.raw = {
        "company": {
            "street": "Pumpwerkstrasse",
            "houseNumber": "4",
            "zip": "8370",
            "city": "Sirnach",
        },
        "workplaceZip": "9542",
        "register": {
            "source": "lindas",
            "address": {
                "street": "Hauptstrasse 1",
                "zip": "9436",
                "city": "Balgach",
            },
        },
        "address_check": {
            "notes": ["Telefonbuch nennt: Bahnhofstrasse 2, 9542 Münchwilen"],
        },
    }
    store.upsert_job(job, now="2026-11-18T07:00:00+00:00")

    entries = pipeline.address_candidates("ostjob:92")
    labels = [entry["label"] for entry in entries]

    assert labels == [
        "Gespeichert (Arbeitsadresse)",
        "Anzeige (Firmensitz)",
        "Anzeige (Arbeitsort)",
        "Handelsregister (LINDAS)",
        "Telefonbuch",
    ]
    assert entries[0]["street"] == "Murgtalstrasse 61"
    assert entries[1]["street"] == "Pumpwerkstrasse 4"
    assert entries[2]["zip"] == "9542"
    assert entries[4] == {
        "label": "Telefonbuch",
        "street": "Bahnhofstrasse 2",
        "zip": "9542",
        "city": "Münchwilen",
    }


def test_refresh_job_replaces_the_stored_fields(tmp_path) -> None:
    pipeline, store, _, _ = _pipeline(tmp_path)
    old = _job("7", "Alter Titel", "Alte Beschreibung", ["Spedition"])
    old.contact_email = "alt@muster.ch"
    old.contact_name = "Herr Alt"
    store.upsert_job(old, now="2026-11-18T07:00:00+00:00")
    detail = {
        "id": 7,
        "title": "Neuer Titel",
        "workplace_zip": "9000",
        "workplace_city": "St. Gallen",
        "company": {"name": "Neue Firma AG", "street": "Bahnhofstrasse", "house_number": "7"},
        "activity": "<p>Neue Beschreibung mit Zoll</p>",
        "contact": "Herr Neu<br />neu@firma.ch",
        "type_value_min": 80,
        "type_value_max": 100,
        "date_first_published": "2026-12-01",
    }
    client = DetailOstjob(detail)
    pipeline._ostjob = client

    result = pipeline.refresh_job("ostjob:7")

    assert client.calls == ["7"]
    row = store.get_job("ostjob:7")
    assert row["title"] == "Neuer Titel"
    assert row["company"] == "Neue Firma AG"
    assert row["city"] == "St. Gallen"
    assert row["zip"] == "9000"
    assert row["street"] == "Bahnhofstrasse 7"
    assert row["workload"] == "80-100 %"
    assert row["published"] == "2026-12-01"
    assert "Neue Beschreibung mit Zoll" in row["description"]
    assert row["contact_email"] == "neu@firma.ch"
    assert row["contact_name"] == "Herr Neu"
    assert row["status"] in {"passend", "ohne_passung"}
    assert "Neuer Titel" in result.message
    assert not result.contact.unsure


class FakeLindas:
    """Antwort des offenen Firmenregisters fuer den Abgleich."""

    def __init__(self, data=None, error=None) -> None:
        self.data = data or {}
        self.error = error
        self.calls: list[tuple[str, str]] = []

    def lookup(self, company: str, city: str = ""):
        self.calls.append((company, city))
        if self.error is not None:
            raise self.error
        return self.data


def test_register_identity_fills_address_when_the_zip_matches(tmp_path) -> None:
    pipeline, store, _, _ = _pipeline(tmp_path)
    pipeline.settings.set("company.zefix_enabled", True)
    pipeline.settings.set("company.source", "lindas")
    job = _job("9", "Speditionskaufmann", "Disposition", ["Spedition"])
    job.city = ""
    job.zip = "9436"
    job.street = ""
    job.canton = ""
    store.upsert_job(job, now="2026-11-18T07:00:00+00:00")
    pipeline._lindas = FakeLindas(
        {
            "company": "Muster Logistik AG",
            "uid": "CHE123456789",
            "city": "Balgach",
            "zip": "9436",
            "street": "Hauptstrasse 1",
            "canton": "St. Gallen",
            "status": "",
            "source": "lindas",
        }
    )

    pipeline._register_identity(job)

    row = store.get_job("ostjob:9")
    assert row["company"] == "Muster Logistik AG"
    assert row["zip"] == "9436"
    assert row["street"] == "Hauptstrasse 1"
    assert row["city"] == "Balgach"
    # Gespeichert wird nur das Kürzel, auch wenn das Register den Namen nennt.
    assert row["canton"] == "SG"
    assert "CHE123456789" in row["raw"]
    assert "lindas" in row["raw"]
    info = json.loads(row["raw"])["register"]
    assert info["matched"] is True
    assert info["added"] == ["city", "street", "canton"]


def test_register_identity_keeps_the_zip_without_the_seat(tmp_path) -> None:
    """Die PLZ des Inserats bleibt; der Registersitz kommt nicht dazu."""
    pipeline, store, _, _ = _pipeline(tmp_path)
    pipeline.settings.set("company.zefix_enabled", True)
    pipeline.settings.set("company.source", "lindas")
    job = _job("12", "Chauffeur", "Transport und Zoll", ["Transport"])
    job.city = ""
    job.zip = "3123"
    job.street = ""
    job.canton = ""
    store.upsert_job(job, now="2026-11-18T07:00:00+00:00")
    pipeline._lindas = FakeLindas(
        {
            "company": "Muster Logistik AG",
            "uid": "CHE123456789",
            "city": "Mels",
            "zip": "8887",
            "street": "Hauptstrasse 1",
            "canton": "St. Gallen",
            "status": "",
            "source": "lindas",
        }
    )

    pipeline._register_identity(job)

    row = store.get_job("ostjob:12")
    assert row["zip"] == "3123"
    assert row["city"] == ""
    assert row["street"] == ""
    # Der Kanton folgt der PLZ des Inserats (3123 Belp), nicht dem Register.
    assert row["canton"] == "BE"
    info = json.loads(row["raw"])["register"]
    assert info["matched"] is False
    assert info["added"] == []
    assert info["address"]["zip"] == "8887"
    assert info["address"]["street"] == "Hauptstrasse 1"


def test_register_identity_keeps_the_advertised_place(tmp_path) -> None:
    """Ohne passende PLZ kommt die Register-Adresse nicht in die Liste."""
    pipeline, store, _, _ = _pipeline(tmp_path)
    pipeline.settings.set("company.zefix_enabled", True)
    pipeline.settings.set("company.source", "lindas")
    job = _job("13", "Logistiker", "Disposition", ["Logistik"])
    job.city = "Vilters-Wang"
    job.zip = ""
    store.upsert_job(job, now="2026-11-18T07:00:00+00:00")
    pipeline._lindas = FakeLindas(
        {
            "company": "Muster Logistik AG",
            "uid": "CHE123456789",
            "city": "St. Gallen",
            "zip": "9000",
            "street": "",
            "canton": "St. Gallen",
            "status": "",
            "source": "lindas",
        }
    )

    pipeline._register_identity(job)

    row = store.get_job("ostjob:13")
    assert row["city"] == "Vilters-Wang"
    assert row["zip"] == ""
    assert json.loads(row["raw"])["register"]["matched"] is False


def test_register_identity_fills_city_for_the_same_zip(tmp_path) -> None:
    """Passen PLZ und Sitz zusammen, wird der fehlende Ort ergänzt."""
    pipeline, store, _, _ = _pipeline(tmp_path)
    pipeline.settings.set("company.zefix_enabled", True)
    pipeline.settings.set("company.source", "lindas")
    job = _job("14", "Kommissionierer", "Lager", ["Lager"])
    job.city = ""
    job.zip = "9436"
    store.upsert_job(job, now="2026-11-18T07:00:00+00:00")
    pipeline._lindas = FakeLindas(
        {
            "company": "Muster Logistik AG",
            "uid": "CHE123456789",
            "city": "Balgach",
            "zip": "9436",
            "street": "",
            "canton": "",
            "status": "",
            "source": "lindas",
        }
    )

    pipeline._register_identity(job)

    row = store.get_job("ostjob:14")
    assert row["city"] == "Balgach"
    assert row["zip"] == "9436"
    assert json.loads(row["raw"])["register"]["added"] == ["city"]


@pytest.mark.parametrize(
    ("title", "gender", "expected"),
    [
        ("Exportleiter/in Seefracht 100%", "m", "Exportleiter Seefracht"),
        ("Exportleiter/in Seefracht 100%", "f", "Exportleiterin Seefracht"),
        # Ohne Einstellung «Geschlecht» gilt die männliche Form.
        ("Exportleiter/in Seefracht 100%", "", "Exportleiter Seefracht"),
        ("Verkäuferin/Verkäufer 80-100%", "f", "Verkäuferin"),
        ("Verkäuferin/Verkäufer 80-100%", "m", "Verkäufer"),
        ("Projektleiter:in (m/w/d)", "f", "Projektleiterin"),
        ("Projektleiter:in (m/w/d)", "m", "Projektleiter"),
        # Jede Genderschreibweise: Schrägstrich, Stern, Doppelpunkt, «(in)».
        ("Disponent/in", "m", "Disponent"),
        ("Disponent/in", "f", "Disponentin"),
        ("Disponent /in", "m", "Disponent"),
        ("Disponent /in", "f", "Disponentin"),
        ("Disponent*in", "m", "Disponent"),
        ("Disponent:in", "f", "Disponentin"),
        ("Disponent/-in", "m", "Disponent"),
        ("Disponent (in)", "f", "Disponentin"),
        # Binnenmajuskel ohne Trennzeichen.
        ("DisponentIn", "m", "Disponent"),
        ("DisponentIn", "f", "Disponentin"),
        ("DisponentIn", "", "Disponent"),
        ("DisponentInnen", "f", "Disponentin"),
        ("LogistikerIn 100%", "m", "Logistiker"),
        ("SachbearbeiterIn", "f", "Sachbearbeiterin"),
        # Kein Personenwort: bleibt stehen.
        ("Berlin", "f", "Berlin"),
        ("Sachbearbeiter/-in 80%", "f", "Sachbearbeiterin"),
        # Echte Titel: keine falsche Personenbezeichnung erzeugen.
        ("Verkaufsberater/in", "f", "Verkaufsberaterin"),
        ("Kaufmann/-frau", "m", "Kaufmann"),
        ("Kaufmann/-frau", "f", "Kauffrau"),
        ("Kauffrau/-mann 100%", "m", "Kaufmann"),
        ("Fachperson Gesundheit", "m", "Fachperson Gesundheit"),
        ("Fachperson Gesundheit", "f", "Fachperson Gesundheit"),
        # Nur die Fachrichtung im Titel: daraus wird die Person. Mit Zusatz
        # steht «Mitarbeiter im …».
        ("Verkauf Bahnspedition 100%", "m", "Mitarbeiter im Verkauf Bahnspedition"),
        (
            "Verkauf Bahnspedition 100%",
            "f",
            "Mitarbeiterin im Verkauf Bahnspedition",
        ),
        ("Verkauf Bahnspedition 100%", "", "Mitarbeiter im Verkauf Bahnspedition"),
        ("Logistik 100%", "f", "Logistikerin"),
        ("Logistik Bahnspedition", "m", "Mitarbeiter in der Logistik Bahnspedition"),
        # Die Person steht schon da, die Fachrichtung folgt.
        (
            "Mitarbeiter Technischer Einkauf & Disposition",
            "m",
            "Mitarbeiter im technischen Einkauf & Disposition",
        ),
        (
            "Mitarbeiter Technischer Einkauf & Disposition",
            "f",
            "Mitarbeiterin im technischen Einkauf & Disposition",
        ),
        (
            "Mitarbeiter Technischer Einkauf & Disposition",
            "",
            "Mitarbeiter im technischen Einkauf & Disposition",
        ),
        ("Mitarbeiter Einkauf", "f", "Mitarbeiterin im Einkauf"),
        ("Mitarbeiter Buchhaltung", "m", "Mitarbeiter in der Buchhaltung"),
        (
            "Mitarbeiter Technische Produktion",
            "m",
            "Mitarbeiter in der technischen Produktion",
        ),
        (
            "Mitarbeiterin Technischer Einkauf",
            "f",
            "Mitarbeiterin im technischen Einkauf",
        ),
        ("Mitarbeiterin Verkauf", "f", "Mitarbeiterin im Verkauf"),
        ("Mitarbeiterin Verkauf", "m", "Mitarbeiter im Verkauf"),
        ("Mitarbeiter Lager & Versand", "m", "Mitarbeiter im Lager & Versand"),
        ("Mitarbeiter Technisches Lager", "f", "Mitarbeiterin im technischen Lager"),
        (
            "Mitarbeiter Technischer Einkauf & Disposition (m/w/d) 80%",
            "f",
            "Mitarbeiterin im technischen Einkauf & Disposition",
        ),
        # Umlaute und Genderschreibweisen.
        ("Einkauf 80-100%", "m", "Einkäufer"),
        ("Einkauf 80-100%", "f", "Einkäuferin"),
        ("Einkäufer/in 80%", "f", "Einkäuferin"),
        ("VerkäuferIn 60%", "m", "Verkäufer"),
        ("VerkäuferIn 60%", "f", "Verkäuferin"),
        ("Verkauf", "f", "Verkäuferin"),
        # Die Beispiele aus dem Betrieb, mit Leerzeichen vor «/in».
        ("Disponent /in Geothermie", "m", "Disponent Geothermie"),
        ("Disponent /in Geothermie", "f", "Disponentin Geothermie"),
        ("Disponent /in Geothermie", "", "Disponent Geothermie"),
        ("Disponent*in Geothermie", "f", "Disponentin Geothermie"),
        ("Disponent:in Geothermie", "m", "Disponent Geothermie"),
        ("DisponentIn Geothermie", "f", "Disponentin Geothermie"),
        ("Logistik 100%", "m", "Logistiker"),
        # Der Titel nennt die Person selbst: bleibt stehen.
        ("Verkaufsleiter/in 100%", "f", "Verkaufsleiterin"),
        ("Verkauf Sachbearbeiter 80%", "f", "Verkauf Sachbearbeiter"),
        ("Verkauf Sachbearbeiter 80%", "", "Verkauf Sachbearbeiter"),
        # Gendermarken und Pensum fallen ganz weg.
        ("Sachbearbeiter Einkauf (m/w/d) 80-100%", "m", "Sachbearbeiter Einkauf"),
        ("Speditionskaufmann (alle)", "f", "Speditionskaufmann"),
        ("Logistiker (all genders) 100 %", "m", "Logistiker"),
        ("Lagermitarbeiter (a) 60%", "f", "Lagermitarbeiter"),
        ("Verkäuferin/Verkäufer (m/w/d), 60-80 %", "f", "Verkäuferin"),
        ("Köchin / Koch (w/m/d)", "m", "Koch"),
        ("Köchin / Koch (w/m/d)", "f", "Köchin"),
        ("Koch / Köchin", "m", "Koch"),
        ("Koch / Köchin", "f", "Köchin"),
    ],
)
def test_salutation_title_shortens_for_mail_and_letter(
    title: str, gender: str, expected: str
) -> None:
    assert salutation_title(title, gender) == expected


def test_mail_uses_the_short_title_in_the_chosen_gender(tmp_path) -> None:
    from autoapplication.core.templates import load_defaults

    pipeline, _store, _outlook, settings = _pipeline(tmp_path)
    settings.set("profile.geschlecht", "f")
    job = _job(
        "31",
        "Exportleiter/in Seefracht 100%",
        "Export, Zoll und Seefracht",
        ["Spedition"],
    )
    digest = JobDigest(
        title=job.title, description=job.description, contact_name="Herr Muster"
    )

    _subject, body, letter = pipeline._write_mail(
        load_defaults()[0], job, digest, attachments=[], day=date(2026, 12, 8)
    )

    assert "Exportleiterin Seefracht" in body
    assert "Exportleiterin Seefracht" in letter
    assert "100%" not in body


def test_salary_sentence_follows_the_g_column(tmp_path) -> None:
    from autoapplication.core.templates import load_defaults

    pipeline, _store, _outlook, settings = _pipeline(tmp_path)
    settings.set("profile.geschlecht", "f")
    # Die Beschreibung fragt nicht nach dem Lohn; nur der Titel nennt die
    # Gehaltsvorstellung. Die Spalte «G» steht trotzdem.
    job = _job("32", "Disponent/in mit Gehaltsvorstellung", "Disposition", ["Spedition"])
    digest = JobDigest(title=job.title, description=job.description, contact_name="")

    _subject, _body, letter = pipeline._write_mail(
        load_defaults()[0], job, digest, attachments=[], day=date(2026, 12, 8)
    )

    assert "Meine Lohnvorstellung liegt bei CHF" in letter


def test_salary_sentence_follows_the_sentence_in_the_ad(tmp_path) -> None:
    from autoapplication.core.templates import load_defaults

    pipeline, _store, _outlook, settings = _pipeline(tmp_path)
    settings.set("profile.geschlecht", "m")
    template = load_defaults()[0]

    # Ohne Frage im Text bleibt der Satz weg, genau wie das «G» in der
    # Stellenliste.
    plain = _job("33", "Disponent/in", "Disposition und Zoll", ["Spedition"])
    digest = JobDigest(title=plain.title, description=plain.description, contact_name="")
    _subject, _body, letter = pipeline._write_mail(
        template, plain, digest, attachments=[], day=date(2026, 12, 8)
    )
    assert "Meine Lohnvorstellung liegt bei CHF" not in letter

    # Der Satz steht in der Anzeige: Der Satz steht im Brief.
    asked = _job("34", "Disponent/in", "Bitte mit Gehaltsvorstellung.", ["Spedition"])
    digest = JobDigest(title=asked.title, description=asked.description, contact_name="")
    _subject, _body, letter = pipeline._write_mail(
        template, asked, digest, attachments=[], day=date(2026, 12, 8)
    )
    assert "Meine Lohnvorstellung liegt bei CHF" in letter


def test_looks_like_broker_recognises_placement_firms() -> None:
    assert looks_like_broker("Adecco Switzerland AG")
    assert looks_like_broker("Muster Personalverleih AG")
    assert looks_like_broker("Rockstar Recruiting AG")
    assert looks_like_broker("Halter Personal Consulting GmbH")
    assert not looks_like_broker("Muster Logistik AG")
    assert not looks_like_broker("Personal Restaurants AG")


def test_new_broker_candidates_lists_unknown_brokers_only(tmp_path) -> None:
    pipeline, store, _, _ = _pipeline(tmp_path)
    pipeline.settings.set("search.job_brokers", ["Randstad"])
    for identifier, company, stamp in (
        ("21", "Adecco Personal AG", "2026-12-08T07:00:00+00:00"),
        ("22", "Randstad Schweiz AG", "2026-12-08T07:00:00+00:00"),
        ("23", "Muster Logistik AG", "2026-12-08T07:00:00+00:00"),
        ("24", "Rockstar Recruiting AG", "2026-11-01T07:00:00+00:00"),
    ):
        job = _job(identifier, "Disponent", "Disposition", ["Spedition"])
        job.company = company
        store.upsert_job(job, now=stamp)

    found = pipeline.new_broker_candidates("2026-12-01T00:00:00+00:00")

    # Nur die neue, unbekannte Vermittlerfirma aus dem letzten Lauf.
    assert found == ["Adecco Personal AG"]


def test_refresh_job_keeps_the_register_result(tmp_path) -> None:
    pipeline, store, _, _ = _pipeline(tmp_path)
    old = _job("7", "Alter Titel", "Alte Beschreibung", ["Spedition"])
    old.raw["register"] = {
        "uid": "CHE105801551",
        "legal_seat": "Kriens",
        "canton": "Luzern",
        "status": "",
        "source": "lindas",
        "added": ["street", "canton"],
    }
    store.upsert_job(old, now="2026-11-18T07:00:00+00:00")
    detail = {
        "id": 7,
        "title": "Neuer Titel",
        "workplace_zip": "9000",
        "workplace_city": "St. Gallen",
        "company": {"name": "Muster Logistik AG"},
        "activity": "<p>Neue Beschreibung</p>",
    }
    pipeline._ostjob = DetailOstjob(detail)

    pipeline.refresh_job("ostjob:7")

    info = json.loads(store.get_job("ostjob:7")["raw"])["register"]
    assert info["uid"] == "CHE105801551"
    assert info["added"] == ["street", "canton"]


def test_register_identity_reports_a_broken_register_once(tmp_path) -> None:
    from autoapplication.core import register

    pipeline, store, _, _ = _pipeline(tmp_path)
    pipeline.settings.set("company.zefix_enabled", True)
    pipeline.settings.set("company.source", "lindas")
    job = _job("10", "Speditionskaufmann", "Disposition", ["Spedition"])
    store.upsert_job(job, now="2026-11-18T07:00:00+00:00")
    fake = FakeLindas(error=register.RegisterError("LINDAS ist nicht erreichbar"))
    pipeline._lindas = fake

    pipeline._register_identity(job)
    pipeline._register_identity(job)

    assert len(fake.calls) == 1
    hints = [
        event
        for event in store.events()
        if event["kind"] == "hinweis" and "Firmenabgleich" in event["message"]
    ]
    assert len(hints) == 1
    assert "nicht erreichbar" in hints[0]["message"]


class DetailJobscout:
    """Antwort eines JobScout24-Clients fuer den Neuabruf."""

    def __init__(self, html: str) -> None:
        self.html = html
        self.calls: list[str] = []

    def detail_page(self, source_id: str) -> str:
        self.calls.append(source_id)
        return self.html


def test_refresh_job_reads_a_jobscout24_ad(tmp_path) -> None:
    pipeline, store, _, _ = _pipeline(tmp_path)
    old = _job("11111111-1111-1111-1111-111111111111", "Alter Titel", "Alt", ["Spedition"])
    old.source = "jobscout24"
    old.id = f"jobscout24:{old.source_id}"
    store.upsert_job(old, now="2026-11-18T07:00:00+00:00")
    html = """<script type="application/ld+json">
    {"@type": "JobPosting", "title": "Neuer Titel", "description": "Neue Beschreibung mit Zoll",
     "datePosted": "2026-12-01", "workHours": "80-100%",
     "hiringOrganization": {"name": "Neue Firma AG"},
     "jobLocation": {"address": {"addressLocality": "St. Gallen", "postalCode": "9000",
       "streetAddress": "Bahnhofstrasse 7"}},
     "identifier": {"value": "11111111-1111-1111-1111-111111111111"}}
    </script>"""
    client = DetailJobscout(html)
    pipeline._jsc = client

    result = pipeline.refresh_job(f"jobscout24:{old.source_id}")

    assert client.calls == [old.source_id]
    row = store.get_job(f"jobscout24:{old.source_id}")
    assert row["title"] == "Neuer Titel"
    assert row["company"] == "Neue Firma AG"
    assert row["zip"] == "9000"
    assert row["workload"] == "80-100 %"
    assert "Neue Beschreibung mit Zoll" in row["description"]
    assert row["source"] == "jobscout24"
    assert "Neuer Titel" in result.message


def test_a_cancelled_search_stops_at_the_next_step(tmp_path) -> None:
    # «Abbrechen» im Statusfenster: der Lauf endet beim naechsten Schritt und
    # schreibt keine halben Funde in die Ablage.
    pipeline, store, _, _ = _pipeline(tmp_path)
    messages: list[str] = []

    def report(message: str) -> None:
        messages.append(message)
        pipeline.cancel_search()

    pipeline.progress = report
    summary = pipeline.run_search()

    assert summary.cancelled is True
    assert "Abgebrochen" in summary.as_text()
    assert store.list_jobs() == []
    assert messages and "suchen" in messages[0]


def test_search_run_shares_the_loaded_pages_with_the_sources(tmp_path) -> None:
    # Der Suchlauf bekommt die Anzeigeseiten der Quelle in denselben
    # Zwischenspeicher, den Adress- und Formularpruefung lesen.
    pipeline, _store, _, _ = _pipeline(tmp_path)
    seen: dict = {}

    def fake_search(settings, **kwargs):
        seen.update(kwargs)
        return [], [], []

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr("autoapplication.core.pipeline.search_all", fake_search)
    try:
        pipeline.run_search()
    finally:
        monkeypatch.undo()
    assert seen["pages"] is pipeline._page_texts


def test_refresh_job_marks_the_form_from_the_loaded_page(tmp_path) -> None:
    # Die Detailseite ist schon geladen: sie ist auch der Text fuer die
    # Formularpruefung. Ein zweiter Abruf derselben Adresse entfaellt.
    fetched: list[str] = []

    def fetch(url: str) -> str:
        # Ein zweiter Abruf kaeme als «abgelaufen» zurueck - die Zeile
        # verschwaende dann, obwohl die Anzeige offen ist.
        fetched.append(url)
        return EXPIRED_PAGE

    pipeline, store, _, _ = _pipeline(tmp_path, page_fetcher=fetch)
    old = _job(
        "33333333-3333-3333-3333-333333333333",
        "Alter Titel",
        "Alt",
        ["Spedition"],
    )
    old.source = "jobscout24"
    old.id = f"jobscout24:{old.source_id}"
    store.upsert_job(old, now="2026-11-18T07:00:00+00:00")
    html = """<script type="application/ld+json">
    {"@type": "JobPosting", "title": "Solution Engineer",
     "description": "Neue Beschreibung mit Zoll", "datePosted": "2026-12-01",
     "hiringOrganization": {"name": "Neue Firma AG"},
     "jobLocation": {"address": {"addressLocality": "St. Gallen",
       "postalCode": "9000", "streetAddress": "Bahnhofstrasse 7"}},
     "identifier": {"value": "33333333-3333-3333-3333-333333333333"}}
    </script>
    <button type="button" data-testid="external-apply-login">Bewerben</button>"""
    pipeline._jsc = DetailJobscout(html)

    pipeline.refresh_job(f"jobscout24:{old.source_id}")

    row = store.get_job(f"jobscout24:{old.source_id}")
    assert row is not None
    assert fetched == []
    assert row["has_form"] == 1
    assert row["form_checked"] == 1


def test_refresh_job_cleans_the_address_of_this_job(tmp_path) -> None:
    # Nach «Daten neu aus dem Internet holen» läuft die Adressbereinigung
    # für genau diese eine Stelle.
    pipeline, store, _, _ = _pipeline(tmp_path)
    old = _job("7", "Alter Titel", "Alte Beschreibung", ["Spedition"])
    store.upsert_job(old, now="2026-11-18T07:00:00+00:00")
    pipeline._ostjob = DetailOstjob(
        {
            "id": 7,
            "title": "Neuer Titel",
            "company": {"name": "Neue Firma AG"},
            "workplace_city": "St. Gallen",
            "activity": "<p>Neue Beschreibung</p>",
        }
    )
    seen: list[str] = []
    original = pipeline._complete_address

    def spy(job):
        seen.append(job.id)
        return original(job)

    pipeline._complete_address = spy
    pipeline.refresh_job("ostjob:7")

    assert seen == ["ostjob:7"]


def test_refresh_job_reads_name_and_email_from_the_page(tmp_path) -> None:
    # Die Antwort nennt keinen Kontakt: Name und Adresse stehen auf der
    # Stellenseite.
    page = (
        "<p>Für Fragen zur Stelle: Frau Andrea Meier, "
        "andrea.meier@neue-firma.ch</p>"
    )
    pipeline, store, _, _ = _pipeline(tmp_path, page_fetcher=lambda url: page)
    old = _job("7", "Alter Titel", "Alte Beschreibung", ["Spedition"])
    old.contact_email = ""
    old.contact_name = ""
    store.upsert_job(old, now="2026-11-18T07:00:00+00:00")
    pipeline._ostjob = DetailOstjob(
        {
            "id": 7,
            "title": "Neuer Titel",
            "company": {"name": "Neue Firma AG"},
            "activity": "<p>Neue Beschreibung</p>",
        }
    )

    result = pipeline.refresh_job("ostjob:7")

    row = store.get_job("ostjob:7")
    assert row["contact_email"] == "andrea.meier@neue-firma.ch"
    assert "Meier" in row["contact_name"]
    assert not result.contact.unsure


def test_refresh_job_reads_a_name_without_title(tmp_path) -> None:
    # Die Anzeige nennt «Daniel Grob» ohne «Herr»; der Nachname steht direkt
    # daneben, also gilt er als Ansprechperson.
    page = (
        "<p>Daniel Grob und das HR-Team. Bei Fragen zur Stellenanzeige gibt "
        "dir das HR-Team gerne Auskunft: T +41 71 727 05 05.</p>"
    )
    pipeline, store, _, _ = _pipeline(tmp_path, page_fetcher=lambda url: page)
    old = _job("7", "Alter Titel", "Alte Beschreibung", ["Spedition"])
    old.contact_email = ""
    old.contact_name = ""
    store.upsert_job(old, now="2026-11-18T07:00:00+00:00")
    pipeline._ostjob = DetailOstjob(
        {
            "id": 7,
            "title": "Neuer Titel",
            "company": {"name": "Neue Firma AG"},
            "activity": "<p>Neue Beschreibung</p>",
        }
    )

    pipeline.refresh_job("ostjob:7")

    assert store.get_job("ostjob:7")["contact_name"] == "Herr Grob"


def test_refresh_job_offers_two_contacts_without_replacing(tmp_path) -> None:
    # Portal und Stellenseite nennen verschiedene Adressen: nichts wird
    # ersetzt, die Moeglichkeiten stehen im Ergebnis.
    page = (
        "<p>Bewerbungen an bewerbung@neue-firma.ch</p>"
        "<p>Kontakt: Frau Meier, meier@neue-firma.ch</p>"
    )
    pipeline, store, _, _ = _pipeline(tmp_path, page_fetcher=lambda url: page)
    old = _job("7", "Alter Titel", "Alte Beschreibung", ["Spedition"])
    old.contact_email = "alt@muster.ch"
    old.contact_name = "Herr Alt"
    store.upsert_job(old, now="2026-11-18T07:00:00+00:00")
    pipeline._ostjob = DetailOstjob(
        {
            "id": 7,
            "title": "Neuer Titel",
            "company": {"name": "Neue Firma AG"},
            "activity": "<p>Neue Beschreibung</p>",
            "contact": "Herr Neu<br />neu@firma.ch",
        }
    )

    result = pipeline.refresh_job("ostjob:7")

    assert result.contact.unsure
    assert {item.value for item in result.contact.emails} >= {
        "neu@firma.ch",
        "bewerbung@neue-firma.ch",
    }
    assert result.stored_email == "alt@muster.ch"
    row = store.get_job("ostjob:7")
    assert row["contact_email"] == "alt@muster.ch"
    assert row["contact_name"] == "Herr Alt"

    message = pipeline.apply_contact("ostjob:7", "bewerbung@neue-firma.ch", "Frau Meier")

    row = store.get_job("ostjob:7")
    assert row["contact_email"] == "bewerbung@neue-firma.ch"
    assert row["contact_name"] == "Frau Meier"
    assert "bewerbung@neue-firma.ch" in message


def test_apply_contact_cleans_the_address(tmp_path) -> None:
    pipeline, store, _, _ = _pipeline(tmp_path)
    store.upsert_job(_job("7", "Titel", "Text", ["Spedition"]))

    pipeline.apply_contact("ostjob:7", "mailto: personal@firma.ch", "")

    row = store.get_job("ostjob:7")
    assert row["contact_email"] == "personal@firma.ch"
    assert row["contact_name"] == ""


def test_company_website_flows_into_the_letter(tmp_path) -> None:
    calls: dict[str, str] = {}

    class ResearchAI(WritingAI):
        def available(self) -> bool:
            return True

        def write_application(
            self,
            template,
            profile,
            job,
            digest=None,
            attachments="",
            company_info="",
            template_text="",
        ):
            calls["mail"] = company_info
            calls["mail_template"] = template_text
            return (
                "Bewerbung als Speditionskaufmann",
                "Sehr geehrte Damen und Herren,\n\n" + "Ich disponiere gerne. " * 8,
            )

        def cover_letter(
        self, profile, job, digest=None, company_info="", template_text=""
    ):
            calls["letter"] = company_info
            return "Sehr geehrte Damen und Herren,\n\n" + "Anschreiben zur Stelle. " * 12

    pages = {
        "https://muster-logistik.ch/": (
            "<html><head><title>Muster Logistik AG</title></head><body>"
            "Wir lagern Zollware und disponieren Transporte.</body></html>"
        )
    }
    pipeline, store, outlook, _ = _pipeline(
        tmp_path, ai=ResearchAI(), company_fetcher=lambda url: pages.get(url, "")
    )
    pipeline.run_search()
    pipeline.prepare_application(MATCHING.id)

    # Die Firmenwebsite geht ins Anschreiben, nicht in die kurze Mail.
    assert "Zollware" in calls["letter"]
    assert "Zollware" not in calls["mail"]
    # Die Mail bekommt die Vorlage gerendert, nicht mit Platzhaltern.
    assert "Ihre Ausschreibung als Speditionskaufmann" in calls["mail_template"]
    assert "Muster Logistik AG" in calls["mail_template"]
    assert "{titel}" not in calls["mail_template"]
    assert "{firma}" not in calls["mail_template"]
    assert outlook.drafts
    # Die gelesene Seite ist sichtbar (Vorschau) und steht im Protokoll.
    assert pipeline._company_sources[MATCHING.id] == "https://muster-logistik.ch/"
    preview = pipeline.draft_preview(MATCHING.id)
    assert preview["company_source"] == "https://muster-logistik.ch/"


def test_company_website_is_read_once_for_the_same_firm(tmp_path) -> None:
    seen: list[str] = []

    class ResearchAI(WritingAI):
        def available(self) -> bool:
            return True

    def fetcher(url: str) -> str:
        seen.append(url)
        return (
            "<html><head><title>Muster Logistik AG</title></head>"
            "<body>Wir lagern Zollware.</body></html>"
        )

    pipeline, _, _, _ = _pipeline(
        tmp_path, ai=ResearchAI(), company_fetcher=fetcher
    )
    pipeline.run_search()
    first = pipeline._company_research(MATCHING)
    second = pipeline._company_research(UNRELATED)
    assert "Zollware" in first and first == second
    # Beide Stellen stammen von derselben Firma: eine Abfrage genuegt.
    assert seen == ["https://muster-logistik.ch/"]


def test_company_summary_is_cached_per_firm(tmp_path) -> None:
    summaries: list[str] = []

    class SummaryAI(WritingAI):
        def available(self) -> bool:
            return True

        def company_profile(self, company, zip_code, city, source):
            summaries.append(company)
            return (
                "Die Muster Logistik AG lagert Zollware. "
                "Ihre Kernkompetenz ist die Exportabwicklung."
            )

    def fetcher(url: str) -> str:
        return (
            "<html><head><title>Muster Logistik AG</title></head>"
            "<body>Wir lagern Zollware.</body></html>"
        )

    pipeline, _, _, _ = _pipeline(
        tmp_path, ai=SummaryAI(), company_fetcher=fetcher
    )
    pipeline.run_search()
    first = pipeline._company_research(MATCHING)
    second = pipeline._company_research(UNRELATED)
    assert first == second
    assert "Exportabwicklung" in first
    # Zwei Stellen derselben Firma: nur eine KI-Zusammenfassung.
    assert summaries == ["Muster Logistik AG"]


def test_without_ai_the_company_site_is_not_read(tmp_path) -> None:
    seen: list[str] = []

    def fetcher(url: str) -> str:
        seen.append(url)
        return "<html><body>Wir lagern Zollware.</body></html>"

    pipeline, _, _, _ = _pipeline(tmp_path, company_fetcher=fetcher)
    pipeline.run_search()
    assert pipeline._company_research(MATCHING) == ""
    assert seen == []


def test_broker_keeps_the_template_and_is_not_researched(tmp_path) -> None:
    seen: list[str] = []
    calls: list[str] = []

    class ResearchAI(WritingAI):
        def available(self) -> bool:
            return True

        def cover_letter(
            self, profile, job, digest=None, company_info="", template_text=""
        ):
            calls.append(company_info)
            return (
                "Sehr geehrte Damen und Herren,\n\n"
                + "Anschreiben zur Stelle. " * 12
            )

    def fetcher(url: str) -> str:
        seen.append(url)
        return (
            "<html><head><title>Muster Logistik AG</title></head>"
            "<body>Wir vermitteln Stellen in der Logistik.</body></html>"
        )

    pipeline, _store, _outlook, settings = _pipeline(
        tmp_path, ai=ResearchAI(), company_fetcher=fetcher
    )
    # Der Empfaenger steht in der Liste - auch in anderer Schreibweise.
    settings.set("search.job_brokers", ["muster logistik ag"])
    template = pipeline.templates()[0]

    subject, body, letter = pipeline._write_mail(
        template, MATCHING, local_digest(MATCHING)
    )

    # Keine Website, keine KI-Texte: Mail und Brief bleiben die Vorlage.
    assert seen == []
    assert calls == []
    assert pipeline._company_research(MATCHING) == ""
    assert subject
    assert "Ich disponiere" not in body
    assert "Über ostjob.ch bin ich auf Ihre Ausschreibung als" in body
    assert "Freundliche Grüsse" in body
    assert letter.startswith("Sehr geehrte")
    assert "Wir vermitteln" not in letter
    assert "Anschreiben zur Stelle" not in letter


def test_only_listed_brokers_skip_the_company_website(tmp_path) -> None:
    seen: list[str] = []

    class ResearchAI(WritingAI):
        def available(self) -> bool:
            return True

    def fetcher(url: str) -> str:
        seen.append(url)
        return (
            "<html><head><title>Muster Logistik AG</title></head>"
            "<body>Wir lagern Zollware.</body></html>"
        )

    pipeline, _store, _outlook, settings = _pipeline(
        tmp_path, ai=ResearchAI(), company_fetcher=fetcher
    )
    settings.set("search.job_brokers", ["Andere Personal AG"])

    assert "Zollware" in pipeline._company_research(MATCHING)
    assert seen == ["https://muster-logistik.ch/"]


def test_letter_ai_gets_the_rendered_template(tmp_path) -> None:
    captured: dict[str, str] = {}

    class TemplateAI(WritingAI):
        def available(self) -> bool:
            return True

        def write_application(
            self,
            template,
            profile,
            job,
            digest=None,
            attachments="",
            company_info="",
            template_text="",
        ):
            return None

        def cover_letter(
            self,
            profile,
            job,
            digest=None,
            company_info="",
            template_text="",
        ):
            captured["template"] = template_text
            return "Sehr geehrte Damen und Herren,\n\n" + "Absatz zur Stelle. " * 12

    pipeline, _, outlook, _ = _pipeline(tmp_path, ai=TemplateAI())
    pipeline.run_search()
    pipeline.prepare_application(MATCHING.id)

    assert "Ihre Ausschreibung als Speditionskaufmann" in captured["template"]
    assert "Muster Logistik AG" in captured["template"]
    assert "Betreff:" in captured["template"]
    assert outlook.drafts


def test_refresh_job_reads_ostjob_contact_block_and_ignores_hotel_json(tmp_path) -> None:
    # Die Anzeige nennt «Halter Reto». Im versteckten JSON der Seite stand
    # «Hotel» neben «Georg Fischer» und wurde früher zu «Herr Fischer».
    page = (
        '<script>{"description":"Firmen wie Bernina, CEDES, '
        'Hotel\\u003c/a>, Georg Fischer oder Davos Klosters Mountains"}</script>'
    )
    pipeline, store, _, _ = _pipeline(tmp_path, page_fetcher=lambda url: page)
    old = _job("7", "Alter Titel", "Alte Beschreibung", ["Spedition"])
    old.company = "Halter Personal Consulting GmbH"
    old.city = "Balgach"
    old.zip = "9436"
    old.street = "Schwalbenweg 2"
    old.contact_name = "Herr Fischer"
    old.contact_email = ""
    store.upsert_job(old, now="2026-11-18T07:00:00+00:00")
    pipeline._ostjob = DetailOstjob(
        {
            "id": 7,
            "title": "Fertigungsplaner AVOR (a)",
            "workplace_zip": "9436",
            "workplace_city": "Balgach",
            "company": {
                "name": "Halter Personal Consulting GmbH",
                "street": "Schwalbenweg",
                "house_number": "2",
                "zip": "9436",
                "city": "Balgach",
            },
            "activity": "<p>Fertigung planen.</p>",
            "contact": (
                "Halter Personal Consulting GmbH\nHalter Reto\n"
                "Schwalbenweg 2\nCH-9436 Balgach"
            ),
        }
    )

    result = pipeline.refresh_job("ostjob:7")

    row = store.get_job("ostjob:7")
    assert row["contact_name"] == "Herr Halter"
    assert "Fischer" not in {item.value for item in result.contact.names}


def test_refresh_job_clears_contact_when_the_page_has_none(tmp_path) -> None:
    # Die neue Antwort nennt weder Name noch Adresse: die alten Angaben
    # duerfen nicht stehen bleiben, sonst bewirbt man sich an eine tote Adresse.
    pipeline, store, _, _ = _pipeline(tmp_path, page_fetcher=lambda url: "")
    old = _job("7", "Alter Titel", "Alte Beschreibung", ["Spedition"])
    old.contact_email = "alt@muster.ch"
    old.contact_name = "Herr Alt"
    old.street = "Alte Strasse 1"
    store.upsert_job(old, now="2026-11-18T07:00:00+00:00")
    pipeline._ostjob = DetailOstjob(
        {
            "id": 7,
            "title": "Neuer Titel",
            "company": {"name": "Neue Firma AG"},
            "activity": "<p>Neue Beschreibung</p>",
        }
    )

    result = pipeline.refresh_job("ostjob:7")

    row = store.get_job("ostjob:7")
    assert row["contact_email"] == ""
    assert row["contact_name"] == ""
    # Auch die uebrigen Angaben folgen der neuen Antwort.
    assert row["street"] == ""
    assert row["title"] == "Neuer Titel"
    assert not result.contact.unsure
    # Das Auswahlfenster darf die geloeschte Adresse nicht mehr anbieten.
    assert result.stored_email == ""


def test_refresh_job_updates_the_email_despite_several_names(tmp_path) -> None:
    # Zwei Ansprechpersonen, aber nur eine Adresse: die Adresse wird neu
    # gefuellt, der Name bleibt bis zur Wahl im Fenster stehen.
    page = "<p>Für Fragen zur Stelle: Frau Meier, neu@firma.ch</p>"
    pipeline, store, _, _ = _pipeline(tmp_path, page_fetcher=lambda url: page)
    old = _job("7", "Alter Titel", "Alte Beschreibung", ["Spedition"])
    old.contact_email = "alt@muster.ch"
    old.contact_name = "Herr Alt"
    store.upsert_job(old, now="2026-11-18T07:00:00+00:00")
    pipeline._ostjob = DetailOstjob(
        {
            "id": 7,
            "title": "Neuer Titel",
            "company": {"name": "Neue Firma AG"},
            "activity": "<p>Neue Beschreibung</p>",
            "contact": "Herr Neu<br />neu@firma.ch",
        }
    )

    result = pipeline.refresh_job("ostjob:7")

    row = store.get_job("ostjob:7")
    assert row["contact_email"] == "neu@firma.ch"
    assert row["contact_name"] == "Herr Alt"
    assert result.contact.unsure
    assert {item.value for item in result.contact.names} >= {"Herr Neu", "Frau Meier"}


def test_refresh_job_deletes_the_stored_email_when_none_is_found(tmp_path) -> None:
    # Zwei Namen, aber keine Adresse in den neuen Daten: die gespeicherte
    # Adresse muss weg, der Name bleibt bis zur Wahl im Fenster stehen.
    page = "<p>Für Fragen zur Stelle: Frau Meier</p>"
    pipeline, store, _, _ = _pipeline(tmp_path, page_fetcher=lambda url: page)
    old = _job("7", "Alter Titel", "Alte Beschreibung", ["Spedition"])
    old.contact_email = "alt@muster.ch"
    old.contact_name = "Herr Alt"
    store.upsert_job(old, now="2026-11-18T07:00:00+00:00")
    pipeline._ostjob = DetailOstjob(
        {
            "id": 7,
            "title": "Neuer Titel",
            "company": {"name": "Neue Firma AG"},
            "activity": "<p>Neue Beschreibung</p>",
            "contact": "Herr Neu",
        }
    )

    result = pipeline.refresh_job("ostjob:7")

    row = store.get_job("ostjob:7")
    assert row["contact_email"] == ""
    assert row["contact_name"] == "Herr Alt"
    assert result.contact.unsure
    assert {item.value for item in result.contact.names} >= {"Herr Neu", "Frau Meier"}


def test_unignore_jobs_restores_the_classified_status(tmp_path) -> None:
    pipeline, store, _, _ = _pipeline(tmp_path)
    ignored = _job("1", "Speditionskaufmann", "Disposition, Transport und Zoll", ["Spedition"])
    store.upsert_job(ignored, now="2026-12-04T08:00:00+00:00")
    store.update_job("ostjob:1", status="ignoriert")

    message = pipeline.unignore_jobs(["ostjob:1"])

    assert "wieder offen" in message
    row = store.get_job("ostjob:1")
    assert row["status"] in {"passend", "ohne_passung"}


def test_unignore_jobs_restores_an_applied_job_as_beworben(tmp_path) -> None:
    pipeline, store, _, _ = _pipeline(tmp_path)
    ignored = _job("1", "Speditionskaufmann", "Disposition, Transport und Zoll", ["Spedition"])
    store.upsert_job(ignored, now="2026-12-04T08:00:00+00:00")
    store.update_job("ostjob:1", status="ignoriert")
    store.add_application("ostjob:1", "logistik", "Betreff", "Text")

    pipeline.unignore_jobs(["ostjob:1"])

    assert store.get_job("ostjob:1")["status"] == "beworben"


def test_unignore_jobs_leaves_other_statuses_alone(tmp_path) -> None:
    pipeline, store, _, _ = _pipeline(tmp_path)
    job = _job("1", "Speditionskaufmann", "Disposition, Transport und Zoll", ["Spedition"])
    store.upsert_job(job, now="2026-12-04T08:00:00+00:00")
    store.update_job("ostjob:1", status="passend")

    message = pipeline.unignore_jobs(["ostjob:1"])

    assert message == "Keine ignorierte Stelle ausgewählt."
    assert store.get_job("ostjob:1")["status"] == "passend"


class CapturingWritingAI(FakeAI):
    """Merkt sich, welche Vorlage der KI als Stil vorgelegt wird."""

    def __init__(self) -> None:
        self.styles: list[tuple[str, str]] = []

    def write_application(
        self,
        template,
        profile,
        job,
        digest=None,
        attachments="",
        company_info="",
        template_text="",
    ):
        self.styles.append(("mail", template_text))
        return None

    def cover_letter(
        self, profile, job, digest=None, company_info="", template_text=""
    ):
        self.styles.append(("brief", template_text))
        return None


def test_ai_style_leaves_out_the_requirements_excerpt(tmp_path) -> None:
    # Der Auszug aus der Ausschreibung steht im Rueckfalltext, aber nicht noch
    # einmal in der Vorlage, die der KI als Stil vorgelegt wird.
    ai = CapturingWritingAI()
    pipeline, _store, _outlook, _settings = _pipeline(tmp_path, ai=ai)
    job = _job("7", "Speditionskaufmann", "Disposition und Zoll", ["Spedition"])
    job.description = (
        "Ihr Profil:\n- Erfahrung in der Logistik\n- gute Deutschkenntnisse"
    )
    template = pipeline.templates()[0]

    _subject, _body, letter = pipeline._write_mail(
        template, job, local_digest(job)
    )

    sentence = (
        "Für die Stelle wichtig sind Erfahrung in der Logistik und gute "
        "Deutschkenntnisse."
    )
    assert ai.styles, "Die KI wurde nicht gefragt"
    assert all(sentence not in text for _kind, text in ai.styles)
    mail_style = next(text for kind, text in ai.styles if kind == "mail")
    letter_style = next(text for kind, text in ai.styles if kind == "brief")
    # Die Mail bekommt keine Stationen als Stil, der Brief schon.
    assert "Heute arbeite ich" not in mail_style
    assert "Meine bisherigen Stationen" not in mail_style
    assert "Heute arbeite ich" in letter_style
    assert "Meine bisherigen Stationen" in letter_style
    # Der Brief ohne KI behaelt den Auszug.
    assert sentence in letter


def _geo_for_balgach(url: str, timeout: float) -> bytes:
    """Geoportal-Attrappe: Balgach hat die PLZ 9436."""
    params = parse_qs(urlsplit(url).query)
    if "searchText" not in params:
        # Telefonbuch: kein Treffer.
        return (
            b'<?xml version="1.0" encoding="utf-8"?>'
            b'<feed xmlns="http://www.w3.org/2005/Atom"></feed>'
        )
    text = params["searchText"][0]
    origins = params.get("origins", [""])[0]
    results: list[dict[str, object]] = []
    if origins == "zipcode" and text == "9436":
        results = [
            {
                "attrs": {
                    "label": "<b>9436 - Balgach</b>",
                    "origin": "zipcode",
                    "lat": 47.405067443847656,
                    "lon": 9.60626220703125,
                },
                "weight": 100,
            }
        ]
    elif origins == "address" and text == "Balgach":
        results = [
            {
                "attrs": {
                    "label": "Dorfstrasse 1 <b>9436 Balgach</b>",
                    "origin": "address",
                },
                "weight": 9,
            }
        ]
    elif not origins and text == "Balgach":
        results = [
            {
                "attrs": {"label": "<b>Balgach (SG)</b>", "origin": "gg25"},
                "weight": 100,
            }
        ]
    return json.dumps({"results": results}).encode()


def test_search_fills_the_postal_code_from_the_place(tmp_path) -> None:
    pipeline, store, _, _ = _pipeline(tmp_path, address_fetcher=_geo_for_balgach)
    pipeline.run_search()
    row = store.get_job(MATCHING.id)
    assert row["zip"] == "9436"
    assert row["city"] == "Balgach"
    # Ohne Strasse im Telefonbuch bleibt die Strasse leer - erfunden wird nichts.
    assert row["street"] == ""


def test_jobs_beyond_the_commute_are_ignored(tmp_path) -> None:
    pipeline, store, _, settings = _pipeline(tmp_path)
    settings.set("search.max_commute_km", 45)
    near = replace(MATCHING, id="ostjob:nah", distance_km=20.0)
    far = replace(UNRELATED, id="ostjob:weit", distance_km=60.0)
    applied = replace(MATCHING, id="ostjob:beworben", distance_km=90.0)
    for job in (near, far, applied):
        store.upsert_job(job)
    store.update_job("ostjob:nah", status="passend")
    store.update_job("ostjob:weit", status="neu")
    store.update_job("ostjob:beworben", status="beworben")

    assert pipeline._ignore_far_jobs() == 1
    assert store.get_job("ostjob:nah")["status"] == "passend"
    assert store.get_job("ostjob:weit")["status"] == "ignoriert"
    # Eine laufende Bewerbung bleibt stehen.
    assert store.get_job("ostjob:beworben")["status"] == "beworben"


def test_complete_all_addresses_fills_every_stored_job(tmp_path) -> None:
    pipeline, store, _, _ = _pipeline(tmp_path, address_fetcher=_geo_for_balgach)
    for job in (
        replace(MATCHING, id="ostjob:a", zip="", city="Balgach"),
        replace(UNRELATED, id="ostjob:b", zip="", city="Balgach"),
    ):
        store.upsert_job(job)

    message = pipeline.complete_all_addresses()

    assert "2 Stellen" in message
    assert store.get_job("ostjob:a")["zip"] == "9436"
    assert store.get_job("ostjob:b")["zip"] == "9436"


def test_contact_name_needs_salutation_or_first_name() -> None:
    assert Pipeline._name_complete("Herr Müller")
    assert Pipeline._name_complete("Frau Meier")
    assert Pipeline._name_complete("Daniel Grob")
    # Ein blosser Nachname reicht nicht; die Anzeige wird erneut geprueft.
    assert not Pipeline._name_complete("Müller")
    assert not Pipeline._name_complete("")


def test_complete_all_addresses_adds_the_missing_salutation(tmp_path) -> None:
    page = (
        "<p>Ihre Ansprechpartnerin: Frau Anna Müller, "
        "Telefon 071 000 00 00</p>"
    )
    pipeline, store, _, _ = _pipeline(tmp_path, page_fetcher=lambda url: page)
    store.upsert_job(
        replace(
            MATCHING,
            contact_name="Müller",
            url="https://muster-logistik.ch/jobs/1",
        )
    )

    pipeline.complete_all_addresses()

    assert store.get_job(MATCHING.id)["contact_name"] == "Frau Müller"


def test_without_a_street_the_commute_goes_to_the_town_centre(tmp_path) -> None:
    calls: list[str] = []

    def fetch(url: str, timeout: float) -> bytes:
        calls.append(url)
        return _geo_for_balgach(url, timeout)

    pipeline, store, _, settings = _pipeline(tmp_path, address_fetcher=fetch)
    settings.set("search.lat", "47.405067")
    settings.set("search.lng", "9.606262")
    store.upsert_job(replace(MATCHING, zip="", city="Balgach"))

    pipeline.complete_all_addresses()

    row = store.get_job(MATCHING.id)
    # Keine Strasse vorhanden - erfunden wird keine.
    assert row["street"] == ""
    assert row["zip"] == "9436"
    # Der Weg gilt bis zum Ortszentrum (PLZ-Mittelpunkt aus dem Geoportal).
    assert any(
        "searchText=9436" in url and "origins=zipcode" in url for url in calls
    )
    assert row["distance_km"] is not None
    assert row["distance_km"] < 5


def test_draft_removals_are_zero_again_without_a_missing_draft(tmp_path) -> None:
    pipeline, store, outlook, _ = _pipeline(tmp_path)
    pipeline.run_search()
    pipeline.prepare_application(MATCHING.id)
    application = store.list_applications()[0]
    store.update_application(
        application["id"],
        created_at=(datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat(),
    )
    outlook.drafts.clear()
    assert pipeline.check_drafts() == 0
    assert pipeline.draft_removals == 1

    # Beim nächsten Lauf ist nichts mehr zu entfernen.
    assert pipeline.check_drafts() == 0
    assert pipeline.draft_removals == 0


def test_letter_names_the_salary_when_the_ad_asks(tmp_path) -> None:
    job = replace(
        MATCHING,
        id="ostjob:7",
        source_id="7",
        description="Disposition und Zoll. Bitte nennen Sie uns Ihre Gehaltsvorstellung.",
    )
    pipeline, _store, _outlook, settings = _pipeline(tmp_path, jobs=[job])
    settings.set("profile.geschlecht", "m")
    settings.set("profile.geburtsdatum", "01.01.1985")
    pipeline.run_search()

    preview = pipeline.draft_preview(job.id)

    assert "Meine Lohnvorstellung liegt bei CHF" in preview["letter"]
    assert "13. Monatslohn" in preview["letter"]
    # Der Satz steht im Brief, nicht in der kurzen Mail.
    assert preview["letter"].index("Lohnvorstellung") < preview["letter"].index(
        "Freundliche Grüsse"
    )
    assert "Lohnvorstellung" not in preview["body"]


def test_the_letter_rounds_with_the_step_from_the_settings(tmp_path) -> None:
    # Der Brief rundet nur auf die Stufe aus «Gehalt (aufrunden auf)».
    # Gruppe 13 im Kanton Zürich: 10'256 x 13 = 133'328. Mit 5'000 gibt das
    # 135'000, mit dem Standard 10'000 gäbe es 140'000.
    job = replace(
        MATCHING,
        id="ostjob:9",
        source_id="9",
        title="Kita-Leiterin",
        description=(
            "Leitung einer Kita. Bitte nennen Sie uns Ihre Gehaltsvorstellung."
        ),
        canton="ZH",
    )
    pipeline, _store, _outlook, settings = _pipeline(tmp_path, jobs=[job])
    settings.set("profile.gehalt_rundung", "5000")
    pipeline.run_search()

    preview = pipeline.draft_preview(job.id)

    assert "CHF 135'000" in preview["letter"]
    assert "CHF 140'000" not in preview["letter"]


def test_no_salary_in_the_letter_without_a_question(tmp_path) -> None:
    pipeline, _store, _outlook, _settings = _pipeline(tmp_path)
    pipeline.run_search()

    preview = pipeline.draft_preview(MATCHING.id)

    assert "Lohnvorstellung" not in preview["letter"]


def test_ai_letter_with_a_salary_is_not_extended(tmp_path) -> None:
    class SalaryAI(WritingAI):
        def cover_letter(
            self, profile, job, digest=None, company_info="", template_text=""
        ):
            return (
                "Sehr geehrte Damen und Herren,\n\nText zur Stelle.\n\n"
                "Meine Gehaltsvorstellung liegt bei CHF 85'000 "
                "(Jahreslohn inklusive 13. Monatslohn).\n\n"
                "Freundliche Grüsse\n\nErika Muster"
            )

    job = replace(
        MATCHING,
        id="ostjob:8",
        source_id="8",
        description="Disposition. Bitte nennen Sie Ihre Gehaltsvorstellung.",
    )
    pipeline, _store, _outlook, settings = _pipeline(tmp_path, jobs=[job], ai=SalaryAI())
    settings.set("profile.geschlecht", "m")
    settings.set("profile.geburtsdatum", "01.01.1985")
    pipeline.run_search()

    letter = pipeline.draft_preview(job.id)["letter"]

    # Die KI nennt den Lohn schon: der Zusatz bleibt weg.
    assert letter.count("CHF") == 1
    assert "85'000" in letter
    assert "Lohnvorstellung" not in letter


def test_draft_preview_shows_the_salary_basis(tmp_path) -> None:
    job = replace(
        MATCHING, description="Disposition. Bitte nennen Sie Ihre Gehaltsvorstellung."
    )
    pipeline, _store, _outlook, settings = _pipeline(tmp_path, jobs=[job])
    settings.set("profile.geschlecht", "m")
    settings.set("profile.ausbildung", "Speditionskaufmann EFZ")
    settings.set("profile.geburtsdatum", "01.01.1985")
    settings.set("profile.gehalt_rundung", "10000")
    pipeline.run_search()

    basis = pipeline.draft_preview(job.id)["salary_basis"]

    # Der Median nach Ausbildung EFZ liegt tiefer als die Berufsgruppe 33.
    assert "Median nach Ausbildung" in basis
    # Die Vorschau sagt auch, dass die Lohnvorstellung im Brief steht.
    assert "Lohnvorstellung steht im Brief" in pipeline.draft_preview(job.id)[
        "salary_statement"
    ]
    assert "Berufsgruppe kaufmännische Fachkräfte" in basis
    assert "Altersband 40–49" in basis
    assert "aufgerundet auf CHF 90'000" in basis
    # Der Lohnwert für das Feld neben dem Haken.
    assert pipeline.draft_preview(job.id)["salary_amount"] == "CHF 90'000"


def test_draft_preview_says_when_the_letter_has_no_wage(tmp_path) -> None:
    # Ohne Frage im Inserat steht kein Lohn im Brief. Die Vorschau nennt den
    # Grund in einer eigenen Zeile.
    job = replace(MATCHING, description="Disposition und Kundenpflege.")
    pipeline, _store, _outlook, _settings = _pipeline(tmp_path, jobs=[job])
    pipeline.run_search()

    preview = pipeline.draft_preview(job.id)
    assert preview["salary_basis"] == ""
    assert "fragt nicht nach dem Lohn" in preview["salary_statement"]
    # Der Lohnwert steht auch ohne Frage im Feld neben dem Haken.
    assert preview["salary_amount"].startswith("CHF ")
    # Der Satz für den Haken liegt bereit: Wer ihn setzt, sieht ihn im Brief.
    assert preview["salary_sentence"].startswith("Meine Lohnvorstellung liegt bei")
    assert preview["salary_sentence"] not in preview["letter"]


def test_draft_preview_leaves_the_wage_empty_without_a_group(tmp_path) -> None:
    # Ohne belegte Berufsgruppe gibt es keinen Median: Das Feld bleibt leer.
    job = replace(
        MATCHING,
        title="Allrounder",
        description="Bitte nennen Sie Ihre Gehaltsvorstellung.",
        keywords=[],
        raw={},
    )
    pipeline, _store, _outlook, _settings = _pipeline(tmp_path, jobs=[job])
    pipeline.run_search()

    preview = pipeline.draft_preview(job.id)
    assert preview["salary_amount"] == ""
    assert preview["salary_sentence"] == ""
    assert "keiner Berufsgruppe" in preview["salary_statement"]


def test_the_preview_recomputes_the_wage_from_the_stored_row(tmp_path) -> None:
    # Eine alte Zeile mit neuer Schreibweise: Ohne neue Stellensuche rechnet
    # die Vorschau den Lohnwert aus der gespeicherten Zeile.
    pipeline, store, _outlook, settings = _pipeline(tmp_path, jobs=[])
    settings.set("profile.geschlecht", "m")
    settings.set("profile.ausbildung", "Speditionskaufmann EFZ")
    settings.set("profile.geburtsdatum", "01.01.1985")
    settings.set("profile.gehalt_rundung", "10000")
    old = Job(
        id="ostjob:alt",
        source="ostjob",
        source_id="alt",
        title="Speditionskaufmann",
        company="Muster AG",
        description="Disposition. Gehaltswünsche bitte angeben.",
        published="2026-11-01",
    )
    store.upsert_job(old, now="2026-11-01T08:00:00+00:00")

    preview = pipeline.draft_preview(old.id)

    assert preview["salary_amount"].startswith("CHF ")
    assert preview["salary_sentence"]
    assert "Lohnvorstellung steht im Brief" in preview["salary_statement"]


def test_salary_region_comes_from_the_job_address(tmp_path) -> None:
    # Der Kanton stammt aus der Adresse der Stelle: erst aus dem Kantonsfeld,
    # sonst aus der PLZ. Die private Adresse im Profil zählt nicht.
    job = replace(
        MATCHING,
        description="Disposition. Bitte nennen Sie Ihre Gehaltsvorstellung.",
        canton="",
        zip="9000",
        city="St. Gallen",
    )
    pipeline, _store, _outlook, settings = _pipeline(tmp_path, jobs=[job])
    settings.set("profile.geschlecht", "m")
    settings.set("profile.ausbildung", "Fachhochschule")
    settings.set("profile.geburtsdatum", "01.05.1980")
    settings.set("profile.gehalt_rundung", "10000")
    settings.set("profile.plz", "8000")
    settings.set("profile.wohnort", "Zürich")
    pipeline.run_search()

    preview = pipeline.draft_preview(job.id)
    assert "Region Ostschweiz" in preview["salary_basis"]
    assert "CHF 110'000" in preview["salary_basis"]


def test_new_jobs_get_the_canton_from_the_zip(tmp_path) -> None:
    page = "Muster Logistik AG, Bahnhofstrasse 12, 9436 Balgach"
    pipeline, store, _outlook, _ = _pipeline(
        tmp_path, jobs=[UNRELATED], page_fetcher=lambda url: page
    )
    pipeline.run_search()
    row = store.get_job(UNRELATED.id)
    assert row["zip"] == "9436"
    assert row["canton"] == "SG"


def test_completing_addresses_writes_the_canton_as_short_code(tmp_path) -> None:
    pipeline, store, _outlook, _ = _pipeline(tmp_path, jobs=[])
    job = Job(
        id="ostjob:kanton",
        source="ostjob",
        source_id="kanton",
        title="Filialleiter",
        company="Muster AG",
        street="Marktgasse 1",
        zip="8645",
        city="Rapperswil-Jona",
        canton="St. Gallen",
        contact_email="hr@muster.ch",
        contact_name="Frau Meier",
        published="2026-11-19",
    )
    store.upsert_job(job, now="2026-11-19T08:00:00+00:00")
    pipeline.complete_all_addresses()
    assert store.get_job("ostjob:kanton")["canton"] == "SG"


class _DoneAddress:
    street = "Bahnhofstrasse 12"
    zip = "9436"
    city = "Balgach"
    ready = True


class _LookupAddress:
    """Adressabgleich ohne Netz: liefert Strasse, PLZ und Ort."""

    def complete(self, **kwargs):
        return _DoneAddress()

    def address_coordinates(self, *args):
        return None

    def town_centre(self, *args):
        return None


def test_canton_follows_a_street_that_was_added_later(tmp_path) -> None:
    pipeline, store, _outlook, _ = _pipeline(tmp_path, jobs=[])
    # PLZ und Ort stimmen schon; nur die Strasse fehlt.
    job = Job(
        id="ostjob:strasse",
        source="ostjob",
        source_id="strasse",
        title="Filialleiter",
        company="Muster AG",
        zip="9436",
        city="Balgach",
        contact_email="hr@muster.ch",
        contact_name="Frau Meier",
        published="2026-11-19",
    )
    store.upsert_job(job, now="2026-11-19T08:00:00+00:00")
    pipeline._address_lookup = lambda: _LookupAddress()

    assert pipeline._complete_address(Job.from_row(store.get_job("ostjob:strasse")))

    row = store.get_job("ostjob:strasse")
    assert row["street"] == "Bahnhofstrasse 12"
    assert row["zip"] == "9436"
    # Der Kanton folgt der PLZ, auch wenn nur die Strasse dazukam.
    assert row["canton"] == "SG"


def test_a_new_search_corrects_a_stored_canton_from_the_zip(tmp_path) -> None:
    pipeline, store, _outlook, _ = _pipeline(
        tmp_path, jobs=[UNRELATED], page_fetcher=lambda url: ""
    )
    # Gespeichert mit falschem Kanton, die PLZ 9436 gehört zu St. Gallen.
    old = Job(
        id=UNRELATED.id,
        source="ostjob",
        source_id=UNRELATED.source_id,
        title=UNRELATED.title,
        company=UNRELATED.company,
        city="Balgach",
        zip="9436",
        canton="AR",
        published="2026-11-01",
    )
    store.upsert_job(old, now="2026-11-01T08:00:00+00:00")
    pipeline.run_search()
    assert store.get_job(UNRELATED.id)["canton"] == "SG"


class SalaryAI(FakeAI):
    """KI, die beim Abruf die Gehaltsfrage beantwortet."""

    def asks_for_salary(self, text: str) -> bool:
        return "gehaltsvorstellung" in text.casefold()


def test_the_ai_verdict_is_stored_when_the_ad_is_fetched(tmp_path) -> None:
    asked = _job(
        "1", "Disponent/in", "Bitte mit Gehaltsvorstellung.", ["Spedition"]
    )
    plain = _job("2", "Lagerist", "Disposition und Zoll", ["Spedition"])
    pipeline, store, _outlook, _ = _pipeline(
        tmp_path, jobs=[asked, plain], ai=SalaryAI()
    )
    pipeline.run_search()

    # Der Befund entsteht beim Abruf und steuert das «G».
    assert store.get_job(asked.id)["salary_ask"] == "ja"
    assert store.get_job(plain.id)["salary_ask"] == "nein"


class NoSalaryAI(FakeAI):
    """KI, die die Gehaltsfrage immer verneint."""

    def asks_for_salary(self, text: str) -> bool:
        return False


def test_a_clear_request_is_not_stored_as_no(tmp_path) -> None:
    # Die KI übersieht das Verlangen: Gespeichert wird trotzdem «ja».
    asked = _job(
        "3",
        "Mitarbeiter/in Einkauf",
        "Bitte Referenz «Mitarbeiter/in Einkauf» im Betreff und deine "
        "Gehaltsvorstellung angeben.",
        ["Einkauf"],
    )
    pipeline, store, _outlook, _ = _pipeline(
        tmp_path, jobs=[asked], ai=NoSalaryAI()
    )
    pipeline.run_search()

    assert store.get_job(asked.id)["salary_ask"] == "ja"


def test_the_ai_verdict_steers_the_sentence_in_the_letter(tmp_path) -> None:
    from autoapplication.core.templates import load_defaults

    pipeline, store, _outlook, settings = _pipeline(tmp_path, jobs=[])
    settings.set("profile.geschlecht", "m")
    template = load_defaults()[0]

    # «nein» lässt den Satz weg, wenn die Anzeige nichts verlangt.
    no = Job(
        id="ostjob:nein",
        source="ostjob",
        source_id="nein",
        title="Speditionskaufmann",
        company="Muster AG",
        description="Disposition und Zoll.",
        published="2026-11-01",
        salary_ask="nein",
    )
    store.upsert_job(no, now="2026-11-01T08:00:00+00:00")
    assert _salary_ask_flag(no) is False
    digest = JobDigest(title=no.title, description=no.description, contact_name="")
    _subject, _body, letter = pipeline._write_mail(
        template, no, digest, attachments=[], day=date(2026, 12, 8)
    )
    assert "Meine Lohnvorstellung liegt bei CHF" not in letter

    # Ein ausdrückliches Verlangen im Inserat wiegt schwerer als «nein»:
    # Der gespeicherte Befund kann falsch sein.
    wrong = Job(
        id="ostjob:falsch",
        source="ostjob",
        source_id="falsch",
        title="Speditionskaufmann",
        company="Muster AG",
        description="Disposition. Bitte mit Gehaltsvorstellung.",
        published="2026-11-01",
        salary_ask="nein",
    )
    store.upsert_job(wrong, now="2026-11-01T08:00:00+00:00")
    assert _salary_ask_flag(wrong) is True

    # «ja» genügt auch ohne Wort im Text.
    yes = Job(
        id="ostjob:ja",
        source="ostjob",
        source_id="ja",
        title="Speditionskaufmann",
        company="Muster AG",
        description="Disposition und Zoll.",
        published="2026-11-01",
        salary_ask="ja",
    )
    store.upsert_job(yes, now="2026-11-01T08:00:00+00:00")
    assert _salary_ask_flag(yes) is True
    digest = JobDigest(title=yes.title, description=yes.description, contact_name="")
    _subject, _body, letter = pipeline._write_mail(
        template, yes, digest, attachments=[], day=date(2026, 12, 8)
    )
    assert "Meine Lohnvorstellung liegt bei CHF" in letter


def test_the_summary_names_the_corrected_rows(tmp_path) -> None:
    summary = RunSummary(found=4, new=1, corrected=2)
    assert "2 Angaben nachgezogen" in summary.as_text()


def test_the_address_step_reports_to_the_status_line(tmp_path) -> None:
    page = "Muster Logistik AG, Bahnhofstrasse 12, 9436 Balgach"
    pipeline, store, _outlook, _ = _pipeline(
        tmp_path, jobs=[UNRELATED], page_fetcher=lambda url: page
    )
    old = Job(
        id="ostjob:alt3",
        source="ostjob",
        source_id="alt3",
        title="Alt",
        company="Muster Logistik AG",
        city="Balgach",
        published="2026-11-01",
        raw={"company": {"homepage": "https://muster-logistik.ch"}},
    )
    store.upsert_job(old, now="2026-11-01T08:00:00+00:00")
    messages: list[str] = []
    pipeline.progress = messages.append

    summary = pipeline.run_search()

    assert any("Adressen und Kontakte" in message for message in messages)
    assert "nachgezogen" in summary.as_text()


def test_the_manual_run_reports_the_address_correction(tmp_path) -> None:
    pipeline, store, _outlook, _ = _pipeline(tmp_path, jobs=[])
    messages: list[str] = []
    pipeline.progress = messages.append

    pipeline.complete_all_addresses()

    assert any("Adressen" in message for message in messages)


def test_second_run_skips_finished_jobs(tmp_path) -> None:
    """Eine fertige Zeile wird im naechsten Lauf nicht wieder gesucht.

    Sonst haengt jeder Lauf an den bekannten Anzeigen: Netz und KI werden fuer
    Titel, Adresse und Kontakt erneut gefragt, obwohl alles schon dasteht.
    """
    pipeline, store, _outlook, _settings = _pipeline(tmp_path)
    pipeline.run_search()
    for job_id, status in ((MATCHING.id, "passend"), (UNRELATED.id, "ohne_passung")):
        store.update_job(
            job_id,
            contact_name="Frau Meier",
            street="Hauptstrasse 1",
            zip="9436",
            city="Balgach",
            distance_km=12.0,
            form_checked=1,
            status=status,
        )
    touched: list[str] = []
    pipeline._complete_job = lambda job, retry=False: (
        bool(touched.append(job.id)) or False
    )
    pipeline._complete_address = lambda job: bool(touched.append(job.id)) or False

    summary = pipeline.run_search()

    assert touched == []
    # Die Zahlen des Laufs bleiben: eine passende, eine nicht passende Stelle.
    assert summary.new == 0
    assert summary.matched == 1
    assert summary.skipped == 1


def test_a_hopeless_contact_is_not_searched_every_run(tmp_path) -> None:
    """Fehlt dieselbe Angabe seit Kurzem, fragt der naechste Lauf nicht wieder.

    «Neu laden» an der Zeile sucht sofort weiter.
    """
    pipeline, store, _outlook, _settings = _pipeline(tmp_path)
    pipeline.run_search()
    # Ohne Ansprechperson bleibt die Zeile unvollstaendig.
    assert store.get_job(MATCHING.id)["contact_tried_for"]

    found: list[str] = []
    pipeline._find_contact = lambda job: (found.append(job.id), ("", ""))[1]

    pipeline.run_search()
    assert found == []

    pipeline.complete_job(MATCHING.id)
    assert found == [MATCHING.id]
