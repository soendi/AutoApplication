"""Lohnvorstellung: Medianlöhne des BFS, Aufrunden, Satz im Anschreiben."""

from __future__ import annotations

from datetime import date

import pytest

from autoapplication.core.salary import (
    NO_GROUP_HINT,
    TRAINEE_HINT,
    add_salary_line,
    canton_for_zip,
    is_trainee,
    canton_code,
    rounding_step,
    job_education_level,
    job_level_wage,
    salary_calculation,
    salary_comparison,
    salary_details,
    salary_options,
    salary_sources,
    canton_of_job,
    age_on,
    annual_expectation,
    asks_for_salary,
    birth_date_problem,
    education_level,
    format_chf,
    group_proof,
    mentions_salary,
    raw_text,
    region_of,
    salary_hint,
    occupational_group,
    round_up,
    salary_basis,
    salary_mention,
    salary_offer,
    salary_sentence,
)

TODAY = date(2026, 12, 8)


def test_product_manager_is_not_classified_as_a_manager() -> None:
    # Die Berufsliste führt «Product Manager» in Gruppe 24 (Betriebswirte),
    # nicht in Gruppe 1 (Führungskräfte) über das Wort «manager».
    proof = group_proof("Product Manager")
    assert proof["group"] == "24"
    assert "Product Manager" in proof["detail"]
    assert group_proof("Senior Product Manager")["group"] == "24"
    assert group_proof("Product Manager 80-100%")["group"] == "24"
    offer = salary_offer({}, "Product Manager", "")
    assert offer["group"] == "24"
    assert offer["rounded"] < salary_offer({}, "Manager", "")["rounded"]


def test_project_and_quality_leaders_do_not_fall_into_top_management() -> None:
    # «leiter» und «manager» machten alle drei Stellen zu Führungskräften
    # der Gruppe 1 (135 000 Franken). Die Berufsliste belegt tiefere Gruppen.
    titles = (
        (
            "Projektleiter/-in Bauwerksabdichtung, Region Ostschweiz",
            "31",
            "Projektleiter",
        ),
        (
            "projektleiter ausführung in einem architekturbüro, 90-100% (w/m/d)",
            "31",
            "Projektleiter",
        ),
        (
            "Customer & Project Quality Manager 100% (m/w/d)",
            "13",
            "Quality Manager",
        ),
    )
    profile = {
        "geschlecht": "m",
        "ausbildung": "efz",
        "gehalt_rundung": "5000",
    }
    for title, group, proof_name in titles:
        proof = group_proof(title)
        assert proof["group"] == group, title
        assert proof["source"] == "Berufsliste", title
        assert proof_name in proof["detail"], title
        offer = salary_offer(profile, title, "", canton="SG")
        assert offer["group"] == group, title
        assert offer["rounded"] < 135_000, title
    # Die weibliche Form und der Zusatz «Senior» treffen dieselbe Gruppe.
    assert occupational_group("Projektleiterin") == "31"
    assert occupational_group("Senior Quality Manager") == "13"
    # Speziellere Qualitätsstellen bleiben in Gruppe 2.
    assert occupational_group("Data Quality Manager") == "2"
    assert occupational_group("ICT Quality Manager") == "2"


def test_asks_for_salary() -> None:
    assert asks_for_salary("Bitte senden Sie uns Ihre Gehaltsvorstellung.")
    assert asks_for_salary("Salärvorstellung erbeten")
    assert asks_for_salary("Bitte den Lohn bei der Bewerbung angeben.")
    # Aufforderung statt Frage.
    assert asks_for_salary("Geben Sie Ihre Gehaltsvorstellung an.")
    assert asks_for_salary("Bitte geben Sie Ihr Gehalt an.")
    assert asks_for_salary("Geben Sie Ihr Gehalt an.")
    assert not asks_for_salary("Disposition, Transport und Zoll.")


def test_only_a_question_gives_a_salary_hint() -> None:
    # Kein «G»: die Anzeige nennt einen Lohn oder eine Entschädigung,
    # fragt aber nicht danach.
    for text in (
        "Wir bieten einen fairen Lohn.",
        "Salär nach Vereinbarung",
        "Entschädigung nach Vereinbarung.",
        "Vergütung der Reisezeit.",
        "Lohnfortzahlung im Krankheitsfall.",
        "Lohnausweis wird benötigt.",
        "Universalmonteur/in (Service). Aufgaben: Montage und Service.",
        "Sachbearbeiter Immobilienbewirtschaftung 80 - 100% (m/w/d).",
    ):
        assert asks_for_salary(text) is False, text
        assert salary_hint(text) == "", text


def test_numbers_in_the_ad_never_become_the_wage() -> None:
    # «9436» ist die PLZ von Balgach, kein Lohn. Der Betrag kommt aus dem Median.
    plain = "Bitte geben Sie Ihre Gehaltsvorstellung an."
    with_zip = "Arbeitsort 9436 Balgach. Bitte mit Gehaltsvorstellung."
    profile = {"geschlecht": "m", "ausbildung": "efz"}
    assert annual_expectation(profile, "Filialleiter", with_zip, canton="SG") == (
        annual_expectation(profile, "Filialleiter", plain, canton="SG")
    )
    # Auch ein genannter Lohn in der Anzeige zählt nicht mit.
    offered = "Wir zahlen CHF 5'500.– pro Monat. Gehaltsvorstellung erwünscht."
    assert annual_expectation(profile, "Filialleiter", offered, canton="SG") == (
        annual_expectation(profile, "Filialleiter", plain, canton="SG")
    )


def test_median_of_the_occupation_gives_the_expectation() -> None:
    text = "Bitte geben Sie Ihre Gehaltsvorstellung an."
    profile = {
        "geschlecht": "m",
        "geburtsdatum": "01.01.1980",
        "gehalt_rundung": "10000",
    }
    # Dienstleistung/Verkauf, Mann, 40-49: 5 938 x 13 = 77 194 -> 80 000.
    assert annual_expectation(profile, "Verkäufer", text, today=TODAY) == 80_000


def test_a_material_and_a_contact_person_are_no_leaders() -> None:
    # «Halbleiter» ist ein Material, «Leiterin Human Resources» eine
    # Kontaktperson. Beide standen im Text, und die Stelle galt darum als
    # Führungskraft (125 000 statt 75 000).
    text = (
        "Für unsere Kunden aus Vermessungstechnik und Halbleiterindustrie.\n"
        "Ansprechperson: Leiterin Human Resources\n"
        "Montage elektronischer Baugruppen. Gleitzeit möglich."
    )
    assert occupational_group("Mitarbeiter 3D Messen", text) == "7"
    assert job_level_wage("Mitarbeiter 3D Messen", text, canton="SG", step=5000) == 75000


def test_the_title_decides_the_leadership_not_the_description() -> None:
    # «Anleitung», «Gleitzeit» und «verteilt» nennen keine Leitung. Ohne
    # diese Regel galt «FertigungsmitarbeiterIn Reinraum» über «montage» als
    # technische Fachkraft (90 000).
    text = "Montage von Baugruppen. Gleitzeit möglich. Die Lernenden werden angeleitet."
    assert occupational_group("FertigungsmitarbeiterIn Reinraum", text) == "7"
    assert (
        job_level_wage("FertigungsmitarbeiterIn Reinraum", text, canton="SG", step=5000)
        == 75000
    )


def test_two_names_in_the_title_take_the_lower_group() -> None:
    # Zwei Namen für dieselbe Stelle: Der tiefere Median gilt, damit der
    # Betrag nicht am längeren Namen hängt («Rohstoffaufbereiter», 31).
    title = "Recyclist/in oder Rohstoffaufbereiter/in 100%"
    assert occupational_group(title) == "9"
    assert job_level_wage(title, "", canton="SG", step=5000) == 60000
    # Ein Name allein bleibt bei seiner Gruppe.
    assert occupational_group("Rohstoffaufbereiter/in 100%") == "31"


