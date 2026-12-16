"""Section-aware chunking with contextual chunk headers.

Plain fixed-size chunks lose context: a chunk saying "up to 10 days may be
carried forward" doesn't say *what* is carried forward. We therefore:

1. Split with RecursiveCharacterTextSplitter, preferring section and
   paragraph boundaries.
2. Detect the section heading each chunk belongs to (carried across PDF
   page breaks).
3. Prepend a short header "[Document | Section]" to each chunk, which helps
   both the embedding model and BM25 match the chunk to the right topic.
"""
from __future__ import annotations

import re
from typing import Optional

# "4. Carry-Forward of Leave", "4.2 Encashment", "## 3. Gifts" ...
HEADING_RE = re.compile(
    r"^[ \t]*(?:#{1,6}[ \t]+(?P<md>[^\n]+?)|(?P<num>\d+(?:\.\d+)*\.?[ \t]+[A-Z][A-Za-z0-9&/,'()\- ]{2,70}))[ \t]*$",
    re.MULTILINE,
)


def find_headings(text: str) -> list[tuple[int, str]]:
    """Return (char_offset, heading_text) for every heading in text."""
    out = []
    for m in HEADING_RE.finditer(text):
        heading = (m.group("md") or m.group("num")).strip()
        out.append((m.start(), heading))
    return out


def section_for_offset(headings: list[tuple[int, str]], offset: int, fallback: Optional[str]) -> Optional[str]:
    """The last heading that starts at or before offset."""
    current = fallback
    for pos, heading in headings:
        if pos <= offset:
            current = heading
        else:
            break
    return current


def split_documents(documents, chunk_size: int = 800, chunk_overlap: int = 150):
    """Split loaded Documents into chunks with section metadata and stable IDs."""
    from langchain_core.documents import Document
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n## ", "\n# ", "\n\n", "\n", ". ", " ", ""],
        add_start_index=True,
    )

    chunks: list[Document] = []
    carry_section: dict[str, Optional[str]] = {}  # last heading seen per file
    counters: dict[str, int] = {}

    for doc in documents:
        source = doc.metadata["source"]
        headings = find_headings(doc.page_content)
        fallback = carry_section.get(source)

        for piece in splitter.split_documents([doc]):
            start = piece.metadata.pop("start_index", 0)
            # Use the heading in force at the *end* of the overlap region so a
            # chunk that starts just before a new heading is labelled correctly.
            probe = start + min(chunk_overlap, len(piece.page_content) // 2)
            section = section_for_offset(headings, probe, fallback)

            idx = counters.get(source, 0)
            counters[source] = idx + 1

            header = f"[{doc.metadata['title']}" + (f" | {section}]" if section else "]")
            chunks.append(
                Document(
                    page_content=f"{header}\n{piece.page_content.strip()}",
                    metadata={**piece.metadata, "section": section, "chunk_id": f"{source}::{idx:04d}"},
                )
            )

        if headings:
            carry_section[source] = headings[-1][1]

    return chunks
