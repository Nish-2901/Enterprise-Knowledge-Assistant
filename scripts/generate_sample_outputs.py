"""Produce the project's sample outputs from the sample inputs.

Runs, in order:
  1. Ingestion of data/documents          -> sample_outputs/ingestion_report.md
  2. Every conversation in                -> sample_outputs/qa_transcript.md
     sample_data/sample_questions.json       sample_outputs/qa_results.json
  3. Retrieval strategy comparison        -> sample_outputs/retrieval_evaluation.md

Usage:  python scripts/generate_sample_outputs.py [--skip-ingest] [--delay SECONDS]

On Gemini's free tier, use --delay 5 to stay under the per-minute request
limit (each question makes up to three LLM calls: route, rewrite, answer).
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from config import settings  # noqa: E402
from src.ingestion import run_ingestion  # noqa: E402
from src.logging_setup import setup_logging  # noqa: E402
from src.memory import ConversationMemory  # noqa: E402
from src.rag_pipeline import KnowledgeAssistant  # noqa: E402

OUT = ROOT / "sample_outputs"
LLM_LABEL = ""
QUESTIONS = ROOT / "sample_data" / "sample_questions.json"


def write_ingestion_report(report) -> None:
    lines = [
        "# Ingestion report", "",
        f"- Files indexed: {len(report.files)}",
        f"- Pages/sections loaded: {report.n_sections}",
        f"- Chunks created: {report.n_chunks} (size {settings.chunk_size}, overlap {settings.chunk_overlap})",
        f"- Embedding model: {settings.embedding_model}",
        f"- Time: {report.seconds:.1f}s", "", "## Files", "",
        *[f"- {f}" for f in report.files],
    ]
    if report.errors:
        lines += ["", "## Skipped", "", *[f"- {e}" for e in report.errors]]
    (OUT / "ingestion_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_conversations(assistant: KnowledgeAssistant, delay: float = 0.0) -> list[dict]:
    data = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    results = []
    for conv in data["conversations"]:
        memory = ConversationMemory(settings.memory_turns)  # fresh memory per conversation
        turns = []
        for question in conv["turns"]:
            print(f"  Q: {question}")
            if delay:
                time.sleep(delay)
            r = assistant.ask(question, history=memory.window(), full_history=memory.recent(20))
            memory.add_turn(question, r.answer)
            turns.append({
                "question": question,
                "route": r.route,
                "sub_questions": r.sub_questions,
                "standalone_question": r.standalone_question,
                "answer": r.answer,
                "found": r.found,
                "sources": [s.label() for s in r.sources],
                "passages": [
                    {"source": c.source, "page": c.page, "section": c.section,
                     "found_by": c.found_by, "vector_rank": c.vector_rank, "bm25_rank": c.bm25_rank,
                     "rerank_score": None if c.rerank_score is None else round(c.rerank_score, 3)}
                    for c in r.context_chunks
                ],
                "timings_s": r.timings,
            })
        results.append({"name": conv["name"], "demonstrates": conv["demonstrates"], "turns": turns})
    return results


def write_transcript(results: list[dict]) -> None:
    lines = [
        "# Sample Q&A transcript", "",
        f"Generated {time.strftime('%Y-%m-%d %H:%M')} with LLM `{LLM_LABEL}`, "
        f"embeddings `{settings.embedding_model}`, reranker `{settings.reranker_model}` "
        f"on {platform.system()}.", "",
    ]
    for conv in results:
        lines += [f"## {conv['name']}", "", f"*Demonstrates: {conv['demonstrates']}*", ""]
        for t in conv["turns"]:
            lines += [f"**User:** {t['question']}", ""]
            if len(t["sub_questions"]) > 1:
                lines += ["*Split into separate questions, each searched separately:*",
                          *[f"{i}. {q}" for i, q in enumerate(t["sub_questions"], start=1)], ""]
            elif t["route"] == "chat":
                lines += ["*Routed to conversation history (no document search).*", ""]
            elif t["standalone_question"] != t["question"]:
                lines += [f"*Rewritten for search:* {t['standalone_question']}", ""]
            lines += [f"**Assistant:** {t['answer']}", ""]
            if t["sources"]:
                lines += ["Sources:", *[f"- {s}" for s in t["sources"]], ""]
            if t["passages"]:
                found_by = ", ".join(f"{p['source']} ({p['found_by']})" for p in t["passages"])
                lines += [f"<sub>Context passages: {found_by}. "
                          f"Total time {sum(t['timings_s'].values()):.1f}s.</sub>", ""]
        lines += ["---", ""]
    (OUT / "qa_transcript.md").write_text("\n".join(lines), encoding="utf-8")
    (OUT / "qa_results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-ingest", action="store_true", help="reuse the existing index")
    parser.add_argument("--delay", type=float, default=0.0, help="seconds to wait between questions")
    args = parser.parse_args()

    setup_logging(settings.log_dir, settings.log_level)
    OUT.mkdir(exist_ok=True)

    if not args.skip_ingest:
        print("1/3 Building index…")
        write_ingestion_report(run_ingestion(settings))

    print("2/3 Running sample conversations…")
    global LLM_LABEL
    assistant = KnowledgeAssistant(settings)
    LLM_LABEL = assistant.llm_label
    write_transcript(run_conversations(assistant, args.delay))

    print("3/3 Evaluating retrieval strategies…")
    from evaluate_retrieval import run_evaluation, to_markdown

    rows = run_evaluation(assistant.retriever, assistant.reranker, settings.max_candidates)
    (OUT / "retrieval_evaluation.md").write_text(to_markdown(rows, assistant.n_chunks), encoding="utf-8")

    print(f"\nDone. Outputs written to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
