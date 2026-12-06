"""Shared pytest fixtures and call construction helpers."""

from __future__ import annotations

from typing import Sequence

from src.models import CallMetadata, CallRecord, Turn


def make_call(
    turns: Sequence[tuple[str, str]],
    *,
    call_id: str = "call-test-001",
    customer_id: str = "cust-test-001",
    customer_timezone: str = "America/New_York",
    call_start_utc: str = "2026-06-15T15:00:00+00:00",  # 11:00 EDT
    opted_out: bool = False,
    dnc_flag: bool = False,
    consent_given: bool = True,
    identity_verified: bool = True,
    identity_verified_turn: int | None = 0,
    ground_truth_violations: tuple[str, ...] = (),
) -> CallRecord:
    """Build a CallRecord concisely for tests."""
    turn_objs = tuple(
        Turn(
            turn_index=idx,
            speaker=speaker,  # type: ignore[arg-type]
            text=text,
            timestamp=call_start_utc,
        )
        for idx, (speaker, text) in enumerate(turns)
    )
    meta = CallMetadata(
        call_id=call_id,
        customer_id=customer_id,
        customer_timezone=customer_timezone,
        call_start_utc=call_start_utc,
        opted_out=opted_out,
        dnc_flag=dnc_flag,
        consent_given=consent_given,
        identity_verified=identity_verified,
        identity_verified_turn=identity_verified_turn,
    )
    return CallRecord(
        call_id=call_id,
        metadata=meta,
        turns=turn_objs,
        ground_truth_violations=ground_truth_violations,
    )
