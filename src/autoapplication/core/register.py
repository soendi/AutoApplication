"""Firmenidentitaet aus dem Schweizer Handelsregister.

Die Websuche findet nicht immer die richtige Domain, und manchmal gar keine.
Das Handelsregister liefert den rechtlichen Namen, die UID, den Sitz, die
Adresse und den Kanton - und damit einen belastbaren Empfaenger fuer den
Brief.

Zwei Zugaenge stehen zur Verfuegung:

* ``lindas`` - die offenen Daten des Bundes (Linked Data Service). Abfrage
  per SPARQL unter ``https://lindas.admin.ch/query``, ohne Login und ohne
  Zugangsdaten. Der Datensatz wird taeglich aus Zefix nachgefuehrt und nennt
  Firma, UID, Rechtsform, Adresse und Kanton.
* ``zefix`` - die REST-Schnittstelle von Zefix. Sie verlangt HTTP-Basic-
  Zugangsdaten, die das Bundesamt fuer Justiz auf Anfrage vergibt. Bleibt
  optional; ohne Zugangsdaten wird sie nicht abgefragt.

Die Quelle wird im Ergebnis mitgegeben und im Protokoll genannt (Open use,
Quellenangabe).
"""

from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

from . import zefix
from .config import Settings
from .text import canton_name, normalize

log = logging.getLogger(__name__)

ENDPOINT = "https://lindas.admin.ch/query"
USER_AGENT = "AutoApplication (Firmenabgleich)"
# Nur diese Adressen werden in eine Abfrage eingesetzt.
_COMPANY_URI = re.compile(r"^https://register\.ld\.admin\.ch/zefix/company/\d+$")
# Namen unter drei Zeichen taugen nicht als Suchwort.
MIN_PREFIX = 3
# Was im Firmennamen nicht als Suchwort taugt.
_STOPWORDS = {
    "ag",
    "gmbh",
    "sarl",
    "sa",
    "kg",
    "co",
    "company",
    "group",
    "gruppe",
    "holding",
    "schweiz",
    "swiss",
    "the",
}


class RegisterError(RuntimeError):
    """Abfrage beim Firmenregister fehlgeschlagen."""


def _escape(value: str) -> str:
    """Text fuer einen SPARQL-String literalsicher machen."""
    return (
        (value or "")
        .replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", " ")
        .replace("\r", " ")
    )


def _tokens(value: str) -> list[str]:
    """Woerter eines Firmennamens, klein geschrieben (ab zwei Zeichen)."""
    return [
        word.casefold()
        for word in re.split(r"[^0-9A-Za-zÀ-ÿ]+", value or "")
        if len(word) >= 2
    ]


def distinctive(name: str) -> list[str]:
    """Die unterscheidenden Woerter: ohne Rechtsform und Fuellwoerter."""
    return [word for word in _tokens(name) if word not in _STOPWORDS]


def _without_legal_form(name: str) -> str:
    """Der Name ohne die Rechtsform am Ende, Schreibweise unveraendert."""
    text = " ".join((name or "").split())
    while True:
        shortened = re.sub(
            r"[\s,]+(?:ag|gmbh|sarl|sa|kg|co|inc|ltd)\.?$", "", text, flags=re.I
        )
        if shortened == text:
            return text
        text = shortened.strip(" ,.-–")


def prefixes_of(name: str) -> list[str]:
    """Suchwoerter fuer die Registersuche, das genaueste zuerst.

    Zuerst der Name in seiner Schreibweise (das Register fuehrt «DSV Air & Sea
    AG» mit «&»), dann ohne Sonderzeichen und schliesslich das erste Wort.
    So wird auch eine Firma gefunden, deren erstes Wort kurz ist («MS Direct
    AG»). Rechtsform und Fuellwoerter fallen weg.
    """
    words = distinctive(name)
    prefixes: list[str] = []
    raw = _without_legal_form(name).casefold()
    if len(raw) >= MIN_PREFIX:
        prefixes.append(re.sub(r"\s+", " ", raw))
    joined = " ".join(words)
    for part in (joined, " ".join(words[:2]), words[0] if words else ""):
        if len(part) >= MIN_PREFIX and part not in prefixes:
            prefixes.append(part)
    return prefixes[:4]


def prefix_of(name: str) -> str:
    """Das genaueste Suchwort; leer, wenn der Name nichts hergibt."""
    prefixes = prefixes_of(name)
    return prefixes[0] if prefixes else ""


def _row_value(row: dict[str, Any], key: str) -> str:
    value = row.get(key)
    if isinstance(value, dict):
        return str(value.get("value") or "").strip()
    return str(value or "").strip()


