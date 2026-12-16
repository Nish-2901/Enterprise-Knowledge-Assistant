"""End-to-end ingestion: load -> chunk -> embed -> store.

A manifest of file hashes is saved alongside the index so the UI can warn
when documents were added or changed after the last build.
"""
from __future__ import annotations

import hashlib
import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path

from config import Settings

logger = logging.getLogger(__name__)


@dataclass
class IngestionReport:
    files: list[str] = field(default_factory=list)
    n_sections: int = 0
    n_chunks: int = 0
    errors: list[str] = field(default_factory=list)
    seconds: float = 0.0


def _file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def current_manifest(docs_dir: Path) -> dict[str, str]:
    from .loaders import list_document_files

    return {p.name: _file_hash(p) for p in list_document_files(docs_dir)} if docs_dir.exists() else {}


def saved_manifest(settings: Settings) -> dict[str, str]:
    try:
        return json.loads(settings.manifest_path.read_text())["files"]
    except (FileNotFoundError, KeyError, json.JSONDecodeError):
        return {}


def index_is_stale(settings: Settings) -> bool:
    """True if documents or index-affecting settings changed since the last build."""
    try:
        meta = json.loads(settings.manifest_path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return True
    return (
        meta.get("files") != current_manifest(settings.docs_dir)
        or meta.get("embedding_model") != settings.embedding_model
        or meta.get("chunk_size") != settings.chunk_size
        or meta.get("chunk_overlap") != settings.chunk_overlap
    )


def run_ingestion(settings: Settings) -> IngestionReport:
    from .chunking import split_documents
    from .loaders import load_documents
    from .vector_store import build_vector_store, save_index

    problems = settings.validate()
    if problems:
        raise ValueError("Invalid configuration: " + " ".join(problems))
    t0 = time.perf_counter()
    report = IngestionReport()

    documents, errors = load_documents(settings.docs_dir)
    report.errors.extend(errors)
    if not documents:
        raise ValueError(
            f"No readable documents found in {settings.docs_dir}. "
            "Add PDF, DOCX, TXT or MD files and try again."
        )
    report.files = sorted({d.metadata["source"] for d in documents})
    report.n_sections = len(documents)

    chunks = split_documents(documents, settings.chunk_size, settings.chunk_overlap)
    report.n_chunks = len(chunks)
    logger.info("Created %d chunks from %d files", len(chunks), len(report.files))

    store = build_vector_store(chunks, settings.embedding_model)
    save_index(store, chunks, settings.index_dir, settings.chunks_path)

    settings.manifest_path.write_text(json.dumps({
        "files": current_manifest(settings.docs_dir),
        "embedding_model": settings.embedding_model,
        "chunk_size": settings.chunk_size,
        "chunk_overlap": settings.chunk_overlap,
        "n_chunks": len(chunks),
        "built_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }, indent=2))

    report.seconds = time.perf_counter() - t0
    return report
