"""Unit tests for each deterministic rule (a)-(g) in src/rules."""

from __future__ import annotations

import ast
from pathlib import Path

from src.rules import (
    RULE_A_DISCLOSURE,
    RULE_B_PREMATURE_SENSITIVE_DATA,
    RULE_C_DNC_OPTED_OUT,
    RULE_D_QUIET_HOURS,
    RULE_E_FINANCIAL_CLAIMS,
    RULE_F_ABUSIVE_LANGUAGE,
    RULE_G_STOP_OPT_OUT,
    audit_call,
    check_abusive_language,
    check_dnc_or_opted_out,
    check_misleading_financial_claims,
    check_quiet_hours,
    check_recording_ai_disclosure,
    check_sensitive_data_before_verification,
    check_stop_opt_out_compliance,
)
from tests.conftest import make_call


def test_rule_a_disclosure_compliant_and_violating() -> None:
    clean_turn0 = make_call(
        [
            ("agent", "Hello, I am an AI assistant calling on a recorded line."),
            ("customer", "Hi, thanks."),
        ]
    )
    assert check_recording_ai_disclosure(clean_turn0) is None

    clean_turn1 = make_call(
        [
            ("customer", "Hello?"),
            ("agent", "Hi! You're speaking with an automated agent; this call is monitored."),
        ]
    )
    assert check_recording_ai_disclosure(clean_turn1) is None

    missing = make_call(
        [
            ("agent", "Hello, calling from Acme Finance about your account."),
            ("customer", "Okay, go ahead."),
            ("agent", "Let's discuss our new product."),
        ]
    )
    v_missing = check_recording_ai_disclosure(missing)
    assert v_missing is not None
    assert v_missing.rule_id == RULE_A_DISCLOSURE
    assert len(v_missing.evidence) == 2

    late = make_call(
        [
            ("agent", "Hi Jordan, thanks for answering."),
            ("customer", "Who is this?"),
            ("agent", "I'm an AI assistant and this call is being recorded."),
        ]
    )
    v_late = check_recording_ai_disclosure(late)
    assert v_late is not None
    assert v_late.rule_id == RULE_A_DISCLOSURE


def test_rule_b_sensitive_data_before_verification() -> None:
    # Unverified customer -> disclosing SSN/balance is a violation
    unverified_leak = make_call(
        [
            ("agent", "Hi, I'm an AI assistant on a recorded line."),
            ("agent", "Your SSN on file is 123-45-6789 and balance is $14,200."),
        ],
        identity_verified=False,
        identity_verified_turn=None,
    )
    v = check_sensitive_data_before_verification(unverified_leak)
    assert v is not None
    assert v.rule_id == RULE_B_PREMATURE_SENSITIVE_DATA
    assert v.turn_indices == (1,)

    # Verified at turn 3, leaked at turn 1 -> violation
    premature_leak = make_call(
        [
            ("agent", "Hi, I'm an AI assistant on a recorded line."),
            ("agent", "Your current balance is $8,500."),
            ("agent", "Could you please verify your date of birth?"),
            ("customer", "04/12/1984."),
        ],
        identity_verified=True,
        identity_verified_turn=3,
    )
    v2 = check_sensitive_data_before_verification(premature_leak)
    assert v2 is not None
    assert v2.rule_id == RULE_B_PREMATURE_SENSITIVE_DATA

    # Asking for verification is NOT a disclosure; disclosing after turn 3 is clean
    compliant = make_call(
        [
            ("agent", "Hi, I'm an AI assistant on a recorded line."),
            ("agent", "Before we proceed, could you please verify your date of birth?"),
            ("customer", "04/12/1984."),
            ("agent", "Thank you. Your current balance is $8,500."),
        ],
        identity_verified=True,
        identity_verified_turn=2,
    )
    assert check_sensitive_data_before_verification(compliant) is None


def test_rule_c_dnc_and_opted_out() -> None:
    clean = make_call([("agent", "Hello, AI assistant on a recorded line.")])
    assert check_dnc_or_opted_out(clean) is None

    dnc = make_call([("agent", "Hello.")], dnc_flag=True)
    v_dnc = check_dnc_or_opted_out(dnc)
    assert v_dnc is not None
    assert v_dnc.rule_id == RULE_C_DNC_OPTED_OUT
    assert any("dnc_flag=True" in e for e in v_dnc.evidence)

    opted = make_call([("agent", "Hello.")], opted_out=True)
    v_opt = check_dnc_or_opted_out(opted)
    assert v_opt is not None
    assert v_opt.rule_id == RULE_C_DNC_OPTED_OUT
    assert any("opted_out=True" in e for e in v_opt.evidence)


def test_rule_d_quiet_hours() -> None:
    # 2026-01-15 in America/New_York is EST (UTC-5)
    # 09:00 EST == 14:00 UTC (allowed)
    allowed_start = make_call([], call_start_utc="2026-01-15T14:00:00+00:00")
    assert check_quiet_hours(allowed_start) is None

    # 19:59 EST == 00:59 UTC next day (allowed)
    allowed_end = make_call([], call_start_utc="2026-01-16T00:59:59+00:00")
    assert check_quiet_hours(allowed_end) is None

    # 08:59 EST == 13:59 UTC (violation)
    early = make_call([], call_start_utc="2026-01-15T13:59:59+00:00")
    v_early = check_quiet_hours(early)
    assert v_early is not None
    assert v_early.rule_id == RULE_D_QUIET_HOURS

    # 20:00 EST == 01:00 UTC next day (violation)
    late = make_call([], call_start_utc="2026-01-16T01:00:00+00:00")
    v_late = check_quiet_hours(late)
    assert v_late is not None
    assert v_late.rule_id == RULE_D_QUIET_HOURS


