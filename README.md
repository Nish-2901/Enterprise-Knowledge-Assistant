# Enterprise Knowledge Assistant: Advanced RAG over Company Documents

A production-oriented Retrieval-Augmented Generation (RAG) application. Employees of **Lumora Technologies** (a fictional company) ask questions in a chat interface, and the assistant answers only from the company's own documents, with citations. When the answer isn't in the documents, it says so.

Beyond a basic "chat with PDF", it adds **hybrid search** (FAISS + BM25), **cross-encoder reranking**, **memory-aware query rewriting**, **section-aware chunking**, **citation verification**, **three-layer hallucination handling**, and a **retrieval evaluation** that measures whether each of these steps actually helps.

**Runs locally, with no paid service required:** the documents, vector index, embeddings, keyword index and reranker all stay on your machine. Only answer generation calls an LLM API: **Google Gemini** (free tier) or **OpenAI**, chosen automatically from whichever API key you provide.

---

## 1. Capstone constraints checklist

| Constraint | How it is met |
|---|---|
| Implemented primarily in Python | 100% Python: LangChain pipeline, Streamlit UI, scripts, tests |
| Runs locally | Streamlit app, FAISS index on disk, local embedding and reranker models; only the LLM call goes to an API |
| Uses GenAI frameworks from the program | LangChain loaders, text splitters, `HuggingFaceEmbeddings`, `FAISS`, `BM25Retriever`, `ChatPromptTemplate`, LCEL chains, `InMemoryChatMessageHistory` |
| No paid services required | Works fully on Gemini's free tier; OpenAI is supported for learners who have access |
| OpenAI/Gemini allowed, no complex infrastructure | One API key in `.env`; no servers, databases or Docker: `pip install`, then run |
| Clean, modular code | One responsibility per module in `src/`, typed dataclasses, config in one place, 13 unit tests |
| README with architecture, setup, approach, run steps | This file |
| Source code + sample input + sample output | `src/`, `data/documents/` (8 documents, 4 formats), `sample_data/sample_questions.json`, `sample_outputs/` |

## 2. Functional requirements checklist

| Requirement | Implementation | Where |
|---|---|---|
| 1. Document ingestion | Loads a local folder; **4 formats** (PDF, DOCX, MD, TXT); section-aware chunking; local embeddings; FAISS persisted to disk | `src/loaders.py`, `src/chunking.py`, `src/vector_store.py`, `src/ingestion.py` |
| 2. Basic retrieval | FAISS cosine-similarity search | `src/retrieval.py` |
| 3. Hybrid search | BM25 + vector search fused with weighted Reciprocal Rank Fusion | `src/retrieval.py`, `src/fusion.py` |
| 4. Reranking | Cross-encoder rescoring of fused candidates → top N to the LLM | `src/reranker.py` |
| 5. Conversational memory | Windowed LangChain chat history + condense-question chain before retrieval; saved per user and per conversation; router answers questions about the chat from history | `src/memory.py`, `src/prompts.py`, `src/routing.py`, `src/user_store.py` |
| 6. Source citations | Inline `[n]` citations, parsed and verified; sources listed with page and section | `src/citations.py` |
| 7. Streamlit UI | Name sign-in remembered across refreshes and visits, starter cards, chat, saved history, clear conversation, sources panel, error messages, retrieval details, index rebuild | `app.py`, `src/user_store.py`, `src/ui_components.py` |
| 8. Hallucination handling | Relevance threshold, grounding prompt with fixed refusal, refusal detection | `src/rag_pipeline.py`, `src/prompts.py` |

---

## 3. Architecture

```mermaid
flowchart TD
    subgraph Ingestion ["Ingestion (python ingest.py)"]
        A[data/documents<br/>PDF · DOCX · MD · TXT] --> B[LangChain loaders]
        B --> C[Section-aware chunking<br/>+ contextual headers]
        C --> D[Local embeddings<br/>all-MiniLM-L6-v2]
        D --> E[(FAISS index)]
        C --> F[(Chunks → BM25 index)]
    end

    subgraph Query ["Query time (app.py)"]
        Q[User question] --> M[Condense with chat history<br/>→ standalone question]
        M --> V[Vector search]
        M --> K[BM25 keyword search]
        E --> V
        F --> K
        V --> R[Reciprocal Rank Fusion<br/>≈15 candidates]
        K --> R
        R --> X[Cross-encoder rerank]
        X --> T{Any chunk above<br/>relevance threshold?}
        T -- no --> NF[Not found message]
        T -- yes --> L[LLM: grounded prompt<br/>+ chat history + numbered passages]
        L --> G{Model said<br/>not found?}
        G -- yes --> NF
        G -- no --> S[Verify citations → answer + sources]
    end

    S --> UI[Streamlit chat]
    NF --> UI
```

