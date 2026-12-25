from __future__ import annotations

import json
from pathlib import Path

import pytest

try:  # Qt braucht je nach Rechner zusätzliche Systembibliotheken
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from autoapplication.ui.jobs import (
        COLUMNS,
        FILTER_COLUMNS,
        JobsPage,
    )
    from autoapplication.ui.theme import tone
except ImportError as exc:  # pragma: no cover - nur ohne Qt-Laufzeit
    pytest.skip(f"Qt nicht lauffähig: {exc}", allow_module_level=True)


STAMP = "2026-12-05T08:00:00+00:00"

TEMPLATES = {
    "version": 13,
    "templates": [
        {
            "id": "zoll",
            "name": "Zoll",
            "keywords": ["zoll", "disposition"],
            "subject": "Bewerbung",
            "body": "…",
        },
        {
            "id": "allgemein",
            "name": "Allgemein",
            "subject": "Bewerbung",
            "body": "…",
            "fallback": True,
        },
    ],
}


class _Store:
    def __init__(self, jobs: list[dict]) -> None:
        self.jobs = jobs

    def list_jobs(self, status=None, search="", first_seen_day=None, limit=500):
        rows = [dict(job) for job in self.jobs]
        if status:
            rows = [row for row in rows if row.get("status") == status]
        if first_seen_day:
            rows = [
                row
                for row in rows
                if str(row.get("first_seen") or "")[:10] == first_seen_day
            ]
        return rows

    def newest_job_day(self) -> str:
        return STAMP[:10]

    def application_by_job(self, job_id):
        return None


class _Settings:
    def __init__(
        self,
        profile: dict | None = None,
        interests: list[str] | None = None,
        skills: list[str] | None = None,
    ) -> None:
        self._profile = profile or {
            "werdegang": "",
            "ausbildung": "",
            "ausweise": "",
            "sprachen_liste": [],
        }
        self._interests = interests if interests is not None else ["Zoll"]
        self._skills = skills or []

    def number(self, key, default=0):
        return {
            "matching.min_percent": 50,
            "matching.min_score": 2,
        }.get(key, default)

    def flag(self, key, default=False):
        return default

    def job_brokers(self):
        return []

    def interests(self):
        return list(self._interests)

    def skills(self):
        return list(self._skills)

    def languages(self):
        return []

    def profile(self):
        return dict(self._profile)

    def capabilities(self):
        return {}

    def get(self, key, default=None):
        return default

    def set(self, key, value):
        pass

    def save(self):
        pass


class _Pipeline:
    def __init__(self, path: Path) -> None:
        self.templates_file = path


class _Bar:
    def showMessage(self, *args):
        pass


class _Window:
    def __init__(self, jobs: list[dict], templates: Path, settings) -> None:
        self.settings = settings
        self.store = _Store(jobs)
        self.pipeline = _Pipeline(templates)

    def statusBar(self):
        return _Bar()

    def refresh_all(self):
        pass

    def run_search(self):
        pass

    def unignore_jobs(self, job_ids):
        pass


def _job(name: str, **fields) -> dict:
    row = {
        "id": name,
        "status": "passend",
        "title": "Zoll Disposition",
        "company": "Firma",
        "description": "Zoll Disposition",
        "score": 3,
        "published": "2026-12-01",
        "first_seen": STAMP,
    }
    row.update(fields)
    return row


def _templates_file(tmp_path: Path) -> Path:
    path = tmp_path / "vorlagen.json"
    path.write_text(json.dumps(TEMPLATES), encoding="utf-8")
    return path


def _page(tmp_path: Path, jobs: list[dict], settings=None) -> JobsPage:
    window = _Window(
        jobs,
        _templates_file(tmp_path),
        settings or _Settings(),
    )
    page = JobsPage(window)
    page.status.setCurrentIndex(page.status.findData(""))
    page.refresh()
    return page


def _ids(page: JobsPage) -> set[str]:
    return {str(row.get("id")) for row in page._rows}


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_all_filters_can_be_removed_at_once(app, tmp_path) -> None:
    page = _page(tmp_path, [_job("a"), _job("b")])
    page.apply_column_filter("Titel", {"mode": "contains", "value": "zoll"})
    page.apply_column_filter("Firma", {"mode": "contains", "value": "firma"})

    assert len(page._column_filters) == 2
    page._clear_filters_from_header()

    assert page._column_filters == {}
    assert page._filter_header._active == set()


