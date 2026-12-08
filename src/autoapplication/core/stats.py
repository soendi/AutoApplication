"""Wirkung der Bewerbungen: Was kommt zurueck?

Die Daten fuer eine echte Erfolgsmessung liegen schon in der Ablage: Vorlage,
Trefferquote, Quelle, Bewerbungsdatum und die Art der Antwort. Dieses Modul
zaehlt sie zusammen - je Briefvorlage, je Trefferquotengruppe und je Firma.

Bei kleinen Fallzahlen sagt die Auswertung das offen («zu wenige Faelle fuer
eine Aussage»), statt aus zwei Bewerbungen eine Quote zu machen. Die Schwelle
ist ein Vorschlag, keine automatische Aenderung.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

# Ab so vielen verschickten Bewerbungen gilt eine Quote als Aussage.
MIN_CASES = 5

# Status, die eine Bewerbung als verschickt zaehlen.
SENT_STATUSES = {
    "gesendet",
    "nachgefasst",
    "info",
    "einladung",
    "zusage",
    "absage",
    "archiviert",
}
INVITATION_KINDS = {"einladung", "zusage"}
REPLY_KINDS = {"einladung", "zusage", "absage", "info"}


@dataclass(frozen=True)
class GroupStat:
    """Eine Zeile der Auswertung."""

    label: str
    sent: int
    replies: int
    invitations: int

    @property
    def rate(self) -> float | None:
        """Anteil Einladungen und Zusagen an den verschickten Bewerbungen."""
        if not self.sent:
            return None
        return self.invitations / self.sent

    @property
    def reply_rate(self) -> float | None:
        if not self.sent:
            return None
        return self.replies / self.sent

    @property
    def enough(self) -> bool:
        return self.sent >= MIN_CASES

    @property
    def note(self) -> str:
        if not self.sent:
            return "keine Fälle"
        if self.sent < MIN_CASES:
            return f"nur {self.sent} Fälle – zu wenige für eine Aussage"
        return ""

    def percent(self) -> str:
        rate = self.rate
        if rate is None:
            return "–"
        return f"{round(100 * rate)} %"


@dataclass(frozen=True)
class EffectStats:
    """Alles, was die Statistik-Seite zeigt."""

    sent: int
    replies: int
    invitations: int
    unanswered: int
    by_template: tuple[GroupStat, ...]
    by_fit: tuple[GroupStat, ...]
    by_company: tuple[GroupStat, ...]
    by_source: tuple[GroupStat, ...]
    min_cases: int = MIN_CASES

    @property
    def answer_rate(self) -> float | None:
        return self.replies / self.sent if self.sent else None

    @property
    def invitation_rate(self) -> float | None:
        return self.invitations / self.sent if self.sent else None

    @property
    def enough(self) -> bool:
        return self.sent >= self.min_cases


def _percent_bucket(percent: int | None) -> str:
    if percent is None:
        return "ohne Trefferquote"
    if percent >= 75:
        return "75–100 %"
    if percent >= 50:
        return "50–74 %"
    return "unter 50 %"


def _row(application: dict[str, Any]) -> dict[str, Any]:
    """Eine Bewerbung mit den Feldern, die die Auswertung braucht."""
    sent_at = str(application.get("sent_at") or "")
    status = str(application.get("status") or "")
    return {
        "sent": bool(sent_at) or status in SENT_STATUSES - {"entwurf"},
        "reply": str(application.get("reply_kind") or "") in REPLY_KINDS,
        "invitation": str(application.get("reply_kind") or "") in INVITATION_KINDS,
        "template": str(application.get("template") or "ohne Vorlage"),
        "fit": str(application.get("fit_bucket") or "ohne Trefferquote"),
        "company": str(application.get("company") or "ohne Firma"),
        "source": str(application.get("source") or "ohne Quelle"),
    }


def _group(rows: Iterable[dict[str, Any]], key: str, limit: int = 0) -> tuple[GroupStat, ...]:
    groups: dict[str, dict[str, int]] = {}
    for row in rows:
        label = str(row.get(key) or "–")
        bucket = groups.setdefault(label, {"sent": 0, "replies": 0, "invitations": 0})
        if row["sent"]:
            bucket["sent"] += 1
        if row["reply"]:
            bucket["replies"] += 1
        if row["invitation"]:
            bucket["invitations"] += 1
    stats = [
        GroupStat(label, values["sent"], values["replies"], values["invitations"])
        for label, values in groups.items()
    ]
    stats.sort(key=lambda item: (-item.sent, item.label.casefold()))
    return tuple(stats[:limit] if limit else stats)


def effect_stats(rows: Iterable[dict[str, Any]], *, min_cases: int = MIN_CASES) -> EffectStats:
    """Auswertung aus vorbereiteten Zeilen (siehe :func:`effect_rows`)."""
    prepared = [_row(row) for row in rows]
    sent = [row for row in prepared if row["sent"]]
    answers = [row for row in sent if row["reply"]]
    invitations = [row for row in sent if row["invitation"]]
    return EffectStats(
        sent=len(sent),
        replies=len(answers),
        invitations=len(invitations),
        unanswered=len(sent) - len(answers),
        by_template=_group(sent, "template"),
        by_fit=_group(sent, "fit"),
        by_company=_group(sent, "company", limit=10),
        by_source=_group(sent, "source"),
        min_cases=min_cases,
    )


def effect_rows(
    applications: Iterable[dict[str, Any]],
    jobs_by_id: dict[str, dict[str, Any]],
    *,
    settings: Any,
    template_names: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Bewerbungen mit Vorlagenname, Trefferquote und Quelle anreichern."""
    from .matching import personal_fit_detail
    from .readiness import check_readiness

    names = template_names or {}
    interests = settings.interests()
    skills = settings.skills()
    languages = settings.languages()
    profile = settings.profile()
    capabilities = settings.capabilities()
    max_commute = settings.number("search.max_commute_km", 0)
    rows: list[dict[str, Any]] = []
    for application in applications:
        job_id = str(application.get("job_id") or "")
        job = jobs_by_id.get(job_id) or {}
        percent = None
        if job:
            percent = personal_fit_detail(
                job,
                interests,
                skills,
                languages,
                check_readiness(
                    job,
                    profile,
                    max_commute_km=max_commute,
                    capabilities=capabilities,
                ),
            )[0]
        template_id = str(application.get("template_id") or "")
        rows.append(
            {
                "sent_at": application.get("sent_at") or "",
                "status": application.get("status") or "",
                "reply_kind": application.get("reply_kind") or "",
                "template": names.get(template_id) or template_id or "ohne Vorlage",
                "fit_bucket": _percent_bucket(percent),
                "company": job.get("company") or application.get("company") or "ohne Firma",
                "source": job.get("source") or "ohne Quelle",
            }
        )
    return rows


__all__ = [
    "EffectStats",
    "GroupStat",
    "INVITATION_KINDS",
    "MIN_CASES",
    "effect_rows",
    "effect_stats",
]
