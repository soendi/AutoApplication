from __future__ import annotations

from autoapplication.core.matching import (
    fit_status,
    job_text,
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
