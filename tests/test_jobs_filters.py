from __future__ import annotations

import urllib.parse
from pathlib import Path

import pytest

try:  # Qt braucht je nach Rechner zusätzliche Systembibliotheken
    from PySide6.QtCore import QItemSelectionModel
    from PySide6.QtWidgets import QApplication

    from autoapplication.core.dev_prompts import ADDRESS_PROMPT, SALARY_PROMPT
    from autoapplication.ui.jobs import (
        COLUMNS,
        FILTER_DELAY_MS,
        MIN_FILTER_CHARS,
        STATUS_LABELS,
        JobsPage,
        _sort_value,
        passende_jobs,
        route_url,
        source_label,
    )
except ImportError as exc:  # pragma: no cover - nur ohne Qt-Laufzeit
    pytest.skip(f"Qt nicht lauffähig: {exc}", allow_module_level=True)


STAMP = "2026-12-04T08:00:00+00:00"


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

    def job_ids_with_applications(self) -> set[str]:
        return set(getattr(self, "applications", set()))

    def application_by_job(self, job_id):
        return None


class _Settings:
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
        return ["Zoll"]

    def skills(self):
        return []

    def languages(self):
        return []

    def profile(self):
        return {
            "werdegang": "",
            "ausbildung": "",
            "ausweise": "",
            "sprachen_liste": [],
        }

    def capabilities(self):
        return {}

    def core_interests(self):
        return ["Zoll"]

    def core_skills(self):
        return []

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
    def __init__(self, jobs: list[dict], templates: Path) -> None:
        self.settings = _Settings()
        self.store = _Store(jobs)
        self.pipeline = _Pipeline(templates)
        self.unignored: list[str] = []
        self.opened: list[str] = []
        self.osm_checks: list[str] = []

    def open_url(self, url: str) -> None:
        self.opened.append(url)

    def check_osm(self, job_id: str) -> None:
        self.osm_checks.append(job_id)

    def statusBar(self):
        return _Bar()

    def refresh_all(self):
        pass

    def reload_settings(self):
        pass

    def run_search(self):
        pass

    def unignore_jobs(self, job_ids):
        self.unignored.extend(job_ids)


def _job(name: str, status: str, text: str = "Zoll Disposition") -> dict:
    return {
        "id": name,
        "status": status,
        "title": text,
        "company": "Firma",
        "description": text,
        "score": 3,
        "published": "2026-12-01",
        "first_seen": STAMP,
    }


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_ignored_and_applied_jobs_are_not_counted_as_passend(app) -> None:
    jobs = [
        _job("offen", "passend"),
        _job("neu", "neu"),
        _job("ignoriert", "ignoriert"),
        _job("beworben", "beworben"),
        _job("ohne_treffer", "ohne_passung", text="Buchhaltung"),
    ]
    settings = _Settings()
    namen = [job["id"] for job in passende_jobs(jobs, settings)]
    assert namen == ["offen", "neu"]


def test_passend_count_matches_the_list(app, tmp_path) -> None:
    # Die Kachel der Übersicht zählt mit derselben Regel wie der Filter; beide
    # Zahlen müssen übereinstimmen, egal welchen Status die Zeile gespeichert hat.
    jobs = [
        _job("offen", "passend"),
        _job("neu", "neu"),
        _job("ohne_passung", "ohne_passung"),
        _job("ignoriert", "ignoriert"),
        _job("beworben", "beworben"),
        _job("ohne_treffer", "ohne_passung", text="Buchhaltung"),
    ]
    window = _Window(jobs, tmp_path / "vorlagen.json")
    page = JobsPage(window)
    page.status.setCurrentIndex(page.status.findData("passend"))
    page.refresh()
    assert len(page._rows) == len(passende_jobs(jobs, window.settings)) == 3


