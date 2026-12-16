"""Compare retrieval strategies on a small labelled question set.

Measures, for each strategy, whether the correct source document appears in
the top-k results (Hit@k) and how high it ranks (MRR). No LLM calls needed.

Usage:  python scripts/evaluate_retrieval.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import settings  # noqa: E402
from src.reranker import CrossEncoderReranker  # noqa: E402
from src.retrieval import HybridRetriever  # noqa: E402
from src.vector_store import load_index  # noqa: E402

# (question, expected source document, expected keyword in the top chunk)
EVAL_SET = [
    ("How many days of annual leave can I carry forward?", "Leave_Policy.pdf", "10 days"),
    ("What happens to unused sick leave at year end?", "Leave_Policy.pdf", "does not carry forward"),
    ("How much time off do new fathers get?", "Leave_Policy.pdf", "paternity"),
    ("What is the notice period after confirmation?", "Employee_Handbook.pdf", "60 days"),
    ("How much is the referral bonus?", "Employee_Handbook.pdf", "50,000"),
    ("What is the sum insured under group health insurance?", "Benefits_Guide.pdf", "5,00,000"),
    ("How much does the company contribute to PF?", "Benefits_Guide.pdf", "12%"),
    ("How often do I need to change my password?", "IT_Security_Policy.docx", "90 days"),
    ("What should I do if my laptop is stolen?", "IT_Security_Policy.docx", "1 hour"),
    ("Which VPN do we use for remote access?", "IT_Security_Policy.docx", "GlobalProtect"),
    ("What is the hotel limit in tier-1 cities?", "Travel_and_Expense_Policy.docx", "8,000"),
    ("What is the daily allowance for international trips?", "Travel_and_Expense_Policy.docx", "USD 75"),
    ("How many days a week can I work from home?", "Remote_Work_Policy.docx", "2 days"),
    ("Is there an allowance for buying a desk for home?", "Remote_Work_Policy.docx", "20,000"),
    ("Can I accept a gift from a vendor?", "Code_of_Conduct.md", "3,000"),
    ("How do I report an ethics concern anonymously?", "Code_of_Conduct.md", "Ethics Hotline"),
    ("Who should I contact about payroll?", "Company_FAQ.txt", "Payroll"),
    ("How do I book a meeting room?", "Company_FAQ.txt", "room finder"),
]
K = 4


def evaluate(name: str, rank_fn) -> dict:
    hits, rr, kw_hits = 0, 0.0, 0
    for question, expected, keyword in EVAL_SET:
        docs = rank_fn(question)[:K]
        sources = [d.metadata["source"] for d in docs]
        if expected in sources:
            hits += 1
            rr += 1 / (sources.index(expected) + 1)
        if docs and keyword.lower() in docs[0].page_content.lower():
            kw_hits += 1
    n = len(EVAL_SET)
    return {"strategy": name, f"hit@{K}": hits / n, "mrr": rr / n, "top1_has_answer": kw_hits / n}


def run_evaluation(retriever, reranker, max_candidates: int) -> list[dict]:
    strategies = {
        "vector only": lambda q: [d for d, _ in retriever.vector_search(q)],
        "bm25 only": lambda q: [d for d, _ in retriever.keyword_search(q)],
        "hybrid (RRF)": lambda q: [c.doc for c in retriever.search(q, max_candidates)],
        "hybrid + rerank": lambda q: [
            c.doc for c in reranker.rerank(q, retriever.search(q, max_candidates), top_n=K)
        ],
    }
    return [evaluate(name, fn) for name, fn in strategies.items()]


def to_markdown(rows: list[dict], n_chunks: int) -> str:
    lines = [
        "# Retrieval evaluation",
        "",
        f"{len(EVAL_SET)} labelled questions over {n_chunks} chunks. "
        f"Hit@{K}: correct document in the top {K}. MRR: mean reciprocal rank of the correct "
        "document. Top-1 has answer: the first chunk contains the expected fact.",
        "",
        f"| Strategy | Hit@{K} | MRR | Top-1 has answer |",
        "|---|---|---|---|",
    ]
    for r in rows:
        lines.append(f"| {r['strategy']} | {r[f'hit@{K}']:.2f} | {r['mrr']:.2f} | {r['top1_has_answer']:.2f} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    store, chunks = load_index(settings.index_dir, settings.chunks_path, settings.embedding_model)
    retriever = HybridRetriever(store, chunks, vector_k=settings.vector_k, bm25_k=settings.bm25_k,
                                vector_weight=settings.vector_weight, bm25_weight=settings.bm25_weight,
                                rrf_k=settings.rrf_k)
    reranker = CrossEncoderReranker(settings.reranker_model)
    print(to_markdown(run_evaluation(retriever, reranker, settings.max_candidates), len(chunks)))


if __name__ == "__main__":
    main()
