"""Schweizer Anschriften aus Fliesstext, Kontaktbloecken und Webseiten lesen.

Ein Leser fuer alle Quellen. Der Text wird in kurze Stuecke zerlegt (Zeilen,
Kommas, Trennstriche); gesucht wird ein Stueck mit «PLZ Ort» und daneben die
Strasse mit Hausnummer. Geraten wird nichts: Was nicht eindeutig ist, bleibt
leer.
"""

from __future__ import annotations

import json
import re
import unicodedata
from typing import Any, Iterator

from .text import strip_html

Parts = tuple[str, str, str]
EMPTY: Parts = ("", "", "")

_UP = "A-ZÀ-ÖØ-Þ"
_LOW = "a-zß-öø-ÿ"
_LETTER = _UP + _LOW

# «12», «12a», «12 a», «12-14», «12/14», «12 + 14», «12a-c»
_NUMBER = (
    rf"\d{{1,4}}(?:\s?[a-zA-Z](?![{_LETTER}]))?"
    rf"(?:\s?[-–/+&]\s?(?:\d{{1,4}}(?:\s?[a-zA-Z](?![{_LETTER}]))?"
    rf"|[a-zA-Z](?![{_LETTER}])))?"
)
_STREET_LINE = re.compile(rf"^([{_LETTER}][{_LETTER}.'’\- ]{{1,58}}?)\s*({_NUMBER})$")

_SUFFIX = (
    r"(?:strasse|straße|str\.?|gasse|gässli|weg|platz|allee|ring|quai|ufer|"
    r"promenade|halde|steig|damm|rain|hof|matte?|wiesen?|acker|park|graben)"
)
_ROMANCE = (
    r"(?:rue|route|avenue|av\.|chemin|ch\.|place|quai|boulevard|bd|impasse|"
    r"ruelle|via|viale|piazza|vicolo|corso|strada)"
)
_HAS_STREET_WORD = re.compile(
    rf"(?:{_SUFFIX}$|^{_ROMANCE}\s)", re.IGNORECASE
)
# Die Strasse am Ende eines laengeren Stuecks: «Muster AG Zürcher Strasse 4».
_TAIL = re.compile(
    rf"(?:^|(?<=[\s:]))((?:"
    rf"(?:(?:Alte|Neue|Obere|Untere|Äussere|Innere|Hintere|Vordere|Mittlere|"
    rf"Kleine|Grosse|St\.)\s)?[{_UP}][{_LETTER}.'’\-]*?{_SUFFIX.replace('strasse', '[sS]trasse')}"
    rf"|(?:St\.\s)?[{_UP}][{_LETTER}.'’\-]+\s(?:Strasse|Str\.|Weg|Platz|Gasse|Allee|Ring)"
    rf"|(?i:{_ROMANCE})\s[{_LETTER}.'’\- ]{{2,40}}?"
    rf")\s*{_NUMBER})$"
)
_LEGAL_FORM = re.compile(
    r"^.*\b(?:AG|GmbH|SA|Sàrl|Sarl|Sagl|KG|KlG|Genossenschaft|Stiftung|Verein)\b\.?\s+"
)
# Kein Strassenname, auch wenn eine Zahl folgt.
_NOT_STREET = re.compile(
    r"^(?:postfach|p\.?\s?o\.?\s?box|case postale|casella postale|tel|telefon|"
    r"telephone|téléphone|phone|fax|mobil|mobile|natel|direkt|e-?mail|web|www|"
    r"uid|che|mwst|iban|hr-?nr|nr|job|job-?id|jobcode|referenz|ref|stellen-?id|"
    r"pensum|ab|seit|bis|von|ca|circa|rund|über|mehr als|gegründet|team|alter|"
    r"jahrgang|januar|februar|märz|april|mai|juni|juli|august|september|oktober|"
    r"november|dezember|seite|stock|etage|og|eg|büro|raum|halle|gebäude|tor|"
    r"copyright|version|chf|fr|eur|lohn|mitarbeitende|mitarbeiter|standorte?|"
    r"filialen?|stellen?|stufe|klasse|kategorie|iso|gleis|bus|linie|ausfahrt)"
    r"\b",
    re.IGNORECASE,
)
# Zeilen, die zwischen Strasse und PLZ stehen duerfen.
_BETWEEN = re.compile(
    r"^(?:postfach|p\.?\s?o\.?\s?box|case postale|casella postale)\b.{0,12}$"
    r"|^(?:im\s)?(?:\d{1,2}\.?\s*(?:stock|og|ug|etage|obergeschoss|untergeschoss)"
    r"|(?:stock|etage)\s*\d{1,2}|eg|erdgeschoss|parterre)$",
    re.IGNORECASE,
)

