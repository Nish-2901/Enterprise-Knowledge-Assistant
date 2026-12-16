"""Hybrid retrieval: semantic (FAISS) + keyword (BM25), fused with RRF.

Why both?
- Vector search understands meaning: "time off for a new baby" finds the
  paternity leave section even without shared words.
- BM25 nails exact terms the embedding model may blur: policy codes
  (HR-POL-003), product names (GlobalProtect), acronyms (PF, LOP).
"""
from __future__ import annotations

from langchain_community.retrievers import BM25Retriever
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document

from .fusion import reciprocal_rank_fusion
from .schemas import RetrievedChunk
from .text_utils import tokenize


class HybridRetriever:
    def __init__(
        self,
        vector_store: FAISS,
        chunks: list[Document],
        vector_k: int = 10,
        bm25_k: int = 10,
        vector_weight: float = 0.5,
        bm25_weight: float = 0.5,
        rrf_k: int = 60,
    ):
        self.vector_store = vector_store
        self.bm25 = BM25Retriever.from_documents(chunks, k=bm25_k, preprocess_func=tokenize)
        self.vector_k, self.bm25_k = vector_k, bm25_k
        self.vector_weight, self.bm25_weight = vector_weight, bm25_weight
        self.rrf_k = rrf_k

    def vector_search(self, query: str) -> list[tuple[Document, float]]:
        return self.vector_store.similarity_search_with_score(query, k=self.vector_k)

    def keyword_search(self, query: str) -> list[tuple[Document, float]]:
        """BM25 ranking. We read scores from the retriever's underlying
        BM25Okapi model so they can be shown in the debug view."""
        scores = self.bm25.vectorizer.get_scores(self.bm25.preprocess_func(query))
        ranked = sorted(zip(self.bm25.docs, scores), key=lambda x: x[1], reverse=True)
        return [(d, float(s)) for d, s in ranked[: self.bm25_k] if s > 0]

    def search(self, query: str, limit: int | None = None) -> list[RetrievedChunk]:
        return reciprocal_rank_fusion(
            self.vector_search(query),
            self.keyword_search(query),
            vector_weight=self.vector_weight,
            bm25_weight=self.bm25_weight,
            k=self.rrf_k,
            limit=limit,
        )
