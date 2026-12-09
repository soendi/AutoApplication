from __future__ import annotations

from autoapplication.core.readiness import (
    CAPABILITIES,
    ERFUELLT,
    NICHT_ERFUELLT,
    UNKLAR,
    check_readiness,
    readiness_badge,
    requirements,
    wants_commercial_education,
)

ANZEIGE = {
    "title": "Sachbearbeiter Logistik",
    "company": "Muster AG",
    "city": "Wil",
    "distance_km": 12.0,
    "description": (
        "Ihr Profil:\n"
        "Abgeschlossene kaufmännische Ausbildung\n"
        "Führerausweis Kat. B\n"
        "3 Jahre Erfahrung mit ERP\n"
        "Arbeitsbewilligung für die Schweiz\n"
        "Bereitschaft zu Schichtarbeit\n"
        "Französisch verhandlungssicher\n"
        "Wohnsitz in der Region\n"
    ),
}


def test_commercial_education_comes_from_the_requirement() -> None:
    # Die Pruefung folgt der Anforderungserkennung.
    assert wants_commercial_education(ANZEIGE)
    assert wants_commercial_education(
        {"description": "Abgeschlossene kaufmännische Lehre"}
    )
    # Mit Fachrichtung steht sie im Detail, der Zusatz in der Beschriftung.
    assert wants_commercial_education(
        {"description": "Abgeschlossene kaufmännische Ausbildung als Kaufmann"}
    )
    # «kaufmännisch» und «Ausbildung» in verschiedenen Saetzen zaehlen nicht.
    assert not wants_commercial_education(
        {
            "title": "Sachbearbeiter",
            "description": (
                "Kaufmännisches Denken ist wichtig.\n"
                "Wir bieten eine gründliche Einarbeitung."
            ),
        }
    )
    # «von Vorteil» ist keine Pflicht.
    assert not wants_commercial_education(
        {"description": "Kaufmännische Ausbildung von Vorteil."}
    )
    assert not wants_commercial_education({"description": "Disposition und Zoll"})


def _profile(**changes: object) -> dict[str, object]:
    profile: dict[str, object] = {
        "werdegang": (
            "1999–2002: Ausbildung zum Speditionskaufmann\n"
            "2014–2026: Shipping Officer, Escatec – Export, ERP (Infor)"
        ),
        "ausbildung": "Kaufmännische Lehre, Speditionskaufmann EFZ",
        "ausweise": "Führerausweis Kat. B, Arbeitsbewilligung CH",
        "interessen": "Logistik, Zoll",
        "faehigkeiten": "Disposition, ERP",
        "verfuegbar": "sofort",
        "sprachen_liste": [
            {"sprache": "Deutsch", "niveau": "Muttersprache"},
            {"sprache": "Französisch", "niveau": "gut"},
        ],
    }
    profile.update(changes)
    return profile


def test_requirements_are_recognised() -> None:
    found = requirements(ANZEIGE)
    kinds = {item.kind for item in found}
    assert kinds == {
        "ausbildung",
        "ausweis",
        "erfahrung",
        "bewilligung",
        "schicht",
        "sprache",
        "wohnsitz",
    }
    experience = next(item for item in found if item.kind == "erfahrung")
    assert experience.years == 3
    assert "erp" in experience.detail
    licence = next(item for item in found if item.kind == "ausweis")
    assert licence.label == "Führerausweis Kat. B"
    language = next(item for item in found if item.kind == "sprache")
    assert language.level == 0.9


def test_language_without_requirement_signal_is_ignored() -> None:
    job = {
        "title": "Servicemitarbeiter",
        "description": "Wir sprechen Deutsch und Englisch im Team.",
    }
    assert not [item for item in requirements(job) if item.kind == "sprache"]


def test_readiness_with_open_items() -> None:
    readiness = check_readiness(ANZEIGE, _profile(), max_commute_km=45)
    statuses = {
        item.requirement.kind: item.status for item in readiness.findings
    }
    assert statuses["ausbildung"] == ERFUELLT
    assert statuses["ausweis"] == ERFUELLT
    assert statuses["erfahrung"] == ERFUELLT
    assert statuses["bewilligung"] == ERFUELLT
    assert statuses["wohnsitz"] == ERFUELLT
    # «gut» liegt unter «verhandlungssicher».
    assert statuses["sprache"] == NICHT_ERFUELLT
    # Zum Schichtdienst sagt das Profil nichts.
    assert statuses["schicht"] == UNKLAR
    assert readiness.level == "offen"
    badge, _tip = readiness_badge(readiness)
    assert badge.startswith("✗")