def test_occupation_group_from_the_title() -> None:
    # Untergruppen aus T17: Kader, technische Fachkräfte, Kaufleute,
    # Reinigung. Teamleiter zählen wie die Fachkräfte, die sie führen;
    # Produktionsleiter als Kader.
    assert occupational_group("Teamleiter Technik") == "31"
    assert occupational_group("Schichtleiter Produktion") == "31"
    assert occupational_group("Teamleiter") == "31"
    assert occupational_group("Produktionsleiter") == "13"
    assert occupational_group("Betriebsleiter") == "13"
    # Bauleiter und Bauführer führen eine Baustelle, keinen Betrieb.
    assert occupational_group("Bauleiter") == "31"
    assert occupational_group("Bauführer") == "31"
    assert occupational_group("Teamleiter Verkauf") == "14"
    assert occupational_group("Filialleiter") == "14"
    assert occupational_group("Sachbearbeiter") == "33"
    assert occupational_group("Buchhalterin") == "33"
    assert occupational_group("Reinigungskraft") == "91"
    assert occupational_group("Hauswart") == "91"
    # Die Berufsliste nennt «Speditionskaufmann» (34501016) in 33 und
    # «Verkäuferin» (31102002) in 52. Die Untergruppe verfeinert das grobe
    # Stichwort, das nur die Hauptgruppe 3 oder 5 nannte.
    assert occupational_group("Speditionskaufmann") == "33"
    assert occupational_group("Verkäuferin") == "52"
    assert occupational_group("Schreiner") == "7"
    assert occupational_group("Magaziner") == "8"
    assert occupational_group("Maschinenführer") == "8"
    assert occupational_group("Geschäftsführer") == "1"
    # Ein Assistent der Geschäftsleitung führt nichts.
    assert occupational_group("Assistent der Geschäftsleitung") == "4"
    assert occupational_group("Teamassistenz") == "4"
    # Fehlende Wörter: Diese Titel fielen früher auf die Auffanggruppe 3 und
    # zeigten 90 000 Franken.
    assert occupational_group("Aushilfe") == "9"
    assert occupational_group("Bauarbeiter") == "7"
    assert occupational_group("Metzger") == "7"
    assert occupational_group("Automobilmechatroniker") == "7"
    assert occupational_group("Kurier") == "8"
    # «Coiffeur» (SGB 41301008) steht in 51: Die Untergruppe verfeinert die
    # Hauptgruppe 5.
    assert occupational_group("Coiffeur") == "51"
    assert occupational_group("Detaillist") == "5"
    # Gesundheitsberufe: «Pflegefachfrau» enthält «pflege» und galt darum als
    # Dienstleistung. T17 nennt für Gruppe 22 8'000 Franken im Monat.
    assert occupational_group("Pflegefachfrau") == "22"
    assert occupational_group("Pflegehelfer") == "5"
    assert job_level_wage("Pflegefachfrau", canton="SG", step=10_000) == 100_000
    # «Pflegeassistentin» enthält «assistent», ist aber ein Pflegeberuf: Das
    # BFS führt sie unter 53 210, Hauptgruppe 5. Früher stand dort Gruppe 4
    # (Büro und Verwaltung) mit 80 000 Franken.
    assert occupational_group("Pflegeassistentin") == "5"
    assert occupational_group("Pflegeassistent SRK") == "5"
    assert occupational_group("Assistentin Gesundheit und Soziales") == "5"
    assert job_level_wage("Pflegeassistentin", canton="SG", step=10_000) == 60_000
    # Die Fachfrau Betreuung (FaBe) trägt den ISCO-Code 53 222 und gehört zu
    # den Betreuungsberufen (T17: 5 629 Franken im Monat). Früher stand dort
    # die Auffanggruppe Technik mit 100 000 Franken.
    assert occupational_group("Fachfrau Betreuung") == "53"
    assert occupational_group("Fachmann Betreuung") == "53"
    assert occupational_group("FaBe") == "53"
    assert job_level_wage("Fachfrau Betreuung", canton="SG", step=10_000) == 70_000
    # Sozialpädagogen sind soziale Fachkräfte (34), nicht Technik. T17 nennt
    # 7 078 Franken im Monat; auf die nächste Stufe sind das 90 000.
    assert occupational_group("Sozialpädagogin") == "34"
    assert job_level_wage("Sozialpädagogin", canton="SG", step=10_000) == 90_000
    # Kita-, Hort- und Tagesheimleitung: BFS-Code 1341, Untergruppe 13.
    # «leiter» allein machte daraus Gruppe 1 mit 130 000 Franken.
    assert occupational_group("Kitaleiterin") == "13"
    assert occupational_group("Hortleiterin") == "13"
    assert occupational_group("Leiterin Kita") == "13"
    assert job_level_wage("Kitaleiterin", canton="SG", step=10_000) == 120_000
    # Die Zeile «Grundlage» nennt die Gruppe mit dem Namen aus T17.
    # «Kader in Produktion und Technik» passte nicht zu einer Kita-Leitung.
    assert "spezialisierten Dienstleistungen" in salary_basis(
        {"gehalt_rundung": "10000"},
        "Kitaleiterin",
        "Bitte senden Sie uns Ihre Gehaltsvorstellung.",
        today=TODAY,
        canton="SG",
    )
    # Eine Betreuungsperson ohne Leitung bleibt in der Dienstleistung.
    assert occupational_group("Kita-Betreuerin") == "5"
    # Heimleitung: Die Berufsliste des SGB führt «Heimleiter» und
    # «Altersheimleiter» in Gruppe 13. «Heimleitung» traf früher kein Wort und
    # galt als Technik (100 000), «Heimleiter» über «leiter» als Führungskraft
    # (130 000).
    assert occupational_group("Heimleitung") == "13"
    assert occupational_group("Heimleiterin") == "13"
    assert occupational_group("Altersheimleitung") == "13"
    assert job_level_wage("Heimleitung", canton="SG", step=10_000) == 120_000
    # Schulleitung: Dieselbe Liste nennt «Schulleiter», «Schuldirektor» und
    # «Rektor» in Gruppe 13.
    assert occupational_group("Schulleitung") == "13"
    assert occupational_group("Schulleiter") == "13"
    assert occupational_group("Schuldirektorin") == "13"
    assert occupational_group("Rektorin") == "13"
    # Die Spalte rundet auf die nächste Stufe: 133'328 wird zu 130'000.
    assert job_level_wage("Schulleitung", canton="ZH", step=10_000) == 130_000
    # Pflegedienstleitung: Die Liste des SGB und Obsan führen sie als 22 211,
    # also zu den Gesundheitsberufen (22). Gruppe 13 läge 20 000 höher.
    assert occupational_group("Pflegedienstleitung") == "22"
    assert occupational_group("Pflegedienstleiter") == "22"
    # Spalte: 104'000 auf die nächste Stufe = 100'000. Das Lohnfenster rundet
    # auf: 110'000, gleich wie der Durchschnitt von jobs.ch (110'000).
    assert job_level_wage("Pflegedienstleitung", step=10_000) == 100_000
    assert salary_offer(
        {"gehalt_rundung": "10000"}, "Pflegedienstleitung", "x", level=""
    )["rounded"] == 110_000
    # Getrennte Wörter zählen wie die zusammengesetzte Form: Die Berufsliste
    # des SGB nennt «Leiter / Leiterin Pflegedienst» (22), «Heimleiter» und
    # «Schulleiter» (13). Früher traf nur «leiter» zu (Gruppe 1, 140 000).
    assert occupational_group("Leiterin Pflegedienst") == "22"
    assert occupational_group("Leiter Pflegedienst") == "22"
    assert job_level_wage("Leiterin Pflegedienst", step=10_000) == 100_000
    assert occupational_group("Leiter Heim") == "13"
    assert occupational_group("Leiterin Heim") == "13"
    assert occupational_group("Leiter Schule") == "13"
    assert occupational_group("Leiterin Schule") == "13"
    assert job_level_wage("Leiter Heim", canton="SG", step=10_000) == 120_000
    assert job_level_wage("Leiter Schule", canton="ZH", step=10_000) == 130_000
    # Leitung eines Fachbereichs: Die Berufsliste des SGB nennt für jede
    # dieser Stellen eine eigene Zeile. «Leiter Verkauf» ist dieselbe Stelle
    # wie «Verkaufsleiter». Früher traf nur «leiter» zu (Gruppe 1, 130 000).
    assert occupational_group("Leiter Verkauf") == "12"
    assert occupational_group("Verkaufsleiter") == "12"
    assert occupational_group("Leiter Marketing") == "12"
    assert occupational_group("Personalleiter") == "12"
    assert occupational_group("Leiter Administration") == "12"
    assert job_level_wage("Leiter Verkauf", step=10_000) == 130_000
    assert occupational_group("Leiter Einkauf") == "13"
    assert occupational_group("Logistikleiter") == "13"
    assert occupational_group("Leiter Produktion") == "13"
    assert occupational_group("Werkstattleiter") == "31"
    assert occupational_group("Leiter Montage") == "31"
    assert job_level_wage("Werkstattleiter", canton="SG", step=10_000) == 90_000
    assert occupational_group("Leiter Kundendienst") == "33"
    assert (
        job_level_wage("Leiter Kundendienst", canton="ZH", step=10_000)
        == 110_000
    )
    # Die Assistenz führt nichts und bleibt Büro und Verwaltung.
    assert occupational_group("Assistenz des Verkaufsleiters") == "4"
    # Das Fachwort muss ein ganzes Wort sein: «Personalrestaurant» enthält
    # «personal», ist aber ein Restaurant. Die SGB-Liste führt
    # «Personalrestaurantleiter» in Gruppe 14.
    assert occupational_group("Leiter Personalrestaurant") == "14"
    assert occupational_group("Personalrestaurantleiter") == "14"
    # «Verkaufsstand» enthält «verkauf», ist aber kein Verkaufsleiter. Die
    # Liste führt «Kioskleiter» in 52 und «Imbissstandleiter» in 14; für den
    # Verkaufsstand gibt es keine Zeile. Darum bleibt es bei der Auffanggruppe.
    # Kiosk: Die Liste führt «Kioskleiter» und «Kioskverkäufer» in Gruppe 52.
    # Kioskleiter galt über «leiter» als Führungskraft (130 000).
    assert occupational_group("Kioskleiter") == "52"
    assert occupational_group("Kioskverkäufer") == "52"
    assert occupational_group("Kioskverkäuferin") == "52"
    # Gastronomieberatung: Die Liste führt «Gastronomieberater» (46106114) in
    # Gruppe 24, den Betriebswirten. Über «berater» galt der Titel als
    # Dienstleistung (5, 70 000).
    assert occupational_group("Gastronomieberater") == "24"
    assert occupational_group("Gastronomieberaterin") == "24"
    # Gruppe 24 (T17): 9'509 im Monat, 123'617 im Jahr, auf die Stufe 120'000.
    assert job_level_wage("Gastronomieberater", step=10_000) == 120_000
    # Die Beratung ist keine Leitung und kein Küchenposten.
    assert occupational_group("Leiter Gastronomie") == "14"
    assert occupational_group("Gastronomiekoch") == "51"
    assert occupational_group("Gastronomiefachfrau") == "51"
    # Gruppe 52 (T17): 4'970 im Monat, 64'610 im Jahr, auf die Stufe 60'000.
    assert job_level_wage("Kioskleiter", step=10_000) == 60_000
    assert occupational_group("Leiter Verkaufsstand") != "12"
    assert occupational_group("Leiter Verkaufsstand") == "1"
    # Hotel, Restaurant und Gemeinschaftsgastronomie: Die Berufsliste des SGB
    # führt diese Leitungsposten in Gruppe 14 – «Kantinenleiter»,
    # «Cafeterialeiter», «Buvetteleiter», «Restaurationsleiter»,
    # «Restaurantchef», «Hotelchef», «Hotelmanager», «Hoteldirektor»,
    # «Bankettmanager», «Partyserviceleiter», «Imbissstandleiter»,
    # «Gastro-Betriebsleiter» und «Leiter / Leiterin Gemeinschaftsgastronomie».
    # Vorher galten sie als Führungskraft (1), Dienstleistung (5) oder
    # Produktion (13).
    assert occupational_group("Kantinenleiter") == "14"
    assert occupational_group("Leiter Kantine") == "14"
    assert occupational_group("Leiterin Kantine") == "14"
    assert occupational_group("Kantinenchefin") == "14"
    assert occupational_group("Cafeterialeiter") == "14"
    assert occupational_group("Buvetteleiter") == "14"
    assert occupational_group("Restaurationsleiter") == "14"
    assert occupational_group("Leiter Restauration") == "14"
    assert occupational_group("Restaurantchef") == "14"
    assert occupational_group("Restaurantdirektor") == "14"
    assert occupational_group("Hotelchef") == "14"
    assert occupational_group("Hotelmanager") == "14"
    assert occupational_group("Hoteldirektor") == "14"
    assert occupational_group("Leiter Hotel") == "14"
    assert occupational_group("Bankettmanager") == "14"
    assert occupational_group("Partyserviceleiter") == "14"
    assert occupational_group("Leiter Partyservice") == "14"
    assert occupational_group("Imbissstandleiter") == "14"
    assert occupational_group("Gastro-Betriebsleiter") == "14"
    assert occupational_group("Leiter Gemeinschaftsgastronomie") == "14"
    # Gruppe 14 (T17): 6'723 im Monat, 87'399 im Jahr, auf die Stufe 90'000.
    assert job_level_wage("Kantinenleiter", step=10_000) == 90_000
    assert job_level_wage("Kantinenleiter", canton="SG", step=10_000) == 80_000
    # Küchenchef und Chefkoch: Die Berufsliste des SGB führt «Küchenchef»,
    # «Küchenchef/Produktionsleiter» und «Chefkoch» in Gruppe 34. Vorher galt
    # «Küchenchef» über «küche» als Technik (100 000) und «Chefkoch» als
    # Dienstleistung (70 000).
    assert occupational_group("Küchenchef") == "34"
    assert occupational_group("Küchenchefin") == "34"
    assert occupational_group("Chefkoch") == "34"
    assert occupational_group("Chefköchin") == "34"
    assert occupational_group("Sous-Chef, stv. Küchenchef") == "34"
    assert occupational_group("Küchenchef/Produktionsleiter") == "34"
    # Gruppe 34 (T17): 7'078 im Monat, 92'014 im Jahr, auf die Stufe 90'000.
    assert job_level_wage("Küchenchef", step=10_000) == 90_000
    assert job_level_wage("Chefkoch", step=10_000) == 90_000
    assert job_level_wage("Küchenchef", canton="ZH", step=10_000) == 100_000
    # Ein Koch ohne Küchenleitung bleibt bei den personenbezogenen
    # Dienstleistungen (51, SGB 39105001).
    assert occupational_group("Koch") == "51"
    assert occupational_group("Küchenhilfe") == "9"
    # Die Assistenz führt nichts und bleibt Büro und Verwaltung.
    assert occupational_group("Assistenz der Hoteldirektion") == "4"
    assert occupational_group("Assistenz des Küchenchefs") == "4"
    # «Restaurateur» führt die Liste in 14, aber «Antiquitätenrestaurateur»
    # steht als Handwerk in 73. Das Fachwort muss ein eigenes Wort sein.
    assert occupational_group("Restaurateur") == "14"
    assert occupational_group("Antiquitätenrestaurateur") != "14"
    # Personal ohne Leitung in der Gastronomie: Die Liste führt
    # «Kantinenangestellter» und «Restaurantangestellter» in 51, «Gastronomie-
    # koch» und «Catering Assistent» in 51, «Bartender» und «Barista» in 51.
    # Vorher galt es als Technik (100 000), weil kein Wort traf.
    assert occupational_group("Kantinenangestellte") == "51"
    assert occupational_group("Kantinenangestellter") == "51"
    assert occupational_group("Kantinenmitarbeiter") == "51"
    assert occupational_group("Restaurantangestellte") == "51"
    assert occupational_group("Gastronomiekoch") == "51"
    assert occupational_group("Gastronomiefachfrau") == "51"
    assert occupational_group("Catering Assistent") == "51"
    assert occupational_group("Barkeeper") == "51"
    assert occupational_group("Barmann") == "51"
    assert occupational_group("Bartender") == "51"
    assert occupational_group("Barista") == "51"
    # Gruppe 51 (T17): 4'927 im Monat, 64'051 im Jahr, auf die Stufe 60'000.
    assert job_level_wage("Kantinenangestellte", step=10_000) == 60_000
    # Gehilfen führt die Liste in 91 (Reinigung und Hilfskräfte).
    assert occupational_group("Kantinengehilfe") == "91"
    assert occupational_group("Cafeteriagehilfe") == "91"
    assert job_level_wage("Kantinengehilfe", step=10_000) == 60_000
    # Die Liste nennt «Bankettmanager», aber keinen «Bankettleiter». Über das
    # Wort «leiter» gilt der Titel als Führungskraft (1).
    assert occupational_group("Bankettleiter") == "1"
    assert occupational_group("Cateringleiter") == "1"
    assert occupational_group("Serviceleiter") == "1"
    # «Bankettmitarbeiter» hat keine Zeile in der Liste: keine Gruppe, also
    # kein Betrag. Früher stand dort die Auffanggruppe Technik (3).
    assert occupational_group("Bankettmitarbeiter") == ""
    # Ein Koch ohne Leitung bleibt bei den personenbezogenen Dienstleistungen
    # (51, SGB 39105001).
    assert occupational_group("Koch") == "51"
    # Spitexleitung: Die Berufsliste des SGB führt «Spitexleiter» in Gruppe
    # 13. Über «leiter» galt der Titel bisher als Führungskraft (140 000).
    assert occupational_group("Spitexleiter") == "13"
    assert occupational_group("Spitexleiterin") == "13"
    assert occupational_group("Leiterin Spitex") == "13"
    assert job_level_wage("Spitexleiter", canton="SG", step=10_000) == 120_000
    # Die Pflegefachperson der Spitex führt nichts und bleibt in Gruppe 22.
    assert occupational_group("Spitex-Hauspfleger") != "13"
    # Eine Assistenz führt nichts: Sie bleibt Büro und Verwaltung.
    assert occupational_group("Assistenz der Schulleitung") == "4"
    assert occupational_group("Assistenz Pflegedienstleitung") == "4"
    # Die Fachfrau Gesundheit trägt den ISCO-Code 32 210. Sie fiel früher auf
    # die Auffanggruppe 3 und zeigte 90 000 Franken. T17 nennt für 32 6 203
    # Franken im Monat, das BFS für das Personal Sek. II 5 900.
    assert occupational_group("Fachfrau Gesundheit") == "32"
    assert occupational_group("Fachmann Gesundheit") == "32"
    assert occupational_group("FaGe") == "32"
    assert job_level_wage("Fachfrau Gesundheit", canton="SG", step=10_000) == 80_000
    assert job_level_wage("Pflegehelfer", canton="SG", step=10_000) == 60_000
    # «Raumpflegerin» enthält «pflege» und galt darum als Verkauf.
    assert occupational_group("Raumpflegerin") == "91"
    assert occupational_group("Hilfsarbeiter") == "9"