def test_applied_job_leaves_new_and_passend(app, tmp_path) -> None:
    jobs = [_job("passend", "passend"), _job("neu", "neu")]
    window = _Window(jobs, tmp_path / "vorlagen.json")
    page = JobsPage(window)

    # Nach der Bewerbung trägt die Stelle den Status «beworben».
    window.store.jobs[0]["status"] = "beworben"
    page.status.setCurrentIndex(page.status.findData("passend"))
    page.refresh()
    assert [row["id"] for row in page._rows] == ["neu"]

    page.status.setCurrentIndex(page.status.findData("neu"))
    page.refresh()
    assert [row["id"] for row in page._rows] == ["neu"]

    page.status.setCurrentIndex(page.status.findData("alle"))
    page.refresh()
    assert {row["id"] for row in page._rows} == {"passend", "neu"}


def test_classified_new_job_shows_in_new_and_in_its_category(app, tmp_path) -> None:
    jobs = [
        # «passend» abgelegt, obwohl die Stichworte des Profils nicht greifen.
        _job("passend", "passend", text="Buchhaltung und Lohn"),
        # Ohne Passung - und die Trefferquote läge über der Schwelle.
        _job("ohne", "ohne_passung", text="Zoll Disposition"),
    ]
    window = _Window(jobs, tmp_path / "vorlagen.json")
    page = JobsPage(window)

    page.status.setCurrentIndex(page.status.findData("neu"))
    page.refresh()
    assert {row["id"] for row in page._rows} == {"passend", "ohne"}

    # Die als passend abgelegte Stelle steht auch in «Passend» ...
    page.status.setCurrentIndex(page.status.findData("passend"))
    page.refresh()
    assert "passend" in {row["id"] for row in page._rows}

    # ... die ohne Passung auch in «Nicht passend».
    page.status.setCurrentIndex(page.status.findData("nicht_passend"))
    page.refresh()
    assert "ohne" in {row["id"] for row in page._rows}


def test_new_list_shows_the_open_jobs_of_the_last_run(app, tmp_path) -> None:
    jobs = [
        _job("offen", "neu"),
        _job("beworben", "beworben"),
        _job("ignoriert", "ignoriert"),
        _job("archiviert", "archiviert"),
        _job("ohne_passung", "ohne_passung"),
    ]
    window = _Window(jobs, tmp_path / "vorlagen.json")
    page = JobsPage(window)
    page.status.setCurrentIndex(page.status.findData("neu"))
    page.refresh()
    # Offene Funde bleiben, bearbeitete Stellen stehen nur noch unter «Alle»
    # und in ihrer eigenen Ansicht.
    assert {row["id"] for row in page._rows} == {"offen", "ohne_passung"}


def test_ohne_passung_is_labelled_nicht_passend(app, tmp_path) -> None:
    # Eine Stelle ist nur noch passend oder nicht passend; der gespeicherte
    # Status heisst darum ueberall «Nicht passend».
    assert STATUS_LABELS["ohne_passung"] == "Nicht passend"
    window = _Window([_job("ohne", "ohne_passung")], tmp_path / "vorlagen.json")
    page = JobsPage(window)
    page.refresh()
    labels = [page.status.itemText(i) for i in range(page.status.count())]
    assert not [text for text in labels if text.startswith("Ohne Passung")]
    assert [text for text in labels if text.startswith("Nicht passend")]
    # Der Tooltip der Briefvorlage nennt nur die Stichworte, den Status nicht.
    cell = page.table.item(0, COLUMNS.index("Briefvorlage"))
    assert cell is not None and cell.toolTip().startswith("Stichworte: ")
    assert "Status:" not in cell.toolTip()
    interest_cell = page.table.item(0, COLUMNS.index("Interessen"))
    assert interest_cell is not None
    assert interest_cell.toolTip() == "Interessen in der Anzeige: Zoll"
    assert "Vorlage" not in interest_cell.toolTip()
    fit_cell = page.table.item(0, COLUMNS.index("Treffer"))
    assert fit_cell is not None
    assert "Interessen: 1 von 1 (Stichworte)" in fit_cell.toolTip()
    assert "Fähigkeiten: 0 von 0 (Stichworte)" in fit_cell.toolTip()


