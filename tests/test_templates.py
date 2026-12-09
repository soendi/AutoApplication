from __future__ import annotations

import json

from autoapplication.core.config import Settings
from autoapplication.core.models import Job
from autoapplication.core.templates import (
    Template,
    choose_template,
    fallback_template,
    follow_up_template,
    load_defaults,
    load_templates,
    render_mail,
    save_templates,
    vocabulary,
)


def _job(title: str = "Speditionskaufmann", description: str = "Disposition und Zoll") -> Job:
    return Job(
        id="ostjob:1",
        source="ostjob",
        source_id="1",
        title=title,
        company="Muster Logistik AG",
        city="Balgach",
        workload="80-100 %",
        description=description,
        keywords=["Spedition", "Disposition"],
    )


def test_defaults_contain_spedition_and_follow_up() -> None:
    templates = load_defaults()
    ids = {template.id for template in templates}
    assert {
        "spedition",
        "export_zoll",
        "lager",
        "technik_service",
        "it_support",
        "kundenbetreuung",
        "tapetenwechsel",
        "nachfassen",
        "produktion",
        "montage",
        "maschinenbedienung",
        "qualitaet",
        "einkauf",
        "buchhaltung",
        "personal",
        "empfang",
        "kundenservice",
        "chauffeur",
        "handwerk",
        "bau",
        "reinigung",
        "sicherheit",
        "gastronomie",
        "hotellerie",
        "landwirtschaft",
        "gesundheit",
        "soziales",
        "bildung",
        "ausbildung",
        "marketing",
        "allgemein",
    } <= ids
    application_templates = [
        template for template in templates if not template.follow_up and not template.fallback
    ]
    assert len(application_templates) >= 20
    assert fallback_template(templates) is not None
    assert fallback_template(templates).keywords == []
    assert all(template.revision > 0 for template in templates)
    assert follow_up_template(templates) is not None
    assert "Spedition" in vocabulary(templates)
    assert all(template.body for template in templates)
    assert all(template.subject for template in templates)


def test_choose_template_needs_two_keywords() -> None:
    templates = load_defaults()
    template, score, matches = choose_template(templates, _job(), ["Spedition"], 2)
    assert template is not None
    assert template.id == "spedition"
    assert score >= 2
    assert "Spedition" in matches


def test_no_matching_keywords_uses_general_template() -> None:
    templates = load_defaults()
    job = Job(
        id="ostjob:9",
        source="ostjob",
        source_id="9",
        title="Augenoptiker",
        company="Optik AG",
        description="Brillen, Sehtests und Kontaktlinsen",
    )
    template, score, _ = choose_template(templates, job, [], 2)
    assert template is not None and template.id == "allgemein"
    assert score == 0


def test_general_template_only_when_nothing_else_fits() -> None:
    templates = load_defaults()
    template, score, matches = choose_template(templates, _job(), ["Spedition"], 2)
    assert template is not None and template.id == "spedition"
    assert score >= 2 and matches
    lager_job = Job(
        id="ostjob:10",
        source="ostjob",
        source_id="10",
        title="Lagermitarbeiter",
        company="Muster AG",
        description="Kommissionierung und Warenannahme",
    )
    template, _score, _ = choose_template(templates, lager_job, [], 2)
    assert template is not None and template.id == "lager"


def test_choice_between_templates() -> None:
    templates = load_defaults()
    job = _job("Sachbearbeiter Administration", "Kundendienst und Verwaltung")
    template, _score, _ = choose_template(templates, job, ["Sachbearbeitung", "Kundendienst"], 2)
    assert template is not None and template.id == "tapetenwechsel"


def test_render_mail_replaces_all_placeholders() -> None:
    templates = load_defaults()
    template = next(item for item in templates if item.id == "spedition")
    profile = {
        "vorname": "Erika",
        "nachname": "Muster",
        "strasse": "Wolfsbachstrasse 6",
        "plz": "9436",
        "wohnort": "Balgach",
        "telefon": "+41 71 000 00 00",
        "email": "erika@example.ch",
        "erfahrung_jahre": "acht",
        "verfuegbar": "sofort",
    }
    subject, body = render_mail(template, profile, _job())
    assert "Speditionskaufmann" in subject
    assert "Erika Muster" in subject
    assert "Muster Logistik AG" in body
    assert "acht" in body
    assert "{" not in body and "}" not in body


