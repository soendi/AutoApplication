from __future__ import annotations

import json
import urllib.error
import urllib.parse

import pytest

from autoapplication.core import register
from autoapplication.core.config import Settings
from autoapplication.core.register import LindasClient, RegisterError


def sparql(bindings: list[dict[str, object]]) -> bytes:
    return json.dumps({"results": {"bindings": bindings}}).encode("utf-8")


def cell(value: object) -> dict[str, str]:
    return {"type": "literal", "value": str(value)}


class FakeSparql:
    """Antworten auf Such- und Detailabfrage, je nach Abfragetext."""

    def __init__(self, search=None, details=None) -> None:
        self.search_rows = search or []
        self.details = details or {}
        self.requests: list[str] = []

    def __call__(self, request, _timeout: float) -> bytes:
        body = urllib.parse.unquote_plus(request.data.decode("utf-8"))
        self.requests.append(body)
        if "STRSTARTS" in body:
            return sparql(self.search_rows)
        for uri, rows in self.details.items():
            if uri in body:
                return sparql(rows)
        return sparql([])


def settings(tmp_path, **values) -> Settings:
    config = Settings(tmp_path / "einstellungen.json")
    for key, value in values.items():
        config.set(key, value)
    return config


# ----------------------------------------------------------------------
# Suchwort
# ----------------------------------------------------------------------
def test_prefix_drops_the_legal_form() -> None:
    assert register.prefix_of("Muster AG") == "muster"
    assert register.prefix_of("Curaden Production AG") == "curaden production"
    assert register.prefix_of("  Beispiel  Logistik  GmbH ") == "beispiel logistik"
    assert register.prefix_of("AG") == ""


def test_prefixes_fall_back_to_the_first_word() -> None:
    # Das kurze «MS» steht vorne, das Suchwort nimmt beide Woerter.
    assert register.prefixes_of("MS Direct AG") == ["ms direct"]
    # Die Schreibweise mit «&» zuerst, danach ohne Sonderzeichen.
    assert register.prefixes_of("DSV Air & Sea AG") == [
        "dsv air & sea",
        "dsv air sea",
        "dsv air",
        "dsv",
    ]
    # Ein Name, der nur aus der Rechtsform besteht, ergibt kein Suchwort.
    assert register.prefixes_of("AG") == []


# ----------------------------------------------------------------------
# Zugangswahl
# ----------------------------------------------------------------------
def test_register_is_off_without_the_switch(tmp_path) -> None:
    assert register.source(settings(tmp_path)) == ""


def test_without_credentials_the_open_data_is_used(tmp_path) -> None:
    config = settings(
        tmp_path,
        **{"company.zefix_enabled": True, "company.source": "auto"},
    )
    assert register.source(config) == "lindas"


def test_with_credentials_zefix_is_used(tmp_path) -> None:
    config = settings(
        tmp_path,
        **{
            "company.zefix_enabled": True,
            "company.source": "auto",
            "company.zefix_user": "firma@example.ch",
            "company.zefix_password": "geheim",
        },
    )
    assert register.source(config) == "zefix"


def test_explicit_choice_wins(tmp_path) -> None:
    config = settings(
        tmp_path,
        **{
            "company.zefix_enabled": True,
            "company.source": "lindas",
            "company.zefix_user": "firma@example.ch",
            "company.zefix_password": "geheim",
        },
    )
    assert register.source(config) == "lindas"
    config.set("company.source", "zefix")
    assert register.source(config) == "zefix"
    # Zefix ohne Zugangsdaten wird nicht abgefragt.
    config.set("company.zefix_user", "")
    assert register.source(config) == ""


# ----------------------------------------------------------------------
# Suche und Detail
# ----------------------------------------------------------------------
def test_search_reads_the_open_data(tmp_path) -> None:
    uri = "https://register.ld.admin.ch/zefix/company/425225"
    fake = FakeSparql(
        search=[
            {"company": {"type": "uri", "value": uri}, "name": cell("Curaden AG"), "city": cell("Kriens")},
            {"company": {"type": "uri", "value": uri}, "name": cell("Curaden AG")},
        ]
    )
    client = LindasClient(fetch=fake)
    found = client.search("Curaden AG")
    assert found == [{"name": "Curaden AG", "legalSeat": "Kriens", "uri": uri}]
    assert "STRSTARTS" in fake.requests[0]
    assert "curaden" in fake.requests[0]


def test_empty_name_is_not_asked(tmp_path) -> None:
    fake = FakeSparql()
    client = LindasClient(fetch=fake)
    assert client.search("AG") == []
    assert fake.requests == []


