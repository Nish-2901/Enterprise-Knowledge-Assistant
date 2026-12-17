"""The Knowledge Assistant pipeline.

    question + history
        -> several questions in one message?  -> split them (decompose.py),
           search for each part separately, answer every part in one reply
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
from dataclasses import dataclass, field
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
from .decompose import (
    ABOUT_CONVERSATION,
    SubQuestion,
    format_questions,
    looks_multi_part,
    merge_contexts,
    parse_sub_questions,
)
from .llm import get_llm
from .prompts import ANSWER_PROMPT, CHAT_PROMPT, CONDENSE_PROMPT, DECOMPOSE_PROMPT, ROUTE_PROMPT
from .reranker import CrossEncoderReranker, PassthroughReranker
from .retrieval import HybridRetriever
from .routing import ROUTE_CHAT, ROUTE_DOCS, parse_route
from .schemas import RAGResponse, RetrievedChunk
from .vector_store import load_index

logger = logging.getLogger(__name__)
ProgressFn = Callable[[str], None]
MAX_MULTI_CONTEXT = 8  # passages given to the LLM for a multi-part message


@dataclass
class _Grounded:
    """Result of the search -> rerank -> grounded-answer steps."""
    answer: str
    found: bool
    context_chunks: list[RetrievedChunk] = field(default_factory=list)
    candidates: list[RetrievedChunk] = field(default_factory=list)
    sources: list = field(default_factory=list)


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
        self.decompose_chain = DECOMPOSE_PROMPT | llm | StrOutputParser()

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

    def decompose(self, question: str, history: Sequence[BaseMessage]) -> Optional[list[SubQuestion]]:
        """Split a multi-part message; None means 'treat it as one question'."""
        try:
            raw = self.decompose_chain.invoke({"question": question, "chat_history": list(history)})
        except Exception:
            logger.exception("Decomposition failed; answering as one question")
            return None
        return parse_sub_questions(raw)

    def _retrieve(self, query: str, top_n: int, min_score: float, timed, step: str = ""):
        """Hybrid search + rerank + relevance filter for one query."""
        candidates = timed(f"retrieve{step}", self.retriever.search, query, limit=self.settings.max_candidates)
        reranked = timed(f"rerank{step}", self.reranker.rerank, query, candidates, top_n=top_n)
        kept = [c for c in reranked if c.rerank_score is None or c.rerank_score >= min_score]
        return kept, candidates

    def _grounded_answer(self, context_chunks, candidates, question_text: str,
                         history: Sequence[BaseMessage], timed) -> _Grounded:
        """Steps 4-5: grounded generation, the 'not found' guards and citations."""
        # Hallucination guard #1: nothing relevant -> don't even ask the LLM.
        if not context_chunks:
            return _Grounded(NOT_FOUND_MESSAGE, False, [], candidates)
        answer = timed("generate", self.answer_chain.invoke, {
            "context": format_context(context_chunks),
            "question": question_text,
            "chat_history": list(history),
        }).strip()
        # Hallucination guard #2: model says the context didn't contain it.
        if is_not_found(answer):
            return _Grounded(NOT_FOUND_MESSAGE, False, context_chunks, candidates)
        answer = strip_invalid_citations(answer, len(context_chunks))
        cited = extract_cited_indices(answer, len(context_chunks))
        logger.info("Answered with %d passages, cited %s", len(context_chunks), cited)
        return _Grounded(answer, True, context_chunks, candidates, build_sources(context_chunks, cited))

    def _answer_parts(self, message: str, parts: list[SubQuestion], history, full_history,
                      user_name: str, top_n: int, min_score: float, notify, timed, timings) -> RAGResponse:
        """Multi-part message: search each document question separately, then
        answer them together; questions about the chat use the history."""
        doc_qs = [p.question for p in parts if p.about != ABOUT_CONVERSATION]
        chat_qs = [p.question for p in parts if p.about == ABOUT_CONVERSATION]
        logger.info("Split %r into %d parts: %s", message, len(parts), [p.question for p in parts])

        grounded = _Grounded("", False)
        if doc_qs:
            per_question, all_candidates = [], {}
            for i, q in enumerate(doc_qs, start=1):
                notify(f"Searching the documents for part {i} of {len(doc_qs)}…")
                kept, candidates = self._retrieve(q, top_n, min_score, timed, step=f" {i}")
                per_question.append(kept)
                for c in candidates:
                    all_candidates.setdefault(c.chunk_id, c)
            context = merge_contexts(per_question, cap=MAX_MULTI_CONTEXT)
            notify("Writing the answer…")
            question_text = doc_qs[0] if len(doc_qs) == 1 else format_questions(doc_qs)
            grounded = self._grounded_answer(context, list(all_candidates.values()), question_text,
                                             history, timed)

        answer = grounded.answer
        if chat_qs:
            notify("Looking back through our conversation…")
            # Only the conversation questions and the real history go in: listing the
            # document questions here led the model to answer them without sources.
            chat_answer = timed("generate_chat", self.chat_chain.invoke, {
                "question": " ".join(chat_qs),
                "chat_history": list(full_history if full_history is not None else history),
                "user_name": user_name or "a Lumora employee",
            }).strip()
            answer = f"{answer}\n\n**About our conversation:** {chat_answer}" if doc_qs else chat_answer

        return RAGResponse(
            answer=answer, sources=grounded.sources,
            standalone_question=" | ".join(p.question for p in parts),
            found=grounded.found or bool(chat_qs),
            context_chunks=grounded.context_chunks, candidates=grounded.candidates, timings=timings,
            route=ROUTE_DOCS if doc_qs else ROUTE_CHAT, sub_questions=[p.question for p in parts],
        )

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

        # 0. Several questions in one message? Answer each part.
        if looks_multi_part(question):
            notify("Splitting your message into separate questions…")
            parts = timed("decompose", self.decompose, question, history)
            if parts and len(parts) > 1:
                return self._answer_parts(question, parts, history, full_history, user_name,
                                          top_n, min_score, notify, timed, timings)

        # 1. Is this about the documents or about our conversation?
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

        # 2. Memory-aware query rewriting
        if history:
            notify("Understanding your follow-up question…")
        standalone = timed("condense", self.condense_question, question, history)
        logger.info("Question rewritten: %r -> %r", question, standalone)

        # 3. Hybrid retrieval, then rerank and drop irrelevant chunks
        notify("Searching the documents (semantic + keyword)…")
        context_chunks, candidates = self._retrieve(standalone, top_n, min_score, timed)

        # 4-5. Grounded answer with the 'not found' guards and citations
        notify("Writing the answer…")
        g = self._grounded_answer(context_chunks, candidates, standalone, history, timed)
        logger.info("Timings %s", timings)
        return RAGResponse(
            answer=g.answer, sources=g.sources, standalone_question=standalone, found=g.found,
            context_chunks=g.context_chunks, candidates=g.candidates, timings=timings,
        )
