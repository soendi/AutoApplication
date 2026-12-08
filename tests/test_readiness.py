from __future__ import annotations

from autoapplication.core.readiness import (
    ERFUELLT,
    NICHT_ERFUELLT,
    UNKLAR,
    check_readiness,
    readiness_badge,
    requirements,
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


def test_no_requirements_is_reif() -> None:
    job = {"title": "Sachbearbeiter", "description": "Wir suchen Verstärkung."}
    readiness = check_readiness(job, _profile())
    assert readiness.findings == ()
    badge, tip = readiness_badge(readiness)
    assert badge == "–"
    assert "Keine" in tip
