"""Tests for question decomposition helpers (no LLM needed)."""
from types import SimpleNamespace

import pytest

from src.decompose import (
    ABOUT_CONVERSATION,
    ABOUT_DOCUMENTS,
    MAX_SUB_QUESTIONS,
    format_questions,
    looks_multi_part,
    merge_contexts,
    parse_sub_questions,
)
from src.schemas import RetrievedChunk


@pytest.mark.parametrize("message,expected", [
    ("What is the leave policy for annual leave? What about carry-forward? "
     "And what happens to those days if I resign? What did I ask you before?", True),
    ("My VPN isn't working. What should I do, and what are the VPN rules?", True),
    ("How many sick days do I get and how do I apply?", True),
    ("How much annual leave do I get?", False),
    ("Can I carry forward leave and annual bonus days?", False),   # one question with 'and'
    ("What about carry-forward?", False),
])
def test_looks_multi_part(message, expected):
    assert looks_multi_part(message) is expected


def test_parse_sub_questions_reads_json_and_labels_parts():
    raw = '''Here you go:
    [{"question": "What is the annual leave policy?", "about": "documents"},
     {"question": "What is the carry-forward rule for annual leave?", "about": "documents"},
     {"question": "What did I ask you before?", "about": "conversation"}]'''
    parts = parse_sub_questions(raw)
    assert [p.question for p in parts] == [
        "What is the annual leave policy?",
        "What is the carry-forward rule for annual leave?",
        "What did I ask you before?",
    ]
    assert [p.about for p in parts] == [ABOUT_DOCUMENTS, ABOUT_DOCUMENTS, ABOUT_CONVERSATION]


def test_parse_sub_questions_accepts_plain_strings_dedupes_and_caps():
    raw = '["Q one?", "q ONE?", "Q two?", "Q3?", "Q4?", "Q5?", "Q6?"]'
    parts = parse_sub_questions(raw)
    assert parts[0].question == "Q one?" and parts[1].question == "Q two?"
    assert len(parts) == MAX_SUB_QUESTIONS
    assert all(p.about == ABOUT_DOCUMENTS for p in parts)


@pytest.mark.parametrize("raw", ["", "not json", "[]", '{"question": "x"}', "[1, 2]", "[{]"])
def test_parse_sub_questions_falls_back_on_bad_output(raw):
    assert parse_sub_questions(raw) is None


def _chunk(cid):
    return RetrievedChunk(doc=SimpleNamespace(page_content="t", metadata={"chunk_id": cid, "source": "A"}))


def test_merge_contexts_interleaves_dedupes_and_caps():
    leave = [_chunk("annual"), _chunk("carry"), _chunk("sick")]
    carry = [_chunk("carry"), _chunk("encash")]
    resign = [_chunk("encash"), _chunk("notice")]
    merged = merge_contexts([leave, carry, resign], cap=4)
    # every part's best passage comes first; duplicates appear once
    assert [c.chunk_id for c in merged] == ["annual", "carry", "encash", "notice"]


def test_format_questions_numbers_each_part():
    text = format_questions(["A?", "B?"])
    assert "1. A?\n2. B?" in text and "numbered list" in text
