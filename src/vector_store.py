"""Embeddings + FAISS persistence.

Embeddings are normalised, and FAISS uses inner product, so vector scores are
cosine similarities (higher = more similar). Chunks are also written to a
JSONL file so the BM25 index can be rebuilt without re-parsing documents.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from langchain_community.vectorstores import FAISS
from langchain_community.vectorstores.utils import DistanceStrategy
from langchain_core.documents import Document

from .schemas import IndexNotFoundError


@lru_cache(maxsize=2)
def get_embeddings(model_name: str):
    from langchain_huggingface import HuggingFaceEmbeddings

    return HuggingFaceEmbeddings(
        model_name=model_name,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )


def build_vector_store(chunks: list[Document], embedding_model: str) -> FAISS:
    return FAISS.from_documents(
        chunks,
        get_embeddings(embedding_model),
        distance_strategy=DistanceStrategy.MAX_INNER_PRODUCT,
    )


def save_index(store: FAISS, chunks: list[Document], index_dir: Path, chunks_path: Path) -> None:
    index_dir.mkdir(parents=True, exist_ok=True)
    store.save_local(str(index_dir))
    with chunks_path.open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps({"page_content": c.page_content, "metadata": c.metadata}) + "\n")


def load_index(index_dir: Path, chunks_path: Path, embedding_model: str) -> tuple[FAISS, list[Document]]:
    if not (index_dir / "index.faiss").exists() or not chunks_path.exists():
        raise IndexNotFoundError(
            "The knowledge base index hasn't been built yet. "
            "Run `python ingest.py` or use 'Build index' in the sidebar."
        )
    store = FAISS.load_local(
        str(index_dir),
        get_embeddings(embedding_model),
        allow_dangerous_deserialization=True,  # we created this file ourselves
        distance_strategy=DistanceStrategy.MAX_INNER_PRODUCT,
    )
    with chunks_path.open(encoding="utf-8") as f:
        chunks = [Document(**json.loads(line)) for line in f if line.strip()]
    return store, chunks