def test_list_has_no_checkbox_column(app, tmp_path) -> None:
    page = _page(tmp_path, [_job("a")])

    # Die Haekchen-Spalte ist entfallen; die erste Spalte zeigt «F».
    assert COLUMNS[0] == "F"
    assert page.table.columnCount() == len(COLUMNS)


def test_column_heads_sort_and_turn_the_order(app, tmp_path) -> None:
    page = _page(tmp_path, [_job("a"), _job("b")])
    header = page.table.horizontalHeader()
    assert header.sectionsClickable()
    column = COLUMNS.index("Titel")
    page._sort_by_column(column)
    assert page._sort_column == column
    assert page._sort_ascending
    page._sort_by_column(column)
    assert page._sort_column == column
    assert not page._sort_ascending


def test_every_requested_column_has_a_filter_symbol(app, tmp_path) -> None:
    page = _page(tmp_path, [_job("a")])
    header = page.table.horizontalHeader()
    expected = {
        "F",
        "G",
        "Titel",
        "Pensum",
        "Firma",
        "Adresse",
        "PLZ",
        "Ort",
        "Kanton",
        "Weg",
        "Ansprechperson",
        "E-Mail",
        "Adresse Kontakt",
        "PLZ Kontakt",
        "Ort Kontakt",
        "Interessen",
        "Fähigkeiten",
        "Treffer",
        "Reife",
        "Register",
        "Briefvorlage",
        "Quelle",
    }
    assert set(FILTER_COLUMNS) == expected
    # «Datum» und das Haekchen tragen keinen Filter.
    assert "Datum" not in FILTER_COLUMNS
    for name in expected:
        column = COLUMNS.index(name)
        rect = header.filter_rect(column)
        assert rect.width() > 0 and rect.height() > 0
        assert name in page._filter_description(name)

    # Ein gesetzter Filter faerbt den Trichter und nennt sich im Mauszeiger.
    page.apply_column_filter("Titel", {"mode": "contains", "value": "zoll"})
    assert COLUMNS.index("Titel") in header._active
    assert "Enthält «zoll»" in page._filter_description("Titel")
    page.apply_column_filter("Titel", None)
    assert COLUMNS.index("Titel") not in header._active


def test_click_on_the_symbol_opens_the_column_filter(app) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QTableWidget

    from autoapplication.ui.jobs import FilterHeader

    table = QTableWidget(1, 3)
    header = FilterHeader(table)
    table.setHorizontalHeader(header)
    table.setHorizontalHeaderLabels(["A", "B", "C"])
    header.set_filter_columns([0, 1])
    table.resize(520, 120)
    table.show()
    clicked: list[int] = []
    header.filter_clicked.connect(clicked.append)

    QTest.mouseClick(
        header.viewport(),
        Qt.MouseButton.LeftButton,
        pos=header.filter_rect(1).center(),
    )
    assert clicked == [1]

    # Ohne Trichter (Spalte 2) bleibt der Klick die Sortierung.
    QTest.mouseClick(
        header.viewport(),
        Qt.MouseButton.LeftButton,
        pos=header.filter_rect(2).center(),
    )
    assert clicked == [1]


def test_filter_menus_offer_the_requested_points(app, tmp_path) -> None:
    from PySide6.QtWidgets import QMenu

    jobs = [
        _job("a", workload="80-100 %", source="ostjob"),
        _job("b", workload="60 %", source="jobscout24"),
    ]
    page = _page(tmp_path, jobs)

    def labels(build, header) -> list[str]:
        menu = QMenu()
        build(menu, header)
        return [
            action.text()
            for action in menu.actions()
            if action.isCheckable()
        ]

    assert labels(page._count_filter_menu, "Weg") == [
        "Nur mit km",
        "Nur ohne km",
        "Mind. … km",
        "Max. … km",
        "Alle",
    ]
    assert labels(page._count_filter_menu, "Interessen") == [
        "Nur mit Interessen",
        "Nur ohne Interessen",
        "Mind. …",
        "Max. …",
        "Alle",
    ]
    assert labels(page._count_filter_menu, "Treffer") == [
        "Mind. … %",
        "Max. … %",
        "Alle",
    ]
    menu = QMenu()
    page._choice_filter_menu(
        menu,
        "Adresse",
        (("with", "Nur mit Adresse"), ("without", "Nur ohne Adresse")),
    )
    assert [
        action.text() for action in menu.actions() if action.isCheckable()
    ] == ["Nur mit Adresse", "Nur ohne Adresse", "Alle"]
    assert labels(
        page._percent_filter_menu, "Pensum"
    ) == [f"{value} %" for value in page._workload_percentages()] + ["Alle"]
    assert labels(page._source_filter_menu, "Quelle") == [
        "JobScout24",
        "ostjob.ch",
        "Alle",
    ]
    # Der Textfilter besteht aus den drei Feldern für den Vergleich.
    from PySide6.QtWidgets import QLineEdit, QWidgetAction

    menu = QMenu()
    page._text_filter_menu(menu, "Titel")
    widget_action = next(
        action for action in menu.actions() if isinstance(action, QWidgetAction)
    )
    fields = widget_action.defaultWidget().findChildren(QLineEdit)
    assert len(fields) == 3
    assert [field.placeholderText() for field in fields] == ["Text …"] * 3


