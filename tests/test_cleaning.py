from __future__ import annotations

from autoapplication.core.text import clean_job_text, clean_job_title, masculine_form


def test_the_title_stays_original_in_the_job_list() -> None:
    # Gegendert wird erst in E-Mail und Anschreiben; die Übersicht zeigt den
    # Titel so, wie die Anzeige ihn nennt.
    assert clean_job_title("Speditionskaufmann (m/w/d)") == "Speditionskaufmann (m/w/d)"
    assert clean_job_title("Sachbearbeiterin (w/m/d)") == "Sachbearbeiterin (w/m/d)"
    assert clean_job_title("Köchin / Koch (w/m/d)") == "Köchin / Koch (w/m/d)"
    assert clean_job_title("  Gärtner   EFZ ") == "Gärtner EFZ"


def test_provider_ids_stay_in_the_original_title() -> None:
    assert clean_job_title("Disponent (Job-ID: 123456)") == "Disponent (Job-ID: 123456)"
    assert clean_job_title("Verkäufer #987654") == "Verkäufer #987654"


def test_masculine_forms() -> None:
    assert masculine_form("Geschäftsführerin") == "Geschäftsführer"
    assert masculine_form("Köchin") == "Koch"
    assert masculine_form("Ärztin") == "Arzt"
    assert masculine_form("Speditionskauffrau") == "Speditionskaufmann"
    assert masculine_form("Mitarbeiterinnen") == "Mitarbeiter"
    assert masculine_form("Berlin") == "Berlin"


def test_description_is_cleaned() -> None:
    text = clean_job_text(
        "Wir suchen eine Lagermitarbeiterin (m/w/d).\n"
        "Referenz: 123456\n"
        "Gute Arbeit und Teamgeist."
    )
    assert "m/w/d" not in text
    assert "123456" not in text
    assert "Lagermitarbeiter" in text
    assert "Gute Arbeit" in text


def test_contact_person_from_ad() -> None:
    from autoapplication.core.text import contact_person, salutation

    assert contact_person("Ansprechperson: Herr Müller, Tel. 071 000") == "Herr Müller"
    assert contact_person("Fragen an Frau Anna Meier gerne.") == "Frau Meier"
    assert contact_person("Bewerbungen an das Team") == ""
    assert contact_person("Herr von Arx") == ""
    assert salutation("Herr Müller") == "Sehr geehrter Herr Müller"
    assert salutation("Frau Meier") == "Sehr geehrte Frau Meier"
    assert salutation("") == "Sehr geehrte Damen und Herren"
    assert salutation("Müller") == "Sehr geehrte Damen und Herren"


def test_format_datetime_shows_date_and_time() -> None:
    from autoapplication.core.text import format_datetime

    assert format_datetime("2026-11-19T08:36:00") == "19.11.2026 08:36"
    assert format_datetime("") == ""
