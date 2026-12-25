"""SQLite-Ablage: Stellen, Bewerbungen, Antworten, Protokoll.

Jede Operation oeffnet eine eigene Verbindung - damit laesst sich die Ablage
aus dem Oberflaechen-Thread und aus Hintergrundlaeufen zugleich benutzen.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterator

from .address_text import same_street
from .models import Job
from .salary import ad_text, canton_code, salary_requested
from .text import application_email, clean_email, normalize, now_iso, parse_date

# Nach einer Bewerbung bleibt eine Stelle in «Beworben», «Zusage» und «Alle»,
# eine ignorierte nur noch unter «Alle». Die Liste unter «Neu» und deren
# Kennzahl in der Übersicht lassen beide weg.
APPLIED_STATUSES = {"beworben", "zusage"}
IGNORED_STATUSES = {"ignoriert"}
ARCHIVED_STATUSES = {"archiviert"}

JOB_FIELDS = {
    "title",
    "company",
    "city",
    "zip",
    "street",
    "canton",
    "workload",
    "url",
    "published",
    "description",
    "keywords",
    "distance_km",
    "score",
    "status",
    "template_id",
    "contact_email",
    "contact_name",
    "contact_street",
    "contact_zip",
    "contact_city",
    "contact_tried_at",
    "contact_tried_for",
    "has_form",
    "salary_ask",
    "form_checked",
    "expiry_checked_at",
    "expired_at",
    "last_seen",
    "raw",
}

APPOINTMENT_FIELDS = {
    "start_at",
    "location",
    "contact",
    "documents",
    "deadline",
    "source",
    "note",
    "confirmed",
    "done",
}

APPLICATION_FIELDS = {
    "created_at",
    "tracking",
    "status",
    "sent_at",
    "last_reply_at",
    "reply_kind",
    "reply_note",
    "follow_up_at",
    "follow_up_sent_at",
    "archived_at",
    "draft_id",
    "conversation_id",
    "web_link",
    "internet_message_id",
    "subject",
    "body",
    "letter",
    "template_id",
    "follow_up_subject",
    "follow_up_body",
    "follow_up_draft_id",
    "follow_up_conversation_id",
    "follow_up_web_link",
}

# Wird die Formularerkennung erweitert, steigt diese Nummer und bereits
# gepruefte Stellen ohne Formular werden noch einmal nachgesehen.
FORM_CHECK_VERSION = "10"

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    source_id TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    company TEXT NOT NULL DEFAULT '',
    city TEXT NOT NULL DEFAULT '',
    zip TEXT NOT NULL DEFAULT '',
    street TEXT NOT NULL DEFAULT '',
    canton TEXT NOT NULL DEFAULT '',
    workload TEXT NOT NULL DEFAULT '',
    url TEXT NOT NULL DEFAULT '',
    published TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    keywords TEXT NOT NULL DEFAULT '[]',
    distance_km REAL,
    first_seen TEXT NOT NULL DEFAULT '',
    last_seen TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'neu',
    score INTEGER NOT NULL DEFAULT 0,
    template_id TEXT NOT NULL DEFAULT '',
    contact_email TEXT NOT NULL DEFAULT '',
    contact_name TEXT NOT NULL DEFAULT '',
    contact_street TEXT NOT NULL DEFAULT '',
    contact_zip TEXT NOT NULL DEFAULT '',
    contact_city TEXT NOT NULL DEFAULT '',
    contact_tried_at TEXT NOT NULL DEFAULT '',
    contact_tried_for TEXT NOT NULL DEFAULT '',
    has_form INTEGER NOT NULL DEFAULT 0,
    form_checked INTEGER NOT NULL DEFAULT 0,
    salary_ask TEXT NOT NULL DEFAULT '',
    expiry_checked_at TEXT NOT NULL DEFAULT '',
    expired_at TEXT NOT NULL DEFAULT '',
    raw TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id TEXT NOT NULL,
    template_id TEXT NOT NULL DEFAULT '',
    subject TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',
    letter TEXT NOT NULL DEFAULT '',
    draft_id TEXT NOT NULL DEFAULT '',
    conversation_id TEXT NOT NULL DEFAULT '',
    web_link TEXT NOT NULL DEFAULT '',
    tracking TEXT NOT NULL DEFAULT '',
    internet_message_id TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'entwurf',
    created_at TEXT NOT NULL DEFAULT '',
    sent_at TEXT NOT NULL DEFAULT '',
    last_reply_at TEXT NOT NULL DEFAULT '',
    reply_kind TEXT NOT NULL DEFAULT '',
    reply_note TEXT NOT NULL DEFAULT '',
    follow_up_at TEXT NOT NULL DEFAULT '',
    follow_up_sent_at TEXT NOT NULL DEFAULT '',
    follow_up_subject TEXT NOT NULL DEFAULT '',
    follow_up_body TEXT NOT NULL DEFAULT '',
    follow_up_draft_id TEXT NOT NULL DEFAULT '',
    follow_up_conversation_id TEXT NOT NULL DEFAULT '',
    follow_up_web_link TEXT NOT NULL DEFAULT '',
    archived_at TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS replies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL,
    message_id TEXT NOT NULL UNIQUE,
    received_at TEXT NOT NULL DEFAULT '',
    sender TEXT NOT NULL DEFAULT '',
    subject TEXT NOT NULL DEFAULT '',
    kind TEXT NOT NULL DEFAULT '',
    snippet TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',
    seen INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS appointments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL DEFAULT 0,
    job_id TEXT NOT NULL DEFAULT '',
    start_at TEXT NOT NULL DEFAULT '',
    location TEXT NOT NULL DEFAULT '',
    contact TEXT NOT NULL DEFAULT '',
    documents TEXT NOT NULL DEFAULT '[]',
    deadline TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT '',
    confirmed INTEGER NOT NULL DEFAULT 0,
    done INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT '',
    message TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL DEFAULT ''
);
"""