def test_title_and_company_text_filters(app, tmp_path) -> None:
    jobs = [
        _job("a", title="Zolldisponent"),
        _job("b", title="Buchhalter", company="Zoll AG"),
        _job("c", title="Zollfachkraft", company="Meier AG"),
    ]
    page = _page(tmp_path, jobs)

    page.apply_column_filter("Titel", {"mode": "starts", "value": "zoll"})
    assert _ids(page) == {"a", "c"}

    page.apply_column_filter("Titel", {"mode": "contains", "value": "fach"})
    assert _ids(page) == {"c"}

    page.apply_column_filter("Titel", {"mode": "not_contains", "value": "zoll"})
    assert _ids(page) == {"b"}

    page.apply_column_filter("Titel", None)
    page.apply_column_filter("Firma", {"mode": "contains", "value": "zoll"})
    assert _ids(page) == {"b"}

    page.apply_column_filter("Firma", {"mode": "starts", "value": "meier"})
    assert _ids(page) == {"c"}


def test_form_and_missing_value_filters(app, tmp_path) -> None:
    with_all = _job(
        "mit",
        has_form=True,
        street="Bahnhofstrasse 1",
        zip="9000",
        city="St. Gallen",
        contact_name="Frau Meier",
        contact_email="jobs@firma.ch",
        raw=json.dumps({"register": {"source": "lindas"}}),
    )
    without = _job("ohne")
    page = _page(tmp_path, [with_all, without])

    page.apply_column_filter("F", {"mode": "with"})
    assert _ids(page) == {"mit"}
    page.apply_column_filter("F", {"mode": "without"})
    assert _ids(page) == {"ohne"}
    page.apply_column_filter("F", None)

    for header in ("Adresse", "PLZ", "Ort", "Ansprechperson", "E-Mail"):
        page.apply_column_filter(header, {"mode": "with"})
        assert _ids(page) == {"mit"}, header
        page.apply_column_filter(header, {"mode": "without"})
        assert _ids(page) == {"ohne"}, header
        page.apply_column_filter(header, None)

    page.apply_column_filter("Register", {"mode": "with"})
    assert _ids(page) == {"mit"}
    page.apply_column_filter("Register", {"mode": "without"})
    assert _ids(page) == {"ohne"}


def test_distance_filter(app, tmp_path) -> None:
    jobs = [
        _job("nah", distance_km=8.0),
        _job("fern", distance_km=42.0),
        _job("unbekannt"),
    ]
    page = _page(tmp_path, jobs)

    page.apply_column_filter("Weg", {"mode": "with"})
    assert _ids(page) == {"nah", "fern"}
    page.apply_column_filter("Weg", {"mode": "without"})
    assert _ids(page) == {"unbekannt"}
    page.apply_column_filter("Weg", {"mode": "min", "value": 20})
    assert _ids(page) == {"fern"}
    page.apply_column_filter("Weg", {"mode": "max", "value": 20})
    assert _ids(page) == {"nah"}