def test_clicking_the_tile_clears_the_hide_box(app, tmp_path) -> None:
    window = _Window([_job("offen", "passend")], tmp_path / "vorlagen.json")
    page = JobsPage(window)
    page.hide_brokers.setChecked(True)
    page.status.setCurrentIndex(page.status.findData("neu"))
    page.show_passend_jobs()
    assert page.status.currentData() == "passend"
    assert not page.hide_brokers.isChecked()
    assert [row["id"] for row in page._rows] == ["offen"]


def _select(page, job_id: str) -> None:
    row = next(i for i, item in enumerate(page._rows) if item["id"] == job_id)
    page.table.setCurrentCell(row, COLUMNS.index("Titel"))


def test_ignored_job_offers_nicht_mehr_ignorieren(app, tmp_path) -> None:
    jobs = [_job("ignoriert", "ignoriert"), _job("offen", "passend")]
    window = _Window(jobs, tmp_path / "vorlagen.json")
    page = JobsPage(window)
    page.status.setCurrentIndex(page.status.findData("alle"))
    page.refresh()

    _select(page, "ignoriert")
    assert page.ignore_button.text() == "Nicht mehr ignorieren"
    assert page.ignore_button.isEnabled()
    page.ignore_button.click()
    assert window.unignored == ["ignoriert"]

    _select(page, "offen")
    assert page.ignore_button.text() == "Ignorieren"
    assert page.ignore_button.isEnabled()


def test_context_menu_offers_undo_only_for_ignored_jobs(app, tmp_path) -> None:
    jobs = [_job("ignoriert", "ignoriert"), _job("offen", "passend")]
    window = _Window(jobs, tmp_path / "vorlagen.json")
    page = JobsPage(window)

    menu, actions = page.context_menu(jobs[0])
    assert "Nicht mehr ignorieren" in [action.text() for action in menu.actions()]
    page.unignore([jobs[0]])
    assert window.unignored == ["ignoriert"]

    # Bei einer offenen Stelle heisst der Punkt «Ignorieren».
    menu, actions = page.context_menu(jobs[1])
    assert actions["ignore"].text() == "Ignorieren"
    assert "Nicht mehr ignorieren" not in [
        action.text() for action in menu.actions()
    ]


def test_context_menu_starts_with_the_bold_open_action(app, tmp_path) -> None:
    job = _job("ort", "passend")
    job["url"] = "https://example.test/stelle"
    page = JobsPage(_Window([job], tmp_path / "vorlagen.json"))

    menu, actions = page.context_menu(job)
    texts = [action.text() for action in menu.actions() if action.text()]

    assert texts[:2] == ["Stelle öffnen", "E-Mail vorbereiten"]
    assert "Als Jobvermittler eintragen" in texts
    assert texts.index("Als Jobvermittler eintragen") > texts.index("Gehalt …")
    assert texts.index("Ignorieren") > texts.index("Als Jobvermittler eintragen")
    assert actions["open"].font().bold()
    assert actions["open"].isEnabled()
    assert actions["broker"].isEnabled()


# --------------------------------------------------------------------------
# Quelle, Filter-Pause und neue Jobvermittler

def test_source_column_names_the_portal(app, tmp_path) -> None:
    jobs = [_job("ostjob", "passend"), _job("jsc", "passend")]
    jobs[0]["source"] = "ostjob"
    jobs[1]["source"] = "jobscout24"
    page = JobsPage(_Window(jobs, tmp_path / "vorlagen.json"))
    page.status.setCurrentIndex(page.status.findData(""))
    page.refresh()

    column = COLUMNS.index("Quelle")
    shown = {
        page.table.item(row, column).text()
        for row in range(page.table.rowCount())
    }
    assert shown == {"ostjob.ch", "JobScout24"}
    # Sortierwert folgt dem sichtbaren Text.
    item = (jobs[1], [], [], None)
    assert _sort_value(item, column, {}) == "jobscout24"
    assert source_label({"source": ""}) == ""
    assert source_label({"source": "jobscout24"}) == "JobScout24"


