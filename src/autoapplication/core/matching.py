"""Persoenliche Passung einer Stelle: Interessen und Faehigkeiten.

Die Vorlagenpassung sagt, ob eine Stelle zur bisherigen Richtung passt. Hier
kommt die persoenliche Sicht dazu: Was interessiert mich, und was kann ich
schon? Die Interessen wiegen bei der Auswahl mehr - gerade beim Branchenwechsel.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

from .text import normalize

# Umlaute und «ss» fuer den Stammvergleich vereinheitlichen: «Zölle» trifft
# dadurch «Zoll», «Verkäufer» trifft «Verkauf».
_FOLD = str.maketrans({"ä": "a", "ö": "o", "ü": "u", "ß": "ss"})


def _fold(value: str) -> str:
    """Kleinschreibung ohne Umlaute - nur fuer den Wortstamm-Vergleich."""
    return normalize(value).translate(_FOLD)

# Verwandte Begriffe: Ein Stichwort im Profil trifft auch die anderen Woerter
# seiner Gruppe. So genuegen wenige Stichworte, statt jede Schreibweise
# einzeln aufzuzaehlen. Kurze Woerter unter drei Zeichen sind bewusst nicht
# als Suchwort enthalten - sie wuerden fast jede Anzeige treffen.
SYNONYMS: tuple[tuple[str, ...], ...] = (
    (
        "lager",
        "lagerung",
        "lagerhaltung",
        "lagerlogistik",
        "lagerist",
        "lagerarbeiter",
        "lagermitarbeiter",
        "lagerbewirtschaftung",
        "warenannahme",
        "wareneingang",
        "warenausgang",
        "kommissionierung",
        "kommissionieren",
        "picking",
        "magazin",
    ),
    (
        "logistik",
        "logistiker",
        "spedition",
        "speditionslogistik",
        "transport",
        "transportlogistik",
        "disposition",
        "disponieren",
        "disponiert",
        "disponent",
        "disponierung",
        "transportdisposition",
        "fracht",
        "versand",
        "warenfluss",
        "supply chain",
        "lieferkette",
    ),
    (
        "spedition",
        "speditionskaufmann",
        "speditionssachbearbeiter",
        "speditionskoordination",
        "stückgut",
        "sammelgut",
        "luftfracht",
        "seefracht",
        "disposition",
        "disponieren",
        "disponiert",
        "disponent",
        "disponierung",
        "fracht",
        "versand",
        "transport",
    ),
    (
        "export",
        "exportabwicklung",
        "exportsachbearbeiter",
        "ausfuhr",
        "aussenhandel",
        "aussenwirtschaft",
        "versandabwicklung",
        "handelsdokumente",
        "akkreditiv",
        "letter of credit",
    ),
    (
        "zoll",
        "zolldeklaration",
        "zollanmeldung",
        "zollsachbearbeiter",
        "exportkontrolle",
        "ursprungsnachweis",
        "präferenznachweis",
        "transit",
        "frachtpapiere",
    ),
    (
        "büro",
        "büroassistenz",
        "büroorganisation",
        "administration",
        "verwaltung",
        "sachbearbeitung",
        "sekretariat",
        "backoffice",
        "assistenz",
        "korrespondenz",
    ),
    (
        "empfang",
        "rezeption",
        "front office",
        "besucherempfang",
        "telefondienst",
        "telefon",
        "sekretariat",
        "büroorganisation",
    ),
    (
        "kundenkontakt",
        "kundenberatung",
        "kundenbetreuung",
        "kundenberater",
        "kundenservice",
        "kundenanfragen",
        "kundenpflege",
        "kundenzufriedenheit",
        "beratung",
        "beraten",
        "berater",
        "beratend",
        "verkaufsinnendienst",
        "callcenter",
        "call center",
        "reklamation",
    ),
    (
        "verkauf",
        "verkäufer",
        "verkaufsinnendienst",
        "verkaufsberater",
        "kundenberatung",
        "auftragsbearbeitung",
        "auftragsabwicklung",
        "offerte",
        "offertwesen",
        "detailhandel",
        "kundenkontakt",
        "beratung",
        "beraten",
        "berater",
        "beratend",
    ),
    (
        "informatik",
        "it-support",
        "it-administration",
        "helpdesk",
        "user help desk",
        "first level",
        "second level",
        "support",
        "ticketsystem",
        "anwenderbetreuung",
        "systemadministration",
        "edv",
        "software",
        "hardware",
        "netzwerk",
        "digitalisierung",
    ),
    (
        "technik",
        "techniker",
        "technisch",
        "systemtechnik",
        "servicetechniker",
        "service-techniker",
        "kundendienst",
        "service",
        "wartung",
        "reparatur",
        "instandhaltung",
        "störungsbehebung",
        "installation",
        "inbetriebnahme",
        "fernwartung",
        "peripherie",
        "schnittstellen",
    ),
    (
        "kassensystem",
        "kassensysteme",
        "kassensoftware",
        "kasse",
        "point of sale",
        "zahlungsterminal",
    ),
    (
        "produktion",
        "produktionsmitarbeiter",
        "fertigung",
        "herstellung",
        "serienfertigung",
        "einzelfertigung",
        "auftragsfertigung",
        "fliessband",
        "werkstatt",
        "montage",
    ),
    (
        "montage",
        "monteur",
        "montagemitarbeiter",
        "montieren",
        "zusammenbau",
        "baugruppen",
        "anlagenbau",
        "demontage",
        "mechanische montage",
    ),
    (
        "maschinenbedienung",
        "maschinenbediener",
        "anlagenbediener",
        "anlagenbedienung",
        "maschinenführer",
        "produktionsanlage",
        "anlage",
        "maschine",
        "einrichten",
        "rüsten",
        "prozessüberwachung",
    ),
    (
        "qualität",
        "qualitätssicherung",
        "qualitätskontrolle",
        "qualitätsprüfung",
        "qualitätsmanagement",
        "endkontrolle",
        "eingangskontrolle",
        "messmittel",
        "prüfprotokoll",
        "prüfung",
        "kontrolle",
    ),
    (
        "einkauf",
        "einkäufer",
        "beschaffung",
        "beschaffungswesen",
        "lieferant",
        "lieferanten",
        "bestellung",
        "bestellwesen",
        "offertvergleich",
        "materialwirtschaft",
        "konditionen",
        "verhandlung",
    ),
    (
        "buchhaltung",
        "buchhalter",
        "rechnungswesen",
        "finanzbuchhaltung",
        "finanzen",
        "debitoren",
        "kreditoren",
        "rechnungen",
        "zahlungsverkehr",
        "belege",
        "jahresabschluss",
        "lohnbuchhaltung",
        "mwst",
    ),
    (
        "personal",
        "personalwesen",
        "personaladministration",
        "human resources",
        "rekrutierung",
        "personaldossier",
        "lohnadministration",
        "bewerbermanagement",
        "personalentwicklung",
    ),
    (
        "sicherheit",
        "sicherheitsdienst",
        "sicherheitsmitarbeiter",
        "pforte",
        "pfortendienst",
        "wachdienst",
        "überwachung",
        "zutrittskontrolle",
        "ordnungsdienst",
    ),
    (
        "reinigung",
        "reinigungskraft",
        "unterhaltsreinigung",
        "gebäudereinigung",
        "grundreinigung",
        "fensterreinigung",
        "hausdienst",
        "hauswart",
        "putz",
        "hygiene",
    ),
    (
        "gastronomie",
        "restaurant",
        "gastgewerbe",
        "servicemitarbeiter",
        "kellner",
        "küche",
        "küchenhilfe",
        "bankett",
        "café",
        "bistro",
        "verpflegung",
        "gastgeber",
    ),
    (
        "hotel",
        "hotellerie",
        "rezeption",
        "housekeeping",
        "beherbergung",
        "reservation",
        "concierge",
        "etage",
    ),
    (
        "landwirtschaft",
        "landwirt",
        "gartenbau",
        "gärtner",
        "garten",
        "pflanzen",
        "tierpflege",
        "ernte",
        "grünpflege",
        "natur",
    ),
    (
        "pflege",
        "pflegehelfer",
        "pflegeassistenz",
        "betreuung",
        "senioren",
        "altersheim",
        "spital",
        "klinik",
        "arztpraxis",
        "praxisassistenz",
        "patienten",
        "gesundheit",
    ),
    (
        "sozial",
        "sozialbegleitung",
        "betreuung",
        "begleitung",
        "integration",
        "kinder",
        "jugend",
        "behinderung",
        "wohnheim",
        "alltagsbegleitung",
    ),
    (
        "bildung",
        "schule",
        "schulassistenz",
        "lernbegleitung",
        "nachhilfe",
        "unterricht",
        "kursleitung",
        "erwachsenenbildung",
    ),
    (
        "ausbildung",
        "lehrstelle",
        "lehrling",
        "lernende",
        "lernender",
        "berufslehre",
        "berufsbildung",
        "ausbildungsplatz",
        "schnupperlehre",
        "umschulung",
        "quereinstieg",
    ),
    (
        "marketing",
        "kommunikation",
        "social media",
        "werbung",
        "content",
        "öffentlichkeitsarbeit",
        "kampagne",
        "newsletter",
        "medien",
        "website",
    ),
    (
        "sap",
        "erp",
        "infor",
        "navision",
        "warenwirtschaft",
        "cloud suite",
    ),
    (
        "office",
        "word",
        "excel",
        "outlook",
        "powerpoint",
        "microsoft 365",
        "tabellen",
    ),
    (
        "stapler",
        "gabelstapler",
        "flurförderzeug",
        "staplerschein",
        "hubwagen",
    ),
    (
        "chauffeur",
        "fahrer",
        "kurier",
        "lieferfahrer",
        "fahrdienst",
        "zustellung",
        "auslieferung",
        "lieferdienst",
        "touren",
        "berufschauffeur",
        "führerausweis",
        "fahrausweis",
    ),
    (
        "handwerk",
        "handwerker",
        "gebäudetechnik",
        "instandhaltung",
        "reparatur",
        "sanitär",
        "elektro",
        "heizung",
        "lüftung",
        "hauswart",
        "facility",
        "werkzeug",
    ),
    (
        "baustelle",
        "bauarbeiter",
        "bauhauptgewerbe",
        "baunebengewerbe",
        "tiefbau",
        "hochbau",
        "ausbau",
        "maurer",
        "betonbau",
        "schalung",
        "gerüstbau",
    ),
    (
        "team",
        "teamarbeit",
        "teamfähig",
        "teamfähigkeit",
        "zusammenarbeit",
    ),
    (
        "selbstständig",
        "selbständig",
        "eigenverantwortlich",
        "eigeninitiative",
    ),
    (
        "zuverlässig",
        "zuverlässigkeit",
        "verlässlich",
        "gewissenhaft",
    ),
    (
        "flexibel",
        "flexibilität",
        "belastbar",
        "belastbarkeit",
    ),
    (
        "organisation",
        "organisieren",
        "organisiert",
        "planung",
        "koordination",
    ),
    (
        "englisch",
        "english",
        "englischkenntnisse",
    ),
    (
        "französisch",
        "francais",
        "französischkenntnisse",
    ),
)

# Kurze Stichworte, die als Suchwort fast jede Anzeige treffen wuerden. Sie
# fuehren nur ueber ihre Gruppe zu sinnvollen Treffern.
ALIASES = {
    "it": "informatik",
    "edv": "informatik",
    "hr": "personal",
    "pos": "kassensystem",
    "qs": "qualität",
    "bau": "baustelle",
}


def _build_variants() -> dict[str, tuple[str, ...]]:
    groups: dict[str, set[str]] = {}
    for group in SYNONYMS:
        words = {
            normalize(word) for word in group if len(normalize(word)) >= 3
        }
        for word in group:
            key = normalize(word)
            if key:
                groups.setdefault(key, set()).update(words)
    return {key: tuple(sorted(words)) for key, words in groups.items()}


_SYNONYM_VARIANTS = _build_variants()


# Deutsche Endungen, die den Wortstamm verbergen: «disponieren»,
# «Disposition» und «Disponent» teilen «dispon»; «beraten» und «Beratung»
# teilen «berat». Die Mindestlaenge verhindert zu kurze Staemme wie «lag»
# aus «Lager». Mehrere Endungen werden nacheinander abgetragen, damit auch
# «Dispositionen» bei «dispon» ankommt.
_STEM_SUFFIXES: tuple[tuple[str, int], ...] = (
    ("schaften", 4),
    ("keiten", 4),
    ("heiten", 4),
    ("ungen", 4),
    ("ierten", 4),
    ("ieren", 4),
    ("ierte", 4),
    ("ation", 4),
    ("ition", 4),
    ("lichen", 4),
    ("ischen", 4),
    ("lich", 4),
    ("isch", 4),
    ("keit", 4),
    ("heit", 4),
    ("tion", 4),
    ("ung", 4),
    ("ant", 4),
    ("ent", 4),
    ("ern", 5),
    ("en", 5),
    ("er", 5),
    ("em", 5),
    ("es", 5),
    ("e", 5),
    ("n", 5),
    ("s", 5),
)


def _word_stem(word: str) -> str:
    """Deutscher Wortstamm, sofern er lang genug fuer einen Treffer ist."""
    stem = _fold(word)
    changed = True
    while changed:
        changed = False
        for suffix, minimum in _STEM_SUFFIXES:
            if stem.endswith(suffix) and len(stem) - len(suffix) >= minimum:
                stem = stem[: -len(suffix)]
                changed = True
                break
    return stem


def term_variants(term: str) -> tuple[str, ...]:
    """Suchwoerter zu einem Stichwort: es selbst, Verwandte und Wortstaemme."""
    key = normalize(term)
    key = ALIASES.get(key, key)
    variants = list(_SYNONYM_VARIANTS.get(key) or (normalize(term),))
    # Auch die Verwandten auf ihren Stamm bringen: «Lieferant» und
    # «Lieferung» treffen sich so bei «liefer».
    for variant in list(variants):
        stem = _word_stem(variant)
        if stem and stem not in variants:
            variants.append(stem)
    return tuple(variants)


def job_text(job: dict[str, Any]) -> str:
    """Alles, was fuer den Vergleich mit Interessen und Faehigkeiten zaehlt."""
    return " ".join(
        str(job.get(key) or "")
        for key in ("title", "company", "city", "description", "keywords")
    )


# Marken, die als Teil eines anderen Wortes falsche Treffer geben
# («Infor» steckt in «Informatik»): sie zaehlen nur als ganzes Wort.
_WHOLE_WORD_ONLY = frozenset({"infor"})


def _variant_in_text(variant: str, haystack: str) -> bool:
    if variant in _WHOLE_WORD_ONLY:
        return (
            re.search(
                rf"(?<![a-z0-9]){re.escape(variant)}(?![a-z0-9])", haystack
            )
            is not None
        )
    return variant in haystack


def matching_terms(text: str, terms: Iterable[str]) -> list[str]:
    """Welche der Stichworte kommen im Text vor - auch als Verwandte?"""
    haystack = _fold(text)
    found: list[str] = []
    for term in terms:
        if any(
            _variant_in_text(variant, haystack)
            for variant in term_variants(term)
        ):
            found.append(term)
    return found


def personal_match(
    job: dict[str, Any],
    interests: Iterable[str],
    skills: Iterable[str],
) -> tuple[list[str], list[str]]:
    """Treffer bei den Interessen und bei den Faehigkeiten."""
    text = job_text(job)
    return matching_terms(text, interests), matching_terms(text, skills)


# Sprachbezeichnungen, die in Anzeigen auch in anderer Sprache stehen.
_LANGUAGE_ALIASES: dict[str, tuple[str, ...]] = {
    "deutsch": ("deutsch", "german", "allemand"),
    "englisch": ("englisch", "english", "anglais"),
    "franzosisch": (
        "franzosisch",
        "franzoesisch",
        "francais",
        "français",
        "french",
    ),
    "italienisch": ("italienisch", "italian", "italien"),
    "spanisch": ("spanisch", "spanish", "espagnol", "espanol"),
}


# Manche Inserate nennen die Sprachen nur als Kuerzel: «Sprache DE/FR» oder
# «Support bei Kundenanfragen (DE+FR)». Ein einzelnes «IT» in «IT-Systemen»
# zaehlt nicht - dafuer braucht es ein Sprachlabel direkt davor.
_LANGUAGE_CODES: dict[str, tuple[str, ...]] = {
    "deutsch": ("DE",),
    "englisch": ("EN",),
    "franzosisch": ("FR",),
    "italienisch": ("IT",),
    "spanisch": ("ES",),
}
_CODE = r"(?:DE|EN|FR|IT|ES)"
_CODE_GROUP = re.compile(
    rf"\b{_CODE}\b(?:\s*(?:[/+&,]|und)\s*{_CODE}\b)+",
    re.IGNORECASE,
)
# Fuer Kuerzel braucht es einen Sprachkontext, nicht nur eine Bedingung:
# «Lieferungen nach DE/FR» ist keine Sprachforderung.
_LANGUAGE_SIGNAL = re.compile(
    r"(?:sprach(?:e|en|kenntnis(?:se|sen)?|ig|lich|fahigkeit|faehigkeit|"
    r"kompetenz|level)|kenntnis(?:se|sen)?|muttersprache|fliessend|"
    r"verhandlungssicher|niveau|fluent|native|a1|a2|b1|b2|c1|c2)"
)


def _language_code_required(
    line: str, name: str, in_requirements: bool = False
) -> bool:
    """Steht die Sprache als Kuerzel in einer echten Sprachangabe?"""
    codes = _LANGUAGE_CODES.get(_fold(name))
    if not codes or not line:
        return False
    if not in_requirements and not _LANGUAGE_SIGNAL.search(_fold(line)):
        return False
    if _CODE_GROUP.search(line):
        return any(
            re.search(rf"\b{re.escape(code)}\b", line, re.IGNORECASE)
            for code in codes
        )
    return any(
        re.search(
            rf"\b(?:sprache|sprachkenntnisse|kenntnisse|niveau|level)\b"
            rf"\s*[:\-]?\s*{re.escape(code)}\b",
            line,
            re.IGNORECASE,
        )
        for code in codes
    )


def _language_aliases(name: str) -> tuple[str, ...]:
    """Schreibweisen einer Sprache, die in einer Anzeige zaehlen."""
    key = _fold(name)
    aliases = _LANGUAGE_ALIASES.get(key)
    if aliases is not None:
        return aliases
    # Auch «English», «German» oder «French» als Eintrag erkennen.
    for group in _LANGUAGE_ALIASES.values():
        if key in {_fold(alias) for alias in group}:
            return group
    return (name,)


def language_weight(level: str) -> float:
    """Gewicht eines Sprachlevels zwischen 0 und 1.

    Das Niveau steht als Freitext in der Profiltabelle. Muttersprache zaehlt
    voll, «sehr gut» fast voll, «gut» zu 70 % und Grundkenntnisse zu 40 %.
    Ohne erkennbares Niveau gilt ein mittlerer Wert.
    """
    text = _fold(level)
    if not text:
        return 0.6
    if "muttersprach" in text or "native" in text:
        return 1.0
    if any(
        word in text
        for word in (
            "sehr gut",
            "fliessend",
            "verhandlungssicher",
            "ausgezeichnet",
            "perfekt",
            "c1",
            "c2",
        )
    ):
        return 0.9
    if any(
        word in text
        for word in ("grundkenntnis", "anfang", "elementar", "a1", "a2")
    ):
        return 0.4
    if any(word in text for word in ("gut", "kommunikation", "b1", "b2")):
        return 0.7
    return 0.6


# Nur eine echte Anforderung zaehlt: Abschnitte wie «Ihr Profil» oder ein
# Sprachsignal im Satz. «Deutschschweiz» und «Deutschmann» treffen schon der
# Wortanfang nicht, weil nach «Deutsch» ein Wortzeichen folgt.
_REQUIREMENT_HEADING = re.compile(
    r"(?:ihr profil|ihre qualifikation|anforderung|qualifikation|"
    r"voraussetzung|das bringen sie mit|was sie mitbringen|wir erwarten|"
    r"sie bringen mit|requirements?|skills?)"
)
_OTHER_HEADING = re.compile(
    r"(?:ihre aufgaben|aufgaben|wir bieten|benefits|uber uns|kontakt|"
    r"bewerbung|stellenbeschreibung|arbeitsort)"
)
_LANGUAGE_CUE = re.compile(
    r"(?:kenntnis|sprach(?:kenntnis|ig|lich|e|en|fahigkeit|faehigkeit|"
    r"kompetenz|level)|schrift|mundlich|muttersprache|fliessend|"
    r"verhandlungssicher|voraussetzung|erforderlich|zwingend|"
    r"vorausgesetzt|bedingung|vorteil|niveau|kommunikation|fluent|native|"
    r"required|a1|a2|b1|b2|c1|c2)"
)
_LANGUAGE_PATTERN_CACHE: dict[str, re.Pattern[str]] = {}


def _language_pattern(name: str) -> re.Pattern[str]:
    """Ganze Sprachwoerter und ihre ueblichen Zusammensetzungen.

    «Deutsch» und «Deutschkenntnisse» treffen; «Deutschschweiz», «Deutschmann»
    und «Deutschland» nicht.
    """
    key = _fold(name)
    cached = _LANGUAGE_PATTERN_CACHE.get(key)
    if cached is not None:
        return cached
    parts = []
    for alias in _language_aliases(name):
        base = re.escape(_fold(alias))
        parts.append(
            base
            + r"(?:e|en|er|es|kenntnis(?:se|sen)?|"
            r"sprach(?:e|en|ig(?:e|en|er|es)?)?)?"
        )
    pattern = re.compile(r"\b(?:" + "|".join(parts) + r")\b")
    _LANGUAGE_PATTERN_CACHE[key] = pattern
    return pattern


def _language_is_required(job: dict[str, Any], name: str) -> bool:
    """Nennt die Anzeige die Sprache an einer Anforderungsstelle?"""
    pattern = _language_pattern(name)
    if pattern.search(_fold(str(job.get("title") or ""))):
        return True
    if pattern.search(_fold(str(job.get("keywords") or ""))):
        return True
    in_requirements = False
    for line in str(job.get("description") or "").splitlines():
        folded_line = _fold(line)
        if _OTHER_HEADING.search(folded_line):
            in_requirements = False
        if _REQUIREMENT_HEADING.search(folded_line):
            in_requirements = True
        for sentence in re.split(r"(?<=[.!?;])\s+", line):
            folded_sentence = _fold(sentence)
            if _language_code_required(sentence, name, in_requirements):
                return True
            if not pattern.search(folded_sentence):
                continue
            if in_requirements or _LANGUAGE_CUE.search(folded_sentence):
                return True
    return False


def required_languages(
    job: Any,
    languages: Iterable[dict[str, str]],
) -> list[dict[str, str]]:
    """Nur die Sprachen, die die Anzeige an einer Anforderungsstelle nennt."""
    row = job.to_row() if hasattr(job, "to_row") else job
    found: list[dict[str, str]] = []
    for entry in languages:
        name = str(entry.get("sprache") or "").strip()
        if name and _language_is_required(row, name):
            found.append(entry)
    return found


def language_fit_detail(
    job: dict[str, Any],
    languages: Iterable[dict[str, str]],
) -> tuple[float, int]:
    """Sprachtreffer nach Niveau: gewichtete Summe und Anzahl Geforderter.

    Nur eine Sprache, die die Anzeige an einer Anforderungsstelle nennt,
    zaehlt in den Nenner. So bleiben «Deutschschweiz» und Namen wie
    «Deutschmann» ohne Wirkung; die Quote bleibt auch unveraendert, wenn eine
    Stelle keine Sprache fordert. Nennt sie eine Sprache, kommt das
    Niveau-Gewicht in den Zaehler: Deutsch oder Englisch heben die Quote
    staerker als Grundkenntnisse in Franzoesisch.
    """
    entries = [
        entry for entry in languages if str(entry.get("sprache") or "").strip()
    ]
    if not entries:
        return 0.0, 0
    required = required_languages(job, entries)
    weighted = sum(
        language_weight(str(entry.get("niveau") or "")) for entry in required
    )
    return weighted, len(required)


# Felder, die fuer den Vergleich mit Interessen und Faehigkeiten zaehlen.
MATCH_FIELDS: tuple[str, ...] = (
    "title",
    "keywords",
    "description",
    "company",
    "city",
)


# Gewichte der einen Trefferquote. Pflichtanforderungen (Ausbildung,
# Erfahrung, Sprachen, Ausweise) wiegen am schwersten; Faehigkeiten und
# Interessen ergaenzen sie. Fehlt eine Grundlage, verteilt sich ihr Anteil
# auf die uebrigen - eine Anzeige ohne erkennbare Anforderung wird also
# weiterhin nach den Stichworten beurteilt.
FIT_WEIGHTS = {"pflicht": 50, "faehigkeiten": 30, "interessen": 20}
# Erfuellte Anforderung zaehlt voll, unklare halb, fehlende nicht.
_REQUIREMENT_CREDIT = {"erfuellt": 1.0, "unklar": 0.5}


def requirement_breakdown(readiness: Any) -> tuple[float, int, int, int]:
    """Guthaben, erfuellte, unklare und alle Pflichtanforderungen."""
    findings = tuple(getattr(readiness, "findings", ()) or ())
    met = sum(1 for item in findings if item.status == "erfuellt")
    unclear = sum(1 for item in findings if item.status == "unklar")
    credit = sum(_REQUIREMENT_CREDIT.get(item.status, 0.0) for item in findings)
    return credit, met, unclear, len(findings)


def _readiness_key(readiness: Any) -> tuple[Any, ...]:
    findings = tuple(getattr(readiness, "findings", ()) or ())
    return tuple(
        (item.requirement.kind, item.requirement.detail, item.status)
        for item in findings
    )


# Trefferquote je Stelle und Regel einmal berechnen: die Stellenliste rechnet
# bei jedem Tastendruck, die Uebersicht parallel. Der Schluessel enthaelt den
# Anzeigentext und die Stichworte, damit eine geaenderte Anzeige oder ein
# geaendertes Profil nie einen alten Wert bekommt.
_FIT_CACHE: dict[tuple[Any, ...], tuple[int | None, int, int, int, int]] = {}
_FIT_CACHE_LIMIT = 4096


def _fit_cache_key(
    job: dict[str, Any],
    interests: list[str],
    skills: list[str],
    languages: list[dict[str, str]],
    readiness: Any = None,
) -> tuple[Any, ...]:
    # Jedes Feld einzeln, damit eine geaenderte Anzeige nicht mit einem
    # alten Zwischenspeicher-Wert verwechselt wird.
    return (
        str(job.get("id") or ""),
        *(normalize(str(job.get(field) or "")) for field in MATCH_FIELDS),
        tuple(normalize(term) for term in interests),
        tuple(normalize(term) for term in skills),
        tuple(
            (normalize(str(entry.get("sprache") or "")), normalize(str(entry.get("niveau") or "")))
            for entry in languages
        ),
        _readiness_key(readiness),
    )


def fit_status(percent: int | None, min_percent: int) -> str:
    """Einzige Einordnung einer Anzeige: «passend» oder «ohne_passung».

    Ohne Trefferquote (Profil ohne Stichworte) gibt es keine Aussage; dann
    bleibt die Stelle «neu» und steht nur unter «Alle».
    """
    if percent is None:
        return "neu"
    return "passend" if int(percent) >= int(min_percent) else "ohne_passung"


def personal_fit_detail(
    job: dict[str, Any],
    interests: Iterable[str],
    skills: Iterable[str],
    languages: Iterable[dict[str, str]] | None = None,
    readiness: Any = None,
) -> tuple[int | None, int, int, int, int]:
    """Eine Trefferquote aus Pflichtanforderungen, Faehigkeiten, Interessen.

    Mit ``readiness`` zaehlen die Pflichtanforderungen der Anzeige - Ausbildung,
    Erfahrung, Sprachen, Ausweise - mit 50 %, die Faehigkeiten mit 30 % und die
    Interessen mit 20 %. Eine erfuellte Anforderung zaehlt voll, eine unklare
    halb. Fehlt eine der drei Grundlagen, verteilt sich ihr Anteil auf die
    uebrigen. Gibt es keine erkannte Anforderung, bleibt es bei der bisherigen
    Quote aus Stichworten und geforderten Sprachen; ohne jede Grundlage ist der
    Wert ``None``.

    Zurueck kommen Quote, getroffene und totale Interessen sowie getroffene und
    totale Faehigkeiten.
    """
    interests = list(interests)
    skills = list(skills)
    languages = list(languages or [])
    key = _fit_cache_key(job, interests, skills, languages, readiness)
    cached = _FIT_CACHE.get(key)
    if cached is not None:
        return cached
    text = job_text(job)
    interest_hits = len(matching_terms(text, interests))
    skill_hits = len(matching_terms(text, skills))
    language_score, language_total = language_fit_detail(job, languages)
    credit, _met, _unclear, required = requirement_breakdown(readiness)
    if required:
        parts: list[tuple[float, float]] = [
            (FIT_WEIGHTS["pflicht"], credit / required)
        ]
        if skills:
            parts.append(
                (FIT_WEIGHTS["faehigkeiten"], skill_hits / len(skills))
            )
        if interests:
            parts.append(
                (FIT_WEIGHTS["interessen"], interest_hits / len(interests))
            )
        weight = sum(item_weight for item_weight, _share in parts)
        result: tuple[int | None, int, int, int, int] = (
            round(
                100
                * sum(item_weight * share for item_weight, share in parts)
                / weight
            ),
            interest_hits,
            len(interests),
            skill_hits,
            len(skills),
        )
    else:
        total = len(interests) + len(skills) + language_total
        if total:
            result = (
                round(
                    100
                    * (interest_hits + skill_hits + language_score)
                    / total
                ),
                interest_hits,
                len(interests),
                skill_hits,
                len(skills),
            )
        else:
            result = (None, 0, 0, 0, 0)
    if len(_FIT_CACHE) >= _FIT_CACHE_LIMIT:
        _FIT_CACHE.clear()
    _FIT_CACHE[key] = result
    return result


def personal_fit(
    job: dict[str, Any],
    interests: Iterable[str],
    skills: Iterable[str],
    languages: Iterable[dict[str, str]] | None = None,
    readiness: Any = None,
) -> int | None:
    """Die eine Trefferquote einer Anzeige, in Prozent.

    Sie verbindet Pflichtanforderungen (Ausbildung, Erfahrung, Sprachen,
    Ausweise), Faehigkeiten und Interessen zu einer Zahl; je hoeher, desto
    besser passt die Anzeige zum Profil. Ohne jede Grundlage gibt es keinen
    Wert (``None``) - 0 % waere dort eine falsche Aussage.
    """
    return personal_fit_detail(job, interests, skills, languages, readiness)[0]


def priority_key(
    interests: list[str],
    skills: list[str],
    score: int,
    published: str = "",
) -> tuple[int, int, int, str]:
    """Sortierschluessel: Interessen vor Faehigkeiten, dann die Passung."""
    return (len(interests), len(skills), int(score or 0), published or "")
