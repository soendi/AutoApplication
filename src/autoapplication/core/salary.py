"""Lohnvorstellung aus den Medianlöhnen des BFS.

Grundlage ist die Lohnstrukturerhebung (LSE) 2022 des Bundesamts für
Statistik: Median des standardisierten Bruttomonatslohns je Hauptgruppe
(CH-ISCO-19) und Geschlecht (Tabelle T17) sowie die Altersbänder 40-49 und
50-64 (Tabelle T9_b). Der Monatslohn enthält 1/12 des 13. Monatslohns.

Der Betrag kommt nie aus dem Inserat: Zahlen dort sind oft eine PLZ oder eine
Telefonnummer. Grundlage ist immer der Median - zuerst nach Ausbildungsniveau
(Tabelle nach Ausbildung und Geschlecht), ohne Angabe zur Ausbildung nach
Berufsgruppe. Der Median mal 13 ergibt den Jahreslohn mit 13 Monatslöhnen;
er wird auf die Schrittweite aus den Einstellungen aufgerundet (ohne Angabe
auf 10 000 Franken). Der Jahreslohn durch 13 ist der Monatslohn. Wegen der
Aufrundung liegt er leicht über dem Median.
"""

from __future__ import annotations

import csv
import json
import logging
import re
from datetime import date
from pathlib import Path
from typing import Any

from .text import CANTONS, strip_html

log = logging.getLogger(__name__)

# Median des Bruttomonatslohns 2022 je Hauptgruppe, (Frauen, Männer).
MEDIAN_MONTHLY: dict[str, tuple[int, int]] = {
    "1": (8929, 10608),  # Führungskräfte
    "2": (8155, 9412),  # akademische Berufe
    "3": (6667, 7798),  # Technik und gleichrangige Berufe
    "4": (6182, 6260),  # Büro und Verwaltung
    "5": (4841, 5313),  # Dienstleistung und Verkauf
    "6": (5032, 5579),  # Land- und Forstwirtschaft
    "7": (5150, 6118),  # Handwerk und verwandte Berufe
    "8": (4950, 5820),  # Anlagen- und Maschinenbedienung
    "9": (4442, 5394),  # Hilfsarbeit
}
# Median je Ausbildungsniveau (LSE 2022, Berufliche Stellung total), in CHF.
# Quelle: BFS STAT-TAB px-x-0304010000_202.
EDUCATION_MEDIAN: dict[str, tuple[int, int]] = {
    "uni": (9213, 11035),  # Universität, ETH
    "fh": (8169, 9866),  # Fachhochschule, Pädagogische Hochschule
    "fachausweis": (7628, 8772),  # höhere Berufsausbildung mit eidg. Fachausweis
    "lehrpatent": (8365, 8694),  # Lehrpatent
    "matur": (6194, 6800),  # gymnasiale oder berufliche Maturität
    "efz": (5805, 6441),  # abgeschlossene Berufsausbildung (EFZ, EBA)
    "intern": (4920, 5724),  # unternehmensinterne Ausbildung
    "obligatorisch": (4627, 5360),  # ohne abgeschlossene Berufsausbildung
}
# Ausbildungswörter von der höchsten Stufe abwärts.
_EDUCATION_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    # Zuerst die eindeutigen Wörter: «universit» und «eth» sind Universität,
    # auch wenn «Hochschule» daneben steht. Danach die Fachhochschule, weil
    # «Fachhochschule» das Wort «hochschule» enthält. Erst zuletzt die weichen
    # Uni-Wörter wie «Master».
    ("uni", ("universit", "eth")),
    (
        "fh",
        (
            "fachhochschule", "pädagogische hochschule",
            "paedagogische hochschule", "hochschule",
            "bsc fh", "msc fh", "fh ", "(fh)", "fh/", "fh-",
            "ph ", "(ph)",
        ),
    ),
    (
        "uni",
        (
            "uni ", "uni-", "(uni)", "master", "bachelor", "lic. iur",
            "lic.iur", "dr. ", "promotion", "mba", "physik", "medizin",
        ),
    ),
    (
        "fachausweis",
        (
            "fachausweis", "eidg. diplom", "eidgenössischer dipl",
            "eidgenoessischer dipl", "eidgenössisches diplom",
            "höhere fachschule", "hoehere fachschule",
            "höhere berufsausbildung", "hoehere berufsausbildung",
            "hf ", "(hf)", "meister", "betriebswirtschafter",
            "treuhänder", "treuhaender",
        ),
    ),
    ("lehrpatent", ("lehrpatent", "unterrichtsdiplom")),
    ("matur", ("matur", "matura", "gymnasial", "diplommittelschule")),
    (
        "efz",
        (
            "efz", "eba", "lehre", "berufslehre", "berufsausbildung", "kv",
            "kaufmännisch", "kaufmaennisch", "speditionskauf", "automatiker",
            "polymechaniker", "schreiner", "koch", "bäcker", "baecker",
            "verkäufer", "verkaeufer", "logistiker", "detailhandel",
        ),
    ),
    (
        "intern",
        ("angelernt", "unternehmensintern", "innerbetrieblich", "intern ausgebildet"),
    ),
    (
        "obligatorisch",
        (
            "obligatorisch", "keine ausbildung", "ohne berufsausbildung",
            "ohne abschluss", "abgeschlossen",
        ),
    ),
)
# Median je Grossregion und Ausbildungsniveau (LSE 2022), in CHF.
# Quelle: BFS STAT-TAB px-x-0304010000_202, Berufliche Stellung total.
REGION_MEDIAN: dict[str, dict[str, tuple[int, int]]] = {
    # Région lémanique: GE, VD, VS
    "1": {
        "total": (6667, 6975), "uni": (9378, 10882), "fh": (7828, 9053),
        "fachausweis": (7719, 8726), "lehrpatent": (7260, 7626),
        "matur": (6542, 6970), "efz": (5928, 6343), "intern": (5000, 5660),
        "obligatorisch": (4662, 5453),
    },
    # Espace Mittelland: BE, FR, SO, NE, JU
    "2": {
        "total": (6334, 7036), "uni": (8942, 10661), "fh": (7702, 9773),
        "fachausweis": (7486, 8591), "lehrpatent": (8948, 9464),
        "matur": (6149, 6849), "efz": (5832, 6499), "intern": (5065, 5913),
        "obligatorisch": (4688, 5308),
    },
    # Nordwestschweiz: BS, BL, AG
    "3": {
        "total": (6561, 7269), "uni": (9348, 11216), "fh": (8863, 10366),
        "fachausweis": (7577, 9026), "lehrpatent": (9489, 9681),
        "matur": (6625, 7494), "efz": (5943, 6618), "intern": (5165, 5781),
        "obligatorisch": (4742, 5407),
    },
    # Zürich: ZH
    "4": {
        "total": (6667, 7692), "uni": (9471, 11469), "fh": (8837, 10379),
        "fachausweis": (7976, 9234), "lehrpatent": (7716, 8199),
        "matur": (6202, 7174), "efz": (5950, 6690), "intern": (5163, 5987),
        "obligatorisch": (4675, 5327),
    },
    # Ostschweiz: SG, TG, AR, AI, GL, GR, SH
    "5": {
        "total": (5851, 6604), "uni": (8997, 10973), "fh": (7954, 9608),
        "fachausweis": (7438, 8500), "lehrpatent": (8331, 9438),
        "matur": (6147, 6839), "efz": (5513, 6238), "intern": (4561, 5564),
        "obligatorisch": (4513, 5378),
    },
    # Zentralschweiz: LU, UR, SZ, OW, NW, ZG
    "6": {
        "total": (6334, 7094), "uni": (10162, 12349), "fh": (8078, 10191),
        "fachausweis": (7460, 8770), "lehrpatent": (8411, 9231),
        "matur": (5966, 7017), "efz": (5686, 6366), "intern": (4984, 5946),
        "obligatorisch": (4639, 5654),
    },
    # Ticino: TI
    "7": {
        "total": (5272, 5755), "uni": (7059, 8401), "fh": (6731, 7898),
        "fachausweis": (6362, 7080), "lehrpatent": (7248, 6190),
        "matur": (4976, 5385), "efz": (5256, 5724), "intern": (3833, 5073),
        "obligatorisch": (3859, 4601),
    },
}
REGION_LABEL = {
    "1": "Région lémanique",
    "2": "Espace Mittelland",
    "3": "Nordwestschweiz",
    "4": "Zürich",
    "5": "Ostschweiz",
    "6": "Zentralschweiz",
    "7": "Ticino",
}
# Kanton -> Grossregion des BFS.
REGION_CANTONS: dict[str, str] = {
    "GE": "1", "VD": "1", "VS": "1",
    "BE": "2", "FR": "2", "SO": "2", "NE": "2", "JU": "2",
    "BS": "3", "BL": "3", "AG": "3",
    "ZH": "4",
    "SG": "5", "TG": "5", "AR": "5", "AI": "5", "GL": "5", "GR": "5",
    "SH": "5",
    "LU": "6", "UR": "6", "SZ": "6", "OW": "6", "NW": "6", "ZG": "6",
    "TI": "7",
}
# Gesamtmedian je Geschlecht (Frauen, Männer).
OVERALL = (6397, 7066)
# Median der Altersbänder im Verhältnis zum Gesamtmedian (T9_b).
AGE_MEDIAN = {
    "40-49": (6929, 7734),
    "50-64": (6883, 8090),
}
ROUNDING = 10_000

