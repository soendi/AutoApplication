from __future__ import annotations

from autoapplication.core.config import Settings
from autoapplication.core.models import Job
from autoapplication.core.pipeline import (
    Pipeline,
    application_form_links,
    has_application_form,
    has_apply_button,
    mentions_application_action,
)
from autoapplication.core.store import Store


def _job(**overrides) -> Job:
    values: dict = {
        "id": "ostjob:1",
        "source": "ostjob",
        "source_id": "1",
        "title": "Speditionskaufmann",
        "company": "Muster AG",
        "city": "Balgach",
        "published": "2026-11-18",
        "url": "https://www.ostjob.ch/job/speditionskaufmann/1",
        "raw": {"urlApplication": "https://jobs.example/apply/1"},
    }
    values.update(overrides)
    return Job(**values)


def _pipeline(tmp_path, pages: dict[str, str]) -> tuple[Pipeline, Store, list[str]]:
    settings = Settings(tmp_path / "einstellungen.json")
    store = Store(tmp_path / "daten.db")
    calls: list[str] = []

    def fetch(url: str) -> str:
        calls.append(url)
        return pages.get(url, "")

    pipeline = Pipeline(
        settings,
        store,
        page_fetcher=fetch,
        templates_file=tmp_path / "vorlagen.json",
    )
    return pipeline, store, calls


def test_form_with_fields_and_upload_is_detected() -> None:
    html = """
    <form action="/apply" method="post">
      <input type="text" name="name">
      <input type="email" name="email">
      <textarea name="text"></textarea>
      <input type="file" name="cv">
      <p>Bewerbung</p>
    </form>
    """
    assert has_application_form(html)


def test_text_form_with_application_words_is_detected() -> None:
    html = """
    <form>
      <textarea name="message"></textarea>
      <input type="text" name="vorname">
      <input type="text" name="nachname">
      <span>Bewerbung</span>
    </form>
    """
    assert has_application_form(html)


def test_job_page_search_mask_is_not_a_form() -> None:
    html = """
    <form>
      <input type="text" name="search">
      <input type="text" name="place">
      <input type="text" name="type">
    </form>
    """
    assert not has_application_form(html)


def test_login_form_is_not_an_application_form() -> None:
    html = """
    <form>
      <input type="email" name="user">
      <input type="password" name="pw">
      <button>Anmelden</button>
    </form>
    """
    assert not has_application_form(html)


def test_pipeline_marks_job_with_application_form(tmp_path) -> None:
    job = _job()
    pages = {
        "https://jobs.example/apply/1": (
            '<form><textarea name="text"></textarea>'
            '<input type="text" name="name">'
            '<input type="email" name="email">'
            "<p>Bewerbung</p></form>"
        )
    }
    pipeline, store, calls = _pipeline(tmp_path, pages)
    store.upsert_job(job)

    assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
    row = store.get_job(job.id)
    assert row["has_form"] == 1
    assert row["form_checked"] == 1
    assert Job.from_row(row).has_form is True
    assert calls == ["https://jobs.example/apply/1"]


def test_mailto_application_needs_no_page(tmp_path) -> None:
    job = _job(raw={"urlApplication": "mailto:personal@muster.ch"})
    pipeline, store, calls = _pipeline(tmp_path, {})
    store.upsert_job(job)

    assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
    row = store.get_job(job.id)
    assert row["has_form"] == 0
    assert row["form_checked"] == 1
    assert calls == []


def test_embedded_pages_and_apply_buttons_are_found() -> None:
    html = """
    <iframe title="vacancyDetailIFrame"
            src="https://ohws.example/public/v1/jobs/abc"></iframe>
    <iframe src="https://www.googletagmanager.com/ns.html?id=1"></iframe>
    <a class="guide" href="/ratgeber/6/Bewerbung/">Tipps</a>
    <a class="button apply" href="/redirect/abc/ats/">Jetzt bewerben</a>
    """
    assert application_form_links(html, "https://www.ostjob.ch/job/x/1") == [
        "https://ohws.example/public/v1/jobs/abc",
        "https://www.ostjob.ch/redirect/abc/ats/",
    ]


