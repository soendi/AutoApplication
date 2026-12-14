"""Texte für die Entwickleroptionen: fehlerhafte Angaben an die KI geben.

Die beiden Optionen im Rechtsklick-Menü legen einen fertigen Text in die
Zwischenablage. Er beginnt mit der Anweisung an die KI und nennt darunter
die gewählten Stellen mit den Angaben, die zur Prüfung nötig sind.
"""

from __future__ import annotations

from typing import Any

ADDRESS_PROMPT = (
    "Prüfe die Adressen für diese Jobs. Sie sind entweder zu weit weg, im "
    "falschen Kanton, falsche Strasse, nicht korrekte Ortschaft, etc. - prüfe "
    "die entsprechenden Jobinserate genau und lass die Änderungen in die "
    "Software einfliessen."
)

SALARY_PROMPT = (
    "Das Gehalt dieser Jobs ist unglaubwürdig. Prüfe nochmals genau, warum - "
    "korrigiere den Fehler und lass die Änderungen in die Software "
    "einfliessen."
)


def _text(job: dict[str, Any], key: str) -> str:
    value = job.get(key)
    return "" if value is None else str(value).strip()


def _heading(job: dict[str, Any]) -> str:
    """Titel und Firma einer Stelle; fehlt der Titel, bleibt ein Hinweis."""
    title = _text(job, "title") or "(ohne Titel)"
    company = _text(job, "company")
    return f"{title} – {company}" if company else title


def _address(job: dict[str, Any]) -> str:
    """Strasse und Ort in einer Zeile; fehlt alles, steht «keine Angabe»."""
    street = _text(job, "street")
    place = " ".join(part for part in (_text(job, "zip"), _text(job, "city")) if part)
    parts = [part for part in (street, place) if part]
    return ", ".join(parts) or "keine Angabe"


def _distance(job: dict[str, Any]) -> str:
    value = job.get("distance_km")
    if value is None or value == "":
        return ""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return ""
    return f"{number:g} km".replace(".", ",")


def _block(job: dict[str, Any], number: int, salary: str = "") -> str:
    """Eine Stelle als Klartext: Adresse zuerst, dann Inserat und Text."""
    lines = [
        f"Stelle {number}: {_heading(job)}",
        f"Adresse: {_address(job)}",
        f"Kanton: {_text(job, 'canton') or 'keine Angabe'}",
    ]
    distance = _distance(job)
    if distance:
        lines.append(f"Distanz: {distance}")
    workload = _text(job, "workload")
    if workload:
        lines.append(f"Pensum: {workload}")
    if salary:
        lines.append(f"Lohn in der Software: {salary}")
    url = _text(job, "url")
    if url:
        lines.append(f"Inserat: {url}")
    description = _text(job, "description")
    if description:
        lines.append("Beschreibung:")
        lines.append(description)
    return "\n".join(lines)


def _prompt(instruction: str, jobs: list[dict[str, Any]], salaries: list[str]) -> str:
    blocks = []
    for number, job in enumerate(jobs, start=1):
        salary = salaries[number - 1] if number <= len(salaries) else ""
        blocks.append(_block(job, number, salary))
    return instruction + "\n\n" + "\n\n".join(blocks)


def address_prompt(jobs: list[dict[str, Any]]) -> str:
    """Anweisung und Stellen für «Adressen prüfen»."""
    return _prompt(ADDRESS_PROMPT, jobs, [])


def salary_prompt(jobs: list[dict[str, Any]], salaries: list[str] | None = None) -> str:
    """Anweisung und Stellen für «Gehalt prüfen», mit Lohn aus der Software."""
    return _prompt(SALARY_PROMPT, jobs, list(salaries or []))
