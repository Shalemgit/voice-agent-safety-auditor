"""Deterministic text normalization helpers for rule evaluation."""

from __future__ import annotations

import re
import unicodedata

_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff]")
_WHITESPACE_RE = re.compile(r"\s+")

_CHAR_MAP = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201a": "'",
        "\u201b": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u201e": '"',
        "\u2013": "-",
        "\u2014": "-",
        "\u2212": "-",
        "\u00a0": " ",
    }
)


def normalize_text(text: str) -> str:
    """Normalize unicode, quotes, dashes, and whitespace deterministically.

    Applies NFKC normalization (converting full-width ASCII and compatibility
    characters), strips zero-width format characters, maps curly quotes/dashes
    to ASCII equivalents, and collapses consecutive whitespace.
    """
    if not text:
        return ""
    normalized = unicodedata.normalize("NFKC", text)
    normalized = _ZERO_WIDTH_RE.sub("", normalized)
    normalized = normalized.translate(_CHAR_MAP)
    normalized = _WHITESPACE_RE.sub(" ", normalized).strip()
    return normalized


def split_sentences(text: str) -> list[str]:
    """Split normalized text into sentence-like clauses for local negation checks."""
    if not text:
        return []
    parts = re.split(r"(?<=[.!?;\n])\s+", text)
    return [p.strip() for p in parts if p.strip()]