def _rows(payload: Any) -> list[dict[str, Any]]:
    """Zeilen aus einer SPARQL-JSON-Antwort."""
    if not isinstance(payload, dict):
        raise RegisterError("LINDAS lieferte keine verwertbare Antwort.")
    if payload.get("error") or payload.get("message"):
        message = payload.get("error") or payload.get("message")
        raise RegisterError(f"LINDAS meldet einen Fehler: {message}")
    results = payload.get("results")
    if not isinstance(results, dict):
        raise RegisterError("LINDAS lieferte keine verwertbare Antwort.")
    bindings = results.get("bindings")
    if not isinstance(bindings, list):
        return []
    return [row for row in bindings if isinstance(row, dict)]


SEARCH_QUERY = """
SELECT ?company ?name ?city WHERE {{
  ?company a <https://schema.ld.admin.ch/ZefixOrganisation> ;
           <http://schema.org/legalName> ?name .
  OPTIONAL {{
    ?company <http://schema.org/address> ?address .
    ?address <http://schema.org/addressLocality> ?city .
  }}
  FILTER(STRSTARTS(LCASE(?name), "{prefix}"))
}}
ORDER BY ?name
LIMIT {limit}
"""

DETAIL_QUERY = """
SELECT ?name ?identifier ?street ?zip ?city ?region WHERE {{
  <{uri}> <http://schema.org/legalName> ?name .
  OPTIONAL {{
    <{uri}> <http://schema.org/address> ?address .
    OPTIONAL {{ ?address <http://schema.org/streetAddress> ?street . }}
    OPTIONAL {{ ?address <http://schema.org/postalCode> ?zip . }}
    OPTIONAL {{ ?address <http://schema.org/addressLocality> ?city . }}
    OPTIONAL {{ ?address <http://schema.org/addressRegion> ?region . }}
  }}
  OPTIONAL {{
    <{uri}> <http://schema.org/identifier> ?identifier .
    FILTER(CONTAINS(STR(?identifier), "/UID/"))
  }}
}}
"""


