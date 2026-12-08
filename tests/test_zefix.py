from __future__ import annotations

from autoapplication.core.zefix import (
    address_of,
    choose_match,
    lookup,
    normalise_uid,
)


class StubClient:
    def __init__(self, results=None, detail=None) -> None:
        self.results = results or []
        self.detail = detail or {}
        self.searched: list[str] = []

    def search(self, name: str, **_kwargs: object) -> list[dict[str, object]]:
        self.searched.append(name)
        return self.results

    def company(self, uid: str) -> dict[str, object] | None:
        return self.detail


def test_uid_is_normalised() -> None:
    assert normalise_uid("CHE-123.456.789") == "CHE123456789"
    assert normalise_uid(" che 444 420 929 ") == "CHE444420929"


def test_match_requires_the_name() -> None:
    results = [
        {"name": "Muster AG", "legalSeat": "Wil", "status": "ACTIVE"},
        {"name": "Musterbau GmbH", "legalSeat": "Uzwil", "status": "ACTIVE"},
    ]
    match = choose_match(results, "Muster AG", "Wil")
    assert match is not None
    assert match["name"] == "Muster AG"
    assert choose_match(results, "Andere Firma AG") is None


def test_lookup_returns_name_uid_and_address() -> None:
    client = StubClient(
        results=[
            {"name": "Muster AG", "uid": "CHE-123.456.789", "legalSeat": "Wil", "status": "ACTIVE"}
        ],
        detail={
            "name": "Muster AG",
            "status": "ACTIVE",
            "address": {
                "street": "Hauptstrasse",
                "houseNumber": "1",
                "swissZipCode": "9500",
                "city": "Wil",
            },
        },
    )
    data = lookup("Muster AG", "Wil", client=client)
    assert data is not None
    assert data["company"] == "Muster AG"
    assert data["uid"] == "CHE123456789"
    assert data["street"] == "Hauptstrasse 1"
    assert data["zip"] == "9500"
    assert data["city"] == "Wil"


def test_deleted_company_is_not_used() -> None:
    client = StubClient(
        results=[{"name": "Muster AG", "uid": "CHE-1", "status": "DELETED"}]
    )
    assert lookup("Muster AG", client=client) is None


def test_without_client_nothing_happens() -> None:
    assert lookup("Muster AG", client=None) is None


def test_address_is_empty_without_details() -> None:
    assert address_of({}) == ("", "", "")
