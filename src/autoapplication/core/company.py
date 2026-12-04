"""Firmenwebsite lesen: was die Firma macht, fuer Anschreiben und Mail.

Die Domain stammt aus der Bewerbungsadresse (und, wenn dort keine steht, aus
der Firmen-Homepage der Anzeige). Portale und Freemail-Anbieter sagen nichts
ueber die Firma und werden nicht gelesen.
"""

from __future__ import annotations

import logging
import re
import urllib.request
from typing import Callable
from urllib.parse import urljoin

from .. import APP_VERSION
from .models import Job
from .text import domain_of, strip_html

log = logging.getLogger(__name__)

# Eine Firma, die nicht antwortet, darf die Bewerbung nicht aufhalten.
TIMEOUT = 6.0
PAGE_BYTES = 400_000
# So viel Text geht an die KI: genug fuer Profil und Produkte, kein Menuebrei.
TEXT_LIMIT = 1800
ABOUT_LIMIT = 1200
PROFILE_LIMIT = 4000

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


def company_domain(job: Job) -> str:
    """Domain der Firma: zuerst aus der Bewerbungsadresse, sonst aus der Anzeige."""
    candidates: list[str] = []
    for value in (job.contact_email, job.contact_address()):
        domain = domain_of(value)
        if domain:
            candidates.append(domain)
    candidates.extend(job.domained())
    for domain in candidates:
        if domain and not _blocked(domain):
            return domain
    return ""


def fetch_site(url: str) -> str:
    """HTML einer Firmenseite holen; jeder Fehler ergibt leeren Text."""
    target = (url or "").strip()
    if not target.lower().startswith(("http://", "https://")):
        return ""
    request = urllib.request.Request(
        target,
        headers={
            "User-Agent": USER_AGENT,
            "Accept-Language": "de-CH,de;q=0.9,en;q=0.5",
            "Accept": "text/html,application/xhtml+xml",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return response.read(PAGE_BYTES).decode("utf-8", "replace")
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


def page_summary(html: str) -> str:
    """Titel und Beschreibung aus dem Seitenkopf - oft das Firmenprofil."""
    if not html:
        return ""
    title = ""
    match = _TITLE_RE.search(html)
    if match:
        title = " ".join(readable(match.group(1)).split())
    description = ""
    match = _DESCRIPTION_RE.search(html)
    if match:
        description = " ".join(readable(match.group(1)).split())
    parts = [part for part in (title, description) if part]
    return " - ".join(parts)


def about_link(html: str, base: str) -> str:
    """Erster Verweis auf eine Seite ueber die Firma, auf derselben Domain."""
    domain = domain_of(base)
    for href, label in _ANCHOR_RE.findall(html or ""):
        target = href.strip()
        if not target or target.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        words = strip_html(label).lower()
        hint = target.lower()
        if not any(word in hint or word in words for word in _ABOUT_WORDS):
            continue
        url = urljoin(base, target)
        if domain_of(url) != domain:
            continue
        return url
    return ""


def company_profile(
    job: Job,
    fetcher: Callable[[str], str] = fetch_site,
    cache: dict[str, str] | None = None,
) -> str:
    """Was die Firma macht, als Text fuer die KI (leer, wenn nichts zu lesen ist)."""
    domain = company_domain(job)
    if not domain:
        return ""
    if cache is not None and domain in cache:
        return cache[domain]
    html = fetcher(f"https://{domain}/")
    base = f"https://{domain}"
    if not html:
        html = fetcher(f"http://{domain}/")
        base = f"http://{domain}"
    parts: list[str] = []
    if html:
        head = page_summary(html)
        if head:
            parts.append(head)
        text = readable(html)
        if text:
            parts.append(text[:TEXT_LIMIT])
        about = about_link(html, base)
        if about:
            page = fetcher(about)
            about_text = readable(page)[:ABOUT_LIMIT] if page else ""
            if about_text and about_text not in text:
                parts.append(about_text)
    result = f"Website {domain}:\n" + "\n".join(parts) if parts else ""
    result = result.strip()
    if cache is not None:
        cache[domain] = result
    return result


def short_profile(profile: str, limit: int = PROFILE_LIMIT) -> str:
    """Auszug, wie er in die Anfrage an die KI geht."""
    return (profile or "").strip()[:limit]