def test_search_waits_for_three_characters(app, tmp_path) -> None:
    page = JobsPage(_Window([_job("a", "passend")], tmp_path / "vorlagen.json"))
    page.status.setCurrentIndex(page.status.findData(""))
    page.refresh()
    assert MIN_FILTER_CHARS == 3
    assert FILTER_DELAY_MS == 500

    page.search.setText("e")
    # Unter drei Zeichen wird weder gefiltert noch eine Abfrage gestartet.
    assert page._filter_text == ""
    assert not page._filter_timer.isActive()
    page.search.setText("es")
    assert page._filter_text == ""
    assert not page._filter_timer.isActive()

    page.search.setText("esc")
    assert page._filter_timer.isActive()
    page._apply_filter()
    assert page._filter_text == "esc"


def test_search_clears_when_text_gets_short_again(app, tmp_path) -> None:
    window = _Window(
        [_job("a", "passend", text="Escatec Zoll")], tmp_path / "vorlagen.json"
    )
    page = JobsPage(window)
    page.status.setCurrentIndex(page.status.findData(""))
    page.search.setText("escatec")
    page._apply_filter()
    assert page._filter_text == "escatec"
    page.search.setText("es")
    assert page._filter_text == ""


class _RecordingSettings(_Settings):
    def __init__(self) -> None:
        self.values: dict[str, object] = {}

    def job_brokers(self) -> list[str]:
        return list(self.values.get("search.job_brokers", []) or [])

    def set(self, key, value) -> None:
        self.values[key] = value


def test_offer_new_brokers_adds_only_chosen_unknown(app, tmp_path, monkeypatch) -> None:
    from PySide6.QtWidgets import QDialog

    from autoapplication.ui import jobs as jobs_module

    window = _Window([_job("a", "passend")], tmp_path / "vorlagen.json")
    window.settings = _RecordingSettings()
    window.settings.values["search.job_brokers"] = ["Adecco AG"]
    offered: list[list[str]] = []

    class FakeDialog:
        def __init__(self, parent, candidates) -> None:
            offered.append(list(candidates))

        def exec(self):
            return QDialog.DialogCode.Accepted

        def selected(self):
            return ["Randstad AG"]

    monkeypatch.setattr(jobs_module, "BrokerCandidatesDialog", FakeDialog)
    page = JobsPage(window)
    added = page.offer_new_brokers(["Adecco AG", "Randstad AG", "randstad ag"])

    assert added == 1
    # Nur der unbekannte Vermittler wird angeboten, doppelt Geschriebenes nicht.
    assert offered == [["Randstad AG"]]
    assert window.settings.values["search.job_brokers"] == ["Adecco AG", "Randstad AG"]


def test_offer_new_brokers_without_candidates_shows_nothing(app, tmp_path) -> None:
    page = JobsPage(_Window([_job("a", "passend")], tmp_path / "vorlagen.json"))
    assert page.offer_new_brokers([]) == 0
    assert page.offer_new_brokers(None) == 0


def test_broker_heuristic_recognises_agencies() -> None:
    from autoapplication.core.brokers import broker_candidates, looks_like_broker

    assert looks_like_broker("Randstad AG")
    assert looks_like_broker("Bühler Personal AG")
    assert looks_like_broker("Personalverleih Sonnenschein")
    assert looks_like_broker("Jobvermittlung Zürich")
    assert not looks_like_broker("Hexagon Manufacturing Intelligence")
    assert not looks_like_broker("Personalrestaurant Krone")
    assert not looks_like_broker("")

    found = broker_candidates(
        ["Randstad AG", "Hexagon", "randstad ag", "Adecco", "ManpowerGroup"],
        known=["Adecco"],
    )
    assert found == ["Randstad AG", "ManpowerGroup"]


