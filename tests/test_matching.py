from __future__ import annotations

from autoapplication.core.matching import (
    fit_status,
    job_text,
    language_fit_detail,
    language_weight,
    matching_terms,
    personal_fit,
    personal_fit_detail,
    personal_match,
    priority_key,
)


def _job(**overrides) -> dict:
    values = {
        "title": "Speditionskaufmann",
        "company": "Muster Logistik AG",
        "city": "Balgach",
        "description": "Disposition, Transport und Zoll",
        "keywords": '["Spedition", "Zoll"]',
    }
    values.update(overrides)
    return values


def test_fit_status_is_the_one_threshold_rule() -> None:
    # Dieselbe Einordnung fuer Suchlauf, Ablage und Oberflaeche.
    assert fit_status(50, 50) == "passend"
    assert fit_status(49, 50) == "ohne_passung"
    assert fit_status(0, 50) == "ohne_passung"
    assert fit_status(100, 50) == "passend"
    assert fit_status(None, 50) == "neu"


def test_fit_cache_keeps_jobs_with_different_fields_apart() -> None:
    # Zwei Anzeigen mit gleichem Titel und Ort, aber anderem Fundort des
    # Stichworts: der Zwischenspeicher darf sie nicht verwechseln.
    title_hit = _job(title="Zollsachbearbeiter", description="", keywords="")
    keyword_hit = _job(
        title="Sachbearbeiter", description="", keywords='["Zoll"]'
    )
    assert personal_fit(title_hit, ["Zoll"], []) == 100
    assert personal_fit(keyword_hit, ["Zoll"], []) == 100
    assert personal_fit(title_hit, ["Zoll"], []) == 100


def test_personal_match_separates_interests_and_skills() -> None:
    interests, skills = personal_match(
        _job(),
        ["Zoll", "Technik"],
        ["Disposition", "SAP"],
    )
    assert interests == ["Zoll"]
    assert skills == ["Disposition"]


def test_interests_count_even_without_template_fit() -> None:
    # Branchenwechsel: die Stelle passt auf keine Vorlage, interessiert aber.
    # (Ohne Portal-Stichworte: «Spedition» wuerde sonst als Verwandter von
    # «Disposition» zaehlen.)
    job = _job(
        title="Techniker Kassensysteme",
        company="Kassensysteme AG",
        description="Montage und Service",
        keywords="",
    )
    interests, skills = personal_match(job, ["Technik"], ["Disposition"])
    assert interests == ["Technik"]
    assert skills == []


def test_priority_prefers_interests_over_skills() -> None:
    with_interests = priority_key(["Zoll"], [], 1, "2026-11-18")
    with_skills = priority_key([], ["Disposition", "SAP", "ERP"], 9, "2026-11-18")
    assert with_interests > with_skills
    # Bei gleichen Interessen entscheiden die Faehigkeiten, dann die Passung.
    assert priority_key(["Zoll"], ["SAP"], 2) > priority_key(["Zoll"], [], 9)


def test_personal_fit_counts_all_profile_terms() -> None:
    job = _job()
    # Zwei von vier Stichworten treffen.
    assert personal_fit(job, ["Zoll", "Technik"], ["Disposition", "SAP"]) == 50
    # Alles kommt vor -> 100 %, nichts -> 0 %.
    assert personal_fit(job, ["Zoll"], ["Disposition"]) == 100
    assert personal_fit(job, ["Technik"], ["SAP"]) == 0
    # Ohne Stichworte im Profil gibt es keinen Wert.
    assert personal_fit(job, [], []) is None


def test_language_levels_become_weights() -> None:
    assert language_weight("Muttersprache") == 1.0
    assert language_weight("sehr gute Kenntnisse") == 0.9
    assert language_weight("gute mündliche und schriftliche Kommunikation") == 0.7
    assert language_weight("Grundkenntnisse") == 0.4
    assert language_weight("etwas anderes") == 0.6


def test_languages_raise_more_for_strong_languages() -> None:
    languages = [
        {"sprache": "Deutsch", "niveau": "Muttersprache"},
        {
            "sprache": "Englisch",
            "niveau": "gute mündliche und schriftliche Kommunikation",
        },
        {"sprache": "Französisch", "niveau": "Grundkenntnisse"},
    ]
    german_english = _job(
        title="Sachbearbeiter",
        description="Ihr Profil: Deutsch und Englisch",
        keywords="",
    )
    french = _job(
        title="Sachbearbeiter",
        description="Französisch von Vorteil",
        keywords="",
    )
    score, required = language_fit_detail(german_english, languages)
    assert round(score, 1) == 1.7
    assert required == 2
    assert personal_fit(german_english, [], [], languages) == 85
    assert personal_fit(french, [], [], languages) == 40
    assert personal_fit(german_english, [], [], languages) > personal_fit(
        french, [], [], languages
    )
    english = _job(
        title="Sachbearbeiter",
        description="Ihr Profil: English",
        keywords="",
    )
    assert personal_fit(
        english,
        [],
        [],
        [{"sprache": "Englisch", "niveau": "gut"}],
    ) == 70