def test_a_contact_person_does_not_decide_the_group() -> None:
    # «Kontakt: Herr Muster, Produktionsleiter» machte aus einem
    # Maschinenführer einen Produktionsleiter: 120 000 statt 70 000 Franken.
    ad = (
        "Als Maschinenführer bedienen Sie unsere Anlagen.\n"
        "Kontakt: Herr Muster, Produktionsleiter, Telefon 071 000 00 00."
    )
    assert occupational_group("Maschinenführer", ad) == "8"
    assert job_level_wage("Maschinenführer", ad, canton="SG", step=10_000) == 70_000
    # Ohne Beruf im Titel zählt die Beschreibung – ohne die Kontaktperson.
    assert occupational_group(
        "Mitarbeiter/in",
        "Aufgaben: Montage von Baugruppen.\nIhre Ansprechpartnerin: "
        "die Geschäftsführerin.",
    ) == "7"


def test_a_teaching_position_gets_no_salary() -> None:
    # Für Lehrstellen, Praktika und Aushilfen erhebt das BFS keinen
    # Medianlohn. Früher stand dort der Median der Hilfsarbeit (CHF 60'000).
    profile = {"ausbildung": "EFZ", "geburtsdatum": "01.01.1990"}
    text = "Bitte senden Sie uns Ihre Gehaltsvorstellung."
    for title in (
        "Lernende Kauffrau",
        "Lernender",
        "Praktikant",
        "Aushilfe",
        "Lehrstelle Detailhandel",
        "Schnupperlehre",
    ):
        assert is_trainee(title)
        assert job_level_wage(title, text, canton="SG") == 0
        assert annual_expectation(profile, title, text, today=TODAY) is None
        assert salary_sentence(profile, title, text, today=TODAY) == ""
        assert salary_calculation(profile, title, text) == [
            ("Lohn", "kein Betrag"),
            ("Grund", TRAINEE_HINT),
        ]
    # Eine Dauerstelle behält ihren Median.
    assert not is_trainee("Sachbearbeiter")
    assert job_level_wage("Sachbearbeiter", canton="SG", step=10_000) == 100_000


def test_leading_roles_with_a_line_in_the_sgb_list() -> None:
    # Diese Leitungen fielen über das Wort «leiter» in die Führungskräfte (1).
    # Die Berufsliste des SGB nennt für sie eine eigene Zeile.
    # «Leiter / Leiterin EDV» (33301038), «Informatik-Leiter» (51103434),
    # «Leiter / Leiterin Informatik und Kommunikation» (51103432) und
    # «IT Manager» (33301061): Gruppe 13.
    assert occupational_group("Leiter IT") == "13"
    assert occupational_group("IT-Leiter") == "13"
    assert occupational_group("Leiter Informatik") == "13"
    assert occupational_group("Informatikleiter") == "13"
    assert occupational_group("Leiter EDV") == "13"
    assert job_level_wage("Leiter IT", step=10_000) == 120_000
    # Eine Projektleitung führt ein Projekt, keinen Fachbereich:
    # «IT-Projektleiter» steht in Gruppe 25, darum nicht in 13.
    assert occupational_group("IT-Projektleiter") != "13"
    # «Lagerchef» (46103004) steht in Gruppe 43 «Bürokräfte Finanz- u.
    # Rechnungswesen, Statistik und Materialwirtschaft», also in Büro und
    # Verwaltung (4). «Leiter Lager» ist die getrennte Form davon;
    # «Logistiker, Lager» (51101926) steht ebenfalls in 43.
    assert occupational_group("Leiter Lager") == "4"
    assert occupational_group("Lagerchef") == "4"
    assert job_level_wage("Leiter Lager", step=10_000) == 80_000
    # Der Logistikbereich ist eine andere Stelle: «Bereichsleiter Logistik»
    # (33206027), «Logistikleiter» (51103267) und «Leiter Materialdisposition»
    # (33105100) stehen in Gruppe 13.
    assert occupational_group("Bereichsleiter Logistik") == "13"
    assert occupational_group("Leiter Logistik") == "13"
    assert occupational_group("Logistikleiter") == "13"
    assert occupational_group("Leiter Materialdisposition") == "13"
    assert job_level_wage("Leiter Logistik", step=10_000) == 120_000
    # «Leiter Verpflegung» führt die Verpflegung eines Betriebs:
    # «Betriebsleiter / Betriebsleiterin der Gemeinschaftsverpflegung»
    # (39101071) steht in Gruppe 14. Über «leiter» galt die Stelle früher als
    # Führungskraft (1, 130 000).
    assert occupational_group("Leiter Verpflegung") == "14"
    assert occupational_group("Verpflegungsleiter") == "14"
    assert occupational_group("Leiter Gemeinschaftsverpflegung") == "14"
    assert job_level_wage("Leiter Verpflegung", step=10_000) == 90_000
    # «Leiter / Leiterin Hauswirtschaft» (51101329): Gruppe 51.
    assert occupational_group("Leiter Hauswirtschaft") == "51"
    assert occupational_group("Hauswirtschaftsleiterin") == "51"
    assert job_level_wage("Leiter Hauswirtschaft", step=10_000) == 60_000
    # «Sicherheitschef» (51102122): Gruppe 13.
    assert occupational_group("Leiter Sicherheit") == "13"
    assert occupational_group("Sicherheitschef") == "13"
    # «Chef / Chefin Technischer Unterhalt» (29403036): Gruppe 31.
    assert occupational_group("Leiter Unterhalt") == "31"
    assert job_level_wage("Leiter Unterhalt", step=10_000) == 100_000
    # «Leiter Technik» und «Leiter Haustechnik» führen den technischen
    # Bereich: «Technischer Leiter / Technische Leiterin» (29401004) und
    # «Leiter / Leiterin Technischer Dienst» (29401009) stehen in Gruppe 13.
    # Über «leiter» galten beide früher als Führungskraft (1, 130 000).
    assert occupational_group("Leiter Technik") == "13"
    assert occupational_group("Technikleiter") == "13"
    assert occupational_group("Leiter Haustechnik") == "13"
    assert occupational_group("Haustechnikleiter") == "13"
    assert occupational_group("Technischer Leiter") == "13"
    assert job_level_wage("Leiter Technik", step=10_000) == 120_000
    # Eine Team- oder Schichtleitung führt nur einen Teil des Bereichs.
    assert occupational_group("Teamleiter Technik") == "31"
    assert occupational_group("Schichtleiter Technik") == "31"
    # «Leiter Reinigung»: Die Liste nennt nur «Direktor /
    # Direktorin Reinigungsunternehmen» (33101282). Das ist die Firma, nicht
    # die Abteilung. Darum bleibt es bei der Führungskraft (1).
    assert occupational_group("Leiter Reinigung") == "1"


def test_a_circuit_board_is_no_leader() -> None:
    # «Leiterplatten» enthält «leiter». Darum galt die Bestückung von
    # Leiterplatten als Führungskraft (1) und zeigte 120 000 Franken. Der
    # Titel führt niemanden: Er ist Produktionsarbeit (8).
    title = (
        "Produktionsmitarbeiter - Bestückung und Löten von Leiterplatten - "
        "befristet"
    )
    assert occupational_group(title) == "8"
    assert job_level_wage(title, canton="SG", step=10_000) == 70_000
    # Eine Leitung vor dem Werkstoff bleibt eine Leitung.
    assert occupational_group("Leiter Leiterplattenfertigung") == "1"


def test_a_plant_worker_is_one_of_the_lowest_levels() -> None:
    # Die Berufsliste des SGB führt «Betriebsarbeiter / Betriebsarbeiterin»
    # (47101048), «Fabrikangestellter / Fabrikangestellte» (47101122) und
    # «Betriebsgehilfe / Betriebsgehilfin» (47101037) in Gruppe 93, den
    # Hilfskräften bei der Herstellung von Waren. Das ist Hauptgruppe 9.
    title = "Betriebsmitarbeiterin Elektronikfertigung (Löterfahrung)"
    assert occupational_group(title) == "9"
    assert job_level_wage(title, canton="SG", step=10_000) == 60_000
    assert job_level_wage("Betriebsarbeiter", canton="SG", step=10_000) == 60_000
    assert job_level_wage("Fabrikangestellter", canton="SG", step=10_000) == 60_000


def test_the_occupation_list_names_the_group() -> None:
    # Die Berufsliste des SGB führt «ICT Supporter» (51101007) in ISCO 35 und
    # den «System Engineer» (29102014) in ISCO 25. Vorher traf kein Stichwort:
    # Beide Titel zeigten keinen Betrag.
    assert occupational_group("ICT Supporter") == "3"
    assert occupational_group("System Engineer") == "2"
    assert job_level_wage("System Engineer", step=10_000) == 120_000
    # Zwei Titel derselben Gruppe zahlen gleich viel: Die Liste nennt die
    # Gruppe, nicht den Lohn.
    assert occupational_group("ICT Supporter & Systemadministrator") == "3"
    # Ein Name mit Bindestrich trifft wie der Name mit Abstand.
    assert occupational_group("IT-Supporter") == "3"
    # Ein Name ohne Beruf entscheidet nicht: Die Liste führt «Mitarbeiter»
    # (29402027) in 31. Der Titel allein sagt nichts über die Stelle.
    assert occupational_group("Mitarbeiter/in") == ""