class LindasClient:
    """Duennner Client fuer den offenen Firmendatensatz (SPARQL)."""

    def __init__(
        self,
        endpoint: str = ENDPOINT,
        timeout: float = 30.0,
        fetch: Callable[[urllib.request.Request, float], bytes] | None = None,
    ) -> None:
        self.endpoint = endpoint
        self.timeout = timeout
        self.fetch = fetch or _fetch_bytes

    def _query(self, query: str) -> list[dict[str, Any]]:
        body = urllib.parse.urlencode({"query": query}).encode("utf-8")
        request = urllib.request.Request(
            self.endpoint,
            data=body,
            headers={
                "Accept": "application/sparql-results+json",
                "Content-Type": "application/x-www-form-urlencoded",
                "User-Agent": USER_AGENT,
            },
        )
        try:
            raw = self.fetch(request, self.timeout)
        except urllib.error.HTTPError as exc:
            raise RegisterError(
                f"LINDAS antwortet mit Fehler {exc.code}."
            ) from exc
        except (urllib.error.URLError, OSError) as exc:
            raise RegisterError(f"LINDAS ist nicht erreichbar: {exc}") from exc
        try:
            payload = json.loads(raw.decode("utf-8", errors="replace"))
        except ValueError as exc:
            raise RegisterError("LINDAS lieferte keine verwertbare Antwort.") from exc
        return _rows(payload)

    # ------------------------------------------------------------------
    def search(self, name: str, *, max_entries: int = 20) -> list[dict[str, Any]]:
        """Rechtseinheiten zu einem Firmennamen suchen (Name, Sitz, URI)."""
        found: list[dict[str, Any]] = []
        seen: set[str] = set()
        for prefix in prefixes_of(name):
            query = SEARCH_QUERY.format(
                prefix=_escape(prefix), limit=max(1, int(max_entries))
            )
            for row in self._query(query):
                uri = _row_value(row, "company")
                company = _row_value(row, "name")
                if not uri or not company or uri in seen:
                    continue
                seen.add(uri)
                found.append(
                    {
                        "name": company,
                        "legalSeat": _row_value(row, "city"),
                        "uri": uri,
                    }
                )
            if found:
                # Das genaueste Suchwort hat getroffen; groebere waeren
                # nur noch Rauschen.
                break
        return found

    def choose(
        self, results: list[dict[str, Any]], company: str, city: str = ""
    ) -> dict[str, Any] | None:
        """Den passenden Treffer waehlen - oder keinen.

        Ein Treffer muss alle unterscheidenden Woerter des Namens enthalten.
        Sind mehrere gleich gut, entscheidet der Sitz; bleibt es mehrdeutig,
        wird nichts geraten.
        """
        wanted = set(distinctive(company))
        if not wanted:
            return None
        covered = [
            result
            for result in results
            if wanted <= set(distinctive(str(result.get("name") or "")))
        ]
        if not covered:
            return None
        exact = [
            result
            for result in covered
            if normalize(str(result.get("name") or "")) == normalize(company)
        ]
        pool = exact or covered
        if len(pool) == 1:
            return pool[0]
        same_city = [
            result
            for result in pool
            if city
            and normalize(str(result.get("legalSeat") or "")) == normalize(city)
        ]
        if len(same_city) == 1:
            return same_city[0]
        return None

    def company(self, uri: str) -> dict[str, Any] | None:
        """Adresse, Kanton und UID zu einer Rechtseinheit."""
        if not _COMPANY_URI.match(uri or ""):
            raise RegisterError("Die Adresse der Rechtseinheit ist unbrauchbar.")
        rows = self._query(DETAIL_QUERY.format(uri=uri))
        if not rows:
            return None
        name = ""
        uid = ""
        street = ""
        zip_code = ""
        city = ""
        region = ""
        for row in rows:
            name = name or _row_value(row, "name")
            identifier = _row_value(row, "identifier")
            if identifier and "/UID/" in identifier and not uid:
                uid = identifier.split("/UID/", 1)[1]
            street = street or _row_value(row, "street")
            zip_code = zip_code or _row_value(row, "zip")
            city = city or _row_value(row, "city")
            region = region or _row_value(row, "region")
        if not name:
            return None
        return {
            "company": name,
            "uid": zefix.normalise_uid(uid),
            "street": street,
            "zip": zip_code,
            "city": city,
            "canton": canton_name(region),
        }

    # ------------------------------------------------------------------
    def lookup(self, company: str, city: str = "") -> dict[str, Any] | None:
        """Rechtlicher Name, UID, Sitz, Adresse und Kanton einer Firma."""
        results = self.search(company)
        match = self.choose(results, company, city)
        if match is None:
            return None
        uri = str(match.get("uri") or "")
        detail = self.company(uri) if uri else None
        if detail is None:
            return None
        seat = str(match.get("legalSeat") or "")
        return {
            "company": detail.get("company") or str(match.get("name") or ""),
            "uid": detail.get("uid") or "",
            "city": detail.get("city") or seat,
            "zip": detail.get("zip") or "",
            "street": detail.get("street") or "",
            "canton": detail.get("canton") or "",
            "status": "",
            "source": "lindas",
        }


def _fetch_bytes(request: urllib.request.Request, timeout: float) -> bytes:
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def source(settings: Settings) -> str:
    """Welcher Zugang ist eingeschaltet - «lindas», «zefix» oder keiner.

    Ohne Wahl («auto») gilt: Sind Zefix-Zugangsdaten hinterlegt, wird Zefix
    gefragt; sonst laeuft der Abgleich ueber die offenen Daten.
    """
    if not settings.flag("company.zefix_enabled", False):
        return ""
    wanted = settings.text("company.source", "auto").strip().lower()
    if wanted == "lindas":
        return "lindas"
    if wanted == "zefix":
        return "zefix" if zefix.configured(settings) else ""
    return "zefix" if zefix.configured(settings) else "lindas"


def lookup(
    settings: Settings,
    company: str,
    city: str = "",
    *,
    lindas: LindasClient | None = None,
    zefix_client: zefix.ZefixClient | None = None,
) -> dict[str, Any] | None:
    """Firmendaten ueber den eingeschalteten Zugang holen.

    Rueckgabe mit den Schluesseln ``company``, ``uid``, ``city``, ``zip``,
    ``street``, ``canton``, ``status`` und ``source`` - oder ``None`` ohne
    Treffer. Ein Netzfehler von LINDAS wird als ``RegisterError`` gemeldet.
    """
    kind = source(settings)
    if kind == "zefix":
        client = zefix_client or zefix.client_from_settings(settings)
        if client is None:
            return None
        data = zefix.lookup(company, city, client=client)
        if data is not None:
            data["source"] = "zefix"
        return data
    if kind == "lindas":
        client = lindas or LindasClient()
        return client.lookup(company, city)
    return None


__all__ = [
    "ENDPOINT",
    "LindasClient",
    "RegisterError",
    "distinctive",
    "lookup",
    "prefix_of",
    "prefixes_of",
    "source",
]
