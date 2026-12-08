"""Aus einer Antwort die naechsten Schritte lesen.

Eine Einladung nennt meist Termin, Uhrzeit, Ort oder Videolink, eine
Ansprechperson und die Unterlagen, die mitzubringen sind. Bisher musste das
alles von Hand aus der Mail gesucht werden. Hier wird es erkannt - aber
bewusst nur als Vorschlag: gespeichert oder in den Kalender geschrieben wird
erst nach der Bestaetigung im Fenster.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Iterable

from .text import strip_html

MONTHS = {
    "januar": 1,
    "februar": 2,
    "maerz": 3,
    "märz": 3,
    "april": 4,
    "mai": 5,
    "juni": 6,
    "juli": 7,
    "august": 8,
    "september": 9,
    "oktober": 10,
    "november": 11,
    "dezember": 12,
}

_DATE_DOT = re.compile(r"\b(\d{1,2})\.\s?(\d{1,2})\.\s?(\d{2,4})\b")
_DATE_WORD = re.compile(
    r"\b(\d{1,2})\.?\s+(Januar|Februar|März|Maerz|April|Mai|Juni|Juli|"
    r"August|September|Oktober|November|Dezember)\s*(\d{4})?\b",
    re.IGNORECASE,
)
# «14:00» und «14.00 Uhr» sind Uhrzeiten; «20.12.2026» ist ein Datum und
# darf nicht als 20:12 gelesen werden.
_TIME = re.compile(r"\b(\d{1,2}):(\d{2})(?:\s*Uhr)?\b")
_TIME_DOT = re.compile(r"\b(\d{1,2})\.(\d{2})\s*Uhr\b")
_HOUR = re.compile(r"\b(\d{1,2})\s*Uhr\b", re.IGNORECASE)
_DEADLINE = re.compile(
    r"\b(?:bis(?:\s+(?:zum|spätestens|spaetestens))?|Frist(?:\s+bis)?|"
    r"melden Sie sich bis|Bewerbung bis)\s*[:\-]?\s*"
    r"(\d{1,2})\.\s?(\d{1,2})\.\s?(\d{2,4})",
    re.IGNORECASE,
)
_LABELED = re.compile(
    r"^(?:Ort|Adresse|Standort|Treffpunkt|Besuchsadresse|Eingang)\s*[:\-]\s*"
    r"(.{3,90})$",
    re.IGNORECASE | re.MULTILINE,
)
_VIDEO = re.compile(
    r"https?://[^\s<>\"']*(?:zoom\.us|teams\.microsoft|meet\.google|"
    r"webex\.com|whereby\.com|jitsi|bluejeans)[^\s<>\"']*",
    re.IGNORECASE,
)
_CONTACT = re.compile(
    r"(?:Ansprechperson|Ansprechpartner(?:in)?|Ihre Ansprechpartner(?:in)?|"
    r"Kontakt(?:person)?|Sie sprechen mit)\s*[:\-]?\s*"
    r"((?:Herr|Frau|Hr\.|Fr\.)[^\S\n]+[A-ZÄÖÜ][\wäöüß'\-]+"
    r"(?:[^\S\n]+[A-ZÄÖÜ][\wäöüß'\-]+)?)",
    re.IGNORECASE,
)
_CONTACT_NAME = re.compile(
    r"\b((?:Herr|Frau)[^\S\n]+[A-ZÄÖÜ][\wäöüß'\-]+"
    r"(?:[^\S\n]+[A-ZÄÖÜ][\wäöüß'\-]+)?)"
)
_DOCUMENTS = re.compile(
    r"\b(Lebenslauf|CV|Zeugnisse?|Diplome?|Zertifikate?|Referenzen?|"
    r"Arbeitsbewilligung|Ausweis|Ausweiskopie|Portfolio|Arbeitsproben?|"
    r"Motivationsschreiben|Unterlagen)\b",
    re.IGNORECASE,
)
_DOC_SENTENCE = re.compile(
    r"(?:mitbringen|bringen Sie|nehmen Sie|legen Sie|senden Sie|schicken Sie|"
    r"erwarten wir|benötigen wir|benoetigen wir|bitte)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class NextSteps:
    """Erkannte Angaben einer Einladung - als Vorschlag."""

    start: str = ""  # ISO, lokal: 2026-12-12T14:00
    time_text: str = ""
    location: str = ""
    video_url: str = ""
    contact: str = ""
    documents: tuple[str, ...] = ()
    deadline: str = ""  # ISO-Datum
    evidence: tuple[str, ...] = ()

    @property
    def found(self) -> bool:
        return bool(self.start or self.location or self.video_url or self.documents or self.deadline)

    @property
    def when_text(self) -> str:
        moment = self.moment()
        if moment is None:
            return ""
        return moment.strftime("%d.%m.%Y %H:%M")

    def moment(self) -> datetime | None:
        if not self.start:
            return None
        try:
            return datetime.fromisoformat(self.start)
        except ValueError:
            return None

    def as_dict(self) -> dict[str, Any]:
        return {
            "start": self.start,
            "time_text": self.time_text,
            "location": self.location,
            "video_url": self.video_url,
            "contact": self.contact,
            "documents": list(self.documents),
            "deadline": self.deadline,
            "evidence": list(self.evidence),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "NextSteps":
        data = data or {}
        documents = data.get("documents") or []
        evidence = data.get("evidence") or []
        return cls(
            start=str(data.get("start") or ""),
            time_text=str(data.get("time_text") or ""),
            location=str(data.get("location") or ""),
            video_url=str(data.get("video_url") or ""),
            contact=str(data.get("contact") or ""),
            documents=tuple(str(item) for item in documents if item),
            deadline=str(data.get("deadline") or ""),
            evidence=tuple(str(item) for item in evidence if item),
        )


def _year(value: str) -> int:
    year = int(value)
    return year + 2000 if year < 100 else year


def _valid(year: int, month: int, day: int) -> bool:
    try:
        date(year, month, day)
    except ValueError:
        return False
    return True


def find_date(text: str, reference: date | None = None) -> str:
    """Erstes Datum im Text als ISO-Datum; ohne Jahr gilt das laufende."""
    today = reference or date.today()
    # Alle Daten sammeln und das erste im Text nehmen: eine Frist am Ende
    # («bis 20.12.2026») darf den Termin am Anfang nicht verdraengen.
    candidates: list[tuple[int, str]] = []
    for match in _DATE_DOT.finditer(text):
        day, month, year = int(match.group(1)), int(match.group(2)), _year(match.group(3))
        if _valid(year, month, day):
            candidates.append((match.start(), date(year, month, day).isoformat()))
    for match in _DATE_WORD.finditer(text):
        day = int(match.group(1))
        month = MONTHS.get(match.group(2).lower())
        if month is None:
            continue
        year = int(match.group(3)) if match.group(3) else today.year
        if _valid(year, month, day):
            candidate = date(year, month, day)
            # Ein Datum ohne Jahr, das schon vorbei ist, meint das naechste Jahr.
            if not match.group(3) and candidate < today - timedelta(days=30):
                candidate = date(year + 1, month, day)
            candidates.append((match.start(), candidate.isoformat()))
    if not candidates:
        return ""
    return min(candidates, key=lambda item: item[0])[1]


def find_time(text: str) -> str:
    """Uhrzeit als HH:MM; «14 Uhr» zaehlt auch."""
    for pattern in (_TIME, _TIME_DOT):
        for match in pattern.finditer(text):
            hour, minute = int(match.group(1)), int(match.group(2))
            if hour <= 23 and minute <= 59:
                return f"{hour:02d}:{minute:02d}"
    for match in _HOUR.finditer(text):
        hour = int(match.group(1))
        if 6 <= hour <= 22:
            return f"{hour:02d}:00"
    return ""


def find_documents(text: str) -> tuple[str, ...]:
    """Unterlagen, die die Mail nennt."""
    found: list[str] = []
    for line in text.splitlines():
        if not _DOC_SENTENCE.search(line) and not _DOCUMENTS.search(line):
            continue
        for match in _DOCUMENTS.finditer(line):
            name = match.group(1)
            canonical = {
                "cv": "Lebenslauf",
                "zeugnis": "Zeugnisse",
                "zeugnisse": "Zeugnisse",
                "diplom": "Diplome",
                "diplome": "Diplome",
                "zertifikat": "Zertifikate",
                "zertifikate": "Zertifikate",
                "referenz": "Referenzen",
                "referenzen": "Referenzen",
                "ausweis": "Ausweis",
                "ausweiskopie": "Ausweis",
                "unterlagen": "Unterlagen",
            }.get(name.casefold(), name)
            if canonical.casefold() not in {item.casefold() for item in found}:
                found.append(canonical)
    return tuple(found)


def extract_next_steps(
    text: str, reference: date | None = None
) -> NextSteps:
    """Termin, Ort, Kontakt, Unterlagen und Frist aus einer Mail lesen."""
    body = strip_html(text or "")
    if not body.strip():
        return NextSteps()
    when = find_date(body, reference)
    clock = find_time(body)
    start = f"{when}T{clock}" if when and clock else ""
    deadline_match = _DEADLINE.search(body)
    deadline = ""
    if deadline_match:
        day, month = int(deadline_match.group(1)), int(deadline_match.group(2))
        year = _year(deadline_match.group(3))
        if _valid(year, month, day):
            deadline = date(year, month, day).isoformat()
    location_match = _LABELED.search(body)
    location = " ".join(location_match.group(1).split()) if location_match else ""
    video = _VIDEO.search(body)
    contact_match = _CONTACT.search(body) or _CONTACT_NAME.search(body)
    contact = " ".join(contact_match.group(1).split()) if contact_match else ""
    documents = find_documents(body)
    evidence = tuple(
        line.strip()
        for line in body.splitlines()
        if line.strip() and (when and when.split("-")[2] in line or clock and clock in line)
    )[:3]
    return NextSteps(
        start=start,
        time_text=clock,
        location=location,
        video_url=video.group(0).rstrip(".,;)") if video else "",
        contact=contact,
        documents=documents,
        deadline=deadline,
        evidence=evidence,
    )


def next_steps_from_replies(
    replies: Iterable[dict[str, Any]], reference: date | None = None
) -> NextSteps:
    """Die neueste passende Antwort auswerten.

    Bevorzugt wird eine als Einladung eingeordnete Antwort; sonst die neueste
    mit erkennbarem Termin.
    """
    ordered = sorted(
        replies, key=lambda item: str(item.get("received_at") or ""), reverse=True
    )
    fallback: NextSteps | None = None
    for reply in ordered:
        steps = extract_next_steps(
            str(reply.get("body") or reply.get("snippet") or ""), reference
        )
        if str(reply.get("kind") or "") == "einladung" and steps.found:
            return steps
        if fallback is None and steps.start:
            fallback = steps
    return fallback or NextSteps()


# ----------------------------------------------------------------------
# Kalenderdatei
# ----------------------------------------------------------------------
def _escape(value: str) -> str:
    return (
        (value or "")
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def _fold(line: str) -> str:
    """Zeilen nach RFC 5545 auf hoechstens 75 Zeichen falten."""
    data = line.encode("utf-8")
    if len(data) <= 75:
        return line
    parts: list[str] = []
    while len(data) > 75:
        cut = 75
        while cut > 0 and (data[cut] & 0xC0) == 0x80:
            cut -= 1
        parts.append(data[:cut].decode("utf-8"))
        data = b" " + data[cut:]
    parts.append(data.decode("utf-8"))
    return "\r\n".join(parts)


def calendar_text(
    steps: NextSteps,
    *,
    company: str = "",
    title: str = "",
    reminder_days: int = 2,
    uid: str = "",
    now: datetime | None = None,
) -> str:
    """Eine .ics-Datei mit Windows-Erinnerung einige Tage vorher."""
    moment = steps.moment()
    if moment is None:
        raise ValueError("Ohne Termin lässt sich keine Kalenderdatei schreiben.")
    end = moment + timedelta(hours=1)
    stamp = (now or datetime.now()).strftime("%Y%m%dT%H%M%S")
    summary = "Vorstellungsgespräch"
    if company:
        summary += f" – {company}"
    description_parts = []
    if title:
        description_parts.append(f"Stelle: {title}")
    if steps.contact:
        description_parts.append(f"Ansprechperson: {steps.contact}")
    if steps.documents:
        description_parts.append("Mitbringen: " + ", ".join(steps.documents))
    if steps.video_url:
        description_parts.append(f"Videolink: {steps.video_url}")
    location = steps.location or steps.video_url
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//AutoApplication//Termin//DE",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:{uid or 'termin-' + stamp}@autoapplication",
        f"DTSTAMP:{stamp}",
        f"DTSTART:{moment.strftime('%Y%m%dT%H%M%S')}",
        f"DTEND:{end.strftime('%Y%m%dT%H%M%S')}",
        f"SUMMARY:{_escape(summary)}",
    ]
    if location:
        lines.append(f"LOCATION:{_escape(location)}")
    if description_parts:
        lines.append(f"DESCRIPTION:{_escape(chr(10).join(description_parts))}")
    if reminder_days > 0:
        lines.extend(
            [
                "BEGIN:VALARM",
                "ACTION:DISPLAY",
                f"DESCRIPTION:{_escape(summary)}",
                f"TRIGGER:-P{int(reminder_days)}D",
                "END:VALARM",
            ]
        )
    lines.extend(["END:VEVENT", "END:VCALENDAR", ""])
    return "\r\n".join(_fold(line) for line in lines)


def calendar_name(company: str, steps: NextSteps) -> str:
    """Dateiname der Kalenderdatei."""
    moment = steps.moment()
    stamp = moment.strftime("%Y-%m-%d") if moment else date.today().isoformat()
    safe = re.sub(r"[^A-Za-z0-9äöüÄÖÜß\-]+", "-", company or "Termin").strip("-")
    return f"termin-{stamp}-{safe or 'firma'}.ics"


__all__ = [
    "NextSteps",
    "calendar_name",
    "calendar_text",
    "extract_next_steps",
    "find_date",
    "find_documents",
    "find_time",
    "next_steps_from_replies",
]
