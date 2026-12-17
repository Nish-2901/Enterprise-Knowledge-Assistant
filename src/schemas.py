"""Lightweight data structures shared across the pipeline.

Kept free of LangChain imports so the pure logic (fusion, citations) can be
unit-tested without installing the full stack."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


class IndexNotFoundError(RuntimeError):
    """Raised when the vector index has not been built yet."""


class LLMConfigError(RuntimeError):
    """Raised when the LLM provider is misconfigured (e.g. missing API key)."""


@dataclass
class RetrievedChunk:
    """A candidate chunk plus the scores it collected along the pipeline."""

    doc: Any  # langchain_core.documents.Document (or any object with .page_content/.metadata)
    vector_rank: Optional[int] = None
    vector_score: Optional[float] = None
    bm25_rank: Optional[int] = None
    bm25_score: Optional[float] = None
    rrf_score: float = 0.0
    rerank_score: Optional[float] = None

    @property
    def chunk_id(self) -> str:
        return self.doc.metadata["chunk_id"]

    @property
    def source(self) -> str:
        return self.doc.metadata.get("source", "unknown")

    @property
    def page(self) -> Optional[int]:
        return self.doc.metadata.get("page")

    @property
    def section(self) -> Optional[str]:
        return self.doc.metadata.get("section")

    @property
    def found_by(self) -> str:
        if self.vector_rank and self.bm25_rank:
            return "both"
        return "vector" if self.vector_rank else "keyword"


@dataclass
class SourceRef:
    """A document cited in an answer."""

    source: str
    pages: list[int] = field(default_factory=list)
    sections: list[str] = field(default_factory=list)
    snippet: str = ""

    def label(self) -> str:
        if self.pages:
            pages = ", ".join(str(p) for p in sorted(set(self.pages)))
            return f"{self.source} (p. {pages})"
        return self.source


@dataclass
class RAGResponse:
    answer: str
    sources: list[SourceRef]
    standalone_question: str
    found: bool
    context_chunks: list[RetrievedChunk] = field(default_factory=list)
    candidates: list[RetrievedChunk] = field(default_factory=list)
    timings: dict[str, float] = field(default_factory=dict)
    route: str = "docs"  # "docs" = grounded in documents, "chat" = answered from the conversation
    # Set when a multi-part message was split; each part was searched separately.
    sub_questions: list[str] = field(default_factory=list)
