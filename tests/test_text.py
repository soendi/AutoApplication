from __future__ import annotations

from datetime import date

from autoapplication.core.text import (
    clean_email,
    contact_name,
    experience_years,
    follows_street,
    job_requirements,
    job_requirements_section,
    name_near_email,
    contact_person,
    person_name,
    requirement_sentence,
    short_job_title,
    strip_html,
    ausbildung_sentence,
    ausbildung_text,
    station_key,
    werdegang_rows,
    werdegang_text,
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


def test_experience_years_come_from_the_werdegang() -> None:
    today = date(2026, 12, 7)
    # Die laufende Stelle reicht bis heute, die frühere bis Ende 2026.
    assert (
        experience_years(
            "seit 07/2026: Techniker, Muster AG\n"
            "2014–2026: Shipping Officer, Beispiel AG",
            today,
        )
        == 13
    )
    # Lücken zählen nicht: vier Jahre plus drei Jahre.
    assert experience_years("2010–2014: A\n2018–2020: B", today) == 8
    # «seit 2024» sind bis Ende 2026 drei Jahre.
    assert experience_years("seit 2024: A", today) == 3
    # Wer die Jahre als Text nennt, hat sie trotzdem.
    assert experience_years("10 Jahre Zoll und Disposition", today) == 10
    # Ohne lesbaren Zeitraum gibt es keinen Wert.
    assert experience_years("Techniker, Muster AG", today) is None
    assert experience_years("", today) is None


def test_werdegang_round_trip_from_the_table() -> None:
    text = (
        "seit 07/2026: Techniker, Muster AG – Betreuung, Schulung\n"
        "2014–2026: Shipping Officer, Beispiel AG"
    )
    rows = werdegang_rows(text)
    assert rows[0] == {
        "von": "07/2026",
        "bis": "",
        "firma": "Muster AG",
        "job": "Techniker",
        "aufgaben": "Betreuung, Schulung",
    }
    assert (rows[1]["von"], rows[1]["bis"]) == ("2014", "2026")
    assert (rows[1]["firma"], rows[1]["job"]) == ("Beispiel AG", "Shipping Officer")
    assert werdegang_text(rows) == text


def test_werdegang_without_end_is_the_current_station() -> None:
    # Ohne «Bis» gilt die Zeile als laufende Stelle («seit …»).
    assert (
        werdegang_text(
            [
                {
                    "von": "2024",
                    "bis": "",
                    "firma": "Muster AG",
                    "job": "Techniker",
                    "aufgaben": "",
                }
            ]
        )
        == "seit 2024: Techniker, Muster AG"
    )
    # Ein Zeitraum mit Monaten bleibt erhalten.
    assert (
        werdegang_text(
            [
                {
                    "von": "03/2023",
                    "bis": "06/2023",
                    "firma": "",
                    "job": "Sabbatical",
                    "aufgaben": "",
                }
            ]
        )
        == "03/2023–06/2023: Sabbatical"
    )


def test_month_ranges_are_read_like_years() -> None:
    # Auch ein Zeitraum mit Monaten («03/2023–06/2023») wird gelesen.
    assert experience_years("01/2020–12/2020: A", date(2026, 1, 1)) == 1
    assert (
        experience_years(
            "03/2023–06/2023: Sabbatical, keine Anstellung\n"
            "07/2023–06/2024: Sachbearbeiter, Beispiel AG",
            date(2026, 1, 1),
        )
        == 1
    )


def test_experience_years_count_overlaps_once() -> None:
    # Zwei Stationen über dieselben Jahre ergeben nicht doppelt so viel.
    assert (
        experience_years(
            "2014–2026: A\n2016–2026: B", date(2026, 12, 7)
        )
        == 13
    )


def test_station_flags_give_the_education_text() -> None:
    rows = [
        {
            "von": "2014",
            "bis": "2018",
            "firma": "Muster AG",
            "job": "Speditionskaufmann EFZ",
            "ausbildung": True,
            "abgeschlossen": True,
        },
        {
            "von": "2019",
            "bis": "",
            "firma": "Andere AG",
            "job": "Studium Betriebswirtschaft",
            "ausbildung": True,
            "abgeschlossen": False,
        },
        {
            "von": "2020",
            "bis": "",
            "firma": "Dritte AG",
            "job": "Lagerist",
            "ausbildung": False,
            "abgeschlossen": False,
        },
    ]

    # Nur markierte Ausbildungen, die offene mit Zusatz.
    assert ausbildung_text(rows) == (
        "Speditionskaufmann EFZ, Studium Betriebswirtschaft "
        "(nicht abgeschlossen)"
    )
    assert ausbildung_text([]) == ""


def test_short_title_drops_pensum_and_gender_marks() -> None:
    assert (
        short_job_title("Sachbearbeiter Einkauf (m/w/d) 80-100%")
        == "Sachbearbeiter Einkauf"
    )
    assert short_job_title("Speditionskaufmann (alle)") == "Speditionskaufmann"
    assert short_job_title("Logistiker (all genders) 100 %") == "Logistiker"
    assert short_job_title("Lagermitarbeiter (a)") == "Lagermitarbeiter"
    assert (
        short_job_title("Verkäuferin/Verkäufer (m/w/d), 60-80 %")
        == "Verkäuferin/Verkäufer"
    )
    # Eine Klammer ohne Gendermarke bleibt stehen.
    assert short_job_title("Buchhalter (Teilzeit)") == "Buchhalter (Teilzeit)"


def test_education_sentence_comes_from_the_profile() -> None:
    assert ausbildung_sentence(
        {"ausbildung": "Speditionskaufmann EFZ"}
    ) == "Meine Lehre als Speditionskaufmann EFZ habe ich abgeschlossen."
    # Den Namen, der die Ausbildung schon nennt, wiederholt der Satz nicht.
    assert ausbildung_sentence(
        {"ausbildung": "Ausbildung zum Koch"}
    ) == "Meine Ausbildung zum Koch habe ich abgeschlossen."
    # Mehrere abgeschlossene Ausbildungen stehen als Aufzaehlung im Satz.
    assert ausbildung_sentence(
        {"ausbildung": "Kaufmann EFZ, Logistiker EFZ"}
    ) == "Meine Ausbildungen als Kaufmann EFZ und Logistiker EFZ habe ich abgeschlossen."
    assert ausbildung_sentence(
        {"ausbildung": "Ausbildung zum Koch, Kaufmann EFZ"}
    ) == (
        "Meine Ausbildung zum Koch und meine Lehre als Kaufmann EFZ habe ich "
        "abgeschlossen."
    )
    # Eine offene Ausbildung faellt weg, die abgeschlossene bleibt.
    assert ausbildung_sentence(
        {"ausbildung": "Kaufmann EFZ, Koch (nicht abgeschlossen)"}
    ) == "Meine Lehre als Kaufmann EFZ habe ich abgeschlossen."
    # Eine offene Ausbildung nennt der Brief nie.
    started = ausbildung_sentence(
        {"ausbildung": "Kaufmann EFZ (nicht abgeschlossen)"}
    )
    assert "Kaufmann EFZ" not in started
    assert "nicht abgeschlossen" not in started
    # Ohne Eintrag im Profil bleibt die Bereitschaft, eine Ausbildung zu machen.
    assert "Eine Ausbildung in diesem Bereich habe ich nicht" in (
        ausbildung_sentence({})
    )


def test_education_sentence_names_the_requested_commercial_education() -> None:
    profile = {"ausbildung": "Kaufmann für nationale und internationale Spedition"}
    job = {
        "title": "Sachbearbeiter Einkauf",
        "description": "Wir erwarten eine abgeschlossene kaufmännische Ausbildung.",
    }
    assert ausbildung_sentence(profile, job) == (
        "Die geforderte kaufmännische Ausbildung bringe ich mit – meine Lehre "
        "als Kaufmann für nationale und internationale Spedition."
    )
    # Ohne Forderung bleibt es beim einfachen Satz.
    assert ausbildung_sentence(
        profile, {"title": "Speditionskaufmann", "description": "Zoll"}
    ) == (
        "Meine Lehre als Kaufmann für nationale und internationale Spedition "
        "habe ich abgeschlossen."
    )
    # Eine offene Ausbildung bleibt auch bei einer Forderung unerwähnt.
    open_profile = {"ausbildung": "Kaufmann EFZ (nicht abgeschlossen)"}
    assert "Kaufmann EFZ" not in ausbildung_sentence(open_profile, job)


def test_station_key_follows_the_content() -> None:
    row = {"von": "2014", "bis": "2018", "firma": "Muster AG", "job": "Techniker"}

    assert station_key(row) == "2014|2018|Muster AG|Techniker"
    # Eine verschobene Zeile behaelt denselben Schluessel.
    assert station_key(dict(row)) == station_key(row)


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


def test_job_requirements_does_not_end_on_a_hanging_word() -> None:
    # Der Auszug wird bei 200 Zeichen geschnitten; «Zubereitung von» darf
    # nicht als halber Satz im Anschreiben stehen bleiben.
    text = (
        "Sie leiten das Team, beraten Kundschaft in Verkaufsgesprächen, führen "
        "administrative Tätigkeiten aus und übernehmen neben der Sicherstellung "
        "des Ladenbildes die verkaufsfertige Zubereitung von."
    )
    excerpt = job_requirements(text)
    assert not excerpt.endswith(" von")
    assert excerpt.endswith("Zubereitung")
    assert len(excerpt) <= 200


def test_job_requirements_reads_the_list_under_a_heading() -> None:
    text = (
        "Über uns\n\nWir sind ein Familienbetrieb in St. Gallen.\n\n"
        "Deine Aufgaben\n\n- Du leitest das Team\n- Du berätst Kundschaft\n"
    )
    excerpt = job_requirements(text)
    # «Deine Aufgaben» ist die Überschrift, nicht Inhalt des Briefs.
    assert "Deine Aufgaben" not in excerpt
    assert excerpt.startswith("Du leitest das Team")


def test_job_requirements_prefers_the_profile_section_over_the_tasks() -> None:
    text = (
        "Deine Aufgaben\n\n- Du leitest das Team\n\n"
        "Dein Profil\n\n- Erfahrung im Verkauf\n- Gute Deutschkenntnisse\n"
    )
    excerpt = job_requirements(text)
    assert excerpt.startswith("Erfahrung im Verkauf")
    assert "Dein Profil" not in excerpt


def test_job_requirements_skips_a_benefits_section_that_stands_alone() -> None:
    text = "Unsere Benefits\n\n- Firmenabo\n- Moderne Büros\n"
    assert job_requirements(text) == ""


def test_requirement_sentence_makes_a_flowing_sentence() -> None:
    excerpt = (
        "Führung und Koordination des Teams, kompetente und freundliche "
        "Beratung der Kundschaft, Erledigung administrativer Tätigkeiten, "
        "die Sicherstellung eines ansprechenden Ladenbildes"
    )
    assert requirement_sentence(excerpt, "aufgaben") == (
        "Zum vielseitigen Aufgabenbereich gehören Führung und Koordination "
        "des Teams, kompetente und freundliche Beratung der Kundschaft, "
        "Erledigung administrativer Tätigkeiten sowie die Sicherstellung "
        "eines ansprechenden Ladenbildes. Diese Anforderungen gehörten dort "
        "zum Alltag. So kann ich die Erwartungen der Stelle von Anfang an "
        "erfüllen."
    )


def test_requirement_sentence_keeps_following_sentences() -> None:
    excerpt = (
        "Führung des Teams, Beratung der Kundschaft. "
        "Ebenfalls umfasst die Tätigkeit die Zubereitung der Produkte"
    )
    assert requirement_sentence(excerpt, "aufgaben") == (
        "Zum vielseitigen Aufgabenbereich gehören Führung des Teams sowie "
        "Beratung der Kundschaft. Ebenfalls umfasst die Tätigkeit die "
        "Zubereitung der Produkte. Diese Anforderungen gehörten dort zum "
        "Alltag. So kann ich die Erwartungen der Stelle von Anfang an "
        "erfüllen."
    )


def test_requirement_sentence_has_no_list_with_a_task_pronoun() -> None:
    excerpt = "Sie beraten die Kundschaft, Sie führen das Team"
    sentence = requirement_sentence(excerpt, "aufgaben")

    assert sentence == (
        "Die Anzeige nennt Aufgaben, die ich aus meinen bisherigen Stellen "
        "kenne. Diese Anforderungen gehörten dort zum Alltag. So kann ich "
        "die Erwartungen der Stelle von Anfang an erfüllen."
    )
    # Kein Doppelpunkt und keine Aufzählung der Anzeige mehr.
    assert ":" not in sentence
    assert requirement_sentence("") == ""


def test_requirement_sentence_turns_a_wish_into_a_plain_sentence() -> None:
    excerpt = (
        "Wir wünschen uns eine aufgeweckte Persönlichkeit, mit hoher sozialer "
        "Kompetenz, Verhandlungsgeschick und Durchsetzungsvermögen."
    )
    sentence = requirement_sentence(excerpt, "profil", "SAP, Stapler, Kommunikation")

    assert sentence == (
        "Die Anzeige wünscht sich eine aufgeweckte Persönlichkeit, mit hoher "
        "sozialer Kompetenz, Verhandlungsgeschick und Durchsetzungsvermögen. "
        "Meine Stärken in SAP, Stapler und Kommunikation habe ich dort "
        "täglich gebraucht. So kann ich die Erwartungen der Stelle von "
        "Anfang an erfüllen."
    )
    # Keine Aufzählung mit Doppelpunkt mehr.
    assert "Gefragt sind unter anderem" not in sentence
    assert ":" not in sentence


def test_requirement_sentence_turns_a_profile_list_into_a_sentence() -> None:
    excerpt = "Sie bringen mit: Teamfähigkeit, Flexibilität und gute Deutschkenntnisse"
    assert requirement_sentence(excerpt, "profil") == (
        "Die Anzeige erwartet Teamfähigkeit, Flexibilität und gute "
        "Deutschkenntnisse. Diese Anforderungen gehörten dort zum Alltag. "
        "So kann ich die Erwartungen der Stelle von Anfang an erfüllen."
    )


def test_requirement_sentence_names_the_job_for_a_profile_list() -> None:
    excerpt = "Erfahrung in der Logistik, gute Deutschkenntnisse"
    expected = (
        "Für die Stelle wichtig sind Erfahrung in der Logistik und gute "
        "Deutschkenntnisse. Diese Anforderungen gehörten dort zum Alltag. "
        "So kann ich die Erwartungen der Stelle von Anfang an erfüllen."
    )
    assert requirement_sentence(excerpt, "profil") == expected
    assert requirement_sentence(excerpt) == expected


def test_job_requirements_section_reports_where_the_excerpt_comes_from() -> None:
    tasks = "Ihre Aufgaben:\n- Führung des Teams\n- Beratung der Kundschaft"
    excerpt, kind = job_requirements_section(tasks)
    assert kind == "aufgaben"
    assert excerpt == "Führung des Teams, Beratung der Kundschaft"

    profile = "Ihr Profil:\n- Erfahrung in der Logistik\n- gute Deutschkenntnisse"
    assert job_requirements_section(profile)[1] == "profil"

    assert job_requirements_section("") == ("", "")
