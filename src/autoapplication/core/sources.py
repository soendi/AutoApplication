"""Stellenquellen hinter einem gemeinsamen Adapter.

Die Suche haengt an ostjob.ch und an JobScout24. Fuer jede weitere Quelle
braucht es dieselben vier Schritte - suchen, Detail lesen, Kontakt ergaenzen,
Formular erkennen. Der Adapter kapselt das Suchen; alles Weitere macht die
Pipeline unveraendert.

* ``ostjob`` - die JSON-Schnittstelle des Portals (wie bisher).
* ``jobscout24`` - JobScout24 zeigt dieselben Inserate wie jobs.ch; gelesen
  werden die Suchseite und die Detailseite mit dem schema.org-``JobPosting``
  (siehe ``jobscout24.py``). Eingeschaltet wird die Quelle unter
  Einstellungen > Ostjob.

Stellen aus verschiedenen Quellen koennen dieselbe Ausschreibung sein. Sie
werden ueber Firma, Titel und Ort erkannt, auch wenn die Inseratsnummer
anders lautet.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Protocol

from . import jobscout24
from .config import Settings
from .models import Job
from .ostjob import OstjobClient, search_jobs
from .text import normalize

# Endungen, die den Titel fuer den Dublettenvergleich verrauschen.
_TITLE_NOISE = re.compile(
    r"\((?:m|w|f|x|d|gn|a|div)[^)]*\)|\[[^\]]*\]|\b(?:m/w/d|w/m/d|m/w|gn\*)\b",
    re.IGNORECASE,
)


def identity_key(job: dict[str, Any]) -> str:
    """Firma, Titel und Ort einer Anzeige - fuer den Dublettenvergleich.

    Die Inseratsnummer bleibt bewusst aussen vor: dieselbe Stelle steht bei
    zwei Portalen unter verschiedenen Nummern.
    """
    title = str(job.get("title") or "")
    title = _TITLE_NOISE.sub(" ", title)
    company = normalize(str(job.get("company") or ""))
    city = normalize(str(job.get("city") or ""))
    if not title or not company:
        return ""
    words = [word for word in re.split(r"[^a-z0-9]+", normalize(title)) if word]
    return "|".join((" ".join(words), company, city))


@dataclass
class SourceRun:
    """Ergebnis einer Quelle."""

    key: str
    label: str
    jobs: list[Job]
    error: str = ""


class JobSource(Protocol):
    """Was eine Stellequelle koennen muss."""

    key: str
    label: str

    def enabled(self, settings: Settings) -> bool: ...

    def search(
        self, settings: Settings, now: datetime, home: tuple[float, float] | None
    ) -> list[Job]: ...


class OstjobSource:
    """Die bestehende JSON-Schnittstelle von ostjob.ch."""

    key = "ostjob"
    label = "ostjob.ch"

    def __init__(self, client: OstjobClient | None = None) -> None:
        self.client = client

    def enabled(self, settings: Settings) -> bool:
        return settings.flag("search.api_enabled", False)

    def search(
        self, settings: Settings, now: datetime, home: tuple[float, float] | None
    ) -> list[Job]:
        return search_jobs(settings, client=self.client, now=now)


class Jobscout24Source:
    """JobScout24 - dieselben Inserate wie jobs.ch, mit vollem Text."""

    key = "jobscout24"
    label = "JobScout24"

    def __init__(
        self,
        client: jobscout24.Jobscout24Client | None = None,
        lookup: jobscout24.PlaceLookup | None = None,
    ) -> None:
        self.client = client
        self.lookup = lookup
        # Detailseiten des letzten Laufs je Adresse. Die Pipeline liest sie
        # daraus, statt sie noch einmal zu holen: der zweite Abruf kann als
        # «nicht mehr vorhanden» zurueckkommen und die Anzeige loeschen.
        self.pages: dict[str, str] = {}

    def enabled(self, settings: Settings) -> bool:
        return settings.flag("search.jobscout24_enabled", False)

    def search(
        self, settings: Settings, now: datetime, home: tuple[float, float] | None
    ) -> list[Job]:
        # Der Abgleich über das Geoportal liefert fehlende Orte, die passende
        # PLZ und die Entfernung; ohne ihn bliebe jede Anzeige ohne
        # Koordinaten ungeprüft in der Liste.
        self.pages = {}
        return jobscout24.search_jobs(
            settings,
            client=self.client,
            now=now,
            home=home,
            lookup=self.lookup or jobscout24.PlaceLookup(),
            pages=self.pages,
        )


def active_sources(
    settings: Settings,
    *,
    ostjob_client: OstjobClient | None = None,
    jobscout24_client: jobscout24.Jobscout24Client | None = None,
    place_lookup: jobscout24.PlaceLookup | None = None,
) -> list[JobSource]:
    """Alle eingeschalteten Quellen."""
    sources: list[JobSource] = [
        OstjobSource(ostjob_client),
        Jobscout24Source(jobscout24_client, place_lookup),
    ]
    return [source for source in sources if source.enabled(settings)]


def search_all(
    settings: Settings,
    *,
    ostjob_client: OstjobClient | None = None,
    jobscout24_client: jobscout24.Jobscout24Client | None = None,
    place_lookup: jobscout24.PlaceLookup | None = None,
    now: datetime | None = None,
    home: tuple[float, float] | None = None,
    pages: dict[str, str] | None = None,
) -> tuple[list[Job], list[str], list[str]]:
    """Alle Quellen abfragen.

    Rueckgabe: Stellen, Meldungen je Quelle und die Kennungen der Quellen, die
    geantwortet haben. Eine fehlende Quelle ergibt eine Meldung, aber keine
    leere Gesamtliste. ``pages`` nimmt die geladenen Anzeigeseiten auf, damit
    die Pipeline sie nicht ein zweites Mal holt.
    """
    moment = now or datetime.now(timezone.utc)
    sources = active_sources(
        settings,
        ostjob_client=ostjob_client,
        jobscout24_client=jobscout24_client,
        place_lookup=place_lookup,
    )
    jobs: list[Job] = []
    errors: list[str] = []
    answered: list[str] = []
    for source in sources:
        try:
            found = source.search(settings, moment, home)
        except Exception as exc:  # noqa: BLE001 - Quelle einzeln melden
            errors.append(f"{source.label}: {exc}")
            continue
        answered.append(source.key)
        loaded = getattr(source, "pages", None)
        if pages is not None and loaded:
            pages.update(loaded)
        jobs.extend(found)
    if not sources:
        errors.append(
            "Keine Stellenquelle eingeschaltet (Einstellungen > Ostjob)."
        )
    return jobs, errors, answered


def duplicates(
    jobs: list[Job], known: dict[str, str]
) -> dict[str, str]:
    """Doppelte Anzeigen unter den neuen Stellen finden.

    ``known`` ordnet jeder bereits gespeicherten Kennung ihren
    Identitaetsschluessel zu. Rueckgabe: Stellen-Kennung -> Kennung der
    bereits vorhandenen Stelle.
    """
    found: dict[str, str] = {}
    seen = dict(known)
    for job in jobs:
        key = identity_key(
            {
                "title": job.title,
                "company": job.company,
                "city": job.city,
            }
        )
        if not key:
            continue
        other = seen.get(key)
        if other and other != job.id:
            found[job.id] = other
            continue
        seen[key] = job.id
    return found


__all__ = [
    "JobSource",
    "Jobscout24Source",
    "OstjobSource",
    "SourceRun",
    "active_sources",
    "duplicates",
    "identity_key",
    "search_all",
]