def test_lookup_returns_name_uid_address_and_canton(tmp_path) -> None:
    uri = "https://register.ld.admin.ch/zefix/company/425225"
    fake = FakeSparql(
        search=[
            {"company": {"type": "uri", "value": uri}, "name": cell("Muster AG"), "city": cell("Wil")}
        ],
        details={
            uri: [
                {"name": cell("Muster AG"), "street": cell("Hauptstrasse 1"), "zip": cell("9500"), "city": cell("Wil"), "region": cell("SG")},
                {
                    "name": cell("Muster AG"),
                    "identifier": {
                        "type": "uri",
                        "value": "https://register.ld.admin.ch/zefix/company/425225/UID/CHE-231.799.096",
                    },
                },
            ]
        },
    )
    data = register.lookup(
        settings(tmp_path, **{"company.zefix_enabled": True}),
        "Muster AG",
        "Wil",
        lindas=LindasClient(fetch=fake),
    )
    assert data is not None
    assert data["company"] == "Muster AG"
    assert data["uid"] == "CHE231799096"
    assert data["street"] == "Hauptstrasse 1"
    assert data["zip"] == "9500"
    assert data["city"] == "Wil"
    assert data["canton"] == "St. Gallen"
    assert data["source"] == "lindas"


def test_city_decides_between_candidates() -> None:
    wil = "https://register.ld.admin.ch/zefix/company/1"
    uzwil = "https://register.ld.admin.ch/zefix/company/2"
    fake = FakeSparql(
        search=[
            {"company": {"type": "uri", "value": wil}, "name": cell("Muster AG"), "city": cell("Wil")},
            {"company": {"type": "uri", "value": uzwil}, "name": cell("Muster AG"), "city": cell("Uzwil")},
        ],
        details={
            wil: [{"name": cell("Muster AG"), "street": cell("Hauptstrasse 1"), "zip": cell("9500"), "city": cell("Wil"), "region": cell("SG")}],
            uzwil: [{"name": cell("Muster AG"), "street": cell("Bahnhofstrasse 2"), "zip": cell("9240"), "city": cell("Uzwil"), "region": cell("SG")}],
        },
    )
    client = LindasClient(fetch=fake)
    first = client.lookup("Muster AG", "Uzwil")
    second = client.lookup("Muster AG", "Wil")
    assert first is not None and first["city"] == "Uzwil"
    assert first["street"] == "Bahnhofstrasse 2"
    assert second is not None and second["city"] == "Wil"
    assert second["zip"] == "9500"


def test_ms_direct_is_not_confused_with_direct_pay() -> None:
    ms = "https://register.ld.admin.ch/zefix/company/1"
    pay = "https://register.ld.admin.ch/zefix/company/2"
    fake = FakeSparql(
        search=[
            {"company": {"type": "uri", "value": ms}, "name": cell("MS Direct AG"), "city": cell("St. Gallen")},
            {"company": {"type": "uri", "value": pay}, "name": cell("DIRECT PAY AG"), "city": cell("Wilen (Sarnen)")},
        ],
        details={
            ms: [
                {"name": cell("MS Direct AG"), "street": cell("Bogenstrasse 7"), "zip": cell("9000"), "city": cell("St. Gallen"), "region": cell("SG")}
            ]
        },
    )
    data = LindasClient(fetch=fake).lookup("MS Direct AG", "St. Gallen")
    assert data is not None
    assert data["company"] == "MS Direct AG"
    assert data["street"] == "Bogenstrasse 7"


class PrefixSparql(FakeSparql):
    """Antwortet je Suchwort verschieden - fuer den Rueckfall auf ein kuerzeres."""

    def __init__(self, by_prefix, details=None) -> None:
        super().__init__(details=details)
        self.by_prefix = by_prefix

    def __call__(self, request, timeout: float) -> bytes:
        body = urllib.parse.unquote_plus(request.data.decode("utf-8"))
        self.requests.append(body)
        if "STRSTARTS" in body:
            for prefix, rows in self.by_prefix.items():
                if f'"{prefix}"' in body:
                    return sparql(rows)
            return sparql([])
        for uri, rows in self.details.items():
            if uri in body:
                return sparql(rows)
        return sparql([])


def test_shorter_prefix_is_tried_when_the_long_one_misses() -> None:
    uri = "https://register.ld.admin.ch/zefix/company/8"
    fake = PrefixSparql(
        by_prefix={
            # Alle genaueren Schreibweisen finden nichts, «dsv» schon.
            "dsv air & sea": [],
            "dsv air sea": [],
            "dsv air": [],
            "dsv": [
                {"company": {"type": "uri", "value": uri}, "name": cell("DSV Air & Sea AG"), "city": cell("St. Gallen")}
            ],
        },
        details={
            uri: [
                {"name": cell("DSV Air & Sea AG"), "street": cell("Schuppisstrasse 3"), "zip": cell("9016"), "city": cell("St. Gallen"), "region": cell("SG")}
            ]
        },
    )
    data = LindasClient(fetch=fake).lookup("DSV Air & Sea AG", "St. Gallen")
    assert data is not None
    assert data["company"] == "DSV Air & Sea AG"
    assert data["zip"] == "9016"
    assert len(fake.requests) == 5  # vier Suchwoerter, dann die Detailabfrage


