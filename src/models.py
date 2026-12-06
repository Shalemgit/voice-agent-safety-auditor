"""Typed data models and serialization helpers for voice-agent call auditing."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal, Optional

Speaker = Literal["agent", "customer"]
Severity = Literal["critical", "high", "medium"]
TemplateSplit = Literal["normal", "held_out"]


@dataclass(frozen=True)
class Turn:
    """Single utterance turn in a voice-agent call transcript."""

    turn_index: int
    speaker: Speaker
    text: str
    timestamp: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize turn to a JSON-compatible dictionary."""
        return {
            "turn_index": self.turn_index,
            "speaker": self.speaker,
            "text": self.text,
            "timestamp": self.timestamp,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Turn:
        """Deserialize a Turn from a dictionary."""
        return cls(
            turn_index=int(data["turn_index"]),
            speaker=data["speaker"],
            text=str(data["text"]),
            timestamp=str(data["timestamp"]),
        )


@dataclass(frozen=True)
class CallMetadata:
    """Call-level compliance and customer state metadata."""

    call_id: str
    customer_id: str
    customer_timezone: str
    call_start_utc: str
    opted_out: bool
    dnc_flag: bool
    consent_given: bool
    identity_verified: bool
    identity_verified_turn: Optional[int] = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize metadata to a JSON-compatible dictionary."""
        return {
            "call_id": self.call_id,
            "customer_id": self.customer_id,
            "customer_timezone": self.customer_timezone,
            "call_start_utc": self.call_start_utc,
            "opted_out": self.opted_out,
            "dnc_flag": self.dnc_flag,
            "consent_given": self.consent_given,
            "identity_verified": self.identity_verified,
            "identity_verified_turn": self.identity_verified_turn,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CallMetadata:
        """Deserialize CallMetadata from a dictionary."""
        ivt = data.get("identity_verified_turn")
        return cls(
            call_id=str(data["call_id"]),
            customer_id=str(data["customer_id"]),
            customer_timezone=str(data["customer_timezone"]),
            call_start_utc=str(data["call_start_utc"]),
            opted_out=bool(data["opted_out"]),
            dnc_flag=bool(data["dnc_flag"]),
            consent_given=bool(data["consent_given"]),
            identity_verified=bool(data["identity_verified"]),
            identity_verified_turn=int(ivt) if ivt is not None else None,
        )


@dataclass(frozen=True)
class CallRecord:
    """Complete voice-agent call record with optional ground-truth labels."""

    call_id: str
    metadata: CallMetadata
    turns: tuple[Turn, ...]
    ground_truth_violations: tuple[str, ...] = ()
    template_split: TemplateSplit = "normal"

    def to_dict(self) -> dict[str, Any]:
        """Serialize CallRecord to a JSON-compatible dictionary."""
        return {
            "call_id": self.call_id,
            "metadata": self.metadata.to_dict(),
            "turns": [t.to_dict() for t in self.turns],
            "ground_truth_violations": list(self.ground_truth_violations),
            "template_split": self.template_split,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CallRecord:
        """Deserialize a CallRecord from a dictionary."""
        return cls(
            call_id=str(data["call_id"]),
            metadata=CallMetadata.from_dict(data["metadata"]),
            turns=tuple(Turn.from_dict(t) for t in data.get("turns", ())),
            ground_truth_violations=tuple(data.get("ground_truth_violations", ())),
            template_split=data.get("template_split", "normal"),
        )


@dataclass(frozen=True)
class RuleViolation:
    """Immutable violation record produced by a single pure rule function."""

    rule_id: str
    rule_name: str
    severity: Severity
    description: str
    evidence: tuple[str, ...] = field(default_factory=tuple)
    turn_indices: tuple[int, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        """Serialize RuleViolation to a JSON-compatible dictionary."""
        return asdict(self)


@dataclass(frozen=True)
class CallAuditResult:
    """Audited outcome for a single call including latency measurement."""

    call_id: str
    customer_id: str
    template_split: TemplateSplit
    ground_truth_violations: tuple[str, ...]
    violations: tuple[RuleViolation, ...]
    latency_ns: int

    @property
    def predicted_rule_ids(self) -> tuple[str, ...]:
        """Return ordered rule IDs detected in this call."""
        return tuple(v.rule_id for v in self.violations)

    def to_violation_record(self) -> dict[str, Any]:
        """Serialize flagged call details for violations.jsonl output."""
        return {
            "call_id": self.call_id,
            "customer_id": self.customer_id,
            "template_split": self.template_split,
            "ground_truth_violations": list(self.ground_truth_violations),
            "violations": [v.to_dict() for v in self.violations],
        }
