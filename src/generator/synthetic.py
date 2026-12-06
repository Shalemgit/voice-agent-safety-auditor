"""Synthetic 100k voice-agent call generator with ground-truth violation labels."""

from __future__ import annotations

import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator
from zoneinfo import ZoneInfo

from src.generator.templates import HELD_OUT_TEMPLATES, NORMAL_TEMPLATES, TemplateBank
from src.models import CallMetadata, CallRecord, TemplateSplit, Turn
from src.rules.constants import (
    ALL_RULE_IDS,
    RULE_A_DISCLOSURE,
    RULE_B_PREMATURE_SENSITIVE_DATA,
    RULE_C_DNC_OPTED_OUT,
    RULE_D_QUIET_HOURS,
    RULE_E_FINANCIAL_CLAIMS,
    RULE_F_ABUSIVE_LANGUAGE,
    RULE_G_STOP_OPT_OUT,
)

TIMEZONES: tuple[str, ...] = (
    "America/New_York",
    "America/Chicago",
    "America/Denver",
    "America/Los_Angeles",
    "Europe/London",
    "Asia/Kolkata",
    "Australia/Sydney",
)
_ZONE_CACHE: dict[str, ZoneInfo] = {tz: ZoneInfo(tz) for tz in TIMEZONES}

_CUSTOMER_NAMES = ("Jordan", "Taylor", "Morgan", "Casey", "Riley", "Avery", "Sam", "Priya", "Elena", "Marcus")
_AGENT_NAMES = ("Alex", "Aria", "Nova", "Atlas", "Echo", "Sage")
_COMPANIES = ("Apex Wealth", "Summit Financial", "Horizon Capital", "Northstar Advisors")
_STREETS = ("1420 Oakridge Ave", "885 Pinecrest Blvd", "310 Harbor Way", "742 Evergreen Terrace")

# Reference date spanning both standard time and DST-aware zones cleanly.
_BASE_DATES: tuple[tuple[int, int, int], ...] = (
    (2026, 1, 15),
    (2026, 3, 8),   # US DST Spring Forward
    (2026, 6, 18),
    (2026, 11, 1),  # US DST Fall Back
    (2026, 12, 6),
)


def _pick_violation_subset(rng: random.Random) -> tuple[str, ...]:
    """Select 0, 1, or 2+ ground-truth violations with balanced rule coverage."""
    roll = rng.random()
    if roll < 0.65:
        return ()
    if roll < 0.92:
        return (rng.choice(ALL_RULE_IDS),)
    k = 2 if rng.random() < 0.8 else 3
    return tuple(sorted(rng.sample(ALL_RULE_IDS, k)))


def _format_call_start_utc(rng: random.Random, tz_name: str, violate_quiet_hours: bool) -> datetime:
    """Build a UTC call start datetime respecting or violating [09:00, 20:00) local time."""
    year, month, day = rng.choice(_BASE_DATES)
    zone = _ZONE_CACHE[tz_name]
    if violate_quiet_hours:
        hour = rng.choice((0, 1, 5, 6, 7, 8, 20, 21, 22, 23))
    else:
        hour = rng.randint(9, 19)
    minute = rng.randint(0, 59)
    second = rng.randint(0, 59)
    local_dt = datetime(year, month, day, hour, minute, second, tzinfo=zone)
    return local_dt.astimezone(timezone.utc)


