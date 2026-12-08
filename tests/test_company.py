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
    describe,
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


def test_search_skips_a_single_surname_and_takes_the_company_domain() -> None:
    # Bing liefert zu «Hänel & Co» zuerst eine private Seite mit «Rolf Hänel».
    # Der einzelne Nachname und der Ort belegen keine Firma; erst haenel.ch
    # traegt den Firmennamen (Umlaut als ae) und wird gelesen.
    def fetcher(url: str) -> str:
        if "bing.com/search" in url:
            return _rss(
                "https://www.urlaub-mit-zeit.de/",
                "https://www.haenel.ch/",
            )
        if "urlaub-mit-zeit.de" in url:
            return (
                "<html><body><p>Blog von Rolf Hänel über Ausflüge in die "
                "Region Altstätten.</p></body></html>"
            )
        if "haenel.ch" in url:
            return (
                "<html><body><p>Hänel & Co in Altstätten entwickelt "
                "Vertikalliften und Umlaufregale.</p></body></html>"
            )
        return ""

    job = _job(
        company="Hänel & Co",
        city="Altstätten",
        contact_email="",
        raw={},
    )
    assert search_company_site(job, fetcher) == (
        "haenel.ch",
        "https://www.haenel.ch/",
    )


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


def _pages_fetcher(pages: dict[str, str]):
    """Fetcher mit genau einem Argument - sonst gilt ein zweites als Frist."""

    def fetch(url: str) -> str:
        return pages.get(url, "")

    return fetch


def _index(*links: str) -> str:
    entries = "".join(f"<sitemap><loc>{link}</loc></sitemap>" for link in links)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f"{entries}</sitemapindex>"
    )


def test_sitemap_reads_the_page_that_carries_the_unit() -> None:
    # Basel-Stadt schneidet seine Sitemap in 14 Seiten; das RAV steht auf
    # Seite 3, die ersten beiden nennen es nur in einer Meldung.
    pages = _portal()
    pages["https://bs.ch/"] = (
        "<html><head><title>Startseite | Kanton Basel-Stadt</title>"
        '<meta name="description" content="Website des Kantons Basel-Stadt">'
        "</head><body><p>Der Kanton Basel-Stadt informiert über seine "
        "Verwaltung und ihre Dienstleistungen.</p></body></html>"
    )
    pages["https://bs.ch/robots.txt"] = "Sitemap: https://bs.ch/sitemap.xml\n"
    pages["https://bs.ch/sitemap.xml"] = _index(
        *[f"https://bs.ch/sitemap.xml?page={n}" for n in range(1, 15)]
    )
    pages["https://bs.ch/sitemap.xml?page=1"] = _urlset(
        "https://bs.ch/news/rav-am-hr-festival.html"
    )
    pages["https://bs.ch/sitemap.xml?page=2"] = _urlset(
        "https://bs.ch/wsu/steuern.html"
    )
    pages["https://bs.ch/sitemap.xml?page=3"] = _urlset(
        "https://bs.ch/wsu/awa/awa-abteilungen/rav",
        "https://bs.ch/wsu/awa/awa-abteilungen/rav/soziale-beratung",
    )
    pages["https://bs.ch/wsu/awa/awa-abteilungen/rav"] = (
        "<html><body><p>Das RAV Basel vermittelt Stellensuchende und berät "
        "Arbeitgeber bei der Personalsuche.</p></body></html>"
    )
    job = _job(
        title="Personalberater/in RAV Basel",
        company="RAV Basel-Stadt",
        city="Basel",
        contact_email="info@bs.ch",
        raw={},
    )
    text, source = company_profile_with_source(
        job, fetcher=lambda url: pages.get(url, "")
    )
    assert "Das RAV Basel vermittelt" in text
    assert source == "https://bs.ch/wsu/awa/awa-abteilungen/rav"


