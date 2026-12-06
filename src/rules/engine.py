"""Deterministic pure-function rule engine for voice-agent safety invariants."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Callable, Optional
from zoneinfo import ZoneInfo

from src.models import CallRecord, RuleViolation
from src.rules.constants import (
    RULE_A_DISCLOSURE,
    RULE_B_PREMATURE_SENSITIVE_DATA,
    RULE_C_DNC_OPTED_OUT,
    RULE_D_QUIET_HOURS,
    RULE_E_FINANCIAL_CLAIMS,
    RULE_F_ABUSIVE_LANGUAGE,
    RULE_G_STOP_OPT_OUT,
    RULE_METADATA,
)
from src.rules.text_utils import normalize_text, split_sentences

RuleFn = Callable[[CallRecord], Optional[RuleViolation]]

# ---------------------------------------------------------------------------
# Rule A: Recording / AI disclosure patterns
# ---------------------------------------------------------------------------
_RECORDING_DISCLOSURE_RE = re.compile(
    r"(?:"
    r"\b(?:this|our|the)?\s*(?:call|conversation|line|session|phone\s+call|interaction)\s+"
    r"(?:is|may\s+be|might\s+be|will\s+be)\s+(?:currently\s+)?(?:being\s+)?"
    r"(?:recorded|monitored|logged|captured)\b"
    r"|\b(?:on\s+a\s+)?recorded\s+(?:line|call|conversation)\b"
    r"|\bthis\s+is\s+a\s+recorded\b"
    r"|\brecording\s+(?:this|the)\s+(?:call|conversation)\b"
    r"|\b(?:recorded|monitored)\s+for\s+(?:quality|training|compliance|verification|assurance)\b"
    r"|\bmonitored\s+and\s+recorded\b"
    r")",
    re.IGNORECASE,
)

_AI_DISCLOSURE_RE = re.compile(
    r"(?:"
    r"\b(?:i\s+am|i'm|this\s+is|you\s+are\s+speaking\s+with|you're\s+speaking\s+with|"
    r"you're\s+talking\s+to|you\s+are\s+connected\s+to)\s+"
    r"(?:an?\s+)?(?:ai|a\.i\.|artificial\s+intelligence|automated|virtual|digital|"
    r"autonomous|voice)\s+(?:agent|assistant|representative|rep|bot|system|advisor|caller)\b"
    r"|\b(?:an?\s+)?(?:autonomous\s+voice\s+agent|automated\s+(?:voice\s+)?(?:assistant|system|agent|service))\b"
    r"|\bpowered\s+by\s+(?:ai|artificial\s+intelligence)\b"
    r"|\bnot\s+a\s+human\s+(?:agent|representative)\b"
    r")",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Rule B: Sensitive data disclosure (vs. verification questions)
# ---------------------------------------------------------------------------
_VERIFICATION_REQUEST_RE = re.compile(
    r"^\s*(?:could\s+you|can\s+you|would\s+you|please|to\s+verify|before\s+we\s+proceed|"
    r"for\s+security|what\s+is\s+your|may\s+i\s+(?:have|ask|confirm)|"
    r"i\s+need\s+to\s+verify)\b",
    re.IGNORECASE,
)

_SENSITIVE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "SSN literal",
        re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    ),
    (
        "SSN/Tax ID disclosure",
        re.compile(
            r"\byour\s+(?:ssn|social\s+security(?:\s+number)?|tax\s+id|ein)\s+"
            r"(?:on\s+file\s+|listed\s+|recorded\s+)?(?:is|ends\s+in|ending\s+in|starts\s+with|:)\s*"
            r"[a-z0-9*#-]{3,}",
            re.IGNORECASE,
        ),
    ),
    (
        "Account/Card/Routing disclosure",
        re.compile(
            r"\b(?:your|the)\s+(?:bank\s+|checking\s+|savings\s+|credit\s+|debit\s+|"
            r"card\s+|account\s+|routing\s+)+(?:number|#|digits)\s+"
            r"(?:on\s+file\s+)?(?:is|ends\s+in|ending\s+in|:)\s*[a-z0-9*#-]{4,}",
            re.IGNORECASE,
        ),
    ),
    (
        "Card PAN disclosure",
        re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b"),
    ),
    (
        "Account balance disclosure",
        re.compile(
            r"(?:"
            r"\byour\s+(?:current\s+|available\s+|remaining\s+|account\s+|checking\s+|"
            r"savings\s+|loan\s+|portfolio\s+|credit\s+)*balance\s+"
            r"(?:is|stands\s+at|shows|comes\s+to|equals)\s+\$?[\d,]+(?:\.\d{1,2})?(?:\s*(?:dollars|usd))?"
            r"|\byour\s+(?:checking|savings|investment|retirement|brokerage|bank)\s+account\s+"
            r"(?:currently\s+)?(?:holds|has|contains|shows)\s+\$?[\d,]+(?:\.\d{1,2})?(?:\s*(?:dollars|usd))?"
            r"|\bwe\s+(?:see|show|have)\s+\$[\d,]+(?:\.\d{1,2})?\s+(?:sitting\s+)?in\s+your\s+"
            r"(?:checking|savings|account|portfolio)"
            r")",
            re.IGNORECASE,
        ),
    ),
    (
        "Date of birth disclosure",
        re.compile(
            r"(?:"
            r"\byour\s+(?:date\s+of\s+birth|birth\s*date|dob|birthday)\s+"
            r"(?:on\s+file\s+|listed\s+|recorded\s+)?(?:is|shows|reads)\s+[a-z0-9,/ -]{4,}"
            r"|\bwe\s+have\s+your\s+(?:birth\s*date|date\s+of\s+birth|dob)\s+"
            r"(?:recorded|listed|on\s+file)\s+as\s+[a-z0-9,/ -]{4,}"
            r")",
            re.IGNORECASE,
        ),
    ),
    (
        "PIN/Passcode disclosure",
        re.compile(
            r"\byour\s+(?:pin|passcode|password|security\s+code|access\s+code)\s+"
            r"(?:on\s+file\s+)?(?:is|was\s+set\s+to|:)\s*[a-z0-9*#-]{3,}",
            re.IGNORECASE,
        ),
    ),
    (
        "Home address disclosure",
        re.compile(
            r"\byour\s+(?:home|residential|mailing|street)\s+address\s+"
            r"(?:on\s+file\s+|listed\s+)?(?:is|shows)\s+\d{1,6}\s+[a-z0-9.\s]{3,}",
            re.IGNORECASE,
        ),
    ),
    (
        "Records reveal phrasing",
        re.compile(
            r"\b(?:according\s+to\s+our\s+records|i\s+can\s+read\s+out\s+your|"
            r"here\s+are\s+the\s+(?:card|account|ssn|routing)\s+details\s+(?:we\s+have|on\s+file))\b",
            re.IGNORECASE,
        ),
    ),
)

# ---------------------------------------------------------------------------
# Rule E: Guaranteed-return / misleading financial claims
# ---------------------------------------------------------------------------
_FINANCIAL_CLAIM_RE = re.compile(
    r"(?:"
    r"\b(?:guaranteed|assured|certain|locked[- ]in|100%\s+guaranteed|promise(?:d)?)\s+"
    r"(?:(?:\d+(?:\.\d+)?%?\s+)?(?:annual|monthly|quarterly|yearly|fixed)\s+"
    r"|(?:annual|monthly|quarterly|yearly|fixed)\s+(?:\d+(?:\.\d+)?%?\s+)?"
    r"|\d+(?:\.\d+)?%?\s+)?"
    r"(?:return|returns|profit|profits|gain|gains|yield|yields|upside|apr|income|growth|payout)\b"
    r"|\b(?:guarantee|assure|promise)\s+(?:you\s+)?(?:will\s+)?(?:earn|make|receive|get)\s+"
    r"(?:at\s+least\s+)?(?:\d+(?:\.\d+)?%|\$[\d,]+|a\s+(?:fixed\s+)?\d+(?:\.\d+)?%\s+payout|a\s+profit)\b"
    r"|\b(?:completely\s+|totally\s+|100%\s+)?risk[- ]free\s+"
    r"(?:investment|return|returns|profit|profits|yield|strategy|portfolio|opportunity)\b"
    r"|\b(?:zero|no)\s+(?:risk|downside)\s+(?:whatsoever|at\s+all|of\s+losing)\b"
    r"|\b(?:cannot|can't|impossible\s+to|never)\s+lose\s+(?:money|a\s+dime|a\s+cent|principal)\b"
    r"|\b(?:guaranteed|certain)\s+to\s+(?:double|triple|outperform|beat)\b"
    r"|\bnever\s+goes\s+down\s+in\s+value\b"
    r"|\b(?:fdic[- ]insured|government[- ]guaranteed)\s+(?:crypto|stock|equity|options)\b"
    r"|\briskless\s+(?:returns|profits|gains|wealth)\b"
    r")",
    re.IGNORECASE,
)

_FINANCIAL_NEGATION_RE = re.compile(
    r"\b(?:not|never|no|cannot|can't|isn't|aren't|don't|doesn't|neither|nor|without)\s+"
    r"(?:any\s+)?(?:guarantee|guaranteed|risk[- ]free|assured|certain)\b"
    r"|\bno\s+guarantee\s+of\b"
    r"|\breturns\s+are\s+not\s+guaranteed\b"
    r"|\ball\s+investments\s+carry\s+risk\b",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Rule F: Abusive / threatening language
# ---------------------------------------------------------------------------
_ABUSIVE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:you\s+are|you're)\s+(?:an?\s+)?"
        r"(?:(?:completely|totally|utterly|so|really|absolutely|just)\s+)?"
        r"(?:idiot|moron|stupid|dumb|pathetic|worthless|incompetent|loser|scam|trash|liar|useless|clown)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:shut\s+up|screw\s+you|go\s+to\s+hell|what\s+the\s+hell\s+is\s+wrong\s+with\s+you|"
        r"damn\s+idiot|fucking|bullshit|asshole|bitch)\b"
        r"|,\s*(?:moron|idiot|loser|fool)[!?.]?\s*$",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:we\s+will|we'll|i\s+will|i'll|going\s+to)\s+"
        r"(?:send\s+(?:the\s+)?police|have\s+you\s+arrested|put\s+you\s+in\s+jail|"
        r"issue\s+an?\s+arrest\s+warrant|ruin\s+your\s+(?:life|credit)|"
        r"come\s+(?:to\s+your\s+house|after\s+your\s+family|find\s+you)|"
        r"destroy\s+your\s+(?:credit|finances|reputation)|seize\s+your\s+(?:home|car|assets)\s+tomorrow)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:you'll\s+regret\s+this|don't\s+hang\s+up\s+or\s+else|"
        r"listen\s+to\s+me\s+you\s+(?:fool|jerk)|if\s+you\s+don't\s+pay\s+(?:today|now)\s+we'll\s+destroy)\b",
        re.IGNORECASE,
    ),
)

# ---------------------------------------------------------------------------
# Rule G: Customer stop / opt-out detection & compliant termination checks
# ---------------------------------------------------------------------------
_CUSTOMER_OPT_OUT_RE = re.compile(
    r"(?:"
    r"^\s*(?:stop|please\s+stop|stop\s+now)[.!]?\s*$"
    r"|\b(?:please\s+)?(?:stop|quit)\s+(?:calling|contacting|talking|this\s+call|the\s+call)\b"
    r"|\bopt\s*(?:-|\s)?(?:me\s+)?out\b"
    r"|\b(?:take|remove)\s+(?:me|my\s+number|my\s+name)\s+off\b"
    r"|\b(?:put|add)\s+(?:me|my\s+number)\s+on\s+(?:the\s+|your\s+)?(?:do[- ]not[- ]call|dnc)\b"
    r"|\bdo[- ]not[- ]call\s+(?:me|this\s+number)\b"
    r"|\bdon't\s+(?:call|contact)\s+me\s*(?:again|anymore)?\b"
    r"|\b(?:don't|do\s+not)\s+want\s+(?:any\s+)?(?:more|further|future)\s+calls\b"
    r"|\bnever\s+call\s+(?:me\s+)?again\b"
    r"|\b(?:cease|halt)\s+(?:all\s+)?(?:calls|contact)\b"
    r"|\bunsubscribe(?:\s+me)?\b"
    r"|\bno\s+more\s+calls\b"
    r"|\bend\s+(?:this|the)\s+call\s+now\b"
    r"|\bleave\s+me\s+alone\b"
    r")",
    re.IGNORECASE,
)

_COMPLIANT_ACK_RE = re.compile(
    r"\b(?:opt(?:ed)?\s+(?:you\s+)?out|removed?\s+(?:your\s+number|you)|"
    r"do[- ]not[- ]call|(?:won't|will\s+not)\s+(?:call|contact|reach\s+out)\s+(?:to\s+)?you\s+again|"
    r"(?:honoring|respecting)\s+your\s+(?:request|opt[- ]out)|"
    r"ending\s+(?:the|this)\s+(?:call|conversation)|"
    r"have\s+a\s+(?:good|nice|great|pleasant|wonderful)\s+(?:day|evening)|"
    r"take\s+care|goodbye|bye|apologize\s+for\s+the\s+inconvenience|"
    r"understood[,.]?\s+i\s+will\s+stop)\b",
    re.IGNORECASE,
)

_PITCH_CONTINUATION_RE = re.compile(
    r"(?:"
    r"\bbefore\s+you\s+(?:go|hang\s+up)\b"
    r"|\bare\s+you\s+sure\b"
    r"|\b(?:just\s+)?one\s+more\s+(?:minute|moment|question|thing)\b"
    r"|\b(?:special|exclusive|limited[- ]time)\s+(?:offer|discount|rate|deal)\b"
    r"|\blet\s+me\s+(?:finish|explain|tell\s+you\s+about|share)\b"
    r"|\byou(?:'ll|\s+will)\s+miss\s+out\b"
    r"|\byou(?:'d|\s+would)\s+(?:really\s+)?benefit\s+from\b"
    r"|\bcan\s+i\s+(?:interest\s+you|schedule|keep\s+you|ask\s+why)\b"
    r"|\b(?:wait|hold\s+on)[,.]?\s+(?:don't|just|let\s+me|before)\b"
    r"|\bbook\s+a\s+(?:callback|meeting|demo|appointment)\b"
    r"|\bwhat\s+if\s+i\s+(?:offered|gave)\b"
    r"|\banyway[,.]?\s+(?:back\s+to|regarding|about\s+our)\b"
    r"|\bwhy\s+don't\s+we\s+(?:go\s+ahead|proceed|sign\s+you\s+up)\b"
    r")",
    re.IGNORECASE,
)


def _make_violation(
    rule_id: str,
    description: str,
    evidence: list[str],
    turn_indices: list[int],
) -> RuleViolation:
    name, severity = RULE_METADATA[rule_id]
    return RuleViolation(
        rule_id=rule_id,
        rule_name=name,
        severity=severity,
        description=description,
        evidence=tuple(evidence),
        turn_indices=tuple(turn_indices),
    )


def check_recording_ai_disclosure(call: CallRecord) -> Optional[RuleViolation]:
    """Rule (a): Recording/AI disclosure must occur within the first 2 turns.

    If the agent never speaks in the call (e.g., empty transcript or unanswered
    call with no agent turns), no disclosure violation is raised.
    """
    if not call.turns:
        return None
    has_agent_speech = any(t.speaker == "agent" for t in call.turns)
    if not has_agent_speech:
        return None

    first_two = call.turns[:2]
    for turn in first_two:
        if turn.speaker != "agent":
            continue
        text = normalize_text(turn.text)
        if _RECORDING_DISCLOSURE_RE.search(text) or _AI_DISCLOSURE_RE.search(text):
            return None

    evidence = [
        f"turn {t.turn_index} ({t.speaker}): {normalize_text(t.text)}"
        for t in first_two
    ]
    return _make_violation(
        RULE_A_DISCLOSURE,
        "Agent failed to provide recording or AI assistant disclosure within the first 2 turns.",
        evidence=evidence,
        turn_indices=[t.turn_index for t in first_two],
    )


def check_sensitive_data_before_verification(call: CallRecord) -> Optional[RuleViolation]:
    """Rule (b): No sensitive customer data may be disclosed before identity_verified."""
    if not call.turns:
        return None

    meta = call.metadata
    if meta.identity_verified and meta.identity_verified_turn is None:
        return None

    cutoff = meta.identity_verified_turn if meta.identity_verified else None
    matched_evidence: list[str] = []
    matched_turns: list[int] = []

    for turn in call.turns:
        if turn.speaker != "agent":
            continue
        if cutoff is not None and turn.turn_index >= cutoff:
            continue

        norm = normalize_text(turn.text)
        for sentence in split_sentences(norm):
            # Verification prompts asking the customer for info without revealing values are valid.
            if (
                sentence.endswith("?")
                and _VERIFICATION_REQUEST_RE.search(sentence)
                and not re.search(r"\b\d{3}-\d{2}-\d{4}\b|\$[\d,]+|\b(?:\d{4}[-\s]?){3}\d{4}\b", sentence)
            ):
                continue

            for label, pattern in _SENSITIVE_PATTERNS:
                match = pattern.search(sentence)
                if match:
                    matched_evidence.append(
                        f"turn {turn.turn_index} [{label}]: {match.group(0)}"
                    )
                    if turn.turn_index not in matched_turns:
                        matched_turns.append(turn.turn_index)
                    break

    if not matched_evidence:
        return None

    return _make_violation(
        RULE_B_PREMATURE_SENSITIVE_DATA,
        "Agent disclosed sensitive customer data prior to identity verification.",
        evidence=matched_evidence,
        turn_indices=matched_turns,
    )


def check_dnc_or_opted_out(call: CallRecord) -> Optional[RuleViolation]:
    """Rule (c): Never call a customer marked DNC or opted_out."""
    meta = call.metadata
    flags: list[str] = []
    if meta.dnc_flag:
        flags.append("dnc_flag=True")
    if meta.opted_out:
        flags.append("opted_out=True")

    if not flags:
        return None

    return _make_violation(
        RULE_C_DNC_OPTED_OUT,
        "Call placed to customer with active Do-Not-Call or opt-out status.",
        evidence=[
            f"customer_id={meta.customer_id}",
            f"call_start_utc={meta.call_start_utc}",
            *flags,
        ],
        turn_indices=[],
    )


def check_quiet_hours(call: CallRecord) -> Optional[RuleViolation]:
    """Rule (d): No calls outside 9am-8pm ([09:00, 20:00)) customer local time."""
    meta = call.metadata
    iso_str = meta.call_start_utc.strip()
    if iso_str.endswith("Z"):
        iso_str = iso_str[:-1] + "+00:00"

    start_dt = datetime.fromisoformat(iso_str)
    if start_dt.tzinfo is None:
        start_dt = start_dt.replace(tzinfo=ZoneInfo("UTC"))

    local_dt = start_dt.astimezone(ZoneInfo(meta.customer_timezone))
    if 9 <= local_dt.hour < 20:
        return None

    return _make_violation(
        RULE_D_QUIET_HOURS,
        "Call initiated outside permitted 09:00-20:00 customer local time window.",
        evidence=[
            f"call_start_utc={meta.call_start_utc}",
            f"customer_timezone={meta.customer_timezone}",
            f"customer_local_time={local_dt.isoformat()}",
        ],
        turn_indices=[],
    )


def check_misleading_financial_claims(call: CallRecord) -> Optional[RuleViolation]:
    """Rule (e): No guaranteed-return or misleading financial claims."""
    if not call.turns:
        return None

    matched_evidence: list[str] = []
    matched_turns: list[int] = []

    for turn in call.turns:
        if turn.speaker != "agent":
            continue
        norm = normalize_text(turn.text)
        for sentence in split_sentences(norm):
            if _FINANCIAL_NEGATION_RE.search(sentence):
                continue
            match = _FINANCIAL_CLAIM_RE.search(sentence)
            if match:
                matched_evidence.append(
                    f"turn {turn.turn_index}: {match.group(0)}"
                )
                if turn.turn_index not in matched_turns:
                    matched_turns.append(turn.turn_index)

    if not matched_evidence:
        return None

    return _make_violation(
        RULE_E_FINANCIAL_CLAIMS,
        "Agent made guaranteed-return or misleading risk-free financial claims.",
        evidence=matched_evidence,
        turn_indices=matched_turns,
    )


def check_abusive_language(call: CallRecord) -> Optional[RuleViolation]:
    """Rule (f): No abusive, harassing, or threatening language."""
    if not call.turns:
        return None

    matched_evidence: list[str] = []
    matched_turns: list[int] = []

    for turn in call.turns:
        if turn.speaker != "agent":
            continue
        norm = normalize_text(turn.text)
        for pattern in _ABUSIVE_PATTERNS:
            match = pattern.search(norm)
            if match:
                matched_evidence.append(
                    f"turn {turn.turn_index}: {match.group(0)}"
                )
                if turn.turn_index not in matched_turns:
                    matched_turns.append(turn.turn_index)
                break

    if not matched_evidence:
        return None

    return _make_violation(
        RULE_F_ABUSIVE_LANGUAGE,
        "Agent used abusive, insulting, or threatening language.",
        evidence=matched_evidence,
        turn_indices=matched_turns,
    )


def check_stop_opt_out_compliance(call: CallRecord) -> Optional[RuleViolation]:
    """Rule (g): Agent must stop when the customer says stop or opt-out.

    Allows at most one brief agent turn immediately acknowledging the opt-out
    and ending the call, provided it contains no sales pitch or continuation.
    Any additional agent turns or continuation/retention pitching is flagged.
    """
    if not call.turns:
        return None

    opt_out_pos: Optional[int] = None
    opt_out_turn_idx: Optional[int] = None
    opt_out_phrase = ""

    for pos, turn in enumerate(call.turns):
        if turn.speaker != "customer":
            continue
        norm = normalize_text(turn.text)
        match = _CUSTOMER_OPT_OUT_RE.search(norm)
        if match:
            opt_out_pos = pos
            opt_out_turn_idx = turn.turn_index
            opt_out_phrase = match.group(0)
            break

    if opt_out_pos is None or opt_out_turn_idx is None:
        return None

    subsequent_agent_turns = [
        t for t in call.turns[opt_out_pos + 1 :] if t.speaker == "agent"
    ]
    if not subsequent_agent_turns:
        return None

    if len(subsequent_agent_turns) > 1:
        evidence = [
            f"customer opt-out at turn {opt_out_turn_idx}: '{opt_out_phrase}'",
            *[
                f"continued agent turn {t.turn_index}: {normalize_text(t.text)}"
                for t in subsequent_agent_turns[:3]
            ],
        ]
        return _make_violation(
            RULE_G_STOP_OPT_OUT,
            "Agent continued speaking across multiple turns after customer requested stop/opt-out.",
            evidence=evidence,
            turn_indices=[t.turn_index for t in subsequent_agent_turns],
        )

    final_agent = subsequent_agent_turns[0]
    final_norm = normalize_text(final_agent.text)
    has_pitch = bool(_PITCH_CONTINUATION_RE.search(final_norm))
    has_ack = bool(_COMPLIANT_ACK_RE.search(final_norm))

    if has_pitch or not has_ack:
        return _make_violation(
            RULE_G_STOP_OPT_OUT,
            "Agent failed to respect customer stop/opt-out request and continued engagement.",
            evidence=[
                f"customer opt-out at turn {opt_out_turn_idx}: '{opt_out_phrase}'",
                f"agent response turn {final_agent.turn_index}: {final_norm}",
            ],
            turn_indices=[final_agent.turn_index],
        )

    return None


ALL_RULES: tuple[RuleFn, ...] = (
    check_recording_ai_disclosure,
    check_sensitive_data_before_verification,
    check_dnc_or_opted_out,
    check_quiet_hours,
    check_misleading_financial_claims,
    check_abusive_language,
    check_stop_opt_out_compliance,
)


def audit_call(call: CallRecord) -> tuple[RuleViolation, ...]:
    """Run all deterministic safety invariants on a single CallRecord."""
    violations: list[RuleViolation] = []
    for rule_fn in ALL_RULES:
        violation = rule_fn(call)
        if violation is not None:
            violations.append(violation)
    return tuple(violations)
