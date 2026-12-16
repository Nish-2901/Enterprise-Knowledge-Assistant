"""Build (or rebuild) the knowledge-base index from data/documents.

Usage:
    python ingest.py
"""
from __future__ import annotations

import sys

from config import settings
from src.ingestion import run_ingestion
from src.logging_setup import setup_logging


def main() -> int:
    setup_logging(settings.log_dir, settings.log_level)
    print(f"Indexing documents in {settings.docs_dir} …")
    try:
        report = run_ingestion(settings)
    except Exception as exc:
        print(f"\nIngestion failed: {exc}", file=sys.stderr)
        return 1

    print(f"\nIndexed {len(report.files)} files -> {report.n_sections} pages/sections -> "
          f"{report.n_chunks} chunks in {report.seconds:.1f}s")
    for name in report.files:
        print(f"  • {name}")
    if report.errors:
        print("\nSkipped:")
        for err in report.errors:
            print(f"  ! {err}")
    print(f"\nIndex saved to {settings.index_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