def test_interest_and_skill_counts(app, tmp_path) -> None:
    jobs = [
        _job(
            "zwei",
            title="Zolldisponent",
            description="Zoll Disposition",
            keywords='["Zoll"]',
        ),
        _job(
            "eins",
                            title="Lagerist",
            description="Zoll im Lager",
            keywords='["Lager"]',
        ),
        _job(
            "keine",
            title="Gärtner",
            description="Blumen und Pflanzen",
            keywords="[]",
        ),
    ]
    settings = _Settings(
        interests=["Zoll", "Disposition"], skills=["SAP", "Lager", "Zoll"]
    )
    page = _page(tmp_path, jobs, settings)

    page.apply_column_filter("Interessen", {"mode": "with"})
    assert _ids(page) == {"zwei", "eins"}
    page.apply_column_filter("Interessen", {"mode": "without"})
    assert _ids(page) == {"keine"}
    page.apply_column_filter("Interessen", {"mode": "min", "value": 2})
    assert _ids(page) == {"zwei"}
    page.apply_column_filter("Interessen", {"mode": "max", "value": 1})
    assert _ids(page) == {"eins", "keine"}

    page.apply_column_filter("Interessen", None)
    page.apply_column_filter("Fähigkeiten", {"mode": "with"})
    assert _ids(page) == {"zwei", "eins"}
    page.apply_column_filter("Fähigkeiten", {"mode": "without"})
    assert _ids(page) == {"keine"}


def test_hit_percent_filter(app, tmp_path) -> None:
    jobs = [
        _job("hoch", description="Zoll Disposition", keywords='["Zoll"]'),
        _job(
            "tief",
            title="Gärtner",
            description="Blumen und Pflanzen",
            keywords="[]",
        ),
    ]
    page = _page(tmp_path, jobs)

    page.apply_column_filter("Treffer", {"mode": "min", "value": 50})
    assert _ids(page) == {"hoch"}
    page.apply_column_filter("Treffer", {"mode": "max", "value": 49})
    assert _ids(page) == {"tief"}


def test_pensum_offers_the_values_of_the_table(app, tmp_path) -> None:
    jobs = [
        _job("teil", workload="60-80 %"),
        _job("voll", workload="100 %"),
        _job("leer"),
    ]
    page = _page(tmp_path, jobs)

    # Die Auswahl spiegelt den kleinsten und groessten Wert der Tabelle.
    values = page._workload_percentages()
    assert values[0] == 60
    assert values[-1] == 100
    assert 70 in values
    assert 50 not in values

    page.apply_column_filter("Pensum", {"mode": "percent", "value": 70})
    assert _ids(page) == {"teil"}
    # 90 % umfasst kein Pensum der Tabelle (60-80 und 100).
    page.apply_column_filter("Pensum", {"mode": "percent", "value": 90})
    assert _ids(page) == set()
    page.apply_column_filter("Pensum", {"mode": "percent", "value": 100})
    assert _ids(page) == {"voll"}


def test_readiness_filters_by_check_mark(app, tmp_path) -> None:
    jobs = [
        _job("reif", description="Abgeschlossene kaufmännische Ausbildung"),
        _job("offen", description="Gärtnerei", title="Gärtner"),
    ]
    profile = {
        "werdegang": "Kaufmännische Ausbildung EFZ, Zoll",
        "ausbildung": "Kauffrau EFZ",
        "ausweise": "",
        "sprachen_liste": [],
    }
    page = _page(tmp_path, jobs, _Settings(profile=profile))

    page.apply_column_filter("Reife", {"mode": "with"})
    assert _ids(page) == {"reif"}
    page.apply_column_filter("Reife", {"mode": "without"})
    assert _ids(page) == {"offen"}


def test_briefvorlage_filters_general_letters(app, tmp_path) -> None:
    jobs = [
        _job("zoll", title="Zoll Disposition", company="Zoll AG"),
        _job("allgemein", title="Gärtnerei Blumen", company="Grün AG"),
    ]
    page = _page(tmp_path, jobs)

    page.apply_column_filter("Briefvorlage", {"mode": "general"})
    assert _ids(page) == {"allgemein"}
    page.apply_column_filter("Briefvorlage", {"mode": "other"})
    assert _ids(page) == {"zoll"}


def test_source_filter_uses_the_table_information(app, tmp_path) -> None:
    jobs = [
        _job("ostjob", source="ostjob"),
        _job("scout", source="jobscout24"),
    ]
    page = _page(tmp_path, jobs)

    page.apply_column_filter("Quelle", {"mode": "source", "value": "JobScout24"})
    assert _ids(page) == {"scout"}
    page.apply_column_filter("Quelle", {"mode": "source", "value": "ostjob.ch"})
    assert _ids(page) == {"ostjob"}


