"""Firmenidentitaet aus dem Schweizer Handelsregister (Zefix, optional).

Standard ist der Abgleich ueber die offenen Daten des Bundes (``register``);
dieser Client wird nur befragt, wenn Zugangsdaten hinterlegt sind.


Die Websuche findet nicht immer die richtige Domain, und manchmal gar keine.
Das Handelsregister liefert den rechtlichen Namen, die UID und den Sitz - und
damit einen belastbaren Firmennamen und Ort fuer den Brief.

Die oeffentliche REST-Schnittstelle verlangt HTTP-Basic-Zugangsdaten, die das
Bundesamt fuer Justiz auf Anfrage (zefix@bj.admin.ch) vergibt:

* ``POST /api/v1/company/search`` mit ``{"name": "..."}`` liefert Kurzdaten
* ``GET  /api/v1/company/uid/{uid}`` liefert Adresse und Status

Ohne eingetragene Zugangsdaten fragt das Programm gar nicht erst. Die Daten
stehen unter «Open use»; die Quelle wird im Protokoll genannt.
"""

from __future__ import annotations

import base64
import json
import logging
import re
import urllib.error
import urllib.request
from typing import Any, Callable
from urllib.parse import quote

from .text import normalize

log = logging.getLogger(__name__)

BASE = "https://www.zefix.admin.ch/ZefixPublicREST/api/v1"
USER_AGENT = "AutoApplication (Firmenabgleich)"
# Namen unter drei Zeichen nimmt die Schnittstelle nicht an.
MIN_NAME = 3


class ZefixError(RuntimeError):
    """Abfrage beim Handelsregister fehlgeschlagen."""


def normalise_uid(value: str) -> str:
    """UID ohne Punkte und Bindestriche: CHE-123.456.789 -> CHE123456789."""
    text = re.sub(r"[^A-Za-z0-9]", "", (value or "").upper())
    return text


def _fetch_bytes(request: urllib.request.Request, timeout: float) -> bytes:
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


class ZefixClient:
    """Duennner Client fuer die Firmensuche."""

    def __init__(
        self,
        username: str,
        password: str,
        timeout: float = 20.0,
        fetch: Callable[[urllib.request.Request, float], bytes] | None = None,
    ) -> None:
        self.username = username
        self.password = password
        self.timeout = timeout
        self.fetch = fetch or _fetch_bytes

    # ------------------------------------------------------------------
    def _request(self, url: str, data: bytes | None = None) -> Any:
        headers = {
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
            "Authorization": "Basic "
            + base64.b64encode(
                f"{self.username}:{self.password}".encode("utf-8")
            ).decode("ascii"),
        }
        if data is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(url, data=data, headers=headers)
        try:
            raw = self.fetch(request, self.timeout)
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                raise ZefixError(
                    "Zefix verweigert den Zugang – Zugangsdaten prüfen."
                ) from exc
            if exc.code == 404:
                return None
            raise ZefixError(f"Zefix antwortet mit Fehler {exc.code}.") from exc
        except (urllib.error.URLError, OSError) as exc:
            raise ZefixError(f"Zefix ist nicht erreichbar: {exc}") from exc
        try:
            return json.loads(raw.decode("utf-8", errors="replace"))
        except ValueError as exc:
            raise ZefixError("Zefix lieferte keine verwertbare Antwort.") from exc

    # ------------------------------------------------------------------
    def search(self, name: str, *, max_entries: int = 5) -> list[dict[str, Any]]:
        """Firmen zu einem Namen suchen (Kurzdaten)."""
        text = " ".join((name or "").split())
        if len(text) < MIN_NAME:
            return []
        body = json.dumps(
            {"name": text, "activeOnly": True, "maxEntries": max(1, int(max_entries))}
        ).encode("utf-8")
        payload = self._request(f"{BASE}/company/search", body)
        if not isinstance(payload, list):
            return []
        return [item for item in payload if isinstance(item, dict)]

    def company(self, uid: str) -> dict[str, Any] | None:
        """Eine Firma samt Adresse ueber ihre UID."""
        key = normalise_uid(uid)
        if not key:
            return None
        payload = self._request(f"{BASE}/company/uid/{quote(key)}")
        if isinstance(payload, list):
            return payload[0] if payload and isinstance(payload[0], dict) else None
        return payload if isinstance(payload, dict) else None