def test_form_behind_embedded_page_is_detected(tmp_path) -> None:
    job = _job(raw={})
    pages = {
        job.url: (
            '<form><input type="text" name="q"></form>'
            '<iframe src="https://ats.example/jobs/abc"></iframe>'
        ),
        "https://ats.example/jobs/abc": (
            '<a class="button apply" href="/redirect/abc/ats/">'
            "Jetzt bewerben</a>"
        ),
        "https://ats.example/redirect/abc/ats/": (
            '<form enctype="multipart/form-data">'
            '<input type="text" name="name">'
            '<input type="file" name="cv">'
            "<p>Bewerbung</p></form>"
        ),
    }
    pipeline, store, calls = _pipeline(tmp_path, pages)
    store.upsert_job(job)

    assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
    row = store.get_job(job.id)
    assert row["has_form"] == 1
    assert "https://ats.example/jobs/abc" in calls


def test_script_built_application_form_is_detected(tmp_path) -> None:
    # abaservices liefert nur eine Huelle: das Formular baut erst ein Skript.
    # Der Knopf «Jetzt Bewerben» steht auf der ganzen Anzeigenseite.
    apply_url = (
        "https://app.jobportal.abaservices.ch/application-process/"
        "Sieber/f0bb5175?jp=CH_MEDIA"
    )
    job = _job(raw={"urlApplication": apply_url})
    pages = {
        job.url: (
            '<div class="vacancy-details-sidebar__action">'
            f'<a href="{apply_url}" class="button button--primary">'
            '<span class="button__label">Jetzt Bewerben</span></a></div>'
            "<p>Die Spezialistentaetigkeit im Bereich Seefracht Export</p>"
        ),
        apply_url: (
            "<html><head>"
            '<meta property="page-type" content="application-process">'
            "<title>Bewerbungsprozess - Sieber Jobs</title>"
            '<script src="https://app.jobportal.abaservices.ch/assets/index.js">'
            "</script></head><body><div id=\"abacus-app\"></div></body></html>"
        ),
    }
    pipeline, store, _calls = _pipeline(tmp_path, pages)
    store.upsert_job(job)

    assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
    row = store.get_job(job.id)
    assert row["has_form"] == 1
    assert row["form_checked"] == 1


def test_apply_button_without_any_fields_counts_as_form(tmp_path) -> None:
    # Der Knopf steht auf der Anzeige, die Seite dahinter kennt kein Feld im
    # HTML: der Weg ins Web ist trotzdem ein Bewerbungsformular.
    target = "https://jobs.example/karriere"
    job = _job(raw={"urlApplication": target})
    pages = {
        job.url: f'<a href="{target}">Jetzt Bewerben</a><p>Anzeige</p>',
        target: "<p>Willkommen bei Muster AG</p>",
    }
    pipeline, store, _calls = _pipeline(tmp_path, pages)
    store.upsert_job(job)

    assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
    assert store.get_job(job.id)["has_form"] == 1


def test_apply_button_label_counts_as_application_action() -> None:
    assert mentions_application_action("<button>Apply</button>")
    assert mentions_application_action(
        '<a class="cta" aria-label="Apply now"></a>'
    )
    assert mentions_application_action("<p>Apply for this job</p>")
    assert not mentions_application_action("<p>Willkommen bei Muster AG</p>")


def test_apply_button_label_is_read_from_the_button_only() -> None:
    # jobscout24: <button>Bewerben</button> mit einem Bild darin.
    assert has_apply_button(
        '<button type="button" data-testid="external-apply-login">'
        'Bewerben<svg width="20"></svg></button>'
    )
    assert has_apply_button("<button>Jetzt bewerben</button>")
    assert has_apply_button("<button>Apply</button>")
    # Der Fliesstext allein ist kein Knopf.
    assert not has_apply_button("<p>Bewerbungen per E-Mail an firmen@muster.ch</p>")
    assert not has_apply_button("<button>Anmelden</button>")


def test_apply_button_on_the_ad_page_marks_the_form(tmp_path) -> None:
    # Die Anzeige selbst nennt die Bewerbung nur als Knopf ohne Link.
    job = _job(raw={})
    pages = {
        job.url: (
            '<h1>Software Engineer D365BC</h1>'
            '<button type="button" data-testid="external-apply-login">'
            'Bewerben<svg width="20"></svg></button>'
        )
    }
    pipeline, store, _calls = _pipeline(tmp_path, pages)
    store.upsert_job(job)

    assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
    assert store.get_job(job.id)["has_form"] == 1


