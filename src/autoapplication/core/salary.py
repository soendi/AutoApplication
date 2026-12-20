"""Lohnvorstellung aus den Medianlöhnen des BFS.

Grundlage ist die Lohnstrukturerhebung (LSE) 2024 des Bundesamts für
Statistik: Median des standardisierten Bruttomonatslohns je Hauptgruppe
(CH-ISCO-19) und Geschlecht (STAT-TAB px-x-0304010000_205), je Ausbildungs-
niveau und Grossregion (STAT-TAB px-x-0304010000_202) sowie je Altersband
(Tabelle T9_b). Der Monatslohn enthält 1/12 des 13. Monatslohns.

Der Betrag kommt nie aus dem Inserat: Zahlen dort sind oft eine PLZ oder eine
Telefonnummer. Grundlage sind zwei belegte Mediane: Berufsgruppe und
Ausbildungsniveau. Es gilt der tiefere. Eine höhere Ausbildung hebt den Betrag
nie über die Stelle; bei Führungskräften zählt die Stelle, nicht der Abschluss.
Der Median mal 13 ergibt den Jahreslohn mit 13 Monatslöhnen;
er wird auf die Schrittweite aus den Einstellungen aufgerundet. Steht dort
kein Wert, bleibt er genau. Der Jahreslohn durch 13 ist der Monatslohn. Mit
Aufrundung liegt er leicht über dem Median.

Alle Tabellen stammen aus der Lohnstrukturerhebung 2024; das Lohnfenster nennt
dieses Jahr als Datengrundlage und die Quelle jeder Tabelle (`DATA_SOURCES`).
Die Mediane gelten für ein Pensum von 100 %. Bei einer Teilzeitstelle nennt das
Fenster zusätzlich den Lohn bei ihrem Pensum; der Satz im Anschreiben gilt
weiter für 100 %.
"""

from __future__ import annotations

import csv
import functools
import json
import logging
import re
from datetime import date
from pathlib import Path
from typing import Any

from .config import DEFAULTS
from .text import CANTONS, strip_html

log = logging.getLogger(__name__)

