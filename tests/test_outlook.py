from __future__ import annotations

import time
import urllib.error
import urllib.parse

import pytest

from autoapplication.core.outlook import (
    GraphAuth,
    OutlookClient,
    OutlookConnectionError,
    OutlookError,
    Tokens,
)


class FakeRequest:
    """Ersetzt den HTTP-Aufruf und merkt sich alle Aufrufe."""

    def __init__(self, responses: list[tuple[int, dict]]) -> None:
        self.responses = list(responses)
        self.calls: list[dict] = []

    def __call__(self, method, url, data=None, headers=None, timeout=30.0):
        self.calls.append(
            {"method": method, "url": url, "data": data, "headers": headers or {}}
        )
        return self.responses.pop(0)


class FlakyRequest(FakeRequest):
    """Scheitert zuerst an einer Liste von Verbindungsfehlern."""

    def __init__(
        self, responses: list[tuple[int, dict]], failures: list[Exception]
    ) -> None:
        super().__init__(responses)
        self.failures = list(failures)

    def __call__(self, method, url, data=None, headers=None, timeout=30.0):
        if self.failures:
            raise self.failures.pop(0)
        return super().__call__(method, url, data=data, headers=headers, timeout=timeout)


def _auth_with_token() -> GraphAuth:
    auth = GraphAuth("client-id", token_file=None)
    auth.tokens = Tokens(access_token="token", expires_at=time.time() + 3600)
    return auth


def test_device_flow_then_token(tmp_path) -> None:
    request = FakeRequest(
        [
            (
                200,
                {
                    "device_code": "dev",
                    "user_code": "ABCD-EFGH",
                    "verification_uri": "https://microsoft.com/devicelogin",
                    "interval": 5,
                    "expires_in": 900,
                },
            ),
            (400, {"error": "authorization_pending"}),
            (200, {"access_token": "a1", "refresh_token": "r1", "expires_in": 3600}),
        ]
    )
    token_file = tmp_path / "outlook_token.json"
    auth = GraphAuth("client-id", token_file=token_file, request=request)
    assert auth.connected() is False

    login = auth.start_device_flow()
    assert login.user_code == "ABCD-EFGH"
    assert auth.poll_device_flow(login) is False
    assert auth.poll_device_flow(login) is True
    assert auth.connected() is True
    assert auth.token() == "a1"
    assert token_file.exists()
    assert "refresh_token" in token_file.read_text(encoding="utf-8")


def test_device_flow_expired() -> None:
    request = FakeRequest(
        [
            (
                200,
                {
                    "device_code": "dev",
                    "user_code": "CODE",
                    "verification_uri": "https://example",
                    "interval": 5,
                },
            ),
            (400, {"error": "expired_token"}),
        ]
    )
    auth = GraphAuth("client-id", request=request)
    login = auth.start_device_flow()
    with pytest.raises(OutlookError):
        auth.poll_device_flow(login)


def test_token_is_refreshed() -> None:
    request = FakeRequest(
        [(200, {"access_token": "neu", "refresh_token": "r2", "expires_in": 3600})]
    )
    auth = GraphAuth("client-id", request=request)
    auth.tokens = Tokens(access_token="alt", refresh_token="r1", expires_at=0)
    assert auth.token() == "neu"
    call = request.calls[0]
    assert "grant_type=refresh_token" in call["data"].decode()
    assert auth.tokens.refresh_token == "r2"


def test_missing_client_id() -> None:
    auth = GraphAuth("", request=FakeRequest([]))
    with pytest.raises(OutlookError):
        auth.start_device_flow()


def test_create_draft_with_attachment(tmp_path) -> None:
    attachment = tmp_path / "lebenslauf.pdf"
    attachment.write_bytes(b"%PDF-1.4 Test")
    request = FakeRequest(
        [
            (201, {"id": "m1", "conversationId": "c1", "webLink": "https://outlook/x"}),
            (201, {"id": "att1"}),
        ]
    )
    client = OutlookClient(_auth_with_token(), request=request)
    draft = client.create_draft(
        "Bewerbung als Speditionskaufmann",
        "Sehr geehrte Damen und Herren",
        "hr@muster.ch",
        [attachment],
    )
    assert draft["id"] == "m1"
    first = request.calls[0]
    assert first["url"].endswith("/me/messages")
    assert b'"address": "hr@muster.ch"' in first["data"]
    second = request.calls[1]
    assert second["url"].endswith("/me/messages/m1/attachments")
    assert b"lebenslauf.pdf" in second["data"]
    assert b"contentBytes" in second["data"]


