"""The Knowledge Assistant pipeline.

    question + history
        -> route: about the documents, or about the chat itself?
           (CHAT -> answer from the conversation history, no retrieval)
        -> condense into a standalone question      (memory-aware)
        -> hybrid retrieval (FAISS + BM25, RRF)     (candidates)
        -> cross-encoder rerank + relevance filter  (final context)
        -> grounded LLM answer with [n] citations
        -> parse citations -> source list
"""
from __future__ import annotations

import logging
import time
from typing import Callable, Optional, Sequence

from langchain_core.messages import BaseMessage
from langchain_core.output_parsers import StrOutputParser

from config import Settings

from .citations import (
    NOT_FOUND_MESSAGE,
    build_sources,
    extract_cited_indices,
    format_context,
    is_not_found,
    strip_invalid_citations,
)
from .llm import get_llm
from .prompts import ANSWER_PROMPT, CHAT_PROMPT, CONDENSE_PROMPT, ROUTE_PROMPT
from .reranker import CrossEncoderReranker, PassthroughReranker
from .retrieval import HybridRetriever
from .routing import ROUTE_CHAT, ROUTE_DOCS, parse_route
from .schemas import RAGResponse
from .vector_store import load_index

logger = logging.getLogger(__name__)
ProgressFn = Callable[[str], None]


class KnowledgeAssistant:
    def __init__(self, settings: Settings):
        problems = settings.validate()
        if problems:
            raise ValueError("Invalid configuration: " + " ".join(problems))
        self.settings = settings
        store, chunks = load_index(settings.index_dir, settings.chunks_path, settings.embedding_model)
        self.n_chunks = len(chunks)
        self.documents = sorted({c.metadata["source"] for c in chunks})
        self.retriever = HybridRetriever(
            store, chunks,
            vector_k=settings.vector_k, bm25_k=settings.bm25_k,
            vector_weight=settings.vector_weight, bm25_weight=settings.bm25_weight,
            rrf_k=settings.rrf_k,
        )
        try:
            self.reranker = CrossEncoderReranker(settings.reranker_model)
        except Exception:
            logger.exception("Reranker failed to load; falling back to hybrid-search order")
            self.reranker = PassthroughReranker()
        llm, self.llm_label = get_llm(settings.llm_provider, settings.llm_model, settings.llm_temperature)
        self.condense_chain = CONDENSE_PROMPT | llm | StrOutputParser()
        self.answer_chain = ANSWER_PROMPT | llm | StrOutputParser()
        self.route_chain = ROUTE_PROMPT | llm | StrOutputParser()
        self.chat_chain = CHAT_PROMPT | llm | StrOutputParser()

    # ------------------------------------------------------------------
    def condense_question(self, question: str, history: Sequence[BaseMessage]) -> str:
        if not history:
            return question
        rewritten = self.condense_chain.invoke({"question": question, "chat_history": list(history)})
        rewritten = rewritten.strip().strip('"').strip()
        return rewritten or question

    def route(self, question: str, history: Sequence[BaseMessage]) -> str:
        try:
            raw = self.route_chain.invoke({"question": question, "chat_history": list(history)})
        except Exception:
            logger.exception("Router failed; defaulting to document search")
            return ROUTE_DOCS
        return parse_route(raw)

    def ask(
        self,
        question: str,
        history: Sequence[BaseMessage] = (),
        top_n: Optional[int] = None,
        min_score: Optional[float] = None,
        progress: Optional[ProgressFn] = None,
        full_history: Optional[Sequence[BaseMessage]] = None,
        user_name: str = "",
    ) -> RAGResponse:
        """Answer a question.

        history: the recent window used for query rewriting and grounding.
        full_history: the whole conversation, used for questions about the chat
            itself ("what did I ask before?"). Defaults to history.
        """
        s = self.settings
        top_n = top_n or s.rerank_top_n
        min_score = s.rerank_min_score if min_score is None else min_score
        notify = progress or (lambda _msg: None)
        timings: dict[str, float] = {}

        def timed(name: str, fn, *args, **kwargs):
            t = time.perf_counter()
            out = fn(*args, **kwargs)
            timings[name] = round(time.perf_counter() - t, 3)
            return out

        # 0. Is this about the documents or about our conversation?
        notify("Reading your message…")
        route = timed("route", self.route, question, history)
        logger.info("Routed %r -> %s", question, route)
        if route == ROUTE_CHAT:
            notify("Looking back through our conversation…")
            answer = timed("generate", self.chat_chain.invoke, {
                "question": question,
                "chat_history": list(full_history if full_history is not None else history),
                "user_name": user_name or "a Lumora employee",
            }).strip()
            return RAGResponse(answer=answer, sources=[], standalone_question=question,
                               found=True, timings=timings, route=ROUTE_CHAT)

        # 1. Memory-aware query rewriting
        if history:
            notify("Understanding your follow-up question…")
        standalone = timed("condense", self.condense_question, question, history)
        logger.info("Question rewritten: %r -> %r", question, standalone)

        # 2. Hybrid retrieval
        notify("Searching the documents (semantic + keyword)…")
        candidates = timed("retrieve", self.retriever.search, standalone, limit=s.max_candidates)

        # 3. Rerank and drop irrelevant chunks
        notify("Reranking the best matches…")
        reranked = timed("rerank", self.reranker.rerank, standalone, candidates, top_n=top_n)
        context_chunks = [c for c in reranked if c.rerank_score is None or c.rerank_score >= min_score]

        # Hallucination guard #1: nothing relevant -> don't even ask the LLM.
        if not context_chunks:
            return RAGResponse(
                answer=NOT_FOUND_MESSAGE, sources=[], standalone_question=standalone,
                found=False, context_chunks=[], candidates=candidates, timings=timings,
            )

        # 4. Grounded generation
        notify("Writing the answer…")
        answer = timed("generate", self.answer_chain.invoke, {
            "context": format_context(context_chunks),
            "question": standalone,
            "chat_history": list(history),
        }).strip()

        # Hallucination guard #2: model says the context didn't contain it.
        if is_not_found(answer):
            return RAGResponse(
                answer=NOT_FOUND_MESSAGE, sources=[], standalone_question=standalone,
                found=False, context_chunks=context_chunks, candidates=candidates, timings=timings,
            )

        # 5. Citations: keep only valid markers, list the documents cited.
        answer = strip_invalid_citations(answer, len(context_chunks))
        cited = extract_cited_indices(answer, len(context_chunks))
        sources = build_sources(context_chunks, cited)
        logger.info("Answered with %d passages, cited %s, timings %s", len(context_chunks), cited, timings)

        return RAGResponse(
            answer=answer, sources=sources, standalone_question=standalone, found=True,
            context_chunks=context_chunks, candidates=candidates, timings=timings,
        )