def test_english_title_words_are_translated() -> None:
    # Feste Tabelle: «Mechanical Engineer» wird zu «mechanical ingenieur», und
    # die Liste kennt «Ingenieur» (SGB 29102020, ISCO 25).
    assert occupational_group("Mechanical Engineer") == "2"
    proof = group_proof("Mechanical Engineer")
    assert proof["source"] == "Berufsliste"
    assert "Ingenieur" in proof["detail"]
    assert "29102020" in proof["detail"]
    # Die Tabelle ersetzt nur Wörter. Ein unbekanntes englisches Wort bleibt
    # stehen und ergibt keine Gruppe.
    assert occupational_group("Chief Happiness Officer") == ""
    assert job_level_wage("Chief Happiness Officer", step=10_000) == 0
    # Ein Titel, den die Liste selbst auf Englisch führt, trifft direkt.
    assert occupational_group("Network Administrator") == "2"


def test_the_original_name_comes_first() -> None:
    # Die Liste führt «Accountant» (33203066) und «Buchhalter» (33203029).
    # Der Titel steht auf Englisch da, darum gilt «Accountant»: Die
    # Übersetzung kommt erst, wenn der Titel selbst nichts trifft.
    proof = group_proof("Accountant")
    assert proof["group"] == "33"
    assert "Accountant" in proof["detail"]
    assert "33203066" in proof["detail"]


def test_a_lower_education_lowers_the_amount() -> None:
    # Ein «Speditionskaufmann» steht in der Berufsgruppe 33 (Median 7 900).
    # Der Median nach Ausbildung EFZ liegt tiefer: 6 624 x 13 = 86 112 ->
    # 90 000 statt 120 000.
    profile = {"geschlecht": "m", "ausbildung": "EFZ", "gehalt_rundung": "10000"}
    offer = salary_offer(profile, "Speditionskaufmann")
    assert offer["group"] == "33"
    assert offer["lowered"] is True
    assert offer["rounded"] == 90_000
    assert "Median nach Ausbildung" in offer["basis"]
    # Bei einer Führungskraft zählt die Stelle: Der Abschluss senkt nichts.
    boss = salary_offer(profile, "Geschäftsführer")
    assert boss["lowered"] is False
    # Gruppe 1, Mann: 10 787 x 13 = 140 231 -> 150 000.
    assert boss["rounded"] == 150_000


def test_the_note_names_a_lowered_education() -> None:
    # Der Hinweis im Lohnfenster nennt beide Fälle: die Stelle deckelt die
    # Ausbildung, und die Ausbildung senkt den Betrag.
    from autoapplication.core.salary import salary_note

    lowered = salary_options(
        {"ausbildung": "EFZ", "gehalt_rundung": "10000"}, "Speditionskaufmann"
    )
    note = salary_note(lowered)
    assert "Median Ihrer Ausbildung liegt tiefer" in note
    assert "liegt unter dem Niveau Ihrer Ausbildung" not in note

    capped = salary_options(
        {"ausbildung": "Universität", "gehalt_rundung": "10000"},
        "Speditionskaufmann",
    )
    note = salary_note(capped)
    assert "liegt unter dem Niveau Ihrer Ausbildung" in note
    assert "Median Ihrer Ausbildung liegt tiefer" not in note

    # Beide Fälle können in einem Fenster stehen, dazu das Pensum.
    both = salary_note(lowered + capped, pensum="80 %")
    assert "Median Ihrer Ausbildung liegt tiefer" in both
    assert "liegt unter dem Niveau Ihrer Ausbildung" in both
    assert "Pensum von 80 %" in both


def test_the_note_names_a_broad_group() -> None:
    # Der Median einer Gruppe mit vielen Berufen ist nicht der Lohn eines
    # Berufs. Das Fenster sagt es und nennt die Zahl der Berufe.
    from autoapplication.core.salary import salary_note

    options = salary_options(
        {"ausbildung": "Universität", "gehalt_rundung": "10000"},
        "Speditionskaufmann",
    )
    note = salary_note(options)
    assert "nicht der Lohn Ihres Berufs" in note
    assert "kaufmännische Fachkräfte" in note
    assert "Berufe in dieser Gruppe" in note
    # Gilt der Median der Ausbildung, ist es nicht der Median der Gruppe.
    lowered = salary_options(
        {"ausbildung": "EFZ", "gehalt_rundung": "10000"}, "Speditionskaufmann"
    )
    assert "nicht der Lohn Ihres Berufs" not in salary_note(lowered)


def test_the_basis_says_it_is_no_wage_for_the_occupation() -> None:
    # Die Vorschau des Entwurfs nennt die Grundlage. Sie sagt auch, dass der
    # Gruppenmedian nicht der Lohn des Berufs ist.
    text = "Bitte nennen Sie Ihre Gehaltsvorstellung."
    profile = {"geschlecht": "m", "ausbildung": "Universität", "gehalt_rundung": "10000"}
    basis = salary_basis(profile, "Speditionskaufmann", text)
    assert "nicht der Lohn Ihres Berufs" in basis
    assert "kaufmännische Fachkräfte" in basis
    # Gilt der Median der Ausbildung, ist es nicht der Gruppenmedian.
    lowered = salary_basis(
        {"geschlecht": "m", "ausbildung": "EFZ", "gehalt_rundung": "10000"},
        "Speditionskaufmann",
        text,
    )
    assert "nicht der Lohn Ihres Berufs" not in lowered


def test_the_statement_names_whether_the_letter_asks_for_a_wage() -> None:
    # Die Lohnvorstellung steht nur im Brief, wenn die Anzeige danach fragt.
    # Die Zeile folgt dem fertigen Brief, nicht nur der Anzeige.
    from autoapplication.core.salary import salary_statement

    asked = "Bitte nennen Sie Ihre Gehaltsvorstellung."
    satz = "Meine Lohnvorstellung liegt bei CHF 90'000 (Jahreslohn inklusive 13. Monatslohn)."
    brief = f"Sehr geehrte Damen und Herren\n\n{satz}\n\nFreundliche Grüsse\nMax Muster"
    # Der Satz steht im Brief: Die Zeile bestätigt es.
    assert "Lohnvorstellung steht im Brief" in salary_statement(
        "Speditionskaufmann", asked, letter=brief, sentence=satz
    )
    # Die Anzeige fragt, aber der Satz fehlt im Brief: Das sagt die Zeile.
    leer = "Sehr geehrte Damen und Herren\n\nFreundliche Grüsse\nMax Muster"
    assert "steht nicht im Brief" in salary_statement(
        "Speditionskaufmann", asked, letter=leer, sentence=satz
    )
    # Der Brief nennt schon einen Lohn: Der berechnete Satz bleibt draussen.
    assert "bereits eine Lohnvorstellung" in salary_statement(
        "Speditionskaufmann",
        asked,
        letter="Ich verlange CHF 95'000.\nFreundliche Grüsse",
        sentence=satz,
    )
    # Ohne Frage steht kein Satz im Brief, und die Zeile sagt warum.
    plain = "Wir bieten eine spannende Aufgabe."
    assert "fragt nicht nach dem Lohn" in salary_statement(
        "Speditionskaufmann", plain, letter=leer
    )
    # Eine Lehrstelle bekommt auch bei einer Frage keinen Betrag.
    assert "keinen Median" in salary_statement(
        "Lernende Informatikerin", asked, letter=leer
    )
    # Ein Titel ohne Berufsgruppe ebenso.
    assert "keiner Berufsgruppe" in salary_statement(
        "Fachkraft für besondere Aufgaben", asked, letter=leer
    )


@pytest.mark.parametrize(
    "text",
    [
        "Gehaltswünsche bitte angeben.",
        "Gehaltswuensche bitte angeben.",
        "Lohnwünsche erwünscht.",
        "Bitte Angabe des Lohns.",
        "Angabe über den Lohn.",
        "Bitte Wunschgehalt angeben.",
        "Lohnwunsch nennen.",
        "Salärwunsch nennen.",
        "Salärangabe erbeten.",
        "Gehaltsvorstellung angeben.",
        "Lohnvorstellung angeben.",
        "Gehaltsvorstellungen bitte in der Bewerbung.",
        "Bitte nennen Sie uns Ihren Lohn.",
        "Wir erwarten eine Lohnangabe.",
        "Bitte geben Sie Ihr Gehalt an.",
    ],
)
def test_the_ask_finds_the_common_wording(text: str) -> None:
    # Der Satz verlangt den Lohn: Das «G» steht.
    from autoapplication.core.salary import asks_for_salary

    assert asks_for_salary(text) is True


@pytest.mark.parametrize(
    "text",
    [
        "Wir bieten einen fairen Lohn.",
        "Lohn nach Vereinbarung.",
        "Was Sie von uns erwarten können: faire Löhne.",
        "Gehalt nach Vorgabe des Verbands.",
        "Lohnfortzahlung bei Krankheit.",
        "Lohnabrechnung am Monatsende.",
        "Gehaltsentwicklung nach Leistung.",
        "Gehaltsausweis beilegen.",
        "Unsere Löhne sind fair.",
        "Erwartungen an den Lohn besprechen wir im Gespräch.",
    ],
)
def test_the_ask_ignores_a_plain_mention(text: str) -> None:
    # Ein blosser Lohn oder eine Erwartung verlangt nichts.
    from autoapplication.core.salary import asks_for_salary

    assert asks_for_salary(text) is False


def test_the_ai_verdict_decides_the_salary_question() -> None:
    # «ja» gibt das G, «nein» lässt es weg. Ohne Befund entscheidet die
    # Wortprüfung.
    from autoapplication.core.salary import salary_asked

    assert salary_asked("", "ja") is True
    assert salary_asked("Das Gehalt nennen wir im Gespräch.", "nein") is False
    assert salary_asked("Bitte mit Gehaltsvorstellung.", "") is True
    assert salary_asked("", "") is False
    assert salary_asked("", "JA") is True


def test_an_explicit_request_beats_a_wrong_verdict() -> None:
    # Ein falscher Befund darf ein klares Verlangen nicht verstecken.
    # Der Satz stammt aus dem Inserat von pool-alpin.
    from autoapplication.core.salary import salary_asked

    ad = "Bitte Referenz «Mitarbeiter/in Einkauf» im Betreff und deine Gehaltsvorstellung angeben."
    assert salary_asked("", "nein", ad) is True
    assert salary_asked("", "nein", "Disposition und Zoll.") is False
    # Der Befund steht nur in der Beschreibung, das Verlangen im Rohdatensatz.
    assert (
        salary_asked(
            "Disposition und Zoll.",
            "nein",
            "Disposition und Zoll.\n" + ad,
        )
        is True
    )
    # Eine blosse Nennung verlangt nichts und lässt «nein» gelten.
    assert (
        salary_asked("", "nein", "Gehaltsvorstellung: CHF 90'000.") is False
    )
    assert (
        salary_asked("", "nein", "Ihre Gehaltsvorstellung besprechen wir im Gespräch.")
        is False
    )


def test_a_checked_wage_without_a_value_blocks_the_mail() -> None:
    # Der Haken gesetzt und kein Lohnwert: kein Entwurf.
    from autoapplication.core.salary import salary_needs_amount

    assert salary_needs_amount(True, "") is True
    assert salary_needs_amount(True, "   ") is True
    assert salary_needs_amount(True, "CHF 90'000") is False
    # Ohne Haken entsteht der Entwurf auch ohne Lohnwert.
    assert salary_needs_amount(False, "") is False


def test_the_salary_line_goes_in_and_out_of_the_letter() -> None:
    # Der Haken in der Vorschau setzt den Satz ein und nimmt ihn wieder weg.
    from autoapplication.core.salary import add_salary_line, remove_salary_line

    brief = (
        "Sehr geehrte Damen und Herren\n\nGerne bewerbe ich mich.\n\n"
        "Freundliche Grüsse\nMax Muster"
    )
    satz = "Meine Lohnvorstellung liegt bei CHF 90'000."
    mit = add_salary_line(brief, satz)
    assert satz in mit
    assert mit.index(satz) < mit.index("Freundliche Grüsse")
    zurueck = remove_salary_line(mit, satz)
    assert satz not in zurueck
    assert "Gerne bewerbe ich mich." in zurueck
    assert "Freundliche Grüsse" in zurueck
    assert "\n\n\n" not in zurueck