def test_languages_count_together_with_interests() -> None:
    job = _job(
        title="Zollsachbearbeiter",
        description="Ihr Profil: Deutsch und Englisch",
        keywords="",
    )
    languages = [
        {"sprache": "Deutsch", "niveau": "Muttersprache"},
        {"sprache": "Englisch", "niveau": "gut"},
        {"sprache": "Französisch", "niveau": "Grundkenntnisse"},
    ]
    # Ein Interesse und zwei geforderte Sprachen treffen; Französisch bleibt
    # offen und zählt deshalb nicht im Nenner.
    detail = personal_fit_detail(job, ["Zoll"], [], languages)
    assert detail[0] == 90
    assert detail[1:3] == (1, 1)


def test_language_words_in_region_and_names_do_not_count() -> None:
    job = _job(
        title="Sachbearbeiter Deutschschweiz",
        company="Deutschmann AG",
        description=(
            "Unser Team ist in der Deutschschweiz tätig. Kontakt: Hans "
            "Deutschmann. Wir liefern auch nach Deutschland."
        ),
        keywords="",
    )
    languages = [
        {"sprache": "Deutsch", "niveau": "Muttersprache"},
        {"sprache": "Englisch", "niveau": "gut"},
    ]
    assert language_fit_detail(job, languages) == (0.0, 0)
    assert personal_fit(job, [], [], languages) is None


def test_haenel_service_ad_recognises_language_codes() -> None:
    # Das Hänel-Inserat nennt die Sprachen im Service nur als Kuerzel.
    job = _job(
        title="Technischer Sachbearbeiter Service",
        company="Hänel & Co",
        city="Altstätten",
        description=(
            "Ihre Aufgaben:\n"
            "- Unterstützung unserer Kunden per Telefon/E-Mail bei technischen "
            "Fragen\n"
            "- Telefonischer Support bei Kundenanfragen (DE+FR)\n\n"
            "Ihre Qualifikation:\n"
            "- Sprache DE/FR\n"
            "- Technisches Verständnis und elektrotechnische Erfahrung\n"
        ),
        keywords="",
    )
    languages = [
        {"sprache": "Deutsch", "niveau": "Muttersprache"},
        {"sprache": "Englisch", "niveau": "gut"},
        {"sprache": "Französisch", "niveau": "Grundkenntnisse"},
    ]
    detail = language_fit_detail(job, languages)
    assert detail == (1.4, 2)
    assert personal_fit(job, [], [], languages) == 70


def test_language_codes_in_delivery_lines_do_not_count() -> None:
    # «DE/FR» nennt hier Laender, keine Sprachen: kein Anforderungsabschnitt
    # und kein Sprachsignal in der Zeile.
    job = _job(
        title="Sachbearbeiter Export",
        company="Muster Logistik AG",
        description=(
            "Ihre Aufgaben:\n"
            "- Lieferungen nach DE/FR\n"
            "- Zollpapiere für Sendungen nach DE/FR erstellen\n"
            "- Disposition und Terminüberwachung\n"
        ),
        keywords="",
    )
    languages = [
        {"sprache": "Deutsch", "niveau": "Muttersprache"},
        {"sprache": "Französisch", "niveau": "Grundkenntnisse"},
    ]
    assert language_fit_detail(job, languages) == (0.0, 0)
    assert personal_fit(job, [], [], languages) is None


def test_language_needs_a_requirement_context() -> None:
    languages = [{"sprache": "Deutsch", "niveau": "Muttersprache"}]
    generic = _job(
        title="Sachbearbeiter",
        description="Wir sprechen im Team Deutsch und bieten Sprachkurse an.",
        keywords="",
    )
    assert language_fit_detail(generic, languages) == (0.0, 0)
    required = _job(
        title="Sachbearbeiter",
        description="Ihr Profil:\n- Deutsch\n- Englisch",
        keywords="",
    )
    assert language_fit_detail(required, languages) == (1.0, 1)