def test_create_draft_without_recipient() -> None:
    request = FakeRequest([(201, {"id": "m1"})])
    client = OutlookClient(_auth_with_token(), request=request)
    client.create_draft("Betreff", "Text")
    assert b"toRecipients" not in request.calls[0]["data"]


def test_sent_recent_reads_last_hundred() -> None:
    request = FakeRequest([(200, {"value": [{"id": "s1"}]})])
    client = OutlookClient(_auth_with_token(), request=request)
    assert client.sent_recent(100)[0]["id"] == "s1"
    url = urllib.parse.unquote_plus(request.calls[0]["url"])
    assert "/me/mailFolders/sentitems/messages" in url
    assert "$top=100" in url
    assert "sentDateTime desc" in url


def test_inbox_since() -> None:
    request = FakeRequest([(200, {"value": [{"id": "i1", "subject": "Absage"}]})])
    client = OutlookClient(_auth_with_token(), request=request)
    messages = client.inbox_since("2026-11-01T00:00:00Z")
    assert messages[0]["id"] == "i1"
    url = urllib.parse.unquote_plus(request.calls[0]["url"])
    assert "receivedDateTime ge 2026-11-01T00:00:00Z" in url
    assert request.calls[0]["headers"]["Authorization"] == "Bearer token"


def test_draft_exists_reads_the_message_and_handles_404() -> None:
    request = FakeRequest(
        [
            (200, {"id": "m1"}),
            (404, {"error": {"code": "ErrorItemNotFound"}}),
        ]
    )
    client = OutlookClient(_auth_with_token(), request=request)

    assert client.draft_exists("m1") is True
    assert client.draft_exists("weg") is False
    # Der Ordnerpfad zählt: eine gesendete oder gelöschte Mail ist kein Entwurf.
    assert "/me/mailFolders/drafts/messages/m1" in urllib.parse.unquote_plus(
        request.calls[0]["url"]
    )


def test_graph_requests_use_a_timeout(monkeypatch) -> None:
    """Ein hängender Verbindungsaufbau darf den Abruf nicht blockieren."""
    from autoapplication.core import outlook as module

    seen: dict[str, object] = {}

    def fake_urlopen(request, timeout=None):
        seen["timeout"] = timeout
        raise module.urllib.error.URLError("timed out")

    monkeypatch.setattr(module.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(OutlookConnectionError):
        module._request("GET", "https://graph.example")
    assert seen["timeout"] == 30.0


def test_sent_recent_retries_once_after_a_connection_error() -> None:
    request = FlakyRequest(
        [(200, {"value": [{"id": "1"}]})],
        [OutlookConnectionError("Keine Verbindung zu Microsoft: timed out")],
    )
    slept: list[float] = []
    client = OutlookClient(_auth_with_token(), request=request, sleep=slept.append)
    messages = client.sent_recent(10)
    assert messages == [{"id": "1"}]
    assert len(request.calls) == 1
    assert slept == [10.0]


def test_inbox_since_retries_after_a_dropped_connection() -> None:
    request = FlakyRequest(
        [(200, {"value": [{"id": "2"}]})],
        [urllib.error.URLError("EOF occurred in violation of protocol")],
    )
    slept: list[float] = []
    client = OutlookClient(_auth_with_token(), request=request, sleep=slept.append)
    assert client.inbox_since("2026-11-01T00:00:00+00:00") == [{"id": "2"}]
    assert slept == [10.0]


def test_rejected_login_is_not_retried() -> None:
    request = FakeRequest([(401, {"error": {"message": "InvalidAuthenticationToken"}})])
    slept: list[float] = []
    client = OutlookClient(_auth_with_token(), request=request, sleep=slept.append)
    with pytest.raises(OutlookError) as error:
        client.sent_recent(10)
    assert "InvalidAuthenticationToken" in str(error.value)
    # Kein Verbindungsfehler: genau ein Versuch, keine Pause.
    assert len(request.calls) == 1
    assert slept == []


def test_graph_error_becomes_outlook_error() -> None:
    request = FakeRequest(
        [(401, {"error": {"code": "InvalidAuthenticationToken", "message": "Token abgelaufen"}})]
    )
    client = OutlookClient(_auth_with_token(), request=request)
    with pytest.raises(OutlookError) as error:
        client.inbox_since("2026-11-01T00:00:00Z")
    assert "Token abgelaufen" in str(error.value)