def test_route_url_uses_home_and_job_address() -> None:
    profile = {"strasse": "Bahnhofstrasse 1", "plz": "9436", "wohnort": "Balgach"}
    job = {"street": "Marktgasse 12", "zip": "9000", "city": "St. Gallen"}
    url = route_url(profile, job)
    assert url.startswith("https://www.google.com/maps/dir/?api=1&")
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    assert query["origin"] == ["Bahnhofstrasse 1, 9436 Balgach"]
    assert query["destination"] == ["Marktgasse 12, 9000 St. Gallen"]
    assert query["travelmode"] == ["driving"]


def test_route_url_needs_the_address_of_the_job() -> None:
    assert route_url({"strasse": "Bahnhofstrasse 1"}, {"city": ""}) == ""


def test_context_menu_offers_manual_address_and_saves_it(app, tmp_path, monkeypatch) -> None:
    from PySide6.QtWidgets import QDialog

    from autoapplication.ui import jobs as jobs_module

    job = _job("adresse", "passend")
    job.update(
        {
            "id": "ostjob:adresse",
            "street": "Murgtalstrasse 61",
            "zip": "9542",
            "city": "Münchwilen",
        }
    )
    window = _Window([job], tmp_path / "vorlagen.json")
    saved: list[tuple[str, dict]] = []
    window.save_manual_address = lambda job_id, values: saved.append(
        (job_id, dict(values))
    )
    page = JobsPage(window)

    menu, actions = page.context_menu(job)
    texts = [action.text() for action in menu.actions()]
    assert "Adresse manuell pflegen …" in texts
    assert "nicht mehr aus dem Internet" in actions["address"].toolTip()

    seen: dict = {}

    class FakeDialog:
        def __init__(self, parent, **kwargs) -> None:
            seen.update(kwargs)

        def exec(self):
            return QDialog.DialogCode.Accepted

        def values(self):
            return {
                "street": "Neue Strasse 9",
                "zip_code": "9542",
                "city": "Münchwilen",
                "contact_street": "Neue Strasse 9",
                "contact_zip": "9542",
                "contact_city": "Münchwilen",
            }

    monkeypatch.setattr(jobs_module, "AddressDialog", FakeDialog)
    page._run_context_action(job, actions["address"], actions)

    assert seen["street"] == "Murgtalstrasse 61"
    assert saved == [
        (
            "ostjob:adresse",
            {
                "street": "Neue Strasse 9",
                "zip_code": "9542",
                "city": "Münchwilen",
                "contact_street": "Neue Strasse 9",
                "contact_zip": "9542",
                "contact_city": "Münchwilen",
            },
        )
    ]


def test_context_menu_opens_the_route(app, tmp_path) -> None:
    job = _job("ort", "passend")
    job.update({"street": "Marktgasse 12", "zip": "9000", "city": "St. Gallen"})
    window = _Window([job], tmp_path / "vorlagen.json")
    page = JobsPage(window)

    menu, actions = page.context_menu(job)
    route = actions["route"]

    assert "Route anzeigen …" in [action.text() for action in menu.actions()]
    assert route.isEnabled()
    page.show_route(job)
    assert window.opened
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(window.opened[0]).query)
    assert query["destination"] == ["Marktgasse 12, 9000 St. Gallen"]


def test_context_menu_without_a_job_address_has_no_route(app, tmp_path) -> None:
    job = _job("leer", "passend")
    page = JobsPage(_Window([job], tmp_path / "vorlagen.json"))

    _menu, actions = page.context_menu(job)

    assert not actions["route"].isEnabled()


def test_context_menu_offers_the_osm_cross_check_only_on_click(app, tmp_path) -> None:
    job = _job("osm", "passend")
    job.update(
        {
            "id": "ostjob:osm",
            "street": "Schwalbenweg 2",
            "zip": "9436",
            "city": "Balgach",
        }
    )
    window = _Window([job], tmp_path / "vorlagen.json")
    page = JobsPage(window)
    page.status.setCurrentIndex(page.status.findData(""))
    page.refresh()

    menu, actions = page.context_menu(job)
    texts = [action.text() for action in menu.actions() if action.text()]
    assert "OSM-Gegenprobe" in texts
    assert "mindestens 1 Sekunde" in actions["osm"].toolTip()
    assert "kein Fehler" in actions["osm"].toolTip()
    # Nur das Anzeigen der Liste fragt OSM nicht ab.
    assert window.osm_checks == []

    # Klick auf den Menuepunkt startet die Gegenprobe fuer diese Stelle.
    page._run_context_action(job, actions["osm"], actions)
    assert window.osm_checks == ["ostjob:osm"]