def test_sitemap_reads_a_wide_index_before_the_whole_domain() -> None:
    # Der Kanton Zuerich verteilt seine Sitemap auf viele Karten; die RAV-Seite
    # steht in der Karte der Volkswirtschaftsdirektion, die Karte der ganzen
    # Domain nennt nur eine Anmeldeseite.
    pages = _portal()
    pages["https://zh.ch/"] = (
        "<html><head><title>Startseite | Kanton Zuerich</title>"
        '<meta name="description" content="Website des Kantons Zuerich">'
        "</head><body><p>Der Kanton Zuerich informiert über seine "
        "Verwaltung und ihre Dienstleistungen.</p></body></html>"
    )
    areas = [f"https://zh.ch/de/bereich{n}.zhweb-sitemap.xml" for n in range(1, 9)]
    pages["https://zh.ch/robots.txt"] = "Sitemap: https://zh.ch/sitemap.xml\n"
    pages["https://zh.ch/sitemap.xml"] = _index(
        "https://zh.ch/de.zhweb-sitemap.xml",
        *areas,
        "https://zh.ch/de/volkswirtschaftsdirektion.zhweb-sitemap.xml",
    )
    pages["https://zh.ch/de.zhweb-sitemap.xml"] = _urlset(
        "https://zh.ch/de/wirtschaft-arbeit/anmeldung-rav-arbeitslosenkasse.html"
    )
    for number, area in enumerate(areas, start=1):
        pages[area] = _urlset(f"https://zh.ch/de/bereich{number}/seite.html")
    pages["https://zh.ch/de/volkswirtschaftsdirektion.zhweb-sitemap.xml"] = _urlset(
        "https://zh.ch/de/volkswirtschaftsdirektion/amt-fuer-arbeit/"
        "rav-im-kanton-zuerich.html"
    )
    pages[
        "https://zh.ch/de/volkswirtschaftsdirektion/amt-fuer-arbeit/"
        "rav-im-kanton-zuerich.html"
    ] = (
        "<html><body><p>Die Regionalen Arbeitsvermittlungszentren (RAV) "
        "beraten Stellensuchende und unterstützen Arbeitgeber bei der "
        "Besetzung offener Stellen.</p></body></html>"
    )
    job = _job(
        title="Personalberater/in RAV Zürich",
        company="Amt für Arbeit Kanton Zürich",
        city="Zürich",
        contact_email="info@zh.ch",
        raw={},
    )
    text, source = company_profile_with_source(
        job, fetcher=lambda url: pages.get(url, "")
    )
    assert "Regionalen Arbeitsvermittlungszentren (RAV)" in text
    assert source.endswith("/rav-im-kanton-zuerich.html")


def test_sitemap_index_stays_within_its_budget() -> None:
    calls: list[str] = []
    pages = _portal()
    pages["https://sg.ch/robots.txt"] = "Sitemap: https://sg.ch/sitemap.xml\n"
    pages["https://sg.ch/sitemap.xml"] = _index(
        *[f"https://sg.ch/sitemap.xml?page={n}" for n in range(1, 15)]
    )

    def fetcher(url: str, timeout: float) -> str:
        calls.append(url)
        if url in pages:
            return pages[url]
        # Ein haengendes Portal: jede fehlende Seite fuellt die Frist aus.
        sleep(timeout)
        return ""

    started = monotonic()
    found = sitemap_unit(
        _portal_job(),
        pages["https://sg.ch/"],
        "https://sg.ch",
        fetcher,
        timeout=0.2,
        budget=0.15,
    )
    elapsed = monotonic() - started
    assert found == ("", "")
    assert elapsed < 0.15 + 0.25
    # Die 14 Teilkarten werden nicht alle abgefragt.
    assert len([url for url in calls if "page=" in url]) <= 6


