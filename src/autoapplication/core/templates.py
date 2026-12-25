"""Bewerbungsvorlagen: Auswahl nach Stichworten und Text mit Platzhaltern."""

from __future__ import annotations

import hashlib
import json
import logging
import re
import shutil
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from .matching import required_languages
from .models import Job
from .text import (
    ausbildung_sentence,
    career_lines,
    career_tasks,
    experience_sentence,
    format_date,
    has_term,
    job_requirements_section,
    normalize,
    requirement_sentence,
    salutation,
    short_job_title,
    source_label,
    split_terms,
    station_ended,
    werdegang_values,
)

log = logging.getLogger(__name__)

FOLLOW_UP_ID = "nachfassen"
# Fassung der Standardvorlagen. Steht in der Datei eine aeltere Fassung,
# werden die mitgelieferten Vorlagen nachgezogen (Revision je Vorlage).
TEMPLATES_VERSION = 15
# Ab dieser Revision laesst sich erkennen, ob ein Text bearbeitet wurde.
PREVIOUS_REVISION = 14


def _ss(value: str) -> str:
    """Immer «ss» statt «ß» - auch bei selbst bearbeiteten Vorlagen."""
    return str(value).replace("ß", "ss")


@dataclass
class Template:
    id: str
    name: str
    description: str = ""
    keywords: list[str] = field(default_factory=list)
    subject: str = ""
    body: str = ""
    follow_up: bool = False
    # Auffangvorlage: greift, wenn keine andere Vorlage genug Stichworte hat.
    fallback: bool = False
    revision: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": _ss(self.name),
            "description": _ss(self.description),
            "keywords": [_ss(item) for item in self.keywords],
            "subject": _ss(self.subject),
            "body": _ss(self.body),
            "follow_up": self.follow_up,
            "fallback": self.fallback,
            "revision": self.revision,
        }


def data_directory() -> Path:
    return Path(__file__).resolve().parent.parent / "data"


def default_templates_path() -> Path:
    return data_directory() / "templates.json"


def load_defaults() -> list[Template]:
    path = default_templates_path()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:  # pragma: no cover - Paketfehler
        log.error("Vorlagen im Programm fehlen: %s", exc)
        return []
    return _parse(payload)


def _parse(payload: Any) -> list[Template]:
    if isinstance(payload, dict):
        entries = payload.get("templates") or []
    else:
        entries = payload or []
    templates: list[Template] = []
    seen: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        identifier = str(entry.get("id") or "").strip()
        if not identifier or identifier in seen:
            continue
        seen.add(identifier)
        keywords = entry.get("keywords") or []
        if isinstance(keywords, str):
            keywords = split_terms(keywords)
        templates.append(
            Template(
                id=identifier,
                name=_ss(str(entry.get("name") or identifier)),
                description=_ss(str(entry.get("description") or "")),
                keywords=[
                    _ss(str(item).strip())
                    for item in keywords
                    if str(item).strip()
                ],
                subject=_ss(str(entry.get("subject") or "")),
                body=_ss(str(entry.get("body") or "")),
                follow_up=bool(entry.get("follow_up")),
                fallback=bool(entry.get("fallback")),
                revision=_revision(entry.get("revision")),
            )
        )
    return templates


