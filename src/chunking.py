"""Section-aware chunking with contextual chunk headers.

Plain fixed-size chunks lose context: a chunk saying "up to 10 days may be
carried forward" doesn't say *what* is carried forward. We therefore:

1. Cut each document at its section headings first, so a chunk never
   mixes two sections. (Size-only splitting once put "8. Parental Leave"
   inside a chunk labelled "7. Casual Leave", and the paternity-leave
   question retrieved it with a low relevance score.)
2. Split each section with RecursiveCharacterTextSplitter, preferring
   paragraph boundaries, only if it is longer than chunk_size.
3. Carry the last heading across PDF page breaks, so text continuing a
   section on the next page keeps its section label.
4. Prepend a short header "[Document | Section]" to each chunk, which helps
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


def split_into_sections(text: str, fallback: Optional[str]) -> list[tuple[Optional[str], str]]:
    """Cut text at each heading: [(section, text), ...] in document order.

    Text before the first heading belongs to ``fallback`` (the section carried
    over from the previous page), or to no section at the start of a file.
    """
    headings = find_headings(text)
    bounds = [0] + [pos for pos, _ in headings] + [len(text)]
    names = [fallback] + [name for _, name in headings]
    sections = []
    for name, begin, end in zip(names, bounds, bounds[1:]):
        body = text[begin:end].strip()
        if body:
            sections.append((name, body))
    return sections


def split_documents(documents, chunk_size: int = 800, chunk_overlap: int = 150):
    """Split loaded Documents into section-pure chunks with stable IDs."""
    from langchain_core.documents import Document
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n## ", "\n# ", "\n\n", "\n", ". ", " ", ""],
    )

    chunks: list[Document] = []
    carry_section: dict[str, Optional[str]] = {}  # last heading seen per file
    counters: dict[str, int] = {}

    for doc in documents:
        source = doc.metadata["source"]
        for section, body in split_into_sections(doc.page_content, carry_section.get(source)):
            carry_section[source] = section
            if body.lstrip("#").strip() == section:
                # Heading alone at the foot of a page: its text is on the next
                # page and is labelled through carry_section, so no chunk here.
                continue
            header = f"[{doc.metadata['title']}" + (f" | {section}]" if section else "]")
            for piece in splitter.split_text(body):
                idx = counters.get(source, 0)
                counters[source] = idx + 1
                chunks.append(
                    Document(
                        page_content=f"{header}\n{piece.strip()}",
                        metadata={**doc.metadata, "section": section, "chunk_id": f"{source}::{idx:04d}"},
                    )
                )

    return chunks
