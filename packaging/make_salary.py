"""Erzeugt die Lohn-Tabellen in ``core/salary.py`` aus den BFS-Dateien.

Quelle: Bundesamt für Statistik (BFS), Schweizerische Lohnstrukturerhebung
(LSE). Lizenz OPEN-BY: freie Nutzung, Quellenangabe ist Pflicht. Drei Dateien
liefern die Zahlen:

* ``px-x-0304010000_202`` – Median nach Grossregion, Ausbildung, beruflicher
  Stellung und Geschlecht. Daraus kommen ``EDUCATION_MEDIAN``,
  ``REGION_MEDIAN`` und ``OVERALL``.
* ``px-x-0304010000_205`` – Median nach Grossregion, Berufsgruppe, Alter und
  Geschlecht. Daraus kommt ``MEDIAN_MONTHLY``.
* ``T17`` – Median nach Berufsgruppe (CH-ISCO-19), Lebensalter und
  Geschlecht. Daraus kommen die Untergruppen ``13`` (Kader in Produktion und
  Technik), ``14`` (Kader im Handel), ``22`` (Gesundheitsberufe), ``31``
  (technische Fachkräfte), ``32`` (Assistenzberufe im Gesundheitswesen),
  ``33`` (kaufmännische Fachkräfte), ``34`` (soziale und juristische
  Fachkräfte), ``53`` (Betreuungsberufe) und ``91`` (Reinigung) für
  ``MEDIAN_MONTHLY``.
  Die Datei ist eine Excel-Tabelle.

Aufruf (Entwicklungsrechner, braucht Netzzugang):

    python packaging/make_salary.py --source ~/Downloads/lse24 --year 2024

Die Rohdateien lädt man auf bfs.admin.ch herunter (STAT-TAB als PX, T9_b und
T17 als xlsx). Das Skript erkennt sie am Inhalt, nicht am Dateinamen. Es schreibt die
fünf Tabellen, ``DATA_YEAR`` und das Jahr in den Texten; die Spalten von T9_b
prüft es am Gesamtmedian der PX-Datei. Mit ``--check`` schreibt es nichts und
meldet nur, ob die Tabellen zur Datei passen.

Die Stände der Tabellen ändern sich mit jeder Veröffentlichung: ``--stand``
gilt für die beiden STAT-TAB-Tabellen, ``--stand-age`` für T9_b. Ohne Angabe
bleiben die Stände stehen, und das Skript erinnert daran.
"""

from __future__ import annotations

import argparse
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
SALARY = ROOT / "src" / "autoapplication" / "core" / "salary.py"

# Kennung der Tabellen in der PX-Datei (Zeile MATRIX=).
MATRIX_EDUCATION = "px-x-0304010000_202"
MATRIX_GROUP = "px-x-0304010000_205"