def test_personal_fit_counts_terms_across_both_lists() -> None:
    job = _job()
    # Ein Treffer von zwei Stichworten -> 50 %.
    assert personal_fit(job, ["Zoll"], ["SAP"]) == 50
    assert personal_fit(job, ["Technik"], ["Disposition"]) == 50
    # Ist nur eine Liste gefuellt, zaehlt sie allein.
    assert personal_fit(job, ["Zoll"], []) == 100
    assert personal_fit(job, [], ["Disposition"]) == 100


def test_synonyms_count_as_hit() -> None:
    # «Lager» trifft die Warenwirtschaft auch ohne das Wort «Lager».
    job = _job(
        title="Lagermitarbeiter",
        description="Kommissionierung und Warenannahme",
        keywords="",
    )
    assert personal_match(job, ["Lager"], []) == (["Lager"], [])
    assert personal_fit(job, ["Lager"], []) == 100
    # «IT» trifft Helpdesk und Anwenderbetreuung.
    helpdesk = _job(title="Supporter", description="Helpdesk und Anwenderbetreuung", keywords="")
    assert personal_match(helpdesk, ["IT"], []) == (["IT"], [])


def test_short_alias_does_not_match_every_text() -> None:
    # «mit» enthaelt «it» - das darf kein Treffer sein.
    job = _job(
        title="Allrounder",
        description="Wir bieten mit Sicherheit eine gute Einarbeitung",
        keywords="",
    )
    assert personal_match(job, ["IT"], []) == ([], [])


def test_synonyms_do_not_match_a_foreign_branch() -> None:
    job = _job(title="Augenoptiker", description="Brillen und Sehtests", keywords="")
    assert personal_fit(job, ["Lager"], ["SAP"]) == 0


def test_matching_terms_ignores_case() -> None:
    assert matching_terms("Zoll und Disposition", ["zoll"]) == ["zoll"]
    assert matching_terms("", ["Zoll"]) == []


def test_each_matching_term_counts_in_the_quota() -> None:
    job = _job(
        title="Lagermitarbeiter",
        description="Kommissionierung und Warenannahme",
        keywords="",
    )
    # Drei Begriffe derselben Synonymgruppe zählen jetzt einzeln; jeder trifft
    # den Titel über die Gruppe und bekommt dort das volle Gewicht.
    assert personal_fit(job, ["Lager", "Kommissionierung", "Warenannahme"], []) == 100
    detail = personal_fit_detail(
        _job(
            title="Lagermitarbeiter",
            company="Muster AG",
            description="Kommissionierung und Warenannahme",
            keywords="",
        ),
        ["Lager", "Kommissionierung", "Warenannahme", "Logistik"],
        [],
    )
    assert detail == (75, 3, 4, 0, 0)


def test_more_matching_terms_raise_the_quota() -> None:
    terms = ["Zoll", "Disposition", "Lager", "Technik", "SAP"]
    one = _job(
        title="Sachbearbeiter",
        company="Muster AG",
        description="Zoll",
        keywords="",
    )
    two = _job(
        title="Sachbearbeiter",
        company="Muster AG",
        description="Zoll und Disposition",
        keywords="",
    )

    assert personal_fit(two, terms, []) > personal_fit(one, terms, [])


def test_all_terms_count_in_the_quota() -> None:
    job = _job(
        title="Speditionskaufmann",
        description="Zoll und Disposition",
        keywords="",
    )
    terms = ["Zoll"] + [f"Begriff{i}" for i in range(1, 12)]
    assert len(terms) == 12
    # Auch Begriffe nach dem achten erweitern den Nenner.
    _percent, hits, total, _skill_hits, _skill_total = personal_fit_detail(
        job, terms, []
    )
    assert (hits, total) == (1, 12)
    # Der eine Treffer wiegt jetzt weniger als bei nur acht Begriffen.
    assert personal_fit(job, terms, []) == 8


def test_detail_reports_hits_and_core_groups() -> None:
    job = _job()
    detail = personal_fit_detail(
        job,
        ["Zoll", "Technik"],
        ["Disposition", "SAP"],
    )
    percent, interest_hits, interest_total, skill_hits, skill_total = detail
    assert interest_total == 2
    assert skill_total == 2
    assert interest_hits == 1
    assert skill_hits == 1
    assert percent == 50


def test_quota_uses_all_terms_of_both_lists() -> None:
    job = _job()
    interests = ["Zoll", "Technik", "Lager", "Buchhaltung"]
    skills = ["SAP", "Excel"]
    # Gezählt werden alle vier Interessen und beide Fähigkeiten, nicht nur
    # eine Auswahl; «Zoll» trifft, die übrigen Begriffe nicht.
    assert personal_fit_detail(job, interests, skills) == (17, 1, 4, 0, 2)


