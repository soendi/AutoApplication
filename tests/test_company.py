"""Firmenwebsite: Domain, Text und Auszug fuer Anschreiben und Mail."""

from __future__ import annotations

from autoapplication.core.company import (
    about_link,
    company_domain,
    company_profile,
    company_profile_with_source,
    page_summary,
    readable,
    short_profile,
    title_terms,
    unit_link,
    without_lists,
)
from autoapplication.core.models import Job


def _job(**changes) -> Job:
    values = dict(
        id="ostjob:1",
        source="ostjob",
        source_id="1",
        title="Speditionskaufmann",
        company="Muster Logistik AG",
        contact_email="bewerbung@muster-logistik.ch",
        url="https://www.ostjob.ch/de/stellen/1",
        apply_url="https://www.ostjob.ch/de/apply/1",
        raw={"company": {"homepage": "https://muster-logistik.ch"}},
    )
    values.update(changes)
    return Job(**values)


def test_domain_comes_from_the_application_address() -> None:
    job = _job()
    assert company_domain(job) == "muster-logistik.ch"


def test_portal_and_free_mail_are_not_read() -> None:
    # Nur das Portal als Quelle: keine Firmenwebsite.
    portal = _job(
        contact_email="",
        url="https://www.ostjob.ch/de/stellen/1",
        apply_url="https://www.ostjob.ch/de/apply/1",
        raw={},
    )
    assert company_domain(portal) == ""
    # Freemail sagt nichts ueber die Firma.
    private = _job(contact_email="bewerbung@gmail.com", raw={}, url="", apply_url="")
    assert company_domain(private) == ""


def test_readable_drops_scripts_and_styles() -> None:
    html = (
        "<html><head><style>body{color:red}</style><script>var x=1;</script>"
        "</head><body><h1>Muster Logistik</h1><p>Wir lagern Zollware.</p>"
        "</body></html>"
    )
    text = readable(html)
    assert "Zollware" in text
    assert "color:red" not in text and "var x" not in text


def test_page_summary_uses_title_and_description() -> None:
    html = (
        "<html><head><title>Muster Logistik AG</title>"
        '<meta name="description" content="Transport und Lager in der Ostschweiz">'
        "</head><body></body></html>"
    )
    summary = page_summary(html)
    assert "Muster Logistik AG" in summary
    assert "Ostschweiz" in summary


def test_about_link_stays_on_the_same_domain() -> None:
    html = (
        '<a href="/kontakt">Kontakt</a>'
        '<a href="https://fremd.example/ueber-uns">Über uns</a>'
    )
    assert about_link(html, "https://muster-logistik.ch") == ""


def test_about_link_finds_the_relative_page() -> None:
    html = (
        '<a href="/kontakt">Kontakt</a>'
        '<a href="/ueber-uns">Über uns</a>'
    )
    assert (
        about_link(html, "https://muster-logistik.ch")
        == "https://muster-logistik.ch/ueber-uns"
    )


def test_profile_reads_homepage_and_about_page() -> None:
    pages = {
        "https://muster-logistik.ch/": (
            "<html><head><title>Muster Logistik AG</title></head><body>"
            "Wir lagern Zollware und disponieren Transporte."
            '<a href="/ueber-uns">Über uns</a></body></html>'
        ),
        "https://muster-logistik.ch/ueber-uns": (
            "<html><body>Seit 1990 in der Ostschweiz zuhause.</body></html>"
        ),
    }
    calls: list[str] = []

    def fetcher(url: str) -> str:
        calls.append(url)
        return pages.get(url, "")

    profile = company_profile(_job(), fetcher=fetcher)
    assert "Zollware" in profile
    assert "Seit 1990" in profile
    assert "muster-logistik.ch" in profile
    assert calls == [
        "https://muster-logistik.ch/",
        "https://muster-logistik.ch/ueber-uns",
    ]


def test_profile_is_read_once_per_domain() -> None:
    calls: list[str] = []
    cache: dict[str, str] = {}

    def fetcher(url: str) -> str:
        calls.append(url)
        return "<html><body>Wir bauen Foerderbaender.</body></html>"

    first = company_profile(_job(), fetcher=fetcher, cache=cache)
    second = company_profile(_job(), fetcher=fetcher, cache=cache)
    assert first == second and "Foerderbaender" in first
    assert len(calls) == 1


def test_unreachable_site_gives_no_profile() -> None:
    cache: dict[str, str] = {}
    profile = company_profile(_job(), fetcher=lambda url: "", cache=cache)
    assert profile == ""
    # Auch das Nichts wird gemerkt: kein zweiter Versuch fuer dieselbe Firma.
    assert cache == {"muster-logistik.ch": ("", "")}


def test_short_profile_cuts_the_text() -> None:
    assert short_profile("x" * 5000) == "x" * 4000


def test_contact_link_beats_the_generic_homepage() -> None:
    # Der Kontaktblock nennt die zustaendige Stelle (awa.sg.ch), die
    # allgemeine Homepage (sg.ch) sagt weniger ueber sie.
    job = _job(
        contact_email="",
        raw={
            "company": {"homepage": "https://www.sg.ch"},
            "contact": 'Fragen: <a href="https://www.awa.sg.ch">AWA</a>',
        },
    )
    assert company_domain(job) == "awa.sg.ch"