def test_apply_button_beside_an_email_application_is_no_form(tmp_path) -> None:
    job = _job(raw={})
    pages = {
        job.url: (
            "<button>Bewerben</button>"
            "<p>Bewerbungen bitte per E-Mail an personal@muster.ch</p>"
        )
    }
    pipeline, store, _calls = _pipeline(tmp_path, pages)
    store.upsert_job(job)

    assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
    assert store.get_job(job.id)["has_form"] == 0


def test_apply_button_without_link_on_follow_page_marks_form(tmp_path) -> None:
    # Erste Seite «JETZT BEWERBEN», auf der Folgeseite steht «Apply» als
    # Knopf ohne Link; das Formular baut dort erst ein Skript auf.
    target = "https://jobs.example/karriere/1"
    job = _job(raw={"urlApplication": target})
    pages = {
        job.url: f'<a href="{target}">JETZT BEWERBEN</a><p>Anzeige</p>',
        target: (
            "<h1>Senior Infrastructure Engineer</h1>"
            '<button class="apply" aria-label="Apply now">Apply</button>'
        ),
    }
    pipeline, store, calls = _pipeline(tmp_path, pages)
    store.upsert_job(job)

    assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
    assert store.get_job(job.id)["has_form"] == 1
    assert target in calls


def test_apply_word_on_an_email_page_is_not_a_form(tmp_path) -> None:
    # «Apply» als Knopf, daneben aber ausdruecklich «Bewerbung per E-Mail»:
    # dort wird nicht im Formular beantwortet.
    target = "https://jobs.example/kontakt"
    job = _job(raw={"urlApplication": target})
    pages = {
        job.url: f'<a href="{target}">JETZT BEWERBEN</a>',
        target: (
            "<button>Apply</button>"
            "<p>Bewerbungen bitte per E-Mail an personal@muster.ch</p>"
        ),
    }
    pipeline, store, _calls = _pipeline(tmp_path, pages)
    store.upsert_job(job)

    assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
    row = store.get_job(job.id)
    assert row["has_form"] == 0
    assert row["form_checked"] == 1


def test_apply_by_email_link_is_not_a_form(tmp_path) -> None:
    job = _job(raw={})
    pages = {
        job.url: (
            '<a href="mailto:personal@muster.ch">Jetzt bewerben</a>'
            "<p>Anzeige ohne Formular</p>"
        )
    }
    pipeline, store, _calls = _pipeline(tmp_path, pages)
    store.upsert_job(job)

    assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
    assert store.get_job(job.id)["has_form"] == 0


def test_apply_button_to_an_email_page_is_not_a_form(tmp_path) -> None:
    # Der Knopf fuehrt ins Web, dort steht aber nur «Bewerbung per E-Mail»:
    # dann wird nicht im Formular beantwortet.
    target = "https://jobs.example/kontakt"
    job = _job(raw={"urlApplication": target})
    pages = {
        job.url: f'<a href="{target}">Jetzt Bewerben</a><p>Anzeige</p>',
        target: (
            "<p>Bewerbungen bitte per E-Mail an "
            '<a href="mailto:personal@muster.ch">personal@muster.ch</a></p>'
        ),
    }
    pipeline, store, _calls = _pipeline(tmp_path, pages)
    store.upsert_job(job)

    assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
    row = store.get_job(job.id)
    assert row["has_form"] == 0
    assert row["form_checked"] == 1


def test_apply_button_next_to_a_mail_address_stays_a_form(tmp_path) -> None:
    # Ein Mailkontakt im Fussbereich darf den Knopf nicht entwerten.
    target = "https://jobs.example/karriere"
    job = _job(raw={"urlApplication": target})
    pages = {
        job.url: f'<a href="{target}">Jetzt Bewerben</a><p>Anzeige</p>',
        target: (
            '<p>Willkommen bei Muster AG</p>'
            '<a href="/apply/form">Jetzt bewerben</a>'
            "<footer>Fragen? E-Mail an "
            '<a href="mailto:info@muster.ch">info@muster.ch</a></footer>'
        ),
    }
    pipeline, store, _calls = _pipeline(tmp_path, pages)
    store.upsert_job(job)

    assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
    assert store.get_job(job.id)["has_form"] == 1


