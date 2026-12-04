"""Persoenliche Passung einer Stelle: Interessen und Faehigkeiten.

Die Vorlagenpassung sagt, ob eine Stelle zur bisherigen Richtung passt. Hier
kommt die persoenliche Sicht dazu: Was interessiert mich, und was kann ich
schon? Die Interessen wiegen bei der Auswahl mehr - gerade beim Branchenwechsel.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from .text import normalize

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
# aus «Lager».
_STEM_SUFFIXES: tuple[tuple[str, int], ...] = (
    ("ierte", 4),
    ("ieren", 4),
    ("ation", 4),
    ("ition", 4),
    ("ungen", 4),
    ("iert", 4),
    ("lich", 5),
    ("isch", 5),
    ("ung", 4),
    ("ent", 5),
    ("er", 5),
    ("en", 4),
)


def _word_stem(word: str) -> str:
    """Deutscher Wortstamm, sofern er lang genug fuer einen Treffer ist."""
    for suffix, minimum in _STEM_SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= minimum:
            return word[: -len(suffix)]
    return word


def term_variants(term: str) -> tuple[str, ...]:
    """Suchwoerter zu einem Stichwort: es selbst, Verwandte und der Stamm."""
    key = normalize(term)
    key = ALIASES.get(key, key)
    variants = list(_SYNONYM_VARIANTS.get(key) or (normalize(term),))
    stem = _word_stem(key)
    if stem != key and stem not in variants:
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
    haystack = normalize(text)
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


# Interessen wiegen mehr als Faehigkeiten - gerade beim Branchenwechsel.
INTEREST_WEIGHT = 0.6
SKILL_WEIGHT = 0.4

# Ein Treffer im Titel sagt mehr als einer in der Beschreibung; die
# Portal-Stichworte liegen dazwischen. Pro Kerngruppe zaehlt der beste Fundort.
FIELD_WEIGHTS: dict[str, float] = {
    "title": 2.0,
    "keywords": 1.5,
    "description": 1.0,
    "company": 1.0,
    "city": 1.0,
}
MAX_FIELD_WEIGHT = max(FIELD_WEIGHTS.values())

# Nur die ersten Stichworte jeder Liste bilden die Trefferquote. Weitere
# Begriffe (etwa KI-Synonyme) erweitern die Suche, blaehen den Nenner aber
# nicht auf. Synonyme einer Gruppe zaehlen dabei nur einmal.
CORE_LIMIT = 8


def core_terms(terms: Iterable[str]) -> list[str]:
    """Die Stichworte, die fuer die Trefferquote zaehlen."""
    return list(terms)[:CORE_LIMIT]


def term_clusters(terms: Iterable[str]) -> list[list[str]]:
    """Stichworte nach Synonymgruppen buendeln.

    «Lager», «Kommissionierung» und «Warenannahme» beschreiben dieselbe
    Taetigkeit und ergeben deshalb einen Treffer, nicht drei.
    """
    unique: list[str] = []
    seen: set[str] = set()
    for term in terms:
        key = normalize(term)
        if not key or key in seen:
            continue
        seen.add(key)
        unique.append(term)
    parents = list(range(len(unique)))

    def find(index: int) -> int:
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    def union(left: int, right: int) -> None:
        left_root, right_root = find(left), find(right)
        if left_root != right_root:
            parents[right_root] = left_root

    variants = [set(term_variants(term)) for term in unique]
    for left in range(len(unique)):
        for right in range(left + 1, len(unique)):
            if variants[left] & variants[right]:
                union(left, right)
    groups: dict[int, list[str]] = {}
    for index, term in enumerate(unique):
        groups.setdefault(find(index), []).append(term)
    return list(groups.values())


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
    core_interests: list[str],
    core_skills: list[str],
) -> tuple[Any, ...]:
    # Jedes Feld einzeln: Beschreibung und Portal-Stichworte wiegen
    # verschieden, duerfen also nicht im selben Text zusammenfallen.
    return (
        str(job.get("id") or ""),
        *(normalize(str(job.get(field) or "")) for field in FIELD_WEIGHTS),
        tuple(normalize(term) for term in interests),
        tuple(normalize(term) for term in skills),
        tuple(normalize(term) for term in core_interests),
        tuple(normalize(term) for term in core_skills),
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
    core_interests: Iterable[str] | None = None,
    core_skills: Iterable[str] | None = None,
) -> tuple[int | None, int, int, int, int]:
    """Trefferquote mit den Zahlen fuer «x von y».

    Gezaehlt werden nur die Kernbegriffe (vorgegeben oder die ersten
    ``CORE_LIMIT`` je Liste), und Synonyme einer Gruppe nur einmal. Pro Gruppe
    zaehlt der beste Fundort: Titel 2×, Portal-Stichworte 1,5×, Beschreibung,
    Firma und Ort 1×. Zurueck kommen Quote, getroffene und totale
    Interessengruppen sowie getroffene und totale Faehigkeitsgruppen.
    """
    interests = list(interests)
    skills = list(skills)
    core_interests = (
        list(core_interests) if core_interests is not None else core_terms(interests)
    )
    core_skills = list(core_skills) if core_skills is not None else core_terms(skills)
    key = _fit_cache_key(job, interests, skills, core_interests, core_skills)
    cached = _FIT_CACHE.get(key)
    if cached is not None:
        return cached
    interest_groups = term_clusters(core_interests[:CORE_LIMIT])
    skill_groups = term_clusters(core_skills[:CORE_LIMIT])

    def field_keys(terms: list[str]) -> dict[str, set[str]]:
        return {
            field: {
                normalize(term)
                for term in matching_terms(str(job.get(field) or ""), terms)
            }
            for field in FIELD_WEIGHTS
        }

    def group_strength(
        group: list[str], keys: dict[str, set[str]]
    ) -> float:
        best = 0.0
        for term in group:
            key = normalize(term)
            for field, weight in FIELD_WEIGHTS.items():
                if key in keys[field]:
                    best = max(best, weight)
        return best

    interest_keys = field_keys(interests)
    skill_keys = field_keys(skills)
    interest_strengths = [
        group_strength(group, interest_keys) for group in interest_groups
    ]
    skill_strengths = [
        group_strength(group, skill_keys) for group in skill_groups
    ]
    interest_hits = sum(1 for strength in interest_strengths if strength)
    skill_hits = sum(1 for strength in skill_strengths if strength)
    shares: list[tuple[float, float]] = []
    if interest_groups:
        shares.append(
            (
                INTEREST_WEIGHT,
                sum(interest_strengths)
                / (MAX_FIELD_WEIGHT * len(interest_groups)),
            )
        )
    if skill_groups:
        shares.append(
            (
                SKILL_WEIGHT,
                sum(skill_strengths) / (MAX_FIELD_WEIGHT * len(skill_groups)),
            )
        )
    if not shares:
        result: tuple[int | None, int, int, int, int] = (
            None,
            interest_hits,
            len(interest_groups),
            skill_hits,
            len(skill_groups),
        )
    else:
        weight = sum(share for share, _ in shares)
        value = sum(share * hit for share, hit in shares) / weight
        result = (
            round(100 * value),
            interest_hits,
            len(interest_groups),
            skill_hits,
            len(skill_groups),
        )
    if len(_FIT_CACHE) >= _FIT_CACHE_LIMIT:
        _FIT_CACHE.clear()
    _FIT_CACHE[key] = result
    return result


def personal_fit(
    job: dict[str, Any],
    interests: Iterable[str],
    skills: Iterable[str],
) -> int | None:
    """Gewichteter Anteil der Kernbegriffe, in Prozent (0 bis 100).

    Interessen zaehlen 60 %, Faehigkeiten 40 %. Ist nur eine der beiden Listen
    gefuellt, zaehlt sie allein. Synonyme einer Gruppe zaehlen einmal, und nur
    die ersten ``CORE_LIMIT`` Stichworte je Liste bilden den Nenner; weitere
    Begriffe erweitern nur die Suche. Ein Treffer im Titel wiegt doppelt so
    viel wie einer in der Beschreibung, ein Portal-Stichwort dazwischen. Ohne
    Stichworte im Profil gibt es keinen Wert (``None``) - 0 % waere dort eine
    falsche Aussage.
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