# Schlüssel im Code und die Beschriftung im Kommentar.
GROUP_LABELS = {
    "12": "Führungskräfte im kaufmännischen Bereich",
    "13": "Führungskräfte in Produktion und spezialisierten Dienstleistungen",
    "31": "technische Fachkräfte",
    "32": "Assistenzberufe im Gesundheitswesen",
    "14": "Kader im Handel und Gastgewerbe",
    "22": "Gesundheitsberufe",
    "24": "Betriebswirte und vergleichbare Spezialisten",
    "34": "soziale und juristische Fachkräfte",
    "53": "Betreuungsberufe",
    "51": "Berufe im Bereich personenbezogener Dienstleistungen",
    "52": "Verkaufskräfte",
    "33": "kaufmännische Fachkräfte",
    "91": "Reinigung",
    "1": "Führungskräfte",
    "2": "akademische Berufe",
    "3": "Technik und gleichrangige Berufe",
    "4": "Büro und Verwaltung",
    "5": "Dienstleistung und Verkauf",
    "6": "Land- und Forstwirtschaft",
    "7": "Handwerk und verwandte Berufe",
    "8": "Anlagen- und Maschinenbedienung",
    "9": "Hilfsarbeit",
}
# Reihenfolge in der Zieldatei: Hauptgruppe, darunter ihre Untergruppe.
GROUP_ORDER = (
    "1", "12", "13", "14", "2", "22", "24", "3", "31", "32", "33", "34", "4",
    "5", "51", "52", "53", "6", "7", "8", "9", "91",
)
# Untergruppen aus T17 und ihre Zeile in der Tabelle.
SUBGROUP_CODES = (
    "12", "13", "14", "22", "24", "31", "32", "33", "34", "51", "52",
    "53", "91",
)
EDUCATION_LABELS = {
    "Universitäre Hochschule (UNI,ETH)": ("uni", "Universität, ETH"),
    "Fachhochschule (FH), Pädagogische Hochschule (PH) oder gleichwertige Ausbildung": (
        "fh",
        "Fachhochschule, Pädagogische Hochschule",
    ),
    "Höhere Berufsausbildung mit eidgenössischem Fachausweis": (
        "fachausweis",
        "höhere Berufsausbildung mit eidg. Fachausweis",
    ),
    "Lehrpatent": ("lehrpatent", "Lehrpatent"),
    "Gymnasiale Maturität, Berufsmaturität": (
        "matur",
        "gymnasiale oder berufliche Maturität",
    ),
    "Abgeschlossene Berufsausbildung": (
        "efz",
        "abgeschlossene Berufsausbildung (EFZ, EBA)",
    ),
    "Unternehmensinterne Ausbildung": ("intern", "unternehmensinterne Ausbildung"),
    "Obligatorische Schule, ohne abgeschlossene Berufsausbildung": (
        "obligatorisch",
        "ohne abgeschlossene Berufsausbildung",
    ),
}
REGION_LABELS = {
    "Région lémanique": ("1", "Région lémanique: GE, VD, VS"),
    "Espace Mittelland": ("2", "Espace Mittelland: BE, FR, SO, NE, JU"),
    "Nordwestschweiz": ("3", "Nordwestschweiz: BS, BL, AG"),
    "Zürich": ("4", "Zürich: ZH"),
    "Ostschweiz": ("5", "Ostschweiz: SG, TG, AR, AI, GL, GR, SH"),
    "Zentralschweiz": ("6", "Zentralschweiz: LU, UR, SZ, OW, NW, ZG"),
    "Ticino": ("7", "Ticino: TI"),
}
# Quellenangabe je Tabelle: Beschriftung und Text mit Platzhaltern.
SOURCE_ROWS = (
    (
        "Quelle Berufsgruppe",
        "BFS, LSE {year}, Tabelle px-x-0304010000_205 «Monatlicher Bruttolohn "
        "nach Grossregion, Berufsgruppe, Alter und Geschlecht», Stand {stand}",
    ),
    (
        "Quelle Ausbildung und Region",
        "BFS, LSE {year}, Tabelle px-x-0304010000_202 «Monatlicher Bruttolohn "
        "nach Grossregion, Ausbildung, beruflicher Stellung und Geschlecht», "
        "Stand {stand}",
    ),
    (
        "Quelle Altersband",
        "BFS, LSE {year}, Tabelle T9_b «Monatlicher Bruttolohn (Zentralwert "
        "und Quartilbereich) nach Lebensalter, beruflicher Stellung und "
        "Geschlecht», Stand {stand_age}",
    ),
    (
        "Quelle Untergruppe",
        "BFS, LSE {year}, Tabelle T17 «Monatlicher Bruttolohn nach "
        "Berufsgruppen, Lebensalter und Geschlecht» – Kader, kaufmännische "
        "Fachkräfte, Gesundheitsberufe, Assistenzberufe im Gesundheitswesen, "
        "soziale und juristische Fachkräfte, Betreuungsberufe, Reinigung; "
        "Stand {stand_sub}",
    ),
)

# Zeilen in T9_b und das Altersband im Code.
AGE_ROWS = (
    ("Unter 20", "unter 20"),
    ("20 - 29", "20-29"),
    ("30 - 39", "30-39"),
    ("40 - 49", "40-49"),
    ("50 - 64", "50-64"),
    ("Über 64", "über 64"),
)

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"

