"""Kleine Text- und Rechenhelfer fuer AutoApplication."""

from __future__ import annotations

import codecs
import html
import math
import re
from datetime import date, datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlparse

from .names import (
    gender_of,
    is_first_name,
    is_last_name,
    last_name,
    split_person_name,
)

_TAG_RE = re.compile(r"<[^>]+>")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_OBFUSCATED_AT = re.compile(r"\s*[\[\(\{]\s*(?:at|ät)\s*[\]\)\}]\s*", re.IGNORECASE)
_OBFUSCATED_DOT = re.compile(
    r"\s*[\[\(\{]\s*(?:dot|punkt)\s*[\]\)\}]\s*", re.IGNORECASE
)
_CONTACT_RE = re.compile(
    # Nur innerhalb einer Zeile: «Herr Wild» und der Anfang der nächsten
    # Zeile («Heinrich») sind keine zwei Namen.
    r"\b(Herr|Herrn|Frau)[ \t]+("
    r"(?:[A-ZÄÖÜ][a-zäöüß]{1,4}\.[ \t]+)*"  # Titel wie "Dr. "
    r"[A-ZÄÖÜ][a-zäöüß\-]+(?:[ \t]+[A-ZÄÖÜ][a-zäöüß\-]+)?"
    r")"
)
_CONTACT_TITLES = {
    "dr", "prof", "dipl", "med", "phil", "ing", "lic", "hans",
}
# Kontaktangabe ohne Anrede: "Weitere Auskuenfte unter: Claudio Zai, ...".
# Nur die Beschriftung ist gross-/kleinschreibunempfindlich; der Name muss
# gross geschrieben sein, sonst wuerde "Kontakt - wir freuen uns" als Person
# gelesen.
_CONTACT_LABEL = (
    r"(?:weitere\s+)?ausk[\u00fc\u00fc]nfte\s+unter|auskunft\s+(?:unter|bei)"
    r"|ansprech(?:person|partner(?:in)?)|kontakt(?:person)?"
    r"|personalleiter(?:in)?|produktionsleiter(?:in)?|teamleiter(?:in)?"
    r"|gesch[\u00e4a]ftsf[\u00fc\u00fc]hrer(?:in)?|personalchef(?:in)?"
)
_CONTACT_NAME_RE = re.compile(
    r"(?i:" + _CONTACT_LABEL + r")[\s,:\-\u2013]*"
    r"([A-Z\u00c4\u00d6\u00dc][a-z\u00e4\u00f6\u00fc\u00df\-]+[ \t]+"
    r"[A-Z\u00c4\u00d6\u00dc][a-z\u00e4\u00f6\u00fc\u00df\-]+)"
)
_CONTACT_NAME_STOP = {
    "team", "personal", "personalabteilung", "bewerbung", "bewerbungen",
    "sekretariat", "empfang", "info", "office", "telefon", "montag",
    "wir", "uns", "dich", "sie", "ihr", "ihnen", "gerne", "gern",
    "unser", "unsere", "unserem", "dein", "deine", "ihre", "und",
    "oder", "bei", "mit", "f\u00fcr", "fuer", "der", "die", "das",
}
_CONTACT_NAME_PLACEHOLDER = {
    "divers", "diverse", "unbekannt", "name", "nachname", "vorname",
    "mustermann", "beispiel", "bewerber", "kandidat", "kandidatin",
}
_CONTACT_STOP = {
    "und", "oder", "von", "vom", "in", "im", "der", "die", "das", "den",
    "bei", "mit", "für", "fuer", "als", "ihr", "ihre",
}
_SPACE_RE = re.compile(r"[ \t\u00a0]+")
_WORD_RE = re.compile(r"[A-Za-zÄÖÜäöüß][A-Za-zÄÖÜäöüß0-9\-+/.]{1,}")


