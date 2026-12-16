"""Tests for question routing and memory rebuilt from saved chats."""
import pytest

from src.memory import ConversationMemory
from src.routing import ROUTE_CHAT, ROUTE_DOCS, parse_route


@pytest.mark.parametrize("raw,expected", [
    ("CHAT", ROUTE_CHAT), ("chat", ROUTE_CHAT), ("**CHAT**", ROUTE_CHAT), ("CHAT.", ROUTE_CHAT),
    ("DOCS", ROUTE_DOCS), ("", ROUTE_DOCS), ("I think it's about leave", ROUTE_DOCS),
])
def test_parse_route_defaults_to_docs(raw, expected):
    assert parse_route(raw) == expected


def test_memory_rebuilt_from_saved_messages():
    saved = [
        {"role": "user", "content": "q1"}, {"role": "assistant", "content": "a1"},
        {"role": "user", "content": "q2"},  # unanswered question is skipped
        {"role": "user", "content": "q3"}, {"role": "assistant", "content": "a3"},
    ]
    memory = ConversationMemory.from_messages(saved, max_turns=1)
    assert len(memory) == 2
    assert [m.content for m in memory.window()] == ["q3", "a3"]
    assert [m.content for m in memory.recent(10)] == ["q1", "a1", "q3", "a3"]
