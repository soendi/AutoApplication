"""Stellen: gefundene Anzeigen mit Passung und Aktionen."""

from __future__ import annotations

import re
import urllib.parse
from typing import Any

from PySide6.QtCore import (
    QEvent,
    QItemSelectionModel,
    QPoint,
    QPointF,
    QRect,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QActionGroup,
    QBrush,
    QColor,
    QFont,
    QPainter,
    QPolygonF,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QToolTip,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from ..core import addresses, routing
from ..core.dev_prompts import address_prompt, salary_prompt
from ..core.matching import (
    fit_status as fit_status_for,
    language_fit_detail,
    personal_fit_detail,
    personal_match,
    priority_key,
    requirement_breakdown,
)
from ..core.models import Job
from ..core.readiness import check_readiness, readiness_badge
from ..core.salary import (
    NO_GROUP_HINT,
    TRAINEE_HINT,
    canton_code,
    format_chf,
    group_proof,
    is_trainee,
    job_education_level,
    job_level_wage,
    raw_text,
    rounding_step,
    salary_asked,
    salary_comparison,
    salary_details,
    salary_hint,
    salary_note,
    salary_offer,
    salary_options,
)
from ..core.store import APPLIED_STATUSES, ARCHIVED_STATUSES, IGNORED_STATUSES
from ..core.templates import (
    choose_template,
    fallback_template,
    load_templates,
    score_template,
)
from ..core.text import format_date, normalize
from .dialogs import AddressDialog, AutoApplyDialog, BrokerCandidatesDialog, SalaryDialog
from .theme import active_theme, address_backgrounds, tone

# Google Maps mit der Route von der eigenen Adresse zur Stelle.
MAPS_ROUTE = "https://www.google.com/maps/dir/?api=1"
MAPS_TRAVEL = "driving"


def _address_text(street: Any, zip_code: Any, city: Any) -> str:
    """«Strasse, PLZ Ort» aus den Angaben, die es gibt."""
    parts = [str(street or "").strip()]
    place = " ".join(
        part
        for part in (str(zip_code or "").strip(), str(city or "").strip())
        if part
    )
    if place:
        parts.append(place)
    return ", ".join(part for part in parts if part)


def route_url(profile: dict[str, Any], job: dict[str, Any]) -> str:
    """Google-Maps-Route von der eigenen Adresse zum Arbeitsort.

    Ist die Adresse der Stelle leer, bleibt der Text leer: Dann laesst sich
    keine Route berechnen.
    """
    if routing.no_workplace(job.get("raw")):
        # Nur eine Kontaktadresse bekannt: Dorthin fuehrt kein Arbeitsweg.
        return ""
    way = routing.way_of(job.get("raw"), job.get("distance_km"))
    street = "" if way.get("kind") == "Vermittler" else job.get("street")
    destination = _address_text(street, job.get("zip"), job.get("city"))
    if not destination:
        return ""
    params = {"destination": destination, "travelmode": MAPS_TRAVEL}
    origin = _address_text(
        profile.get("strasse"), profile.get("plz"), profile.get("wohnort")
    )
    if origin:
        params["origin"] = origin
    return f"{MAPS_ROUTE}&{urllib.parse.urlencode(params)}"


STATUS_LABELS = {
    "neu": "Neu",
    "ohne_passung": "Nicht passend",
    "passend": "Passend",
    "beworben": "Beworben",
    "ignoriert": "Ignoriert",
    "archiviert": "Archiviert",
    "zusage": "Zusage (Stelle)",
}

def is_applied(status: str) -> bool:
    """Ist die Stelle schon beworben (oder zugesagt)?"""
    return str(status or "") in APPLIED_STATUSES


def is_archived(status: str) -> bool:
    """Ist die Stelle mit ihrer Bewerbung archiviert? Sie zählt nicht mehr neu."""
    return str(status or "") in ARCHIVED_STATUSES


def is_ignored(status: str) -> bool:
    """Ist die Stelle ignoriert? Sie steht dann nur noch unter «Alle»."""
    return str(status or "") in IGNORED_STATUSES


def fit_matches(percent: int | None, status: str, min_percent: int) -> bool:
    """Gehoert eine Trefferquote in «Passend» oder «Nicht passend»?

    Beide Punkte folgen der eingestellten Schwelle; ohne Trefferquote (Profil
    ganz ohne Stichworte) steht die Zeile nur unter «Alle».
    """
    if percent is None:
        return False
    if status not in {"passend", "nicht_passend"}:
        return True
    # Dieselbe Einordnung wie im Suchlauf und in der Ablage.
    reached = fit_status_for(percent, min_percent) == "passend"
    return reached if status == "passend" else not reached


def job_status_fits(status: str | None, view: str) -> bool:
    """Gehört die Stelle laut gespeicherter Einteilung in diese Ansicht?

    Eine vom Suchlauf als «passend» oder «Nicht passend» abgelegte Stelle bleibt
    dort sichtbar, auch wenn die persönliche Trefferquote nichts hergibt (etwa
    wenn im Profil keine Stichworte stehen).
    """
    stored = str(status or "")
    if view == "passend":
        return stored == "passend"
    if view == "nicht_passend":
        return stored in {"ohne_passung", "nicht_passend"}
    return False


def passende_jobs(
    jobs: list[dict[str, Any]], settings: Any
) -> list[dict[str, Any]]:
    """Stellen fuer «Passend» - dieselbe Regel wie die Liste.

    Gezaehlt wird nach Trefferquote ab «Mindestens Trefferquote» oder nach der
    gespeicherten Einteilung «passend»; beworbene, ignorierte und archivierte
    Stellen fehlen, weil sie nur unter «Beworben», «Zusage», «Ignoriert»,
    «Archiviert» und «Alle» stehen.
    """
    min_percent = int(settings.number("matching.min_percent", 50))
    interests = settings.interests()
    skills = settings.skills()
    languages = settings.languages()
    # Ein schlankes Einstellungsobjekt (etwa in der Übersicht) muss kein
    # Profil liefern; dann zählt die Reife nur, was die Anzeige sagt.
    profile = settings.profile() if hasattr(settings, "profile") else {}
    capabilities = (
        settings.capabilities() if hasattr(settings, "capabilities") else {}
    )
    max_commute = settings.number("search.max_commute_km", 0)
    found: list[dict[str, Any]] = []
    for job in jobs:
        if (
            is_applied(job.get("status"))
            or is_ignored(job.get("status"))
            or is_archived(job.get("status"))
        ):
            continue
        readiness_state = check_readiness(
            job,
            profile,
            max_commute_km=max_commute,
            capabilities=capabilities,
        )
        percent = personal_fit_detail(
            job, interests, skills, languages, readiness_state
        )[0]
        if fit_matches(percent, "passend", min_percent) or job_status_fits(
            job.get("status"), "passend"
        ):
            found.append(job)
    return found

# Ab dieser Laenge filtert das Suchfeld; darunter waere fast jede Zeile ein
# Treffer und die Liste wuerde bei jedem Tastendruck neu aufgebaut.
MIN_FILTER_CHARS = 3
FILTER_DELAY_MS = 500
# Grosse Listen kommen in Stuecken in die Tabelle: erst ein kleiner Teil,
# dann der Rest waehrend der Anzeige. So wartet der Benutzer nicht auf alles.
LOAD_FIRST_BATCH = 30
LOAD_BATCH_SIZE = 25

COLUMNS = (
    "F",  # Bewerbungsformular
    "G",  # Anzeige fragt nach dem Gehalt
    "Datum",
    "Titel",
    "Pensum",
    "Firma",
    "Adresse",
    "PLZ",
    "Ort",
    "Kanton",  # Kürzel aus der PLZ: «SG»
    "Weg",
    "Lohn",  # errechneter Jahreslohn inkl. 13. Monatslohn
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
    "Quelle",  # ostjob.ch oder JobScout24
)

HIT_COLUMN = COLUMNS.index("Treffer")
# Spalten, deren Inhalt mittig steht (Zahlen, Datum, kurze Kennzeichen).
CENTERED = {
    "F",
    "G",
    "Datum",
    "Pensum",
    "PLZ",
    "PLZ Kontakt",
    "Kanton",
    "Weg",
    "Lohn",
    "Interessen",
    "Fähigkeiten",
    "Treffer",
    "Reife",
    "Register",
}

# Spalten mit Filter im Kopf. Das Haekchen und «Datum» bleiben aussen vor.
FILTER_COLUMNS = (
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
)

# Spalten mit Textfeld im Filtermenue.
TEXT_FILTER_FIELDS = {"Titel": "title", "Firma": "company"}

TEXT_FILTER_MODES = (
    ("starts", "Beginnt mit"),
    ("contains", "Enthält"),
    ("not_contains", "Enthält nicht"),
)

# «Nur mit …» und «Nur ohne …» - der Text nennt, was da ist oder fehlt.
FLAG_FILTER_LABELS = {
    "F": ("Nur mit Formular", "Nur ohne Formular"),
    "G": ("Nur mit Gehaltsangabe", "Nur ohne Gehaltsangabe"),
    "Adresse": ("Nur mit Adresse", "Nur ohne Adresse"),
    "PLZ": ("Nur mit PLZ", "Nur ohne PLZ"),
    "Ort": ("Nur mit Ort", "Nur ohne Ort"),
    "Kanton": ("Nur mit Kanton", "Nur ohne Kanton"),
    "Ansprechperson": ("Nur mit Person", "Nur ohne Person"),
    "E-Mail": ("Nur mit E-Mail", "Nur ohne E-Mail"),
    "Adresse Kontakt": (
        "Nur mit Adresse Kontakt",
        "Nur ohne Adresse Kontakt",
    ),
    "PLZ Kontakt": ("Nur mit PLZ Kontakt", "Nur ohne PLZ Kontakt"),
    "Ort Kontakt": ("Nur mit Ort Kontakt", "Nur ohne Ort Kontakt"),
    "Reife": ("Nur mit Reife", "Nur ohne Reife"),
    "Register": ("Nur mit Register", "Nur ohne Register"),
}

# Feld in der Ablage fuer die Spalten «mit/ohne Angabe».
FLAG_FILTER_FIELDS = {
    "Adresse": "street",
    "PLZ": "zip",
    "Ort": "city",
    "Ansprechperson": "contact_name",
    "E-Mail": "contact_email",
    "Adresse Kontakt": "contact_street",
    "PLZ Kontakt": "contact_zip",
    "Ort Kontakt": "contact_city",
}


def workload_range(value: Any) -> tuple[int, int] | None:
    """Pensum als Bereich lesen: «80-100 %» wird zu (80, 100)."""
    numbers = [int(item) for item in re.findall(r"\d{1,3}", str(value or ""))]
    if not numbers:
        return None
    return min(numbers), max(numbers)


def text_matches(value: Any, mode: str, needle: str) -> bool:
    """Textfilter: beginnt, enthält oder enthält nicht (ohne Gross/klein)."""
    haystack = normalize(str(value or ""))
    search = normalize(str(needle or ""))
    if not search:
        return True
    if mode == "starts":
        return haystack.startswith(search)
    if mode == "not_contains":
        return search not in haystack
    return search in haystack


def hit_color(percent: int, lowest: int, highest: int) -> QColor:
    """Farbe fuer den Treffer: hoechster Wert gruen, tiefster rot."""
    span = highest - lowest
    ratio = (percent - lowest) / span if span > 0 else percent / 100
    ratio = max(0.0, min(1.0, ratio))
    # Von Rot (0) ueber Gelb nach Gruen (0.38 im HSV-Farbkreis). Im hellen
    # Farbschema bleiben die Toene dunkel, sonst waeren sie auf Weiss blass.
    if active_theme() == "light":
        return QColor.fromHsvF(0.38 * ratio, 0.95, 0.55)
    return QColor.fromHsvF(0.38 * ratio, 0.55, 0.95)


# Ampel der Adresse; den Farbwert liefert das aktive Farbschema.
ADDRESS_TONES = {
    addresses.ADDRESS_VERIFIED: "good",
    addresses.ADDRESS_WRONG: "bad",
    addresses.ADDRESS_UNSURE: "warn",
}

# Ganz feine Hintergrundfarben: Arbeitsstelle gelblich, Kontakt blaeulich.
WORK_ADDRESS_COLUMNS = {"Adresse", "PLZ", "Ort"}
CONTACT_ADDRESS_COLUMNS = {"Adresse Kontakt", "PLZ Kontakt", "Ort Kontakt"}


def address_color(status: str) -> QColor:
    """Ampelfarbe der Adresse: gruen verifiziert, rot falsch, sonst orange."""
    return QColor(tone(ADDRESS_TONES.get(status, "warn")))


def address_background(header: str) -> QColor | None:
    """Hintergrundfarbe der Adressspalten; andere Spalten bleiben normal."""
    if header in WORK_ADDRESS_COLUMNS:
        return QColor(address_backgrounds()["work"])
    if header in CONTACT_ADDRESS_COLUMNS:
        return QColor(address_backgrounds()["contact"])
    return None

# Startbreiten; ab dem ersten Ziehen gilt, was der Benutzer eingestellt hat.
DEFAULT_WIDTHS = {
    "F": 40,
    "G": 40,
    "Datum": 96,
    "Titel": 210,
    "Pensum": 80,
    "Firma": 160,
    "Quelle": 95,
    "Adresse": 160,
    "PLZ": 55,
    "Ort": 100,
    "Kanton": 62,
    "Weg": 66,
    "Lohn": 104,
    "Ansprechperson": 120,
    "E-Mail": 175,
    "Adresse Kontakt": 160,
    "PLZ Kontakt": 55,
    "Ort Kontakt": 100,
    "Interessen": 80,
    "Fähigkeiten": 90,
    "Treffer": 70,
    "Reife": 70,
    "Register": 85,
    "Briefvorlage": 170,
}


SOURCE_LABELS = {"ostjob": "ostjob.ch", "jobscout24": "JobScout24"}


def source_label(job: dict[str, Any] | Job) -> str:
    """Die Stellequelle in der Schreibweise der Oberfläche."""
    key = str(
        job.get("source") if isinstance(job, dict) else getattr(job, "source", "")
    ).strip().lower()
    if not key:
        return ""
    return SOURCE_LABELS.get(key, key.title())


def briefvorlage_detail(
    job: dict[str, Any],
    templates: list[Any],
    names: dict[str, str],
    min_score: int = 2,
) -> tuple[str, list[str]]:
    """Name der Briefvorlage und die Stichworte, die fuer sie sprachen.

    Alte Zeilen tragen keine gespeicherte Vorlage. Fuer sie wird die Vorlage
    genannt, die jetzt fuer das Anschreiben gewaehlt wuerde; gespeicherte
    Stichworte zaehlen dabei mit.
    """
    row = Job.from_row(job)
    stored = (names or {}).get(str(job.get("template_id") or ""), "")
    if stored:
        template = next(
            (
                item
                for item in templates
                if str(getattr(item, "id", "")) == str(job.get("template_id") or "")
            ),
            None,
        )
        if template is None:
            return stored, []
        _score, matches = score_template(template, row, [])
        return stored, matches
    template, _score, matches = choose_template(templates, row, [], min_score)
    return (template.name if template is not None else ""), matches


def briefvorlage_name(
    job: dict[str, Any],
    templates: list[Any],
    names: dict[str, str],
    min_score: int = 2,
) -> str:
    """Name der Briefvorlage einer Zeile - nie ein Status wie «Passend»."""
    return briefvorlage_detail(job, templates, names, min_score)[0]


REGISTER_SOURCES = {"lindas": "LINDAS", "zefix": "Zefix"}
REGISTER_FIELDS = {
    "company": "Name",
    "city": "Ort",
    "zip": "PLZ",
    "street": "Adresse",
    "canton": "Kanton",
}


def format_uid(value: str) -> str:
    """CHE105801551 als CHE-105.801.551, sonst unveraendert."""
    text = re.sub(r"[^A-Za-z0-9]", "", str(value or "")).upper()
    match = re.fullmatch(r"CHE(\d{3})(\d{3})(\d{3})", text)
    if not match:
        return str(value or "")
    return f"CHE-{match.group(1)}.{match.group(2)}.{match.group(3)}"


def register_detail(job: dict[str, Any]) -> tuple[str, str]:
    """Spalte «Register»: Quelle und was der Abgleich ergänzt hat.

    Ohne Handelsregister-Abgleich bleibt die Spalte leer. Ältere Zeilen
    tragen noch nicht, welche Felder ergänzt wurden; sie nennen nur die
    Quelle.
    """
    row = Job.from_row(job)
    info = row.raw.get("register") if isinstance(row.raw, dict) else None
    if not isinstance(info, dict) or not info:
        return "", ""
    source = str(info.get("source") or "").strip().lower()
    label = REGISTER_SOURCES.get(source, source.title() or "Handelsregister")
    lines = [f"Handelsregister: {label}"]
    uid = format_uid(str(info.get("uid") or ""))
    if uid:
        lines.append(f"UID: {uid}")
    if info.get("legal_seat"):
        lines.append(f"Sitz: {info['legal_seat']}")
    if info.get("canton"):
        lines.append(f"Kanton: {info['canton']}")
    address = info.get("address")
    if isinstance(address, dict):
        street = str(address.get("street") or "").strip()
        place = " ".join(
            part
            for part in (
                str(address.get("zip") or "").strip(),
                str(address.get("city") or "").strip(),
            )
            if part
        )
        line = ", ".join(part for part in (street, place) if part)
        if line:
            lines.append(f"Adresse (LINDAS): {line}")
            if info.get("matched") is False:
                lines.append(
                    "Nicht übernommen: Firma und PLZ stimmen nicht mit dem "
                    "Inserat überein."
                )
    added = info.get("added")
    if isinstance(added, list) and added:
        names = [REGISTER_FIELDS.get(str(field), str(field)) for field in added]
        lines.append("Ergänzt: " + ", ".join(names))
    elif isinstance(added, list):
        lines.append("Keine Ergänzung nötig – die Angaben stimmten.")
    else:
        lines.append("Abgleich gespeichert")
    return label, "\n".join(lines)


def _canton_of(job: dict[str, Any]) -> str:
    """Kantonskürzel der Stelle: Angabe aus dem Inserat, sonst aus der PLZ."""
    return canton_code(job.get("canton"), job.get("zip"))


def _salary_asked(job: dict[str, Any]) -> bool:
    """Verlangt die Anzeige ausdrücklich eine Gehaltsvorstellung?

    Der Befund der KI entscheidet, wenn er da ist: «ja» gibt das «G»,
    «nein» lässt es weg. Die KI liest das Inserat beim Abrufen und antwortet
    auf die Frage, ob eine Gehaltsvorstellung verlangt wird. Ohne Befund
    entscheidet der Satz aus der Wortprüfung: Eine Aufforderung genügt
    («Geben Sie Ihre Gehaltsvorstellung an»); ein blosser Lohn, eine
    «Entschädigung» oder eine «Vergütung» verlangt nichts.
    """
    return salary_asked(
        _salary_of(job), str(job.get("salary_ask") or ""), _salary_text(job)
    )


def _salary_text(job: dict[str, Any]) -> str:
    """Alle Texte der Stelle: Beschreibung, Titel, Stichworte, Rohdatensatz.

    Grundlage für ein ausdrückliches Verlangen nach dem Lohn. Es gilt auch,
    wenn der gespeicherte KI-Befund «nein» sagt.
    """
    return "\n".join(
        str(part)
        for part in (
            job.get("description"),
            job.get("title"),
            job.get("keywords"),
            raw_text(job.get("raw")),
        )
        if part
    )


def _salary_of(job: dict[str, Any]) -> str:
    """Der Satz zum Gehalt: Beschreibung, Titel, Stichworte, Rohdatensatz."""
    return salary_hint(
        job.get("description"),
        job.get("title"),
        job.get("keywords"),
        raw_text(job.get("raw")),
    )


def job_salary_amount(profile: dict[str, Any], job: dict[str, Any]) -> int:
    """Errechneter Jahreslohn einer Stelle mit dem eigenen Profil.

    Der Betrag folgt dem Profil (Ausbildung, Alter, Geschlecht) und der Stelle
    (Berufsgruppe, Kanton). Es gilt der tiefere von zwei Medianen:
    Berufsgruppe und Ausbildungsniveau. Eine höhere Ausbildung hebt den Betrag
    nie über die Stelle. Gerundet wird wie im Lohnfenster auf die Stufe aus den
    Einstellungen auf. Zahlen aus dem Inserat zählen nicht.
    """
    text = "\n".join(
        str(part)
        for part in (
            job.get("description"),
            job.get("title"),
            raw_text(job.get("raw")),
        )
        if part
    )
    offer = salary_offer(
        profile,
        str(job.get("title") or ""),
        text,
        canton=_canton_of(job),
    )
    return int(offer.get("rounded") or 0)


def _sort_value(
    item: tuple[Any, ...],
    column: int,
    names: dict[str, str] | None = None,
    amounts: dict[str, int] | None = None,
) -> Any:
    """Sortierwert einer Zeile passend zur sichtbaren Spalte."""
    # Die Zeile traegt neben Job und Treffern auch die Kern-Zaehler; fuer die
    # Sortierung zaehlen nur die ersten vier Werte.
    job, interests, skills, percent = item[:4]
    header = COLUMNS[column] if 0 <= column < len(COLUMNS) else ""
    if header == "F":
        return 1 if job.get("has_form") else 0
    if header == "G":
        return 1 if _salary_asked(job) else 0
    if header == "Datum":
        # ISO-Datum aus der Ablage sortiert richtig, auch wenn dd.mm. steht.
        return str(job.get("published") or job.get("first_seen") or "")
    if header == "Titel":
        return str(job.get("title") or "").casefold()
    if header == "Pensum":
        return str(job.get("workload") or "").casefold()
    if header == "Firma":
        return str(job.get("company") or "").casefold()
    if header == "Quelle":
        return source_label(job).casefold()
    if header == "Adresse":
        return str(job.get("street") or "").casefold()
    if header == "PLZ":
        zone = str(job.get("zip") or "")
        return int(zone) if zone.isdigit() else 0
    if header == "Ort":
        return str(job.get("city") or "").casefold()
    if header == "Adresse Kontakt":
        street, _, _ = addresses.address_parts(job, contact=True)
        return street.casefold()
    if header == "PLZ Kontakt":
        _, zip_code, _ = addresses.address_parts(job, contact=True)
        digits = "".join(ch for ch in str(zip_code or "") if ch.isdigit())
        return int(digits) if digits else 0
    if header == "Ort Kontakt":
        _, _, city = addresses.address_parts(job, contact=True)
        return city.casefold()
    if header == "Kanton":
        return _canton_of(job).casefold()
    if header == "Weg":
        distance = job.get("distance_km")
        # Ohne Angabe steht die Zeile vorne (aufsteigend) bzw. hinten.
        return float(distance) if distance is not None else -1.0
    if header == "Lohn":
        return int((amounts or {}).get(str(job.get("id") or ""), 0))
    if header == "Ansprechperson":
        return str(job.get("contact_name") or "").casefold()
    if header == "E-Mail":
        return str(job.get("contact_email") or "").casefold()
    if header == "Interessen":
        return len(interests)
    if header == "Fähigkeiten":
        return len(skills)
    if header == "Treffer":
        return percent if percent is not None else -1
    if header == "Register":
        return register_detail(job)[0].casefold()
    if header == "Reife":
        state = item[8] if len(item) > 8 else None
        return {"offen": 0, "pruefen": 1, "reif": 2}.get(
            str(getattr(state, "level", "")), 3
        )
    if header == "Briefvorlage":
        # Ohne gespeicherte Vorlage bleibt der Wert leer; ein Status wie
        # «Passend» gehoert nicht in die Spalte «Briefvorlage».
        template_name = (names or {}).get(str(job.get("template_id") or ""), "")
        return template_name.casefold()
    return ""


class FilterHeader(QHeaderView):
    """Spaltenkoepfe mit Trichter: Klick auf den Trichter filtert die Spalte."""

    filter_clicked = Signal(int)

    ICON_SIZE = 9
    ICON_MARGIN = 4

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(Qt.Orientation.Horizontal, parent)
        self._columns: set[int] = set()
        self._active: set[int] = set()
        self._tips: dict[int, str] = {}

    def set_filter_columns(self, columns: Any) -> None:
        """Nur diese Spalten tragen einen Trichter."""
        self._columns = set(columns)
        self.viewport().update()

    def set_filter_active(self, column: int, active: bool, tip: str = "") -> None:
        """Filter einer Spalte ein- oder ausschalten (Farbe und Mauszeiger)."""
        if active:
            self._active.add(column)
        else:
            self._active.discard(column)
        if tip:
            self._tips[column] = tip
        else:
            self._tips.pop(column, None)
        self.viewport().update()

    def icon_left(self, column: int) -> int:
        """Linke Kante des Trichters in Bildschirmkoordinaten des Kopfes."""
        left = self.sectionViewportPosition(column) + self.sectionSize(column)
        left -= self.ICON_SIZE + self.ICON_MARGIN
        # Neben dem Sortierpfeil nicht ueberlappen.
        if self.isSortIndicatorShown() and self.sortIndicatorSection() == column:
            left -= 11
        return left

    def filter_rect(self, column: int) -> QRect:
        """Anklickbare Flaeche des Trichters."""
        size = self.ICON_SIZE + 6
        return QRect(self.icon_left(column) - 3, 0, size, self.height())

    def _funnel(self, x: float, y: float, size: float) -> QPolygonF:
        """Umriss des Trichters an der Stelle (x, y)."""
        return QPolygonF(
            [
                QPointF(x, y),
                QPointF(x + size, y),
                QPointF(x + size * 0.63, y + size * 0.55),
                QPointF(x + size * 0.63, y + size),
                QPointF(x + size * 0.37, y + size),
                QPointF(x + size * 0.37, y + size * 0.55),
            ]
        )

    def paintSection(self, painter: QPainter, rect: QRect, index: int) -> None:
        super().paintSection(painter, rect, index)
        if index not in self._columns:
            return
        size = self.ICON_SIZE
        x = float(self.icon_left(index))
        y = rect.top() + (rect.height() - size) / 2
        color = QColor("#4d8dff" if index in self._active else "#5a6373")
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(color))
        painter.drawPolygon(self._funnel(x, y, size))
        painter.restore()

    def mousePressEvent(self, event: Any) -> None:  # noqa: N802 - Qt-Name
        position = event.position().toPoint()
        column = self.logicalIndexAt(position)
        if (
            column >= 0
            and column in self._columns
            and self.filter_rect(column).contains(position)
        ):
            # Der Trichter oeffnet den Filter; die Spalte wird nicht sortiert.
            self.filter_clicked.emit(column)
            event.accept()
            return
        super().mousePressEvent(event)

    def viewportEvent(self, event: Any) -> bool:
        if event.type() == QEvent.Type.ToolTip:
            position = event.pos()
            column = self.logicalIndexAt(position)
            if (
                column >= 0
                and column in self._columns
                and self.filter_rect(column).contains(position)
            ):
                QToolTip.showText(
                    event.globalPos(),
                    self._tips.get(column) or "Spalte filtern",
                    self,
                )
                return True
        return super().viewportEvent(event)