def test_readiness_is_green_when_everything_fits() -> None:
    profile = _profile(
        ausweise=(
            "Führerausweis Kat. B, Arbeitsbewilligung CH, "
            "Bereitschaft zu Schichtarbeit"
        ),
        sprachen_liste=[
            {"sprache": "Deutsch", "niveau": "Muttersprache"},
            {"sprache": "Französisch", "niveau": "verhandlungssicher"},
        ],
    )
    readiness = check_readiness(ANZEIGE, profile, max_commute_km=45)
    assert readiness.level == "reif", readiness.summary()
    badge, _tip = readiness_badge(readiness)
    assert badge == "✓ reif"


def test_missing_licence_is_a_gap() -> None:
    job = {
        "title": "Chauffeur",
        "description": "Führerausweis Kat. B zwingend.",
    }
    readiness = check_readiness(job, _profile(ausweise="Arbeitsbewilligung CH"))
    assert readiness.findings[0].status == NICHT_ERFUELLT
    assert "Kat. B" in readiness.findings[0].reason


def test_unknown_profile_fields_stay_unclear() -> None:
    job = {
        "title": "Lagermitarbeiter",
        "description": "Führerausweis Kat. B und Arbeitsbewilligung nötig.",
    }
    readiness = check_readiness(job, _profile(ausweise="", ausbildung=""))
    assert readiness.level == "pruefen"
    assert readiness.missing == ()


def test_checked_capabilities_are_a_proof() -> None:
    job = {
        "title": "Lagermitarbeiter",
        "description": (
            "Führerschein Kat. C und Staplerschein zwingend.\n"
            "Eigenes Auto sowie Bereitschaft zu Wochenendarbeit."
        ),
    }
    readiness = check_readiness(
        job,
        _profile(ausweise=""),
        capabilities={
            "kat_c": True,
            "staplerschein": True,
            "auto": True,
            "wochenende": False,
        },
    )
    statuses = {item.requirement.kind: item.status for item in readiness.findings}
    assert statuses["ausweis"] == ERFUELLT
    assert statuses["stapler"] == ERFUELLT
    assert statuses["auto"] == ERFUELLT
    # Nicht angehakt: offen zum Prüfen, nicht als Lücke.
    assert statuses["wochenende"] == UNKLAR
    assert readiness.level == "pruefen"


def test_unchecked_capabilities_stay_unclear() -> None:
    """Ein leeres Häkchen ist keine Absage: bestehende Profile bleiben gültig."""
    job = {
        "title": "Lagermitarbeiter",
        "description": (
            "Eigenes Auto, Staplerschein, Bereitschaft zu Schichtarbeit und "
            "Wochenendarbeit."
        ),
    }
    capabilities = {key: False for key, _label in CAPABILITIES}
    readiness = check_readiness(
        job, _profile(ausweise=""), capabilities=capabilities
    )
    assert {item.status for item in readiness.findings} == {UNKLAR}
    assert readiness.missing == ()
    assert readiness.level == "pruefen"


def test_other_licence_checked_leaves_this_one_as_a_gap() -> None:
    job = {"title": "Chauffeur", "description": "Führerausweis Kat. C zwingend."}
    readiness = check_readiness(
        job,
        _profile(ausweise=""),
        capabilities={"kat_b": True, "kat_c": False},
    )
    finding = readiness.findings[0]
    assert finding.status == NICHT_ERFUELLT
    assert "Kat. C" in finding.reason


def test_checked_licence_alone_is_enough() -> None:
    job = {"title": "Chauffeur", "description": "Führerausweis Kat. B zwingend."}
    readiness = check_readiness(
        job,
        _profile(ausweise=""),
        capabilities={"kat_b": True},
    )
    assert readiness.level == "reif"


def test_checked_permit_fulfils_the_requirement() -> None:
    job = {
        "title": "Monteur",
        "description": "Gültige Arbeitsbewilligung erforderlich.",
    }
    ohne = check_readiness(
        job, _profile(ausweise=""), capabilities={"arbeitsbewilligung": False}
    )
    assert ohne.findings[0].status == UNKLAR
    mit = check_readiness(
        job, _profile(ausweise=""), capabilities={"arbeitsbewilligung": True}
    )
    assert mit.findings[0].status == ERFUELLT