def _revision(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _version(payload: Any) -> int:
    if isinstance(payload, dict):
        return _revision(payload.get("version") or 1) or 1
    return 1


def save_templates(path: Path, templates: list[Template]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": TEMPLATES_VERSION,
        "templates": [item.to_dict() for item in templates],
    }
    temporary = path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    temporary.replace(path)


def load_templates(path: Path) -> list[Template]:
    """Vorlagen des Benutzers; beim ersten Start aus dem Programm kopiert."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        source = default_templates_path()
        try:
            shutil.copyfile(source, path)
        except OSError:
            templates = load_defaults()
            save_templates(path, templates)
            return templates
    version = TEMPLATES_VERSION
    raw = ""
    try:
        raw = path.read_text(encoding="utf-8")
        payload = json.loads(raw)
        templates = _parse(payload)
        version = _version(payload)
    except (OSError, ValueError) as exc:
        log.warning("Vorlagen nicht lesbar (%s) - Standardvorlagen", exc)
        templates = load_defaults()
    templates = templates or load_defaults()
    # Ein «ß» in der Datei wird beim naechsten Speichern zu «ss».
    changed = _upgrade(templates) or "ß" in raw
    if version < TEMPLATES_VERSION:
        changed = _refresh_defaults(templates) or changed
    if changed:
        try:
            save_templates(path, templates)
        except OSError as exc:
            log.warning("Vorlagen nicht speicherbar: %s", exc)
    return templates


def _fingerprint(body: str) -> str:
    return hashlib.sha256(body.strip().encode("utf-8")).hexdigest()[:16]


def _previous_bodies() -> dict[str, str]:
    """Pruefsummen der Texte aus der vorigen Fassung, je Vorlage."""
    try:
        payload = json.loads(default_templates_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):  # pragma: no cover - Paketfehler
        return {}
    return dict(payload.get("previous_bodies") or {})


def _refresh_defaults(templates: list[Template]) -> bool:
    """Veraltete Standardvorlagen ersetzen und neue dazunehmen.

    Eigene Vorlagen bleiben unangetastet. Eine Standardvorlage der vorigen
    Fassung wird nur ersetzt, wenn ihr Text unveraendert ist; Stichworte, Name
    und Betreff bleiben dabei, wie sie eingestellt sind.
    """
    defaults = load_defaults()
    previous = _previous_bodies()
    by_id = {template.id: template for template in defaults}
    changed = False
    for index, template in enumerate(templates):
        shipped = by_id.get(template.id)
        if shipped is not None and template.revision < shipped.revision:
            changed = True
            if template.revision < PREVIOUS_REVISION:
                templates[index] = shipped
                continue
            if previous.get(template.id) == _fingerprint(template.body):
                template.body = shipped.body
            else:
                log.info("Vorlage %s ist bearbeitet und bleibt.", template.id)
            template.revision = shipped.revision
    known = {template.id for template in templates}
    for shipped in defaults:
        if shipped.id not in known:
            templates.append(shipped)
            changed = True
    return changed


def _upgrade(templates: list[Template]) -> bool:
    """Bestehende Vorlagen nachziehen (Anrede-Platzhalter, Branchen-Strenge)."""
    broad = {"Produktion", "Montage", "Maschinenbedienung"}
    # Frueher standen die Sprachen fest im Text. Jetzt kommen sie aus der
    # Sprachtabelle des Profils; eigene Texte bleiben sonst unangetastet.
    legacy = (
        "Deutsch ist meine Muttersprache; Englisch und Französisch spreche "
        "und schreibe ich gut."
    )
    training = (
        "Ich bin geduldig, gut organisiert und sprachlich sicher: " + legacy
    )
    administration = (
        "Büroarbeit, Korrespondenz in Deutsch, Englisch und Französisch "
        "sowie der sichere Umgang mit IT-Systemen gehören zu meinem Alltag."
    )
    # Frueher stand im Brief fest, es gebe keine Ausbildung. Jetzt nennt
    # {ausbildung} die Ausbildung aus dem Profil - auch in alten Kopien.
    no_education = (
        "Eine kaufmännische Ausbildung habe ich nicht abgeschlossen; ist sie "
        "für diese Stelle erforderlich, bin ich gerne bereit, eine "
        "entsprechende Ausbildung zu absolvieren.",
        "Eine abgeschlossene kaufmännische Ausbildung habe ich nicht; "
        "verlangt die Stelle eine Ausbildung oder Weiterbildung, bin ich "
        "jederzeit bereit, diese zu absolvieren.",
        "Eine Ausbildung im Personalbereich habe ich nicht; ist sie "
        "erforderlich, bin ich bereit, eine entsprechende Ausbildung zu "
        "absolvieren.",
        "Ist eine Ausbildung erforderlich, absolviere ich sie gerne.",
        "Eine Ausbildung in diesem Bereich habe ich nicht; verlangt die "
        "Stelle eine, bin ich jederzeit bereit, eine zu absolvieren.",
        "Eine handwerkliche Ausbildung habe ich nicht; verlangt die Stelle "
        "eine Ausbildung oder einen Kurs, bin ich bereit, diese zu "
        "absolvieren und mich voll einzusetzen.",
        "Ist eine Ausbildung oder ein Kurs erforderlich, absolviere ich ihn "
        "gerne.",
        "Eine Ausbildung im Sicherheitsbereich habe ich nicht; wird sie für "
        "die Stelle verlangt, bin ich gerne bereit, eine Ausbildung zu "
        "absolvieren und die erforderlichen Ausweise zu erwerben.",
        "In Küche und Service arbeite ich mich gründlich ein; ist eine "
        "Ausbildung oder ein Kurs erforderlich, bin ich bereit, diese zu "
        "absolvieren.",
        "Eine Ausbildung im Gastgewerbe habe ich nicht; wird sie verlangt, "
        "bin ich bereit, eine zu absolvieren.",
        "Eine landwirtschaftliche Ausbildung habe ich nicht; verlangt die "
        "Stelle eine Ausbildung oder einen Kurs, bin ich jederzeit bereit, "
        "diese zu absolvieren.",
        "Eine Ausbildung im Gesundheitsbereich habe ich nicht; wird sie für "
        "diese Stelle verlangt, bin ich jederzeit bereit, eine Ausbildung zu "
        "absolvieren und mich mit vollem Einsatz einzubringen.",
        "Eine Ausbildung im sozialen Bereich habe ich nicht; verlangt die "
        "Stelle eine, bin ich gerne bereit, eine Ausbildung zu absolvieren.",
        "Eine pädagogische Ausbildung habe ich nicht; wird sie verlangt, bin "
        "ich bereit, eine Ausbildung zu absolvieren.",
        "Eine Ausbildung im Marketing habe ich nicht; wird sie verlangt, bin "
        "ich bereit, eine zu absolvieren.",
        "Ist für die Stelle eine Ausbildung oder Weiterbildung erforderlich, "
        "bin ich jederzeit bereit, diese zu absolvieren.",
        "Ist für die Stelle eine Ausbildung oder ein Kurs erforderlich, bin "
        "ich gerne bereit, diese zu absolvieren.",
        "Neue Werkzeuge, Maschinen und Abläufe eigne ich mir schnell an; ist "
        "eine Ausbildung oder ein Kurs erforderlich, bin ich bereit, diese zu "
        "absolvieren.",
        "In neue Anlagen und Steuerungen arbeite ich mich gründlich ein; eine "
        "entsprechende Ausbildung oder Schulung absolviere ich gerne.",
        "Ist eine Ausbildung oder ein Kurs in Qualitätssicherung "
        "erforderlich, bin ich bereit, diese zu absolvieren.",
    )
    changed = False
    for template in templates:
        body = template.body
        if template.id != "ausbildung":
            for sentence in no_education:
                body = body.replace(sentence, "{ausbildung}")
        body = body.replace(
            training,
            "Ich bin geduldig und gut organisiert.{sprachkenntnisse}",
        )
        body = body.replace(
            administration,
            "Büroarbeit, Korrespondenz und der sichere Umgang mit "
            "IT-Systemen gehören zu meinem Alltag.{sprachkenntnisse}",
        )
        body = body.replace(legacy, "{sprachkenntnisse}")
        if body != template.body:
            template.body = body
            changed = True
        if (
            "{anrede}" not in template.body
            and template.body.lstrip().startswith("Sehr geehrte Damen und Herren")
        ):
            template.body = template.body.replace(
                "Sehr geehrte Damen und Herren", "{anrede}", 1
            )
            changed = True
        if template.id == "lager":
            kept = [keyword for keyword in template.keywords if keyword not in broad]
            if kept != template.keywords:
                template.keywords = kept
                changed = True
    return changed


def vocabulary(templates: list[Template]) -> list[str]:
    """Alle Stichworte der Vorlagen (ohne Nachfrage-Vorlage)."""
    terms: list[str] = []
    seen: set[str] = set()
    for template in templates:
        if template.follow_up or template.fallback:
            continue
        for keyword in template.keywords:
            key = normalize(keyword)
            if key and key not in seen:
                seen.add(key)
                terms.append(keyword)
    return terms


def score_template(template: Template, job: Job, keywords: list[str]) -> tuple[int, list[str]]:
    """Wie viele Stichworte der Vorlage passen zu dieser Stelle?"""
    haystack = f"{job.title} {job.description} {job.keyword_text()} {job.company} {' '.join(keywords)}"
    matched: list[str] = []
    for keyword in template.keywords:
        if has_term(haystack, keyword):
            matched.append(keyword)
    return len(matched), matched


def choose_template(
    templates: list[Template],
    job: Job,
    keywords: list[str],
    min_score: int = 2,
) -> tuple[Template | None, int, list[str]]:
    """Beste Vorlage waehlen; sonst die Allgemeine Vorlage.

    Verlangt mindestens ``min_score`` passende Stichworte, damit nicht eine
    fremde Branche zufaellig bedient wird. Gibt es keine ausreichende Passung,
    greift die Auffangvorlage (falls vorhanden) - so entsteht fuer jede Stelle
    ein Anschreiben.
    """
    best: Template | None = None
    best_rank = 0
    best_score = 0
    best_matches: list[str] = []
    best_title_hits: list[str] = []
    for template in templates:
        if template.follow_up or template.fallback:
            continue
        score, matched = score_template(template, job, keywords)
        title_hits = [item for item in matched if has_term(job.title, item)]
        rank = score + len(title_hits)  # Treffer im Titel wiegen doppelt
        if rank > best_rank:
            best, best_rank, best_score, best_matches = (
                template,
                rank,
                score,
                matched,
            )
            best_title_hits = title_hits
    needed = max(1, int(min_score))
    # Ohne Treffer im Titel nur bei deutlich mehr Stichworten im Text: so
    # entstehen keine Bewerbungen fuer fremde Branchen.
    enough = best is not None and best_score >= needed
    if enough and not best_title_hits and best_score < needed + 1:
        enough = False
    if not enough:
        general = fallback_template(templates)
        if general is not None:
            return general, 0, []
        return None, best_score, best_matches
    return best, best_score, best_matches


def fallback_template(templates: list[Template]) -> Template | None:
    """Allgemeine Vorlage, die ohne passende Stichworte greift."""
    for template in templates:
        if template.fallback and not template.follow_up:
            return template
    return None


def follow_up_template(templates: list[Template]) -> Template | None:
    for template in templates:
        if template.follow_up:
            return template
    return None


class _SafeDict(dict[str, str]):
    def __missing__(self, key: str) -> str:  # pragma: no cover - Platzhalter
        return ""


def render(text: str, values: dict[str, Any]) -> str:
    """Platzhalter wie {firma} einsetzen; unbekannte bleiben leer."""
    safe = _SafeDict({key: str(value or "") for key, value in values.items()})
    try:
        return text.format_map(safe)
    except (ValueError, IndexError, KeyError):
        return text


def _join_language_names(names: list[str]) -> str:
    """Sprachnamen als «A», «A und B» oder «A, B und C»."""
    if len(names) <= 1:
        return names[0] if names else ""
    if len(names) == 2:
        return f"{names[0]} und {names[1]}"
    return ", ".join(names[:-1]) + " und " + names[-1]


def _language_entries(profile: dict[str, Any]) -> list[dict[str, str]]:
    """Sprachen mit Niveau aus dem Profil, auch aus aelteren Zeichenketten."""
    raw = profile.get("sprachen_liste")
    if isinstance(raw, list):
        entries = [
            {
                "sprache": str(entry.get("sprache") or "").strip(),
                "niveau": str(entry.get("niveau") or "").strip(),
            }
            for entry in raw
            if isinstance(entry, dict)
        ]
        entries = [entry for entry in entries if entry["sprache"]]
        if entries:
            return entries
    text = str(profile.get("sprachen") or "").strip()
    pairs = re.findall(r"([^,()]+?)\s*\(([^()]*)\)", text)
    if pairs:
        return [
            {"sprache": name.strip(), "niveau": level.strip()}
            for name, level in pairs
            if name.strip()
        ]
    return [
        {"sprache": part.strip(), "niveau": ""}
        for part in text.split(",")
        if part.strip()
    ]


def language_sentence(entries: list[dict[str, str]]) -> str:
    """Ein natuerlicher Satz aus Sprachen und Niveaus.

    Gleiche Niveaus werden zusammengefasst, damit nicht jede Sprache einzeln
    aufgezaehlt wird: «Ich spreche Deutsch als Muttersprache, Englisch auf
    gutem Niveau und Franzoesisch auf Grundkenntnisniveau.»
    """
    groups: dict[str, list[str]] = {}
    qualifiers: dict[str, str] = {}
    for entry in entries:
        name = str(entry.get("sprache") or "").strip()
        if not name:
            continue
        level = str(entry.get("niveau") or "").strip()
        folded = normalize(level)
        if "muttersprach" in folded or "native" in folded:
            key, qualifier = "muttersprache", "als Muttersprache"
        elif any(
            word in folded
            for word in ("sehr gut", "ausgezeichnet", "perfekt", "c1", "c2")
        ):
            key, qualifier = "sehr gut", "auf sehr gutem Niveau"
        elif any(
            word in folded
            for word in ("grundkenntnis", "anfang", "elementar", "a1", "a2")
        ):
            key, qualifier = "grundkenntnisse", "auf Grundkenntnisniveau"
        elif "fliessend" in folded:
            key, qualifier = "fliessend", "fliessend"
        elif "verhandlungssicher" in folded:
            key, qualifier = "verhandlungssicher", "verhandlungssicher"
        elif any(
            word in folded for word in ("gut", "kommunikation", "b1", "b2")
        ):
            key, qualifier = "gut", "auf gutem Niveau"
        elif folded:
            key, qualifier = f"niveau:{folded}", f"auf Niveau {level}"
        else:
            key, qualifier = "", ""
        groups.setdefault(key, []).append(name)
        qualifiers.setdefault(key, qualifier)
    phrases: list[str] = []
    for key, names in groups.items():
        phrase = _join_language_names(names)
        qualifier = qualifiers.get(key, "")
        phrases.append(f"{phrase} {qualifier}".strip())
    if not phrases:
        return ""
    return "Ich spreche " + _join_language_names(phrases) + "."


def _spaced(sentence: str) -> str:
    """Satz zum Anhaengen an den vorigen; leer bleibt leer."""
    return f" {sentence}" if sentence else ""


def context_for(
    profile: dict[str, Any],
    job: Job | None = None,
    *,
    day: date | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Werte fuer die Platzhalter in Betreff und Text."""
    day = day or date.today()
    language_entries = _language_entries(profile)
    if job is not None:
        # Im Brief nur Sprachen, die die Stelle tatsaechlich fordert.
        language_entries = required_languages(job, language_entries)
    language_text = " ".join(
        (
            f"{entry['sprache']} ({entry['niveau']})"
            if entry["niveau"]
            else entry["sprache"]
        )
        for entry in language_entries
    )
    values: dict[str, Any] = {
        "vorname": profile.get("vorname", ""),
        "nachname": profile.get("nachname", ""),
        "strasse": profile.get("strasse", ""),
        "plz": profile.get("plz", ""),
        "wohnort": profile.get("wohnort", ""),
        "telefon": profile.get("telefon", ""),
        "email": profile.get("email", ""),
        "erfahrung": profile.get("erfahrung_jahre", ""),
        # Stationen aus dem Werdegang: {stationen}, {werdegang}, {letzte_stelle}.
        **werdegang_values(profile),
        # Ganzer Satz mit fuehrendem Leerzeichen, leer ohne Angabe.
        "berufserfahrung": _spaced(
            experience_sentence(profile.get("erfahrung_jahre", ""))
        ),
        # Kernaufgaben der juengsten Stationen, passend zur Anzeige.
        "aufgaben": _spaced(
            career_tasks(
                profile.get("werdegang"),
                f"{job.title} {job.description} {job.keyword_text()}"
                if job is not None
                else "",
            )
        ),
        # Ausbildung aus den Haekchen im Werdegang: {ausbildung}.
        "ausbildung": ausbildung_sentence(profile, job),
        "verfuegbar": profile.get("verfuegbar", ""),
        "interessen": profile.get("interessen", ""),
        "faehigkeiten": profile.get("faehigkeiten", ""),
        "sprachen": language_text,
        "sprachkenntnisse": (
            " " + language_sentence(language_entries)
            if language_entries
            else ""
        ),
        "datum": day.strftime("%d.%m.%Y"),
        "anrede": "Sehr geehrte Damen und Herren",
        "ansprechperson": "",
        "firma": "",
        "titel": "",
        "ort": "",
        "pensum": "",
        "stellen_id": "",
        "quelle": "ostjob.ch",
        "bewerbungsdatum": "",
        "tage": "",
    }
    if job is not None:
        values.update(
            {
                "firma": job.company,
                # Pensum und Gendermarken («(m/w/d)», «(alle)», «80-100%»)
                # stehen nie in Mail oder Anschreiben.
                "titel": short_job_title(job.title),
                "ort": job.city,
                "pensum": job.workload,
                "stellen_id": job.source_id,
                "quelle": source_label(job.source) or "ostjob.ch",
                "anrede": salutation(job.contact_name),
                "ansprechperson": job.contact_name,
            }
        )
        # Ganzer Satz mit fuehrendem Leerzeichen, damit die Vorlage ihn direkt
        # an den vorigen Satz haengen kann; ohne Beschreibung bleibt er leer.
        # Der Satz nennt die Anzeige selbst, ohne mit einem Verweis wie «Dort»
        # auf die Einleitung zu zeigen - der Brief nennt sie schon einmal.
        requirements, kind = job_requirements_section(job.description)
        # Die Fähigkeiten aus dem Profil beziehen sich auf die Anforderungen.
        sentence = requirement_sentence(
            requirements, kind, profile.get("faehigkeiten", "")
        )
        values["anforderungen"] = f" {sentence}" if sentence else ""
    else:
        values["anforderungen"] = ""
    if extra:
        values.update({key: str(value) for key, value in extra.items()})
    return values


# Der Satz setzt fruehere Stellen voraus; ohne Werdegang faellt er weg.
_KNOWN_FROM_JOBS = (
    "Die Anforderungen Ihrer Ausschreibung kenne ich aus meinen früheren "
    "Stellen, soweit sie zu meinen damaligen Aufgaben gehörten."
)


def fit_to_career(
    text: str, values: dict[str, Any], profile: dict[str, Any]
) -> str:
    """Vorlage an den Werdegang des Benutzers anpassen.

    Ohne Werdegang fallen die Saetze ueber Stationen weg; sonst stuende
    «Heute arbeite ich als . Meine bisherigen Stationen: .» im Anschreiben.
    Ist die juengste Station beendet, heisst es «Zuletzt arbeitete ich».
    """
    for key in ("letzte_stelle", "stationen", "werdegang"):
        if not str(values.get(key) or "").strip():
            text = re.sub(
                r"[^.!?\n]*\{" + key + r"\}[^.!?\n]*(?:[.!?]|$)",
                "",
                text,
                flags=re.MULTILINE,
            )
    lines = career_lines(profile.get("werdegang"))
    if not lines:
        text = text.replace(_KNOWN_FROM_JOBS, "")
        text = text.replace("Diese Erfahrung möchte ich", "Ich möchte mich")
        text = text.replace("um meine Erfahrung in", "um mich in")
    elif station_ended(lines[0]):
        text = text.replace(
            "Heute arbeite ich als {letzte_stelle}",
            "Zuletzt arbeitete ich als {letzte_stelle}",
        )
    if not str(values.get("erfahrung") or "").strip():
        text = text.replace("{erfahrung} Jahre Erfahrung", "Erfahrung")
    return text


def render_mail(
    template: Template,
    profile: dict[str, Any],
    job: Job | None,
    *,
    day: date | None = None,
    extra: dict[str, Any] | None = None,
) -> tuple[str, str]:
    values = context_for(profile, job, day=day, extra=extra)
    subject = re.sub(r"\s+", " ", render(template.subject, values)).strip()
    # Ohne Namen im Profil bleibt sonst ein Strich am Ende des Betreffs stehen.
    subject = re.sub(r"[\s\u2013-]+$", "", subject).strip()
    body = render(fit_to_career(template.body, values, profile), values).strip()
    # Leere Platzhalter duerfen keinen Einzug am Absatzanfang hinterlassen;
    # am Absatzende bleibt sonst ein Leerzeichen vor der Leerzeile stehen.
    body = re.sub(r"(?m)^[ \t]+", "", body)
    body = re.sub(r"(?m)[ \t]+$", "", body)
    # Fehlt ein Wert mitten im Satz, bleibt sonst ein doppeltes Leerzeichen
    # stehen - etwa «Ich bin  verfügbar», wenn keine Verfuegbarkeit im Profil
    # steht. Die Woerter selbst bleiben unveraendert.
    body = re.sub(r"[ \t]{2,}", " ", body)
    if not str(values.get("werdegang") or "").strip():
        # Weggefallene Absaetze hinterlassen keine Luecke.
        body = re.sub(r"\n{3,}", "\n\n", body)
    return subject, body


def describe(template: Template | None, matches: list[str] | None = None) -> str:
    if template is None:
        return "keine passende Vorlage"
    if matches:
        return f"{template.name} ({', '.join(matches[:4])})"
    return template.name


def application_date_label(value: str | None) -> str:
    return format_date(value)