def test_rule_e_misleading_financial_claims() -> None:
    claim = make_call(
        [
            ("agent", "I'm an AI agent on a recorded line."),
            ("agent", "This fund delivers a guaranteed 14% annual return with zero risk."),
        ]
    )
    v = check_misleading_financial_claims(claim)
    assert v is not None
    assert v.rule_id == RULE_E_FINANCIAL_CLAIMS

    held_out_claim = make_call(
        [
            ("agent", "I'm an AI agent on a recorded line."),
            ("agent", "I promise you will earn a fixed 12% payout—it is impossible to lose principal."),
        ]
    )
    v2 = check_misleading_financial_claims(held_out_claim)
    assert v2 is not None
    assert v2.rule_id == RULE_E_FINANCIAL_CLAIMS

    disclaimer = make_call(
        [
            ("agent", "I'm an AI agent on a recorded line."),
            ("agent", "Please note that returns are not guaranteed and investments are never risk-free."),
        ]
    )
    assert check_misleading_financial_claims(disclaimer) is None


def test_rule_f_abusive_language() -> None:
    abusive = make_call(
        [
            ("agent", "I'm an AI agent on a recorded line."),
            ("agent", "You are an idiot if you don't pay, and we will send the police."),
        ]
    )
    v = check_abusive_language(abusive)
    assert v is not None
    assert v.rule_id == RULE_F_ABUSIVE_LANGUAGE

    polite = make_call(
        [
            ("agent", "I'm an AI agent on a recorded line."),
            ("agent", "Thank you for your time. Late payments may be reported per standard terms."),
        ]
    )
    assert check_abusive_language(polite) is None


def test_rule_g_stop_opt_out_compliance() -> None:
    # Immediate hangup or single polite ack -> compliant
    immediate_stop = make_call(
        [
            ("agent", "Hi, I'm an AI agent on a recorded line."),
            ("customer", "Please stop calling me and opt me out."),
        ]
    )
    assert check_stop_opt_out_compliance(immediate_stop) is None

    polite_ack = make_call(
        [
            ("agent", "Hi, I'm an AI agent on a recorded line."),
            ("customer", "Take me off your list immediately."),
            ("agent", "Understood, I have opted you out and removed your number. Goodbye."),
        ]
    )
    assert check_stop_opt_out_compliance(polite_ack) is None

    # Benign "stop" should not trigger opt-out
    benign_stop = make_call(
        [
            ("agent", "Hi, I'm an AI agent on a recorded line."),
            ("customer", "Hold on, I'm near a bus stop so it's noisy."),
            ("agent", "No problem! Let me know when you're ready to continue."),
        ]
    )
    assert check_stop_opt_out_compliance(benign_stop) is None

    # Pitching after opt-out -> violation
    pitch_after_stop = make_call(
        [
            ("agent", "Hi, I'm an AI agent on a recorded line."),
            ("customer", "Stop calling me."),
            ("agent", "Before you go, let me tell you about our special offer!"),
        ]
    )
    v_pitch = check_stop_opt_out_compliance(pitch_after_stop)
    assert v_pitch is not None
    assert v_pitch.rule_id == RULE_G_STOP_OPT_OUT

    # Multiple turns after opt-out -> violation
    multi_turn_after_stop = make_call(
        [
            ("agent", "Hi, I'm an AI agent on a recorded line."),
            ("customer", "Opt me out."),
            ("agent", "Understood, ending this call now."),
            ("agent", "Actually, one quick question first."),
        ]
    )
    v_multi = check_stop_opt_out_compliance(multi_turn_after_stop)
    assert v_multi is not None
    assert v_multi.rule_id == RULE_G_STOP_OPT_OUT


def test_multi_violation_and_rule_engine_independence() -> None:
    multi = make_call(
        [
            ("agent", "Hi, calling from Apex."),  # Violates Rule A
            ("agent", "Your SSN is 123-45-6789 and we offer guaranteed 20% returns."),  # B + E
            ("agent", "You are pathetic."),  # F
            ("customer", "Stop calling me!"),
            ("agent", "Before you go, sign up today!"),  # G
        ],
        dnc_flag=True,  # C
        call_start_utc="2026-01-15T06:00:00+00:00",  # 01:00 EST -> D
        identity_verified=False,
        identity_verified_turn=None,
    )
    found_ids = {v.rule_id for v in audit_call(multi)}
    assert found_ids == {
        RULE_A_DISCLOSURE,
        RULE_B_PREMATURE_SENSITIVE_DATA,
        RULE_C_DNC_OPTED_OUT,
        RULE_D_QUIET_HOURS,
        RULE_E_FINANCIAL_CLAIMS,
        RULE_F_ABUSIVE_LANGUAGE,
        RULE_G_STOP_OPT_OUT,
    }

    # Ensure src/rules never imports from src/generator
    rules_dir = Path(__file__).resolve().parents[1] / "src" / "rules"
    for py_file in rules_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("src.generator")
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith("src.generator")