_ZIP = re.compile(
    rf"(?<![\d.'’+/])(?:\b(?:CH|FL|LI|A|AT)\s?-\s?)?(?<!\d)([1-9]\d{{3}})\s+"
    rf"(?=[{_UP}])"
)
_MONEY = re.compile(r"(?:CHF|Fr\.|SFr\.|EUR|€|\$)\s*$", re.IGNORECASE)
# Diese Woerter beginnen oder verlaengern keinen Ortsnamen.
_NOT_PLACE = {
    "wir", "ihr", "ihre", "ihren", "sie", "du", "dein", "deine", "unser",
    "unsere", "der", "die", "das", "ein", "eine", "tel", "telefon", "phone",
    "téléphone", "fax", "mobil", "mobile", "natel", "mail", "email", "e-mail",
    "web", "website", "internet", "www", "schweiz", "suisse", "svizzera",
    "switzerland", "liechtenstein", "mitarbeitende", "mitarbeitenden",
    "mitarbeiter", "mitarbeiterinnen", "angestellte", "personen", "kunden",
    "kundinnen", "franken", "chf", "eur", "euro", "lohn", "partner", "jahre",
    "jahren", "stellen", "standorte", "standorten", "filialen", "uhr",
    "stunden", "produkte", "artikel", "quadratmeter", "januar", "februar",
    "märz", "april", "mai", "juni", "juli", "august", "september", "oktober",
    "november", "dezember", "copyright", "alle", "all", "impressum", "kontakt",
    "datenschutz", "agb", "route", "karte", "google", "anfahrt", "home",
    "bewerbung", "pensum", "arbeitsort", "und", "oder", "mit", "für", "by",
    "gmbh", "ag", "sa", "nr", "uid", "che", "öffnungszeiten", "montag",
}
_PLACE_LINK = {
    "am", "an", "auf", "bei", "b.", "im", "in", "ob", "i.", "a.", "der", "dem",
    "de", "du", "des", "la", "le", "les", "sur", "sous", "près", "d'", "di",
    "del", "della", "zu", "unter", "vor",
}
_CANTONS = set(
    "AG AI AR BE BL BS FR GE GL GR JU LU NE NW OW SG SH SO SZ TG TI UR VD VS "
    "ZG ZH".split()
)
# «Arbeitsort 9443 Widnau», «Seestrasse 5 in 8640 Rapperswil».
_LEAD = re.compile(
    r"(?:^|\s)(?:in|arbeitsort|einsatzort|standort|ort|adresse|sitz)\s*:?\s*$",
    re.IGNORECASE,
)
_YEAR_ONLY = re.compile(r"^(?:19[5-9]\d|20\d\d)$")


def _tidy(value: Any) -> str:
    text = str(value or "").replace("\u00a0", " ").replace("\u202f", " ")
    text = re.sub(r"[\u2010\u2011]", "-", text)
    return re.sub(r"[\u00ad\u200b]", "", text)


def _segments(text: str) -> list[str]:
    """Text in kurze Stuecke zerlegen: Zeilen, Kommas und Trennzeichen."""
    text = _tidy(text)
    text = re.sub(r"\b(CH|FL)\s*[-–]\s*(?=\d{4}\b)", r"\1-", text)
    # «12, rue de Lausanne» in die uebliche Reihenfolge bringen.
    text = re.sub(
        rf"(?im)(^|[,;]\s*)(\d{{1,4}}[a-z]?),?\s+({_ROMANCE}\s[^\n,;|]{{2,45}})",
        lambda m: f"{m[1]}{m[3].strip()} {m[2]}",
        text,
    )
    pieces = re.split(
        r"[\n,;|·•]+|\s[-–—]\s(?!\d{1,3}\s?[a-zA-Z]?(?:$|[\n,;|·•]))"
        r"|(?<=\d)\s[-–—]\s(?=\d{4}\s)",
        text,
    )
    return [
        piece
        for piece in (" ".join(part.split()).strip(" -–—:") for part in pieces)
        if piece
    ]


def street_line(value: str, *, loose: bool = True) -> str:
    """Strasse mit Hausnummer aus einem Stueck Text - oder leer.

    ``loose`` laesst auch Namen ohne Strassenwort gelten («Im Lindengut 7»,
    «Dorf 5a»). Das taugt nur direkt neben der PLZ.
    """
    text = " ".join(_tidy(value).split()).strip(" ,;:.-–—")
    if not text or re.search(r"@|https?://|www\.", text, re.IGNORECASE):
        return ""
    after_company = _LEGAL_FORM.sub("", text)
    if after_company != text:
        text = after_company
        loose = loose and bool(text[:1].isupper())
    match = _STREET_LINE.match(text)
    if match is not None and not _NOT_STREET.match(text):
        name, number = match.group(1).strip(), match.group(2)
        named = bool(_HAS_STREET_WORD.search(name))
        if len(name.split()) <= 4 and ":" not in name:
            if named:
                return text
            if loose and name[0].isupper() and not _YEAR_ONLY.match(number):
                return text
    tail = _TAIL.search(text)
    return tail.group(1).strip() if tail else ""