# Wörter, mit denen eine Anzeige nach dem Lohn FRAGT. Ein blosser Lohn,
# «Entschädigung» oder «Vergütung» ist keine Frage: solche Zeilen gaben
# früher ein falsches «G». Deshalb zählen nur Vorstellungs-Wörter
# («Gehaltsvorstellung», «Lohnangabe») und eine Aufforderung mit Verb
# («Bitte den Lohn angeben»).
_ASK = re.compile(
    r"\b(?:gehalts?|lohns?|sal(?:ä|ae)rs?|salairs?)[\s\-]*"
    r"(?:vorstellung|angabe|wunsch|erwartung)\w*"
    r"|\b(?:gehalt|lohn|sal(?:ä|ae)r|salair)\b"
    r"(?!\w*(?:ausweis|fortzahlung|abrechnung|system|entwicklung|"
    r"nebenkosten|gleichheit|politik|niveau|anteil|summe|auszahlung|"
    r"einbusse|klasse|empfänger|empfaenger|auszahlung))"
    r"[^.!?\n]{0,60}?"
    r"\b(?:nennen|nennt|angeben|gib|geben|mitteilen|erwarten|erbeten|"
    r"erforderlich|erwünscht|erwuenscht|gewünscht|gewuenscht|gefragt)"
    r"|\b(?:nennen|gib|geben|gebt|angeben|mitteilen|erbeten|erwarten|"
    r"erwünscht|erwuenscht|gewünscht|gewuenscht)\b[^.!?\n]{0,50}?"
    r"\b(?:gehalt|lohn|sal(?:ä|ae)r)\w*\b",
    re.IGNORECASE,
)
# Berufsgruppen: Stichworte in der Reihenfolge der Hauptgruppen.
_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "1",
        (
            "geschäftsführ", "geschaeftsfuehr", "direktor", "direktorin",
            "kader", "teamleit", "filialleit", "betriebsleit", "abteilungsleit",
            "bereichsleit", "geschäftsleit", "manager", "leiter", "leiterin",
        ),
    ),
    (
        "2",
        (
            "ingenieur", "architekt", "arzt", "ärztin", "zahnarzt", "jurist",
            "anwalt", "apotheker", "psycholog", "lehrer", "lehrerin", "dozent",
            "wirtschaftsprüfer", "treuhänder", "controller", "wissenschaft",
        ),
    ),
    (
        "3",
        (
            "techniker", "technikerin", "informatiker", "entwickler",
            "programmierer", "speditionskaufmann", "speditionskauffrau",
            "disponent", "disponentin", "fachplaner", "bauleit", "projektleit",
            "chemiker", "physiker", "statistiker", "designer",
        ),
    ),
    (
        "4",
        (
            "kaufmann", "kauffrau", "sachbearbeiter", "sachbearbeiterin",
            "buchhalter", "buchhalterin", "sekretär", "sekretärin", "assistent",
            "assistentin", "empfang", "administration", "verwaltung",
            "call center", "backoffice", "personalwesen",
        ),
    ),
    (
        "5",
        (
            "verkäufer", "verkäuferin", "verkauf", "berater", "beraterin",
            "kassier", "koch", "köchin", "service", "restaurant", "hotel",
            "pflege", "betreuer", "betreuerin", "kundenberater", "rezeption",
            "sicherheit", "polizei",
        ),
    ),
    (
        "6",
        ("landwirt", "landwirtin", "gärtner", "gärtnerin", "bauer", "forstwirt"),
    ),
    (
        "7",
        (
            "schreiner", "mechaniker", "mechanikerin", "elektriker",
            "elektrikerin", "polymechaniker", "automatiker", "mauer",
            "maler", "metallbauer", "bäcker", "bäckerin", "schlosser",
            "installateur", "montage", "handwerk",
        ),
    ),
    (
        "8",
        (
            "maschinenführer", "maschinenfuehrer", "anlagenführer", "stapler",
            "lagerist", "magaziner", "chauffeur", "fahrer", "fahrerin",
            "produktionsmitarbeiter", "versand",
        ),
    ),
    ("9", ("hilfsarbeit", "reinigung", "abwart", "hauswart", "küchenhilfe", "packer")),
)

