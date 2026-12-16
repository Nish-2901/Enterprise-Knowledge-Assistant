"""Conversation memory built on LangChain's InMemoryChatMessageHistory.

Only the last N user/assistant turns are sent to the LLM (a sliding window),
which keeps prompts small and stops old, unrelated topics from confusing the
question-rewriting step. Assistant messages are stored without the source
list, so the history contains only conversational content.
"""
from __future__ import annotations

from langchain_core.chat_history import InMemoryChatMessageHistory
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage


class ConversationMemory:
    def __init__(self, max_turns: int = 6):
        self.max_turns = max_turns
        self.history = InMemoryChatMessageHistory()

    def add_turn(self, question: str, answer: str) -> None:
        self.history.add_messages([HumanMessage(content=question), AIMessage(content=answer)])

    @classmethod
    def from_messages(cls, messages: list[dict], max_turns: int = 6) -> "ConversationMemory":
        """Rebuild memory from saved UI messages ({"role", "content"} dicts)."""
        memory = cls(max_turns)
        for q, a in zip(messages, messages[1:]):
            if q.get("role") == "user" and a.get("role") == "assistant":
                memory.add_turn(q["content"], a["content"])
        return memory

    def recent(self, max_turns: int) -> list[BaseMessage]:
        """A longer slice, for questions about the conversation itself."""
        return list(self.history.messages[-2 * max_turns:])

    def window(self) -> list[BaseMessage]:
        """The most recent max_turns exchanges (2 messages per turn)."""
        return list(self.history.messages[-2 * self.max_turns:])

    def clear(self) -> None:
        self.history.clear()

    def __len__(self) -> int:
        return len(self.history.messages) // 2