def test_clear_filters_removes_all_column_filters(app, tmp_path) -> None:
    jobs = [
        _job("mit", city="St. Gallen", has_form=True),
        _job("ohne"),
    ]
    page = _page(tmp_path, jobs)
    page.apply_column_filter("Ort", {"mode": "with"})
    page.apply_column_filter("F", {"mode": "with"})
    assert _ids(page) == {"mit"}

    page.clear_filters()
    assert page._column_filters == {}
    assert _ids(page) == {"mit", "ohne"}
    assert page.table.horizontalHeader()._active == set()


def test_right_click_offers_completing_all_addresses(app, tmp_path) -> None:
    page = _page(tmp_path, [_job("a")])
    calls: list[str] = []
    page.window.run_full_search = lambda: calls.append("voll")
    page.window.complete_all_addresses = lambda: calls.append("adressen")

    menu = page._address_menu()
    actions = menu.actions()

    assert [action.text() for action in actions] == [
        "Alle Stellen suchen und Adressen prüfen",
        "Alle Adressen prüfen",
    ]
    actions[0].trigger()
    actions[1].trigger()
    assert calls == ["voll", "adressen"]


def test_right_click_on_the_search_button_requests_its_menu(app) -> None:
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QContextMenuEvent

    from autoapplication.ui.jobs import SearchButton

    button = SearchButton("Jetzt Stellen neu suchen")
    positions: list[QPoint] = []
    button.context_menu_requested.connect(positions.append)
    event = QContextMenuEvent(
        QContextMenuEvent.Reason.Mouse, QPoint(3, 4), QPoint(30, 40)
    )
    QApplication.sendEvent(button, event)

    assert positions, "Rechtsklick muss das Menü anfordern"
    assert (positions[0].x(), positions[0].y()) == (30, 40)


def test_address_column_uses_green_red_orange_verdict(app, tmp_path) -> None:
    from autoapplication.core.addresses import address_key

    jobs = []
    for name, status in (
        ("gruen", "verified"),
        ("rot", "wrong"),
        ("orange", "unsure"),
    ):
        street = f"{name.title()}weg 1"
        job = _job(
            name,
            street=street,
            zip="9436",
            city="Balgach",
            raw=json.dumps(
                {
                    "address_check": {
                        "key": address_key(street, "9436", "Balgach"),
                        "status": status,
                        "reason": f"Befund {name}",
                    }
                }
            ),
        )
        jobs.append(job)
    page = _page(tmp_path, jobs)

    expected = {
        "gruen": tone("good"),
        "rot": tone("bad"),
        "orange": tone("warn"),
    }
    for name, colour in expected.items():
        row = next(i for i, item in enumerate(page._rows) if item["id"] == name)
        cell = page.table.item(row, COLUMNS.index("Adresse"))
        assert cell is not None
        assert cell.foreground().color().name() == colour
        assert f"Befund {name}" in cell.toolTip()
        # PLZ und Ort tragen dieselbe Ampel.
        assert (
            page.table.item(row, COLUMNS.index("Ort")).foreground().color().name()
            == colour
        )


def test_salary_column_shows_g_with_the_sentence(app, tmp_path) -> None:
    jobs = [
        _job(
            "mit",
            description=(
                "Deine Aufgaben: Du leitest das Team. Bitte nennen Sie uns Ihre "
                "Gehaltsvorstellung."
            ),
        ),
        _job("ohne", description="Disposition und Zoll."),
    ]
    page = _page(tmp_path, jobs)
    column = COLUMNS.index("G")

    marked = page.table.item(0, column)
    assert marked is not None and marked.text() == "G"
    assert "Gehaltsvorstellung" in marked.toolTip()
    unmarked = page.table.item(1, column)
    assert unmarked is not None and unmarked.text() == ""
    assert unmarked.toolTip() == ""


def test_salary_column_filters_with_and_without(app, tmp_path) -> None:
    jobs = [
        _job("mit", description="Bitte nennen Sie uns Ihre Lohnvorstellung."),
        _job("ohne", description="Disposition und Zoll."),
    ]
    page = _page(tmp_path, jobs)

    page.apply_column_filter("G", {"mode": "with"})
    assert page.table.rowCount() == 1

    page.apply_column_filter("G", {"mode": "without"})
    assert page.table.rowCount() == 1

    page.apply_column_filter("G", None)
    assert page.table.rowCount() == 2


