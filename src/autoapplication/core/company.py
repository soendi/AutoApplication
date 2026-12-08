"""Firmenwebsite lesen: was die Firma macht, fuer Anschreiben und Mail.

Die Domain stammt aus der Bewerbungsadresse (und, wenn dort keine steht, aus
der Firmen-Homepage der Anzeige). Portale und Freemail-Anbieter sagen nichts
ueber die Firma und werden nicht gelesen.
"""

from __future__ import annotations

import inspect
import logging
import re
import unicodedata
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from time import monotonic
from typing import Callable
from urllib.parse import quote, urljoin, urlparse

from .. import APP_VERSION
from .models import Job
from .text import domain_of, strip_html

log = logging.getLogger(__name__)

# Eine Firma, die nicht antwortet, darf die Bewerbung nicht aufhalten.
TIMEOUT = 6.0
# Die Suche ist nur ein Zusatz: kurze Frist je Anfrage, ein Gesamtbudget fuer
# den ganzen Suchpfad und hoechstens zwei gepruefte Kandidaten. Ein blockierter
# Suchdienst kostet den Entwurf damit nur wenige Sekunden.
SEARCH_TIMEOUT = 2.5
SEARCH_BUDGET = 5.0
SEARCH_CANDIDATES = 2
# Kantonale und kommunale Portale verlinken ihre Einheiten nicht auf der
# Startseite; ihre Sitemap nennt sie. Auch dieser Zusatz bleibt kurz: eigene
# Frist, ein Budget und hoechstens zwei gepruefte Seiten.
SITEMAP_TIMEOUT = 4.0
SITEMAP_BUDGET = 6.0
SITEMAP_BYTES = 2_000_000
# Ein Index kann die Website in viele Teilkarten schneiden (Kanton Zuerich:
# 44). Gelesen werden hoechstens so viele Karten, in Gruppen von sechs -
# sechs Anfragen gleichzeitig holen ein breites Verzeichnis in wenigen
# Sekunden, statt es der Reihe nach abzufragen.
SITEMAP_PARTS = 24
SITEMAP_WORKERS = 6
# Eine weitere Gruppe lohnt nur, wenn ihr Rest mindestens einen Drittel der
# Seitenfrist laesst. Sonst liefe jede Seite mit wenigen Millisekunden Frist
# und zaehlte nur als Anfrage, ohne etwas zu finden.
SITEMAP_SHARE = 3.0
UNIT_CANDIDATES = 2
# Ein Kuerzel wie RAV oder drei gewoehnliche Titelbegriffe im Pfad.
UNIT_SCORE = 3
# Reine Standort- und Kontaktseiten beschreiben die Arbeit nicht; die
# Abteilung darueber tut es. Geprueft werden hoechstens zwei Ebenen.
SECTION_CANDIDATES = 2
SECTION_TIMEOUT = 4.0
# So lang ist ein ganzer Satz; kuerzere Zeilen sind Menue und Teaser.
SENTENCE_MIN = 40
PAGE_BYTES = 400_000
# So viel Text geht an die KI: genug fuer Profil und Produkte, kein Menuebrei.
TEXT_LIMIT = 1800
ABOUT_LIMIT = 1200
PROFILE_LIMIT = 4000
# Die Seite der Einheit beschreibt ihren Auftrag; die Standortliste danach
# braucht die KI nicht.
UNIT_LIMIT = 400

USER_AGENT = f"AutoApplication/{APP_VERSION}"

# Stellenportale und Freemail-Anbieter: keine Firmenwebsite.
_NO_RESEARCH = (
    "ostjob.ch",
    "jobs.ch",
    "jobup.ch",
    "jobscout24.ch",
    "indeed.com",
    "linkedin.com",
    "xing.com",
    "gmail.com",
    "googlemail.com",
    "bluewin.ch",
    "gmx.ch",
    "gmx.de",
    "gmx.net",
    "web.de",
    "hotmail.com",
    "outlook.com",
    "live.com",
    "yahoo.com",
    "icloud.com",
    "t-online.de",
    "sunrise.ch",
    "swissonline.ch",
)