def test_schicht_capability_counts_as_proof() -> None:
    job = {
        "title": "Lagermitarbeiter",
        "description": "Bereitschaft zu Schichtarbeit vorausgesetzt.",
    }
    readiness = check_readiness(
        job, _profile(ausweise=""), capabilities={"schicht": True}
    )
    assert readiness.findings[0].status == ERFUELLT


def test_licence_lkw_is_recognised_without_category() -> None:
    job = {
        "title": "Chauffeur",
        "description": "Führerschein LKW und eigenes Fahrzeug erforderlich.",
    }
    found = requirements(job)
    licence = next(item for item in found if item.kind == "ausweis")
    # Ein «Führerschein LKW» ist Kat. C.
    assert licence.detail == "C"
    assert licence.label == "Führerausweis Kat. C"
    assert any(item.kind == "auto" for item in found)


def test_restricted_motorcycle_licence_is_its_own_category() -> None:
    job = {
        "title": "Kurier",
        "description": "Führerausweis Kat. A 35 kW erforderlich.",
    }
    licence = next(item for item in requirements(job) if item.kind == "ausweis")
    assert licence.detail == "A35"
    assert licence.label == "Führerausweis Kat. A 35 kW"

    # Nur «Kat. A 35 kW» angehakt erfüllt die Anzeige.
    nur35 = check_readiness(
        job, _profile(ausweise=""), capabilities={"kat_a35": True, "kat_a": False}
    )
    assert nur35.findings[0].status == ERFUELLT
    # Die unbeschränkte Kat. A schliesst die Beschränkung ein.
    voll = check_readiness(
        job, _profile(ausweise=""), capabilities={"kat_a": True, "kat_a35": False}
    )
    assert voll.findings[0].status == ERFUELLT


def test_unrestricted_licence_is_not_covered_by_a_35_kw() -> None:
    job = {
        "title": "Kurier",
        "description": "Führerausweis Kat. A zwingend.",
    }
    readiness = check_readiness(
        job, _profile(ausweise=""), capabilities={"kat_a35": True, "kat_a": False}
    )
    assert readiness.findings[0].status == NICHT_ERFUELLT


def test_every_category_of_a_sentence_is_required() -> None:
    job = {
        "title": "Kurier",
        "description": "Führerausweis Kat. A1 und Kat. A erforderlich.",
    }
    found = [item for item in requirements(job) if item.kind == "ausweis"]
    assert {item.detail for item in found} == {"A1", "A"}

    nur_a1 = check_readiness(
        job, _profile(ausweise=""), capabilities={"kat_a1": True, "kat_a": False}
    )
    statuses = {
        item.requirement.detail: item.status
        for item in nur_a1.findings
        if item.requirement.kind == "ausweis"
    }
    assert statuses["A1"] == ERFUELLT
    assert statuses["A"] == NICHT_ERFUELLT


def test_customer_categories_are_no_licence() -> None:
    # «Kategorie A» ohne Führerausweis im Satz ist keine Ausweisforderung.
    job = {"title": "Verkauf", "description": "Wir betreuen Kategorie A Kunden."}
    assert not [item for item in requirements(job) if item.kind == "ausweis"]


def test_written_restriction_is_recognised() -> None:
    job = {
        "title": "Kurier",
        "description": "Führerausweis Kat. A beschränkt vorausgesetzt.",
    }
    licence = next(item for item in requirements(job) if item.kind == "ausweis")
    assert licence.detail == "A35"


def test_higher_licence_includes_the_lower_one() -> None:
    job = {"title": "Chauffeur", "description": "Führerausweis Kat. C zwingend."}
    readiness = check_readiness(
        job, _profile(ausweise=""), capabilities={"kat_ce": True, "kat_c": False}
    )
    finding = readiness.findings[0]
    assert finding.status == ERFUELLT
    assert "CE" in finding.reason


