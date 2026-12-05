"""Firmenwebsite: Domain, Text und Auszug fuer Anschreiben und Mail."""

from __future__ import annotations

from time import monotonic, sleep

from autoapplication.core.company import (
    SEARCH_CANDIDATES,
    UNIT_CANDIDATES,
    SEARCH_TIMEOUT,
    TIMEOUT,
    about_link,
    company_domain,
    company_profile,
    company_profile_with_source,
    page_summary,
    readable,
    search_company_site,
    sitemap_unit,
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
        return (
            "<html><head><title>Muster Logistik AG</title></head>"
            "<body>Muster Logistik baut Foerderbaender.</body></html>"
        )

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
        "https://raphael-sg.ch/": (
            '<html><head><meta http-equiv="refresh" '
            'content="0; URL=https://raphael-sg.ch/2018/index.php"></head>'
            "<body></body></html>"
        ),
        "https://raphael-sg.ch/2018/index.php": (
            "<html><body><p>Im Raphael koennen Sie Ihr Leben gemäss Ihren "
            "Moeglichkeiten mitgestalten.</p></body></html>"
        ),
    }
    job = _job(
        company="Wohnheimgenossenschaft Raphael",
        contact_email="info@raphael-sg.ch",
    )
    text, source = company_profile_with_source(
        job, fetcher=lambda url: pages.get(url, "")
    )
    assert "mitgestalten" in text
    assert source == "https://raphael-sg.ch/2018/index.php"


def _rss(*links: str) -> str:
    items = "".join(
        f"<item><title>Treffer</title><link>{link}</link></item>" for link in links
    )
    return f"<rss><channel>{items}</channel></rss>"


def test_search_finds_the_site_when_the_known_domain_has_no_text() -> None:
    page = (
        "<html><head><title>Raphael</title></head><body><p>Im Raphael "
        "koennen Sie Ihr Leben gemäss Ihren Moeglichkeiten mitgestalten.</p>"
        "</body></html>"
    )

    def fetcher(url: str) -> str:
        if "bing.com/search" in url:
            return _rss("https://www.raphael-sg.ch/2018/index.php")
        if "raphael-sg.ch" in url:
            return page
        return ""

    job = _job(
        company="Wohnheimgenossenschaft Raphael",
        city="Heerbrugg",
        contact_email="",
        raw={},
    )
    text, source = company_profile_with_source(job, fetcher=fetcher)
    assert "mitgestalten" in text
    assert "raphael-sg.ch" in source


def test_search_without_a_matching_page_invents_nothing() -> None:
    def fetcher(url: str) -> str:
        if "bing.com/search" in url:
            return _rss("https://fremd.example/")
        if "fremd.example" in url:
            return "<html><body><p>NW Natural Gas in The Dalles.</p></body></html>"
        return ""

    job = _job(
        company="Wohnheimgenossenschaft Raphael",
        city="Heerbrugg",
        contact_email="",
        raw={},
    )
    assert company_profile_with_source(job, fetcher=fetcher) == ("", "")


def test_blocked_search_service_does_not_stall_the_draft() -> None:
    calls: list[tuple[str, float]] = []

    def fetcher(url: str, timeout: float) -> str:
        # Ein blockierter Dienst antwortet nicht; urlopen gibt nach der Frist auf.
        calls.append((url, timeout))
        raise TimeoutError("Zeit abgelaufen")

    job = _job(
        company="Wohnheimgenossenschaft Raphael",
        city="Heerbrugg",
        contact_email="",
        raw={},
    )
    started = monotonic()
    assert company_profile_with_source(job, fetcher=fetcher) == ("", "")
    assert monotonic() - started < 1.0
    # Nur die Suche wird gefragt, und zwar mit eigener kurzer Frist.
    assert len(calls) == 1
    assert calls[0][1] <= SEARCH_TIMEOUT < TIMEOUT


def test_search_checks_at_most_two_candidates() -> None:
    calls: list[tuple[str, float]] = []

    def fetcher(url: str, timeout: float) -> str:
        calls.append((url, timeout))
        if "bing.com/search" in url:
            return _rss(
                "https://eins.example/",
                "https://zwei.example/",
                "https://drei.example/",
                "https://vier.example/",
            )
        raise TimeoutError("Zeit abgelaufen")

    job = _job(
        company="Wohnheimgenossenschaft Raphael",
        city="Heerbrugg",
        contact_email="",
        raw={},
    )
    assert search_company_site(job, fetcher) == ("", "")
    visits = [url for url, _ in calls if "bing.com/search" not in url]
    assert visits == ["https://eins.example/", "https://zwei.example/"]
    assert all(timeout <= SEARCH_TIMEOUT for _, timeout in calls)


