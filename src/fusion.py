"""Weighted Reciprocal Rank Fusion (RRF).

Vector scores (cosine similarity) and BM25 scores live on completely
different scales, so adding them directly is meaningless. RRF ignores raw
scores and fuses on *rank*:

    rrf(d) = sum_i  w_i / (k + rank_i(d))

A chunk ranked highly by both retrievers floats to the top; a chunk found by
only one retriever still gets credit. k (default 60, from Cormack et al.,
2009) dampens the advantage of the very top ranks.
"""
from __future__ import annotations

from typing import Any, Sequence

from .schemas import RetrievedChunk


def reciprocal_rank_fusion(
    vector_results: Sequence[tuple[Any, float]],
    bm25_results: Sequence[tuple[Any, float]],
    vector_weight: float = 0.5,
    bm25_weight: float = 0.5,
    k: int = 60,
    limit: int | None = None,
) -> list[RetrievedChunk]:
    """Fuse two ranked lists of (document, score) into RetrievedChunks.

    Documents are matched across lists by ``metadata["chunk_id"]``.
    """
    merged: dict[str, RetrievedChunk] = {}

    for rank, (doc, score) in enumerate(vector_results, start=1):
        cid = doc.metadata["chunk_id"]
        item = merged.setdefault(cid, RetrievedChunk(doc=doc))
        item.vector_rank, item.vector_score = rank, float(score)
        item.rrf_score += vector_weight / (k + rank)

    for rank, (doc, score) in enumerate(bm25_results, start=1):
        cid = doc.metadata["chunk_id"]
        item = merged.setdefault(cid, RetrievedChunk(doc=doc))
        item.bm25_rank, item.bm25_score = rank, float(score)
        item.rrf_score += bm25_weight / (k + rank)

    fused = sorted(merged.values(), key=lambda c: c.rrf_score, reverse=True)
    return fused[:limit] if limit else fused
