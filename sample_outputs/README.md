# Sample outputs

Generated from `sample_data/sample_questions.json` and `data/documents/` by:

```bash
python scripts/generate_sample_outputs.py
```

| File | Contents |
|---|---|
| `ingestion_report.md` | Files indexed, chunk counts, timing |
| `qa_transcript.md` | Readable transcript of all sample conversations: rewritten queries, answers, sources |
| `qa_results.json` | The same, with per-passage retrieval details (which retriever found it, ranks, rerank scores, timings) |
| `retrieval_evaluation.md` | Hit@4 / MRR for vector-only, BM25-only, hybrid, and hybrid + rerank |
| `screenshots/` | UI screenshots: sign-in, home, memory + chat recall, sources + "not found" |

Regenerate these after changing documents, models or retrieval settings.