def test_search_path_stays_within_its_budget() -> None:
    calls: list[str] = []

    def fetcher(url: str, timeout: float) -> str:
        calls.append(url)
        # Jede Anfrage fuellt die Frist voll aus - wie ein haengender Dienst.
        sleep(timeout)
        if "bing.com/search" in url:
            return _rss(
                "https://eins.example/",
                "https://zwei.example/",
                "https://drei.example/",
            )
        return ""

    job = _job(
        company="Wohnheimgenossenschaft Raphael",
        city="Heerbrugg",
        contact_email="",
        raw={},
    )
    started = monotonic()
    found = search_company_site(job, fetcher, timeout=0.05, budget=0.12)
    elapsed = monotonic() - started
    assert found == ("", "")
    # Das Budget deckelt den ganzen Pfad, nicht nur die einzelne Anfrage.
    assert elapsed < 0.12 + 0.2
    assert len(calls) >= 1


def test_about_link_ignores_news_teasers() -> None:
    # Kantonale Portale verlinken Meldungen mit dem ganzen Teaser als Linktext.
    html = (
        '<a href="/news/bodenpolitik.html">27.11.2026 Wirtschaftsstandort mit '
        "aktiver Bodenpolitik stärken Unternehmen sollen im Kanton St.Gallen "
        "künftig einfacher und schneller geeignete Flächen finden.</a>"
    )
    assert about_link(html, "https://www.sg.ch/") == ""


def _portal() -> dict[str, str]:
    return {
        "https://sg.ch/": (
            "<html><head><title>Portal Kanton St.Gallen | sg.ch</title>"
            '<meta name="description" content="Website des Kantons St.Gallen">'
            "</head><body>"
            '<a href="/news/bodenpolitik.html">'
            "27.11.2026 Wirtschaftsstandort mit aktiver Bodenpolitik stärken "
            "Unternehmen sollen im Kanton St.Gallen künftig einfacher und "
            "schneller geeignete Flächen für ihre Entwicklung finden.</a>"
            "<p>Der Kanton St.Gallen fördert die aktive Bodenpolitik, um "
            "Unternehmen schneller geeignete Flächen für ihre Entwicklung "
            "anzubieten und damit den Wirtschaftsstandort zu stärken.</p>"
            "</body></html>"
        ),
        "https://sg.ch/news/bodenpolitik.html": (
            "<html><body><p>Der Kanton St.Gallen fördert die aktive "
            "Bodenpolitik.</p></body></html>"
        ),
    }


def test_unrelated_portal_news_is_no_company_profile() -> None:
    # Die Domain sg.ch gehoert dem Kanton, die Stelle dem RAV Heerbrugg:
    # dessen Meldungen sagen nichts ueber den Job.
    job = _job(
        title="Personalberater RAV Heerbrugg",
        company="RAV Heerbrugg",
        city="Heerbrugg",
        contact_email="info@sg.ch",
        raw={},
    )
    pages = _portal()
    assert company_profile_with_source(job, fetcher=lambda url: pages.get(url, "")) == (
        "",
        "",
    )


def test_portal_news_yields_to_the_unit_page_of_the_job() -> None:
    job = _job(
        title="Personalberater RAV Heerbrugg",
        company="RAV Heerbrugg",
        city="Heerbrugg",
        contact_email="info@sg.ch",
        raw={},
    )
    pages = _portal()
    pages["https://sg.ch/"] = pages["https://sg.ch/"].replace(
        "</body>",
        '<a href="/rav/heerbrugg.html">RAV Heerbrugg</a></body>',
    )
    pages["https://sg.ch/rav/heerbrugg.html"] = (
        "<html><body><p>Die RAV unterstuetzen Stellensuchende bei der "
        "Stellensuche und beraten sie persoenlich.</p></body></html>"
    )
    text, source = company_profile_with_source(
        job, fetcher=lambda url: pages.get(url, "")
    )
    assert "RAV unterstuetzen" in text
    assert "Bodenpolitik" not in text
    assert source == "https://sg.ch/rav/heerbrugg.html"


