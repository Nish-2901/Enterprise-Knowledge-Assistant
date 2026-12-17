"""Context formatting for the LLM and citation extraction from its answer.

The LLM sees numbered passages ([1], [2], ...) and is told to cite them
inline. We then parse those markers to show only the documents that the
answer actually relied on, rather than every retrieved chunk.
"""
from __future__ import annotations

import re
from typing import Sequence

from .schemas import RetrievedChunk, SourceRef

NOT_FOUND_MESSAGE = (
    "I couldn't find this information in the available company documents. "
    "Please contact HR (hr@lumora.example) or the IT Service Desk for help."
)

_CITATION_RE = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")


def format_context(chunks: Sequence[RetrievedChunk]) -> str:
    """Render chunks as numbered, labelled passages for the prompt."""
    blocks = []
    for i, c in enumerate(chunks, start=1):
        location = c.source
        if c.page:
            location += f", page {c.page}"
        if c.section:
            location += f", section \"{c.section}\""
        blocks.append(f"[{i}] (Source: {location})\n{c.doc.page_content.strip()}")
    return "\n\n---\n\n".join(blocks)


def extract_cited_indices(answer: str, n_passages: int) -> list[int]:
    """Return the 1-based passage numbers cited in the answer, in order of
    first appearance. Handles [1], [1][3] and [1, 3]. Out-of-range numbers
    (a hallucinated citation) are dropped."""
    seen: list[int] = []
    for group in _CITATION_RE.findall(answer):
        for num in group.split(","):
            idx = int(num.strip())
            if 1 <= idx <= n_passages and idx not in seen:
                seen.append(idx)
    return seen


def strip_invalid_citations(answer: str, n_passages: int) -> str:
    """Remove citation markers that point to passages that don't exist."""

    def _fix(match: re.Match) -> str:
        nums = [n.strip() for n in match.group(1).split(",")]
        valid = [n for n in nums if 1 <= int(n) <= n_passages]
        return f"[{', '.join(valid)}]" if valid else ""

    return _CITATION_RE.sub(_fix, answer)


def build_sources(chunks: Sequence[RetrievedChunk], cited: Sequence[int]) -> list[SourceRef]:
    """Group cited chunks by source document. If the model cited nothing,
    fall back to all context chunks so sources are never silently lost."""
    selected = [chunks[i - 1] for i in cited] if cited else list(chunks)
    refs: dict[str, SourceRef] = {}
    for c in selected:
        ref = refs.setdefault(c.source, SourceRef(source=c.source))
        if c.page and c.page not in ref.pages:
            ref.pages.append(c.page)
        if c.section and c.section not in ref.sections:
            ref.sections.append(c.section)
        if not ref.snippet:
            text = c.doc.page_content.strip()
            # drop the contextual header line added at chunking time
            if text.startswith("[") and "\n" in text:
                text = text.split("\n", 1)[1]
            ref.snippet = text[:300] + ("…" if len(text) > 300 else "")
    return list(refs.values())


def is_not_found(answer: str) -> bool:
    """True when the refusal is essentially the whole answer.

    In a multi-part reply the model may answer one part and use the refusal
    sentence for another; that reply still has an answer, so keep it.
    """
    text = answer.lower()
    if NOT_FOUND_MESSAGE[:45].lower() not in text:
        return False
    rest = text.replace(NOT_FOUND_MESSAGE.lower(), "")
    rest = re.sub(r"[\W\d_]+", "", rest)  # drop list numbers, punctuation, spaces
    return len(rest) < 20
