"""Synthetic voice-agent call generator package."""

from src.generator.synthetic import (
    TIMEZONES,
    generate_single_call,
    iter_synthetic_calls,
    write_synthetic_jsonl,
)
from src.generator.templates import HELD_OUT_TEMPLATES, NORMAL_TEMPLATES, TemplateBank

__all__ = [
    "HELD_OUT_TEMPLATES",
    "NORMAL_TEMPLATES",
    "TIMEZONES",
    "TemplateBank",
    "generate_single_call",
    "iter_synthetic_calls",
    "write_synthetic_jsonl",
]