def test_unknown_placeholder_becomes_empty() -> None:
    template = Template(id="x", name="X", subject="Hallo {gibt_es_nicht}", body="Text {auch_nicht}")
    subject, body = render_mail(template, {}, None)
    assert subject.strip() == "Hallo"
    assert body.strip() == "Text"


def test_save_and_load_roundtrip(tmp_path) -> None:
    path = tmp_path / "vorlagen.json"
    templates = [
        Template(id="a", name="A", keywords=["x"], subject="S", body="B"),
        Template(id="b", name="B", follow_up=True, subject="S2", body="B2"),
    ]
    save_templates(path, templates)
    loaded = load_templates(path)
    assert [item.id for item in loaded] == ["a", "b"]
    assert loaded[1].follow_up is True and loaded[1].fallback is False


def test_first_load_seeds_file(tmp_path) -> None:
    path = tmp_path / "vorlagen.json"
    assert not path.exists()
    loaded = load_templates(path)
    assert path.exists()
    assert loaded
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["version"] == 14


def test_broken_file_uses_defaults(tmp_path) -> None:
    path = tmp_path / "vorlagen.json"
    path.write_text("{kaputt", encoding="utf-8")
    loaded = load_templates(path)
    assert loaded == load_defaults()


def test_defaults_take_the_stations_from_the_profile() -> None:
    # Die Vorlagen nennen keine Firmen mehr aus dem Lebenslauf: die Stationen
    # kommen aus dem Feld «Werdegang».
    templates = load_defaults()
    bodies = " ".join(template.body for template in templates)
    assert "Keller & Dürr" not in bodies
    assert "Escatec" not in bodies
    assert "Schenker" not in bodies
    assert "{erfahrung}" in bodies
    assert sum("{stationen}" in item.body for item in templates) >= 25
    # Die aktuelle Stelle steht getrennt vom Rest des Werdegangs.
    assert sum("{letzte_stelle}" in item.body for item in templates) >= 25


def test_defaults_use_salutation_placeholder() -> None:
    templates = load_defaults()
    assert all("{anrede}" in template.body for template in templates)


def test_render_uses_contact_salutation() -> None:
    templates = load_defaults()
    template = next(item for item in templates if item.id == "spedition")
    profile = {"vorname": "Erika", "nachname": "Muster", "wohnort": "Balgach"}
    job = _job()
    job.contact_name = "Herr Müller"
    _subject, body = render_mail(template, profile, job)
    assert body.startswith("Sehr geehrter Herr Müller")
    assert "Sehr geehrte Damen und Herren" not in body


def test_render_without_contact_uses_general_greeting() -> None:
    templates = load_defaults()
    template = next(item for item in templates if item.id == "spedition")
    _subject, body = render_mail(template, {"vorname": "Erika"}, _job())
    assert body.startswith("Sehr geehrte Damen und Herren")


def test_template_needs_title_hit_or_one_more_keyword() -> None:
    template = Template(
        id="x", name="X", keywords=["Produktion", "Montage"], subject="S", body="B"
    )
    job = Job(
        id="ostjob:9",
        source="ostjob",
        source_id="9",
        title="Facharbeiter",
        company="Firma AG",
        description="Produktion und Montage",
    )
    chosen, score, _ = choose_template([template], job, [], 2)
    assert chosen is None and score == 2

    job.title = "Mitarbeiter Produktion"
    chosen, score, _ = choose_template([template], job, [], 2)
    assert chosen is not None and score == 2