def test_portal_words_mark_form_without_page(tmp_path) -> None:
    pipeline, store, calls = _pipeline(tmp_path, {})
    for number, word in enumerate(
        ("Bewerberportal", "Bewerbungsportal", "Portal"), start=2
    ):
        job = _job(
            id=f"ostjob:{number}",
            source_id=str(number),
            raw={},
            description=f"Bewerbungen nimmt unser {word} entgegen.",
        )
        store.upsert_job(job)

        assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
        row = store.get_job(job.id)
        assert row["has_form"] == 1
        assert row["form_checked"] == 1
    assert calls == []


def test_unreachable_application_page_is_checked_later(tmp_path) -> None:
    job = _job()
    pipeline, store, _calls = _pipeline(tmp_path, {})
    store.upsert_job(job)

    assert pipeline._mark_form(Job.from_row(store.get_job(job.id))) is False
    row = store.get_job(job.id)
    assert row["has_form"] == 0
    assert row["form_checked"] == 0


class _PortalAi:
    """KI-Attrappe: merkt sich den vorgelegten Text und antwortet fest."""

    def __init__(self, answer: bool) -> None:
        self.answer = answer
        self.texts: list[str] = []

    def application_portal(self, text: str) -> bool:
        self.texts.append(text)
        return self.answer


def test_portal_word_in_pdf_or_image_marks_form(tmp_path, monkeypatch) -> None:
    for number, source in enumerate(("_pdf_text", "_ocr_text"), start=10):
        job = _job(
            id=f"ostjob:{number}",
            source_id=str(number),
            raw={},
            description="Bewerbung bitte einreichen.",
        )
        pipeline, store, _calls = _pipeline(tmp_path, {job.url: "<p>Anzeige</p>"})
        monkeypatch.setattr(
            pipeline, source, lambda job: "Bewerbungen über unser Bewerberportal"
        )
        store.upsert_job(job)

        assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
        row = store.get_job(job.id)
        assert row["has_form"] == 1
        assert row["form_checked"] == 1


def test_ai_portal_check_reads_page_and_marks_form(tmp_path) -> None:
    job = _job(
        raw={},
        description="Bitte bewerben Sie sich über unser Online-System.",
    )
    pages = {job.url: "<p>Bewerbung über unser Online-System</p>"}
    pipeline, store, _calls = _pipeline(tmp_path, pages)
    ai = _PortalAi(True)
    pipeline._ai = ai
    store.upsert_job(job)

    assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
    assert store.get_job(job.id)["has_form"] == 1
    assert ai.texts and "Online-System" in ai.texts[0]


def test_ai_portal_check_can_leave_job_without_form(tmp_path) -> None:
    job = _job(raw={}, description="Bitte per E-Mail bewerben.")
    pipeline, store, _calls = _pipeline(tmp_path, {job.url: "<p>Anzeige</p>"})
    pipeline._ai = _PortalAi(False)
    store.upsert_job(job)

    assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
    assert store.get_job(job.id)["has_form"] == 0
    assert store.get_job(job.id)["form_checked"] == 1


def test_portal_in_pdf_without_page_url_is_checked(tmp_path, monkeypatch) -> None:
    job = _job(
        id="ostjob:20",
        source_id="20",
        raw={},
        url="",
        description="Bewerbung bitte einreichen.",
    )
    pipeline, store, calls = _pipeline(tmp_path, {})
    monkeypatch.setattr(
        pipeline, "_pdf_text", lambda job: "Bewerbungen über unser Bewerberportal"
    )
    store.upsert_job(job)

    assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
    assert store.get_job(job.id)["has_form"] == 1
    assert calls == []


def test_bare_portal_in_pdf_marks_form(tmp_path, monkeypatch) -> None:
    job = _job(
        id="ostjob:21",
        source_id="21",
        raw={},
        url="",
        description="Bewerbung bitte einreichen.",
    )
    pipeline, store, calls = _pipeline(tmp_path, {})
    monkeypatch.setattr(
        pipeline, "_pdf_text", lambda job: "Bewerbungen über unser Portal"
    )
    store.upsert_job(job)

    assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
    assert store.get_job(job.id)["has_form"] == 1
    assert calls == []