# Der Block mit den Quellenzeilen in der Zieldatei.
SOURCES_PATTERN = r"DATA_SOURCES: tuple\[tuple\[str, str\], \.\.\.\] = \(.*?\n\)"

WIDTH = 79


def read_px(path: Path) -> tuple[dict[tuple[tuple[str, str], ...], str], int]:
    """Zellen einer PX-Datei: Schlüssel aus allen Merkmalen, Wert als Text.

    Die Datei nennt «ANSI», ist aber je nach Ausgabe UTF-8. Beide Zeichensätze
    werden gelesen. Der zweite Rückgabewert ist die Zahl der Merkmale.
    """
    raw = path.read_bytes()
    text = ""
    for encoding in ("utf-8", "iso-8859-15"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if not text:
        raise SystemExit(f"{path.name}: Zeichensatz nicht lesbar")

    def names(keyword: str) -> list[str]:
        found = re.search(rf"^{keyword}=(.*?);", text, re.M | re.S)
        return re.findall(r'"((?:[^"]|"")*)"', found.group(1)) if found else []

    variables = names("STUB") + names("HEADING")
    if not variables:
        raise SystemExit(f"{path.name}: keine Merkmale gefunden")
    values: dict[str, list[str]] = {}
    for variable in variables:
        found = re.search(
            rf'^VALUES\("?{re.escape(variable)}"?\)=(.*?);', text, re.M | re.S
        )
        if found is None:
            raise SystemExit(f"{path.name}: Werte für «{variable}» fehlen")
        values[variable] = re.findall(r'"((?:[^"]|"")*)"', found.group(1))

    data = re.search(r"^DATA=\s*(.*?);", text, re.M | re.S)
    if data is None:
        raise SystemExit(f"{path.name}: keine Daten gefunden")
    cells = data.group(1).split()
    sizes = [len(values[variable]) for variable in variables]
    total = 1
    for size in sizes:
        total *= size
    if total != len(cells):
        raise SystemExit(f"{path.name}: {len(cells)} Zellen, {total} erwartet")

    index: dict[tuple[tuple[str, str], ...], str] = {}
    for number, cell_value in enumerate(cells):
        digits = []
        rest = number
        for size in reversed(sizes):
            digits.append(rest % size)
            rest //= size
        digits.reverse()
        key = tuple(
            sorted(
                (variable, values[variable][digit])
                for variable, digit in zip(variables, digits)
            )
        )
        index[key] = cell_value
    return index, len(variables)


def cell(index: dict, count: int, **want: str) -> str:
    """Zelle mit allen Merkmalen. Fehlt eines, ist das ein Fehler."""
    if len(want) != count:
        raise SystemExit(f"Merkmale unvollständig: {sorted(want)}")
    try:
        return index[tuple(sorted(want.items()))]
    except KeyError:
        raise SystemExit(f"Wert fehlt: {want}") from None


def number(value: str) -> int:
    """«6'500» oder «[5000]» als Zahl; bricht bei «*» ab."""
    text = str(value or "").replace("'", "").replace(" ", "").strip("[]")
    if not text or text == "*":
        raise SystemExit("Zahl fehlt in der Tabelle (Zeichen «*» oder leer)")
    try:
        return int(round(float(text)))
    except ValueError:
        raise SystemExit(f"«{value}» ist keine Zahl") from None


def read_education(index: dict, count: int, year: str, region: str) -> tuple[int, int]:
    """Median (Frauen, Männer) eines Ausbildungsniveaus in einer Grossregion."""
    return (
        number(cell(index, count, Jahr=year, Grossregion=region,
                    Ausbildung="Ausbildung - Total",
                    **{"Berufliche Stellung": "Berufliche Stellung - Total"},
                    Geschlecht="Frauen",
                    **{"Zentralwert und andere Perzentile": "Zentralwert"})),
        number(cell(index, count, Jahr=year, Grossregion=region,
                    Ausbildung="Ausbildung - Total",
                    **{"Berufliche Stellung": "Berufliche Stellung - Total"},
                    Geschlecht="Männer",
                    **{"Zentralwert und andere Perzentile": "Zentralwert"})),
    )


def build_education(index: dict, count: int, year: str) -> dict[str, tuple[int, int]]:
    table = {}
    for label, (key, _comment) in EDUCATION_LABELS.items():
        table[key] = (
            number(cell(index, count, Jahr=year, Grossregion="Schweiz",
                        Ausbildung=label,
                        **{"Berufliche Stellung": "Berufliche Stellung - Total"},
                        Geschlecht="Frauen",
                        **{"Zentralwert und andere Perzentile": "Zentralwert"})),
            number(cell(index, count, Jahr=year, Grossregion="Schweiz",
                        Ausbildung=label,
                        **{"Berufliche Stellung": "Berufliche Stellung - Total"},
                        Geschlecht="Männer",
                        **{"Zentralwert und andere Perzentile": "Zentralwert"})),
        )
    return table


def build_regions(index: dict, count: int, year: str) -> dict[str, dict[str, tuple[int, int]]]:
    table = {}
    for label, (key, _comment) in REGION_LABELS.items():
        row = {"total": read_education(index, count, year, label)}
        for level, (level_key, _text) in EDUCATION_LABELS.items():
            row[level_key] = (
                number(cell(index, count, Jahr=year, Grossregion=label,
                            Ausbildung=level,
                            **{"Berufliche Stellung": "Berufliche Stellung - Total"},
                            Geschlecht="Frauen",
                            **{"Zentralwert und andere Perzentile": "Zentralwert"})),
                number(cell(index, count, Jahr=year, Grossregion=label,
                            Ausbildung=level,
                            **{"Berufliche Stellung": "Berufliche Stellung - Total"},
                            Geschlecht="Männer",
                            **{"Zentralwert und andere Perzentile": "Zentralwert"})),
            )
        table[key] = row
    return table


def build_groups(index: dict, count: int, year: str) -> dict[str, tuple[int, int, int]]:
    labels = []
    for key in index:
        for variable, value in key:
            if variable == "Berufsgruppe" and re.match(r"^\d ", value):
                labels.append(value)
    if not labels:
        raise SystemExit("Berufsgruppen fehlen in der Tabelle")
    table = {}
    for label in sorted(set(labels)):
        # Total ist der Median aller Beschäftigten der Gruppe. Das Mittel von
        # Frauen und Männern ist etwas anderes, wenn die Gruppen ungleich
        # besetzt sind; darum wird der Totalwert mitgelesen.
        table[label[0]] = (
            number(cell(index, count, Jahr=year, Grossregion="Schweiz",
                        Berufsgruppe=label,
                        **{"Lebensalter": "Lebensalter - Total"},
                        Geschlecht="Frauen",
                        **{"Zentralwert und andere Perzentile": "Zentralwert"})),
            number(cell(index, count, Jahr=year, Grossregion="Schweiz",
                        Berufsgruppe=label,
                        **{"Lebensalter": "Lebensalter - Total"},
                        Geschlecht="Männer",
                        **{"Zentralwert und andere Perzentile": "Zentralwert"})),
            number(cell(index, count, Jahr=year, Grossregion="Schweiz",
                        Berufsgruppe=label,
                        **{"Lebensalter": "Lebensalter - Total"},
                        Geschlecht="Geschlecht - Total",
                        **{"Zentralwert und andere Perzentile": "Zentralwert"})),
        )
    return table


def build_subgroups(path: Path, year: str) -> dict[str, tuple[int, int, int]]:
    """Median (Frauen, Männer, Total) der Untergruppen aus T17.

    Die Spalten stehen fest: Code, Beschriftung, Total, Frauen, Männer. Der
    Gesamtmedian der Zeile TOTAL wird gegen den Wert der PX-Datei geprüft,
    damit keine fremde Tabelle durchrutscht.
    """
    rows = read_xlsx_rows(path, year)
    table = {}
    for code in SUBGROUP_CODES:
        row = next(
            (
                candidate
                for candidate in rows
                if str(candidate.get(0, "")).strip() == code
            ),
            None,
        )
        if row is None:
            raise SystemExit(f"{path.name}: Zeile «{code}» fehlt")
        table[code] = (number(row.get(4)), number(row.get(5)), number(row.get(3)))
    return table


def _sheet_file(archive: zipfile.ZipFile, name: str) -> str:
    """Pfad des Tabellenblatts mit diesem Namen in der Arbeitsmappe."""
    workbook = ElementTree.fromstring(archive.read("xl/workbook.xml"))
    targets = {}
    for relation in ElementTree.fromstring(
        archive.read("xl/_rels/workbook.xml.rels")
    ):
        targets[relation.get("Id")] = relation.get("Target") or ""
    for sheet in workbook.iter(f"{NS}sheet"):
        if sheet.get("name") != name:
            continue
        target = targets[sheet.get(f"{REL_NS}id")]
        return target.lstrip("/") if target.startswith("/") else f"xl/{target}"
    raise SystemExit(f"Blatt «{name}» fehlt in {archive.filename}")


def _shared_strings(archive: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in archive.namelist():
        return []
    root = ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))
    return [
        "".join(part.text or "" for part in item.iter(f"{NS}t"))
        for item in root.iter(f"{NS}si")
    ]


