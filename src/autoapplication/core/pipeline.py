"""Der Tageslauf von AutoApplication.

1. Neue Stellen von ostjob.ch holen und Stichworte bestimmen.
2. Passende Vorlage waehlen und eine Bewerbung als Mail-Entwurf ablegen.
3. Gesendete Entwuerfe und Antworten im Posteingang verfolgen.
4. Nach zwei Wochen ohne Antwort eine Nachfrage vorbereiten.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import logging
import re
from html import unescape
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from . import (
    address_text,
    addresses,
    embed,
    geocode,
    jobscout24,
    ocr,
    osm,
    pdf,
    phonebook,
    register,
    routing,
)
from .brokers import looks_like_broker
from .appointments import extract_next_steps
from .ai import (
    ABSAGE,
    EINLADUNG,
    INFO,
    ZUSAGE,
    AiClient,
    JobDigest,
    classify_local,
    local_digest,
)
from .company import (
    company_domain,
    company_profile,
    company_profile_with_source,
    fetch_site,
    short_profile,
)
from .config import Settings, templates_path, token_path
from .documents import (
    attachment_kind,
    attachment_labels,
    collect,
    missing_address_placeholders,
    select_files,
    write_cover_letter,
)
from .imap_mail import GmailImapClient, ImapError
from .matching import fit_status as fit_status_for, personal_fit_detail
from .models import Job
from .names import split_person_name
from .ostjob import (
    OstjobClient,
    OstjobError,
    bracket_street,
    clean_place,
    clean_zip,
    home_coordinates,
    looks_like_place,
    parse_vacancy,
    search_jobs,
)
from .outlook import GraphAuth, OutlookClient, OutlookError, message_body, sender_address
from .salary import (
    add_salary_line,
    ad_text,
    annual_expectation,
    canton_code,
    format_chf,
    canton_of_job,
    salary_asked,
    salary_basis,
    salary_hint,
    salary_requested,
    salary_sentence,
    salary_statement,
)
from .readiness import Readiness, check_readiness
from .sources import identity_key, search_all
from .store import APPLIED_STATUSES, ARCHIVED_STATUSES, IGNORED_STATUSES, Store
from .templates import (
    Template,
    choose_template,
    follow_up_template,
    load_templates,
    render_mail,
    vocabulary,
)
from .text import (
    application_email,
    clean_email,
    clean_job_title,
    short_job_title,
    contact_name,
    contact_person,
    contact_person_by_name,
    contact_persons_by_name,
    days_until,
    domain_of,
    emails,
    follows_street,
    format_date,
    haversine_km,
    name_near_email,
    format_datetime,
    normalize,
    now_iso,
    page_text,
    parse_date,
    salutation,
    short,
    source_label,
    strip_html,
)
from .tracking import find_code, new_code

log = logging.getLogger(__name__)

# Der Werdegang-Satz der Briefvorlagen. Die Mail bekommt ihn nicht als Stil,
# weil sie mit einer Anforderung begruendet wird, nicht mit den Stationen.
_STATION_BLOCK = re.compile(
    r"(?:\s*\{anforderungen\})?\s*Heute arbeite ich als \{letzte_stelle\}\.\s*"
    r"Meine bisherigen Stationen: \{stationen\}\."
)

# Fassung der Regel, nach der «Passend» vergeben wird. Steigt die Nummer,
# werden gespeicherte Stellen einmal neu bewertet.
FIT_RULE_VERSION = "9"

# Mailanbieter und Jobportale: ihre Domain ist keine Firmenwebsite. Eine
# Bewerbungsadresse bei einem dieser Anbieter taugt nicht fuer den
# Adressabgleich.
_PRIVATE_MAIL_DOMAINS = {
    "bluewin.ch",
    "gmail.com",
    "gmx.ch",
    "gmx.net",
    "googlemail.com",
    "hispeed.ch",
    "hotmail.com",
    "icloud.com",
    "jobscout24.ch",
    "jobs.ch",
    "live.com",
    "me.com",
    "ostjob.ch",
    "outlook.com",
    "sunrise.ch",
    "sunrisemail.ch",
    "yahoo.com",
}

class DuplicateApplicationError(ValueError):
    """Fuer dieselbe Stelle gibt es bereits eine Bewerbung."""


class DraftFailedError(ValueError):
    """Die Bewerbung steht in der Ablage, der Entwurf im Mailkonto fehlt."""


STATUS_ENTWURF = "entwurf"
STATUS_GESENDET = "gesendet"
STATUS_ANTWORT = INFO  # Antwort ohne Absage, Zusage oder Einladung

# Frisch angelegte Entwuerfe erst spaeter pruefen: ein noch nicht indexierter
# Entwurf soll nicht faelschlich als gesendet gelten.
DRAFT_GRACE_MINUTES = 10
# So viele Mails aus dem Ordner «Gesendet» liest die Versandpruefung.
SENT_LOOKBACK = 100
# Obergrenze fuer den Anzeigentext: die Seite wird nur nachgelesen, wenn der
# Kontakt fehlt.
PAGE_BYTES = 1_000_000
# So meldet ostjob.ch eine Anzeige, die es nicht mehr gibt. Der Rest der
# Meldung ("Unten findest du aehnliche Jobs ...") ist nicht Teil des Merkmals.
EXPIRED_TEXT = "das gesuchte inserat ist abgelaufen oder wurde deaktiviert"
# Antwortet die Anzeige gar nicht mehr (HTTP 404/410), gilt sie ebenfalls als
# abgelaufen; dieser Text laeuft durch dieselbe Pruefung.
EXPIRED_PAGE_HTML = f"<html><body><p>{EXPIRED_TEXT.capitalize()}.</p></body></html>"

# OSM-Gegenprobe im Leerlauf: jede Minute eine faellige Adresse. Ein
# Ergebnis gilt 30 Tage; nach einem Netzfehler wird nach 10 Minuten erneut
# versucht. So bleibt der Datenverkehr klein.
OSM_RECHECK_AFTER = timedelta(days=30)
OSM_RETRY_AFTER = timedelta(minutes=10)


def is_expired_page(page: str) -> bool:
    """Meldet die Seite, dass das Inserat abgelaufen oder deaktiviert ist?

    Geprueft wird der sichtbare Text; zusaetzlich die ganze Antwort, falls ein
    Portal die Meldung nur im HTML ablegt.
    """
    if not page:
        return False
    return (
        EXPIRED_TEXT in normalize(strip_html(page))
        or EXPIRED_TEXT in normalize(page)
    )


# Technische Kennungen wie Sentry-IDs sehen wie Adressen aus.
# Weibliche Form zuerst: «Verkäuferin/Verkäufer», auch «Köchin / Koch».
_TITLE_FEMALE_PAIR = re.compile(
    r"\b([A-ZÄÖÜ][\wäöüß-]*?in)\s*/\s*([A-ZÄÖÜ][\wäöüß-]+)\b"
)
# Männliche Form zuerst: «Koch / Köchin».
_TITLE_MALE_PAIR = re.compile(
    r"\b([A-ZÄÖÜ][\wäöüß-]+)\s*/\s*([A-ZÄÖÜ][\wäöüß-]*?in)\b"
)
# Männliche Form zuerst: «Exportleiter/in», «Projektleiter/innen».
_TITLE_PAIR = re.compile(
    r"\b([A-ZÄÖÜ][\wäöüß-]*?)/(in|innen|m|w|f)\b"
)
_TITLE_COLON = re.compile(r"\b([A-ZÄÖÜ][\wäöüß-]*?)(?::in|\*in|\(in\))")
# «Kaufmann/-frau», «Kauffrau/-mann» und «Kaufmann/Kauffrau»: Das Wort endet
# auf -mann oder -frau; die weibliche Form ist nicht «Kaufmannin».
_TITLE_MANN_FRAU = re.compile(
    r"\b([A-ZÄÖÜ][\wäöüß-]*?)(?:mann|frau)\s*/\s*-?\s*"
    r"(?:[\wäöüß-]*?)(?:mann|frau)\b",
    re.IGNORECASE,
)
# Titel, die nur die Fachrichtung nennen: «Verkauf Bahnspedition 100%» sucht
# eine Person, keine Abteilung. Die Tabelle nennt die maennliche Form.
_FIELD_ROLES = (
    ("verkauf", "Verkäufer"),
    ("einkauf", "Einkäufer"),
    ("produktion", "Produktionsmitarbeiter"),
    ("montage", "Monteur"),
    ("logistik", "Logistiker"),
    ("lager", "Lagerist"),
    ("disposition", "Disponent"),
    ("beratung", "Berater"),
    ("service", "Servicemitarbeiter"),
    ("reinigung", "Reiniger"),
    ("buchhaltung", "Buchhalter"),
    ("administration", "Administrator"),
    ("empfang", "Empfangsmitarbeiter"),
    ("sicherheit", "Sicherheitsmitarbeiter"),
    ("kasse", "Kassierer"),
)
# Fachwort mit Zusatz: «Verkauf Bahnspedition» wird zu «Mitarbeiter im Verkauf
# Bahnspedition». Die Präposition richtet sich nach dem Fachwort.
_FIELD_PHRASES = {
    "verkauf": "im Verkauf",
    "einkauf": "im Einkauf",
    "produktion": "in der Produktion",
    "montage": "in der Montage",
    "logistik": "in der Logistik",
    "lager": "im Lager",
    "disposition": "in der Disposition",
    "beratung": "in der Beratung",
    "service": "im Service",
    "reinigung": "in der Reinigung",
    "buchhaltung": "in der Buchhaltung",
    "administration": "in der Administration",
    "empfang": "im Empfang",
    "sicherheit": "in der Sicherheit",
    "kasse": "an der Kasse",
}


# Steht eines dieser Woerter im Titel, nennt er die Person schon selbst.
_ROLE_WORDS = (
    "leiter", "mitarbeiter", "sachbearbeiter", "manager", "spezialist",
    "fachmann", "fachfrau", "kaufmann", "kauffrau", "berater", "ingenieur",
    "techniker", "monteur", "disponent", "logistiker", "lagerist",
    "verkäufer", "verkaeufer", "assistent", "koordinator", "planer",
    "polymechaniker", "elektriker", "chef", "meister", "praktiker",
    "angestellte", "kassierer", "reiniger", "administrator",
)


def _female_role(role: str) -> str:
    """Weibliche Form: «Verkäufer» wird zu «Verkäuferin», «Monteur» zu «Monteurin»."""
    return role + "in"


def _person_with_field(words: list[str], gender: str) -> str:
    """«Mitarbeiter Technischer Einkauf» → «Mitarbeiter im technischen Einkauf».

    Nur wenn in den folgenden Wörtern eine Fachrichtung steht. Das Adjektiv
    davor bekommt die Dativ-Endung («-en») und wird klein geschrieben.
    """
    rest = [word for word in words[1:]]
    lowered = [word.strip("&,;-–()[]").lower() for word in rest]
    field = next(
        (key for key in _FIELD_PHRASES if key in lowered),
        "",
    )
    if not field:
        return ""
    preposition = _FIELD_PHRASES[field].rsplit(" ", 1)[0]
    person = "Mitarbeiterin" if gender == "f" else "Mitarbeiter"
    tail = list(rest)
    head = tail[0].strip("&,;-–()[]")
    if head.lower() != field:
        # «Technischer Einkauf» wird zu «technischen Einkauf»: Adjektiv im
        # Dativ, klein geschrieben. Die Endung «-er», «-es» oder «-e» fällt
        # weg, «-en» kommt dazu.
        for ending in ("es", "er", "e"):
            if head.lower().endswith(ending):
                tail[0] = head[: -len(ending)] + "en"
                break
        tail[0] = tail[0][:1].lower() + tail[0][1:]
    return " ".join([person, preposition, " ".join(tail)]).strip()


def _field_role(title: str, gender: str) -> str:
    """Reines Fachwort durch die Personenbezeichnung ersetzen.

    «Verkauf Bahnspedition» wird zu «Mitarbeiter im Verkauf Bahnspedition»
    oder «Mitarbeiterin im Verkauf Bahnspedition»; der Rest des Titels bleibt
    stehen. Steht nur das Fachwort da («Verkauf»), heisst die Person
    «Verkäufer» oder «Verkäuferin».
    «Verkaufsleiter» und «Verkauf Sachbearbeiter» bleiben unveraendert: dort
    nennt der Titel die Person schon. Ohne Einstellung «Geschlecht» gilt die
    maennliche Form - im Brief steht nie «Verkauf» oder «Disponent/in».
    """
    words = title.split()
    if not words:
        return title
    first = words[0].strip(",;:-–()[]").lower()
    # «Mitarbeiter Technischer Einkauf & Disposition»: die Person steht schon
    # da, die Fachrichtung folgt. Daraus wird «Mitarbeiter im technischen
    # Einkauf & Disposition».
    if first in {"mitarbeiter", "mitarbeiterin", "mitarbeitende", "mitarbeitender"}:
        built = _person_with_field(words, gender)
        if built:
            return built
    role = next((male for field, male in _FIELD_ROLES if first == field), "")
    if not role:
        return title
    rest_words = words[1:]
    rest = " ".join(rest_words).lower()
    if any(word in rest for word in _ROLE_WORDS):
        return title
    # «Verkauf Bahnspedition»: «Mitarbeiter im Verkauf Bahnspedition». Mit
    # Zusatz ist das die genauere Bezeichnung; ohne Zusatz genügt die
    # Personenbezeichnung («Verkäufer», «Verkäuferin»).
    tail = " ".join(rest_words).strip(" ,;:-–()[]")
    if not tail:
        return _female_role(role) if gender == "f" else role
    phrase = _FIELD_PHRASES.get(first, f"im {words[0].strip(' ,;:-–()[]')}")
    person = "Mitarbeiterin" if gender == "f" else "Mitarbeiter"
    return f"{person} {phrase} {tail}".strip()


def _gender_key(value: str) -> str:
    """Einstellung «Geschlecht» als «m» oder «f».

    Ohne Angabe gilt «m». So steht in Brief und Mail immer eine
    Personenbezeichnung («Disponent»), nie die Form «Disponent/in».
    """
    text = (value or "").strip().lower()
    if text in {"f", "frau", "weiblich", "female"}:
        return "f"
    return "m"


def _male_form(word: str) -> str:
    return word[:-2] if word.lower().endswith("in") else word


def _female_form(word: str) -> str:
    return _male_form(word) + "in"


def salutation_title(title: str, gender: str = "") -> str:
    """Jobtitel kurz und in der gewählten Anredeform für Mail und Brief.

    «Exportleiter/in Seefracht 100%» wird zu «Exportleiter Seefracht» oder
    «Exportleiterin Seefracht», je nach Einstellung unter Persönliches →
    Geschlecht. Nennt der Titel nur die Fachrichtung («Verkauf
    Bahnspedition»), wird daraus die Person: «Verkäufer» oder «Verkäuferin».
    Pensum, «(m/w/d)» und die Schreibweise beider Geschlechter fallen weg;
    der volle Titel bleibt in der Stellenliste gespeichert.
    """
    value = " ".join(str(title or "").split())
    if not value:
        return ""
    key = _gender_key(gender)
    # Pensum und Gendermarken («(m/w/d)», «(alle)», «(all genders)»,
    # «80-100%») fallen vor der Anredeform weg.
    value = short_job_title(value)
    # Genderschreibweise vereinheitlichen: «Disponent /in», «Disponent*in»,
    # «Disponent:in», «Disponent/-in», «Disponent (in)» und «DisponentIn»
    # werden zu «Disponent/in» – daraus entsteht «Disponent» oder
    # «Disponentin».
    value = re.sub(
        r"\s*\(\s*(in|innen)\s*\)", r"/\1", value, flags=re.IGNORECASE
    )
    # Binnenmajuskel ohne Trennzeichen: «DisponentIn», «DisponentInnen».
    # Nur ein grosses «I» nach einem kleinen Buchstaben zählt; «Berlin»
    # bleibt «Berlin». Vor einem Schrägstrich gilt die Paar-Regel.
    value = re.sub(
        r"(?<=[a-zäöüß])(?:Innen|In)(?![a-zA-Zäöüß/])", "/in", value
    )
    value = re.sub(
        r"\s*[(/*:]\s*-?\s*(?=in\b|innen\b|m\b|w\b|f\b)",
        "/",
        value,
        flags=re.IGNORECASE,
    )
    value = _TITLE_MANN_FRAU.sub(
        lambda match: (
            match.group(1) + ("mann" if key == "m" else "frau")
            if key
            else match.group(0)
        ),
        value,
    )
    value = _TITLE_FEMALE_PAIR.sub(
        lambda match: (
            match.group(1) if key == "f"
            else match.group(2) if key == "m"
            else match.group(0)
        ),
        value,
    )
    value = _TITLE_MALE_PAIR.sub(
        lambda match: (
            match.group(2) if key == "f"
            else match.group(1) if key == "m"
            else match.group(0)
        ),
        value,
    )
    value = _TITLE_PAIR.sub(
        lambda match: (
            _female_form(match.group(1)) if key == "f"
            else _male_form(match.group(1)) if key == "m"
            else match.group(0)
        ),
        value,
    )
    value = _TITLE_COLON.sub(
        lambda match: (
            match.group(1) + ("in" if key == "f" else "")
            if key
            else match.group(0)
        ),
        value,
    )
    value = re.sub(r"\s+", " ", value).strip(" ,;:-–/")
    return _field_role(value, key)


def _salary_ask_flag(job: Job) -> bool:
    """Darf der Lohnsatz in den Brief?

    Dieselbe Regel wie das «G» in der Stellenliste: Der KI-Befund entscheidet,
    sonst die Wortprüfung im Anzeigentext.
    """
    text = ad_text(job)
    return salary_asked(salary_hint(text), job.salary_ask, text)


def _ss(value: str) -> str:
    """Immer «ss» statt «ß» - auch in Texten, die eine KI liefert."""
    return str(value).replace("ß", "ss").replace("ẞ", "SS")


STATUS_ABSAGE = "absage"
STATUS_ZUSAGE = "zusage"
STATUS_EINLADUNG = "einladung"
STATUS_NACHGEFASST = "nachgefasst"
STATUS_ARCHIVIERT = "archiviert"
STATUS_INFO = "info"


@dataclass
class RunSummary:
    """Ergebnis eines Suchlaufs."""

    found: int = 0
    new: int = 0
    matched: int = 0
    drafts: int = 0
    skipped: int = 0
    # Nur die Anzeigen unter der Trefferquote-Schwelle; «skipped» zaehlt
    # zusaetzlich abgelaufene, ignorierte und bereits beworbene Stellen.
    not_matching: int = 0
    # Dieselbe Stelle bei einer zweiten Quelle - nicht doppelt eingetragen.
    duplicates: int = 0
    # Stellen, deren Adresse oder Kontakt der Lauf nachgezogen hat.
    corrected: int = 0
    # Der Benutzer hat den Lauf abgebrochen.
    cancelled: bool = False
    errors: list[str] = field(default_factory=list)

    def as_text(self) -> str:
        parts = [
            f"{self.found} Stellen geprüft",
            f"{self.new} neu",
            f"{self.matched} passend",
        ]
        if self.skipped:
            parts.append(f"{self.skipped} nicht passend")
        if self.duplicates:
            parts.append(f"{self.duplicates} doppelt")
        if self.corrected:
            parts.append(f"{self.corrected} Angaben nachgezogen")
        text = ", ".join(parts)
        if self.cancelled:
            text = "Abgebrochen – " + text
        if self.errors:
            text += " – " + "; ".join(self.errors[:3])
        return text


def fetch_page(url: str) -> str:
    """HTML einer Anzeigenseite holen; Fehler ergeben leeren Text."""
    target = (url or "").strip()
    if not target.lower().startswith(("http://", "https://")):
        return ""
    request = urllib.request.Request(target, headers=ocr.HEADERS)
    try:
        with urllib.request.urlopen(request, timeout=ocr.TIMEOUT) as response:
            return page_text(response, PAGE_BYTES)
    except urllib.error.HTTPError as exc:
        if exc.code in (404, 410):
            # Anzeige ist weg: wie die Meldung des Portals behandeln, damit
            # die Stelle aus der Ablage verschwindet.
            log.info("Anzeige nicht mehr verfuegbar (%s): HTTP %s", target, exc.code)
            return EXPIRED_PAGE_HTML
        log.info("Anzeigetext konnte nicht geladen werden (%s): %s", target, exc)
        return ""
    except Exception as exc:  # noqa: BLE001 - Seite ist nur ein Zusatz
        log.info("Anzeigetext konnte nicht geladen werden (%s): %s", target, exc)
        return ""


# Bewerbungsformulare erkennen: Eingabefelder, Auswahlfelder und Uploads.
_FORM_BLOCK_RE = re.compile(r"<form\b[^>]*>.*?</form>", re.IGNORECASE | re.DOTALL)
_FILE_INPUT_RE = re.compile(r"<input\b[^>]*\btype\s*=\s*[\"']?file", re.IGNORECASE)
_TEXT_INPUT_RE = re.compile(
    r"<input\b[^>]*\btype\s*=\s*[\"']?"
    r"(?:text|email|tel|url|search|number|date)",
    re.IGNORECASE,
)
_TEXTAREA_RE = re.compile(r"<(?:textarea|select)\b", re.IGNORECASE)
_MULTIPART_RE = re.compile(
    r"<form\b[^>]*enctype\s*=\s*[\"']?multipart/form-data", re.IGNORECASE
)
_FORM_WORDS_RE = re.compile(
    r"bewerb|application|lebenslauf|anschreiben|curriculum|upload|dokument",
    re.IGNORECASE,
)
# Bewerbungssysteme (etwa abaservices) liefern nur eine Huelle: Das Formular
# entsteht erst im Browser, im HTML steht kein einziges Eingabefeld. Der
# Seitenkopf nennt aber den Bewerbungsprozess.
_APPLICATION_PAGE_RE = re.compile(
    r"application-process|applicant-tracking|bewerbungsprozess|"
    r"bewerbungsformular|online-bewerbung|bewerberportal|bewerbungsportal",
    re.IGNORECASE,
)

# Nennt die Ausschreibung ein Bewerberportal, gibt es dort ein Formular.
_PORTAL_WORD_RE = re.compile(r"bewerb(?:er|ungs)-?portal", re.IGNORECASE)
# Auch das blosse «Portal» weist auf ein Online-Formular hin. Es zaehlt nur im
# Anzeigentext, in der PDF-Beilage und im OCR-Text - nicht in der Navigation
# der Portalseite selbst, sonst waere jede Anzeige ein Formular.
_BARE_PORTAL_RE = re.compile(r"\bportal(?:e|en|s)?\b", re.IGNORECASE)



# Viele Portale zeigen das Formular nicht selbst, sondern betten die Seite des
# Arbeitgebers ein oder verlinken sie. Diese Verweise werden mitverfolgt.
_IFRAME_RE = re.compile(r"<iframe\b[^>]*\bsrc\s*=\s*[\"']([^\"']+)", re.IGNORECASE)
_LINK_RE = re.compile(
    r"<a\b[^>]*\bhref\s*=\s*[\"']([^\"']+)[\"'][^>]*>(.*?)</a>",
    re.IGNORECASE | re.DOTALL,
)
_APPLY_TEXT_RE = re.compile(
    r"(?:jetzt|online|hier|direkt)\s+bewerben|\bbewerben\b|\bapply\b|\bapplication\b",
    re.IGNORECASE,
)
_APPLY_HREF_RE = re.compile(
    r"/(?:apply|ats|application|bewerbung)(?:[/?#]|$)", re.IGNORECASE
)
# «Apply» steht oft als Knopf ohne Link da (die Beschriftung nur im Attribut);
# die Seite dahinter baut das Formular erst mit Skripten.
_APPLY_ATTRIBUTE_RE = re.compile(
    r"(?:aria-label|title|value|alt)\s*=\s*[\"'][^\"']*"
    r"(?:apply|bewerben|application)[^\"']*[\"']",
    re.IGNORECASE,
)
# Eine Seite, die die Bewerbung selbst per E-Mail verlangt: dann gibt es
# dort kein Formular, auch wenn ein Knopf «Jetzt bewerben» hinfuehrt.
_EMAIL_APPLICATION_RE = re.compile(
    r"bewerbung(?:en)?\s+(?:per|via|über)\s+(?:e-?mail|mail)\b"
    r"|per\s+e-?mail\s+(?:an|beim|bewerben|einreichen|senden)"
    r"|bewerbung(?:en)?\s+(?:bitte\s+)?(?:senden|schicken|richten)\s+Sie\s+(?:an|per)\b"
    r"|bewerbung(?:en)?\s+an\s*:?\s*[\w.+-]+@",
    re.IGNORECASE,
)
# Auch eine Bewerbungsadresse als ``mailto:`` meint die Bewerbung selbst.
_MAILTO_APPLICATION_RE = re.compile(
    r"mailto:[^\"'<>\s]*(?:bewerb|application)", re.IGNORECASE
)
# Ratgeber- und Blogseiten sind keine Bewerbungsseiten.
_CONTENT_HREF_RE = re.compile(
    r"/(?:ratgeber|artikel|blog|magazin|news|tipps?)/", re.IGNORECASE
)
# Zustimmungs- und Cookie-Dienste: ihre Rahmen enthalten nur die
# Cookie-Meldung, nie ein Bewerbungsformular.
_CONSENT_HOSTS = (
    "usercentrics.eu",
    "usercentrics.com",
    "cookiebot.com",
    "cookiebot.eu",
    "cookielaw.org",
    "onetrust.com",
    "privacy-mgmt.com",
    "sourcepoint.com",
    "consensu.org",
    "consentmanager.net",
    "didomi.io",
    "iubenda.com",
    "borlabs.io",
    "cookiefirst.com",
    "osano.com",
    "termly.io",
    "klaro.org",
    "trustarc.com",
)

# Werbung, Zaehler und Teilen-Knoepfe fuehren nie zu einem Formular.
_IGNORED_LINK_HOSTS = (
    "googletagmanager.com",
    "google.com",
    "googletagservices.com",
    "doubleclick.net",
    "adform.net",
    "facebook.com",
    "linkedin.com",
    "twitter.com",
    "x.com",
    "xing.com",
    "whatsapp.com",
)


def _ignored_host(host: str) -> bool:
    """Werbung, Zaehler und Cookie-Dienste: nie ein Bewerbungsformular."""
    return any(
        host == item or host.endswith("." + item)
        for item in _IGNORED_LINK_HOSTS + _CONSENT_HOSTS
    )


def _link_target(url: str, base: str) -> str:
    """Verweis in eine vollstaendige, pruefbare Adresse aufloesen."""
    target = (url or "").strip()
    if not target or target.startswith("#"):
        return ""
    if target.lower().startswith(("mailto:", "tel:", "javascript:")):
        return ""
    absolute = urllib.parse.urljoin(base or "", target)
    if not absolute.lower().startswith(("http://", "https://")):
        return ""
    host = urllib.parse.urlsplit(absolute).netloc.lower().split(":", 1)[0]
    if _ignored_host(host):
        return ""
    return absolute


def mentions_application_portal(
    text: str | None, generic: bool = False
) -> bool:
    """Steht im Text ein Bewerberportal - oder auch das blosse «Portal»?

    ``generic`` gilt fuer Anzeigentext, PDF und OCR. Die Portalseite selbst
    wird nur auf «Bewerberportal»/«Bewerbungsportal» geprueft, weil dort fast
    jede Navigation das Wort «Portal» enthaelt.
    """
    value = text or ""
    if _PORTAL_WORD_RE.search(value):
        return True
    return bool(generic and _BARE_PORTAL_RE.search(value))


def application_links(html: str, base: str = "") -> list[str]:
    """Verweise zum Bewerben auf einer Seite - also der Weg ins Web.

    Eingebettete Seiten (``<iframe>``) gehoeren nicht dazu: dort steht oft
    nur die Anzeige des Arbeitgebers.
    """
    found: list[str] = []
    for href, text in _LINK_RE.findall(html or ""):
        if _CONTENT_HREF_RE.search(href):
            continue
        if not (_APPLY_TEXT_RE.search(strip_html(text)) or _APPLY_HREF_RE.search(href)):
            continue
        target = _link_target(href, base)
        if target and target not in found:
            found.append(target)
    return found


# Ein Knopf «Bewerben» ohne Link. jobscout24 legt die Bewerbung als
# <button>Bewerben</button> an; die Adresse dazu steht nirgends im HTML,
# das Formular entsteht erst im Browser.
_BUTTON_RE = re.compile(r"<button\b([^>]*)>(.*?)</button>", re.IGNORECASE | re.DOTALL)
_APPLY_LABEL_RE = re.compile(
    r"^(?:jetzt|online|hier|direkt)?\s*(?:bewerben|apply)\b", re.IGNORECASE
)


def has_apply_button(html: str) -> bool:
    """Steht auf der Seite ein Knopf «Bewerben» - auch ohne Link?

    Geprueft wird nur die Beschriftung des Knopfes, nicht der Fliesstext:
    «Bewerbungen per E-Mail» im Text ist kein Knopf. Ein solcher Knopf ist
    der Weg zur Bewerbung, auch wenn seine Felder erst ein Skript aufbaut.
    """
    for match in _BUTTON_RE.finditer(html or ""):
        label = strip_html(match.group(2)).strip()
        # Nur eine kurze Beschriftung ist ein Knopf, kein ganzer Absatz.
        if len(label) <= 40 and _APPLY_LABEL_RE.match(label):
            return True
    return False


def mentions_application_action(html: str) -> bool:
    """Nennt die Seite «Apply»/«Jetzt bewerben» - auch als Knopf ohne Link?

    Auf einer Folgeseite der Anzeige zaehlt das als Bewerbungsweg: das
    Formular selbst baut dort oft erst ein Skript, im HTML steht nur der
    Knopf. Nur auf Folgeseiten anwenden - die Anzeige selbst nennt «bewerben»
    auch dann, wenn die Bewerbung per E-Mail verlangt wird.
    """
    value = html or ""
    if not value:
        return False
    if _APPLY_TEXT_RE.search(strip_html(value)):
        return True
    return bool(_APPLY_ATTRIBUTE_RE.search(value))


# Der Knopf «Jetzt bewerben» entsteht oft erst im Browser; sein Ziel steht
# dann nur in den Daten der Seite. jobs.ch legt es als ``data-test`` an den
# Knopf, andere Portale als JSON-Feld.
_EMBEDDED_KEY_RE = re.compile(
    r'\\?["\'](?:apply[_-]?url|apply[_-]?link|application[_-]?url|'
    r'application[_-]?link|url[_-]?application|'
    r'external[_-]?application[_-]?url)\\?["\']\s*:\s*\\?["\']([^"\']+)\\?["\']',
    re.IGNORECASE,
)
# «externalUrl» nennt oft nur die Firmen-Homepage; erst ein Bewerbungsziel
# darin ist ein Bewerbungsweg.
_EXTERNAL_KEY_RE = re.compile(
    r'\\?["\']external[_-]?url\\?["\']\s*:\s*\\?["\']([^"\']+)\\?["\']',
    re.IGNORECASE,
)
_APPLY_HOST_LABELS = {"apply", "application", "bewerbung", "bewerb", "ats"}
_EMBEDDED_ATTRIBUTE_RE = re.compile(
    r'(?:data-(?:apply[_-]?url|application[_-]?url|apply|application|'
    r'href|url|test|testid)|action)\s*=\s*["\']([^"\']+)["\']',
    re.IGNORECASE,
)


def _looks_like_application(target: str) -> bool:
    """Sieht die Adresse nach einem Bewerbungsweg aus?"""
    parts = urllib.parse.urlsplit(target)
    if _APPLY_HREF_RE.search(parts.path):
        return True
    return any(
        label in _APPLY_HOST_LABELS for label in parts.netloc.lower().split(".")
    )


def _embedded_url(value: str) -> str:
    """Wert aus den Seitendaten lesen - maskierte Zeichen aufloesen."""
    text = (value or "").strip().rstrip("\\")
    text = text.replace("\\/", "/")
    text = re.sub(r"\\u002[fF]", "/", text)
    text = re.sub(r"\\u003[aA]", ":", text)
    return unescape(text).strip().strip("\"'")


def embedded_application_links(html: str, base: str = "") -> list[str]:
    """Bewerbungslink aus den eingebetteten Daten der Seite.

    Wo der Knopf «Jetzt bewerben» erst mit Skripten entsteht, steht sein Ziel
    in der Seite selbst: als JSON-Feld (``applyUrl``, ``externalUrl``) oder als
    Attribut am Knopf (``data-test``, ``data-href``, ``action``). Nur bei den
    ausdruecklichen Feldern gilt jede Adresse; bei allgemeinen Attributen
    zaehlt nur ein Weg, der nach Bewerbung aussieht.
    """
    value = html or ""
    if not value:
        return []
    found: list[str] = []

    def add(raw: str, allow_any: bool) -> None:
        target = _link_target(_embedded_url(raw), base)
        if not target or target in found:
            return
        if not allow_any and not _looks_like_application(target):
            return
        found.append(target)

    for match in _EMBEDDED_KEY_RE.finditer(value):
        add(match.group(1), True)
    for match in _EXTERNAL_KEY_RE.finditer(value):
        add(match.group(1), False)
    for match in _EMBEDDED_ATTRIBUTE_RE.finditer(value):
        add(match.group(1), False)
    return found


def application_form_links(html: str, base: str = "") -> list[str]:
    """Seiten, auf denen ein Bewerbungsformular liegen kann.

    Gesucht wird nach eingebetteten Seiten (``<iframe>``, ohne Cookie- und
    Zustimmungsdienste), nach Verweisen zum Bewerben und nach dem
    Bewerbungslink in den Daten der Seite - dort liegt das Formular, wenn das
    Portal nur einen Rahmen um die Seite des Arbeitgebers legt.
    """
    value = html or ""
    if not value:
        return []
    found: list[str] = []
    for raw in _IFRAME_RE.findall(value):
        target = _link_target(raw, base)
        if target and target not in found:
            found.append(target)
    for link in application_links(value, base):
        if link not in found:
            found.append(link)
    for link in embedded_application_links(value, base):
        if link not in found:
            found.append(link)
    return found


def has_application_form(html: str) -> bool:
    """Steht auf der Seite ein Bewerbungsformular mit Feldern/Uploads?"""
    value = html or ""
    if not value:
        return False
    for block in _FORM_BLOCK_RE.findall(value):
        uploads = len(_FILE_INPUT_RE.findall(block))
        fields = len(_TEXT_INPUT_RE.findall(block))
        extras = len(_TEXTAREA_RE.findall(block))
        words = bool(_FORM_WORDS_RE.search(block))
        # Uploads gehoeren zu einem Bewerbungsformular, sobald Felder oder
        # Bewerbungsworte dazukommen. Eine reine Suchmaske bleibt aussen vor.
        if uploads and (fields or extras or words):
            return True
        if _MULTIPART_RE.search(block) and (fields or extras) and words:
            return True
        if words and extras and fields >= 2:
            return True
        if words and fields >= 3:
            return True
    # Formulare, die Skripte ohne <form>-Rahmen aufbauen.
    if (
        _FILE_INPUT_RE.search(value)
        and _FORM_WORDS_RE.search(value)
        and len(_TEXT_INPUT_RE.findall(value)) >= 2
    ):
        return True
    return False


def is_application_page(html: str, url: str = "") -> bool:
    """Seite eines Bewerbungsprozesses, deren Formular Skripte aufbauen.

    Das Formular selbst fehlt im HTML, die Seite nennt aber im Kopf (Titel,
    ``<meta>``) oder schon in ihrer Adresse den Bewerbungsprozess. Nur eine
    solche Ankuendigung zaehlt - ein blosser Verweis auf ein Bewerbungssystem
    irgendwo im Seitenkoerper reicht nicht.
    """
    value = html or ""
    if not value:
        return False
    if _APPLICATION_PAGE_RE.search(urllib.parse.urlsplit(url or "").path):
        return True
    head = re.split(r"(?i)<body\b", value, maxsplit=1)[0]
    return bool(_APPLICATION_PAGE_RE.search(head))


@dataclass(frozen=True)
class ContactCandidate:
    """Ein Fund fuer Name oder E-Mail, mit seiner Herkunft."""

    value: str
    source: str


@dataclass
class ContactChoice:
    """Was auf den Seiten einer Stelle an E-Mail und Name zu finden ist."""

    email: str = ""
    name: str = ""
    emails: list[ContactCandidate] = field(default_factory=list)
    names: list[ContactCandidate] = field(default_factory=list)

    @property
    def unsure(self) -> bool:
        """Mehrere verschiedene Funde: die Wahl gehoert dem Benutzer."""
        return len(self.emails) > 1 or len(self.names) > 1


@dataclass
class RefreshResult:
    """Ergebnis des Neuabrufs: Meldung und gefundene Kontakte."""

    job_id: str = ""
    message: str = ""
    contact: ContactChoice = field(default_factory=ContactChoice)
    label: str = ""
    stored_email: str = ""
    stored_name: str = ""

    def __str__(self) -> str:
        return self.message


def is_email_application_page(html: str) -> bool:
    """Verlangt die Seite die Bewerbung per E-Mail?

    Nur die Bewerbung selbst zaehlt: «Bewerbung per E-Mail», «Bewerbungen an
    …@…» oder eine Bewerbungsadresse als ``mailto:``. Ein «Fragen? E-Mail an
    …» im Fussbereich reicht nicht, und eine Seite mit eigenem Bewerbungsweg
    wird gar nicht erst gefragt (siehe ``_detect_form``).
    """
    value = html or ""
    if not value:
        return False
    if _EMAIL_APPLICATION_RE.search(value):
        return True
    return bool(_MAILTO_APPLICATION_RE.search(value))


def _recent(value: str, minutes: int = DRAFT_GRACE_MINUTES) -> bool:
    """Liegt der Zeitpunkt weniger als ``minutes`` Minuten zurueck?"""
    text = (value or "").strip()
    if not text:
        return False
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return False
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment > datetime.now(timezone.utc) - timedelta(minutes=minutes)


def local_day(value: str) -> str:
    """Tag eines gespeicherten Zeitpunkts in Ortszeit (JJJJ-MM-TT).

    Die Ablage schreibt UTC. Kurz nach Mitternacht nennt UTC noch den Vortag;
    der Tageslauf liefe dann in jeder Minute von neuem los.
    """
    moment = _moment(value)
    return moment.astimezone().date().isoformat() if moment else ""


def _moment(value: str) -> datetime | None:
    """ISO-Zeitstempel lesen, auch mit ``Z`` am Ende."""
    text = (value or "").strip().replace("Z", "+00:00")
    if not text:
        return None
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment


class Pipeline:
    """Verbindet Stellenquelle, KI, Vorlagen, Ablage und Outlook."""

    def __init__(
        self,
        settings: Settings,
        store: Store,
        *,
        ai_client: AiClient | None = None,
        outlook_client: OutlookClient | None = None,
        imap_client: GmailImapClient | None = None,
        ostjob_client: OstjobClient | None = None,
        jobscout24_client: jobscout24.Jobscout24Client | None = None,
        lindas_client: register.LindasClient | None = None,
        notifier: Callable[[str, str], None] | None = None,
        templates_file: Path | None = None,
        page_fetcher: Callable[[str], str] | None = None,
        company_fetcher: Callable[[str], str] | None = None,
        address_fetcher: Callable[[str, float], bytes] | None = None,
    ) -> None:
        self.settings = settings
        self.store = store
        self._ai = ai_client or AiClient(settings)
        self._outlook = outlook_client
        self._imap = imap_client
        self._ostjob = ostjob_client
        self._jsc = jobscout24_client
        self.notifier = notifier
        # Zwischenmeldung fuer die Statusleiste; die Oberflaeche setzt sie.
        self.progress: Callable[[str], None] | None = None
        # Gesetzt von «Abbrechen» im Statusfenster der Stellensuche.
        self._cancel = False
        self.templates_file = templates_file or templates_path()
        # Anzeigenseite nachlesen; im Test durch eine Attrappe ersetzbar.
        self._page_fetcher = page_fetcher or fetch_page
        # Firmenwebsite fuer Anschreiben und Mail; ebenfalls ersetzbar.
        self._company_fetcher = company_fetcher or fetch_site
        # Je Domain nur einmal lesen - auch fuer weitere Stellen derselben Firma.
        self._company_texts: dict[str, tuple[str, str]] = {}
        # Die KI-Zusammenfassung ebenfalls je Firma nur einmal holen.
        self._company_summaries: dict[str, str] = {}
        # Welche Website-Seite fuer den Auszug gelesen wurde, je Stelle.
        self._company_sources: dict[str, str] = {}
        # Einmal geholte Anzeigenseiten nicht erneut laden.
        self._page_texts: dict[str, str] = {}
        # Firmenadressen je Domain nur einmal im Netz suchen.
        self._address_cache: dict[str, tuple[str, str, str]] = {}
        # Bewerbungen, deren Entwurf im Postfach fehlte (je Versandpruefung).
        self.draft_removals = 0
        # Dateien, die beim letzten Entwurf nicht mitgingen (fuer den Hinweis).
        self.missing_attachments: list[str] = []
        # Gmail-Verbindung mit den schon gelesenen Mails, je Zugangsdaten.
        self._gmail: GmailImapClient | None = None
        # PLZ, Ort und Strasse je Stelle pruefen; einmal je Lauf.
        self._addresses: addresses.AddressLookup | None = None
        # Optionale OSM-Gegenprobe: nur auf Klick, mit Abstand und Cache.
        self._osm_client: osm.OSMClient | None = None
        # Fahrstrecken aus OpenStreetMap, hoechstens eine Anfrage je Sekunde.
        self._routing = routing.RoutingClient()
        # Im Leerlauf schon versuchte Fahrstrecken, je Programmstart einmal.
        self._routes_tried: set[str] = set()
        # Geoportal und Telefonbuch; im Test durch eine Attrappe ersetzbar.
        self._address_fetcher = address_fetcher
        # Text der PDF-Beilaen je Anzeige (viele Portale haengen eine an).
        self._pdf_texts: dict[str, str] = {}
        # Inhalt eingebetteter Rahmen (dort steht oft die ganze Ausschreibung).
        self._frame_texts: dict[str, str] = {}
        # Aus Bildern gelesener Text je Anzeige (fuer Portalpruefung).
        self._ocr_texts: dict[str, str] = {}
        # Abgelaufene Anzeigen, deren Datensatz bereits entfernt wurde.
        self._dropped: set[str] = set()
        # Zuletzt zusammengestellte Bewerbung je Stelle (fuer die Vorschau).
        self._previews: dict[str, dict[str, Any]] = {}
        # Dasselbe fuer Nachfragen, damit die Vorlage nicht doppelt laeuft.
        self._follow_up_previews: dict[int, dict[str, Any]] = {}
        # «Passend» heisst: die Anzeige deckt die eigenen Interessen und
        # Faehigkeiten ab. Nach einer Aenderung von Profil, Schwelle oder
        # Regel wird einmal nachgezogen.
        self._reclassify_fit_jobs()
        # Firmenabgleich über das Handelsregister: je Firma nur einmal fragen.
        # Ohne Zugangsdaten laufen die offenen Daten (LINDAS); Zefix ist optional.
        self._lindas = lindas_client
        self._register_cache: dict[str, dict[str, Any]] = {}
        self._register_errors: set[str] = set()

    def _fit_rule_key(self) -> str:
        """Kennung der Regel «Passend» aus Profil und Schwelle.

        Die Trefferquote zaehlt auch die Pflichtanforderungen mit; darum
        gehoeren Werdegang, Ausbildung, Ausweise und die Haekchen aus
        «Persoenliches» in die Kennung.
        """
        profile = self.settings.profile()
        payload = "\n".join(
            [
                FIT_RULE_VERSION,
                str(int(self.settings.number("matching.min_percent", 50))),
                "\n".join(self.settings.interests()),
                "\n".join(self.settings.skills()),
                "\n".join(
                    f"{entry['sprache']}={entry['niveau']}"
                    for entry in self.settings.languages()
                ),
                str(self.settings.flag("matching.readiness_gate", True)),
                "\n".join(
                    f"{key}={profile.get(key) or ''}"
                    for key in sorted(profile)
                ),
                "\n".join(
                    f"{key}={bool(value)}"
                    for key, value in sorted(
                        self.settings.capabilities().items()
                    )
                ),
            ]
        )
        return hashlib.sha1(payload.encode("utf-8")).hexdigest()

    def _reclassify_fit_jobs(self) -> int:
        """Status «Passend»/«Nicht passend» nach der Trefferquote nachziehen.

        Laeuft einmal, wenn sich Profil, Schwelle oder Regel geaendert haben;
        die Kennung steht danach in der Ablage. Geprueft werden beide
        Einteilungen - eine Zeile «Nicht passend» wird also wieder «passend»,
        sobald ihre Trefferquote die Schwelle erreicht. Die Quote zaehlt die
        Pflichtanforderungen der Anzeige mit; eine Stelle ohne Profilstichworte
        braucht die Vorlagenpassung also nicht mehr.
        """
        key = self._fit_rule_key()
        if self.store.meta_get("fit_rule", "") == key:
            return 0
        interests = self.settings.interests()
        skills = self.settings.skills()
        languages = self.settings.languages()
        min_percent = int(self.settings.number("matching.min_percent", 50))
        changed = 0
        for row in self.store.list_jobs(limit=100_000):
            status = str(row.get("status") or "")
            if status not in {"passend", "ohne_passung"}:
                continue
            fit = personal_fit_detail(
                row,
                interests,
                skills,
                languages,
                self.job_readiness(row),
            )[0]
            if fit is None:
                continue
            new_status = fit_status_for(fit, min_percent)
            if new_status != status:
                self.store.update_job(str(row.get("id") or ""), status=new_status)
                changed += 1
        self.store.meta_set("fit_rule", key)
        if changed:
            self.store.log("stelle", f"Passung neu bewertet: {changed} Stellen")
        return changed

    def fit_status(self, row: dict[str, Any]) -> str:
        """Status einer nicht beworbenen Stelle nach der Trefferquote."""
        fit = personal_fit_detail(
            row,
            self.settings.interests(),
            self.settings.skills(),
            self.settings.languages(),
            self.job_readiness(row),
        )[0]
        if fit is None:
            return "neu"
        threshold = int(self.settings.number("matching.min_percent", 50))
        return fit_status_for(fit, threshold)

    def delete_application(self, application_id: int) -> None:
        """Bewerbung loeschen; die Stelle steht danach wieder in der Liste.

        Der Status der Stelle wird neu aus der Trefferquote gesetzt, damit sie
        wie vor der Bewerbung unter «Passend» oder «Nicht passend» erscheint
        und sich erneut vorbereiten laesst.
        """
        application = self.store.get_application(application_id)
        if application is None:
            raise ValueError("Bewerbung nicht gefunden.")
        job_id = self.store.delete_application(application_id)
        row = self.store.get_job(job_id) if job_id else None
        if row:
            # Die neue Einteilung ist nur die Zugabe: Loeschen muss auch dann
            # gelten, wenn die Trefferquote nicht berechnet werden kann.
            try:
                status = self.fit_status(row)
            except Exception as exc:  # noqa: BLE001 - die Stelle bleibt frei
                log.warning("Einteilung nach dem Loeschen fehlt: %s", exc)
                status = "neu"
            self.store.update_job(job_id, status=status)
        self.store.log(
            "bewerbung",
            f"Bewerbung gelöscht: {application.get('company') or ''} "
            f"({application.get('title') or ''})",
        )

    # ------------------------------------------------------------------
    # Vorlagen und Verbindungen
    # ------------------------------------------------------------------
    def templates(self) -> list[Template]:
        return load_templates(self.templates_file)

    def save_templates(self, templates: list[Template]) -> None:
        from .templates import save_templates

        save_templates(self.templates_file, templates)

    def auth(self) -> GraphAuth:
        return GraphAuth(
            self.settings.text("outlook.client_id"),
            tenant=self.settings.text("outlook.tenant", "common") or "common",
            token_file=token_path(),
        )

    def mail_provider(self) -> str:
        return self.settings.mail_provider()

    def outlook_ready(self) -> bool:
        """Ist die gewaehlte E-Mail-Anbindung bereit fuer Entwuerfe?"""
        return self.mail_ready()

    def mail_ready(self) -> bool:
        if self._outlook is not None or self._imap is not None:
            return True
        provider = self.mail_provider()
        if provider == "imap":
            return bool(
                self.settings.text("imap.email").strip()
                and self.settings.text("imap.password")
            )
        if provider != "outlook":
            return False
        if not self.settings.flag("outlook.enabled"):
            return False
        if not self.settings.text("outlook.client_id").strip():
            return False
        try:
            return self.auth().connected()
        except OutlookError:
            return False

    def outlook(self) -> OutlookClient:
        """Client der gewaehlten E-Mail-Anbindung."""
        return self.mail()

    def mail(self) -> OutlookClient | GmailImapClient:
        if self._imap is not None and self.mail_provider() == "imap":
            return self._imap
        if self._outlook is not None:
            return self._outlook
        if self.mail_provider() == "imap":
            email = self.settings.text("imap.email").strip()
            password = self.settings.text("imap.password")
            client = self._gmail
            if (
                client is None
                or client.email != email
                or client.password != password
            ):
                client = self._gmail = GmailImapClient(email, password)
            return client
        return OutlookClient(self.auth())

    def _say(self, message: str) -> None:
        """Zwischenmeldung fuer die Statusleiste; ohne Empfaenger still."""
        if self.progress is None:
            return
        try:
            self.progress(message)
        except Exception:  # noqa: BLE001 - eine Meldung stoppt nichts
            log.debug("Zwischenmeldung nicht angezeigt: %s", message)

    def cancel_search(self) -> None:
        """Bittet den laufenden Suchlauf abzubrechen.

        Der Lauf endet beim naechsten Schritt. Die laufende Anfrage an ein
        Portal wird noch abgewartet; danach bleibt der bisherige Stand in der
        Ablage.
        """
        self._cancel = True

    def _stopped(self) -> bool:
        """Hat der Benutzer den Lauf abgebrochen?"""
        return bool(self._cancel)

    def notify(self, title: str, message: str) -> None:
        self.store.log("hinweis", f"{title}: {message}")
        if self.notifier is not None:
            try:
                self.notifier(title, message)
            except Exception as exc:  # noqa: BLE001 - Hinweis darf nichts stoppen
                log.warning("Hinweis konnte nicht angezeigt werden: %s", exc)

    # ------------------------------------------------------------------
    # KI-Aufbereitung von Anzeige und Texten
    # ------------------------------------------------------------------
    def _digest(self, job: Job) -> JobDigest:
        """Anzeige auslesen - per KI, sonst lokal bereinigt."""
        digest = local_digest(job)
        method = getattr(self._ai, "job_digest", None)
        if callable(method):
            try:
                found = method(job)
                if isinstance(found, JobDigest):
                    digest = found
            except Exception as exc:  # noqa: BLE001 - lokaler Rueckfall
                log.warning("Anzeige konnte nicht gelesen werden: %s", exc)
        digest = self._with_image_contact(job, digest)
        # Einzige Stelle, an der die Empfaengeradresse bereinigt wird.
        digest.contact_email = clean_email(digest.contact_email)
        return digest

    def _with_image_contact(self, job: Job, digest: JobDigest) -> JobDigest:
        """Fehlenden Kontakt aus Anzeigetext, Seite und Bildern lesen."""
        # Namen aus einer Adresse («Heinrich Wild Strasse») taugen nicht als
        # Ansprechperson - weder frisch gelesen noch frueher falsch gespeichert.
        text = self._description_text(job)
        if digest.contact_name and follows_street(
            text, digest.contact_name.split()[-1]
        ):
            digest.contact_name = ""
        if job.contact_name and follows_street(text, job.contact_name.split()[-1]):
            job.contact_name = ""
        # Was die Anzeige schon mitgibt, gilt vor jedem Nachladen.
        digest.contact_email = digest.contact_email or job.contact_email
        digest.contact_name = digest.contact_name or job.contact_name
        if job.contact_email and job.contact_name:
            # Vom Portal ausdruecklich gelieferte Angaben bleiben stehen.
            return digest
        address, person = self._find_contact(job)
        # Der gepruefte Fund ersetzt auch eine nur aus dem Fliesstext
        # abgeleitete Adresse oder Ansprechperson.
        if address:
            digest.contact_email = address
        if person:
            digest.contact_name = person
        return digest

    @staticmethod
    def _contact_domains(job: Job) -> tuple[str, str]:
        """Portaldomain der Anzeige und Domain des Arbeitgebers."""
        portal = domain_of(job.url or job.apply_url)
        raw = job.raw if isinstance(job.raw, dict) else {}
        company = raw.get("company")
        homepage = str(company.get("homepage") or "") if isinstance(company, dict) else ""
        return portal, domain_of(homepage)

    @staticmethod
    def _contact_from_text(
        value: str, portal: str = "", company: str = ""
    ) -> tuple[str, str]:
        """Adresse und Ansprechperson aus einem Textstueck lesen."""
        text = strip_html(value or "")
        # Maskierte Umbrueche aus Skripten kleben sonst an der Adresse.
        text = text.replace("\\n", " ").replace("\\r", " ").replace("\\t", " ")
        if not text.strip():
            return "", ""
        address = application_email(text, portal, company)
        person = name_near_email(text, address) if address else ""
        return (
            address,
            person
            or contact_person(text)
            or contact_name(text)
            or contact_person_by_name(text, portal),
        )

    @staticmethod
    def _description_text(job: Job) -> str:
        """Fliesstext der Anzeige aus den Portalangaben."""
        raw = job.raw if isinstance(job.raw, dict) else {}
        parts = [job.description or ""]
        for key in ("description", "beschreibung", "contact", "kontakt"):
            value = raw.get(key)
            if isinstance(value, str):
                parts.append(value)
        return " ".join(parts)

    def _text_contact(self, job: Job) -> tuple[str, str]:
        """Ansprechperson und Adresse aus dem Fliesstext der Anzeige lesen."""
        return self._contact_from_text(
            self._description_text(job), *self._contact_domains(job)
        )

    def _ai_contact(self, job: Job) -> tuple[str, str]:
        """Erst wenn lokal nichts Zuverlaessiges gefunden wurde: KI fragen.

        Die KI liest nur den vorliegenden Text (Anzeige, eingebettete Seite,
        PDF-Beilage). Ohne eingerichtete KI oder ohne Text entfaellt der Aufruf.
        """
        method = getattr(self._ai, "contact_from_page", None)
        if not callable(method):
            return "", ""
        text = self._everything_text(job, with_images=True)
        if not text.strip():
            return "", ""
        portal, company = self._contact_domains(job)
        try:
            found = method(text, portal=portal, company=company)
        except Exception as exc:  # noqa: BLE001 - lokaler Befund bleibt
            log.info("KI-Kontaktsuche fehlgeschlagen (%s) - lokal weiter", exc)
            return "", ""
        if not isinstance(found, tuple) or len(found) != 2:
            return "", ""
        return str(found[0] or ""), str(found[1] or "")

    def _page_text(self, job: Job) -> str:
        """Text der Anzeigenseite - einmal je Adresse geholt.

        Meldet das Portal die Anzeige als abgelaufen oder deaktiviert, wird
        der Datensatz aus der Ablage entfernt und der Seitentext verworfen:
        die verbleibende Seite zeigt nur noch aehnliche Stellen.
        """
        url = job.url or job.apply_url
        if not url:
            return ""
        if url not in self._page_texts:
            self._page_texts[url] = self._page_fetcher(url)
        page = self._page_texts[url]
        if is_expired_page(page):
            self._drop_expired_job(job)
            return ""
        return page

    def _drop_expired_job(self, job: Job) -> None:
        """Abgelaufene Anzeige aus der Stellenliste nehmen.

        Ohne Bewerbung verschwindet der Datensatz ganz. Haengt eine Bewerbung
        daran, bleibt er fuer Entwurf, Versand und Antworten erhalten und wird
        nur als abgelaufen markiert - aus der Stellenliste ist er damit weg.
        """
        if job.id in self._dropped:
            return
        self._dropped.add(job.id)
        if self.store.application_by_job(job.id) is not None:
            self.store.update_job(job.id, expired_at=now_iso())
            log.info("Anzeige abgelaufen, Bewerbung bleibt: %s", job.id)
            return
        if self.store.delete_job(job.id):
            log.info("Anzeige abgelaufen oder deaktiviert, Stelle entfernt: %s", job.id)

    def _frame_text(self, job: Job) -> str:
        """HTML der eingebetteten Rahmen einer Anzeige - einmal geholt.

        Viele Portale zeigen die Ausschreibung in einem iframe (z. B. bei
        umantis). Dort stehen Ansprechperson und E-Mail; die Portalseite
        selbst nennt oft nur das Portal.
        """
        key = job.url or job.apply_url or job.id
        cached = self._frame_texts.get(key)
        if cached is not None:
            return cached
        raw = job.raw if isinstance(job.raw, dict) else {}
        sources = [self._page_text(job)]
        sources.extend(value for value in raw.values() if isinstance(value, str))
        base = job.url or job.apply_url
        text = ""
        for source in sources:
            if not source:
                continue
            for url in embed.frame_urls(source, base):
                page = self._page_text_for(url)
                if page:
                    text = "\n".join(part for part in (text, page) if part)
        self._frame_texts[key] = text
        return text

    def _pdf_text(self, job: Job) -> str:
        """Text der PDF-Beilaen einer Anzeige - einmal je Anzeige geholt.

        Viele Portale verlinken die Ausschreibung als PDF; dort stehen
        Ansprechperson, E-Mail und Adresse oft im Klartext, waehrend die
        Anzeigenseite selbst nur den Link zeigt.
        """
        key = job.url or job.apply_url or job.id
        cached = self._pdf_texts.get(key)
        if cached is not None:
            return cached
        raw = job.raw if isinstance(job.raw, dict) else {}
        sources = [self._page_text(job), self._frame_text(job)]
        sources.extend(value for value in raw.values() if isinstance(value, str))
        base = job.url or job.apply_url
        text = ""
        for source in sources:
            if not source:
                continue
            found = pdf.text_from_html(source, base)
            if found:
                text = "\n".join(part for part in (text, found) if part)
        self._pdf_texts[key] = text
        return text

    def _find_contact(self, job: Job) -> tuple[str, str]:
        """Kontakt suchen: Anzeigetext, Rahmen, Seite, PDF, dann Bilder."""
        address, person = self._text_contact(job)
        if not address or not person:
            # Eingebettete Ausschreibung zuerst: dort steht die Ansprechperson
            # der Firma, waehrend die Portalseite nur eigene Adressen nennt.
            frame = self._frame_text(job)
            if frame:
                frame_address, frame_person = self._contact_from_text(
                    frame, *self._contact_domains(job)
                )
                address = address or frame_address
                person = person or frame_person
        if not address or not person:
            # Viele Portale betten den Anzeigentext als Seite ein; dort steht
            # die Adresse oft im Fliesstext.
            page = self._page_text(job)
            if page:
                page_address, page_person = self._contact_from_text(
                    page, *self._contact_domains(job)
                )
                address = address or page_address
                person = person or page_person
        if not address or not person:
            # PDF-Beilage vor der Bildauslese: dort steht der Text im Klartext.
            pdf_text = self._pdf_text(job)
            if pdf_text:
                pdf_address, pdf_person = self._contact_from_text(
                    pdf_text, *self._contact_domains(job)
                )
                address = address or pdf_address
                person = person or pdf_person
        if not address or not person:
            image_address, image_person = self._ocr_contact(job)
            address = address or image_address
            person = person or image_person
        # Die KI prueft den bereits geholten Text (Anzeige, Seite, Rahmen,
        # PDF und Bild) und darf lokale Fehlgriffe korrigieren. Uebernommen
        # wird nur, was wirklich im Text steht - sonst bleibt der lokale Fund.
        # Bilder werden nur fuer die KI gelesen; ohne KI bleibt der Lauf billig.
        ai_available = callable(getattr(self._ai, "contact_from_page", None))
        text = self._everything_text(job, with_images=ai_available)
        ai_address, ai_person = self._ai_contact(job)
        if ai_address and self._appears_in(ai_address, text):
            address = ai_address
        # Ein Name, hinter dem eine Strasse steht, gehoert zur Adresse
        # («Heinrich Wild Strasse») und nicht zur Ansprechperson.
        if ai_person and self._ai_person_ok(ai_person, text, job):
            # Ein lokaler Fund mit Anrede oder Vornamen bleibt stehen. Die KI
            # ergänzt nur, wenn lokal nichts Brauchbares da ist – oder
            # bestätigt denselben Nachnamen (etwa die Anrede).
            if not self._name_complete(person) or self._same_surname(
                person, ai_person
            ):
                person = ai_person
        elif not person and address:
            person = name_near_email(text, address)
        return address, person

    def contact_choice(
        self, job: Job, digest: JobDigest | None = None
    ) -> ContactChoice:
        """Name und E-Mail auf allen Seiten einer Stelle zusammentragen.

        Gelesen werden die Portalangabe, der Anzeigetext, die Stellenseite,
        die eingebettete Seite und die PDF-Beilage. Jeder Fund traegt seine
        Herkunft, damit die Oberflaeche bei mehreren Moeglichkeiten fragen
        kann. Die Reihenfolge ist die Reihenfolge der Zuverlaessigkeit.
        """
        digest = digest or self._digest(job)
        portal, company = self._contact_domains(job)
        choice = ContactChoice()

        def add(target: list[ContactCandidate], value: str, source: str) -> None:
            text = re.sub(r"\s+", " ", (value or "").strip())
            if not text:
                return
            key = text.casefold()
            if any(item.value.casefold() == key for item in target):
                return
            target.append(ContactCandidate(text, source))

        portal_name = job.contact_name or digest.contact_name
        if portal_name and follows_street(
            self._description_text(job), portal_name.split()[-1]
        ):
            # Ein Name aus einer Strasse («Heinrich Wild») ist keine Person.
            portal_name = ""
        add(
            choice.emails,
            clean_email(job.contact_email or digest.contact_email),
            "Portalangabe",
        )
        add(choice.names, portal_name, "Portalangabe")
        for source, text in (
            ("Anzeigetext", self._description_text(job)),
            ("Stellenseite", self._page_text(job)),
            ("Eingebettete Seite", self._frame_text(job)),
            ("PDF-Beilage", self._pdf_text(job)),
        ):
            if not text:
                continue
            address, person = self._contact_from_text(text, portal, company)
            if person and follows_street(text, person.split()[-1]):
                person = ""
            add(choice.emails, clean_email(address), source)
            add(choice.names, person, source)
            # «Daniel Grob und das HR-Team» nennt keinen Herrn und keine Frau:
            # bekannte Vornamen mit Nachnamen daneben gelten auch so.
            for extra in contact_persons_by_name(text, portal):
                add(choice.names, extra, source)
        # Fuer das Auswahlfenster genuegen die ersten Funde; alles Weitere
        # waere eine Liste von Teamkollegen.
        choice.emails = choice.emails[:4]
        choice.names = choice.names[:5]
        choice.email = choice.emails[0].value if choice.emails else ""
        choice.name = choice.names[0].value if choice.names else ""
        return choice

    @staticmethod
    def _same_surname(one: str, other: str) -> bool:
        """Nennen beide Angaben denselben Nachnamen?"""
        left = (one or "").split()
        right = (other or "").split()
        if not left or not right:
            return False
        return left[-1].casefold() == right[-1].casefold()

    @staticmethod
    def _company_words(job: Job) -> set[str]:
        """Wörter aus dem Firmennamen, die kein Nachname sind."""
        words = re.split(r"[^0-9A-Za-zÄÖÜäöüß]+", job.company or "")
        return {normalize(word) for word in words if len(word) > 2}

    def _ai_person_ok(self, person: str, text: str, job: Job) -> bool:
        """Taucht die Person der KI wirklich als Ansprechperson auf?

        Der Nachname muss im Text stehen und darf nicht zu einer Strasse
        gehören. Heisst die Firma gleich («Stadler Rail AG»), gilt der Name
        nur, wenn der Text «Frau Stadler» oder «Herr Stadler» nennt – sonst
        wäre «Frau Stadler» aus dem Firmennamen geraten.
        """
        surname = (person or "").split()[-1] if (person or "").strip() else ""
        if not surname or not self._appears_in(surname, text):
            return False
        if follows_street(text, surname):
            return False
        if normalize(surname) in self._company_words(job):
            lowered = text.casefold()
            spelled = surname.casefold()
            if not any(
                f"{title} {spelled}" in lowered
                for title in ("frau", "herr", "herrn")
            ):
                return False
        return True

    @staticmethod
    def _appears_in(value: str, text: str) -> bool:
        """Steht der Wert wirklich im vorgelegten Text (ohne Leerraum)?"""
        needle = re.sub(r"\s+", "", value or "").casefold()
        haystack = re.sub(r"\s+", "", text or "").casefold()
        return bool(needle) and needle in haystack

    def _ocr_text(self, job: Job) -> str:
        """Text aus den Bildern der Anzeige - einmal je Anzeige gelesen."""
        key = job.url or job.apply_url or job.id
        if key in self._ocr_texts:
            return self._ocr_texts[key]
        raw = job.raw if isinstance(job.raw, dict) else {}
        html = " ".join(
            str(value)
            for value in raw.values()
            if isinstance(value, str) and "<img" in value.lower()
        )
        text = ""
        if html and ocr.available():
            text = ocr.text_from_html(html, job.url or job.apply_url)
        self._ocr_texts[key] = text
        return text

    def _ocr_contact(self, job: Job) -> tuple[str, str]:
        """Ansprechperson und Adresse aus den Bildern der Anzeige lesen."""
        text = self._ocr_text(job)
        if not text.strip():
            return "", ""
        addresses = emails(text)
        return (addresses[0] if addresses else ""), (
            contact_person(text) or contact_name(text)
        )

    # ------------------------------------------------------------------
    # Firmenadresse (Strasse und Postleitzahl)
    # ------------------------------------------------------------------
    @staticmethod
    def _portal_address(job: Job) -> tuple[str, str]:
        """Adresse aus den Portalangaben - ohne Netzzugriff.

        Strasse, Hausnummer und PLZ des Firmensitzes gelten nur, wenn der
        Sitz in derselben Gemeinde liegt wie die Stelle. Sonst wuerde aus
        «Pumpwerkstrasse 4, 8370 Sirnach» und dem Arbeitsort «9542
        Münchwilen» eine falsche Mischadresse. Die Hausnummer gehoert nur
        zur Strasse des Firmensitzes, nicht zu einer Arbeitsstrasse.
        """
        if Pipeline._manual_address(job):
            # Eine manuell gepflegte Adresse bleibt unveraendert.
            return str(job.street or "").strip(), str(job.zip or "").strip()
        raw = job.raw if isinstance(job.raw, dict) else {}
        company = raw.get("company") if isinstance(raw.get("company"), dict) else {}
        place = clean_place(job.city)
        company_place = clean_place(str(company.get("city") or ""))
        same_place = not (place and company_place) or addresses.same_place(
            place, company_place
        )
        street = str(job.street or "").strip()
        if not street and same_place:
            street = str(company.get("street") or "").strip()
            number = str(company.get("houseNumber") or "").strip()
            if street and number and number not in street.split():
                street = f"{street} {number}"
        zip_code = str(job.zip or "").strip()
        if not zip_code:
            zip_code = str(
                (company.get("zip") if same_place else "")
                or raw.get("workplaceZip")
                or ""
            ).strip()
        return street, zip_code

    @staticmethod
    def _manual_address(job: Job, contact: bool = False) -> bool:
        """Ist die Adresse von Hand gepflegt und damit vor dem Netz geschuetzt?"""
        raw = job.raw if isinstance(job.raw, dict) else {}
        if contact:
            if bool(raw.get("contact_address_manual")):
                return True
            if bool(raw.get("address_manual")) and addresses.same_address(
                job.work_address_parts(), job.contact_address_parts()
            ):
                return True
            return False
        return bool(raw.get("address_manual"))

    @staticmethod
    def _manual_record(
        street: str,
        zip_code: str,
        city: str,
        previous: Any = None,
    ) -> dict[str, Any]:
        """Ampelbefund einer manuell geprueften Adresse (immer gruen)."""
        key = addresses.address_key(street, zip_code, city)
        reason = "Manuell geprüft und eingetragen."
        if (
            isinstance(previous, dict)
            and str(previous.get("key") or "") == key
            and str(previous.get("status") or "") == addresses.ADDRESS_VERIFIED
            and str(previous.get("reason") or "") == reason
        ):
            return previous
        return {
            "key": key,
            "checked_at": now_iso(),
            "status": addresses.ADDRESS_VERIFIED,
            "reason": reason,
            "sources": ["Manuell gepflegt"],
            "notes": [],
        }

    @staticmethod
    def _add_candidate(
        entries: list[dict[str, str]],
        seen: set[str],
        label: str,
        street: Any,
        zip_code: Any,
        city: Any,
    ) -> None:
        """Eine gefundene Adresse zur Liste hinzufuegen, doppelte weglassen."""
        clean_street = " ".join(str(street or "").split())
        clean_code = str(zip_code or "").strip()
        clean_city = " ".join(str(city or "").split())
        if not (clean_street or clean_code or clean_city):
            return
        key = addresses.address_key(clean_street, clean_code, clean_city)
        if key in seen:
            return
        seen.add(key)
        entries.append(
            {
                "label": label,
                "street": clean_street,
                "zip": clean_code,
                "city": clean_city,
            }
        )

    @staticmethod
    def _candidate_from_text(text: str) -> tuple[str, str, str]:
        """«Strasse 1, 9000 Ort» in Strasse, PLZ und Ort zerlegen."""
        value = str(text or "").strip()
        if ", " in value:
            street, place = value.split(", ", 1)
        else:
            street, place = "", value
        parts = place.strip().split(" ", 1)
        if len(parts) == 2 and re.fullmatch(r"\d{4}", parts[0]):
            return street.strip(), parts[0], parts[1].strip()
        return street.strip(), "", place.strip()

    def address_candidates(self, job_id: str) -> list[dict[str, str]]:
        """Gefundene Adressen einer Stelle mit ihrer Herkunft."""
        row = self.store.get_job(job_id)
        if row is None:
            return []
        job = Job.from_row(row)
        entries: list[dict[str, str]] = []
        seen: set[str] = set()

        def add(label: str, street: Any, zip_code: Any, city: Any) -> None:
            self._add_candidate(entries, seen, label, street, zip_code, city)

        add("Gespeichert (Arbeitsadresse)", job.street, job.zip, job.city)
        contact = job.contact_address_parts()
        if not addresses.same_address(job.work_address_parts(), contact):
            add("Gespeichert (Kontaktadresse)", contact[0], contact[1], contact[2])
        raw = job.raw if isinstance(job.raw, dict) else {}
        for item in raw.get("address_candidates") or []:
            if isinstance(item, dict):
                add(
                    str(item.get("label") or "Gefunden"),
                    item.get("street"),
                    item.get("zip"),
                    item.get("city"),
                )
        company = raw.get("company") if isinstance(raw.get("company"), dict) else {}
        street = str(company.get("street") or "").strip()
        number = str(
            company.get("houseNumber") or company.get("house_number") or ""
        ).strip()
        if street and number and number not in street.split():
            street = f"{street} {number}"
        add(
            "Anzeige (Firmensitz)",
            street,
            company.get("zip"),
            company.get("city"),
        )
        add(
            "Anzeige (Arbeitsort)",
            raw.get("workplaceStreet") or raw.get("workplace_street"),
            raw.get("workplaceZip") or raw.get("workplace_zip"),
            raw.get("workplaceCity") or raw.get("workplace_city") or job.city,
        )
        register = raw.get("register") if isinstance(raw.get("register"), dict) else {}
        reg_addr = (
            register.get("address")
            if isinstance(register.get("address"), dict)
            else {}
        )
        if reg_addr:
            label = (
                "Zefix"
                if str(register.get("source") or "").lower() == "zefix"
                else "LINDAS"
            )
            add(
                f"Handelsregister ({label})",
                reg_addr.get("street"),
                reg_addr.get("zip"),
                reg_addr.get("city"),
            )
        for check_key in ("address_check", "contact_address_check"):
            check = raw.get(check_key)
            if not isinstance(check, dict):
                continue
            for note in check.get("notes") or []:
                text = str(note)
                for prefix, source in (
                    ("Telefonbuch nennt: ", "Telefonbuch"),
                    ("Firmenwebsite nennt: ", "Firmenwebsite"),
                ):
                    if text.startswith(prefix):
                        found = self._candidate_from_text(text[len(prefix) :])
                        add(source, found[0], found[1], found[2])
        return entries

    def save_manual_address(
        self,
        job_id: str,
        *,
        street: str = "",
        zip_code: str = "",
        city: str = "",
        contact_street: str = "",
        contact_zip: str = "",
        contact_city: str = "",
    ) -> str:
        """Adresse von Hand speichern; sie wird nie mehr aus dem Netz ersetzt."""
        row = self.store.get_job(job_id)
        if row is None:
            raise ValueError("Diese Stelle steht nicht mehr in der Ablage.")
        job = Job.from_row(row)
        old_address = (
            str(row.get("street") or ""),
            str(row.get("zip") or ""),
            str(row.get("city") or ""),
        )
        old_company = str(row.get("company") or "")
        # Andere Stellen derselben Firma mit genau dieser alten Adresse haben
        # denselben Fehler und werden gleich mitgeaendert.
        siblings = [
            other
            for other in self.store.jobs_with_address(
                old_company, old_address[0], old_address[1], old_address[2]
            )
            if str(other.get("id") or "") != job_id
        ]
        clean_street = " ".join(str(street or "").split())
        clean_code = clean_zip(zip_code)
        clean_city = " ".join(str(city or "").split())
        contact = (
            " ".join(str(contact_street or "").split()),
            clean_zip(contact_zip),
            " ".join(str(contact_city or "").split()),
        )
        if not any(contact):
            # Keine eigene Kontaktadresse: sie folgt der Arbeitsadresse.
            contact = (clean_street, clean_code, clean_city)
        raw = dict(job.raw) if isinstance(job.raw, dict) else {}
        raw["address_manual"] = True
        raw["contact_address_manual"] = True
        raw["address_check"] = self._manual_record(
            clean_street, clean_code, clean_city, raw.get("address_check")
        )
        raw["contact_address_check"] = self._manual_record(
            contact[0], contact[1], contact[2], raw.get("contact_address_check")
        )
        self.store.update_job(
            job_id,
            street=clean_street,
            zip=clean_code,
            city=clean_city,
            contact_street=contact[0],
            contact_zip=contact[1],
            contact_city=contact[2],
            distance_km=None,
            raw=json.dumps(raw, ensure_ascii=False),
        )
        # Arbeitsweg neu rechnen - die Adresse selbst bleibt wie eingetragen.
        stored = self.store.get_job(job_id)
        if stored is not None:
            try:
                self._complete_address(Job.from_row(stored))
            except Exception as exc:  # noqa: BLE001 - Speichern gilt trotzdem
                log.info(
                    "Arbeitsweg nach manueller Adresse nicht berechenbar (%s): %s",
                    job_id,
                    exc,
                )
        changed_siblings = self._update_address_siblings(
            siblings,
            old_address,
            (clean_street, clean_code, clean_city),
            contact,
        )
        place = " ".join(part for part in (clean_code, clean_city) if part)
        formatted = ", ".join(part for part in (clean_street, place) if part)
        if changed_siblings:
            suffix = (
                "1 weitere Stelle mit derselben alten Adresse wurde ebenfalls geändert."
                if changed_siblings == 1
                else f"{changed_siblings} weitere Stellen mit derselben alten Adresse wurden ebenfalls geändert."
            )
            self.store.log(
                "stelle",
                f"Adresse manuell gespeichert ({job.company}): {formatted}. {suffix}",
            )
            return (
                f"Adresse gespeichert: {formatted}. {suffix} "
                "Sie wird nicht mehr aus dem Internet überschrieben."
            )
        self.store.log(
            "stelle", f"Adresse manuell gespeichert ({job.company}): {formatted}"
        )
        return (
            f"Adresse gespeichert: {formatted}. "
            "Sie wird nicht mehr aus dem Internet überschrieben."
        )

    def _update_address_siblings(
        self,
        siblings: list[dict[str, Any]],
        old_address: tuple[str, str, str],
        work: tuple[str, str, str],
        contact: tuple[str, str, str],
    ) -> int:
        """Gleiche alte Adresse bei denselben Stellen mit der neuen ersetzen."""
        changed = 0
        for other in siblings:
            other_id = str(other.get("id") or "")
            if not other_id:
                continue
            other_job = Job.from_row(other)
            raw = dict(other_job.raw) if isinstance(other_job.raw, dict) else {}
            raw["address_manual"] = True
            raw["address_check"] = self._manual_record(
                work[0], work[1], work[2], raw.get("address_check")
            )
            fields: dict[str, Any] = {
                "street": work[0],
                "zip": work[1],
                "city": work[2],
                "distance_km": None,
            }
            # Eine eigene Kontaktadresse bleibt; war sie gleich der alten
            # Arbeitsadresse, folgt sie der neuen Eingabe mit.
            contact_follows = addresses.same_address(
                other_job.contact_address_parts(), old_address
            )
            if contact_follows:
                raw["contact_address_manual"] = True
                raw["contact_address_check"] = self._manual_record(
                    contact[0],
                    contact[1],
                    contact[2],
                    raw.get("contact_address_check"),
                )
                fields.update(
                    {
                        "contact_street": contact[0],
                        "contact_zip": contact[1],
                        "contact_city": contact[2],
                    }
                )
            fields["raw"] = json.dumps(raw, ensure_ascii=False)
            self.store.update_job(other_id, **fields)
            stored = self.store.get_job(other_id)
            if stored is not None:
                try:
                    self._complete_address(Job.from_row(stored))
                except Exception as exc:  # noqa: BLE001 - Speichern gilt trotzdem
                    log.info(
                        "Arbeitsweg nach manueller Adresse nicht berechenbar (%s): %s",
                        other_id,
                        exc,
                    )
            changed += 1
        return changed

    @staticmethod
    def _address_from_text(text: str, city: str = "") -> tuple[str, str, str]:
        """Strasse, Postleitzahl und Ort aus einer Seite lesen.

        Strasse und PLZ muessen zur selben Anschrift gehoeren: sonst mischt
        der Text die Strasse der einen Firma mit der PLZ einer anderen. Mit
        ``city`` zaehlt nur eine Anschrift in dieser Ortschaft. Eine
        vollstaendige Anschrift geht vor. Ein Ort, der kein Ortsname ist
        («PD Dr.»), zaehlt nicht.
        """
        partial = ("", "", "")
        for street, zip_code, found in address_text.page_addresses(text):
            place = clean_place(found)
            if not place:
                continue
            if city and not address_text.place_fits(city, place):
                continue
            if street:
                return street, zip_code, place
            if not partial[1]:
                partial = ("", zip_code, place)
        return partial

    def _page_text_for(self, url: str) -> str:
        """Seite einmal holen - gleicher Zwischenspeicher wie die Kontaktsuche."""
        if url not in self._page_texts:
            self._page_texts[url] = self._page_fetcher(url)
        return self._page_texts[url]

    def _lookup_address(self, job: Job) -> tuple[str, str, str]:
        """Firmenadresse: Portalangaben, sonst Firmenseite und Impressum.

        Gelesen wird nur, was im Portal steht oder klar im Seitentext zu
        erkennen ist (Strasse mit Hausnummer, vierstellige PLZ, Ort). Die KI
        ist hier bewusst nicht beteiligt, damit nie eine erfundene Adresse im
        Brief landet; bleibt die Adresse unklar, bleibt sie leer. Fehlt die
        Website des Betriebs, gilt die Domain der Bewerbungsadresse - ausser
        es ist ein Portal oder ein privater Mailanbieter.
        """
        if self._manual_address(job):
            return str(job.street or "").strip(), str(job.zip or "").strip(), ""
        street, zip_code = self._portal_address(job)
        if street and zip_code:
            return street, zip_code, ""
        raw = job.raw if isinstance(job.raw, dict) else {}
        company = raw.get("company") if isinstance(raw.get("company"), dict) else {}
        homepage = str(company.get("homepage") or "").strip()
        if not homepage:
            mail_domain = domain_of(job.contact_email)
            portal = domain_of(job.url or job.apply_url)
            if (
                mail_domain
                and mail_domain not in _PRIVATE_MAIL_DOMAINS
                and mail_domain != portal
            ):
                homepage = f"https://{mail_domain}"
        if not homepage:
            return street, zip_code, ""
        domain = domain_of(homepage) or homepage
        # Je Ort zwischenspeichern: eine Firma mit mehreren Standorten hat an
        # jedem Ort eine eigene Adresse.
        cache_key = f"{domain}|{normalize(job.city)}"
        cached = self._address_cache.get(cache_key)
        if cached:
            return self._with_found_address(street, zip_code, cached)
        best = ("", "", "")
        base = homepage.rstrip("/")
        for url in (homepage, f"{base}/impressum", f"{base}/kontakt"):
            page = self._page_text_for(url)
            if not page:
                continue
            found_street, found_zip, found_city = self._address_from_text(
                page, job.city
            )
            if found_street:
                # Strasse, PLZ und Ort stammen immer von derselben Seite.
                best = (found_street, found_zip, found_city)
                break
            if found_zip and not best[1]:
                best = (found_street, found_zip, found_city)
        if any(best):
            self._address_cache[cache_key] = best
        return self._with_found_address(street, zip_code, best)

    @staticmethod
    def _with_found_address(
        street: str, zip_code: str, found: tuple[str, str, str]
    ) -> tuple[str, str, str]:
        """Portalangaben mit der gefundenen Anschrift ergaenzen, nie mischen."""
        found_street, found_zip, found_city = found
        if zip_code and found_zip and clean_zip(zip_code) != found_zip:
            return street, zip_code, ""
        if (
            street
            and found_street
            and not address_text.same_street(street, found_street)
        ):
            return street, zip_code, ""
        return street or found_street, zip_code or found_zip, found_city

    @staticmethod
    def _fitting_address(
        city: str, street: str, zip_code: str, found_city: str
    ) -> tuple[str, str, str]:
        """Nur eine Adresse, die zur Ortschaft der Stelle passt.

        Nennt die Quelle eine andere Gemeinde, gehoeren Strasse und PLZ zu
        ihr und nicht zur Stelle (etwa die Adresse des Jobvermittlers). Dann
        bleibt die Adresse leer, statt Orte zu mischen.
        """
        place = clean_place(city)
        found = clean_place(found_city)
        if place and found and not addresses.same_place(place, found):
            return "", "", ""
        return street, zip_code, found_city

    @staticmethod
    def _contact_follows_address(job: Job) -> bool:
        """Ist die Kontaktadresse nur eine unvollstaendige Kopie der Arbeitsadresse?\n\n        Fehlt eine eigene Kontaktadresse oder fehlt ihr die Strasse, gilt die\n        eine genannte Adresse fuer beide. Zwei verschiedene Strassen bleiben\n        getrennt.\n        """
        contact = (
            str(job.contact_street or ""),
            str(job.contact_zip or ""),
            str(job.contact_city or ""),
        )
        work = (str(job.street or ""), str(job.zip or ""), str(job.city or ""))
        if not any(part.strip() for part in contact):
            return True
        if addresses.same_address(contact, work):
            return True
        c_street = " ".join(contact[0].split()).casefold()
        w_street = " ".join(work[0].split()).casefold()
        c_zip = clean_zip(contact[1])
        w_zip = clean_zip(work[1])
        c_city = clean_place(contact[2])
        w_city = clean_place(work[2])
        if c_street and w_street:
            return address_text.same_street(c_street, w_street)
        if c_zip and w_zip and c_zip != w_zip:
            return False
        if c_city and w_city and not addresses.same_place(c_city, w_city):
            return False
        if c_street and not w_street:
            return bool(
                (c_zip and c_zip == w_zip)
                or (c_city and w_city and addresses.same_place(c_city, w_city))
            )
        if w_street and not c_street:
            return bool(
                (c_zip and c_zip == w_zip)
                or (c_city and w_city and addresses.same_place(c_city, w_city))
            )
        if c_zip and w_zip and c_zip == w_zip:
            return True
        if c_city and w_city and addresses.same_place(c_city, w_city):
            return True
        return False

    @staticmethod
    def _postal_address(job: Job) -> str:
        """Anschrift für Vorschau und Anschreiben (Kontaktadresse)."""
        street, zip_code, city = job.contact_address_parts()
        lines = [
            job.company.strip(),
            street.strip(),
            " ".join(
                part for part in (zip_code.strip(), city.strip()) if part
            ),
        ]
        return "\n".join(line for line in lines if line)

    def contact_check(self, job_id: str) -> list[str]:
        """Vor dem Entwurf melden, welche Kontaktdaten noch fehlen.

        Fehlendes wird zuerst aus dem Anzeigetext und dann aus Bildern der
        Anzeige gelesen; was danach fehlt, fragt die Oberflaeche von Hand ab,
        bevor der Entwurf entsteht.
        """
        row = self.store.get_job(job_id)
        if row is None:
            return []
        job = Job.from_row(row)
        # Nur die gespeicherte Adresse gilt als bekannt; die erste Adresse
        # aus dem Anzeigentext kann eine Frageadresse sein.
        address = job.contact_email
        portal = domain_of(job.url or job.apply_url)
        if address and portal and domain_of(address) == portal:
            # Nur die Adresse des Portals selbst: keine Bewerbungsadresse.
            address = ""
        person = job.contact_name
        if not address or not person:
            # Zuerst der Fliesstext: viele Anzeigen nennen die Adresse nur dort
            # und verlinken im Kontaktfeld bloss ein Bewerbungsformular.
            found_address, found_person = self._find_contact(job)
            updates: dict[str, Any] = {}
            if found_address and found_address != address:
                # Auch eine falsch aus dem Text abgeleitete Adresse ersetzen.
                address = found_address
                updates["contact_email"] = found_address
            if not person and found_person:
                person = found_person
                updates["contact_name"] = found_person
            if updates and self.store.get_job(job_id) is not None:
                self.store.update_job(job_id, **updates)
                log.info("Kontakt aus der Anzeige gelesen: %s", job_id)
        gaps: list[str] = []
        if not address:
            gaps.append("email")
        if not person:
            gaps.append("anrede")
        return gaps

    # ------------------------------------------------------------------
    # Datensaetze vervollstaendigen
    # ------------------------------------------------------------------
    def complete_job(self, job_id: str) -> bool:
        """Eine gespeicherte Stelle um fehlende Kontaktdaten ergaenzen."""
        row = self.store.get_job(job_id)
        if row is None:
            return False
        # Ein Klick auf die Stelle darf sofort neu suchen.
        return self._complete_job(Job.from_row(row), retry=True)

    @staticmethod
    def _form_source(job: Job) -> str:
        """Seite, auf der das Bewerbungsformular liegen kann."""
        apply_url = (job.apply_url or "").strip()
        if apply_url.lower().startswith(("http://", "https://")):
            if apply_url != (job.url or "").strip():
                return apply_url
        return ""

    def _detect_form(self, job: Job) -> bool | None:
        """Formular auf der Bewerbungsseite suchen (None = nicht erreichbar).

        Geprueft werden die Bewerbungsseite und die Anzeige selbst, danach die
        eingebetteten Seiten und die Bewerben-Verweise - ostjob.ch etwa zeigt
        das Formular im iframe des Arbeitgebersystems oder hinter dem Knopf
        «Jetzt bewerben». Ein solcher Knopf, der ins Web fuehrt, gilt selbst
        schon als Bewerbungsformular: die Felder des Bewerbungssystems stehen
        oft erst im Browser und nicht im HTML. Auf den Folgeseiten zaehlt auch
        ein «Apply»-Knopf ohne Link (Skript-Formular). Verlangt die erreichte
        Seite die Bewerbung aber ausdruecklich per E-Mail, bleibt das F weg.
        Hoechstens vier Seiten je Stelle und zwei Schritte tief, damit fremde
        Seiten den Lauf nicht aufhalten.
        """
        apply_url = (job.apply_url or "").strip()
        if apply_url.lower().startswith("mailto:"):
            # Bewerbung per E-Mail - dort gibt es kein Formular.
            return False
        if mentions_application_portal(job.description, generic=True):
            # Die Ausschreibung nennt ein Bewerberportal oder «Portal»: Dort
            # gibt es ein Formular, ohne dass eine Seite geholt werden muss.
            return True
        job_url = (job.url or "").strip()
        queue: list[tuple[str, int]] = []
        for candidate in (self._form_source(job), job_url):
            if candidate and candidate.lower().startswith(("http://", "https://")):
                if candidate not in (entry for entry, _depth in queue):
                    queue.append((candidate, 0))
        had_queue = bool(queue)
        checked: set[str] = set()
        pages = 0
        reached = False
        apply_seen = False
        email_only = False
        while queue and pages < 4:
            url, depth = queue.pop(0)
            if url in checked:
                continue
            checked.add(url)
            page = self._page_text(job) if url == job_url else self._page_text_for(url)
            pages += 1
            if not page:
                continue
            reached = True
            if has_apply_button(page) and not is_email_application_page(page):
                # Ein Knopf «Bewerben» ohne Link fuehrt zur Bewerbung: die
                # Felder stehen erst im Browser. Verlangt die Seite die
                # Bewerbung per E-Mail, bleibt das F weg.
                return True
            if has_application_form(page):
                return True
            embedded = embedded_application_links(page, url)
            links = application_links(page, url)
            if links or embedded:
                # Ein Knopf «Jetzt bewerben» fuehrt zur Bewerbung, auch wenn
                # das System die Felder erst mit Skripten aufbaut. Ob dort ein
                # Formular wartet oder nur eine Mailadresse, sagt aber erst die
                # Zielseite - sie wird unten mitverfolgt. Dasselbe gilt fuer
                # den Bewerbungslink in den Daten der Seite (jobs.ch).
                apply_seen = True
            elif depth >= 1 and mentions_application_action(page):
                # «Apply» steht auf der Folgeseite als Knopf ohne Link: die
                # Seite ist trotzdem der Weg zur Bewerbung (Skript-Formular).
                apply_seen = True
            if url != job_url and is_application_page(page, url):
                # Die eingebettete Bewerbungsseite nennt den Prozess im Kopf.
                return True
            if not links and url != job_url and is_email_application_page(page):
                # Hier endet der Weg bei einer Mailadresse: kein Formular.
                email_only = True
            if depth >= 2:
                continue
            for link in application_form_links(page, url):
                if link not in checked:
                    queue.append((link, depth + 1))
        # Das Portal kann auch nur in der PDF-Beilage oder auf einem Bild
        # stehen. Dort zaehlt auch das blosse «Portal»; auf der Portalseite
        # selbst nur «Bewerberportal»/«Bewerbungsportal».
        application_text = "\n".join(
            part
            for part in (
                self._description_text(job),
                self._pdf_text(job),
                self._ocr_text(job),
            )
            if part
        )
        if mentions_application_portal(application_text, generic=True):
            return True
        page_text = "\n".join(
            part
            for part in (
                application_text,
                self._page_text(job),
                self._frame_text(job),
            )
            if part
        )
        text = page_text
        if mentions_application_portal(text):
            return True
        method = getattr(self._ai, "application_portal", None)
        if text.strip() and callable(method):
            try:
                answer = method(text)
            except Exception as exc:  # noqa: BLE001 - lokaler Befund bleibt
                log.info("KI-Portalpruefung fehlgeschlagen (%s) - lokal weiter", exc)
                answer = None
            if answer is True:
                return True
        if apply_seen:
            # Ein Knopf ins Web gilt als Bewerbungsformular - ausser die
            # erreichte Seite verlangt die Bewerbung selbst per E-Mail.
            return False if email_only else True
        if not had_queue:
            # Ohne Seiten-URL bleibt nur der Text, die PDF-Beilage und das Bild.
            return False
        return False if reached else None

    def _everything_text(self, job: Job, with_images: bool = False) -> str:
        """Alles, was ueber Kontakt und Bewerbungsverfahren Auskunft gibt."""
        parts = [
            self._description_text(job),
            self._page_text(job),
            self._frame_text(job),
            self._pdf_text(job),
        ]
        if with_images:
            parts.append(self._ocr_text(job))
        return "\n".join(part for part in parts if part)

    def _mark_form(self, job: Job, force: bool = False) -> bool:
        """Ergebnis der Formularpruefung an der Stelle vermerken."""
        if job.form_checked and not force:
            return True
        found = self._detect_form(job)
        if found is None:
            return False
        if self.store.get_job(job.id) is None:
            return False
        self.store.update_job(job.id, has_form=int(found), form_checked=1)
        job.has_form = found
        job.form_checked = True
        return True

    def _check_stored_forms(
        self,
        seen: set[str],
        limit: int | None = None,
        force: bool = False,
    ) -> int:
        """Alle offenen Stellen des Bestands auf ein Formular pruefen.

        Ohne Grenze: die Pruefung kostet hoechstens eine Seite je Stelle, und
        eine veraltete Markierung soll nicht viele Laeufe lang stehen bleiben.
        ``force`` sieht auch bereits gepruefte Stellen noch einmal an.
        """
        done = 0
        attempts = 0
        for row in self.store.list_jobs(limit=100_000 if limit is None else 400):
            if limit is not None and attempts >= limit:
                break
            job = Job.from_row(row)
            if not job.id or job.id in seen:
                continue
            if job.form_checked and not force:
                continue
            if str(row.get("status") or "") in {"archiviert"}:
                continue
            if self._stopped():
                break
            attempts += 1
            self._say(f"Formular prüfen: {job.title} bei {job.company}")
            if self._mark_form(job, force=force):
                done += 1
        return done

    def check_expired_jobs(
        self, limit: int | None = None, max_age_hours: float | None = None
    ) -> int:
        """Gespeicherte Anzeigen auf «abgelaufen» pruefen - auch ohne Suchlauf.

        Gedacht fuer den Hintergrund: ``limit=None`` nimmt alle faelligen
        Zeilen, ``max_age_hours`` laesst kuerzlich gepruefte aus, damit nicht
        bei jedem Lauf dieselben Seiten geholt werden.
        """
        return self._check_expired_jobs(
            set(), limit=limit, max_age_hours=max_age_hours
        )

    def _check_expired_jobs(
        self,
        seen: set[str],
        limit: int | None = 15,
        max_age_hours: float | None = None,
    ) -> int:
        """Gespeicherte Stellen auf «abgelaufen» pruefen und entfernen.

        Je Suchlauf eine begrenzte Zahl, die aeltesten Anzeigen zuerst
        (siehe ``Store.jobs_for_expiry_check``). Meldet die Seite die Anzeige
        als abgelaufen oder antwortet sie mit HTTP 404/410, verschwindet die
        Zeile; eine vorhandene Bewerbung haelt den Datensatz.
        """
        removed = 0
        attempts = 0
        batch = 100_000 if limit is None else limit + len(seen)
        cutoff = ""
        if max_age_hours is not None:
            cutoff = (
                datetime.now(timezone.utc) - timedelta(hours=float(max_age_hours))
            ).isoformat(timespec="seconds")
        for row in self.store.jobs_for_expiry_check(limit=batch):
            if limit is not None and attempts >= limit:
                break
            if cutoff and str(row.get("expiry_checked_at") or "") > cutoff:
                # Erst kuerzlich geprueft: der naechste Lauf nimmt sie wieder.
                continue
            job = Job.from_row(row)
            if not job.id or job.id in seen:
                continue
            url = (job.url or job.apply_url or "").strip()
            if not url.lower().startswith(("http://", "https://")):
                continue
            if self._stopped():
                break
            attempts += 1
            if attempts % 5 == 0:
                self._say(f"Ablauf prüfen: {job.title} ({attempts} Stellen)")
            # Seite aus diesem Lauf wiederverwenden, sonst jetzt holen. Der
            # Text wird nicht behalten: ein Lauf ueber alle Stellen wuerde
            # sonst Hunderte Seiten im Speicher sammeln.
            page = self._page_texts.get(url)
            if page is None:
                page = self._page_fetcher(url)
            if not page:
                # Kein Netz oder Fehler: beim naechsten Lauf nochmals.
                continue
            if is_expired_page(page):
                self._drop_expired_job(job)
                row_after = self.store.get_job(job.id)
                if row_after is None or row_after.get("expired_at"):
                    removed += 1
                continue
            self.store.update_job(job.id, expiry_checked_at=now_iso())
        return removed

    @staticmethod
    def _name_complete(value: str | None) -> bool:
        """Anrede oder Vorname vorhanden? Beides ist Pflicht.

        «Herr Müller» und «Frau Meier» genügen, ebenso ein Name mit Vornamen
        («Daniel Grob»). Ein blosser Nachname («Müller») reicht nicht: dann
        wird das Inserat noch einmal nach Anrede oder Vornamen abgesucht.
        """
        text = str(value or "").strip()
        if not text:
            return False
        if text.casefold().startswith(("herr ", "frau ")):
            return True
        return bool(split_person_name(text).first)

    @staticmethod
    def _missing_contact_fields(job: Job) -> list[str]:
        """Welche Kontaktangaben fehlen noch?"""
        missing: list[str] = []
        if not job.contact_email:
            missing.append("contact_email")
        if not Pipeline._name_complete(job.contact_name):
            missing.append("contact_name")
        # Eine manuell gepflegte Adresse gilt als vollstaendig; fehlende
        # Teile holt das Programm nicht aus dem Internet nach.
        if not job.street and not Pipeline._manual_address(job):
            missing.append("street")
        if not job.zip and not Pipeline._manual_address(job):
            missing.append("zip")
        return missing

    # So lange gilt eine vergebliche Kontaktsuche als frisch.
    CONTACT_RETRY = timedelta(days=7)

    def _tried_recently(self, job: Job, missing: list[str]) -> bool:
        """Wurde fuer genau diese fehlenden Angaben gerade schon gesucht?"""
        row = self.store.get_job(job.id) or {}
        tried = str(row.get("contact_tried_at") or "")
        fields = str(row.get("contact_tried_for") or "")
        if not tried or fields != ",".join(missing):
            return False
        try:
            moment = datetime.fromisoformat(tried)
        except ValueError:
            return False
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) - moment < self.CONTACT_RETRY

    def drop_if_expired(self, job_id: str) -> bool:
        """Anzeige holen und entfernen, wenn sie nicht mehr verfuegbar ist.

        Gedacht fuer den Klick auf «Stelle oeffnen»: Meldet die Seite die
        Anzeige als abgelaufen oder antwortet sie mit HTTP 404/410, ist die
        Zeile sofort weg. Eine vorhandene Bewerbung bleibt erhalten.
        """
        row = self.store.get_job(job_id)
        if row is None:
            return False
        job = Job.from_row(row)
        url = (job.url or job.apply_url or "").strip()
        if not url.lower().startswith(("http://", "https://")):
            return False
        page = self._page_fetcher(url)
        if not is_expired_page(page):
            return False
        self._drop_expired_job(job)
        row_after = self.store.get_job(job_id)
        return row_after is None or bool(row_after.get("expired_at"))

    def _place_hints(self, job: Job) -> bool:
        """Strasse aus der Klammer des Ortes holen, bevor die Adresse geprüft wird.

        «St. Gallen (Neumarkt 4)»: «Neumarkt 4» ist die Strasse, der Ort ist
        «St. Gallen». Das läuft vor jeder Netzabfrage, damit eine bekannte
        Strasse im Feld steht und das Telefonbuch keine fremde ergänzt.
        """
        if Pipeline._manual_address(job):
            return False
        updates: dict[str, Any] = {}
        current = (job.street or "").strip()
        if not current:
            street = bracket_street(job.city)
            if street:
                updates["street"] = street
        place = clean_place(job.city)
        if place and place != (job.city or "").strip():
            updates["city"] = place
        if not updates:
            return False
        self.store.update_job(job.id, **updates)
        for key, value in updates.items():
            setattr(job, key, value)
        return True

    def _complete_job(self, job: Job, *, retry: bool = False) -> bool:
        """Name, E-Mail und Adresse nachschauen, solange sie fehlen.

        Gelesen wird nur, was Anzeige, Portal, PDF-Beilage oder Firmenseite
        klar hergeben; geraten wird nichts, und vorhandene Angaben bleiben
        stehen. Uebersprungen wird erst ein Datensatz, dessen Zeile in der
        Stellentabelle alle Angaben zeigt - fehlt eines, wird bei der
        naechsten Suche erneut nachgesehen.
        """
        contact_follows = self._contact_follows_address(job)
        missing = self._missing_contact_fields(job)
        if not missing:
            return False
        if not retry and self._tried_recently(job, missing):
            # Dieselben Angaben fehlten vor wenigen Tagen schon. Netze und KI
            # geben so bald nichts Neues her; der Lauf haengt nicht wieder an
            # dieser Anzeige. Nach einer Woche wird erneut gesucht, und die
            # Klicks «Neu laden» und «Adressen prüfen» suchen sofort.
            return False
        # Zuerst die Angaben aus der Anzeige selbst: Strasse aus der Klammer
        # des Ortes, Ort ohne Klammer. Erst danach fragt das Programm Netze.
        self._place_hints(job)
        updates: dict[str, Any] = {}
        # Fehlt die Anrede oder der Vorname, zaehlt der Name als unvollstaendig
        # und die Anzeige wird noch einmal danach abgesucht.
        name_incomplete = not self._name_complete(job.contact_name)
        if not job.contact_email or name_incomplete:
            address, person = self._find_contact(job)
            portal = domain_of(job.url or job.apply_url)
            # Die Adresse des Portals selbst ist keine Bewerbungsadresse.
            if address and not (portal and domain_of(address) == portal):
                if not job.contact_email:
                    updates["contact_email"] = address
            if person and name_incomplete and self._name_complete(person):
                updates["contact_name"] = person
        if self.store.get_job(job.id) is None:
            # Die Anzeige war abgelaufen; der Datensatz ist bereits entfernt.
            return False
        if not (job.street and job.zip and job.city) and not self._manual_address(job):
            street, zip_code, found_city = self._lookup_address(job)
            if not (street and zip_code and found_city):
                # Bleibt die Firmenseite stumm, steht die Adresse oft in der
                # PDF-Beilage der Anzeige.
                pdf_street, pdf_zip, pdf_city = self._address_from_text(
                    self._pdf_text(job), job.city
                )
                street = street or pdf_street
                zip_code = zip_code or pdf_zip
                found_city = found_city or pdf_city
            street, zip_code, found_city = Pipeline._fitting_address(
                job.city, street, zip_code, found_city
            )
            if street and not job.street:
                updates["street"] = street
            if zip_code and not job.zip:
                updates["zip"] = zip_code
            if found_city and not job.city:
                updates["city"] = found_city
            if contact_follows and any(
                key in updates for key in ("street", "zip", "city")
            ):
                updates["contact_street"] = updates.get("street", job.street)
                updates["contact_zip"] = updates.get("zip", job.zip)
                updates["contact_city"] = updates.get("city", job.city)
        values = {
            "contact_email": job.contact_email,
            "contact_name": job.contact_name,
            "street": job.street,
            "zip": job.zip,
            "city": job.city,
        }
        values.update(updates)
        # Nur zur Information (wann zuletzt gesucht, was damals fehlte); der
        # Vermerk blockiert keinen neuen Versuch, solange etwas fehlt.
        self.store.update_job(
            job.id,
            contact_tried_at=now_iso(),
            contact_tried_for=",".join(
                key for key, value in values.items() if not value
            ),
            **updates,
        )
        if not updates:
            return False
        log.info(
            "Stelle vervollstaendigt: %s (%s)", job.id, ", ".join(sorted(updates))
        )
        return True

    def _home_point(self) -> tuple[float, float] | None:
        """Eigene Koordinaten; ohne sie der Mittelpunkt des Wohnorts.

        Fehlen Breiten- und Laengengrad in den Einstellungen, gilt das
        Zentrum der eigenen PLZ. Der Weg ist dann etwas grob, aber jede
        Stelle bekommt einen Wert.
        """
        home = home_coordinates(self.settings)
        if home is not None:
            return home
        profile = self.settings.profile() if hasattr(self.settings, "profile") else {}
        place = str(profile.get("wohnort") or "").strip()
        code = str(profile.get("plz") or "").strip()
        if not (place or code):
            return None
        centre = self._address_lookup().town_centre(code, place)
        if centre is None:
            return None
        try:
            return float(centre.latitude), float(centre.longitude)
        except (TypeError, ValueError):
            return None

    def _address_lookup(self) -> addresses.AddressLookup:
        """Adressabgleich mit Zwischenspeicher, einmal je Lauf."""
        if self._addresses is None:
            self._addresses = addresses.AddressLookup(
                fetch=self._address_fetcher,
                phone_fetch=self._address_fetcher,
                phonebook_key=self.settings.text("search.phonebook_key"),
            )
        return self._addresses

    @staticmethod
    def _same_address_parts(
        one_street: Any,
        one_zip: Any,
        one_city: Any,
        street: str,
        zip_code: str,
        city: str,
    ) -> bool:
        """Sind Strasse, PLZ und Ort dieselbe Adresse?"""
        return bool(
            one_street
            and one_zip
            and one_city
            and address_text.same_street(str(one_street), street)
            and clean_zip(str(one_zip)) == clean_zip(zip_code)
            and addresses.same_place(str(one_city), city)
        )

    def _website_address_match(
        self, job: Job, street: str, zip_code: str, city: str
    ) -> tuple[bool, str]:
        """Nennt die Firmenwebsite dieselbe Adresse? Liefert (Treffer, andere)."""
        raw = job.raw if isinstance(job.raw, dict) else {}
        company = raw.get("company") if isinstance(raw.get("company"), dict) else {}
        homepage = str(company.get("homepage") or "").strip()
        if not homepage:
            mail_domain = domain_of(job.contact_email)
            portal = domain_of(job.url or job.apply_url)
            if (
                mail_domain
                and mail_domain not in _PRIVATE_MAIL_DOMAINS
                and mail_domain != portal
            ):
                homepage = f"https://{mail_domain}"
        if not homepage:
            return False, ""
        base = homepage.rstrip("/")
        other = ""
        for url in (homepage, f"{base}/impressum", f"{base}/kontakt"):
            try:
                page = self._page_text_for(url)
            except Exception:  # noqa: BLE001 - eine kaputte Seite ist kein Fehler
                page = ""
            if not page:
                continue
            # Eine Seite nennt oft mehrere Standorte; einer davon genuegt.
            for found_street, found_zip, found_city in address_text.page_addresses(
                page
            ):
                if not found_street or not address_text.place_fits(city, found_city):
                    continue
                if self._same_address_parts(
                    found_street, found_zip, found_city, street, zip_code, city
                ):
                    return True, ""
                if not other:
                    other = f"{found_street}, {found_zip} {found_city}"
        return False, other

    def _verify_address(
        self,
        job: Job,
        street: str,
        zip_code: str,
        city: str,
        lookup: Any,
        *,
        osm_key: str = "osm_check",
    ) -> dict[str, Any] | None:
        """Adresse streng pruefen und die Belege fuer die Ampelfarbe liefern.

        Gruen nur, wenn das amtliche Geoportal genau diese Hausadresse
        bestaetigt und eine Firmenquelle (Telefonbuch, Handelsregister,
        Firmenwebsite) die Firma an dieser Adresse nennt. Rot, wenn das
        Geoportal die Hausadresse nicht kennt. Sonst orange.
        """
        check = getattr(lookup, "address_check", None)
        if not callable(check):
            return None
        street = " ".join(str(street or "").split())
        zip_code = clean_zip(zip_code)
        city = clean_place(city)
        key = addresses.address_key(street, zip_code, city)
        base = {"key": key, "checked_at": now_iso()}
        if not (street and zip_code and city):
            return {
                **base,
                "status": addresses.ADDRESS_UNSURE,
                "reason": "Adresse unvollständig.",
                "sources": [],
                "notes": [],
            }
        if not re.fullmatch(r"\d{4}", zip_code):
            return {
                **base,
                "status": addresses.ADDRESS_WRONG,
                "reason": "PLZ hat nicht vier Ziffern.",
                "sources": [],
                "notes": [],
            }
        if re.search(r"[/|]", city):
            return {
                **base,
                "status": addresses.ADDRESS_WRONG,
                "reason": "Ort nennt mehrere Orte.",
                "sources": [],
                "notes": [],
            }
        if not addresses.looks_like_street(street):
            return {
                **base,
                "status": addresses.ADDRESS_UNSURE,
                "reason": "Keine Hausnummer.",
                "sources": [],
                "notes": [],
            }
        official = check(street, zip_code, city)
        official_status = str(official.get("status") or "")
        if official_status == "unavailable":
            return {
                **base,
                "status": addresses.ADDRESS_UNSURE,
                "reason": "Geoportal nicht erreichbar – Adresse nicht geprüft.",
                "sources": [],
                "notes": [],
            }
        if official_status != "confirmed":
            reason = "Amtliche Hausadresse im Geoportal nicht gefunden."
            nearest = getattr(lookup, "nearest_numbers", None)
            numbers = nearest(street, zip_code, city) if callable(nearest) else []
            if numbers:
                name, number = address_text.split_street(street)
                reason = (
                    f"Hausnummer {number} ist an der Strasse «{name}» amtlich "
                    f"nicht erfasst. Nächste erfasste Nummern: {', '.join(numbers)}."
                )
            return {
                **base,
                "status": addresses.ADDRESS_WRONG,
                "reason": reason,
                "sources": [],
                "notes": self._phonebook_note(job, street, zip_code, city, lookup),
            }
        sources = ["Geoportal: Hausadresse bestätigt"]
        notes: list[str] = []
        confirmed = False
        entry = None
        try:
            entry = lookup.phone_entry(job.company, city, zip_code)
        except Exception:  # noqa: BLE001 - Telefonbuch ist nur ein Beleg
            entry = None
        if entry is not None:
            if self._same_address_parts(
                getattr(entry, "street", ""),
                getattr(entry, "zip", ""),
                getattr(entry, "city", ""),
                street,
                zip_code,
                city,
            ):
                confirmed = True
                sources.append("Telefonbuch: Firma an dieser Adresse bestätigt")
            elif getattr(entry, "street", "") and getattr(entry, "zip", ""):
                notes.append(
                    f"Telefonbuch nennt: {entry.street}, {entry.zip} {entry.city}"
                )
        raw = job.raw if isinstance(job.raw, dict) else {}
        reg = raw.get("register") if isinstance(raw.get("register"), dict) else {}
        reg_addr = (
            reg.get("address") if isinstance(reg.get("address"), dict) else {}
        )
        if reg_addr and self._same_address_parts(
            reg_addr.get("street"),
            reg_addr.get("zip"),
            reg_addr.get("city"),
            street,
            zip_code,
            city,
        ):
            confirmed = True
            label = (
                "Zefix"
                if str(reg.get("source") or "").lower() == "zefix"
                else "LINDAS"
            )
            sources.append(f"Handelsregister ({label}): Adresse bestätigt")
        osm_check = raw.get(osm_key)
        if isinstance(osm_check, dict) and str(osm_check.get("key") or "") == key:
            osm_status = str(osm_check.get("status") or "")
            if osm_status == "found":
                sources.append("OSM: Firma und Adresse gefunden (Hinweis)")
            elif osm_status == "other_address":
                label = str(
                    osm_check.get("name") or osm_check.get("display_name") or ""
                ).strip()
                notes.append(
                    "OSM nennt die Firma an anderer Adresse"
                    + (f": {label}" if label else "")
                )
        if not confirmed:
            try:
                site_ok, site_note = self._website_address_match(
                    job, street, zip_code, city
                )
            except Exception:  # noqa: BLE001 - Website ist nur ein Beleg
                site_ok, site_note = False, ""
            if site_ok:
                confirmed = True
                sources.append("Firmenwebsite: Firma an dieser Adresse bestätigt")
            elif site_note:
                notes.append(f"Firmenwebsite nennt: {site_note}")
        if not confirmed:
            status = addresses.ADDRESS_UNSURE
            reason = (
                "Geoportal bestätigt die Adresse; Firma an dieser Adresse "
                "nicht bestätigt."
            )
        elif notes:
            status = addresses.ADDRESS_UNSURE
            reason = "Quellen widersprechen sich; Adresse nicht sicher verifiziert."
        else:
            status = addresses.ADDRESS_VERIFIED
            reason = "Adresse durch Geoportal und Firmenquelle bestätigt."
        return {
            **base,
            "status": status,
            "reason": reason,
            "sources": sources,
            "notes": notes,
        }

    @staticmethod
    def _point_of(target: Any) -> tuple[float, float] | None:
        """Koordinaten eines Treffers als Zahlenpaar."""
        try:
            return float(target.latitude), float(target.longitude)
        except (AttributeError, TypeError, ValueError):
            return None

    def _way_to(
        self, home: tuple[float, float], point: tuple[float, float]
    ) -> dict[str, Any]:
        """Fahrstrecke zum Ziel; ohne Routendienst vorlaeufig die Luftlinie."""
        try:
            route = self._routing.drive(home, point)
        except routing.RoutingError as exc:
            log.info("Fahrstrecke nicht abrufbar: %s", exc)
            route = None
        if route is not None:
            return {"mode": "road", "km": route.km, "minutes": route.minutes}
        return {
            "mode": "air",
            "km": round(haversine_km(home[0], home[1], point[0], point[1]), 1),
        }

    @staticmethod
    def _phonebook_note(
        job: Job, street: str, zip_code: str, city: str, lookup: Any
    ) -> list[str]:
        """Welche Adresse das Telefonbuch statt der falschen nennt."""
        notes: list[str] = []
        try:
            entry = lookup.phone_entry(job.company, city, zip_code)
        except Exception:  # noqa: BLE001 - nur ein Hinweis
            entry = None
        if (
            entry is not None
            and getattr(entry, "street", "")
            and getattr(entry, "zip", "")
            and not address_text.same_street(entry.street, street)
        ):
            notes.append(f"Telefonbuch nennt: {entry.street}, {entry.zip} {entry.city}")
        return notes

    @staticmethod
    def _official_street(lookup: Any, street: str, zip_code: str, city: str) -> str:
        """Amtliche Schreibweise der Strasse, soweit der Abgleich sie kennt."""
        spelling = getattr(lookup, "official_spelling", None)
        if not callable(spelling):
            return street
        return str(spelling(street, zip_code, city) or street)

    def _load_osm_cache(self) -> dict[str, Any]:
        raw = self.store.meta_get("osm_cache", "")
        if not raw:
            return {}
        try:
            payload = json.loads(raw)
        except ValueError:
            return {}
        return payload if isinstance(payload, dict) else {}

    def _save_osm_cache(self, cache: dict[str, Any]) -> None:
        # Der Zwischenspeicher waechst nur mit verschiedenen Adressen.
        if len(cache) > 2000:
            cache = dict(list(cache.items())[-2000:])
        self.store.meta_set(
            "osm_cache", json.dumps(cache, ensure_ascii=False, sort_keys=True)
        )

    @staticmethod
    def _osm_age(value: Any) -> timedelta | None:
        """Wie alt ist ein gespeicherter Zeitstempel? None ohne gueltigen Wert."""
        text = str(value or "").strip()
        if not text:
            return None
        try:
            moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return None
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) - moment

    def _osm_fresh(self, result: dict[str, Any]) -> bool:
        """Gilt ein OSM-Ergebnis noch, oder ist es zur Neuprufung faellig?"""
        status = str(result.get("status") or "")
        if status in {"", "unavailable", "incomplete"}:
            return False
        age = self._osm_age(result.get("checked_at"))
        if age is None:
            # Aeltere Eintraege ohne Zeitstempel bleiben gueltig.
            return True
        return age < OSM_RECHECK_AFTER

    @staticmethod
    def _job_address_variants(job: Job) -> list[dict[str, Any]]:
        """Arbeitsadresse und - falls verschieden - Kontaktadresse."""
        def make(
            kind: str,
            parts: tuple[str, str, str],
            raw_key: str,
            check_key: str,
        ) -> dict[str, Any]:
            return {
                "kind": kind,
                "label": "Arbeitsadresse" if kind == "work" else "Kontaktadresse",
                "street": " ".join(str(parts[0] or "").split()),
                "zip": clean_zip(parts[1]),
                "city": clean_place(parts[2]),
                "raw_key": raw_key,
                "check_key": check_key,
            }

        work = make("work", job.work_address_parts(), "osm_check", "address_check")
        contact = make(
            "contact",
            job.contact_address_parts(),
            "contact_osm_check",
            "contact_address_check",
        )
        variants = [work]
        if not addresses.same_address(
            (work["street"], work["zip"], work["city"]),
            (contact["street"], contact["zip"], contact["city"]),
        ):
            variants.append(contact)
        return variants

    @staticmethod
    def _variant_check_usable(job: Job, variant: dict[str, Any]) -> bool:
        if not (variant["street"] and variant["zip"] and variant["city"]):
            return False
        raw = job.raw if isinstance(job.raw, dict) else {}
        check = raw.get(variant["check_key"])
        if not isinstance(check, dict):
            return False
        key = addresses.address_key(
            variant["street"], variant["zip"], variant["city"]
        )
        if str(check.get("key") or "") != key:
            return False
        return str(check.get("status") or "") in {
            addresses.ADDRESS_VERIFIED,
            addresses.ADDRESS_WRONG,
            addresses.ADDRESS_UNSURE,
        }

    def _address_check_usable(self, row: dict[str, Any]) -> bool:
        """Hat die Zeile fuer die Arbeitsadresse schon einen Ampelbefund?"""
        job = Job.from_row(row)
        return self._variant_check_usable(job, self._job_address_variants(job)[0])

    def _all_address_checks_usable(self, row: dict[str, Any]) -> bool:
        """Haben alle vorhandenen Adressen einen passenden Ampelbefund?"""
        job = Job.from_row(row)
        return all(
            self._variant_check_usable(job, variant)
            for variant in self._job_address_variants(job)
        )

    def _next_osm_job_id(self) -> str:
        """Eine faellige Adresse fuer die OSM-Gegenprobe im Leerlauf waehlen.

        Faellig sind Adressen ohne OSM-Ergebnis, mit altem Ergebnis, nach
        einem Netzfehler oder ohne Ampelbefund. Die aelteste Pruefung kommt
        zuerst. Ohne Hausnummer wird nicht gefragt. Sind Arbeits- und
        Kontaktadresse verschieden, zaehlt jede fuer sich.
        """
        cache = self._load_osm_cache()
        best_id = ""
        best_rank: str | None = None
        for row in self.store.list_jobs(limit=100_000):
            if str(row.get("status") or "") in {"archiviert"}:
                continue
            job = Job.from_row(row)
            raw = job.raw if isinstance(job.raw, dict) else {}
            job_rank: str | None = None
            for variant in self._job_address_variants(job):
                street = variant["street"]
                zip_code = variant["zip"]
                city = variant["city"]
                if not (street and zip_code and city):
                    continue
                if not addresses.looks_like_street(street):
                    continue
                key = osm.query_key(job.company, street, zip_code, city)
                existing_raw = raw.get(variant["raw_key"])
                existing = (
                    existing_raw
                    if isinstance(existing_raw, dict)
                    and str(existing_raw.get("key") or "") == key
                    else None
                )
                cached = cache.get(key)
                cached = cached if isinstance(cached, dict) else None
                result = existing if existing is not None else cached
                if result is not None:
                    status = str(result.get("status") or "")
                    age = self._osm_age(result.get("checked_at"))
                    if status == "unavailable":
                        if age is None or age < OSM_RETRY_AFTER:
                            continue
                        rank = str(result.get("checked_at") or "")
                    elif self._osm_fresh(result):
                        # Frisches Ergebnis: nur faellig, wenn es noch nicht an
                        # der Stelle steht oder die Ampel noch keinen Befund hat.
                        if existing is not None and self._variant_check_usable(
                            job, variant
                        ):
                            continue
                        rank = str(result.get("checked_at") or "")
                        if existing is None and not result.get("key"):
                            rank = ""
                    else:
                        rank = str(result.get("checked_at") or "")
                else:
                    rank = ""
                if job_rank is None or rank < job_rank:
                    job_rank = rank
            if job_rank is None:
                continue
            if best_rank is None or job_rank < best_rank:
                best_rank = job_rank
                best_id = str(job.id or "")
        return best_id

    def _route_next(self) -> str:
        """Im Leerlauf eine Luftlinie durch die Fahrstrecke ersetzen."""
        for row in self.store.list_jobs(limit=100_000):
            job_id = str(row.get("id") or "")
            if (
                not job_id
                or job_id in self._routes_tried
                or str(row.get("status") or "") in {"archiviert", "ignoriert"}
                or row.get("distance_km") is None
                or routing.is_driven(row.get("raw"), row.get("distance_km"))
            ):
                continue
            self._routes_tried.add(job_id)
            try:
                self._complete_address(Job.from_row(row))
            except Exception as exc:  # noqa: BLE001 - Hintergrundlauf bleibt still
                log.info("Fahrstrecke im Leerlauf nicht moeglich (%s): %s", job_id, exc)
                return ""
            stored = self.store.get_job(job_id)
            if stored is not None and routing.is_driven(
                stored.get("raw"), stored.get("distance_km")
            ):
                return job_id
            return ""
        return ""

    def osm_check_next(self) -> str:
        """Im Leerlauf eine faellige Adresse per OSM pruefen und markieren.

        Gibt die Kennung der geprueften Stelle zurueck oder "", wenn nichts
        faellig ist. Fehlt ein Ampelbefund, wird die Adresse im selben Lauf
        nach den strengen Regeln geprueft, damit die Tabelle sie einfaerben
        kann. Fehlende OSM-Eintraege bleiben Hinweise, keine Fehler.
        """
        routed = self._route_next()
        if routed:
            return routed
        job_id = self._next_osm_job_id()
        if not job_id:
            return ""
        self.osm_check(job_id)
        row = self.store.get_job(job_id)
        if row is not None and not self._all_address_checks_usable(row):
            try:
                self._complete_address(Job.from_row(row))
            except Exception as exc:  # noqa: BLE001 - Hintergrundlauf bleibt still
                log.info("Adresspruefung im Leerlauf nicht moeglich (%s): %s", job_id, exc)
        return job_id

    def _osm_check_call(
        self,
        company: str,
        street: str,
        zip_code: str,
        city: str,
        *,
        min_interval: float | None = None,
    ) -> dict[str, Any]:
        """OSM-Abfrage mit optionalem Mindestabstand.

        Eigene OSM-Clients und Attrappen mit vier Parametern funktionieren
        weiter; ein Client mit ``min_interval`` bekommt den Abstand mit.
        """
        client = self._osm_client
        if client is None:
            self._osm_client = osm.OSMClient()
            client = self._osm_client
        if min_interval is None:
            return client.check(company, street, zip_code, city)
        try:
            return client.check(
                company, street, zip_code, city, min_interval=min_interval
            )
        except TypeError:
            try:
                parameters = inspect.signature(client.check).parameters
            except (TypeError, ValueError):
                raise
            accepts = "min_interval" in parameters or any(
                parameter.kind is inspect.Parameter.VAR_KEYWORD
                for parameter in parameters.values()
            )
            if accepts:
                raise
            return client.check(company, street, zip_code, city)

    def osm_check(self, job_id: str) -> str:
        """OSM-Gegenprobe fuer eine Stelle - auf Klick oder im Leerlauf.

        Die Antwort wird je Firma und Adresse in der Ablage zwischengespeichert.
        Unterscheiden sich Arbeits- und Kontaktadresse, werden beide getrennt
        und mit fuenf Sekunden Abstand abgefragt. Fehlende OSM-Eintraege sind
        ein Hinweis, kein Fehler. Ein Netzfehler wird nicht gespeichert, damit
        es spaeter erneut versucht werden kann.
        """
        row = self.store.get_job(job_id)
        if row is None:
            return "Diese Stelle steht nicht mehr in der Ablage."
        job = Job.from_row(row)
        variants = self._job_address_variants(job)
        if not any(
            variant["street"] and variant["zip"] and variant["city"]
            for variant in variants
        ):
            return "OSM-Gegenprobe nicht möglich: Adresse unvollständig."
        raw = dict(job.raw) if isinstance(job.raw, dict) else {}
        cache = self._load_osm_cache()
        cache_changed = False
        raw_changed = False
        multi = len(variants) > 1
        lines: list[str] = []
        log_lines: list[str] = []
        for variant in variants:
            street = variant["street"]
            zip_code = variant["zip"]
            city = variant["city"]
            if not (street and zip_code and city):
                hint = osm.hint_text({"status": "incomplete"})
                lines.append(
                    f"{variant['label']}: {hint}" if multi else hint
                )
                continue
            key = osm.query_key(job.company, street, zip_code, city)
            from_cache = False
            cached = raw.get(variant["raw_key"])
            if (
                isinstance(cached, dict)
                and str(cached.get("key") or "") == key
                and self._osm_fresh(cached)
            ):
                result = dict(cached)
                from_cache = True
            else:
                stored = cache.get(key)
                if isinstance(stored, dict) and self._osm_fresh(stored):
                    result = dict(stored)
                    from_cache = True
                else:
                    try:
                        result = self._osm_check_call(
                            job.company,
                            street,
                            zip_code,
                            city,
                            min_interval=(
                                osm.DIFFERENT_ADDRESS_INTERVAL if multi else None
                            ),
                        )
                    except osm.OSMError as exc:
                        result = {"status": "unavailable", "detail": str(exc)}
                    result = dict(result)
                    result["key"] = key
                    result.setdefault("checked_at", now_iso())
                    if str(result.get("status") or "") != "unavailable":
                        cache[key] = dict(result)
                        cache_changed = True
            result = dict(result)
            result["key"] = key
            result.setdefault("checked_at", now_iso())
            if raw.get(variant["raw_key"]) != result:
                raw[variant["raw_key"]] = result
                raw_changed = True
            hint = osm.hint_text(result)
            line = hint + (" (aus Cache)" if from_cache else "")
            lines.append(
                f"{variant['label']}: {line}" if multi else line
            )
            if str(result.get("status") or "") not in {"unavailable", "incomplete"}:
                label = (
                    f"OSM-Gegenprobe ({job.company}, {variant['label']}): {hint}"
                    if multi
                    else f"OSM-Gegenprobe ({job.company}): {hint}"
                )
                log_lines.append(label)
        if cache_changed:
            self._save_osm_cache(cache)
        if raw_changed:
            self.store.update_job(job.id, raw=json.dumps(raw, ensure_ascii=False))
        for entry in log_lines:
            self.store.log("hinweis", entry)
        return "\n".join(lines)

    def _complete_address(self, job: Job) -> bool:
        """Strasse, PLZ, Ort und Arbeitsweg einer Stelle nachziehen.

        Prueft PLZ und Ort gegeneinander, holt eine fehlende PLZ zum Ort und
        eine fehlende Strasse aus dem Telefonbuch. Sind Strasse, PLZ und Ort
        beisammen, wird der Arbeitsweg ab der eigenen Adresse berechnet -
        aber nur, solange noch keiner gespeichert ist. Erfunden wird nichts:
        was keine Quelle hergibt, bleibt leer.
        """
        contact_follows = self._contact_follows_address(job)
        work_manual = self._manual_address(job)
        contact_manual = self._manual_address(job, contact=True)
        # Zuerst die Strasse aus der Klammer des Ortes setzen. Sonst sucht
        # das Telefonbuch eine Strasse, obwohl die Anzeige sie schon nennt.
        self._place_hints(job)
        contact_hints: dict[str, Any] = {}
        if not contact_manual:
            if not job.contact_street and job.contact_city:
                hint = bracket_street(job.contact_city)
                if hint:
                    contact_hints["contact_street"] = hint
            contact_place = clean_place(job.contact_city)
            if (
                contact_place
                and job.contact_city
                and contact_place != str(job.contact_city).strip()
            ):
                contact_hints["contact_city"] = contact_place
        if contact_hints:
            self.store.update_job(job.id, **contact_hints)
            for key, value in contact_hints.items():
                setattr(job, key, value)
        if not work_manual and job.city and not looks_like_place(job.city):
            # «2026 PD Dr.» ist kein Ort. Mit ihm ist die ganze Adresse
            # unbrauchbar: Strasse, PLZ, Ort, Kanton und Weg fallen weg.
            # Die nächste Prüfung sucht alles neu.
            clear: dict[str, Any] = {
                "street": "",
                "zip": "",
                "city": "",
                "canton": "",
                "distance_km": None,
            }
            if contact_follows and not contact_manual:
                clear.update(
                    {
                        "contact_street": "",
                        "contact_zip": "",
                        "contact_city": "",
                    }
                )
            self.store.update_job(job.id, **clear)
            job.street = job.zip = job.city = job.canton = ""
            job.distance_km = None
            if contact_follows and not contact_manual:
                job.contact_street = job.contact_zip = job.contact_city = ""
        lookup = self._address_lookup()
        if work_manual:
            # Manuell gepflegte Adresse: keine Korrektur aus dem Netz.
            done = addresses.Address(
                street=" ".join(str(job.street or "").split()),
                zip=clean_zip(job.zip),
                city=clean_place(job.city),
            )
        else:
            try:
                done = lookup.complete(
                    company=job.company,
                    street=job.street,
                    zip_code=job.zip,
                    city=job.city,
                )
            except (geocode.GeocodeError, phonebook.PhonebookError) as exc:
                log.info("Adressabgleich nicht moeglich (%s): %s", job.id, exc)
                return False
        labels = {
            "street": "Strasse",
            "zip": "PLZ",
            "city": "Ort",
            "contact_street": "Strasse Kontakt",
            "contact_zip": "PLZ Kontakt",
            "contact_city": "Ort Kontakt",
        }
        updates: dict[str, Any] = {}
        if not work_manual and done.street and done.zip:
            spelled = self._official_street(lookup, done.street, done.zip, done.city)
            if spelled != done.street:
                done = replace(done, street=spelled)
        if not work_manual:
            for key, value in (
                ("street", done.street),
                ("zip", done.zip),
                ("city", done.city),
            ):
                if value and value != getattr(job, key):
                    updates[key] = value
            # Eine Angabe, die keine Strasse ist («Pizolcenter Restaurant»), und
            # fuer die auch das Telefonbuch nichts kennt, wird geleert.
            if job.street and not done.street and not addresses.looks_like_street(job.street):
                updates["street"] = ""
            # Eine PLZ, die nicht zum Ort passte, wurde verworfen. Sie muss auch
            # aus der Zeile verschwinden, sonst bliebe die Mischung stehen.
            if not done.zip and job.zip and done.city:
                updates["zip"] = ""
            # Dasselbe fuer die Strasse: sie gehoerte zur verworfenen PLZ.
            if not done.street and job.street and done.zip != job.zip:
                updates["street"] = ""
            # Eine Ortsliste («Horgen / Lyss / St. Gallen») bleibt nie stehen.
            # Belegt keine Quelle den einen Ort, fallen Ort, PLZ, Strasse und der
            # alte Arbeitsweg weg. Geraten wird nichts.
            if not done.city and job.city and re.search(r"[/|]", job.city):
                updates["city"] = ""
                updates["zip"] = ""
                updates["street"] = ""
                updates["distance_km"] = None

        def final_value(key: str, attr: str) -> str:
            if key in updates:
                return str(updates[key] or "")
            return str(getattr(job, attr) or "")

        work_final = (
            final_value("street", "street"),
            final_value("zip", "zip"),
            final_value("city", "city"),
        )

        # Kontaktadresse getrennt nachziehen. Ist nur eine Adresse bekannt,
        # bleibt sie mit der Arbeitsadresse gleich; das wird auch in der
        # Ablage nachgetragen.
        if contact_follows:
            if not contact_manual:
                for attr, value in zip(
                    ("contact_street", "contact_zip", "contact_city"), work_final
                ):
                    if value != str(getattr(job, attr) or ""):
                        updates[attr] = value
            contact_final = work_final
        elif contact_manual:
            contact_final = (
                str(job.contact_street or ""),
                str(job.contact_zip or ""),
                str(job.contact_city or ""),
            )
        else:
            try:
                contact_done = lookup.complete(
                    company=job.company,
                    street=job.contact_street,
                    zip_code=job.contact_zip,
                    city=job.contact_city,
                )
            except (geocode.GeocodeError, phonebook.PhonebookError):
                contact_done = None
            if contact_done is not None and contact_done.street and contact_done.zip:
                spelled = self._official_street(
                    lookup, contact_done.street, contact_done.zip, contact_done.city
                )
                if spelled != contact_done.street:
                    contact_done = replace(contact_done, street=spelled)
            if contact_done is not None:
                for attr, value in (
                    ("contact_street", contact_done.street),
                    ("contact_zip", contact_done.zip),
                    ("contact_city", contact_done.city),
                ):
                    if value and value != getattr(job, attr):
                        updates[attr] = value
                if (
                    job.contact_street
                    and not contact_done.street
                    and not addresses.looks_like_street(job.contact_street)
                ):
                    updates["contact_street"] = ""
                if not contact_done.zip and job.contact_zip and contact_done.city:
                    updates["contact_zip"] = ""
                if (
                    not contact_done.street
                    and job.contact_street
                    and contact_done.zip != job.contact_zip
                ):
                    updates["contact_street"] = ""
                if (
                    not contact_done.city
                    and job.contact_city
                    and re.search(r"[/|]", job.contact_city)
                ):
                    updates["contact_city"] = ""
                    updates["contact_zip"] = ""
                    updates["contact_street"] = ""
            contact_final = (
                final_value("contact_street", "contact_street"),
                final_value("contact_zip", "contact_zip"),
                final_value("contact_city", "contact_city"),
            )

        # Kanton aus der PLZ: «9000» ergibt «SG», auch wenn das Inserat keinen
        # Kanton nannte. Das gilt bei jeder Ergänzung, auch wenn nur die
        # Strasse nachgetragen wird und die PLZ schon stimmt. Es ist kein
        # Adress-Fortschritt und zählt nicht als Ergänzung, sonst belegt es
        # den knappen Platz je Lauf.
        code = canton_code(job.canton, work_final[1])
        if code and code != str(job.canton or "").strip().upper():
            self.store.update_job(job.id, canton=code)
        centre = False
        # Der Arbeitsweg folgt der Arbeitsadresse. Hat sie sich gerade geaendert,
        # wird er neu gerechnet - sonst bliebe der alte Wert aus einer
        # falschen Ortschaft stehen.
        address_changed = any(
            key in updates for key in ("street", "zip", "city")
        )
        # Portale liefern nur den Mittelpunkt der Ortschaft. Sobald die
        # Hausadresse bekannt ist, zaehlt der Weg bis zu ihr; der Vermerk in
        # ``raw`` sagt, fuer welche Adresse der gespeicherte Weg gilt.
        raw = dict(job.raw) if isinstance(job.raw, dict) else {}
        home = self._home_point()
        way_key = (
            f"{addresses.address_key(done.street, done.zip, done.city)}"
            f"|{home[0]:.4f},{home[1]:.4f}"
            if home is not None
            else ""
        )
        # Gerechnet wird immer zum Arbeitsort, nie zur Kontaktadresse. Nennt
        # die Anzeige keinen, zaehlt hoechstens die Karte des Portals; beim
        # Jobvermittler gehoert die Strasse zu seinem Buero.
        unknown_place = not work_manual and routing.workplace_missing(raw)
        broker = not work_manual and (
            self._broker_company(job) or looks_like_broker(job.company)
        )
        if way_key and unknown_place:
            way_key += "|portal"
        elif way_key and broker:
            way_key += "|vermittler"
        known_way = routing.way_of(raw, job.distance_km)
        exact_way = (
            known_way.get("key") == way_key and known_way.get("mode") == "road"
        )
        missing_way = job.distance_km is None or address_changed
        way: dict[str, Any] | None = None
        if home is not None and not exact_way and unknown_place:
            point = routing.portal_point(raw)
            if point is not None:
                way = self._way_to(home, point)
                way.update({"key": way_key, "kind": "Portal"})
            else:
                way = {"mode": "none", "km": None, "key": way_key}
            if way["km"] != job.distance_km:
                updates["distance_km"] = way["km"]
        elif home is not None and not exact_way and (done.zip or done.city):
            coordinates = None
            kind = "Ort"
            # Ohne Antwort des Geoportals ist die Ortsmitte nur vorlaeufig.
            settled = True
            if broker:
                kind = "Vermittler"
            elif done.ready:
                coordinates = lookup.address_coordinates(
                    done.street, done.zip, done.city
                )
                kind = "Haus"
                if coordinates is None:
                    by_street = getattr(lookup, "street_centre", None)
                    if callable(by_street):
                        coordinates = by_street(done.street, done.zip, done.city)
                        kind = "Strasse"
                if coordinates is None:
                    kind = "Ort"
                    check = getattr(lookup, "address_check", None)
                    if callable(check) and done.street and done.zip:
                        state = check(done.street, done.zip, done.city)
                        settled = state.get("status") != "unavailable"
            if coordinates is None:
                # Ohne auffindbare Strasse gilt der Mittelpunkt der Ortschaft.
                coordinates = lookup.town_centre(done.zip, done.city)
            point = self._point_of(coordinates)
            if point is not None:
                way = self._way_to(home, point)
            if way is not None and way["mode"] != "road" and not missing_way:
                # Ohne Routendienst bleibt der alte Wert als Luftlinie stehen.
                way = None
            if way is not None:
                centre = kind in {"Ort", "Vermittler"}
                if way["km"] != job.distance_km:
                    updates["distance_km"] = way["km"]
                way.update({"key": way_key if settled else "", "kind": kind})
        address_updated = bool(updates)
        # Ampeln der Adressen: Arbeitsstelle und Kontaktadresse werden getrennt
        # geprueft. Sind sie gleich, gilt derselbe Befund fuer beide. Eine
        # manuell gepflegte Adresse bleibt ungeprueft durch das Netz gruen.
        if work_manual:
            work_record = self._manual_record(
                work_final[0],
                work_final[1],
                work_final[2],
                raw.get("address_check"),
            )
        else:
            work_record = self._verify_address(
                job,
                work_final[0],
                work_final[1],
                work_final[2],
                lookup,
                osm_key="osm_check",
            )
        if addresses.same_address(work_final, contact_final):
            if contact_manual and not work_manual:
                contact_record = self._manual_record(
                    contact_final[0],
                    contact_final[1],
                    contact_final[2],
                    raw.get("contact_address_check"),
                )
            else:
                contact_record = (
                    dict(work_record) if work_record is not None else None
                )
        elif contact_manual:
            contact_record = self._manual_record(
                contact_final[0],
                contact_final[1],
                contact_final[2],
                raw.get("contact_address_check"),
            )
        else:
            contact_record = self._verify_address(
                job,
                contact_final[0],
                contact_final[1],
                contact_final[2],
                lookup,
                osm_key="contact_osm_check",
            )
        raw_changed = False
        if way is not None and raw.get("way") != way:
            raw["way"] = way
            raw_changed = True
        if work_record is not None and raw.get("address_check") != work_record:
            raw["address_check"] = work_record
            raw_changed = True
        if (
            contact_record is not None
            and raw.get("contact_address_check") != contact_record
        ):
            raw["contact_address_check"] = contact_record
            raw_changed = True
        # Gefundene Adressen fuer das Fenster «Adresse manuell pflegen»
        # sammeln: Abgleich und Hinweise aus Telefonbuch/Firmenwebsite.
        found: list[dict[str, str]] = []
        seen_found: set[str] = set()
        if not work_manual and (
            done.street,
            done.zip,
            done.city,
        ) != (
            " ".join(str(job.street or "").split()),
            clean_zip(job.zip),
            clean_place(job.city),
        ):
            self._add_candidate(
                found, seen_found, "Abgleich", done.street, done.zip, done.city
            )
        for record in (work_record, contact_record):
            if not isinstance(record, dict):
                continue
            for note in record.get("notes") or []:
                text = str(note)
                for prefix, source in (
                    ("Telefonbuch nennt: ", "Telefonbuch"),
                    ("Firmenwebsite nennt: ", "Firmenwebsite"),
                ):
                    if text.startswith(prefix):
                        part = self._candidate_from_text(text[len(prefix) :])
                        self._add_candidate(
                            found, seen_found, source, part[0], part[1], part[2]
                        )
        if found:
            existing = raw.get("address_candidates")
            merged = [
                dict(item) for item in existing or [] if isinstance(item, dict)
            ]
            known = {
                addresses.address_key(
                    str(item.get("street") or ""),
                    str(item.get("zip") or ""),
                    str(item.get("city") or ""),
                )
                for item in merged
            }
            for item in found:
                key = addresses.address_key(
                    item["street"], item["zip"], item["city"]
                )
                if key in known:
                    continue
                known.add(key)
                merged.append(item)
            if merged != existing:
                raw["address_candidates"] = merged
                raw_changed = True
        if raw_changed:
            updates["raw"] = json.dumps(raw, ensure_ascii=False)
        if not updates:
            return False
        self.store.update_job(job.id, **updates)
        changes = ", ".join(
            f"{labels[key]} {getattr(job, key) or '–'} → {value}"
            for key, value in updates.items()
            if key in labels
        )
        if changes:
            self.store.log(
                "stelle", f"Adresse ergänzt ({job.company}): {changes}"
            )
        if updates.get("distance_km") is not None:
            note = " (Ortszentrum, keine Strasse)" if centre else ""
            self.store.log(
                "stelle",
                f"Arbeitsweg berechnet ({job.company}): "
                f"{updates['distance_km']:.0f} km{note}",
            )
        return address_updated

    @staticmethod
    def _settled(row: dict[str, Any]) -> bool:
        """Ist die gespeicherte Zeile fertig - keine weitere Suche noetig?

        Fertig heisst: PLZ, Ort, Arbeitsweg, Formularpruefung und ein Urteil
        stehen in der Ablage. Dann bringt eine erneute Suche im Netz und bei
        der KI nichts Neues; der Lauf ueberspringt die Zeile. Fehlt eine
        Angabe, wird wie bisher weitergesucht.
        """
        if not str(row.get("status") or ""):
            return False
        if not int(row.get("form_checked") or 0):
            return False
        job = Job.from_row(row)
        if Pipeline._missing_contact_fields(job):
            return False
        if not job.city:
            return False
        if job.distance_km is None and not routing.no_workplace(job.raw):
            return False
        return True

    def _ignore_far_jobs(self) -> int:
        """Stellen jenseits des maximalen Arbeitswegs auf «ignoriert» setzen.

        Der Arbeitsweg steht in den Einstellungen (Standard 45 km). Nur offene
        Eintraege werden gesetzt: Bewerbungen, Zusagen und der Archivstand
        bleiben, wie sie sind.
        """
        limit = self.settings.number("search.max_commute_km", 0)
        if limit <= 0:
            return 0
        protected = IGNORED_STATUSES | ARCHIVED_STATUSES | APPLIED_STATUSES
        ignored = 0
        for row in self.store.list_jobs(limit=100_000):
            if str(row.get("status") or "") in protected:
                continue
            try:
                distance = float(row.get("distance_km"))
            except (TypeError, ValueError):
                continue
            if distance <= limit:
                continue
            job_id = str(row.get("id") or "")
            if not job_id:
                continue
            self.store.update_job(job_id, status="ignoriert")
            ignored += 1
        if ignored:
            self.store.log(
                "stelle",
                f"{ignored} Stelle(n) ignoriert: Arbeitsweg über "
                f"{limit:.0f} km.",
            )
        return ignored

    def complete_all_addresses(self) -> str:
        """Alle gespeicherten Stellen nach den Adressregeln nachziehen.

        Gedacht fuer den Rechtsklick auf «Jetzt Stellen suchen»: Adressen und
        Ansprechpersonen pruefen (Anrede oder Vorname ist Pflicht), PLZ und
        Ort gegeneinander abgleichen, fehlende PLZ und Strassen suchen, fuer
        Stellen ohne Weg den Arbeitsweg rechnen und zu weite Stellen
        ignorieren - ohne Begrenzung, im Hintergrund ausgefuehrt.
        """
        self._say("Alle Adressen und Kontakte werden geprüft …")
        checked = 0
        changed = 0
        for row in self.store.list_jobs(limit=100_000):
            if str(row.get("status") or "") == "archiviert":
                continue
            checked += 1
            job = Job.from_row(row)
            # Auch die Ansprechperson: Anrede oder Vorname ist Pflicht.
            job_changed = self._complete_job(job, retry=True)
            stored = self.store.get_job(job.id)
            if stored is not None and self._complete_address(Job.from_row(stored)):
                job_changed = True
            stored = self.store.get_job(job.id)
            if stored is not None:
                self._register_identity(Job.from_row(stored))
            if job_changed:
                changed += 1
            if checked % 10 == 0:
                self._say(f"Adressen und Kontakte: {checked} Stellen geprüft …")
        ignored = self._ignore_far_jobs()
        message = (
            f"Adressen und Kontakte geprüft: {checked} Stellen, "
            f"{changed} ergänzt"
        )
        if ignored:
            message += f", {ignored} wegen Arbeitsweg ignoriert"
        self.store.log("stelle", message)
        return message

    def _complete_stored_jobs(
        self,
        seen: set[str],
        limit: int | None = 15,
        statuses: set[str] | None = None,
        only: set[str] | None = None,
    ) -> int:
        """Gespeicherte Stellen mit Luecken nachziehen - begrenzt je Lauf.

        Vollstaendige Zeilen kosten nur einen Vergleich; unvollstaendige werden
        erneut gesucht, damit am Ende jede Zeile alle Angaben zeigt.
        ``limit=None`` zieht alle nach (Doppelklick auf «neu suchen»). Mit
        ``statuses`` werden nur Stellen mit diesem Status geprueft - die
        AutoBewerbung braucht alle passenden Stellen vollstaendig. Mit ``only``
        nur die Stellen dieser Kennungen - etwa alle Funde des Laufs.
        """
        done = 0
        rows = self.store.list_jobs(limit=100_000 if limit is None else 400)
        if statuses is not None:
            rows = [row for row in rows if str(row.get("status") or "") in statuses]
        if only is not None:
            rows = [row for row in rows if str(row.get("id") or "") in only]
        total = len(rows)
        for position, row in enumerate(rows, start=1):
            if self._stopped():
                break
            if limit is not None and done >= limit:
                break
            job_id = str(row.get("id") or "")
            if not job_id or job_id in seen:
                continue
            if str(row.get("status") or "") in {"ignoriert", "archiviert"}:
                continue
            if self._settled(row):
                # Zeile ist fertig: der Nachzieh-Lauf laesst sie stehen.
                continue
            job = Job.from_row(row)
            self._say(f"Adresse und PLZ: {job.title} ({position} von {total})")
            # Ältere Zeilen bekommen den KI-Befund zur Gehaltsfrage nach.
            self._note_salary_ask(job)
            changed = self._complete_job(job)
            stored = self.store.get_job(job_id)
            if stored is None:
                if changed:
                    done += 1
                continue
            # Fehlende Adressteile und den Arbeitsweg nachziehen.
            if self._complete_address(Job.from_row(stored)):
                changed = True
            if changed:
                done += 1
                if done % 5 == 0:
                    self._say(
                        f"Adressen und Kontakte: {done} Stellen nachgezogen …"
                    )
        if total and done:
            self._say(f"Adressen und Kontakte: {done} von {total} nachgezogen.")
        return done

    def _write_mail(
        self,
        template: Template,
        job: Job,
        digest: JobDigest,
        *,
        attachments: list[str] | None = None,
        day: date | None = None,
    ) -> tuple[str, str, str]:
        """Betreff, kurze Mail und Anschreiben - per KI, sonst aus der Vorlage.

        Die Mail bleibt kurz: Fundort, passende Anforderungen, Anhang und
        Grussformel. Der ganze Brief steht im Anschreiben, das als PDF mitgeht.
        Bei einem Jobvermittler bleiben Mail und Brief die Vorlage, denn seine
        Website wird nicht gelesen.
        """
        labels = list(attachments or [])
        anrede = salutation(digest.contact_name or job.contact_name)
        profile = self.settings.profile()
        # Jobvermittler bekommen weder KI-Brief noch KI-Mail: es bleibt bei der
        # Vorlage (Brief) und der kurzen Mail darunter.
        broker = self._broker_company(job)
        # Was die Firma macht, von ihrer Website - fuer das Anschreiben; die
        # kurze Mail nennt die Firma nicht.
        company_info = self._company_research(job)
        # Für Mail und Anschreiben zählt der kurze Titel in der gewählten
        # Anredeform; die Stellenliste behält den vollen Titel.
        short_title = salutation_title(
            digest.title or job.title,
            self.settings.text("profile.geschlecht"),
        )
        if short_title:
            digest = replace(digest, title=short_title)
            job = replace(job, title=short_title)
        template_subject, template_body = render_mail(
            template,
            profile,
            job,
            day=day,
            extra={"anrede": anrede},
        )
        template_body = _ss(template_body)
        # Fuer die KI bleibt der Auszug aus der Ausschreibung draussen: sie
        # bekommt die Beschreibung ohnehin separat und soll den Satz nicht
        # zusaetzlich wiederholen. Der Rueckfalltext oben behaelt ihn.
        _, style_body = render_mail(
            template,
            profile,
            job,
            day=day,
            extra={"anrede": anrede, "anforderungen": ""},
        )
        letter_style = f"Betreff: {template_subject}\n{_ss(style_body)}"
        # Die Mail begruendet mit der Anforderung, nicht mit dem Lebenslauf:
        # ihre Stilvorlage laesst den Werdegang weg. Der Brief behaelt ihn.
        mail_template = replace(
            template, body=_STATION_BLOCK.sub("", template.body, count=1)
        )
        _, mail_style_body = render_mail(
            mail_template,
            profile,
            job,
            day=day,
            extra={
                "anrede": anrede,
                "anforderungen": "",
                "aufgaben": "",
                "berufserfahrung": "",
            },
        )
        mail_style = f"Betreff: {template_subject}\n{_ss(mail_style_body)}"
        subject = ""
        body = ""
        method = getattr(self._ai, "write_application", None)
        if callable(method) and not broker:
            try:
                written = method(
                    template,
                    profile,
                    job,
                    digest,
                    attachments=", ".join(labels),
                    template_text=mail_style,
                )
            except Exception as exc:  # noqa: BLE001 - Vorlage als Rueckfall
                log.warning("KI-Bewerbungstext fehlgeschlagen: %s", exc)
                written = None
            if written and written[0] and written[1]:
                subject = _ss(written[0])
                body = self._with_salutation(_ss(written[1]), anrede)
        if not subject:
            subject = _ss(template_subject)
        if not body:
            body = self._short_mail(job, digest, anrede, labels)
        # Dieselbe gerenderte Vorlage setzt der Brief fort.
        letter = self._letter_text(
            job, digest, template_body, company_info, letter_style
        )
        # Fragt die Anzeige nach dem Lohn, nennt der Brief die Lohnvorstellung
        # vor der Grussformel.
        # Der Kanton der Stelle waehlt die BFS-Grossregion; die private
        # Adresse zaehlt dafuer nicht.
        canton = canton_of_job(job.canton, job.zip)
        # Dieselbe Grundlage wie die Spalte «G»: Beschreibung, Titel,
        # Stichworte und Rohdatensatz. Sonst fehlt der Satz, obwohl das «G»
        # steht – etwa wenn nur der Titel nach dem Lohn fragt.
        sentence = salary_sentence(
            profile,
            job.title,
            ad_text(job),
            canton=canton,
            asks=_salary_ask_flag(job),
            pensum=job.workload,
        )
        return subject, body, add_salary_line(letter, sentence)

    def _short_mail(
        self,
        job: Job,
        digest: JobDigest,
        anrede: str,
        labels: list[str],
    ) -> str:
        """Kurze Mail: Fundort, passende Anforderungen, Anhang, Grussformel."""
        profile = self.settings.profile()
        name = " ".join(
            part
            for part in (profile.get("vorname"), profile.get("nachname"))
            if part
        ).strip()
        title = (
            digest.title or job.title or ""
        ).strip() or "die ausgeschriebene Stelle"
        company = (job.company or "").strip()
        where = f" bei {company}" if company else ""
        source = source_label(job.source)
        if source:
            intro = (
                f"Über {source} bin ich auf Ihre Ausschreibung als {title}"
                f"{where} aufmerksam geworden; das Angebot hat mich "
                "angesprochen."
            )
        else:
            intro = f"Ihre Ausschreibung als {title}{where} hat mich angesprochen."
        # Der Satz zu den Anforderungen steht nur, wenn die Anzeige welche
        # nennt - ohne Beschreibung waere die Behauptung nicht belegt.
        applies = "Ich bewerbe mich gerne auf diese Stelle."
        if (digest.description or "").strip():
            applies = (
                "Da die Anforderungen meine Fähigkeiten treffen, bewerbe ich "
                "mich gerne auf diese Stelle."
            )
        lines = [anrede, "", intro, "", applies]
        paper = self._paper_phrase(labels)
        if paper:
            lines.extend(["", paper])
        lines.extend(["", "Freundliche Grüsse", "", name])
        return "\n".join(lines).strip()

    @staticmethod
    def _paper_phrase(labels: list[str]) -> str:
        """«Im Anhang finden Sie …» mit den Beilagen, die wirklich mitgehen."""
        phrases = {
            "Anschreiben": "mein Anschreiben",
            "Lebenslauf": "meinen Lebenslauf",
            "Zeugnisse": "meine Zeugnisse",
        }
        found = list(
            dict.fromkeys(
                phrases[label] for label in labels if label in phrases
            )
        )
        if not found:
            return ""
        listed = (
            found[0]
            if len(found) == 1
            else ", ".join(found[:-1]) + " und " + found[-1]
        )
        return f"Im Anhang finden Sie {listed}."

    def auto_prepare_enabled(self) -> bool:
        """Sollen neue passende Stellen ohne Klick vorbereitet werden?"""
        return self.settings.flag("automation.auto_prepare", False)

    def job_readiness(self, row: dict[str, Any]) -> Readiness:
        """Bewerbungsreife einer gespeicherten Stelle.

        Ausgeschaltet (``matching.readiness_gate``) bleibt alles wie bisher:
        es gibt dann keine offenen Pflichtanforderungen.
        """
        if not self.settings.flag("matching.readiness_gate", True):
            return Readiness()
        return check_readiness(
            row,
            self.settings.profile(),
            max_commute_km=self.settings.number("search.max_commute_km", 0),
            capabilities=self.settings.capabilities(),
        )

    def _register_identity(self, job: Job) -> None:
        """Rechtlichen Namen, UID, Sitz, Adresse und Kanton ergänzen.

        Ohne Zugangsdaten läuft der Abgleich über die offenen Daten des Bundes
        (LINDAS), mit hinterlegtem Zugang optional über Zefix. Geraten wird
        nichts: Ein Treffer muss den Firmennamen decken. Fällt die Abfrage aus,
        steht das einmal je Fehlermeldung im Protokoll.
        """
        kind = register.source(self.settings)
        if not kind:
            return
        key = normalize(job.company)
        if not key:
            return
        if key in self._register_cache:
            data = self._register_cache[key]
        else:
            try:
                data = register.lookup(
                    self.settings, job.company, job.city, lindas=self._lindas
                ) or {}
            except register.RegisterError as exc:
                message = str(exc)
                if message not in self._register_errors:
                    self._register_errors.add(message)
                    self.store.log("hinweis", f"Firmenabgleich: {message}")
                data = {"error": message}
            self._register_cache[key] = data
        if not data or data.get("error"):
            return
        changes: dict[str, Any] = {}
        legal = str(data.get("company") or "").strip()
        if legal and normalize(legal) != normalize(job.company):
            changes["company"] = legal
        # LINDAS ist meistens das Mutterhaus mit dem Hauptsitz. Eine Adresse
        # (Strasse, PLZ, Ort, Kanton) wird nur uebernommen, wenn Firma und PLZ
        # mit dem Inserat uebereinstimmen. Sonst bleibt LINDAS reine
        # Zusatzinformation fuer den Mauszeiger in der Spalte «Register».
        city = str(data.get("city") or "").strip()
        zip_code = clean_zip(str(data.get("zip") or ""))
        street = str(data.get("street") or "").strip()
        canton = str(data.get("canton") or "").strip()
        matched = bool(job.zip and zip_code and clean_zip(job.zip) == zip_code)
        if matched and not self._manual_address(job):
            for field, value in (
                ("street", street),
                ("city", city),
                ("canton", canton),
            ):
                if value and not getattr(job, field):
                    changes[field] = value
        info = {
            "uid": data.get("uid") or "",
            "legal_seat": city,
            "canton": canton,
            "status": data.get("status") or "",
            "source": data.get("source") or kind,
            "matched": matched,
            "address": {
                "street": street,
                "zip": zip_code,
                "city": city,
                "canton": canton,
            },
            # Welche Felder der Abgleich wirklich ergänzt hat - die
            # Stellenliste zeigt das ohne Blick ins Protokoll.
            "added": [
                field
                for field in ("company", "city", "zip", "street", "canton")
                if field in changes
            ],
        }
        if job.raw.get("register") != info:
            job.raw["register"] = info
            changes["raw"] = json.dumps(job.raw, ensure_ascii=False)
        if not changes:
            return
        for field, value in changes.items():
            if field != "raw":
                setattr(job, field, value)
        self.store.update_job(job.id, **changes)
        self.store.log(
            "firma",
            f"Handelsregister ({info['source']}): {job.company} "
            f"(UID {info['uid'] or '–'}, Sitz {info['legal_seat'] or '–'}"
            f"{', ' + info['canton'] if info['canton'] else ''})",
        )

    def _auto_prepare_jobs(
        self, job_ids: list[str], summary: RunSummary, *, force: bool = False
    ) -> None:
        """Fuer neue passende Stellen Bewerbung und Mail-Entwurf anlegen.

        Nur wenn die Automatik eingeschaltet ist - oder mit ``force`` nach der
        Bestaetigung im Fenster «AutoBewerbung». Jobvermittler und Stellen
        mit erkanntem Online-Bewerbungsformular bleiben aussen vor; ohne
        E-Mail-Adresse oder Mailkonto entsteht nichts. Fehler bei einer Stelle
        halten die uebrigen nicht auf - sie landen im Laufbericht.
        """
        if not job_ids or not (force or self.auto_prepare_enabled()):
            return
        if not self.outlook_ready():
            self.store.log(
                "hinweis",
                "Automatik: Kein Mailkonto eingerichtet – es entstehen keine "
                "Entwürfe.",
            )
            return
        for job_id in job_ids:
            row = self.store.get_job(job_id)
            if row is None:
                continue
            job = Job.from_row(row)
            if self.store.application_by_job(job.id) is not None:
                continue
            if job.has_form:
                self.store.log(
                    "hinweis",
                    f"Automatik übersprungen (Online-Bewerbungsformular): "
                    f"{job.title} bei {job.company}",
                )
                continue
            if self._broker_company(job):
                self.store.log(
                    "hinweis",
                    f"Automatik übersprungen (Jobvermittler): "
                    f"{job.title} bei {job.company}",
                )
                continue
            readiness = self.job_readiness(row)
            if readiness.open_findings:
                # Nur ohne offene Pflichtanforderung entsteht ein Entwurf;
                # sonst steht die Stelle in der Prüfliste.
                self.store.log(
                    "hinweis",
                    f"Automatik zurückgestellt (Bewerbungsreife: "
                    f"{readiness.label}): {job.title} bei {job.company} – "
                    f"{readiness.summary(1)}",
                )
                continue
            if not job.contact_address().strip():
                self.store.log(
                    "hinweis",
                    f"Automatik übersprungen (keine E-Mail-Adresse): "
                    f"{job.title} bei {job.company}",
                )
                continue
            try:
                self.create_draft(job.id)
            except Exception as exc:  # noqa: BLE001 - naechste Stelle weiter
                summary.errors.append(
                    f"Automatik: Bewerbung für {job.company} nicht erstellt: {exc}"
                )
                self.store.log(
                    "fehler",
                    f"Automatik: Bewerbung für {job.title} bei {job.company} "
                    f"nicht erstellt: {exc}",
                )
                continue
            summary.drafts += 1
            self.store.log(
                "bewerbung",
                f"Automatisch vorbereitet: {job.title} bei {job.company}",
            )

    # ------------------------------------------------------------------
    # AutoBewerbung: erst pruefen, dann nach Bestaetigung Entwuerfe anlegen
    # ------------------------------------------------------------------
    def auto_apply_rules(self, include_all: bool = False) -> list[dict[str, Any]]:
        """Die Bedingungen der Automatik mit ihrem aktuellen Stand.

        Reine Lesemethode fuer die linke Seite des Fensters «AutoBewerbung».
        ``ok`` ist ``True``/``False``, wo sich der Stand pruefen laesst, und
        ``None``, wo die Bedingung je Stelle gilt. Mit ``include_all`` zaehlen
        auch aeltere Stellen; dann steht das als eigene Bedingung da.
        """
        gate = self.settings.flag("matching.readiness_gate", True)
        min_score = int(self.settings.number("matching.min_score", 2) or 2)
        min_percent = int(self.settings.number("matching.min_percent", 50) or 50)
        commute = float(self.settings.number("search.max_commute_km", 0) or 0)
        brokers = len(self.settings.job_brokers())
        mail_ok = self.mail_ready()
        rules = [
            {
                "text": "E-Mail-Konto für Entwürfe bereit",
                "value": "verbunden" if mail_ok else "nicht eingerichtet",
                "ok": mail_ok,
            },
            {
                "text": f"Trefferquote mindestens {min_percent} %",
                "value": "Pflichtanforderungen, Fähigkeiten, Interessen",
                "ok": None if min_percent > 0 else False,
            },
            {
                "text": f"Mindestens {min_score} Stichworte der Briefvorlage",
                "value": "",
                "ok": None if min_score > 0 else False,
            },
            {
                "text": "Keine offene Pflichtanforderung (Bewerbungsreife)",
                "value": "eingeschaltet" if gate else "Prüfung ausgeschaltet",
                "ok": None,
            },
            {
                "text": "Kein Online-Bewerbungsformular",
                "value": "",
                "ok": None,
            },
            {
                "text": "Firma ist kein Jobvermittler",
                "value": f"{brokers} Firmen in der Liste",
                "ok": None,
            },
            {
                "text": "E-Mail-Adresse der Stelle vorhanden",
                "value": "",
                "ok": None,
            },
            {
                "text": "Noch keine Bewerbung für die Stelle",
                "value": "",
                "ok": None,
            },
            {
                "text": "Jede gespeicherte Stelle zählt, auch eine ältere",
                "value": "nicht ignoriert, nicht archiviert",
                "ok": None,
            },
            {
                "text": (
                    f"Arbeitsweg höchstens {commute:.0f} km"
                    if commute > 0
                    else "Arbeitsweg ohne Grenze"
                ),
                "value": "",
                "ok": None,
            },
        ]
        if include_all:
            rules.append(
                {
                    "text": "Jede gespeicherte Stelle zählt, auch eine ältere",
                    "value": "nicht beworben, nicht ignoriert, nicht archiviert",
                    "ok": None,
                }
            )
        return rules

    def auto_apply_audit(
        self, job_ids: list[str] | None = None, *, include_all: bool = False
    ) -> dict[str, Any]:
        """Gespeicherte Stellen gegen die Regeln der Automatik prüfen.

        Rueckgabe mit drei Teilen: ``rules`` (Bedingungen und ihr Stand),
        ``candidates`` (Stellen, die alle Bedingungen erfuellen) und
        ``skipped`` (die uebrigen mit dem Grund). Jede gespeicherte Stelle
        wird geprueft, auch eine aeltere; nur ignorierte und archivierte
        fallen weg. Mit ``job_ids`` werden nur diese Stellen geprueft - etwa
        fuer die angehakten Zeilen der Liste.         Reine Lesemethode: es entsteht kein Entwurf und keine Bewerbung.

        Mit ``include_all`` zaehlen alle gespeicherten Stellen, auch aeltere
        ohne den Stand «passend». Der Knopf «AutoBewerbung» nutzt das.
        """
        min_percent = int(self.settings.number("matching.min_percent", 50) or 50)
        commute = float(self.settings.number("search.max_commute_km", 0) or 0)
        interests = self.settings.interests()
        skills = self.settings.skills()
        languages = self.settings.languages()
        wanted = {str(job_id) for job_id in job_ids or [] if str(job_id)}
        rows = (
            [row for row in (self.store.get_job(i) for i in wanted) if row]
            if wanted
            else self.store.list_jobs(limit=100_000)
        )
        candidates: list[dict[str, Any]] = []
        skipped: list[dict[str, Any]] = []
        for row in rows:
            status = str(row.get("status") or "")
            if status in IGNORED_STATUSES or status in ARCHIVED_STATUSES:
                continue
            job = Job.from_row(row)
            if self.store.application_by_job(job.id) is not None:
                # Schon beworben oder Entwurf vorhanden: kein zweites Mal.
                continue
            readiness = self.job_readiness(row)
            fit = personal_fit_detail(row, interests, skills, languages, readiness)[0]
            entry = {
                "id": job.id,
                "title": job.title,
                "company": job.company,
                "city": job.city,
                "fit": fit,
                "readiness": readiness.label,
                "email": job.contact_address().strip(),
                "reason": "",
            }
            if job.has_form:
                entry["reason"] = "Online-Bewerbungsformular"
            elif self._broker_company(job):
                entry["reason"] = "Jobvermittler"
            elif readiness.open_findings:
                entry["reason"] = (
                    f"Bewerbungsreife {readiness.label}: {readiness.summary(1)}"
                )
            elif not entry["email"]:
                entry["reason"] = "Keine E-Mail-Adresse"
            elif (
                commute > 0
                and job.distance_km is not None
                and job.distance_km > commute
            ):
                entry["reason"] = f"Arbeitsweg {job.distance_km:.0f} km"
            elif fit is not None and int(fit) < min_percent:
                entry["reason"] = f"Trefferquote {int(fit)} %"
            elif not include_all and status != "passend":
                # Ohne Profilstichworte entscheidet die Briefvorlage, ob eine
                # Stelle «passend» ist. Im Suchlauf zaehlt nur dieser Stand.
                # Der Knopf «AutoBewerbung» nimmt auch aeltere Stellen.
                entry["reason"] = "Nicht als passend bewertet"
            if entry["reason"]:
                skipped.append(entry)
            else:
                candidates.append(entry)
        candidates.sort(key=lambda item: -int(item["fit"] or 0))
        return {
            "rules": self.auto_apply_rules(include_all),
            "candidates": candidates,
            "skipped": skipped,
            "mail_ok": self.mail_ready(),
        }

    def auto_apply_jobs(self, job_ids: list[str]) -> RunSummary:
        """Entwuerfe fuer ausgewaehlte Stellen anlegen - wie die Automatik.

        Die Auswahl hat der Benutzer im Fenster «AutoBewerbung» bestaetigt;
        das Haekchen «Bewerbungen automatisch vorbereiten» gilt hier deshalb
        nicht. Jede Bedingung wird trotzdem erneut geprueft, damit eine
        inzwischen geaenderte Stelle keinen Entwurf bekommt.
        """
        summary = RunSummary()
        if not self.outlook_ready():
            summary.errors.append(
                "Kein Mailkonto eingerichtet – es entstehen keine Entwürfe."
            )
            return summary
        self._auto_prepare_jobs(list(job_ids), summary, force=True)
        return summary

    def _broker_company(self, job: Job) -> bool:
        """Steht der Empfaenger in der Liste der Jobvermittler?"""
        name = normalize(job.company or "")
        if not name:
            return False
        return any(
            normalize(broker) == name for broker in self.settings.job_brokers()
        )

    def new_broker_candidates(self, since_iso: str = "") -> list[str]:
        """Firmen des Laufs, die wie Jobvermittler aussehen.

        Aufgelistet werden nur Firmen, die noch nicht in der Liste
        «Jobvermittler» stehen; die Oberfläche lässt sie nach dem Lauf
        anhaken und in einem Zug eintragen. Reine Lesemethode.
        """
        known = [normalize(name) for name in self.settings.job_brokers()]

        def already_known(company: str) -> bool:
            """Auch «Randstad» deckt «Randstad Schweiz AG» ab."""
            return any(
                name and (name == company or name in company or company in name)
                for name in known
            )

        found: list[str] = []
        seen: set[str] = set()
        for row in self.store.list_jobs(limit=100_000):
            if since_iso and str(row.get("first_seen") or "") < since_iso:
                continue
            company = " ".join(str(row.get("company") or "").split())
            key = normalize(company)
            if not company or key in seen or already_known(key):
                continue
            if not looks_like_broker(company):
                continue
            seen.add(key)
            found.append(company)
        return sorted(found, key=str.casefold)

    def _company_research(self, job: Job) -> str:
        """Firmenwebsite lesen und als Auszug fuer die KI liefern.

        Nur mit eingerichteter KI: ohne sie bleibt der Vorlagentext, dann waere
        der Netzzugriff ohne Wirkung. Fehler ergeben einen leeren Auszug, der
        Text entsteht dann ohne Aussagen ueber die Firma. Jobvermittler werden
        nicht gelesen: ihre Website sagt nur, dass sie Stellen vermitteln.
        """
        ready = getattr(self._ai, "available", None)
        if not callable(ready) or not ready():
            return ""
        if self._broker_company(job):
            log.info("Firmenwebsite nicht gelesen (Jobvermittler): %s", job.company)
            return ""
        try:
            text, source = company_profile_with_source(
                job,
                fetcher=self._company_fetcher,
                cache=self._company_texts,
            )
            if source:
                self._company_sources[job.id] = source
        except Exception as exc:  # noqa: BLE001 - ohne Website geht es weiter
            log.info("Firmenwebsite nicht ausgewertet (%s): %s", job.company, exc)
            return ""
        if text:
            log.info(
                "Firmenwebsite gelesen: %s (%s Zeichen)",
                source or company_domain(job),
                len(text),
            )
        profile = short_profile(text)
        # Die KI beantwortet die Firmenfrage kompakt aus dem Auszug; ohne
        # brauchbare Antwort bleibt der Auszug selbst die Grundlage. Die
        # Zusammenfassung wird je Firma geteilt, nicht je Stelle.
        summary = getattr(self._ai, "company_profile", None)
        if profile and callable(summary):
            key = company_domain(job) or "|".join(
                (
                    normalize(job.company),
                    normalize(job.zip),
                    normalize(job.city),
                )
            ) or str(job.id)
            cached = self._company_summaries.get(key)
            if cached is not None:
                return cached or profile
            try:
                answer = summary(job.company, job.zip, job.city, profile)
            except Exception as exc:  # noqa: BLE001 - Auszug bleibt Rueckfall
                log.info("Firmenprofil nicht zusammengefasst (%s): %s", job.company, exc)
                answer = None
            self._company_summaries[key] = answer or ""
            if answer:
                log.info("Firmenprofil zusammengefasst: %s", job.company)
                return answer
        return profile

    def _letter_text(
        self,
        job: Job,
        digest: JobDigest,
        fallback: str,
        company_info: str = "",
        template_text: str = "",
    ) -> str:
        """Das eigentliche Anschreiben - KI-Text, sonst der Vorlagentext.

        Die gerenderte Briefvorlage geht als Stil mit, damit der Brief ihren
        Aufbau, Ton und Schluss weiterfuehrt und der Firmenbezug sich nahtlos
        in ihre Saetze fuegt - nicht als eigener Absatz danebensteht. Bei einem
        Jobvermittler bleibt es bei der Vorlage in ihrer Rueckfall-Fassung: ein
        Text ueber den Vermittler selbst hilft in der Bewerbung nicht weiter.
        """
        anrede = salutation(digest.contact_name or job.contact_name)
        if self._broker_company(job):
            return self._with_salutation(fallback, anrede)
        method = getattr(self._ai, "cover_letter", None)
        if callable(method):
            try:
                written = method(
                    self.settings.profile(),
                    job,
                    digest,
                    company_info=company_info,
                    template_text=template_text,
                )
            except Exception as exc:  # noqa: BLE001 - Vorlage als Rueckfall
                log.warning("KI-Anschreiben fehlgeschlagen: %s", exc)
                written = None
            text = str(written or "").strip()
            if len(text) >= 120 and "{" not in text:
                return self._with_salutation(_ss(text), anrede)
        return self._with_salutation(fallback, anrede)

    def _document_files(self) -> list[Path]:
        """Unterlagen aus dem Ordner - so, wie sie vorgeschlagen werden."""
        return collect(
            self.settings.text("documents.folder"),
            enabled=self.settings.flag("documents.attach", True),
            max_mb=self.settings.number("documents.max_mb", 20) or 20,
        )

    def _attachment_labels(self, paths: list[Path] | None = None) -> list[str]:
        """Unterlagen, die als Anhang mitgehen - fuer den kurzen Mailtext."""
        labels: list[str] = []
        if self.settings.flag("documents.cover_letter", True):
            labels.append("Anschreiben")
        labels.extend(attachment_labels(list(paths or [])))
        return labels

    @staticmethod
    def _with_salutation(text: str, anrede: str) -> str:
        """Erste Anredezeile durch die passende Anrede ersetzen."""
        if not text or anrede.startswith("Sehr geehrte Damen und Herren"):
            return text
        lines = text.splitlines()
        for index, line in enumerate(lines):
            if line.strip().lower().startswith("sehr geehrte"):
                lines[index] = anrede
                return "\n".join(lines)
        return f"{anrede}\n\n{text}"

    def _cover_letter(self, job: Job, digest: JobDigest, fallback: str) -> str:
        """Anschreiben fuer den Anhang - der Brief aus dem Fenster.

        Die Mail ist kurz; im PDF steht das Anschreiben, das im Fenster rechts
        stand. Eine geänderte Anrede wird auch hier übernommen.
        """
        anrede = salutation(digest.contact_name or job.contact_name)
        return self._with_salutation(fallback, anrede)

    def _report_missing(self, draft: dict[str, Any], job: Job) -> None:
        """Fehlende Anhaenge ins Protokoll schreiben und melden."""
        for name in draft.get("skipped") or []:
            if name not in self.missing_attachments:
                self.missing_attachments.append(str(name))
        if self.missing_attachments:
            self.store.log(
                "fehler",
                f"Entwurf für {job.company} ohne Anhang: "
                f"{', '.join(self.missing_attachments)}",
            )

    def _tracking_code(self) -> str:
        """Einmalige Kennung, die in jeder Mail unsichtbar mitreist."""
        return new_code(
            lambda code: self.store.application_by_tracking(code) is not None
        )

    def _attachments(
        self,
        job: Job,
        digest: JobDigest,
        letter: str,
        *,
        files: list[str] | None = None,
        day: date | None = None,
    ) -> list[Path]:
        """Anhaenge aus dem Fenster, davor das Anschreiben als PDF.

        Ohne ``files`` gilt der Unterlagenordner; mit ``files`` genau die im
        Fenster gewaehlten Dateien (auch ausserhalb des Ordners).
        """
        max_mb = self.settings.number("documents.max_mb", 20) or 20
        attachments = (
            self._document_files()
            if files is None
            else select_files(files, max_mb=max_mb)
        )
        # Gewaehlt, aber zu gross, verschoben oder nicht lesbar: merken, damit
        # die Bewerbung nicht unbemerkt ohne Zeugnis hinausgeht.
        kept = {str(path) for path in attachments}
        self.missing_attachments = [
            Path(item).name
            for item in files or []
            if str(Path(item).expanduser()) not in kept
        ]
        if not self.settings.flag("documents.cover_letter", True):
            return attachments
        text = self._cover_letter(job, digest, letter)
        street, zip_code, city = job.contact_address_parts()
        try:
            path = write_cover_letter(
                self.settings.profile(),
                job.title,
                job.company,
                text,
                city=city,
                street=street,
                zip_code=zip_code,
                day=day,
                template=self.settings.text("documents.letter_template"),
            )
        except OSError as exc:
            log.warning("Anschreiben konnte nicht gespeichert werden: %s", exc)
            self.missing_attachments.append("Anschreiben")
            return attachments
        return [path] + attachments

    # ------------------------------------------------------------------
    # Stellen suchen und Bewerbungen vorbereiten
    # ------------------------------------------------------------------
    def run_search(
        self, now: datetime | None = None, full: bool = False
    ) -> RunSummary:
        moment = now or datetime.now(timezone.utc)
        stamp = moment.isoformat(timespec="seconds")
        summary = RunSummary()
        # Ein neuer Lauf beginnt: ein Abbruch von vorhin gilt nicht mehr.
        self._cancel = False
        second = self.settings.flag("search.jobscout24_enabled", False)
        if not self.settings.flag("search.api_enabled", False) and not second:
            summary.errors.append(
                "Beide Stellenquellen sind ausgeschaltet (ostjob.ch und "
                "JobScout24) – Einstellungen > Ostjob."
            )
            self.store.log(
                "hinweis",
                "Stellensuche übersprungen: keine Quelle eingeschaltet.",
            )
            return summary
        templates = self.templates()
        terms = (
            vocabulary(templates)
            + self.settings.skills()
            + self.settings.interests()
        )
        self._say("Anzeigen bei ostjob.ch und JobScout24 suchen …")
        jobs, source_errors, answered = search_all(
            self.settings,
            ostjob_client=self._ostjob,
            jobscout24_client=self._jsc,
            now=moment,
            # Die Quelle liefert die Anzeigeseiten mit: sie kommen in den
            # Zwischenspeicher und werden nicht noch einmal geholt.
            pages=self._page_texts,
        )
        summary.errors.extend(source_errors)
        for message in source_errors:
            # Antwortet wenigstens eine Quelle, ist die andere nur ein Hinweis.
            self.store.log(
                "fehler" if not answered else "hinweis",
                f"Stellensuche: {message}",
            )
        if not answered:
            # Der Doppelklick soll auch dann aufraeumen, wenn keine Quelle
            # gerade antwortet.
            if full:
                gone = self._check_expired_jobs(set(), limit=None)
                if gone:
                    self.store.log(
                        "stelle",
                        f"{gone} abgelaufene Anzeige(n) aus der Liste entfernt.",
                    )
            self._ignore_far_jobs()
            self._save_run_report(summary, full=full)
            return summary

        summary.found = len(jobs)
        if self._stopped():
            summary.cancelled = True
            self.store.log("lauf", "Stellensuche abgebrochen.")
            self._save_run_report(summary, full=full)
            return summary
        self._say(
            f"{len(jobs)} Anzeigen geholt – Titel, Firma und Beschreibung prüfen."
        )
        # Bekannte Anzeigen für den Dublettenvergleich: dieselbe Stelle bei
        # zwei Quellen trägt zwei verschiedene Inseratsnummern.
        identities: dict[str, str] = {}
        for known_row in self.store.list_jobs(limit=100_000):
            key = identity_key(known_row)
            if key and key not in identities:
                identities[key] = str(known_row.get("id") or "")
        min_score = int(self.settings.number("matching.min_score", 2) or 2)
        min_percent = int(self.settings.number("matching.min_percent", 50))
        # Die Formularpruefung kostet hoechstens eine Seite je Stelle. Sie
        # laeuft fuer jede gefundene Anzeige, damit das F sofort stimmt.
        settled = 0

        for position, job in enumerate(jobs, start=1):
            if self._stopped():
                summary.cancelled = True
                break
            self._say(
                f"Anzeige {position} von {len(jobs)}: {job.title} bei "
                f"{job.company} – Handelsregister (LINDAS), Adresse und "
                "Formular prüfen …"
            )
            known_job = self.store.get_job(job.id)
            if known_job is None and identities:
                # Gleiche Firma, gleicher Titel, gleicher Ort: dieselbe Stelle
                # bei einer anderen Quelle - nicht ein zweites Mal eintragen.
                key = identity_key(
                    {"title": job.title, "company": job.company, "city": job.city}
                )
                other = identities.get(key) if key else ""
                if other and other != job.id:
                    summary.duplicates += 1
                    self.store.log(
                        "hinweis",
                        f"Doppelt übersprungen ({job.source}): {job.title} bei "
                        f"{job.company} – schon als {other} vorhanden.",
                    )
                    continue
            is_new = self.store.upsert_job(job, now=stamp)
            if is_new:
                # Der Lauf hat etwas gefunden: die Kachel «Neue Stellen» zählt
                # ab jetzt die Funde dieses Laufs und füllt sich schon während
                # der Suche, nicht erst mit dem letzten Schritt.
                self.store.meta_set("letzter_lauf", stamp)
                # Kanton sofort aus der PLZ eintragen; das Inserat nennt ihn
                # oft nicht.
                code = canton_code(job.canton, job.zip)
                if code and code != job.canton.strip().upper():
                    self.store.update_job(job.id, canton=code)
                summary.new += 1
                key = identity_key(
                    {"title": job.title, "company": job.company, "city": job.city}
                )
                if key:
                    identities[key] = job.id
            known = self.store.get_job(job.id) or {}
            if known.get("status") == "ignoriert":
                summary.skipped += 1
                continue
            # Die Anzeige nennt eine andere Adresse als die gespeicherte:
            # Dann wird die Zeile auch als fertige Zeile nochmals geprueft,
            # damit die neue Adresse in die Liste kommt.
            address_changed = bool(known_job) and any(
                str(getattr(job, field, "") or "").strip()
                and normalize(str(getattr(job, field, "") or ""))
                != normalize(str(known_job.get(field) or ""))
                for field in ("street", "zip", "city")
            )
            # Fertige Zeile: Adresse, Arbeitsweg, Formular und Urteil stehen
            # schon fest. Sie wird nicht noch einmal im Netz und bei der KI
            # gesucht - sonst haengt jeder Lauf an denselben bekannten
            # Anzeigen. «Neu suchen» (Doppelklick) prueft alles erneut.
            if not is_new and not full and not address_changed and self._settled(known):
                if str(known.get("status") or "") == "ohne_passung":
                    summary.skipped += 1
                    summary.not_matching += 1
                else:
                    summary.matched += 1
                settled += 1
                continue

            # Neue Anzeigen einmal auslesen: Titel und Beschreibung bereinigt
            # ablegen, damit weitere Laeufe keine KI mehr brauchen.
            if is_new:
                digest = self._digest(job)
                job = replace(
                    job,
                    title=digest.title or job.title,
                    description=digest.description or job.description,
                    contact_email=digest.contact_email or job.contact_email,
                    contact_name=digest.contact_name or job.contact_name,
                )
                self.store.update_job(
                    job.id,
                    title=job.title,
                    description=job.description,
                    contact_email=job.contact_email,
                    contact_name=job.contact_name,
                )
            else:
                stored_job = Job.from_row(known)
                # Der Titel kommt bei jeder Abfrage vollständig aus der
                # Anzeige. Frühere Fassungen hatten ihn auf die blosse
                # Berufsbezeichnung gekürzt; Zusätze wie Pensum oder
                # Sprachkenntnisse gehen so nicht verloren.
                fresh_title = (
                    clean_job_title(job.title)
                    if job.title and job.title != "Ohne Titel"
                    else ""
                )
                job = replace(
                    job,
                    title=fresh_title or stored_job.title or job.title,
                    description=stored_job.description or job.description,
                    contact_email=stored_job.contact_email or job.contact_email,
                    contact_name=stored_job.contact_name or job.contact_name,
                )
                if job.title != stored_job.title:
                    self.store.update_job(job.id, title=job.title)
                digest = local_digest(job)

            # Beim Abruf des Inserats einmal fragen, ob es eine
            # Gehaltsvorstellung verlangt. Der Befund steuert das «G».
            self._note_salary_ask(job)

            # Dieselbe Abfolge wie «Daten neu aus dem Internet holen»:
            # zuerst Kontakt und Adresse aus dem Inserat, Telefonbuch und
            # Firmenwebsite, erst zuletzt das Handelsregister (LINDAS).
            self._complete_job(job)
            stored = self.store.get_job(job.id)
            if stored is None:
                # Anzeige war abgelaufen oder deaktiviert und ist entfernt.
                summary.skipped += 1
                continue
            # PLZ, Ort und Strasse pruefen und ergaenzen, dann den Weg rechnen.
            self._complete_address(Job.from_row(stored))
            latest = self.store.get_job(job.id) or stored
            self._register_identity(Job.from_row(latest))
            job = Job.from_row(self.store.get_job(job.id) or latest)
            # Zu weit weg: gar nicht erst bewerten, sondern ignorieren.
            commute = self.settings.number("search.max_commute_km", 0)
            if (
                commute > 0
                and job.distance_km is not None
                and job.distance_km > commute
            ):
                self.store.update_job(job.id, status="ignoriert")
                self.store.log(
                    "stelle",
                    f"Ignoriert (Arbeitsweg {job.distance_km:.0f} km über "
                    f"{commute:.0f} km): {job.title} bei {job.company}",
                )
                summary.skipped += 1
                continue
            if full or not job.form_checked:
                self._mark_form(job, force=full)

            if self.store.application_by_job(job.id) is not None:
                continue

            status, detail, label = self._classify_job(
                job, templates, terms, min_score, min_percent
            )
            if status == "ohne_passung":
                summary.skipped += 1
                summary.not_matching += 1
                if is_new:
                    self.store.update_job(job.id, status="ohne_passung")
                continue
            summary.matched += 1
            # Entwuerfe entstehen nur noch auf Klick in der Stellenliste,
            # damit zuerst die gefundenen Stellen geprueft werden koennen.
            self.store.update_job(job.id, status=status)
            self.store.log(
                "stelle",
                f"{label}: {job.title} bei {job.company} ({detail})",
            )
            # Die Allgemeine Vorlage greift fast immer; dafuer nicht bei jeder
            # neuen Stelle melden, sonst wird der Hinweis wertlos.
            if is_new and status == "passend":
                self.notify(
                    "Neue passende Stelle",
                    f"{job.company}: {job.title} – unter Stellen ansehen.",
                )

        if summary.cancelled:
            self.store.log("lauf", "Stellensuche abgebrochen.")
            self._save_run_report(summary, full=full)
            return summary
        if settled:
            self.store.log(
                "hinweis",
                f"{settled} bekannte Anzeige(n) waren schon vollständig "
                "und wurden übersprungen.",
            )

        # Aeltere Datensaetze mit Luecken ebenfalls nachziehen; im normalen
        # Lauf begrenzt, damit er nicht an vielen fremden Seiten haengt.
        seen = {job.id for job in jobs}
        self._say("Adressen und Kontakte der Stellen werden geprüft …")
        completed = self._complete_stored_jobs(seen, limit=None if full else 15)
        summary.corrected = completed
        if completed:
            self.store.log(
                "stelle", f"Kontaktdaten ergänzt: {completed} Stellen"
            )
        # Jede Stelle dieses Laufs wird ohne Grenze nachgezogen: PLZ, Ort,
        # Strasse, Kontakt und Arbeitsweg muessen vollstaendig sein.
        self._say("Adressen der neuen Stellen werden geprüft …")
        fresh = self._complete_stored_jobs(set(), limit=None, only=seen)
        if fresh:
            summary.corrected += fresh
            self.store.log(
                "stelle", f"Kontaktdaten ergänzt: {fresh} Stellen"
            )
        # Auch aeltere Eintraege jenseits des Arbeitswegs aussortieren.
        self._ignore_far_jobs()
        if self._stopped():
            summary.cancelled = True
            self.store.log("lauf", "Stellensuche abgebrochen.")
            self._save_run_report(summary, full=full)
            return summary
        self._say("Bewerben-Knopf und Formular prüfen («F») …")
        checked = self._check_stored_forms(seen, limit=None, force=full)
        if checked:
            self.store.log(
                "stelle", f"Bewerbungsformular geprüft: {checked} Stellen"
            )
        self._say("Anzeigen auf «abgelaufen» prüfen …")
        gone = self._check_expired_jobs(seen, limit=None if full else 15)
        if gone:
            self.store.log(
                "stelle", f"{gone} abgelaufene Anzeige(n) aus der Liste entfernt."
            )
        # Die AutoBewerbung kommt zuletzt. Erst jetzt stimmen PLZ, Ort,
        # Arbeitsweg und das F für alle Stellen - vorher entstanden Entwürfe
        # für Stellen ohne E-Mail-Adresse oder mit Online-Formular.
        if self.auto_prepare_enabled():
            # Alle passenden Stellen zuerst vollstaendig nachziehen. Der
            # normale Abgleich oben ist auf 15 Stellen begrenzt; sonst fiele
            # eine Stelle nur wegen der fehlenden Adresse weg.
            self._say(
                "AutoBewerbung: Adressen aller passenden Stellen werden "
                "geprüft …"
            )
            closed = self._complete_stored_jobs(
                set(), limit=None, statuses={"passend"}
            )
            if closed:
                summary.corrected += closed
                self.store.log(
                    "stelle", f"Kontaktdaten ergänzt: {closed} Stellen"
                )
            self._say("AutoBewerbung: Stellen werden gegen die Regeln geprüft …")
            audit = self.auto_apply_audit()
            ready = [str(entry["id"]) for entry in audit["candidates"]]
            if ready:
                self._say(
                    f"AutoBewerbung: {len(ready)} Entwürfe werden angelegt …"
                )
            self._auto_prepare_jobs(ready, summary)

        self.store.meta_set("letzter_lauf", stamp)
        self.store.log("lauf", f"Stellensuche: {summary.as_text()}")
        self._save_run_report(summary, full=full)
        return summary

    def _save_run_report(self, summary: RunSummary, *, full: bool = False) -> None:
        """Ergebnis des Laufs fuer die Uebersicht ablegen."""
        report = {
            "at": now_iso(),
            "full": bool(full),
            "found": int(summary.found),
            "new": int(summary.new),
            "matched": int(summary.matched),
            "skipped": int(summary.skipped),
            "not_matching": int(summary.not_matching),
            "duplicates": int(summary.duplicates),
            "errors": list(summary.errors),
        }
        self.store.meta_set(
            "letzter_lauf_bericht", json.dumps(report, ensure_ascii=False)
        )

    def _note_salary_ask(self, job: Job) -> None:
        """Beim Abruf des Inserats fragen: Gehaltsvorstellung verlangt?

        Gefragt wird nur, solange der Befund fehlt. Ohne KI oder bei einem
        Fehler bleibt das Feld leer; dann entscheidet die Wortprüfung in der
        Stellenliste. Der Befund gilt für das «G» und für den Lohnsatz im
        Brief.
        """
        if str(job.salary_ask or "").strip():
            return
        # Derselbe Text wie die Wortprüfung: Beschreibung, Titel, Stichworte
        # und Rohdatensatz. Mit der blosen Beschreibung übersah die KI das
        # Verlangen, wenn es nur im Rohdatensatz stand.
        text = ad_text(job)
        method = getattr(self._ai, "asks_for_salary", None)
        if not text.strip() or not callable(method):
            return
        try:
            answer = method(text)
        except Exception as exc:  # noqa: BLE001 - Wortpruefung bleibt
            log.info("KI-Lohnpruefung fehlgeschlagen (%s): %s", job.id, exc)
            return
        if answer is None:
            return
        if not answer and salary_requested(text):
            # Ein klares Verlangen im Inserat gilt auch dann, wenn die KI es
            # übersieht. Ein falsches «nein» bliebe sonst gespeichert.
            answer = True
        self.store.update_job(job.id, salary_ask="ja" if answer else "nein")

    def _classify_job(
        self,
        job: Job,
        templates: list[Template],
        terms: list[str],
        min_score: int,
        min_percent: int,
    ) -> tuple[str, str, str]:
        """Status, Begruendung und Beschriftung einer Anzeige bestimmen.

        Legt Stichworte, Punkte und Vorlage in der Ablage ab. Rueckgabe:
        ``(status, detail, label)`` mit ``status`` aus «passend» oder
        «ohne_passung» (dann ohne Begruendung).
        """
        keywords = self._ai.keywords(job, terms)
        template, score, matches = choose_template(
            templates, job, keywords, min_score
        )
        self.store.set_job_analysis(
            job.id, score, template.id if template else "", keywords
        )
        if template is None:
            return "ohne_passung", "", ""
        # «Passend» heisst: Pflichtanforderungen, Faehigkeiten und Interessen
        # ergeben zusammen eine Trefferquote ueber der Schwelle. Die
        # Briefvorlage bleibt davon unabhaengig - sie bestimmt nur den Text
        # des Anschreibens.
        row = job.to_row()
        fit = personal_fit_detail(
            row,
            self.settings.interests(),
            self.settings.skills(),
            self.settings.languages(),
            self.job_readiness(row),
        )[0]
        if fit is None:
            # Ohne Stichworte im Profil bleibt die Vorlagenpassung das Mass.
            passend = bool(matches)
            measure = (
                f"{score} Stichworte: {', '.join(matches[:4])}"
                if matches
                else "keine passenden Stichworte"
            )
        else:
            passend = fit_status_for(fit, min_percent) == "passend"
            measure = f"{fit} % Treffer"
        detail = f"{template.name}, {measure}"
        if passend:
            return "passend", detail, "Passend"
        return "ohne_passung", detail, "Nicht passend"

    def refresh_job(self, job_id: str) -> RefreshResult:
        """Eine gespeicherte Anzeige neu beim Portal holen und ersetzen.

        Jede Angabe, die die Antwort mitbringt, ersetzt die gespeicherte -
        auch eine kuerzere Beschreibung oder ein neuer Titel. Fehlt eine
        Angabe in der Antwort, wird auch sie geleert: der Neuabruf ist die
        neue Wahrheit und laesst keine alten Werte stehen. Der Arbeitsweg wird
        nur ersetzt, wenn sich die Koordinaten erneut berechnen lassen. Ein aus
        der Passung abgeleiteter Status wird neu bestimmt, «beworben»,
        «zugesagt» und «ignoriert» bleiben.

        Name und E-Mail werden nicht nur aus der Antwort uebernommen, sondern
        auf Anzeigetext, Stellenseite, eingebetteter Seite und PDF-Beilage
        gesucht. Die beiden Felder werden getrennt behandelt: mehrere Namen
        blockieren die eindeutige E-Mail nicht. Gibt es fuer ein Feld mehrere
        verschiedene Funde, bleibt nur dieses Feld stehen und das Ergebnis
        nennt die Moeglichkeiten - die Oberflaeche laesst dann auswaehlen.
        """
        row = self.store.get_job(job_id)
        if row is None:
            raise ValueError("Diese Stelle steht nicht mehr in der Ablage.")
        job = Job.from_row(row)
        # HTML der Anzeige, wenn die Quelle es liefert (jobscout24).
        page_html = ""
        if job.source == "ostjob":
            client = self._ostjob or OstjobClient()
            item = client.vacancy(job.source_id)
            fresh = parse_vacancy(item, home_coordinates(self.settings))
        elif job.source == "jobscout24":
            client = self._jsc or jobscout24.Jobscout24Client()
            page = client.detail_page(job.source_id)
            page_html = page
            fresh = jobscout24.detail_job(
                page, job.source_id, home_coordinates(self.settings)
            )
            if fresh is None:
                raise ValueError(
                    "Die Anzeige liess sich bei JobScout24 nicht lesen."
                )
        else:
            raise ValueError("Diese Stelle stammt aus keiner bekannten Quelle.")

        # Die eben geladene Seite gilt jetzt als der aktuelle Stand: Adress-,
        # Kontakt- und Formularpruefung lesen sie aus dem Zwischenspeicher,
        # statt sie ein zweites Mal zu holen. Der zweite Abruf kann als «nicht
        # mehr vorhanden» zurueckkommen - die offene Anzeige verschwaende
        # dann aus der Liste.
        if page_html:
            for candidate in (job.url, fresh.url, job.apply_url, fresh.apply_url):
                key = (candidate or "").strip()
                if key.lower().startswith(("http://", "https://")):
                    # Ohne «Ähnliche Stellen»: deren Firmen, Adressen und
                    # Kontakte stehen im selben HTML.
                    self._page_texts[key] = jobscout24.without_similar_jobs(
                        page_html
                    )
        digest = self._digest(fresh)
        fresh = replace(
            fresh,
            id=job.id,
            title=digest.title or fresh.title,
            description=digest.description or fresh.description,
        )
        # Der Handelsregister-Abgleich bleibt am Datensatz, auch wenn die
        # Quelle ihn nicht mitliefert.
        if isinstance(job.raw, dict) and isinstance(job.raw.get("register"), dict):
            fresh.raw["register"] = job.raw["register"]
        choice = self.contact_choice(fresh, digest)
        # Name und E-Mail getrennt behandeln: mehrere Namen duerfen nicht auch
        # die eindeutige Adresse blockieren. Nur das mehrdeutige Feld bleibt
        # bis zur Wahl im Fenster stehen.
        email_unsure = len(choice.emails) > 1
        name_unsure = len(choice.names) > 1
        # Jede Angabe der Antwort ersetzt die gespeicherte, auch durch eine
        # leere: der Neuabruf ist die neue Wahrheit und laesst keine alten
        # Werte stehen.
        updates: dict[str, Any] = {
            "title": fresh.title,
            "company": fresh.company,
            "city": fresh.city,
            "zip": fresh.zip,
            "street": fresh.street,
            "contact_street": fresh.contact_street,
            "contact_zip": fresh.contact_zip,
            "contact_city": fresh.contact_city,
            "canton": fresh.canton,
            "workload": fresh.workload,
            "url": fresh.url,
            "published": fresh.published,
            "description": fresh.description,
        }
        # Eine manuell gepflegte Adresse ueberlebt den Neuabruf unveraendert.
        work_manual = self._manual_address(job)
        contact_manual = self._manual_address(job, contact=True)
        contact_follows = self._contact_follows_address(job)
        if work_manual:
            updates["street"] = job.street
            updates["zip"] = job.zip
            updates["city"] = job.city
            updates["canton"] = job.canton
            if contact_follows and not contact_manual:
                updates["contact_street"] = job.street
                updates["contact_zip"] = job.zip
                updates["contact_city"] = job.city
        if contact_manual:
            updates["contact_street"] = job.contact_street
            updates["contact_zip"] = job.contact_zip
            updates["contact_city"] = job.contact_city
        if not email_unsure:
            updates["contact_email"] = digest.contact_email or choice.email
        if not name_unsure:
            updates["contact_name"] = digest.contact_name or choice.name
        if fresh.keywords:
            updates["keywords"] = json.dumps(fresh.keywords, ensure_ascii=False)
        if fresh.distance_km is not None:
            updates["distance_km"] = fresh.distance_km
        if isinstance(fresh.raw, dict):
            if work_manual:
                fresh.raw["address_manual"] = True
            if contact_manual:
                fresh.raw["contact_address_manual"] = True
            if isinstance(job.raw, dict) and job.raw.get("address_candidates"):
                fresh.raw["address_candidates"] = job.raw["address_candidates"]
        updates["raw"] = json.dumps(fresh.raw, ensure_ascii=False)
        # Neue Angaben koennen ein Formular bringen oder verschwinden lassen.
        updates["form_checked"] = 0
        updates["expiry_checked_at"] = ""
        updates["expired_at"] = ""
        self.store.update_job(job.id, **updates)

        templates = self.templates()
        terms = (
            vocabulary(templates)
            + self.settings.skills()
            + self.settings.interests()
        )
        status, detail, _label = self._classify_job(
            fresh,
            templates,
            terms,
            int(self.settings.number("matching.min_score", 2) or 2),
            int(self.settings.number("matching.min_percent", 50)),
        )
        if str(row.get("status") or "") in {
            "neu",
            "passend",
            "ohne_passung",
        }:
            self.store.update_job(job.id, status=status)
        message = f"«{fresh.title}» bei {fresh.company} neu geladen"
        if detail:
            message += f" ({detail})"
        self.store.log("stelle", message)
        # Direkt nach dem Neuabruf die Adresse dieser einen Stelle bereinigen:
        # PLZ, Ort, Strasse, Kanton und Arbeitsweg.
        stored_row = self.store.get_job(job.id)
        if stored_row is not None:
            self._complete_address(Job.from_row(stored_row))
            # LINDAS zuletzt: Adresse nur bei uebereinstimmender PLZ.
            latest = self.store.get_job(job.id) or stored_row
            self._register_identity(Job.from_row(latest))
            # Der Anzeigentext ist neu: das Formular dazu wird neu geprueft,
            # sonst bliebe das «F» nach dem Neuabruf aus.
            latest = self.store.get_job(job.id) or latest
            self._mark_form(Job.from_row(latest), force=True)
        # Was jetzt gespeichert ist, darf das Auswahlfenster anbieten - nicht
        # der alte Stand: eine geloeschte Adresse kommt so nicht zurueck.
        stored = self.store.get_job(job.id) or row
        return RefreshResult(
            job_id=job.id,
            message=message,
            contact=choice,
            label=" – ".join(part for part in (fresh.company, fresh.title) if part),
            stored_email=str(stored.get("contact_email") or ""),
            stored_name=str(stored.get("contact_name") or ""),
        )

    def unignore_jobs(self, job_ids: list[str]) -> str:
        """Die Ignoranz von Stellen zuruecknehmen.

        Eine Stelle, zu der bereits eine Bewerbung existiert, wird wieder
        «beworben». Alle anderen werden wie bei der Suche neu bewertet; sie
        stehen danach wieder unter «Passend» oder «Nicht passend».
        """
        restored: list[str] = []
        for job_id in job_ids:
            row = self.store.get_job(str(job_id))
            if row is None or str(row.get("status") or "") not in IGNORED_STATUSES:
                continue
            job = Job.from_row(row)
            if self.store.application_by_job(job.id):
                status, detail = "beworben", "Bewerbung vorhanden"
            else:
                templates = self.templates()
                terms = (
                    vocabulary(templates)
                    + self.settings.skills()
                    + self.settings.interests()
                )
                status, detail, _label = self._classify_job(
                    job,
                    templates,
                    terms,
                    int(self.settings.number("matching.min_score", 2) or 2),
                    int(self.settings.number("matching.min_percent", 50)),
                )
            self.store.update_job(job.id, status=status)
            message = f"Ignoranz aufgehoben: {job.title} bei {job.company}"
            if detail:
                message += f" ({detail})"
            self.store.log("stelle", message)
            restored.append(f"«{job.title}»")
        if not restored:
            return "Keine ignorierte Stelle ausgewählt."
        if len(restored) == 1:
            return f"{restored[0]} ist wieder offen."
        return f"{len(restored)} Stellen sind wieder offen."

    def apply_contact(self, job_id: str, email: str, name: str) -> str:
        """Ausgewaehlten Kontakt bei einer Stelle eintragen.

        Wird aufgerufen, wenn mehrere Funde vorliegen und der Benutzer einen
        davon gewaehlt hat; ohne Wahl schreibt :meth:`refresh_job` den Kontakt
        selbst. Eine leere Angabe entfernt das Feld.
        """
        row = self.store.get_job(job_id)
        if row is None:
            raise ValueError("Diese Stelle steht nicht mehr in der Ablage.")
        address = clean_email(email or "")
        person = re.sub(r"\s+", " ", (name or "").strip())
        self.store.update_job(job_id, contact_email=address, contact_name=person)
        parts = " · ".join(part for part in (address, person) if part)
        message = f"Kontakt übernommen: {parts}" if parts else "Kontakt entfernt"
        title = str(row.get("title") or job_id)
        self.store.log("stelle", f"{message} ({title})")
        return message

    def draft_preview(self, job_id: str) -> dict[str, Any]:
        """Empfänger, Anrede, Betreff und Text für die Vorschau zusammenstellen.

        Es entsteht noch kein Entwurf; die Zwischenstände bleiben für
        :meth:`create_draft` liegen, damit die KI nicht zweimal laufen muss.
        """
        row = self.store.get_job(job_id)
        if row is None:
            raise ValueError("Diese Stelle steht nicht in der Ablage.")
        job = Job.from_row(row)
        digest = self._digest(job)
        job = replace(
            job,
            title=digest.title or job.title,
            description=digest.description or job.description,
            contact_email=digest.contact_email or job.contact_email,
            contact_name=digest.contact_name or job.contact_name,
        )
        self.store.update_job(
            job.id,
            title=job.title,
            description=job.description,
            contact_email=job.contact_email,
            contact_name=job.contact_name,
        )
        # Adresse für den Empfängerblock nachschauen, damit Vorschau und PDF
        # dasselbe zeigen. Ist die Kontaktadresse gleich der Arbeitsadresse,
        # folgt sie der Ergänzung.
        if not (job.street and job.zip and job.city):
            contact_before = (
                job.contact_street,
                job.contact_zip,
                job.contact_city,
            )
            contact_follows = (
                not any(contact_before)
                or contact_before == (job.street, job.zip, job.city)
            )
            street, zip_code, found_city = self._lookup_address(job)
            if (
                street or zip_code or found_city
            ) and (street, zip_code, found_city) != (
                job.street,
                job.zip,
                job.city,
            ):
                job = replace(
                    job,
                    street=street or job.street,
                    zip=zip_code or job.zip,
                    city=found_city or job.city,
                )
                if contact_follows:
                    job = replace(
                        job,
                        contact_street=job.street,
                        contact_zip=job.zip,
                        contact_city=job.city,
                    )
                self.store.update_job(
                    job.id,
                    street=job.street,
                    zip=job.zip,
                    city=job.city,
                    contact_street=job.contact_street,
                    contact_zip=job.contact_zip,
                    contact_city=job.contact_city,
                )
        templates = self.templates()
        keywords = self._ai.keywords(
            job,
            vocabulary(templates)
            + self.settings.skills()
            + self.settings.interests(),
        )
        min_score = int(self.settings.number("matching.min_score", 2) or 2)
        template, score, matches = choose_template(templates, job, keywords, min_score)
        if template is None:
            raise ValueError(
                "Zu dieser Stelle passen zu wenige Stichworte einer Vorlage. "
                "Wählen Sie eine Vorlage mit passenden Stichworten oder "
                "ergänzen Sie die Vorlagen."
            )
        documents = self._document_files()
        attachments = self._attachment_labels(documents)
        subject, body, letter = self._write_mail(
            template, job, digest, attachments=attachments
        )
        # Steht die Lohnvorstellung im Brief, zeigt die Vorschau, worauf sie
        # beruht: Ausbildung, Median, Altersband und gerundeter Betrag.
        profile = self.settings.profile()
        canton = canton_of_job(job.canton, job.zip)
        text = ad_text(job)
        asks = _salary_ask_flag(job)
        sentence = salary_sentence(
            profile,
            job.title,
            text,
            canton=canton,
            asks=asks,
            pensum=job.workload,
        )
        basis = ""
        if sentence and sentence in letter:
            basis = salary_basis(
                profile,
                job.title,
                text,
                canton=canton,
                asks=asks,
                pensum=job.workload,
            )
        # Der Lohnwert für das Feld neben dem Haken: leer, wenn kein belegter
        # Median vorliegt. Die Lohnfrage spielt hier keine Rolle.
        amount = annual_expectation(
            profile, job.title, text, canton=canton, asks=True, pensum=job.workload
        )
        amount_label = f"CHF {format_chf(amount)}" if amount else ""
        # Ob die Lohnvorstellung im Brief steht, hängt von der Anzeige ab und
        # davon, ob der Satz wirklich im Brief gelandet ist. Die Zeile für die
        # Vorschau entsteht einmal.
        statement = salary_statement(
            job.title, text, asks=asks, letter=letter, sentence=sentence
        )
        # Der Haken der Vorschau setzt den Satz auf Wunsch auch dann ein, wenn
        # die Anzeige nicht danach fragt. Darum liegt der Satz immer bereit,
        # sobald ein belegter Median vorliegt.
        offer = salary_sentence(
            profile,
            job.title,
            text,
            canton=canton,
            asks=True,
            pensum=job.workload,
        )
        # Fehlt der Anschrift-Platzhalter in der eigenen Vorlage, muss die
        # Vorschau das sagen - sonst fehlt die Adresse still im PDF.
        warnings: list[str] = []
        if not str(profile.get("werdegang") or "").strip():
            warnings.append(
                "Im Profil fehlt der Werdegang. Der Brief nennt deshalb keine "
                "Stationen – ergänzen Sie ihn unter Einstellungen > "
                "Persönliches."
            )
        missing = missing_address_placeholders(
            self.settings.text("documents.letter_template")
        )
        letter_street, letter_zip, _ = addresses.address_parts(
            job.to_row(), contact=True
        )
        if missing and (letter_street or letter_zip):
            warnings.append(
                "Die gewählte Anschreiben-Vorlage enthält keinen Platzhalter "
                f"für {' und '.join(missing)} der Firma. Im PDF fehlen diese "
                "Angaben deshalb – ergänzen Sie {firma_strasse} und "
                "{firma_plz_ort} in der Vorlage."
            )
        self._previews[job.id] = {
            "job": job,
            "digest": digest,
            "template": template,
            "keywords": keywords,
            "score": score,
            "matches": matches,
            "subject": subject,
            "body": body,
            "letter": letter,
            "salary_basis": basis,
            "salary_statement": statement,
            "salary_sentence": offer,
            "salary_amount": amount_label,
        }
        return {
            "job_id": job.id,
            "email": job.contact_address(),
            "address": self._postal_address(job),
            "warnings": warnings,
            "salutation": salutation(digest.contact_name or job.contact_name),
            # Titel für Anschreiben und PDF: kurz, ohne Pensum und
            # Gendermarken, in der gewählten Anredeform.
            "title": salutation_title(
                job.title, self.settings.text("profile.geschlecht")
            ),
            "subject": subject,
            "body": body,
            "letter": letter,
            "salary_basis": basis,
            "salary_statement": statement,
            "salary_sentence": offer,
            "salary_amount": amount_label,
            "company_source": self._company_sources.get(job.id, ""),
            "attachments": attachments,
            # Dateien aus dem Unterlagenordner mit ihrer Art: im Fenster
            # lassen sie sich einzeln abwählen, dazu kommen eigene Dateien.
            "documents": [
                {"path": str(path), "kind": attachment_kind(path)}
                for path in documents
            ],
        }

    def _ai_action_available(self, name: str) -> bool:
        """Bietet die KI diesen Zusatz an, und ist sie eingerichtet?"""
        method = getattr(self._ai, name, None)
        if not callable(method):
            return False
        available = getattr(self._ai, "available", None)
        return bool(available()) if callable(available) else True

    def proofread_available(self) -> bool:
        """Ist eine KI für die Rechtschreibprüfung eingerichtet?"""
        return self._ai_action_available("proofread")

    def rewrite_available(self) -> bool:
        """Ist eine KI fürs Umformulieren eingerichtet?"""
        return self._ai_action_available("rewrite")

    def proofread(self, text: str) -> str:
        """Rechtschreibung prüfen; ohne KI bleibt der Text unverändert."""
        method = getattr(self._ai, "proofread", None)
        if not callable(method) or not (text or "").strip():
            return text
        try:
            corrected = method(text)
        except Exception as exc:  # noqa: BLE001 - Prüfung ist ein Zusatz
            log.warning("Rechtschreibprüfung fehlgeschlagen: %s", exc)
            return text
        # Im geprüften Text steht nie ein «ß», sondern immer «ss».
        return str(corrected or "").replace("ß", "ss").strip() or text

    def rewrite(self, text: str) -> str:
        """Einen markierten Abschnitt neu formulieren; ohne KI unverändert."""
        method = getattr(self._ai, "rewrite", None)
        if not callable(method) or not (text or "").strip():
            return text
        try:
            rewritten = method(text)
        except Exception as exc:  # noqa: BLE001 - Umformulieren ist ein Zusatz
            log.warning("Umformulieren fehlgeschlagen: %s", exc)
            return text
        return str(rewritten or "").replace("ß", "ss").strip() or text

    def duplicate_application(self, job_id: str) -> dict[str, Any] | None:
        """Bewerbung auf dieselbe Stelle - auch ueber eine andere Anzeige.

        Dieselbe Stelle steht oft als Portal-Anzeige und auf der Firmenseite,
        mit anderer Kennung. Verglichen werden Firma und Titel, unabhaengig
        von der Schreibweise.
        """
        row = self.store.get_job(job_id)
        if row is None:
            return None
        company = normalize(str(row.get("company") or ""))
        title = normalize(str(row.get("title") or ""))
        if not company or not title:
            return None
        for application in self.store.list_applications():
            if str(application.get("job_id") or "") == job_id:
                continue
            if (
                normalize(str(application.get("company") or "")) == company
                and normalize(str(application.get("title") or "")) == title
            ):
                return application
        return None

    def create_draft(
        self,
        job_id: str,
        *,
        email: str = "",
        subject: str = "",
        body: str = "",
        letter: str = "",
        files: list[str] | None = None,
        allow_duplicate: bool = False,
    ) -> int:
        """Entwurf anlegen - mit den Angaben aus der Vorschau, falls geändert."""
        preview = self._previews.get(job_id)
        if preview is None:
            self.draft_preview(job_id)
            preview = self._previews.get(job_id) or {}
        job = preview.get("job")
        if job is None or not isinstance(job, Job):
            raise ValueError("Diese Stelle steht nicht in der Ablage.")
        digest = preview["digest"]
        template = preview["template"]
        # «ss» statt «ß» - der Text steht so in der Mail und im PDF.
        subject = _ss((subject or preview.get("subject") or "").strip())
        body = _ss((body or preview.get("body") or "").strip())
        # Der Brief ist nicht die Mail: im Anhang steht das ganze Schreiben.
        letter = _ss((letter or preview.get("letter") or body).strip())
        address = (email or "").strip() or job.contact_address()
        duplicate = self.duplicate_application(job.id)
        if duplicate is not None and not allow_duplicate:
            raise DuplicateApplicationError(
                f"Für «{job.title}» bei {job.company} gibt es bereits eine "
                f"Bewerbung (angelegt am {format_date(duplicate.get('created_at'))})."
            )
        attachments = self._attachments(job, digest, letter, files=files)
        tracking = self._tracking_code()
        score = int(preview.get("score") or 0)
        keywords = list(preview.get("keywords") or [])
        matches = list(preview.get("matches") or [])
        # Die Bewerbung steht zuerst in der Ablage. Scheitert danach der Entwurf
        # im Mailkonto, bleibt sie auffindbar und laesst sich unter
        # «Bewerbungen» erneut anlegen - statt still zu verschwinden.
        application_id = self.store.add_application(
            job.id,
            template.id,
            subject,
            body,
            status=STATUS_ENTWURF,
            created_at=now_iso(),
            tracking=tracking,
            letter=letter,
        )
        self.store.set_job_analysis(job.id, score, template.id, keywords)
        self.store.update_job(job.id, status="beworben")
        wanted = clean_email(address)
        if wanted and wanted != clean_email(job.contact_address()):
            # Von Hand geaenderter Empfaenger: gilt auch fuer «Entwurf erneut
            # anlegen» und die Nachfrage, sonst gingen sie an die alte Adresse.
            self.store.update_job(job.id, contact_email=wanted)
        try:
            if self.outlook_ready():
                draft = self.outlook().create_draft(
                    subject, body, address, attachments, tracking=tracking
                )
                self.store.update_application(
                    application_id,
                    draft_id=str(draft.get("id") or ""),
                    conversation_id=str(draft.get("conversationId") or ""),
                    web_link=str(draft.get("webLink") or ""),
                )
                self._report_missing(draft, job)
        except Exception as exc:  # noqa: BLE001 - Entwurf laesst sich nachholen
            self.store.log(
                "fehler",
                f"Entwurf für {job.title} bei {job.company} fehlt: {exc}",
            )
            raise DraftFailedError(
                f"Die Bewerbung für «{job.title}» ist angelegt, der Entwurf im "
                f"Mailkonto aber nicht: {exc}. Unter «Bewerbungen» lässt er "
                "sich erneut anlegen."
            ) from exc
        self.store.log(
            "bewerbung",
            f"Entwurf für {job.title} bei {job.company} ({template.name}, "
            f"{score} Stichworte: {', '.join(matches[:4])})",
        )
        self.notify(
            "Bewerbung vorbereitet",
            f"{job.company}: {job.title} liegt als Entwurf bereit.",
        )
        self._previews.pop(job.id, None)
        return application_id

    def retry_draft(self, application_id: int) -> bool:
        """Entwurf im Mailkonto erneut anlegen, ohne die Bewerbung zu doppeln."""
        application = self.store.get_application(application_id)
        if application is None:
            raise ValueError("Bewerbung nicht gefunden.")
        if str(application.get("draft_id") or ""):
            # Der Entwurf steht schon im Mailkonto; nichts zu tun.
            return True
        if not self.outlook_ready():
            raise ValueError(
                "Kein Mailkonto eingerichtet – der Entwurf lässt sich nicht anlegen."
            )
        row = self.store.get_job(str(application.get("job_id") or ""))
        if row is None:
            raise ValueError("Diese Stelle steht nicht mehr in der Ablage.")
        job = Job.from_row(row)
        subject = _ss(str(application.get("subject") or ""))
        body = _ss(str(application.get("body") or ""))
        letter = _ss(str(application.get("letter") or body))
        address = job.contact_address()
        if not address:
            raise ValueError("Zur Stelle fehlt die E-Mail-Adresse.")
        attachments = self._attachments(job, self._digest(job), letter)
        tracking = str(application.get("tracking") or "") or self._tracking_code()
        draft = self.outlook().create_draft(
            subject, body, address, attachments, tracking=tracking
        )
        self.store.update_application(
            application_id,
            draft_id=str(draft.get("id") or ""),
            conversation_id=str(draft.get("conversationId") or ""),
            web_link=str(draft.get("webLink") or ""),
            tracking=tracking,
        )
        self._report_missing(draft, job)
        self.store.log(
            "bewerbung", f"Entwurf erneut angelegt: {job.company} ({job.title})"
        )
        self.notify("Entwurf angelegt", f"{job.company}: {job.title}")
        return True

    def prepare_application(self, job_id: str) -> int:
        """Bewerbung ohne Vorschau anlegen (Aufruf ohne Oberfläche)."""
        preview = self.draft_preview(job_id)
        return self.create_draft(
            job_id, subject=str(preview["subject"]), body=str(preview["body"])
        )

    def follow_up_preview(self, application_id: int) -> dict[str, Any]:
        """Empfänger, Anrede, Betreff und Text der Nachfrage zusammenstellen.

        Es entsteht noch kein Entwurf; die Angaben bleiben für
        :meth:`create_follow_up_draft` liegen.
        """
        application = self.store.get_application(application_id)
        if application is None:
            raise ValueError("Bewerbung nicht gefunden.")
        template = follow_up_template(self.templates())
        if template is None:
            raise ValueError("Keine Vorlage für Nachfragen vorhanden.")
        job_row = self.store.get_job(str(application.get("job_id") or ""))
        job = Job.from_row(job_row) if job_row else None
        # Die Nachfrage traegt dieselbe Kennung wie die Bewerbung - auch fuer
        # Bewerbungen aus frueheren Fassungen, die noch keine haben.
        tracking = str(application.get("tracking") or "") or self._tracking_code()
        if not str(application.get("tracking") or ""):
            self.store.update_application(application_id, tracking=tracking)
        days = int(self.settings.number("automation.follow_up_days", 14) or 14)
        anrede = salutation(job.contact_name if job else "")
        subject, body = render_mail(
            template,
            self.settings.profile(),
            job,
            extra={
                "bewerbungsdatum": format_date(application.get("sent_at")),
                "tage": str(days),
                "anrede": anrede,
            },
        )
        preview = {
            "application_id": application_id,
            "company": str(application.get("company") or ""),
            "title": str(application.get("title") or ""),
            "email": (job.contact_address() if job else "") or "",
            "salutation": anrede,
            "subject": subject,
            "body": body,
            "tracking": tracking,
            "days": days,
        }
        self._follow_up_previews[application_id] = preview
        return preview

    def create_follow_up_draft(
        self,
        application_id: int,
        *,
        email: str = "",
        subject: str = "",
        body: str = "",
    ) -> bool:
        """Nachfrage anlegen - mit den Angaben aus der Vorschau, falls geändert."""
        preview = self._follow_up_previews.get(application_id)
        if preview is None:
            preview = self.follow_up_preview(application_id)
        application = self.store.get_application(application_id)
        if application is None:
            raise ValueError("Bewerbung nicht gefunden.")
        job_row = self.store.get_job(str(application.get("job_id") or ""))
        job = Job.from_row(job_row) if job_row else None
        subject = (subject or str(preview.get("subject") or "")).strip()
        body = (body or str(preview.get("body") or "")).strip()
        address = (email or "").strip() or str(preview.get("email") or "")
        if not address:
            address = job.contact_address() if job else ""
        tracking = str(preview.get("tracking") or "") or str(
            application.get("tracking") or ""
        )
        draft_id = ""
        conversation_id = ""
        web_link = ""
        if self.outlook_ready():
            draft = self.outlook().create_draft(
                subject,
                body,
                address,
                tracking=tracking,
            )
            draft_id = str(draft.get("id") or "")
            conversation_id = str(draft.get("conversationId") or "")
            web_link = str(draft.get("webLink") or "")
        self.store.update_application(
            application_id,
            status=STATUS_NACHGEFASST,
            follow_up_at=now_iso(),
            follow_up_subject=subject,
            follow_up_body=body,
            follow_up_draft_id=draft_id,
            follow_up_conversation_id=conversation_id,
            follow_up_web_link=web_link,
        )
        company = application.get("company") or "Firma"
        self.store.log("nachfrage", f"Nachfrage für {company} vorbereitet.")
        self.notify("Nachfrage vorbereitet", f"{company}: {application.get('title') or ''}")
        return True

    def prepare_follow_up(self, application_id: int) -> bool:
        """Nachfrage ohne Vorschau anlegen (Tageslauf, Aufruf ohne Oberfläche)."""
        preview = self.follow_up_preview(application_id)
        return self.create_follow_up_draft(
            application_id,
            email=str(preview.get("email") or ""),
            subject=str(preview.get("subject") or ""),
            body=str(preview.get("body") or ""),
        )

    # ------------------------------------------------------------------
    # Versand erkennen
    # ------------------------------------------------------------------
    def check_drafts(self, report: Callable[[str], None] | None = None) -> int:
        """Versand prüfen: nur eine Mail im Ordner «Gesendet» zählt.

        Gelesen werden die letzten 100 Mails aus «Gesendet». Fehlt der Entwurf
        zugleich im Postfach, wurde er gelöscht: Die Bewerbung wird entfernt und
        die Stelle ist wieder für einen neuen Entwurf frei. Meldet nur der
        «Gesendet»-Ordner nichts oder ist die Prüfung nicht möglich, bleibt die
        Bewerbung ein Entwurf. ``report`` meldet die Schritte an die
        Statusleiste.
        """
        self.draft_removals = 0
        if not self.outlook_ready():
            return 0
        client = self.outlook()
        if report is not None:
            report("Prüfe gesendete E-Mails …")
        try:
            sent = self._sent_messages(client)
        except (OutlookError, ImapError) as exc:
            self.store.log("fehler", f"Versandprüfung: {exc}")
            return 0
        if sent is None:
            # Ohne Sammelabruf gibt es keinen zweiten Weg: nichts markieren.
            self.store.log(
                "fehler",
                "Versandprüfung: Das Mailkonto liefert keinen Sent-Abruf.",
            )
            return 0
        if report is not None:
            report("Prüfe Entwürfe …")
        count = 0
        refreshed = False
        for application in self.store.list_applications(status=STATUS_ENTWURF):
            code = str(application.get("tracking") or "")
            conversation = str(application.get("conversation_id") or "")
            if not code and not conversation:
                continue
            if _recent(str(application.get("created_at") or "")):
                continue
            message = self._sent_entry(application, sent)
            if message is None:
                # Der Entwurf kann im Postfach gelöscht worden sein. Dann gibt
                # es keinen Versand zu erkennen: Die Bewerbung verschwindet,
                # damit die Stelle wieder von Hand bewerbbar ist. Einmal als
                # gesendet erkannt, bleibt sie aber immer stehen - auch wenn
                # die Mail wegen des begrenzten Sent-Abrufs nicht mehr in der
                # Liste auftaucht.
                if self._has_sent_evidence(application) or not self._draft_was_deleted(
                    client, str(application.get("draft_id") or ""), code
                ):
                    continue
                if not refreshed:
                    # Zwischen den beiden Abfragen kann die Mail hinausgegangen
                    # sein: vor dem Löschen «Gesendet» noch einmal lesen.
                    try:
                        sent = self._sent_messages(client) or sent
                    except (OutlookError, ImapError) as exc:
                        self.store.log("fehler", f"Versandprüfung: {exc}")
                        break
                    refreshed = True
                message = self._sent_entry(application, sent)
                if message is None:
                    self.delete_application(int(application["id"]))
                    self.draft_removals += 1
                    self.store.log(
                        "bewerbung",
                        f"Entwurf im Postfach fehlt – Stelle wieder frei: "
                        f"{application.get('company') or ''} "
                        f"({application.get('title') or ''})",
                    )
                    if report is not None:
                        report("Entwurf im Postfach fehlt – Stelle wieder frei")
                    continue
            sent_at = str(message.get("sentDateTime") or "")
            self.store.update_application(
                int(application["id"]),
                status=STATUS_GESENDET,
                sent_at=sent_at or now_iso(),
                internet_message_id=str(message.get("internetMessageId") or ""),
            )
            company = application.get("company") or "Firma"
            self.store.log(
                "versand",
                f"Bewerbung an {company} steht im Ordner Gesendet "
                f"({code}, {format_datetime(sent_at) or sent_at}) – "
                "als gesendet markiert.",
            )
            self.notify(
                "Bewerbung gesendet",
                f"{company}: {application.get('title') or ''}",
            )
            count += 1
        count += self._check_follow_up_drafts(sent)
        return count

    @staticmethod
    def _has_sent_evidence(application: dict[str, Any]) -> bool:
        """Wurde diese Bewerbung schon einmal als gesendet erkannt?"""
        if str(application.get("status") or "") != STATUS_ENTWURF:
            return True
        return bool(
            str(application.get("sent_at") or "").strip()
            or str(application.get("internet_message_id") or "").strip()
            or str(application.get("follow_up_sent_at") or "").strip()
        )

    def _draft_was_deleted(
        self, client: Any, draft_id: str, tracking: str = ""
    ) -> bool:
        """Ist der Entwurf sicher nicht mehr im Postfach?

        Ohne ``draft_exists`` oder bei einem Fehler bleibt die Bewerbung
        stehen - ein kurzer Netzfehler darf sie nicht entfernen.
        """
        if not draft_id:
            return False
        check = getattr(client, "draft_exists", None)
        if not callable(check):
            return False
        try:
            if check(draft_id):
                return False
            # Ein bearbeiteter Entwurf kann eine neue Nummer tragen; die
            # Kennung der Bewerbung steht weiter darin.
            by_code = getattr(client, "draft_has_tracking", None)
            return not (tracking and callable(by_code) and by_code(tracking))
        except (OutlookError, ImapError) as exc:
            self.store.log("fehler", f"Entwurfsprüfung: {exc}")
            return False
        except Exception as exc:  # noqa: BLE001 - im Zweifel nichts löschen
            log.warning("Entwurfsprüfung fehlgeschlagen: %s", exc)
            return False

    def _sent_messages(self, client: Any) -> list[dict[str, Any]] | None:
        """Die letzten Mails aus «Gesendet»; ``None`` ohne Sammelabruf."""
        recent = getattr(client, "sent_recent", None)
        if callable(recent):
            return list(recent(SENT_LOOKBACK) or [])
        return None

    def _sent_entry(
        self,
        application: dict[str, Any],
        sent: list[dict[str, Any]],
        *,
        conversation_key: str = "conversation_id",
        not_before: str = "",
    ) -> dict[str, Any] | None:
        """Mail zu einer Bewerbung in «Gesendet» finden – sonst ``None``."""
        conversation = str(application.get(conversation_key) or "")
        code = str(application.get("tracking") or "").lower()
        threshold = _moment(not_before)
        for message in sent:
            moment = _moment(str(message.get("sentDateTime") or ""))
            if threshold is not None and moment is not None and moment < threshold:
                continue
            if conversation and str(message.get("conversationId") or "") == conversation:
                return message
        if not code:
            return None
        for message in sent:
            moment = _moment(str(message.get("sentDateTime") or ""))
            if threshold is not None and moment is not None and moment < threshold:
                continue
            haystack = " ".join(
                str(message.get(key) or "")
                for key in ("tracking", "subject", "text", "body")
            ).lower()
            if code in haystack:
                return message
        return None

    def _check_follow_up_drafts(self, sent: list[dict[str, Any]]) -> int:
        """Nachfragen gelten erst als verschickt, wenn sie in «Gesendet» liegen."""
        count = 0
        for application in self.store.list_applications():
            if str(application.get("status") or "") != STATUS_NACHGEFASST:
                continue
            if not application.get("follow_up_at"):
                continue
            if application.get("follow_up_sent_at"):
                continue
            # Ohne angelegten Entwurf (Mailkonto war nicht bereit) gibt es
            # nichts zu pruefen.
            if not str(application.get("follow_up_draft_id") or ""):
                continue
            code = str(application.get("tracking") or "")
            conversation = str(application.get("follow_up_conversation_id") or "")
            if not code and not conversation:
                continue
            if _recent(str(application.get("follow_up_at") or "")):
                continue
            try:
                message = self._sent_entry(
                    application,
                    sent,
                    conversation_key="follow_up_conversation_id",
                    not_before=str(application.get("follow_up_at") or ""),
                )
            except (OutlookError, ImapError) as exc:
                self.store.log("fehler", f"Nachfrage-Prüfung: {exc}")
                return count
            if message is None:
                continue
            sent_at = str(message.get("sentDateTime") or now_iso())
            self.store.update_application(
                int(application["id"]),
                follow_up_sent_at=sent_at,
            )
            company = application.get("company") or "Firma"
            self.store.log(
                "versand",
                f"Nachfrage an {company} steht im Ordner Gesendet "
                f"({code}) – als verschickt vermerkt.",
            )
            self.notify(
                "Nachfrage gesendet",
                f"{company}: {application.get('title') or ''}",
            )
            count += 1
        return count

    # ------------------------------------------------------------------
    # Antworten auswerten
    # ------------------------------------------------------------------
    def check_replies(
        self, report: Callable[[str], None] | None = None
    ) -> list[dict[str, Any]]:
        if not self.outlook_ready():
            return []
        if report is not None:
            report("Prüfe Posteingang …")
        client = self.outlook()
        since = self.store.meta_get("posteingang_seit", "")
        if not since:
            since = (
                datetime.now(timezone.utc) - timedelta(days=30)
            ).isoformat(timespec="seconds")
        try:
            messages = client.inbox_since(since)
        except (OutlookError, ImapError) as exc:
            self.store.log("fehler", f"Posteingang: {exc}")
            return []

        active = self.store.active_applications()
        found: list[dict[str, Any]] = []
        newest = since
        for message in messages:
            received = str(message.get("receivedDateTime") or "")
            if received and received > newest:
                newest = received
            message_id = str(message.get("id") or "")
            # Der Abruf umfasst immer den letzten Tag. Schon abgelegte Antworten
            # nicht alle fuenf Minuten erneut an die KI schicken.
            if not message_id or self.store.has_reply(message_id):
                continue
            matched = self._match_reply(message, active)
            if matched is None:
                continue
            application, via = matched
            sender = sender_address(message)
            subject = str(message.get("subject") or "")
            body = message_body(message)
            job_row = self.store.get_job(str(application.get("job_id") or ""))
            job = Job.from_row(job_row) if job_row else None
            context = (
                f"Bewerbung als {job.title} bei {job.company}" if job else ""
            )
            kind = self._ai.classify(subject, body, sender, context)
            added = self.store.add_reply(
                int(application["id"]),
                message_id,
                received,
                sender,
                subject,
                kind,
                short(body, 400),
                body=body[:20000],
            )
            if not added:
                continue
            self._apply_reply(application, kind, sender, subject, via)
            if kind == EINLADUNG:
                # Termin, Ort und Unterlagen nur als Vorschlag ablegen;
                # bestätigt wird das im Fenster «Nächste Schritte».
                self.record_appointment(application, body)
            found.append(
                {
                    "application": application,
                    "kind": kind,
                    "sender": sender,
                    "subject": subject,
                }
            )
        self.store.meta_set(
            "posteingang_seit",
            (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(
                timespec="seconds"
            ),
        )
        return found

    def _match_reply(
        self, message: dict[str, Any], active: list[dict[str, Any]]
    ) -> tuple[dict[str, Any], str] | None:
        """Bewerbung und Weg der Zuordnung (für das Protokoll)."""
        # Zuerst die mitgereiste Kennung: sie bleibt eindeutig, auch wenn
        # Betreff und Absender nichts verraten.
        code = str(message.get("tracking") or "") or find_code(
            f"{message.get('subject') or ''}\n{message_body(message)}"
        )
        if code:
            application = self.store.application_by_tracking(code)
            if application is not None:
                return application, f"Kennung {code}"
        conversation = str(message.get("conversationId") or "")
        sender = sender_address(message)
        sender_domain = domain_of(sender)
        subject = normalize(str(message.get("subject") or ""))
        if conversation:
            for application in active:
                if conversation == application.get("conversation_id"):
                    return application, "Unterhaltung"
        # Erst alle Bewerbungen nach dem staerkeren Merkmal absuchen, dann nach
        # dem naechsten. Sonst gewinnt eine andere Bewerbung, nur weil sie
        # juenger ist und ihr Firmenname zufaellig im Betreff steht.
        jobs: list[tuple[dict[str, Any], Job]] = []
        for application in active:
            job_row = self.store.get_job(str(application.get("job_id") or ""))
            if job_row:
                jobs.append((application, Job.from_row(job_row)))

        def titled(job: Job) -> bool:
            title = normalize(job.title)
            return len(title) >= 12 and title in subject

        def named(job: Job) -> bool:
            company = normalize(job.company)
            return len(company) >= 4 and company in subject

        for found, via in (
            (
                [
                    entry
                    for entry in jobs
                    if sender_domain and sender_domain in entry[1].domained()
                ],
                f"Absenderdomain {sender_domain}",
            ),
            ([entry for entry in jobs if named(entry[1])], "Firmenname"),
            ([entry for entry in jobs if titled(entry[1])], "Stellentitel"),
        ):
            if found:
                # Mehrere Bewerbungen bei derselben Firma: Der Titel im Betreff
                # entscheidet, sonst die zuletzt verschickte.
                exact = [entry for entry in found if titled(entry[1])]
                return (exact or found)[0][0], via
        return None

    def _apply_reply(
        self,
        application: dict[str, Any],
        kind: str,
        sender: str,
        subject: str,
        via: str = "",
        manual: bool = False,
    ) -> None:
        app_id = int(application["id"])
        company = application.get("company") or "Firma"
        job_id = str(application.get("job_id") or "")
        stamp = now_iso()
        self.store.update_application(
            app_id, last_reply_at=stamp, reply_kind=kind
        )
        label = {
            ABSAGE: "Absage",
            ZUSAGE: "Zusage",
            EINLADUNG: "Einladung zum Gespräch",
            INFO: "Antwort",
        }.get(kind, "Antwort")
        if manual:
            routing = " – von Hand eingeordnet"
        else:
            routing = f" – zugeordnet über {via}" if via else ""
        self.store.log("antwort", f"{label} von {company}: {subject}{routing}")
        if kind == ABSAGE:
            self.store.update_application(
                app_id,
                status=STATUS_ABSAGE,
                archived_at=stamp,
                reply_note=subject,
            )
            self.store.update_job(job_id, status=STATUS_ARCHIVIERT)
            self.notify("Absage", f"{company}: {subject}")
        elif kind == ZUSAGE:
            self.store.update_application(
                app_id, status=STATUS_ZUSAGE, reply_note=subject
            )
            self.store.update_job(job_id, status=STATUS_ZUSAGE)
            self.notify("Zusage", f"{company}: {subject}")
        elif kind == EINLADUNG:
            self.store.update_application(app_id, status=STATUS_EINLADUNG)
            self.notify("Einladung", f"{company}: {subject}")
        else:
            # Eine blosse Antwort ist ein eigener Status, damit der Filter
            # «Antwort» im Tab Bewerbungen etwas zeigt. Absage, Zusage und
            # Einladung bleiben stehen, wenn danach noch eine Info kommt.
            changes: dict[str, Any] = {"reply_note": subject}
            if application.get("status") in {STATUS_GESENDET, STATUS_NACHGEFASST}:
                changes["status"] = STATUS_ANTWORT
            self.store.update_application(app_id, **changes)

    def record_appointment(
        self, application: dict[str, Any], body: str
    ) -> dict[str, Any] | None:
        """Terminvorschlag aus einer Einladung ablegen - unbestätigt.

        Die Angaben werden nur gezeigt; in den Kalender kommen sie erst nach
        der Bestätigung im Fenster «Nächste Schritte».
        """
        steps = extract_next_steps(body)
        if not steps.found:
            return None
        application_id = int(application["id"])
        place = steps.location or steps.video_url
        for existing in self.store.appointments_for(application_id):
            if (
                str(existing.get("start_at") or "") == steps.start
                and str(existing.get("location") or "") == place
            ):
                return existing
        appointment_id = self.store.add_appointment(
            application_id,
            str(application.get("job_id") or ""),
            start_at=steps.start,
            location=place,
            contact=steps.contact,
            documents=json.dumps(list(steps.documents), ensure_ascii=False),
            deadline=steps.deadline,
            source="antwort",
            note=steps.video_url,
            confirmed=0,
        )
        self.store.log(
            "antwort",
            "Terminvorschlag erkannt: "
            f"{steps.when_text or steps.location or steps.deadline} – bitte im "
            "Fenster «Nächste Schritte» bestätigen.",
        )
        return self.store.get_appointment(appointment_id)

    def set_reply_kind(self, application_id: int, kind: str) -> None:
        """Antwort von Hand als Zusage, Einladung oder Absage einordnen."""
        if kind not in {ABSAGE, ZUSAGE, EINLADUNG}:
            return
        application = self.store.get_application(application_id)
        if application is None:
            return
        self.store.set_reply_kind(application_id, kind)
        if kind in {ZUSAGE, EINLADUNG}:
            # Eine frueher erfasste Absage nimmt die Bewerbung nicht mit.
            self.store.update_application(application_id, archived_at="")
        replies = self.store.replies_for(application_id)
        subject = str(replies[-1].get("subject") or "") if replies else ""
        if not subject:
            subject = str(application.get("reply_note") or "")
        self._apply_reply(application, kind, "", subject, manual=True)
        if kind == EINLADUNG and replies:
            latest = replies[-1]
            self.record_appointment(
                application,
                str(latest.get("body") or latest.get("snippet") or ""),
            )

    # ------------------------------------------------------------------
    # Nachfassen
    # ------------------------------------------------------------------
    def prepare_follow_ups(self, now: datetime | None = None) -> int:
        moment = now or datetime.now(timezone.utc)
        days = int(self.settings.number("automation.follow_up_days", 14) or 14)
        due = self.store.due_follow_ups(days, moment.date())
        if not due:
            return 0
        count = 0
        for application in due:
            try:
                if self.prepare_follow_up(int(application["id"])):
                    count += 1
            except (OutlookError, ImapError, ValueError) as exc:
                self.store.log("fehler", f"Nachfrage-Entwurf: {exc}")
        return count

    # ------------------------------------------------------------------
    def run_daily(self, now: datetime | None = None) -> RunSummary:
        moment = now or datetime.now(timezone.utc)
        summary = self.run_search(moment)
        try:
            self.check_drafts()
            if self.settings.flag("automation.check_replies", True):
                self.check_replies()
        except (OutlookError, ImapError) as exc:
            summary.errors.append(str(exc))
            self.store.log("fehler", f"E-Mail-Anbindung: {exc}")
        self.store.meta_set("letzter_tageslauf", now_iso())
        return summary


def next_run_at(daily_time: str, reference: datetime | None = None) -> datetime | None:
    """Naechster geplanter Lauf zur Uhrzeit HH:MM."""
    text = (daily_time or "").strip()
    if ":" not in text:
        return None
    try:
        hour, minute = (int(part) for part in text.split(":", 1))
    except ValueError:
        return None
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    moment = reference or datetime.now()
    candidate = moment.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if candidate <= moment:
        candidate += timedelta(days=1)
    return candidate


def next_hour_at(reference: datetime | None = None) -> datetime:
    """Naechste volle Stunde."""
    moment = reference or datetime.now()
    return moment.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)


def hourly_due(last_run: str, now: datetime | None = None) -> bool:
    """True, wenn die volle Stunde erreicht ist und diese Stunde noch nicht lief.

    ``last_run`` ist der gespeicherte Zeitpunkt des letzten Laufs in ISO-Form
    (UTC). Er wird in Ortszeit umgerechnet, damit die volle Stunde unabhaengig
    von der Zeitzone einmal pro Stunde laeuft.
    """
    moment = now or datetime.now()
    if moment.minute != 0:
        return False
    text = (last_run or "").strip()
    if not text:
        return True
    try:
        stamp = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return True
    if stamp.tzinfo is not None:
        stamp = stamp.astimezone()
    return stamp.strftime("%Y-%m-%dT%H") != moment.strftime("%Y-%m-%dT%H")


def reply_summary(application: dict[str, Any]) -> str:
    kind = str(application.get("reply_kind") or "")
    if not kind:
        return ""
    return {
        ABSAGE: "Absage",
        ZUSAGE: "Zusage",
        EINLADUNG: "Einladung",
        INFO: "Antwort",
    }.get(kind, kind)


def follow_up_due(application: dict[str, Any], days: int = 14) -> date | None:
    """Tag, an dem die Nachfrage fällig ist.

    Ohne Antwort zählt der Versandtag. Bei einer Antwort, die weder Zusage,
    Einladung noch Absage ist («bitte Geduld, wir prüfen die Dossiers»),
    beginnt die Frist mit dem Eingang der Antwort neu.
    """
    if application.get("follow_up_at"):
        return None
    status = str(application.get("status") or "")
    if status == STATUS_GESENDET:
        if application.get("last_reply_at"):
            return None
        base = parse_date(application.get("sent_at"))
    elif status == STATUS_INFO:
        base = parse_date(application.get("last_reply_at"))
    else:
        return None
    if base is None:
        return None
    return base + timedelta(days=max(1, int(days)))


def follow_up_in_days(application: dict[str, Any], days: int = 14) -> int | None:
    """Wie viele Tage bis zur Nachfrage bleiben?"""
    due = follow_up_due(application, days)
    if due is None:
        return None
    return (due - date.today()).days


def due_label(application: dict[str, Any], days: int = 14) -> str:
    remaining = follow_up_in_days(application, days)
    if remaining is None:
        return ""
    if remaining <= 0:
        return "fällig"
    return f"in {remaining} Tagen"


__all__ = [
    "Pipeline",
    "RunSummary",
    "STATUS_ABSAGE",
    "STATUS_ARCHIVIERT",
    "STATUS_EINLADUNG",
    "STATUS_ENTWURF",
    "STATUS_GESENDET",
    "STATUS_INFO",
    "STATUS_NACHGEFASST",
    "STATUS_ZUSAGE",
    "classify_local",
    "days_until",
    "due_label",
    "follow_up_due",
    "follow_up_in_days",
    "hourly_due",
    "local_day",
    "looks_like_broker",
    "next_hour_at",
    "next_run_at",
    "reply_summary",
    "salutation_title",
]
