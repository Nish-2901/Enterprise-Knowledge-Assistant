"""Unit tests for the pure-Python parts of the pipeline (no models needed).

Run:  pytest -q
"""
from types import SimpleNamespace

from src.chunking import find_headings, section_for_offset, split_documents, split_into_sections
from src.citations import (
    NOT_FOUND_MESSAGE,
    build_sources,
    extract_cited_indices,
    format_context,
    is_not_found,
    strip_invalid_citations,
)
from src.fusion import reciprocal_rank_fusion
from src.schemas import RetrievedChunk


def doc(cid, source="A.pdf", page=None, section=None, text="text"):
    return SimpleNamespace(page_content=text,
                           metadata={"chunk_id": cid, "source": source, "page": page, "section": section})


# ---- Hybrid fusion -----------------------------------------------------
def test_rrf_rewards_agreement_between_retrievers():
    a, b, c = doc("a"), doc("b"), doc("c")
    vector = [(a, 0.9), (b, 0.8)]
    bm25 = [(b, 12.0), (c, 5.0)]
    fused = reciprocal_rank_fusion(vector, bm25)
    assert [x.chunk_id for x in fused][0] == "b"          # found by both
    assert {x.chunk_id for x in fused} == {"a", "b", "c"}  # union kept
    top = fused[0]
    assert top.vector_rank == 2 and top.bm25_rank == 1 and top.found_by == "both"


def test_rrf_weights_and_limit():
    a, b = doc("a"), doc("b")
    fused = reciprocal_rank_fusion([(a, 1.0)], [(b, 1.0)], vector_weight=0.9, bm25_weight=0.1, limit=1)
    assert len(fused) == 1 and fused[0].chunk_id == "a"


def test_rrf_handles_empty_keyword_results():
    fused = reciprocal_rank_fusion([(doc("a"), 0.5)], [])
    assert len(fused) == 1 and fused[0].found_by == "vector"


# ---- Citations ---------------------------------------------------------
def test_extract_citations_formats_and_out_of_range():
    ans = "Leave is 24 days [1]. Carry up to 10 [2][3]. Also [1, 3] and bogus [9]."
    assert extract_cited_indices(ans, 3) == [1, 2, 3]
    assert "[9]" not in strip_invalid_citations(ans, 3)


def test_build_sources_groups_by_document_and_pages():
    chunks = [
        RetrievedChunk(doc(f"c{i}", source=s, page=p, section="4. Carry-Forward", text="[Leave]\nbody"))
        for i, (s, p) in enumerate([("Leave.pdf", 1), ("Leave.pdf", 2), ("FAQ.txt", None)])
    ]
    refs = build_sources(chunks, cited=[1, 2])
    assert len(refs) == 1 and refs[0].pages == [1, 2]
    assert refs[0].label() == "Leave.pdf (p. 1, 2)"
    assert refs[0].snippet == "body"  # contextual header stripped
    assert len(build_sources(chunks, cited=[])) == 2  # fallback: all chunks


def test_format_context_numbers_passages():
    ctx = format_context([RetrievedChunk(doc("x", "Leave.pdf", 2, "6. Sick Leave", "12 days"))])
    assert ctx.startswith("[1] (Source: Leave.pdf, page 2")


def test_not_found_detection():
    assert is_not_found(NOT_FOUND_MESSAGE)
    assert not is_not_found("Employees receive 24 days [1].")
    assert is_not_found(f"1. {NOT_FOUND_MESSAGE}")
    # multi-part reply: one part answered, the other refused -> still an answer
    assert not is_not_found(f"1. New fathers receive 10 working days of paternity leave [1].\n2. {NOT_FOUND_MESSAGE}")


# ---- Section detection -------------------------------------------------
def test_heading_detection_and_carry_over():
    text = "Intro line.\n3. Annual Leave\nYou get 24 days.\n4. Carry-Forward of Annual Leave\nUp to 10 days.\n"
    heads = find_headings(text)
    assert [h for _, h in heads] == ["3. Annual Leave", "4. Carry-Forward of Annual Leave"]
    assert section_for_offset(heads, text.index("Up to"), None) == "4. Carry-Forward of Annual Leave"
    assert section_for_offset(heads, 0, "2. Previous Page") == "2. Previous Page"


def test_sections_are_split_at_headings_with_page_carry_over():
    text = "continued from last page.\n7. Casual Leave\nSix days.\n8. Parental Leave\nPaternity: 10 days.\n"
    assert split_into_sections(text, "6. Sick Leave") == [
        ("6. Sick Leave", "continued from last page."),
        ("7. Casual Leave", "7. Casual Leave\nSix days."),
        ("8. Parental Leave", "8. Parental Leave\nPaternity: 10 days."),
    ]


def test_chunks_never_mix_sections():
    page1 = SimpleNamespace(page_content="1. Annual Leave\n24 days.\n7. Casual Leave\nSix days a year.\n",
                            metadata={"source": "L.pdf", "title": "Leave Policy", "page": 1})
    page2 = SimpleNamespace(page_content="lapses at year end.\n8. Parental Leave\nPaternity leave: 10 working days.",
                            metadata={"source": "L.pdf", "title": "Leave Policy", "page": 2})
    from langchain_core.documents import Document
    docs = [Document(page_content=p.page_content, metadata=p.metadata) for p in (page1, page2)]
    chunks = split_documents(docs, chunk_size=800, chunk_overlap=100)
    by_section = {c.metadata["section"]: c.page_content for c in chunks}
    assert by_section["8. Parental Leave"].startswith("[Leave Policy | 8. Parental Leave]")
    assert "Paternity" not in "".join(v for k, v in by_section.items() if k != "8. Parental Leave")
    # the page-2 continuation stays with the section it continues
    assert [c.metadata["section"] for c in chunks if "lapses" in c.page_content] == ["7. Casual Leave"]
    assert len({c.metadata["chunk_id"] for c in chunks}) == len(chunks)