_TITLE_RE = re.compile(r"(?is)<title[^>]*>(.*?)</title\s*>")
_DESCRIPTION_RE = re.compile(
    r"(?is)<meta[^>]+name\s*=\s*[\"']description[\"'][^>]*"
    r"content\s*=\s*[\"']([^\"']*)[\"']"
)
_DROP_RE = re.compile(r"(?is)<(script|style|noscript|svg|template)\b.*?</\1\s*>")
# Kopf, Menue und Fuss tragen keine Aussage ueber die Firma.
_CHROME_RE = re.compile(r"(?is)<(nav|header|footer|aside|form)\b.*?</\1\s*>")
_MAIN_RE = re.compile(r"(?is)<main\b.*?</main\s*>")
_ARTICLE_RE = re.compile(r"(?is)<article\b.*?</article\s*>")
_PARAGRAPH_RE = re.compile(r"(?is)<p\b[^>]*>(.*?)</p\s*>")
_ANCHOR_RE = re.compile(
    r"(?is)<a\b[^>]*href\s*=\s*[\"']([^\"']+)[\"'][^>]*>(.*?)</a\s*>"
)
_LINK_RE = re.compile(r"https?://[^\s\"'<>]+")
# Suche nach der Firma, wenn die Domain nichts hergibt (Bing als RSS).
_SEARCH_URL = "https://www.bing.com/search?format=rss&q={query}"
# Verzeichnisse und soziale Netzwerke beschreiben die Firma nicht selbst.
_DIRECTORY_DOMAINS = (
    "local.ch",
    "search.ch",
    "zefix.ch",
    "moneyhouse.ch",
    "facebook.com",
    "instagram.com",
    "linkedin.com",
    "xing.com",
    "youtube.com",
    "wikipedia.org",
    "yellowpages.com",
    "mapquest.com",
    "help.ch",
)
# Rechtsformen sagen nichts ueber die Firma.
_LEGAL_WORDS = {
    "gmbh",
    "genossenschaft",
    "stiftung",
    "verein",
    "holding",
    "gruppe",
    "group",
    "schweiz",
    "swiss",
}
# Verfahrenstext beschreibt die Arbeit der Einheit nicht: Anmeldung, eService,
# Oeffnungszeiten und Kontakt stehen auf Amtsseiten aber meist zuoberst.
_PROCEDURE_WORDS = (
    "job-room",
    "jobroom",
    "arbeit.swiss",
    "eservice",
    "anmeld",
    "registrierung",
    "termin",
    "erreichbar",
    "telefonisch",
    "oeffnungszeiten",
    "öffnungszeiten",
    "geschlossen",
    "kontaktformular",
    "klicken sie",
    "vorlesen",
    "noch offene fragen",
    "neues fenster",
    "postfach",
    "hotline",
    "newsletter",
    "broschüre",
    "formulare",
    "zuständig für den inhalt",
    "bedienelemente",
    "fehler aufgetreten",
    "melden sie sich",
    "kontaktieren sie uns",
    "mehr erfahren",
    "weitere informationen",
    "externer link",
    "neuen fenster",
    "neuer link",
)
# Anmelde- und Formularseiten beschreiben die Organisation nicht.
_UNIT_SKIP = (
    "anmeldung",
    "login",
    "formular",
    "bewerbung",
    "kontakt",
    "stellenangebot",
    "offene stellen",
)
# Fuellwoerter tragen nichts zur Unterscheidung bei.
_STOP_WORDS = {
    "mit",
    "fuer",
    "und",
    "oder",
    "der",
    "die",
    "das",
    "den",
    "dem",
    "des",
    "im",
    "in",
    "am",
    "an",
    "auf",
    "bei",
    "von",
    "vom",
    "zu",
    "zur",
    "zum",
    "als",
    "pro",
    "plus",
    "sowie",
    "the",
    "and",
    "for",
    "of",
}
# Pfade von Stellenanzeigen beschreiben die Firma nicht.
_JOB_PATHS = (
    "/jobs/",
    "/jobs",
    "/job/",
    "/stellen",
    "/offene-stellen",
    "/stellenangebot",
    "/bewerbung",
)

# Rollenbezeichnungen sagen nichts ueber die Organisationseinheit.
_ROLE_WORDS = {
    "personalberater",
    "personalberaterin",
    "sachbearbeiter",
    "sachbearbeiterin",
    "berater",
    "beraterin",
    "leiter",
    "leiterin",
    "mitarbeiter",
    "mitarbeiterin",
    "assistent",
    "assistentin",
    "fachmann",
    "fachfrau",
    "ingenieur",
    "techniker",
    "technikerin",
    "kaufmann",
    "kauffrau",
    "praktikant",
    "praktikantin",
    "lehrling",
    "lernende",
    "lernender",
    "verkaeufer",
    "verkaeuferin",
    "verkäufer",
    "verkäuferin",
    "koch",
    "köchin",
    "pflegefachfrau",
    "pflegefachmann",
    "pflegefachperson",
    "fachperson",
    "fachspezialist",
    "fachspezialistin",
    "recruiter",
    "recruiterin",
}


def title_terms(title: str) -> dict[str, int]:
    """Suchbegriffe aus dem Stellentitel - Kuerzel zaehlen mehr."""
    terms: dict[str, int] = {}
    for part in re.split(r"[^\wÄÖÜäöüß]+", title or ""):
        word = part.casefold()
        if (
            len(word) < 3
            or word in _ROLE_WORDS
            or word in _STOP_WORDS
            or word.isdigit()
        ):
            continue
        # Nur kurze Kuerzel wie RAV oder HR wiegen mehr; «KOCH» ist eine Rolle.
        weight = 3 if part.isupper() and len(part) <= 5 else 1
        terms[word] = max(terms.get(word, 0), weight)
    return terms

# Laengere Linktexte sind Teaser, keine Menuepunkte.
_LABEL_LIMIT = 60

# Seiten, auf denen eine Firma sich selbst beschreibt.
_ABOUT_WORDS = (
    "ueber-uns",
    "über-uns",
    "ueber uns",
    "über uns",
    "about",
    "unternehmen",
    "company",
    "portrait",
    "profil",
    "philosophie",
)


def _blocked(domain: str) -> bool:
    return any(domain == item or domain.endswith("." + item) for item in _NO_RESEARCH)


def _contact_domains(job: Job) -> list[str]:
    """Domains aus dem Kontaktblock der Anzeige - oft die zustaendige Stelle."""
    raw = job.raw if isinstance(job.raw, dict) else {}
    text = " ".join(str(raw.get(key) or "") for key in ("contact",))
    result: list[str] = []
    for url in _LINK_RE.findall(text):
        domain = domain_of(url)
        if domain and not _blocked(domain) and domain not in result:
            result.append(domain)
    return result


def company_domain(job: Job) -> str:
    """Domain der Firma: zuerst aus der Bewerbungsadresse, sonst aus der Anzeige."""
    candidates: list[str] = []
    for value in (job.contact_email, job.contact_address()):
        domain = domain_of(value)
        if domain:
            candidates.append(domain)
    candidates.extend(_contact_domains(job))
    candidates.extend(job.domained())
    for domain in candidates:
        if domain and not _blocked(domain):
            return domain
    return ""


def _accept_for(url: str) -> str:
    """Was die Seite liefert: HTML, oder robots.txt und Sitemap als Text/XML.

    Strenge Server antworten auf HTML-Wuensche fuer robots.txt mit «406 Not
    Acceptable»; deshalb fragt der Zusatzpfad nach Text und XML.
    """
    path = urlparse(url).path.casefold()
    if path.endswith((".txt", ".xml")):
        return "text/plain,application/xml,text/xml;q=0.9,*/*;q=0.5"
    return "text/html,application/xhtml+xml"