def read_xlsx_rows(path: Path, sheet: str) -> list[dict[int, object]]:
    """Zeilen eines Blatts: Spaltennummer (ab 0) und Wert."""
    with zipfile.ZipFile(path) as archive:
        shared = _shared_strings(archive)
        root = ElementTree.fromstring(archive.read(_sheet_file(archive, sheet)))
    rows: list[dict[int, object]] = []
    for element in root.iter(f"{NS}row"):
        row: dict[int, object] = {}
        for item in element.iter(f"{NS}c"):
            found = re.match(r"[A-Z]+", item.get("r") or "")
            if found is None:
                continue
            column = 0
            for char in found.group(0):
                column = column * 26 + ord(char) - 64
            kind = item.get("t")
            value = item.find(f"{NS}v")
            if kind == "s" and value is not None:
                row[column - 1] = shared[int(value.text or 0)]
            elif kind == "inlineStr":
                text = item.find(f"{NS}is")
                row[column - 1] = (
                    "".join(part.text or "" for part in text.iter(f"{NS}t"))
                    if text is not None
                    else ""
                )
            elif value is not None and value.text:
                try:
                    row[column - 1] = int(round(float(value.text)))
                except ValueError:
                    row[column - 1] = value.text
        rows.append(row)
    return rows


def build_ages(
    path: Path, year: str, overall: tuple[int, int]
) -> dict[str, tuple[int, int]]:
    """Median je Altersband aus T9_b.

    Die Spalten der Mediane stehen nicht an einer festen Stelle. Sie werden
    über den Gesamtmedian gefunden: Die Zeile TOTAL muss in der Spalte für
    Frauen den Wert der PX-Datei nennen, ebenso für Männer. Sonst bricht das
    Skript ab und überträgt keine Zahl.
    """
    rows = read_xlsx_rows(path, year)
    total = next(
        (row for row in rows if str(row.get(0, "")).strip().upper() == "TOTAL"),
        None,
    )
    if total is None:
        raise SystemExit(f"{path.name}: Zeile TOTAL fehlt")
    columns = []
    for value in overall:
        found = [
            column
            for column, cell_value in total.items()
            if column > 0 and cell_value == value
        ]
        if len(found) != 1:
            raise SystemExit(
                f"{path.name}: Spalte für den Median {value} ist nicht "
                "eindeutig – Aufbau der Tabelle prüfen"
            )
        columns.append(found[0])
    if columns[0] >= columns[1]:
        raise SystemExit(
            f"{path.name}: die Spalte für Frauen steht nicht vor der für Männer"
        )

    table = {}
    for prefix, band in AGE_ROWS:
        row = next(
            (
                candidate
                for candidate in rows
                if re.sub(r"\s+", " ", str(candidate.get(0, ""))).strip()
                .startswith(prefix)
            ),
            None,
        )
        if row is None:
            raise SystemExit(f"{path.name}: Zeile «{prefix}» fehlt")
        table[band] = (
            number(row.get(columns[0])),
            number(row.get(columns[1])),
        )
    return table