# Median des Bruttomonatslohns 2024 je Hauptgruppe, (Frauen, Männer, Total).
# Der Totalwert gilt für «Frau und Mann»: Das BFS rechnet ihn über alle
# Beschäftigten der Gruppe, das Mittel der beiden Spalten weicht davon ab,
# weil die Gruppen ungleich besetzt sind.
# Quelle: BFS, LSE 2024, Tabelle px-x-0304010000_205 «Monatlicher Bruttolohn
# nach Grossregion, Berufsgruppe, Alter und Geschlecht», Schweiz, alle
# Altersgruppen, Stand 29.04.2026. Die Zeilen «12», «14», «33» und «91» sind
# Untergruppen aus Tabelle T17, Stand 24.02.2026: dort liegen Kader im
# kaufmännischen Bereich, Kader im Handel, kaufmännische Fachkräfte und
# Reinigung tiefer als ihre Hauptgruppe.
MEDIAN_MONTHLY: dict[str, tuple[int, int, int]] = {
    "1": (9088, 10787, 10208),  # Führungskräfte
    "12": (9211, 11237, 10375),  # Führungskräfte im kaufmännischen Bereich
    "13": (9316, 9711, 9594),  # Führungskräfte in Produktion und spezialisierten Dienstleistungen
    "14": (6048, 7167, 6723),  # Kader im Handel und Gastgewerbe
    "2": (8492, 9652, 9027),  # akademische Berufe
    "22": (7821, 8685, 8000),  # Gesundheitsberufe
    "24": (8627, 10375, 9509),  # Betriebswirte und vergleichbare Spezialisten
    "3": (6927, 7964, 7523),  # Technik und gleichrangige Berufe
    "31": (6912, 7592, 7507),  # technische Fachkräfte
    "32": (6133, 6807, 6203),  # Assistenzberufe im Gesundheitswesen
    "33": (7408, 8719, 7900),  # kaufmännische Fachkräfte
    "34": (7051, 7124, 7078),  # soziale und juristische Fachkräfte
    "4": (6400, 6319, 6370),  # Büro und Verwaltung
    "5": (4984, 5439, 5136),  # Dienstleistung und Verkauf
    "51": (4745, 5159, 4927),  # Berufe im Bereich personenbezogener Dienstleistungen
    "52": (4859, 5503, 4970),  # Verkaufskräfte
    "53": (5592, 5835, 5629),  # Betreuungsberufe
    "6": (5158, 5725, 5670),  # Land- und Forstwirtschaft
    "7": (5333, 6273, 6190),  # Handwerk und verwandte Berufe
    "8": (5091, 6055, 5897),  # Anlagen- und Maschinenbedienung
    "9": (4591, 5498, 5120),  # Hilfsarbeit
    "91": (4460, 4798, 4549),  # Reinigung
}
# Gruppen der Führungskräfte. Bei ihnen zählt die Stelle, nicht der
# Abschluss: Der Median der Ausbildung senkt ihren Betrag nicht.
_LEADERSHIP_GROUPS = frozenset({"1", "11", "12", "13", "14"})
# Median je Ausbildungsniveau (LSE 2024, Berufliche Stellung total), in CHF.
# Quelle: BFS, LSE 2024, Tabelle px-x-0304010000_202 «Monatlicher Bruttolohn
# nach Grossregion, Ausbildung, beruflicher Stellung und Geschlecht»,
# Schweiz, Stand 29.04.2026.
EDUCATION_MEDIAN: dict[str, tuple[int, int]] = {
    "uni": (9581, 11284),  # Universität, ETH
    "fh": (8513, 10102),  # Fachhochschule, Pädagogische Hochschule
    "fachausweis": (7939, 9068),  # höhere Berufsausbildung mit eidg. Fachausweis
    "lehrpatent": (8773, 8346),  # Lehrpatent
    "matur": (6400, 6822),  # gymnasiale oder berufliche Maturität
    "efz": (6015, 6624),  # abgeschlossene Berufsausbildung (EFZ, EBA)
    "intern": (5018, 5849),  # unternehmensinterne Ausbildung
    "obligatorisch": (4811, 5541),  # ohne abgeschlossene Berufsausbildung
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
# Median je Grossregion und Ausbildungsniveau (LSE 2024), in CHF.
# Quelle: BFS, LSE 2024, Tabelle px-x-0304010000_202 «Monatlicher Bruttolohn
# nach Grossregion, Ausbildung, beruflicher Stellung und Geschlecht»,
# Berufliche Stellung total, Stand 29.04.2026.
REGION_MEDIAN: dict[str, dict[str, tuple[int, int]]] = {
    # Région lémanique: GE, VD, VS
    "1": {
        "total": (6902, 7052), "uni": (9666, 11078), "fh": (8113, 9126),
        "fachausweis": (7976, 8906), "lehrpatent": (6698, 7406),
        "matur": (6750, 6808), "efz": (6133, 6461), "intern": (5037, 5795),
        "obligatorisch": (4835, 5471),
    },
    # Espace Mittelland: BE, FR, SO, NE, JU
    "2": {
        "total": (6548, 7257), "uni": (9529, 11049), "fh": (8014, 10102),
        "fachausweis": (7779, 8953), "lehrpatent": (9457, 8870),
        "matur": (6461, 7002), "efz": (5973, 6675), "intern": (5123, 6000),
        "obligatorisch": (4924, 5526),
    },
    # Nordwestschweiz: BS, BL, AG
    "3": {
        "total": (6848, 7391), "uni": (9817, 11355), "fh": (9166, 10555),
        "fachausweis": (7849, 9231), "lehrpatent": (9726, 9411),
        "matur": (6831, 7317), "efz": (6159, 6723), "intern": (4974, 5874),
        "obligatorisch": (4819, 5608),
    },
    # Zürich: ZH
    "4": {
        "total": (6968, 7936), "uni": (9800, 11814), "fh": (9313, 10976),
        "fachausweis": (8340, 9627), "lehrpatent": (9145, 8107),
        "matur": (6433, 7252), "efz": (6218, 6867), "intern": (5390, 6107),
        "obligatorisch": (4855, 5627),
    },
    # Ostschweiz: SG, TG, AR, AI, GL, GR, SH
    "5": {
        "total": (6138, 6895), "uni": (9138, 11021), "fh": (8481, 9846),
        "fachausweis": (7741, 8852), "lehrpatent": (9051, 9490),
        "matur": (6235, 6803), "efz": (5715, 6437), "intern": (4815, 5797),
        "obligatorisch": (4720, 5545),
    },
    # Zentralschweiz: LU, UR, SZ, OW, NW, ZG
    "6": {
        "total": (6664, 7398), "uni": (10500, 12389), "fh": (8330, 10352),
        "fachausweis": (7920, 8989), "lehrpatent": (7960, 8515),
        "matur": (6180, 7105), "efz": (5967, 6652), "intern": (5056, 6112),
        "obligatorisch": (4853, 5670),
    },
    # Ticino: TI
    "7": {
        "total": (5411, 5872), "uni": (7111, 8321), "fh": (7011, 7849),
        "fachausweis": (6755, 6705), "lehrpatent": (7690, 6647),
        "matur": (5025, 5291), "efz": (5416, 5831), "intern": (4020, 5061),
        "obligatorisch": (4088, 4805),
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
# Quelle: BFS, LSE 2024, Tabelle px-x-0304010000_202 (Schweiz, Ausbildung -
# Total, berufliche Stellung total); dieselben Werte stehen in T9_b.
OVERALL = (6666, 7276)
# Erhebungsjahr der Tabellen oben und unten. Das Lohnfenster nennt es.
DATA_YEAR = 2024
DATA_LABEL = f"BFS-Lohnstrukturerhebung {DATA_YEAR}"
# Quellenangabe je Tabelle: Name, Quelle und Stand.
DATA_SOURCES: tuple[tuple[str, str], ...] = (
    (
        "Quelle Berufsgruppe",
        "BFS, LSE 2024, Tabelle px-x-0304010000_205 «Monatlicher Bruttolohn "
        "nach Grossregion, Berufsgruppe, Alter und Geschlecht», Stand "
        "29.04.2026",
    ),
    (
        "Quelle Ausbildung und Region",
        "BFS, LSE 2024, Tabelle px-x-0304010000_202 «Monatlicher Bruttolohn "
        "nach Grossregion, Ausbildung, beruflicher Stellung und Geschlecht», "
        "Stand 29.04.2026",
    ),
    (
        "Quelle Altersband",
        "BFS, LSE 2024, Tabelle T9_b «Monatlicher Bruttolohn (Zentralwert und "
        "Quartilbereich) nach Lebensalter, beruflicher Stellung und "
        "Geschlecht», Stand 25.11.2025",
    ),
    (
        "Quelle Untergruppe",
        "BFS, LSE 2024, Tabelle T17 «Monatlicher Bruttolohn nach "
        "Berufsgruppen, Lebensalter und Geschlecht» – Kader, kaufmännische "
        "Fachkräfte, Gesundheitsberufe, Assistenzberufe im Gesundheitswesen, "
        "soziale und juristische Fachkräfte, Betreuungsberufe, Reinigung; "
        "Stand 24.02.2026",
    ),
)
# Median je Altersband, im Verhältnis zum Gesamtmedian (T9_b).
# Quelle: BFS, LSE 2024, Tabelle T9_b, Total (privater und öffentlicher
# Sektor), Stand 25.11.2025.
AGE_MEDIAN = {
    "unter 20": (4667, 4791),
    "20-29": (5575, 5654),
    "30-39": (6942, 7132),
    "40-49": (7168, 7943),
    "50-64": (7147, 8355),
    "über 64": (6357, 7651),
}
# Schreibweise der Bänder im Fenster.
AGE_LABEL = {
    "unter 20": "unter 20",
    "20-29": "20–29",
    "30-39": "30–39",
    "40-49": "40–49",
    "50-64": "50–64",
    "über 64": "über 64",
}
# Schrittweite der Aufrundung aus der Einstellung «Gehalt (aufrunden auf)».
# So gibt es nur eine Zahl und nicht zwei. Steht dort kein Wert, ist die
# Schrittweite 0: Dann wird nicht aufgerundet.
ROUNDING = int(
    re.sub(r"\D", "", str(DEFAULTS["profile"].get("gehalt_rundung") or ""))
    or 0
)

# Wörter, mit denen eine Anzeige nach dem Lohn FRAGT. Ein blosser Lohn,
# «Entschädigung» oder «Vergütung» ist keine Frage: solche Zeilen gaben
# früher ein falsches «G». Deshalb zählen nur Vorstellungs-Wörter
# («Gehaltsvorstellung», «Lohnangabe») und eine Aufforderung mit Verb
# («Bitte den Lohn angeben»).
_ASK = re.compile(
    # «Gehaltsvorstellung», «Lohnangabe», «Gehaltswünsche», «Gehaltswuensche».
    r"\b(?:gehalts?|lohns?|sal(?:ä|ae)rs?|salairs?)[\s\-]*"
    r"(?:vorstellung|angabe|wunsch|wuensch|wünsch|erwartung)\w*"
    # Umgekehrte Reihenfolge: «Angabe des Lohns».
    r"|\b(?:angabe|vorstellung|wunsch|wuensch|wünsch)\w*\b"
    r"[^.!?\n]{0,30}?"
    r"\b(?:gehalts?|lohns?|sal(?:ä|ae)rs?)\w*\b"
    # Zusammengesetzt andersherum: «Wunschgehalt», «Wunschlohn».
    r"|\b(?:wunsch|wuensch|wünsch)(?:gehalt|lohn|sal(?:ä|ae)r)\w*"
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
# Ein ausdrückliches Verlangen: ein Vorstellungs-Wort wie
# «Gehaltsvorstellung» und daneben eine Aufforderung («bitte», «angeben»,
# «erwarten»). Das gibt das «G» auch dann, wenn der gespeicherte KI-Befund
# «nein» sagt: Der Befund kann falsch sein, etwa wenn die KI das Inserat
# unvollständig gelesen hat. Eine blosse Nennung («Gehaltsvorstellung:
# CHF 90'000», «Ihre Gehaltsvorstellung besprechen wir im Gespräch») zählt
# nicht.
_REQUEST_WORD = re.compile(
    r"\b(?:gehalts?|lohns?|sal(?:ä|ae)rs?|salairs?)[\s\-]*"
    r"(?:vorstellung|angabe|wunsch|wuensch|wünsch|erwartung)\w*"
    r"|\b(?:wunsch|wuensch|wünsch)(?:gehalt|lohn|sal(?:ä|ae)r)\w*",
    re.IGNORECASE,
)
_REQUEST_VERB = re.compile(
    r"\b(?:bitte|nennen|nenne|nennt|angeben|gib|geben|gebt|mitteilen|"
    r"mitteile|erwarten|erwartet|erbeten|erforderlich|erwünscht|"
    r"erwuenscht|gewünscht|gewuenscht|gefragt)\b",
    re.IGNORECASE,
)


def salary_requested(text: str | None) -> bool:
    """Verlangt der Text ausdrücklich eine Gehaltsvorstellung?

    Strenger als `asks_for_salary`: Das Vorstellungs-Wort braucht daneben
    eine Aufforderung im selben Satz. So zählt «Bitte mit
    Gehaltsvorstellung angeben» als Verlangen, die blosse Nennung des Wortes
    nicht.
    """
    plain = plain_ad_text(text)
    for part in re.split(r"(?<=[.!?])\s+|\n+", plain):
        if _REQUEST_WORD.search(part) and _REQUEST_VERB.search(part):
            return True
    return False


# Berufsgruppen: Stichworte in der Reihenfolge der Hauptgruppen.
# Leiter einer ganzen Produktion oder eines Betriebs: Kader in Produktion
# und Technik (13).
_PLANT_WORDS = (
    "produktionsleit", "fertigungsleit", "betriebsleit", "werkleit",
)
# Leiter einer Gruppe: Ein Team- oder Schichtleiter zählt wie die technischen
# Fachkräfte (31), die er führt. Im Handel und Gastgewerbe gilt Kader im
# Handel (14). Die BFS-Zahl für Kader in Produktion (13) ist der Median der
# Produktionsleiter und liegt für Teamleiter zu hoch.
# Kiosk: Die Berufsliste des SGB führt «Kioskleiter», «Kioskverkäufer» und
# «Detailhandelsangestellter, Kiosk» in Gruppe 52. «Kioskleiter» galt über
# «leiter» als Führungskraft (130 000), «Kioskverkäufer» über «verkäufer» als
# Dienstleistung (70 000).
_KIOSK_WORDS = ("kiosk",)
# Gastronomieberatung: Die Berufsliste des SGB führt «Gastronomieberater»
# (46106114) in Gruppe 24, den Betriebswirten und vergleichbaren akademischen
# Berufen. Über «berater» galt der Titel als Dienstleistung (5, 70 000).
_GASTRONOMY_ADVISOR_WORDS = ("gastronomieberat",)
# Personal ohne Leitung in Kantine, Restaurant und Gastronomie: Die Liste
# führt «Kantinenangestellter» und «Restaurantangestellter» in 51, dazu
# «Gastronomiekoch», «Gastronomiefachmann» und «Catering Assistent» (51),
# «Bartender», «Barkeeper» und «Barista» (51) sowie «Kantinengehilfe» und
# «Cafeteriagehilfe» (91). Ohne diese Regel galten sie als Technik (100 000),
# weil kein Wort der Liste traf – «Kantinenangestellte» etwa traf nichts.
_SERVICE_FIELD_WORDS = (
    "kantine", "cafeteria", "buvette", "restauration", "restaurant",
    "gastronomie", "catering",
)
_SERVICE_STAFF_WORDS = (
    "angestellte", "mitarbeiter", "assistent", "koch", "köchin", "kellner",
    "bedienung", "buffetier", "gastronomiefach",
)
_SERVICE_HELPER_WORDS = ("gehilfe", "hilfe")
_SERVICE_BAR_WORDS = (
    "bartender", "barkeeper", "barmann", "barmaid", "barmitarbeiter",
    "barista", "sommelier",
)
# «Leiter» und «Chef» zeigen eine Leitung an.
_LEAD_WORDS = ("leit", "chef")
# Eine Team-, Schicht- oder Gruppenleitung führt nur einen Teil eines
# Fachbereichs. Sie bleibt bei den Fachkräften (31), auch in der Technik:
# «Teamleiter Technik» ist kein «Technischer Leiter».
_TEAM_LEAD_WORDS = (
    "teamleit", "schichtleit", "gruppenleit", "teamchef", "schichtchef",
    "gruppenchef",
)
# Leitung nach Fachbereich: eine Tabelle für Küche, Gastronomie und die
# Fachbereiche. Grundlage ist die Berufsliste des SGB (Lohnrechner): Sie führt
# für jede dieser Stellen eine eigene Zeile, darum entscheiden die Fachwörter
# mit. «Leiter Kantine» ist dieselbe Stelle wie «Kantinenleiter».
# Die Stufe «early» gilt vor der Hauptgruppe 13, die Stufe «late» erst nach
# den Team- und Schichtleitern: «Teamleiter Verkauf» bleibt Kader im Handel
# (14) und wird nicht Verkaufsleiter (12).
# (Gruppe, zusammengesetzte Wörter, Fachwörter, Leitungs-Wörter, Stufe)
_LEAD_RULES: tuple[
    tuple[str, tuple[str, ...], tuple[str, ...], tuple[str, ...], str], ...
] = (
    # 34 Küche: «Küchenchef», «Küchenchef/Produktionsleiter» und «Chefkoch».
    # Über «küche» galt «Küchenchef» als Technik (100 000), «Chefkoch» über
    # «chef» als Dienstleistung (70 000).
    (
        "34",
        ("küchenchef", "kuechenchef", "chefkoch", "chefköch"),
        (),
        (),
        "early",
    ),
    # 14 Gastronomie: Kantinenleiter, Cafeterialeiter, Buvetteleiter,
    # Restaurationsleiter, Restaurantchef, Restaurantdirektor, Hotelchef,
    # Hotelmanager, Hoteldirektor, Hotelführer, Bankettmanager,
    # Partyserviceleiter, Imbissstandleiter, Gastro-Betriebsleiter, «Leiter /
    # Leiterin Gemeinschaftsgastronomie» und Restaurantleiter. «Leiter
    # Kantine» ist die getrennte Form von «Kantinenleiter». «Hotel» und
    # «Gastro» decken auch «Hotellerie» und «Gastronomieleiter».
    # «Leiter Verpflegung» führt die Verpflegung eines Betriebs: Die
    # Berufsliste des SGB nennt dafür «Betriebsleiter / Betriebsleiterin der
    # Gemeinschaftsverpflegung» (39101071) in Gruppe 14. «Verpflegung» ist die
    # getrennte Form von «Verpflegungsleiter». Ohne diese
    # Regel galten «Kantinenleiter» und «Hotelchef» als Führungskraft (1) oder
    # Dienstleistung (5), «Hoteldirektor» und «Gastro-Betriebsleiter» als
    # Produktion (13). Fachwörter zählen nur als eigenes Wort: «Leiter
    # Kantine» ist «Kantinenleiter», aber «Antiquitätenrestaurateur» ist ein
    # Handwerk (73).
    (
        "14",
        (
            "kantinen", "cafeterialeit", "buvetteleit", "restaurationsleit",
            "restaurantleit", "restaurantchef", "restaurantdirekt", "hotel",
            "bankettmanager", "partyserviceleit", "imbissstandleit", "gastro",
            "gemeinschaftsgastronomie", "gemeinschaftsverpflegung",
            "verpflegungsleit",
        ),
        (
            "kantine", "cafeteria", "buvette", "restauration", "restaurant",
            "personalrestaurant", "hotel", "hotellerie", "partyservice",
            "imbissstand", "restaurateur", "verpflegung",
        ),
        (
            "leit", "chef", "direktor", "manager", "gerant", "pächter",
            "unternehmer", "restaurateur",
        ),
        "early",
    ),
    # 14 Restaurantleiter, Personalrestaurantleiter: «Leiter
    # Personalrestaurant» ist die getrennte Form davon. Ohne eigene Zeile
    # träfe «personal» das Fachwort für Personalleiter und gäbe Gruppe 12.
    (
        "14",
        ("personalrestaurantleit", "restaurantleit"),
        ("personalrestaurant", "restaurant"),
        _LEAD_WORDS,
        "late",
    ),
    # 12: Verkaufsleiter, Verkaufschef, Marketingleiter, Personalleiter,
    # Personalchef, Administrationsleiter.
    (
        "12",
        (
            "verkaufsleit", "verkaufschef", "marketingleit",
            "personalleit", "personalchef", "administrationsleit",
        ),
        ("verkauf", "marketing", "personal", "administration"),
        _LEAD_WORDS,
        "late",
    ),
    # 13: Einkaufsleiter, Logistikleiter, Produktionschef. Die Berufsliste des
    # SGB führt «Bereichsleiter / Bereichsleiterin Logistik» (33206027),
    # «Logistikleiter / Logistikleiterin» (51103267) und «Leiter / Leiterin
    # Materialdisposition» (33105100) in Gruppe 13.
    (
        "13",
        ("einkaufsleit", "logistikleit", "produktionschef"),
        (
            "einkauf", "logistik", "produktion", "materialdisposition",
            # «Vertriebsleiter» (SGB 31107060) und «Distributionsleiter»
            # (SGB 31107030) stehen in der Berufsliste in Gruppe 13.
            "vertrieb", "distribution",
        ),
        _LEAD_WORDS,
        "late",
    ),
    # 31: Werkstatt-, Montage- und Instandhaltungsleiter.
    (
        "31",
        ("werkstattleit", "montageleit", "instandhaltungsleit"),
        ("werkstatt", "montage", "instandhaltung"),
        _LEAD_WORDS,
        "late",
    ),
    # 33: Kundendienstleiter.
    ("33", ("kundendienstleit",), ("kundendienst",), _LEAD_WORDS, "late"),
    # 13: Die Berufsliste des SGB führt «Leiter / Leiterin EDV» (33301038),
    # «Informatik-Leiter» (51103434), «Leiter / Leiterin Informatik und
    # Kommunikation» (51103432) und «IT Manager» (33301061) in Gruppe 13.
    # «Leiter IT» ist die getrennte Form davon.
    (
        "13",
        ("informatikleit", "informatikchef", "edvleit", "edvchef"),
        ("informatik", "edv", "it"),
        _LEAD_WORDS,
        "late",
    ),
    # 4: «Lagerchef» (46103004) steht in Gruppe 43 «Bürokräfte Finanz- u.
    # Rechnungswesen, Statistik und Materialwirtschaft», also in Büro und
    # Verwaltung (4). «Logistiker / Logistikerin, Lager» (51101926) steht
    # ebenfalls in 43. «Leiter Lager» ist die getrennte Form von «Lagerchef».
    # Die Zeilen der Gruppe 13 führen anderes: «Bereichsleiter Logistik»
    # (33206027) führt den ganzen Logistikbereich, «Leiter Materialdisposition»
    # (33105100) die Disposition. Darum bleibt «Leiter Logistik» Kader der
    # Produktion (13), «Leiter Lager» aber Büro und Verwaltung (4).
    ("4", ("lagerchef", "lagerleit"), ("lager",), _LEAD_WORDS, "late"),
    # 51: «Leiter / Leiterin Hauswirtschaft» (51101329) und
    # «Hauswirtschaftsleiter» (39201007) stehen bei den personenbezogenen
    # Dienstleistungen (51).
    (
        "51",
        ("hauswirtschaftsleit",),
        ("hauswirtschaft",),
        _LEAD_WORDS,
        "late",
    ),
    # 13: «Sicherheitschef» (51102122) und «Chef im Sicherheitsdienst»
    # (51101879) führen die Sicherheit, nicht die Firma.
    (
        "13",
        ("sicherheitschef", "sicherheitsleit"),
        ("sicherheit",),
        _LEAD_WORDS,
        "late",
    ),
    # 31: «Chef / Chefin Technischer Unterhalt» (29403036) steht bei den
    # ingenieurtechnischen Fachkräften (31), nicht bei den Führungskräften.
    (
        "31",
        ("unterhaltsleit", "unterhaltschef"),
        ("unterhalt",),
        _LEAD_WORDS,
        "late",
    ),
)
# Leiter einer Baustelle: technische Fachkräfte mit Führung. Der Median der
# Kader in Produktion (13) gilt für das Management des ganzen Betriebs; der
# Median des Handwerks (7) liegt bei den Facharbeitern. Beides passt nicht.
_SITE_WORDS = ("bauleit", "bauführ", "baufuehr")
# Einrichtungen der Kinderbetreuung: Kita, Hort, Tagesheim, Kinderkrippe.
_CHILD_CARE_WORDS = (
    "kita", "kinderhort", "hortleit", "hort leit", "tagesheim",
    "kinderkrippe", "kindertagesstätte", "kindertagesstaette",
    "kinderbetreuung",
)
_LEADER_WORDS = (
    "filialleit", "teamleit", "schichtleit", "gruppenleit", "marktleit",
    "restaurantleit", "stationsleit",
)
# Pflegedienstleitung: Die Berufsliste des SGB (Grundlage des Lohnrechners)
# führt «Pflegedienstleiter» als 22 211 und damit in den Gesundheitsberufen
# (22), nicht als Führungskraft (13). Obsan nennt denselben Code 22 211.
_NURSING_LEAD_WORDS = ("pflegedienstleit",)
# Heim- und Schulleitung: Die Berufsliste des SGB führt «Heimleiter»,
# «Altersheimleiter», «Wohnheimleiter», «Schulleiter» und «Rektor» in Gruppe
# 13 (CH-ISCO 1343/1344 für Heime, 1345 für Bildung). Ohne diese Wörter
# traf «leitung» kein Stichwort: «Heimleitung» galt als Technik (3, 100 000),
# «Pflegedienstleitung» als Dienstleistung (5, 70 000).
_HOME_LEAD_WORDS = ("heimleit",)
_SCHOOL_LEAD_WORDS = ("schulleit", "schuldirekt", "rektor")
# Spitexleitung: Die Berufsliste des SGB führt «Spitexleiter / Spitexleiterin»
# in Gruppe 13. Uber «leiter» galt der Titel bisher als Führungskraft der
# Gruppe 1 (140 000 Franken).
_SPITEX_WORDS = ("spitex",)
# Getrennte Wörter: «Leiterin Pflegedienst» ist dieselbe Stelle wie
# «Pflegedienstleiterin». Die Berufsliste des SGB führt sie als eigene Zeile in
# Gruppe 22. «Leiter Heim» und «Leiter Schule» sind «Heimleiter» und
# «Schulleiter», also Gruppe 13. Ohne diese Regel traf nur das Wort «leiter»
# zu und machte daraus eine Führungskraft der Gruppe 1.
_NURSING_SERVICE_WORDS = ("pflegedienst",)
_HOME_WORDS = ("heim",)
_SCHOOL_WORDS = ("schule",)
_MARKET_WORDS = (
    "verkauf", "vertrieb", "handel", "filial", "restaurant", "hotel", "gastro",
    "markt", "shop", "service",
)
# Assistenten der Geschäftsleitung führen nichts: Sie arbeiten in Büro und
# Verwaltung. Ohne diese Regel trifft «geschäftsleit» in ihrem Titel zu und
# macht aus 80 000 Franken 120 000.
_ASSIST_WORDS = ("assistenz", "assistent", "sekretär", "sekretaer")
# Pflegeassistenz ist ein Pflegeberuf, kein Büro. Das BFS führt sie mit den
# Pflegehelfern unter 53 210 «Pflegehelfer in Institutionen», das ist die
# Hauptgruppe 5; Obsan nennt dafür 5'439 Franken im Monat. «assistent» allein
# machte daraus Büro und Verwaltung (Gruppe 4, 80'000). Auch die
# Assistentin Gesundheit und Soziales (AGS) zählt zu dieser Stufe.
_CARE_WORDS = (
    "pflegeassistenz", "pflegeassistent", "pflegehilf", "pflegehelfer",
    "gesundheit und soziales",
)
# Einkauf und Beschaffung ohne Leitung: Die Berufsliste des SGB führt
# «Einkäufer» (31101004), «Einkaufskoordinator» (31101065) und
# «Beschaffungskoordinator» (31101065) in Gruppe 33. Das Stichwort «einkauf»
# allein fehlte: «Projekteinkäufer» fiel über «Stammdatenpflege» in die
# Dienstleistung (5, 70'000), «Operational Buyer» über «Versorgungssicherheit».
# «buyer» steht nur als «Lead Buyer» (13) in der Liste; der Titel entscheidet.
_PURCHASING_WORDS = (
    "einkauf", "einkäufer", "einkaeufer", "einkäuferin", "einkaeuferin",
    "beschaffung", "beschaffer", "beschafferin", "buyer", "purchaser",
    "purchasing", "procurement",
)
_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "1",
        (
            "geschäftsführ", "geschaeftsfuehr", "direktor", "direktorin",
            "kader", "betriebsleit", "abteilungsleit",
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
    # Untergruppe 22: Gesundheitsberufe (T17, 8'000 Franken im Monat).
    # «Pflegefachfrau» enthält «pflege» und galt darum als Dienstleistung
    # (5) – das sind 20 000 Franken zu wenig. «Pflege» allein bleibt
    # Dienstleistung, weil Pflegehilfe dort hingehört.
    ("22", ("pflegefach", "diplompflege", "dipl. pflege", "pflegeexpert")),
    # Untergruppe 32: Assistenzberufe im Gesundheitswesen. Die Fachfrau
    # Gesundheit (FaGe) trägt den ISCO-Code 32 210 und lag als Auffanggruppe 3
    # bei 90 000 Franken; T17 nennt für 32 6'203 Franken im Monat. Das BFS
    # nennt für das Personal Sek. II 5 900 Franken (Obsan, LSE 2024).
    (
        "32",
        (
            "fachfrau gesundheit", "fachmann gesundheit", "fage",
            "fachperson gesundheit",
        ),
    ),
    # Untergruppe 34: soziale und juristische Fachkräfte. Sozialpädagogen
    # zählten als Technik (3) und damit zu hoch; T17 nennt für 34 7 078 Franken
    # im Monat. Die Berufsliste des SGB führt sie unter 34.
    (
        "34",
        (
            "sozialpädagog", "soziopädagog", "sozialpaedagog",
            "soziopaedagog",
        ),
    ),
    # Untergruppe 53: Betreuungsberufe. Die Fachfrau Betreuung (FaBe) trägt
    # den ISCO-Code 53 222 und lag als Auffanggruppe 3 bei 100 000 Franken;
    # T17 nennt für 53 5 629 Franken im Monat.
    (
        "53",
        (
            "fachfrau betreuung", "fachmann betreuung",
            "fachperson betreuung", "betreuungsfach", "fabe",
        ),
    ),
    # Untergruppe 33: kaufmännische Fachkräfte. Steht vor «4», weil ein
    # «Sachbearbeiter» in den Lohnerhebungen über der Bürokraft liegt.
    ("33", ("sachbearbeit", "buchhalter", "buchhalterin")),
    (
        "4",
        (
            "kaufmann", "kauffrau", "sekretär", "sekretärin", "assistent",
            "assistentin", "empfang", "administration", "verwaltung",
            "call center", "callcenter", "backoffice", "personalwesen",
        ),
    ),
    # Untergruppe 91: Reinigung. Steht vor «5» und «9»: «Raumpflegerin»
    # enthält «pflege», und Reinigung liegt unter dem Median aller
    # Hilfsarbeiten.
    (
        "91",
        (
            "reinigung", "raumpfleg", "putz", "gebäudereinig",
            "hauswart", "abwart", "zimmermädchen",
        ),
    ),
    (
        "5",
        (
            "verkäufer", "verkäuferin", "verkauf", "vertrieb", "berater", "beraterin",
            "kassier", "koch", "köchin", "service", "restaurant", "hotel",
            "pflege", "betreuer", "betreuerin", "kundenberater", "rezeption",
            "sicherheit", "polizei", "coiff", "detaillist", "detailhandel",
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
            "installateur", "montage", "handwerk", "bauarbeiter", "metzger",
            "mechatroniker",
        ),
    ),
    (
        "8",
        (
            "maschinenführer", "maschinenfuehrer", "anlagenführer", "stapler",
            "lagerist", "magaziner", "lager", "logistik", "kommissionier",
            "chauffeur", "fahrer", "fahrerin", "produktionsmitarbeiter",
            "versand", "wareneingang", "warenausgang", "distribution", "kurier",
        ),
    ),
    # Untergruppe 9: Hilfsarbeit. Die Berufsliste des SGB führt «Betriebs-
    # arbeiter / Betriebsarbeiterin» (47101048), «Fabrikangestellter /
    # Fabrikangestellte» (47101122) und «Betriebsgehilfe / Betriebsgehilfin»
    # (47101037) in Gruppe 93 «Hilfskräfte im Bergbau, Bau, bei der Herstellung
    # von Waren u. im Transportwesen». Das ist die unterste Stufe der
    # Produktion. «Betriebsmitarbeiter» ist die geschlechtsneutrale Form davon.
    (
        "9",
        (
            "hilfsarbeit", "küchenhilfe", "packer", "aushilfe", "praktikant",
            "praktikum", "lernende", "lehrstelle", "schnupper",
            "betriebsmitarbeiter", "betriebsarbeiter", "betriebsgehilfe",
            "fabrikangestellte", "fabrikangestellter",
        ),
    ),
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


def salary_asked(
    sentence: str, verdict: str = "", text: str = ""
) -> bool:
    """Verlangt die Anzeige eine Gehaltsvorstellung?

    Ein ausdrückliches Verlangen im Anzeigetext (`text`, sonst `sentence`)
    gibt das «G» immer. Sonst entscheidet der KI-Befund: «ja» gibt das «G»,
    «nein» lässt es weg. Ohne Befund (keine KI, alter Eintrag) entscheidet
    der Satz der Wortprüfung.
    """
    if salary_requested(text or sentence):
        return True
    answer = str(verdict or "").strip().casefold()
    if answer == "ja":
        return True
    if answer == "nein":
        return False
    return bool(str(sentence or "").strip())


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


# Sätze mit einer Kontaktperson beschreiben nicht die Stelle. Ohne diese
# Regel machte «Kontakt: Herr Muster, Produktionsleiter» aus einem
# Maschinenführer einen Produktionsleiter und aus 70 000 Franken 120 000.
_CONTACT = re.compile(
    r"kontakt|ansprechpartner|ansprechperson|ansprechstelle|auskunft|"
    r"fragen an|bewerbung|telefon|tel\.|e-?mail|rapportier|unterstellt|"
    r"vorgesetzt|berichtet direkt|wenden sie sich",
    re.IGNORECASE,
)


def _role_text(text: str) -> str:
    """Anzeigentext ohne die Sätze mit einer Kontaktperson."""
    sentences = re.split(r"(?<=[.!?])\s+|\n+", str(text or ""))
    return " ".join(part for part in sentences if not _CONTACT.search(part))


def _is_own_word(haystack: str, word: str) -> bool:
    """Steht das Wort als eigenes Wort im Text? «Restaurant» in
    «Antiquitätenrestaurateur» steht nicht allein."""
    return bool(
        re.search(rf"(?<![a-zäöüß]){re.escape(word)}(?![a-zäöüß])", haystack)
    )


# Wörter, die in einer Beschreibung etwas anderes meinen: «Pflege der
# Stammdaten» ist keine Pflege, «Sicherheit und Ordnung» keine
# Sicherheitsstelle und ein «guter Service» keine Servicekraft. Im Titel
# zählen sie weiter.
_DESCRIPTION_IGNORED = frozenset({"pflege", "sicherheit", "service"})
# Andere Abteilungen in der Beschreibung: «arbeiten mit dem Verkauf
# zusammen» nennt Kollegen, nicht die Stelle. Die Wendung fällt vor der
# Suche weg; «Sie sind für den Verkauf zuständig» bleibt stehen.
_CROSS_REF = re.compile(
    r"\bmit\s+(?:dem|der|unserem|unserer|unseren)\s+"
    r"(?:lager|versand|verkauf|vertrieb|logistik|einkauf|produktion|"
    r"administration|verwaltung)"
    r"(?:\s+(?:und|sowie)\s+(?:dem|der|unserem|unserer|unseren)?\s*"
    r"(?:lager|versand|verkauf|vertrieb|logistik|einkauf|produktion|"
    r"administration|verwaltung))*\b"
)

# Die Berufsliste des SGB als Nachschlagewerk. Sie ordnet rund 7 600 Berufen
# eine Berufsgruppe der CH-ISCO-19 zu, jeder mit einem Stammcode. Damit hat
# jeder Treffer einen Beleg - anders als bei einer Handvoll Stichwörter.
# Quelle: SGB, «Alle Berufe Lohnrechner», Stand 22.05.2023 (Grundlage
# CH-ISCO-19 des BFS, OPEN-BY). Die Datei schreibt ``packaging/make_berufe.py``.
# Jede Zeile ist (Name, Gruppe, Name klein, Stammcode); die längsten Namen
# stehen zuerst.
_BERUFE: list[tuple[str, str, str, int]] | None = None
# Namen ohne Beruf. Die Liste führt «Mitarbeiter» (29402027) in 31; als
# Stellentitel sagt der Name nichts über die Stelle. «Angestellter in
# Lebensmittelherstellung» bleibt dagegen, weil der Zusatz den Beruf nennt.
_GENERIC_NAMES = frozenset(
    {
        "mitarbeiter", "mitarbeiterin", "arbeiter", "arbeiterin",
        "angestellter", "angestellte", "fachkraft", "fachkraefte", "kraft",
        "kraefte", "person",
    }
)


# Satzzeichen trennen Wörter: «IT-Supporter (m/w/d)» wird zu «it supporter
# m w d». So trifft der Name der Liste auch mit Bindestrich.
_BERUF_PUNCT = str.maketrans({char: " " for char in "-/()[],.:;+&"})


def _beruf_key(text: str) -> str:
    """Name für den Vergleich: klein, ohne Satzzeichen, einfache Abstände."""
    value = str(text or "").casefold().translate(_BERUF_PUNCT)
    return " ".join(value.split())


def _berufe() -> list[tuple[str, str, str, int]]:
    """Die Berufsliste, einmal gelesen: (Name, Gruppe, Name klein, Code)."""
    global _BERUFE
    if _BERUFE is not None:
        return _BERUFE
    path = Path(__file__).resolve().parent.parent / "data" / "berufe.csv"
    found: list[tuple[str, str, str, int]] = []
    try:
        with path.open(encoding="utf-8") as handle:
            # Kommentarzeilen mit «#» (Herkunft, Stand) zählen nicht.
            lines = [
                line
                for line in handle
                if line.strip() and not line.lstrip().startswith("#")
            ]
        for line in lines:
            parts = line.rstrip("\n").split(";")
            if len(parts) < 3:
                continue
            code, name, isco = parts[0].strip(), parts[1].strip(), parts[2].strip()
            if not (code.isdigit() and isco.isdigit()):
                continue
            # Die Liste nennt zweistellige Gruppen (25, 35). Die App kennt
            # Hauptgruppen (2, 3) und die Untergruppen aus T17. Eine
            # zweistellige Gruppe ohne eigene Zeile zählt als Hauptgruppe.
            group = isco if isco in MEDIAN_MONTHLY else isco[:1]
            # «Informatiker / Informatikerin» ergibt zwei Namen.
            for variant in name.split(" / "):
                key = _beruf_key(variant)
                # Sehr kurze Namen («Chef») und Namen ohne Beruf treffen zu
                # viel.
                if len(key) >= 4 and key not in _GENERIC_NAMES:
                    found.append((variant.strip(), group, key, int(code)))
    except (OSError, ValueError) as exc:
        log.warning("Berufsliste nicht lesbar: %s", exc)
        found = []
    # Mehrere Berufe können denselben Namen tragen («Techniker» steht in 31
    # und in 35). Dann gilt die Gruppe, die die Liste für diesen Namen am
    # häufigsten nennt, und als Beleg der kürzeste Name dieser Gruppe: Der
    # nennt den Beruf am klarsten.
    groups: dict[str, dict[str, int]] = {}
    shortest: dict[str, tuple[str, str, str, int]] = {}
    for name, group, key, code in found:
        groups.setdefault(key, {})
        groups[key][group] = groups[key].get(group, 0) + 1
    for name, group, key, code in found:
        common = max(groups[key], key=lambda item: groups[key][item])
        if group != common:
            continue
        best = shortest.get(key)
        if best is None or len(name) < len(best[0]):
            shortest[key] = (name, group, key, code)
    kept = sorted(shortest.values(), key=lambda row: len(row[2]), reverse=True)
    _BERUFE = kept
    return kept


# Englische Titelwörter und ihre deutsche Form. Die Tabelle ist fest, und
# jedes deutsche Wort steht in der Berufsliste des SGB: Sonst hälfe die
# Übersetzung nichts. Sie ersetzt nur Wörter - einen Beruf rät sie nicht.
_ENGLISH_WORDS: tuple[tuple[str, str], ...] = tuple(
    sorted(
        (
            ("network administrator", "netzwerkadministrator"),
            ("software engineer", "informatikingenieur"),
            ("accountant", "buchhalter"),
            ("architect", "architekt"),
            ("assistant", "assistent"),
            ("caretaker", "hauswart"),
            ("clerk", "sachbearbeiter"),
            ("consultant", "berater"),
            ("cook", "koch"),
            ("coordinator", "koordinator"),
            ("driver", "chauffeur"),
            ("electrician", "elektriker"),
            ("engineer", "ingenieur"),
            ("lawyer", "jurist"),
            ("machinist", "maschinenführer"),
            ("mechanic", "mechaniker"),
            ("pharmacist", "apotheker"),
            ("sales manager", "salesmanager"),
            ("programmer", "programmierer"),
            ("salesman", "verkäufer"),
            ("specialist", "spezialist"),
            ("technician", "techniker"),
            ("welder", "schweisser"),
        ),
        # Das längste Wort zuerst: «network administrator» vor «administrator».
        key=lambda pair: -len(pair[0]),
    )
)


@functools.lru_cache(maxsize=None)
def _beruf_count(group: str) -> int:
    """Wie viele Berufe die Berufsliste in dieser Gruppe führt.

    Mehr Berufe heissen: Der Median der Gruppe liegt weiter weg vom Lohn
    eines einzelnen Berufs. Die Zahl ist der Beleg dafür, dass eine Gruppe
    breit ist.
    """
    return len({row[3] for row in _berufe() if row[1] == group})


def _german_title(text: str) -> str:
    """Englische Titelwörter auf Deutsch; alle anderen Wörter bleiben stehen.

    «network administrator» wird zu «netzwerkadministrator». Übersetzt wird
    nur, was in der Tabelle steht: Ein unbekanntes englisches Wort bleibt
    stehen, statt geraten zu werden.
    """
    value = text
    for english, german in _ENGLISH_WORDS:
        value = re.sub(
            rf"(?<![a-z]){re.escape(english)}(?![a-z])", german, value
        )
    return value


def _list_lookup(haystack: str) -> tuple[str, str, str, int] | None:
    """Der längste Name der Berufsliste im Text; ``None`` ohne Treffer."""
    for row in _berufe():
        if row[2] in haystack and _is_own_word(haystack, row[2]):
            return row
    return None


# Geschlechtsangaben am Ende des Titels: «Informatiker (m/w/d)»,
# «Informatiker:in», «Informatiker/in». Sie sagen nichts über den Beruf.
_GENDER_MARK = re.compile(
    r"(?:\s(?:m\s+w\s+d|w\s+m\s+d|m\s+w\s+f|m\s+w|w\s+m|divers|in|innen))$"
)


def _title_key(text: str) -> str:
    """Der ganze Titel als Name: klein, ohne Satzzeichen, ohne (m/w/d)."""
    value = _beruf_key(text)
    while True:
        shorter = _GENDER_MARK.sub("", value)
        if shorter == value:
            return value
        value = shorter


@functools.lru_cache(maxsize=4096)
def _beruf_exact(text: str) -> tuple[str, str, str, int] | None:
    """Nur ein genauer Treffer: Der ganze Titel ist ein Name der Liste.

    «Informatiker» trifft genau, «Informatiker Systemtechnik» nicht. Ein
    genauer Name ist der stärkere Beleg als ein einzelnes Stichwort.
    """
    haystack = _title_key(text)
    if not haystack:
        return None
    for row in _berufe():
        if row[2] == haystack:
            return row
    return None


@functools.lru_cache(maxsize=4096)
def _beruf_match(text: str) -> tuple[str, str, str, int] | None:
    """Der längste Name der Berufsliste im Text; ``None`` ohne Treffer.

    «ICT Supporter» trifft «ICT Supporter» und nicht «Supporter»: Der längste
    Name ist der genaueste. Der Name muss als eigenes Wort dastehen, sonst
    träfe «Bauer» in «Ackerbauer».

    Zuerst sucht die Liste den Titel, wie er dasteht. Erst wenn sie nichts
    findet, übersetzt sie die englischen Wörter nach der festen Tabelle und
    sucht noch einmal. So gilt «Accountant» (SGB 33203066) und nicht erst
    «Buchhalter».
    """
    haystack = _beruf_key(text)
    if not haystack:
        return None
    # Zuerst der Titel, wie er dasteht.
    match = _list_lookup(haystack)
    if match is not None:
        return match
    # Erst danach die deutsche Übersetzung.
    german = _german_title(haystack)
    if german == haystack:
        return None
    return _list_lookup(german)


def _lead_group(haystack: str, stage: str) -> str:
    """Gruppe aus der Tabelle für Leitung nach Fachbereich; leer, wenn keine
    Zeile dieser Stufe passt."""
    # Eine Projektleitung führt ein Projekt, keinen Fachbereich: Die
    # Berufsliste führt «IT-Projektleiter» (33301055) in Gruppe 25, nicht
    # «Informatik-Leiter» (51103434) in Gruppe 13.
    if "projekt" in haystack:
        return ""
    for group, words, areas, leads, row_stage in _LEAD_RULES:
        if row_stage != stage:
            continue
        if leads and not any(word in haystack for word in leads):
            continue
        if any(word in haystack for word in words) or any(
            _is_own_word(haystack, area) for area in areas
        ):
            return group
    return ""


def _group_from_text(
    haystack: str, use_list: bool = True, leads: bool = True
) -> str:
    """Berufsgruppe aus einem Text; leer, wenn nichts passt.

    ``use_list`` schaltet die Berufsliste des SGB ein oder aus. Im Titel
    entscheidet sie mit, in der Beschreibung nicht: Dort steht fast immer
    irgendein Berufsname, und ein solcher Treffer wäre geraten. ``leads``
    schaltet die Leitungswörter ab: In einer Beschreibung nennt «Leiterin
    Human Resources» eine Kontaktperson, nicht die Stelle.
    """
    # «Leiterplatte» enthält «leiter», führt aber niemanden: Wer Leiterplatten
    # bestückt oder lötet, arbeitet in der Fertigung. Ohne diese Regel galt
    # «Produktionsmitarbeiter – Bestückung und Löten von Leiterplatten» als
    # Führungskraft (1) und zeigte 120 000 Franken. Das Wort wird vor der
    # Suche ersetzt; «Leiter Leiterplattenfertigung» behält sein «leiter».
    haystack = re.sub(r"leiterplatt\w*", "platte", haystack)
    # «Halbleiter» ist kein Leiter: Das Material enthält das Wort, führt aber
    # niemanden. Ohne diese Regel galt «Mitarbeiter 3D Messen» in der
    # Halbleiterindustrie als Führungskraft (1, 125 000).
    haystack = re.sub(r"halbleiter\w*", "chipmaterial", haystack)
    if not leads:
        # Die Leitung einer Stelle steht im Titel. In der Beschreibung zählen
        # Leitungswörter nicht: «Anleitung», «Gleitzeit» und eine genannte
        # Kontaktperson («Leiterin Human Resources») machten sonst aus einer
        # Fachstelle eine Führungskraft.
        haystack = re.sub(r"[a-zäöüß]*(?:leit|chef)[a-zäöüß]*", " ", haystack)
    # In der Beschreibung zählen nur ganze Wörter. Sonst traf «pflege» in
    # «Stammdatenpflege» die Dienstleistung (5, 70'000) und «sicherheit» in
    # «Versorgungssicherheit» ebenso. Im Titel gilt weiter das Teilwort,
    # weil dort «Logistikmitarbeiter» und «Verkauf» zusammengeschrieben sind.
    whole = not use_list
    if whole:
        haystack = _CROSS_REF.sub(" ", haystack)

    def has(words: tuple[str, ...]) -> bool:
        if whole:
            return any(
                word not in _DESCRIPTION_IGNORED and _is_own_word(haystack, word)
                for word in words
            )
        return any(word in haystack for word in words)

    # «Assistenz der Hoteldirektion» führt nichts: Sie bleibt Büro (4).
    assist = has(_ASSIST_WORDS)
    # Kiosk und Gastronomie ohne Leitung: Die Liste nennt für diese Stellen
    # eigene Gruppen. «Kioskleiter» ist Kioskpersonal (52), kein Kader.
    # Die Regel gilt auch für «Assistent»: «Catering Assistent» steht in der
    # Liste als 51, es ist keine Assistenz der Geschäftsleitung.
    if has(_KIOSK_WORDS):
        return "52"
    if has(_GASTRONOMY_ADVISOR_WORDS):
        return "24"
    # «Product Manager» und «Produktmanager» sind Berufsbezeichnungen, keine
    # Führungskräfte der Gruppe 1. Die Berufsliste des SGB führt «Product
    # Manager / Managerin» (33105200) und «Produktmanager / Produktmanagerin»
    # (51103690) in Gruppe 24. «manager» allein machte daraus 132 000 statt
    # 123 000 Franken; mit Zusatz wie «Senior» traf die Liste nicht mehr.
    if re.search(r"\b(?:product|produkt)\s*manager", haystack):
        return "24"
    # «Sales Manager» ist Verkaufsleitung: Die Berufsliste führt «Salesmanager»
    # (SGB 31102235) und «Area Sales Manager» (SGB 31107035) in Gruppe 12.
    # «manager» allein machte daraus eine Führungskraft der Gruppe 1.
    if use_list and not assist and re.search(r"\bsales\s+manager", haystack):
        match = _beruf_match(haystack)
        if match and match[2] != "manager":
            return match[1]
        return "12"
    # «Customer & Project Quality Manager» und «Senior Quality Manager»:
    # Die allgemeine Regel «manager» machte daraus Führungskräfte der Gruppe 1
    # (135 000). Die Berufsliste nennt «Quality Manager» (33105206) und
    # «Qualitätsmanager» (33105203) in Gruppe 13. Speziellere Namen wie «Data
    # Quality Manager» oder «ICT Quality Manager» stehen in Gruppe 2 und
    # gewinnen als längster Treffer.
    if (
        use_list
        and not assist
        and re.search(r"\b(?:quality|qualit(?:ä|ae)ts?)", haystack)
        and any(word in haystack for word in ("manager", "leit", "chef"))
    ):
        match = _beruf_match(haystack)
        if match:
            return match[1]
        return "13"
    # «Projektleiter/-in Bauwerksabdichtung» und «projektleiter ausführung»:
    # «leiter» machte daraus Führungskräfte der Gruppe 1 (135 000). Die
    # Berufsliste nennt «Projektleiter» (23210063) und «Bauprojektleiter»
    # (51101611) in Gruppe 31 sowie «Projektleiter, Architektur» (51103545)
    # in Gruppe 2. Eine Projektleitung führt ein Projekt, keinen Fachbereich.
    if (
        use_list
        and not assist
        and (
            "projektleit" in haystack
            or "projektmanager" in haystack
            or "projektmanagement" in haystack
            or re.search(r"\bproject\s+manager", haystack)
        )
    ):
        match = _beruf_match(
            haystack.replace("projektleiterin", "projektleiter")
            .replace("projektmanagerin", "projektmanager")
        )
        if match:
            return match[1]
        return "3"
    # «Verkauf Bahnspedition» ist Verkauf in einer Spedition und damit
    # kaufmännische Arbeit (Berufsliste «Speditionskaufmann», 33). Das Wort
    # «verkauf» allein zählte in der Gruppe Dienstleistung und Verkauf (5)
    # und zeigte 70'000. «Verkäufer Bahnspedition» bleibt bei seiner Gruppe:
    # «verkäufer» hat ein «ä» und trifft «verkauf» nicht.
    if (
        use_list
        and not assist
        and _is_own_word(haystack, "verkauf")
        and "spedition" in haystack
    ):
        return "33"
    service_field = has(_SERVICE_FIELD_WORDS)
    if service_field and has(_SERVICE_HELPER_WORDS):
        return "91"
    if service_field and has(_SERVICE_STAFF_WORDS):
        return "51"
    if has(_SERVICE_BAR_WORDS):
        return "51"
    # «Leiter Technik» und «Leiter Haustechnik» führen den technischen
    # Bereich: Die Berufsliste des SGB nennt «Technischer Leiter / Technische
    # Leiterin» (29401004), «Leiter / Leiterin Technischer Dienst» (29401009)
    # und «Technical Manager / Managerin» (29401011) in Gruppe 13.
    # «Leiter Haustechnik» ist die Leitung des technischen Dienstes; die
    # Haustechnik-Fachkräfte selbst stehen in 31. «Chef / Chefin Technischer
    # Unterhalt» (29403036) und «Instandhaltungsleiter» (25404104) führen den
    # Unterhalt, nicht den Bereich: Sie bleiben in 31.
    if (
        not assist
        and not any(word in haystack for word in _TEAM_LEAD_WORDS)
        and any(word in haystack for word in _LEAD_WORDS)
        and (
            _is_own_word(haystack, "technik")
            or _is_own_word(haystack, "haustechnik")
            or "technikleit" in haystack
            or "technischer leit" in haystack
            or "technische leit" in haystack
        )
    ):
        return "13"
    # Küche und Gastronomie: Die Berufsliste des SGB nennt für diese Leitungen
    # eigene Zeilen. Das Fachwort muss ein ganzes Wort sein oder im
    # zusammengesetzten Titel stecken: «Kantinenleiter» und «Leiter Kantine»
    # zählen gleich.
    if not assist:
        lead = _lead_group(haystack, "early")
        if lead:
            return lead
    if any(word in haystack for word in _PLANT_WORDS):
        return "13"
    # Kita-, Hort- und Tagesheimleitung: CH-ISCO 1341 «Führungskräfte in der
    # Erbringung von Dienstleistungen der Kinderbetreuung». 1341 liegt in 134
    # und damit in Gruppe 13 «Führungskräfte in Produktion und spezialisierten
    # Dienstleistungen». «leiter» allein machte daraus Gruppe 1 und 130 000
    # Franken. Gruppe 14 «Führungskräfte in Hotels, Restaurants, Handel und
    # sonst. Dienstleistungen» (6'723) trifft die Stadt-Zürich-Studie (90'447)
    # nur zufällig: Mit dem Faktor der Region Zürich ergäbe sie 100'000. Die
    # Zuordnung bleibt darum bei 13.
    if any(word in haystack for word in _CHILD_CARE_WORDS) and any(
        word in haystack for word in ("leit", "chefin", "chef")
    ):
        return "13"
    # «Assistenz der Schulleitung» führt nichts: Sie bleibt Büro (4).
    if not assist and any(word in haystack for word in _NURSING_LEAD_WORDS):
        return "22"
    if not assist and any(
        word in haystack
        for word in _HOME_LEAD_WORDS + _SCHOOL_LEAD_WORDS
    ):
        return "13"
    if (
        not assist
        and any(word in haystack for word in _SPITEX_WORDS)
        and any(word in haystack for word in _LEAD_WORDS)
    ):
        return "13"
    if not assist and any(word in haystack for word in _LEAD_WORDS):
        if any(word in haystack for word in _NURSING_SERVICE_WORDS):
            return "22"
        if any(word in haystack for word in _HOME_WORDS + _SCHOOL_WORDS):
            return "13"
    if any(word in haystack for word in _SITE_WORDS):
        return "31"
    if any(word in haystack for word in _LEADER_WORDS):
        # «Teamleiter Technik» ist kein Handelskader: Ohne Handel oder
        # Gastgewerbe im Text gilt der Median der technischen Fachkräfte.
        if any(word in haystack for word in _MARKET_WORDS):
            return "14"
        return "31"
    # Fachbereichsleitung: Das Fachwort muss ein ganzes Wort sein: «personal»
    # in «Personalrestaurant» ist keins. Sonst gäbe «Leiter Personalrestaurant»
    # die Gruppe 12 und «Leiter Verkaufsstand» die Gruppe 12 statt der Gruppe
    # des Stands.
    if not assist:
        lead = _lead_group(haystack, "late")
        if lead:
            return lead
    if has(_CARE_WORDS):
        # Vor der Assistenten-Regel: «Pflegeassistentin» enthält «assistent».
        return "5"
    if has(_ASSIST_WORDS):
        # «Einkaufsassistent» und «Beschaffungsassistent» führt die Berufsliste
        # in Gruppe 33, nicht als Bürohilfe (4).
        if "einkaufszentrum" not in haystack and has(_PURCHASING_WORDS):
            return "33"
        return "4"
    keyword = ""
    for group, words in _GROUPS:
        # In der Beschreibung ist «Reinigung» oft nur eine Nebenaufgabe
        # («Reinigung des Versandbereichs»). Die übrigen Gruppen gehen vor;
        # erst wenn keine passt, zählt die Reinigung (91).
        if whole and group == "91":
            continue
        if has(words):
            keyword = group
            break
    # Ein genauer Titeltreffer der Berufsliste verfeinert ein grobes
    # Stichwort: Nennt die Liste eine Untergruppe aus T17 und das Stichwort
    # nur eine Hauptgruppe, gilt die Untergruppe. Eine Untergruppe, die schon
    # dasteht, bleibt aber stehen - dort ist die Zuordnung geprüft
    # (Hauswart bleibt Reinigung, Sachbearbeiter bleibt kaufmännisch).
    exact = _beruf_exact(haystack)
    if exact and len(exact[1]) == 2 and (not keyword or len(keyword) == 1):
        return exact[1]
    if keyword:
        return keyword
    # Reinigung in der Beschreibung zuletzt: Nur wenn keine andere Gruppe
    # passt, gilt sie.
    if whole and has(dict(_GROUPS)["91"]):
        return "91"
    # Spedition ohne Verkauf und ohne Leitung: Die Berufsliste führt
    # «Speditionsangestellter» (SGB 34501022), «Speditionsarbeiter»
    # (SGB 34501023) und «Speditionsfachmann» (SGB 34501019) in Gruppe 43,
    # also in Büro und Verwaltung (4). «Verkäufer Bahnspedition» bleibt über
    # «verkäufer» bei Gruppe 5, «Speditionskaufmann» über die Liste bei 33.
    if use_list and not assist and "spedition" in haystack:
        return "4"
    # Einkauf ohne Leitung: Die Berufsliste des SGB führt «Einkaufsassistent»
    # (33), «Einkaufsdisponent» (33), «Einkaufskoordinator» (33) und
    # «Einkaufsfachmann» (33). «Mitarbeiter/in Einkauf» nennt nur das
    # Fachgebiet und hatte darum keinen Betrag. «Einkaufszentrum» bleibt bei
    # seiner Gruppe (14).
    # Einkauf und Beschaffung ohne Leitung: Die Berufsliste führt «Einkäufer»,
    # «Einkaufskoordinator» und «Beschaffungskoordinator» in 33. «Einkaufs-
    # zentrum» bleibt bei seiner Gruppe (14).
    if "einkaufszentrum" not in haystack and has(_PURCHASING_WORDS):
        if use_list:
            match = _beruf_match(haystack)
            if match:
                return match[1]
        return "33"
    # Kein Stichwort trifft: Die Berufsliste des SGB entscheidet. Sie nennt
    # für den Beruf eine Zeile mit Code, also einen Beleg. Ohne Treffer bleibt
    # es leer - eine Auffanggruppe wäre geschätzt.
    if use_list:
        match = _beruf_match(haystack)
        if match:
            return match[1]
    return ""


# Lehrstellen, Praktika und Aushilfen sind keine Dauerstellen. Das BFS
# erhebt für sie keinen Medianlohn: Die Lohnstrukturerhebung fragt nach
# festen Stellen, und die Entschädigung von Lernenden folgt den
# Branchenempfehlungen (rund CHF 1'000 im Monat). Der Median der Hilfsarbeit
# (CHF 4'591) gilt für eine Dauerstelle und läge hier 40 000 Franken zu hoch.
_TRAINEE_WORDS = (
    "lernende", "lernender", "lehrstelle", "lehrling", "lehrtochter",
    "praktikant", "praktikum", "schnupper", "aushilfe", "ferienjob",
    "nebenjob",
)
TRAINEE_HINT = (
    "Lehrstelle, Praktikum oder Aushilfe: Für solche Stellen erhebt das BFS "
    "keinen Medianlohn. Darum steht kein Betrag."
)
# Kein Titelstichwort passt zu einer Berufsgruppe der Lohnstrukturerhebung.
# Dann gibt es keinen Median: Der Median der Technik (3) oder aller
# Beschäftigten wäre geschätzt, und ein geschätzter Betrag gehört nicht in
# den Brief. Die App nennt darum keinen Betrag.
NO_GROUP_HINT = (
    "Der Titel passt zu keiner Berufsgruppe der Lohnstrukturerhebung. Ohne "
    "Berufsgruppe gibt es keinen Median und keinen Betrag. Ergänzen Sie die "
    "Berufsbezeichnung im Titel, dann rechnet die App."
)


def is_trainee(title: str = "") -> bool:
    """Lehrstelle, Praktikum oder Aushilfe? Dann gibt es keinen Medianlohn.

    Geprüft wird der Titel, wie bei der Berufsgruppe: Er nennt die Stelle.
    """
    haystack = f" {str(title or '').casefold()} "
    return any(word in haystack for word in _TRAINEE_WORDS)


def occupational_group(*texts: str) -> str:
    """Berufsgruppe aus dem Titel; die Beschreibung zählt nur als Ersatz.

    Meist ist es eine Hauptgruppe (1-9). Für dreizehn Fälle zählt die genauere
    Untergruppe aus Tabelle T17: Kader im kaufmännischen Bereich (12),
    Führungskräfte in Produktion und
    spezialisierten Dienstleistungen (13), Kader
    im Handel und Gastgewerbe (14), Gesundheitsberufe (22), Betriebswirte
    (24), technische
    Fachkräfte (31), Assistenzberufe im Gesundheitswesen (32), kaufmännische
    Fachkräfte (33), soziale und juristische Fachkräfte (34),
    personenbezogene Dienstleistungen (51), Verkaufskräfte (52),
    Betreuungsberufe
    (53) und Reinigung (91). Die
    Hauptgruppe allein läge dort zu hoch oder zu tief. Bauleiter und Bauführer
    zählen zu den technischen Fachkräften, Leiter einer Gruppe ebenso.

    Der Titel nennt die Stelle und entscheidet darum allein. Die Beschreibung
    zählt nur, wenn der Titel keine Berufsangabe enthält – und dann ohne die
    Sätze mit einer Kontaktperson. Sonst hinge der Lohn an der Person, an die
    die Bewerbung geht.

    Passt kein Stichwort, entscheidet die Berufsliste des SGB: Sie ordnet rund
    7 600 Berufen eine Gruppe zu und nennt zu jedem einen Stammcode
    (``data/berufe.csv``). Der längste Name im Titel gilt, als ganzes Wort.

    Passt nichts, bleibt das Ergebnis leer. Dann gibt es keinen Betrag: Eine
    Auffanggruppe wäre geschätzt, und ein geschätzter Betrag gehört nicht in
    den Brief.

    Die Gruppe und ihr Beleg entstehen an einer Stelle: ``group_proof``. So
    können sie nicht auseinanderlaufen.
    """
    return group_proof(*texts)["group"]


def _keyword_detail(text: str) -> str:
    """Das Stichwort, das die Gruppe bestimmt hat – für den Beleg."""
    lists = _LEAD_RULES_WORDS + _CURATED_WORDS + _GROUPS_WORDS
    for words in lists:
        for word in words:
            # Nur ganze Wörter: «it» steckt sonst in «Cateringleiter».
            if len(word) >= 3 and _is_own_word(text, word):
                return f"Stichwort «{word}»"
    # Im zusammengesetzten Titel: «catering» steckt in «Cateringleiter».
    for words in lists:
        for word in words:
            if len(word) >= 4 and word in text:
                return f"Stichwort «{word}»"
    return "Stichwortliste der App"


# Alle Wortlisten der Regeln, für den Beleg eines Stichworts.
_LEAD_RULES_WORDS: tuple[tuple[str, ...], ...] = tuple(
    words for _group, words, _areas, _leads, _stage in _LEAD_RULES
) + tuple(areas for _group, _words, areas, _leads, _stage in _LEAD_RULES)
_CURATED_WORDS: tuple[tuple[str, ...], ...] = (
    _PLANT_WORDS,
    _KIOSK_WORDS,
    _GASTRONOMY_ADVISOR_WORDS,
    _SERVICE_FIELD_WORDS,
    _SERVICE_STAFF_WORDS,
    _SERVICE_HELPER_WORDS,
    _SERVICE_BAR_WORDS,
    _TEAM_LEAD_WORDS,
    _CHILD_CARE_WORDS,
    _NURSING_LEAD_WORDS,
    _HOME_LEAD_WORDS,
    _SCHOOL_LEAD_WORDS,
    _SPITEX_WORDS,
    _SITE_WORDS,
    _LEADER_WORDS,
    _CARE_WORDS,
    _PURCHASING_WORDS,
    _ASSIST_WORDS,
)
_GROUPS_WORDS: tuple[tuple[str, ...], ...] = tuple(
    words for _group, words in _GROUPS
)


def group_proof(*texts: str) -> dict[str, str]:
    """Berufsgruppe und ihr Beleg – die einzige Stelle, die beides bestimmt.

    Liefert die Gruppe, ihre Beschriftung, die Quelle und die Zeile, die sie
    nennt. ``source`` ist «Berufsliste» mit ««Name» (SGB Stammcode)» oder
    «Stichwort» mit dem Wort, das getroffen hat. So ist sichtbar, warum ein
    Titel in dieser Gruppe liegt. Ohne belegte Gruppe bleibt alles leer.
    ``occupational_group`` gibt nur die Gruppe davon weiter.
    """
    values = [str(item or "") for item in texts]
    group = ""
    text = values[0].casefold() if values else ""
    in_title = True
    if values:
        group = _group_from_text(text)
    if not group:
        # Die Beschreibung zählt nur als Ersatz, und ohne Berufsliste: In
        # einer langen Anzeige steht fast immer irgendein Berufsname.
        in_title = False
        for value in values[1:]:
            text = _role_text(value).casefold()
            group = _group_from_text(text, use_list=False, leads=False)
            if group:
                break
    if not group:
        return {"group": "", "label": "", "source": "", "detail": ""}
    if in_title and " oder " in f" {text} ":
        # «Recyclist/in oder Rohstoffaufbereiter/in»: zwei Namen für dieselbe
        # Stelle. Der tiefere Median gilt; sonst hinge der Betrag am längeren
        # der beiden Namen (hier «Rohstoffaufbereiter», 31 statt 9).
        parts = [
            part.strip()
            for part in re.split(r"\s+oder\s+", text)
            if part.strip()
        ]
        found: list[tuple[int, str, str]] = []
        for part in parts:
            part_group = _group_from_text(part)
            if part_group:
                found.append(
                    (MEDIAN_MONTHLY.get(part_group, (0, 0, 0))[2], part_group, part)
                )
        if len({item[1] for item in found}) > 1:
            _median, group, text = min(found)
    label = _GROUP_LABEL.get(group, group)
    # Nur ein Name im Titel ist ein Beleg der Liste.
    match = _beruf_match(text) if in_title else None
    if match and match[1] == group:
        return {
            "group": group,
            "label": label,
            "source": "Berufsliste",
            "detail": f"«{match[0]}» (SGB {match[3]})",
        }
    return {
        "group": group,
        "label": label,
        "source": "Stichwort",
        "detail": _keyword_detail(text),
    }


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


# Stufen der Ausbildung von tief nach hoch: Für den Median gilt die tiefere.
_LEVEL_RANK = {
    "obligatorisch": 0,
    "intern": 1,
    "efz": 2,
    "matur": 3,
    "fachausweis": 4,
    "lehrpatent": 4,
    "fh": 5,
    "uni": 6,
}


def _job_level(
    profile: dict[str, Any], title: str = "", description: str = ""
) -> str:
    """Ausbildung, die den Median der Stelle bestimmt.

    Die Anzeige nennt oft, was sie verlangt – «abgeschlossene kaufmännische
    Ausbildung» heisst EFZ. Eine Berufsgruppe fasst Berufe mit verschiedenen
    Abschlüssen zusammen; ihr Median liegt darum über dem Median eines
    einfachen Abschlusses. Gilt die tiefere der beiden Stufen, die Anzeige
    und Profil nennen. Fehlt eine, gilt die andere; fehlen beide, bleibt die
    Berufsgruppe.

    Gelesen wird nur der Anzeigetext, nicht der Titel: «Speditionskaufmann»
    ist ein Berufsname und keine Forderung an die Bewerbung.
    """
    own = education_level(profile.get("ausbildung"))
    text = description or ""
    if title:
        # Der Titel ist keine Forderung: «Speditionskaufmann» ist ein
        # Berufsname. Steht er auch im Anzeigetext, zählt er dort nicht.
        text = text.replace(title, " ")
    wanted = job_education_level("", text)
    if not own or not wanted:
        return own or wanted
    if _LEVEL_RANK.get(own, 9) <= _LEVEL_RANK.get(wanted, 9):
        return own
    return wanted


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


def age_band(age: int | None) -> str:
    """Altersband zu einem Alter; leer, wenn das Alter fehlt.

    Jedes Band hat einen eigenen Median (T9_b der LSE 2024). Er wirkt als
    Abschlag: Junge und ältere Bewerbungen liegen tiefer. Für mittlere
    Jahrgänge gibt es keinen Zuschlag – sonst zählt das Alter doppelt, weil
    die Mediane bereits alle Altersgruppen enthalten.
    """
    if age is None:
        return ""
    if age < 20:
        return "unter 20"
    if age <= 29:
        return "20-29"
    if age <= 39:
        return "30-39"
    if age <= 49:
        return "40-49"
    if age <= 64:
        return "50-64"
    return "über 64"


def age_band_text(age: int | None) -> str:
    """«Altersband 40–49» oder «kein Altersband»."""
    band = age_band(age)
    return f"Altersband {AGE_LABEL[band]}" if band else "kein Altersband"


def age_discount(profile: dict[str, Any], age: int | None) -> bool:
    """Senkt das Altersband den Median? Nur dann zählt das Alter.

    Für mittlere Jahrgänge liegt das Band über dem Gesamtmedian. Dieser
    Zuschlag entfällt: Er zählte das Alter doppelt, weil die Mediane schon
    alle Altersgruppen enthalten.
    """
    band = age_band(age)
    if not band:
        return False
    band_women, band_men = AGE_MEDIAN[band]
    overall_women, overall_men = OVERALL
    index = _gender_index(profile)
    if index == 0:
        factor = band_women / overall_women
    elif index == 1:
        factor = band_men / overall_men
    else:
        factor = ((band_women + band_men) / 2) / (
            (overall_women + overall_men) / 2
        )
    return factor < 1


def pensum_range(value: Any) -> tuple[int, int]:
    """Pensum als Bereich lesen: «80-100 %» wird zu (80, 100).

    Ohne Angabe gilt ein volles Pensum: Die Mediane des BFS sind
    Vollzeitlöhne.
    """
    numbers = [
        int(item) for item in re.findall(r"\d{1,3}", str(value or ""))
    ]
    numbers = [item for item in numbers if 1 <= item <= 100]
    if not numbers:
        return (100, 100)
    return (min(numbers), max(numbers))


def pensum_label(value: Any) -> str:
    """«80 %» oder «80–100 %» aus der Angabe der Anzeige."""
    low, high = pensum_range(value)
    return f"{low} %" if low == high else f"{low}–{high} %"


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


def _pick(
    women: int, men: int, index: int | None, total: int | None = None
) -> float:
    """Wert für das Geschlecht; ohne Angabe der Totalwert.

    Ohne Geschlecht im Profil gilt der Median aller Beschäftigten (Total) -
    nicht das Mittel der beiden Spalten. Nur wo es keinen Totalwert gibt,
    bleibt das Mittel.
    """
    if index == 0:
        return women
    if index == 1:
        return men
    if total is not None:
        return total
    return (women + men) / 2


def _group_value(profile: dict[str, Any], group: str, region: str) -> float:
    """Median der Berufsgruppe, mit dem Faktor der Grossregion."""
    women, men, total = MEDIAN_MONTHLY.get(group, MEDIAN_MONTHLY["3"])
    return _pick(women, men, _gender_index(profile), total) * _region_scale(
        profile, region
    )


def _median_and_cap(
    profile: dict[str, Any],
    group: str,
    age: int | None,
    education: str = "",
    canton: str = "",
) -> tuple[int, str]:
    """Median der Stelle und was die Ausbildung mit ihm macht.

    Der Betrag ist der tiefere von zwei belegten Medianen: Berufsgruppe und
    Ausbildungsniveau. Eine höhere Ausbildung hebt ihn nicht über die Stelle -
    eine Reinigungskraft verdient nicht mehr, nur weil sie einen Abschluss
    hat. Eine tiefere Ausbildung senkt ihn: Die Berufsgruppe fasst Berufe mit
    sehr verschiedenen Abschlüssen zusammen, darum liegt ihr Median über dem
    Median der Ausbildung.

    Der zweite Wert nennt den Grund: «capped» heisst, die Ausbildung liegt
    über der Stelle; «lowered» heisst, der Median der Ausbildung liegt tiefer;
    leer heisst, es gilt der Median der Berufsgruppe.
    """
    region = region_of(canton)
    index = _gender_index(profile)
    base = _group_value(profile, group, region)
    effect = ""
    if education in EDUCATION_MEDIAN:
        women, men = EDUCATION_MEDIAN[education]
        if region:
            # Eigene Medianlöhne je Region und Ausbildungsniveau.
            women, men = REGION_MEDIAN[region].get(education, (women, men))
        wanted = _pick(women, men, index)
        if wanted < base and group not in _LEADERSHIP_GROUPS:
            # Die Ausbildung liegt tiefer als die Stelle: Sie gilt. Bei einer
            # Führungskraft zählt aber die Stelle, nicht der Abschluss: Ein
            # Geschäftsführer verdient nicht weniger, nur weil er keinen hat.
            base = wanted
            effect = "lowered"
        elif wanted > base:
            # Die Ausbildung liegt höher: Die Stelle deckelt sie.
            effect = "capped"
    band = age_band(age)
    if band:
        band_women, band_men = AGE_MEDIAN[band]
        overall_women, overall_men = OVERALL
        if index == 0:
            factor = band_women / overall_women
        elif index == 1:
            factor = band_men / overall_men
        else:
            factor = ((band_women + band_men) / 2) / ((overall_women + overall_men) / 2)
        # Nur ein Abschlag: Junge und ältere Bewerbungen liegen tiefer. Für
        # mittlere Jahrgänge gibt es keinen Zuschlag, sonst zählt das Alter
        # doppelt – die Mediane enthalten bereits alle Altersgruppen.
        if factor < 1:
            base *= factor
    return int(round(base)), effect


def _median_monthly(
    profile: dict[str, Any],
    group: str,
    age: int | None,
    education: str = "",
    canton: str = "",
) -> int:
    """Median der Stelle: Berufsgruppe oder Ausbildung, Region, Altersband."""
    return _median_and_cap(profile, group, age, education, canton)[0]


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


def round_up(value: int, step: int = 0) -> int:
    """Auf den nächsten Schritt aufrunden: 69 790 wird zu 70 000.

    Ohne Schritt (0) bleibt der Betrag unverändert.
    """
    if step <= 0:
        return int(value)
    return ((value + step - 1) // step) * step


def rounding_step(profile: dict[str, Any]) -> int:
    """Schritt für die Aufrundung aus den Einstellungen.

    «Gehalt (aufrunden auf)» in «Persönlich». Nur dieser Wert zählt. Steht
    dort kein Wert oder fehlt der Schlüssel, wird nicht gerundet: 0 heisst
    «keine Aufrundung».
    """
    raw = re.sub(r"\D", "", str(profile.get("gehalt_rundung") or ""))
    return int(raw) if raw else 0


def rounding_warning(rounded: int, brutto: int, step: int) -> str:
    """Hinweis, wenn die Aufrundung mehr als die halbe Stufe ausmacht.

    Sonst liegt die Vorstellung nicht mehr «leicht» über dem Median.
    """
    extra = int(rounded) - int(brutto)
    if extra * 2 <= step:
        return ""
    hint = (
        f"Die Aufrundung hebt die Vorstellung um CHF {format_chf(extra)}. "
        f"Das ist mehr als die halbe Stufe von CHF {format_chf(step)}."
    )
    smaller = step // 2
    if smaller >= 1000:
        hint += (
            f" Mit der Einstellung «Gehalt (aufrunden auf)» CHF "
            f"{format_chf(smaller)} bliebe die Vorstellung näher am Median."
        )
    else:
        hint += (
            " Eine kleinere Stufe unter «Einstellungen > Persönlich > Gehalt "
            "(aufrunden auf)» hielte sie näher am Median."
        )
    return hint


def salary_offer(
    profile: dict[str, Any],
    title: str = "",
    description: str = "",
    *,
    level: str | None = None,
    today: date | None = None,
    canton: str = "",
    pensum: str = "",
) -> dict[str, Any]:
    """Eine Lohnvorstellung: Median, Jahreslohn und Aufrundung.

    ``level`` wählt das Ausbildungsniveau; ohne Angabe gilt das Niveau aus dem
    Profil. Ohne Niveau zählt die Berufsgruppe der Stelle. Der Betrag kommt
    nie aus dem Inserat, sondern aus dem Median des BFS. ``pensum`` ist das
    Pensum der Anzeige: Der Betrag gilt für 100 %, dazu kommt der Lohn bei
    diesem Pensum.
    """
    if level is None:
        level = _job_level(profile, title, description)
    # Lehrstelle, Praktikum oder Aushilfe: Das BFS erhebt dafür keinen
    # Medianlohn. Ein Betrag wäre erfunden, darum steht keiner.
    trainee = is_trainee(title)
    # Gruppe und Beleg kommen aus derselben Prüfung.
    proof = group_proof(title, description)
    group = proof["group"]
    # Keine belegte Berufsgruppe: Dann gibt es keinen Median und keinen Betrag.
    unknown = not group and not trainee
    age = age_on(profile.get("geburtsdatum"), today)
    step = rounding_step(profile)
    median, effect = (
        (0, "")
        if trainee or unknown
        else _median_and_cap(profile, group, age, level, canton)
    )
    # 13 Monatslöhne: der Jahreslohn enthält den 13. Monatslohn.
    brutto = median * 13
    rounded = round_up(brutto, step)
    monthly = int(round(rounded / 13))
    low, high = pensum_range(pensum)
    region = region_of(canton)
    if trainee:
        # Kein Median, also auch keine Aufrundung.
        basis = TRAINEE_HINT
    elif unknown:
        basis = NO_GROUP_HINT
    elif effect == "capped":
        # Die Stelle liegt unter der Ausbildung: Es gilt ihr Median.
        basis = (
            f"Berufsgruppe {_GROUP_LABEL.get(group, group)} – die Stelle "
            f"liegt tiefer als {_EDUCATION_LABEL.get(level, level)}"
        )
    elif effect == "lowered":
        # Die Ausbildung liegt tiefer als die Stelle: Es gilt ihr Median.
        basis = (
            f"Median nach Ausbildung {_EDUCATION_LABEL.get(level, level)}"
            f" – tiefer als die Berufsgruppe {_GROUP_LABEL.get(group, group)}"
        )
    else:
        basis = f"Berufsgruppe {_GROUP_LABEL.get(group, group)}"
    # Der Beleg nennt die Zeile der Berufsliste oder das Stichwort.
    if group and not trainee and proof["detail"]:
        basis += f" – Beleg {proof['detail']}"
    if region:
        basis += f", Region {REGION_LABEL[region]}"
    return {
        "level": level,
        "level_label": _EDUCATION_LABEL.get(level, level),
        "capped": effect == "capped",
        "lowered": effect == "lowered",
        "trainee": trainee,
        "unknown": unknown,
        "group": group,
        "group_label": _GROUP_LABEL.get(group, group),
        "age": age,
        "age_band": age_band_text(age),
        "gender": _GENDER_LABEL[_gender_index(profile)],
        "median": median,
        "brutto": brutto,
        "rounded": rounded,
        "monthly": monthly,
        "step": step,
        "region": region,
        "basis": basis,
        "group_source": proof["source"],
        "group_proof": proof["detail"],
        "data_year": DATA_YEAR,
        # Pensum der Anzeige: der Betrag gilt für 100 %.
        "pensum_low": low,
        "pensum_high": high,
        "pensum_label": pensum_label(pensum),
        "monthly_low": int(round(monthly * low / 100)),
        "monthly_high": int(round(monthly * high / 100)),
        "rounded_high": int(round(rounded * high / 100)),
        "rounding_extra": rounded - brutto,
        "rounding_warning": rounding_warning(rounded, brutto, step),
    }


def job_level_wage(
    title: str = "",
    description: str = "",
    *,
    canton: str = "",
    step: int = 0,
) -> int:
    """Jahreslohn, den die Stelle selbst erwarten lässt – ohne Profil.

    Grundlage ist der Median der Berufsgruppe aus dem Stellentitel, dazu der
    Faktor der Grossregion. Frauen und Männer zählen im Mittel, ein Altersband
    gibt es nicht: Der Wert soll die Stellen untereinander vergleichbar machen.
    Gerundet wird auf die nächste Stufe, nicht aufgerundet: Die Spalte zeigt
    eine Schätzung, keine Forderung. Ohne Stufe (0) bleibt der Betrag genau.
    Die Lohnvorstellung im Fenster rechnet dagegen mit dem eigenen Profil und
    rundet auf.
    """
    offer = salary_offer(
        {"gehalt_rundung": str(step)},
        title,
        description,
        canton=canton,
    )
    if is_trainee(title) or offer.get("unknown"):
        # Kein Median, also kein Betrag: Die Spalte «Lohn» zeigt «–».
        return 0
    if step <= 0:
        return int(offer["brutto"])
    return int(round(int(offer["brutto"]) / step)) * step


def annual_expectation(
    profile: dict[str, Any],
    title: str = "",
    description: str = "",
    *,
    today: date | None = None,
    canton: str = "",
    asks: bool | None = None,
    pensum: str = "",
) -> int | None:
    """Jahreslohn inkl. 13. Monatslohn, aufgerundet oder genau - ``None``.

    Ohne Schrittweite in den Einstellungen wird nicht aufgerundet.

    Die Anzeige muss nach dem Lohn fragen. Der Betrag kommt nie aus dem
    Inserat, sondern aus dem Median der BFS-Löhne; eine Zahl im Text kann
    eine PLZ oder eine Telefonnummer sein. ``canton`` ist der Kanton der
    Stelle und wählt die Grossregion. ``asks`` ist der Befund der KI oder der
    Spalte «G»; ohne Angabe entscheidet die Wortprüfung. Der Betrag gilt für
    ein Pensum von 100 %.
    """
    if is_trainee(title):
        # Ohne Median gibt es keinen Satz im Brief.
        return None
    if not occupational_group(title, description):
        # Keine belegte Berufsgruppe: kein Betrag, also auch kein Satz.
        return None
    if asks is None:
        asks = asks_for_salary(description)
    if not asks:
        return None
    offer = salary_offer(
        profile, title, description, today=today, canton=canton, pensum=pensum
    )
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
    "12": "Führungskräfte im kaufmännischen Bereich",
    "13": "Führungskräfte in Produktion und spezialisierten Dienstleistungen",
    "31": "technische Fachkräfte",
    "14": "Kader im Handel und Gastgewerbe",
    "33": "kaufmännische Fachkräfte",
    "22": "Gesundheitsberufe",
    "24": "Betriebswirte",
    "32": "Assistenzberufe im Gesundheitswesen",
    "34": "soziale und juristische Fachkräfte",
    "53": "Betreuungsberufe",
    "51": "personenbezogene Dienstleistungen",
    "52": "Verkaufskräfte",
    "91": "Reinigung",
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
    pensum: str = "",
) -> str:
    """Satz für das Anschreiben; leer, wenn die Anzeige nicht fragt.

    Nennt die Anzeige ein Pensum unter 100 %, steht es im Satz: Der Betrag
    gilt für ein volles Pensum.
    """
    amount = annual_expectation(
        profile,
        title,
        description,
        today=today,
        canton=canton,
        asks=asks,
        pensum=pensum,
    )
    if amount is None:
        return ""
    _low, high = pensum_range(pensum)
    if high < 100:
        return (
            f"Meine Lohnvorstellung liegt bei CHF {format_chf(amount)} "
            "(Jahreslohn inklusive 13. Monatslohn). Für die ausgeschriebenen "
            f"{high} % ergibt das CHF "
            f"{format_chf(int(round(amount * high / 100 / 13)))} im Monat."
        )
    return (
        f"Meine Lohnvorstellung liegt bei CHF {format_chf(amount)} "
        "(Jahreslohn inklusive 13. Monatslohn)."
    )


def salary_statement(
    title: str = "",
    description: str = "",
    *,
    asks: bool | None = None,
    letter: str = "",
    sentence: str = "",
) -> str:
    """Eine Zeile für die Vorschau: steht die Lohnvorstellung im Brief?

    Die Zeile folgt dem fertigen Brief, nicht nur der Anzeige: Sie prüft, ob
    der berechnete Satz wirklich im Brief steht. Die Anzeige muss danach
    fragen; sonst fehlt der Satz. Auch dann nennt die Zeile den Grund.
    """
    if asks is None:
        asks = asks_for_salary(description)
    # Der Satz steht nur dann im Brief, wenn er wirklich darin steht.
    if sentence and sentence in str(letter or ""):
        return "Die Anzeige fragt nach dem Lohn. Die Lohnvorstellung steht im Brief."
    # Der Brief nennt schon einen Lohn, etwa aus der KI. Dann bleibt er so.
    if mentions_salary(letter):
        if asks:
            return (
                "Der Brief nennt bereits eine Lohnvorstellung. Der berechnete "
                "Satz wurde darum nicht eingefügt."
            )
        return (
            "Der Brief nennt eine Lohnvorstellung, obwohl die Anzeige nicht "
            "danach fragt. Sie kommt nicht aus dem Median."
        )
    if not asks:
        return (
            "Die Anzeige fragt nicht nach dem Lohn. Darum steht keine "
            "Lohnvorstellung im Brief."
        )
    if is_trainee(title):
        return (
            "Die Anzeige fragt nach dem Lohn. Für eine Lehrstelle, ein "
            "Praktikum oder eine Aushilfe gibt es keinen Median. Darum steht "
            "kein Betrag im Brief."
        )
    if not occupational_group(title, description):
        return (
            "Die Anzeige fragt nach dem Lohn. Der Titel passt zu keiner "
            "Berufsgruppe. Darum steht kein Betrag im Brief."
        )
    return (
        "Die Anzeige fragt nach dem Lohn. Der Lohnsatz steht nicht im Brief: "
        "Prüfen Sie die Grussformel der Briefvorlage."
    )


def salary_basis(
    profile: dict[str, Any],
    title: str = "",
    description: str = "",
    *,
    today: date | None = None,
    canton: str = "",
    asks: bool | None = None,
    pensum: str = "",
) -> str:
    """Worauf die Lohnvorstellung beruht - eine Zeile für die Vorschau.

    Nennt die Grundlage (Berufsgruppe, bei höherer Ausbildung mit dem Deckel),
    den Median mit Geschlecht, das Altersband, den Rechenweg und den
    gerundeten Betrag. Nennt die Anzeige ein Pensum unter 100 %, folgt der
    Lohn bei diesem Pensum. Leer, wenn die Anzeige nicht nach dem Lohn fragt.
    """
    if asks is None:
        asks = asks_for_salary(description)
    if not asks:
        return ""
    step = rounding_step(profile)
    # Der Betrag kommt nie aus dem Inserat: Eine Zahl dort kann eine PLZ sein.
    level = _job_level(profile, title, description)
    group = occupational_group(title, description)
    if not group:
        # Ohne belegte Berufsgruppe gibt es keinen Median und keinen Satz.
        return NO_GROUP_HINT
    age = age_on(profile.get("geburtsdatum"), today)
    region = region_of(canton)
    median, effect = _median_and_cap(profile, group, age, level, canton)
    index = _gender_index(profile)
    if effect == "capped":
        source = (
            f"Berufsgruppe {_GROUP_LABEL.get(group, group)} (die Stelle "
            f"liegt tiefer als {_EDUCATION_LABEL.get(level, level)})"
        )
    elif effect == "lowered":
        source = (
            f"Median nach Ausbildung {_EDUCATION_LABEL.get(level, level)} "
            f"(tiefer als die Berufsgruppe {_GROUP_LABEL.get(group, group)})"
        )
    else:
        source = f"Berufsgruppe {_GROUP_LABEL.get(group, group)}"
    if region:
        source += f", Region {REGION_LABEL[region]}"
    band = age_band_text(age)
    if not age_band(age):
        band = "kein Altersband (Alter ohne Einfluss)"
    elif not age_discount(profile, age):
        # Ein Zuschlag für mittlere Jahrgänge gibt es nicht.
        band += " (ohne Zuschlag)"
    brutto = median * 13
    rounded = round_up(brutto, step)
    monthly = int(round(rounded / 13))
    ending = (
        f"Jahreslohn aufgerundet auf CHF {format_chf(rounded)}, "
        if step > 0
        else "keine Aufrundung, "
    )
    text = (
        f"{source}, Median CHF {format_chf(median)} im Monat "
        f"({_GENDER_LABEL[index]}), {band}, x 13 = CHF {format_chf(brutto)}, "
        f"{ending}"
        f"Monatslohn CHF {format_chf(monthly)}."
    )
    _low, high = pensum_range(pensum)
    if high < 100:
        text += (
            f" Pensum der Stelle {pensum_label(pensum)}: "
            f"CHF {format_chf(int(round(monthly * high / 100)))} im Monat."
        )
    # Der Gruppenmedian ist nie der Lohn eines einzelnen Berufs. Das steht
    # auch in der Vorschau des Entwurfs, nicht nur im Lohnfenster.
    if effect != "lowered":
        text += (
            " Der Betrag ist der Median der Berufsgruppe "
            f"«{_GROUP_LABEL.get(group, group)}», nicht der Lohn Ihres Berufs."
        )
    return text


def salary_calculation(
    profile: dict[str, Any],
    title: str = "",
    description: str = "",
    *,
    today: date | None = None,
    canton: str = "",
    pensum: str = "",
) -> list[tuple[str, str]]:
    """Aufstellung der Lohnvorstellung: je Zeile eine Angabe mit Wert.

    Medianlohn, Aufrundung, Jahreslohn inklusive 13. Monatslohn und der
    Monatslohn daraus. Die Rechnung steht immer zur Verfügung, auch wenn die
    Anzeige keine Gehaltsvorstellung verlangt. Bei einer Lehrstelle, einem
    Praktikum oder einer Aushilfe gibt es keinen Median; dann nennt die
    Aufstellung den Grund statt Beträgen.
    """
    if is_trainee(title):
        return [("Lohn", "kein Betrag"), ("Grund", TRAINEE_HINT)]
    group = occupational_group(title, description)
    if not group:
        # Ohne belegte Berufsgruppe gibt es keinen Median.
        return [("Lohn", "kein Betrag"), ("Grund", NO_GROUP_HINT)]
    step = rounding_step(profile)
    # Der Betrag kommt nie aus dem Inserat: Eine Zahl dort kann eine PLZ sein.
    level = _job_level(profile, title, description)
    median_value, effect = _median_and_cap(
        profile,
        group,
        age_on(profile.get("geburtsdatum"), today),
        level,
        canton,
    )
    if effect == "capped":
        source = (
            f"Berufsgruppe {_GROUP_LABEL.get(group, group)}"
            f" (tiefer als {_EDUCATION_LABEL.get(level, level)})"
        )
    elif effect == "lowered":
        source = (
            f"Median nach Ausbildung {_EDUCATION_LABEL.get(level, level)}"
            f" (tiefer als die Berufsgruppe {_GROUP_LABEL.get(group, group)})"
        )
    else:
        source = f"Berufsgruppe {_GROUP_LABEL.get(group, group)}"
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
    rows = [
        ("Medianlohn", median),
        (
            "Aufrundung",
            (
                f"+CHF {format_chf(rounded - brutto)} auf CHF "
                f"{format_chf(rounded)} (Schritte von CHF {format_chf(step)})"
                if step > 0
                else "keine Aufrundung"
            ),
        ),
        ("Jahreslohn inkl. 13. Monatslohn", f"CHF {format_chf(rounded)}"),
        (
            "Monatslohn (Jahreslohn : 13)",
            f"CHF {format_chf(int(round(rounded / 13)))}",
        ),
    ]
    _low, high = pensum_range(pensum)
    if high < 100:
        rows.append(
            (
                f"Monatslohn bei Pensum {pensum_label(pensum)}",
                f"CHF {format_chf(int(round(rounded / 13 * high / 100)))}",
            )
        )
    return rows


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
    if is_trainee(title):
        return [
            ("Grundlage", f"{DATA_LABEL}, Median des Bruttomonatslohns"),
            ("Stelle", TRAINEE_HINT),
        ]
    level = education_level(profile.get("ausbildung"))
    education_text = str(profile.get("ausbildung") or "").strip()
    # Gruppe und Beleg kommen aus derselben Prüfung.
    proof = group_proof(title, description)
    group = proof["group"]
    age = age_on(profile.get("geburtsdatum"), today)
    region = region_of(canton)
    index = _gender_index(profile)
    _median, effect = (
        (0, "")
        if not group
        else _median_and_cap(profile, group, age, level, canton)
    )
    rows: list[tuple[str, str]] = [
        (
            "Grundlage",
            f"{DATA_LABEL}, Median des Bruttomonatslohns",
        ),
        (
            "Profil: Ausbildung",
            (
                f"«{education_text}» → {_EDUCATION_LABEL.get(level, level)} "
                "(deckelt die Stelle oder senkt den Betrag)"
                if level
                else "keine Angabe – es zählt die Berufsgruppe der Stelle"
            ),
        ),
        (
            "Profil: Geschlecht",
            (
                _GENDER_LABEL[index]
                if index is not None
                else "keine Angabe – Median aller Beschäftigten (Total)"
            ),
        ),
        (
            "Profil: Geburtsdatum",
            (
                f"{str(profile.get('geburtsdatum') or '').strip()} "
                f"({age} Jahre), {age_band_text(age)}"
                + (
                    ""
                    if age_discount(profile, age)
                    else " (kein Zuschlag)"
                )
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
                    " – deckelt den Median, weil die Stelle tiefer liegt"
                    if effect == "capped"
                    else (
                        " – der Median nach Ausbildung liegt tiefer"
                        if effect == "lowered"
                        else " – zählt für den Median"
                    )
                )
                + (
                    f" – Beleg {proof['detail']}"
                    if proof["detail"]
                    else ""
                )
                if group
                else "nicht belegt – der Titel nennt keine bekannte Gruppe, "
                "darum kein Betrag"
            ),
        ),
    ]
    return rows


def _offer_rows(offer: dict[str, Any]) -> list[tuple[str, str]]:
    """Die Rechnung einer Lohnvorstellung: je Zeile eine Angabe mit Wert."""
    rounded = int(offer["rounded"])
    brutto = int(offer["brutto"])
    step = int(offer["step"])
    monthly = int(offer.get("monthly") or round(rounded / 13))
    rows = [
        ("Median im Monat", f"CHF {format_chf(int(offer['median']))}"),
        ("Grundlage", f"{offer['basis']}, {offer['gender']}"),
        ("x 13 Monate", f"CHF {format_chf(brutto)}"),
        (
            "Aufrundung",
            (
                f"+CHF {format_chf(rounded - brutto)} auf CHF "
                f"{format_chf(rounded)} (Schritte von CHF {format_chf(step)})"
                if step > 0
                else "keine Aufrundung"
            ),
        ),
        ("Jahreslohn inkl. 13. Monatslohn", f"CHF {format_chf(rounded)}"),
        ("Monatslohn (Jahreslohn : 13)", f"CHF {format_chf(monthly)}"),
    ]
    if int(offer.get("pensum_high") or 100) < 100:
        rows.append(
            (
                f"Monatslohn bei Pensum {offer.get('pensum_label') or ''}".strip(),
                f"CHF {format_chf(int(offer['monthly_high']))}",
            )
        )
    warning = str(offer.get("rounding_warning") or "")
    if warning:
        rows.append(("Hinweis zur Aufrundung", warning))
    return rows


def _education_caption(
    education_text: str, own: str, offer: dict[str, Any]
) -> str:
    """Beschriftung der Lohnkarte: welche Ausbildung den Median bestimmt."""
    used = str(offer.get("level") or "")
    if own and used and used != own:
        return (
            f"Ihr Profil: «{education_text}» – {_EDUCATION_LABEL.get(own, own)}. "
            f"Die Stelle verlangt {_EDUCATION_LABEL.get(used, used)}: Darum "
            "gilt ihr Median."
        )
    if own:
        return f"Ihr Profil: «{education_text}» – {_EDUCATION_LABEL.get(own, own)}"
    if used:
        return (
            "Ihr Profil nennt keine Ausbildung – es zählt die Ausbildung der "
            f"Stelle ({_EDUCATION_LABEL.get(used, used)})"
        )
    return "Ihr Profil nennt keine Ausbildung – es zählt die Berufsgruppe der Stelle"


def salary_options(
    profile: dict[str, Any],
    title: str = "",
    description: str = "",
    *,
    today: date | None = None,
    canton: str = "",
    pensum: str = "",
) -> list[dict[str, Any]]:
    """Was Sie fordern können: ein Betrag aus dem Median der Stelle.

    Der Betrag ist der tiefere von zwei belegten Medianen: Berufsgruppe und
    Ausbildungsniveau. Eine höhere Ausbildung hebt ihn nie über die Stelle.
    Bei Führungskräften zählt die Stelle, nicht der Abschluss. Darum gibt es
    eine Karte.
    """
    own = education_level(profile.get("ausbildung"))
    education_text = str(profile.get("ausbildung") or "").strip()
    offer = salary_offer(
        profile, title, description, today=today, canton=canton, pensum=pensum
    )
    if offer.get("trainee") or offer.get("unknown"):
        hint = TRAINEE_HINT if offer.get("trainee") else NO_GROUP_HINT
        return [
            {
                "label": "Kein Betrag",
                "caption": hint,
                "amount": "–",
                "rows": [("Grund", hint)],
                "capped": False,
                "lowered": False,
                "group": "",
                "group_label": "",
            }
        ]
    return [
        {
            "label": "Mit Ihrer Ausbildung",
            "caption": _education_caption(education_text, own, offer),
            "amount": f"CHF {format_chf(int(offer['rounded']))}",
            "rows": _offer_rows(offer),
            "capped": bool(offer.get("capped")),
            "lowered": bool(offer.get("lowered")),
            "group": str(offer.get("group") or ""),
            "group_label": str(offer.get("group_label") or ""),
        }
    ]


def salary_note(options: list[dict[str, Any]], pensum: str = "") -> str:
    """Der Hinweis unter den Lohnkarten: Grundlage und die zwei Sonderfälle.

    Nennt die Grundlage, den Fall «die Stelle deckelt die Ausbildung» und den
    Fall «der Median der Ausbildung senkt den Betrag». Dazu das Pensum der
    Anzeige. Beides steht nur da, wenn es für eine Karte gilt.
    """
    note = (
        f"Grundlage sind die Medianlöhne des BFS ({DATA_LABEL}). Der Betrag "
        "ist der tiefere von zwei Medianen: Berufsgruppe der Stelle und "
        "Ausbildungsniveau. Eine höhere Ausbildung hebt den Betrag nicht "
        "über die Stelle. Zahlen aus dem Inserat bestimmen den Betrag nicht: "
        "Sie sind oft eine PLZ. Steht ein Lohn darin, zeigt das Fenster ihn "
        "nur zum Vergleich."
    )
    if any(option.get("capped") for option in options):
        note += (
            " Die Stelle liegt unter dem Niveau Ihrer Ausbildung: Sie können "
            "nicht mehr fordern, als die Stelle hergibt. Darum gilt der Median "
            "der Berufsgruppe der Stelle."
        )
    if any(option.get("lowered") for option in options):
        note += (
            " Der Median Ihrer Ausbildung liegt tiefer als der Median der "
            "Berufsgruppe: Darum gilt der Median der Ausbildung. Er gilt für "
            "alle Berufe mit diesem Abschluss, nicht nur für Ihren."
        )
    # Jede Gruppe fasst viele Berufe zusammen: Der Median der Gruppe ist nie
    # der Lohn eines einzelnen Berufs. Darum steht der Satz immer, wenn der
    # Gruppenmedian gilt.
    broad = next(
        (
            option
            for option in options
            if option.get("group") and not option.get("lowered")
        ),
        None,
    )
    if broad is not None:
        note += (
            f" Der Betrag ist der Median der Berufsgruppe "
            f"«{broad.get('group_label')}», nicht der Lohn Ihres Berufs. Die "
            f"Berufsliste führt {format_chf(_beruf_count(str(broad['group'])))} "
            "Berufe in dieser Gruppe; einzelne davon liegen tiefer oder höher."
        )
    if pensum_range(pensum)[1] < 100:
        note += (
            f" Die Anzeige schreibt ein Pensum von {pensum_label(pensum)} aus. "
            "Der Betrag gilt für 100 %; die eigene Zeile nennt den Lohn bei "
            "diesem Pensum."
        )
    return note


def salary_details(
    profile: dict[str, Any],
    *,
    today: date | None = None,
    canton: str = "",
    pensum: str = "",
) -> list[tuple[str, str]]:
    """Die Angaben, die den Betrag bestimmen: Geschlecht, Alter, Aufrundung.

    Dazu das Erhebungsjahr der Tabellen, das Pensum der Stelle und die Quelle
    jeder Tabelle.
    """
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
        birth_text = f"{birth} ({age} Jahre), {age_band_text(age)}"
        if not age_discount(profile, age):
            birth_text += " (kein Zuschlag)"
    return [
        (
            "Geschlecht",
            (
                _GENDER_LABEL[index]
                if index is not None
                else "keine Angabe – Median aller Beschäftigten (Total)"
            ),
        ),
        ("Geburtsdatum", birth_text),
        (
            "Aufrundung",
            (
                f"auf CHF {format_chf(step)} – Einstellungen > Persönlich > "
                "«Gehalt (aufrunden auf)»"
                if step > 0
                else "keine – das Feld «Gehalt (aufrunden auf)» ist leer"
            ),
        ),
        (
            "Kanton der Stelle",
            (
                f"{canton.upper()} – Region {REGION_LABEL[region]}"
                if region
                else "nicht gesetzt – Median der ganzen Schweiz"
            ),
        ),
        (
            "Pensum der Stelle",
            (
                f"{pensum_label(pensum)} – der Betrag gilt für 100 %"
                if pensum_range(pensum)[1] < 100
                else "100 % oder keine Angabe"
            ),
        ),
        (
            "Datengrundlage",
            f"{DATA_LABEL}, Median des standardisierten Bruttomonatslohns "
            "(Vollzeit) – bfs.admin.ch, OPEN-BY, Quellenangabe Pflicht",
        ),
        # Jede Tabelle mit ihrer Quelle: Das BFS verlangt die Quellenangabe.
        *DATA_SOURCES,
    ]


# Betrag mit Währung: «CHF 6'500», «6'500.–», «7'500 Franken».
_AMOUNT = r"\d{1,3}(?:['’´.\u2009\u202f ]\d{3})+(?:[.,]\d{2})?|\d{4,6}"
_CURRENCY = r"CHF|Fr\.?|SFr\.?|Franken"
_MONEY = re.compile(
    rf"(?:{_CURRENCY})\s*({_AMOUNT})"
    rf"(?:\s*(?:bis|–|—|-)\s*(?:(?:{_CURRENCY})\s*)?({_AMOUNT}))?"
    rf"|({_AMOUNT})\s*(?:{_CURRENCY}|\.–|\.-)"
    rf"(?:\s*(?:bis|–|—|-)\s*({_AMOUNT}))?",
    re.IGNORECASE,
)


def _franken(raw: str) -> int:
    """«6'500» oder «6 500.00» als Zahl; 0, wenn nichts Lesbares übrig ist."""
    text = re.sub(r"[.,]\d{2}$", "", str(raw or "").strip())
    digits = re.sub(r"\D", "", text)
    return int(digits) if digits else 0


def _money_amounts(text: str) -> list[int]:
    """Alle Beträge mit Währung, in der Reihenfolge des Textes.

    Ein Bereich wie «CHF 6'500 – 7'500» ergibt zwei Beträge.
    """
    found: list[int] = []
    for match in _MONEY.finditer(text):
        for group in match.groups():
            value = _franken(group or "")
            if value:
                found.append(value)
    return found


def ad_salary_band(*texts: str | None) -> dict[str, Any] | None:
    """Der Lohn, den die Anzeige selbst nennt – nur als Vergleich.

    Gesucht wird ein Betrag mit Währungszeichen («CHF 6'500», «6'500.–»,
    «7'500 Franken»). Eine blosse Zahl zählt nicht: Sie kann eine PLZ oder
    eine Telefonnummer sein. Liegt ein zweiter, höherer Betrag gleich daneben,
    gilt er als obere Grenze. Ab CHF 25'000 gilt der Betrag als Jahreslohn,
    darunter als Monatslohn. Ohne Betrag bleibt das Ergebnis leer.
    """
    for text in texts:
        plain = plain_ad_text(text)
        if not plain:
            continue
        amounts = _money_amounts(plain)
        for index, value in enumerate(amounts):
            if not 2000 <= value <= 400_000:
                continue
            unit = "Jahr" if value >= 25_000 else "Monat"
            low = high = value
            if index + 1 < len(amounts):
                next_value = amounts[index + 1]
                same_unit = (next_value >= 25_000) == (value >= 25_000)
                if (
                    2000 <= next_value <= 400_000
                    and next_value > value
                    and same_unit
                ):
                    high = next_value
            label = (
                f"CHF {format_chf(low)}"
                if low == high
                else f"CHF {format_chf(low)}–{format_chf(high)}"
            )
            return {
                "low": low,
                "high": high,
                "unit": unit,
                "text": f"{label} im {unit}",
            }
    return None


def salary_comparison(
    profile: dict[str, Any],
    title: str = "",
    description: str = "",
    *,
    pensum: str = "",
    today: date | None = None,
    canton: str = "",
) -> list[tuple[str, str]]:
    """Wie der Lohn der Anzeige zu Ihrer Vorstellung steht – nur als Vergleich.

    Nennt die Anzeige keinen Betrag, bleibt die Liste leer. Der Betrag der
    Vorstellung kommt weiter aus dem Median; die Zahlen der Anzeige bestimmen
    ihn nicht.
    """
    band = ad_salary_band(description, title)
    if band is None or is_trainee(title):
        return []
    if not occupational_group(title, description):
        # Ohne Betrag der Vorstellung gibt es nichts zu vergleichen.
        return []
    offer = salary_offer(
        profile, title, description, today=today, canton=canton, pensum=pensum
    )
    rounded = int(offer["rounded"])
    low = int(band["low"])
    high = int(band["high"])
    if band["unit"] == "Monat":
        yearly_low, yearly_high = low * 13, high * 13
        detail = (
            f"{band['text']}, inklusive 13. Monatslohn CHF "
            f"{format_chf(yearly_low)}"
            + (
                ""
                if yearly_low == yearly_high
                else f"–{format_chf(yearly_high)}"
            )
            + " im Jahr"
        )
    else:
        yearly_low, yearly_high = low, high
        detail = band["text"]
    if rounded < yearly_low:
        verdict = (
            f"Ihre Vorstellung CHF {format_chf(rounded)} liegt unter dem Band "
            "der Anzeige."
        )
    elif rounded > yearly_high:
        verdict = (
            f"Ihre Vorstellung CHF {format_chf(rounded)} liegt über dem Band "
            "der Anzeige."
        )
    else:
        verdict = (
            f"Ihre Vorstellung CHF {format_chf(rounded)} liegt im Band der "
            "Anzeige."
        )
    return [
        ("Lohn in der Anzeige", detail),
        ("Anzeige und Vorstellung", f"{verdict} Der Betrag kommt aus dem Median."),
    ]


def mentions_salary(text: str | None) -> bool:
    """Nennt der Text schon eine Lohnvorstellung oder einen Betrag?"""
    return bool(_SALARY_IN_LETTER.search(str(text or "")))


def salary_needs_amount(checked: bool, amount: str | None) -> bool:
    """Fehlt der Lohnwert, obwohl der Haken gesetzt ist?

    Dann darf kein Entwurf entstehen: Der Brief würde eine Lohnvorstellung
    ankündigen, ohne einen Betrag zu nennen.
    """
    return bool(checked) and not str(amount or "").strip()


def remove_salary_line(letter: str, sentence: str) -> str:
    """Den Lohnsatz wieder aus dem Brief nehmen, samt der leeren Zeile.

    Der Haken in der Vorschau schaltet damit ab. Andere Absätze bleiben, wie
    sie sind.
    """
    text = str(letter or "")
    if not sentence or sentence not in text:
        return text
    text = text.replace(sentence, "")
    # Die Lücke des Satzes wieder schliessen.
    return re.sub(r"\n{3,}", "\n\n", text)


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
