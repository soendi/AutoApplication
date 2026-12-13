"""Schreibt ``src/autoapplication/data/berufe.csv`` aus der Berufsliste des SGB.

Die Berufsliste ordnet jedem Beruf eine Berufsgruppe der Schweizer
Berufsnomenklatur CH-ISCO-19 zu. Der Lohnrechner des SGB braucht diese
Zuordnung; die App braucht sie auch: Aus dem Namen im Titel wird so eine
Berufsgruppe und damit ein belegter Median.

Quelle: SGB, «Alle Berufe Lohnrechner», Stand 22.05.2023,
https://www.sgb.ch/fileadmin/redaktion/docs/lohnrechner/Alle_Berufe_Lohnrechner.xlsx
Die Liste beruht auf der CH-ISCO-19 des BFS (OPEN-BY, Quellenangabe ist
Pflicht).

Aufruf:

    python packaging/make_berufe.py --source /tmp/sgb.xlsx
    python packaging/make_berufe.py --source /tmp/sgb.xlsx --check

``--check`` schreibt nichts und meldet nur, ob die Datei zur Quelle passt.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from make_salary import read_xlsx_rows

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "src" / "autoapplication" / "data" / "berufe.csv"
SHEET = "D"
STAND = "22.05.2023"

HEADER = (
    "# Berufsliste des SGB (lohnrechner.ch): Beruf und Berufsgruppe CH-ISCO-19.\n"
    f"# Quelle: SGB, «Alle Berufe Lohnrechner», Stand {STAND}.\n"
    "# Grundlage ist die CH-ISCO-19 des BFS (OPEN-BY).\n"
    "# Spalten: BFS-Stammcode;Beruf;CH-ISCO-19\n"
)


def build(source: Path) -> str:
    """Die Datei als Text: Kopfzeilen und je Beruf eine Zeile."""
    lines: list[str] = []
    for row in read_xlsx_rows(source, SHEET):
        code, name, isco = row.get(0), row.get(1), row.get(2)
        # Die Kopfzeile der Tabelle hat Text statt Zahlen.
        if not isinstance(code, int) or not isinstance(isco, int):
            continue
        if not isinstance(name, str) or not name.strip():
            continue
        if ";" in name or "\n" in name:
            raise SystemExit(f"Beruf mit Semikolon oder Zeilenumbruch: {name}")
        lines.append(f"{code};{name.strip()};{isco}")
    return HEADER + "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="xlsx des SGB")
    parser.add_argument(
        "--check", action="store_true", help="nur prüfen, nichts schreiben"
    )
    args = parser.parse_args()
    text = build(args.source)
    count = len(text.splitlines()) - len(HEADER.splitlines())
    if args.check:
        current = TARGET.read_text(encoding="utf-8") if TARGET.exists() else ""
        print("unverändert" if current == text else "geändert", f"({count} Berufe)")
        return
    TARGET.write_text(text, encoding="utf-8")
    print(f"geschrieben: {count} Berufe, {TARGET}")


if __name__ == "__main__":
    main()
