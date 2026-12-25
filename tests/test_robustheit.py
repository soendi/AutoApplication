"""Fehler, die Daten, Zugangsdaten oder Anhaenge kosteten."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import sqlite3
import ssl
import threading
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

import pytest

from autoapplication.core import imap_mail, outlook, updater
from autoapplication.core.config import Settings
from autoapplication.core.imap_mail import GmailImapClient
from autoapplication.core.models import Job
from autoapplication.core.pipeline import local_day
from autoapplication.core.store import Store
from autoapplication.core.text import decode_page
from test_imap import FakeImap, FakeSmtp, _client
from test_outlook import FakeRequest, _auth_with_token
from test_pipeline import FakeOutlook, _pipeline

CODE = "AA-7K4P-Q9XM-3TRZ"
OLD = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat(timespec="seconds")


def _job(number: int = 1, **values) -> Job:
    fields = {
        "id": f"ostjob:{number}",
        "source": "ostjob",
        "source_id": str(number),
        "title": "Sachbearbeiter Spedition",
        "company": "Muster Logistik AG",
        "street": "Weg 1",
        "zip": "9436",
        "city": "Balgach",
    }
    return Job(**{**fields, **values})


def _applied(store: Store, job: Job, **values) -> int:
    store.upsert_job(job, now=OLD)
    fields = {"status": "gesendet", "created_at": OLD, **values}
    return store.add_application(job.id, "spedition", "Betreff", "Text", **fields)


# ----------------------------------------------------------------------
# Verbindung zu Gmail
# ----------------------------------------------------------------------
def test_gmail_connections_check_the_certificate(monkeypatch) -> None:
    seen = {}
    monkeypatch.setattr(
        imap_mail.imaplib, "IMAP4_SSL", lambda *args, **kwargs: seen.update(kwargs)
    )
    GmailImapClient("ich@example.com", "geheim")._imap_factory()
    smtp = FakeSmtp()
    _client(FakeImap(), smtp=smtp).test_connection()
    for context in (seen["ssl_context"], smtp.context):
        assert context.verify_mode == ssl.CERT_REQUIRED
        assert context.check_hostname is True


def _sent_connection(plain: bytes, encoding: str, html: bytes):
    """Gesendete Mail ohne eigene Kopfzeilen, wie Gmail sie neu schreibt."""

    class Connection(FakeImap):
        def fetch(self, number, parts):
            self.fetched.append(str(parts))
            if "BODYSTRUCTURE" in parts:
                line = (
                    '1 (BODYSTRUCTURE (("TEXT" "PLAIN" ("CHARSET" "UTF-8") NIL NIL '
                    f'"{encoding}" 5 1 NIL NIL NIL)("TEXT" "HTML" ("CHARSET" '
                    f'"UTF-8") NIL NIL "{encoding}" 5 1 NIL NIL NIL) "ALTERNATIVE"))'
                )
                return "OK", [line.encode()]
            if "HEADER" in parts:
                return "OK", [(b"1", self.sent[0]), b")"]
            return "OK", [(b"1", html if "[2]" in parts else plain), b")"]

    head = b"Subject: Bewerbung\r\nMessage-ID: <x@mail.gmail.com>\r\n\r\n"
    return Connection(sent=[head])


@pytest.mark.parametrize("encoding", ["BASE64", "QUOTED-PRINTABLE"])
def test_sent_mail_is_found_by_the_code_in_encoded_html(encoding) -> None:
    text, html = "Grüsse", f"<p>Grüsse</p><div>AutoApplication-Referenz {CODE}</div>"
    if encoding == "BASE64":
        plain_raw = base64.encodebytes(text.encode())
        html_raw = base64.encodebytes(html.encode())
    else:
        plain_raw = b"Gr=C3=BCsse"
        html_raw = html.encode().replace(b"\xc3\xbc", b"=C3=BC").replace(
            b"Q9XM", b"Q9=\r\nXM"
        )
    fake = _sent_connection(plain_raw, encoding, html_raw)
    client = _client(fake)

    entry = client.sent_recent()[0]
    assert entry["tracking"] == CODE
    assert entry["text"] == "Grüsse"

    # Der naechste Abruf liest nur noch die Kopfzeilen.
    fake.fetched.clear()
    assert client.sent_recent()[0]["tracking"] == CODE
    assert fake.fetched == ["(BODY.PEEK[HEADER])"]


def test_known_inbox_mail_is_not_downloaded_again() -> None:
    message = EmailMessage()
    message["From"] = "hr@firma.example"
    message["Subject"] = "Antwort"
    message["Message-ID"] = "<a@firma.example>"
    message.set_content("Guten Tag")
    fake = FakeImap(inbox=[message.as_bytes()])
    client = _client(fake)
    first = client.inbox_since(OLD)
    fake.fetched.clear()
    assert client.inbox_since(OLD) == first
    assert "(BODY.PEEK[])" not in fake.fetched


def test_edited_gmail_draft_is_found_by_its_code() -> None:
    class Drafts(FakeImap):
        def search(self, charset, *criteria):
            return "OK", [b"1"] if criteria == ("ALL",) else [b""]

        def fetch(self, number, parts):
            if "HEADER" in parts:
                return "OK", [(b"1", b"Subject: Bewerbung\r\n\r\n")]
            if "BODYSTRUCTURE" in parts:
                return "OK", [
                    b'1 (BODYSTRUCTURE ("TEXT" "HTML" NIL NIL NIL "7BIT" 5 1))'
                ]
            return "OK", [(b"1", f"<p>Text</p><!-- {CODE} -->".encode())]

    client = _client(Drafts())
    assert client.draft_exists("alt") is False
    assert client.draft_has_tracking(CODE) is True
    assert client.draft_has_tracking("AA-2222-3333-4444") is False


# ----------------------------------------------------------------------
# Anhaenge
# ----------------------------------------------------------------------
def test_large_outlook_attachment_is_uploaded_in_pieces(tmp_path) -> None:
    raw = bytes(range(256)) * 4 * 1024 * 7  # 7 MB
    path = tmp_path / "Zeugnisse.pdf"
    path.write_bytes(raw)
    request = FakeRequest(
        [
            (201, {"id": "m1"}),
            (201, {"uploadUrl": "https://outlook.office.com/upload?x=1"}),
            (200, {}),
            (200, {}),
            (201, {}),
        ]
    )
    client = outlook.OutlookClient(_auth_with_token(), request=request)
    result = client.create_draft("B", "T", "a@b.ch", [path])

    assert result["skipped"] == []
    session = request.calls[1]
    assert session["url"].endswith("/me/messages/m1/attachments/createUploadSession")
    assert json.loads(session["data"])["AttachmentItem"]["size"] == len(raw)
    puts = request.calls[2:]
    assert b"".join(call["data"] for call in puts) == raw
    assert puts[0]["headers"]["Content-Range"].startswith("bytes 0-")
    assert puts[-1]["headers"]["Content-Range"].endswith(f"-{len(raw) - 1}/{len(raw)}")
    # Die Upload-Adresse ist schon freigegeben; das Token gehoert nicht dorthin.
    assert all("Authorization" not in call["headers"] for call in puts)


def test_failed_outlook_attachment_is_reported(tmp_path) -> None:
    path = tmp_path / "Lebenslauf.pdf"
    path.write_bytes(b"x")
    request = FakeRequest([(201, {"id": "m1"}), (500, {})])
    client = outlook.OutlookClient(_auth_with_token(), request=request)
    assert client.create_draft("B", "T", "a@b.ch", [path])["skipped"] == [path.name]


def test_too_large_gmail_attachment_is_reported(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(imap_mail, "MAX_ATTACHMENT", 10)
    small, large = tmp_path / "a.pdf", tmp_path / "b.pdf"
    small.write_bytes(b"x" * 6)
    large.write_bytes(b"x" * 6)
    result = _client(FakeImap()).create_draft("B", "T", "a@b.ch", [small, large])
    assert result["skipped"] == ["b.pdf"]


def test_missing_file_and_changed_recipient_are_kept(tmp_path) -> None:
    pipeline, store = _pipeline(tmp_path)[:2]
    store.upsert_job(_job(contact_email="alt@firma.ch"), now=OLD)
    pipeline.create_draft(
        "ostjob:1", email="neu@firma.ch", files=[str(tmp_path / "weg.pdf")]
    )
    assert pipeline.missing_attachments == ["weg.pdf"]
    assert any("weg.pdf" in event["message"] for event in store.events())
    assert store.get_job("ostjob:1")["contact_email"] == "neu@firma.ch"


# ----------------------------------------------------------------------
# Versand und Antworten
# ----------------------------------------------------------------------
def test_mail_sent_between_both_checks_keeps_the_application(tmp_path) -> None:
    class Racing(FakeOutlook):
        reads = 0

        def sent_recent(self, limit: int = 100):
            self.reads += 1
            if self.reads == 1:
                return []
            return [{"tracking": CODE, "sentDateTime": OLD}]

    pipeline, store = _pipeline(tmp_path)[:2]
    pipeline._outlook = Racing()
    app_id = _applied(store, _job(), status="entwurf", tracking=CODE, draft_id="weg")
    assert pipeline.check_drafts() == 1
    assert store.get_application(app_id)["status"] == "gesendet"


def test_known_reply_is_not_classified_again(tmp_path) -> None:
    pipeline, store = _pipeline(tmp_path)[:2]
    _applied(store, _job(), tracking=CODE)
    mail = FakeOutlook()
    mail.messages = [
        {
            "id": "r1",
            "receivedDateTime": OLD,
            "subject": "Re: Bewerbung",
            "tracking": CODE,
            "from": {"emailAddress": {"address": "hr@firma.ch"}},
            "body": {"contentType": "Text", "content": "Danke"},
        }
    ]
    pipeline._outlook = mail
    calls = []
    pipeline._ai.classify = lambda *args: calls.append(args) or "info"
    assert len(pipeline.check_replies()) == 1
    assert pipeline.check_replies() == []
    assert len(calls) == 1


def test_the_stronger_feature_decides_the_match(tmp_path) -> None:
    pipeline, store = _pipeline(tmp_path)[:2]
    right = _applied(store, _job(1, company="Beta AG"), conversation_id="k1")
    _applied(store, _job(2, company="Muster Logistik AG"), conversation_id="k2")
    message = {"conversationId": "k1", "subject": "Muster Logistik AG und Beta AG"}
    for rows in (store.active_applications(), store.active_applications()[::-1]):
        application, via = pipeline._match_reply(message, rows)
        assert (application["id"], via) == (right, "Unterhaltung")


# ----------------------------------------------------------------------
# Ablage und Einstellungen
# ----------------------------------------------------------------------
@pytest.mark.parametrize("column", ["expired_at", "street"])
def test_old_database_without_a_column_opens(tmp_path, column) -> None:
    path = tmp_path / "daten.db"
    Store(path).upsert_job(_job(), now=OLD)
    with sqlite3.connect(path) as db:
        db.execute("DROP INDEX idx_jobs_expired")
        db.execute(f"ALTER TABLE jobs DROP COLUMN {column}")
    db.close()
    assert Store(path).get_job("ostjob:1")[column] == ""


def test_deleted_application_takes_its_appointment_along(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    app_id = _applied(store, _job())
    store.add_appointment(app_id, "ostjob:1", start_at="2090-01-01T10:00", confirmed=1)
    assert len(store.upcoming_appointments()) == 1
    store.delete_application(app_id)
    assert store.upcoming_appointments() == []


def test_unconfirmed_appointment_is_not_shown_as_next(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    app_id = _applied(store, _job())
    store.add_appointment(app_id, "ostjob:1", start_at="2090-01-01T10:00")
    assert store.upcoming_appointments() == []


def _contact(store: Store) -> tuple[str, str, str]:
    row = store.get_job("ostjob:1")
    return row["contact_street"], row["contact_zip"], row["contact_city"]


def test_search_run_keeps_a_separate_contact_address(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    store.upsert_job(_job(), now=OLD)
    own = ("Postfach 5", "9000", "St. Gallen")
    store.update_job(
        "ostjob:1", contact_street=own[0], contact_zip=own[1], contact_city=own[2]
    )
    store.upsert_job(_job(), now=OLD)
    assert _contact(store) == own


def test_contact_follows_the_work_address(tmp_path) -> None:
    store = Store(tmp_path / "daten.db")
    store.upsert_job(_job(), now=OLD)
    # Ohne Strasse geliefert: die gefundene bleibt.
    store.upsert_job(_job(street="", zip=""), now=OLD)
    assert _contact(store) == ("Weg 1", "9436", "Balgach")
    # Umgezogen: die alte Strasse gehoert nicht zum neuen Ort.
    store.upsert_job(_job(street="", zip="9000", city="St. Gallen"), now=OLD)
    row = store.get_job("ostjob:1")
    assert _contact(store) == (row["street"], row["zip"], row["city"])
    assert _contact(store) == ("", "9000", "St. Gallen")


def test_broken_settings_are_kept_as_a_copy(tmp_path) -> None:
    path = tmp_path / "einstellungen.json"
    path.write_text('{"profile": {"vorname": "Erika', encoding="utf-8")
    Settings(path).load().save()
    copies = list(tmp_path.glob("einstellungen.defekt-*.json"))
    assert len(copies) == 1
    assert "Erika" in copies[0].read_text(encoding="utf-8")


def test_local_day_is_not_the_utc_day() -> None:
    midnight = datetime.now().astimezone().replace(hour=0, minute=30)
    assert local_day(midnight.astimezone(timezone.utc).isoformat()) == (
        midnight.date().isoformat()
    )
    assert local_day("") == ""


def test_letters_without_a_werdegang_have_no_gaps(tmp_path) -> None:
    from autoapplication.core.templates import load_defaults, render_mail

    profile = Settings(tmp_path / "e.json").profile()
    for template in load_defaults():
        _subject, body = render_mail(template, profile, _job())
        for gap in ("arbeite ich als", "Stationen:", "bringe Jahre", " .", "\n\n\n"):
            assert gap not in body, (template.id, gap)


# ----------------------------------------------------------------------
# Netz
# ----------------------------------------------------------------------
def test_pages_without_utf8_keep_their_umlauts() -> None:
    assert decode_page("Zürich".encode("latin-1")) == "Zürich"
    assert decode_page("Zürich".encode("latin-1"), "iso-8859-1") == "Zürich"
    page = '<meta charset="iso-8859-1">Zürich'
    assert decode_page(page.encode("latin-1")) == page
    # An der Groessengrenze mitten im Umlaut abgeschnitten.
    assert decode_page("Zürich ü".encode()[:-1]) == "Zürich "


class _Download(io.BytesIO):
    def __init__(self, data: bytes, length: int) -> None:
        super().__init__(data)
        self.headers = {"Content-Length": str(length)}


@pytest.mark.parametrize(
    ("length", "digest", "ok"),
    [
        (4, "", True),
        (4, "sha256:" + hashlib.sha256(b"Test").hexdigest(), True),
        (9, "", False),
        (4, "sha256:" + "0" * 64, False),
    ],
)
def test_update_is_checked_before_use(tmp_path, monkeypatch, length, digest, ok) -> None:
    monkeypatch.setattr(
        updater.urllib.request,
        "urlopen",
        lambda *args, **kwargs: _Download(b"Test", length),
    )
    target = tmp_path / "Setup.exe"
    if ok:
        assert updater.download("https://x", target, digest=digest) == target
        assert target.read_bytes() == b"Test"
    else:
        with pytest.raises(OSError, match="nicht vollständig"):
            updater.download("https://x", target, digest=digest)
    assert [item.name for item in tmp_path.glob("Setup*")] == (["Setup.exe"] if ok else [])


# ----------------------------------------------------------------------
# Fenster
# ----------------------------------------------------------------------
def test_notice_from_a_worker_arrives_in_the_main_thread(tmp_path, monkeypatch) -> None:
    from PySide6.QtCore import QThread
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from autoapplication.ui.main_window import MainWindow
    from autoapplication.ui.workers import Task

    app = QApplication.instance() or QApplication([])
    seen: list[tuple[str, bool]] = []
    monkeypatch.setattr(
        MainWindow,
        "_show_notice",
        lambda self, title, _text: seen.append(
            (title, QThread.currentThread() is app.thread())
        ),
    )
    monkeypatch.setattr(MainWindow, "_probe_ocr", lambda self: None)
    settings = Settings(tmp_path / "e.json")
    window = MainWindow(settings=settings, store=Store(tmp_path / "d.db"))
    try:
        worker: list[int] = []
        task = Task(
            lambda: (worker.append(threading.get_ident()), window.notify("Hallo", "x"))
        )
        task.start()
        assert task.wait(3000)
        QTest.qWait(50)
        assert worker != [threading.get_ident()]
        assert seen == [("Hallo", True)]

        # Zwei Suchen zugleich teilen sich Abbruch und Statusmeldung.
        started: list[int] = []
        monkeypatch.setattr(window.pipeline, "run_daily", lambda: started.append(1))
        window._search_running = True
        window.run_daily()
        assert window._daily_running is False and started == []
    finally:
        window._search_running = False
        window.close()
        window.deleteLater()