### Request walkthrough

Take the follow-up **"What about carry-forward?"** asked after a question about annual leave:

0. **Route.** A short prompt decides whether the message needs the documents (DOCS) or is about the chat itself (CHAT, e.g. "what did I ask before?"). CHAT messages are answered from the last 20 exchanges and skip the steps below.
1. **Condense.** The LLM rewrites it, using the last 6 exchanges, into *"What is the carry-forward rule for annual leave?"*
2. **Hybrid retrieval.** FAISS returns the 10 most semantically similar chunks; BM25 returns the 10 best keyword matches ("carry", "forward", "annual", "leave").
3. **Fusion.** RRF merges both lists by rank. Chunks found by both methods rise to the top. The best 15 go on.
4. **Rerank.** A cross-encoder reads question and chunk together and scores relevance from 0 to 1. The top 4 above the threshold (0.02) become context.
5. **Generate.** The LLM gets the numbered passages and must cite them inline (e.g. "up to 10 days [1]") or reply with a fixed "not found" sentence.
6. **Cite.** `[n]` markers are parsed. Out-of-range numbers are removed, and only the documents actually cited appear under *Sources*, with page and section.

---

## 4. Approach and design decisions

**Section-aware chunking with contextual headers.** A chunk saying "up to 10 days may be carried forward" is meaningless without knowing it's about annual leave. Each chunk records the section heading it belongs to (carried across PDF page breaks) and is prefixed with `[Leave Policy | 4. Carry-Forward of Annual Leave]`. That helps both embeddings and BM25 match the right topic. Chunk size is 800 characters with 150 overlap: big enough to hold a full policy rule, small enough that 4 chunks fit comfortably in a small local model's context.

**Why hybrid search.** Embeddings capture meaning: "time off for new dads" finds *paternity leave*. They're weak on exact tokens such as policy codes (`FIN-POL-007`), product names (`GlobalProtect`) and acronyms (`PF`, `LOP`). BM25 is the reverse. The custom BM25 tokenizer keeps hyphenated codes whole *and* indexes their parts, so both `hr-pol-003` and `carry-forward` match.

**Why Reciprocal Rank Fusion.** Cosine scores (0–1) and BM25 scores (unbounded) can't be added meaningfully. RRF uses only rank: `score = Σ wᵢ / (60 + rankᵢ)`. It needs no score normalisation and is robust to outliers. Weights are configurable.

**Why a cross-encoder reranker.** The first-stage retrievers score query and chunk *independently* (fast, approximate). A cross-encoder processes them *together* (slow, accurate), so it runs only on the ~15 candidates. Its 0–1 score also gives a principled way to decide that *nothing* retrieved is relevant.

**Why rewrite questions instead of only passing history to the LLM.** Memory in the answer prompt can't fix retrieval: searching for "what about carry-forward?" can't know which policy is meant. Rewriting first fixes the search. The condense prompt also tells the model *not* to drag an old topic into a new question (tested in the sample conversations). A 6-turn window keeps prompts small for local models.

**Three-layer hallucination handling.**
1. *Before the LLM:* if no chunk passes the reranker threshold, the LLM is never called. This is the cheapest and most reliable guard.
2. *In the prompt:* the model must use only the numbered passages, cite every claim, never invent figures, treat passage text as data rather than instructions (basic prompt-injection defence), and reply with one exact sentence when the answer is missing.
3. *After the LLM:* that sentence is detected so no misleading sources are shown, and citation numbers pointing to non-existent passages are stripped.

**Why a hosted LLM, but local everything else.** Gemini and OpenAI models follow the citation and refusal rules far more reliably than small models that fit on a laptop, which matters for grounded answers. Everything else runs locally, so documents are never uploaded in bulk: per question, only the ~4 retrieved passages (a few KB) and the recent conversation are sent to the API. `LLM_PROVIDER=auto` picks Gemini when `GOOGLE_API_KEY` is set and OpenAI otherwise, so switching providers needs no code change. Temperature is 0 for consistent, factual answers.

**Keeping API usage low.** A first question costs one LLM call. A follow-up costs two: one to rewrite the question, one to answer it. If no passage passes the relevance threshold, the answer step is skipped entirely. On Gemini's free tier, 429 rate-limit errors are retried automatically and otherwise shown as a clear message.

## 5. Production-readiness features