def test_salary_column_uses_the_education_of_the_profile(app, tmp_path) -> None:
    job = _job("einkauf", "passend", text="Mitarbeiter/in Einkauf")
    job.update(
        {
            "description": (
                "Abgeschlossene kaufmännische Ausbildung oder vergleichbare "
                "Zusatz-Ausbildung im Bereich Industrie-/Bergbahnbranche."
            ),
            "zip": "9436",
        }
    )
    window = _Window([job], tmp_path / "vorlagen.json")
    window.settings = _Settings()
    profile = {
        "ausbildung": "Speditionskaufmann EFZ",
        "geschlecht": "m",
    }
    window.settings.profile = lambda: dict(profile)
    page = JobsPage(window)
    page.status.setCurrentIndex(page.status.findData(""))
    page.refresh()

    cell = page.table.item(0, COLUMNS.index("Lohn"))

    # Der Betrag folgt dem Profil (EFZ, Mann, Ostschweiz) und nicht nur der
    # Berufsgruppe der Stelle. Ohne Wert für die Rundung bleibt er ungerundet.
    assert cell is not None and cell.text() == "CHF 83'681"
    assert "Ihrem Profil" in cell.toolTip()

    # Mit einem Wert in den Einstellungen gilt genau dieser Schritt.
    profile["gehalt_rundung"] = "5000"
    page.refresh()
    cell = page.table.item(0, COLUMNS.index("Lohn"))
    assert cell is not None and cell.text() == "CHF 85'000"


def test_context_menu_offers_the_salary_calculation(app, tmp_path) -> None:
    job = _job("gehalt", "passend")
    job.update({"description": "Bitte mit Gehaltsvorstellung.", "zip": "9000"})
    window = _Window([job], tmp_path / "vorlagen.json")
    page = JobsPage(window)

    menu, actions = page.context_menu(job)
    salary = actions["salary"]

    texts = [action.text() for action in menu.actions()]
    # «Gehalt …» steht im Menue und ist wählbar.
    assert "Gehalt …" in texts
    assert salary.isEnabled()
    # Der Mauszeiger nennt, was das Fenster zeigt.
    assert "Medianlohn" in salary.toolTip()


def test_the_salary_window_opens_for_every_job(app, tmp_path, monkeypatch) -> None:
    from autoapplication.ui import jobs as jobs_module

    seen: dict = {}

    class _Dialog:
        def __init__(self, parent, heading, options, details, note="") -> None:
            seen["heading"] = heading
            seen["options"] = options
            seen["details"] = details
            seen["note"] = note

        def exec(self) -> None:
            seen["shown"] = True

    monkeypatch.setattr(jobs_module, "SalaryDialog", _Dialog)
    job = _job("ohne", "passend")
    job.update({"title": "Techniker", "company": "Muster AG", "description": "Nur Aufgaben."})
    page = JobsPage(_Window([job], tmp_path / "vorlagen.json"))

    # Auch ohne Gehaltsfrage rechnet das Fenster die Aufstellung.
    page.show_salary(job)

    assert seen["shown"]
    # Die Anzeige nennt keine Ausbildung: eine Karte.
    assert [option["label"] for option in seen["options"]] == ["Mit Ihrer Ausbildung"]
    rows = [label for label, _value in seen["options"][0]["rows"]]
    # Die sechs Schritte stehen immer; ein Hinweis zur Aufrundung folgt.
    assert rows[:6] == [
        "Median im Monat",
        "Grundlage",
        "x 13 Monate",
        "Aufrundung",
        "Jahreslohn inkl. 13. Monatslohn",
        "Monatslohn (Jahreslohn : 13)",
    ]
    assert rows[6:] in ([], ["Hinweis zur Aufrundung"])
    assert [label for label, _value in seen["details"]] == [
        "Geschlecht",
        "Geburtsdatum",
        "Aufrundung",
        "Kanton der Stelle",
        "Pensum der Stelle",
        "Lohn der Stelle",
        "Berufsgruppe der Stelle",
        "Datengrundlage",
        "Quelle Berufsgruppe",
        "Quelle Ausbildung und Region",
        "Quelle Altersband",
        "Quelle Untergruppe",
    ]
    # Jede Tabelle nennt ihre Quelle und das Erhebungsjahr.
    for label, value in seen["details"]:
        if label.startswith("Quelle"):
            assert "2024" in value
    assert "Techniker" in seen["heading"]