def fetch_site(
    url: str, timeout: float = TIMEOUT, limit: int = PAGE_BYTES
) -> str:
    """HTML einer Firmenseite holen; jeder Fehler ergibt leeren Text."""
    target = (url or "").strip()
    if not target.lower().startswith(("http://", "https://")):
        return ""
    request = urllib.request.Request(
        target,
        headers={
            "User-Agent": USER_AGENT,
            "Accept-Language": "de-CH,de;q=0.9,en;q=0.5",
            "Accept": _accept_for(target),
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read(limit).decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001 - die Seite ist nur ein Zusatz
        log.info("Firmenwebsite nicht lesbar (%s): %s", target, exc)
        return ""


def _tidy(text: str) -> str:
    """Zeilen ohne Inhalt (Menuepunkte, Trennstriche) fallen weg."""
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join(
        line for line in lines if len(line.strip("-–|• \t")) >= 3
    ).strip()


def readable(html: str) -> str:
    """Nur der lesbare Text einer Seite - ohne Skripte, Menue und Fusszeile."""
    if not html:
        return ""
    # Fuer die KI zaehlen Skripte nicht; anders als bei Portalseiten wird hier
    # also alles Technische vorher entfernt, sonst besteht der Text daraus.
    text = _DROP_RE.sub(" ", str(html))
    text = _CHROME_RE.sub(" ", text)
    main = _MAIN_RE.search(text) or _ARTICLE_RE.search(text)
    if main:
        text = main.group(0)
    # Absaetze beschreiben die Firma; Menuepunkte stehen in Listen.
    paragraphs = [
        " ".join(strip_html(item).split()) for item in _PARAGRAPH_RE.findall(text)
    ]
    joined = "\n".join(item for item in paragraphs if len(item) >= 40)
    if len(joined) >= 200:
        return _tidy(joined)
    return _tidy(strip_html(text))


def without_lists(text: str, min_run: int = 3) -> str:
    """Ohne Aufzaehlungen und Tabellenzeilen - nur der beschreibende Text.

    Standort-, Gemeinde- und Menuelisten bestehen aus kurzen Zeilen ohne
    Satzzeichen. Ab drei solchen Zeilen in Folge fallen sie weg; einzelne
    kurze Saetze bleiben.
    """
    kept: list[str] = []
    run: list[str] = []

    def flush() -> None:
        if len(run) < min_run:
            kept.extend(run)
        run.clear()

    for line in (text or "").splitlines():
        item = line.strip()
        if not item:
            flush()
            continue
        # Einzelne Zeichen sind Menue- oder Tabellenreste.
        if len(item) <= 2:
            continue
        if len(item) <= 45 and not item.endswith((".", "!", "?", ":", ";")):
            run.append(item)
            continue
        flush()
        kept.append(item)
    flush()
    result = "\n".join(kept)
    return re.sub(r"\n{3,}", "\n\n", result).strip()


def description_of(html: str) -> str:
    """Beschreibung aus dem Seitenkopf - dort steht oft das Profil."""
    match = _DESCRIPTION_RE.search(html or "")
    if not match:
        return ""
    return " ".join(readable(match.group(1)).split())


def page_summary(html: str) -> str:
    """Titel und Beschreibung aus dem Seitenkopf - oft das Firmenprofil."""
    if not html:
        return ""
    title = ""
    match = _TITLE_RE.search(html)
    if match:
        title = " ".join(readable(match.group(1)).split())
    parts = [part for part in (title, description_of(html)) if part]
    return " - ".join(parts)


def describing_text(html: str) -> str:
    """Seitenkopf und lesbarer Text einer Seite, ohne Menue und Listen."""
    return "\n".join(
        part
        for part in (description_of(html), without_lists(readable(html)))
        if part
    )


def _procedure(line: str) -> bool:
    """Satz gehoert zum Verfahren (Anmeldung, Oeffnungszeiten, Kontakt)."""
    hay = line.casefold()
    if any(word in hay for word in _PROCEDURE_WORDS):
        return True
    if re.search(r"\buhr\b", hay):
        return True
    # Telefon- und Mailangaben sind Kontakt, keine Beschreibung.
    return bool(re.search(r"\+41|\S+@\S+\.\w{2,}|\b0\d{2}\s+\d{3}", line))


def _describing(text: str) -> bool:
    """Ob der Text wirklich beschreibt - mindestens ein ganzer Satz."""
    return any(len(line) >= SENTENCE_MIN for line in (text or "").splitlines())


def _sentence_cut(text: str, limit: int) -> str:
    """An der letzten Satzgrenze vor der Grenze kuerzen."""
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    if end >= limit // 2:
        return cut[: end + 1]
    return cut.rstrip()


def describe(text: str, limit: int) -> str:
    """Beschreibender Text einer Seite: ohne Verfahrenssaetze, ohne Doppelungen.

    Amtsseiten stellen Anmeldung, eService, Oeffnungszeiten und Kontakt
    zuoberst; das beschreibt die Arbeit der Einheit nicht und taugt nicht fuer
    ein Anschreiben. Solche Saetze fallen weg, der beschreibende Rest der
    gleichen Zeile bleibt.
    """
    lines: list[str] = []
    seen: set[str] = set()
    for line in (text or "").splitlines():
        item = " ".join(line.split())
        if not item or item in seen:
            continue
        seen.add(item)
        # Absaetze mischen Beschreibung und Verfahren; Satz fuer Satz trennen.
        kept = [
            part
            for part in re.split(r"(?<=[.!?])\s+", item)
            # Ein Rest wie «) in Hergiswil.» gehoert zum entfernten Satz.
            if part and not part.startswith((")", "»")) and not _procedure(part)
        ]
        if kept:
            lines.append(" ".join(kept))
    return _sentence_cut("\n".join(lines), limit)


def canonical_url(html: str, base: str) -> str:
    """Die offizielle Adresse der Seite - Links werden davon aus aufgeloest."""
    match = re.search(
        r"(?is)<link[^>]+rel\s*=\s*[\"']canonical[\"'][^>]*"
        r"href\s*=\s*[\"']([^\"']+)",
        html or "",
    )
    if not match:
        return ""
    return urljoin(base, match.group(1).strip())


def _link_url(target: str, base: str) -> str:
    """Absolute Adresse ohne Sprungmarke; leer bei fremden oder leeren Zielen."""
    url = urljoin(base, target).split("#", 1)[0].strip()
    if not url.lower().startswith(("http://", "https://")):
        return ""
    return url


def _job_ad(url: str) -> bool:
    """Stellenanzeigen beschreiben die Firma nicht."""
    path = urlparse(url).path.casefold()
    return any(part in path for part in _JOB_PATHS)


def company_tokens(company: str) -> list[str]:
    """Unterscheidbare Woerter des Firmennamens."""
    result: list[str] = []
    for part in re.split(r"[^\wÄÖÜäöüß]+", company or ""):
        word = part.casefold()
        if len(word) < 4 or word in _LEGAL_WORDS or word.isdigit():
            continue
        if word not in result:
            result.append(word)
    return result


def _ascii(value: str) -> str:
    """Vergleichsform ohne Umlaute und Akzente - auch fuer Domainnamen.

    «Hänel» wird zu «haenel», damit «haenel.ch» als Firmentreffer zaehlt.
    «Rolf Hänel» allein bleibt aber ein Personenname und kein Firmenbeleg.
    """
    text = (
        (value or "")
        .casefold()
        .replace("ä", "ae")
        .replace("ö", "oe")
        .replace("ü", "ue")
        .replace("ß", "ss")
    )
    text = unicodedata.normalize("NFKD", text)
    return "".join(char for char in text if not unicodedata.combining(char))


def _domain_carries_name(domain: str, company: str) -> bool:
    """Traegt die Domain einen unterscheidbaren Teil des Firmennamens?"""
    flat = re.sub(r"[^a-z0-9]", "", _ascii(domain))
    if not flat:
        return False
    for token in company_tokens(company):
        key = re.sub(r"[^a-z0-9]", "", _ascii(token))
        if len(key) >= 4 and key in flat:
            return True
    return False


def _full_name_in(page: str, company: str) -> bool:
    """Steht der ganze Firmenname auf der Seite - nicht nur ein Nachname?"""
    words = [
        word
        for word in re.findall(r"[a-z0-9]+", _ascii(company))
        if len(word) >= 2
    ]
    if len(words) < 2:
        return False
    pattern = r"\b" + r"\W+".join(re.escape(word) for word in words) + r"\b"
    return bool(re.search(pattern, _ascii(page)))


def _name_hits(page: str, company: str) -> int:
    """Wie viele unterscheidbare Namensteile die Seite nennt."""
    hay = _ascii(page)
    return sum(
        1
        for token in company_tokens(company)
        if re.search(r"\b%s\b" % re.escape(_ascii(token)), hay)
    )


def _candidate_matches(company: str, city: str, domain: str, page: str) -> bool:
    """Nur eine Seite, die Firma und Ort wirklich belegt.

    Ein einzelner Namensteil wie «Hänel» genuegt nicht: Bing liefert dazu
    auch private Seiten («Rolf Hänel»). Ohne Firmentreffer in der Domain
    braucht es deshalb den ganzen Firmennamen oder mindestens zwei
    unterscheidbare Namensteile. Der Ort allein ist kein Firmenbeleg.
    """
    hay = _ascii(page)
    full = _full_name_in(page, company)
    hits = _name_hits(page, company)
    if _domain_carries_name(domain, company):
        place = _ascii(" ".join((city or "").split()))
        return full or hits >= 1 or bool(place and place in hay)
    return full or hits >= 2


def _names_unit(title: str) -> bool:
    """Traegt der Titel ein Kuerzel wie RAV, HR oder IT?"""
    return any(weight >= UNIT_SCORE for weight in title_terms(title).values())


# Behoerden nennen ihre Einheiten in der Sitemap ihres Portals; eine Firma mit
# einem Kuerzel im Titel («Konstrukteur CAD») hat ihre Seite auf der eigenen
# Website. Erkannt wird die Behoerde am Firmennamen und am Kopf der Anzeige.
_AUTHORITY_RE = re.compile(
    r"\b(kanton\w*|stadt\w*|städte|gemeinde\w*|amt\w*|direktion\w*|"
    r"departement\w*|bund\w*|rav)\b"
)
AUTHORITY_CHARS = 600


def _authority(job: Job) -> bool:
    """Ob der Arbeitgeber eine Behoerde ist - nur dort hilft die Sitemap.

    «Kanton Glarus», «Amt fuer Arbeit Kanton Zuerich» oder «RAV Basel-Stadt»
    fuehren ihre Einheiten im Portal. Geprueft werden der Firmenname und der
    Kopf der Anzeige, nicht der ganze Anzeigentext: eine beilaeufige Erwaehnung
    des Kantons in den Aufgaben macht aus einer Firma keine Behoerde, und der
    Sitemap-Pfad soll nur laufen, wo er etwas finden kann.
    """
    head = " ".join((job.company or "").split())
    ad = " ".join(strip_html(job.description or "").split())[:AUTHORITY_CHARS]
    return bool(_AUTHORITY_RE.search(f"{head} {ad}".casefold()))


def _profile_terms(job: Job, domain: str) -> dict[str, int]:
    """Woran ein Text als zugehoerig zu Firma, Einheit und Ort erkennbar ist."""
    terms = dict(title_terms(job.title))
    for token in company_tokens(job.company):
        terms.setdefault(token, 1)
    city = " ".join((job.city or "").split()).casefold()
    if len(city) >= 3:
        terms.setdefault(city, 1)
    for label in (domain or "").split("."):
        if len(label) >= 4 and label not in _LEGAL_WORDS:
            terms.setdefault(label, 1)
    return terms


def _mentions(text: str, terms: dict[str, int]) -> bool:
    """Ob der Text einen dieser Begriffe nennt."""
    hay = " ".join((text or "").split()).casefold()
    if not hay:
        return False
    return any(re.search(r"\b%s\b" % re.escape(term), hay) for term in terms)


def search_results(html: str, limit: int = 3) -> list[str]:
    """Links aus den RSS-Treffern der Suche."""
    urls: list[str] = []
    for item in re.findall(r"(?is)<item>(.*?)</item>", html or ""):
        match = re.search(r"(?is)<link>\s*(.*?)\s*</link>", item)
        if not match:
            continue
        url = match.group(1).strip()
        if url.lower().startswith(("http://", "https://")) and url not in urls:
            urls.append(url)
    return urls[:limit]


def _positional(fetcher: Callable[..., str]) -> int:
    """Wie viele Positionsargumente der Fetcher annimmt (mehr als drei egal)."""
    try:
        parameters = list(inspect.signature(fetcher).parameters.values())
    except (TypeError, ValueError):
        return 1
    if any(item.kind is item.VAR_POSITIONAL for item in parameters):
        return 9
    return sum(
        1
        for item in parameters
        if item.kind in (item.POSITIONAL_ONLY, item.POSITIONAL_OR_KEYWORD)
    )


def _timed_fetch(
    fetcher: Callable[..., str], url: str, timeout: float, limit: int | None = None
) -> str:
    """Seite im Zusatzpfad holen; ein Fehler oder eine Frist ergibt leeren Text."""
    count = _positional(fetcher)
    try:
        if limit is not None and count >= 3:
            return fetcher(url, timeout, limit) or ""
        if count >= 2:
            return fetcher(url, timeout) or ""
        return fetcher(url) or ""
    except Exception as exc:  # noqa: BLE001 - der Zusatz darf nichts kosten
        log.info("Zusatzseite nicht lesbar (%s): %s", url, exc)
        return ""


def search_company_site(
    job: Job,
    fetcher: Callable[..., str] = fetch_site,
    timeout: float | None = None,
    budget: float | None = None,
) -> tuple[str, str]:
    """Firmenwebsite ueber eine Suche finden - nur mit belegbarem Treffer.

    Gesucht wird nach Firmenname und Ort. Ein Treffer zaehlt nur, wenn seine
    Seite den Firmennamen oder den Ort wirklich nennt; fremde Treffer und
    Verzeichnisse fallen weg. So entstehen keine Aussagen ueber eine falsche
    Firma. Suche und Kandidatenseiten laufen mit eigener, kurzer Frist und
    einem gemeinsamen Budget; geprueft werden hoechstens zwei Kandidaten.
    """
    company = (job.company or "").strip()
    if not company:
        return "", ""
    limit = SEARCH_TIMEOUT if timeout is None else timeout
    deadline = monotonic() + (SEARCH_BUDGET if budget is None else budget)

    def fetch(url: str) -> str:
        left = deadline - monotonic()
        if left <= 0:
            return ""
        return _timed_fetch(fetcher, url, min(limit, left))

    query = f'"{company}" {(job.city or "").strip()}'.strip()
    html = fetch(_SEARCH_URL.format(query=quote(query)))
    city = (job.city or "").strip()
    tried = 0
    for url in search_results(html):
        domain = domain_of(url)
        if not domain or _blocked(domain):
            continue
        if any(domain == item or domain.endswith("." + item) for item in _DIRECTORY_DOMAINS):
            continue
        if tried >= SEARCH_CANDIDATES:
            break
        tried += 1
        page = fetch(url)
        if _candidate_matches(company, city, domain, readable(page)):
            return domain, url
    return "", ""


def sitemap_link(html: str, base: str) -> str:
    """Adresse der Sitemap, wenn die Seite sie im Kopf nennt."""
    match = re.search(
        r"(?is)<link[^>]+rel\s*=\s*[\"']sitemap[\"'][^>]*"
        r"href\s*=\s*[\"']([^\"']+)",
        html or "",
    )
    if not match:
        return ""
    url = urljoin(base, match.group(1).strip())
    return url if url.lower().startswith(("http://", "https://")) else ""


def robots_sitemaps(text: str) -> list[str]:
    """Sitemap-Adressen aus der robots.txt - bei Portalen der einzige Hinweis."""
    return [
        match.group(1).strip()
        for match in re.finditer(r"(?im)^\s*sitemap\s*:\s*(\S+)", text or "")
        if match.group(1).strip().lower().startswith(("http://", "https://"))
    ]


def sitemap_links(text: str) -> list[str]:
    """Die Adressen einer Sitemap oder eines Sitemap-Index."""
    return [
        " ".join(item.split())
        for item in re.findall(r"(?is)<loc>\s*(.*?)\s*</loc>", text or "")
        if item.strip().lower().startswith(("http://", "https://"))
    ]


def _part_order(links: list[str], terms: dict[str, int]) -> list[str]:
    """Teil-Sitemaps in sinnvoller Reihenfolge.

    Ein Portal verteilt seine Einheiten auf viele Karten (Kanton Zuerich: 44)
    oder schneidet eine Liste in Seiten (Basel-Stadt: 14, RAV auf Seite 3).
    Zuerst kommt, was die Titelbegriffe im Pfad traegt; dann eine Karte eines
    Bereichs vor der Karte der ganzen Domain; paginierte Karten in der
    Reihenfolge ihrer Seiten. Sonst bleibt die Reihenfolge der Vorlage.
    """

    def rank(item: str) -> tuple[int, int, int]:
        page = re.search(r"[?&]page=(\d+)", item)
        folder = urlparse(item).path.rsplit("/", 1)[0].strip("/")
        return (
            -slug_score(item, terms),
            0 if folder else 1,
            int(page.group(1)) if page else 0,
        )

    return sorted(links, key=rank)


def _unit_picks(
    urls: list[str], terms: dict[str, int], domain: str
) -> list[tuple[int, str]]:
    """Adressen mit genug Beleg im Pfad, die beste zuerst."""
    picks: list[tuple[int, str]] = []
    for url in urls:
        if not _same_site(domain_of(url), domain) or not _unit_path(url):
            continue
        score = slug_score(url, terms)
        if score < UNIT_SCORE:
            continue
        picks.append((score, url))
    # Der beste Pfad zuerst; bei Gleichstand die kuerzere Adresse.
    picks.sort(key=lambda item: (-item[0], len(item[1])))
    return picks


def _read_parts(
    batch: list[str], fetch: Callable[[str, int], str]
) -> list[str]:
    """Teilkarten gleichzeitig lesen - ein breiter Index bleibt so kurz."""
    if len(batch) == 1:
        return [fetch(batch[0], SITEMAP_BYTES)]
    with ThreadPoolExecutor(max_workers=SITEMAP_WORKERS) as pool:
        futures = [pool.submit(fetch, item, SITEMAP_BYTES) for item in batch]
        return [future.result() for future in futures]


def slug_score(url: str, terms: dict[str, int]) -> int:
    """Wie stark der Pfad einer Adresse die Begriffe des Stellentitels traegt.

    «rav-heerbrugg.html» traegt RAV und Heerbrugg, eine blosse Ortsseite nur
    den Ort. Nur Seiten mit genug Beleg im Pfad kommen als Einheit in Frage.
    """
    words = set(re.split(r"[^\wÄÖÜäöüß]+", urlparse(url).path.casefold()))
    return sum(weight for term, weight in terms.items() if term in words)


def _unit_path(url: str) -> bool:
    """Seiten, die eine Einheit beschreiben - keine Anmeldung, News, Stellen."""
    path = urlparse(url).path.casefold()
    if _job_ad(url):
        return False
    skip = _UNIT_SKIP + ("news", "medienmitteilung", "aktuelles")
    return not any(item.replace(" ", "-") in path for item in skip)


def sitemap_unit(
    job: Job,
    html: str,
    base: str,
    fetcher: Callable[..., str] = fetch_site,
    timeout: float | None = None,
    budget: float | None = None,
) -> tuple[str, str]:
    """Einheitenseite aus der Sitemap der Portaldomain - nur mit Beleg.

    Kantonale und kommunale Portale verlinken ihre Einheiten selten auf der
    Startseite, ihre Sitemap nennt sie aber. Ist sie in Teilkarten geschnitten,
    werden diese nach Beleg geordnet und in kleinen Gruppen gelesen, bis eine
    Seite die Einheit nennt - eine Seite weiter hinten (Basel-Stadt) oder in
    einer von vielen Bereichskarten (Kanton Zuerich) kostet damit nur wenige
    Sekunden. Geprueft werden hoechstens zwei Adressen, deren Pfad die Begriffe
    des Stellentitels traegt; uebernommen wird nur eine Seite, die die Einheit
    auch wirklich nennt. So kommt kein fremder Text in den Auszug, nur weil
    die Domain weitlaeufig ist.
    """
    terms = title_terms(job.title)
    if not terms:
        return "", ""
    domain = domain_of(base)
    limit = SITEMAP_TIMEOUT if timeout is None else timeout
    deadline = monotonic() + (SITEMAP_BUDGET if budget is None else budget)

    def fetch(url: str, size: int = PAGE_BYTES) -> str:
        left = deadline - monotonic()
        if left <= 0:
            return ""
        return _timed_fetch(fetcher, url, min(limit, left), size)

    sources: list[str] = []
    link = sitemap_link(html, base)
    if link:
        sources.append(link)
    if not link:
        sources.extend(robots_sitemaps(fetch(urljoin(base, "/robots.txt"))))
    sources.extend(urljoin(base, path) for path in ("/sitemap.xml", "/sitemap_index.xml"))
    # Eine Sitemap wird gelesen; ein Index liefert Teilkarten, eine Liste die
    # Adressen selbst.
    cards: list[list[str]] = []
    found: list[str] = []
    for source in sources:
        text = fetch(source, SITEMAP_BYTES)
        if not text:
            continue
        links = sitemap_links(text)
        if not links:
            continue
        if "<sitemapindex" in text.casefold():
            ordered = _part_order(links, terms)[:SITEMAP_PARTS]
            cards = [
                ordered[start : start + SITEMAP_WORKERS]
                for start in range(0, len(ordered), SITEMAP_WORKERS)
            ]
        else:
            found = links
        break
    profile_terms = _profile_terms(job, domain)
    picks: list[tuple[int, str]] = []
    tried: set[str] = set()
    # Zuerst eine Liste, dann die Teilkarten in ihren Gruppen. Eine Gruppe
    # beginnt nur, solange der Rest der Frist noch einen Drittel der
    # Seitenfrist hergibt.
    for group in [None, *cards]:
        if group and deadline - monotonic() < limit / SITEMAP_SHARE:
            break
        urls = list(found)
        if group:
            for text in _read_parts(group, fetch):
                urls.extend(sitemap_links(text))
        picks.extend(_unit_picks(urls, terms, domain))
        picks.sort(key=lambda item: (-item[0], len(item[1])))
        for _, url in picks:
            if len(tried) >= UNIT_CANDIDATES:
                break
            if url in tried:
                continue
            tried.add(url)
            page = fetch(url)
            unit_text = without_lists(readable(page)) if page else ""
            if unit_text and _mentions(unit_text, profile_terms):
                return url, unit_text
        if len(tried) >= UNIT_CANDIDATES or monotonic() >= deadline:
            break
    return "", ""


def section_text(
    unit: str,
    fetcher: Callable[..., str] = fetch_site,
    limit: int = UNIT_LIMIT,
) -> tuple[str, str]:
    """Beschreibung der Abteilung ueber einer reinen Standortseite.

    Kantonale Portale fuehren ihre RAV als Standort- und Kontaktseiten: dort
    stehen nur Anmeldung, eService und Oeffnungszeiten. Die Aufgaben stehen
    eine oder zwei Ebenen hoeher, auf der Seite der Abteilung. Uebernommen
    wird nur Text derselben Website und nur, was wirklich beschreibt; ohne
    solchen Text bleibt der Auszug leer statt voller Verfahrenssaetze.
    """
    parsed = urlparse(unit)
    path = parsed.path.rstrip("/")
    # Die Schreibweise der Einheit gilt auch fuer die Seiten darueber:
    # «…/rav-heerbrugg.html» liegt neben «…/arbeitslosenversicherung.html».
    suffix = path.rsplit("/", 1)[-1].rpartition(".")[2]
    suffix = suffix if suffix.isalnum() and len(suffix) <= 5 else ""
    for _ in range(SECTION_CANDIDATES):
        if path.count("/") <= 1:
            break
        stem = path.rsplit("/", 1)[0]
        path = stem
        names = [f"{stem}.{suffix}", stem + "/"] if suffix else [stem + "/"]
        for name in names:
            url = f"{parsed.scheme}://{parsed.netloc}{name}"
            if not _unit_path(url) or _job_ad(url):
                continue
            page = _timed_fetch(fetcher, url, SECTION_TIMEOUT)
            if not page:
                # Andere Schreibweise derselben Ebene einmal versuchen.
                continue
            text = describe(describing_text(page), limit)
            if _describing(text):
                return text, url
            break
    return "", ""


def refresh_url(html: str, base: str) -> str:
    """Ziel eines Meta-Refresh - viele Seiten leiten so ohne JavaScript um."""
    for tag in re.findall(r"(?is)<meta[^>]+>", html or ""):
        if "refresh" not in tag.casefold():
            continue
        content = re.search(r"(?i)content\s*=\s*[\"']([^\"']+)", tag)
        if not content:
            continue
        target = re.search(r"(?i)url\s*=\s*([^;\"']+)", content.group(1))
        if not target:
            continue
        url = urljoin(base, target.group(1).strip().strip("'\""))
        if not url.lower().startswith(("http://", "https://")):
            return ""
        if _same_page(url, base):
            return ""
        return url
    return ""


def _same_page(url: str, base: str) -> bool:
    """Reine Sprungmarken zeigen auf dieselbe Seite."""
    left, right = urlparse(url), urlparse(base)
    return (left.netloc, left.path.rstrip("/")) == (
        right.netloc,
        right.path.rstrip("/"),
    )


def _same_site(left: str, right: str) -> bool:
    """Ob zwei Domains dieselbe Website meinen - mit oder ohne «www»."""
    return left.removeprefix("www.") == right.removeprefix("www.")


def _anchor_label(label: str) -> str:
    """Kurzer Linktext; leer, wenn der Anker ein Teaser und kein Menuepunkt ist.

    Kantonale Portale haengen an Neuigkeiten einen Anker, dessen Linktext der
    ganze Teaser ist. Solche Anker sind keine Menuepunkte («Über uns»): das
    Wort «Unternehmen» in einem Teaser macht die Meldung nicht zur
    Firmenseite.
    """
    text = " ".join(strip_html(label).split())
    return text if len(text) <= _LABEL_LIMIT else ""


def _about_hint(text: str) -> bool:
    """Ob ein Link auf eine Seite ueber die Firma zeigt - nur ganze Woerter.

    «kurzportrait-regierungsrat» ist kein Firmenportrait, «unternehmen» in
    einem Menue der Kantonsverwaltung keine Seite ueber die Firma.
    """
    hay = " ".join(text.casefold().replace("-", " ").replace("/", " ").split())
    return any(
        re.search(r"\b%s\b" % re.escape(word.replace("-", " ")), hay)
        for word in _ABOUT_WORDS
    )


def about_link(html: str, base: str) -> str:
    """Erster Verweis auf eine Seite ueber die Firma, auf derselben Domain."""
    domain = domain_of(base)
    for href, label in _ANCHOR_RE.findall(html or ""):
        target = href.strip()
        if not target or target.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        if not (_about_hint(target) or _about_hint(_anchor_label(label))):
            continue
        url = _link_url(target, base)
        if not url or _same_page(url, base) or _job_ad(url):
            continue
        if not _same_site(domain_of(url), domain):
            continue
        return url
    return ""


def unit_candidate(html: str, base: str, title: str) -> tuple[str, int]:
    """Beste Seite zur Einheit aus dem Titel und ihr Trefferstand.

    Der Titel wird mit der Firmenwebsite kombiniert: Ein Verweis, der mehrere
    Titelbegriffe traegt («RAV» und «Heerbrugg»), beschreibt die Stelle
    genauer als die allgemeine Startseite oder eine Ortsseite.
    """
    terms = title_terms(title)
    if not terms:
        return "", 0
    domain = domain_of(base)
    best = ""
    best_score = 0
    for href, label in _ANCHOR_RE.findall(html or ""):
        target = href.strip()
        if not target or target.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        hay = f"{target} {_anchor_label(label)}".casefold()
        if any(skip in hay for skip in _UNIT_SKIP):
            continue
        score = sum(
            weight
            for term, weight in terms.items()
            if re.search(r"\b%s\b" % re.escape(term), hay)
        )
        if score <= best_score:
            continue
        url = _link_url(target, base)
        if not url or _same_page(url, base) or _job_ad(url):
            continue
        if not _same_site(domain_of(url), domain):
            continue
        best, best_score = url, score
    return best, best_score


def unit_link(html: str, base: str, title: str) -> str:
    """Beste Seite zur Einheit aus dem Titel, etwa «RAV Heerbrugg»."""
    return unit_candidate(html, base, title)[0]


ProfileCache = dict[str, tuple[str, str]]


def company_profile(
    job: Job,
    fetcher: Callable[[str], str] = fetch_site,
    cache: ProfileCache | None = None,
) -> str:
    """Was die Firma macht, als Text fuer die KI (leer, wenn nichts zu lesen ist)."""
    return company_profile_with_source(job, fetcher, cache)[0]


def company_profile_with_source(
    job: Job,
    fetcher: Callable[[str], str] = fetch_site,
    cache: ProfileCache | None = None,
) -> tuple[str, str]:
    """Firmen-Auszug und die Seite, von der er stammt."""
    return _read_company(job, fetcher, cache)


def _read_company(
    job: Job,
    fetcher: Callable[[str], str],
    cache: ProfileCache | None,
    allow_search: bool = True,
) -> tuple[str, str]:
    domain = company_domain(job)
    if domain and cache is not None and domain in cache:
        return cache[domain]
    terms = _profile_terms(job, domain)
    company = {token: 1 for token in company_tokens(job.company)}
    subject = {
        term: weight
        for term, weight in title_terms(job.title).items()
        if weight >= UNIT_SCORE
    }

    def related(text: str) -> bool:
        """Gehoert der Text zur Stelle? Ohne Anhaltspunkte bleibt er stehen.

        Ein Kuerzel wie RAV benennt die Stelle. Nennt eine Seite weder dieses
        Kuerzel noch die Firma, beschreibt sie einen anderen Arbeitgeber - die
        Startseite eines Kantons etwa die Aufgaben der ganzen Verwaltung.
        """
        if not terms:
            return True
        if subject and not _mentions(text, subject):
            if not company or not all(_mentions(text, {term: 1}) for term in company):
                return False
        return _mentions(text, terms)

    html = ""
    base = f"https://{domain}" if domain else ""
    if domain:
        html = fetcher(f"https://{domain}/")
        if not html:
            html = fetcher(f"http://{domain}/")
            base = f"http://{domain}"
    parts: list[str] = []
    chosen = ""
    if html:
        # Manche Seiten liefern fast leer aus und leiten per Meta-Refresh
        # weiter. Dem folgen wir einmal, statt den Auszug leer zu lassen.
        target = refresh_url(html, base)
        if target and len(readable(html)) < 200:
            page = fetcher(target)
            if page and len(readable(page)) >= 40:
                html = page
                base = target
                chosen = target
        # Nach einer Weiterleitung gilt die offizielle Adresse: sonst zeigen
        # relative Verweise auf die alte Domain und laufen ins Leere.
        canonical = canonical_url(html, base)
        if canonical:
            base = canonical
        # Nur was Firma, Einheit oder Ort nennt, gehoert in den Auszug: die
        # Startseite eines Kantons erzaehlt sonst von der Bodenpolitik statt
        # vom RAV. Nennt die Seite im Titel ihre Firma, ist ihr Text ihrer.
        head = describe(page_summary(html), TEXT_LIMIT)
        head_ok = bool(head) and related(head)
        # Die Einheit aus dem Titel (RAV, HR, IT) hat oft ihre eigene Seite und
        # beschreibt sich dort genauer als die allgemeine Homepage. Eine
        # gefundene «Über uns»-Seite schlaegt sie aber, solange die Einheit nur
        # schwach belegt ist (etwa ein einzelnes Wort aus dem Titel).
        unit, unit_score = unit_candidate(html, base, job.title)
        about = about_link(html, base)
        if about and unit_score < 6:
            unit = ""
        elif unit:
            about = ""
        # Ohne Verweis auf der Startseite nennt die Sitemap der Portaldomain
        # ihre Einheiten («rav-heerbrugg»). Auch dort gilt: nur der Pfad mit
        # Titelbegriffen und ein Text, der die Einheit wirklich nennt. Die
        # Abfrage lohnt nur bei einer Behoerde mit Kuerzel im Titel: eine Firma
        # hat ihre Seite auf der eigenen Website, und ein Portal mit vielen
        # Teilkarten kostet Sekunden.
        page_text = ""
        if not unit and _names_unit(job.title) and _authority(job):
            unit, page_text = sitemap_unit(job, html, base, fetcher)
        unit_text = ""
        if unit:
            if page_text:
                unit_text = describe(page_text, UNIT_LIMIT)
            else:
                page = fetcher(unit)
                unit_text = (
                    describe(describing_text(page), UNIT_LIMIT) if page else ""
                )
            if not _describing(unit_text) or not related(unit_text):
                unit_text = ""
            if not unit_text:
                # Reine Standort- und Kontaktseite (etwa ein RAV): die Arbeit
                # der Einheit steht auf der Seite der Abteilung darueber.
                unit_text, section = section_text(unit, fetcher)
                if unit_text:
                    unit = section
            if unit_text:
                parts.append(unit_text)
                chosen = unit
        # Die Einheitenseite beschreibt den Arbeitgeber genauer als der Kopf
        # der Startseite («Startseite | Kanton Zuerich»).
        if head_ok and not unit_text:
            parts.insert(0, head)
        # Mit eigener Seite der Einheit braucht die KI die allgemeinen
        # Neuigkeiten der Startseite nicht.
        text = without_lists(readable(html))
        if text and not unit_text and (head_ok or related(text)):
            parts.append(describe(text, TEXT_LIMIT))
        # Ohne eigene Seite der Einheit ist «Über uns» die beste Beschreibung.
        if not unit_text:
            about = about_link(html, base)
            if about:
                page = fetcher(about)
                about_text = (
                    describe(describing_text(page), ABOUT_LIMIT) if page else ""
                )
                if (
                    about_text
                    and (head_ok or related(about_text))
                    and about_text not in text
                ):
                    parts.append(about_text)
                    chosen = about
    result = f"Website {domain}:\n" + "\n".join(parts) if parts else ""
    result = result.strip()
    source = chosen or (f"https://{domain}/" if result else "")
    # Ohne brauchbaren Text hilft die Suche nach Firma und Ort - aber nur mit
    # einem Treffer, der Firma oder Ort wirklich nennt.
    if not result and allow_search:
        found, found_url = search_company_site(job, fetcher)
        if found and found != domain:
            proxy = replace(
                job,
                contact_email=f"info@{found}",
                apply_url="",
                raw={},
            )
            profile, page = _read_company(
                proxy, fetcher, cache, allow_search=False
            )
            if profile:
                return profile, page or found_url
    if domain and cache is not None:
        cache[domain] = (result, source)
    return result, source


def short_profile(profile: str, limit: int = PROFILE_LIMIT) -> str:
    """Auszug, wie er in die Anfrage an die KI geht."""
    return (profile or "").strip()[:limit]
