from __future__ import annotations

from autoapplication.core.stats import effect_stats


def _row(**changes: object) -> dict[str, object]:
    row: dict[str, object] = {
        "sent_at": "2026-01-01T09:00:00",
        "status": "gesendet",
        "reply_kind": "",
        "template": "Spedition und Logistik",
        "fit_bucket": "75–100 %",
        "company": "Muster AG",
        "source": "ostjob",
    }
    row.update(changes)
    return row


def test_effect_stats_counts_replies_and_invitations() -> None:
    rows = [
        _row(reply_kind="einladung"),
        _row(reply_kind="zusage"),
        _row(reply_kind="absage"),
        _row(reply_kind="info"),
        _row(),
    ]
    stats = effect_stats(rows)
    assert stats.sent == 5
    assert stats.replies == 4
    assert stats.invitations == 2
    assert stats.unanswered == 1
    assert stats.answer_rate == 0.8
    assert stats.invitation_rate == 0.4
    assert stats.enough


def test_small_sample_is_flagged() -> None:
    stats = effect_stats([_row(reply_kind="einladung"), _row()])
    template = stats.by_template[0]
    assert template.sent == 2
    assert not template.enough
    assert "zu wenige" in template.note
    assert not stats.enough
    assert stats.min_cases == 5


def test_drafts_do_not_count_as_sent() -> None:
    stats = effect_stats(
        [
            _row(sent_at="", status="entwurf"),
            _row(sent_at="", status="gesendet"),
        ]
    )
    assert stats.sent == 1


def test_groups_follow_template_fit_and_source() -> None:
    rows = [
        _row(template="Spedition und Logistik", fit_bucket="75–100 %", source="ostjob"),
        _row(template="Administration", fit_bucket="50–74 %", source="feed"),
        _row(template="Administration", fit_bucket="50–74 %", source="feed"),
    ]
    stats = effect_stats(rows)
    assert [(item.label, item.sent) for item in stats.by_template] == [
        ("Administration", 2),
        ("Spedition und Logistik", 1),
    ]
    assert [item.label for item in stats.by_fit] == ["50–74 %", "75–100 %"]
    assert [item.label for item in stats.by_source] == ["feed", "ostjob"]