def test_match_location_does_not_lower_the_quota() -> None:
    title = _job(
        title="Disponent",
        company="Muster AG",
        city="Balgach",
        description="",
        keywords="",
    )
    keywords = _job(
        title="Sachbearbeiter",
        company="Muster AG",
        city="Balgach",
        description="",
        keywords="Disposition",
    )
    description = _job(
        title="Sachbearbeiter",
        company="Muster AG",
        city="Balgach",
        description="Disposition",
        keywords="",
    )
    # Ein passendes Stichwort zählt gleich viel, egal wo es in der Anzeige steht.
    assert personal_fit(title, ["Disposition"], []) == 100
    assert personal_fit(keywords, ["Disposition"], []) == 100
    assert personal_fit(description, ["Disposition"], []) == 100


def test_stems_join_word_forms_and_umlauts() -> None:
    cases = (
        ("Verkauf", "Verkäufer"),
        ("Lieferant", "Lieferung"),
        ("Zoll", "Zölle"),
        ("Dispositionen", "disponiert"),
    )
    for interest, word in cases:
        job = _job(
            title="Sachbearbeiter",
            company="Muster AG",
            city="Balgach",
            description=word,
            keywords="",
        )
        assert matching_terms(job_text(job), [interest]) == [interest]


def test_german_stems_join_word_forms() -> None:
    disponent = _job(
        title="Disponent",
        company="Muster AG",
        city="Balgach",
        description="",
        keywords="",
    )
    berater = _job(
        title="Kundenberater",
        company="Muster AG",
        city="Balgach",
        description="",
        keywords="",
    )
    planung = _job(
        title="Sachbearbeiter",
        company="Muster AG",
        city="Balgach",
        description="Wir planen die Touren",
        keywords="",
    )
    assert personal_match(disponent, ["disponieren"], []) == (["disponieren"], [])
    assert personal_match(berater, ["Beratung"], []) == (["Beratung"], [])
    assert personal_match(planung, ["Planung"], []) == (["Planung"], [])


# --------------------------------------------------------------------------
# Eine Trefferquote aus Pflichtanforderungen, Fähigkeiten und Interessen

class _Requirement:
    def __init__(self, kind: str, detail: str = "") -> None:
        self.kind = kind
        self.detail = detail
        self.label = kind


class _Finding:
    def __init__(self, kind: str, status: str, detail: str = "") -> None:
        self.requirement = _Requirement(kind, detail)
        self.status = status


class _Readiness:
    def __init__(self, *findings: _Finding) -> None:
        self.findings = tuple(findings)


def test_one_quote_combines_requirements_skills_and_interests() -> None:
    job = _job(
        title="Zolldisponent",
        description="Zoll und Disposition mit SAP",
        keywords="",
    )
    readiness = _Readiness(
        _Finding("ausbildung", "erfuellt"),
        _Finding("erfahrung", "erfuellt"),
    )
    # Pflicht 50 % voll, Fähigkeiten 30 % zur Hälfte, Interessen 20 % voll.
    detail = personal_fit_detail(job, ["Zoll"], ["SAP", "Lager"], [], readiness)
    assert detail[0] == 85


def test_unclear_and_missing_requirements_lower_the_quote() -> None:
    job = _job(title="Entwickler", description="", keywords="")
    unklar = _Readiness(_Finding("erfahrung", "unklar"))
    assert personal_fit_detail(job, [], [], [], unklar)[0] == 50
    fehlt = _Readiness(_Finding("studium", "nicht_erfuellt"))
    assert personal_fit_detail(job, [], [], [], fehlt)[0] == 0


def test_without_requirements_the_keyword_quote_stays() -> None:
    job = _job(title="Zolldisponent", description="Zoll", keywords="")
    assert personal_fit_detail(job, ["Zoll"], ["SAP"], [], _Readiness()) == (
        personal_fit_detail(job, ["Zoll"], ["SAP"])
    )


def test_cache_keeps_readiness_apart() -> None:
    job = _job(title="Entwickler", description="", keywords="")
    ohne = personal_fit_detail(
        job, [], [], [], _Readiness(_Finding("studium", "nicht_erfuellt"))
    )
    mit = personal_fit_detail(
        job, [], [], [], _Readiness(_Finding("studium", "erfuellt"))
    )
    assert (ohne[0], mit[0]) == (0, 100)


def test_infor_counts_but_not_inside_informatik() -> None:
    # «Infor» ist ein ERP, «Informatik» ein Studium - kein SAP-Treffer.
    assert matching_terms("Studium Informatik", ["SAP"]) == []
    assert matching_terms("Wir arbeiten mit Infor LN", ["SAP"]) == ["SAP"]