def test_contact_columns_follow_email_and_use_contact_address(app, tmp_path) -> None:
    assert COLUMNS.index("Adresse Kontakt") == COLUMNS.index("E-Mail") + 1
    assert COLUMNS.index("PLZ Kontakt") == COLUMNS.index("Adresse Kontakt") + 1
    assert COLUMNS.index("Ort Kontakt") == COLUMNS.index("PLZ Kontakt") + 1
    jobs = [
        _job(
            "anders",
            street="Schwalbenweg 2",
            zip="9436",
            city="Balgach",
            contact_street="Bahnhofstrasse 1",
            contact_zip="9000",
            contact_city="St. Gallen",
        ),
        _job(
            "gleich",
            street="Schwalbenweg 2",
            zip="9436",
            city="Balgach",
        ),
    ]
    page = _page(tmp_path, jobs)
    row = next(i for i, item in enumerate(page._rows) if item["id"] == "anders")
    assert page.table.item(row, COLUMNS.index("Adresse Kontakt")).text() == "Bahnhofstrasse 1"
    assert page.table.item(row, COLUMNS.index("PLZ Kontakt")).text() == "9000"
    assert page.table.item(row, COLUMNS.index("Ort Kontakt")).text() == "St. Gallen"
    # Ohne eigene Kontaktadresse gilt die Arbeitsadresse.
    row = next(i for i, item in enumerate(page._rows) if item["id"] == "gleich")
    assert page.table.item(row, COLUMNS.index("Adresse Kontakt")).text() == "Schwalbenweg 2"
    assert page.table.item(row, COLUMNS.index("PLZ Kontakt")).text() == "9436"
    assert page.table.item(row, COLUMNS.index("Ort Kontakt")).text() == "Balgach"

    page.apply_column_filter("Ort Kontakt", {"mode": "with"})
    assert _ids(page) == {"anders", "gleich"}
    page.apply_column_filter("Ort Kontakt", {"mode": "without"})
    assert _ids(page) == set()
    page.apply_column_filter("Ort Kontakt", None)


def test_contact_address_columns_use_own_verdict_color(app, tmp_path) -> None:
    from autoapplication.core.addresses import address_key

    work_key = address_key("Schwalbenweg 2", "9436", "Balgach")
    contact_key = address_key("Bahnhofstrasse 1", "9000", "St. Gallen")
    job = _job(
        "kontakt",
        street="Schwalbenweg 2",
        zip="9436",
        city="Balgach",
        contact_street="Bahnhofstrasse 1",
        contact_zip="9000",
        contact_city="St. Gallen",
        raw=json.dumps(
            {
                "address_check": {
                    "key": work_key,
                    "status": "verified",
                    "reason": "Arbeit grün",
                },
                "contact_address_check": {
                    "key": contact_key,
                    "status": "wrong",
                    "reason": "Kontakt rot",
                },
            }
        ),
    )
    page = _page(tmp_path, [job])
    assert page.table.item(0, COLUMNS.index("Adresse")).foreground().color().name() == tone("good")
    cell = page.table.item(0, COLUMNS.index("Adresse Kontakt"))
    assert cell is not None
    assert cell.foreground().color().name() == tone("bad")
    assert "Kontakt rot" in cell.toolTip()
    assert (
        page.table.item(0, COLUMNS.index("Ort Kontakt")).foreground().color().name()
        == tone("bad")
    )


def test_address_columns_have_soft_backgrounds(app, tmp_path) -> None:
    from autoapplication.ui.theme import address_backgrounds

    page = _page(
        tmp_path,
        [
            _job(
                "a",
                street="Schwalbenweg 2",
                zip="9436",
                city="Balgach",
                contact_street="Bahnhofstrasse 1",
                contact_zip="9000",
                contact_city="St. Gallen",
            )
        ],
    )
    for header in ("Adresse", "PLZ", "Ort"):
        cell = page.table.item(0, COLUMNS.index(header))
        assert cell is not None
        assert cell.background().color().name() == address_backgrounds()["work"]
    for header in ("Adresse Kontakt", "PLZ Kontakt", "Ort Kontakt"):
        cell = page.table.item(0, COLUMNS.index(header))
        assert cell is not None
        assert cell.background().color().name() == address_backgrounds()["contact"]
    # Andere Spalten behalten den normalen Hintergrund.
    cell = page.table.item(0, COLUMNS.index("Titel"))
    assert cell is not None
    assert cell.background().style() == Qt.BrushStyle.NoBrush