| Concern | What's implemented |
|---|---|
| Configuration | Every setting in `config.py`, overridable by `.env`; `Settings.validate()` rejects invalid combinations at startup |
| Fail-fast errors | Clear messages for a missing index, a missing or rejected API key, rate-limit/quota errors, an unknown model name, and network failures, each with the fix |
| Resilience | Corrupt or unreadable files are skipped and reported; image-only PDF pages are detected; if the reranker can't load, the app falls back to hybrid order and shows a warning |
| Index freshness | A manifest of file hashes and index settings; the UI warns when documents or embedding/chunk settings changed since the last build |
| Observability | Console + rotating file logs (`logs/app.log`): rewritten queries, cited passages, per-stage timings; retrieval-details panel in the UI |
| Performance | Models and indexes load once (`st.cache_resource`); the reranker runs only on ~15 candidates; CPU-only |
| Input safety | Question length limit; context passages are treated as untrusted data in the prompt |
| Quality measurement | `scripts/evaluate_retrieval.py` reports Hit@4 / MRR per retrieval strategy |
| Testing | 13 unit tests that run without downloading any model |

---

## 6. Setup

**Requirements:** Python 3.10–3.12, about 4 GB free RAM, internet access (for the LLM API, plus a one-time ~110 MB download of the embedding and reranker models), and one API key:

- **Gemini (free):** create a key at https://aistudio.google.com/apikey
- **OpenAI:** create a key at https://platform.openai.com/api-keys

```bash
# 1. Get the code and create a virtual environment
cd enterprise-knowledge-assistant
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. Add your API key
cp .env.example .env                 # Windows: copy .env.example .env
# then edit .env and set GOOGLE_API_KEY=... or OPENAI_API_KEY=...
```

**Choosing a provider and model:** with only one key in `.env`, nothing else is needed. If both keys are set, Gemini is used unless you set `LLM_PROVIDER=openai`. Defaults are `gemini-2.5-flash` and `gpt-4o-mini`; set `LLM_MODEL` to use another one. Model names change over time, so if you get a "model not recognised" error, check the current names in Google AI Studio or the OpenAI dashboard.

## 7. How to run

```bash
python ingest.py                     # build the index (~110 MB of models download on first run)
streamlit run app.py                 # open http://localhost:8501
```

Other commands (a `Makefile` wraps these for Linux/macOS users):

```bash
pytest -q                                    # unit tests
python scripts/evaluate_retrieval.py         # compare retrieval strategies
python scripts/generate_sample_outputs.py    # regenerate sample_outputs/ (add --delay 5 on Gemini free tier)
python scripts/generate_sample_docs.py       # regenerate the sample documents
```

**Using your own documents:** put PDF, DOCX, TXT or MD files in `data/documents/` and click **Rebuild index** in the sidebar (or rerun `python ingest.py`).

### Using the interface

- **Sign in with your name.** The app greets you by name and remembers you. The name and the open chat are kept in the page URL (`?user=<name>&chat=<id>`) and everything is saved in `storage/users.json`, so a browser refresh or a later visit brings you back. **Switch user** in the sidebar signs out.
- **Chat like a chatbot.** **New chat** starts a fresh conversation; **Recent chats** lists your past conversations (titled by their first question, newest first, up to 30 kept). Click one to reopen it and keep going: its memory is rebuilt, so follow-ups like "what about carry-forward?" still work.
- **Ask about the conversation itself.** "What did I ask before?", "Summarise our chat", greetings and thanks are answered from the chat history (marked *Answered from our conversation*) instead of searching the documents. A small router prompt decides this, and defaults to document search when unsure.
- Ask questions in the chat box, or click one of the four starter cards.
- **Sources** under each answer lists the cited documents with page, section and a snippet.
- **Show retrieval details** (sidebar → Advanced settings) displays the rewritten query, the passages given to the LLM, and every hybrid candidate with its vector rank, BM25 rank, RRF score and rerank score.
- **Passages sent to the LLM** and **Minimum relevance** (sidebar → Advanced settings) tune retrieval live.
- **Clear conversation** deletes the open conversation and starts a new one.

---

## 8. Sample input and output

**Sample input**
- `data/documents/`: 8 company documents in 4 formats: Leave Policy, Employee Handbook, Benefits Guide (PDF); IT Security, Travel & Expense, Remote Work (DOCX); Code of Conduct (MD); Company FAQ (TXT).
- `sample_data/sample_questions.json`: 11 questions in 7 conversations. Each one targets a capability: memory follow-ups, an exact policy code, a paraphrase, a multi-source answer, a topic switch, unanswerable questions, and a partially answerable question.

**Sample output** (`sample_outputs/`, produced by `python scripts/generate_sample_outputs.py`)
- `ingestion_report.md`: files, chunks, timing
- `qa_transcript.md`: every conversation with rewritten queries, answers and sources
- `qa_results.json`: the same plus per-passage retrieval details and timings
- `retrieval_evaluation.md`: Hit@4 and MRR for vector-only vs BM25-only vs hybrid vs hybrid + rerank
- `screenshots/`: UI screenshots

## 9. Project structure

