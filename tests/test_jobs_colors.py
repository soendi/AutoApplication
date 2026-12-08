from autoapplication.core.templates import Template
from autoapplication.ui.jobs import (
    COLUMNS,
    _sort_value,
    briefvorlage_name,
    fit_matches,
    hit_color,
    is_applied,
    is_ignored,
)


def test_highest_hit_is_green_and_lowest_red() -> None:
    low = hit_color(0, 0, 100)
    high = hit_color(100, 0, 100)
    assert low.hueF() < 0.02
    assert high.hueF() > 0.36


def test_middle_hit_is_between_red_and_green() -> None:
    middle = hit_color(50, 0, 100)
    assert 0.1 < middle.hueF() < 0.3


def test_single_value_uses_absolute_scale() -> None:
    assert hit_color(100, 100, 100).hueF() > 0.36
    assert hit_color(0, 0, 0).hueF() < 0.02


def test_sort_value_accepts_row_with_core_counts() -> None:
    # Seit der Trefferquote traegt die Zeile acht Werte statt vier. Eine
    # gespeicherte Sortierung darf daran nicht scheitern.
    item = ({"score": 1}, ["Zoll"], ["SAP"], 50, 1, 2, 1, 2)
    assert _sort_value(item, COLUMNS.index("Treffer")) == 50
    assert _sort_value(item, COLUMNS.index("Interessen")) == 1
    assert _sort_value(item, COLUMNS.index("Fähigkeiten")) == 1


def _vorlagen() -> list[Template]:
    return [
        Template(
            id="logistik",
            name="Spedition und Logistik",
            keywords=["logistik", "disposition"],
        ),
        Template(id="allgemein", name="Allgemeine Bewerbung", fallback=True),
    ]


def _job(**values) -> dict:
    row = {
        "id": "ostjob:1",
        "source": "ostjob",
        "source_id": "1",
        "title": "Disposition und Logistik",
        "company": "Muster AG",
        "description": "",
        "status": "passend",
        "template_id": "",
        "keywords": "[]",
    }
    row.update(values)
    return row


def test_briefvorlage_names_template_for_row_without_stored_id() -> None:
    # Aeltere Zeilen tragen keine Vorlage; statt «Passend» steht dort die
    # Vorlage, die jetzt fuer das Anschreiben gewaehlt wuerde.
    templates = _vorlagen()
    names = {template.id: template.name for template in templates}
    assert (
        briefvorlage_name(_job(), templates, names, 2) == "Spedition und Logistik"
    )


def test_briefvorlage_falls_back_to_general_template_not_status() -> None:
    templates = _vorlagen()
    names = {template.id: template.name for template in templates}
    job = _job(title="Augenoptiker", description="Brillen und Sehtests")
    assert briefvorlage_name(job, templates, names, 2) == "Allgemeine Bewerbung"


def test_briefvorlage_prefers_stored_template() -> None:
    templates = _vorlagen()
    names = {template.id: template.name for template in templates}
    job = _job(template_id="allgemein")
    assert briefvorlage_name(job, templates, names, 2) == "Allgemeine Bewerbung"


def test_sort_by_briefvorlage_has_no_status_word() -> None:
    item = (
        {"score": 1, "status": "passend", "template_id": ""},
        [],
        [],
        0,
        0,
        0,
        0,
        0,
    )
    # «Reife» und «Register» stehen vor «Briefvorlage»; nach Namen suchen,
    # damit eine neue Spalte den Test nicht verschiebt.
    assert _sort_value(item, COLUMNS.index("Briefvorlage"), {}) == ""


def test_passend_and_nicht_passend_follow_the_threshold() -> None:
    threshold = 15
    assert [p for p in (0, 14, 15, 42, 100) if fit_matches(p, "passend", threshold)] == [
        15,
        42,
        100,
    ]
    assert [p for p in (0, 14, 15, 42, 100) if fit_matches(p, "nicht_passend", threshold)] == [
        0,
        14,
    ]
    # Ohne Trefferquote steht eine Zeile nur unter «Alle».
    assert not fit_matches(None, "passend", threshold)
    assert not fit_matches(None, "nicht_passend", threshold)


def test_passend_und_nicht_passend_decken_alle_stellen_ab() -> None:
    threshold = 50
    # Status und Trefferquote, wie sie in der Ablage stehen koennen.
    rows = [
        ("passend", 80),
        ("passend", 100),
        ("ohne_passung", 10),
        ("ohne_passung", 49),
        ("neu", 0),
        ("ohne_passung", 64),
        ("ignoriert", 5),
        ("beworben", 80),
        ("zusage", 30),
    ]
    def in_fit(row: tuple[str, int], point: str) -> bool:
        return (
            not is_applied(row[0])
            and not is_ignored(row[0])
            and fit_matches(row[1], point, threshold)
        )

    passend = [row for row in rows if in_fit(row, "passend")]
    nicht_passend = [row for row in rows if in_fit(row, "nicht_passend")]
    beworben = [row for row in rows if is_applied(row[0])]
    ignoriert = [row for row in rows if is_ignored(row[0])]
    assert (
        len(passend) + len(nicht_passend) + len(beworben) + len(ignoriert)
        == len(rows)
    )
    # Keine Zeile steht in beiden Quote-Punkten.
    assert not set(passend) & set(nicht_passend)
    # Eine ignorierte Stelle steht weder unter «Passend» noch unter
    # «Nicht passend» - nur noch unter «Ignoriert» und «Alle».
    assert ("ignoriert", 5) not in passend
    assert ("ignoriert", 5) not in nicht_passend
    assert not is_ignored("passend") and not is_ignored("beworben")
    # Eine Zeile mit Quote ab der Schwelle gehoert zu «Passend», auch wenn der
    # gespeicherte Status ein anderer ist.
    assert ("ohne_passung", 64) in passend
    assert ("beworben", 80) not in passend


def test_column_g_finds_the_salary_in_the_raw_record() -> None:
    from autoapplication.ui.jobs import _salary_of

    # «Gehaltsvorstellung» steht nur im Rohdatensatz, etwa im Kontaktblock.
    row = {
        "description": "Aufgaben im Laden.",
        "title": "Filialleiter",
        "raw": '{"contact": {"text": "Bitte senden Sie uns Ihre Unterlagen mit Gehaltsvorstellung."}}',
    }
    assert "Gehaltsvorstellung" in _salary_of(row)

    # Weiches Trennzeichen aus dem Portal: das Suchwort bleibt erkennbar.
    soft = {"description": "Gehalts\u00advorstellung erbeten."}
    assert _salary_of(soft) == "Gehaltsvorstellung erbeten."


def test_the_canton_column_reads_zip_and_ad_text() -> None:
    from autoapplication.ui.jobs import _canton_of

    assert _canton_of({"city": "St. Gallen", "zip": "9000"}) == "SG"
    assert _canton_of({"canton": "AR"}) == "AR"
    assert _canton_of({"canton": "St. Gallen", "zip": "9000"}) == "SG"
    # Ohne PLZ und ohne Angabe bleibt die Spalte leer.
    assert _canton_of({"city": "St. Gallen"}) == ""