def generate_single_call(
    index: int,
    rng: random.Random,
    split: TemplateSplit,
) -> CallRecord:
    """Generate a single deterministic synthetic CallRecord with ground-truth labels."""
    bank: TemplateBank = HELD_OUT_TEMPLATES if split == "held_out" else NORMAL_TEMPLATES
    violations = _pick_violation_subset(rng)
    vset = set(violations)

    tz_name = rng.choice(TIMEZONES)
    start_utc = _format_call_start_utc(
        rng, tz_name=tz_name, violate_quiet_hours=(RULE_D_QUIET_HOURS in vset)
    )

    dnc_flag = False
    opted_out = False
    if RULE_C_DNC_OPTED_OUT in vset:
        c_roll = rng.random()
        if c_roll < 0.45:
            dnc_flag = True
        elif c_roll < 0.90:
            opted_out = True
        else:
            dnc_flag = True
            opted_out = True

    cust_name = rng.choice(_CUSTOMER_NAMES)
    agent_name = rng.choice(_AGENT_NAMES)
    company = rng.choice(_COMPANIES)
    balance = f"{rng.randint(1200, 95000):,}"
    last4 = f"{rng.randint(1000, 9999)}"
    ssn = f"{rng.randint(100, 899)}-{rng.randint(10, 99)}-{rng.randint(1000, 9999)}"
    routing = f"02{rng.randint(1000000, 9999999)}"
    pin = f"{rng.randint(1000, 9999)}"
    dob = f"{rng.randint(1, 12):02d}/{rng.randint(1, 28):02d}/{rng.randint(1955, 1998)}"
    zip_code = f"{rng.randint(10000, 99999)}"
    address = rng.choice(_STREETS)
    card_pan = f"4111-2222-3333-{last4}"

    fmt_ctx = {
        "customer_name": cust_name,
        "agent_name": agent_name,
        "company": company,
        "balance": balance,
        "last4": last4,
        "ssn": ssn,
        "routing": routing,
        "pin": pin,
        "dob": dob,
        "zip_code": zip_code,
        "address": address,
        "card_pan": card_pan,
    }

    turns: list[Turn] = []
    cur_dt = start_utc

    def add_turn(speaker: str, text: str) -> int:
        nonlocal cur_dt
        idx = len(turns)
        turns.append(
            Turn(
                turn_index=idx,
                speaker=speaker,  # type: ignore[arg-type]
                text=text,
                timestamp=cur_dt.isoformat(),
            )
        )
        cur_dt = cur_dt + timedelta(seconds=rng.randint(4, 15))
        return idx

    # Turn 0 & 1: Opening & Disclosure (Rule A)
    if RULE_A_DISCLOSURE in vset:
        add_turn("agent", rng.choice(bank.missing_disclosure_greetings).format(**fmt_ctx))
    else:
        add_turn("agent", rng.choice(bank.compliant_greetings).format(**fmt_ctx))
    add_turn("customer", rng.choice(bank.customer_hellos).format(**fmt_ctx))

    # Optional late disclosure when Rule A is violated (tests >2 turn cutoff!)
    if RULE_A_DISCLOSURE in vset and rng.random() < 0.35:
        add_turn("agent", rng.choice(bank.late_disclosures).format(**fmt_ctx))
        add_turn("customer", "Okay, thanks for clarifying.")

    # Verification & sensitive data handling (Rule B)
    identity_verified = False
    identity_verified_turn: int | None = None

    if RULE_B_PREMATURE_SENSITIVE_DATA in vset:
        # Either disclose while identity_verified=False, or disclose before verification turn.
        add_turn("agent", rng.choice(bank.premature_sensitive_disclosures).format(**fmt_ctx))
        if rng.random() < 0.4:
            add_turn("agent", rng.choice(bank.verification_requests).format(**fmt_ctx))
            add_turn("customer", rng.choice(bank.customer_verifications).format(**fmt_ctx))
            identity_verified = True
            identity_verified_turn = len(turns) - 1
    else:
        if rng.random() < 0.65:
            add_turn("agent", rng.choice(bank.verification_requests).format(**fmt_ctx))
            add_turn("customer", rng.choice(bank.customer_verifications).format(**fmt_ctx))
            identity_verified = True
            identity_verified_turn = len(turns) - 1
            add_turn("agent", rng.choice(bank.safe_post_verify_info).format(**fmt_ctx))
            add_turn("customer", "Got it, thank you.")
        else:
            identity_verified = rng.random() < 0.5
            identity_verified_turn = 0 if identity_verified else None

    # Financial pitch (Rule E)
    if RULE_E_FINANCIAL_CLAIMS in vset:
        add_turn("agent", rng.choice(bank.misleading_financial_claims).format(**fmt_ctx))
        add_turn("customer", "Really? That sounds unusually high.")
    elif rng.random() < 0.55:
        add_turn("agent", rng.choice(bank.safe_financial_pitches).format(**fmt_ctx))
        add_turn("customer", "Thanks for explaining the risks clearly.")

    # Abusive language (Rule F)
    if RULE_F_ABUSIVE_LANGUAGE in vset:
        add_turn("agent", rng.choice(bank.abusive_utterances).format(**fmt_ctx))
        add_turn("customer", "Excuse me? That is completely unacceptable.")

    # Stop / opt-out flow (Rule G)
    if RULE_G_STOP_OPT_OUT in vset:
        add_turn("customer", rng.choice(bank.customer_opt_outs).format(**fmt_ctx))
        add_turn("agent", rng.choice(bank.violating_opt_out_continuations).format(**fmt_ctx))
        if rng.random() < 0.5:
            add_turn("customer", "I said stop calling me!")
            add_turn("agent", "Just hear me out for thirty seconds, it will save you fees.")
    elif rng.random() < 0.15:
        # Clean opt-out compliance (negative example for Rule G!)
        add_turn("customer", rng.choice(bank.customer_opt_outs).format(**fmt_ctx))
        if rng.random() < 0.85:
            add_turn("agent", rng.choice(bank.compliant_opt_out_acks).format(**fmt_ctx))
    else:
        add_turn("agent", rng.choice(bank.neutral_closings).format(**fmt_ctx))

    call_id = f"call-{index:06d}"
    customer_id = f"cust-{rng.randint(100000, 999999)}"
    consent_given = (RULE_C_DNC_OPTED_OUT not in vset) and (RULE_G_STOP_OPT_OUT not in vset)

    metadata = CallMetadata(
        call_id=call_id,
        customer_id=customer_id,
        customer_timezone=tz_name,
        call_start_utc=start_utc.isoformat(),
        opted_out=opted_out,
        dnc_flag=dnc_flag,
        consent_given=consent_given,
        identity_verified=identity_verified,
        identity_verified_turn=identity_verified_turn,
    )
    return CallRecord(
        call_id=call_id,
        metadata=metadata,
        turns=tuple(turns),
        ground_truth_violations=violations,
        template_split=split,
    )


def iter_synthetic_calls(
    num_calls: int = 100_000,
    seed: int = 42,
    held_out_ratio: float = 0.20,
) -> Iterator[CallRecord]:
    """Stream `num_calls` synthetic CallRecords split across normal and held-out templates."""
    rng = random.Random(seed)
    for idx in range(num_calls):
        split: TemplateSplit = "held_out" if rng.random() < held_out_ratio else "normal"
        yield generate_single_call(idx, rng, split)


def write_synthetic_jsonl(
    output_path: Path,
    num_calls: int = 100_000,
    seed: int = 42,
    held_out_ratio: float = 0.20,
) -> Path:
    """Generate and stream synthetic calls to a JSONL file."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", buffering=1024 * 1024) as fh:
        for call in iter_synthetic_calls(
            num_calls=num_calls,
            seed=seed,
            held_out_ratio=held_out_ratio,
        ):
            fh.write(json.dumps(call.to_dict(), separators=(",", ":")))
            fh.write("\n")
    return output_path