# Eine Lohnangabe, die schon im Brief steht (etwa von der KI).
# Nur eine echte Lohnangabe blockiert den Satz. Das blosse Wort
# «Gehaltsvorstellung» in Titel oder Ausschreibung zählt nicht: sonst fehlte
# der Satz bei jeder Stelle, die im Titel danach fragt.
_SALARY_IN_LETTER = re.compile(
    r"(?:lohnvorstellung|gehaltsvorstellung|lohnwunsch|gehaltswunsch|"
    r"jahreslohn|jahresgehalt|bruttolohn|monatslohn)"
    r"[^.\n]{0,60}?(?:CHF|Fr\.|Franken|\d{2}[’'´]\d{3})"
    r"|(?:CHF|Fr\.\s*|Franken\s*)\s*\d",
    re.IGNORECASE,
)

# Grussformeln, vor denen die Lohnvorstellung steht.
_SIGN_OFF = re.compile(
    r"^(?:freundliche grüsse|freundlicher gruss|mit freundlichen grüssen|"
    r"herzliche grüsse|herzlicher gruss|beste grüsse|mit besten grüssen|"
    r"freundliche grüße|mit freundlichen grüßen)",
    re.IGNORECASE | re.MULTILINE,
)


# Unsichtbare Zeichen aus dem Portal: «Gehalts­vorstellung» hat sonst
# kein Suchwort.
_INVISIBLE = re.compile(r"[\u00ad\u200b\u200c\u200d\ufeff]")


def plain_ad_text(text: str | None) -> str:
    """Anzeigentext lesbar: ohne HTML, ohne unsichtbare Zeichen."""
    value = strip_html(text)
    value = _INVISIBLE.sub("", value)
    return value.replace("\u00a0", " ").replace("\u2011", "-")


def asks_for_salary(text: str | None) -> bool:
    """Verlangt die Anzeige den Lohn oder die Gehaltsvorstellung?

    Eine Aufforderung genügt: «Geben Sie Ihre Gehaltsvorstellung an.» ist
    keine Frage, zählt aber.
    """
    return bool(_ASK.search(plain_ad_text(text)))


def salary_hint(*texts: str | None) -> str:
    """Satz zum Gehalt aus mehreren Texten; der erste Treffer gilt."""
    for text in texts:
        found = salary_mention(text)
        if found:
            return found
    return ""


def raw_text(raw: Any) -> str:
    """Lesbarer Text aus dem Rohdatensatz einer Anzeige.

    Sucht auch Wörter, die nur im Rohdatensatz stehen – etwa im Kontaktblock
    neben der Beschreibung.
    """
    if not raw:
        return ""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (TypeError, ValueError):
            return plain_ad_text(raw)
    parts: list[str] = []

    def walk(value: Any) -> None:
        if isinstance(value, str):
            parts.append(value)
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                walk(item)

    walk(raw)
    return plain_ad_text("\n".join(parts))


