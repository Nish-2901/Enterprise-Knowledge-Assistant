"""Tokenizer used by the BM25 keyword index (pure Python, unit-tested)."""
from __future__ import annotations

import re

STOPWORDS = frozenset("""
a an and are as at be but by can could do does for from had has have how i if in into is it
its me my no not of on or our please so than that the their them then there these they this to
was we were what when where which who why will with would you your about am any
""".split())
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*")


def tokenize(text: str) -> list[str]:
    """Lowercase, drop stopwords, and keep hyphenated codes intact.

    "HR-POL-003 carry-forward" -> ["hr-pol-003", "carry-forward", "hr", "pol",
    "003", "carry", "forward"], so both the exact code and its parts match.
    """
    tokens = _TOKEN_RE.findall(text.lower())
    out = [t for t in tokens if t not in STOPWORDS]
    out += [p for t in tokens if "-" in t for p in t.split("-") if p and p not in STOPWORDS]
    return out
