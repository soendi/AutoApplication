from __future__ import annotations

from autoapplication.core.text import name_near_email, titled_name


def test_titled_name_uses_the_name_lists() -> None:
    assert titled_name("Steven Müller") == "Herr Müller"
    assert titled_name("Annina Sulser") == "Frau Sulser"
    assert titled_name("Herr Müller") == "Herr Müller"
    assert titled_name("Frau Meier") == "Frau Meier"


def test_titled_name_leaves_ambiguous_names_alone() -> None:
    assert titled_name("Andrea Meier") == "Andrea Meier"
    assert titled_name("Simone Keller") == "Simone Keller"
    assert titled_name("") == ""


def test_name_near_email_reads_the_surroundings() -> None:
    page = (
        "Sende unserem Personalleiter, Steven Müller, gerne deine Unterlagen "
        "per E-Mail an: HR@zuendoptics.com"
    )
    assert name_near_email(page, "hr@zuendoptics.com") == "Herr Müller"


def test_name_near_email_reads_the_address_itself() -> None:
    # «Mueller» ist die Schreibweise, die in der BFS-Liste steht.
    assert name_near_email("Kontakt", "steven.mueller@firma.ch") == "Herr Mueller"
    assert name_near_email("Kontakt", "annina.sulser@firma.ch") == "Frau Sulser"


def test_name_near_email_ignores_generic_addresses() -> None:
    assert name_near_email("Kontakt", "info@firma.ch") == ""
    assert name_near_email("Kontakt", "hr@firma.ch") == ""
    assert name_near_email("Kontakt", "") == ""
    assert name_near_email("Kontakt", "andrea.meier@firma.ch") == ""


def test_name_near_email_rejects_names_from_another_sentence() -> None:
    before = (
        "Ihr Geschäftsführer ist Hans Meier. Sende die Unterlagen an "
        "hr@firma.ch."
    )
    after = (
        "Bewerbungen an hr@firma.ch. Fragen beantwortet Hans Meier."
    )
    assert name_near_email(before, "hr@firma.ch") == ""
    assert name_near_email(after, "hr@firma.ch") == ""


def test_name_near_email_keeps_a_contact_block_together() -> None:
    block = "Steven Müller\nPersonalleiter\nHR@firma.ch"
    assert name_near_email(block, "hr@firma.ch") == "Herr Müller"
    # Strichpunkte trennen in Kontaktbloecken nur Felder, keine Personen.
    fields = "Ansprechpartner: Steven Müller; E-Mail: hr@firma.ch"
    assert name_near_email(fields, "hr@firma.ch") == "Herr Müller"
