"""Kantone in der Schreibweise von ostjob.ch.

Das Feld «Kantone» filtert die Stellen im Programm; das Portal selbst bekommt
keine Kantonsliste. Damit der Filter greift, muss der Name genau so heissen wie
in den Stellen von ostjob.ch - dort steht etwa «Ticino» statt «Tessin» und
«Genf» statt «Genève». Kuerzel wie «SG» werden auf den Namen ergaenzt.
"""

from __future__ import annotations

import re
import unicodedata

# Die Namen, die ostjob.ch in den Stellen nennt (geprueft ueber die Ortsliste
# des Portals). Die Reihenfolge folgt der amtlichen Kantonsnummer.
CANTONS: tuple[str, ...] = (
    "Zürich",
    "Bern",
    "Luzern",
    "Uri",
    "Schwyz",
    "Obwalden",
    "Nidwalden",
    "Glarus",
    "Zug",
    "Freiburg",
    "Solothurn",
    "Basel-Stadt",
    "Basel-Landschaft",
    "Schaffhausen",
    "Appenzell Ausserrhoden",
    "Appenzell Innerrhoden",
    "St. Gallen",
    "Graubünden",
    "Aargau",
    "Thurgau",
    "Ticino",
    "Waadt",
    "Wallis",
    "Neuenburg",
    "Genf",
    "Jura",
)

CANTON_CODES: dict[str, str] = {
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
    "TI": "Ticino",
    "VD": "Waadt",
    "VS": "Wallis",
    "NE": "Neuenburg",
    "GE": "Genf",
    "JU": "Jura",
}

# Weitere Schreibweisen, die Nutzer eintippen - deutsch, franzoesisch,
# italienisch und gelaeufige Abkuerzungen.
_EXTRA_ALIASES: dict[str, str] = {
    "sankt gallen": "St. Gallen",
    "saint gallen": "St. Gallen",
    "st gallen": "St. Gallen",
    "appenzell a rh": "Appenzell Ausserrhoden",
    "appenzell i rh": "Appenzell Innerrhoden",
    "basel stadt": "Basel-Stadt",
    "basel landschaft": "Basel-Landschaft",
    "berne": "Bern",
    "lucerne": "Luzern",
    "fribourg": "Freiburg",
    "friburgo": "Freiburg",
    "soleure": "Solothurn",
    "soletta": "Solothurn",
    "glaris": "Glarus",
    "grisons": "Graubünden",
    "grigioni": "Graubünden",
    "ticino": "Ticino",
    "tessin": "Ticino",
    "vaud": "Waadt",
    "losanna": "Waadt",
    "valais": "Wallis",
    "vallese": "Wallis",
    "neuchatel": "Neuenburg",
    "geneve": "Genf",
    "ginevra": "Genf",
    "giura": "Jura",
    "argovia": "Aargau",
    "turgovia": "Thurgau",
    "sciaffusa": "Schaffhausen",
    "svitto": "Schwyz",
    "obvaldo": "Obwalden",
    "nidvaldo": "Nidwalden",
    "lucerna": "Luzern",
    "zugo": "Zug",
    "san gallo": "St. Gallen",
}


def _fold(value: str) -> str:
    """Vergleichsform: ohne Akzente, Satzzeichen und doppelte Leerzeichen."""
    text = unicodedata.normalize("NFKD", str(value).lower())
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


ALIASES: dict[str, str] = {_fold(name): name for name in CANTONS}
ALIASES.update({_fold(alias): name for alias, name in _EXTRA_ALIASES.items()})


def resolve_cantons(value: str) -> tuple[list[str], list[str]]:
    """Eingabe in ostjob-Namen uebersetzen.

    Liefert die erkannten Kantone in der Reihenfolge der Eingabe (ohne Doppel)
    und die nicht erkannten Teile im Original. Klammern wie «(SG)» stoeren
    nicht; Kuerzel und Schreibweisen werden ergaenzt.
    """
    names: list[str] = []
    unknown: list[str] = []
    for part in re.split(r"[,;\n]", str(value or "")):
        text = re.sub(r"\([^)]*\)", "", part).strip()
        if not text:
            continue
        canonical = CANTON_CODES.get(text.upper()) or ALIASES.get(_fold(text))
        if canonical:
            if canonical not in names:
                names.append(canonical)
        elif text not in unknown:
            unknown.append(text)
    return names, unknown


def canonical_cantons(value: str) -> str:
    """Eingabe als kommagetrennte Liste in der Schreibweise von ostjob.ch."""
    names, unknown = resolve_cantons(value)
    return ", ".join(names + unknown)