def test_adr_schein_is_recognised_and_needs_the_capability() -> None:
    job = {"title": "Chauffeur", "description": "ADR-Schein erforderlich."}
    assert any(item.kind == "adr" for item in requirements(job))
    ohne = check_readiness(job, _profile(ausweise=""), capabilities={})
    assert ohne.findings[0].status == UNKLAR
    mit = check_readiness(
        job, _profile(ausweise=""), capabilities={"adr": True}
    )
    assert mit.findings[0].status == ERFUELLT


def test_pikett_duty_is_recognised_as_its_own_capability() -> None:
    job = {
        "title": "Techniker",
        "description": "Bereitschaft zum Pikettdienst wird vorausgesetzt.",
    }
    assert any(item.kind == "pikett" for item in requirements(job))
    ohne = check_readiness(job, _profile(), capabilities={})
    assert ohne.findings[0].status == UNKLAR
    mit = check_readiness(
        job, _profile(), capabilities={"pikettdienst": True}
    )
    assert mit.findings[0].status == ERFUELLT


def test_a_werdegang_task_is_a_proof_for_experience() -> None:
    """Die Kernaufgaben der früheren Stellen belegen die Erfahrung."""
    job = {
        "title": "Disponent",
        "description": "Erfahrung mit Disposition erforderlich.",
    }
    readiness = check_readiness(
        job,
        _profile(
            werdegang=(
                "2014–2026: Speditionssachbearbeiter, Escatec – "
                "Zoll und Disposition"
            )
        ),
    )
    assert readiness.findings[0].status == ERFUELLT


def test_no_requirements_is_reif() -> None:
    job = {"title": "Sachbearbeiter", "description": "Wir suchen Verstärkung."}
    readiness = check_readiness(job, _profile())
    assert readiness.findings == ()
    badge, tip = readiness_badge(readiness)
    assert badge == "–"
    assert "Keine" in tip


# --------------------------------------------------------------------------
# Abschluss, Fachrichtung und geforderte Kenntnisse

def test_studium_with_field_is_recognised() -> None:
    job = {
        "title": "Softwareentwickler",
        "description": "Abgeschlossenes Studium (FH/Uni) in Informatik.",
    }
    found = [item for item in requirements(job) if item.kind == "studium"]
    assert found and "Informatik" in found[0].label

    # Eine andere Ausbildung ist eine Luecke ...
    ohne = check_readiness(
        job,
        _profile(
            werdegang="Kaufmännische Lehre", ausbildung="Kaufmann EFZ"
        ),
    )
    assert ohne.findings[0].status == NICHT_ERFUELLT

    # ... ein Studium der geforderten Fachrichtung erfuellt sie.
    mit = check_readiness(
        job,
        _profile(
            werdegang="Studium Informatik, Bachelor",
            ausbildung="BSc Informatik",
        ),
    )
    assert mit.findings[0].status == ERFUELLT


def test_berufsausbildung_and_mandatory_knowledge_are_recognised() -> None:
    job = {
        "title": "Informatiker",
        "description": (
            "Abgeschlossene Berufsausbildung als Informatiker:in EFZ\n"
            "Kenntnisse in Java und SQL\n"
            "Kenntnisse in Linux von Vorteil\n"
        ),
    }
    found = requirements(job)
    assert any(item.kind == "ausbildung" for item in found)
    labels = [item.label for item in found if item.kind == "kenntnis"]
    # «von Vorteil» ist keine Pflicht.
    assert labels == ["Kenntnisse in Java und SQL"]


def test_optional_requirements_are_ignored() -> None:
    job = {
        "title": "Entwickler",
        "description": (
            "Kenntnisse in Linux von Vorteil. Interesse an Security ist "
            "von Vorteil."
        ),
    }
    assert requirements(job) == []


def test_experience_in_a_field_is_recognised() -> None:
    job = {
        "title": "Netzwerktechniker",
        "description": (
            "Praxisnahe Erfahrung im Bereich Netzwerk- und "
            "Kommunikationstechnologien."
        ),
    }
    found = [item for item in requirements(job) if item.kind == "erfahrung"]
    assert found and "netzwerk" in found[0].detail


def test_knowledge_without_profile_evidence_stays_unclear() -> None:
    job = {
        "title": "Entwickler",
        "description": "Kenntnisse in Java erforderlich.",
    }
    readiness = check_readiness(
        job, _profile(werdegang="", ausbildung="", faehigkeiten="SAP, Lager")
    )
    assert readiness.findings[0].status == UNKLAR