def ad_text(job: Any) -> str:
    """Alle Texte einer Stelle, in denen die Gehaltsfrage stehen kann.

    Beschreibung, Titel, Stichworte und Rohdatensatz - dieselbe Grundlage wie
    die Spalte «G». `job` ist ein Wörterbuch oder ein `Job`.
    """

    def value(key: str) -> Any:
        if isinstance(job, dict):
            return job.get(key)
        return getattr(job, key, None)

    parts = [
        plain_ad_text(str(part))
        for part in (
            value("description"),
            value("title"),
            value("keywords"),
            raw_text(value("raw")),
        )
        if part
    ]
    return "\n".join(parts)


def salary_mention(text: str | None) -> str:
    """Der Satz der Anzeige, der nach dem Lohn fragt.

    Liefert den ersten Satz mit «Gehalt», «Lohn» und ähnlichen Wörtern; ohne
    solchen Satz bleibt der Text leer. Lange Sätze enden mit einer Auslassung.
    """
    if not str(text or "").strip():
        return ""
    plain = plain_ad_text(text)
    for part in re.split(r"(?<=[.!?])\s+|\n{2,}", plain):
        sentence = " ".join(part.split())
        if not sentence or not _ASK.search(sentence):
            continue
        if len(sentence) <= 400:
            return sentence
        return sentence[:397].rsplit(" ", 1)[0] + "…"
    return ""


def occupational_group(*texts: str) -> str:
    """Hauptgruppe (1-9) aus Titel und Beschreibung; sonst «3»."""
    haystack = " ".join(str(item or "") for item in texts).casefold()
    for group, words in _GROUPS:
        if any(word in haystack for word in words):
            return group
    return "3"


def education_level(value: str | None) -> str:
    """Ausbildungsniveau aus dem Text im Profil; leer, wenn unklar.

    «Speditionskaufmann EFZ» wird zu «efz», «BSc FH» zu «fh» und «Master
    Uni Zürich» zu «uni». Geprüft wird von der höchsten Stufe abwärts.
    """
    haystack = f" {str(value or '').casefold()} "
    if not haystack.strip():
        return ""
    for level, words in _EDUCATION_WORDS:
        if any(word in haystack for word in words):
            return level
    return ""


def job_education_level(title: str = "", description: str = "") -> str:
    """Ausbildung, die die Anzeige verlangt («… EFZ», «… Master»).

    «Abgeschlossene Ausbildung» und «angelernt» nennen keine Stufe und bleiben
    leer. Sonst dieselbe Lesart wie im Profil.
    """
    level = education_level(f"{title}\n{description}")
    return "" if level in ("obligatorisch", "intern") else level


def _parse_birth(text: str) -> date | None:
    """Datum aus «TT.MM.JJJJ» oder «JJJJ-MM-TT»; ``None``, wenn unlesbar."""
    for pattern in (r"^(\d{2})\.(\d{2})\.(\d{4})$", r"^(\d{4})-(\d{2})-(\d{2})$"):
        found = re.match(pattern, text)
        if found is None:
            continue
        parts = [int(part) for part in found.groups()]
        try:
            return (
                date(parts[2], parts[1], parts[0])
                if pattern.startswith(r"^(\d{2})")
                else date(parts[0], parts[1], parts[2])
            )
        except ValueError:
            return None
    return None


def _years_between(start: date, end: date) -> int:
    return end.year - start.year - ((end.month, end.day) < (start.month, start.day))


def age_on(birth: str | None, today: date | None = None) -> int | None:
    """Alter aus «TT.MM.JJJJ» oder «JJJJ-MM-TT»; ``None`` ohne oder mit
    unglaubwürdiger Angabe (Alter ausserhalb 14 bis 80 Jahren).
    """
    text = str(birth or "").strip()
    if not text:
        return None
    moment = _parse_birth(text)
    if moment is None:
        return None
    age = _years_between(moment, today or date.today())
    return age if 14 <= age <= 80 else None


def _gender_index(profile: dict[str, Any]) -> int | None:
    value = str(profile.get("geschlecht") or "").strip().lower()
    if value == "f":
        return 0
    if value == "m":
        return 1
    return None


# PLZ-Bereiche je Kanton, einmal geladen (von,bis,kanton).
_PLZ_RANGES: list[tuple[int, int, str]] | None = None


def _plz_ranges() -> list[tuple[int, int, str]]:
    global _PLZ_RANGES
    if _PLZ_RANGES is None:
        path = Path(__file__).resolve().parent.parent / "data" / "plz_kanton.csv"
        ranges: list[tuple[int, int, str]] = []
        try:
            with path.open(encoding="utf-8") as handle:
                # Kommentarzeilen mit «#» (Herkunft, Stand) zählen nicht.
                lines = [
                    line
                    for line in handle
                    if line.strip() and not line.lstrip().startswith("#")
                ]
            for row in csv.DictReader(lines):
                ranges.append(
                        (
                            int(row["von"]),
                            int(row["bis"]),
                            (row["kanton"] or "").strip().upper(),
                        )
                    )
        except (OSError, KeyError, ValueError, TypeError) as exc:
            log.warning("PLZ-Tabelle nicht lesbar: %s", exc)
            ranges = []
        _PLZ_RANGES = ranges
    return _PLZ_RANGES