def _urlset(*links: str) -> str:
    urls = "".join(f"<url><loc>{link}</loc></url>" for link in links)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f"{urls}</urlset>"
    )


def _portal_job():
    return _job(
        title="Personalberater RAV Heerbrugg",
        company="RAV Heerbrugg",
        city="Heerbrugg",
        contact_email="info@sg.ch",
        raw={},
    )


def test_sitemap_finds_the_unit_page_of_a_portal() -> None:
    pages = _portal()
    pages["https://sg.ch/robots.txt"] = (
        "User-agent: *\nDisallow: /g/\nSitemap: https://sg.ch/sitemap.xml\n"
    )
    pages["https://sg.ch/sitemap.xml"] = _urlset(
        "https://sg.ch/news/bodenpolitik.html",
        "https://sg.ch/heerbrugg.html",
        "https://sg.ch/politik/rav-wil.html",
        "https://sg.ch/politik/rav-heerbrugg.html",
    )
    pages["https://sg.ch/politik/rav-heerbrugg.html"] = (
        "<html><body><p>Die RAV Heerbrugg unterstuetzen Stellensuchende bei "
        "der Stellensuche und beraten sie persoenlich.</p></body></html>"
    )
    text, source = company_profile_with_source(
        _portal_job(), fetcher=lambda url: pages.get(url, "")
    )
    assert "RAV Heerbrugg unterstuetzen" in text
    assert "Bodenpolitik" not in text
    assert source == "https://sg.ch/politik/rav-heerbrugg.html"


def test_sitemap_page_without_evidence_changes_nothing() -> None:
    pages = _portal()
    pages["https://sg.ch/robots.txt"] = "Sitemap: https://sg.ch/sitemap.xml\n"
    pages["https://sg.ch/sitemap.xml"] = _urlset(
        "https://sg.ch/heerbrugg.html",
        "https://sg.ch/politik/rav-heerbrugg.html",
    )
    # Die blosse Ortsseite traegt nur den Ort, die RAV-Seite nennt den RAV nicht.
    pages["https://sg.ch/heerbrugg.html"] = (
        "<html><body><p>Heerbrugg ist ein Dorf im St.Galler Rheintal.</p>"
        "</body></html>"
    )
    pages["https://sg.ch/politik/rav-heerbrugg.html"] = (
        "<html><body><p>Der Kanton St.Gallen fördert die aktive "
        "Bodenpolitik.</p></body></html>"
    )
    assert company_profile_with_source(
        _portal_job(), fetcher=lambda url: pages.get(url, "")
    ) == ("", "")


def test_sitemap_checks_at_most_two_pages() -> None:
    pages = _portal()
    calls: list[str] = []
    pages["https://sg.ch/robots.txt"] = "Sitemap: https://sg.ch/sitemap.xml\n"
    names = ["rav-heerbrugg", "rav-wil", "rav-wattwil", "rav-sargans"]
    pages["https://sg.ch/sitemap.xml"] = _urlset(
        *[f"https://sg.ch/politik/{name}.html" for name in names]
    )
    for name in names:
        pages[f"https://sg.ch/politik/{name}.html"] = (
            "<html><body><p>Der Kanton St.Gallen informiert hier über ein "
            "Amt und seine Dienstleistungen.</p></body></html>"
        )

    def fetcher(url: str) -> str:
        calls.append(url)
        return pages.get(url, "")

    assert company_profile_with_source(_portal_job(), fetcher=fetcher) == ("", "")
    visited = [url for url in calls if "/politik/" in url]
    assert len(visited) == UNIT_CANDIDATES


def test_sitemap_path_stays_within_its_budget() -> None:
    calls: list[str] = []

    def fetcher(url: str, timeout: float) -> str:
        calls.append(url)
        # Ein haengendes Portal: jede Anfrage fuellt die Frist voll aus.
        sleep(timeout)
        return ""

    html = _portal()["https://sg.ch/"]
    started = monotonic()
    found = sitemap_unit(
        _portal_job(), html, "https://sg.ch", fetcher, timeout=0.05, budget=0.12
    )
    elapsed = monotonic() - started
    assert found == ("", "")
    # robots.txt, Sitemap und Kandidaten bleiben im Budget.
    assert elapsed < 0.12 + 0.2
    assert len(calls) >= 1