def test_purchase_without_leadership_is_commercial_work() -> None:
    # «Mitarbeiter/in Einkauf» nennt nur das Fachgebiet. Die Berufsliste führt
    # Einkaufsassistent, Einkaufsdisponent und Einkaufskoordinator in 33.
    # Leitungen und das Einkaufszentrum behalten ihre Gruppe.
    assert occupational_group("Mitarbeiter/in Einkauf") == "33"
    assert occupational_group("Mitarbeiter Einkauf") == "33"
    assert occupational_group("Einkaufschef") == "13"
    assert occupational_group("Einkaufsleiter") == "13"
    assert occupational_group("Einkaufszentrumsleiter") == "14"


def test_the_list_refines_a_coarse_keyword() -> None:
    # «Verkäufer» nennt die Liste in 52 (SGB 31102002), das Stichwort nur die
    # Hauptgruppe 5. Die Untergruppe gilt: Sie hat einen eigenen Median.
    assert occupational_group("Verkäufer") == "52"
    assert occupational_group("Koch") == "51"
    assert occupational_group("Techniker") == "31"
    # Eine geprüfte Untergruppe bleibt stehen: «Hauswart» zählt zur Reinigung
    # (91), auch wenn die Liste für den Namen 51 nennt.
    assert occupational_group("Hauswart") == "91"
    # «Sachbearbeiter» bleibt bei den kaufmännischen Fachkräften (33), auch
    # wenn die Liste 43 nennt.
    assert occupational_group("Sachbearbeiter") == "33"


def test_the_list_decides_only_in_the_title() -> None:
    # In einer langen Anzeige steht fast immer ein Berufsname. Die Liste darf
    # darum nur im Titel entscheiden: Sonst bekäme «Mitarbeiter» über den Satz
    # «Sie arbeiten mit unseren System Engineers» einen Betrag.
    description = (
        "Wir sind ein IT-Dienstleister. Sie arbeiten mit unseren System "
        "Engineers zusammen und betreuen die Anwender."
    )
    assert occupational_group("Mitarbeiter", description) == ""
    assert job_level_wage("Mitarbeiter", description, step=10_000) == 0
    # Im Titel entscheidet die Liste weiter.
    assert occupational_group("System Engineer") == "2"
    # Auch der Beleg kommt dann aus dem Titel, nicht aus der Beschreibung.
    proof = group_proof("Mitarbeiter", description)
    assert proof["group"] == ""
    assert proof["detail"] == ""


def test_the_proof_names_the_line_of_the_list() -> None:
    # Jeder Treffer nennt seine Zeile mit Stammcode. So ist sichtbar, warum
    # ein Titel in dieser Gruppe liegt.
    proof = group_proof("ICT Supporter")
    assert proof["group"] == "3"
    assert proof["label"] == "Technik"
    assert proof["source"] == "Berufsliste"
    assert "ICT Supporter" in proof["detail"]
    assert "51101007" in proof["detail"]
    offer = salary_offer({"gehalt_rundung": "10000"}, "ICT Supporter")
    assert "Beleg" in offer["basis"]
    assert "51101007" in offer["basis"]
    rows = dict(salary_sources({}, "ICT Supporter", ""))
    assert "51101007" in rows["Berufsgruppe der Stelle"]
    # Auch ein Stichwort-Titel nennt seine Zeile, wenn die Liste sie kennt.
    proof = group_proof("Raumpflegerin")
    assert proof["group"] == "91"
    assert proof["source"] == "Berufsliste"
    # Ohne Zeile in der Liste bleibt das Stichwort der Beleg.
    proof = group_proof("Cateringleiter")
    assert proof["group"] == "1"
    assert proof["source"] == "Stichwort"
    assert "catering" in proof["detail"]


def test_an_unknown_title_gets_no_amount() -> None:
    # Ohne belegte Berufsgruppe gibt es keinen Median. Früher stand dort die
    # Auffanggruppe Technik, also eine geschätzte Zahl.
    profile = {"ausbildung": "EFZ", "geburtsdatum": "01.01.1990"}
    title = "Fachkraft für besondere Aufgaben"
    text = "Bitte senden Sie uns Ihre Gehaltsvorstellung."
    assert occupational_group(title) == ""
    assert job_level_wage(title, text, canton="SG", step=10_000) == 0
    assert annual_expectation(profile, title, text, today=TODAY) is None
    assert salary_sentence(profile, title, text, today=TODAY) == ""
    assert salary_calculation(profile, title, text) == [
        ("Lohn", "kein Betrag"),
        ("Grund", NO_GROUP_HINT),
    ]
    offer = salary_offer(profile, title, text, today=TODAY, canton="SG")
    assert offer["unknown"] is True
    assert offer["median"] == 0
    assert offer["monthly"] == 0
    assert offer["basis"] == f"{NO_GROUP_HINT}, Region Ostschweiz"
    option = salary_options(profile, title, text, today=TODAY)[0]
    assert option["amount"] == "–"
    assert option["caption"] == NO_GROUP_HINT
    # Ein Betrag im Inserat bleibt ohne Vergleich: Es fehlt die Grundlage.
    assert salary_comparison(profile, title, "Lohn CHF 90'000.", today=TODAY) == []
    rows = dict(salary_sources(profile, title, text))
    assert "nicht belegt" in rows["Berufsgruppe der Stelle"]
    # Die Grundlage nennt den Grund und keine Zahl.
    basis = salary_basis(profile, title, text, canton="SG")
    assert basis == NO_GROUP_HINT
    assert "CHF" not in basis


def test_age_from_the_birthday() -> None:
    assert age_on("14.03.1985", TODAY) == 41
    assert age_on("1985-03-14", TODAY) == 41
    assert age_on("") is None
    assert age_on("31.02.1985", TODAY) is None


def test_rounding_to_the_next_ten_thousand() -> None:
    assert round_up(69_780, 10_000) == 70_000
    assert round_up(70_000, 10_000) == 70_000
    # Ohne Schritt wird nicht aufgerundet.
    assert round_up(69_780, 0) == 69_780
    assert format_chf(80_000) == "80'000"


def test_sentence_only_when_the_ad_asks() -> None:
    assert salary_sentence({}, "Verkäufer", "Disposition und Zoll.") == ""
    sentence = salary_sentence(
        {"geschlecht": "f", "geburtsdatum": "01.01.1980", "gehalt_rundung": "10000"},
        "Verkäuferin",
        "Bitte nennen Sie Ihre Gehaltsvorstellung.",
        today=TODAY,
    )
    assert sentence == (
        "Meine Lohnvorstellung liegt bei CHF 70'000 "
        "(Jahreslohn inklusive 13. Monatslohn)."
    )


def test_salary_line_stands_before_the_sign_off() -> None:
    letter = (
        "Sehr geehrte Damen und Herren\n\nText.\n\n"
        "Freundliche Grüsse\n\nErika Muster"
    )
    result = add_salary_line(letter, "Satz zur Lohnvorstellung.")
    assert "Text.\n\nSatz zur Lohnvorstellung.\n\nFreundliche Grüsse" in result
    # Zweimal einsetzen ändert nichts mehr.
    assert add_salary_line(result, "Satz zur Lohnvorstellung.") == result


def test_salary_mention_names_the_sentence() -> None:
    from autoapplication.core.salary import salary_mention

    text = (
        "Deine Aufgaben: Du leitest das Team.\n\n"
        "Wir freuen uns auf Ihre Bewerbung mit Gehaltsvorstellung."
    )
    assert salary_mention(text) == (
        "Wir freuen uns auf Ihre Bewerbung mit Gehaltsvorstellung."
    )
    assert salary_mention("Disposition und Zoll.") == ""
    assert salary_mention("") == ""


def test_education_level_from_the_profile_text() -> None:
    from autoapplication.core.salary import education_level

    assert education_level("Speditionskaufmann EFZ") == "efz"
    assert education_level("Kaufmännische Lehre") == "efz"
    assert education_level("BSc FH Informatik") == "fh"
    assert education_level("eidg. Fachausweis Logistik") == "fachausweis"
    assert education_level("Gymnasiale Maturität") == "matur"
    assert education_level("Universität Zürich, Master") == "uni"
    assert education_level("angelernt") == "intern"
    assert education_level("obligatorische Schule") == "obligatorisch"
    assert education_level("") == ""


def test_the_job_caps_a_higher_education() -> None:
    text = "Bitte nennen Sie Ihre Gehaltsvorstellung."
    profile = {
        "geschlecht": "m",
        "ausbildung": "Universität Zürich, Master",
        "geburtsdatum": "01.05.1980",
        "gehalt_rundung": "10000",
    }
    # Ein Verkaufsjob zahlt nicht den Median einer Universität: Es gilt der
    # Median der Berufsgruppe, Verkauf, Mann, 40-49 = 80 000.
    assert annual_expectation(profile, "Verkäufer", text, today=TODAY) == 80_000

    # Ohne Ausbildung ergibt dieselbe Stelle denselben Betrag.
    plain = {"geschlecht": "m", "geburtsdatum": "01.05.1980", "gehalt_rundung": "10000"}
    assert annual_expectation(plain, "Verkäufer", text, today=TODAY) == 80_000
    # Die Reinigungskraft bleibt bei der Reinigung, auch mit Master:
    # Mann, 40-49, 4 798 x 13 = 62 374 -> 70 000.
    assert (
        annual_expectation(profile, "Reinigungskraft", text, today=TODAY)
        == 70_000
    )


def test_no_second_salary_when_the_letter_already_names_one() -> None:
    letter = (
        "Sehr geehrte Damen und Herren\n\nText.\n\n"
        "Meine Gehaltsvorstellung liegt bei CHF 85'000 "
        "(Jahreslohn inklusive 13. Monatslohn).\n\n"
        "Freundliche Grüsse\n\nErika Muster"
    )
    sentence = (
        "Meine Lohnvorstellung liegt bei CHF 90'000 "
        "(Jahreslohn inklusive 13. Monatslohn)."
    )
    assert add_salary_line(letter, sentence) == letter
    assert mentions_salary(letter) is True


def test_the_word_in_a_job_title_does_not_block_the_sentence() -> None:
    # Der Titel «… mit Gehaltsvorstellung» ist keine Lohnangabe.
    letter = (
        "Sehr geehrte Damen und Herren\n\n"
        "Über ostjob.ch bin ich auf Ihre Ausschreibung als Disponentin mit "
        "Gehaltsvorstellung aufmerksam geworden.\n\n"
        "Freundliche Grüsse\n\nErika Muster"
    )
    sentence = (
        "Meine Lohnvorstellung liegt bei CHF 90'000 "
        "(Jahreslohn inklusive 13. Monatslohn)."
    )

    assert mentions_salary(letter) is False
    assert sentence in add_salary_line(letter, sentence)


def test_a_plain_word_salary_does_not_block_the_sentence() -> None:
    letter = (
        "Sehr geehrte Damen und Herren\n\n"
        "Über das Gehalt spreche ich gerne im Gespräch.\n\n"
        "Freundliche Grüsse\n\nErika Muster"
    )
    sentence = "Meine Lohnvorstellung liegt bei CHF 90'000 (Jahreslohn inklusive 13. Monatslohn)."
    result = add_salary_line(letter, sentence)
    assert result.count("Lohnvorstellung") == 1
    assert sentence in result


def test_birth_date_problem_reports_bad_dates() -> None:
    assert birth_date_problem("") == ""
    assert birth_date_problem("14.03.1985") == ""
    assert "kein gültiges Datum" in birth_date_problem("1985-13-01")
    assert "kein gültiges Datum" in birth_date_problem("31.02.1985")
    assert "liegt in der Zukunft" in birth_date_problem("01.01.2030")
    assert "Alter von" in birth_date_problem("01.01.1900")