def canton_for_zip(zip_code: str | None) -> str:
    """Kanton aus der PLZ der Stelle («9000» → «SG»); leer, wenn unbekannt.

    Grenz-PLZ mit zwei Kantonen fehlen in der Tabelle; dort bleibt es beim
    Schweizer Median, statt einen falschen Kanton einzusetzen.
    """
    text = re.sub(r"\s+", "", str(zip_code or ""))
    if not re.fullmatch(r"\d{4}", text):
        return ""
    value = int(text)
    for start, end, canton in _plz_ranges():
        if start <= value <= end:
            return canton
    return ""


def canton_of_job(canton: str | None, zip_code: str | None = "") -> str:
    """Kanton der Stelle: eigenes Feld, sonst aus ihrer PLZ.

    «SG, TG» oder «St. Gallen» ergeben «SG». Ohne Angabe bleibt es leer.
    """
    for part in re.split(r"[,;/]", str(canton or "")):
        if region_of(part):
            return part.strip()
    return canton_for_zip(zip_code)


def canton_code(value: str | None, zip_code: str | None = "") -> str:
    """Kantonskürzel aus der PLZ, sonst aus der Angabe: «St. Gallen» → «SG».

    Die PLZ entscheidet, solange es eine gibt: Sie gilt auch dann, wenn die
    Angabe im Inserat einen anderen Kanton nennt. Ohne PLZ zählt die Angabe;
    «SG, TG» ergibt «SG». Ohne Treffer bleibt es leer.
    """
    from_zip = canton_for_zip(zip_code)
    if from_zip:
        return from_zip
    for part in re.split(r"[,;/]", str(value or "")):
        text = part.strip()
        code = text.upper()
        if REGION_CANTONS.get(code):
            return code
        folded = text.casefold()
        for short, name in CANTONS.items():
            if folded == name.casefold():
                return short
    return ""


def region_of(canton: str | None) -> str:
    """Grossregion aus Kantonskürzel oder Kantonsnamen; leer, wenn unbekannt.

    «ZH» und «Zürich» ergeben «4», «SG» und «St. Gallen» «5».
    """
    text = str(canton or "").strip()
    if not text:
        return ""
    code = text.upper()
    if REGION_CANTONS.get(code):
        return REGION_CANTONS[code]
    folded = text.casefold()
    for short, name in CANTONS.items():
        if folded == name.casefold():
            return REGION_CANTONS.get(short, "")
    return ""


def _region_scale(profile: dict[str, Any], region: str) -> float:
    """Regionale Abweichung vom Schweizer Median, ohne Ausbildungsangabe."""
    if not region:
        return 1.0
    women, men = REGION_MEDIAN[region]["total"]
    overall_women, overall_men = OVERALL
    index = _gender_index(profile)
    if index == 0:
        return women / overall_women
    if index == 1:
        return men / overall_men
    return ((women + men) / 2) / ((overall_women + overall_men) / 2)


def _median_monthly(
    profile: dict[str, Any],
    group: str,
    age: int | None,
    education: str = "",
    canton: str = "",
) -> int:
    """Median für Ausbildung und Region, sonst Berufsgruppe, sonst alle."""
    region = region_of(canton)
    scale = 1.0
    if education in EDUCATION_MEDIAN:
        women, men = EDUCATION_MEDIAN[education]
        if region:
            # Eigene Medianlöhne je Region und Ausbildungsniveau.
            women, men = REGION_MEDIAN[region].get(education, (women, men))
    else:
        women, men = MEDIAN_MONTHLY.get(group, MEDIAN_MONTHLY["3"])
        scale = _region_scale(profile, region)
    index = _gender_index(profile)
    base = women if index == 0 else men if index == 1 else (women + men) / 2
    base *= scale
    band = "40-49" if age is not None and 40 <= age <= 49 else (
        "50-64" if age is not None and 50 <= age <= 64 else ""
    )
    if band:
        band_women, band_men = AGE_MEDIAN[band]
        overall_women, overall_men = OVERALL
        if index == 0:
            factor = band_women / overall_women
        elif index == 1:
            factor = band_men / overall_men
        else:
            factor = ((band_women + band_men) / 2) / ((overall_women + overall_men) / 2)
        base *= factor
    return int(round(base))


def birth_date_problem(value: str | None) -> str:
    """Hinweis für ein ungültiges Geburtsdatum; leer, wenn es passt.

    Ein leeres Feld ist erlaubt. Gemeldet werden unlesbare Angaben, unmögliche
    Daten wie «31.02.1985» und ein Alter ausserhalb von 14 bis 80 Jahren - das
    wäre das falsche Altersband für die Lohnvorstellung.
    """
    text = str(value or "").strip()
    if not text:
        return ""
    moment = _parse_birth(text)
    if moment is None:
        return (
            f"«{text}» ist kein gültiges Datum. Bitte als TT.MM.JJJJ eingeben, "
            "z. B. 14.03.1985."
        )
    if moment > date.today():
        return f"«{text}» liegt in der Zukunft. Bitte das Geburtsdatum prüfen."
    age = _years_between(moment, date.today())
    if age < 14 or age > 80:
        return (
            f"«{text}» ergibt ein Alter von {age} Jahren. Die Lohnvorstellung "
            "rechnet mit dem Alter. Bitte das Geburtsdatum prüfen."
        )
    return ""