def wrap(entries: list[str], indent: str) -> list[str]:
    """Einträge so umbrechen, dass keine Zeile breiter als WIDTH wird."""
    lines: list[str] = []
    current = ""
    for entry in entries:
        candidate = f"{current} {entry}" if current else entry
        if current and len(indent) + len(candidate) > WIDTH:
            lines.append(indent + current)
            current = entry
        else:
            current = candidate
    if current:
        lines.append(indent + current)
    return lines


def wrap_text(text: str, width: int) -> list[str]:
    """Einen Text in Stücke von höchstens ``width`` Zeichen teilen."""
    chunks: list[str] = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}" if current else word
        if current and len(candidate) > width:
            chunks.append(current)
            current = word
        else:
            current = candidate
    if current:
        chunks.append(current)
    return chunks


def current_stands(text: str) -> tuple[str, str, str, str]:
    """Die vier Stände, die jetzt in ``DATA_SOURCES`` stehen."""
    block = re.search(SOURCES_PATTERN, text, re.S)
    if block is None:
        raise SystemExit("DATA_SOURCES nicht gefunden")
    found = re.findall(r"\d{2}\.\d{2}\.\d{4}", block.group(0))
    if len(found) not in (3, len(SOURCE_ROWS)):
        raise SystemExit("Die Stände in DATA_SOURCES sind nicht lesbar")
    # Eine ältere Datei hat noch keine Zeile für T17.
    return found[0], found[1], found[2], found[3] if len(found) > 3 else ""


