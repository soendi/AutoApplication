"""Bewerbungsreife: Erfuellen die zwingenden Bedingungen einer Anzeige?

Die Trefferquote sagt, wie viele Stichworte und Sprachen vorkommen. Sie sagt
nicht, ob die Pflichtanforderungen erfuellt sind - «abgeschlossene
kaufmaennische Ausbildung», «Fuehrerausweis Kat. B», «3 Jahre Erfahrung mit
ERP», «Arbeitsbewilligung», «Schichtbereitschaft», «Franzoesisch
verhandlungssicher» oder «Wohnsitz in der Region».

Jede erkannte Anforderung bekommt eine von drei Stufen:

* ``erfuellt`` - mit Beleg aus Profil, Werdegang oder Sprachtabelle
* ``unklar`` - zum Beispiel eine Ausbildung ist vorhanden, aber nicht
  woertlich genannt, oder das Profil sagt zu einem Ausweis nichts
* ``nicht_erfuellt`` - ein geforderter Ausweis fehlt oder das Sprachniveau
  liegt unter der Forderung

Die Automatik legt nur bei «keine offene Pflichtanforderung» einen Entwurf an.
Sonst landet die Stelle in der Pruefliste; von Hand bewerben bleibt moeglich.
Die Einordnung ist nachvollziehbar: jede Zeile nennt ihren Grund.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable

from .text import experience_years, normalize

ERFUELLT = "erfuellt"
UNKLAR = "unklar"
NICHT_ERFUELLT = "nicht_erfuellt"

LABELS = {
    ERFUELLT: "erfüllt",
    UNKLAR: "unklar",
    NICHT_ERFUELLT: "nicht erfüllt",
}

# Reihenfolge in der Anzeige: erst was fehlt, dann was zu pruefen ist.
_ORDER = {NICHT_ERFUELLT: 0, UNKLAR: 1, ERFUELLT: 2}

# Ausstattung, Ausweise und Bereitschaft aus «Einstellungen - Persoenliches».
# Die Schluessel stehen so in den Einstellungen (``profile.merkmale``); ein
# gesetztes Haekchen ist ein Beleg im Profil.
CAPABILITIES: tuple[tuple[str, str], ...] = (
    ("kat_a", "Kat. A (Motorrad unbeschränkt)"),
    ("kat_a35", "Kat. A 35 kW (Motorrad bis 35 kW)"),
    ("kat_a1", "Kat. A1 (Motorrad bis 125 cm³)"),
    ("kat_b", "Kat. B (Personenwagen bis 3,5 t)"),
    ("kat_b1", "Kat. B1 (Kleinwagen bis 550 kg)"),
    ("kat_be", "Kat. BE (Personenwagen mit Anhänger)"),
    ("kat_c", "Kat. C (Lastwagen über 3,5 t)"),
    ("kat_c1", "Kat. C1 (Lastwagen bis 7,5 t)"),
    ("kat_ce", "Kat. CE (Lastwagen mit Anhänger)"),
    ("kat_c1e", "Kat. C1E (LKW bis 7,5 t mit Anhänger)"),
    ("kat_d", "Kat. D (Bus über 8 Plätze)"),
    ("kat_d1", "Kat. D1 (Kleinbus 9–16 Plätze)"),
    ("kat_de", "Kat. DE (Bus mit Anhänger)"),
    ("kat_d1e", "Kat. D1E (Kleinbus mit Anhänger)"),
    ("kat_f", "Kat. F (Motorfahrrad, Arbeitsfahrzeug)"),
    ("kat_g", "Kat. G (landwirtschaftliche Fahrzeuge)"),
    ("kat_m", "Kat. M (Motorfahrrad, alt)"),
    ("auto", "Eigenes Auto"),
    ("staplerschein", "Staplerschein"),
    ("arbeitsbewilligung", "Arbeitsbewilligung CH"),
    ("schicht", "Bereitschaft zur Schichtarbeit"),
    ("wochenende", "Wochenendarbeit"),
    ("pikettdienst", "Bereitschaft zum Pikettdienst"),
    ("adr", "ADR-Schein"),
)
CAPABILITY_LABELS = dict(CAPABILITIES)

_PERMIT_KEY = "arbeitsbewilligung"

_LICENCE_KEYS = frozenset(
    key for key, _label in CAPABILITIES if key.startswith("kat_")
)

# Höhere Kategorien schliessen die einfachere ein (Anhänger setzt das
# Zugfahrzeug voraus, A setzt A 35 kW voraus).
_LICENCE_IMPLIED_BY = {
    "kat_a35": ("kat_a",),
    "kat_b": ("kat_be",),
    "kat_c": ("kat_ce",),
    "kat_c1": ("kat_c1e",),
    "kat_d": ("kat_de",),
    "kat_d1": ("kat_d1e",),
}

_FOLD = str.maketrans({"ä": "a", "ö": "o", "ü": "u", "ß": "ss"})


def _fold(value: str) -> str:
    return normalize(value).translate(_FOLD)


@dataclass(frozen=True)
class Requirement:
    """Eine Pflichtanforderung aus der Anzeige."""

    kind: str
    label: str
    detail: str = ""
    years: int = 0
    language: str = ""
    level: float = 0.0

    @property
    def key(self) -> tuple[str, str]:
        return (self.kind, self.detail or self.language)


@dataclass(frozen=True)
class Finding:
    """Ergebnis zu einer Anforderung, mit Beleg oder Grund."""

    requirement: Requirement
    status: str
    reason: str

    @property
    def open(self) -> bool:
        return self.status != ERFUELLT

    @property
    def text(self) -> str:
        label = self.requirement.label
        return f"{label}: {LABELS.get(self.status, self.status)} – {self.reason}"


@dataclass(frozen=True)
class Readiness:
    """Alle Befunde einer Anzeige."""

    findings: tuple[Finding, ...] = ()

    @property
    def open_findings(self) -> tuple[Finding, ...]:
        return tuple(item for item in self.findings if item.open)

    @property
    def missing(self) -> tuple[Finding, ...]:
        return tuple(
            item for item in self.findings if item.status == NICHT_ERFUELLT
        )

    @property
    def unclear(self) -> tuple[Finding, ...]:
        return tuple(item for item in self.findings if item.status == UNKLAR)

    @property
    def level(self) -> str:
        """«reif», «pruefen» oder «offen» - die Ampel der Bewerbungsreife."""
        if self.missing:
            return "offen"
        if self.unclear:
            return "pruefen"
        return "reif"

    @property
    def label(self) -> str:
        return {
            "reif": "reif",
            "pruefen": "prüfen",
            "offen": "Lücke",
        }.get(self.level, "")

    def summary(self, limit: int = 3) -> str:
        """Kurze Begruendung fuer Mauszeiger und Dialog."""
        if not self.findings:
            return "Keine zwingenden Anforderungen erkannt."
        if not self.open_findings:
            return "Alle zwingenden Anforderungen erfüllt."
        parts = [item.text for item in self.open_findings[:limit]]
        rest = len(self.open_findings) - len(parts)
        text = "\n".join(parts)
        if rest > 0:
            text += f"\n… und {rest} weitere"
        return text

    def as_dict(self) -> dict[str, Any]:
        return {
            "level": self.level,
            "label": self.label,
            "open": len(self.open_findings),
            "missing": len(self.missing),
            "unclear": len(self.unclear),
            "findings": [
                {
                    "kind": item.requirement.kind,
                    "label": item.requirement.label,
                    "status": item.status,
                    "reason": item.reason,
                }
                for item in self.findings
            ],
        }


# ----------------------------------------------------------------------
# Anforderungen aus der Anzeige lesen
# ----------------------------------------------------------------------
_EDUCATION = re.compile(
    r"\b(?:abgeschlossene[srn]?|erfolgreich abgeschlossene[srn]?|solide[srn]?|"
    r"fundierte[srn]?|gute[srn]?)\s+"
    r"(?:(kaufm(?:a|ae|ä)nnische[srn]?|technische[srn]?|handwerkliche[srn]?|"
    r"berufliche[srn]?|einschl(?:ae|ä)gige[srn]?)\s+)?"
    r"(ausbildung|berufsausbildung|berufslehre|lehre|grundausbildung|studium|"
    r"weiterbildung|hochschulabschluss)\b"
)
# Die Fachrichtung nach dem Abschluss: «Studium in Informatik»,
# «Berufsausbildung als Informatiker:in EFZ».
_EDUCATION_FIELD = re.compile(
    r"\b(?:in|als|f(?:u|ü)r)\s+"
    r"([a-zäöüß0-9][a-zäöüß0-9&/.,:+\- ]{2,60}?)"
    r"(?=[,.;\n(]|\s+(?:oder|mit|und|sowie|von)\b|$)",
    re.IGNORECASE,
)
_EDUCATION_MARKERS = (
    "ausbildung",
    "lehre",
    "lehrabschluss",
    "berufsschule",
    "berufslehre",
    "berufsausbildung",
    "efz",
    "faehigkeitszeugnis",
    "fähigkeitszeugnis",
    "studium",
    "diplom",
    "bachelor",
    "master",
    "fachhochschule",
    "berufsmatura",
    "matura",
)
_STUDY_MARKERS = (
    "studium",
    "bachelor",
    "master",
    "fachhochschule",
    "hochschule",
    "universit",
    "bsc",
    "msc",
)
# «Kenntnisse in Java und Linux» - ohne «von Vorteil» ist das eine Forderung.
_KNOWLEDGE = re.compile(
    r"\bkenntnisse\s+(?:in|mit|von)\s+"
    r"([a-z0-9äöü&/.,:+\- ]{2,70}?)"
    r"(?=[,.;\n]|\s+(?:sind|ist|erforderlich|zwingend|vorausgesetzt)\b|$)",
    re.IGNORECASE,
)
# «von Vorteil», «wünschenswert» und Ähnliches sind keine Pflicht.
_OPTIONAL_CUE = re.compile(
    r"\b(?:von vorteil|vorteilhaft|w(?:u|ü)nschenswert|idealerweise|"
    r"optional|nice to have|pluspunkt|nicht zwingend)\b"
)
_LICENCE = re.compile(
    r"\b(?:f(?:u|ue|ü)hrerausweis|fahrausweis|f(?:u|ue|ü)hrerschein)"
    r"(?:\s*(?:kat\.?|kategorie)\s*([a-z]\d?[a-z]?))?"
)
_LKW_TAIL = re.compile(r"\b(?:lkw|lastwagen|lastkraftwagen)\b")
# «Kat. A 35 kW» oder «Kat. A beschränkt» ist eine eigene Kategorie, nicht
# die unbeschränkte Kat. A. 25 kW ist die alte Beschränkung; wer 35 kW
# fahren darf, erfüllt sie ebenfalls.
_LICENCE_RESTRICTION = re.compile(
    r"\s*[,;]?\s*(?:(?:25|35)\s*kw|beschr(?:a|ae|ä)nkt)"
)
_CATEGORY_LABELS = {"A35": "A 35 kW"}
# «Kat. A» auch ohne das Wort «Führerausweis» davor: Anzeigen schreiben
# «Führerausweis Kat. A1 und Kat. A» und meinen beide Kategorien.
_CATEGORY = re.compile(
    r"\b(?:kat\.?|kategorie)\s*"
    r"(a35|a1|a|b1|be|b|c1e|c1|ce|c|d1e|d1|de|d|f|g|m)\b",
    re.IGNORECASE,
)
_STAPLER = re.compile(
    r"\b(?:staplerschein|staplerausweis|staplerf(?:u|ue|ü)hrerschein|"
    r"gabelstapler(?:schein|ausweis)?)\b"
)
_CAR = re.compile(
    r"\b(?:eigenes|eigener|eigenen)\s+(?:auto|fahrzeug|pkw|personenwagen)\b"
    r"|\bf(?:u|ue|ü)hrerschein\s+und\s+(?:eigenes\s+)?(?:auto|fahrzeug)\b"
    r"|\bpkw\s+(?:vorhanden|erforderlich|zwingend)\b"
)
_WEEKEND = re.compile(
    r"\b(?:wochenendarbeit|wochenendeins(?:a|ae|ä)tze?|samstagsarbeit|"
    r"arbeit\s+an\s+wochenenden)\b"
)

# Woerter, die ein Haekchen aus den Einstellungen auch im Freitext belegen.
_CAPABILITY_HINTS = {
    "auto": ("eigenes auto", "eigener pkw", "eigenen pkw", "fahrzeug vorhanden"),
    "staplerschein": ("staplerschein", "staplerausweis", "gabelstapler"),
    "schicht": ("schicht",),
    "wochenende": ("wochenendarbeit", "wochenende", "samstagsarbeit"),
    "pikettdienst": ("pikett",),
    "adr": ("adr-schein", "adr schein", "adr-bescheinigung", "adr", "gefahrgut"),
}
# Pikettdienst und ADR-Schein aus der Anzeige lesen.
_ONCALL = re.compile(
    r"\bpikett(?:dienst|bereitschaft|einsatz|pikett)?\b"
)
_ADR = re.compile(
    r"\badr(?:[-\s](?:schein|bescheinigung|ausweis|schulung))?\b"
    r"(?![-\s]?(?:konvention|übereinkommen|uebereinkommen|abkommen))"
)
_YEARS = re.compile(
    r"\b(?:mindestens\s+)?(\d{1,2})\s*(?:\+)?\s*jahre?n?\s+"
    r"(?:berufs)?erfahrung(?:\s+(?:in|mit)\s+"
    r"([a-z0-9äöü&/.,\- ]{2,45}?))?(?=[,.;:\n]|\s+(?:in|mit|von|bei)\s|$)"
)
_EXPERIENCE = re.compile(
    r"\berfahrung(?:en)?\s+(?:in|im|mit)\s+"
    r"(?:(?:bereich|gebiet)\s+|der\s+|dem\s+|den\s+)?"
    r"([a-z0-9äöü&/.,\- ]{2,45}?)"
    r"(?=[,.;:\n]|\s+(?:in|mit|von|bei)\s|$)"
)
_PERMIT = re.compile(
    r"\b(?:arbeitsbewilligung|aufenthaltsbewilligung|"
    r"niederlassungsbewilligung|bewilligung zur arbeitsaufnahme|"
    r"gueltige arbeitsbewilligung|gultige arbeitsbewilligung|"
    r"gültige arbeitsbewilligung)\b"
)
_SHIFT = re.compile(
    r"\b(?:bereitschaft zu\s+)?(?:schichtarbeit|schichtbereitschaft|"
    r"schichtdienst|3-schicht|zweischicht|wechselschicht|nachtschicht)\b"
)
_REGION = re.compile(
    r"\b(?:wohnsitz\s+(?:in|im)\s+(?:der|die)\s+(?:region|nahe|naehe|nähe|"
    r"umgebung)|in\s+der\s+region\s+wohnhaft|wohnhaft\s+in\s+der\s+region|"
    r"wohnsitz\s+in\s+der\s+schweiz)\b"
)

_LANGUAGES = (
    ("deutsch", ("deutsch", "german", "allemand")),
    ("englisch", ("englisch", "english", "anglais")),
    ("französisch", ("französisch", "franzoesisch", "francais", "français", "french")),
    ("italienisch", ("italienisch", "italian", "italien")),
    ("spanisch", ("spanisch", "spanish", "espagnol", "espanol")),
)

# Nur ein Satz mit Anforderungs-Signal fordert eine Sprache; «Wir sprechen
# Deutsch» ist keine Anforderung.
_LANGUAGE_CUE = re.compile(
    r"(?:kenntnis|sprach|verhandlungssicher|fliessend|fließend|sehr gut|"
    r"gute|niveau|vorausgesetzt|erforderlich|zwingend|muttersprache|"
    r"fluent|native|a1|a2|b1|b2|c1|c2)"
)

_LEVEL_WORDS = (
    (0.9, ("verhandlungssicher", "fliessend", "fließend", "sehr gut", "perfekt", "c1", "c2")),
    (0.4, ("grundkenntnis", "basiskenntnis", "anfänger", "anfaenger", "a1", "a2")),
    (0.7, ("gute", "guter", "gut ", "b1", "b2", "kommunikation")),
)

# Woerter, die als Thema einer Erfahrungsforderung nichts aussagen.
_STOPWORDS = {
    "mit", "in", "im", "der", "die", "das", "den", "dem", "des", "und",
    "oder", "von", "bei", "als", "für", "fuer", "sowie", "einem", "einer",
    "einem", "guten", "gute", "sehr", "mindestens", "erfahrung", "kenntnisse",
}


# Die Anzeige wird gefaltet gelesen; fuer die Beschriftung kommt der
# Umlaut zurueck.
_ADJECTIVE_LABELS = {
    "kaufmannische": "kaufmännische",
    "kaufmaennische": "kaufmännische",
    "einschlagige": "einschlägige",
}


def _topic(detail: str) -> str:
    """Das Thema einer Erfahrungsforderung, ohne Füllwörter."""
    words = [
        word
        for word in re.split(r"[\s,;/]+", detail.strip(" .,;:-"))
        if word and _fold(word) not in _STOPWORDS
    ]
    # «Netzwerk- und Kommunikationstechnologien» ohne das Bindewort lesen.
    kept = words[:4]
    if not kept:
        return ""
    return re.sub(r"-\s+", "-", " ".join(kept))


def _clauses(text: str) -> list[str]:
    """Anzeigentext in Abschnitte und Saetze zerlegen."""
    lines = [line.strip() for line in (text or "").splitlines()]
    parts: list[str] = []
    for line in lines:
        if not line:
            continue
        # «Führerausweis Kat. C» nicht am Punkt trennen: die Kategorie
        # gehört zum Ausweis und ginge sonst verloren.
        line = re.sub(r"\bKat\.(?=\s)", "Kat", line, flags=re.IGNORECASE)
        parts.extend(
            part.strip() for part in re.split(r"(?<=[.!?;])\s+", line) if part.strip()
        )
    return parts


def _language_requirement(clause: str, name: str) -> Requirement | None:
    """Fordert dieser Satz die Sprache - und auf welchem Niveau?"""
    folded = _fold(clause)
    names = next((entry for entry in _LANGUAGES if entry[0] == name), None)
    if names is None:
        return None
    if not any(_fold(alias) in folded for alias in names[1]):
        return None
    if not _LANGUAGE_CUE.search(folded):
        return None
    level = 0.6
    for weight, words in _LEVEL_WORDS:
        if any(word in folded for word in words):
            level = weight
            break
    return Requirement(
        kind="sprache",
        label=f"Sprache {name.title()}",
        language=name,
        level=level,
    )


def _licence_categories(folded: str) -> list[str]:
    """Alle geforderten Ausweis-Kategorien eines Satzes.

    «Führerausweis Kat. A1 und Kat. A» nennt zwei Kategorien; beide zählen.
    Nennt der Satz nur «Führerausweis» oder «Führerschein LKW», gilt Kat. B
    beziehungsweise Kat. C.
    """
    licence = _LICENCE.search(folded)
    if licence is None:
        # Ohne «Führerausweis»/«Führerschein» ist «Kategorie A» kein Ausweis
        # (etwa «Kategorie A Kunden»).
        return []
    found: list[str] = []
    for match in _CATEGORY.finditer(folded):
        category = match.group(1).upper()
        tail = folded[match.end() : match.end() + 30]
        if category == "A" and _LICENCE_RESTRICTION.match(tail):
            # «Führerausweis Kat. A 35 kW» ist die beschränkte Kategorie.
            category = "A35"
        if category not in found:
            found.append(category)
    if found:
        return found
    tail = folded[licence.end() : licence.end() + 30]
    # «Fuehrerschein LKW» nennt keine Kategorie: das ist Kat. C.
    return ["C"] if _LKW_TAIL.search(tail) else ["B"]


def _education_label(kind: str, adjective: str, field: str) -> str:
    """Lesbare Beschriftung des geforderten Abschlusses."""
    base = (
        "Abgeschlossenes Studium"
        if kind == "studium"
        else "Abgeschlossene Ausbildung"
    )
    if kind == "ausbildung" and adjective:
        readable = _ADJECTIVE_LABELS.get(adjective, adjective)
        base = f"Abgeschlossene {readable.capitalize()} Ausbildung"
    if field:
        base += " (" + " ".join(field.split()[:4]) + ")"
    return base


def requirements(job: dict[str, Any]) -> list[Requirement]:
    """Alle zwingenden Anforderungen einer Anzeige.

    Gelesen werden Titel, Stichworte und Beschreibung. Doppelte Anforderungen
    zaehlen einmal.
    """
    text = "\n".join(
        str(job.get(key) or "")
        for key in ("title", "keywords", "description")
    )
    found: dict[tuple[str, str], Requirement] = {}

    def add(requirement: Requirement | None) -> None:
        if requirement is not None and requirement.key not in found:
            found[requirement.key] = requirement

    for clause in _clauses(text):
        folded = _fold(clause)
        # «von Vorteil» und «wünschenswert» sind keine Pflicht.
        if _OPTIONAL_CUE.search(folded):
            continue
        education = _EDUCATION.search(folded)
        if education:
            word = (education.group(2) or "").lower()
            kind = (
                "studium"
                if word in {"studium", "hochschulabschluss"}
                else "ausbildung"
            )
            adjective = (education.group(1) or "").strip()
            field = ""
            field_match = _EDUCATION_FIELD.search(clause)
            if field_match:
                field = field_match.group(1).strip(" .,;:-")
            detail = _fold(field) if field else adjective
            add(
                Requirement(
                    kind=kind,
                    label=_education_label(kind, adjective, field),
                    detail=detail,
                )
            )
        knowledge = _KNOWLEDGE.search(clause)
        if knowledge:
            topic = knowledge.group(1).strip(" .,;:-")
            short = " ".join(topic.split()[:4])
            if short:
                add(
                    Requirement(
                        kind="kenntnis",
                        label=f"Kenntnisse in {short}",
                        detail=_fold(topic),
                    )
                )
        for category in _licence_categories(folded):
            add(
                Requirement(
                    kind="ausweis",
                    label=(
                        "Führerausweis Kat. "
                        f"{_CATEGORY_LABELS.get(category, category)}"
                    ),
                    detail=category,
                )
            )
        if _STAPLER.search(folded):
            add(
                Requirement(
                    kind="stapler", label="Staplerschein", detail="staplerschein"
                )
            )
        if _CAR.search(folded):
            add(Requirement(kind="auto", label="Eigenes Auto", detail="auto"))
        if _WEEKEND.search(folded):
            add(
                Requirement(
                    kind="wochenende", label="Wochenendarbeit", detail="wochenende"
                )
            )
        if _PERMIT.search(folded):
            add(Requirement(kind="bewilligung", label="Arbeitsbewilligung"))
        if _SHIFT.search(folded):
            add(
                Requirement(
                    kind="schicht",
                    label="Bereitschaft zu Schichtarbeit",
                    detail="schicht",
                )
            )
        if _ONCALL.search(folded):
            add(
                Requirement(
                    kind="pikett",
                    label="Bereitschaft zum Pikettdienst",
                    detail="pikettdienst",
                )
            )
        if _ADR.search(folded):
            add(Requirement(kind="adr", label="ADR-Schein", detail="adr"))
        if _REGION.search(folded):
            add(Requirement(kind="wohnsitz", label="Wohnsitz in der Region"))
        for match in _YEARS.finditer(folded):
            years = int(match.group(1))
            topic = _topic(match.group(2) or "")
            label = f"{years} Jahre Erfahrung"
            if topic:
                label += f" mit {topic}"
            add(
                Requirement(
                    kind="erfahrung",
                    label=label,
                    detail=topic,
                    years=years,
                )
            )
        for match in _EXPERIENCE.finditer(folded):
            topic = _topic(match.group(1))
            if not topic:
                continue
            add(
                Requirement(
                    kind="erfahrung",
                    label=f"Erfahrung mit {topic}",
                    detail=topic,
                )
            )
        for name, _aliases in _LANGUAGES:
            add(_language_requirement(clause, name))
    return list(found.values())


def wants_commercial_education(job: Any) -> bool:
    """Fordert die Anzeige eine kaufmaennische Ausbildung?

    Gelesen wird die Anforderungserkennung. Es zaehlt nur eine Ausbildung mit
    dem Zusatz «kaufmaennisch», nicht ein beliebiges Vorkommen der beiden
    Woerter irgendwo in der Anzeige.
    """
    row = job.to_row() if hasattr(job, "to_row") else job
    if not isinstance(row, dict):
        return False
    for requirement in requirements(row):
        if requirement.kind != "ausbildung":
            continue
        folded = _fold(f"{requirement.label} {requirement.detail}")
        if "kaufmannisch" in folded or "kaufmaennisch" in folded:
            return True
    return False


# ----------------------------------------------------------------------
# Anforderungen gegen das Profil pruefen
# ----------------------------------------------------------------------
def _education_status(
    requirement: Requirement, evidence: str
) -> tuple[str, str]:
    """Abschluss der Anzeige gegen Werdegang und Ausbildung prüfen."""
    detail = requirement.detail
    field_words = [
        word
        for word in re.split(r"[^a-z0-9äöü]+", detail)
        if len(word) >= 4 and word not in _STOPWORDS
    ]
    field_present = bool(field_words) and any(
        word in evidence for word in field_words
    )
    has_education = any(
        marker in evidence for marker in _EDUCATION_MARKERS
    )
    if requirement.kind == "studium":
        has_study = any(marker in evidence for marker in _STUDY_MARKERS)
        # Eine Lehre als «Informatiker» ist kein Studium «Informatik»: die
        # Fachrichtung zaehlt nur zusammen mit einem Studienbeleg.
        if has_study and field_present:
            return ERFUELLT, f"«{requirement.label}» steht im Werdegang"
        if has_study:
            return (
                UNKLAR,
                "Studium vorhanden, die Fachrichtung ist nicht wörtlich genannt",
            )
        if has_education:
            return (
                NICHT_ERFUELLT,
                f"{requirement.label} gefordert, im Profil steht eine andere "
                "Ausbildung",
            )
        return UNKLAR, "Im Profil ist kein Studium genannt"
    if field_present:
        return ERFUELLT, f"«{requirement.label}» steht im Werdegang"
    if field_words:
        if has_education:
            return (
                UNKLAR,
                f"Ausbildung vorhanden, «{detail}» aber nicht wörtlich genannt",
            )
        return NICHT_ERFUELLT, f"Keine «{detail}» Ausbildung im Werdegang"
    # Ohne Fachrichtung zaehlt die Ausbildungsart wie bisher.
    if not detail:
        if has_education:
            return ERFUELLT, "Ausbildung im Werdegang genannt"
        return UNKLAR, "Im Werdegang ist keine abgeschlossene Ausbildung genannt"
    if detail in evidence:
        return ERFUELLT, f"«{detail}» steht im Werdegang"
    if has_education:
        return (
            UNKLAR,
            f"Ausbildung vorhanden, «{detail}» aber nicht wörtlich genannt",
        )
    return NICHT_ERFUELLT, f"Keine «{detail}» Ausbildung im Werdegang"


def _knowledge_status(
    requirement: Requirement, evidence: str
) -> tuple[str, str]:
    """Geforderte Kenntnisse im Profil suchen."""
    words = [
        word for word in requirement.detail.split() if len(word) >= 3
    ]
    if words and any(word in evidence for word in words):
        return ERFUELLT, f"«{requirement.label}» steht im Profil"
    return UNKLAR, "Im Profil steht dazu nichts"


def _licence_key(category: str) -> str:
    """Kategorie eines Ausweises als Schluessel der Einstellungen."""
    value = category.strip().lower().replace(" ", "")
    return f"kat_{value}"


def _capability_status(
    requirement: Requirement, evidence: str, capabilities: dict[str, bool]
) -> tuple[str, str]:
    """Häkchen aus den Einstellungen gegen die Anforderung prüfen."""
    key = requirement.detail or requirement.kind
    label = CAPABILITY_LABELS.get(key, requirement.label)
    if capabilities.get(key):
        return ERFUELLT, f"«{label}» in den Einstellungen angehakt"
    flat = _fold(evidence)
    if any(hint in flat for hint in _CAPABILITY_HINTS.get(key, ())):
        return ERFUELLT, f"«{label}» steht im Profil"
    # Ein leeres Häkchen ist keine Absage: Es kann heissen, dass die Angabe
    # fehlt. «Unklar» führt in die Prüfliste, statt die Stelle als Lücke
    # abzutun – so gelten bestehende Profile nach dem Update weiter.
    return UNKLAR, f"«{label}» ist in den Einstellungen nicht angehakt"


def _licence_status(
    category: str,
    evidence: str,
    licences: str,
    capabilities: dict[str, bool] | None = None,
) -> tuple[str, str]:
    capabilities = capabilities or {}
    key = _licence_key(category)
    label = CAPABILITY_LABELS.get(key, f"Ausweis Kat. {category}")
    if capabilities.get(key):
        return ERFUELLT, f"«{label}» in den Einstellungen angehakt"
    for implied in _LICENCE_IMPLIED_BY.get(key, ()):
        if capabilities.get(implied):
            return (
                ERFUELLT,
                f"«{CAPABILITY_LABELS.get(implied, implied)}» schliesst "
                f"«{label}» ein",
            )
    flat = _fold(evidence)
    patterns = (
        rf"f(?:u|ue|ü)hrerausweis[^.\n]{{0,20}}kat\.?\s*{category.lower()}",
        rf"fahrausweis[^.\n]{{0,20}}kat\.?\s*{category.lower()}",
        rf"f(?:u|ue|ü)hrerschein[^.\n]{{0,20}}kat\.?\s*{category.lower()}",
        rf"kat\.?\s*{category.lower()}\b",
        rf"kategorie\s*{category.lower()}\b",
    )
    if category.upper() == "A35":
        # Im Freitext steht die Beschränkung als «A 35 kW» oder «A beschränkt».
        patterns += (
            r"kat\.?\s*a\s*35\s*kw\b",
            r"\ba\s*35\s*kw\b",
            r"kat\.?\s*a\s*beschr(?:a|ae|ä)nkt\b",
        )
    if any(re.search(pattern, flat) for pattern in patterns):
        return ERFUELLT, f"Ausweis Kat. {category} im Profil eingetragen"
    if any(
        word in flat
        for word in (
            "fuhrerausweis",
            "fuehrerausweis",
            "führerausweis",
            "fahrausweis",
            "fuhrerschein",
            "führerschein",
        )
    ):
        return UNKLAR, f"Ausweis vorhanden, Kat. {category} nicht wörtlich genannt"
    if capabilities and any(capabilities.get(other) for other in _LICENCE_KEYS):
        # Ein Ausweis ist angehakt, dieser aber nicht: das ist eine Lücke.
        return (
            NICHT_ERFUELLT,
            f"«{label}» ist in den Einstellungen nicht angehakt",
        )
    if not licences.strip():
        return UNKLAR, "Im Profil ist kein Ausweis eingetragen"
    return NICHT_ERFUELLT, f"Kat. {category} fehlt in den eingetragenen Ausweisen"


def _permit_status(
    evidence: str,
    licences: str,
    capabilities: dict[str, bool] | None = None,
) -> tuple[str, str]:
    if (capabilities or {}).get(_PERMIT_KEY):
        return ERFUELLT, "«Arbeitsbewilligung CH» in den Einstellungen angehakt"
    flat = _fold(evidence)
    if any(word in flat for word in ("arbeitsbewilligung", "aufenthaltsbewilligung", "niederlassungsbewilligung")):
        return ERFUELLT, "Bewilligung im Profil eingetragen"
    if any(word in flat for word in ("schweizer buerger", "schweizer bürger", "niederlassung c")):
        return ERFUELLT, "Bewilligung oder Schweizer Bürgerrecht im Profil"
    if not licences.strip():
        return UNKLAR, "Im Profil ist keine Bewilligung eingetragen"
    return NICHT_ERFUELLT, "Keine Arbeitsbewilligung in den Ausweisen genannt"


def _experience_status(
    requirement: Requirement, evidence: str, available: int | None
) -> tuple[str, str]:
    topic = requirement.detail
    if topic:
        words = [word for word in topic.split() if len(word) >= 3]
        present = any(_fold(word) in _fold(evidence) for word in words)
        if words and not present:
            return UNKLAR, f"«{topic}» steht nicht im Werdegang"
    if not requirement.years:
        return ERFUELLT, f"«{topic}» steht im Werdegang" if topic else "Erfahrung vorhanden"
    if available is None:
        return UNKLAR, "Im Werdegang ist kein Zeitraum lesbar"
    if available >= requirement.years:
        return ERFUELLT, f"{available} Jahre im Werdegang, {requirement.years} gefordert"
    return (
        NICHT_ERFUELLT,
        f"{available} Jahre im Werdegang, {requirement.years} gefordert",
    )


def _language_status(
    requirement: Requirement, languages: Iterable[dict[str, str]]
) -> tuple[str, str]:
    from .matching import language_weight

    name = _fold(requirement.language)
    entry = next(
        (
            item
            for item in languages
            if _fold(str(item.get("sprache") or "")) == name
            or name in _fold(str(item.get("sprache") or ""))
        ),
        None,
    )
    if entry is None:
        return UNKLAR, f"{requirement.language.title()} steht nicht im Profil"
    weight = language_weight(str(entry.get("niveau") or ""))
    level = str(entry.get("niveau") or "ohne Niveau")
    if weight + 1e-9 >= requirement.level:
        return ERFUELLT, f"Im Profil «{level}»"
    demanded = {
        0.9: "verhandlungssicher",
        0.7: "gut",
        0.6: "Grundkenntnisse",
        0.4: "Grundkenntnisse",
    }.get(requirement.level, "gut")
    return (
        NICHT_ERFUELLT,
        f"{demanded} gefordert, im Profil «{level}»",
    )


def _region_status(job: dict[str, Any], max_commute_km: float) -> tuple[str, str]:
    distance = job.get("distance_km")
    if distance is None:
        return UNKLAR, "Arbeitsweg unbekannt"
    limit = max_commute_km if max_commute_km > 0 else 45
    if float(distance) <= limit:
        return ERFUELLT, f"{float(distance):.0f} km vom Wohnort"
    return NICHT_ERFUELLT, f"{float(distance):.0f} km entfernt (Grenze {limit:.0f} km)"


def check_readiness(
    job: dict[str, Any],
    profile: dict[str, Any],
    *,
    max_commute_km: float = 0,
    requirements_found: list[Requirement] | None = None,
    capabilities: dict[str, bool] | None = None,
) -> Readiness:
    """Bewerbungsreife einer Anzeige gegen das Profil pruefen.

    ``profile`` kommt aus :meth:`Settings.profile` und enthaelt Werdegang,
    Sprachen sowie die Felder ``ausbildung`` und ``ausweise``. ``capabilities``
    sind die Haekchen aus «Persoenliches» (eigenes Auto, Fuehrerscheine,
    Staplerschein, Schicht- und Wochenendarbeit).
    """
    found = (
        list(requirements_found)
        if requirements_found is not None
        else requirements(job)
    )
    caps = {str(key): bool(value) for key, value in (capabilities or {}).items()}
    werdegang = str(profile.get("werdegang") or "")
    education = str(profile.get("ausbildung") or "")
    licences = str(profile.get("ausweise") or "")
    evidence = "\n".join(
        part
        for part in (
            werdegang,
            education,
            licences,
            str(profile.get("interessen") or ""),
            str(profile.get("faehigkeiten") or ""),
            str(profile.get("verfuegbar") or ""),
        )
        if part
    )
    available_years = experience_years(werdegang)
    if available_years is None:
        raw_years = str(profile.get("erfahrung_jahre") or "").strip()
        if raw_years.isdigit():
            available_years = int(raw_years)
    languages = profile.get("sprachen_liste")
    if not isinstance(languages, list):
        languages = []

    findings: list[Finding] = []
    for requirement in found:
        if requirement.kind in {"ausbildung", "studium"}:
            status, reason = _education_status(
                requirement, _fold(evidence)
            )
        elif requirement.kind == "kenntnis":
            status, reason = _knowledge_status(requirement, _fold(evidence))
        elif requirement.kind == "ausweis":
            status, reason = _licence_status(
                requirement.detail or "B", evidence, licences, caps
            )
        elif requirement.kind in {
            "schicht",
            "auto",
            "stapler",
            "wochenende",
            "pikett",
            "adr",
        }:
            status, reason = _capability_status(requirement, evidence, caps)
        elif requirement.kind == "bewilligung":
            status, reason = _permit_status(evidence, licences, caps)
        elif requirement.kind == "schicht":
            if "schicht" in _fold(evidence):
                status, reason = ERFUELLT, "Schichtbereitschaft im Profil"
            else:
                status, reason = (
                    UNKLAR,
                    "Im Profil steht nichts zu Schichtarbeit",
                )
        elif requirement.kind == "erfahrung":
            status, reason = _experience_status(
                requirement, evidence, available_years
            )
        elif requirement.kind == "sprache":
            status, reason = _language_status(requirement, languages)
        elif requirement.kind == "wohnsitz":
            status, reason = _region_status(job, max_commute_km)
        else:
            continue
        findings.append(Finding(requirement, status, reason))

    findings.sort(
        key=lambda item: (
            _ORDER.get(item.status, 3),
            item.requirement.label.casefold(),
        )
    )
    return Readiness(tuple(findings))


def readiness_badge(readiness: Readiness) -> tuple[str, str]:
    """Text und Mauszeiger fuer die Spalte «Reife»."""
    if not readiness.findings:
        return "–", "Keine zwingenden Anforderungen erkannt"
    if readiness.level == "reif":
        return "✓ reif", readiness.summary()
    count = len(readiness.open_findings)
    if readiness.level == "offen":
        return f"✗ {count}", readiness.summary()
    return f"? {count}", readiness.summary()


__all__ = [
    "ERFUELLT",
    "Finding",
    "LABELS",
    "NICHT_ERFUELLT",
    "Readiness",
    "Requirement",
    "UNKLAR",
    "CAPABILITIES",
    "CAPABILITY_LABELS",
    "check_readiness",
    "readiness_badge",
    "requirements",
]