def round_up(value: int, step: int = ROUNDING) -> int:
    """Auf den nächsten Schritt aufrunden: 69 790 wird zu 70 000."""
    return ((value + step - 1) // step) * step


def rounding_step(profile: dict[str, Any]) -> int:
    """Schritt für die Aufrundung aus den Einstellungen.

    «Gehalt (aufrunden auf)» in «Persönlich»; ohne brauchbare Angabe gilt
    der Standardwert von 10 000 Franken.
    """
    raw = re.sub(r"\D", "", str(profile.get("gehalt_rundung") or ""))
    value = int(raw) if raw else 0
    return value if value > 0 else ROUNDING


def salary_offer(
    profile: dict[str, Any],
    title: str = "",
    description: str = "",
    *,
    level: str | None = None,
    today: date | None = None,
    canton: str = "",
) -> dict[str, Any]:
    """Eine Lohnvorstellung: Median, Jahreslohn und Aufrundung.

    ``level`` wählt das Ausbildungsniveau; ohne Angabe gilt das Niveau aus dem
    Profil. Ohne Niveau zählt die Berufsgruppe der Stelle. Der Betrag kommt
    nie aus dem Inserat, sondern aus dem Median des BFS.
    """
    if level is None:
        level = education_level(profile.get("ausbildung"))
    group = "" if level else occupational_group(title, description)
    age = age_on(profile.get("geburtsdatum"), today)
    step = rounding_step(profile)
    median = _median_monthly(profile, group, age, level, canton)
    # 13 Monatslöhne: der Jahreslohn enthält den 13. Monatslohn.
    brutto = median * 13
    rounded = round_up(brutto, step)
    region = region_of(canton)
    if level:
        basis = f"Ausbildung {_EDUCATION_LABEL.get(level, level)}"
    else:
        basis = f"Berufsgruppe {_GROUP_LABEL.get(group, group)}"
    if region:
        basis += f", Region {REGION_LABEL[region]}"
    return {
        "level": level,
        "level_label": _EDUCATION_LABEL.get(level, level),
        "group": group,
        "group_label": _GROUP_LABEL.get(group, group),
        "age": age,
        "gender": _GENDER_LABEL[_gender_index(profile)],
        "median": median,
        "brutto": brutto,
        "rounded": rounded,
        "step": step,
        "region": region,
        "basis": basis,
    }


def annual_expectation(
    profile: dict[str, Any],
    title: str = "",
    description: str = "",
    *,
    today: date | None = None,
    canton: str = "",
    asks: bool | None = None,
) -> int | None:
    """Jahreslohn inkl. 13. Monatslohn, aufgerundet - oder ``None``.

    Die Anzeige muss nach dem Lohn fragen. Der Betrag kommt nie aus dem
    Inserat, sondern aus dem Median der BFS-Löhne; eine Zahl im Text kann
    eine PLZ oder eine Telefonnummer sein. ``canton`` ist der Kanton der
    Stelle und wählt die Grossregion. ``asks`` ist der Befund der KI oder der
    Spalte «G»; ohne Angabe entscheidet die Wortprüfung.
    """
    if asks is None:
        asks = asks_for_salary(description)
    if not asks:
        return None
    offer = salary_offer(profile, title, description, today=today, canton=canton)
    return int(offer["rounded"])


def format_chf(amount: int) -> str:
    """«80000» wird zu «80'000»."""
    return f"{int(amount):,}".replace(",", "'")


# Namen für die Vorschau.
_EDUCATION_LABEL = {
    "uni": "Universität/ETH",
    "fh": "Fachhochschule/PH",
    "fachausweis": "eidg. Fachausweis",
    "lehrpatent": "Lehrpatent",
    "matur": "Maturität",
    "efz": "Berufsausbildung (EFZ/EBA)",
    "intern": "unternehmensinterne Ausbildung",
    "obligatorisch": "ohne Berufsausbildung",
}
_GROUP_LABEL = {
    "1": "Führungskräfte",
    "2": "akademische Berufe",
    "3": "Technik",
    "4": "Büro und Verwaltung",
    "5": "Dienstleistung und Verkauf",
    "6": "Land- und Forstwirtschaft",
    "7": "Handwerk",
    "8": "Anlagen und Maschinen",
    "9": "Hilfsarbeit",
}
_GENDER_LABEL: dict[int | None, str] = {0: "Frau", 1: "Mann", None: "Frau und Mann"}


def salary_sentence(
    profile: dict[str, Any],
    title: str = "",
    description: str = "",
    *,
    today: date | None = None,
    canton: str = "",
    asks: bool | None = None,
) -> str:
    """Satz für das Anschreiben; leer, wenn die Anzeige nicht fragt."""
    amount = annual_expectation(
        profile, title, description, today=today, canton=canton, asks=asks
    )
    if amount is None:
        return ""
    return (
        f"Meine Lohnvorstellung liegt bei CHF {format_chf(amount)} "
        "(Jahreslohn inklusive 13. Monatslohn)."
    )


def salary_basis(
    profile: dict[str, Any],
    title: str = "",
    description: str = "",
    *,
    today: date | None = None,
    canton: str = "",
    asks: bool | None = None,
) -> str:
    """Worauf die Lohnvorstellung beruht - eine Zeile für die Vorschau.

    Nennt das Ausbildungsniveau, den Median mit Geschlecht, das Altersband,
    den Rechenweg und den gerundeten Betrag. Leer, wenn die Anzeige nicht
    nach dem Lohn fragt.
    """
    if asks is None:
        asks = asks_for_salary(description)
    if not asks:
        return ""
    step = rounding_step(profile)
    # Der Betrag kommt nie aus dem Inserat: Eine Zahl dort kann eine PLZ sein.
    level = education_level(profile.get("ausbildung"))
    group = "" if level else occupational_group(title, description)
    age = age_on(profile.get("geburtsdatum"), today)
    region = region_of(canton)
    median = _median_monthly(profile, group, age, level, canton)
    index = _gender_index(profile)
    source = (
        f"Ausbildung {_EDUCATION_LABEL.get(level, level)}"
        if level
        else f"Berufsgruppe {_GROUP_LABEL.get(group, group)}"
    )
    if region:
        source += f", Region {REGION_LABEL[region]}"
    if age is not None and 40 <= age <= 49:
        band = "Altersband 40–49"
    elif age is not None and 50 <= age <= 64:
        band = "Altersband 50–64"
    else:
        band = "kein Altersband (Alter ohne Einfluss)"
    brutto = median * 13
    rounded = round_up(brutto, step)
    return (
        f"{source}, Median CHF {format_chf(median)} im Monat "
        f"({_GENDER_LABEL[index]}), {band}, x 13 = CHF {format_chf(brutto)}, "
        f"Jahreslohn aufgerundet auf CHF {format_chf(rounded)}, "
        f"Monatslohn CHF {format_chf(int(round(rounded / 13)))}."
    )


def salary_calculation(
    profile: dict[str, Any],
    title: str = "",
    description: str = "",
    *,
    today: date | None = None,
    canton: str = "",
) -> list[tuple[str, str]]:
    """Aufstellung der Lohnvorstellung: je Zeile eine Angabe mit Wert.

    Medianlohn, Aufrundung, Jahreslohn inklusive 13. Monatslohn und der
    Monatslohn daraus. Die Rechnung steht immer zur Verfügung, auch wenn die
    Anzeige keine Gehaltsvorstellung verlangt.
    """
    step = rounding_step(profile)
    # Der Betrag kommt nie aus dem Inserat: Eine Zahl dort kann eine PLZ sein.
    level = education_level(profile.get("ausbildung"))
    group = "" if level else occupational_group(title, description)
    median_value = _median_monthly(
        profile,
        group,
        age_on(profile.get("geburtsdatum"), today),
        level,
        canton,
    )
    source = (
        f"Ausbildung {_EDUCATION_LABEL.get(level, level)}"
        if level
        else f"Berufsgruppe {_GROUP_LABEL.get(group, group)}"
    )
    region = region_of(canton)
    if region:
        source += f", Region {REGION_LABEL[region]}"
    median = (
        f"CHF {format_chf(median_value)} im Monat ({source}, "
        f"{_GENDER_LABEL[_gender_index(profile)]})"
    )
    # 13 Monatslöhne: der Jahreslohn enthält den 13. Monatslohn.
    brutto = median_value * 13
    rounded = round_up(brutto, step)
    return [
        ("Medianlohn", median),
        (
            "Aufrundung",
            f"+CHF {format_chf(rounded - brutto)} auf CHF {format_chf(rounded)} "
            f"(Schritte von CHF {format_chf(step)})",
        ),
        ("Jahreslohn inkl. 13. Monatslohn", f"CHF {format_chf(rounded)}"),
        (
            "Monatslohn (Jahreslohn : 13)",
            f"CHF {format_chf(int(round(rounded / 13)))}",
        ),
    ]


def salary_sources(
    profile: dict[str, Any],
    title: str = "",
    description: str = "",
    *,
    today: date | None = None,
    canton: str = "",
) -> list[tuple[str, str]]:
    """Woher der Median kommt: die Angaben aus dem Profil und der Stelle.

    Je Zeile eine Angabe mit Wert. So ist sichtbar, welches Profilfeld den
    Betrag bestimmt - und warum zwei Stellen denselben Median ergeben können.
    Dazu der Median allein nach Berufsgruppe der Stelle, als Vergleich.
    """
    level = education_level(profile.get("ausbildung"))
    education_text = str(profile.get("ausbildung") or "").strip()
    group = occupational_group(title, description)
    age = age_on(profile.get("geburtsdatum"), today)
    region = region_of(canton)
    index = _gender_index(profile)
    rows: list[tuple[str, str]] = [
        (
            "Grundlage",
            "BFS-Lohnstrukturerhebung 2022, Median des Bruttomonatslohns",
        ),
        (
            "Profil: Ausbildung",
            (
                f"«{education_text}» → {_EDUCATION_LABEL.get(level, level)}"
                if level
                else "keine Angabe – es zählt die Berufsgruppe der Stelle"
            ),
        ),
        (
            "Profil: Geschlecht",
            (
                _GENDER_LABEL[index]
                if index is not None
                else "keine Angabe – Mittel von Frau und Mann"
            ),
        ),
        (
            "Profil: Geburtsdatum",
            (
                f"{str(profile.get('geburtsdatum') or '').strip()} "
                f"({age} Jahre), Altersband "
                f"{'40–49' if 40 <= age <= 49 else '50–64' if 50 <= age <= 64 else 'keines'}"
                if age is not None
                else "keine Angabe – kein Altersband"
            ),
        ),
        (
            "Kanton der Stelle",
            (
                f"{canton.upper()} → Region {REGION_LABEL[region]}"
                if region
                else "nicht gesetzt – Median der ganzen Schweiz"
            ),
        ),
        (
            "Berufsgruppe der Stelle",
            (
                f"{_GROUP_LABEL.get(group, group)}"
                + (
                    " – zählt nicht, weil die Ausbildung im Profil steht"
                    if level
                    else " – zählt für den Median"
                )
            ),
        ),
    ]
    # Derselbe Lohn allein nach Berufsgruppe: damit ist sichtbar, wie stark
    # zwei Stellen sich unterscheiden, wenn die Ausbildung nicht zählt.
    compare = _median_monthly(profile, group, age, "", canton)
    rows.append(
        (
            "Vergleich: nur Berufsgruppe",
            f"CHF {format_chf(compare)} im Monat, "
            f"CHF {format_chf(compare * 13)} im Jahr",
        )
    )
    return rows


def _offer_rows(offer: dict[str, Any]) -> list[tuple[str, str]]:
    """Die Rechnung einer Lohnvorstellung: je Zeile eine Angabe mit Wert."""
    rounded = int(offer["rounded"])
    brutto = int(offer["brutto"])
    step = int(offer["step"])
    return [
        ("Median im Monat", f"CHF {format_chf(int(offer['median']))}"),
        ("Grundlage", f"{offer['basis']}, {offer['gender']}"),
        ("x 13 Monate", f"CHF {format_chf(brutto)}"),
        (
            "Aufrundung",
            f"+CHF {format_chf(rounded - brutto)} auf CHF {format_chf(rounded)} "
            f"(Schritte von CHF {format_chf(step)})",
        ),
        ("Jahreslohn inkl. 13. Monatslohn", f"CHF {format_chf(rounded)}"),
        ("Monatslohn (Jahreslohn : 13)", f"CHF {format_chf(int(round(rounded / 13)))}"),
    ]


def salary_options(
    profile: dict[str, Any],
    title: str = "",
    description: str = "",
    *,
    today: date | None = None,
    canton: str = "",
) -> list[dict[str, Any]]:
    """Was Sie fordern können: mit Ihrer Ausbildung und mit der der Stelle.

    Die erste Karte gilt für das Profil. Die zweite zeigt, was dieselbe Stelle
    ergäbe, wenn Sie die Ausbildung hätten, die die Anzeige verlangt. Sie fehlt,
    wenn die Anzeige keine Stufe nennt oder die Stufe schon die eigene ist.
    """
    own = education_level(profile.get("ausbildung"))
    asked = job_education_level(title, description)
    education_text = str(profile.get("ausbildung") or "").strip()

    def card(label: str, caption: str, level: str) -> dict[str, Any]:
        offer = salary_offer(
            profile, title, description, level=level, today=today, canton=canton
        )
        return {
            "label": label,
            "caption": caption,
            "amount": f"CHF {format_chf(int(offer['rounded']))}",
            "rows": _offer_rows(offer),
        }

    options = [
        card(
            "Mit Ihrer Ausbildung",
            (
                f"Ihr Profil: «{education_text}» – "
                f"{_EDUCATION_LABEL.get(own, own)}"
                if own
                else "Ihr Profil nennt keine Ausbildung – es zählt die "
                "Berufsgruppe der Stelle"
            ),
            own,
        )
    ]
    if asked and asked != own:
        options.append(
            card(
                "Mit der Ausbildung der Stelle",
                f"Die Anzeige verlangt: {_EDUCATION_LABEL.get(asked, asked)}",
                asked,
            )
        )
    return options


def salary_details(
    profile: dict[str, Any],
    *,
    today: date | None = None,
    canton: str = "",
) -> list[tuple[str, str]]:
    """Die Angaben, die den Betrag bestimmen: Geschlecht, Alter, Aufrundung."""
    index = _gender_index(profile)
    birth = str(profile.get("geburtsdatum") or "").strip()
    age = age_on(birth, today)
    step = rounding_step(profile)
    region = region_of(canton)
    if age is None:
        birth_text = (
            f"«{birth}» – kein gültiges Datum, kein Altersband"
            if birth
            else "keine Angabe – kein Altersband"
        )
    else:
        band = "40–49" if 40 <= age <= 49 else "50–64" if 50 <= age <= 64 else "keines"
        birth_text = f"{birth} ({age} Jahre), Altersband {band}"
    return [
        (
            "Geschlecht",
            (
                _GENDER_LABEL[index]
                if index is not None
                else "keine Angabe – Mittel von Frau und Mann"
            ),
        ),
        ("Geburtsdatum", birth_text),
        (
            "Aufrundung",
            f"auf CHF {format_chf(step)} – Einstellungen > Persönlich > "
            "«Gehalt (aufrunden auf)»",
        ),
        (
            "Kanton der Stelle",
            (
                f"{canton.upper()} – Region {REGION_LABEL[region]}"
                if region
                else "nicht gesetzt – Median der ganzen Schweiz"
            ),
        ),
    ]


def mentions_salary(text: str | None) -> bool:
    """Nennt der Text schon eine Lohnvorstellung oder einen Betrag?"""
    return bool(_SALARY_IN_LETTER.search(str(text or "")))


def add_salary_line(letter: str, sentence: str) -> str:
    """Den Satz vor der Grussformel einsetzen.

    Steht im Brief schon eine Lohnvorstellung (etwa weil die KI sie
    geschrieben hat), bleibt der Brief unverändert - sonst stünde der Lohn
    zweimal drin.
    """
    text = str(letter or "")
    if not sentence or sentence in text:
        return text
    if mentions_salary(text):
        return text
    match = _SIGN_OFF.search(text)
    if match is None:
        return f"{text.rstrip()}\n\n{sentence}"
    head = text[: match.start()].rstrip()
    tail = text[match.start():]
    return f"{head}\n\n{sentence}\n\n{tail}"