def test_zip_place_and_canton_have_their_own_columns(app, tmp_path) -> None:
    # Drei Spalten: PLZ, Ort und Kanton; das Kürzel kommt aus der PLZ.
    assert COLUMNS.index("Kanton") == COLUMNS.index("Ort") + 1
    page = _page(tmp_path, [_job("a", city="St. Gallen", zip="9000")])
    place = page.table.item(0, COLUMNS.index("Ort"))
    canton = page.table.item(0, COLUMNS.index("Kanton"))
    assert place is not None and place.text() == "St. Gallen"
    assert canton is not None and canton.text() == "SG"
    # Ein ausgeschriebener Kanton erscheint als Kürzel.
    page = _page(tmp_path, [_job("b", city="Balgach", canton="St. Gallen")])
    canton = page.table.item(0, COLUMNS.index("Kanton"))
    assert canton is not None and canton.text() == "SG"
    # Ohne PLZ und ohne Angabe bleibt die Spalte leer.
    page = _page(tmp_path, [_job("c", city="Balgach")])
    canton = page.table.item(0, COLUMNS.index("Kanton"))
    assert canton is not None and canton.text() == ""


def test_slash_jumps_into_the_search_field(app, tmp_path) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    page = _page(tmp_path, [_job("a")])
    page.show()
    page.activateWindow()
    page.table.setFocus()

    QTest.keyClick(page.table, Qt.Key.Key_Slash)

    assert page.focusWidget() is page.search
    # Der Schrägstrich landet nicht im Suchtext.
    assert page.search.text() == ""
    page.hide()


def test_slash_typed_in_the_search_field_stays_text(app, tmp_path) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    page = _page(tmp_path, [_job("a")])
    page.show()
    page.activateWindow()
    page.search.setFocus()

    QTest.keyClick(page.search, Qt.Key.Key_Slash)

    assert page.search.text() == "/"
    page.hide()


def test_the_salary_column_follows_the_sentence_in_the_ad(app, tmp_path) -> None:
    from autoapplication.ui.jobs import _salary_asked

    # Nur der Satz in der Anzeige zählt; die KI wird nicht gefragt.
    assert not _salary_asked({"description": "Bitte Angaben machen."})
    assert not _salary_asked({"description": "Wir bieten einen fairen Lohn."})
    # Der KI-Befund entscheidet, wenn er da ist.
    assert _salary_asked({"description": "Disposition.", "salary_ask": "ja"})
    assert not _salary_asked(
        {"description": "Das Gehalt nennen wir im Gespräch.", "salary_ask": "nein"}
    )
    # Ein falscher Befund versteckt ein klares Verlangen nicht.
    assert _salary_asked(
        {"description": "Bitte mit Gehaltsvorstellung.", "salary_ask": "nein"}
    )
    assert _salary_asked(
        {
            "description": "Bitte Referenz «Mitarbeiter/in Einkauf» im Betreff "
            "und deine Gehaltsvorstellung angeben.",
            "salary_ask": "nein",
        }
    )
    # Die Wortprüfung entscheidet.
    assert _salary_asked({"description": "Bitte mit Gehaltsvorstellung."})
    assert not _salary_asked({"description": "Aufgaben im Lager."})
    # Auch die neuen Schreibweisen zählen, ohne neue Stellensuche.
    assert _salary_asked({"description": "Gehaltswünsche bitte angeben."})
    assert _salary_asked({"description": "Gehaltswuensche bitte angeben."})
    assert _salary_asked({"description": "Lohnwünsche erwünscht."})

    # Die Zelle folgt derselben Regel.
    page = _page(
        tmp_path, [_job("a", description="Bitte mit Gehaltsvorstellung.")]
    )
    cell = page.table.item(0, COLUMNS.index("G"))
    assert cell is not None and cell.text() == "G"
    page = _page(tmp_path, [_job("b", description="Aufgaben im Lager.")])
    cell = page.table.item(0, COLUMNS.index("G"))
    assert cell is not None and cell.text() == ""
