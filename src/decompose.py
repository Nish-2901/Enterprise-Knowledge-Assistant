"""Question decomposition: answer every part of a multi-part message.

One search for "What is the annual leave policy? What about carry-forward?
And what if I resign?" retrieves passages for whichever part dominates, so
the other parts go unanswered. Instead:

    message -> split into standalone sub-questions (one LLM call)
            -> search + rerank separately for each sub-question
            -> merge the passages (each part keeps its best ones)
            -> one grounded answer covering every part, in order

A cheap text check decides whether a message *might* have several parts, so
ordinary single questions don't pay for the extra LLM call.

Kept free of LangChain imports so it can be unit-tested alone.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Optional, Sequence

from .schemas import RetrievedChunk

MAX_SUB_QUESTIONS = 5
ABOUT_DOCUMENTS = "documents"
ABOUT_CONVERSATION = "conversation"

_QUESTION_WORDS = r"(what|how|when|where|who|which|why|can|could|do|does|did|is|are|am|should|will|may)"
# "..., and what are the VPN rules?" / "... also how do I ..."
_JOINED_QUESTION = re.compile(rf"\b(and|also|plus)\s+(then\s+)?{_QUESTION_WORDS}\b", re.IGNORECASE)


@dataclass(frozen=True)
class SubQuestion:
    question: str
    about: str = ABOUT_DOCUMENTS  # or ABOUT_CONVERSATION ("what did I ask before?")


def looks_multi_part(message: str) -> bool:
    """Cheap pre-check: two or more '?', or a second question joined by 'and what/how…'."""
    text = message.strip()
    return text.count("?") >= 2 or bool(_JOINED_QUESTION.search(text))


def parse_sub_questions(raw: str) -> Optional[list[SubQuestion]]:
    """Read the decomposer's JSON list. Returns None if it can't be used,
    so the caller falls back to treating the message as one question."""
    match = re.search(r"\[.*\]", raw or "", re.DOTALL)
    if not match:
        return None
    try:
        items = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    if not isinstance(items, list):
        return None
    out: list[SubQuestion] = []
    seen: set[str] = set()
    for item in items:
        if isinstance(item, str):
            item = {"question": item}
        if not isinstance(item, dict) or not isinstance(item.get("question"), str):
            continue
        question = " ".join(item["question"].split())
        if not question or question.casefold() in seen:
            continue
        seen.add(question.casefold())
        about = str(item.get("about", "")).strip().lower()
        out.append(SubQuestion(question, ABOUT_CONVERSATION if about.startswith("conv") else ABOUT_DOCUMENTS))
    return out[:MAX_SUB_QUESTIONS] or None


def merge_contexts(per_question: Sequence[Sequence[RetrievedChunk]], cap: int) -> list[RetrievedChunk]:
    """Interleave each sub-question's ranked passages (1st of each, then 2nd of
    each, ...), dropping duplicates, so every part keeps its best evidence."""
    merged: list[RetrievedChunk] = []
    seen: set[str] = set()
    depth = max((len(chunks) for chunks in per_question), default=0)
    for rank in range(depth):
        for chunks in per_question:
            if rank < len(chunks) and chunks[rank].chunk_id not in seen:
                seen.add(chunks[rank].chunk_id)
                merged.append(chunks[rank])
    return merged[:cap]


def format_questions(questions: Sequence[str]) -> str:
    """The question text given to the answer prompt for a multi-part message."""
    numbered = "\n".join(f"{i}. {q}" for i, q in enumerate(questions, start=1))
    return (
        "The user asked several questions. Answer each one separately, as a numbered "
        "list in the same order, citing passages for every part. If the passages don't "
        "cover a question, say so for that question only.\n" + numbered
    )