def test_the_salary_window_shows_the_education_of_the_ad_too(app, tmp_path, monkeypatch) -> None:
    from autoapplication.ui import jobs as jobs_module

    seen: dict = {}

    class _Dialog:
        def __init__(self, parent, heading, options, details, note="") -> None:
            seen["options"] = options

        def exec(self) -> None:
            seen["shown"] = True

    monkeypatch.setattr(jobs_module, "SalaryDialog", _Dialog)
    job = _job("ausbildung", "passend")
    job.update(
        {
            "title": "Informatiker",
            "company": "Muster AG",
            "description": "Wir suchen eine Person mit Master-Abschluss.",
            "zip": "9000",
        }
    )
    page = JobsPage(_Window([job], tmp_path / "vorlagen.json"))
    page.window.settings.profile = lambda: {
        "ausbildung": "Speditionskaufmann EFZ",
        "geschlecht": "m",
        "geburtsdatum": "14.03.1980",
        "gehalt_rundung": "10000",
    }

    page.show_salary(job)

    # Ein Betrag: Der Median der Berufsgruppe liegt höher als der Median nach
    # Ausbildung. Darum gilt der tiefere, also das EFZ aus dem Profil.
    assert [option["label"] for option in seen["options"]] == [
        "Mit Ihrer Ausbildung"
    ]
    assert seen["options"][0]["amount"] == "CHF 90'000"
    # Kein Deckel: Die Stelle deckelt die Ausbildung nicht, sie liegt tiefer.
    # Der Master der Anzeige hebt den Betrag nicht.
    assert seen["options"][0]["capped"] is False
    assert seen["options"][0]["lowered"] is True


# --------------------------------------------------------------------------
# Mehrfachauswahl mit Ctrl-Klick und der Rechtsklick auf «AutoBewerbung»

class _ToggleSettings(_Settings):
    """Einstellungen, die das Schreiben mitschreiben."""

    def __init__(self, enabled: bool = True) -> None:
        self.values = {"automation.auto_prepare": enabled}

    def flag(self, key, default=False):
        return bool(self.values.get(key, default))

    def set(self, key, value):
        self.values[key] = value


def _multi_select(page, *rows: int) -> None:
    selection = page.table.selectionModel()
    for row in rows:
        selection.select(
            page.table.model().index(row, 0),
            QItemSelectionModel.SelectionFlag.Select
            | QItemSelectionModel.SelectionFlag.Rows,
        )


def test_ctrl_click_selection_marks_every_selected_company(app, tmp_path) -> None:
    jobs = [_job("a", "passend"), _job("b", "passend"), _job("c", "passend")]
    for job, company in zip(jobs, ("A AG", "B AG", "C AG")):
        job["company"] = company
    page = JobsPage(_Window(jobs, tmp_path / "vorlagen.json"))
    page.status.setCurrentIndex(page.status.findData(""))
    page.refresh()

    _multi_select(page, 0, 2)
    added: list[str] = []
    page._add_brokers = lambda names: added.extend(names)
    page.mark_broker()

    # Nur die zwei gewaehlten Zeilen, nicht die dritte.
    assert added == ["A AG", "C AG"]


