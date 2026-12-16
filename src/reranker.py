"""Cross-encoder reranking.

The first-stage retrievers (bi-encoder + BM25) are fast but shallow: query
and chunk are scored independently. A cross-encoder reads the query and the
chunk *together* through one transformer, which is much more accurate but
too slow to run over the whole corpus. So we run it only on the ~15 fused
candidates and keep the best few for the LLM.

Scores are mapped to 0-1 so a single threshold can reject chunks that are
not actually relevant — a key part of hallucination handling.
"""
from __future__ import annotations

import math
from typing import Sequence

from .schemas import RetrievedChunk


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


class CrossEncoderReranker:
    available = True

    def __init__(self, model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"):
        from sentence_transformers import CrossEncoder

        self.model = CrossEncoder(model_name, max_length=512, device="cpu")

    def rerank(self, query: str, candidates: Sequence[RetrievedChunk], top_n: int = 4) -> list[RetrievedChunk]:
        if not candidates:
            return []
        pairs = [(query, c.doc.page_content) for c in candidates]
        raw = [float(s) for s in self.model.predict(pairs)]
        # Some sentence-transformers versions return logits, others
        # probabilities; normalise to 0-1 either way.
        if min(raw) < 0.0 or max(raw) > 1.0:
            raw = [_sigmoid(s) for s in raw]
        for c, s in zip(candidates, raw):
            c.rerank_score = s
        return sorted(candidates, key=lambda c: c.rerank_score, reverse=True)[:top_n]


class PassthroughReranker:
    """Fallback used when the cross-encoder can't be loaded (e.g. offline on
    first run). Keeps the hybrid-search order and leaves rerank_score empty,
    so the relevance threshold is skipped and the LLM's own grounding rules
    remain the safeguard. The UI shows a warning when this is active."""

    available = False

    def rerank(self, query: str, candidates: Sequence[RetrievedChunk], top_n: int = 4) -> list[RetrievedChunk]:
        return list(candidates)[:top_n]