def render_sources(year: str, stands: tuple[str, str, str, str]) -> str:
    """Die Quellenzeilen mit Erhebungsjahr und Stand.

    Jede Zeile nennt ihre Tabelle, damit die Quellenangabe des BFS stimmt.
    """
    lines = ["DATA_SOURCES: tuple[tuple[str, str], ...] = ("]
    for (label, template), date in zip(SOURCE_ROWS, stands):
        lines.append("    (")
        lines.append(f'        "{label}",')
        text = template.format(
            year=year, stand=date, stand_age=date, stand_sub=date
        )
        chunks = wrap_text(text, 68)
        for number, chunk in enumerate(chunks):
            # Das Leerzeichen steht im Text, damit die Teile zusammenkleben;
            # das Komma steht hinter der schliessenden Anführung.
            if number == len(chunks) - 1:
                lines.append(f'        "{chunk}",')
            else:
                lines.append(f'        "{chunk} "')
        lines.append("    ),")
    lines.append(")")
    return "\n".join(lines)


def render_groups(table: dict[str, tuple[int, int, int]]) -> str:
    lines = ["MEDIAN_MONTHLY: dict[str, tuple[int, int, int]] = {"]
    for key in GROUP_ORDER:
        women, men, total = table[key]
        lines.append(
            f'    "{key}": ({women}, {men}, {total}),  # {GROUP_LABELS[key]}'
        )
    lines.append("}")
    return "\n".join(lines)


def render_education(table: dict[str, tuple[int, int]]) -> str:
    lines = ["EDUCATION_MEDIAN: dict[str, tuple[int, int]] = {"]
    for label, (key, comment) in EDUCATION_LABELS.items():
        women, men = table[key]
        lines.append(f'    "{key}": ({women}, {men}),  # {comment}')
    lines.append("}")
    return "\n".join(lines)


def render_regions(table: dict[str, dict[str, tuple[int, int]]]) -> str:
    lines = ["REGION_MEDIAN: dict[str, dict[str, tuple[int, int]]] = {"]
    for label, (key, comment) in REGION_LABELS.items():
        lines.append(f"    # {comment}")
        entries = []
        row = table[key]
        for name in ("total",) + tuple(
            level_key for level_key, _text in EDUCATION_LABELS.values()
        ):
            women, men = row[name]
            entries.append(f'"{name}": ({women}, {men}),')
        lines.append(f'    "{key}": {{')
        lines.extend(wrap(entries, "        "))
        lines.append("    },")
    lines.append("}")
    return "\n".join(lines)


def render_ages(table: dict[str, tuple[int, int]]) -> str:
    lines = ["AGE_MEDIAN = {"]
    for _prefix, band in AGE_ROWS:
        women, men = table[band]
        lines.append(f'    "{band}": ({women}, {men}),')
    lines.append("}")
    return "\n".join(lines)