def test_old_templates_are_upgraded(tmp_path) -> None:
    path = tmp_path / "vorlagen.json"
    payload = {
        "version": 1,
        "templates": [
            {
                "id": "lager",
                "name": "Lager",
                "keywords": ["Lager", "Produktion", "Montage", "Maschinenbedienung"],
                "subject": "S",
                "body": "Sehr geehrte Damen und Herren\n\nText",
            }
        ],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    loaded = load_templates(path)
    body = loaded[0].body
    assert body.startswith("{anrede}")
    assert "Produktion" not in loaded[0].keywords
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert "{anrede}" in saved["templates"][0]["body"]
    # Die neuen Standardvorlagen kommen beim Nachziehen dazu.
    assert {"spedition", "export_zoll", "it_support"} <= {
        item["id"] for item in saved["templates"]
    }


def test_templates_take_languages_from_the_profile() -> None:
    template = next(item for item in load_defaults() if item.id == "it_support")
    profile = {
        "sprachen": (
            "Deutsch (Muttersprache), Englisch (gut), "
            "Französisch (Grundkenntnisse)"
        )
    }
    all_three = _job(
        description="Ihr Profil: Deutsch, Englisch und Französisch"
    )
    _subject, body = render_mail(template, profile, all_three)
    assert (
        "Ich spreche Deutsch als Muttersprache, Englisch auf gutem "
        "Niveau und Französisch auf Grundkenntnisniveau."
    ) in body
    assert "Deutsch ist meine Muttersprache" not in body

    # Gefordert sind nur Deutsch und Englisch - Französisch bleibt weg.
    two = _job(description="Ihr Profil: Deutsch und Englisch")
    _subject, two_body = render_mail(template, profile, two)
    assert "Ich spreche Deutsch als Muttersprache und Englisch auf gutem Niveau." in two_body
    assert "Französisch" not in two_body

    # Gleiche Niveaus werden zusammengefasst, statt jede Sprache einzeln zu
    # nennen.
    same = {
        "sprachen_liste": [
            {"sprache": "Deutsch", "niveau": "gut"},
            {"sprache": "Englisch", "niveau": "gut"},
        ]
    }
    _subject, same_body = render_mail(template, same, two)
    assert "Ich spreche Deutsch und Englisch auf gutem Niveau." in same_body

    # Ohne Sprachtabelle bleibt der Satz weg, statt eine leere Zeile zu lassen.
    _subject, empty = render_mail(template, {}, _job())
    assert "Meine Sprachkenntnisse" not in empty
    assert "Ich spreche" not in empty


def test_haenel_service_ad_puts_languages_into_the_letter() -> None:
    template = next(
        item for item in load_defaults() if item.id == "tapetenwechsel"
    )
    job = _job(
        title="Technischer Sachbearbeiter Service",
        description=(
            "Ihre Aufgaben:\n"
            "- Telefonischer Support bei Kundenanfragen (DE+FR)\n\n"
            "Ihre Qualifikation:\n"
            "- Sprache DE/FR\n"
            "- Technisches Verständnis\n"
        ),
    )
    job.company = "Hänel & Co"
    job.city = "Altstätten"
    profile = {
        "sprachen_liste": [
            {"sprache": "Deutsch", "niveau": "Muttersprache"},
            {"sprache": "Englisch", "niveau": "gut"},
            {"sprache": "Französisch", "niveau": "Grundkenntnisse"},
        ]
    }
    _subject, body = render_mail(template, profile, job)
    assert (
        "Ich spreche Deutsch als Muttersprache und Französisch auf "
        "Grundkenntnisniveau."
    ) in body
    assert "Englisch" not in body


def test_old_language_sentences_are_replaced(tmp_path) -> None:
    path = tmp_path / "vorlagen.json"
    legacy = (
        "Deutsch ist meine Muttersprache; Englisch und Französisch spreche "
        "und schreibe ich gut."
    )
    payload = {
        "version": 13,
        "templates": [
            {
                "id": "it_support",
                "name": "IT",
                "keywords": ["Support"],
                "subject": "S",
                "body": "{anrede}\n\nTechnik. " + legacy,
                "revision": 13,
            },
            {
                "id": "administration",
                "name": "Administration",
                "keywords": ["Administration"],
                "subject": "S",
                "body": (
                    "{anrede}\n\nBüroarbeit, Korrespondenz in Deutsch, "
                    "Englisch und Französisch sowie der sichere Umgang mit "
                    "IT-Systemen gehören zu meinem Alltag."
                ),
                "revision": 13,
            },
        ],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    loaded = {item.id: item for item in load_templates(path)}
    assert "{sprachkenntnisse}" in loaded["it_support"].body
    assert "Deutsch ist meine Muttersprache" not in loaded["it_support"].body
    assert "{sprachkenntnisse}" in loaded["administration"].body
    assert "Korrespondenz in Deutsch" not in loaded["administration"].body


def test_edited_default_template_is_kept(tmp_path) -> None:
    path = tmp_path / "vorlagen.json"
    templates = load_defaults()
    template = next(item for item in templates if item.id == "spedition")
    template.body = "{anrede}\n\nEigener Text"
    save_templates(path, templates)
    loaded = load_templates(path)
    kept = next(item for item in loaded if item.id == "spedition")
    assert kept.body == "{anrede}\n\nEigener Text"


def test_templates_have_no_spedition_years_placeholder() -> None:
    # {erfahrung_spedition} ist weg; die Gesamterfahrung steht in {erfahrung}.
    templates = load_defaults()
    assert all("{erfahrung_spedition}" not in item.body for item in templates)
    template = next(item for item in templates if item.id == "spedition")
    _subject, body = render_mail(template, {"erfahrung_jahre": "zwölf"}, _job())
    assert "Seit zwölf Jahren" in body


def test_stations_come_from_the_werdegang() -> None:
    template = next(item for item in load_defaults() if item.id == "spedition")
    profile = {
        "erfahrung_jahre": "zwölf",
        "werdegang": (
            "seit 2024: Lagerist, Muster AG – Kommissionierung\n"
            "2018–2024: Sachbearbeiter, Beispiel GmbH – Versand"
        ),
    }
    _subject, body = render_mail(template, profile, _job())
    assert "Heute arbeite ich als Lagerist bei Muster AG." in body
    assert (
        "Meine bisherigen Stationen: 2018–2024 als Sachbearbeiter bei "
        "Beispiel GmbH."
        in body
    )


def test_letter_names_only_the_three_youngest_stations() -> None:
    # Der Brief nennt die aktuelle Stelle und die zwei davor; aeltere
    # Stationen aus einem langen Werdegang bleiben weg.
    template = next(item for item in load_defaults() if item.id == "spedition")
    profile = {
        "erfahrung_jahre": "zwölf",
        "werdegang": (
            "seit 2024: Lagerist, Muster AG – Kommissionierung\n"
            "2018–2024: Sachbearbeiter, Beispiel GmbH – Versand\n"
            "2012–2018: Kommissionierer, Alt AG – Lager\n"
            "2005–2012: Helfer, Alt2 AG – Produktion"
        ),
    }
    _subject, body = render_mail(template, profile, _job())
    assert "Heute arbeite ich als Lagerist bei Muster AG." in body
    assert "Beispiel GmbH" in body
    assert "Alt AG" in body
    assert "Alt2 AG" not in body


def test_single_station_is_named_only_once() -> None:
    template = next(item for item in load_defaults() if item.id == "spedition")
    profile = {
        "erfahrung_jahre": "zwölf",
        "werdegang": "seit 07/2026: Lagerist, Muster AG – Kommissionierung",
    }
    _subject, body = render_mail(template, profile, _job())
    assert body.count("Lagerist bei Muster AG") == 1
    assert "Heute arbeite ich als Lagerist bei Muster AG." in body
    assert (
        "Meine bisherigen Stationen: seit 07/2026 – davor keine weitere Station."
        in body
    )


def test_old_spedition_template_gets_the_new_stations(tmp_path) -> None:
    path = tmp_path / "vorlagen.json"
    payload = {
        "version": 3,
        "templates": [
            {
                "id": "spedition",
                "name": "Spedition und Logistik",
                "keywords": ["Spedition"],
                "subject": "S",
                "body": "{anrede}\n\nSeit {erfahrung} Jahren arbeite ich in Logistik.",
                "revision": 3,
            }
        ],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    loaded = next(item for item in load_templates(path) if item.id == "spedition")
    assert "{stationen}" in loaded.body
    assert "{letzte_stelle}" in loaded.body
    assert "{erfahrung_spedition}" not in loaded.body
    assert loaded.revision == 15


def test_templates_never_use_sharp_s() -> None:
    for template in load_defaults():
        assert "ß" not in template.body, template.id
        assert "ß" not in template.subject, template.id
        assert all("ß" not in keyword for keyword in template.keywords), template.id


def test_sharp_s_is_saved_as_ss(tmp_path) -> None:
    path = tmp_path / "vorlagen.json"
    payload = {
        "version": 6,
        "templates": [
            {
                "id": "eigene",
                "name": "Eigene",
                "keywords": ["Straße"],
                "subject": "Bewerbung – Straße",
                "body": "{anrede}\n\nIch wohne in der Straße.",
                "revision": 6,
            }
        ],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    loaded = next(item for item in load_templates(path) if item.id == "eigene")
    assert "ß" not in loaded.body
    assert "Strasse" in loaded.body
    assert "ß" not in loaded.subject
    assert loaded.keywords == ["Strasse"]
    saved = path.read_text(encoding="utf-8")
    assert "ß" not in saved


def test_all_application_templates_use_the_same_station_schema() -> None:
    # Jede Bewerbungsvorlage nennt die aktuelle Stelle und die bisherigen
    # Stationen im gleichen Satzpaar - nur die Nachfrage hat keinen Werdegang.
    block = (
        "Heute arbeite ich als {letzte_stelle}. "
        "Meine bisherigen Stationen: {stationen}."
    )
    for template in load_defaults():
        if template.follow_up:
            continue
        assert block in template.body, template.id


def test_all_application_templates_render_cleanly() -> None:
    profile = {
        "vorname": "Lukas",
        "nachname": "Sonderegger",
        "erfahrung_jahre": "zwölf",
        "werdegang": (
            "seit 2024: Techniker, Keller & Dürr Kassensysteme AG – Installation\n"
            "2016–2020: Shipping Officer, Beispiel AG – Versand"
        ),
    }
    for template in load_defaults():
        if template.follow_up:
            continue
        subject, body = render_mail(template, profile, _job())
        assert "{" not in subject and "}" not in subject, template.id
        assert "{" not in body and "}" not in body, template.id
        assert (
            "Heute arbeite ich als Techniker bei Keller & Dürr Kassensysteme AG."
            in body
        ), template.id
        assert (
            "Meine bisherigen Stationen: 2016–2020 als Shipping Officer bei "
            "Beispiel AG."
            in body
        ), template.id


def test_old_ausbildung_template_is_upgraded_to_the_schema(tmp_path) -> None:
    # Bestehende Installationen tragen die Fassung 9; die Ausbildung wird beim
    # naechsten Laden auf das gleiche Satzpaar nachgezogen.
    path = tmp_path / "vorlagen.json"
    payload = {
        "version": 9,
        "templates": [
            {
                "id": "ausbildung",
                "name": "Ausbildung und Lehrstelle",
                "keywords": ["Lehrstelle"],
                "subject": "S",
                "body": (
                    "Erfahrung aus der Arbeitswelt habe ich als {letzte_stelle} "
                    "gesammelt. Meine bisherigen Stationen: {stationen}."
                ),
                "revision": 9,
            }
        ],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    loaded = next(item for item in load_templates(path) if item.id == "ausbildung")
    assert loaded.revision == 15
    assert (
        "Heute arbeite ich als {letzte_stelle}. "
        "Meine bisherigen Stationen: {stationen}."
    ) in loaded.body


def _job_with_requirements() -> Job:
    return _job(
        description=(
            "Ihre Aufgaben:\n- Disposition von Sendungen\n- Kundenbetreuung\n\n"
            "Ihr Profil:\n- Erfahrung in der Logistik (m/w/d)\n"
            "- gute Deutschkenntnisse"
        )
    )


def test_letter_names_the_completed_education() -> None:
    # Die Haekchen im Werdegang schreiben die Ausbildung ins Profil. Der Brief
    # nennt sie, statt faelschlich zu sagen, es gebe keine Ausbildung.
    template = next(item for item in load_defaults() if item.id == "einkauf")
    profile = {
        "erfahrung_jahre": "zwölf",
        "werdegang": "seit 2024: Einkäufer, Muster AG",
        "ausbildung": "Kaufmann für nationale und internationale Spedition",
    }
    _subject, body = render_mail(template, profile, _job())
    assert (
        "Meine Lehre als Kaufmann für nationale und internationale "
        "Spedition habe ich abgeschlossen."
        in body
    )
    assert "Ausbildung habe ich nicht abgeschlossen" not in body


def test_letter_refers_to_a_requested_commercial_education() -> None:
    # Fordert die Anzeige eine kaufmaennische Ausbildung, nimmt der Brief
    # Bezug darauf.
    template = next(item for item in load_defaults() if item.id == "einkauf")
    profile = {
        "erfahrung_jahre": "zwölf",
        "werdegang": "seit 2024: Einkäufer, Muster AG",
        "ausbildung": "Kaufmann für nationale und internationale Spedition",
    }
    job = _job(
        description=(
            "Wir erwarten eine abgeschlossene kaufmännische Ausbildung "
            "und Erfahrung in der Disposition."
        )
    )
    _subject, body = render_mail(template, profile, job)
    assert (
        "Die geforderte kaufmännische Ausbildung bringe ich mit – meine Lehre "
        "als Kaufmann für nationale und internationale Spedition."
        in body
    )


def test_letter_never_names_an_open_education() -> None:
    # Eine offene Ausbildung nennt der Brief nicht.
    template = next(item for item in load_defaults() if item.id == "einkauf")
    profile = {
        "erfahrung_jahre": "zwölf",
        "werdegang": "seit 2024: Einkäufer, Muster AG",
        "ausbildung": "Kaufmann EFZ (nicht abgeschlossen)",
    }
    _subject, body = render_mail(template, profile, _job())
    assert "Kaufmann EFZ" not in body
    assert "nicht abgeschlossen" not in body
    assert (
        "Eine Ausbildung in diesem Bereich habe ich nicht; ist sie für diese "
        "Stelle erforderlich, bin ich gerne bereit, eine entsprechende "
        "Ausbildung zu absolvieren."
        in body
    )


def test_letter_without_education_offers_to_train() -> None:
    template = next(item for item in load_defaults() if item.id == "einkauf")
    profile = {"erfahrung_jahre": "zwölf", "werdegang": "seit 2024: A, B"}
    _subject, body = render_mail(template, profile, _job())
    assert (
        "Eine Ausbildung in diesem Bereich habe ich nicht; ist sie für diese "
        "Stelle erforderlich, bin ich gerne bereit, eine entsprechende "
        "Ausbildung zu absolvieren."
        in body
    )


def test_mail_and_letter_leave_out_gender_marks_and_pensum() -> None:
    # Der volle Titel bleibt in der Stellenliste; Mail und Anschreiben nennen
    # nur die Berufsbezeichnung.
    template = next(item for item in load_defaults() if item.id == "spedition")
    job = _job(title="Speditionskaufmann (m/w/d) 80-100 %")
    subject, body = render_mail(
        template, {"vorname": "Erika", "nachname": "Muster"}, job
    )
    assert "Speditionskaufmann" in subject
    assert "Speditionskaufmann" in body
    for mark in ("(m/w/d)", "80-100", "%"):
        assert mark not in subject
        assert mark not in body


def test_old_no_education_sentence_is_upgraded(tmp_path) -> None:
    # Eigene Kopien mit dem alten festen Satz bekommen den Platzhalter.
    path = tmp_path / "vorlagen.json"
    payload = {
        "version": 13,
        "templates": [
            {
                "id": "eigene",
                "name": "Eigene",
                "keywords": ["Einkauf"],
                "subject": "S",
                "body": (
                    "{anrede}\n\nText. Ist für die Stelle eine Ausbildung oder "
                    "ein Kurs erforderlich, bin ich gerne bereit, diese zu "
                    "absolvieren."
                ),
                "revision": 15,
            }
        ],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    loaded = next(item for item in load_templates(path) if item.id == "eigene")
    assert "Text. {ausbildung}" in loaded.body


def test_anforderungen_placeholder_is_in_every_application_template() -> None:
    for template in load_defaults():
        if template.follow_up:
            continue
        assert template.body.count("{anforderungen}") == 1, template.id


def test_anforderungen_placeholder_renders_the_ad_excerpt() -> None:
    template = next(item for item in load_defaults() if item.id == "spedition")
    profile = {
        "vorname": "Lukas",
        "nachname": "Sonderegger",
        "erfahrung_jahre": "zwölf",
        "werdegang": "seit 2024: Techniker, Muster AG",
    }
    _subject, body = render_mail(template, profile, _job_with_requirements())
    # Der Anforderungs-Auszug steht im Faehigkeits-Absatz, nach den Stationen.
    # «Ihr Profil» ist kein Aufgaben-Abschnitt: der Satz nennt die Stelle.
    assert (
        "Die Anforderungen Ihrer Ausschreibung kenne ich aus meinen früheren "
        "Stellen, soweit sie zu meinen damaligen Aufgaben gehörten."
        " Für die Stelle wichtig sind Erfahrung in der Logistik und gute "
        "Deutschkenntnisse. Diese Anforderungen gehörten dort zum Alltag. "
        "So kann ich die Erwartungen der Stelle von Anfang an erfüllen. "
        "Ich habe Sendungen"
        in body
    )
    assert body.index("Heute arbeite ich als Techniker") < body.index(
        "Für die Stelle wichtig sind"
    )
    # Kein zweiter Verweis («Dort heisst es ... In diesen Stellen ...»).
    assert "Dort heisst es" not in body
    assert "In diesen Stellen" not in body
    assert "(m/w/d)" not in body
    # Einleitung und Faehigkeits-Absatz nennen die Ausschreibung je einmal.
    assert body.count("Ausschreibung") == 2


def test_every_letter_starts_with_the_intro_and_ends_with_the_invitation() -> None:
    # Erst die Einleitung mit der Plattform, dann die Stationen im eigenen
    # Absatz, zum Schluss Verfuegbarkeit, Team und Einladung zum Gespraech.
    profile = {
        "vorname": "Lukas",
        "nachname": "Sonderegger",
        "verfuegbar": "ab sofort",
        "werdegang": "seit 2024: Techniker, Muster AG – Installation",
    }
    for template in load_defaults():
        if template.follow_up:
            continue
        _subject, body = render_mail(template, profile, _job())
        paragraphs = body.split("\n\nFreundliche Grüsse")[0].split("\n\n")
        assert len(paragraphs) == 5, template.id
        # 1. Einleitung mit der Plattform, nie eine Aussage ueber die Firma.
        assert paragraphs[1].startswith("Über ostjob.ch"), template.id
        # 2. bisherige Stationen als eigener Abschnitt.
        assert paragraphs[2].startswith("Heute arbeite ich als"), template.id
        # 3. Faehigkeiten aus frueheren Stellen, mit dem Anforderungs-Auszug.
        assert paragraphs[3].startswith(
            "Die Anforderungen Ihrer Ausschreibung"
        ), template.id
        # Der Satz behauptet nur, was zu den frueheren Aufgaben passte.
        assert (
            "soweit sie zu meinen damaligen Aufgaben gehörten" in paragraphs[3]
        ), template.id
        # 4. Verfuegbarkeit, Team und Einladung zum Gespraech.
        assert paragraphs[4].startswith("Ich bin ab sofort verfügbar"), template.id
        assert (
            "Für ein persönliches Gespräch bin ich bereit und freue mich "
            "über eine Einladung dazu."
            in paragraphs[4]
        ), template.id


def test_missing_availability_leaves_no_double_space() -> None:
    # Ohne Verfuegbarkeit im Profil bleibt «Ich bin verfuegbar» stehen -
    # aber ohne das doppelte Leerzeichen des leeren Platzhalters.
    template = next(item for item in load_defaults() if item.id == "spedition")
    profile = {
        "vorname": "Lukas",
        "nachname": "Sonderegger",
        "werdegang": "seit 2024: Techniker, Muster AG",
    }
    _subject, body = render_mail(template, profile, _job())
    assert "Ich bin verfügbar und freue mich darauf" in body
    assert "  " not in body


def test_anforderungen_stays_empty_without_a_description() -> None:
    template = next(item for item in load_defaults() if item.id == "spedition")
    profile = {
        "vorname": "Lukas",
        "nachname": "Sonderegger",
        "erfahrung_jahre": "zwölf",
        "werdegang": "seit 2024: Techniker, Muster AG",
    }
    _subject, body = render_mail(template, profile, Job(
        id="ostjob:9", source="ostjob", source_id="9", title="Fachkraft",
        company="Muster AG", city="Balgach",
    ))
    assert "heisst es unter anderem" not in body
    assert not [line for line in body.splitlines() if line.startswith(" ")]