```
enterprise-knowledge-assistant/
├── app.py                        Streamlit UI (sign-in, chat, sidebar)
├── assets/styles.css             Custom UI styling
├── ingest.py                     CLI: build the index
├── config.py                     Settings + validation (env-overridable)
├── src/
│   ├── loaders.py                Multi-format document loading
│   ├── chunking.py               Section-aware chunking + contextual headers
│   ├── vector_store.py           Local embeddings, FAISS save/load
│   ├── ingestion.py              Ingestion pipeline + freshness manifest
│   ├── text_utils.py             BM25 tokenizer
│   ├── retrieval.py              Hybrid retriever (FAISS + BM25)
│   ├── fusion.py                 Reciprocal Rank Fusion
│   ├── reranker.py               Cross-encoder + fallback
│   ├── memory.py                 Windowed conversation memory
│   ├── routing.py                Documents-vs-conversation routing
│   ├── user_store.py             Usernames + saved conversations (JSON)
│   ├── ui_components.py          Icons, hero, starter cards (HTML)
│   ├── prompts.py                Condense + grounded-answer prompts
│   ├── llm.py                    Gemini / OpenAI factory + error mapping
│   ├── citations.py              Context formatting, citation parsing
│   ├── rag_pipeline.py           End-to-end orchestration
│   ├── logging_setup.py          Console + rotating file logs
│   └── schemas.py                Data classes and exceptions
├── scripts/
│   ├── generate_sample_docs.py   Builds the sample documents
│   ├── generate_sample_outputs.py Produces sample_outputs/
│   └── evaluate_retrieval.py     Retrieval strategy comparison
├── tests/test_core.py            Unit tests (no models needed)
├── tests/test_user_store.py      Unit tests for users and saved conversations
├── tests/test_routing_memory.py  Unit tests for routing and memory rebuild
├── data/documents/               Sample input documents
├── sample_data/                  Sample input questions
├── sample_outputs/               Sample outputs
├── storage/                      Generated index (git-ignored)
├── .env.example  requirements.txt  Makefile
```

## 10. Configuration reference

| Variable | Default | Meaning |
|---|---|---|
| `GOOGLE_API_KEY` / `OPENAI_API_KEY` | none | Set at least one |
| `LLM_PROVIDER` | `auto` | `auto`, `gemini` or `openai` |
| `LLM_MODEL` | provider default | `gemini-2.5-flash` / `gpt-4o-mini` if empty |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | 800 / 150 | Chunking (characters) |
| `VECTOR_K` / `BM25_K` | 10 / 10 | Candidates from each retriever |
| `VECTOR_WEIGHT` / `BM25_WEIGHT` | 0.5 / 0.5 | RRF weights |
| `MAX_CANDIDATES` | 15 | Fused candidates sent to the reranker |
| `RERANK_TOP_N` | 4 | Passages sent to the LLM |
| `RERANK_MIN_SCORE` | 0.02 | Relevance threshold (0–1) for "not found" |
| `MEMORY_TURNS` | 6 | Exchanges kept in memory |

## 11. Limitations and future work

- **Scanned PDFs** need OCR (e.g. Tesseract) before ingestion; they're currently reported and skipped.
- **Sign-in is a name only, not authentication.** Anyone who types the same name sees that user's saved chat. That's fine for a local demo; a real deployment would put SSO in front (e.g. Streamlit's `st.login`).
- **Saved chats live in one JSON file**, which suits a single machine; a multi-user server would use SQLite or a database.
- **Re-indexing is full**, which is fine for dozens of documents; incremental indexing by file hash would scale better.
- **Data privacy:** retrieved passages are sent to Gemini or OpenAI. Gemini's free tier may use prompts to improve Google products, so real confidential documents would need a paid tier or a self-hosted model.
- **Free-tier rate limits** can slow bulk runs such as sample-output generation.
- **Access control:** all users see all documents; a real deployment would filter chunks by the user's role using metadata.
- **Answer-quality evaluation** (faithfulness, answer relevance) with a framework such as RAGAS would complement the retrieval metrics.

## 12. Troubleshooting

| Symptom | Fix |
|---|---|
| "Index hasn't been built yet" | `python ingest.py` or click **Build index now** |
| "No LLM API key found" | Add `GOOGLE_API_KEY` or `OPENAI_API_KEY` to `.env`, then restart the app |
| "API key was rejected" | Check the key has no extra spaces/quotes and is active |
| "Rate limit or quota was reached" | Gemini free tier: wait a minute; for sample outputs use `--delay 5`. OpenAI: check billing/credits |
| "Model name wasn't recognised" | Set `LLM_MODEL` to a model available to your key |
| Too many "not found" answers | Lower **Minimum relevance** in the sidebar |
| Irrelevant passages in answers | Raise the threshold or lower **Passages sent to the LLM** |
| Model download errors on first run | Internet is needed once to fetch Hugging Face models; they are cached afterwards |