class SearchButton(QPushButton):
    """Knopf der Stellensuche; ein Doppelklick prueft alle Datensaetze."""

    double_clicked = Signal()
    context_menu_requested = Signal(QPoint)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 - Qt-Name
        self.double_clicked.emit()
        event.accept()

    def contextMenuEvent(self, event) -> None:  # noqa: N802 - Qt-Name
        """Rechtsklick: eigenes Menue statt des Standardmenues."""
        self.context_menu_requested.emit(event.globalPos())
        event.accept()


class JobsPage(QWidget):
    def __init__(self, window: Any) -> None:
        super().__init__()
        self.window = window

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        filters = QHBoxLayout()
        filters.setSpacing(8)
        self.search = QLineEdit()
        self.search.setPlaceholderText(
            "Ab 3 Zeichen in Titel, Firma, Ort, Adresse, PLZ oder Stichworten "
            "suchen …"
        )
        self.search.setToolTip(
            "Gesucht wird ab drei Zeichen, eine halbe Sekunde nach der letzten "
            "Eingabe – so wird beim Tippen nicht für jeden Buchstaben neu "
            "gefiltert. Tastenkürzel: «/» setzt den Cursor hierher."
        )
        # Erst nach der Pause filtern; die angewandte Suche steht in
        # _filter_text, damit ein Tastendruck ohne Wirkung nichts nachlädt.
        self._filter_text = ""
        self._filter_timer = QTimer(self)
        self._filter_timer.setSingleShot(True)
        self._filter_timer.setInterval(FILTER_DELAY_MS)
        self._filter_timer.timeout.connect(self._apply_filter)
        self.search.textChanged.connect(self._filter_changed)
        self.status = QComboBox()
        self.status.addItem("Alle", "")
        for key, label in STATUS_LABELS.items():
            if key == "ohne_passung":
                # «Nicht passend» richtet sich nach der Trefferquote statt
                # nach dem gespeicherten Status.
                self.status.addItem("Nicht passend", "nicht_passend")
                self.status.setItemData(
                    self.status.count() - 1,
                    "Alle Anzeigen, deren Trefferquote unter der Einstellung "
                    "«Mindestens Trefferquote» liegt (Einstellungen → "
                    "Bewerbungen).",
                    Qt.ItemDataRole.ToolTipRole,
                )
                continue
            self.status.addItem(label, key)
            if key == "neu":
                self.status.setItemData(
                    self.status.count() - 1,
                    "Nur die Anzeigen, die zuletzt dazugekommen sind "
                    "(jüngster Suchlauf).",
                    Qt.ItemDataRole.ToolTipRole,
                )
        self.status.currentIndexChanged.connect(self._status_changed)
        # Zuerst die passenden Stellen zeigen; fremde Branchen stehen unter
        # "Nicht passend" und lassen sich bewusst einblenden.
        # Noch keine Aktualisierung ausloesen: die Tabelle entsteht erst unten.
        self.status.blockSignals(True)
        index = self.status.findData("passend")
        if index >= 0:
            self.status.setCurrentIndex(index)
        self.status.blockSignals(False)
        # Firmen aus der Jobvermittler-Liste ausblenden. Der Zustand wird
        # beim Umschalten gespeichert und gilt beim naechsten Start wieder.
        self.hide_brokers = QCheckBox("ohne Jobvermittler")
        self.hide_brokers.setToolTip(
            "Firmen aus der Liste «Jobvermittler» in der Tabelle ausblenden "
            "(Einstellungen → Ostjob)."
        )
        self.hide_brokers.setChecked(
            self.window.settings.flag("search.hide_job_brokers", False)
        )
        self.hide_brokers.toggled.connect(self._hide_brokers_changed)
        # Mindestlohn: nur Stellen ab diesem errechneten Jahreslohn zeigen.
        self.salary_filter = QComboBox()
        self.salary_filter.addItem("Lohn: alle", 0)
        for value in (60_000, 70_000, 80_000, 90_000, 100_000, 120_000):
            self.salary_filter.addItem(f"Lohn ab CHF {format_chf(value)}", value)
        self.salary_filter.setToolTip(
            "Nur Stellen zeigen, deren errechneter Jahreslohn mindestens so "
            "hoch ist. Der Betrag kommt aus dem Median der Berufsgruppe im "
            "BFS, nicht aus dem Inserat."
        )
        saved_salary = int(
            self.window.settings.number("search.min_salary", 0) or 0
        )
        saved_index = self.salary_filter.findData(saved_salary)
        if saved_index > 0:
            self.salary_filter.blockSignals(True)
            self.salary_filter.setCurrentIndex(saved_index)
            self.salary_filter.blockSignals(False)
        self.salary_filter.currentIndexChanged.connect(
            self._salary_filter_changed
        )
        filters.addWidget(self.search, 1)
        filters.addWidget(self.hide_brokers)
        filters.addWidget(self.salary_filter)
        filters.addWidget(self.status)
        self.search_button = SearchButton("Jetzt Stellen neu suchen")
        self.search_button.setToolTip(
            "Neue Anzeigen von ostjob.ch und JobScout24 holen; bekannte Stellen "
            "bleiben stehen. "
            "Doppelklick: alle gespeicherten Stellen ohne Begrenzung prüfen."
        )
        # Ein einzelner Klick startet die Suche erst nach der Doppelklick-Zeit,
        # damit ein Doppelklick nicht zwei Laeufe ausloest.
        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(QApplication.doubleClickInterval())
        self._search_timer.timeout.connect(self.window.run_search)
        # Kein direkter Anschluss an start: clicked liefert ein bool, das
        # QTimer.start sonst als 0 Millisekunden lesen wuerde. Dann oeffnet
        # schon der erste Klick das Fenster und der Doppelklick kommt zu spaet.
        self._suppress_search_click = False
        self.search_button.clicked.connect(self._search_clicked)
        self.search_button.double_clicked.connect(self._full_search)
        self.search_button.context_menu_requested.connect(self._search_menu)
        filters.addWidget(self.search_button)
        layout.addLayout(filters)

        self.table = QTableWidget(0, len(COLUMNS))
        # «/» führt in das Suchfeld - auch wenn die Tabelle den Fokus hat.
        self.table.installEventFilter(self)
        self.installEventFilter(self)
        self._filter_header = FilterHeader(self.table)
        self.table.setHorizontalHeader(self._filter_header)
        self._filter_header.set_filter_columns(
            COLUMNS.index(name) for name in FILTER_COLUMNS
        )
        self._filter_header.filter_clicked.connect(self._show_filter_menu)
        self._column_filters: dict[str, dict[str, Any]] = {}
        # Zeilen ohne den Filter der eigenen Spalte: daraus entstehen die
        # Auswahlwerte (Pensum, Quelle), damit sie zur Tabelle passen.
        self._filter_source: list[tuple[Any, ...]] = []
        self._pending_text_filter: tuple[str, str, str] | None = None
        self._text_filter_guard = False
        self._column_filter_timer = QTimer(self)
        self._column_filter_timer.setSingleShot(True)
        self._column_filter_timer.setInterval(250)
        self._column_filter_timer.timeout.connect(self._apply_pending_text_filter)
        self.table.setHorizontalHeaderLabels(list(COLUMNS))
        self.table.horizontalHeaderItem(HIT_COLUMN).setToolTip(
            "Treffer in Prozent: Pflichtanforderungen (Ausbildung, Erfahrung, "
            "Sprachen, Ausweise) 50 %, Fähigkeiten 30 %, Interessen 20 %. "
            "Grün ist der höchste Wert der Liste, rot der tiefste."
        )
        self.table.horizontalHeaderItem(COLUMNS.index("G")).setToolTip(
            "G: Die Anzeige fragt nach dem Gehalt, dem Lohn oder einer "
            "Gehaltsvorstellung. Der Mauszeiger über dem G nennt den Satz."
        )
        self.table.horizontalHeaderItem(COLUMNS.index("Quelle")).setToolTip(
            "Woher die Anzeige stammt: ostjob.ch oder JobScout24."
        )
        self.table.horizontalHeaderItem(COLUMNS.index("Register")).setToolTip(
            "Handelsregister: Quelle des Abgleichs (LINDAS oder Zefix).\n"
            "Zeile mit Eintrag: UID, Sitz und Kanton stehen im Tooltip, "
            "dazu die Felder, die der Abgleich ergänzt hat."
        )
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        # Ctrl-Klick waehlt mehrere Zeilen.
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.verticalHeader().setVisible(False)
        self._rows: list[dict[str, Any]] = []
        # Jahreslohn je Stelle, einmal je Neuaufbau gerechnet.
        self._salary_amounts: dict[str, int] = {}
        # Rechenspeicher je Stelle: Lohn, Reife, Treffer und Texte bleiben
        # gueltig, solange sich Stelle und Einstellungen nicht aendern.
        self._metric_cache: dict[str, tuple[Any, dict[str, Any]]] = {}
        self._row_percents: list[int | None] = []
        self._load_ctx: dict[str, Any] | None = None
        self._load_generation = 0
        self._load_timer = QTimer(self)
        self._load_timer.setSingleShot(True)
        self._load_timer.timeout.connect(self._load_next_batch)
        self._sort_column = -1
        self._sort_ascending = True
        # Breiten von Hand ziehbar. Sortiert wird in refresh(): die eingebaute
        # Tabellensortierung wuerde die Zeilen unter self._rows verdrehen.
        header = self.table.horizontalHeader()
        # Spaltenbreite automatisch: so eng wie moeglich, aber der ganze
        # Feldinhalt bleibt sichtbar.
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        # Ohne die eingebaute Tabellensortierung waeren die Koepfe sonst
        # passiv; der Klick meldet sich bei _sort_by_column.
        header.setSectionsClickable(True)
        header.setSortIndicatorShown(True)
        header.setToolTip(
            "Spaltenbreite automatisch · Trichter im Kopf filtert · Klick auf "
            "den Kopf sortiert"
        )
        header.sectionClicked.connect(self._sort_by_column)
        self._view_timer = QTimer(self)
        self._view_timer.setSingleShot(True)
        self._view_timer.setInterval(400)
        self._view_timer.timeout.connect(self._save_view_state)
        self._restore_view_state()
        self.table.setToolTip(
            "Rechtsklick auf eine Zeile: Stelle öffnen, E-Mail vorbereiten, "
            "Gehalt, Route, Jobvermittler, Ignorieren. Ctrl-Klick wählt "
            "mehrere Zeilen."
        )
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.show_context_menu)
        self.table.itemSelectionChanged.connect(self._update_buttons)
        self.table.cellDoubleClicked.connect(lambda *_: self.open_job())
        layout.addWidget(self.table, 1)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.prepare_button = QPushButton("E-Mail vorbereiten")
        self.prepare_button.setObjectName("Primary")
        self.prepare_button.clicked.connect(self.prepare)
        self.auto_apply_button = QPushButton("AutoBewerbung")
        self.auto_apply_button.setToolTip(
            "Prüft alle gespeicherten Stellen gegen die Bedingungen der "
            "Automatik. Ein Fenster zeigt links die Bedingungen und rechts die "
            "passenden Stellen; nach dem Anhaken entstehen die Entwürfe im "
            "Mailkonto."
        )
        self.auto_apply_button.clicked.connect(self.auto_apply)
        # Rechtsklick: die globale Automatik ein- oder ausschalten.
        self.auto_apply_button.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu
        )
        self.auto_apply_button.customContextMenuRequested.connect(
            self._auto_apply_menu
        )
        self.open_button = QPushButton("Stelle öffnen")
        self.open_button.clicked.connect(self.open_job)
        self.ignore_button = QPushButton("Ignorieren")
        self.ignore_button.setToolTip(
            "Die gewählten Stellen ausblenden. Eine bereits ignorierte Stelle "
            "lässt sich damit wieder öffnen."
        )
        self.ignore_button.clicked.connect(self.toggle_ignore)
        self.broker_button = QPushButton("Als Jobvermittler eintragen")
        self.broker_button.setToolTip(
            "Firmen der gewählten Zeilen in die Liste der Jobvermittler "
            "aufnehmen. Doppelte Einträge werden übersprungen."
        )
        self.broker_button.clicked.connect(self.mark_broker)
        for button in (
            self.prepare_button,
            self.auto_apply_button,
            self.open_button,
            self.ignore_button,
            self.broker_button,
        ):
            buttons.addWidget(button)
        buttons.addStretch(1)
        self.hint = QLabel("")
        self.hint.setObjectName("Hint")
        self.hint.setToolTip(
            "Trefferquote in der Spalte Treffer:\n"
            "Grün: höchster Wert in der Liste\n"
            "Rot: tiefster Wert in der Liste"
        )
        buttons.addWidget(self.hint)
        layout.addLayout(buttons)

    # ------------------------------------------------------------------
    # Spaltenbreiten und Sortierung: beim naechsten Start wieder so.
    # ------------------------------------------------------------------
    def _restore_view_state(self) -> None:
        # Die Breiten sind automatisch (ResizeToContents); gespeichert wird
        # nur noch die Sortierung.
        state = self.window.settings.get("ansicht.stellen_sortierung", {})
        if not isinstance(state, dict):
            return
        # Die Spalte steht als Name in den Einstellungen; ältere Fassungen
        # speicherten eine Nummer, die nach dem Umbau nicht mehr passt.
        header = state.get("column", "")
        column = COLUMNS.index(header) if header in COLUMNS else -1
        if column >= 0:
            self._sort_column = column
            self._sort_ascending = bool(state.get("ascending", True))
            self.table.horizontalHeader().setSortIndicator(
                column, self._sort_order()
            )

    def _sort_order(self) -> Qt.SortOrder:
        return (
            Qt.SortOrder.AscendingOrder
            if self._sort_ascending
            else Qt.SortOrder.DescendingOrder
        )

    def _queue_view_save(self, *_args: Any) -> None:
        """Beim Ziehen nicht bei jedem Pixel schreiben, sondern kurz danach."""
        self._view_timer.start()

    def _save_view_state(self) -> None:
        header = (
            COLUMNS[self._sort_column]
            if 0 <= self._sort_column < len(COLUMNS)
            else ""
        )
        self.window.settings.set(
            "ansicht.stellen_sortierung",
            {"column": header, "ascending": self._sort_ascending},
        )
        try:
            self.window.settings.save()
        except OSError:
            # Eine nicht schreibbare Einstellungsdatei darf die Ansicht nicht
            # blockieren; beim naechsten Start gelten dann die Startbreiten.
            pass

    def _sort_by_column(self, column: int) -> None:
        """Klick auf den Spaltenkopf: nach dieser Spalte sortieren."""
        if column == self._sort_column:
            self._sort_ascending = not self._sort_ascending
        else:
            self._sort_column = column
            self._sort_ascending = True
        self.table.horizontalHeader().setSortIndicator(
            column, self._sort_order()
        )
        self._save_view_state()
        self.refresh()

    # ------------------------------------------------------------------
    # Spaltenfilter: ein Trichter im Spaltenkopf
    # ------------------------------------------------------------------
    def apply_column_filter(
        self, header: str, spec: dict[str, Any] | None
    ) -> None:
        """Filter einer Spalte setzen oder mit ``None`` entfernen."""
        if header not in FILTER_COLUMNS:
            return
        if spec:
            self._column_filters[header] = spec
        else:
            self._column_filters.pop(header, None)
        self._filter_header.set_filter_active(
            COLUMNS.index(header),
            header in self._column_filters,
            self._filter_description(header),
        )
        self.refresh()

    def _clear_all_column_filters(self) -> None:
        """Alle Spaltenfilter entfernen, ohne die Tabelle neu zu bauen."""
        self._column_filter_timer.stop()
        self._pending_text_filter = None
        if not self._column_filters:
            return
        self._column_filters.clear()
        for name in FILTER_COLUMNS:
            self._filter_header.set_filter_active(COLUMNS.index(name), False)

    def _clear_filters_from_header(self) -> None:
        """Alle Spaltenfilter auf einmal entfernen."""
        if not self._column_filters:
            return
        self._clear_all_column_filters()
        self.refresh()

    def _filter_description(self, header: str) -> str:
        """Mauszeigertext des Trichters - mit dem gesetzten Filter."""
        spec = self._column_filters.get(header)
        if not spec:
            return f"Spalte «{header}» filtern"
        mode = str(spec.get("mode") or "")
        value = spec.get("value")
        if mode in {"starts", "contains", "not_contains"}:
            prefix = {
                "starts": "Beginnt mit",
                "contains": "Enthält",
                "not_contains": "Enthält nicht",
            }[mode]
            return f"{header}: {prefix} «{value}»"
        if mode == "percent":
            return f"Pensum umfasst {value} %"
        if mode == "source":
            return f"Quelle: {value}"
        if mode == "general":
            return "Nur allgemeine Bewerbungen"
        if mode == "other":
            return "Nur nicht allgemeine Bewerbungen"
        if mode in {"with", "without"} and header in FLAG_FILTER_LABELS:
            return FLAG_FILTER_LABELS[header][0 if mode == "with" else 1]
        unit = {"Weg": " km", "Treffer": " %"}.get(header, "")
        if mode == "with":
            return "Nur Stellen mit km" if header == "Weg" else f"Nur mit {header}"
        if mode == "without":
            return "Nur Stellen ohne km" if header == "Weg" else f"Nur ohne {header}"
        if mode == "min":
            return f"Mindestens {value}{unit}"
        if mode == "max":
            return f"Höchstens {value}{unit}"
        return f"Spalte «{header}» filtern"

    def _matches_column_filters(
        self,
        item: tuple[Any, ...],
        templates: list[Any],
        names: dict[str, str],
        min_score: int,
    ) -> bool:
        """Erfuellt die Zeile alle gesetzten Spaltenfilter?"""
        return all(
            self._matches_column(item, header, spec, templates, names, min_score)
            for header, spec in self._column_filters.items()
        )

    def _matches_column(
        self,
        item: tuple[Any, ...],
        header: str,
        spec: dict[str, Any],
        templates: list[Any],
        names: dict[str, str],
        min_score: int,
    ) -> bool:
        """Eine Zeile gegen den Filter einer Spalte pruefen."""
        job = item[0]
        mode = str(spec.get("mode") or "")
        value = spec.get("value")
        if header in TEXT_FILTER_FIELDS:
            return text_matches(
                job.get(TEXT_FILTER_FIELDS[header]), mode, str(value or "")
            )
        if header == "F":
            present = bool(job.get("has_form"))
            return present if mode == "with" else not present
        if header == "G":
            present = _salary_asked(job)
            return present if mode == "with" else not present
        if header == "Pensum":
            span = workload_range(job.get("workload"))
            if span is None:
                return False
            return span[0] <= int(value or 0) <= span[1]
        if header == "Kanton":
            present = bool(_canton_of(job))
            return present if mode == "with" else not present
        if header in {"Adresse Kontakt", "PLZ Kontakt", "Ort Kontakt"}:
            index = {
                "Adresse Kontakt": 0,
                "PLZ Kontakt": 1,
                "Ort Kontakt": 2,
            }[header]
            parts = addresses.address_parts(job, contact=True)
            present = bool(str(parts[index] or "").strip())
            return present if mode == "with" else not present
        if header in FLAG_FILTER_FIELDS:
            present = bool(
                str(job.get(FLAG_FILTER_FIELDS[header]) or "").strip()
            )
            return present if mode == "with" else not present
        if header == "Weg":
            distance = job.get("distance_km")
            if mode == "with":
                return distance is not None
            if mode == "without":
                return distance is None
            if distance is None:
                return False
            limit = float(value or 0)
            if mode == "min":
                return float(distance) >= limit
            return float(distance) <= limit
        if header in {"Interessen", "Fähigkeiten"}:
            count = len(item[1] if header == "Interessen" else item[2])
            if mode == "with":
                return count > 0
            if mode == "without":
                return count == 0
            limit = int(value or 0)
            if mode == "min":
                return count >= limit
            return count <= limit
        if header == "Treffer":
            percent = item[3]
            if percent is None:
                return False
            limit = int(value or 0)
            if mode == "min":
                return int(percent) >= limit
            return int(percent) <= limit
        if header == "Reife":
            # «mit Reife» heisst: der Haken steht in der Spalte.
            has_mark = readiness_badge(item[8])[0].startswith("✓")
            return has_mark if mode == "with" else not has_mark
        if header == "Register":
            present = bool(register_detail(job)[0])
            return present if mode == "with" else not present
        if header == "Briefvorlage":
            name = briefvorlage_name(job, templates, names, min_score)
            general = fallback_template(templates)
            is_general = bool(general) and bool(name) and name == general.name
            return is_general if mode == "general" else not is_general
        if header == "Quelle":
            return source_label(job) == str(value or "")
        return True

    def _show_filter_menu(self, column: int) -> None:
        """Klick auf den Trichter: das Filtermenue der Spalte zeigen."""
        if not 0 <= column < len(COLUMNS):
            return
        header = COLUMNS[column]
        menu = QMenu(self)
        if header in TEXT_FILTER_FIELDS:
            self._text_filter_menu(menu, header)
        elif header == "Pensum":
            self._percent_filter_menu(menu, header)
        elif header in {"Weg", "Interessen", "Fähigkeiten", "Treffer"}:
            self._count_filter_menu(menu, header)
        elif header == "Briefvorlage":
            self._choice_filter_menu(
                menu,
                header,
                (
                    ("general", "Nur Allgemeine Bewerbungen"),
                    ("other", "Nur nicht allgemeine Bewerbungen"),
                ),
            )
        elif header == "Quelle":
            self._source_filter_menu(menu, header)
        elif header in FLAG_FILTER_LABELS:
            self._choice_filter_menu(
                menu,
                header,
                (
                    ("with", FLAG_FILTER_LABELS[header][0]),
                    ("without", FLAG_FILTER_LABELS[header][1]),
                ),
            )
        else:
            return
        menu.addSeparator()
        clear = menu.addAction("Filter entfernen")
        clear.setEnabled(header in self._column_filters)
        # Der Trichter «alle Filter aufheben» ist mit der Haekchen-Spalte
        # entfallen; die Sammelaktion steht darum in jedem Filtermenue.
        all_off = None
        if self._column_filters:
            all_off = menu.addAction("Alle Filter entfernen")
        chosen = menu.exec(self._filter_menu_position(column))
        if chosen is clear:
            self.apply_column_filter(header, None)
        elif all_off is not None and chosen is all_off:
            self._clear_filters_from_header()
        elif chosen is not None:
            self._apply_chosen_filter(header, chosen.data())

    def _filter_menu_position(self, column: int) -> QPoint:
        """Menue direkt unter dem Trichter der Spalte oeffnen."""
        header = self._filter_header
        width = header.sectionSize(column)
        x = header.sectionViewportPosition(column) + max(0, width - 16)
        return header.mapToGlobal(QPoint(x, header.height()))

    def _apply_chosen_filter(self, header: str, data: Any) -> None:
        """Auswahl aus dem Menue in einen Filter uebersetzen."""
        if not isinstance(data, dict):
            return
        mode = str(data.get("mode") or "")
        if mode == "all":
            self.apply_column_filter(header, None)
            return
        if mode in {"percent", "source"}:
            self.apply_column_filter(
                header, {"mode": mode, "value": data.get("value")}
            )
            return
        if mode in {"min", "max"} and header in {
            "Weg",
            "Interessen",
            "Fähigkeiten",
            "Treffer",
        }:
            self._ask_limit(header, mode)
            return
        self.apply_column_filter(header, {"mode": mode})

    def _ask_limit(self, header: str, mode: str) -> None:
        """«Mind. n» und «Max. n» als Zahl abfragen."""
        unit = {"Weg": "km", "Treffer": "%"}.get(header, "")
        maximum = 999 if header == "Weg" else 99
        current = 10
        spec = self._column_filters.get(header) or {}
        if spec.get("mode") == mode:
            current = int(spec.get("value") or current)
        label = ("Mindestwert" if mode == "min" else "Höchstwert") + " für «"
        label += header + "»" + (f" ({unit})" if unit else "") + ":"
        value, accepted = QInputDialog.getInt(
            self, "Spalte filtern", label, current, 0, maximum, 1
        )
        if accepted:
            self.apply_column_filter(header, {"mode": mode, "value": int(value)})

    def _choice_filter_menu(
        self,
        menu: QMenu,
        header: str,
        options: tuple[tuple[str, str], ...],
    ) -> None:
        """Menue mit sich ausschliessenden Punkten und «Alle»."""
        menu.addSection(f"{header} filtern")
        spec = self._column_filters.get(header) or {}
        group = QActionGroup(menu)
        group.setExclusive(True)
        for mode, label in (*options, ("all", "Alle")):
            action = menu.addAction(label)
            action.setCheckable(True)
            action.setActionGroup(group)
            action.setChecked(
                spec.get("mode") == mode if spec else mode == "all"
            )
            action.setData({"mode": mode})

    def _count_filter_menu(self, menu: QMenu, header: str) -> None:
        """Menue mit «mit/ohne» und Mindest-/Hoechstzahl."""
        if header == "Weg":
            options: tuple[tuple[str, str], ...] = (
                ("with", "Nur mit km"),
                ("without", "Nur ohne km"),
                ("min", "Mind. … km"),
                ("max", "Max. … km"),
            )
        elif header == "Treffer":
            options = (("min", "Mind. … %"), ("max", "Max. … %"))
        else:
            options = (
                ("with", f"Nur mit {header}"),
                ("without", f"Nur ohne {header}"),
                ("min", "Mind. …"),
                ("max", "Max. …"),
            )
        self._choice_filter_menu(menu, header, options)

    def _percent_filter_menu(self, menu: QMenu, header: str) -> None:
        """Pensum: Prozente zwischen kleinstem und groesstem Wert der Tabelle."""
        menu.addSection("Pensum umfasst …")
        spec = self._column_filters.get(header) or {}
        group = QActionGroup(menu)
        group.setExclusive(True)
        for value in self._workload_percentages():
            action = menu.addAction(f"{value} %")
            action.setCheckable(True)
            action.setActionGroup(group)
            action.setChecked(
                spec.get("mode") == "percent"
                and int(spec.get("value") or 0) == value
            )
            action.setData({"mode": "percent", "value": value})
        action = menu.addAction("Alle")
        action.setCheckable(True)
        action.setActionGroup(group)
        action.setChecked(not spec)
        action.setData({"mode": "all"})

    def _workload_percentages(self) -> list[int]:
        """Prozentwerte zwischen dem kleinsten und groesstem Pensum."""
        spans: list[tuple[int, int]] = []
        for item in self._filter_source:
            span = workload_range(item[0].get("workload"))
            if span is not None:
                spans.append(span)
        if not spans:
            return list(range(10, 101, 10))
        lowest = max(1, min(span[0] for span in spans))
        highest = min(100, max(span[1] for span in spans))
        values = set(
            range(lowest - lowest % 10, highest + 1, 10)
        ) if highest >= lowest else set()
        values.update({lowest, highest})
        return sorted(value for value in values if 1 <= value <= 100)

    def _source_filter_menu(self, menu: QMenu, header: str) -> None:
        """Quelle: die in der Tabelle vorkommenden Portale anbieten."""
        menu.addSection("Quelle filtern")
        spec = self._column_filters.get(header) or {}
        group = QActionGroup(menu)
        group.setExclusive(True)
        labels = sorted(
            {source_label(item[0]) for item in self._filter_source} - {""}
        )
        for label in labels:
            action = menu.addAction(label)
            action.setCheckable(True)
            action.setActionGroup(group)
            action.setChecked(
                spec.get("mode") == "source" and spec.get("value") == label
            )
            action.setData({"mode": "source", "value": label})
        if not labels:
            empty = menu.addAction("Keine Quelle in der Tabelle")
            empty.setEnabled(False)
        action = menu.addAction("Alle")
        action.setCheckable(True)
        action.setActionGroup(group)
        action.setChecked(not spec)
        action.setData({"mode": "all"})

    def _text_filter_menu(self, menu: QMenu, header: str) -> None:
        """Textfilter: ein Feld je Vergleich, eines davon gilt."""
        menu.addSection(f"{header}: Textfilter")
        spec = self._column_filters.get(header) or {}
        widget = QWidget(menu)
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(6)
        edits: dict[str, QLineEdit] = {}
        for mode, label in TEXT_FILTER_MODES:
            row = QHBoxLayout()
            row.setSpacing(8)
            text = QLabel(label)
            text.setMinimumWidth(88)
            edit = QLineEdit()
            edit.setPlaceholderText("Text …")
            edit.setClearButtonEnabled(True)
            if spec.get("mode") == mode:
                edit.setText(str(spec.get("value") or ""))
            row.addWidget(text)
            row.addWidget(edit, 1)
            layout.addLayout(row)
            edits[mode] = edit
            edit.textChanged.connect(
                lambda value, chosen=mode: self._text_filter_typed(
                    header, chosen, value, edits
                )
            )
        action = QWidgetAction(menu)
        action.setDefaultWidget(widget)
        menu.addAction(action)

    def _text_filter_typed(
        self,
        header: str,
        mode: str,
        value: str,
        edits: dict[str, QLineEdit],
    ) -> None:
        """Ein Textfeld gilt: die anderen leeren, dann kurz warten."""
        if self._text_filter_guard:
            return
        self._text_filter_guard = True
        for other, edit in edits.items():
            if other != mode and edit.text():
                edit.clear()
        self._text_filter_guard = False
        self._pending_text_filter = (header, mode, value)
        self._column_filter_timer.start()

    def _apply_pending_text_filter(self) -> None:
        """Den getippten Text nach der Pause anwenden."""
        pending = self._pending_text_filter
        if pending is None:
            return
        header, mode, value = pending
        self._pending_text_filter = None
        text = value.strip()
        self.apply_column_filter(
            header, {"mode": mode, "value": text} if text else None
        )

    # ------------------------------------------------------------------
    def _hide_brokers_changed(self, checked: bool) -> None:
        """Haekchen sofort merken - auch ohne «Speichern» in den Einstellungen."""
        self.window.settings.set("search.hide_job_brokers", checked)
        try:
            self.window.settings.save()
        except OSError:
            # Eine nicht schreibbare Einstellungsdatei darf die Ansicht nicht
            # blockieren; dann gilt beim naechsten Start wieder der alte Wert.
            pass
        self.refresh()

    def _salary_filter_changed(self, _index: int = 0) -> None:
        """Die Mindestgrenze merken und die Liste neu aufbauen."""
        value = int(self.salary_filter.currentData() or 0)
        self.window.settings.set("search.min_salary", value)
        try:
            self.window.settings.save()
        except OSError:
            # Eine nicht schreibbare Einstellungsdatei blockiert die Liste
            # nicht; beim naechsten Start gilt wieder «alle».
            pass
        self.refresh()

    def _show_fit_threshold(self) -> None:
        """Die Schwelle aus den Einstellungen an den beiden Punkten zeigen."""
        threshold = int(self.window.settings.number("matching.min_percent", 50))
        below = max(threshold - 1, 0)
        index = self.status.findData("nicht_passend")
        if index >= 0:
            self.status.setItemText(index, f"Nicht passend (-{below}%)")
        index = self.status.findData("passend")
        if index >= 0:
            self.status.setItemText(index, f"Passend ({threshold}%+)")

    def eventFilter(self, watched: Any, event: Any) -> bool:
        """Schrägstrich holt das Suchfeld nach vorn, mit dem Cursor darin.

        Gilt für die Stellentabelle und die Seite. In einem Eingabefeld
        schreibt «/» dagegen ganz normal weiter.
        """
        if (
            event.type() == QEvent.Type.KeyPress
            and event.text() == "/"
            and not isinstance(
                QApplication.focusWidget(),
                (QLineEdit, QComboBox),
            )
        ):
            self.search.setFocus(Qt.FocusReason.ShortcutFocusReason)
            self.search.selectAll()
            return True
        return super().eventFilter(watched, event)

    def _filter_changed(self, text: str) -> None:
        """Beim Tippen warten; unter drei Zeichen gar nicht filtern."""
        if len((text or "").strip()) < MIN_FILTER_CHARS:
            self._filter_timer.stop()
            if self._filter_text:
                # Aus dem gefilterten Zustand zurück zur vollen Liste.
                self._filter_text = ""
                self.refresh()
            return
        self._filter_timer.start()

    def _apply_filter(self) -> None:
        """Den Suchtext nach der Pause anwenden - einmal, nicht je Zeichen."""
        text = self.search.text().strip()
        if len(text) < MIN_FILTER_CHARS or text == self._filter_text:
            return
        self._filter_text = text
        self.refresh()

    def _status_changed(self, _index: int = 0) -> None:
        """Statuswechsel; «Alle» zeigt wirklich alle Stellen.

        Bei «Alle» fallen Suchtext, Jobvermittler-Ausblendung, Mindestlohn
        und Spaltenfilter weg. So sind alle gespeicherten Stellen sichtbar.
        """
        if not (self.status.currentData() or ""):
            self._filter_text = ""
            self.search.blockSignals(True)
            self.search.clear()
            self.search.blockSignals(False)
            self._clear_all_column_filters()
            if self.hide_brokers.isChecked():
                self.hide_brokers.blockSignals(True)
                self.hide_brokers.setChecked(False)
                self.hide_brokers.blockSignals(False)
                self.window.settings.set("search.hide_job_brokers", False)
            if int(self.salary_filter.currentData() or 0):
                self.salary_filter.blockSignals(True)
                self.salary_filter.setCurrentIndex(0)
                self.salary_filter.blockSignals(False)
                self.window.settings.set("search.min_salary", 0)
            try:
                self.window.settings.save()
            except OSError:
                pass
        self.refresh()

    def refresh(self) -> None:
        # Ein ausdrücklicher Neuaufbau (Statuswechsel, Knopf) übernimmt den
        # stehenden Suchtext sofort; das Tippen allein wartet auf die Pause.
        typed = self.search.text().strip()
        if len(typed) >= MIN_FILTER_CHARS:
            self._filter_text = typed
        self._show_fit_threshold()
        status = self.status.currentData() or None
        # «Neu» meint die heute hinzugekommenen, noch offenen Anzeigen: alles,
        # was der heutige Tag gefunden hat - über alle Läufe hinweg, egal ob
        # passend oder nicht passend eingeteilt.
        newest = self.window.store.newest_job_day() if status == "neu" else ""
        jobs = self.window.store.list_jobs(
            status=(
                status
                if status
                and status not in {"passend", "nicht_passend", "neu"}
                else None
            ),
            search=self._filter_text,
            first_seen_day=newest or None,
            # «Alle» nimmt jede gespeicherte Stelle, nicht nur die ersten 500.
            limit=100_000 if not status else 500,
        )
        if status == "neu" and not newest:
            jobs = []
        if status in {"neu", "passend", "nicht_passend"}:
            # Eine beworbene Stelle erscheint nur noch unter «Beworben», «Zusage»
            # und «Alle» - so laesst sie sich nicht ein zweites Mal vorbereiten.
            # Eine ignorierte oder archivierte Stelle steht nur noch unter
            # «Ignoriert» bzw. «Archiviert» und unter «Alle». Damit verlässt sie
            # auch «Neu»; die Kachel der Übersicht zählt genauso.
            jobs = [
                job
                for job in jobs
                if not is_applied(job.get("status"))
                and not is_ignored(job.get("status"))
                and not is_archived(job.get("status"))
            ]
        if self.hide_brokers.isChecked():
            brokers = {
                normalize(name) for name in self.window.settings.job_brokers()
            }
            if brokers:
                jobs = [
                    job
                    for job in jobs
                    if normalize(str(job.get("company") or "")) not in brokers
                ]
        # Bewerbungsreife je Zeile: Pflichtanforderungen aus der Anzeige gegen
        # Profil, Werdegang und Sprachtabelle.
        profile = self.window.settings.profile()
        max_commute = self.window.settings.number("search.max_commute_km", 0)
        capabilities = self.window.settings.capabilities()
        interests = self.window.settings.interests()
        skills = self.window.settings.skills()
        languages = self.window.settings.languages()
        # Namen der Vorlagen fuer die Spalte «Briefvorlage».
        templates = load_templates(self.window.pipeline.templates_file)
        names = {template.id: template.name for template in templates}
        min_score = int(self.window.settings.number("matching.min_score", 2) or 2)
        min_percent = int(self.window.settings.number("matching.min_percent", 50))
        minimum_salary = int(self.salary_filter.currentData() or 0)
        settings_sig = repr(
            (
                profile,
                max_commute,
                capabilities,
                interests,
                skills,
                languages,
                min_percent,
                min_score,
            )
        )
        ctx = {
            "status": status,
            "profile": profile,
            "max_commute": max_commute,
            "capabilities": capabilities,
            "interests": interests,
            "skills": skills,
            "languages": languages,
            "templates": templates,
            "names": names,
            "min_score": min_score,
            "min_percent": min_percent,
            "minimum_salary": minimum_salary,
            "settings_sig": settings_sig,
            "generation": self._load_generation + 1,
            "stream": False,
            "total": len(jobs),
        }
        # Ein neuer Aufbau bricht einen laufenden Nachladevorgang ab.
        self._load_generation += 1
        self._load_timer.stop()
        self._load_ctx = None
        self._rows = []
        self._salary_amounts = {}
        self._filter_source = []
        self._row_percents = []
        self.table.setRowCount(0)
        # Grosse Listen werden in Stuecken gefuellt; kleine und eine bewusst
        # gewaehlte Sortierung bleiben vollstaendig und sofort.
        stream = len(jobs) > LOAD_FIRST_BATCH and self._sort_column < 0
        if stream:
            jobs = sorted(
                jobs,
                key=lambda item: priority_key(
                    [],
                    [],
                    int(item.get("score") or 0),
                    str(item.get("published") or ""),
                ),
                reverse=True,
            )
        if not stream:
            decorated = self._decorate_jobs(jobs, ctx)
            self._sort_decorated(decorated, ctx)
            low, high = self._percent_range(decorated)
            self._render_rows(decorated, ctx, low, high)
            self._finish_load(ctx, recolor=False)
            return
        ctx["stream"] = True
        self._load_ctx = ctx
        first = jobs[:LOAD_FIRST_BATCH]
        ctx["pending"] = jobs[LOAD_FIRST_BATCH:]
        decorated = self._decorate_jobs(first, ctx)
        low, high = self._percent_range(decorated)
        ctx["lowest"] = low
        ctx["highest"] = high
        self._render_rows(decorated, ctx, low, high, loading=True)
        if ctx["pending"]:
            self._load_timer.start(0)
        else:
            self._finish_load(ctx)

    def _job_signature(self, job: dict[str, Any]) -> tuple[str, ...]:
        """Alle Angaben einer Stelle, von denen die Rechnung abhaengt."""
        fields = (
            "title",
            "description",
            "keywords",
            "raw",
            "company",
            "city",
            "zip",
            "street",
            "canton",
            "workload",
            "status",
            "distance_km",
            "contact_name",
            "contact_email",
            "has_form",
            "salary_ask",
            "published",
            "first_seen",
            "source",
        )
        return tuple(
            "" if job.get(field) is None else str(job.get(field))
            for field in fields
        )

    def _metrics_for(self, job: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        """Lohn, Reife, Treffer und Texte einer Stelle - mit Cache."""
        job_id = str(job.get("id") or "")
        signature = (ctx["settings_sig"], self._job_signature(job))
        cached = self._metric_cache.get(job_id) if job_id else None
        if cached is not None and cached[0] == signature:
            return cached[1]
        profile = ctx["profile"]
        state = check_readiness(
            job,
            profile,
            max_commute_km=ctx["max_commute"],
            capabilities=ctx["capabilities"],
        )
        hits = personal_match(job, ctx["interests"], ctx["skills"])
        detail = personal_fit_detail(
            job, ctx["interests"], ctx["skills"], ctx["languages"], state
        )
        data = {
            "salary": job_salary_amount(profile, job),
            "readiness": state,
            "hits": hits,
            "detail": detail,
            "salary_tip": _salary_of(job),
            "salary_asked": _salary_asked(job),
        }
        if job_id:
            self._metric_cache[job_id] = (signature, data)
        return data

    def _decorate_jobs(
        self, jobs: list[dict[str, Any]], ctx: dict[str, Any]
    ) -> list[tuple[Any, ...]]:
        """Stellen filtern und mit ihren Zahlen fuer die Tabelle versehen."""
        decorated: list[tuple[Any, ...]] = []
        for job in jobs:
            item = self._decorate_job(job, ctx)
            if item is not None:
                decorated.append(item)
        return decorated

    def _decorate_job(
        self, job: dict[str, Any], ctx: dict[str, Any]
    ) -> tuple[Any, ...] | None:
        """Eine Stelle pruefen und ihre Zeilenwerte liefern; None = ausgeblendet."""
        job_id = str(job.get("id") or "")
        metrics = self._metrics_for(job, ctx)
        salary = int(metrics["salary"] or 0)
        self._salary_amounts[job_id] = salary
        if ctx["minimum_salary"] and salary < ctx["minimum_salary"]:
            return None
        hits = metrics["hits"]
        detail = metrics["detail"]
        state = metrics["readiness"]
        item = (
            job,
            hits[0],
            hits[1],
            detail[0],
            detail[1],
            detail[2],
            detail[3],
            detail[4],
            state,
        )
        status = ctx["status"]
        if status in {"passend", "nicht_passend"}:
            # Beide Punkte folgen der Trefferquote; ohne Trefferquote gibt es
            # keinen Wert, der die Schwelle erreicht oder darunter liegt.
            if not (
                fit_matches(item[3], status, ctx["min_percent"])
                or job_status_fits(job.get("status"), status)
            ):
                return None
        # Auswahlwerte der Spaltenfilter (Pensum, Quelle) richten sich nach der
        # Tabelle, die ohne den Filter der eigenen Spalte entsteht.
        self._filter_source.append(item)
        if self._column_filters and not self._matches_column_filters(
            item, ctx["templates"], ctx["names"], ctx["min_score"]
        ):
            return None
        return item

    def _sort_decorated(
        self, decorated: list[tuple[Any, ...]], ctx: dict[str, Any]
    ) -> None:
        """Sortierung wie bisher: erst Interessen/Faehigkeiten, dann Spalte."""
        decorated.sort(
            key=lambda item: priority_key(
                item[1],
                item[2],
                int(item[0].get("score") or 0),
                str(item[0].get("published") or ""),
            ),
            reverse=True,
        )
        if self._sort_column >= 0:
            names = ctx["names"]
            decorated.sort(
                key=lambda item: (
                    _sort_value(
                        item, self._sort_column, names, self._salary_amounts
                    ),
                    str(item[0].get("title") or "").casefold(),
                ),
                reverse=not self._sort_ascending,
            )

    @staticmethod
    def _percent_range(decorated: list[tuple[Any, ...]]) -> tuple[int, int]:
        percents = [item[3] for item in decorated if item[3] is not None]
        if not percents:
            return 0, 0
        return min(percents), max(percents)

    def _load_next_batch(self) -> None:
        """Die naechste Portion Stellen in die Tabelle nachladen."""
        ctx = self._load_ctx
        if ctx is None or ctx["generation"] != self._load_generation:
            return
        pending = ctx["pending"]
        if not pending:
            self._finish_load(ctx)
            return
        batch = pending[:LOAD_BATCH_SIZE]
        ctx["pending"] = pending[LOAD_BATCH_SIZE:]
        decorated = self._decorate_jobs(batch, ctx)
        if decorated:
            low, high = self._percent_range(decorated)
            ctx["lowest"] = min(int(ctx.get("lowest") or 0), low)
            ctx["highest"] = max(int(ctx.get("highest") or 0), high)
        self._render_rows(
            decorated,
            ctx,
            int(ctx.get("lowest") or 0),
            int(ctx.get("highest") or 0),
            loading=bool(ctx["pending"]),
        )
        if ctx["pending"]:
            self._load_timer.start(0)
        else:
            self._finish_load(ctx)

    def _finish_load(self, ctx: dict[str, Any], recolor: bool = True) -> None:
        """Nachladen abschliessen: Breiten, Farben und Anzahl aktualisieren."""
        if ctx is self._load_ctx:
            self._load_ctx = None
        if ctx.get("stream"):
            header = self.table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        if recolor and ctx.get("stream"):
            percents = [p for p in self._row_percents if p is not None]
            low = min(percents) if percents else 0
            high = max(percents) if percents else 0
            for row, percent in enumerate(self._row_percents):
                if percent is None:
                    continue
                item = self.table.item(row, HIT_COLUMN)
                if item is not None:
                    item.setForeground(QBrush(hit_color(percent, low, high)))
        self.hint.setText(f"{len(self._rows)} Stellen")
        self._update_buttons()
    def _render_rows(
        self,
        decorated: list[tuple[Any, ...]],
        ctx: dict[str, Any],
        lowest: int,
        highest: int,
        loading: bool = False,
    ) -> None:
        """Zeilen an die Tabelle anhaengen; vorhandene Zeilen bleiben stehen."""
        templates = ctx["templates"]
        names = ctx["names"]
        min_score = ctx["min_score"]
        languages = ctx["languages"]
        start = len(self._rows)
        self.table.setUpdatesEnabled(False)
        if ctx.get("stream"):
            # Waehrend des Nachladens keine Breiten je Zelle neu messen.
            self.table.horizontalHeader().setSectionResizeMode(
                QHeaderView.ResizeMode.Interactive
            )
        self._rows.extend(item[0] for item in decorated)
        self._row_percents.extend(item[3] for item in decorated)
        self.table.setRowCount(start + len(decorated))
        for offset, (
            job,
            found_interests,
            found_skills,
            percent,
            interest_hits,
            interest_total,
            skill_hits,
            skill_total,
            readiness_state,
        ) in enumerate(decorated):
            row = start + offset
            briefvorlage, vorlage_stichworte = briefvorlage_detail(
                job, templates, names, min_score
            )
            language_score, language_total = language_fit_detail(job, languages)
            badge, badge_tip = readiness_badge(readiness_state)
            register_label, register_tip = register_detail(job)
            address_status, address_tip = addresses.address_verdict(job)
            contact_status, contact_tip = addresses.contact_address_verdict(job)
            contact_street, contact_zip, contact_city = addresses.address_parts(
                job, contact=True
            )
            # Spalte G: der Satz der Anzeige zum Gehalt, als Mauszeiger.
            metrics = self._metrics_for(job, ctx)
            salary_tip = metrics["salary_tip"]
            salary_asked = metrics["salary_asked"]
            salary_amount = int(
                self._salary_amounts.get(str(job.get("id") or ""), 0)
            )
            values = {
                "F": "F" if job.get("has_form") else "",
                "G": "G" if salary_asked else "",
                "Datum": format_date(job.get("published") or job.get("first_seen")),
                "Titel": job.get("title") or "",
                "Pensum": job.get("workload") or "",
                "Firma": job.get("company") or "",
                "Quelle": source_label(job),
                "Adresse": job.get("street") or "–",
                "PLZ": job.get("zip") or "–",
                "Ort": job.get("city") or "",
                "Kanton": _canton_of(job),
                "Weg": routing.way_label(job.get("raw"), job.get("distance_km")),
                "Lohn": (
                    f"CHF {format_chf(salary_amount)}" if salary_amount else "–"
                ),
                "Ansprechperson": job.get("contact_name") or "–",
                "E-Mail": job.get("contact_email") or "–",
                "Adresse Kontakt": contact_street or "–",
                "PLZ Kontakt": contact_zip or "–",
                "Ort Kontakt": contact_city or "",
                "Interessen": str(len(found_interests)) if found_interests else "–",
                "Fähigkeiten": str(len(found_skills)) if found_skills else "–",
                "Treffer": "–" if percent is None else f"{percent} %",
                "Reife": badge,
                "Register": register_label,
                "Briefvorlage": briefvorlage or "–",
            }
            for column in range(len(COLUMNS)):
                header = COLUMNS[column]
                value = values.get(header, "")
                item = QTableWidgetItem(str(value))
                background = address_background(header)
                if background is not None:
                    item.setBackground(QBrush(background))
                if header == "F":
                    if value:
                        item.setToolTip("Bewerbungsformular")
                elif header == "G":
                    if salary_tip:
                        item.setToolTip(salary_tip)
                    elif salary_asked:
                        item.setToolTip(
                            "Die Anzeige verlangt eine Gehaltsvorstellung."
                        )
                elif header == "Lohn":
                    item.setToolTip(
                        "Errechneter Jahreslohn inklusive 13. Monatslohn mit "
                        "Ihrem Profil (Ausbildung, Alter, Geschlecht): der "
                        "tiefere Median aus Berufsgruppe der Stelle und Ihrer "
                        "Ausbildung, mit dem Faktor der Grossregion, "
                        "aufgerundet auf die Stufe aus den Einstellungen. Eine "
                        "höhere Ausbildung hebt den Betrag nicht über die "
                        "Stelle; Zahlen aus dem Inserat zählen nicht."
                        if salary_amount
                        else "Für diese Stelle ist kein Betrag errechenbar."
                    )
                elif header == "Weg":
                    item.setToolTip(
                        routing.way_hint(job.get("raw"), job.get("distance_km"))
                    )
                elif header == "Ansprechperson":
                    item.setToolTip(
                        "Ansprechperson aus der Anzeige"
                        if value != "–"
                        else "Die Anzeige nennt keine Ansprechperson"
                    )
                elif header == "E-Mail":
                    item.setToolTip(
                        "Bewerbungsadresse aus der Anzeige"
                        if value != "–"
                        else "Die Anzeige nennt keine E-Mail-Adresse"
                    )
                elif header in {"Adresse", "PLZ", "Ort"}:
                    if header == "Ort":
                        base_tip = (
                            "Ort der Arbeitsstelle"
                            if value
                            else "Ort noch nicht gefunden"
                        )
                    elif header == "PLZ":
                        base_tip = (
                            "PLZ der Arbeitsstelle – aus dem Portal oder von der "
                            "Firmenwebsite"
                            if value != "–"
                            else "PLZ noch nicht gefunden"
                        )
                    else:
                        base_tip = (
                            "Adresse der Arbeitsstelle – aus dem Portal oder von "
                            "der Firmenwebsite"
                            if value != "–"
                            else "Adresse noch nicht gefunden"
                        )
                    item.setToolTip(f"{base_tip}\n{address_tip}".strip())
                    item.setForeground(QBrush(address_color(address_status)))
                elif header in {"Adresse Kontakt", "PLZ Kontakt", "Ort Kontakt"}:
                    if header == "Ort Kontakt":
                        base_tip = (
                            "Ort der Kontaktadresse für das Anschreiben"
                            if value
                            else "Ort der Kontaktadresse noch nicht gefunden"
                        )
                    elif header == "PLZ Kontakt":
                        base_tip = (
                            "PLZ der Kontaktadresse – aus der Anzeige oder vom "
                            "Firmensitz"
                            if value != "–"
                            else "PLZ der Kontaktadresse noch nicht gefunden"
                        )
                    else:
                        base_tip = (
                            "Adresse für das Anschreiben – aus der Anzeige oder "
                            "vom Firmensitz"
                            if value != "–"
                            else "Kontaktadresse noch nicht gefunden"
                        )
                    item.setToolTip(f"{base_tip}\n{contact_tip}".strip())
                    item.setForeground(QBrush(address_color(contact_status)))
                elif header == "Interessen":
                    item.setTextAlignment(Qt.AlignCenter)
                    item.setToolTip(
                        "Interessen in der Anzeige: "
                        + ", ".join(found_interests)
                        if found_interests
                        else "Kein Interesse aus dem Profil in der Anzeige"
                    )
                elif header == "Fähigkeiten":
                    item.setTextAlignment(Qt.AlignCenter)
                    item.setToolTip(
                        "Fähigkeiten in der Anzeige: " + ", ".join(found_skills)
                        if found_skills
                        else "Keine Fähigkeit aus dem Profil in der Anzeige"
                    )
                elif header == "Treffer":
                    item.setTextAlignment(Qt.AlignCenter)
                    if percent is not None:
                        item.setForeground(QBrush(hit_color(percent, lowest, highest)))
                    if percent is None:
                        item.setToolTip(
                            "Im Profil sind keine Interessen oder Fähigkeiten "
                            "hinterlegt, und die Anzeige fordert keine "
                            "eingetragene Sprache."
                        )
                    else:
                        _credit, met, unclear, required = requirement_breakdown(
                            readiness_state
                        )
                        tooltip = f"{percent} % Treffer\n"
                        if required:
                            tooltip += (
                                f"Pflichtanforderungen: {met} von {required} "
                                "erfüllt"
                            )
                            if unclear:
                                tooltip += f", {unclear} unklar"
                            tooltip += "\n"
                        tooltip += (
                            f"Interessen: {interest_hits} von {interest_total} "
                            "(Stichworte)\n"
                            f"Fähigkeiten: {skill_hits} von {skill_total} "
                            "(Stichworte)"
                        )
                        if language_total:
                            language_percent = round(
                                100 * language_score / language_total
                            )
                            tooltip += (
                                f"\nSprachen: {language_total} gefordert, "
                                f"{language_percent} % gewichtet"
                            )
                        item.setToolTip(tooltip)
                elif header == "Reife":
                    item.setTextAlignment(Qt.AlignCenter)
                    item.setToolTip(badge_tip)
                    if readiness_state.level == "offen":
                        item.setForeground(QBrush(QColor(tone("bad"))))
                    elif readiness_state.level == "pruefen":
                        item.setForeground(QBrush(QColor(tone("warn"))))
                    else:
                        item.setForeground(QBrush(QColor(tone("good"))))
                elif header == "Quelle":
                    item.setToolTip(
                        f"Stelle von {value}" if value else "Quelle unbekannt"
                    )
                    item.setData(
                        Qt.ItemDataRole.AccessibleTextRole,
                        f"Quelle: {value}" if value else "Quelle unbekannt",
                    )
                elif header == "Register":
                    item.setToolTip(register_tip)
                elif header == "Briefvorlage":
                    item.setToolTip(
                        "Stichworte: " + ", ".join(vorlage_stichworte)
                        if vorlage_stichworte
                        else "Keine passenden Stichworte"
                    )
                if header in CENTERED:
                    item.setTextAlignment(Qt.AlignCenter)
                if header == "Titel":
                    item.setData(Qt.UserRole, job.get("id"))
                self.table.setItem(row, column, item)
            self.table.setRowHeight(row, 28)
        self.table.setUpdatesEnabled(True)
        if loading:
            self.hint.setText(f"{len(self._rows)} von {ctx['total']} Stellen …")
        else:
            self.hint.setText(f"{len(self._rows)} Stellen")
        self._update_buttons()

    def _selected(self) -> dict[str, Any] | None:
        row = self.table.currentRow()
        if 0 <= row < len(self._rows):
            return self._rows[row]
        return None

    def _selected_jobs(self) -> list[dict[str, Any]]:
        """Die mit Ctrl-Klick gewaehlten Zeilen, in der Reihenfolge der Tabelle."""
        rows = sorted(
            {index.row() for index in self.table.selectionModel().selectedRows()}
        )
        if not rows:
            job = self._selected()
            return [job] if job is not None else []
        return [self._rows[row] for row in rows if 0 <= row < len(self._rows)]

    def _targets(self) -> list[dict[str, Any]]:
        """Die gewaehlten Zeilen; ohne Auswahl die aktuelle Zeile."""
        return self._selected_jobs()

    def _developer_options(self) -> bool:
        """Sind die Entwickleroptionen freigeschaltet? (fuenf Klicks aufs Logo)"""
        check = getattr(self.window, "developer_options", None)
        return bool(check()) if callable(check) else False

    def copy_dev_prompt(self, kind: str) -> None:
        """Text fuer die KI bauen und in die Zwischenablage legen.

        «address» prueft die Adressen, «salary» den Lohn. Der Text gilt fuer
        alle gewaehlten Zeilen; ohne Auswahl fuer die aktuelle Zeile.
        """
        jobs = self._targets()
        if not jobs:
            return
        if kind == "salary":
            profile = self.window.settings.profile()
            salaries = []
            for job in jobs:
                amount = job_salary_amount(profile, job)
                # Ohne Betrag bleibt die Zeile weg statt «CHF 0» zu zeigen.
                salaries.append(f"CHF {format_chf(amount)}" if amount else "")
            text = salary_prompt(jobs, salaries)
        else:
            text = address_prompt(jobs)
        QApplication.clipboard().setText(text)
        self.window.statusBar().showMessage(
            f"Text für {len(jobs)} Stelle(n) kopiert – jetzt im KI-Chat "
            "einfügen.",
            8000,
        )

    def _update_buttons(self) -> None:
        job = self._selected()
        exists = (
            job is not None
            and self.window.store.application_by_job(str(job.get("id")))
        )
        self.prepare_button.setEnabled(job is not None and not exists)
        self.open_button.setEnabled(bool(job and job.get("url")))
        targets = self._targets()
        self.broker_button.setEnabled(bool(targets))
        # Der Knopf heisst «Nicht mehr ignorieren», sobald die Auswahl nur aus
        # ignorierten Stellen besteht - dann nimmt er die Ignoranz zurueck.
        all_ignored = bool(targets) and all(
            is_ignored(str(item.get("status") or "")) for item in targets
        )
        self.ignore_button.setText(
            "Nicht mehr ignorieren" if all_ignored else "Ignorieren"
        )
        self.ignore_button.setEnabled(
            all_ignored
            or any(
                str(item.get("status") or "") not in {"ignoriert", "beworben"}
                for item in targets
            )
        )

    # ------------------------------------------------------------------
    def show_context_menu(self, position: Any) -> None:
        """Rechtsklick auf eine Zeile: die Aktionen der Stelle."""
        index = self.table.indexAt(position)
        if not index.isValid() or not 0 <= index.row() < len(self._rows):
            return
        # Eine Zeile aus der Auswahl bleibt gewaehlt; ein Klick daneben waehlt
        # nur diese Zeile. So gilt «Als Jobvermittler eintragen» fuer alle
        # gewaehlten Zeilen, aber nie fuer eine alte Auswahl.
        selected_rows = {
            item.row() for item in self.table.selectionModel().selectedRows()
        }
        if index.row() in selected_rows:
            self.table.selectionModel().setCurrentIndex(
                index, QItemSelectionModel.SelectionFlag.NoUpdate
            )
        else:
            self.table.setCurrentCell(index.row(), 2)
        job = self._rows[index.row()]
        menu, actions = self.context_menu(job)
        chosen = menu.exec(self.table.viewport().mapToGlobal(position))
        self._run_context_action(job, chosen, actions)

    def _run_context_action(
        self, job: dict[str, Any], chosen: Any, actions: dict[str, Any]
    ) -> None:
        """Die gewaehlte Aktion einer Zeile ausfuehren."""
        if chosen is None:
            return
        if chosen is actions["open"]:
            self.open_job()
        elif chosen is actions["prepare"]:
            self.prepare()
        elif chosen is actions["salary"]:
            self.show_salary(job)
        elif chosen is actions["route"]:
            self.show_route(job)
        elif chosen is actions.get("address"):
            self.show_address(job)
        elif chosen is actions.get("osm"):
            self.window.check_osm(str(job.get("id") or ""))
        elif chosen is actions["broker"]:
            self.mark_broker()
        elif chosen is actions["ignore"]:
            targets = self._targets()
            if all(is_ignored(str(item.get("status") or "")) for item in targets):
                self.unignore(targets)
            else:
                self.ignore()
        elif chosen is actions["fetch"]:
            self.window.refresh_job(str(job.get("id") or ""))
        elif chosen is actions.get("dev_address"):
            self.copy_dev_prompt("address")
        elif chosen is actions.get("dev_salary"):
            self.copy_dev_prompt("salary")

    def context_menu(self, job: dict[str, Any]) -> tuple[QMenu, dict[str, Any]]:
        """Menue einer Zeile; Rueckgabe: Menue und die Aktionen."""
        menu = QMenu(self)
        actions: dict[str, Any] = {}
        # Die Hauptaktion steht oben und fett.
        open_action = menu.addAction("Stelle öffnen")
        font = QFont(open_action.font())
        font.setBold(True)
        open_action.setFont(font)
        open_action.setToolTip(
            "Die Anzeige im Browser öffnen und nachsehen, ob sie noch "
            "existiert."
        )
        open_action.setEnabled(bool(job.get("url")))
        actions["open"] = open_action
        prepare = menu.addAction("E-Mail vorbereiten")
        prepare.setToolTip(
            "Anschreiben und Mail als Entwurf im Mailkonto anlegen."
        )
        prepare.setEnabled(
            not self.window.store.application_by_job(str(job.get("id") or ""))
        )
        actions["prepare"] = prepare
        salary = menu.addAction("Gehalt …")
        salary.setToolTip(
            "Zeigt in einem eigenen Fenster, wie die Lohnvorstellung "
            "berechnet ist: Medianlohn, Aufrundung, Jahreslohn und "
            "Monatslohn."
        )
        actions["salary"] = salary
        route = menu.addAction("Route anzeigen …")
        route.setToolTip(
            "Google Maps mit der Route von Ihrer Adresse zur Adresse der "
            "Stelle öffnen."
        )
        if not route_url(self.window.settings.profile(), job):
            # Ohne Adresse der Stelle gibt es keine Route.
            route.setEnabled(False)
        actions["route"] = route
        address = menu.addAction("Adresse manuell pflegen …")
        address.setToolTip(
            "Zeigt die gefundenen Adressen in einem Fenster. Die Adresse "
            "lässt sich von Hand überschreiben und speichern; danach wird "
            "sie nicht mehr aus dem Internet überschrieben."
        )
        actions["address"] = address
        osm = menu.addAction("OSM-Gegenprobe")
        osm.setToolTip(
            "Fragt OpenStreetMap (Nominatim) sofort, ob Firma und Adresse "
            "dort stehen. Im Leerlauf prüft die Software zusätzlich jede "
            "Minute eine fällige Adresse. Antworten werden zwischengespeichert; "
            "zwischen Abfragen liegen mindestens 1 Sekunde; sind Arbeits- "
            "und Kontaktadresse verschieden, 5 Sekunden. Ein fehlender "
            "Eintrag ist kein Fehler, sondern ein Hinweis."
        )
        actions["osm"] = osm
        menu.addSeparator()
        broker = menu.addAction("Als Jobvermittler eintragen")
        broker.setToolTip(
            "Firmen der gewählten Zeilen in die Liste der Jobvermittler "
            "aufnehmen. Doppelte Einträge werden übersprungen."
        )
        actions["broker"] = broker
        # «Nicht mehr ignorieren» gehoert nur zu einer ignorierten Stelle.
        ignored = is_ignored(str(job.get("status") or ""))
        ignore = menu.addAction(
            "Nicht mehr ignorieren" if ignored else "Ignorieren"
        )
        ignore.setToolTip(
            "Die Stelle wieder als offen führen. Ihr Status wird neu "
            "bestimmt (passend oder nicht passend); eine vorhandene "
            "Bewerbung bleibt «beworben»."
            if ignored
            else "Die gewählten Stellen ausblenden."
        )
        actions["ignore"] = ignore
        menu.addSeparator()
        fetch = menu.addAction("Daten neu aus dem Internet holen")
        fetch.setToolTip(
            "Die Anzeige erneut bei der Quelle abrufen und die gespeicherten "
            "Angaben - Titel, Firma, Ort, Adresse, Pensum, Beschreibung, "
            "Kontakt - durch die neuen ersetzen."
        )
        actions["fetch"] = fetch
        if self._developer_options():
            # Nur nach fuenf Klicks auf das Logo: Texte fuer die KI.
            menu.addSeparator()
            developer = menu.addMenu("Entwickler")
            addresses = developer.addAction("Adressen prüfen")
            addresses.setToolTip(
                "Die gewählten Stellen als Text in die Zwischenablage legen: "
                "Anweisung an die KI und alle Angaben der Stellen. Im "
                "KI-Chat einfügen."
            )
            actions["dev_address"] = addresses
            salary_check = developer.addAction("Gehalt prüfen")
            salary_check.setToolTip(
                "Die gewählten Stellen als Text in die Zwischenablage legen: "
                "Anweisung an die KI, alle Angaben der Stellen und der Lohn "
                "aus der Software. Im KI-Chat einfügen."
            )
            actions["dev_salary"] = salary_check
        return menu, actions

    def show_salary(self, job: dict[str, Any]) -> None:
        """Was Sie für eine Stelle fordern können - mit beiden Ausbildungen.

        Oben steht der Betrag mit der Ausbildung aus dem Profil; dazu der
        Betrag, den dieselbe Stelle mit der Ausbildung ergäbe, die die Anzeige
        verlangt. Grundlage sind immer die Mediane des BFS, nie Zahlen aus dem
        Inserat.
        """
        profile = self.window.settings.profile()
        text = "\n".join(
            str(part)
            for part in (
                job.get("description"),
                job.get("title"),
                raw_text(job.get("raw")),
            )
            if part
        )
        title = str(job.get("title") or "")
        canton = _canton_of(job)
        pensum = str(job.get("workload") or "")
        options = salary_options(
            profile, title, text, canton=canton, pensum=pensum
        )
        # Geschlecht, Geburtsdatum, Aufrundung, Pensum und Kanton gelten für
        # beide Beträge. Der Lohn der Anzeige steht nur als Vergleich da.
        details = list(salary_details(profile, canton=canton, pensum=pensum))
        # Der Lohn der Stelle ohne Profil steht als Vergleich da, gleich vor
        # der Grundlage. Die Spalte «Lohn» und die Karte oben rechnen mit dem
        # eigenen Profil und runden auf.
        amount = job_level_wage(
            title, text, canton=canton, step=rounding_step(profile)
        )
        rows = [
            (
                "Lohn der Stelle",
                (
                    f"CHF {format_chf(amount)} – Median der Berufsgruppe ohne "
                    "Ihr Profil, auf die nächste Stufe gerundet. Die Spalte "
                    "«Lohn» rechnet wie der Betrag oben mit Ihrem Profil und "
                    "rundet auf."
                    if amount
                    else (
                        f"kein Betrag – {TRAINEE_HINT}"
                        if is_trainee(title)
                        else f"kein Betrag – {NO_GROUP_HINT}"
                    )
                ),
            )
        ]
        # Der Beleg: welche Zeile der Berufsliste oder welches Stichwort die
        # Gruppe bestimmt. So ist sichtbar, warum der Betrag so hoch ist.
        proof = group_proof(title, text)
        if proof["group"]:
            rows.append(
                (
                    "Berufsgruppe der Stelle",
                    f"{proof['label']} – Beleg {proof['detail']}",
                )
            )
        position = next(
            (
                number
                for number, (label, _value) in enumerate(details)
                if label == "Datengrundlage"
            ),
            len(details),
        )
        details = details[:position] + rows + details[position:]
        details = details + salary_comparison(
            profile, title, text, canton=canton, pensum=pensum
        )
        heading = str(job.get("title") or "Stelle")
        if job.get("company"):
            heading = f"{heading} – {job.get('company')}"
        note = salary_note(options, pensum)
        SalaryDialog(self, heading, options, details, note).exec()

    def show_address(self, job: dict[str, Any]) -> None:
        """Fenster «Adresse manuell pflegen» für eine Stelle öffnen."""
        job_id = str(job.get("id") or "")
        if not job_id:
            return
        row: dict[str, Any] = dict(job)
        get_job = getattr(self.window.store, "get_job", None)
        if callable(get_job):
            stored = get_job(job_id)
            if isinstance(stored, dict):
                row = stored
        candidates: list[dict[str, Any]] = []
        method = getattr(self.window.pipeline, "address_candidates", None)
        if callable(method):
            try:
                candidates = list(method(job_id) or [])
            except Exception:  # noqa: BLE001 - Fenster zeigt auch ohne Liste
                candidates = []
        label = " – ".join(
            part for part in (row.get("company"), row.get("title")) if part
        )
        dialog = AddressDialog(
            self,
            label=str(label),
            candidates=candidates,
            street=str(row.get("street") or ""),
            zip_code=str(row.get("zip") or ""),
            city=str(row.get("city") or ""),
            contact_street=str(row.get("contact_street") or ""),
            contact_zip=str(row.get("contact_zip") or ""),
            contact_city=str(row.get("contact_city") or ""),
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        save = getattr(self.window, "save_manual_address", None)
        if callable(save):
            save(job_id, values)

    def show_route(self, job: dict[str, Any]) -> None:
        """Google Maps mit der Route von der eigenen Adresse zur Stelle öffnen."""
        url = route_url(self.window.settings.profile(), job)
        if not url:
            QMessageBox.information(
                self,
                "Route anzeigen",
                "Für diese Stelle ist keine Adresse gespeichert. Mit «Daten neu "
                "aus dem Internet holen» lässt sie sich nachtragen.",
            )
            return
        self.window.open_url(url)

    def prepare(self) -> None:
        job = self._selected()
        if job is None:
            return
        self.window.prepare_application(str(job.get("id")))

    def auto_apply(self) -> None:
        """Alle Stellen prüfen; nach dem Anhaken Entwürfe anlegen."""
        # Der Knopf nimmt jede gespeicherte Stelle, nicht nur neu gefundene.
        audit = self.window.pipeline.auto_apply_audit(include_all=True)
        dialog = AutoApplyDialog(self, audit)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        job_ids = dialog.checked_jobs()
        if not job_ids:
            QMessageBox.information(
                self, "AutoBewerbung", "Es ist keine Stelle angehakt."
            )
            return

        def done(summary: Any) -> None:
            drafts = int(getattr(summary, "drafts", 0) or 0)
            errors = list(getattr(summary, "errors", []) or [])
            text = f"{drafts} Bewerbung(en) als Entwurf angelegt."
            if errors:
                text += "\n\nNicht erstellt:\n" + "\n".join(errors[:5])
            text += (
                "\n\nDie Entwürfe stehen im Mailkonto und sind vor dem Senden "
                "zu prüfen."
            )
            QMessageBox.information(self, "AutoBewerbung", text)

        self.window.run_task(
            lambda: self.window.pipeline.auto_apply_jobs(job_ids),
            done=done,
            busy=f"AutoBewerbung: {len(job_ids)} Entwurf/Entwürfe werden angelegt …",
        )

    def auto_prepare_enabled(self) -> bool:
        """Ist die AutoBewerbung global eingeschaltet?"""
        return self.window.settings.flag("automation.auto_prepare", False)

    def _auto_apply_menu(self, position: QPoint) -> None:
        """Rechtsklick auf «AutoBewerbung»: global ein- oder ausschalten."""
        menu = self.auto_menu()
        chosen = menu.exec(self.auto_apply_button.mapToGlobal(position))
        if chosen is None:
            return
        self.set_auto_prepare(not self.auto_prepare_enabled())

    def auto_menu(self) -> QMenu:
        """Menue des Knopfes; der Haken zeigt den Stand der Einstellungen."""
        enabled = self.auto_prepare_enabled()
        menu = QMenu(self)
        action = menu.addAction(
            "AutoBewerbung global ausschalten"
            if enabled
            else "AutoBewerbung global einschalten"
        )
        action.setCheckable(True)
        action.setChecked(enabled)
        action.setToolTip(
            "Schaltet die Einstellung «Bewerbungen automatisch vorbereiten» "
            "um. Der Haken zeigt den Stand."
        )
        self.auto_action = action
        return menu

    def set_auto_prepare(self, enabled: bool) -> None:
        """Die globale Automatik einschalten oder ausschalten."""
        page = getattr(self.window, "settings_page", None)
        if page is not None:
            # Die Seite kennt die Rueckfrage vor dem Einschalten.
            enabled = page.set_auto_prepare(enabled)
        else:
            self.window.settings.set("automation.auto_prepare", enabled)
            try:
                self.window.settings.save()
            except OSError:
                pass
            self.window.reload_settings()
        self.window.statusBar().showMessage(
            "AutoBewerbung global eingeschaltet."
            if enabled
            else "AutoBewerbung global ausgeschaltet.",
            6000,
        )

    def open_job(self) -> None:
        job = self._selected()
        if job is None:
            return
        apply_url = str(job.get("url") or "")
        if not apply_url:
            return
        self.window.open_url(apply_url)
        # Gleich nachsehen, ob die Anzeige noch existiert; abgelaufene
        # Stellen verschwinden damit ohne naechsten Suchlauf.
        self.window.check_expired(str(job.get("id") or ""))

    def show_new_jobs(self) -> None:
        """Die zuletzt gefundenen Stellen zeigen (aus der Übersicht)."""
        # Ausblendung und alle Spaltenfilter aus, damit der jüngste Zugang
        # vollständig ist.
        self.hide_brokers.setChecked(False)
        self._clear_all_column_filters()
        index = self.status.findData("neu")
        if index >= 0:
            self.status.setCurrentIndex(index)
        self.refresh()

    def clear_filters(self) -> None:
        """Alle Filter aus: die Stelle zeigt wieder alle gespeicherten Anzeigen."""
        self.search.clear()
        self.hide_brokers.setChecked(False)
        self._clear_all_column_filters()
        index = self.status.findData("")
        if index >= 0:
            self.status.setCurrentIndex(index)
        self.refresh()

    def show_passend_jobs(self) -> None:
        """Die passenden Stellen zeigen (aus der Übersicht)."""
        # Ausblendung aus, damit die Zahl der Übersicht aufgeht.
        self.hide_brokers.setChecked(False)
        self._clear_all_column_filters()
        index = self.status.findData("passend")
        if index >= 0:
            self.status.setCurrentIndex(index)
        self.refresh()

    def _search_clicked(self) -> None:
        """Ein Klick startet die Suche erst nach der Doppelklick-Zeit."""
        if self._suppress_search_click:
            # Das Loslassen des zweiten Klicks nach dem Doppelklick soll
            # keine zweite Suche starten.
            self._suppress_search_click = False
            return
        self._search_timer.start()

    def _full_search(self) -> None:
        """Doppelklick: alle gespeicherten Stellen ohne Begrenzung pruefen."""
        self._search_timer.stop()
        self._suppress_search_click = True
        QTimer.singleShot(
            QApplication.doubleClickInterval(),
            lambda: setattr(self, "_suppress_search_click", False),
        )
        self.window.run_full_search()

    def _search_menu(self, position: QPoint) -> None:
        """Rechtsklick auf «Jetzt Stellen suchen»: Suche und Adressen."""
        self._address_menu().exec(position)

    def _address_menu(self) -> QMenu:
        """Menü des Rechtsklicks; getrennt, damit es prüfbar bleibt."""
        menu = QMenu(self)
        full = menu.addAction("Alle Stellen suchen und Adressen prüfen")
        full.setStatusTip(
            "Wie ein Doppelklick auf den Knopf: prüft alle gespeicherten "
            "Stellen ohne Begrenzung – Kontaktdaten, Bewerbungsformular und "
            "abgelaufene Anzeigen."
        )
        full.triggered.connect(self.window.run_full_search)
        action = menu.addAction("Alle Adressen prüfen")
        action.setStatusTip(
            "Prüft Adressen und Ansprechpersonen aller gespeicherten Stellen "
            "(Anrede oder Vorname ist Pflicht), gleicht PLZ und Ort ab, holt "
            "fehlende Strassen aus dem Telefonbuch, rechnet den Arbeitsweg "
            "und ignoriert Stellen jenseits des eingestellten Arbeitswegs."
        )
        action.triggered.connect(self.window.complete_all_addresses)
        return menu

    def mark_broker(self) -> None:
        """Firmen der gewaehlten Stellen als Vermittler merken."""
        jobs = self._targets()
        if not jobs:
            return
        self._add_brokers([str(job.get("company") or "") for job in jobs])

    def _add_brokers(self, new_names: list[str]) -> tuple[list[str], int]:
        """Firmennamen zur Liste «Jobvermittler» hinzufügen.

        Rueckgabe: die wirklich ergaenzten Namen und die Zahl der bereits
        eingetragenen. Doppelte (auch in anderer Schreibweise) bleiben weg;
        die Einstellungen werden sofort gespeichert.
        """
        names = self.window.settings.job_brokers()
        known = {normalize(name) for name in names}
        added: list[str] = []
        skipped = 0
        for raw in new_names:
            company = " ".join(str(raw or "").split())
            if not company:
                continue
            key = normalize(company)
            if key in known:
                skipped += 1
                continue
            known.add(key)
            names.append(company)
            added.append(company)
        if not added:
            self.window.statusBar().showMessage(
                "Bereits als Jobvermittler eingetragen – nichts geändert.", 6000
            )
            return [], skipped
        self.window.settings.set("search.job_brokers", names)
        try:
            self.window.settings.save()
        except OSError as exc:
            QMessageBox.warning(
                self, "Jobvermittler", f"Einstellungen nicht schreibbar: {exc}"
            )
            return [], skipped
        page = getattr(self.window, "settings_page", None)
        if page is not None:
            page.reload_brokers()
        self.refresh()
        message = f"{len(added)} als Jobvermittler eingetragen: {', '.join(added)}"
        if skipped:
            message += f" ({skipped} bereits vorhanden)"
        self.window.statusBar().showMessage(message, 8000)
        return added, skipped

    def offer_new_brokers(self, candidates: list[str] | None) -> int:
        """Nach dem Suchlauf neue Jobvermittler zum Anhaken anbieten.

        Nur die Firmen, die noch nicht in der Liste stehen. Ohne Kandidaten
        erscheint kein Fenster. Rueckgabe: Zahl der uebernommenen Firmen.
        """
        known = self.window.settings.job_brokers()
        blocked = {normalize(name) for name in known}
        fresh: list[str] = []
        for raw in candidates or []:
            company = " ".join(str(raw or "").split())
            key = normalize(company)
            if not company or not key or key in blocked:
                continue
            blocked.add(key)
            fresh.append(company)
        if not fresh:
            return 0
        dialog = BrokerCandidatesDialog(self, fresh)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return 0
        chosen = dialog.selected()
        if not chosen:
            return 0
        added, _skipped = self._add_brokers(chosen)
        return len(added)

    def toggle_ignore(self) -> None:
        """Ignorieren - oder die Ignoranz gewaehlter Stellen zuruecknehmen."""
        jobs = self._targets()
        if not jobs:
            return
        if all(is_ignored(str(job.get("status") or "")) for job in jobs):
            self.unignore(jobs)
        else:
            self.ignore()

    def unignore(self, jobs: list[dict[str, Any]]) -> None:
        """Die Ignoranz der uebergebenen Stellen zuruecknehmen."""
        ids = [str(job.get("id") or "") for job in jobs if job.get("id")]
        if not ids:
            return
        self.window.unignore_jobs(ids)

    def ignore(self) -> None:
        # Angehakte Stellen zuerst; ohne Haekchen gelten die gewaehlten Zeilen.
        jobs = self._targets()
        if not jobs:
            return
        if len(jobs) == 1:
            question = (
                f"„{jobs[0].get('title')}“ ausblenden? Es wird keine Bewerbung "
                "vorbereitet."
            )
        else:
            question = (
                f"{len(jobs)} Stellen ausblenden? Es wird keine Bewerbung "
                "vorbereitet."
            )
        answer = QMessageBox.question(self, "Stellen ignorieren", question)
        if answer != QMessageBox.Yes:
            return
        for job in jobs:
            self.window.store.update_job(str(job.get("id")), status="ignoriert")
            self.window.store.log(
                "stelle",
                f"Ignoriert: {job.get('title')} bei {job.get('company')}",
            )
        self.refresh()
        self.window.refresh_all()
