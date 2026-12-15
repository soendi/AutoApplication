"""Jobvermittler an ihren Firmennamen erkennen.

Die Liste «Jobvermittler» in den Einstellungen lässt sich von Hand pflegen.
Damit ein Lauf die neuen Fälle wenigstens vorschlagen kann, prüft diese
Heuristik den Firmennamen: Personalverleih, Vermittlung und die grossen
Vermittlungsfirmen sind erkennbar, ein normaler Arbeitgeber bleibt aussen vor.
Geraten wird nichts - lieber ein Vorschlag zu wenig als eine falsche Firma in
der Liste.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from .text import normalize

# Wörter und Wortpaare, die im Firmennamen auf Vermittlung hindeuten.
_WORDS = re.compile(
    r"\b(?:personalverleih|personalleasing|personalvermittlung|personalberatung"
    r"|personal\s+consulting|personalconsulting"
    r"|personaldienst(?:leistung|leister)?|jobvermittlung|stellenvermittlung"
    r"|arbeitsvermittlung|vermittlungsagentur|recruiting|recruitment|staffing"
    r"|tempor(?:a|ae|ä)r(?:arbeit|buero|büro)?|jobcenter|headhunting"
    r"|human resources|personal\s+ag|personal\s+gmbh)\b",
    re.IGNORECASE,
)

# Bekannte Vermittlungsfirmen; ein Namensteil genügt.
_BRANDS = (
    "adecco",
    "randstad",
    "manpower",
    "manpowergroup",
    "kelly services",
    "michael page",
    "hays",
    "rockstar",
    "rocket",
    "jobcloud",
    "orizon",
    "coopers",
    "experis",
    "flexsis",
    "gigroup",
    "universal-jobs",
    "impulse",
    "impuls",
    "personal eins",
    "oneagency",
    "yellowshark",
    "youcc",
    "artemis",
    "gulp",
)

_COMPOUND = re.compile(r"(?:personal|job|stellen)(?:vermittl|verleih|leasing)")


def looks_like_broker(name: str | None) -> bool:
    """Deutet der Firmenname auf einen Jobvermittler hin?

    Erkannt werden klare Wörter («Personalverleih», «Recruiting») und bekannte
    Vermittler. Ein Firmenname mit «Personal» allein genügt nicht: «Personal
    Restaurants AG» ist ein Wirt, kein Vermittler.
    """
    text = normalize(name)
    if not text:
        return False
    if any(brand in text for brand in _BRANDS):
        return True
    if _COMPOUND.search(text.replace(" ", "")):
        return True
    return bool(_WORDS.search(text))


def broker_candidates(
    names: Iterable[str | None], known: Iterable[str | None] = ()
) -> list[str]:
    """Vermittler aus einer Liste von Firmennamen, ohne die bekannten.

    Die Schreibweise des ersten Treffers bleibt erhalten, Doppelte fallen weg.
    """
    blocked = {normalize(name) for name in known if normalize(name)}
    found: list[str] = []
    seen: set[str] = set()
    for raw in names:
        company = " ".join(str(raw or "").split())
        key = normalize(company)
        if not company or not key or key in blocked or key in seen:
            continue
        if not looks_like_broker(company):
            continue
        seen.add(key)
        found.append(company)
    return found


__all__ = ["broker_candidates", "looks_like_broker"]
