"""Persoenliche Passung einer Stelle: Interessen und Faehigkeiten.

Die Vorlagenpassung sagt, ob eine Stelle zur bisherigen Richtung passt. Hier
kommt die persoenliche Sicht dazu: Was interessiert mich, und was kann ich
schon? Die Interessen wiegen bei der Auswahl mehr - gerade beim Branchenwechsel.
"""

from __future__ import annotations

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


def matching_terms(text: str, terms: Iterable[str]) -> list[str]:
    """Welche der Stichworte kommen im Text vor - auch als Verwandte?"""
    haystack = _fold(text)
    found: list[str] = []
    for term in terms:
        if any(variant in haystack for variant in term_variants(term)):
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


# Felder, die fuer den Vergleich mit Interessen und Faehigkeiten zaehlen.
MATCH_FIELDS: tuple[str, ...] = (
    "title",
    "keywords",
    "description",
    "company",
    "city",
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
) -> tuple[Any, ...]:
    # Jedes Feld einzeln, damit eine geaenderte Anzeige nicht mit einem
    # alten Zwischenspeicher-Wert verwechselt wird.
    return (
        str(job.get("id") or ""),
        *(normalize(str(job.get(field) or "")) for field in MATCH_FIELDS),
        tuple(normalize(term) for term in interests),
        tuple(normalize(term) for term in skills),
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
) -> tuple[int | None, int, int, int, int]:
    """Trefferquote mit den Zahlen fuer «x von y».

    Gezaehlt werden alle Stichworte beider Listen; jedes passende Stichwort
    zaehlt einzeln, auch wenn mehrere zur selben Synonymgruppe gehoeren. Die
    Quote ist der Anteil der passenden an allen Stichworten beider Listen
    zusammen. Zurueck kommen Quote, getroffene und totale Interessen sowie
    getroffene und totale Faehigkeiten.
    """
    interests = list(interests)
    skills = list(skills)
    key = _fit_cache_key(job, interests, skills)
    cached = _FIT_CACHE.get(key)
    if cached is not None:
        return cached
    text = job_text(job)
    interest_hits = len(matching_terms(text, interests))
    skill_hits = len(matching_terms(text, skills))
    total = len(interests) + len(skills)
    if total:
        result: tuple[int | None, int, int, int, int] = (
            round(100 * (interest_hits + skill_hits) / total),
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
) -> int | None:
    """Anteil der passenden Stichworte, in Prozent (0 bis 100).

    Jedes passende Stichwort zaehlt einzeln; Interessen und Faehigkeiten
    bilden zusammen den Nenner. Mehr passende Woerter ergeben deshalb immer
    eine hoehere Quote. Ohne Stichworte im Profil gibt es keinen Wert
    (``None``) - 0 % waere dort eine falsche Aussage.
    """
    return personal_fit_detail(job, interests, skills)[0]


def priority_key(
    interests: list[str],
    skills: list[str],
    score: int,
    published: str = "",
) -> tuple[int, int, int, str]:
    """Sortierschluessel: Interessen vor Faehigkeiten, dann die Passung."""
    return (len(interests), len(skills), int(score or 0), published or "")
