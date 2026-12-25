"""Einstellungen und Ablageorte von AutoApplication.

Alles liegt im Benutzerordner ``AutoApplication`` - unter Windows
``%USERPROFILE%\\AutoApplication``, unter Linux und macOS ``~/AutoApplication``.
Fuer Tests laesst sich der Ordner ueber ``AUTOAPPLICATION_HOME`` umlenken.
"""

from __future__ import annotations

import copy
import json
import logging
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from .text import experience_years, normalize, open_stations

log = logging.getLogger(__name__)

APP_DIR_NAME = "AutoApplication"

DEFAULTS: dict[str, Any] = {
    "profile": {
        "vorname": "",
        "nachname": "",
        "strasse": "",
        "plz": "",
        "wohnort": "",
        "telefon": "",
        "email": "",
        # Anrede in Brief und Mail: "m" (männlich) oder "f" (weiblich); leer
        # lässt die Formulierung offen.
        "geschlecht": "",
        # Geburtsdatum für das Alter in der Lohnvorstellung (TT.MM.JJJJ).
        "geburtsdatum": "",
        "erfahrung_jahre": "",
        # Stationen pflegt jeder selbst unter Einstellungen > Persönliches.
        "werdegang": "",
        "verfuegbar": "sofort",
        # Für den Bewerbungsreife-Check: abgeschlossene Ausbildung und
        # Ausweise/Bewilligungen, z. B. «Führerausweis Kat. B».
        "ausbildung": "",
        # Aufrundung der Lohnvorstellung in Schritten von so vielen Franken.
        # Leer heisst: nicht aufrunden. Der Wert kommt vom Nutzer.
        "gehalt_rundung": "",
        "ausweise": "",
        # Häkchen für Ausstattung, Ausweise und Bereitschaft. Sie sind bei
        # der Installation aus; der Bewerbungsreife-Check prüft sie gegen
        # die Anforderungen der Anzeige.
        "merkmale": {
            "kat_a": False,
            "kat_a35": False,
            "kat_a1": False,
            "kat_b": False,
            "kat_b1": False,
            "kat_be": False,
            "kat_c": False,
            "kat_c1": False,
            "kat_ce": False,
            "kat_c1e": False,
            "kat_d": False,
            "kat_d1": False,
            "kat_de": False,
            "kat_d1e": False,
            "kat_f": False,
            "kat_g": False,
            "kat_m": False,
            "auto": False,
            "staplerschein": False,
            "adr": False,
            "arbeitsbewilligung": False,
            "schicht": False,
            "wochenende": False,
            "pikettdienst": False,
        },
        "interessen": [],
        "faehigkeiten": [],
        # Sprachen als Zeilen aus Sprache und Niveau, z. B.
        # {"sprache": "Deutsch", "niveau": "Muttersprache"}.
        "sprachen": [],
    },
    "search": {
        "api_enabled": False,
        "queries": ["Spedition", "Logistik"],
        "place": "",
        "place_code": "",
        "place_value": "",
        "lat": "",
        "lng": "",
        "radius_km": 25,
        "max_commute_km": 45,
        "workload_min": 60,
        "workload_max": 100,
        "cantons": "",
        "exclude": "Lehre, Lehrstelle, Praktikum, Schnupperlehre",
        "order": "by_relevance",
        "page_size": 25,
        "max_pages": 3,
        "max_age_days": 45,
        # Zweite Stellequelle: JobScout24 (zeigt dieselben Inserate wie
        # jobs.ch, mit vollem Text). Aus = nur ostjob.ch.
        "jobscout24_enabled": False,
        # Firmen, die nur vermitteln; in der Stellenliste ausblendbar.
        "job_brokers": [],
        "hide_job_brokers": False,
    },
    "matching": {
        "min_score": 2,
        "min_percent": 50,
        # Die Automatik legt nur Entwürfe an, wenn keine Pflichtanforderung
        # offen ist (Bewerbungsreife). Ausschalten: alles wie bisher.
        "readiness_gate": True,
    },
    "company": {
        # Firmenidentität über das Handelsregister. Ohne Zugangsdaten laufen
        # die offenen Daten des Bundes (LINDAS); Zefix ist optional und
        # braucht Zugangsdaten vom Bundesamt für Justiz.
        "zefix_enabled": False,
        # auto = Zefix nur mit Zugangsdaten, sonst LINDAS; lindas; zefix.
        "source": "auto",
        "zefix_user": "",
        "zefix_password": "",
    },
    "ai": {
        "enabled": False,
        "provider": "openai",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "api_key": "",
        "timeout": 45,
    },
    "mail": {
        "provider": "outlook",
    },
    "outlook": {
        "enabled": False,
        "client_id": "",
        "tenant": "common",
        "account": "",
    },
    "imap": {
        "email": "",
        "password": "",
    },
    "documents": {
        "folder": "",
        "attach": True,
        "cover_letter": True,
        "letter_template": "",
        "max_mb": 20,
    },
    "automation": {
        "daily_time": "07:30",
        # Statt der festen Uhrzeit jede Stunde zur vollen Stunde suchen.
        # Nur eine der beiden Varianten ist aktiv.
        "hourly": False,
        "auto_on_start": True,
        "check_replies": True,
        "follow_up_days": 14,
        "notify_desktop": True,
    },
    # Ansicht: zuletzt gewaehlte Spaltenbreiten und Sortierung der Tabellen.
    "ansicht": {
        "stellen_spalten": [],
        "stellen_sortierung": {},
    },
}


