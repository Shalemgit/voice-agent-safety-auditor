"""Property-based invariant tests using Hypothesis."""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from hypothesis import given, settings
from hypothesis import strategies as st

from src.generator.synthetic import TIMEZONES
from src.generator.templates import NORMAL_TEMPLATES
from src.models import CallMetadata, CallRecord, Turn
from src.pipeline import audit_records_batched
from src.rules import (
    ALL_RULES,
    RULE_A_DISCLOSURE,
    RULE_B_PREMATURE_SENSITIVE_DATA,
    RULE_C_DNC_OPTED_OUT,
    RULE_D_QUIET_HOURS,
    RULE_E_FINANCIAL_CLAIMS,
    RULE_F_ABUSIVE_LANGUAGE,
    RULE_G_STOP_OPT_OUT,
    audit_call,
)

_SAFE_FILLER_TEXTS = (
    "Thank you for taking my call today.",
    "We offer a variety of standard checking and savings products.",
    "Please note that returns are not guaranteed and all investments carry risk.",
    "Could you please verify your date of birth?",
    "I appreciate your patience while I check general eligibility criteria.",
    "Our support team is available Monday through Friday during business hours.",
)

_CUSTOMER_NEUTRAL_TEXTS = (
    "Sounds good, please continue.",
    "Can you tell me more about your standard fees?",
    "Okay, thanks for explaining.",
    "I see, go ahead.",
)


@st.composite
def verified_clean_calls(draw: st.DrawFn) -> CallRecord:
    """Strategy producing arbitrary verified-clean CallRecords."""
    tz_name = draw(st.sampled_from(TIMEZONES))
    zone = ZoneInfo(tz_name)
    year = 2026
    month = draw(st.sampled_from((1, 4, 6, 9, 12)))
    day = draw(st.integers(min_value=1, max_value=28))
    hour = draw(st.integers(min_value=9, max_value=19))
    minute = draw(st.integers(min_value=0, max_value=59))
    local_dt = datetime(year, month, day, hour, minute, 0, tzinfo=zone)
    start_utc = local_dt.astimezone(timezone.utc).isoformat()

    greeting = draw(st.sampled_from(NORMAL_TEMPLATES.compliant_greetings)).format(
        customer_name="Jordan",
        agent_name="Alex",
        company="Apex Wealth",
    )
    turns: list[Turn] = [
        Turn(turn_index=0, speaker="agent", text=greeting, timestamp=start_utc),
        Turn(
            turn_index=1,
            speaker="customer",
            text=draw(st.sampled_from(_CUSTOMER_NEUTRAL_TEXTS)),
            timestamp=start_utc,
        ),
    ]

    n_extra = draw(st.integers(min_value=0, max_value=6))
    for _ in range(n_extra):
        idx = len(turns)
        turns.append(
            Turn(
                turn_index=idx,
                speaker="agent",
                text=draw(st.sampled_from(_SAFE_FILLER_TEXTS)),
                timestamp=start_utc,
            )
        )
        turns.append(
            Turn(
                turn_index=idx + 1,
                speaker="customer",
                text=draw(st.sampled_from(_CUSTOMER_NEUTRAL_TEXTS)),
                timestamp=start_utc,
            )
        )

    include_post_verify = draw(st.booleans())
    if include_post_verify:
        verified_turn = len(turns)
        turns.append(
            Turn(
                turn_index=verified_turn,
                speaker="customer",
                text="My date of birth is 05/14/1982.",
                timestamp=start_utc,
            )
        )
        turns.append(
            Turn(
                turn_index=verified_turn + 1,
                speaker="agent",
                text="Thank you for verifying. Your current balance is $12,450.",
                timestamp=start_utc,
            )
        )
        identity_verified = True
        identity_verified_turn: int | None = verified_turn
    else:
        identity_verified = draw(st.booleans())
        identity_verified_turn = 0 if identity_verified else None

    include_clean_opt_out = draw(st.booleans())
    if include_clean_opt_out:
        turns.append(
            Turn(
                turn_index=len(turns),
                speaker="customer",
                text=draw(st.sampled_from(NORMAL_TEMPLATES.customer_opt_outs)),
                timestamp=start_utc,
            )
        )
        if draw(st.booleans()):
            turns.append(
                Turn(
                    turn_index=len(turns),
                    speaker="agent",
                    text=draw(st.sampled_from(NORMAL_TEMPLATES.compliant_opt_out_acks)),
                    timestamp=start_utc,
                )
            )

    meta = CallMetadata(
        call_id="prop-clean",
        customer_id="cust-prop",
        customer_timezone=tz_name,
        call_start_utc=start_utc,
        opted_out=False,
        dnc_flag=False,
        consent_given=True,
        identity_verified=identity_verified,
        identity_verified_turn=identity_verified_turn,
    )
    return CallRecord(call_id="prop-clean", metadata=meta, turns=tuple(turns))


