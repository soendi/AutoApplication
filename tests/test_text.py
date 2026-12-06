from __future__ import annotations

from autoapplication.core.text import (
    clean_email,
    contact_name,
    follows_street,
    job_requirements,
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
    assert values["letzte_stelle"] == "Techniker bei Muster AG"
    assert values["stationen"] == "2014–2026 als Shipping Officer bei Beispiel AG"
    assert values["werdegang"].count("\n") == 1
    assert werdegang_values({}) == {
        "werdegang": "",
        "stationen": "",
        "letzte_stelle": "",
    }


def test_werdegang_names_only_the_three_youngest_stations() -> None:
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
    # Mit der aktuellen Stelle nennt der Brief drei Stationen; die vierte und
    # alle aelteren fallen weg.
    assert values["letzte_stelle"] == "Techniker bei Muster AG"
    assert values["stationen"] == (
        "2014–2026 als Shipping Officer bei Beispiel AG, davor arbeitete ich "
        "drei Jahre bei Alt AG als Sachbearbeiter"
    )
    assert "Alt2" not in values["stationen"]
    assert "Alt3" not in values["stationen"]
    # Ohne frühere Stationen bleibt der Satz gefüllt, ohne die Stelle zu
    # wiederholen.
    single = werdegang_values({"werdegang": "seit 07/2026: Techniker, Muster AG"})
    assert single["stationen"] == "seit 07/2026 – davor keine weitere Station"
    assert single["letzte_stelle"] == "Techniker bei Muster AG"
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


def test_older_station_uses_duration_in_years() -> None:
    # «2012–2014» sind wie im Werdegang gezaehlt drei Jahre; die aeltere
    # Station wird als Satz erzaehlt, nicht als Kommareihe.
    values = werdegang_values(
        {
            "werdegang": (
                "seit 2024: Techniker, Muster AG\n"
                "2016–2020: Sachbearbeiter, Beispiel AG\n"
                "2012–2014: Musiker, Firma XY"
            )
        }
    )
    assert values["stationen"] == (
        "2016–2020 als Sachbearbeiter bei Beispiel AG, davor arbeitete ich "
        "drei Jahre bei Firma XY als Musiker"
    )


def test_job_requirements_prefers_the_requirements_section() -> None:
    text = (
        "Ihre Aufgaben:\n- Disposition von Sendungen\n- Kundenbetreuung\n\n"
        "Ihr Profil:\n- Erfahrung in der Logistik (m/w/d)\n- gute Deutschkenntnisse\n"
    )
    excerpt = job_requirements(text)
    assert excerpt == "Erfahrung in der Logistik, gute Deutschkenntnisse"


def test_job_requirements_removes_gender_marks_and_job_ids() -> None:
    excerpt = job_requirements(
        "Disposition und Zoll (gn*). Job-ID: 445566. Sie arbeiten selbstständig."
    )
    assert "(gn*)" not in excerpt
    assert "445566" not in excerpt
    assert "Disposition und Zoll" in excerpt


def test_job_requirements_stays_empty_without_description() -> None:
    assert job_requirements("") == ""
    assert job_requirements(None) == ""


def test_job_requirements_shortens_long_text_at_a_word_boundary() -> None:
    excerpt = job_requirements("Erfahrung " * 40, limit=40)
    assert len(excerpt) <= 40
    assert excerpt.startswith("Erfahrung")
    assert not excerpt.endswith(" ")


def test_job_requirements_cuts_a_list_at_a_comma() -> None:
    text = (
        "Was Sie auszeichnet, Kaufmännische Grundausbildung oder Berufslehre "
        "mit kaufmännischer Weiterbildung, Eidgenössischer Fachausweis als "
        "HR-Fachfrau/-mann, Sozialversicherungs-Fachfrau/-mann oder die "
        "Bereitschaft, sich laufend weiterzubilden"
    )
    excerpt = job_requirements(text, limit=200)
    assert "Was Sie auszeichnet" not in excerpt
    assert not excerpt.endswith("oder die")
    assert not excerpt.endswith("oder")
    assert len(excerpt) <= 200


def test_job_requirements_ignores_location_metadata() -> None:
    # «Ort: Heerbrugg» ist eine Angabe zur Stelle, keine Anforderung.
    text = (
        "Ort: Heerbrugg\nPensum: 80-100 %\n\n"
        "Ihr Profil:\n- Erfahrung in der Logistik\n- gute Deutschkenntnisse"
    )
    excerpt = job_requirements(text)
    assert excerpt == "Erfahrung in der Logistik, gute Deutschkenntnisse"
    assert "Heerbrugg" not in excerpt


def test_job_requirements_is_empty_when_only_metadata_is_left() -> None:
    assert job_requirements("Ort: Heerbrugg\nPensum: 80 %\nKontakt: Frau Meier") == ""


def test_job_requirements_skips_benefits() -> None:
    assert job_requirements("Unsere Benefits:\n- Firmenabo\n- moderne Büros") == ""