def test_salary_basis_names_level_median_band_and_amount() -> None:
    import re

    text = "Bitte nennen Sie Ihre Gehaltsvorstellung."
    profile = {
        "geschlecht": "m",
        "ausbildung": "Speditionskaufmann EFZ",
        "geburtsdatum": "01.01.1985",
        "gehalt_rundung": "10000",
    }
    basis = salary_basis(profile, "Speditionskaufmann", text, today=TODAY)
    # Die Ausbildung (EFZ) liegt tiefer als die Berufsgruppe 33
    # (kaufmännische Fachkräfte, SGB 34501016 für «Speditionskaufmann»):
    # Darum gilt der Median nach Ausbildung.
    assert "Median nach Ausbildung" in basis
    assert "Berufsgruppe kaufmännische Fachkräfte" in basis
    assert re.search(r"Median CHF [0-9']+ im Monat \(Mann\)", basis)
    assert "Altersband 40–49" in basis
    assert "aufgerundet auf CHF 90'000" in basis

    # Ohne Lohnfrage in der Anzeige gibt es keine Grundlage.
    assert salary_basis({"geschlecht": "m"}, "Verkäufer", "Nur Aufgaben.", today=TODAY) == ""


def test_fachhochschule_is_not_read_as_university() -> None:
    # «Fachhochschule» enthält «hochschule»: die Fachhochschule entscheidet.
    assert education_level("Fachhochschule") == "fh"
    assert education_level("Pädagogische Hochschule Zürich") == "fh"
    assert education_level("Hochschule Luzern") == "fh"
    assert education_level("BSc FH Informatik") == "fh"
    # Die Universität bleibt Universität, auch mit «Hochschule» im Text.
    assert education_level("Universität Zürich") == "uni"
    assert education_level("ETH Zürich") == "uni"
    assert education_level("Universitäre Hochschule") == "uni"


def test_a_higher_education_meets_the_ceiling_of_the_job() -> None:
    text = "Bitte nennen Sie Ihre Gehaltsvorstellung."
    fh = {
        "geschlecht": "m",
        "ausbildung": "Fachhochschule",
        "geburtsdatum": "01.05.1980",
        "gehalt_rundung": "10000",
    }
    uni = {
        "geschlecht": "m",
        "ausbildung": "Universität Zürich, Master",
        "geburtsdatum": "01.05.1980",
        "gehalt_rundung": "10000",
    }
    # «Techniker» steht in 31 (SGB 11401110): Mann, 40-49 ergibt
    # 7 592 x 13 = 98 696 -> 100 000. Der Median der Ausbildung EFZ liegt
    # tiefer: 6 624 x 13 = 86 112 -> 90 000.
    efz = {
        "geschlecht": "m",
        "ausbildung": "Speditionskaufmann EFZ",
        "geburtsdatum": "01.05.1980",
        "gehalt_rundung": "10000",
    }
    eigen = {
        "geschlecht": "m",
        "geburtsdatum": "01.05.1980",
        "gehalt_rundung": "10000",
    }
    assert annual_expectation(eigen, "Techniker", text, today=TODAY) == 100_000
    # EFZ liegt tiefer als die Stelle und senkt den Betrag. FH und Universität
    # liegen darüber; die Stelle deckelt sie auf denselben Betrag.
    assert annual_expectation(efz, "Techniker", text, today=TODAY) == 90_000
    assert annual_expectation(fh, "Techniker", text, today=TODAY) == 100_000
    assert annual_expectation(uni, "Techniker", text, today=TODAY) == 100_000
    assert "liegt tiefer als Fachhochschule/PH" in salary_basis(
        fh, "Techniker", text, today=TODAY
    )


def test_region_of_reads_short_and_long_canton_names() -> None:
    assert region_of("ZH") == "4"
    assert region_of("zh") == "4"
    assert region_of("Zürich") == "4"
    assert region_of("SG") == "5"
    assert region_of("St. Gallen") == "5"
    assert region_of("TI") == "7"
    assert region_of("") == ""
    assert region_of("Berlin") == ""


def test_canton_gives_the_regional_median() -> None:
    text = "Bitte nennen Sie Ihre Gehaltsvorstellung."
    # Ohne Ausbildung zählt allein die Berufsgruppe der Stelle. So ist der
    # Kanton deutlich sichtbar: Technik, Mann, 40-49.
    base = {
        "geschlecht": "m",
        "geburtsdatum": "01.05.1980",
        "gehalt_rundung": "10000",
    }
    assert annual_expectation(base, "Techniker", text, today=TODAY) == 100_000
    assert annual_expectation(base, "Techniker", text, today=TODAY, canton="ZH") == 110_000
    assert annual_expectation(base, "Techniker", text, today=TODAY, canton="SG") == 100_000
    assert annual_expectation(base, "Techniker", text, today=TODAY, canton="TI") == 80_000
    assert "Region Zürich" in salary_basis(
        base, "Techniker", text, today=TODAY, canton="Zürich"
    )


def test_canton_scales_the_group_median_without_education() -> None:
    text = "Bitte nennen Sie Ihre Gehaltsvorstellung."
    man = {
        "geschlecht": "m",
        "geburtsdatum": "01.05.1980",
        "gehalt_rundung": "10000",
    }
    # Verkauf, Mann, 40-49, Tessin: 4 389 x 13 = 57 057 -> 60 000.
    assert annual_expectation(man, "Verkäufer", text, today=TODAY, canton="TI") == 60_000


def test_canton_for_zip_reads_the_place_of_the_job() -> None:
    assert canton_for_zip("9000") == "SG"
    assert canton_for_zip("8004") == "ZH"
    assert canton_for_zip("6900") == "TI"
    assert canton_for_zip("1201") == "GE"
    assert canton_for_zip(" 3000 ") == "BE"
    # Runde Stadt-PLZ ohne eigenen Eintrag folgen dem nächsten Code.
    assert canton_for_zip("8000") == "ZH"
    assert canton_for_zip("6000") == "LU"
    assert canton_for_zip("4000") == "BS"
    # Grenz-PLZ mit zwei Kantonen bleiben offen.
    assert canton_for_zip("1290") == ""
    assert canton_for_zip("") == ""
    assert canton_for_zip("999") == ""
    assert canton_for_zip("9999") == ""


def test_canton_of_job_prefers_the_field_then_the_zip() -> None:
    assert canton_of_job("SG, TG", "") == "SG"
    assert canton_of_job("St. Gallen", "") == "St. Gallen"
    assert canton_of_job("", "9000") == "SG"
    assert canton_of_job("", "") == ""


def test_plz_table_loads_despite_its_source_comments() -> None:
    from autoapplication.core import salary as module

    ranges = module._plz_ranges()
    assert len(ranges) > 1000
    assert all(isinstance(start, int) and isinstance(end, int) for start, end, _ in ranges)
    # Die erste Zeile der Datei ist ein Kommentar; die Tabelle beginnt danach.
    assert ranges[0][2] == "VD"
    assert canton_for_zip("1000") == "VD"


# Eine bekannte Stadt je Kanton: Kantonskürzel, Stadt, PLZ.
KNOWN_CITIES = (
    ("ZH", "Zürich", "8001"),
    ("BE", "Bern", "3001"),
    ("LU", "Luzern", "6003"),
    ("UR", "Altdorf", "6460"),
    ("SZ", "Schwyz", "6430"),
    ("OW", "Sarnen", "6060"),
    ("NW", "Stans", "6370"),
    ("GL", "Glarus", "8750"),
    ("ZG", "Zug", "6300"),
    ("FR", "Fribourg", "1700"),
    ("SO", "Solothurn", "4500"),
    ("BS", "Basel", "4001"),
    ("BL", "Liestal", "4410"),
    ("SH", "Schaffhausen", "8200"),
    ("AR", "Herisau", "9100"),
    ("AI", "Appenzell", "9050"),
    ("SG", "St. Gallen", "9000"),
    ("GR", "Chur", "7000"),
    ("AG", "Aarau", "5000"),
    ("TG", "Frauenfeld", "8500"),
    ("TI", "Bellinzona", "6500"),
    ("VD", "Lausanne", "1003"),
    ("VS", "Sion", "1950"),
    ("NE", "Neuchâtel", "2000"),
    ("GE", "Genève", "1201"),
    ("JU", "Delémont", "2800"),
)


@pytest.mark.parametrize("canton, city, plz", KNOWN_CITIES)
def test_each_canton_has_a_known_city_in_the_plz_table(canton, city, plz) -> None:
    assert canton_for_zip(plz) == canton, f"{plz} {city} sollte {canton} sein"


def test_salary_mention_ignores_invisible_characters() -> None:
    # Portale setzen weiche Trennzeichen oder geschützte Leerzeichen ein.
    assert salary_mention("Gehalts\u00advorstellung erbeten.") == (
        "Gehaltsvorstellung erbeten."
    )
    assert asks_for_salary("Bitte Gehalts\u00a0vorstellung angeben.") is True
    assert asks_for_salary("Bitte Gehalts\u2011vorstellung angeben.") is True


def test_salary_hint_reads_the_raw_record_of_the_ad() -> None:
    # Der Satz steht nur im Rohdatensatz, nicht in der Beschreibung.
    raw = {
        "contact": {"text": "Senden Sie uns Ihre Unterlagen mit Gehaltsvorstellung."},
        "title": "Filialleiter",
    }
    assert salary_hint("", raw_text(raw)) == (
        "Senden Sie uns Ihre Unterlagen mit Gehaltsvorstellung."
    )
    assert salary_hint("Nur Aufgaben.", raw_text(raw)) == (
        "Senden Sie uns Ihre Unterlagen mit Gehaltsvorstellung."
    )
    assert salary_hint("Nur Aufgaben.") == ""


def test_canton_code_reads_name_case_and_zip() -> None:
    assert canton_code("St. Gallen") == "SG"
    assert canton_code("st. gallen") == "SG"
    assert canton_code("SG, TG") == "SG"
    assert canton_code("") == ""
    assert canton_code("", "9436") == "SG"
    assert canton_code("", "1201") == "GE"
    # Ein Ortsname ist kein Kanton; dann entscheidet die PLZ.
    assert canton_code("Balgach", "8645") == "SG"
    assert canton_code("Unbekannt") == ""


def _chf(text: str) -> int:
    """Ersten Frankenbetrag aus einem Text lesen: «CHF 6'790 im Monat» → 6790."""
    return int(text.replace("CHF", "").replace("'", "").replace("+", "").split()[0])


def test_salary_calculation_lists_the_four_lines() -> None:
    profile = {"geschlecht": "m", "ausbildung": "efz", "gehalt_rundung": "5000"}
    rows = salary_calculation(
        profile, "Filialleiter", "Bitte mit Gehaltsvorstellung.", canton="SG"
    )
    assert [label for label, _ in rows] == [
        "Medianlohn",
        "Aufrundung",
        "Jahreslohn inkl. 13. Monatslohn",
        "Monatslohn (Jahreslohn : 13)",
    ]
    median = _chf(rows[0][1])
    annual = _chf(rows[2][1])
    # Der Jahreslohn ist der Median mal 13, aufgeschlagen auf 5000 Franken.
    assert annual == round_up(median * 13, 5000)
    assert annual % 5000 == 0
    assert "Schritte von CHF 5'000" in rows[1][1]
    assert _chf(rows[3][1]) == round(annual / 13)


def test_salary_calculation_ignores_numbers_in_the_ad() -> None:
    profile = {"geschlecht": "m", "ausbildung": "efz", "gehalt_rundung": "1000"}
    with_zip = salary_calculation(
        profile, "Filialleiter", "Arbeitsort 9436 Balgach. Gehaltsvorstellung.", canton="SG"
    )
    plain = salary_calculation(
        profile, "Filialleiter", "Bitte mit Gehaltsvorstellung.", canton="SG"
    )
    assert with_zip == plain
    # Die erste Zeile nennt den Median, nie einen Betrag aus der Anzeige.
    assert with_zip[0][0] == "Medianlohn"
    assert "aus der Anzeige" not in with_zip[0][1]
    # Kein Lohn von 9'436 Franken.
    assert _chf(with_zip[2][1]) != 9436


