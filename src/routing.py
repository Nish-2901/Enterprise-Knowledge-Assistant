"""Question routing: company documents vs. the conversation itself.

The router LLM replies "DOCS" or "CHAT". Anything unexpected falls back to
DOCS, because a wrongly routed policy question would otherwise be answered
without the grounded, cited pipeline.
"""
from __future__ import annotations

ROUTE_DOCS = "docs"
ROUTE_CHAT = "chat"


def parse_route(raw: str) -> str:
    words = (raw or "").strip().strip("\"'.*`").split()
    first = words[0].strip("\"'.*`:").upper() if words else ""
    return ROUTE_CHAT if first == "CHAT" else ROUTE_DOCS