def app_home() -> Path:
    """Ordner fuer Einstellungen, Datenbank und Vorlagen."""
    override = os.environ.get("AUTOAPPLICATION_HOME", "").strip()
    if override:
        return Path(override).expanduser()
    return Path.home() / APP_DIR_NAME


def config_path() -> Path:
    return app_home() / "einstellungen.json"


def database_path() -> Path:
    return app_home() / "daten.db"


def templates_path() -> Path:
    return app_home() / "vorlagen.json"


def token_path() -> Path:
    return app_home() / "outlook_token.json"


def log_path() -> Path:
    return app_home() / "autoapplication.log"


def state_path() -> Path:
    return app_home() / "zustand.json"


def _merge(base: dict[str, Any], loaded: Any) -> dict[str, Any]:
    """Standardwerte mit gespeicherten Werten zusammenfuehren."""
    result = copy.deepcopy(base)
    if not isinstance(loaded, dict):
        return result
    for key, value in loaded.items():
        if isinstance(result.get(key), dict) and isinstance(value, dict):
            result[key] = _merge(result[key], value)
        else:
            result[key] = value
    return result


class Settings:
    """Einstellungen als verschachteltes Woerterbuch mit Punktschreibweise."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else config_path()
        self.data: dict[str, Any] = copy.deepcopy(DEFAULTS)

    # ------------------------------------------------------------------
    def load(self) -> "Settings":
        try:
            raw = self.path.read_text(encoding="utf-8")
        except OSError:
            return self
        try:
            loaded = json.loads(raw)
        except ValueError as exc:
            self._keep_broken_file(exc)
            return self
        self.data = _merge(DEFAULTS, loaded)
        self._upgrade()
        return self

    def _keep_broken_file(self, reason: Exception) -> None:
        """Unlesbare Einstellungen beiseitelegen statt spaeter ueberschreiben.

        Ohne Kopie gingen Profil, Zugangsdaten und Stichworte beim naechsten
        Speichern endgueltig verloren.
        """
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = self.path.with_name(f"{self.path.stem}.defekt-{stamp}.json")
        try:
            shutil.copy2(self.path, backup)
        except OSError as exc:
            log.error("Einstellungen unlesbar, Kopie nicht moeglich: %s", exc)
            return
        log.error(
            "Einstellungen unlesbar (%s) - Kopie liegt unter %s", reason, backup
        )

    def _upgrade(self) -> None:
        """Alten Standardwert ersetzen: "acht" war nie eine Angabe des Nutzers.

        Die Jahreszahl steht in den Vorlagen; mit dem alten Vorgabewert stand
        dort eine zu kleine Zahl. Wer den Wert bewusst gesetzt hat, findet ihn
        unveraendert vor, sobald er von "acht" abweicht.
        """
        if self.text("profile.erfahrung_jahre").strip().lower() == "acht":
            self.set("profile.erfahrung_jahre", DEFAULTS["profile"]["erfahrung_jahre"])

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        temporary.replace(self.path)

    # ------------------------------------------------------------------
    def get(self, dotted: str, default: Any = None) -> Any:
        node: Any = self.data
        for part in dotted.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    def set(self, dotted: str, value: Any) -> None:
        parts = dotted.split(".")
        node = self.data
        for part in parts[:-1]:
            if not isinstance(node.get(part), dict):
                node[part] = {}
            node = node[part]
        node[parts[-1]] = value

    def text(self, dotted: str, default: str = "") -> str:
        value = self.get(dotted, default)
        return "" if value is None else str(value)

    def number(self, dotted: str, default: float = 0) -> float:
        value = self.get(dotted, default)
        try:
            return float(value)
        except (TypeError, ValueError):
            return float(default)

    def flag(self, dotted: str, default: bool = False) -> bool:
        value = self.get(dotted, default)
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in {"1", "ja", "true", "an", "yes"}

    # ------------------------------------------------------------------
    def ai_key(self) -> str:
        """Schluessel aus den Einstellungen, sonst aus der Umgebung."""
        stored = self.text("ai.api_key").strip()
        if stored:
            return stored
        names = ["AUTOAPPLICATION_AI_KEY"]
        provider = self.text("ai.provider", "openai").strip().lower()
        if provider == "groq":
            names += ["GROQ_API_KEY", "OPENAI_API_KEY"]
        elif provider == "anthropic":
            names += ["ANTHROPIC_API_KEY", "OPENAI_API_KEY"]
        else:
            names += ["OPENAI_API_KEY", "GROQ_API_KEY"]
        for name in names:
            value = os.environ.get(name, "").strip()
            if value:
                return value
        return ""

    def capabilities(self) -> dict[str, bool]:
        """Häkchen aus «Persönliches»: Ausstattung, Ausweise, Bereitschaft."""
        raw = self.get("profile.merkmale", {})
        if not isinstance(raw, dict):
            return {}
        return {str(key): bool(value) for key, value in raw.items()}

    def profile(self) -> dict[str, Any]:
        profile = self.get("profile", {})
        result: dict[str, str] = {}
        for key, value in profile.items():
            if isinstance(value, dict):
                # Häkchen (profile.merkmale) prüft der Bewerbungsreife-Check
                # über Settings.capabilities(); sie gehören nicht in den Text.
                continue
            if isinstance(value, list):
                result[key] = ", ".join(str(item) for item in value)
            else:
                result[key] = str(value or "")
        for key in ("interessen", "faehigkeiten"):
            result[key] = ", ".join(self._terms(f"profile.{key}"))
        result["sprachen"] = ", ".join(
            f"{entry['sprache']} ({entry['niveau'] or 'ohne Niveau'})"
            for entry in self.languages()
        )
        # Fuer den Briefsatz bleibt die Liste mit Sprache und Niveau erhalten.
        result["sprachen_liste"] = self.languages()
        # Die Jahre Erfahrung stehen nicht mehr von Hand im Profil: sie
        # ergeben sich aus den Zeitraeumen im Werdegang. Nur wenn dort kein
        # Zeitraum lesbar ist, gilt der gespeicherte Wert weiter.
        # «07/2019–heute» lesen Brief und KI als «seit 07/2019».
        result["werdegang"] = open_stations(result.get("werdegang", ""))
        years = experience_years(result.get("werdegang", ""))
        if years is not None:
            result["erfahrung_jahre"] = str(years)
        return result

    def search_terms(self) -> list[str]:
        value = self.get("search.queries", [])
        if isinstance(value, str):
            value = [value]
        terms = []
        for item in value or []:
            text = str(item).strip()
            if text:
                terms.append(text)
        return terms

    def excluded_terms(self) -> list[str]:
        raw = str(self.get("search.exclude", "") or "")
        return [part.strip() for part in raw.split(",") if part.strip()]

    def canton_filter(self) -> list[str]:
        raw = self.get("search.cantons", "")
        if isinstance(raw, list):
            raw = ",".join(str(item) for item in raw)
        return [part.strip() for part in str(raw).split(",") if part.strip()]

    def job_brokers(self) -> list[str]:
        """Jobvermittler aus den Einstellungen - ohne Doppel und Leerzeilen."""
        value = self.get("search.job_brokers", [])
        if isinstance(value, str):
            value = value.replace(";", "\n").replace(",", "\n").splitlines()
        names: list[str] = []
        seen: set[str] = set()
        for item in value or []:
            name = " ".join(str(item or "").split())
            key = normalize(name)
            if not name or key in seen:
                continue
            seen.add(key)
            names.append(name)
        return names

    def place_params(self) -> tuple[str, str, str]:
        place = self.text("search.place")
        code = self.text("search.place_code")
        value = self.text("search.place_value") or place
        return place, code, value

    def _terms(self, dotted: str) -> list[str]:
        """Stichwortliste aus Einstellungen lesen - Liste oder Freitext."""
        value = self.get(dotted, [])
        if isinstance(value, str):
            parts = value.replace(";", ",").splitlines()
            entries: list[str] = []
            for line in parts:
                entries.extend(line.split(","))
            return [entry.strip() for entry in entries if entry.strip()]
        return [str(entry).strip() for entry in value or [] if str(entry).strip()]

    def interests(self) -> list[str]:
        """Interessen in Stichworten - unabhaengig von den Faehigkeiten."""
        return self._terms("profile.interessen")

    def skills(self) -> list[str]:
        """Faehigkeiten in Stichworten."""
        return self._terms("profile.faehigkeiten")

    def languages(self) -> list[dict[str, str]]:
        """Sprachen mit Niveau, in der Reihenfolge der Tabelle."""
        raw = self.get("profile.sprachen", [])
        if isinstance(raw, dict):
            raw = [raw]
        if not isinstance(raw, list):
            return []
        result: list[dict[str, str]] = []
        seen: set[str] = set()
        for entry in raw:
            if isinstance(entry, dict):
                name = str(entry.get("sprache") or "").strip()
                level = str(entry.get("niveau") or "").strip()
            else:
                text = str(entry or "").strip()
                if "/" in text:
                    name, level = text.split("/", 1)
                elif "," in text:
                    name, level = text.split(",", 1)
                else:
                    name, level = text, ""
            name = " ".join(name.split())
            level = " ".join(level.split())
            key = normalize(name)
            if not name or key in seen:
                continue
            seen.add(key)
            result.append({"sprache": name, "niveau": level})
        return result

    def mail_provider(self) -> str:
        """Welche E-Mail-Anbindung genutzt wird: outlook oder none."""
        provider = self.text("mail.provider", "outlook").strip().lower()
        return provider if provider in {"outlook", "imap", "none"} else "outlook"


def ensure_home() -> Path:
    """Benutzerordner anlegen und zurueckgeben."""
    home = app_home()
    home.mkdir(parents=True, exist_ok=True)
    return home


def is_windows() -> bool:
    return sys.platform.startswith("win")