def strip_html(value: str | None) -> str:
    """HTML aus dem Stellenportal in lesbaren Text verwandeln.

    Auskommentierte Stellen (``<!-- ... -->``) werden entfernt: sie stehen
    nicht auf der Seite und taugen nicht als Kontaktangabe.
    """
    if not value:
        return ""
    text = str(value)
    # Auswahllisten sind keine Anzeige: die Optionen einer Anrede-Auswahl
    # ("Herr", "Frau", "Divers") wuerden sonst zu einem Namen zusammenkleben.
    # Skripte bleiben stehen, weil manche Portale den Kontakt nur dort ablegen.
    text = re.sub(r"(?is)<select\b.*?</select\s*>", " ", text)
    text = re.sub(r"(?is)<option\b.*?</option\s*>", " ", text)
    text = re.sub(r"(?s)<!--.*?-->", " ", text)
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"(?i)<li[^>]*>", "- ", text)
    text = re.sub(r"(?i)</(p|li|div|tr|h[1-6]|ul|ol)>", "\n", text)
    text = _TAG_RE.sub(" ", text)
    text = html.unescape(text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _SPACE_RE.sub(" ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


_REQUIREMENT_STRONG = (
    "anforderung",
    "voraussetzung",
    "ihr profil",
    "das bringen sie mit",
    "wir erwarten",
    "qualifikation",
    "was sie auszeichnet",
)
_REQUIREMENT_WEAK = ("kenntnisse", "erfahrung", "aufgaben")
# Zeilen wie «Ort: Heerbrugg» oder «Pensum: 80 %» sind Angaben zur Stelle,
# keine Anforderung - sie gehoeren nicht in den Auszug.
_METADATA_LINE = re.compile(
    r"^(?:ort|arbeitsort|standort|pensum|anstellungsart|stellenantritt|"
    r"eintritt|start|kontakt|telefon|e-?mail|adresse|firma|abteilung|"
    r"branche|job[- ]?id|stellen[- ]?id)\s*:",
    re.IGNORECASE,
)
_SKIP_SECTIONS = (
    "unsere benefits",
    "wir bieten",
    "unser angebot",
    "das bieten wir",
    "benefits",
)
# Ueberschriften wie «Deine Aufgaben» oder «Dein Profil» stehen oft als eigener
# Absatz ueber der Aufzaehlung. Sie sind kein Inhalt des Auszugs.
_HEADING_PREFIX = r"(?:(?:deine|dein|ihre|ihr|unsere|unser)\s+)?"
_HEADING_WORDS = (
    r"(?:aufgaben(?:bereich|gebiet)?|aufgabengebiet|profil|anforderungen|"
    r"voraussetzungen|qualifikationen?|das erwartet dich|das erwartet sie|"
    r"was du mitbringst|das bringst du mit|was sie mitbringen|"
    r"das bringen sie mit|was sie auszeichnet|was sie erwartet|"
    r"stellenbeschreibung|t\u00e4tigkeiten|benefits|wir bieten|unser angebot|"
    r"das bieten wir)"
)
_HEADING_ONLY = re.compile(
    _HEADING_PREFIX + _HEADING_WORDS + r"\s*[:.,;\u2013-]?", re.IGNORECASE
)
# Abschnitte, in denen die geforderten Faehigkeiten stehen.
_PROFILE_HEADINGS = (
    "profil",
    "anforderung",
    "voraussetzung",
    "qualifikation",
    "mitbring",
    "erwartet",
    "auszeichnet",
    "bringen sie mit",
)
# Aufzählungen zu Aufgaben: «Deine Aufgaben», «Ihre Tätigkeiten».
_TASK_CUE = re.compile(
    _HEADING_PREFIX
    + r"(?:aufgaben\w*|t\u00e4tigkeiten|taetigkeiten|stellenbeschreibung)",
    re.IGNORECASE,
)
_GENDER_MARK = re.compile(r"\s*\((?:m/w/d|w/m/d|m/w|x|gn\*?)\)", re.IGNORECASE)
# Woerter, mit denen der Auszug nie enden darf: sonst bricht der Satz im
# Anschreiben mitten in einer Aufzaehlung ab («... die verkaufsfertige
# Zubereitung von»).
_DANGLING_ENDINGS = re.compile(
    r"\s+(?:ab|als|am|an|auf|aus|bei|beim|bis|bzw\.?|durch|ein|eine|einem|einen|"
    r"einer|eines|f\u00fcr|gegen|im|in|inkl\.?|je|mit|nach|oder|ohne|per|pro|seit|"
    r"sowie|statt|\u00fcber|um|und|unter|vom|von|vor|w\u00e4hrend|wie|zu|zum|zur)$",
    re.IGNORECASE,
)


def job_requirements(text: str | None, limit: int = 200) -> str:
    """Kurzer, lesbarer Auszug der Anforderungen aus einer Ausschreibung."""
    return job_requirements_section(text, limit)[0]


def job_requirements_section(
    text: str | None, limit: int = 200
) -> tuple[str, str]:
    """Auszug der Ausschreibung und sein Abschnitt.

    Der erste Wert ist der Auszug, der zweite sagt, woher er stammt:
    «aufgaben» für einen Aufgaben-Abschnitt, «profil» für Anforderungen und
    Profil, leer wenn keine Überschrift passt. Bevorzugt wird der Abschnitt
    mit den Anforderungen; gibt es keinen, dient der erste Absatz.
    Aufzaehlungspunkte werden zu einer Reihe mit Kommas. Gendermarken und
    Stellen-IDs fallen weg, der Text endet ohne Satzzeichen.
    """
    plain = strip_html(text)
    paragraphs: list[str] = []
    for part in re.split(r"\n\s*\n", plain):
        lines = [line.strip() for line in part.splitlines() if line.strip()]
        kept = [line for line in lines if not _METADATA_LINE.match(line)]
        if not kept:
            continue
        paragraphs.append(re.sub(r"\s+", " ", " ".join(kept)).strip())
    # Nur Leistungen der Firma - keine Anforderungen, also kein Auszug. Steht
    # die Ueberschrift allein, faellt auch der Absatz darunter weg.
    cleaned: list[str] = []
    skip_next = False
    for part in paragraphs:
        if part.casefold().startswith(_SKIP_SECTIONS):
            skip_next = True
            continue
        if skip_next:
            skip_next = False
            continue
        cleaned.append(part)
    paragraphs = cleaned
    if not paragraphs:
        return "", ""

    def has_any(paragraph: str, cues: tuple[str, ...]) -> bool:
        folded = paragraph.casefold()
        return any(cue in folded for cue in cues)

    # «Deine Aufgaben» steht als eigener Absatz ueber der Aufzaehlung: Der
    # Text darunter zaehlt, nicht die Ueberschrift.
    texts: list[str] = []
    sections: list[tuple[str, str]] = []
    for index, part in enumerate(paragraphs):
        if not _HEADING_ONLY.fullmatch(part):
            texts.append(part)
            continue
        following = paragraphs[index + 1] if index + 1 < len(paragraphs) else ""
        if following and not _HEADING_ONLY.fullmatch(following):
            sections.append((part.casefold(), following))
    if not texts:
        return "", ""

    # Zuerst der Abschnitt mit den geforderten Faehigkeiten.
    chosen = ""
    kind = ""
    for heading, following in sections:
        if any(cue in heading for cue in _PROFILE_HEADINGS):
            chosen, kind = following, "profil"
            break
    if not chosen:
        hit = next((part for part in texts if has_any(part, _REQUIREMENT_STRONG)), "")
        if hit:
            chosen, kind = hit, "profil"
    if not chosen and sections:
        heading, following = sections[0]
        chosen = following
        kind = "aufgaben" if _TASK_CUE.search(heading) else ""
    if not chosen:
        hit = next((part for part in texts if has_any(part, _REQUIREMENT_WEAK)), "")
        chosen = hit or texts[0]
    if not chosen:
        return "", ""
    if kind != "profil" and _TASK_CUE.match(chosen):
        # «Deine Aufgaben: …» steht im selben Absatz wie die Aufzählung.
        kind = "aufgaben"
    # «Anforderungen:», «Ihr Profil –» und aehnliche Einleitungen zaehlen nicht.
    chosen = re.sub(
        r"^" + _HEADING_PREFIX + _HEADING_WORDS + r"\s*[:,\-–]\s*",
        "",
        chosen,
        flags=re.IGNORECASE,
    )
    chosen = _GENDER_MARK.sub("", chosen)
    chosen = re.sub(
        r"(?:job[- ]?id|stellen[- ]?id)\s*[:#]?\s*[A-Za-z0-9-]+", "", chosen,
        flags=re.IGNORECASE,
    )
    # Aufzaehlungen zu einer Reihe machen: «- A - B» wird «A, B».
    chosen = re.sub(r"[•·]", ", ", chosen)
    chosen = re.sub(r"(?:^|\s)[-–*]\s+", ", ", chosen)
    chosen = re.sub(r"\s*[,;]\s*", ", ", chosen)
    chosen = re.sub(r"(?:,\s*){2,}", ", ", chosen)
    chosen = re.sub(r"\s+", " ", chosen).strip(" ,;:.")
    if not chosen:
        return "", ""
    # Nur ganze Saetze, solange sie in die kurze Zeile passen.
    first = re.match(r"^(.{1,%d}?[.!?])(?:\s|$)" % limit, chosen)
    if first is not None:
        chosen = first.group(1)
    elif len(chosen) > limit:
        cut = chosen[:limit]
        # Lieber an einem Komma enden als mitten in einer Aufzaehlung
        # («... oder die»).
        comma = cut.rfind(", ")
        chosen = cut[:comma] if comma >= limit // 2 else cut.rsplit(" ", 1)[0]
    # Nie auf einem haengenden Wort enden: «... die verkaufsfertige
    # Zubereitung von» wird zu «... die verkaufsfertige Zubereitung».
    while True:
        shorter = _DANGLING_ENDINGS.sub("", chosen)
        if shorter == chosen:
            break
        chosen = shorter
    return chosen.strip(" ,;:."), kind


# Persönliche Fürwörter: dann ist der Auszug eine Handlungsbeschreibung und
# keine Aufzählung von Aufgaben.
_PRONOUN = re.compile(r"\b(?:sie|du|dich|dir|wir|ich|uns|euch)\b", re.IGNORECASE)


# Ein Satz aus dem Profil beginnt oft mit «Wir». Für den Brief wird er zu
# einem Satz über die Anzeige; so bleibt der Textfluss ohne Aufzählung.
_ASKING_OPENERS = (
    (
        re.compile(r"^(?:wir|unser team|unsere firma)\s+w(?:ü|ue)nschen uns\s+", re.I),
        "Die Anzeige wünscht sich ",
    ),
    (
        re.compile(r"^(?:wir|unser team|unsere firma)\s+erwarten\s+", re.I),
        "Die Anzeige erwartet ",
    ),
    (
        re.compile(r"^(?:wir|unser team|unsere firma)\s+verlangen\s+", re.I),
        "Die Anzeige verlangt ",
    ),
    (
        re.compile(r"^(?:wir|unser team|unsere firma)\s+suchen\s+", re.I),
        "Die Anzeige sucht ",
    ),
    (
        re.compile(r"^(?:sie|du)\s+bringen\s+mit\s*:?\s*", re.I),
        "Die Anzeige erwartet ",
    ),
)


def _skill_names(skills: str | None) -> str:
    """Bis zu drei Fähigkeiten aus dem Profil als «A, B und C». Sonst leer."""
    items = [
        item.strip(" .")
        for item in re.split(r"[,;\n]", str(skills or ""))
        if item.strip(" .")
    ]
    if not items:
        return ""
    items = items[:3]
    if len(items) == 1:
        return items[0]
    return f"{', '.join(items[:-1])} und {items[-1]}"


def _with_skills(sentences: list[str], skills: str | None) -> str:
    """Fähigkeiten aus dem Profil anhängen - nur, was dort eingetragen ist.

    Dass die Anforderungen schon früher zum Alltag gehörten, weiss das
    Programm nicht; belegt wird es mit den Kernaufgaben aus dem Werdegang.
    """
    names = _skill_names(skills)
    if names:
        sentences.append(f"Meine Stärken liegen in {names}.")
    return " ".join(sentences)


def requirement_sentence(
    requirements: str | None, kind: str = "", skills: str | None = ""
) -> str:
    """Auszug der Anzeige als fliessender Satz für das Anschreiben.

    «Führung und Koordination des Teams, Beratung der Kundschaft» aus dem
    Aufgaben-Abschnitt wird zu «Zum vielseitigen Aufgabenbereich gehören
    Führung und Koordination des Teams sowie Beratung der Kundschaft.» Ganze
    Sätze im Auszug folgen nach diesem Satz.

    Jeder Auszug wird zu normalem Fliesstext: kein Doppelpunkt, keine
    Aufzählung. Danach folgt ein Satz mit den Fähigkeiten aus dem Profil. «skills» ist die Liste aus dem Profil.
    """
    text = re.sub(r"\s+", " ", str(requirements or "")).strip(" ,;:.")
    # «Persönlichkeit, mit …» und «A, und B» lesen sich ohne Komma besser.
    text = re.sub(r",\s+(und|sowie|oder)\b", r" \1", text)
    if not text:
        return ""
    parts = [
        part.strip(" ,;:.")
        for part in re.split(r"(?<=[.!?])\s+", text)
        if part.strip(" ,;:.")
    ]
    if not parts:
        return ""
    first = parts[0]
    # «Wir wünschen uns …» wird zu einem normalen Satz: «Die Anzeige
    # wünscht sich …». Eine Aufzählung mit Doppelpunkt gehört nicht in
    # einen Bewerbungsbrief.
    for pattern, opener in _ASKING_OPENERS:
        match = pattern.match(first)
        if match is None:
            continue
        rest = first[match.end() :].strip(" ,;:.")
        if not rest:
            continue
        sentences = [f"{opener}{rest}."]
        sentences.extend(f"{part[0].upper()}{part[1:]}." for part in parts[1:])
        return _with_skills(sentences, skills)
    if _PRONOUN.search(first):
        # «Sie beraten die Kundschaft» ist eine Aussage über die Person, die
        # sich bewirbt. Als Satz über die Stelle wäre sie falsch; darum nennt
        # der Brief nur das Interesse an den Aufgaben - ohne
        # Doppelpunkt und ohne Aufzählung.
        return _with_skills(
            [
                "Die beschriebenen Aufgaben sprechen mich an."
            ],
            skills,
        )
    if kind != "aufgaben":
        # Reine Stichworte aus dem Profil: «A und B sind für die Stelle
        # wichtig.» - kein Doppelpunkt, keine Aufzählung.
        cut = text.rfind(", ")
        listed = f"{text[:cut]} und {text[cut + 2:]}" if cut > 0 else text
        return _with_skills([f"Für die Stelle wichtig sind {listed}."], skills)
    # Die letzte Aufzählung mit «sowie» anschliessen: «A, B, C» wird «A, B
    # sowie C». Steht kein Komma, bleibt es bei einem Punkt.
    cut = first.rfind(", ")
    listed = f"{first[:cut]} sowie {first[cut + 2:]}" if cut > 0 else first
    sentences = [f"Zum vielseitigen Aufgabenbereich gehören {listed}."]
    sentences.extend(f"{part[0].upper()}{part[1:]}." for part in parts[1:])
    return _with_skills(sentences, skills)


def normalize(value: str | None) -> str:
    """Vergleichsform: klein geschrieben, einfache Leerzeichen."""
    if not value:
        return ""
    text = str(value).lower().replace("\u00a0", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


# Kantonskuerzel zu Namen, wie sie in Ortsangaben und Registern vorkommen.
CANTONS = {
    "ZH": "Zürich",
    "BE": "Bern",
    "LU": "Luzern",
    "UR": "Uri",
    "SZ": "Schwyz",
    "OW": "Obwalden",
    "NW": "Nidwalden",
    "GL": "Glarus",
    "ZG": "Zug",
    "FR": "Freiburg",
    "SO": "Solothurn",
    "BS": "Basel-Stadt",
    "BL": "Basel-Landschaft",
    "SH": "Schaffhausen",
    "AR": "Appenzell Ausserrhoden",
    "AI": "Appenzell Innerrhoden",
    "SG": "St. Gallen",
    "GR": "Graubünden",
    "AG": "Aargau",
    "TG": "Thurgau",
    "TI": "Tessin",
    "VD": "Waadt",
    "VS": "Wallis",
    "NE": "Neuenburg",
    "GE": "Genf",
    "JU": "Jura",
}


def canton_name(value: str | None) -> str:
    """Kanton als Name: «SG» wird zu «St. Gallen»; Unbekanntes bleibt stehen."""
    text = (value or "").strip()
    if not text:
        return ""
    return CANTONS.get(text.upper(), text)


def has_term(haystack: str, term: str) -> bool:
    """Steckt term im Text? Auch in Zusammensetzungen (Speditionslogistik)."""
    needle = normalize(term)
    if not needle:
        return False
    return needle in normalize(haystack)


def words(value: str | None) -> list[str]:
    return _WORD_RE.findall(value or "")


def split_terms(value: str | None, separator: str = ",") -> list[str]:
    """Stichworte aus einer Zeile wie "Spedition, Transport" lesen."""
    if not value:
        return []
    parts = re.split(r"[\n" + re.escape(separator) + r"]", str(value))
    return [part.strip() for part in parts if part.strip() and part.strip() not in {"-"}]


# Seiten mit maskierten HTML-Schnipseln («\\u003e») schieben den Rest vor die
# Adresse; er gehoert nicht zur Adresse.
_ESCAPE_PREFIX_RE = re.compile(r"^(?:\\?u00[0-9a-fA-F]{2})+")


def strip_escape_prefix(value: str | None) -> str:
    """Reste maskierter HTML-Schnipsel vor einer Adresse entfernen."""
    return _ESCAPE_PREFIX_RE.sub("", str(value or ""))


def emails(value: str | None) -> list[str]:
    text = deobfuscate(html.unescape(str(value or "")))
    found: list[str] = []
    for match in _EMAIL_RE.findall(text):
        address = clean_email(strip_escape_prefix(match))
        if address and address not in found:
            found.append(address)
    return found


_MAILTO_RE = re.compile(r"\s*mailto\s*:\s*", re.IGNORECASE)
_INVISIBLE_RE = re.compile(r"[\s\u00a0\u200b\u200c\u200d\u2060\ufeff]+")
# In verlinkten Adressen steht Leerraum maskiert («%20dominik.kung@...»);
# das ist kein Teil der Adresse.
_ENCODED_SPACE_RE = re.compile(r"%(?:20|09|0a|0d|a0)", re.IGNORECASE)


def clean_email(value: str | None) -> str:
    """E-Mail-Adresse von Zusaetzen befreien.

    In Anzeigen steht oft «mailto: dominik.kung@hilti.com» - das Leerzeichen
    hinter «mailto:» gehoert nicht zur Adresse. Auch Anfuehrungszeichen,
    Klammern, Anfuehrungsstriche und ein «?subject=...» fallen weg.
    """
    text = html.unescape(str(value or "")).strip()
    if not text:
        return ""
    text = _MAILTO_RE.sub("", text)
    text = _ENCODED_SPACE_RE.sub(" ", text)
    text = _INVISIBLE_RE.sub("", text)
    text = strip_escape_prefix(text.strip("<>()[]{}'\",;:"))
    match = _EMAIL_RE.search(text)
    return match.group(0) if match else ""


_HEX_LOCAL_RE = re.compile(r"[0-9a-f]{16,}")
# Wo eine Adresse steht, sagt oft, ob sie fuer Bewerbungen gilt.
_CONTACT_CONTEXT_RE = re.compile(
    r"bewerb|ansprech|kontakt|bewerben|application|apply|e-?mail",
    re.IGNORECASE,
)


def application_email(value: str | None, portal: str = "", company: str = "") -> str:
    """Bewerbungsadresse aus einem Text waehlen.

    Nicht die erste Adresse im Text zaehlt, sondern die beim Bewerbungs- oder
    Kontakthinweis; die Adresse des Portals und technische Kennungen fallen
    weg. Ohne passende Stelle bleibt die erste brauchbare Adresse.
    """
    text = strip_html(value or "")
    candidates: list[str] = []
    for address in emails(text):
        domain = domain_of(address)
        if not domain or (portal and domain == portal):
            continue
        if _HEX_LOCAL_RE.fullmatch(address.split("@", 1)[0].lower()):
            continue
        candidates.append(address)
    if not candidates:
        return ""
    preferred = [item for item in candidates if company and domain_of(item) == company]
    pool = preferred or candidates
    context = [match.start() for match in _CONTACT_CONTEXT_RE.finditer(text)]
    lowered = text.casefold()

    def score(item: str) -> tuple[int, int]:
        index = lowered.find(item.casefold())
        if index < 0:
            return (10**9, 0)
        if not context:
            return (0, index)
        return (min(abs(index - pos) for pos in context), index)

    return min(pool, key=score)


def domain_of(value: str | None) -> str:
    """Domain aus Adresse, Mail oder Link - ohne www und in Kleinschreibung."""
    text = (value or "").strip()
    if not text:
        return ""
    if "@" in text and "://" not in text:
        text = text.rsplit("@", 1)[-1]
    else:
        parsed = urlparse(text if "://" in text else f"https://{text}")
        text = parsed.hostname or ""
    text = text.lower().strip(".")
    return text[4:] if text.startswith("www.") else text


def haversine_km(
    lat1: float, lon1: float, lat2: float, lon2: float
) -> float | None:
    """Luftlinie zwischen zwei Punkten in Kilometern."""
    try:
        lat1, lon1, lat2, lon2 = (float(v) for v in (lat1, lon1, lat2, lon2))
    except (TypeError, ValueError):
        return None
    if not (-90 <= lat1 <= 90 and -90 <= lat2 <= 90):
        return None
    radius = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(d_lon / 2) ** 2
    )
    return round(2 * radius * math.asin(math.sqrt(a)), 1)


def parse_date(value: str | None) -> date | None:
    """Datum aus ISO-, Portal- oder deutschem Format lesen."""
    text = (value or "").strip()
    if not text:
        return None
    candidates = [text.replace("Z", "+00:00")]
    if text.endswith("+0200") or text.endswith("+0100"):
        candidates.append(f"{text[:-5]}{text[-5:-2]}:{text[-2:]}")
    for candidate in candidates:
        try:
            return datetime.fromisoformat(candidate).date()
        except ValueError:
            continue
    for pattern in ("%Y-%m-%d", "%d.%m.%Y", "%d.%m.%y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text[:10], pattern).date()
        except ValueError:
            continue
    match = re.match(r"(\d{4})-(\d{2})-(\d{2})", text)
    if match:
        try:
            return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        except ValueError:
            return None
    return None


_META_CHARSET_RE = re.compile(
    rb"<meta[^>]+charset\s*=\s*[\"']?\s*([A-Za-z0-9_.:-]+)", re.IGNORECASE
)


def decode_page(raw: bytes, charset: str | None = "") -> str:
    """Bytes einer Webseite in Text wandeln - auch ohne UTF-8.

    Aeltere Firmenseiten liefern Umlaute in ISO-8859-1. Es zaehlt die Angabe
    des Servers, dann die der Seite; ohne Angabe gilt UTF-8 und erst danach
    Windows-1252.
    """
    name = (charset or "").strip()
    if not name:
        match = _META_CHARSET_RE.search(raw[:4096])
        name = match.group(1).decode("ascii") if match else ""
    if name:
        try:
            return raw.decode(name, "replace")
        except LookupError:
            pass
    try:
        # Ein am Ende abgeschnittenes Zeichen (Groessengrenze) ist kein Fehler.
        return codecs.getincrementaldecoder("utf-8")("strict").decode(raw)
    except UnicodeDecodeError:
        return raw.decode("cp1252", "replace")


def page_text(response: Any, limit: int) -> str:
    """Antwort von urllib hoechstens bis ``limit`` lesen und wandeln."""
    headers = getattr(response, "headers", None)
    reader = getattr(headers, "get_content_charset", None)
    return decode_page(response.read(limit), reader() if callable(reader) else "")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def today() -> date:
    return date.today()


def format_date(value: str | None) -> str:
    parsed = parse_date(value)
    return parsed.strftime("%d.%m.%Y") if parsed else ""


def format_datetime(value: str | None) -> str:
    """Datum und Uhrzeit einer Mail, in Ortszeit (z. B. 19.11.2026 08:36)."""
    text = (value or "").strip()
    if not text:
        return ""
    candidates = [text.replace("Z", "+00:00")]
    if text.endswith("+0200") or text.endswith("+0100"):
        candidates.append(f"{text[:-5]}{text[-5:-2]}:{text[-2:]}")
    for candidate in candidates:
        try:
            moment = datetime.fromisoformat(candidate)
        except ValueError:
            continue
        if moment.tzinfo is not None:
            moment = moment.astimezone()
        return moment.strftime("%d.%m.%Y %H:%M")
    return format_date(text)


def days_since(value: str | None, reference: date | None = None) -> int | None:
    parsed = parse_date(value)
    if parsed is None:
        return None
    reference = reference or date.today()
    return (reference - parsed).days


def format_workload(minimum: int | float | None, maximum: int | float | None) -> str:
    """Pensum als "80-100 %" darstellen."""
    try:
        low = int(minimum or 0)
        high = int(maximum or 0)
    except (TypeError, ValueError):
        return ""
    if low <= 0 and high <= 0:
        return ""
    if low <= 0:
        low = high
    if high <= 0:
        high = low
    if low == high:
        return f"{low} %"
    if low > high:
        low, high = high, low
    return f"{low}-{high} %"


def deobfuscate(value: str | None) -> str:
    """Verschleierte Adressen lesbar machen: "personal [at] firma [dot] ch"."""
    text = str(value or "")
    if not any(marker in text for marker in ("[", "(", "{")):
        return text
    text = _OBFUSCATED_AT.sub("@", text)
    text = _OBFUSCATED_DOT.sub(".", text)
    return text


def contact_person(value: str | None) -> str:
    """Ansprechperson aus der Anzeige: "Herr Müller" oder "Frau Meier".

    Ohne klares ``Herr``/``Frau`` bleibt das Ergebnis leer - geraten wird
    nicht, damit keine falsche Anrede entsteht.
    """
    text = strip_html(value)
    if not text:
        return ""
    for match in _CONTACT_RE.finditer(text):
        tokens = [
            token
            for token in match.group(2).split()
            if token.lower() not in _CONTACT_STOP
            and token.lower().rstrip(".") not in _CONTACT_TITLES
        ]
        if not tokens:
            continue
        # Bei "Hans Müller" ist das letzte Wort der Nachname.
        name = tokens[-1] if len(tokens) > 1 else tokens[0]
        if name.lower().rstrip(".") in _CONTACT_NAME_PLACEHOLDER:
            # "Frau Divers" stammt aus einer Anrede-Auswahl, ist kein Name.
            continue
        # «Herr Heinrich Wild Strasse» ist eine Adresse, keine Person.
        if street_in_name(match.group(2)) or follows_street(text, match.group(2)):
            continue
        title = "Herr" if match.group(1).lower() == "herrn" else match.group(1)
        return f"{title} {name}"
    return ""


def contact_name(value: str | None) -> str:
    """Ansprechperson ohne Anrede, wenn die Anzeige sie so nennt.

    Nur nach einer klaren Kontaktangabe ("Weitere Ausk\u00fcnfte unter:",
    "Kontakt:", "Ansprechpartner:"); eine Anrede wie Herr/Frau wird nicht
    erfunden, der Name bleibt wie geschrieben.
    """
    text = strip_html(value)
    if not text:
        return ""
    for match in _CONTACT_NAME_RE.finditer(text):
        tokens = match.group(1).split()
        lowered = [token.lower() for token in tokens]
        if any(
            token in _CONTACT_NAME_STOP or token in _CONTACT_NAME_PLACEHOLDER
            for token in lowered
        ):
            continue
        # Steht hinter dem Namen ein Strassenwort, ist er Teil einer Adresse:
        # «Kontakt: Heinrich Wild Strasse 12» nennt keine Person.
        if street_in_name(match.group(1)) or follows_street(text, match.group(1)):
            continue
        return " ".join(tokens)
    return ""


# «Vorname Nachname» ohne Anrede: «Daniel Grob und das HR-Team».
_PERSON_PAIR_RE = re.compile(
    r"\b([A-ZÄÖÜ][a-zäöüß\-]{1,})\s+([A-ZÄÖÜ][a-zäöüß\-]{1,})\b"
)
# Nur in der Naehe eines Kontakt- oder Auskunftshinweises gilt das Paar als
# Ansprechperson; ein Name mitten im Fliesstext bleibt aussen vor.
_PERSON_CONTEXT_RE = re.compile(
    r"kontakt|ansprech|auskunft|fragen|bewerb|telefon|\btel\b|\+4\d|hr-?team",
    re.IGNORECASE,
)
_PERSON_CONTEXT_WINDOW = 160


def contact_persons_by_name(
    value: str | None, portal: str = ""
) -> list[str]:
    """Alle «Vorname Nachname»-Paare, die als Ansprechperson taugen.

    Steht ein bekannter Vorname mit eindeutigem Geschlecht direkt vor einem
    Nachnamen und steht das Paar bei einem Kontakt- oder Auskunftshinweis,
    gilt es als Ansprechperson: «Daniel Grob» wird zu «Herr Grob». Ohne
    bekannten Vornamen oder ohne solchen Hinweis bleibt es leer - geraten
    wird nicht. Der Kontaktblock des Portals selbst (etwa «Henrik Jasek,
    Leiter ostjob.ch») zaehlt nicht: ``portal`` nennt dessen Domain.
    """
    text = strip_html(value)
    if not text:
        return []
    label = (portal or "").split(".")[0].strip().casefold()
    found: list[str] = []
    for match in _PERSON_PAIR_RE.finditer(text):
        first, family = match.group(1), match.group(2)
        gender = gender_of(first)
        if not gender:
            continue
        if not (is_last_name(family) or is_last_name(family.split("-")[-1])):
            continue
        # Das Fenster an Wortgrenzen schneiden: sonst wuerde aus «Hotel»
        # am Fensterrand «tel» und «Hotel» gaelte als Telefonhinweis.
        start = max(0, match.start() - _PERSON_CONTEXT_WINDOW)
        while start > 0 and text[start - 1].isalnum() and text[start].isalnum():
            start -= 1
        end = min(len(text), match.end() + _PERSON_CONTEXT_WINDOW)
        while end < len(text) and text[end - 1].isalnum() and text[end].isalnum():
            end += 1
        around = text[start:end]
        if not _PERSON_CONTEXT_RE.search(around):
            continue
        if label and label in around.casefold():
            # Der Kontaktblock des Portals nennt dessen eigene Leute.
            continue
        if follows_street(text, match.group()):
            # «Heinrich Wild Strasse» ist eine Adresse, keine Person.
            continue
        person = f"{'Herr' if gender == 'm' else 'Frau'} {family}"
        if person.casefold() not in {item.casefold() for item in found}:
            found.append(person)
    return found


def contact_person_by_name(value: str | None, portal: str = "") -> str:
    """Erste Ansprechperson aus «Vorname Nachname», sonst leer."""
    found = contact_persons_by_name(value, portal)
    return found[0] if found else ""


# Strassenwoerter: Stand hinter einem Namen eines davon, ist es eine
# Adresse («Heinrich Wild Strasse») und keine Ansprechperson. Zusammengesetzte
# Namen wie «Bahnhofstrasse» oder «Dorfweg» enden auf eines dieser Woerter.
_STREET_WORDS = {
    "strasse",
    "straße",
    "strassen",
    "str",
    "str.",
    "weg",
    "wege",
    "platz",
    "gasse",
    "allee",
    "ring",
    "quai",
    "kai",
    "ufer",
    "steig",
    "damm",
    "rain",
    "promenade",
    "wiese",
    "halde",
    "hof",
}
_STREET_SUFFIXES = (
    "strasse",
    "straße",
    "gasse",
    "weg",
    "platz",
    "allee",
    "ring",
    "quai",
    "promenade",
    "halde",
)


def is_street_word(word: str | None) -> bool:
    """Ist das Wort ein Strassenwort - auch als Teil von «Bahnhofstrasse»?"""
    value = str(word or "").strip().lower().rstrip(".,;:")
    if not value:
        return False
    if value in _STREET_WORDS:
        return True
    return any(value.endswith(suffix) for suffix in _STREET_SUFFIXES)


def _next_word(text: str, start: int) -> str:
    """Das erste Wort nach einer Stelle - ohne Satzzeichen dazwischen."""
    rest = text[start:].lstrip(" \t\n,;–-:")
    match = re.match(r"[A-Za-zÄÖÜäöüß.][A-Za-zÄÖÜäöüß0-9.\-]*", rest)
    return match.group(0) if match else ""


def follows_street(text: str | None, name: str | None) -> bool:
    """Steht direkt hinter dem Namen ein Strassenwort?

    «Heinrich Wild Strasse» ist der Strassenname einer Adresse; ein Name, der
    so in einer Adresse steckt, taugt nicht als Ansprechperson. Auch ein
    Name, der selbst auf ein Strassenwort endet, wird abgewiesen.
    """
    haystack = strip_html(text)
    needle = (name or "").strip()
    if not haystack or not needle:
        return False
    words = [word for word in needle.split() if word]
    if words and is_street_word(words[-1]):
        return True
    pattern = re.compile(
        re.escape(needle) + r"\s+([A-Za-zÄÖÜäöüß.][A-Za-zÄÖÜäöüß.\-]*)",
        re.IGNORECASE,
    )
    for match in pattern.finditer(haystack):
        if is_street_word(match.group(1)):
            return True
    return False


def street_in_name(value: str | None) -> bool:
    """Endet der Ausdruck auf ein Strassenwort («Heinrich Wild Strasse")?"""
    words = [word for word in str(value or "").split() if word]
    return bool(words) and is_street_word(words[-1])


_NAME_ONLY_RE = re.compile(
    r"^[A-ZÄÖÜ][a-zäöüß\-]+(?:[ \t]+[A-ZÄÖÜ][a-zäöüß\-]+){1,2}$"
)


def person_name(value: str | None) -> str:
    """Einen fertigen Namen prüfen ("Kevin Verling"), sonst leer.

    Gedacht für Namensvorschläge von aussen (z. B. aus der KI): Mit Anrede
    gilt die strenge Regel von :func:`contact_person`; ohne Anrede bleibt der
    Name so stehen, wie er geschrieben ist. Sätze, Abteilungen und Platzhalter
    werden verworfen.
    """
    text = re.sub(r"\s+", " ", str(value or "")).strip(" .,;:–-")
    if not text:
        return ""
    if street_in_name(text) or follows_street(text, text):
        return ""
    with_title = contact_person(text)
    if with_title:
        return with_title
    if not _NAME_ONLY_RE.match(text):
        return ""
    tokens = [token.lower() for token in text.split()]
    if any(
        token in _CONTACT_NAME_STOP or token in _CONTACT_NAME_PLACEHOLDER
        for token in tokens
    ):
        return ""
    return text


# Ein Datum im Werdegang: Monat/Jahr oder bloss ein Jahr.
_STATION_DATUM = r"(?:\d{1,2}/\d{4}|\d{4})"
# Ein Zeitraum: Datum, optional bis zu einem zweiten Datum («2014–2026»,
# «03/2023–06/2023», «seit 07/2026»).
_STATION_SPAN = rf"{_STATION_DATUM}(?:\s*[-–/]\s*{_STATION_DATUM})?"

_STATION_LEAD = re.compile(
    rf"^(seit\s+{_STATION_DATUM}|(?:seit\s+)?{_STATION_SPAN})\s*:\s*",
    re.IGNORECASE,
)


# «heute» und aehnliche Woerter unter «Bis»: Die Station laeuft noch.
_OPEN_WORDS = (
    r"(?:bis\s+)?(?:heute|jetzt|aktuell|laufend|dato|gegenwart|present|today|now)"
)
_OPEN_END = re.compile(rf"^{_OPEN_WORDS}\.?$", re.IGNORECASE)
_OPEN_STATION = re.compile(
    rf"^\s*(?:seit\s+|ab\s+)?({_STATION_DATUM})\s*(?:[-–—/]\s*|\s)"
    rf"{_OPEN_WORDS}(?=\s*(?::|$)|\s+[–-]\s)",
    re.IGNORECASE,
)


def station_end(value: Any) -> str:
    """Eingabe unter «Bis»; leer, wenn die Station noch laeuft («heute»)."""
    text = " ".join(str(value or "").split())
    return "" if _OPEN_END.match(text) else text


def open_stations(werdegang: Any) -> str:
    """«07/2019–heute: …» als «seit 07/2019: …» schreiben, Zeile fuer Zeile.

    So lesen Brief, KI, Berufsjahre und Tabelle auch schon gespeicherte
    Stationen richtig.
    """
    return "\n".join(
        _OPEN_STATION.sub(r"seit \1", line)
        for line in str(werdegang or "").splitlines()
    )


def _station_in_sentence(line: str) -> str:
    """Eine Werdegang-Zeile für den Satz kürzen.

    Für den Brief zählt die Station (Zeitraum, Funktion, Firma), nicht die
    ganze Aufgabenliste. Aus «2014–2026: Shipping Officer, Firma – Aufgaben»
    wird «2014–2026 Shipping Officer, Firma».
    """
    text = re.split(r"\s+[–-]\s+", line, maxsplit=1)[0].strip()
    text = _STATION_LEAD.sub(r"\1 ", text)
    return text.rstrip(". ")


_STATION_DATE = re.compile(
    rf"^(?:seit\s+)?{_STATION_SPAN}\s+",
    re.IGNORECASE,
)


def _role_only(line: str) -> str:
    """Funktion und Firma einer Station, ohne Zeitraum und Aufgaben.

    Die Funktion steht mit «bei» vor der Firma, damit «Heute arbeite ich als
    {letzte_stelle}» ein ganzer Satz ergibt und nicht «Techniker, Firma AG».
    """
    value = _STATION_DATE.sub("", _station_in_sentence(line)).strip()
    role, separator, company = value.partition(", ")
    if separator and company:
        return f"{role} bei {company}"
    return value


def _station_span(line: str) -> str:
    """Nur der Zeitraum einer Station («seit 07/2026», «2014–2026»)."""
    match = _STATION_DATE.match(_station_in_sentence(line))
    return match.group(0).strip() if match else ""


_NUMBER_WORDS = {
    1: "ein",
    2: "zwei",
    3: "drei",
    4: "vier",
    5: "fünf",
    6: "sechs",
    7: "sieben",
    8: "acht",
    9: "neun",
    10: "zehn",
    11: "elf",
    12: "zwölf",
}


def _years_label(years: int) -> str:
    """Dauer als Text: «drei Jahre», «ein Jahr», sonst mit Ziffern."""
    word = _NUMBER_WORDS.get(years, str(years))
    return f"{word} Jahr" if years == 1 else f"{word} Jahre"


def _duration_years(span: str) -> int | None:
    """Dauer eines Zeitraums in Jahren - wie im Werdegang gezaehlt (inklusive).

    «2012–2014» sind drei Jahre: 2012, 2013 und 2014. Laufende Angaben
    («seit 2024») und einzelne Jahre ergeben keine Dauer.
    """
    match = re.search(r"(\d{4})(?:\s*[-–/]\s*(\d{2,4}))?", span or "")
    if match is None or match.group(2) is None:
        return None
    start = int(match.group(1))
    end = int(match.group(2))
    if end < 100:
        end += (start // 100) * 100
        if end < start:
            end += 100
    years = end - start + 1
    return years if 1 <= years <= 50 else None


_SPAN_MONTHS = re.compile(
    r"^(?:seit\s+)?(?:(?P<start_month>\d{1,2})/)?(?P<start>\d{4})"
    r"(?:\s*[-–/]\s*(?:(?P<end_month>\d{1,2})/)?(?P<end>\d{2,4}))?$",
    re.IGNORECASE,
)


def _span_months(span: str, today: date) -> tuple[int, int] | None:
    """Zeitraum als Monatsindizes (Start, Ende) - oder None ohne Datum.

    «seit 07/2026» laeuft bis heute, «2014–2026» bis zum Jahresende, aber nie
    ueber heute hinaus. Ganze Jahre beginnen im Januar und enden im Dezember.
    """
    text = (span or "").strip()
    match = _SPAN_MONTHS.match(text)
    if match is None:
        return None
    start_year = int(match.group("start"))
    first = start_year * 12 + int(match.group("start_month") or 1) - 1
    running = text.lower().startswith("seit") or match.group("end") is None
    if running:
        last = today.year * 12 + today.month - 1
    else:
        end_year = int(match.group("end"))
        if end_year < 100:
            end_year += (start_year // 100) * 100
            if end_year < start_year:
                end_year += 100
        end_month = int(match.group("end_month") or 12)
        last = end_year * 12 + end_month - 1
    if last < first:
        return None
    return first, last


def _split_station_span(span: str) -> tuple[str, str]:
    """Zeitraum in Von und Bis trennen; ohne Bis ist die Stelle aktuell."""
    text = (span or "").strip()
    match = _SPAN_MONTHS.match(text)
    if match is None:
        return text, ""
    start = text
    if match.group("start_month"):
        start = f"{int(match.group('start_month')):02d}/{match.group('start')}"
    else:
        start = match.group("start")
    if match.group("end") is None:
        return start, ""
    end = match.group("end")
    if match.group("end_month"):
        end = f"{int(match.group('end_month')):02d}/{end}"
    return start, end


def werdegang_rows(werdegang: str) -> list[dict[str, str]]:
    """Werdegang-Text als Zeilen fuer die Tabelle.

    Je Station: ``von``, ``bis`` (leer = aktuelle Stelle), ``firma``,
    ``job`` und ``aufgaben``.
    """
    rows: list[dict[str, str]] = []
    for raw in open_stations(werdegang).splitlines():
        line = " ".join(raw.split())
        if not line:
            continue
        parts = re.split(r"\s+[–-]\s+", line, maxsplit=1)
        head = parts[0].strip()
        aufgaben = parts[1].strip() if len(parts) > 1 else ""
        span = _station_span(line)
        match = _STATION_LEAD.match(head) or _STATION_DATE.match(head)
        rest = head[match.end():].strip() if match else head
        job, separator, firma = rest.partition(", ")
        von, bis = _split_station_span(span)
        rows.append(
            {
                "von": von,
                "bis": bis,
                "firma": firma.strip() if separator else "",
                "job": job.strip() if separator else rest.strip(),
                "aufgaben": aufgaben,
            }
        )
    return rows


def werdegang_text(rows: list[dict[str, str]]) -> str:
    """Tabellenzeilen als Werdegang-Text, wie ihn Briefe und KI lesen.

    «Von» und «Bis» ergeben den Zeitraum; ohne «Bis» oder mit «heute» ist die
    Stelle aktuell («seit 07/2026»). Zeilen ganz ohne Angaben fallen weg.
    """
    lines: list[str] = []
    for row in rows:
        von = str(row.get("von") or "").strip()
        bis = station_end(row.get("bis"))
        firma = str(row.get("firma") or "").strip()
        job = str(row.get("job") or "").strip()
        aufgaben = str(row.get("aufgaben") or "").strip()
        if not (von or bis or firma or job or aufgaben):
            continue
        if von and bis:
            span = f"{von}–{bis}"
        elif von:
            span = f"seit {von}"
        else:
            span = ""
        who = ", ".join(part for part in (job, firma) if part)
        line = f"{span}: {who}" if span and who else (span or who)
        if aufgaben:
            line = f"{line} – {aufgaben}" if line else aufgaben
        lines.append(line)
    return "\n".join(lines)


def station_key(row: dict[str, Any]) -> str:
    """Schluessel einer Werdegang-Zeile fuer die Haekchen.

    Aus Zeitraum, Firma und Jobbezeichnung. Eine verschobene Zeile behaelt
    damit ihr Haekchen, auch wenn sie eine andere Nummer hat.
    """
    values = {**row, "bis": station_end(row.get("bis"))}
    return "|".join(
        " ".join(str(values.get(key) or "").split())
        for key in ("von", "bis", "firma", "job")
    )


def current_station_key(key: Any) -> str:
    """Gespeicherten Schluessel in die heutige Schreibweise bringen.

    Aeltere Fassungen speicherten «07/2019|heute|…», und nach dem naechsten
    Laden stand der ganze Zeitraum in der Jobbezeichnung.
    """
    parts = str(key).split("|")
    if len(parts) != 4:
        return str(key)
    von, bis, firma, job = parts
    if not von and not bis and _OPEN_STATION.match(job):
        row = werdegang_rows(job)[0]
        von, job = row["von"], row["job"]
    return station_key({"von": von, "bis": bis, "firma": firma, "job": job})


def ausbildung_text(rows: list[dict[str, Any]]) -> str:
    """Ausbildung aus den markierten Werdegang-Zeilen.

    Nur Zeilen mit dem Haekchen «Ausbildung» zaehlen. Eine abgeschlossene
    Ausbildung steht mit ihrer Bezeichnung; eine nicht abgeschlossene erhaelt
    den Zusatz «(nicht abgeschlossen)».
    """
    names: list[str] = []
    for row in rows:
        if not row.get("ausbildung"):
            continue
        job = " ".join(str(row.get("job") or "").split())
        if not job:
            continue
        if not row.get("abgeschlossen"):
            job = f"{job} (nicht abgeschlossen)"
        if job not in names:
            names.append(job)
    return ", ".join(names)


# Ein Ausbildungsname, der das Wort schon enthaelt: «Ausbildung zum Koch».
_EDUCATION_NAME = re.compile(r"^(ausbildung|lehre|berufsausbildung)\b")


def _and_list(items: list[str]) -> str:
    """Aufzaehlung mit Komma und «und» vor dem letzten Glied."""
    if len(items) <= 2:
        return " und ".join(items)
    return ", ".join(items[:-1]) + " und " + items[-1]


def _education_entry(name: str) -> str:
    """«meine Lehre als X» oder «meine Ausbildung zum X»."""
    if _EDUCATION_NAME.match(normalize(name)):
        return f"meine {name}"
    return f"meine Lehre als {name}"


def _education_list(names: list[str]) -> str:
    """Die abgeschlossenen Ausbildungen, mit «meine» am Anfang."""
    named = [_EDUCATION_NAME.match(normalize(name)) for name in names]
    if len(names) > 1 and not any(named):
        return f"meine Ausbildungen als {_and_list(names)}"
    return " und ".join(_education_entry(name) for name in names)


def ausbildung_sentence(profile: dict[str, Any], job: Any = None) -> str:
    """Ein Satz zur abgeschlossenen Ausbildung aus dem Profil.

    Die Haekchen im Werdegang schreiben die Ausbildung als Text ins Profil;
    eine offene Ausbildung traegt dort den Zusatz «(nicht abgeschlossen)».
    Eine offene Ausbildung nennt der Brief nie. Fordert die Anzeige eine
    kaufmaennische Ausbildung, nimmt der Satz darauf Bezug. Ohne Abschluss
    im Profil bleibt es beim Satz mit der Bereitschaft, eine Ausbildung zu
    machen.
    """
    text = " ".join(str(profile.get("ausbildung") or "").split())
    done: list[str] = []
    for part in text.split(", "):
        if "nicht abgeschlossen" in part:
            continue
        name = part.strip(" .;,")
        if name and name not in done:
            done.append(name)
    if not done:
        return (
            "Eine Ausbildung in diesem Bereich habe ich nicht; ist sie für "
            "diese Stelle erforderlich, bin ich gerne bereit, eine "
            "entsprechende Ausbildung zu absolvieren."
        )
    listed = _education_list(done)
    # Die Anforderungserkennung liegt in readiness; der Import kommt hierher,
    # weil readiness dieses Modul schon liest.
    from .readiness import wants_commercial_education

    if wants_commercial_education(job):
        return (
            "Die geforderte kaufmännische Ausbildung bringe ich mit – "
            f"{listed}."
        )
    return f"{listed[0].upper()}{listed[1:]} habe ich abgeschlossen."


def experience_years(werdegang: str, today: date | None = None) -> int | None:
    """Berufserfahrung aus den Zeitraeumen im Werdegang, in ganzen Jahren.

    Gezaehlt wird jeder Monat einmal: Ueberschneiden sich zwei Stationen,
    zaehlt die gemeinsame Zeit nicht doppelt; Luecken zwischen Stationen
    zaehlen nicht. Eine laufende Station («seit 07/2026») reicht bis heute.
    Ohne lesbaren Zeitraum gibt es keinen Wert (``None``) - dann gilt der
    bisher gespeicherte Wert.
    """
    now = today or date.today()
    spans: list[tuple[int, int]] = []
    for line in open_stations(werdegang).splitlines():
        if not line.strip():
            continue
        span = _station_span(line)
        months = _span_months(span, now) if span else None
        if months is not None:
            spans.append(months)
    if not spans:
        # Wer die Jahre als Text nennt («10 Jahre Zoll»), hat trotzdem
        # Berufserfahrung - ohne Zeitraum waere sie sonst unbekannt.
        match = re.search(
            r"\b(\d{1,2})\s*\+?\s*jahre?\b",
            str(werdegang or "").lower(),
        )
        if match:
            return max(1, min(60, int(match.group(1))))
        return None
    spans.sort()
    total = 0
    start, end = spans[0]
    for next_start, next_end in spans[1:]:
        if next_start > end + 1:
            total += end - start + 1
            start, end = next_start, next_end
        else:
            end = max(end, next_end)
    total += end - start + 1
    if total <= 0:
        return None
    return max(1, round(total / 12))


def _station_parts(line: str) -> tuple[str, str, str]:
    """Zeitraum, Funktion und Firma einer Station."""
    text = _station_in_sentence(line)
    match = _STATION_DATE.match(text)
    span = match.group(0).strip() if match else ""
    rest = text[match.end():].strip() if match else text
    role, separator, company = rest.partition(", ")
    if separator and company:
        return span, role.strip(), company.strip()
    return span, rest.strip(), ""


def _station_clause(line: str) -> str:
    """Eine Station als Satzteil: «2014–2026 als Rolle bei Firma».

    Ohne Zeitraum bleibt «als Rolle bei Firma». Die Kommareihe «Rolle, Firma»
    aus dem Werdegang wird dabei zu «als … bei …».
    """
    span, role, company = _station_parts(line)
    rest = f"{role} bei {company}" if role and company else role
    if not rest:
        return span
    clause = f"als {rest}"
    return f"{span} {clause}" if span else clause


def _station_phrase(line: str, position: int) -> str:
    """Eine Station als abwechslungsreicher Satzteil.

    Die juengste Station steht mit Zeitraum vorn; die aelteren wechseln
    zwischen «davor arbeitete ich drei Jahre bei Firma X als Rolle» und
    «zuvor war ich drei Jahre als Rolle bei Firma X tätig». So liest sich
    die Reihe wie erzaehlt und nicht wie eine Aufzaehlung.
    """
    span, role, company = _station_parts(line)
    years = _duration_years(span)
    if position == 1 and role:
        if years and company:
            return f"davor arbeitete ich {_years_label(years)} bei {company} als {role}"
        if company:
            return f"davor war ich als {role} bei {company} tätig"
    if position >= 2 and role:
        if years and company:
            return (
                f"zuvor war ich {_years_label(years)} als {role} bei "
                f"{company} tätig"
            )
        if company:
            return f"zuvor war ich als {role} bei {company} tätig"
    return _station_clause(line)


def career_lines(werdegang: Any, today: date | None = None) -> list[str]:
    """Stationen aus dem Werdegang, die juengste zuerst.

    Jeder pflegt die Tabelle selbst, auch mit der aeltesten Stelle oben.
    Sortiert wird nur, wenn jede Zeile einen lesbaren Zeitraum hat.
    """
    lines = [
        " ".join(line.split())
        for line in open_stations(werdegang).splitlines()
        if line.strip()
    ]
    now = today or date.today()
    spans = [_span_months(_station_span(line), now) for line in lines]
    if any(span is None for span in spans):
        return lines
    order = sorted(
        range(len(lines)),
        key=lambda index: (spans[index][1], spans[index][0]),
        reverse=True,
    )
    return [lines[index] for index in order]


def station_ended(line: str, today: date | None = None) -> bool:
    """Ist diese Station abgeschlossen? Ohne Zeitraum gilt sie als laufend."""
    now = today or date.today()
    span = _station_span(line)
    months = _span_months(span, now)
    if months is None or _split_station_span(span)[1] == "":
        return False
    return months[1] < now.year * 12 + now.month - 1


_TASK_SPLIT = re.compile(r"[,;](?![^()]*\))\s*")
_EDUCATION_ROLE = re.compile(
    r"^(?:ausbildung|lehre|berufslehre|studium|schule|praktikum)\b", re.IGNORECASE
)


def _joined(items: list[str]) -> str:
    """«A», «A und B», «A, B und C» - ohne doppeltes «und» am Schluss."""
    if len(items) < 2:
        return "".join(items)
    word = " sowie " if re.search(r"\b(?:und|sowie)\b", items[-1]) else " und "
    return ", ".join(items[:-1]) + word + items[-1]


def career_tasks(
    werdegang: Any, wanted: str = "", today: date | None = None
) -> str:
    """Kernaufgaben aus dem eigenen Werdegang als Saetze fuer den Brief.

    Es zaehlen nur die drei juengsten Stationen, die der Brief auch nennt.
    ``wanted`` ist der Text der Anzeige: Stationen und Aufgaben, die dazu
    passen, gehen vor. Ohne eingetragene Kernaufgaben bleibt der Text leer -
    erfunden wird nichts.
    """
    haystack = normalize(wanted)

    def hits(task: str) -> int:
        return sum(
            1 for word in words(task) if len(word) >= 5 and has_term(haystack, word)
        )

    found: list[tuple[int, int, str, list[str], bool]] = []
    for position, line in enumerate(career_lines(werdegang, today)[:3]):
        row = werdegang_rows(line)[0]
        role = row["job"]
        if _EDUCATION_ROLE.match(role):
            continue
        tasks = [
            item.strip(" .") for item in _TASK_SPLIT.split(row["aufgaben"])
        ]
        tasks = [item for item in tasks if item]
        if not tasks:
            continue
        # Hoechstens fuenf Aufgaben, die passenden zuerst gewaehlt; genannt
        # werden sie in der eigenen Reihenfolge.
        best = sorted(range(len(tasks)), key=lambda i: -hits(tasks[i]))[:5]
        chosen = [tasks[i] for i in sorted(best)]
        score = sum(hits(task) for task in tasks)
        found.append((score, position, role, chosen, station_ended(line, today)))
    if not found:
        return ""
    picked = sorted(found, key=lambda entry: (-entry[0], entry[1]))[:2]
    sentences: list[str] = []
    for _score, _position, role, tasks, ended in sorted(
        picked, key=lambda entry: entry[1]
    ):
        listed = _joined(tasks)
        if re.match(r"(?:ich|wir)\b", listed, re.IGNORECASE):
            # Ganze Saetze stehen so im Brief, wie sie eingetragen sind.
            sentences.append(listed[0].upper() + listed[1:] + ".")
            continue
        several = len(tasks) > 1 or bool(
            re.search(r"\b(?:und|sowie)\b|en$", listed)
        )
        if sentences and role and several:
            verb = "zählten" if ended else "zählen"
            sentences.append(
                f"In meiner Zeit als {role} {verb} {listed} zu meinen Aufgaben."
                if ended
                else f"Daneben {verb} als {role} {listed} zu meinen Aufgaben."
            )
            continue
        if ended:
            verb = "gehörten" if several else "gehörte"
        else:
            verb = "gehören" if several else "gehört"
        place = f" als {role}" if role else ""
        sentences.append(f"Zu meinen Aufgaben{place} {verb} {listed}.")
    return " ".join(sentences)


def experience_sentence(value: Any) -> str:
    """«Ich bringe zwölf Jahre Berufserfahrung mit.» - leer ohne Angabe.

    Weniger als zwei Jahre nennt der Brief nicht eigens.
    """
    text = " ".join(str(value or "").split())
    if not text or text in {"0", "1"}:
        return ""
    if text.isdigit():
        text = _NUMBER_WORDS.get(int(text), text)
    return f"Ich bringe {text} Jahre Berufserfahrung mit."


def werdegang_values(profile: dict[str, Any]) -> dict[str, str]:
    """Platzhalter aus dem Werdegang.

    ``{werdegang}`` gibt alle Stationen untereinander. Für den Brief sind die
    Platzhalter kürzer: ``{letzte_stelle}`` nennt die aktuelle Stelle (Funktion
    und Firma, ohne Zeitraum), ``{stationen}`` die zwei jüngsten Stationen davor
    als fliessenden Text («2014–2026 als Rolle bei Firma, davor arbeitete ich
    drei Jahre bei Firma X als Rolle», ohne Aufgaben). Mit der aktuellen Stelle
    nennt der Brief damit die drei jüngsten Stationen; ältere fallen weg.

    Gibt es keine frühere Station, nennt der Satz die aktuelle nicht noch
    einmal; er hält nur den Zeitraum fest („seit 07/2026 – davor keine weitere
    Station“).
    """
    lines = career_lines(profile.get("werdegang"))
    if lines[1:]:
        clauses = [
            _station_phrase(line, position)
            for position, line in enumerate(lines[1:3])
        ]
        stationen = ", ".join(clauses)
    elif lines:
        # Keine frühere Station: die aktuelle steht schon in {letzte_stelle}.
        span = _station_span(lines[0])
        stationen = f"{span} – davor keine weitere Station" if span else (
            "davor keine weitere Station"
        )
    else:
        stationen = ""
    return {
        "werdegang": "\n".join(lines),
        "stationen": stationen,
        "letzte_stelle": _role_only(lines[0]) if lines else "",
    }


def source_label(source: str | None) -> str:
    """Plattform, auf der das Inserat stand - fuer den ersten Satz des Briefs.

    ``ostjob`` ist das Portal selbst; jede andere Quelle steht so, wie sie
    kommt. Ohne Quelle bleibt der Wert leer, dann nennt der Brief keine
    Plattform.
    """
    value = (source or "").strip()
    if not value:
        return ""
    if value.casefold() == "ostjob":
        return "ostjob.ch"
    if value.casefold() == "jobscout24":
        return "JobScout24"
    return value


def _family_name(value: str) -> str:
    """Nachname mit akademischem Titel, ohne Vornamen.

    «Boris Pilchowski» wird zu «Pilchowski», «Dr. Boris Pilchowski» zu
    «Dr. Pilchowski». Ein einzelnes Wort bleibt stehen.
    """
    words = value.split()
    if len(words) < 2:
        return " ".join(words)
    person = split_person_name(value)
    if not (person.first and person.last):
        return " ".join(words)
    first = person.first.split()
    if len(first) == 1 and first[0][:1].islower():
        # «von Arx»: ein Namenszusatz, kein Vorname - der Name bleibt ganz.
        return " ".join(words)
    titles = [
        word for word in words if word.rstrip(".").casefold() in _CONTACT_TITLES
    ]
    return " ".join([*titles, person.last])


def salutation(contact: str | None) -> str:
    """Anrede aus "Herr Müller"/"Frau Meier"; sonst allgemein.

    Der Vorname faellt weg: «Herr Boris Pilchowski» wird zu «Sehr geehrter
    Herr Pilchowski». Steht im Kontakt nur ein Name ("Steven Müller"), wird der
    Vorname in der amtlichen Namensliste nachgeschlagen und daraus Herr oder
    Frau abgeleitet. Bleibt der Vorname unklar (etwa Andrea oder Simone), gilt
    die allgemeine Anrede - geraten wird nicht.
    """
    text = (contact or "").strip()
    lowered = text.lower()
    if lowered.startswith("herr "):
        return f"Sehr geehrter Herr {_family_name(text[5:])}"
    if lowered.startswith("frau "):
        return f"Sehr geehrte Frau {_family_name(text[5:])}"
    person = split_person_name(text)
    if person.gender and person.last and person.first:
        title = "Herr" if person.gender == "m" else "Frau"
        return f"Sehr geehrte{'r' if title == 'Herr' else ''} {title} {person.last}"
    return "Sehr geehrte Damen und Herren"


def titled_name(value: str | None) -> str:
    """Name mit Anrede, wenn die Namensliste das Geschlecht eindeutig kennt.

    "Steven Müller" wird zu "Herr Müller", "Annina Sulser" zu "Frau Sulser".
    Bei gemischt gebrauchten Vornamen (Andrea, Simone) bleibt der Name, wie er
    ist - eine falsche Anrede wäre schlimmer als keine.
    """
    text = (value or "").strip()
    if not text or street_in_name(text):
        # «Heinrich Wild Strasse» ist eine Adresse, keine Ansprechperson.
        return ""
    person = split_person_name(text)
    if person.gender and person.first and person.last:
        title = "Herr" if person.gender == "m" else "Frau"
        return f"{title} {person.last}"
    return text


_EMAIL_SURROUND = 200
_NAME_WORDS_RE = re.compile(
    r"\b[A-ZÄÖÜ][a-zäöüß\-]{1,}(?:\s+[A-ZÄÖÜ][a-zäöüß\-]{1,}){1,2}\b"
)
# Satzgrenzen: Punkt/Frage-/Ausrufezeichen mit Leerraum danach und leere
# Zeilen. Punkte in Adressen ("firma.ch") trennen nicht; ein Strichpunkt
# trennt in Kontaktbloecken nur Felder ("Name; E-Mail") und bleibt daher
# innerhalb desselben Satzes.
_SENTENCE_END_RE = re.compile(r"[.!?](?=\s|$)|\n\s*\n")
# «Herr» und «Frau» stehen auch in der Nachnamenliste - als Anrede zaehlen
# sie aber nie als Nachname.
_TITLE_WORDS = {"herr", "herrn", "frau"}


def _sentence_around(text: str, index: int) -> str:
    """Der Satz, in dem die Adresse steht - nicht das ganze Umfeld."""
    start = 0
    for match in _SENTENCE_END_RE.finditer(text, 0, index):
        start = match.end()
    end = len(text)
    match = _SENTENCE_END_RE.search(text, index)
    if match:
        end = match.start()
    sentence = text[start:end].strip()
    # Sehr lange Saetze bleiben auf das naehere Umfeld der Adresse begrenzt.
    if len(sentence) > _EMAIL_SURROUND * 2:
        offset = index - start
        sentence = sentence[
            max(0, offset - _EMAIL_SURROUND) : offset + _EMAIL_SURROUND
        ]
    return sentence


# Was im Adressteil keine Person ist: «info@», «hr@», «bewerbung@».
_GENERIC_MAILBOXES = {
    "info",
    "hr",
    "jobs",
    "job",
    "bewerbung",
    "bewerbungen",
    "application",
    "apply",
    "kontakt",
    "contact",
    "office",
    "admin",
    "mail",
    "team",
    "personal",
    "karriere",
    "career",
    "sales",
    "support",
    "service",
    "noreply",
    "no-reply",
}


def person_from_email(email: str | None) -> str:
    """Ansprechperson aus dem Adressteil: „romina.kwandt“ → „Frau Romina Kwandt“.

    Erkannt wird «vorname.nachname» (auch mit «-», «_» oder «+»); der
    Vorname muss in der amtlichen Liste stehen und ein eindeutiges Geschlecht
    haben. Den Nachnamen bestätigt die Adresse selbst: Steht er nicht in der
    Nachnamenliste, gilt die Schreibweise aus der Adresse (gross geschrieben).
    Ist der Vorname nur ein Kürzel («r.kwandt»), bleibt die Anrede weg.
    """
    address = (email or "").strip().lower()
    if "@" not in address:
        return ""
    local = address.split("@", 1)[0]
    parts = [part for part in re.split(r"[._+\-]+", local) if part]
    if len(parts) < 2:
        return ""
    if any(part in _GENERIC_MAILBOXES for part in parts):
        return ""
    letters = [part for part in parts if part.isalpha()]
    if len(letters) < 2 or len(letters) > 3:
        return ""
    first_index = next(
        (index for index, part in enumerate(letters) if gender_of(part)), None
    )
    others = [
        part
        for index, part in enumerate(letters)
        if index != first_index
        and part.casefold() not in _TITLE_WORDS
        and len(part) >= 2
    ]
    if not others:
        return ""
    family = others[0] if first_index == 0 else others[-1]
    family = last_name(family) or family.capitalize()
    if first_index is None:
        # «r.kwandt»: nur der Nachname, ohne geratene Anrede. Steht dagegen ein
        # ganzer, nur unklarer Vorname davor («andrea.meier»), ist das keine
        # Ansprechperson - die Anrede bliebe geraten.
        if len(letters[0]) != 1:
            return ""
        return family
    title = "Herr" if gender_of(letters[first_index]) == "m" else "Frau"
    first = letters[first_index].capitalize()
    return f"{title} {first} {family}"


def name_near_email(value: str | None, email: str | None) -> str:
    """Ansprechperson aus der Adresse selbst oder ihrer Umgebung.

    Viele Anzeigen nennen den Namen nur neben der Adresse ("Steven Müller ...
    hr@firma.ch") oder stecken ihn in die Adresse selbst
    ("romina.kwandt@..."). Die Adresse hat Vorrang: Sie nennt die Person,
    die die Mail liest - nicht der Name in der Adresse daneben. Gesucht wird
    nur im selben Satz wie die Adresse, damit kein Name aus einem Nachbarsatz
    als Ansprechperson im Brief landet; Strassen- und Firmennamen zaehlen
    nicht. Kandidaten aus dem Text müssen in den Namenslisten stehen, sonst
    bleibt das Ergebnis leer.
    """
    text = strip_html(value)
    address = (email or "").strip().lower()
    if not text or "@" not in address:
        return ""
    from_address = person_from_email(address)
    if from_address:
        return from_address
    index = text.lower().find(address)
    candidates: list[tuple[int, str]] = [(0, address.split("@", 1)[0])]
    if index >= 0:
        sentence = _sentence_around(text, index)
        email_in_sentence = sentence.lower().find(address)
        phrases = [
            (match.start(), match.group())
            for match in _NAME_WORDS_RE.finditer(sentence)
            # Namen in einer Adresse («Heinrich Wild Strasse») zaehlen nicht.
            if not follows_street(sentence, match.group())
        ]
        # Bei mehreren Namen zaehlt der naechstgelegene zur Adresse.
        phrases.sort(key=lambda item: abs(item[0] - max(email_in_sentence, 0)))
        candidates.extend(phrases)
    for _, candidate in candidates:
        parts = [
            part
            for part in re.split(r"[._+\-\s]+", candidate)
            if len(part) > 1 and part.isalpha()
        ]
        for position, part in enumerate(parts):
            gender = gender_of(part)
            if not gender:
                continue
            others = [
                other
                for index, other in enumerate(parts)
                if index != position
                and other.casefold() not in _TITLE_WORDS
                and is_last_name(other)
            ]
            if not others:
                continue
            chosen = others[-1] if position == 0 else others[0]
            # Adressen sind kleingeschrieben: die Schreibweise der Liste nutzen.
            chosen = last_name(chosen) or chosen
            return f"{'Herr' if gender == 'm' else 'Frau'} {chosen}"
    return ""


def short(value: str | None, length: int = 120) -> str:
    text = re.sub(r"\s+", " ", strip_html(value))
    if len(text) <= length:
        return text
    return text[: length - 1].rstrip() + "…"


def days_until(value: str | None, reference: date | None = None) -> int | None:
    parsed = parse_date(value)
    if parsed is None:
        return None
    reference = reference or date.today()
    return (parsed - reference).days


def plus_days(value: datetime | date | None, days: int) -> str:
    base = value or datetime.now(timezone.utc)
    if isinstance(base, datetime):
        base = base.date()
    return (base + timedelta(days=days)).isoformat()


# ----------------------------------------------------------------------
# Stellenanzeigen aufraeumen: Gendermarken, IDs und weibliche Formen
# ----------------------------------------------------------------------
_GENDER_MARKER = re.compile(
    r"[\s,\-–/]*[\(\[]\s*"
    r"(?:m\s*[/|]\s*w(?:\s*[/|]\s*[dxf])?"
    r"|w\s*[/|]\s*m(?:\s*[/|]\s*[dxf])?"
    r"|m\s*[/|]\s*f\s*[/|]\s*[dx]"
    r"|gn\*?|all\s+genders?|any\s+gender|divers|mixed)"
    r"\s*[\)\]]",
    re.IGNORECASE,
)
_GENDER_BARE = re.compile(
    r"\b(?:m\s*/\s*w\s*/\s*d|w\s*/\s*m\s*/\s*d|m\s*/\s*f\s*/\s*d"
    r"|m\s*/\s*w\s*/\s*x|gn\*?)\b",
    re.IGNORECASE,
)
_GENDER_SUFFIX = re.compile(r"(?<=[A-Za-zÄÖÜäöüß])(?:\*|:|_|·)\s*in\b", re.IGNORECASE)
_ID_REFERENCE = re.compile(
    r"(?i)\b(?:job-?id|stellen?-?(?:id|nummer)|inserat(?:s)?-?(?:id|nummer)"
    r"|referenz(?:-?nummer)?|ref(?:erenz)?\.?\s*(?:nr\.?|nummer)?)"
    r"\s*[:#]?\s*[A-Za-z0-9][A-Za-z0-9\-_/]{2,}"
)
_PAREN_NUMBER = re.compile(r"\(\s*(?:id\s*[:#]?\s*)?\d{4,}\s*\)", re.IGNORECASE)
_PAREN_CODE = re.compile(r"\(\s*\d{2,4}\s*[-/]\s*\d{3,}\s*\)")
_HASH_NUMBER = re.compile(r"(?<!\w)#\d{4,}\b")

_MASCULINE_WORDS = {
    "Köchin": "Koch",
    "Ärztin": "Arzt",
    "Anwältin": "Anwalt",
    "Krankenschwester": "Krankenpfleger",
    "Hebamme": "Hebamme",
    "Kauffrau": "Kaufmann",
    "Fachfrau": "Fachmann",
}
_MASCULINE_ENDINGS = ("er", "ist", "ent", "ant", "or", "eur", "at", "og", "graph")


def _masculine_word(word: str) -> str:
    """Ein Rollenwort in die maennliche Form bringen."""
    if word in _MASCULINE_WORDS:
        return _MASCULINE_WORDS[word]
    if word.endswith("frau") and len(word) > 5:
        return f"{word[:-4]}mann"
    if word.endswith("innen") and len(word) > 7:
        stem = word[:-5]
        if stem.endswith(_MASCULINE_ENDINGS):
            return stem
        return f"{stem}en"
    if word.endswith("in") and len(word) > 4:
        stem = word[:-2]
        if stem.endswith(_MASCULINE_ENDINGS):
            return stem
    return word


def masculine_form(value: str | None) -> str:
    """Weibliche Berufsbezeichnungen in die maennliche Form setzen."""
    if not value:
        return ""
    return re.sub(
        r"[A-Za-zÄÖÜäöüß][A-Za-zÄÖÜäöüß\-]*",
        lambda match: _masculine_word(match.group(0)),
        str(value),
    )


# Gendermarken in Klammern: «(m/w/d)», «(alle)», «(all genders)», «(a)».
_TITLE_MARK = re.compile(
    r"\s*[(\[]\s*(?:m\s*/\s*w(?:\s*/\s*[dx])?|w\s*/\s*m(?:\s*/\s*[dx])?|"
    r"m\.?\s*/\s*w\.?\s*/\s*d\.?|gn\*?|div|divers|alle|all\s+genders?|"
    r"any\s+gender|m|w|f|d|x|a)"
    r"[^)\]]*[)\]]",
    re.IGNORECASE,
)
# Pensum im Titel: «80-100%», «100 %», «(60 – 80 %)».
_TITLE_PENSUM = re.compile(
    r"\s*[,(–\-]*\s*\b(?:\d{1,3}\s*[-–]\s*)?\d{1,3}\s*%\s*\)?"
)


def short_job_title(value: str | None) -> str:
    """Stellentitel ohne Pensum und Gendermarken für Mail und Anschreiben.

    «Sachbearbeiter Einkauf (m/w/d) 80-100%» wird zu «Sachbearbeiter
    Einkauf». Die Schreibweise der Person bleibt, wie sie ist; die Form nach
    der Einstellung «Geschlecht» setzt ``pipeline.salutation_title``. Der volle
    Titel bleibt in der Stellenliste gespeichert.
    """
    text = " ".join(str(value or "").split())
    if not text:
        return ""
    text = _TITLE_MARK.sub(" ", text)
    text = _TITLE_PENSUM.sub(" ", text)
    text = re.sub(r"[(\[]\s*[)\]]", " ", text)
    text = re.sub(r"\s+", " ", text).strip(" ,;:–-|")
    return text or " ".join(str(value or "").split())


def clean_job_title(value: str | None) -> str:
    """Der Stellenitel bleibt original - nur Leerraum wird geglaettet.

    Gegendert wird erst in E-Mail und Anschreiben (``salutation_title``).
    Die Stellenuebersicht zeigt den Titel so, wie die Anzeige ihn nennt:
    «Köchin / Koch (w/m/d)» bleibt «Köchin / Koch (w/m/d)».
    """
    return " ".join(str(value or "").split())


def clean_job_text(value: str | None) -> str:
    """Beschreibung ohne Gendermarken und reine Anbieter-IDs, maennliche Form."""
    text = str(value or "")
    if not text.strip():
        return ""
    text = _GENDER_MARKER.sub("", text)
    text = _GENDER_BARE.sub("", text)
    text = _GENDER_SUFFIX.sub("", text)
    text = _ID_REFERENCE.sub("", text)
    text = _PAREN_NUMBER.sub("", text)
    text = _PAREN_CODE.sub("", text)
    text = _HASH_NUMBER.sub("", text)
    text = re.sub(r"[\(\[]\s*[\)\]]", "", text)
    text = masculine_form(text)
    lines: list[str] = []
    for line in text.splitlines():
        cleaned = re.sub(r"[ \t]{2,}", " ", line).strip(" ,;–-")
        if cleaned:
            lines.append(cleaned)
        elif lines and lines[-1] != "":
            lines.append("")
    return "\n".join(lines).strip()