def test_salary_sources_name_the_profile_and_the_region() -> None:
    profile = {
        "ausbildung": "Speditionskaufmann EFZ",
        "geschlecht": "m",
        "geburtsdatum": "14.03.1980",
    }

    rows = dict(salary_sources(profile, "Verkäufer Bahnspedition", "", canton="SG"))

    assert "Speditionskaufmann EFZ" in rows["Profil: Ausbildung"]
    assert "Berufsausbildung" in rows["Profil: Ausbildung"]
    assert rows["Profil: Geschlecht"] == "Mann"
    assert "Altersband 40–49" in rows["Profil: Geburtsdatum"]
    assert "Region Ostschweiz" in rows["Kanton der Stelle"]
    assert "Dienstleistung und Verkauf" in rows["Berufsgruppe der Stelle"]
    # Die Ausbildung deckelt die Stelle oder senkt den Betrag.
    assert "deckelt die Stelle oder senkt den Betrag" in rows["Profil: Ausbildung"]
    # Der Verkaufsjob liegt unter der Ausbildung: Die Gruppe deckelt ihn.
    assert "deckelt den Median" in rows["Berufsgruppe der Stelle"]


def test_salary_sources_without_a_profile_use_the_job_group() -> None:
    rows = dict(salary_sources({}, "Disponent", ""))

    assert "keine Angabe" in rows["Profil: Ausbildung"]
    assert "zählt für den Median" in rows["Berufsgruppe der Stelle"]
    assert "ganzen Schweiz" in rows["Kanton der Stelle"]


def test_salary_calculation_works_without_a_salary_question() -> None:
    # «Gehalt …» rechnet immer, auch wenn die Anzeige nichts verlangt.
    rows = salary_calculation({}, "Techniker", "Nur Aufgaben und ein Team.")
    assert [label for label, _ in rows] == [
        "Medianlohn",
        "Aufrundung",
        "Jahreslohn inkl. 13. Monatslohn",
        "Monatslohn (Jahreslohn : 13)",
    ]


def test_job_education_level_reads_the_ad() -> None:
    assert job_education_level("Disponent", "Sie haben einen Master-Abschluss.") == "uni"
    assert job_education_level("Sachbearbeiter", "Abgeschlossene Berufslehre EFZ.") == "efz"
    # «Abgeschlossene Ausbildung» nennt keine Stufe.
    assert job_education_level("Techniker", "Abgeschlossene Ausbildung von Vorteil.") == ""
    assert job_education_level("Techniker", "Nur Aufgaben und ein Team.") == ""


def test_salary_options_show_one_amount_for_every_education() -> None:
    text = "Wir suchen mit Master."
    efz = {
        "ausbildung": "Speditionskaufmann EFZ",
        "geschlecht": "m",
        "gehalt_rundung": "10000",
    }
    master = {
        "ausbildung": "Universität Zürich, Master",
        "geschlecht": "m",
        "gehalt_rundung": "10000",
    }

    options = salary_options(efz, "Informatiker", text, canton="SG")
    assert [option["label"] for option in options] == ["Mit Ihrer Ausbildung"]
    # EFZ liegt tiefer als die Stelle: Der Median der Ausbildung gilt
    # (Ostschweiz, Mann: 6 437 x 13 = 83 681 -> 90 000).
    assert options[0]["amount"] == "CHF 90'000"
    assert options[0]["capped"] is False
    assert options[0]["lowered"] is True
    # Die Grundlage nennt die Berufsgruppe und das Geschlecht.
    assert "Berufsgruppe Technik" in options[0]["rows"][1][1]
    assert "Mann" in options[0]["rows"][1][1]
    # Eine höhere Ausbildung deckelt nur, sie hebt den Betrag nicht.
    higher = salary_options(master, "Informatiker", text, canton="SG")
    assert higher[0]["amount"] == "CHF 100'000"
    assert higher[0]["capped"] is True


def test_salary_details_name_gender_birth_and_rounding() -> None:
    profile = {
        "geschlecht": "m",
        "geburtsdatum": "14.03.1980",
        "gehalt_rundung": "5000",
    }

    rows = dict(salary_details(profile, today=TODAY, canton="SG"))

    assert rows["Geschlecht"] == "Mann"
    assert "Altersband 40–49" in rows["Geburtsdatum"]
    assert "CHF 5'000" in rows["Aufrundung"]
    assert "Region Ostschweiz" in rows["Kanton der Stelle"]


def test_without_a_value_the_wage_is_not_rounded() -> None:
    # Kein zweiter Wert im Code: Ohne Eintrag im Feld «Gehalt (aufrunden auf)»
    # gibt es keine Aufrundung.
    from autoapplication.core import config, salary

    assert config.DEFAULTS["profile"]["gehalt_rundung"] == ""
    assert salary.ROUNDING == 0
    assert rounding_step({}) == 0
    assert round_up(69_780) == 69_780

    text = "Bitte geben Sie Ihre Gehaltsvorstellung an."
    profile = {"geschlecht": "m", "gehalt_rundung": ""}
    offer = salary_offer(profile, "Verkäufer", text, today=TODAY)
    assert offer["rounded"] == offer["brutto"]
    assert offer["rounded"] == offer["median"] * 13
    assert offer["monthly"] == offer["median"]
    assert offer["rounding_extra"] == 0
    assert offer["rounding_warning"] == ""
    assert "keine Aufrundung" in salary_basis(
        profile, "Verkäufer", text, today=TODAY
    )
    rows = dict(salary_calculation(profile, "Verkäufer", text))
    assert rows["Aufrundung"] == "keine Aufrundung"
    assert salary_sentence(profile, "Verkäufer", text, today=TODAY) == (
        f"Meine Lohnvorstellung liegt bei CHF {format_chf(offer['rounded'])} "
        "(Jahreslohn inklusive 13. Monatslohn)."
    )


def test_the_rounding_step_comes_from_the_settings() -> None:
    assert rounding_step({}) == 0
    assert rounding_step({"gehalt_rundung": "5000"}) == 5000
    assert rounding_step({"gehalt_rundung": "5'000"}) == 5000
    # Leeres Feld oder unlesbare Angabe: keine Aufrundung.
    assert rounding_step({"gehalt_rundung": ""}) == 0
    assert rounding_step({"gehalt_rundung": "viel"}) == 0
    assert rounding_step({"gehalt_rundung": "0"}) == 0
    # Die Lohnvorstellung selbst folgt dem Schritt.
    text = "Bitte geben Sie Ihre Gehaltsvorstellung an."
    amount = annual_expectation(
        {"geschlecht": "m", "gehalt_rundung": "5000", "ausbildung": "efz"},
        "Filialleiter",
        text,
        canton="SG",
    )
    assert amount is not None and amount % 5000 == 0


def test_every_age_band_has_its_own_median() -> None:
    from autoapplication.core.salary import age_band

    assert age_band(None) == ""
    assert age_band(18) == "unter 20"
    assert age_band(25) == "20-29"
    assert age_band(35) == "30-39"
    assert age_band(41) == "40-49"
    assert age_band(58) == "50-64"
    assert age_band(66) == "über 64"

    text = "Bitte geben Sie Ihre Gehaltsvorstellung an."
    young = {
        "geschlecht": "m",
        "geburtsdatum": "01.01.2001",
        "gehalt_rundung": "10000",
    }  # 25 Jahre
    middle = {
        "geschlecht": "m",
        "geburtsdatum": "01.01.1991",
        "gehalt_rundung": "10000",
    }  # 35 Jahre
    # Verkaufskräfte (52, SGB 31102002), Mann, 20-29:
    # 5 503 x 5 654/7 276 = 4 276 -> 55 588 -> 60 000.
    assert annual_expectation(young, "Verkäufer", text, today=TODAY) == 60_000
    # Verkaufskräfte (52), Mann, 30-39: 5 503 x 7 132/7 276 = 5 394 -> 70 122
    # -> 80 000.
    assert annual_expectation(middle, "Verkäufer", text, today=TODAY) == 80_000


def test_pensum_of_the_ad_is_shown_next_to_the_full_time_wage() -> None:
    from autoapplication.core.salary import salary_offer

    profile = {
        "geschlecht": "m",
        "ausbildung": "efz",
        "geburtsdatum": "01.01.1985",
        "gehalt_rundung": "10000",
    }
    text = "Bitte geben Sie Ihre Gehaltsvorstellung an."
    offer = salary_offer(
        profile, "Speditionskaufmann", text, today=TODAY, pensum="80-100 %"
    )
    # Der Betrag gilt für 100 %: Median nach Ausbildung EFZ, Mann.
    assert offer["rounded"] == 90_000
    assert offer["monthly"] == 6_923
    assert offer["monthly_high"] == 6_923

    part = salary_offer(
        profile, "Speditionskaufmann", text, today=TODAY, pensum="80 %"
    )
    assert part["rounded"] == 90_000
    # 6 923 x 80 % = 5 538 im Monat.
    assert part["monthly_high"] == 5_538
    assert part["pensum_label"] == "80 %"
    option = salary_options(
        profile, "Speditionskaufmann", text, pensum="80 %"
    )[0]
    labels = [label for label, _value in option["rows"]]
    assert "Monatslohn bei Pensum 80 %" in labels


def test_the_sentence_names_the_pensum_of_the_ad() -> None:
    profile = {
        "geschlecht": "m",
        "ausbildung": "efz",
        "geburtsdatum": "01.01.1985",
        "gehalt_rundung": "10000",
    }
    text = "Bitte geben Sie Ihre Gehaltsvorstellung an."
    sentence = salary_sentence(
        profile, "Speditionskaufmann", text, today=TODAY, pensum="80 %"
    )
    assert sentence.startswith(
        "Meine Lohnvorstellung liegt bei CHF 90'000"
    )
    assert (
        "Für die ausgeschriebenen 80 % ergibt das CHF 5'538 im Monat."
        in sentence
    )
    # Ohne Pensum bleibt der Satz wie bisher.
    plain = salary_sentence(profile, "Speditionskaufmann", text, today=TODAY)
    assert plain.endswith("(Jahreslohn inklusive 13. Monatslohn).")


def test_large_rounding_gives_a_hint() -> None:
    from autoapplication.core.salary import salary_offer

    base = {
        "geschlecht": "m",
        "ausbildung": "efz",
        "geburtsdatum": "01.01.1985",
        "gehalt_rundung": "10000",
    }
    text = "Bitte geben Sie Ihre Gehaltsvorstellung an."
    # Ostschweiz, Führungskräfte, Mann: 10 222 x 13 = 132 886. Die Aufrundung
    # auf 140 000 macht 7 114 aus – mehr als die halbe Stufe von 10 000.
    offer = salary_offer(base, "Geschäftsführer", text, today=TODAY, canton="SG")
    assert offer["rounding_extra"] == 7_114
    assert "CHF 7'114" in offer["rounding_warning"]
    assert "CHF 5'000" in offer["rounding_warning"]
    option = salary_options(base, "Geschäftsführer", text, canton="SG")[0]
    assert "Hinweis zur Aufrundung" in [
        label for label, _value in option["rows"]
    ]
    # Eine kleinere Stufe hält die Vorstellung nahe am Median: 132 886 wird
    # zu 135 000, der Zuschlag von 2 114 ist kleiner als die halbe Stufe.
    fine = dict(base, gehalt_rundung="5000")
    assert (
        salary_offer(fine, "Geschäftsführer", text, today=TODAY, canton="SG")[
            "rounding_warning"
        ]
        == ""
    )


def test_the_ad_band_is_read_only_with_a_currency() -> None:
    from autoapplication.core.salary import ad_salary_band

    band = ad_salary_band("Wir zahlen CHF 6'500 – 7'500 pro Monat.")
    assert band == {
        "low": 6500,
        "high": 7500,
        "unit": "Monat",
        "text": "CHF 6'500–7'500 im Monat",
    }
    yearly = ad_salary_band("Gehalt CHF 80'000 bis 90'000 pro Jahr.")
    assert (yearly["low"], yearly["high"], yearly["unit"]) == (
        80_000,
        90_000,
        "Jahr",
    )
    single = ad_salary_band("CHF 5'500.– pro Monat")
    assert (single["low"], single["high"]) == (5_500, 5_500)
    # Eine PLZ und der 13. Monatslohn sind kein Lohn.
    assert ad_salary_band("Arbeitsort 9436 Balgach, 13. Monatslohn.") is None