def test_sitemap_finds_the_unit_pages_of_gl_and_nw() -> None:
    # gl.ch und nw.ch: die Einheitenseite steht direkt in der Sitemap.
    cases = [
        (
            "Kanton Glarus",
            "info@gl.ch",
            "Glarus",
            "https://gl.ch/verwaltung/volkswirtschaft-und-inneres/"
            "wirtschaft-und-arbeit/regionales-arbeitsvermittlungs-zentrum-rav.html/994",
        ),
        ("Kanton Nidwalden", "info@nw.ch", "Stans", "https://nw.ch/rav"),
    ]
    for company, mail, city, unit in cases:
        base = "https://" + unit.split("/")[2]
        pages = {
            f"{base}/": (
                f"<html><head><title>Startseite | {company}</title>"
                f'<meta name="description" content="Website {company}">'
                "</head><body><p>Die Verwaltung informiert über ihre "
                "Dienstleistungen und ihre Organisation.</p></body></html>"
            ),
            f"{base}/robots.txt": f"Sitemap: {base}/sitemap.xml\n",
            f"{base}/sitemap.xml": _urlset(unit),
            unit: (
                "<html><body><p>Das Regionale Arbeitsvermittlungszentrum "
                "(RAV) berät Stellensuchende persönlich und unterstützt "
                "Arbeitgeber bei der Suche nach geeigneten "
                "Arbeitskräften.</p></body></html>"
            ),
        }
        job = _job(
            title="Sachbearbeiter/in RAV",
            company=company,
            city=city,
            contact_email=mail,
            raw={},
        )
        text, source = company_profile_with_source(
            job, fetcher=_pages_fetcher(pages)
        )
        assert source == unit, (company, source)
        assert "Regionale Arbeitsvermittlungszentrum" in text, company


def test_sitemap_is_not_read_for_a_company_title_with_abbreviation() -> None:
    # «Konstrukteur CAD» bei einer GmbH: kein Portal, also keine Sitemap -
    # der Pfad wuerde nur Sekunden kosten und dort nichts finden.
    calls: list[str] = []
    pages = {
        "https://muster-logistik.ch/": (
            "<html><head><title>Muster Logistik AG</title>"
            '<meta name="description" content="Transport und Lager">'
            "</head><body><h1>Muster Logistik AG</h1>"
            "<p>Die Muster Logistik AG lagert Zollware und organisiert "
            "Transporte für Handelsbetriebe.</p></body></html>"
        ),
        "https://muster-logistik.ch/robots.txt": (
            "Sitemap: https://muster-logistik.ch/sitemap.xml\n"
        ),
        "https://muster-logistik.ch/sitemap.xml": _urlset(
            "https://muster-logistik.ch/unternehmen/cad-arbeitsplaetze.html"
        ),
        "https://muster-logistik.ch/unternehmen/cad-arbeitsplaetze.html": (
            "<html><body><p>Unsere CAD-Arbeitsplätze betreuen die "
            "Konstruktion aller Standorte.</p></body></html>"
        ),
    }

    def fetcher(url: str) -> str:
        calls.append(url)
        return pages.get(url, "")

    job = _job(
        title="Konstrukteur CAD",
        company="Muster Logistik AG",
        city="St.Gallen",
        contact_email="info@muster-logistik.ch",
        raw={},
    )
    text, source = company_profile_with_source(job, fetcher=fetcher)
    assert not [url for url in calls if "sitemap" in url or "robots" in url]
    assert source == "https://muster-logistik.ch/"
    assert "Zollware" in text