def test_ambiguous_name_is_not_guessed() -> None:
    group = "https://register.ld.admin.ch/zefix/company/5"
    rh = "https://register.ld.admin.ch/zefix/company/6"
    fake = FakeSparql(
        search=[
            {"company": {"type": "uri", "value": group}, "name": cell("Adecco Group AG"), "city": cell("Zürich")},
            {"company": {"type": "uri", "value": rh}, "name": cell("Adecco Ressources Humaines SA"), "city": cell("Zürich")},
        ]
    )
    # Zwei passende Rechtseinheiten, keine im gesuchten Ort: nichts raten.
    assert LindasClient(fetch=fake).lookup("Adecco", "St. Gallen") is None


def test_single_covered_candidate_is_taken() -> None:
    uri = "https://register.ld.admin.ch/zefix/company/7"
    fake = FakeSparql(
        search=[
            {"company": {"type": "uri", "value": uri}, "name": cell("Curaden AG"), "city": cell("Kriens")}
        ],
        details={
            uri: [
                {"name": cell("Curaden AG"), "street": cell("Amlehnstrasse 22"), "zip": cell("6010"), "city": cell("Kriens"), "region": cell("LU")}
            ]
        },
    )
    data = LindasClient(fetch=fake).lookup("Curaden")
    assert data is not None
    assert data["company"] == "Curaden AG"
    assert data["canton"] == "Luzern"


def test_other_company_is_not_taken() -> None:
    uri = "https://register.ld.admin.ch/zefix/company/3"
    fake = FakeSparql(
        search=[
            {"company": {"type": "uri", "value": uri}, "name": cell("Musterbau GmbH"), "city": cell("Wil")}
        ]
    )
    assert LindasClient(fetch=fake).lookup("Andere Firma AG") is None


def test_no_candidate_means_no_result() -> None:
    fake = FakeSparql()
    assert LindasClient(fetch=fake).lookup("Muster AG") is None


# ----------------------------------------------------------------------
# Fehler
# ----------------------------------------------------------------------
def test_http_error_is_reported() -> None:
    def failing(_request, _timeout: float) -> bytes:
        raise urllib.error.HTTPError("https://lindas.admin.ch/query", 503, "down", None, None)

    with pytest.raises(RegisterError) as error:
        LindasClient(fetch=failing).search("Muster AG")
    assert "503" in str(error.value)


def test_network_error_is_reported() -> None:
    def failing(_request, _timeout: float) -> bytes:
        raise urllib.error.URLError("kein Netz")

    with pytest.raises(RegisterError) as error:
        LindasClient(fetch=failing).search("Muster AG")
    assert "nicht erreichbar" in str(error.value)


def test_garbage_is_reported() -> None:
    with pytest.raises(RegisterError) as error:
        LindasClient(fetch=lambda _request, _timeout: b"<html>Fehler</html>").search(
            "Muster AG"
        )
    assert "keine verwertbare Antwort" in str(error.value)


def test_sparql_error_is_reported() -> None:
    payload = json.dumps({"error": "Query timeout"}).encode("utf-8")
    with pytest.raises(RegisterError) as error:
        LindasClient(fetch=lambda _request, _timeout: payload).search("Muster AG")
    assert "Query timeout" in str(error.value)


def test_foreign_uri_is_not_queried() -> None:
    with pytest.raises(RegisterError):
        LindasClient(fetch=lambda _request, _timeout: b"{}").company(
            "https://example.com/company/1"
        )


# ----------------------------------------------------------------------
# Zefix bleibt optional
# ----------------------------------------------------------------------
class StubZefix:
    def __init__(self) -> None:
        self.searched: list[str] = []

    def search(self, name: str, **_kwargs: object) -> list[dict[str, object]]:
        self.searched.append(name)
        return [{"name": "Muster AG", "uid": "CHE-1", "legalSeat": "Wil", "status": "ACTIVE"}]

    def company(self, _uid: str) -> dict[str, object]:
        return {"name": "Muster AG", "status": "ACTIVE", "address": {"city": "Wil"}}


def test_zefix_path_is_still_available(tmp_path) -> None:
    config = settings(
        tmp_path,
        **{
            "company.zefix_enabled": True,
            "company.source": "zefix",
            "company.zefix_user": "firma@example.ch",
            "company.zefix_password": "geheim",
        },
    )
    data = register.lookup(config, "Muster AG", "Wil", zefix_client=StubZefix())
    assert data is not None
    assert data["source"] == "zefix"
    assert data["uid"] == "CHE1"


def test_nothing_is_asked_when_the_register_is_off(tmp_path) -> None:
    assert register.lookup(settings(tmp_path), "Muster AG") is None