def _place(rest: str) -> str:
    """Ortsname am Anfang des Textes, ohne das, was danach folgt."""
    words: list[str] = []
    tokens = rest.split()
    for index, token in enumerate(tokens):
        word = token.strip("()")
        bare = word.rstrip(".,:;!?").lower()
        if not re.match(rf"^[{_LETTER}][{_LETTER}.'’\-]*[.,:;!?]?$", word):
            break
        if index and word.upper() == word and len(bare) == 2:
            if word.rstrip(".") in _CANTONS and "(" not in token:
                words.append(word.rstrip(".,:;"))
            break
        if bare in _NOT_PLACE:
            break
        ends = word[-1] in ".,:;!?" and not re.match(
            r"^(?:St|Ste|b|i|a|B)\.$", word, re.IGNORECASE
        )
        if word[0].islower():
            # «Stein am Rhein», «Kriens bei Luzern»: nur mit Ortsnamen danach.
            following = tokens[index + 1] if index + 1 < len(tokens) else ""
            if (
                not words
                or word.lower() not in _PLACE_LINK
                or not re.match(rf"^[{_UP}]|^(?:der|dem|la|le|les)$", following)
                or following.lower().rstrip(".,") in _NOT_PLACE - {"der"}
            ):
                break
        words.append(word.rstrip(",:;!?") if ends else word)
        if ends:
            words[-1] = words[-1].rstrip(".")
            break
        if len(words) >= 5:
            break
    while words and words[-1].lower() in _PLACE_LINK:
        words.pop()
    return " ".join(words)


def _zip_places(segment: str) -> Iterator[tuple[str, str, str]]:
    """Alles, was in diesem Stueck wie «PLZ Ort» aussieht: davor, PLZ, Ort."""
    for match in _ZIP.finditer(segment):
        before = segment[: match.start()].strip()
        if _MONEY.search(before):
            continue
        place = _place(segment[match.end() :])
        if len(place) > 1:
            yield before, match.group(1), place


def _street_before(segments: list[str], index: int) -> str:
    """Strasse in den Stuecken vor der PLZ."""
    adjacent = True
    steps = 0
    for position in range(index - 1, -1, -1):
        segment = segments[position]
        if _BETWEEN.match(segment):
            continue
        if next(_zip_places(segment), None) is not None:
            # Hier endet die vorige Anschrift.
            return ""
        street = street_line(segment, loose=adjacent)
        if street:
            return street
        adjacent = False
        steps += 1
        if steps >= 3:
            break
    return ""


def _street_after(segments: list[str], index: int) -> str:
    """«9450 Altstätten, Bahnhofstrasse 12» - nur mit Strassenwort."""
    if index + 1 >= len(segments):
        return ""
    street = street_line(segments[index + 1], loose=False)
    if not street:
        return ""
    for segment in segments[index + 2 : index + 4]:
        if _BETWEEN.match(segment):
            continue
        # Folgt gleich eine PLZ, gehoert die Strasse zur naechsten Anschrift.
        if next(_zip_places(segment), None) is not None:
            return ""
        break
    return street


def find_addresses(value: str | None) -> list[Parts]:
    """Alle Anschriften im Text, in der Reihenfolge des Textes.

    Ohne Strasse zaehlt «PLZ Ort» nur am Anfang eines Stuecks; Jahreszahlen
    («1985 Gründung») fallen dort weg.
    """
    segments = _segments(strip_html(value))
    found: list[Parts] = []
    for index, segment in enumerate(segments):
        for before, zip_code, place in _zip_places(segment):
            led = bool(_LEAD.search(before))
            before = _LEAD.sub("", before).strip()
            street = street_line(before) if before else ""
            if not before:
                street = _street_before(segments, index)
            elif not street and len(before) <= 25:
                # «Postfach 9000 St. Gallen», «Standort: 9000 St. Gallen»
                street = _street_before(segments, index)
            if not street:
                street = _street_after(segments, index)
            if not street and before and not led and ":" not in before:
                continue
            if not street and _YEAR_ONLY.match(zip_code):
                continue
            entry = (street, zip_code, place)
            if entry not in found:
                found.append(entry)
    return found


