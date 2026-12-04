"""Firmenwebsite: Domain, Text und Auszug fuer Anschreiben und Mail."""

from __future__ import annotations

from autoapplication.core.company import (
    about_link,
    company_domain,
    company_profile,
    page_summary,
    readable,
    short_profile,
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
    assert cache == {"muster-logistik.ch": ""}


def test_short_profile_cuts_the_text() -> None:
    assert short_profile("x" * 5000) == "x" * 4000