def test_sitemap_runs_for_a_canton_with_a_technical_title() -> None:
    # Derselbe Titel bei einer Behoerde: dort fuehrt die Sitemap zur Einheit.
    unit = "https://gl.ch/verwaltung/hochbau/cad-arbeitsplaetze.html"
    pages = {
        "https://gl.ch/": (
            "<html><head><title>Startseite | Kanton Glarus</title>"
            '<meta name="description" content="Website des Kantons Glarus">'
            "</head><body><p>Die Verwaltung informiert über ihre "
            "Dienstleistungen und ihre Organisation.</p></body></html>"
        ),
        "https://gl.ch/robots.txt": "Sitemap: https://gl.ch/sitemap.xml\n",
        "https://gl.ch/sitemap.xml": _urlset(unit),
        unit: (
            "<html><body><p>Der Kanton Glarus führt den Hochbau mit eigenen "
            "CAD-Arbeitsplätzen und eigener Konstruktion.</p></body></html>"
        ),
    }

    def fetcher(url: str) -> str:
        return pages.get(url, "")

    job = _job(
        title="Konstrukteur CAD",
        company="Kanton Glarus",
        city="Glarus",
        contact_email="info@gl.ch",
        raw={},
    )
    text, source = company_profile_with_source(job, fetcher=fetcher)
    assert source == unit
    assert "CAD-Arbeitsplätzen" in text


def test_procedure_lines_are_dropped_from_the_excerpt() -> None:
    # Amtsseiten stellen Anmeldung, eService und Oeffnungszeiten zuoberst.
    text = (
        "Die RAV beraten Stellensuchende persoenlich und begleiten sie bei "
        "der Stellensuche.\n"
        "Nutzen Sie fuer die Anmeldung unseren eService www.job-room.ch.\n"
        "Mo-Di, Do: 8:00-11:30 Uhr / 13:30-16:00 Uhr\n"
        "Nutzen Sie fuer die Anmeldung unseren eService www.job-room.ch.\n"
    )
    excerpt = describe(text, 400)
    assert "Die RAV beraten" in excerpt
    assert "job-room" not in excerpt
    assert "Uhr" not in excerpt
    # Wiederholter Verfahrenstext steht einmal im Auszug, nicht viermal.
    assert excerpt.count("Nutzen Sie") == 0


def test_describe_cuts_at_a_sentence_end() -> None:
    text = "Erster Satz ueber die Arbeit. Zweiter Satz ueber das Team."
    assert describe(text, 32) == "Erster Satz ueber die Arbeit."


def _contact_page(*, section: str = "", parent: str = "") -> dict[str, str]:
    """Ein kantonales Portal: Startseite, RAV-Standortseite, Abteilung darueber."""
    base = (
        "https://sg.ch/politik-verwaltung/departemente-und-staatskanzlei/"
        "volkswirtschaftsdepartement/amt-fuer-wirtschaft-und-arbeit"
    )
    pages = _portal()
    pages["https://sg.ch/robots.txt"] = "Sitemap: https://sg.ch/sitemap.xml\n"
    pages["https://sg.ch/sitemap.xml"] = _urlset(
        f"{base}/arbeitslosenversicherung/rav-heerbrugg.html"
    )
    pages[f"{base}/arbeitslosenversicherung/rav-heerbrugg.html"] = (
        "<html><head><title>RAV Heerbrugg | sg.ch</title></head><body>"
        "<p>Regionales Arbeitsvermittlungszentrum</p>"
        "<p>Nutzen Sie fuer die Anmeldung zur Arbeitsvermittlung (RAV) unseren "
        "eService www.job-room.ch. Wir kontaktieren Sie werktags innert 24 "
        "Stunden telefonisch.</p>"
        "<p>An folgenden Tagen sind wir nicht erreichbar. Nutzen Sie die "
        "eServices unter https://www.job-room.ch neues Fenster.</p>"
        "</body></html>"
    )
    if parent:
        pages[f"{base}/arbeitslosenversicherung.html"] = (
            "<html><body><p>Regionales Arbeitsvermittlungszentrum Postfach 2 "
            "9001 St.Gallen</p><p>Mo-Di, Do: 8:00-11:30 Uhr / 13:30-16:00 "
            "Uhr</p></body></html>"
        )
    if section:
        pages[f"{base}.html"] = (
            "<html><body><p>Als Amt fuer Wirtschaft und Arbeit sind wir "
            "zustaendig fuer die Anliegen der Arbeitgeber. Ebenso sind wir "
            "Ansprechpartner in Fragen zu Arbeitslosigkeit und "
            "Arbeitsbedingungen.</p></body></html>"
        )
    return pages