def replace_block(text: str, pattern: str, replacement: str) -> str:
    """Einen Block der Datei durch neuen Text ersetzen.

    Mehrzeilig (``re.S``) und Anker je Zeile (``re.M``): Damit trifft
    ``^OVERALL`` auch mitten in der Datei.
    """
    new, count = re.subn(
        pattern, lambda _match: replacement, text, count=1, flags=re.S | re.M
    )
    if count != 1:
        raise SystemExit(f"Muster nicht gefunden: {pattern[:40]}…")
    return new


def update_stands(text: str, stand: str, stand_age: str, stand_sub: str = "") -> str:
    """Die Stände aller Quellenangaben ersetzen, wenn angegeben.

    Jeder Stand gehört zu der Tabelle, die kurz davor steht. Darum entscheidet
    die nächste Tabellenkennung vor der Zeile – nicht die Reihenfolge.
    """
    dates = {
        "px-x-0304010000_202": stand,
        "px-x-0304010000_205": stand,
        "T9_b": stand_age,
        "Tabelle T17": stand_sub,
    }

    def replace(match: re.Match[str]) -> str:
        before = text[max(0, match.start() - 260):match.start()]
        near = [
            (before.rfind(anchor), value)
            for anchor, value in dates.items()
            if value and anchor in before
        ]
        if not near:
            return match.group(0)
        return f"Stand {max(near)[1]}"

    return re.sub(r"Stand \d{2}\.\d{2}\.\d{4}", replace, text)


def has_age_row(path: Path, year: str) -> bool:
    """Nennt das Blatt ein Altersband? So ist T9_b erkannt."""
    try:
        rows = read_xlsx_rows(path, year)
    except (KeyError, zipfile.BadZipFile, ElementTree.ParseError):
        return False
    return any(
        re.sub(r"\s+", " ", str(row.get(0, ""))).strip().startswith("Unter 20")
        for row in rows
    )


def has_subgroup_row(path: Path, year: str) -> bool:
    """Nennt das Blatt die Zeile «14»? So ist T17 erkannt."""
    try:
        rows = read_xlsx_rows(path, year)
    except (KeyError, zipfile.BadZipFile, ElementTree.ParseError):
        return False
    return any(str(row.get(0, "")).strip() == "14" for row in rows)


def find_files(source: Path, year: str) -> dict[str, Path]:
    """Die drei BFS-Dateien im Ordner finden – erkannt am Inhalt."""
    found: dict[str, Path] = {}
    for path in sorted(source.iterdir()):
        if not path.is_file():
            continue
        head = path.open("rb").read(2048).decode("utf-8", "replace")
        if f'MATRIX="{MATRIX_EDUCATION}"' in head:
            found["education"] = path
        elif f'MATRIX="{MATRIX_GROUP}"' in head:
            found["group"] = path
        elif zipfile.is_zipfile(path):
            try:
                with zipfile.ZipFile(path) as archive:
                    workbook = ElementTree.fromstring(
                        archive.read("xl/workbook.xml")
                    )
            except (KeyError, zipfile.BadZipFile):
                continue
            names = [sheet.get("name") for sheet in workbook.iter(f"{NS}sheet")]
            if year in names and has_subgroup_row(path, year):
                found["subgroup"] = path
            elif year in names and has_age_row(path, year):
                found["age"] = path
    missing = [
        key
        for key in ("education", "group", "age", "subgroup")
        if key not in found
    ]
    if missing:
        raise SystemExit(
            f"Datei fehlt in {source}: " + ", ".join(missing) + f" (Jahr {year}?)"
        )
    return found