def _tokens(value: str) -> list[str]:
    return [
        word
        for word in re.split(r"[^a-z0-9]+", normalize(value))
        if len(word) >= 3
    ]


def choose_match(
    results: list[dict[str, Any]], company: str, city: str = ""
) -> dict[str, Any] | None:
    """Den passendsten Treffer waehlen.

    Der Name muss sich decken (ein Treffer, der nur ein Wort teilt, ist eine
    andere Firma). Der Sitz entscheidet bei mehreren Treffern.
    """
    wanted = set(_tokens(company))
    if not wanted:
        return None
    best: tuple[float, dict[str, Any]] | None = None
    for result in results:
        name = str(result.get("name") or "")
        tokens = set(_tokens(name))
        if not tokens:
            continue
        shared = wanted & tokens
        if not shared:
            continue
        score = len(shared) / len(wanted | tokens)
        if normalize(company) == normalize(name):
            score += 1.0
        if city and normalize(str(result.get("legalSeat") or "")) == normalize(city):
            score += 0.5
        if best is None or score > best[0]:
            best = (score, result)
    if best is None or best[0] < 0.5:
        return None
    return best[1]


def address_of(detail: dict[str, Any]) -> tuple[str, str, str]:
    """Strasse, PLZ und Ort aus dem Firmendatensatz."""
    address = detail.get("address") if isinstance(detail.get("address"), dict) else {}
    street = " ".join(
        part
        for part in (
            str(address.get("street") or "").strip(),
            str(address.get("houseNumber") or "").strip(),
        )
        if part
    )
    zip_code = str(address.get("swissZipCode") or address.get("zip") or "").strip()
    city = str(address.get("city") or "").strip()
    return street, zip_code, city


def configured(settings: Any) -> bool:
    """Sind Zugangsdaten hinterlegt?"""
    return bool(
        settings.text("company.zefix_user").strip()
        and settings.text("company.zefix_password").strip()
    )


def client_from_settings(settings: Any, **kwargs: Any) -> ZefixClient | None:
    if not configured(settings):
        return None
    return ZefixClient(
        settings.text("company.zefix_user").strip(),
        settings.text("company.zefix_password").strip(),
        **kwargs,
    )


def lookup(
    company: str,
    city: str = "",
    *,
    client: ZefixClient | None,
) -> dict[str, Any] | None:
    """Rechtlicher Name, UID, Sitz und Adresse einer Firma.

    Rueckgabe mit den Schluesseln ``company``, ``uid``, ``city``, ``zip``,
    ``street``, ``canton`` und ``status`` - oder ``None`` ohne Treffer.
    """
    if client is None:
        return None
    try:
        results = client.search(company)
    except ZefixError as exc:
        log.info("Zefix-Suche ohne Ergebnis (%s): %s", company, exc)
        return None
    match = choose_match(results, company, city)
    if match is None:
        return None
    if str(match.get("status") or "").upper() not in {"", "ACTIVE"}:
        # Eine geloeschte Firma taugt nicht als Empfaengerin.
        return None
    uid = str(match.get("uid") or "")
    detail: dict[str, Any] = {}
    try:
        detail = client.company(uid) or {} if uid else {}
    except ZefixError as exc:
        log.info("Zefix-Detail ohne Ergebnis (%s): %s", uid, exc)
    street, zip_code, detail_city = address_of(detail) if detail else ("", "", "")
    return {
        "company": str(detail.get("name") or match.get("name") or "").strip(),
        "uid": normalise_uid(uid),
        "city": detail_city
        or str(detail.get("legalSeat") or match.get("legalSeat") or "").strip(),
        "zip": zip_code,
        "street": street,
        "canton": str(detail.get("canton") or match.get("canton") or "").strip(),
        "status": str(detail.get("status") or match.get("status") or "").strip(),
    }


__all__ = [
    "ZefixClient",
    "ZefixError",
    "address_of",
    "choose_match",
    "client_from_settings",
    "configured",
    "lookup",
    "normalise_uid",
]