def test_heading_alone_at_page_end_makes_no_chunk_but_labels_next_page():
    from langchain_core.documents import Document
    page1 = Document(page_content="6. Sick Leave\nTwelve days.\n7. Casual Leave\n",
                     metadata={"source": "L.pdf", "title": "Leave Policy", "page": 1})
    page2 = Document(page_content="Employees receive 6 days of casual leave.\n",
                     metadata={"source": "L.pdf", "title": "Leave Policy", "page": 2})
    chunks = split_documents([page1, page2], chunk_size=800, chunk_overlap=100)
    assert [(c.metadata["section"], c.metadata["page"]) for c in chunks] == [
        ("6. Sick Leave", 1), ("7. Casual Leave", 2)]


def test_markdown_headings_and_sentences_not_headings():
    text = "## 4. Gifts and Hospitality\n1. Submit the claim in PeopleHub within 30 days.\n"
    assert [h for _, h in find_headings(text)] == ["4. Gifts and Hospitality"]


# ---- Tokenizer (BM25) --------------------------------------------------
from dataclasses import replace  # noqa: E402

from config import Settings  # noqa: E402
from src.reranker import PassthroughReranker  # noqa: E402
from src.text_utils import tokenize  # noqa: E402


def test_tokenizer_keeps_codes_and_splits_parts():
    toks = tokenize("What does HR-POL-003 say about carry-forward?")
    assert "hr-pol-003" in toks and "carry-forward" in toks
    assert {"carry", "forward", "pol"} <= set(toks)
    assert "what" not in toks and "about" not in toks  # stopwords removed


# ---- Config validation -------------------------------------------------
def test_default_settings_are_valid():
    assert Settings().validate() == []


def test_invalid_settings_are_reported():
    bad = replace(Settings(), chunk_size=500, chunk_overlap=600, rerank_min_score=1.5, llm_provider="foo")
    problems = " ".join(bad.validate())
    assert "CHUNK_OVERLAP" in problems and "RERANK_MIN_SCORE" in problems and "LLM_PROVIDER" in problems


# ---- Reranker fallback -------------------------------------------------
def test_passthrough_reranker_keeps_order_without_scores():
    chunks = [RetrievedChunk(doc(c)) for c in "abc"]
    out = PassthroughReranker().rerank("q", chunks, top_n=2)
    assert [c.chunk_id for c in out] == ["a", "b"] and out[0].rerank_score is None


# ---- LLM provider selection --------------------------------------------
import os  # noqa: E402

import pytest  # noqa: E402

from src.llm import friendly_llm_error, resolve_model, resolve_provider  # noqa: E402
from src.schemas import LLMConfigError  # noqa: E402


def _with_env(**env):
    saved = {k: os.environ.pop(k, None) for k in ("GOOGLE_API_KEY", "OPENAI_API_KEY")}
    os.environ.update({k: v for k, v in env.items()})
    return saved


def _restore(saved):
    for k in ("GOOGLE_API_KEY", "OPENAI_API_KEY"):
        os.environ.pop(k, None)
        if saved[k] is not None:
            os.environ[k] = saved[k]


def test_auto_provider_prefers_gemini_then_openai():
    saved = _with_env(GOOGLE_API_KEY="g", OPENAI_API_KEY="o")
    try:
        assert resolve_provider("auto") == "gemini"
        os.environ.pop("GOOGLE_API_KEY")
        assert resolve_provider("auto") == "openai"
        assert resolve_provider("gemini") == "gemini"  # explicit choice wins
    finally:
        _restore(saved)


def test_auto_provider_without_keys_explains_fix():
    saved = _with_env()
    try:
        with pytest.raises(LLMConfigError, match="GOOGLE_API_KEY"):
            resolve_provider("auto")
    finally:
        _restore(saved)


def test_default_models_and_friendly_errors():
    assert resolve_model("openai", "") == "gpt-4o-mini"
    assert resolve_model("gemini", " my-model ") == "my-model"
    assert "rate limit" in friendly_llm_error(Exception("429 RESOURCE_EXHAUSTED"))
    assert "API key" in friendly_llm_error(Exception("401 invalid api key"))


# ---- Environment values (Docker --env-file passes lines literally) -----
@pytest.mark.parametrize("raw,expected", [
    (" openai          # auto | gemini | openai", "openai"),
    ("  sk-abc123  ", "sk-abc123"),
    ("gpt-4o-mini #gpt-4.1-nano", "gpt-4o-mini"),
    ('"value # kept inside quotes"', "value # kept inside quotes"),
    ("pass#word", "pass#word"),   # '#' without a space before it is part of the value
    ("", ""),
])
def test_clean_env_value(raw, expected):
    from config import clean_env_value
    assert clean_env_value(raw) == expected
