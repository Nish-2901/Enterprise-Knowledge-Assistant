# Enterprise Knowledge Assistant: Advanced RAG over Company Documents

**Live demo:** https://lumora-assistant.streamlit.app (sign in with any name; the app may take a minute to wake up if nobody has used it recently)

A production-oriented Retrieval-Augmented Generation (RAG) application. Employees of **Lumora Technologies** (a fictional company) ask questions in a chat interface, and the assistant answers only from the company's own documents, with citations. When the answer isn't in the documents, it says so.

Beyond a basic "chat with PDF", it adds **hybrid search** (FAISS + BM25), **cross-encoder reranking**, **memory-aware query rewriting**, **section-aware chunking**, **citation verification**, **three-layer hallucination handling**, and a **retrieval evaluation** that measures whether each of these steps actually helps.

**Runs locally, with no paid service required:** the documents, vector index, embeddings, keyword index and reranker all stay on your machine. Only answer generation calls an LLM API: **Google Gemini** (free tier) or **OpenAI**, chosen automatically from whichever API key you provide.

## Quick start for evaluators

**Three ways to run it, fastest first.** Each needs an LLM API key, except the live demo. A free Gemini key from https://aistudio.google.com/apikey works.

| Option | You need | Steps |
|---|---|---|
| **1. Live demo** | A browser | Open https://lumora-assistant.streamlit.app and sign in with any name |
| **2. Docker** | Docker Desktop | `copy .env.example .env` (Windows) or `cp .env.example .env`, add your key to `.env`, then `docker compose up --build` and open http://localhost:8501 |
| **3. Python** | Python 3.10+ | `python -m venv .venv`, activate it, `pip install -r requirements.txt`, create `.env` as above, then `streamlit run app.py` |

The search index is built automatically on first start (about a minute); no separate step is needed.

**Questions to try** (open *Advanced settings → Show retrieval details* to see the search, reranking and passages behind each answer):

| Ask | Expected | Shows |
|---|---|---|
| How much annual leave do I get? → then *What about carry-forward?* | 24 days → up to 10 days, used by 31 March | Retrieval, citations, follow-up memory |
| What does policy FIN-POL-007 say about hotel limits? | INR 8,000 per night in tier-1 cities | Keyword (BM25) side of hybrid search |
| How much time off do new dads get? | 10 working days of paternity leave | Semantic side of hybrid search |
| What is the leave policy for annual leave? What about carry-forward? And what happens to those days if I resign? | A numbered answer for each part, each cited | Question decomposition |
| Do employees get a Diwali bonus? | "I couldn't find this information…" | Hallucination handling |
| What did I ask you before? | A summary of your questions | Questions about the conversation |