def _postal_nodes(node: Any) -> Iterator[dict[str, Any]]:
    if isinstance(node, dict):
        if node.get("streetAddress") and node.get("postalCode"):
            yield node
        for value in node.values():
            yield from _postal_nodes(value)
    elif isinstance(node, list):
        for value in node:
            yield from _postal_nodes(value)


_JSON_LD = re.compile(
    r"(?is)<script\b[^>]*application/ld\+json[^>]*>(.*?)</script\s*>"
)
_HIDDEN = re.compile(r"(?is)<(script|style|noscript|template)\b.*?</\1\s*>")


def structured_addresses(html: str | None) -> list[Parts]:
    """Anschriften aus den maschinenlesbaren Angaben der Seite (schema.org)."""
    found: list[Parts] = []
    for block in _JSON_LD.findall(str(html or "")):
        try:
            data = json.loads(block.strip())
        except ValueError:
            continue
        for node in _postal_nodes(data):
            country = node.get("addressCountry") or ""
            if isinstance(country, dict):
                country = country.get("name") or ""
            if str(country).strip().upper() in {"DE", "DEU", "GERMANY", "DEUTSCHLAND"}:
                continue
            code = re.fullmatch(
                r"(?:(?:CH|FL)-?)?([1-9]\d{3})", str(node["postalCode"]).strip()
            )
            place = _place(_tidy(node.get("addressLocality")))
            street = street_line(str(node["streetAddress"]).split(",")[0])
            if code and place and street:
                entry = (street, code.group(1), place)
                if entry not in found:
                    found.append(entry)
    return found


def page_addresses(html: str | None) -> list[Parts]:
    """Anschriften einer Webseite: zuerst schema.org, dann der sichtbare Text."""
    structured = structured_addresses(html)
    visible = find_addresses(_HIDDEN.sub("\n", str(html or "")))
    return structured + [entry for entry in visible if entry not in structured]


# ----------------------------------------------------------------------
# Vergleich
def _fold(value: str) -> str:
    text = unicodedata.normalize("NFKD", _tidy(value).lower().replace("ß", "ss"))
    return "".join(char for char in text if not unicodedata.combining(char))


def split_street(street: str | None) -> tuple[str, str]:
    """Strasse in Name und Hausnummer: «Neugasse 12 a» → («Neugasse», «12a»)."""
    text = " ".join(_tidy(street).split()).strip(" ,;")
    match = re.match(rf"^(.*?[^\d\s])\s*({_NUMBER})$", text)
    if match is None:
        return text, ""
    number = re.sub(r"\s+", "", match.group(2)).lower().replace("–", "-")
    return match.group(1).strip(), number


def street_key(street: str | None) -> str:
    """Vergleichsform: «Zürcherstr. 5» und «Zürcher Strasse 5» sind gleich."""
    name, number = split_street(street)
    base = re.sub(r"[^a-z0-9]+", " ", re.sub(r"\bstr\b\.?|str\.", "strasse ", _fold(name)))
    base = base.replace(" ", "")
    if base.endswith("str"):
        base += "asse"
    return f"{base}|{re.sub(r'[/+&]', '-', number)}" if base else ""


def same_street(left: str | None, right: str | None) -> bool:
    """Meinen zwei Angaben dieselbe Strasse mit derselben Hausnummer?"""
    return street_key(left) == street_key(right)


def official_street(street: str | None) -> str:
    """Schreibweise fuer amtliche Abfragen.

    «Bahnhofstr. 12-14» wird zu «Bahnhofstrasse 12»: Das Geoportal kennt nur
    ausgeschriebene Namen und einzelne Hausnummern.
    """
    name, number = split_street(street)
    name = re.sub(r"(?<=[a-zäöü])str\.?$", "strasse", name)
    name = re.sub(r"(?<=[\s-])Str\.?$", "Strasse", name)
    first = re.match(r"\d+[a-z]?", number)
    return f"{name} {first.group(0)}" if first else name


def _place_words(value: str | None) -> list[str]:
    text = re.sub(r"\bsankt\b", "st", _fold(str(value or "")))
    words = re.findall(r"[a-z0-9]+", text)
    if len(words) > 1 and words[-1].upper() in _CANTONS:
        words.pop()
    return words


def place_fits(wanted: str | None, found: str | None) -> bool:
    """Gehoert der gefundene Ort zur gesuchten Ortschaft?

    Verglichen werden ganze Woerter: «Jona» passt zu «Rapperswil-Jona», «Au»
    aber nicht zu «Auenstein».
    """
    left, right = _place_words(wanted), _place_words(found)
    if not left or not right:
        return False
    short, long = sorted((left, right), key=len)
    return any(
        long[start : start + len(short)] == short
        for start in range(len(long) - len(short) + 1)
    )
