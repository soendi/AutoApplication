from __future__ import annotations

from autoapplication.core.text import (
    clean_email,
    contact_name,
    follows_street,
    name_near_email,
    contact_person,
    person_name,
    strip_html,
    werdegang_values,
)


def test_commented_out_contact_is_not_used() -> None:
    page = (
        "<p>Kontakt: Claudio Zai, Teamleiter</p>"
        "<!--\nFrau Annina Sulser\nannina.sulser@sg.ch\n-->"
    )
    cleaned = strip_html(page)
    assert "Claudio Zai" in cleaned
    assert "Sulser" not in cleaned
    assert "annina.sulser@sg.ch" not in cleaned


def test_contact_name_without_salutation() -> None:
    value = (
        "Weitere Auskünfte unter: Claudio Zai,\u00a0Teamleiter RAV Heerbrugg "
        "(Tel. 058 229 97 25) sowie unter www.awa.sg.ch"
    )
    assert contact_name(value) == "Claudio Zai"
    assert contact_person(value) == ""


def test_contact_name_ignores_generic_answers() -> None:
    assert contact_name("Kontakt: Team Personal") == ""
    assert contact_name("Kontakt: RAV Heerbrugg") == ""
    assert contact_name("Ohne Kontaktangabe: Claudio Zai") == ""


def test_contact_name_reads_person_after_ansprechperson() -> None:
    value = (
        "Deine Ansprechperson\nKevin Verling\nKevin Verling\n"
        "Recruiting Consultant\n+423 375 87 02\nverling@avoris.li\n"
        "avoris Personal AG · Im alten Riet 153 · 9494 Schaan"
    )
    assert contact_name(value) == "Kevin Verling"


def test_contact_name_after_role() -> None:
    value = (
        "Trete mit uns in Kontakt - wir freuen uns dich kennenzulernen\n\n"
        "Sende unserem Personalleiter, Steven Müller, gerne deine "
        "vollständigen Bewerbungsunterlagen per E-Mail an: "
        "HR@zuendoptics.com\n"
        "Für fachliche Fragen steht dir unser Produktionsleiter, "
        "Nicolas Seitz, telefonisch unter der Nummer +41 71 737 74 07 "
        "gerne zur Verfügung."
    )
    assert contact_name(value) == "Steven Müller"


def test_salutation_options_do_not_become_a_person() -> None:
    page = (
        "<select><option>Herr</option><option>Frau</option>"
        "<option>Divers</option></select>"
        "<p>Deine Ansprechperson</p><p>Kevin Verling</p>"
    )
    cleaned = strip_html(page)
    assert "Frau Divers" not in cleaned
    assert contact_person(cleaned) == ""
    assert contact_name(cleaned) == "Kevin Verling"


def test_person_name_validation() -> None:
    assert person_name("Kevin Verling") == "Kevin Verling"
    assert person_name("Frau Annina Sulser") == "Frau Sulser"
    assert person_name("wir freuen uns") == ""
    assert person_name("Kevin") == ""
    assert person_name("Team RAV Heerbrugg") == ""


def test_clean_email_removes_mailto_and_spaces() -> None:
    assert clean_email("mailto: dominik.kung@hilti.com") == "dominik.kung@hilti.com"
    assert (
        clean_email("mailto:dominik.kung@hilti.com?subject=Bewerbung")
        == "dominik.kung@hilti.com"
    )
    assert clean_email("  MAILTO:\u00a0dominik.kung@hilti.com ") == "dominik.kung@hilti.com"
    assert clean_email("«dominik.kung@hilti.com»") == "dominik.kung@hilti.com"
    assert clean_email("(dominik.kung@hilti.com),") == "dominik.kung@hilti.com"
    assert clean_email("Kontakt: dominik.kung@hilti.com") == "dominik.kung@hilti.com"
    assert clean_email("keine Adresse") == ""
    assert clean_email("") == ""


def test_werdegang_values_for_templates() -> None:
    values = werdegang_values(
        {
            "werdegang": (
                "seit 07/2026: Techniker, Muster AG – Installation und Betreuung\n"
                "2014–2026: Shipping Officer, Beispiel AG – Versand"
            )
        }
    )
    # Die aktuelle Stelle steht ohne Zeitraum, davor die früheren Stationen.
    assert values["letzte_stelle"] == "Techniker, Muster AG"
    assert values["stationen"] == "2014–2026 Shipping Officer, Beispiel AG"
    assert values["werdegang"].count("\n") == 1
    assert werdegang_values({}) == {
        "werdegang": "",
        "stationen": "",
        "letzte_stelle": "",
    }


def test_werdegang_stationen_are_shortened_to_the_three_youngest() -> None:
    values = werdegang_values(
        {
            "werdegang": (
                "seit 07/2026: Techniker, Muster AG – Betreuung\n"
                "2014–2026: Shipping Officer, Beispiel AG – Versand\n"
                "2011–2013: Sachbearbeiter, Alt AG\n"
                "2005–2011: Export, Alt2 AG\n"
                "2003–2004: Helpdesk, Alt3 AG"
            )
        }
    )
    assert values["letzte_stelle"] == "Techniker, Muster AG"
    stationen = values["stationen"].split("; ")
    assert len(stationen) == 3
    assert stationen[0].startswith("2014–2026")
    assert "Alt3" not in values["stationen"]
    # Ohne frühere Stationen bleibt der Satz gefüllt, ohne die Stelle zu
    # wiederholen.
    single = werdegang_values({"werdegang": "seit 07/2026: Techniker, Muster AG"})
    assert single["stationen"] == "seit 07/2026 – davor keine weitere Station"
    assert single["letzte_stelle"] == "Techniker, Muster AG"
    undated = werdegang_values({"werdegang": "Techniker, Muster AG"})
    assert undated["stationen"] == "davor keine weitere Station"


def test_clean_email_removes_encoded_spaces() -> None:
    # In verlinkten Adressen steht der Leerraum maskiert; das «%20» gehoert
    # nicht zur Adresse.
    assert clean_email("%20dominik.kung@hexagon.com") == "dominik.kung@hexagon.com"
    assert (
        clean_email("mailto:?to=%20dominik.kung@hexagon.com")
        == "dominik.kung@hexagon.com"
    )
    assert (
        clean_email("dominik%20.kung@hexagon.com")
        == "dominik.kung@hexagon.com"
    )
    assert clean_email("%09dominik.kung@hexagon.com") == "dominik.kung@hexagon.com"
    # Auch die Adressliste liefert nur saubere Adressen.
    from autoapplication.core.text import emails

    assert emails("Bewerbung an %20dominik.kung@hexagon.com") == [
        "dominik.kung@hexagon.com"
    ]