def test_apply_link_in_the_button_data_is_a_form(tmp_path) -> None:
    # jobs.ch baut den Knopf «Einfach bewerben» mit Skripten; der Link steht
    # nur als Attribut in der Seite.
    job = _job(raw={}, url="https://www.jobs.ch/de/stellenangebote/detail/1/")
    target = "https://www.jobs.ch/de/application/create/1/"
    pages = {
        job.url: (
            f'<button type="button" data-test="{target}">'
            "<span>Einfach bewerben</span></button>"
        )
    }
    pipeline, store, calls = _pipeline(tmp_path, pages)
    store.upsert_job(job)

    assert application_form_links(pages[job.url], job.url) == [target]
    assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
    assert store.get_job(job.id)["has_form"] == 1
    assert target in calls


def test_apply_link_from_embedded_json_is_a_form(tmp_path) -> None:
    job = _job(raw={}, url="https://jobs.example/job/7")
    pages = {
        job.url: (
            '<script>window.__DATA__ = {"applyUrl":'
            '"https:\\u002F\\u002Fjobs.example\\u002Fapplication\\u002Fcreate\\u002F7\\u002F"}'
            "</script><p>Anzeige</p>"
        )
    }
    pipeline, store, _calls = _pipeline(tmp_path, pages)
    store.upsert_job(job)

    assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
    assert store.get_job(job.id)["has_form"] == 1


def test_external_url_with_company_homepage_is_not_a_form(tmp_path) -> None:
    # jobs.ch nennt in «externalUrl» bei vielen Anzeigen nur die Homepage des
    # Betriebs - das ist kein Bewerbungsweg.
    job = _job(raw={}, url="https://jobs.example/job/8")
    pages = {
        job.url: (
            '<script>window.__DATA__ = {"externalUrl":"https://www.formex.ch"}'
            "</script><p>Anzeige ohne Bewerbungsknopf</p>"
        )
    }
    pipeline, store, _calls = _pipeline(tmp_path, pages)
    store.upsert_job(job)

    assert application_form_links(pages[job.url], job.url) == []
    assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
    assert store.get_job(job.id)["has_form"] == 0


def test_external_url_with_application_target_is_a_form(tmp_path) -> None:
    job = _job(raw={}, url="https://jobs.example/job/9")
    pages = {
        job.url: (
            '<script>window.__DATA__ = {"externalUrl":'
            '"https://apply.refline.ch/452630/0580/index.html?cid=5"}'
            "</script><p>Anzeige</p>"
        )
    }
    pipeline, store, _calls = _pipeline(tmp_path, pages)
    store.upsert_job(job)

    assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
    assert store.get_job(job.id)["has_form"] == 1


def test_consent_iframes_are_not_followed(tmp_path) -> None:
    job = _job(raw={}, url="https://www.jobs.ch/de/stellenangebote/detail/2/")
    page = (
        '<iframe src="https://consent.cookiebot.com/abc/cd.js"></iframe>'
        '<iframe src="https://consent.usercentrics.eu/abc"></iframe>'
        '<iframe src="https://cdn.privacy-mgmt.com/index.html"></iframe>'
        "<p>Anzeige ohne Knopf</p>"
    )
    pages = {job.url: page}
    pipeline, store, calls = _pipeline(tmp_path, pages)
    store.upsert_job(job)

    assert application_form_links(page, job.url) == []
    assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
    assert store.get_job(job.id)["has_form"] == 0
    assert not [url for url in calls if "cookiebot" in url or "usercentrics" in url]


def test_bare_portal_in_page_navigation_does_not_mark_form(tmp_path) -> None:
    # Die Portalseite selbst nennt fast immer «Portal» - das allein ist noch
    # kein Bewerbungsformular.
    job = _job(raw={}, description="Bewerbung bitte per E-Mail.")
    pages = {job.url: "<nav>Portal</nav><p>Anzeige ohne Formular</p>"}
    pipeline, store, _calls = _pipeline(tmp_path, pages)
    store.upsert_job(job)

    assert pipeline._mark_form(Job.from_row(store.get_job(job.id)))
    row = store.get_job(job.id)
    assert row["has_form"] == 0
    assert row["form_checked"] == 1