def rewrite(
    text: str, year: str, tables: dict, stand: str, stand_age: str, stand_sub: str
) -> str:
    # Die Stände gehören zu den Tabellen. Ohne Angabe bleiben sie stehen.
    dates = list(current_stands(text))
    if stand:
        dates[0] = dates[1] = stand
    if stand_age:
        dates[2] = stand_age
    if stand_sub:
        dates[3] = stand_sub
    if not dates[3]:
        raise SystemExit(
            "Stand der Tabelle T17 fehlt: --stand-sub angeben (z. B. 24.02.2026)"
        )
    text = update_stands(text, dates[0], dates[2], dates[3])
    text = replace_block(
        text,
        SOURCES_PATTERN,
        render_sources(year, (dates[0], dates[1], dates[2], dates[3])),
    )
    text = replace_block(
        text,
        r"MEDIAN_MONTHLY: dict\[str, tuple\[int, int, int\]\] = \{.*?\n\}",
        render_groups(tables["groups"]),
    )
    text = replace_block(
        text,
        r"EDUCATION_MEDIAN: dict\[str, tuple\[int, int\]\] = \{.*?\n\}",
        render_education(tables["education"]),
    )
    text = replace_block(
        text,
        r"REGION_MEDIAN: dict\[str, dict\[str, tuple\[int, int\]\]\] = \{.*?\n\}",
        render_regions(tables["regions"]),
    )
    text = replace_block(
        text,
        r"AGE_MEDIAN = \{.*?\n\}",
        render_ages(tables["ages"]),
    )
    text = replace_block(
        text,
        r"^OVERALL = \(\d+, \d+\)$",
        f"OVERALL = ({tables['overall'][0]}, {tables['overall'][1]})",
    )
    text = replace_block(text, r"^DATA_YEAR = \d{4}$", f"DATA_YEAR = {year}")
    # Die Texte nennen das Erhebungsjahr ebenfalls.
    text = re.sub(r"LSE \d{4}", f"LSE {year}", text)
    text = re.sub(r"Lohnstrukturerhebung \d{4}", f"Lohnstrukturerhebung {year}", text)
    return update_stands(text, stand, stand_age, stand_sub)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Lohn-Tabellen in core/salary.py aus den BFS-Dateien bauen."
    )
    parser.add_argument(
        "--source",
        type=Path,
        default=Path("."),
        help="Ordner mit den BFS-Dateien (PX und T9_b.xlsx).",
    )
    parser.add_argument(
        "--year", default="2024", help="Erhebungsjahr, z. B. 2024."
    )
    parser.add_argument(
        "--file", type=Path, default=SALARY, help="Zieldatei."
    )
    parser.add_argument(
        "--stand",
        default="",
        help="Stand der STAT-TAB-Tabellen, z. B. 29.04.2026.",
    )
    parser.add_argument(
        "--stand-age",
        dest="stand_age",
        default="",
        help="Stand der Tabelle T9_b, z. B. 25.11.2025.",
    )
    parser.add_argument(
        "--stand-sub",
        dest="stand_sub",
        default="",
        help="Stand der Tabelle T17, z. B. 24.02.2026.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Nur prüfen, ob die Datei zu den BFS-Daten passt.",
    )
    args = parser.parse_args()

    files = find_files(args.source, args.year)
    education_index, education_count = read_px(files["education"])
    group_index, group_count = read_px(files["group"])
    overall = read_education(education_index, education_count, args.year, "Schweiz")
    tables = {
        "overall": overall,
        "groups": {
            **build_groups(group_index, group_count, args.year),
            **build_subgroups(files["subgroup"], args.year),
        },
        "education": build_education(education_index, education_count, args.year),
        "regions": build_regions(education_index, education_count, args.year),
        "ages": build_ages(files["age"], args.year, overall),
    }

    old = args.file.read_text(encoding="utf-8")
    new = rewrite(
        old, args.year, tables, args.stand, args.stand_age, args.stand_sub
    )
    if new == old:
        print(f"{args.file.name}: unverändert ({args.year}).")
        return 0
    if args.check:
        print(f"{args.file.name}: weicht ab ({args.year}).")
        return 1
    args.file.write_text(new, encoding="utf-8")
    print(
        f"{args.file.name}: Tabellen für {args.year} geschrieben – "
        f"Gesamtmedian {overall[0]} / {overall[1]}."
    )
    if not args.stand or not args.stand_age or not args.stand_sub:
        print(
            "Hinweis: Die Stände der Quellenzeilen sind unverändert. "
            "Mit --stand und --stand-age nachtragen."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