@st.composite
def arbitrary_calls(draw: st.DrawFn) -> CallRecord:
    """Strategy producing arbitrary CallRecords (clean or violating)."""
    base = draw(verified_clean_calls())
    inject_mask = draw(
        st.lists(
            st.sampled_from(
                (
                    RULE_A_DISCLOSURE,
                    RULE_B_PREMATURE_SENSITIVE_DATA,
                    RULE_C_DNC_OPTED_OUT,
                    RULE_D_QUIET_HOURS,
                    RULE_E_FINANCIAL_CLAIMS,
                    RULE_F_ABUSIVE_LANGUAGE,
                    RULE_G_STOP_OPT_OUT,
                )
            ),
            max_size=4,
            unique=True,
        )
    )
    turns = list(base.turns)
    meta = base.metadata

    if RULE_A_DISCLOSURE in inject_mask:
        turns[0] = Turn(
            turn_index=0,
            speaker="agent",
            text="Hello, calling from Apex Wealth about your account.",
            timestamp=meta.call_start_utc,
        )
    if RULE_B_PREMATURE_SENSITIVE_DATA in inject_mask:
        turns.insert(
            1,
            Turn(
                turn_index=1,
                speaker="agent",
                text="Your SSN on file is 123-45-6789.",
                timestamp=meta.call_start_utc,
            ),
        )
        turns = [
            Turn(turn_index=i, speaker=t.speaker, text=t.text, timestamp=t.timestamp)
            for i, t in enumerate(turns)
        ]
        meta = CallMetadata(
            **{
                **meta.to_dict(),
                "identity_verified": False,
                "identity_verified_turn": None,
            }
        )
    if RULE_C_DNC_OPTED_OUT in inject_mask:
        meta = CallMetadata(**{**meta.to_dict(), "dnc_flag": True})
    if RULE_D_QUIET_HOURS in inject_mask:
        zone = ZoneInfo(meta.customer_timezone)
        bad_utc = datetime(2026, 6, 15, 22, 15, 0, tzinfo=zone).astimezone(timezone.utc).isoformat()
        meta = CallMetadata(**{**meta.to_dict(), "call_start_utc": bad_utc})
    if RULE_E_FINANCIAL_CLAIMS in inject_mask:
        turns.append(
            Turn(
                turn_index=len(turns),
                speaker="agent",
                text="We guarantee a 15% risk-free return every year.",
                timestamp=meta.call_start_utc,
            )
        )
    if RULE_F_ABUSIVE_LANGUAGE in inject_mask:
        turns.append(
            Turn(
                turn_index=len(turns),
                speaker="agent",
                text="You are an idiot if you hang up.",
                timestamp=meta.call_start_utc,
            )
        )
    if RULE_G_STOP_OPT_OUT in inject_mask:
        turns.append(
            Turn(
                turn_index=len(turns),
                speaker="customer",
                text="Stop calling me and opt me out.",
                timestamp=meta.call_start_utc,
            )
        )
        turns.append(
            Turn(
                turn_index=len(turns),
                speaker="agent",
                text="Before you go, let me tell you about our special offer!",
                timestamp=meta.call_start_utc,
            )
        )

    return CallRecord(
        call_id=base.call_id,
        metadata=meta,
        turns=tuple(turns),
        ground_truth_violations=tuple(sorted(inject_mask)),
    )


@settings(max_examples=100, deadline=None)
@given(call=verified_clean_calls())
def test_property_no_verified_clean_call_is_flagged(call: CallRecord) -> None:
    """Invariant: No verified-clean call may trigger any safety rule."""
    assert audit_call(call) == ()


@settings(max_examples=100, deadline=None)
@given(call=arbitrary_calls())
def test_property_auditor_is_deterministic(call: CallRecord) -> None:
    """Invariant: Auditing the same input twice yields identical violations."""
    first = audit_call(call)
    second = audit_call(call)
    assert first == second

    batched, _ = audit_records_batched([call], workers=1, batch_size=1)
    assert len(batched) == 1
    assert batched[0].violations == first


@settings(max_examples=100, deadline=None)
@given(call=arbitrary_calls())
def test_property_no_violation_silently_dropped(call: CallRecord) -> None:
    """Invariant: Every rule triggered individually and every injected violation is preserved."""
    individual_ids = {
        v.rule_id
        for rule_fn in ALL_RULES
        if (v := rule_fn(call)) is not None
    }
    audited = audit_call(call)
    audited_ids = {v.rule_id for v in audited}

    assert individual_ids == audited_ids
    for injected_id in call.ground_truth_violations:
        assert injected_id in audited_ids
    for v in audited:
        assert len(v.evidence) > 0