**Where to find the evidence:** requirement-by-requirement mapping in [section 5](#5-functional-requirements-checklist), architecture in [section 6](#6-architecture), design decisions in [section 7](#7-approach-and-design-decisions), sample outputs and the retrieval evaluation in [`sample_outputs/`](sample_outputs/), and the unit tests with `pytest -q` (84 tests; no API key or model download needed).

## Contents

- [1. Problem statement](#1-problem-statement)
- [2. Solution overview](#2-solution-overview)
- [3. Technology stack](#3-technology-stack)
- [4. Capstone constraints checklist](#4-capstone-constraints-checklist)
- [5. Functional requirements checklist](#5-functional-requirements-checklist)
- [6. Architecture](#6-architecture)
- [7. Approach and design decisions](#7-approach-and-design-decisions)
- [8. Production-readiness features](#8-production-readiness-features)
- [9. Setup](#9-setup)
- [10. How to run](#10-how-to-run)
- [11. Sample input and output](#11-sample-input-and-output)
- [12. Project structure](#12-project-structure)
- [13. Configuration and environment variables](#13-configuration-and-environment-variables)
- [14. Limitations and future work](#14-limitations-and-future-work)
- [15. Troubleshooting](#15-troubleshooting)

---

## 1. Problem statement

Employees spend a lot of time hunting through HR handbooks, leave rules, travel limits and IT policies spread across PDFs, Word files and wikis, or asking HR the same questions again and again. A plain chatbot doesn't help: a general LLM doesn't know the company's own rules and will confidently invent them.

The goal (Project 2 of the GenAI Development Program final evaluation) is an **Employee Knowledge Assistant** for a fictional company that:

- answers questions **only** from the company's private documents, stored locally;
- goes beyond basic "chat with PDF" with **hybrid search, reranking and conversation memory**;
- **cites its sources** and clearly says when the information **isn't in the documents**;
- is usable through a **Streamlit** chat interface.

## 2. Solution overview

Documents in `data/documents/` are loaded, split into section-aware chunks, embedded locally and stored in FAISS, with a BM25 keyword index alongside. For each question the app:

1. **Splits** a message containing several questions into standalone sub-questions, so every part is searched and answered ("What's the leave policy? What about carry-forward? And if I resign?").
2. **Routes** it: a question about the documents, or about the conversation itself ("what did I ask before?").
3. **Rewrites** follow-ups into standalone questions using the chat history ("what about carry-forward?" → "What is the carry-forward rule for annual leave?").
4. **Searches** with vector and BM25 search, merged by Reciprocal Rank Fusion.
5. **Reranks** the candidates with a cross-encoder and drops irrelevant ones.
6. **Answers** with the LLM using only the remaining passages, with inline `[n]` citations, or a fixed "not found" sentence.

The Streamlit UI adds name-based sign-in, a ChatGPT-style list of saved conversations, a sources panel and retrieval details.

**Results on the sample data** (`sample_outputs/`): all 16 sample questions answered correctly, including 2 correctly refused as not in the documents; hybrid search + reranking reaches **Hit@4 = 1.00 and MRR = 1.00** on an 18-question labelled set, against MRR 0.82 for BM25 alone and 0.89 for hybrid search without reranking.

## 3. Technology stack

| Layer | Technology |
|---|---|
| Language | Python 3.10+ (developed on 3.14) |
| RAG framework | LangChain (`langchain-core`, `langchain-community`, `langchain-text-splitters`, `langchain-huggingface`) |
| Document loaders | `PyPDFLoader` (pypdf), `Docx2txtLoader` (docx2txt), text/Markdown loaders |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2`, run locally on CPU |
| Vector store | FAISS (`faiss-cpu`), saved to `storage/faiss_index/` |
| Keyword search | BM25 (`rank-bm25` via LangChain `BM25Retriever`) |
| Fusion | Weighted Reciprocal Rank Fusion (own implementation, `src/fusion.py`) |
| Reranker | `cross-encoder/ms-marco-MiniLM-L-6-v2`, run locally |
| LLM | Google Gemini (`gemini-2.5-flash`, free tier) or OpenAI (`gpt-4o-mini`), chosen by API key |
| Memory | LangChain `InMemoryChatMessageHistory` (sliding window) for the LLM |
| Saved chats | SQLite (Python's built-in `sqlite3`, file `storage/chats.db`); a JSON-file store is kept as an alternative |
| UI | Streamlit |
| Config | `python-dotenv` + `.env` file, validated in `config.py` |
| Packaging (optional) | Docker + Docker Compose (CPU-only PyTorch, models baked into the image) |
| Testing | pytest (84 tests) |
| Sample-data tooling | reportlab, python-docx (to generate the sample documents) |

---

## 4. Capstone constraints checklist

| Constraint | How it is met |
|---|---|
| Implemented primarily in Python | 100% Python: LangChain pipeline, Streamlit UI, scripts, tests |
| Runs locally | Streamlit app, FAISS index on disk, local embedding and reranker models; only the LLM call goes to an API |
| Uses GenAI frameworks from the program | LangChain loaders, text splitters, `HuggingFaceEmbeddings`, `FAISS`, `BM25Retriever`, `ChatPromptTemplate`, LCEL chains, `InMemoryChatMessageHistory` |
| No paid services required | Works fully on Gemini's free tier; OpenAI is supported for learners who have access |
| OpenAI/Gemini allowed, no complex infrastructure | One API key in `.env`; no external servers or databases: `pip install`, then run. Docker is optional, for one-command setup |
| Clean, modular code | One responsibility per module in `src/`, typed dataclasses, config in one place, 84 unit tests |
| README with architecture, setup, approach, run steps | This file |
| Source code + sample input + sample output | `src/`, `data/documents/` (8 documents, 4 formats), `sample_data/sample_questions.json`, `sample_outputs/` |

## 5. Functional requirements checklist

| Requirement | Implementation | Where |
|---|---|---|
| 1. Document ingestion | Loads a local folder; **4 formats** (PDF, DOCX, MD, TXT); section-aware chunking; local embeddings; FAISS persisted to disk | `src/loaders.py`, `src/chunking.py`, `src/vector_store.py`, `src/ingestion.py` |
| 2. Basic retrieval | FAISS cosine-similarity search | `src/retrieval.py` |
| 3. Hybrid search | BM25 + vector search fused with weighted Reciprocal Rank Fusion | `src/retrieval.py`, `src/fusion.py` |
| 4. Reranking | Cross-encoder rescoring of fused candidates → top N to the LLM | `src/reranker.py` |
| 5. Conversational memory | Windowed LangChain chat history + condense-question chain before retrieval; saved per user and per conversation; router answers questions about the chat from history | `src/memory.py`, `src/prompts.py`, `src/routing.py`, `src/sqlite_store.py` |
| 6. Source citations | Inline `[n]` citations, parsed and verified; sources listed with page and section | `src/citations.py` |
| 7. Streamlit UI | Name sign-in remembered across refreshes and visits, starter cards, chat, saved history, clear conversation, sources panel, error messages, retrieval details, index rebuild | `app.py`, `src/sqlite_store.py`, `src/ui_components.py` |
| 8. Hallucination handling | Relevance threshold, grounding prompt with fixed refusal, refusal detection | `src/rag_pipeline.py`, `src/prompts.py` |

---

## 6. Architecture

![Architecture: ingestion builds FAISS and BM25 indexes; each question is split if it has several parts, routed to the documents or the chat history, rewritten, searched with hybrid search, reranked, answered by the LLM with citations, or answered with a 'not found' message](docs/architecture.png)

*Diagram source: [`docs/architecture.mmd`](docs/architecture.mmd) (Mermaid).*

### Request walkthrough

Take the follow-up **"What about carry-forward?"** asked after a question about annual leave:

0. **Route.** A short prompt decides whether the message needs the documents (DOCS) or is about the chat itself (CHAT, e.g. "what did I ask before?"). CHAT messages are answered from the last 20 exchanges and skip the steps below.
1. **Condense.** The LLM rewrites it, using the last 6 exchanges, into *"What is the carry-forward rule for annual leave?"*
2. **Hybrid retrieval.** FAISS returns the 10 most semantically similar chunks; BM25 returns the 10 best keyword matches ("carry", "forward", "annual", "leave").
3. **Fusion.** RRF merges both lists by rank. Chunks found by both methods rise to the top. The best 15 go on.
4. **Rerank.** A cross-encoder reads question and chunk together and scores relevance from 0 to 1. The top 4 above the threshold (0.01) become context.
5. **Generate.** The LLM gets the numbered passages and must cite them inline (e.g. "up to 10 days [1]") or reply with a fixed "not found" sentence.
6. **Cite.** `[n]` markers are parsed. Out-of-range numbers are removed, and only the documents actually cited appear under *Sources*, with page and section.

**Several questions in one message.** If a message looks like it holds several questions (two or more `?`, or "…, and what…"), a short prompt splits it into standalone sub-questions. Each one goes through steps 2–4 below separately, the passages are merged so every part keeps its best evidence, and one answer covers all parts as a numbered list.

---

## 7. Approach and design decisions

**Section-aware chunking with contextual headers.** A chunk saying "up to 10 days may be carried forward" is meaningless without knowing it's about annual leave. Each document is first cut at its section headings, so **a chunk never mixes two sections**; only sections longer than 800 characters are split further (150 overlap). Text that continues a section on the next PDF page keeps that section's label. Every chunk is prefixed with `[Leave Policy | 4. Carry-Forward of Annual Leave]`, which helps both embeddings and BM25 match the right topic.

An earlier version split by size alone and only *labelled* each chunk with the section it started in. The short "8. Parental Leave" section ended up inside a chunk labelled "7. Casual Leave", so "How much time off do new dads get?" retrieved it with a low relevance score, ranked second behind Bereavement Leave. Splitting at headings fixed this: the paternity chunk is now correctly labelled and ranks first (relevance for "How much time off do new dads receive?" went from 0.07 to 0.26). A heading that falls alone at the foot of a PDF page produces no chunk of its own; its text on the next page carries the label. The index grew from 33 to 81 smaller, single-topic chunks.

**Why hybrid search.** Embeddings capture meaning: "time off for new dads" finds *paternity leave*. They're weak on exact tokens such as policy codes (`FIN-POL-007`), product names (`GlobalProtect`) and acronyms (`PF`, `LOP`). BM25 is the reverse. The custom BM25 tokenizer keeps hyphenated codes whole *and* indexes their parts, so both `hr-pol-003` and `carry-forward` match.

**Why Reciprocal Rank Fusion.** Cosine scores (0–1) and BM25 scores (unbounded) can't be added meaningfully. RRF uses only rank: `score = Σ wᵢ / (60 + rankᵢ)`. It needs no score normalisation and is robust to outliers. Weights are configurable.

**Why a cross-encoder reranker.** The first-stage retrievers score query and chunk *independently* (fast, approximate). A cross-encoder processes them *together* (slow, accurate), so it runs only on the ~15 candidates. Its 0–1 score also gives a principled way to decide that *nothing* retrieved is relevant.

**Why rewrite questions instead of only passing history to the LLM.** Memory in the answer prompt can't fix retrieval: searching for "what about carry-forward?" can't know which policy is meant. Rewriting first fixes the search. The condense prompt also tells the model *not* to drag an old topic into a new question (tested in the sample conversations). A 6-turn window keeps prompts small for local models.

**Three-layer hallucination handling.**
1. *Before the LLM:* if no chunk passes the reranker threshold, the LLM is never called. This is the cheapest and most reliable guard.
2. *In the prompt:* the model must use only the numbered passages, cite every claim, never invent figures, treat passage text as data rather than instructions (basic prompt-injection defence), and reply with one exact sentence when the answer is missing.
3. *After the LLM:* that sentence is detected so no misleading sources are shown, and citation numbers pointing to non-existent passages are stripped.

**Why a hosted LLM, but local everything else.** Gemini and OpenAI models follow the citation and refusal rules far more reliably than small models that fit on a laptop, which matters for grounded answers. Everything else runs locally, so documents are never uploaded in bulk: per question, only the ~4 retrieved passages (a few KB) and the recent conversation are sent to the API. `LLM_PROVIDER=auto` picks Gemini when `GOOGLE_API_KEY` is set and OpenAI otherwise, so switching providers needs no code change. Temperature is 0 for consistent, factual answers.

**Routing questions about the conversation.** A question like "what did I ask before?" isn't in any document, so sending it through retrieval always produced "not found". A short router prompt first labels each message DOCS or CHAT. CHAT messages (questions about the chat, greetings, thanks) are answered from the conversation history only and are labelled *Answered from our conversation* in the UI; the prompt forbids adding policy facts that weren't already discussed. Anything ambiguous, and any factual question about the company, defaults to DOCS so it still goes through the grounded, cited pipeline.

**Choosing the relevance threshold (0.01).** Reranker scores alone don't separate answerable from unanswerable questions cleanly: before the chunking fix, the correct paternity-leave passage for "time off for new dads" scored 0.0197, while the irrelevant top passage for "Who is the CEO?" scored 0.12. So the threshold is set low (0.01) as a cheap first filter that skips the LLM only when nothing is even slightly related, and the grounding prompt (layer 2) makes the final call. With 0.02 the paternity question was wrongly refused; with 0.01 all sample questions are handled correctly.

**Saving chats in SQLite.** Chats first lived in one JSON file. That's easy to read, but every save rewrites the whole file, and its lock only works inside one process, so two app processes could overwrite each other's saves. They now live in SQLite (`src/sqlite_store.py`), which ships with Python and stores everything in one file, so the app still needs no server or installation. There are three tables: `users`, `conversations` (the conversation ID is the primary key) and `messages`, with foreign keys so deleting a conversation deletes its messages. SQLite locks the database file itself, so separate sessions and even separate processes can save at the same time; WAL mode lets them keep reading while one writes. Each save runs in one transaction, so a chat is never half-saved. Each call opens its own connection, because Streamlit serves sessions from different threads. Every query filters by user, so one user can't open or overwrite another's conversation by guessing its ID. Both stores implement the same `ChatStore` interface, so `app.py` doesn't depend on which one is used. On the first start with SQLite, chats from the old JSON file are imported once (IDs, titles and timestamps kept) and the JSON file is left as a backup.

**Answering several questions in one message.** Users often type "What's the leave policy? What about carry-forward? And what if I resign?" as one message. A single search for that text finds passages for whichever part dominates (here only "3. Annual Leave"), so the other parts went unanswered. Now a cheap text check (two or more `?`, or "…, and what/how…") flags messages that might hold several questions; only those get one extra LLM call that splits them into standalone sub-questions, resolving references like "those days" from the conversation and from earlier parts of the same message. Each sub-question gets its own hybrid search and reranking; the passages are interleaved (each part's best passage first, duplicates removed, at most 8) and one grounded answer covers every part as a numbered list, saying for each part whether the documents cover it. Sub-questions about the chat itself ("what did I ask before?") are answered from the history only and are *not* told the message's other questions: in testing, telling them led the model to answer a policy question from memory with an invented figure. The "not found" check now only fires when the refusal is the whole answer, so a reply that answers one part and refuses another is kept.

**Keeping API usage low.** Each question costs one short routing call plus one answer call; follow-ups add one call to rewrite the question, and a multi-part message one call to split it (instead of routing and rewriting). If no passage passes the relevance threshold, the answer step is skipped entirely. On Gemini's free tier, 429 rate-limit errors are retried automatically and otherwise shown as a clear message.

## 8. Production-readiness features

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
| Testing | 84 unit tests that run without downloading any model, including concurrent writes to the chat database |

---

## 9. Setup

**Requirements:** Python 3.10 or newer (tested on 3.14), about 4 GB free RAM, internet access (for the LLM API, plus a one-time ~110 MB download of the embedding and reranker models), and one API key:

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

## 10. How to run

```bash
streamlit run app.py                 # open http://localhost:8501 (builds the index on first start;
                                     # ~110 MB of models download the first time)
python ingest.py                     # optional: rebuild the index from the command line
```

Other commands (a `Makefile` wraps these for Linux/macOS users):

```bash
pytest -q                                    # unit tests
python scripts/evaluate_retrieval.py         # compare retrieval strategies
python scripts/generate_sample_outputs.py    # regenerate sample_outputs/ (add --delay 5 on Gemini free tier)
python scripts/generate_sample_docs.py       # regenerate the sample documents
```

### Run with Docker (optional)

Docker runs the whole app without installing Python or any packages. You only need [Docker Desktop](https://www.docker.com/products/docker-desktop/) and an API key.

```bash
cp .env.example .env            # Windows: copy .env.example .env, then add your API key
docker compose up --build       # first build takes a few minutes; then open http://localhost:8501
```

- **What's in the image:** Python 3.12, the app, the sample documents, CPU-only PyTorch and the two local models (downloaded at build time, so the container starts without contacting Hugging Face).
- **What stays outside it:** your API key, read from `.env` when the container starts and never copied into the image (`.dockerignore` excludes it), and your data. The search index and `chats.db` live in the `assistant-storage` volume, so they survive `docker compose down` and rebuilds; logs go to `./logs`.
- **First start:** the volume is empty, so the container builds the search index (about 15 seconds) before the app opens.
- **Useful commands:** `docker compose logs -f` to watch logs, `docker compose down` to stop, `docker compose down -v` to also delete the saved chats and index.
- The container runs as a non-root user and has a health check on Streamlit's `/_stcore/health` endpoint.

**Using your own documents:** put PDF, DOCX, TXT or MD files in `data/documents/` and click **Rebuild index** in the sidebar (or rerun `python ingest.py`).

### Letting other people on your network use it

Several people can use one running app at the same time: each browser tab gets its own session, and their chats are saved safely in the shared SQLite database. To let colleagues on the same network connect, start it with:

```bash
streamlit run app.py --server.address 0.0.0.0
```

and share `http://<your-computer's-IP>:8501` (Windows may ask to allow Python through the firewall). With the default name sign-in anyone can pick any name, so do this only on a trusted network, or turn on **Sign in with GitHub** (below).

### Sign in with GitHub (optional)

By default anyone can type any name. For verified sign-in, switch to GitHub: anyone with a GitHub account can then sign in, and nobody can use someone else's name.

**1. Create a GitHub OAuth App** (free, about 2 minutes)
1. On GitHub, open **Settings → Developer settings → OAuth Apps → New OAuth App** (direct link: https://github.com/settings/applications/new).
2. Fill in:
   - **Application name:** `Lumora Knowledge Assistant`
   - **Homepage URL:** `http://localhost:8501`
   - **Authorization callback URL:** `http://localhost:8501` (must equal `APP_URL` below, exactly)
3. Click **Register application**, copy the **Client ID**, then click **Generate a new client secret** and copy it (it is shown only once).

**2. Add it to `.env`**
```
AUTH_MODE=github
GITHUB_CLIENT_ID=your-client-id
GITHUB_CLIENT_SECRET=your-client-secret
APP_URL=http://localhost:8501
```

**3. Restart the app** and click **Sign in with GitHub**. GitHub asks once to authorize the app; you return signed in with your GitHub username.

**Letting other people sign in:** `localhost` only works on your own computer. To let others in, the app must be reachable at an address they can open: your network IP (see above), a tunnel such as `cloudflared tunnel --url http://localhost:8501`, or a hosted copy. Then set **both** the OAuth App's callback URL and `APP_URL` to that address (e.g. `https://your-name.trycloudflare.com`) and restart. Any GitHub user can then sign in; GitHub OAuth Apps don't restrict who may log in.

**How it works** (`src/github_auth.py`): the app sends you to GitHub with a random one-time `state`; GitHub returns a one-time code; the server checks the state (blocking forged logins), swaps the code for a token using the client secret (never sent to the browser), reads your public profile once with the `read:user` scope (no repository access) and discards the token. The app then gives you its own random session token, kept in the URL so a refresh keeps you signed in and valid for 8 hours. In GitHub mode the `?user=<name>` shortcut is ignored, so the address bar can't be used to impersonate someone. Restarting the app signs everyone out.

### Deploy to Streamlit Community Cloud (optional, free)

Gives evaluators a link such as `https://lumora-assistant.streamlit.app`, with nothing to install.

1. Go to https://share.streamlit.io and **Continue with GitHub**. Allow access to your repositories (including private ones if this repo is private).
2. Click **Create app → Deploy a public app from GitHub** and fill in:
   - **Repository:** `<your-github-user>/Enterprise-Knowledge-Assistant`, **Branch:** `main`
   - **Main file path:** `streamlit_cloud/streamlit_app.py` (this makes Streamlit install `streamlit_cloud/requirements.txt`, which uses the small CPU-only PyTorch)
   - **App URL:** choose a name, e.g. `lumora-assistant`
3. Open **Advanced settings**: set **Python version** to **3.12**, and paste your key into **Secrets** (TOML format):
   ```toml
   OPENAI_API_KEY = "sk-..."
   # or: GOOGLE_API_KEY = "..."
   ```
4. Click **Deploy**. Installing takes a few minutes. On the first visit the app builds its search index automatically (about a minute, shown on screen); after that it answers immediately.
5. Share the link. If the repository is private, check the app's **Settings → Sharing** and make the app public or invite the evaluator's email.

Tested in a clean Linux/Python 3.12 container set up like Streamlit Cloud: install with `uv` in about 35 seconds, no `.env` (key from secrets only), index built on first visit, full answers with citations, about 1.1 GB of memory. Chats are stored inside the app and are cleared when Streamlit restarts or wakes the app after it sleeps from inactivity. For GitHub sign-in on the cloud app, add `AUTH_MODE`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET` and `APP_URL = "https://<your-app>.streamlit.app"` to Secrets and use that address as the OAuth App's callback URL. The API-key safeguards below apply to any public link.

### Deploy to Hugging Face Spaces (optional, needs Hugging Face PRO)

Gives evaluators a link to open in the browser, with nothing to install. The Space builds the same Dockerfile. **Hugging Face only hosts Docker Spaces on paid PRO accounts**: on a free account step 3 stops with "402 Payment Required" and nothing is created. This is therefore an optional extra, not part of the free setup.

1. Create a free account at https://huggingface.co, then a **write** token at https://huggingface.co/settings/tokens.
2. Sign in once from the project folder: `.venv\Scripts\hf auth login` (paste the token when asked).
3. Publish (creates the Space if needed and uploads your last commit; never `.env`):
   ```bash
   python deploy/huggingface/deploy_space.py --space <hf-username>/lumora-assistant
   ```
   Add `--dry-run` first to list exactly what would be uploaded.
4. On the Space page, open **Settings → Variables and secrets → New secret** and add `OPENAI_API_KEY` (or `GOOGLE_API_KEY`). Secrets are encrypted and never visible to visitors. The Space restarts and builds (5–10 minutes the first time).
5. Open `https://<hf-username>-lumora-assistant.hf.space` and share that link.

To update the Space later, commit your changes and run step 3 again. Saved chats live inside the container and are cleared whenever the Space restarts or sleeps; free Spaces sleep after about 48 hours without visitors and wake on the next visit. Optional GitHub sign-in on the Space: add the secrets `AUTH_MODE=github`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET` and `APP_URL=https://<hf-username>-lumora-assistant.hf.space`, and set the OAuth App's callback URL to the same address.

**Your API key and cost on a public link.** Visitors never see the key (it stays on the server), but every question they ask is paid from it: 2–4 LLM calls of a few thousand tokens each. With `gpt-4o-mini` that is roughly a tenth of a US cent per question at the time of writing (check current prices), so normal evaluation use costs very little, but nothing stops someone scripting thousands of requests. Safeguards, best first:
- Use a **Gemini free-tier key** for the Space: if it is abused you hit Google's rate limit, not a bill (demo data only: free-tier prompts may be used by Google).
- Or use a **separate OpenAI project key** just for the Space with a **monthly budget** set in the OpenAI dashboard, and **delete the key** after the evaluation.
- Turn on **GitHub sign-in** so only signed-in GitHub users can ask questions, and you can see who used it in the Space logs.
- **Pause** the Space (Settings → Pause) when no evaluation is happening.

### Using the interface

- **Sign in with your name.** The app greets you by name and remembers you. The name and the open chat are kept in the page URL (`?user=<name>&chat=<id>`) and everything is saved in a SQLite database, `storage/chats.db`, so a browser refresh or a later visit brings you back. **Switch user** in the sidebar signs out.
- **Chat like a chatbot.** **New chat** starts a fresh conversation; **Recent chats** lists your past conversations (titled by their first question, newest first, up to 30 kept). Click one to reopen it and keep going: its memory is rebuilt, so follow-ups like "what about carry-forward?" still work. Each saved conversation has a unique **conversation ID**, shown under the title, kept in the URL (`&chat=<id>`) and written to `logs/app.log` when it is started, saved or reopened.
- **Ask about the conversation itself.** "What did I ask before?", "Summarise our chat", greetings and thanks are answered from the chat history (marked *Answered from our conversation*) instead of searching the documents. A small router prompt decides this, and defaults to document search when unsure.
- Ask questions in the chat box, or click one of the four starter cards.
- **Sources** under each answer lists the cited documents with page, section and a snippet.
- **Show retrieval details** (sidebar → Advanced settings) displays the rewritten query, the passages given to the LLM, and every hybrid candidate with its vector rank, BM25 rank, RRF score and rerank score.
- **Passages sent to the LLM** and **Minimum relevance** (sidebar → Advanced settings) tune retrieval live.
- **Clear conversation** deletes the open conversation and starts a new one.

---

## 11. Sample input and output

**Sample input**
- `data/documents/`: 8 company documents in 4 formats: Leave Policy, Employee Handbook, Benefits Guide (PDF); IT Security, Travel & Expense, Remote Work (DOCX); Code of Conduct (MD); Company FAQ (TXT).
- `sample_data/sample_questions.json`: 16 questions in 9 conversations. Each one targets a capability: memory follow-ups, a question about the conversation itself, several questions in one message, an exact policy code, a paraphrase, a multi-source answer, a topic switch, unanswerable questions, and a partially answerable question.

**Sample output** (`sample_outputs/`, produced by `python scripts/generate_sample_outputs.py`)
- `ingestion_report.md`: files, chunks, timing
- `qa_transcript.md`: every conversation with rewritten queries, answers and sources
- `qa_results.json`: the same plus per-passage retrieval details and timings
- `retrieval_evaluation.md`: Hit@4 and MRR for vector-only vs BM25-only vs hybrid vs hybrid + rerank
- `screenshots/`: the sign-in screen, the home screen, a conversation showing memory and a question about the chat itself, and an answer with its sources next to a "not found" reply

## 12. Project structure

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
│   ├── decompose.py              Splitting multi-part messages, merging their passages
│   ├── user_store.py             Chat data classes, ChatStore interface, JSON store
│   ├── sqlite_store.py           SQLite chat store (default)
│   ├── github_auth.py            Sign in with GitHub (OAuth flow, login states, sessions)
│   ├── chat_store.py             Picks the store from CHAT_STORE; imports old JSON chats once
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
├── tests/test_user_store.py      Unit tests for both chat stores, migration, concurrency
├── tests/test_routing_memory.py  Unit tests for routing and memory rebuild
├── tests/test_decompose.py       Unit tests for question decomposition
├── tests/test_github_auth.py     Unit tests for GitHub sign-in (fake GitHub, no network)
├── data/documents/               Sample input documents
├── sample_data/                  Sample input questions
├── sample_outputs/               Sample outputs
├── storage/                      Generated index (git-ignored)
├── .env.example  requirements.txt  Makefile
├── Dockerfile  docker-compose.yml  .dockerignore
├── docker/entrypoint.sh          Builds the index on first start, then runs Streamlit
├── streamlit_cloud/              Streamlit Community Cloud entry point + CPU-only requirements
├── deploy/huggingface/           Space page + deploy_space.py (publish to Hugging Face Spaces)
├── docs/                         Architecture diagram (PNG + Mermaid source)
└── .devcontainer/                GitHub Codespaces setup (added by Streamlit Cloud)
```

## 13. Configuration and environment variables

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
| `RERANK_MIN_SCORE` | 0.01 | Relevance threshold (0–1) for "not found" |
| `MEMORY_TURNS` | 6 | Exchanges kept in memory |
| `AUTH_MODE` | `name` | `name` (type any name) or `github` (Sign in with GitHub) |
| `GITHUB_CLIENT_ID` / `GITHUB_CLIENT_SECRET` | none | From your GitHub OAuth App; needed when `AUTH_MODE=github` |
| `APP_URL` | `http://localhost:8501` | Address people open; must equal the OAuth App's callback URL |
| `CHAT_STORE` | `sqlite` | Where chats are saved: `sqlite` (`storage/chats.db`) or `json` (`storage/users.json`) |

## 14. Limitations and future work

- **Scanned PDFs** need OCR (e.g. Tesseract) before ingestion; they're currently reported and skipped.
- **Sign-in:** the default name sign-in is not authentication (anyone typing the same name sees that user's chats). **Sign in with GitHub** (`AUTH_MODE=github`) verifies identity; its sessions live in server memory, so restarting the app signs everyone out, and the session token sits in the URL, so don't share a signed-in link. A company deployment would use its own identity provider (e.g. Microsoft Entra ID via `st.login`) and serve the app over HTTPS.
- **One machine, one database file.** SQLite handles many simultaneous users of one app server well, but a deployment with several servers would move the chats to a client-server database such as PostgreSQL (the `ChatStore` interface keeps that change to one new class).
- **Re-indexing is full**, which is fine for dozens of documents; incremental indexing by file hash would scale better.
- **Data privacy:** retrieved passages are sent to Gemini or OpenAI. Gemini's free tier may use prompts to improve Google products, so real confidential documents would need a paid tier or a self-hosted model.
- **Free-tier rate limits** can slow bulk runs such as sample-output generation.
- **Access control:** all users see all documents; a real deployment would filter chunks by the user's role using metadata.
- **Answer-quality evaluation** (faithfulness, answer relevance) with a framework such as RAGAS would complement the retrieval metrics.

## 15. Troubleshooting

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