# Erst nach dem Nachruesten der Spalten anlegen: In einer alten Ablage gibt es
# ``expired_at`` noch nicht, und der Index darauf braeche den Start ab.
INDEXES = """
-- Stellen werden nach Status, Herkunft und Aufnahmedatum gefiltert (Liste,
-- Uebersicht und Loeschen); diese Indizes halten die Abfragen schlank.
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
CREATE INDEX IF NOT EXISTS idx_jobs_source ON jobs(source);
CREATE INDEX IF NOT EXISTS idx_jobs_first_seen ON jobs(first_seen);
CREATE INDEX IF NOT EXISTS idx_jobs_expired ON jobs(expired_at);
"""


class Store:
    """Ablage unter ``daten.db``."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.executescript(SCHEMA)
            self._migrate(db)
            db.executescript(INDEXES)
            self._clean_contacts(db)
            self._fix_salary_asks(db)

    @staticmethod
    def _clean_contacts(db: sqlite3.Connection) -> None:
        """Alte Adressen wie «mailto: name@firma.ch» sauber schreiben.

        Neue und geaenderte Adressen bereinigen :meth:`upsert_job` und
        :meth:`update_job`; dieser Durchlauf holt die bestehenden Zeilen nach
        und schreibt nur, was sich wirklich aendert.
        """
        for row in db.execute(
            "SELECT id, contact_email FROM jobs WHERE contact_email <> ''"
        ).fetchall():
            value = clean_email(row["contact_email"])
            if value != row["contact_email"]:
                db.execute(
                    "UPDATE jobs SET contact_email = ? WHERE id = ?",
                    (value, row["id"]),
                )

    @staticmethod
    def _fix_salary_asks(db: sqlite3.Connection) -> None:
        """Alte «nein»-Befunde zur Gehaltsfrage berichtigen.

        Steht im Inserat ein klares Verlangen nach der Gehaltsvorstellung,
        gilt «ja» – auch wenn die KI es beim Abruf übersehen hat. So geben
        Stellenliste, Brief und Vorschau dieselbe Antwort. Der Durchlauf ist
        idempotent und schreibt nur, was sich ändert.
        """
        rows = db.execute("SELECT * FROM jobs WHERE salary_ask = 'nein'").fetchall()
        for row in rows:
            values = dict(row)
            if not salary_requested(ad_text(values)):
                continue
            db.execute(
                "UPDATE jobs SET salary_ask = 'ja' WHERE id = ?",
                (values.get("id"),),
            )

    @staticmethod
    def _migrate(db: sqlite3.Connection) -> None:
        """Fehlende Spalten in bestehenden Ablagen nachruesten."""
        columns = {row["name"] for row in db.execute("PRAGMA table_info(jobs)")}
        if "contact_name" not in columns:
            db.execute(
                "ALTER TABLE jobs ADD COLUMN contact_name TEXT NOT NULL DEFAULT ''"
            )
        if "contact_street" not in columns:
            db.execute(
                "ALTER TABLE jobs ADD COLUMN contact_street TEXT NOT NULL DEFAULT ''"
            )
        if "contact_zip" not in columns:
            db.execute(
                "ALTER TABLE jobs ADD COLUMN contact_zip TEXT NOT NULL DEFAULT ''"
            )
        if "contact_city" not in columns:
            db.execute(
                "ALTER TABLE jobs ADD COLUMN contact_city TEXT NOT NULL DEFAULT ''"
            )
        if "street" not in columns:
            db.execute("ALTER TABLE jobs ADD COLUMN street TEXT NOT NULL DEFAULT ''")
        # Nur eine Adresse bekannt: Kontaktadresse ist dieselbe Adresse.
        db.execute(
            "UPDATE jobs SET contact_street = street, contact_zip = zip, "
            "contact_city = city WHERE contact_street = '' "
            "AND contact_zip = '' AND contact_city = '' "
            "AND (street <> '' OR zip <> '' OR city <> '')"
        )
        if "contact_tried_at" not in columns:
            # Wann zuletzt ohne Ergebnis nach Kontaktdaten gesucht wurde.
            db.execute(
                "ALTER TABLE jobs ADD COLUMN contact_tried_at TEXT NOT NULL DEFAULT ''"
            )
        if "contact_tried_for" not in columns:
            # Welche Angaben damals schon fehlten - dafuer nicht neu suchen.
            db.execute(
                "ALTER TABLE jobs ADD COLUMN contact_tried_for TEXT NOT NULL DEFAULT ''"
            )
        if "has_form" not in columns:
            # Bewerbungsformular auf der Seite des Arbeitgebers erkannt.
            db.execute(
                "ALTER TABLE jobs ADD COLUMN has_form INTEGER NOT NULL DEFAULT 0"
            )
        if "form_checked" not in columns:
            # 1 = Seite wurde geprueft; 0 = beim naechsten Lauf nachsehen.
            db.execute(
                "ALTER TABLE jobs ADD COLUMN form_checked INTEGER NOT NULL DEFAULT 0"
            )
        if "salary_ask" not in columns:
            # KI-Befund: verlangt die Anzeige eine Gehaltsvorstellung?
            # 'ja', 'nein' oder leer, solange sie nicht geprüft wurde.
            db.execute(
                "ALTER TABLE jobs ADD COLUMN salary_ask TEXT NOT NULL DEFAULT ''"
            )
        if "expiry_checked_at" not in columns:
            # Wann die Seite zuletzt auf «abgelaufen» geprueft wurde.
            db.execute(
                "ALTER TABLE jobs ADD COLUMN expiry_checked_at "
                "TEXT NOT NULL DEFAULT ''"
            )
        if "expired_at" not in columns:
            # Anzeige ist weg; eine Bewerbung haelt den Datensatz, die Zeile
            # verschwindet aber aus der Stellenliste.
            db.execute(
                "ALTER TABLE jobs ADD COLUMN expired_at TEXT NOT NULL DEFAULT ''"
            )
        # Fuer Stellen ohne gefundenes Formular das Ergebnis der alten
        # Pruefung verwerfen, damit Formulare in eingebetteten Seiten und
        # hinter Bewerben-Verweisen nachtraeglich erkannt werden.
        known = db.execute(
            "SELECT value FROM meta WHERE key = 'form_check_version'"
        ).fetchone()
        if str(known["value"] if known else "") != FORM_CHECK_VERSION:
            db.execute("UPDATE jobs SET form_checked = 0 WHERE has_form = 0")
            db.execute(
                """
                INSERT INTO meta (key, value) VALUES ('form_check_version', ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (FORM_CHECK_VERSION,),
            )
        app_columns = {
            row["name"] for row in db.execute("PRAGMA table_info(applications)")
        }
        if "tracking" not in app_columns:
            db.execute(
                "ALTER TABLE applications ADD COLUMN tracking TEXT NOT NULL DEFAULT ''"
            )
        if "follow_up_sent_at" not in app_columns:
            db.execute(
                "ALTER TABLE applications ADD COLUMN follow_up_sent_at "
                "TEXT NOT NULL DEFAULT ''"
            )
        if "letter" not in app_columns:
            # Der Brief getrennt von der kurzen Mail: im Fenster und in der
            # Liste «Anschreiben anzeigen» steht der ganze Brief.
            db.execute(
                "ALTER TABLE applications ADD COLUMN letter TEXT NOT NULL DEFAULT ''"
            )
        reply_columns = {
            row["name"] for row in db.execute("PRAGMA table_info(replies)")
        }
        if "body" not in reply_columns:
            # Ganze Antwort speichern, damit sie sich im Fenster lesen laesst.
            db.execute("ALTER TABLE replies ADD COLUMN body TEXT NOT NULL DEFAULT ''")
        if "seen" not in reply_columns:
            db.execute("ALTER TABLE replies ADD COLUMN seen INTEGER NOT NULL DEFAULT 0")
        # Termine geloeschter Bewerbungen blieben frueher stehen und erschienen
        # in der Uebersicht weiter als naechster Termin.
        db.execute(
            "DELETE FROM appointments WHERE application_id <> 0 "
            "AND application_id NOT IN (SELECT id FROM applications)"
        )
        # «Allgemein» gibt es nicht mehr: eine Stelle ist entweder passend
        # oder nicht passend. Alte Zeilen wandern einmal zu «Nicht passend».
        db.execute(
            "UPDATE jobs SET status = 'ohne_passung' WHERE status = 'allgemein'"
        )
        if "reply_kind" in app_columns:
            # Frueher blieb eine blosse Antwort ohne eigenen Status; der Filter
            # «Antwort» lief deshalb ins Leere. Alte Bewerbungen nachziehen.
            db.execute(
                "UPDATE applications SET status = 'info' "
                "WHERE reply_kind = 'info' "
                "AND status IN ('gesendet', 'nachgefasst')"
            )

    # ------------------------------------------------------------------
    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=20)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA journal_mode=WAL")
            yield connection
            connection.commit()
        finally:
            connection.close()

    @staticmethod
    def _rows(cursor: sqlite3.Cursor) -> list[dict[str, Any]]:
        return [dict(row) for row in cursor.fetchall()]

    # ------------------------------------------------------------------
    # Stellen
    # ------------------------------------------------------------------
    def upsert_job(self, job: Job, now: str = "") -> bool:
        """Neue Stelle eintragen; True, wenn sie noch nicht bekannt war."""
        row = job.to_row()
        # «mailto: name@firma.ch» und Leerzeichen gehoeren nicht in die Ablage.
        row["contact_email"] = clean_email(row.get("contact_email"))
        # Eigene Kontaktadresse der Quelle, bevor die Arbeitsadresse einspringt.
        source_contact = self._address_of(row, "contact_")
        # Nur eine Adresse bekannt: Arbeits- und Kontaktadresse sind gleich.
        if not (
            str(row.get("contact_street") or "").strip()
            or str(row.get("contact_zip") or "").strip()
            or str(row.get("contact_city") or "").strip()
        ):
            row["contact_street"] = row.get("street") or ""
            row["contact_zip"] = row.get("zip") or ""
            row["contact_city"] = row.get("city") or ""
        # Der Kanton steht immer als Kuerzel zur PLZ: «9000» ergibt «SG».
        row["canton"] = canton_code(row.get("canton"), row.get("zip"))
        stamp = now or ""
        with self._db() as db:
            existing = db.execute(
                "SELECT * FROM jobs WHERE id = ?", (row["id"],)
            ).fetchone()
            if existing is not None:
                old = dict(existing)
                try:
                    old_raw = json.loads(old.get("raw") or "{}")
                except ValueError:
                    old_raw = {}
                old_raw = old_raw if isinstance(old_raw, dict) else {}
                manual_work = bool(old_raw.get("address_manual"))
                manual_contact = bool(old_raw.get("contact_address_manual"))
                if manual_work:
                    # Eine von Hand gepflegte Adresse nicht mit Portalwerten
                    # ueberschreiben; der Kanton bleibt ebenfalls stehen.
                    row["street"] = old.get("street") or ""
                    row["zip"] = old.get("zip") or ""
                    row["city"] = old.get("city") or ""
                    row["canton"] = old.get("canton") or ""
                    same_contact = (
                        (old.get("contact_street") or "", old.get("contact_zip") or "", old.get("contact_city") or "")
                        == (old.get("street") or "", old.get("zip") or "", old.get("city") or "")
                    )
                    if same_contact and not manual_contact:
                        manual_contact = True
                if manual_contact:
                    row["contact_street"] = old.get("contact_street") or ""
                    row["contact_zip"] = old.get("contact_zip") or ""
                    row["contact_city"] = old.get("contact_city") or ""
                else:
                    (
                        row["contact_street"],
                        row["contact_zip"],
                        row["contact_city"],
                    ) = self._merged_contact(old, row, source_contact)
                # Dieselbe Strasse in anderer Schreibweise: Die gepruefte
                # Fassung bleibt, und mit ihr der Weg bis zum Haus. Das Portal
                # kennt nur den Mittelpunkt der Ortschaft.
                old_street = str(old.get("street") or "")
                if (
                    row["zip"] in ("", old.get("zip"))
                    and row["city"] in ("", old.get("city"))
                    and (not row["street"] or same_street(row["street"], old_street))
                ):
                    row["street"] = old_street
                    way = old_raw.get("way")
                    if isinstance(way, dict) and way.get("km") == old.get("distance_km"):
                        row["distance_km"] = old.get("distance_km")
                # Bekannte Stelle: nur der letzte Sichtkontakt wird nachgefuehrt.
                # Adresse nachtragen: das Portal liefert sie erst spaeter oder
                # eine neue Fassung der Anzeige bringt sie mit.
                # Der Arbeitsweg wird nur ersetzt, wenn die Quelle einen
                # mitbringt. Sonst wuerde jeder Lauf den gespeicherten Wert
                # loeschen, und der Weg muesste neu gerechnet werden.
                db.execute(
                    "UPDATE jobs SET last_seen = ?, published = ?, "
                    "distance_km = CASE WHEN ? IS NOT NULL THEN ? "
                    "ELSE distance_km END,"
                    # Wieder in der Suche gefunden: die Anzeige ist zurueck.
                    "expired_at = '', "
                    # Die Adresse der Anzeige ist massgeblich. Fehlt die
                    # Strasse in der neuen Fassung und aendert sich Ort oder
                    # PLZ, gehoert die alte Strasse nicht mehr dazu.
                    "street = CASE WHEN ? <> '' THEN ? "
                    "WHEN ? <> '' AND (? <> city OR ? <> zip) THEN '' "
                    "ELSE street END, "
                    "zip = CASE WHEN ? <> '' THEN ? ELSE zip END, "
                    # Der Kanton folgt der PLZ, auch wenn die PLZ selbst
                    # unverändert bleibt; ohne neue Angabe bleibt er stehen.
                    "canton = CASE WHEN ? <> '' THEN ? ELSE canton END, "
                    # Leere Angaben aus der neuen Portalantwort nachtragen;
                    # bereits gefuellte Felder bleiben unangetastet.
                    "title = CASE WHEN title = '' THEN ? ELSE title END, "
                    "company = CASE WHEN company = '' THEN ? ELSE company END, "
                    "city = CASE WHEN ? <> '' THEN ? ELSE city END, "
                    "contact_name = CASE WHEN contact_name = '' THEN ? "
                    "ELSE contact_name END, "
                    "contact_email = CASE WHEN contact_email = '' THEN ? "
                    "ELSE contact_email END, "
                    "contact_street = ?, contact_zip = ?, "
                    "contact_city = ? WHERE id = ?",
                    (
                        stamp,
                        row["published"],
                        row["distance_km"],
                        row["distance_km"],
                        row["street"],
                        row["street"],
                        row["zip"],
                        row["city"],
                        row["zip"],
                        row["zip"],
                        row["zip"],
                        row.get("canton") or "",
                        row.get("canton") or "",
                        row["title"],
                        row["company"],
                        row["city"],
                        row["city"],
                        row.get("contact_name") or "",
                        row.get("contact_email") or "",
                        row.get("contact_street") or "",
                        row.get("contact_zip") or "",
                        row.get("contact_city") or "",
                        row["id"],
                    ),
                )
                return False
            db.execute(
                """
                INSERT INTO jobs (
                    id, source, source_id, title, company, city, zip, street,
                    canton, workload, url, published, description, keywords,
                    distance_km, first_seen, last_seen, contact_email,
                    contact_name, contact_street, contact_zip, contact_city,
                    raw
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["id"],
                    row["source"],
                    row["source_id"],
                    row["title"],
                    row["company"],
                    row["city"],
                    row["zip"],
                    row["street"],
                    row["canton"],
                    row["workload"],
                    row["url"],
                    row["published"],
                    row["description"],
                    row["keywords"],
                    row["distance_km"],
                    stamp,
                    stamp,
                    row.get("contact_email")
                    or application_email(job.description),
                    row.get("contact_name") or "",
                    row.get("contact_street") or "",
                    row.get("contact_zip") or "",
                    row.get("contact_city") or "",
                    row["raw"],
                ),
            )
            return True

    @staticmethod
    def _address_of(row: dict[str, Any], prefix: str = "") -> tuple[str, str, str]:
        """Strasse, PLZ und Ort einer Zeile als Text."""
        return (
            str(row.get(f"{prefix}street") or ""),
            str(row.get(f"{prefix}zip") or ""),
            str(row.get(f"{prefix}city") or ""),
        )

    @classmethod
    def _merged_contact(
        cls,
        old: dict[str, Any],
        new: dict[str, Any],
        source_contact: tuple[str, str, str],
    ) -> tuple[str, str, str]:
        """Kontaktadresse einer bekannten Stelle nach einem neuen Abruf.

        Nennt die Quelle eine eigene Kontaktadresse, gilt sie. Sonst bleibt
        eine getrennt gefundene Kontaktadresse stehen; war sie gleich der
        Arbeitsadresse, folgt sie dieser. Ein Abruf ohne Strasse loescht damit
        nicht mehr, was Telefonbuch oder Website schon geliefert haben.
        """
        old_work, new_work = cls._address_of(old), cls._address_of(new)
        old_contact = cls._address_of(old, "contact_")

        def merge(
            before: tuple[str, str, str], after: tuple[str, str, str]
        ) -> tuple[str, str, str]:
            street, zip_code, city = after
            if not street:
                moved = bool(zip_code) and (
                    city != before[2] or zip_code != before[1]
                )
                street = "" if moved else before[0]
            return street, zip_code or before[1], city or before[2]

        if any(source_contact) and source_contact != new_work:
            if source_contact[2] and source_contact[2] != old_contact[2]:
                return source_contact
            return merge(old_contact, source_contact)
        if not any(old_contact) or old_contact == old_work:
            return merge(old_work, new_work)
        return old_contact

    def delete_job(self, job_id: str) -> bool:
        """Eine Stelle aus der Ablage entfernen (Anzeige abgelaufen)."""
        with self._db() as db:
            cursor = db.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
            removed = cursor.rowcount
        return removed > 0

    def jobs_for_expiry_check(self, limit: int = 15) -> list[dict[str, Any]]:
        """Stellen fuer die Ablaufpruefung, die aeltesten zuerst.

        Noch nie gepruefte kommen zuerst, danach die am laengsten nicht mehr
        geprueften; innerhalb dieser Reihenfolge zaehlt das Datum der Anzeige
        (aelteste zuerst). So kommt jede Zeile einmal dran, statt dass immer
        dieselben alten Anzeigen abgefragt werden.
        """
        with self._db() as db:
            return self._rows(
                db.execute(
                    """
                    SELECT * FROM jobs
                    WHERE status <> 'archiviert' AND expired_at = ''
                    ORDER BY CASE WHEN expiry_checked_at = '' THEN 0 ELSE 1 END,
                             expiry_checked_at ASC,
                             COALESCE(NULLIF(published, ''), first_seen) ASC,
                             first_seen ASC
                    LIMIT ?
                    """,
                    (max(1, int(limit)),),
                )
            )

    def update_job(self, job_id: str, **fields: Any) -> None:
        changes = {key: value for key, value in fields.items() if key in JOB_FIELDS}
        if "contact_email" in changes:
            # Auch von Hand eingetragene Adressen ohne «mailto:» und Leerzeichen.
            changes["contact_email"] = clean_email(changes["contact_email"])
        if not changes:
            return
        if "zip" in changes or "canton" in changes:
            # Neue PLZ oder neuer Kanton: das Kuerzel folgt der PLZ.
            current = self.get_job(job_id) or {}
            code = canton_code(
                changes.get("canton", current.get("canton")),
                changes.get("zip", current.get("zip")),
            )
            if code:
                changes["canton"] = code
        assignments = ", ".join(f"{key} = ?" for key in changes)
        with self._db() as db:
            db.execute(
                f"UPDATE jobs SET {assignments} WHERE id = ?",
                (*changes.values(), job_id),
            )

    def set_job_analysis(
        self, job_id: str, score: int, template_id: str, keywords: list[str]
    ) -> None:
        import json

        self.update_job(
            job_id,
            score=int(score),
            template_id=template_id or "",
            keywords=json.dumps(keywords, ensure_ascii=False),
        )

    @staticmethod
    def _job_filter(
        *,
        source: str = "",
        status: str = "",
        start: str = "",
        end: str = "",
    ) -> tuple[list[str], list[Any]]:
        """Bedingungen fuer die Auswahl in Einstellungen > Datenbank.

        ``start`` und ``end`` sind ISO-Daten und grenzen das Aufnahmedatum
        (``first_seen``) ein - also wann die Stelle eingelesen wurde, nicht
        wann sie erschienen ist. Leere Angaben filtern nicht.
        """
        conditions: list[str] = []
        values: list[Any] = []
        if source:
            conditions.append("source = ?")
            values.append(source)
        if status:
            conditions.append("status = ?")
            values.append(status)
        if start:
            conditions.append("substr(first_seen, 1, 10) >= ?")
            values.append(start[:10])
        if end:
            conditions.append("substr(first_seen, 1, 10) <= ?")
            values.append(end[:10])
        return conditions, values

    def count_jobs(
        self,
        *,
        source: str = "",
        status: str = "",
        start: str = "",
        end: str = "",
    ) -> int:
        """Wie viele Stellen ein Loeschfilter treffen wuerde."""
        conditions, values = self._job_filter(
            source=source, status=status, start=start, end=end
        )
        query = "SELECT COUNT(*) AS total FROM jobs"
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        with self._db() as db:
            row = db.execute(query, values).fetchone()
        return int((row["total"] if row else 0) or 0)

    def delete_jobs(
        self,
        *,
        source: str = "",
        status: str = "",
        start: str = "",
        end: str = "",
    ) -> int:
        """Stellen nach Filter endgueltig entfernen.

        Zugehoerige Bewerbungen samt Antworten und Terminen verschwinden mit:
        Eine Bewerbung ohne Stelle waere im Programm nicht mehr bedienbar.
        Das Protokoll (``events``) bleibt als Nachweis erhalten. Rueckgabe:
        Anzahl der geloeschten Stellen.
        """
        conditions, values = self._job_filter(
            source=source, status=status, start=start, end=end
        )
        where = (" WHERE " + " AND ".join(conditions)) if conditions else ""
        with self._db() as db:
            rows = db.execute(
                "SELECT id FROM jobs" + where, values
            ).fetchall()
            job_ids = [str(row["id"]) for row in rows]
            if not job_ids:
                return 0
            marks = ", ".join("?" for _ in job_ids)
            app_rows = db.execute(
                f"SELECT id FROM applications WHERE job_id IN ({marks})",
                job_ids,
            ).fetchall()
            app_ids = [int(row["id"]) for row in app_rows]
            if app_ids:
                app_marks = ", ".join("?" for _ in app_ids)
                db.execute(
                    f"DELETE FROM replies WHERE application_id IN ({app_marks})",
                    app_ids,
                )
                db.execute(
                    f"DELETE FROM appointments WHERE application_id IN ({app_marks})",
                    app_ids,
                )
                db.execute(
                    f"DELETE FROM applications WHERE id IN ({app_marks})", app_ids
                )
            db.execute(
                f"DELETE FROM appointments WHERE job_id IN ({marks})", job_ids
            )
            db.execute(f"DELETE FROM jobs WHERE id IN ({marks})", job_ids)
        return len(job_ids)

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self._db() as db:
            row = db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return dict(row) if row else None

    def jobs_with_address(
        self, company: str, street: str, zip_code: str, city: str
    ) -> list[dict[str, Any]]:
        """Alle Stellen mit gleicher Firma und gleicher Adresse.

        Auch abgelaufene Eintraege zaehlen: Die Adresse kann in alten und
        neuen Anzeigen derselben Firma denselben Fehler haben.
        """
        from . import addresses

        key = normalize(company)
        wanted = (street, zip_code, city)
        with self._db() as db:
            rows = self._rows(db.execute("SELECT * FROM jobs"))
        return [
            row
            for row in rows
            if normalize(str(row.get("company") or "")) == key
            and addresses.same_address(
                (
                    str(row.get("street") or ""),
                    str(row.get("zip") or ""),
                    str(row.get("city") or ""),
                ),
                wanted,
            )
        ]

    def list_jobs(
        self,
        status: str | None = None,
        search: str = "",
        limit: int = 500,
        first_seen_day: str | None = None,
    ) -> list[dict[str, Any]]:
        query = "SELECT * FROM jobs"
        # Abgelaufene Anzeigen stehen nicht mehr in der Liste - auch dann
        # nicht, wenn eine Bewerbung den Datensatz haelt.
        conditions: list[str] = ["expired_at = ''"]
        values: list[Any] = []
        if status:
            conditions.append("status = ?")
            values.append(status)
        if first_seen_day:
            # Nur die Stellen eines Tages in Ortszeit (Ansicht «Neu»).
            conditions.append("date(first_seen, 'localtime') = ?")
            values.append(str(first_seen_day)[:10])
        if search.strip():
            conditions.append(
                "(title LIKE ? OR company LIKE ? OR city LIKE ? "
                "OR street LIKE ? OR zip LIKE ? OR keywords LIKE ?)"
            )
            needle = f"%{search.strip()}%"
            values.extend([needle] * 6)
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY score DESC, published DESC, first_seen DESC LIMIT ?"
        values.append(limit)
        with self._db() as db:
            return self._rows(db.execute(query, values))

    def newest_job_day(self) -> str:
        """Heutiger Tag in Ortszeit - der Tag der Kachel «Neue Stellen».

        Die Kachel «Neu» und ihre Liste zeigen damit alle offenen Anzeigen,
        die am heutigen Tag neu dazugekommen sind - über mehrere Läufe hinweg.
        Die Ablage speichert den Zugang in UTC; für den Tag zählt die eigene
        Uhrzeit, deshalb rechnet die Abfrage mit «localtime» um.
        """
        return datetime.now().date().isoformat()

    def run_report(self) -> dict[str, Any]:
        """Bericht des letzten Suchlaufs; leer, wenn noch keiner lief."""
        import json

        raw = self.meta_get("letzter_lauf_bericht", "")
        if not raw:
            return {}
        try:
            value = json.loads(raw)
        except ValueError:
            return {}
        return value if isinstance(value, dict) else {}

    def newest_job_count(self, day: str = "") -> int:
        """Wie viele offene Stellen am Tag ``day`` neu dazugekommen sind.

        Gezählt wird alles, was an diesem Tag neu eingetragen wurde - egal ob
        «passend» oder «Nicht passend» und egal in welchem Lauf. Sobald eine
        dieser Stellen beworben, ignoriert oder archiviert wird, verlässt sie
        die Zahl; sie steht dann nur noch unter «Alle» und in ihrer eigenen
        Ansicht. Ohne Angabe gilt der heutige Tag in Ortszeit.
        """
        wanted = (day or "").strip()[:10] or datetime.now().date().isoformat()
        hidden = sorted(APPLIED_STATUSES | IGNORED_STATUSES | ARCHIVED_STATUSES)
        with self._db() as db:
            row = db.execute(
                "SELECT COUNT(*) AS anzahl FROM jobs "
                "WHERE date(first_seen, 'localtime') = ? AND expired_at = '' "
                "AND status NOT IN (%s)" % ", ".join("?" * len(hidden)),
                (wanted, *hidden),
            ).fetchone()
        return int((row["anzahl"] if row else 0) or 0)

    def job_counts(self) -> dict[str, int]:
        with self._db() as db:
            rows = self._rows(
                db.execute(
                    "SELECT status, COUNT(*) AS anzahl FROM jobs "
                    "WHERE expired_at = '' GROUP BY status"
                )
            )
        return {row["status"]: int(row["anzahl"]) for row in rows}

    # ------------------------------------------------------------------
    # Bewerbungen
    # ------------------------------------------------------------------
    def add_application(
        self,
        job_id: str,
        template_id: str,
        subject: str,
        body: str,
        draft_id: str = "",
        conversation_id: str = "",
        web_link: str = "",
        status: str = "entwurf",
        created_at: str = "",
        tracking: str = "",
        letter: str = "",
    ) -> int:
        with self._db() as db:
            cursor = db.execute(
                """
                INSERT INTO applications (
                    job_id, template_id, subject, body, letter, draft_id,
                    conversation_id, web_link, status, created_at, tracking
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job_id,
                    template_id,
                    subject,
                    body,
                    letter,
                    draft_id,
                    conversation_id,
                    web_link,
                    status,
                    created_at,
                    tracking,
                ),
            )
            return int(cursor.lastrowid or 0)

    def update_application(self, app_id: int, **fields: Any) -> None:
        changes = {
            key: value for key, value in fields.items() if key in APPLICATION_FIELDS
        }
        if not changes:
            return
        assignments = ", ".join(f"{key} = ?" for key in changes)
        with self._db() as db:
            db.execute(
                f"UPDATE applications SET {assignments} WHERE id = ?",
                (*changes.values(), app_id),
            )

    def get_application(self, app_id: int) -> dict[str, Any] | None:
        with self._db() as db:
            row = db.execute(
                """
                SELECT a.*, j.title, j.company, j.city, j.url, j.template_id AS job_template
                FROM applications a LEFT JOIN jobs j ON j.id = a.job_id
                WHERE a.id = ?
                """,
                (app_id,),
            ).fetchone()
        return dict(row) if row else None

    def delete_application(self, app_id: int) -> str:
        """Bewerbung samt Antworten und Terminen loeschen; liefert die Stellen-Kennung."""
        with self._db() as db:
            row = db.execute(
                "SELECT job_id FROM applications WHERE id = ?", (app_id,)
            ).fetchone()
            if row is None:
                return ""
            db.execute("DELETE FROM replies WHERE application_id = ?", (app_id,))
            db.execute(
                "DELETE FROM appointments WHERE application_id = ?", (app_id,)
            )
            db.execute("DELETE FROM applications WHERE id = ?", (app_id,))
        return str(row[0] or "")

    def application_by_tracking(self, tracking: str) -> dict[str, Any] | None:
        """Bewerbung anhand der in der Mail mitgereisten Kennung finden."""
        code = (tracking or "").strip()
        if not code:
            return None
        with self._db() as db:
            row = db.execute(
                """
                SELECT a.*, j.title, j.company, j.city, j.url
                FROM applications a LEFT JOIN jobs j ON j.id = a.job_id
                WHERE a.tracking = ? ORDER BY a.id DESC LIMIT 1
                """,
                (code,),
            ).fetchone()
        return dict(row) if row else None

    def job_ids_with_applications(self) -> set[str]:
        """Stellen, zu denen es schon eine Bewerbung gibt (Entwurf oder mehr)."""
        with self._db() as db:
            rows = self._rows(
                db.execute(
                    "SELECT DISTINCT job_id FROM applications WHERE job_id != ''"
                )
            )
        return {str(row["job_id"]) for row in rows}

    def application_by_job(self, job_id: str) -> dict[str, Any] | None:
        with self._db() as db:
            row = db.execute(
                "SELECT * FROM applications WHERE job_id = ? ORDER BY id DESC LIMIT 1",
                (job_id,),
            ).fetchone()
        return dict(row) if row else None

    def list_applications(
        self,
        status: str | None = None,
        limit: int = 500,
        *,
        statuses: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Bewerbungen auflisten - optional nach einem oder mehreren Stati."""
        query = """
            SELECT a.*, j.title, j.company, j.city, j.url
            FROM applications a LEFT JOIN jobs j ON j.id = a.job_id
        """
        values: list[Any] = []
        wanted = [item for item in (statuses or []) if item]
        if wanted:
            placeholders = ", ".join("?" for _ in wanted)
            query += f" WHERE a.status IN ({placeholders})"
            values.extend(wanted)
        elif status:
            query += " WHERE a.status = ?"
            values.append(status)
        query += " ORDER BY a.id DESC LIMIT ?"
        values.append(limit)
        with self._db() as db:
            return self._rows(db.execute(query, values))

    def application_counts(self, limit: int = 500) -> dict[str, int]:
        """Wie viele Bewerbungen je Status offen sind.

        Gezählt wird über dieselbe Liste, die die Bewerbungen-Ansicht zeigt
        (gleiche Grenze): so stimmen Kachel und angezeigte Zeilen überein.
        """
        counts: dict[str, int] = {}
        for application in self.list_applications(limit=limit):
            key = str(application.get("status") or "")
            counts[key] = counts.get(key, 0) + 1
        return counts

    def active_applications(self) -> list[dict[str, Any]]:
        with self._db() as db:
            return self._rows(
                db.execute(
                    """
                    SELECT a.*, j.title, j.company, j.city, j.url
                    FROM applications a LEFT JOIN jobs j ON j.id = a.job_id
                    WHERE a.status IN ('gesendet', 'nachgefasst', 'einladung', 'info')
                    ORDER BY a.sent_at DESC
                    """
                )
            )

    def due_follow_ups(self, days: int = 14, reference: date | None = None) -> list[dict[str, Any]]:
        """Bewerbungen, deren Nachfrist abgelaufen ist.

        Ohne Antwort zählt der Versandtag. Bei einer Antwort, die weder Zusage,
        Einladung noch Absage ist, beginnt die Frist mit dem Eingang der Antwort
        neu - dort will der Absender oft nur Geduld, bis geprüft wurde.
        """
        reference = reference or date.today()
        limit = reference - timedelta(days=max(1, int(days)))
        result = []
        for application in self.list_applications():
            if application.get("follow_up_at"):
                continue
            status = str(application.get("status") or "")
            if status == "gesendet":
                if application.get("last_reply_at"):
                    continue
                base = parse_date(application.get("sent_at"))
            elif status == "info":
                base = parse_date(application.get("last_reply_at"))
            else:
                continue
            if base is not None and base <= limit:
                result.append(application)
        return result

    # ------------------------------------------------------------------
    # Antworten
    # ------------------------------------------------------------------
    def add_reply(
        self,
        application_id: int,
        message_id: str,
        received_at: str,
        sender: str,
        subject: str,
        kind: str,
        snippet: str,
        body: str = "",
    ) -> bool:
        with self._db() as db:
            cursor = db.execute(
                """
                INSERT OR IGNORE INTO replies (
                    application_id, message_id, received_at, sender, subject, kind,
                    snippet, body
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    application_id,
                    message_id,
                    received_at,
                    sender,
                    subject,
                    kind,
                    snippet,
                    body,
                ),
            )
            return cursor.rowcount > 0

    def has_reply(self, message_id: str) -> bool:
        """Ist diese Nachricht schon als Antwort abgelegt?"""
        with self._db() as db:
            row = db.execute(
                "SELECT 1 FROM replies WHERE message_id = ?", (message_id,)
            ).fetchone()
        return row is not None

    def unseen_by_application(self) -> dict[int, int]:
        """Anzahl noch nicht angesehener Antworten je Bewerbung."""
        with self._db() as db:
            rows = db.execute(
                "SELECT application_id, COUNT(*) AS number FROM replies "
                "WHERE seen = 0 GROUP BY application_id"
            ).fetchall()
        return {int(row["application_id"]): int(row["number"]) for row in rows}

    def unclassified_by_application(self) -> dict[int, int]:
        """Ungelesene Antworten ohne Zuordnung - nur die brauchen ein Blinken."""
        with self._db() as db:
            rows = db.execute(
                "SELECT application_id, COUNT(*) AS number FROM replies "
                "WHERE seen = 0 AND kind NOT IN ('zusage', 'einladung', 'absage') "
                "GROUP BY application_id"
            ).fetchall()
        return {int(row["application_id"]): int(row["number"]) for row in rows}

    def set_reply_kind(self, application_id: int, kind: str) -> bool:
        """Die neueste Antwort einer Bewerbung nachtraeglich einordnen."""
        with self._db() as db:
            cursor = db.execute(
                "UPDATE replies SET kind = ? WHERE id = ("
                "SELECT MAX(id) FROM replies WHERE application_id = ?)",
                (kind, application_id),
            )
            return cursor.rowcount > 0

    def unseen_total(self) -> int:
        """Alle noch nicht geöffneten Antworten - gelesene zählen nicht mit."""
        with self._db() as db:
            row = db.execute(
                "SELECT COUNT(*) AS number FROM replies WHERE seen = 0"
            ).fetchone()
        return int(row["number"]) if row is not None else 0

    def reply_counts(self) -> dict[int, int]:
        """Anzahl Antworten je Bewerbung (gesehen und ungelesen)."""
        with self._db() as db:
            rows = db.execute(
                "SELECT application_id, COUNT(*) AS number FROM replies "
                "GROUP BY application_id"
            ).fetchall()
        return {int(row["application_id"]): int(row["number"]) for row in rows}

    def mark_replies_seen(self, application_id: int) -> int:
        """Antworten einer Bewerbung als gelesen markieren."""
        with self._db() as db:
            cursor = db.execute(
                "UPDATE replies SET seen = 1 WHERE application_id = ? AND seen = 0",
                (application_id,),
            )
            return cursor.rowcount

    def replies_for(self, application_id: int) -> list[dict[str, Any]]:
        with self._db() as db:
            return self._rows(
                db.execute(
                    "SELECT * FROM replies WHERE application_id = ? ORDER BY id",
                    (application_id,),
                )
            )

    # ------------------------------------------------------------------
    # Termine und nächste Schritte
    # ------------------------------------------------------------------
    def add_appointment(
        self,
        application_id: int,
        job_id: str = "",
        *,
        start_at: str = "",
        location: str = "",
        contact: str = "",
        documents: str = "[]",
        deadline: str = "",
        source: str = "",
        note: str = "",
        confirmed: int = 0,
        created_at: str = "",
    ) -> int:
        """Einen Terminvorschlag ablegen; bestätigt wird er im Fenster."""
        with self._db() as db:
            cursor = db.execute(
                """
                INSERT INTO appointments (
                    application_id, job_id, start_at, location, contact,
                    documents, deadline, source, note, confirmed, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(application_id),
                    job_id,
                    start_at,
                    location,
                    contact,
                    documents,
                    deadline,
                    source,
                    note,
                    int(confirmed),
                    created_at or now_iso(),
                ),
            )
            return int(cursor.lastrowid or 0)

    def appointments_for(
        self, application_id: int, limit: int = 20
    ) -> list[dict[str, Any]]:
        with self._db() as db:
            return self._rows(
                db.execute(
                    "SELECT * FROM appointments WHERE application_id = ? "
                    "ORDER BY start_at, id LIMIT ?",
                    (int(application_id), max(1, int(limit))),
                )
            )

    def get_appointment(self, appointment_id: int) -> dict[str, Any] | None:
        with self._db() as db:
            row = db.execute(
                "SELECT * FROM appointments WHERE id = ?", (int(appointment_id),)
            ).fetchone()
        return dict(row) if row else None

    def update_appointment(self, appointment_id: int, **fields: Any) -> None:
        changes = {
            key: value
            for key, value in fields.items()
            if key in APPOINTMENT_FIELDS
        }
        if not changes:
            return
        assignments = ", ".join(f"{key} = ?" for key in changes)
        with self._db() as db:
            db.execute(
                f"UPDATE appointments SET {assignments} WHERE id = ?",
                (*changes.values(), int(appointment_id)),
            )

    def delete_appointment(self, appointment_id: int) -> None:
        with self._db() as db:
            db.execute("DELETE FROM appointments WHERE id = ?", (int(appointment_id),))

    def upcoming_appointments(
        self, limit: int = 5, reference: str = ""
    ) -> list[dict[str, Any]]:
        """Bestätigte, noch offene Termine - der nächste zuerst."""
        start = reference or date.today().isoformat()
        with self._db() as db:
            return self._rows(
                db.execute(
                    """
                    SELECT ap.*, j.title, j.company, j.city
                    FROM appointments ap
                    LEFT JOIN applications a ON a.id = ap.application_id
                    LEFT JOIN jobs j ON j.id = ap.job_id
                    WHERE ap.done = 0 AND ap.confirmed = 1
                      AND ap.start_at <> '' AND ap.start_at >= ?
                    ORDER BY ap.start_at LIMIT ?
                    """,
                    (start, max(1, int(limit))),
                )
            )

    # ------------------------------------------------------------------
    # Protokoll und Zustand
    # ------------------------------------------------------------------
    def log(self, kind: str, message: str, at: str = "") -> None:
        """Einen Protokolleintrag schreiben; ohne Angabe mit dem jetzigen Zeitpunkt."""
        with self._db() as db:
            db.execute(
                "INSERT INTO events (at, kind, message) VALUES (?, ?, ?)",
                (at or now_iso(), kind, message),
            )

    def events(self, limit: int = 200) -> list[dict[str, Any]]:
        with self._db() as db:
            return self._rows(
                db.execute("SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,))
            )

    def meta_get(self, key: str, default: str = "") -> str:
        with self._db() as db:
            row = db.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return str(row["value"]) if row else default

    def meta_set(self, key: str, value: str) -> None:
        with self._db() as db:
            db.execute(
                """
                INSERT INTO meta (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, value),
            )
