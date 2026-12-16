"""Load documents from a local folder using LangChain document loaders.

Supported formats: PDF, DOCX, TXT, Markdown. Each file is loaded with the
loader suited to its type; failures on one file are recorded and do not stop
the rest of the ingestion.
"""
from __future__ import annotations

import logging
from pathlib import Path

from langchain_community.document_loaders import Docx2txtLoader, PyPDFLoader, TextLoader
from langchain_core.documents import Document

logger = logging.getLogger(__name__)

LOADERS = {
    ".pdf": lambda p: PyPDFLoader(str(p)),
    ".docx": lambda p: Docx2txtLoader(str(p)),
    ".txt": lambda p: TextLoader(str(p), encoding="utf-8"),
    ".md": lambda p: TextLoader(str(p), encoding="utf-8"),
}
SUPPORTED_EXTENSIONS = tuple(LOADERS)


def list_document_files(docs_dir: Path) -> list[Path]:
    return sorted(
        p for p in docs_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in LOADERS and not p.name.startswith(("~", "."))
    )


def load_documents(docs_dir: Path) -> tuple[list[Document], list[str]]:
    """Return (documents, errors). PDFs yield one Document per page."""
    if not docs_dir.exists():
        raise FileNotFoundError(f"Documents folder not found: {docs_dir}")

    documents: list[Document] = []
    errors: list[str] = []

    for path in list_document_files(docs_dir):
        try:
            loaded = LOADERS[path.suffix.lower()](path).load()
        except Exception as exc:  # corrupt / encrypted / unreadable file
            logger.exception("Failed to load %s", path.name)
            errors.append(f"{path.name}: {exc}")
            continue

        kept = 0
        for doc in loaded:
            if not doc.page_content or not doc.page_content.strip():
                continue  # e.g. blank or image-only PDF page
            page = doc.metadata.get("page")
            doc.metadata = {
                "source": path.name,
                "file_type": path.suffix.lower().lstrip("."),
                "title": path.stem.replace("_", " "),
                # PyPDFLoader pages are 0-based; store 1-based for humans.
                "page": int(page) + 1 if page is not None else None,
            }
            documents.append(doc)
            kept += 1

        if kept == 0:
            errors.append(f"{path.name}: no extractable text (scanned or empty?)")
        logger.info("Loaded %s (%d sections)", path.name, kept)

    return documents, errors
