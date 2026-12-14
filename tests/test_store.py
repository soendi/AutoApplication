from __future__ import annotations

from datetime import date, datetime, timedelta

from autoapplication.core.models import Job
from autoapplication.core.store import FORM_CHECK_VERSION, Store
from autoapplication.core.text import now_iso


def _job(identifier: str = "1") -> Job:
    return Job(
        id=f"ostjob:{identifier}",
        source="ostjob",
        source_id=identifier,
        title="Speditionskaufmann",
        company="Muster AG",
        city="Balgach",
        workload="100 %",
        published="2026-11-01",
        description="Disposition",
        keywords=["Spedition", "Disposition"],
    )


def test_old_form_results_are_checked_again(tmp_path) -> None:
    path = tmp_path / "daten.db"
    store = Store(path)
    job = _job()
    store.upsert_job(job, now=now_iso())
    store.update_job(job.id, has_form=0, form_checked=1)
    store.meta_set("form_check_version", "1")

    again = Store(path)
    assert again.get_job(job.id)["form_checked"] == 0
    assert again.meta_get("form_check_version") == FORM_CHECK_VERSION


def test_contact_email_is_cleaned_before_it_is_stored(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    job = _job()
    store.upsert_job(job, now=now_iso())
    store.update_job(job.id, contact_email="mailto: dominik.kung@hilti.com")
    assert store.get_job(job.id)["contact_email"] == "dominik.kung@hilti.com"
    # Auch beim Einlesen aus der Ablage bleibt die Adresse sauber.
    assert Job.from_row(store.get_job(job.id)).contact_address() == (
        "dominik.kung@hilti.com"
    )
    # Ein alter Eintrag mit «mailto:» wird beim naechsten Start bereinigt.
    with store._db() as db:
        db.execute(
            "UPDATE jobs SET contact_email = ? WHERE id = ?",
            ("mailto: dominik.kung@hilti.com", job.id),
        )
    again = Store(tmp_path / "daten.db")
    assert again.get_job(job.id)["contact_email"] == "dominik.kung@hilti.com"
    assert again.list_jobs()[0]["contact_email"] == "dominik.kung@hilti.com"
    # Auch beim Einfuegen einer neuen Stelle wird die Adresse bereinigt.
    fresh = _job("2")
    fresh.contact_email = "mailto: daniel.kung@hilti.com"
    again.upsert_job(fresh, now=now_iso())
    assert again.get_job(fresh.id)["contact_email"] == "daniel.kung@hilti.com"


def test_old_salary_verdict_against_a_clear_request_is_corrected(tmp_path) -> None:
    # Eine alte Zeile trägt noch «nein», obwohl das Inserat klar fragt.
    # Beim Öffnen der Ablage wird der Befund berichtigt.
    path = tmp_path / "daten.db"
    store = Store(path)
    asked = _job("1")
    store.upsert_job(asked, now=now_iso())
    store.update_job(
        asked.id,
        description=(
            "Bitte Referenz «Mitarbeiter/in Einkauf» im Betreff und deine "
            "Gehaltsvorstellung angeben."
        ),
        salary_ask="nein",
    )
    plain = _job("2")
    store.upsert_job(plain, now=now_iso())
    store.update_job(
        plain.id, description="Wir bieten einen fairen Lohn.", salary_ask="nein"
    )

    again = Store(path)

    assert again.get_job(asked.id)["salary_ask"] == "ja"
    # Eine blosse Nennung lässt «nein» stehen.
    assert again.get_job(plain.id)["salary_ask"] == "nein"


def test_deleted_application_takes_its_replies_with_it(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    job = _job()
    store.upsert_job(job, now=now_iso())
    app_id = store.add_application(job.id, "spedition", "Betreff", "Text")
    store.add_reply(
        app_id, "<1@example.ch>", "2026-12-01T08:00:00", "a@b.ch", "Betreff", "info", "Text"
    )
    assert store.replies_for(app_id)
    assert store.delete_application(app_id) == job.id
    assert store.get_application(app_id) is None
    assert store.replies_for(app_id) == []
    assert store.delete_application(app_id) == ""


def test_jobs_for_expiry_check_starts_with_the_oldest(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    for number, published in (
        ("1", "2026-11-01"),
        ("2", "2026-10-01"),
        ("3", "2026-12-01"),
    ):
        store.upsert_job(
            Job(
                id=f"ostjob:{number}",
                source="ostjob",
                source_id=number,
                title=f"Stelle {number}",
                company="Muster AG",
                published=published,
            ),
            now="2026-11-19T08:00:00+00:00",
        )

    order = [row["id"] for row in store.jobs_for_expiry_check(limit=10)]
    assert order == ["ostjob:2", "ostjob:1", "ostjob:3"]
    # Geprueftes wandert nach hinten, damit jede Zeile einmal dran kommt.
    store.update_job("ostjob:2", expiry_checked_at="2026-11-19T09:00:00+00:00")
    order = [row["id"] for row in store.jobs_for_expiry_check(limit=10)]
    assert order == ["ostjob:1", "ostjob:3", "ostjob:2"]


def test_upsert_job_only_new_once(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    assert store.upsert_job(_job(), now=now_iso()) is True
    assert store.upsert_job(_job(), now=now_iso()) is False
    rows = store.list_jobs()
    assert len(rows) == 1
    assert rows[0]["status"] == "neu"


def test_job_form_fields_default_and_update(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    store.upsert_job(_job(), now=now_iso())
    row = store.get_job("ostjob:1")
    assert row["has_form"] == 0
    assert row["form_checked"] == 0
    store.update_job("ostjob:1", has_form=1, form_checked=1)
    row = store.get_job("ostjob:1")
    assert row["has_form"] == 1
    assert row["form_checked"] == 1
    assert Job.from_row(row).has_form is True


def test_job_analysis_and_status(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    store.upsert_job(_job(), now=now_iso())
    store.set_job_analysis("ostjob:1", 3, "spedition", ["Spedition", "Disposition"])
    store.update_job("ostjob:1", status="beworben")
    row = store.get_job("ostjob:1")
    assert row["score"] == 3
    assert row["template_id"] == "spedition"
    assert "Disposition" in row["keywords"]
    assert row["status"] == "beworben"
    assert store.job_counts()["beworben"] == 1


def test_application_lifecycle(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    store.upsert_job(_job(), now=now_iso())
    app_id = store.add_application(
        "ostjob:1", "spedition", "Betreff", "Text", status="entwurf", created_at=now_iso()
    )
    application = store.get_application(app_id)
    assert application["company"] == "Muster AG"
    assert store.application_by_job("ostjob:1")["id"] == app_id

    store.update_application(app_id, status="gesendet", sent_at="2026-11-05T08:00:00+00:00")
    assert store.list_applications(status="gesendet")
    assert store.application_counts()["gesendet"] == 1
    assert store.active_applications()[0]["title"] == "Speditionskaufmann"

    store.update_application(app_id, status="absage", archived_at=now_iso())
    assert store.application_counts()["absage"] == 1
    assert store.active_applications() == []


def test_application_tracking_code(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    store.upsert_job(_job(), now=now_iso())
    app_id = store.add_application(
        "ostjob:1", "spedition", "B", "T", tracking="AA-7K4P-Q9XM-3TRZ"
    )
    assert store.get_application(app_id)["tracking"] == "AA-7K4P-Q9XM-3TRZ"
    assert store.application_by_tracking("AA-7K4P-Q9XM-3TRZ")["id"] == app_id
    assert store.application_by_tracking("AA-ZZZZ-ZZZZ-ZZZZ") is None
    # Ohne Kennung darf keine alte Bewerbung ohne Kennung herausfallen.
    assert store.application_by_tracking("") is None


def test_list_applications_filters_several_statuses(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    store.upsert_job(_job(), now=now_iso())
    sent = store.add_application(
        "ostjob:1", "spedition", "A", "Text", status="gesendet"
    )
    rejected = store.add_application(
        "ostjob:1", "spedition", "B", "Text", status="absage"
    )
    store.add_application("ostjob:1", "spedition", "C", "Text", status="entwurf")

    combined = store.list_applications(statuses=["gesendet", "absage"])
    assert {row["id"] for row in combined} == {sent, rejected}
    assert [row["id"] for row in store.list_applications(statuses=["absage"])] == [
        rejected
    ]
    # Ohne Häkchen bleibt die ganze Liste stehen.
    assert len(store.list_applications(statuses=[])) == 3
    assert len(store.list_applications()) == 3


def test_due_follow_ups_after_two_weeks(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    store.upsert_job(_job(), now=now_iso())
    app_id = store.add_application("ostjob:1", "spedition", "Betreff", "Text")
    recent = date.today() - timedelta(days=5)
    store.update_application(app_id, status="gesendet", sent_at=recent.isoformat())
    assert store.due_follow_ups(14) == []

    old = date.today() - timedelta(days=15)
    store.update_application(app_id, sent_at=old.isoformat())
    due = store.due_follow_ups(14)
    assert len(due) == 1

    store.update_application(app_id, status="nachgefasst", follow_up_at=now_iso())
    assert store.due_follow_ups(14) == []


def test_replies_are_deduplicated(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    store.upsert_job(_job(), now=now_iso())
    app_id = store.add_application("ostjob:1", "spedition", "Betreff", "Text")
    assert store.add_reply(app_id, "m1", now_iso(), "hr@muster.ch", "Absage", "absage", "…")
    assert not store.add_reply(app_id, "m1", now_iso(), "hr@muster.ch", "Absage", "absage", "…")
    assert len(store.replies_for(app_id)) == 1


def test_meta_and_events(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    store.meta_set("letzter_lauf", "2026-11-18T07:30:00+00:00")
    assert store.meta_get("letzter_lauf").startswith("2026-11-18")
    store.log("lauf", "Test")
    assert store.events()[0]["message"] == "Test"
    # Ohne eigenen Zeitpunkt bekommt der Eintrag den jetzigen.
    assert store.events()[0]["at"].startswith("20")
    store.log("lauf", "Alt", at="2026-11-18T07:30:00+00:00")
    assert store.events()[0]["at"] == "2026-11-18T07:30:00+00:00"


def test_old_info_replies_get_the_answer_status(tmp_path) -> None:
    path = tmp_path / "daten.db"
    store = Store(path)
    store.upsert_job(_job())
    application_id = store.add_application(
        "ostjob:1", "spedition", "Betreff", "Text", status="gesendet"
    )
    store.update_application(application_id, reply_kind="info")
    # Ablage erneut oeffnen: die Migration zieht den Status nach.
    reopened = Store(path)
    assert reopened.get_application(application_id)["status"] == "info"
    assert [row["id"] for row in reopened.list_applications(statuses=["info"])] == [
        application_id
    ]


def test_replies_store_the_whole_mail_and_stay_unread_until_opened(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    job = Job(id="ostjob:1", source="ostjob", source_id="1", title="T", company="C")
    store.upsert_job(job)
    application_id = store.add_application(job.id, "spedition", "Betreff", "Text")
    long_body = "Zeile\n" * 400
    assert store.add_reply(
        application_id, "m1", "2026-11-18T09:00:00Z", "hr@firma.ch",
        "Einladung", "einladung", "kurz", body=long_body,
    )
    replies = store.replies_for(application_id)
    assert replies[0]["body"] == long_body
    assert replies[0]["seen"] == 0
    assert store.unseen_by_application() == {application_id: 1}
    assert store.reply_counts() == {application_id: 1}

    assert store.mark_replies_seen(application_id) == 1
    assert store.unseen_by_application() == {}
    assert store.replies_for(application_id)[0]["seen"] == 1
    # Zweite Mail kommt an: wieder ungelesen.
    assert store.add_reply(
        application_id, "m2", "2026-11-19T09:00:00Z", "hr@firma.ch",
        "Absage", "absage", "kurz", body="Leider abgesagt.",
    )
    assert store.unseen_by_application() == {application_id: 1}
    assert store.reply_counts() == {application_id: 2}


def test_unseen_total_counts_only_unread_replies(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    job = Job(id="ostjob:1", source="ostjob", source_id="1", title="T", company="C")
    store.upsert_job(job)
    first = store.add_application(job.id, "spedition", "Betreff", "Text")
    second = store.add_application(job.id, "lager", "Betreff", "Text")
    store.add_reply(first, "m1", "2026-11-18T09:00:00Z", "a@firma.ch", "Antwort", "info", "")
    store.add_reply(second, "m2", "2026-11-18T10:00:00Z", "b@firma.ch", "Antwort", "info", "")
    store.add_reply(second, "m3", "2026-11-18T11:00:00Z", "b@firma.ch", "Antwort", "info", "")
    assert store.unseen_total() == 3
    store.mark_replies_seen(first)
    assert store.unseen_total() == 2
    store.mark_replies_seen(second)
    assert store.unseen_total() == 0


def test_job_stores_street_postcode_and_email(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    job = Job(
        id="ostjob:9",
        source="ostjob",
        source_id="9",
        title="Speditionskaufmann",
        company="Muster AG",
        city="Balgach",
        zip="9436",
        street="Bahnhofstrasse 12",
        contact_email="bewerbung@muster.ch",
        contact_name="Frau Meier",
    )
    assert store.upsert_job(job) is True
    row = store.get_job(job.id)
    assert row["street"] == "Bahnhofstrasse 12"
    assert row["zip"] == "9436"
    assert row["contact_email"] == "bewerbung@muster.ch"
    assert row["contact_name"] == "Frau Meier"
    # Adresse laesst sich nachtragen und in der Suche finden.
    store.update_job(job.id, street="Neue Strasse 7")
    assert store.get_job(job.id)["street"] == "Neue Strasse 7"
    assert [item["id"] for item in store.list_jobs(search="Neue Strasse")] == [job.id]
    assert [item["id"] for item in store.list_jobs(search="9436")] == [job.id]


def test_only_unclassified_unread_replies_need_attention(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    job = Job(id="ostjob:1", source="ostjob", source_id="1", title="T", company="C")
    store.upsert_job(job)
    application_id = store.add_application(job.id, "spedition", "Betreff", "Text")
    store.add_reply(
        application_id, "m1", "2026-11-18T09:00:00Z", "hr@firma.ch",
        "Ihre Bewerbung", "info", "kurz",
    )
    store.add_reply(
        application_id, "m2", "2026-11-18T10:00:00Z", "hr@firma.ch",
        "Absage", "absage", "kurz",
    )
    # Nur die unklare Antwort blinkt, die Absage ist bereits zugeordnet.
    assert store.unclassified_by_application() == {application_id: 1}
    # Angeschaut: das Blinken hoert auf.
    store.mark_replies_seen(application_id)
    assert store.unclassified_by_application() == {}
    assert store.unseen_total() == 0


def test_latest_reply_can_be_classified_afterwards(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    job = Job(id="ostjob:1", source="ostjob", source_id="1", title="T", company="C")
    store.upsert_job(job)
    application_id = store.add_application(job.id, "spedition", "Betreff", "Text")
    store.add_reply(
        application_id, "m1", "2026-11-18T09:00:00Z", "hr@firma.ch",
        "Ihre Bewerbung", "info", "kurz",
    )
    assert store.set_reply_kind(application_id, "zusage") is True
    replies = store.replies_for(application_id)
    assert replies[-1]["kind"] == "zusage"
    # Zugeordnet heisst: kein Blinken mehr, auch wenn die Mail ungelesen ist.
    assert store.unclassified_by_application() == {}
    assert store.unseen_total() == 1


def test_job_remembers_failed_contact_lookups(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    job = Job(id="ostjob:5", source="ostjob", source_id="5", title="T", company="C")
    store.upsert_job(job)
    assert store.get_job("ostjob:5")["contact_tried_for"] == ""
    assert store.get_job("ostjob:5")["contact_tried_at"] == ""
    store.update_job(
        "ostjob:5",
        contact_tried_at="2026-11-19T08:00:00+00:00",
        contact_tried_for="zip",
    )
    row = store.get_job("ostjob:5")
    assert row["contact_tried_for"] == "zip"
    assert row["contact_tried_at"].startswith("2026-11-19")


def test_upsert_fills_missing_job_fields(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    first = Job(
        id="ostjob:7",
        source="ostjob",
        source_id="7",
        title="Speditionskaufmann",
        company="",
        city="",
    )
    assert store.upsert_job(first) is True
    second = Job(
        id="ostjob:7",
        source="ostjob",
        source_id="7",
        title="Anderer Titel",
        company="Muster AG",
        city="Balgach",
        contact_name="Frau Meier",
        contact_email="hr@muster.ch",
    )
    assert store.upsert_job(second) is False
    row = store.get_job("ostjob:7")
    # Bestehendes bleibt, Leeres wird aus der neuen Portalantwort ergaenzt.
    assert row["title"] == "Speditionskaufmann"
    assert row["company"] == "Muster AG"
    assert row["city"] == "Balgach"
    assert row["contact_name"] == "Frau Meier"
    assert row["contact_email"] == "hr@muster.ch"


def test_delete_job_removes_the_row(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    job = Job(id="ostjob:9", source="ostjob", source_id="9", title="Alt", company="X")
    store.upsert_job(job)
    assert store.delete_job("ostjob:9") is True
    assert store.get_job("ostjob:9") is None
    assert store.delete_job("ostjob:9") is False


def test_newest_job_day_names_todays_date(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    older = "2026-11-18T08:00:00+00:00"
    newer = "2026-11-19T08:00:00+00:00"
    store.upsert_job(_job("1"), now=older)
    store.upsert_job(_job("2"), now=newer)
    store.upsert_job(_job("3"), now=newer)

    assert store.newest_job_day() == datetime.now().date().isoformat()
    # Beide Funde des Tages, der ältere Tag bleibt aussen vor.
    rows = store.list_jobs(first_seen_day="2026-11-19")
    assert {row["id"] for row in rows} == {"ostjob:2", "ostjob:3"}
    assert store.list_jobs(first_seen_day="2026-11-18")
    assert store.list_jobs() and len(store.list_jobs()) == 3


def test_expired_job_leaves_list_and_counts(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    job = _job()
    store.upsert_job(job, now="2026-11-19T08:00:00+00:00")
    assert store.job_counts() == {"neu": 1}

    store.update_job(job.id, expired_at="2026-11-20T08:00:00+00:00")

    # Aus der Liste und den Kennzahlen weg, fuer die Bewerbung aber da.
    assert store.list_jobs() == []
    assert store.job_counts() == {}
    assert store.get_job(job.id) is not None


def test_job_found_again_returns_to_the_list(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    job = _job()
    store.upsert_job(job, now="2026-11-19T08:00:00+00:00")
    store.update_job(job.id, expired_at="2026-11-20T08:00:00+00:00")
    assert store.list_jobs() == []

    # Die Anzeige ist wieder online und taucht in der Suche auf.
    assert store.upsert_job(job, now="2026-11-21T08:00:00+00:00") is False
    assert [row["id"] for row in store.list_jobs()] == [job.id]


def test_newest_job_count_counts_the_finds_of_a_day(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    store.upsert_job(_job("1"), now="2026-11-18T08:00:00+00:00")
    store.upsert_job(_job("2"), now="2026-11-19T08:00:00+00:00")
    store.upsert_job(_job("3"), now="2026-11-19T08:00:00+00:00")
    store.update_job("ostjob:3", expired_at="2026-11-20T08:00:00+00:00")

    # Nur die Funde des Tages, und ohne die abgelaufene Anzeige.
    assert store.newest_job_count("2026-11-19") == 1
    assert store.newest_job_count("2026-11-18") == 1
    assert Store(tmp_path / "leer.db").newest_job_count("2026-11-19") == 0


def test_newest_job_count_drops_handled_jobs(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    for number in ("1", "2", "3"):
        store.upsert_job(_job(number), now="2026-11-19T08:00:00+00:00")
    # Alle drei Funde zählen mit, auch die ohne Passung.
    store.update_job("ostjob:3", status="ohne_passung")
    assert store.newest_job_count("2026-11-19") == 3

    # Bearbeitet: die Stelle verlässt die Zahl.
    store.update_job("ostjob:1", status="beworben")
    assert store.newest_job_count("2026-11-19") == 2
    store.update_job("ostjob:2", status="ignoriert")
    assert store.newest_job_count("2026-11-19") == 1


def test_run_report_roundtrips(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    assert store.run_report() == {}
    store.meta_set("letzter_lauf_bericht", '{"found": 3, "new": 1}')
    assert store.run_report()["found"] == 3
    # Kaputter Inhalt darf die Uebersicht nicht sprengen.
    store.meta_set("letzter_lauf_bericht", "kaputt")
    assert store.run_report() == {}


def test_newest_job_count_adds_up_the_runs_of_the_day(tmp_path) -> None:
    # Zwei Läufe am selben Tag: morgens um 1 drei Stellen, morgens um 6 zwei
    # weitere. Die Kachel zählt alle fünf, nicht nur den letzten Lauf.
    store = Store(tmp_path / "daten.db")
    for number in ("1", "2", "3"):
        store.upsert_job(_job(number), now="2026-11-19T01:00:00+00:00")
    assert store.newest_job_count("2026-11-19") == 3

    for number in ("4", "5"):
        store.upsert_job(_job(number), now="2026-11-19T06:00:00+00:00")
    assert store.newest_job_count("2026-11-19") == 5

    # Ein neuer Tag beginnt bei 0.
    assert store.newest_job_count("2026-11-20") == 0


def test_newest_job_count_matches_the_new_list(tmp_path) -> None:
    # Die Kachel «Neue Stellen» zählt wie die Liste unter «Neu»: offene Funde
    # des Tages, ohne die bereits bearbeiteten Anzeigen.
    store = Store(tmp_path / "daten.db")
    for number in ("1", "2", "3"):
        store.upsert_job(_job(number), now="2026-11-19T08:00:00+00:00")
    assert store.newest_job_count("2026-11-19") == 3

    store.update_job("ostjob:1", status="beworben")
    assert store.newest_job_count("2026-11-19") == 2

    store.update_job("ostjob:2", status="ignoriert")
    assert store.newest_job_count("2026-11-19") == 1


def test_delete_jobs_filters_by_source_and_date(tmp_path) -> None:
    """Einstellungen > Datenbank: Stellen nach Herkunft und Aufnahmedatum."""
    store = Store(tmp_path / "daten.db")
    first = _job("1")
    store.upsert_job(first, now="2026-11-01T10:00:00+00:00")
    second = _job("2")
    second.id = "jobscout24:2"
    second.source = "jobscout24"
    second.source_id = "2"
    store.upsert_job(second, now="2026-12-01T10:00:00+00:00")

    assert store.count_jobs(source="jobscout24") == 1
    assert store.count_jobs(source="ostjob") == 1
    assert store.count_jobs(start="2026-11-15", end="2026-12-31") == 1
    assert store.count_jobs(start="2026-12-02") == 0
    # Beide Grenzen zusammen: nur der Dezember-Datensatz.
    assert store.delete_jobs(start="2026-11-15", end="2026-12-31") == 1
    assert store.get_job(second.id) is None
    assert store.get_job(first.id) is not None


def test_delete_jobs_by_status_and_removes_linked_application(tmp_path) -> None:
    """Ignorierte Stellen löschen - ohne verwaiste Bewerbung."""
    store = Store(tmp_path / "daten.db")
    job = _job("1")
    store.upsert_job(job, now="2026-11-01T10:00:00+00:00")
    store.update_job(job.id, status="ignoriert")
    app_id = store.add_application(job.id, "", "Bewerbung", "Text")
    assert app_id > 0
    assert store.count_jobs(status="ignoriert") == 1
    assert store.count_jobs(status="passend") == 0

    assert store.delete_jobs(status="ignoriert") == 1
    assert store.get_job(job.id) is None
    assert store.application_by_job(job.id) is None
    # Das Protokoll bleibt als Nachweis bestehen.
    assert store.count_jobs() == 0


def test_delete_jobs_without_matches_deletes_nothing(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    store.upsert_job(_job("1"), now="2026-11-01T10:00:00+00:00")
    assert store.delete_jobs(source="jobscout24") == 0
    assert store.count_jobs() == 1