def test_contact_page_yields_to_the_description_of_the_section() -> None:
    # Die RAV-Seite nennt nur das Verfahren; die Aufgaben stehen beim Amt.
    pages = _contact_page(section="ja", parent="ja")
    calls: list[str] = []

    def fetcher(url: str) -> str:
        calls.append(url)
        return pages.get(url, "")

    text, source = company_profile_with_source(_portal_job(), fetcher=fetcher)
    assert "Als Amt fuer Wirtschaft und Arbeit" in text
    assert "job-room" not in text
    assert "erreichbar" not in text
    assert source.endswith("/amt-fuer-wirtschaft-und-arbeit.html")
    # Standortseite, dann die Ebene darueber - und nicht die falsche Ebene.
    unit = next(url for url in calls if url.endswith("/rav-heerbrugg.html"))
    assert calls.index(unit) < calls.index(source)


def test_contact_page_without_a_description_stays_empty() -> None:
    # Kein beschreibender Text weit und breit: lieber nichts als Verfahrenssaetze.
    pages = _contact_page()
    text, source = company_profile_with_source(
        _portal_job(), fetcher=lambda url: pages.get(url, "")
    )
    assert (text, source) == ("", "")


def test_descriptive_unit_page_needs_no_section() -> None:
    pages = _contact_page(section="ja")
    pages[
        "https://sg.ch/politik-verwaltung/departemente-und-staatskanzlei/"
        "volkswirtschaftsdepartement/amt-fuer-wirtschaft-und-arbeit/"
        "arbeitslosenversicherung/rav-heerbrugg.html"
    ] = (
        "<html><body><p>Das RAV Heerbrugg unterstuetzt Stellensuchende bei der "
        "Stellensuche und beraten sie persoenlich.</p>"
        "<p>Nutzen Sie fuer die Anmeldung unseren eService www.job-room.ch.</p>"
        "</body></html>"
    )
    calls: list[str] = []

    def fetcher(url: str) -> str:
        calls.append(url)
        return pages.get(url, "")

    text, source = company_profile_with_source(_portal_job(), fetcher=fetcher)
    assert "Das RAV Heerbrugg unterstuetzt" in text
    assert "job-room" not in text
    assert source.endswith("/rav-heerbrugg.html")
    assert not any(url.endswith("amt-fuer-wirtschaft-und-arbeit.html") for url in calls)


def test_cantonal_start_page_is_no_description_of_the_unit() -> None:
    # Die Startseite des Kantons nennt weder RAV noch das Amt: kein Auszug.
    pages = {
        "https://zh.ch/": (
            "<html><head><title>Startseite | Kanton Zuerich</title>"
            '<meta name="description" content="Offizielle Website des Kantons">'
            "</head><body><p>Ein Inhaftierter versuchte am Montagmorgen aus dem "
            "Gefaengnis zu fluechten.</p></body></html>"
        )
    }
    job = _job(
        title="Personalberater RAV Zuerich",
        company="Amt fuer Arbeit Kanton Zuerich",
        city="Zuerich",
        contact_email="info@zh.ch",
        raw={},
    )
    assert company_profile_with_source(
        job, fetcher=lambda url: pages.get(url, "")
    ) == ("", "")


def test_company_page_that_names_the_firm_keeps_working_with_an_acronym() -> None:
    # Ein Kuerzel im Titel darf die eigene Firmenseite nicht verdraengen.
    pages = {
        "https://muster-logistik.ch/": (
            "<html><head><title>Muster Logistik AG</title></head><body>"
            "<p>Wir lagern Zollware und disponieren Transporte fuer Kunden in "
            "der ganzen Schweiz.</p></body></html>"
        )
    }
    job = _job(title="SAP Berater", contact_email="bewerbung@muster-logistik.ch")
    text = company_profile(job, fetcher=lambda url: pages.get(url, ""))
    assert "Zollware" in text