def test_ctrl_click_selection_counts_as_checked(app, tmp_path) -> None:
    jobs = [_job("a", "passend"), _job("b", "ignoriert")]
    window = _Window(jobs, tmp_path / "vorlagen.json")
    page = JobsPage(window)
    page.status.setCurrentIndex(page.status.findData(""))
    page.refresh()

    _multi_select(page, 0, 1)
    assert [job["id"] for job in page._targets()] == ["a", "b"]
    assert page.broker_button.isEnabled()


def test_developer_options_are_hidden_until_the_logo_unlocks_them(
    app, tmp_path
) -> None:
    window = _Window([_job("a", "passend")], tmp_path / "vorlagen.json")
    page = JobsPage(window)
    page.status.setCurrentIndex(page.status.findData(""))
    page.refresh()
    page.table.setCurrentCell(0, 0)

    # Ohne Freischaltung steht im Menü nichts von den Entwickleroptionen.
    _menu, actions = page.context_menu(page._rows[0])
    assert "dev_address" not in actions
    assert "dev_salary" not in actions

    # Nach fünf Klicks auf das Logo meldet das Fenster die Optionen.
    window.developer_options = lambda: True
    _menu, actions = page.context_menu(page._rows[0])
    assert actions["dev_address"].text() == "Adressen prüfen"
    assert actions["dev_salary"].text() == "Gehalt prüfen"

    page.copy_dev_prompt("address")
    text = QApplication.clipboard().text()
    assert text.startswith(ADDRESS_PROMPT)
    assert "Stelle 1: Zoll Disposition" in text
    assert "Adresse: keine Angabe" in text

    page.copy_dev_prompt("salary")
    assert QApplication.clipboard().text().startswith(SALARY_PROMPT)


def test_auto_menu_switches_the_global_automation(app, tmp_path) -> None:
    window = _Window([], tmp_path / "vorlagen.json")
    window.settings = _ToggleSettings(enabled=True)
    page = JobsPage(window)

    action = page.auto_menu().actions()[0]
    assert action.text() == "AutoBewerbung global ausschalten"
    assert action.isCheckable() and action.isChecked()

    page.set_auto_prepare(False)
    assert window.settings.values["automation.auto_prepare"] is False
    action = page.auto_menu().actions()[0]
    assert action.text() == "AutoBewerbung global einschalten"
    assert not action.isChecked()


def test_large_list_shows_first_part_and_loads_the_rest(app, tmp_path) -> None:
    import autoapplication.ui.jobs as jobs_module

    jobs = [_job(f"j{i}", "passend") for i in range(60)]
    page = JobsPage(_Window(jobs, tmp_path / "vorlagen.json"))
    page.status.setCurrentIndex(page.status.findData(""))
    page.refresh()
    from PySide6.QtTest import QTest

    assert len(page._rows) == jobs_module.LOAD_FIRST_BATCH
    assert "von 60" in page.hint.text()
    for _ in range(100):
        QTest.qWait(10)
        if len(page._rows) == 60:
            break
    assert len(page._rows) == 60
    assert page.hint.text() == "60 Stellen"


def test_metrics_are_cached_until_the_job_or_settings_change(
    app, tmp_path, monkeypatch
) -> None:
    import autoapplication.ui.jobs as jobs_module

    calls: list[str] = []
    original = jobs_module.check_readiness

    def counted(job, *args, **kwargs):
        calls.append(str(job.get("id")))
        return original(job, *args, **kwargs)

    monkeypatch.setattr(jobs_module, "check_readiness", counted)
    jobs = [_job("a", "passend"), _job("b", "passend")]
    window = _Window(jobs, tmp_path / "vorlagen.json")
    page = JobsPage(window)
    page.status.setCurrentIndex(page.status.findData(""))
    page.refresh()
    assert calls.count("a") == 1 and calls.count("b") == 1
    page.refresh()
    assert calls.count("a") == 1 and calls.count("b") == 1
    # Eine geaenderte Stelle wird neu gerechnet, die andere bleibt im Cache.
    jobs[0]["description"] = "Zoll Disposition neu"
    page.refresh()
    assert calls.count("a") == 2 and calls.count("b") == 1
