"""Central configuration. Every value can be overridden with an environment
variable (or a .env file in the project root)."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

try:  # python-dotenv is optional
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass

BASE_DIR = Path(__file__).resolve().parent

_INLINE_COMMENT = re.compile(r"\s+#.*$")


def clean_env_value(value: str) -> str:
    """Trim spaces and drop an unquoted trailing "# comment".

    python-dotenv already does this when reading .env, but Docker's
    ``--env-file`` passes lines through literally, so ``KEY= value  # note``
    would otherwise arrive as " value  # note".
    """
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]  # quoted: keep everything inside, including '#'
    return _INLINE_COMMENT.sub("", value)


# The LLM SDKs read their API keys straight from the environment, so clean
# those in place too.
for _key in ("GOOGLE_API_KEY", "OPENAI_API_KEY"):
    if _key in os.environ:
        os.environ[_key] = clean_env_value(os.environ[_key])


def _env(name: str, default: str) -> str:
    value = os.getenv(name)
    return default if value is None else clean_env_value(value)


@dataclass(frozen=True)
class Settings:
    # --- Paths -------------------------------------------------------------
    docs_dir: Path = Path(_env("DOCS_DIR", str(BASE_DIR / "data" / "documents")))
    storage_dir: Path = Path(_env("STORAGE_DIR", str(BASE_DIR / "storage")))
    log_dir: Path = Path(_env("LOG_DIR", str(BASE_DIR / "logs")))
    log_level: str = _env("LOG_LEVEL", "INFO")

    # --- Chunking ----------------------------------------------------------
    chunk_size: int = int(_env("CHUNK_SIZE", "800"))
    chunk_overlap: int = int(_env("CHUNK_OVERLAP", "150"))

    # --- Models (embeddings + reranker run locally) ------------------------
    embedding_model: str = _env("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
    reranker_model: str = _env("RERANKER_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")

    # --- LLM ---------------------------------------------------------------
    # auto = Gemini if GOOGLE_API_KEY is set, else OpenAI if OPENAI_API_KEY is set.
    llm_provider: str = _env("LLM_PROVIDER", "auto")  # auto | gemini | openai
    # Empty = provider default (gemini-2.5-flash / gpt-4o-mini).
    llm_model: str = _env("LLM_MODEL", "")
    llm_temperature: float = float(_env("LLM_TEMPERATURE", "0.0"))

    # --- Retrieval ---------------------------------------------------------
    vector_k: int = int(_env("VECTOR_K", "10"))       # candidates from FAISS
    bm25_k: int = int(_env("BM25_K", "10"))           # candidates from BM25
    vector_weight: float = float(_env("VECTOR_WEIGHT", "0.5"))
    bm25_weight: float = float(_env("BM25_WEIGHT", "0.5"))
    rrf_k: int = int(_env("RRF_K", "60"))             # RRF smoothing constant
    max_candidates: int = int(_env("MAX_CANDIDATES", "15"))  # sent to reranker
    rerank_top_n: int = int(_env("RERANK_TOP_N", "4"))       # sent to the LLM
    # Cross-encoder relevance (0-1). Below this, a chunk is treated as irrelevant.
    rerank_min_score: float = float(_env("RERANK_MIN_SCORE", "0.01"))

    # --- Memory ------------------------------------------------------------
    memory_turns: int = int(_env("MEMORY_TURNS", "6"))  # user+assistant pairs kept

    # --- Saved chats -------------------------------------------------------
    # sqlite = storage/chats.db (default, safe for many users)
    # json   = storage/users.json (single file, single process)
    chat_store: str = _env("CHAT_STORE", "sqlite")

    # --- Sign-in -----------------------------------------------------------
    # name   = type any name (no verification; fine for a local demo)
    # github = "Sign in with GitHub" (OAuth); needs a GitHub OAuth App
    auth_mode: str = _env("AUTH_MODE", "name")
    github_client_id: str = _env("GITHUB_CLIENT_ID", "")
    github_client_secret: str = _env("GITHUB_CLIENT_SECRET", "")
    # The address people use to open the app. Must equal the OAuth App's
    # "Authorization callback URL".
    app_url: str = _env("APP_URL", "http://localhost:8501")

    def validate(self) -> list[str]:
        """Return a list of configuration problems (empty list = valid)."""
        problems = []
        if self.chunk_size < 100:
            problems.append("CHUNK_SIZE must be at least 100 characters.")
        if not 0 <= self.chunk_overlap < self.chunk_size:
            problems.append("CHUNK_OVERLAP must be >= 0 and smaller than CHUNK_SIZE.")
        if min(self.vector_k, self.bm25_k, self.rerank_top_n, self.max_candidates) < 1:
            problems.append("VECTOR_K, BM25_K, MAX_CANDIDATES and RERANK_TOP_N must be >= 1.")
        if self.rerank_top_n > self.max_candidates:
            problems.append("RERANK_TOP_N cannot exceed MAX_CANDIDATES.")
        if self.vector_weight < 0 or self.bm25_weight < 0 or self.vector_weight + self.bm25_weight == 0:
            problems.append("VECTOR_WEIGHT and BM25_WEIGHT must be >= 0 and not both zero.")
        if not 0.0 <= self.rerank_min_score <= 1.0:
            problems.append("RERANK_MIN_SCORE must be between 0 and 1.")
        if not 0.0 <= self.llm_temperature <= 2.0:
            problems.append("LLM_TEMPERATURE must be between 0 and 2.")
        if self.llm_provider.lower() not in {"auto", "gemini", "openai"}:
            problems.append(f"Unknown LLM_PROVIDER '{self.llm_provider}'. Use auto, gemini or openai.")
        if self.memory_turns < 0:
            problems.append("MEMORY_TURNS must be >= 0.")
        if self.auth_mode.lower() not in {"name", "github"}:
            problems.append(f"Unknown AUTH_MODE '{self.auth_mode}'. Use name or github.")
        if self.auth_mode.lower() == "github" and not (self.github_client_id and self.github_client_secret):
            problems.append("AUTH_MODE=github needs GITHUB_CLIENT_ID and GITHUB_CLIENT_SECRET in .env.")
        if self.chat_store.lower() not in {"sqlite", "json"}:
            problems.append(f"Unknown CHAT_STORE '{self.chat_store}'. Use sqlite or json.")
        return problems

    @property
    def index_dir(self) -> Path:
        return self.storage_dir / "faiss_index"

    @property
    def chunks_path(self) -> Path:
        return self.storage_dir / "chunks.jsonl"

    @property
    def manifest_path(self) -> Path:
        return self.storage_dir / "manifest.json"

    @property
    def users_path(self) -> Path:
        """Saved chats when CHAT_STORE=json (see src/user_store.py)."""
        return self.storage_dir / "users.json"

    @property
    def chats_db_path(self) -> Path:
        """Saved chats when CHAT_STORE=sqlite (see src/sqlite_store.py)."""
        return self.storage_dir / "chats.db"


settings = Settings()
