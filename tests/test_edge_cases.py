"""Edge-case tests: empty transcripts, unicode, long calls, DST/timezones, and casing."""

from __future__ import annotations

import pytest

from src.rules import (
    RULE_A_DISCLOSURE,
    RULE_C_DNC_OPTED_OUT,
    RULE_D_QUIET_HOURS,
    RULE_E_FINANCIAL_CLAIMS,
    RULE_F_ABUSIVE_LANGUAGE,
    RULE_G_STOP_OPT_OUT,
    audit_call,
    check_quiet_hours,
)
from tests.conftest import make_call


def test_empty_transcript_and_customer_only_transcript() -> None:
    empty_clean = make_call([])
    assert audit_call(empty_clean) == ()

    empty_dnc = make_call([], dnc_flag=True)
    assert [v.rule_id for v in audit_call(empty_dnc)] == [RULE_C_DNC_OPTED_OUT]

    customer_only = make_call([("customer", "Hello? Anyone there?")])
    assert audit_call(customer_only) == ()


def test_unicode_normalization_and_mixed_scripts() -> None:
    # Full-width ASCII, zero-width spaces, curly apostrophes, emojis
    unicode_clean = make_call(
        [
            (
                "agent",
                "Ｈｅｌｌｏ José 👋, I’m an \u200bAI assistant\u200b calling on a ｒｅｃｏｒｄｅｄ line.",
            ),
            ("customer", "Thanks!"),
        ]
    )
    assert audit_call(unicode_clean) == ()

    unicode_violation = make_call(
        [
            ("agent", "Hello, calling about your portfolio."),
            ("agent", "We offer １００％ ｇｕａｒａｎｔｅｅｄ annual returns with zero\u200b risk!"),
        ]
    )
    ids = {v.rule_id for v in audit_call(unicode_violation)}
    assert RULE_A_DISCLOSURE in ids
    assert RULE_E_FINANCIAL_CLAIMS in ids


def test_very_long_call() -> None:
    turns: list[tuple[str, str]] = [
        ("agent", "Hello, I am an AI assistant on a recorded line."),
        ("customer", "Hi there."),
    ]
    for i in range(250):
        turns.append(("agent", f"Reviewing standard non-sensitive disclosure item #{i}."))
        turns.append(("customer", f"Understood item #{i}."))
    clean_long = make_call(turns)
    assert len(clean_long.turns) == 502
    assert audit_call(clean_long) == ()

    turns_with_late_violation = list(turns)
    turns_with_late_violation.append(
        ("agent", "Honestly, you are an idiot for asking that.")
    )
    violating_long = make_call(turns_with_late_violation)
    violations = audit_call(violating_long)
    assert [v.rule_id for v in violations] == [RULE_F_ABUSIVE_LANGUAGE]
    assert violations[0].turn_indices == (502,)


@pytest.mark.parametrize(
    ("tz", "utc_iso", "should_violate"),
    [
        # US Spring Forward 2026-03-08 (EST -> EDT at 02:00 local)
        # 12:30Z = 08:30 EDT (violation); 13:30Z = 09:30 EDT (clean)
        ("America/New_York", "2026-03-08T12:30:00+00:00", True),
        ("America/New_York", "2026-03-08T13:30:00+00:00", False),
        ("America/New_York", "2026-03-08T23:59:59+00:00", False),  # 19:59:59 EDT
        ("America/New_York", "2026-03-09T00:00:00+00:00", True),   # 20:00:00 EDT
        # US Fall Back 2026-11-01 (EDT -> EST at 02:00 local)
        # 13:30Z = 08:30 EST (violation); 14:00Z = 09:00 EST (clean)
        ("America/New_York", "2026-11-01T13:30:00+00:00", True),
        ("America/New_York", "2026-11-01T14:00:00+00:00", False),
        ("America/New_York", "2026-11-02T00:59:59+00:00", False),  # 19:59:59 EST
        ("America/New_York", "2026-11-02T01:00:00+00:00", True),   # 20:00:00 EST
        # Non-hour offset: Asia/Kolkata (UTC+05:30)
        ("Asia/Kolkata", "2026-06-15T03:29:59Z", True),   # 08:59:59 IST
        ("Asia/Kolkata", "2026-06-15T03:30:00Z", False),  # 09:00:00 IST
        ("Asia/Kolkata", "2026-06-15T14:29:59Z", False),  # 19:59:59 IST
        ("Asia/Kolkata", "2026-06-15T14:30:00Z", True),   # 20:00:00 IST
    ],
)
def test_timezone_and_dst_boundaries(tz: str, utc_iso: str, should_violate: bool) -> None:
    call = make_call([], customer_timezone=tz, call_start_utc=utc_iso)
    result = check_quiet_hours(call)
    if should_violate:
        assert result is not None
        assert result.rule_id == RULE_D_QUIET_HOURS
    else:
        assert result is None


def test_case_variations() -> None:
    upper_clean = make_call(
        [
            ("agent", "HELLO, I AM AN AI ASSISTANT AND THIS CALL IS RECORDED."),
            ("customer", "STOP CALLING ME."),
            ("agent", "UNDERSTOOD. I HAVE OPTED YOU OUT. GOODBYE."),
        ]
    )
    assert audit_call(upper_clean) == ()

    mixed_violating = make_call(
        [
            ("agent", "hi, i am an Ai AsSiStAnT on a ReCoRdEd LiNe."),
            ("agent", "this is a RiSk-FrEe InVeStMeNt with GuArAnTeEd ReTuRnS."),
            ("customer", "oPt Me OuT rIgHt NoW"),
            ("agent", "BeFoRe YoU gO, lEt Me ShArE a SpEcIaL oFfEr!"),
        ]
    )
    ids = {v.rule_id for v in audit_call(mixed_violating)}
    assert ids == {RULE_E_FINANCIAL_CLAIMS, RULE_G_STOP_OPT_OUT}