def test_profile_follows_the_unit_page_named_in_the_title() -> None:
    pages = {
        "https://muster-logistik.ch/": (
            "<html><body><p>Wir lagern Zollware und disponieren Transporte.</p>"
            '<a href="/gemeinde/heerbrugg.html">Heerbrugg</a>'
            '<a href="/rav/anmeldung.html">RAV Onlineanmeldung</a>'
            '<a href="/rav/standorte.html">RAV Heerbrugg Standorte</a>'
            "</body></html>"
        ),
        "https://muster-logistik.ch/gemeinde/heerbrugg.html": (
            "<html><body><p>Heerbrugg ist ein Ort in der Gemeinde und "
            "gehoert zum Kanton.</p></body></html>"
        ),
        "https://muster-logistik.ch/rav/standorte.html": (
            "<html><body><p>Die RAV unterstuetzen Stellensuchende bei der "
            "Stellensuche und beraten sie persoenlich.</p>"
            "<p>Gemeinde<br />Abtwil<br />RAV St.Gallen<br />Altstaetten<br />"
            "RAV Heerbrugg<br />Amden<br />RAV Rapperswil-Jona</p>"
            "</body></html>"
        ),
    }
    # «RAV» und «Heerbrugg» zusammen schlagen die blosse Ortsseite.
    job = _job(title="Personalberater RAV Heerbrugg")
    text = company_profile(job, fetcher=lambda url: pages.get(url, ""))
    assert "RAV unterstuetzen" in text
    assert "gehoert zum Kanton" not in text
    # Die Standortliste gehoert nicht in den Auszug.
    assert "Abtwil" not in text
    assert "RAV St.Gallen" not in text


def test_source_reports_the_unit_page() -> None:
    pages = {
        "https://muster-logistik.ch/": (
            "<html><body><p>Wir lagern Zollware und disponieren Transporte.</p>"
            '<a href="/rav/standorte.html">RAV Heerbrugg Standorte</a>'
            "</body></html>"
        ),
        "https://muster-logistik.ch/rav/standorte.html": (
            "<html><body><p>Die RAV unterstuetzen Stellensuchende bei der "
            "Stellensuche.</p></body></html>"
        ),
    }
    job = _job(title="Personalberater RAV Heerbrugg")
    text, source = company_profile_with_source(
        job, fetcher=lambda url: pages.get(url, "")
    )
    assert "RAV unterstuetzen" in text
    assert source == "https://muster-logistik.ch/rav/standorte.html"


def test_title_terms_ignore_roles_and_filler_words() -> None:
    terms = title_terms("KÖCHIN / KOCH (W/M/D) 100% mit Schwäche für Süssspeisen")
    assert "mit" not in terms
    assert "fuer" not in terms
    assert "koch" not in terms and "köchin" not in terms
    assert terms["süssspeisen"] == 1


def test_about_link_drops_the_fragment() -> None:
    html = '<a href="https://rea.swiss/rea-ueber-uns/#karriere">Portrait</a>'
    assert (
        about_link(html, "https://rea.swiss/")
        == "https://rea.swiss/rea-ueber-uns/"
    )


def test_unit_link_skips_job_ads() -> None:
    html = '<a href="/jobs/logistiker-efz-truebbach">Logistiker EFZ</a>'
    assert unit_link(html, "https://hpjob.ch/", "Logistiker EFZ") == ""


def test_about_page_beats_a_weak_unit_match() -> None:
    pages = {
        "https://klinik.ch/": (
            "<html><body><p>Willkommen in der Klinik Aadorf.</p>"
            '<a href="/klinik/portrait">Portrait</a>'
            '<a href="/klinik/angebot">Klinik Angebot</a></body></html>'
        ),
        "https://klinik.ch/klinik/portrait": (
            "<html><body><p>Die Klinik behandelt Menschen mit "
            "Essstoerungen und bietet Therapien an.</p></body></html>"
        ),
        "https://klinik.ch/klinik/angebot": (
            "<html><body><p>Unser Angebot umfasst viele Behandlungen.</p>"
            "</body></html>"
        ),
    }
    job = _job(title="Klinik Koch", contact_email="info@klinik.ch")
    text = company_profile(job, fetcher=lambda url: pages.get(url, ""))
    assert "Die Klinik behandelt" in text
    assert "Unser Angebot" not in text


def test_without_lists_drops_location_tables() -> None:
    text = (
        "Die RAV beraten stellensuchende Personen persoenlich.\n"
        "Vorlesen\nGemeinde\nRAV-Standort\nAbtwil\nRAV St.Gallen\n"
        "Alt St. Johann\nRAV Wattwil\n"
        "Die Anmeldung ist online moeglich."
    )
    cleaned = without_lists(text)
    assert "Die RAV beraten stellensuchende Personen persoenlich." in cleaned
    assert "Die Anmeldung ist online moeglich." in cleaned
    assert "Abtwil" not in cleaned and "RAV St.Gallen" not in cleaned


def test_meta_refresh_is_followed_without_javascript() -> None:
    pages = {
        "https://alt.ch/": (
            '<html><head><meta http-equiv="refresh" '
            'content="0; URL=https://alt.ch/2018/index.php"></head>'
            "<body></body></html>"
        ),
        "https://alt.ch/2018/index.php": (
            "<html><body><p>Im Raphael koennen Sie Ihr Leben gemäss Ihren "
            "Moeglichkeiten mitgestalten.</p></body></html>"
        ),
    }
    job = _job(company="Alt AG", contact_email="info@alt.ch")
    text, source = company_profile_with_source(
        job, fetcher=lambda url: pages.get(url, "")
    )
    assert "mitgestalten" in text
    assert source == "https://alt.ch/2018/index.php"
