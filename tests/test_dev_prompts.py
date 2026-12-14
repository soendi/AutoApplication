from __future__ import annotations

from autoapplication.core.dev_prompts import (
    ADDRESS_PROMPT,
    SALARY_PROMPT,
    address_prompt,
    salary_prompt,
)

JOBS = [
    {
        "title": "Zolldisponent",
        "company": "Zoll AG",
        "street": "Bahnhofstrasse 1",
        "zip": "8000",
        "city": "Zürich",
        "canton": "ZH",
        "workload": "80-100 %",
        "distance_km": 12.4,
        "url": "https://example.test/job/1",
        "description": "Zollabwicklung und Lagerlogistik.",
    },
    {
        "title": "Buchhalter",
        "company": "",
        "city": "Bern",
        "distance_km": None,
        "description": "Lohnbuchhaltung in einem Treuhandbüro.",
    },
]


def test_address_prompt_starts_with_the_instruction() -> None:
    text = address_prompt(JOBS)
    assert text.startswith(ADDRESS_PROMPT)
    assert "Prüfe die Adressen für diese Jobs" in text


def test_each_job_stands_with_address_and_advert() -> None:
    text = address_prompt(JOBS)
    assert "Stelle 1: Zolldisponent – Zoll AG" in text
    assert "Adresse: Bahnhofstrasse 1, 8000 Zürich" in text
    assert "Kanton: ZH" in text
    assert "Distanz: 12,4 km" in text
    assert "Pensum: 80-100 %" in text
    assert "Inserat: https://example.test/job/1" in text
    assert "Beschreibung:\nZollabwicklung und Lagerlogistik." in text
    assert "Stelle 2: Buchhalter" in text
    # Ohne Strasse und PLZ bleibt der Ort stehen; die Firma fehlt.
    assert "Adresse: Bern" in text


def test_missing_address_is_named() -> None:
    text = address_prompt([{"title": "Lagerist"}])
    assert "Adresse: keine Angabe" in text
    assert "Kanton: keine Angabe" in text


def test_salary_prompt_names_the_wage_from_the_program() -> None:
    text = salary_prompt(JOBS, ["CHF 95'000", ""])
    assert text.startswith(SALARY_PROMPT)
    assert "Das Gehalt dieser Jobs ist unglaubwürdig" in text
    assert "Lohn in der Software: CHF 95'000" in text
    # Ohne Betrag fehlt die Zeile; der zweite Block bleibt lesbar.
    assert text.count("Lohn in der Software:") == 1
    assert "Stelle 2: Buchhalter" in text


def test_salary_prompt_without_salaries_still_works() -> None:
    text = salary_prompt(JOBS)
    assert "Lohn in der Software:" not in text
    assert "Stelle 1: Zolldisponent" in text