def test_the_comparison_shows_where_the_offer_stands() -> None:
    from autoapplication.core.salary import salary_comparison

    profile = {
        "geschlecht": "m",
        "ausbildung": "Fachhochschule",
        "geburtsdatum": "01.05.1980",
        "gehalt_rundung": "10000",
    }
    rows = dict(
        salary_comparison(
            profile,
            "Techniker",
            "Wir zahlen CHF 6'500 – 7'500 pro Monat. Bitte "
            "Gehaltsvorstellung angeben.",
            today=TODAY,
            canton="SG",
        )
    )
    assert "CHF 6'500–7'500 im Monat" in rows["Lohn in der Anzeige"]
    assert "CHF 84'500–97'500 im Jahr" in rows["Lohn in der Anzeige"]
    # Die Vorstellung (CHF 110'000) liegt über diesem Band.
    assert "über dem Band" in rows["Anzeige und Vorstellung"]

    inside = dict(
        salary_comparison(
            profile,
            "Techniker",
            "CHF 100'000 bis 120'000 im Jahr. Gehaltsvorstellung erbeten.",
            today=TODAY,
            canton="SG",
        )
    )
    assert "im Band" in inside["Anzeige und Vorstellung"]
    # Ohne Betrag in der Anzeige gibt es nichts zu vergleichen.
    assert salary_comparison(profile, "Verkäufer", "Nur Aufgaben.") == []


def test_the_job_wage_follows_the_occupation_of_the_ad() -> None:
    # Alle Stellen im gleichen Kanton ergaben denselben Betrag: Der Wert hing
    # am Profil statt an der Stelle. Jetzt zählt die Berufsgruppe der Anzeige.
    text = "Bitte geben Sie Ihre Gehaltsvorstellung an."
    # Gerundet wird auf die nächste Stufe, nicht aufgerundet.
    assert (
        job_level_wage("Hilfsarbeiter Reinigung", text, canton="SG", step=10_000)
        == 60_000
    )
    assert job_level_wage("Techniker", text, canton="SG", step=10_000) == 90_000
    assert (
        job_level_wage("Geschäftsführer", text, canton="SG", step=10_000)
        == 120_000
    )
    # Die Region bleibt: derselbe Titel bringt im Tessin weniger.
    assert job_level_wage("Techniker", text, canton="TI", step=10_000) < (
        job_level_wage("Techniker", text, canton="SG", step=10_000)
    )
    # Ohne Kanton gilt die ganze Schweiz. Ohne Schritt bleibt der Betrag genau.
    assert job_level_wage("Techniker", text, step=10_000) == 100_000
    assert job_level_wage("Techniker", text) % 1_000 != 0


def test_the_zip_decides_the_canton_when_both_are_known() -> None:
    # Die PLZ gilt, auch wenn das Inserat einen anderen Kanton nennt.
    assert canton_code("AR", "9000") == "SG"
    assert canton_code("St. Gallen", "8645") == "SG"
    # Ohne PLZ zählt die Angabe.
    assert canton_code("AR") == "AR"
    assert canton_code("SG, TG") == "SG"


# ----------------------------------------------------------------------
# Ausbildung, die die Anzeige verlangt
# ----------------------------------------------------------------------
def test_the_education_the_ad_asks_for_lowers_a_broad_group() -> None:
    # «Mitarbeiter/in Einkauf» mit «abgeschlossener kaufmännischer
    # Ausbildung»: Die Gruppe der kaufmännischen Fachkräfte führt Berufe mit
    # Fachausweis und HF. Der Median der Gruppe (95'000 in der Ostschweiz)
    # gilt darum nicht für eine Stelle, die EFZ verlangt.
    ad = (
        "Aufgaben: Operativer Einkauf, Preis- und Vertragsverhandlungen.\n"
        "Anforderungen: Abgeschlossene kaufmännische Ausbildung oder "
        "vergleichbare Zusatz-Ausbildung.\n"
    )
    assert (
        job_level_wage("Mitarbeiter/in Einkauf (m/w)", ad, canton="SG", step=5000)
        == 80000
    )
    offer = salary_offer(
        {"ausbildung": "Fachhochschule"}, "Mitarbeiter/in Einkauf (m/w)", ad, canton="SG"
    )
    assert offer["level"] == "efz"
    assert offer["lowered"] is True
    assert offer["brutto"] == 78988


def test_a_job_title_is_not_a_requirement() -> None:
    # «Speditionskaufmann» ist ein Berufsname. Mit Hochschulabschluss bleibt
    # es beim Deckel der Berufsgruppe.
    offer = salary_offer(
        {"ausbildung": "Fachhochschule"},
        "Speditionskaufmann",
        "Speditionskaufmann\nDisposition, Transport und Zoll",
        canton="SG",
    )
    assert offer["level"] == "fh"
    assert offer["capped"] is True
    assert offer["lowered"] is False


def test_purchase_roles_are_commercial_work_not_sales() -> None:
    # «Stammdatenpflege» traf «pflege» und «Versorgungssicherheit» traf
    # «sicherheit»: Beide Einkaufsstellen galten als Dienstleistung und
    # Verkauf und zeigten CHF 70'000. Beschreibungswörter zählen jetzt nur
    # als ganzes Wort; Einkauf und Beschaffung stehen in Gruppe 33.
    assert occupational_group(
        "Projekteinkäufer 100% (m/w/d)",
        "Stammdatenpflege in SAP und die Beschaffung von Prototypen.",
    ) == "33"
    assert occupational_group(
        "Operational Buyer (m/w/d)",
        "Versorgungssicherheit und Lieferantenmanagement.",
    ) == "33"
    # Die Beschreibung allein löst die Stichwörter nicht mehr aus.
    assert occupational_group(
        "Mitarbeiter 100% (m/w/d)", "Stammdatenpflege in SAP."
    ) == ""
    assert occupational_group(
        "Mitarbeiter 100% (m/w/d)", "Versorgungssicherheit ist wichtig."
    ) == ""
    # Ein Berufsname der Liste bleibt seine Gruppe: «Lead Buyer» steht in 13.
    assert occupational_group("Lead Buyer (m/w/d)") == "13"
    profile = {"geschlecht": "m", "gehalt_rundung": "5000"}
    assert salary_offer(
        profile,
        "Projekteinkäufer 100% (m/w/d)",
        "Stammdatenpflege in SAP und die Beschaffung von Prototypen.",
        canton="SG",
    )["rounded"] == 110_000
    assert salary_offer(
        profile,
        "Operational Buyer (m/w/d)",
        "Versorgungssicherheit und Lieferantenmanagement.",
        canton="SG",
    )["rounded"] == 110_000


def test_sales_in_a_freight_forwarder_is_commercial_work() -> None:
    # «Verkauf Bahnspedition» galt über «verkauf» als Dienstleistung und
    # Verkauf (CHF 70'000). Die kaufmännische Grundausbildung in der
    # Spedition gilt als EFZ; die Berufsgruppe ist 33.
    ad = (
        "Verkauf von Speditions- und Transportdienstleistungen.\n"
        "Profil: Kaufmännische Grundausbildung mit Erfahrung in Spedition, "
        "Transport oder Logistik."
    )
    assert occupational_group("Verkauf Bahnspedition 80-100%", ad) == "33"
    # «Verkäufer Bahnspedition» bleibt bei seiner Gruppe.
    assert occupational_group("Verkäufer Bahnspedition") == "5"
    profile = {"geschlecht": "m", "gehalt_rundung": "5000"}
    offer = salary_offer(
        profile, "Verkauf Bahnspedition 80-100%", ad, canton="SG"
    )
    assert offer["level"] == "efz"
    assert offer["rounded"] == 85_000


def test_description_words_do_not_give_sales_and_logistics_jobs_a_wrong_group() -> None:
    # «Sicherheit und Ordnung», «Pflege der Stammdaten», ein «guter Service»
    # und die «Reinigung des Versandbereichs» sind Nebenaufgaben. Sie machten
    # aus Logistik- und Bürostellen Dienstleistung (5) oder Reinigung (91).
    # In der Beschreibung zählen diese Wörter nicht, und die Reinigung gilt
    # erst, wenn keine andere Gruppe passt.
    assert occupational_group(
        "Mitarbeiter Wareneingang",
        "Sie kontrollieren die eingehende Ware und leiten sie an die richtigen "
        "Lagerplätze weiter. Sie achten auf Sicherheit und Ordnung am "
        "Arbeitsplatz. Sie bedienen den Stapler.",
    ) == "8"
    assert occupational_group(
        "Mitarbeiter Warenausgang",
        "Sie kommissionieren und verpacken Waren für den Versand. Sie sind "
        "zuständig für die Reinigung des Versandbereichs. Sie arbeiten mit "
        "dem Verkauf zusammen.",
    ) == "8"
    # «mit dem Verkauf» und «mit der Logistik» nennen Kollegen, nicht die
    # Stelle. Eine reine Reinigungsstelle bleibt Reinigung (91).
    assert occupational_group(
        "Mitarbeiter 100% (m/w/d)",
        "Sie arbeiten mit dem Verkauf und der Logistik zusammen.",
    ) == ""
    assert occupational_group(
        "Mitarbeiter 100% (m/w/d)", "Sie sorgen für Sicherheit und Ordnung."
    ) == ""
    assert occupational_group(
        "Mitarbeiter 100% (m/w/d)",
        "Sie sorgen für einen guten Service und pflegen die Stammdaten.",
    ) == ""
    assert occupational_group(
        "Mitarbeiter 100% (m/w/d)",
        "Sie sind zuständig für die Reinigung der Büroräume.",
    ) == "91"


def test_typical_sales_and_logistics_titles_have_their_own_group() -> None:
    # «Vertrieb» fehlte als Stichwort: «Vertriebsmitarbeiter» hing an der
    # Beschreibung und galt als Büro (4) oder Dienstleistung (5). Der
    # Vertriebsleiter steht in der Berufsliste in 13 (SGB 31107060), der
    # Teamleiter im Handel (14).
    assert occupational_group("Vertriebsmitarbeiter 100% (m/w/d)") == "5"
    assert occupational_group("Vertriebsinnendienst") == "5"
    assert occupational_group("Mitarbeiter Vertrieb") == "5"
    assert occupational_group("Leiter Vertrieb") == "13"
    assert occupational_group("Teamleiter Vertrieb") == "14"
    # «Sales Manager» war über «manager» eine Führungskraft der Gruppe 1.
    # Die Berufsliste führt «Salesmanager» (SGB 31102235) in 12.
    assert occupational_group("Sales Manager") == "12"
    assert occupational_group("Senior Sales Manager") == "12"
    assert occupational_group("Sales Account Manager") == "33"
    # Einkauf: «Purchasing Agent» hatte keinen Betrag, «Einkaufsassistent»
    # galt als Bürohilfe (4). Die Berufsliste führt ihn in 33.
    assert occupational_group("Purchasing Agent") == "33"
    assert occupational_group("Einkaufsassistent") == "33"
    # Logistik: Wareneingang, Warenausgang und Distribution stehen bei Lager
    # und Versand (8); «Spedition» bei Büro und Verwaltung (4), weil die
    # Berufsliste «Speditionsangestellter» (SGB 34501022) in 43 führt.
    assert occupational_group("Mitarbeiter Wareneingang") == "8"
    assert occupational_group("Mitarbeiter Warenausgang") == "8"
    assert occupational_group("Mitarbeiter Distribution") == "8"
    assert occupational_group("Speditionsmitarbeiter") == "4"
    assert occupational_group("Mitarbeiter Spedition") == "4"
    # «Verkäufer Bahnspedition» bleibt bei Gruppe 5, «Speditionskaufmann»
    # bei den kaufmännischen Fachkräften (33).
    assert occupational_group("Verkäufer Bahnspedition") == "5"
    assert occupational_group("Speditionskaufmann") == "33"
