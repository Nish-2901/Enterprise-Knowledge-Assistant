"""Remembers who is using the assistant and their past conversations.

Streamlit's ``st.session_state`` is wiped when the browser tab is refreshed.
To survive that, the app keeps the signed-in username and the open chat in
the page URL (``?user=<name>&chat=<id>``) and saves each user's profile and
conversations in a chat store.

Like a chatbot, a user has many conversations. Each one keeps its own
messages, so it can be reopened from the sidebar and continued later.

This module holds what every store shares: the data classes, name rules and
the ``ChatStore`` interface. Two stores implement it:
- ``SqliteUserStore`` (src/sqlite_store.py): the default, safe for many users.
- ``JsonUserStore`` (below): one JSON file, simplest to read, single process.
``open_chat_store`` (src/chat_store.py) picks one from the CHAT_STORE setting.

Kept free of Streamlit and LangChain imports so it can be unit-tested alone.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import threading
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional, Protocol

MAX_NAME_LENGTH = 40
TITLE_LENGTH = 48
_ALLOWED_NAME = re.compile(r"^[\w .'\-]+$", re.UNICODE)


def normalize_username(raw: Optional[str]) -> str:
    """Tidy a typed name and check it is acceptable.

    Raises ValueError with a user-friendly message when it isn't.
    """
    name = " ".join((raw or "").split())  # trim and collapse inner whitespace
    if not name:
        raise ValueError("Please enter your name.")
    if len(name) > MAX_NAME_LENGTH:
        raise ValueError(f"Please keep your name under {MAX_NAME_LENGTH} characters.")
    if not _ALLOWED_NAME.match(name):
        raise ValueError("Names can use letters, numbers, spaces, dots, hyphens and apostrophes.")
    return name


def user_key(name: str) -> str:
    """Case-insensitive identity, so 'Priya' and 'priya' are the same person."""
    return normalize_username(name).casefold()


def make_title(first_question: str) -> str:
    """A short sidebar title taken from the conversation's first question."""
    text = " ".join((first_question or "").split()) or "New chat"
    return text if len(text) <= TITLE_LENGTH else text[: TITLE_LENGTH - 1].rstrip() + "…"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _from_dict(cls, raw: dict[str, Any]):
    return cls(**{k: raw[k] for k in cls.__dataclass_fields__ if k in raw})


@dataclass
class Conversation:
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    title: str = "New chat"
    created: str = field(default_factory=_now)
    updated: str = field(default_factory=_now)
    # Each message: {"role": "user"|"assistant", "content": str, "sources": [dict, ...]}
    messages: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class UserProfile:
    display_name: str
    first_seen: str = field(default_factory=_now)
    last_seen: str = field(default_factory=_now)
    visits: int = 0
    conversations: list[Conversation] = field(default_factory=list)

    @property
    def is_returning(self) -> bool:
        return self.visits > 1

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "UserProfile":
        profile = _from_dict(cls, {k: v for k, v in raw.items() if k != "conversations"})
        profile.conversations = [_from_dict(Conversation, c) for c in raw.get("conversations", [])]
        # Older files kept a single "messages" list: turn it into a conversation.
        legacy = raw.get("messages")
        if legacy:
            first_q = next((m["content"] for m in legacy if m.get("role") == "user"), "")
            profile.conversations.append(Conversation(title=make_title(first_q), messages=legacy))
        return profile


class ChatStore(Protocol):
    """What the app needs from any chat store."""

    def get(self, name: str) -> Optional[UserProfile]: ...
    def sign_in(self, name: str) -> UserProfile: ...
    def list_conversations(self, name: str) -> list[Conversation]: ...
    def get_conversation(self, name: str, conversation_id: str) -> Optional[Conversation]: ...
    def save_conversation(self, name: str, conversation: Conversation) -> Conversation: ...
    def delete_conversation(self, name: str, conversation_id: str) -> None: ...


def prepare_for_save(conversation: Conversation, max_messages: int) -> Conversation:
    """Shared save rules: keep the newest messages, stamp the time, set a title."""
    conversation.messages = list(conversation.messages)[-max_messages:]
    conversation.updated = _now()
    if conversation.title == "New chat":
        first_q = next((m["content"] for m in conversation.messages if m.get("role") == "user"), "")
        conversation.title = make_title(first_q)
    return conversation


class JsonUserStore:
    """Tiny JSON-file store of user profiles and their conversations.

    Simple and human-readable, but every save rewrites the whole file and the
    lock only protects one process, so it suits a single local user.
    """

    def __init__(self, path: Path, max_messages: int = 60, max_conversations: int = 30):
        self.path = Path(path)
        self.max_messages = max_messages            # per conversation
        self.max_conversations = max_conversations  # per user; oldest are dropped
        self._lock = threading.Lock()  # Streamlit serves sessions from threads

    # ------------------------------------------------------------------
    def _read_all(self) -> dict[str, dict[str, Any]]:
        if not self.path.exists():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}  # a corrupt file shouldn't stop the app; it is rewritten on next save
        return data if isinstance(data, dict) else {}

    def _write_all(self, data: dict[str, dict[str, Any]]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Write to a temp file then swap it in, so a crash never leaves half a file.
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".users-", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise

    def _load(self, data: dict, name: str) -> UserProfile:
        key = user_key(name)
        return UserProfile.from_dict(data[key]) if key in data else UserProfile(display_name=name)

    def _store(self, data: dict, profile: UserProfile) -> None:
        data[user_key(profile.display_name)] = asdict(profile)
        self._write_all(data)

    # ------------------------------------------------------------------
    def all_profiles(self) -> dict[str, UserProfile]:
        """Every saved user, keyed by user key (used to migrate to SQLite)."""
        return {key: UserProfile.from_dict(raw) for key, raw in self._read_all().items()
                if isinstance(raw, dict) and raw.get("display_name")}

    def get(self, name: str) -> Optional[UserProfile]:
        raw = self._read_all().get(user_key(name))
        return UserProfile.from_dict(raw) if raw else None

    def sign_in(self, name: str) -> UserProfile:
        """Create or update a profile for this visit and return it."""
        display = normalize_username(name)
        with self._lock:
            data = self._read_all()
            profile = self._load(data, display)
            profile.display_name = display  # keep the latest spelling the user typed
            profile.visits += 1
            profile.last_seen = _now()
            self._store(data, profile)
        return profile

    def list_conversations(self, name: str) -> list[Conversation]:
        """Most recently updated first."""
        profile = self.get(name)
        if profile is None:
            return []
        return sorted(profile.conversations, key=lambda c: c.updated, reverse=True)

    def get_conversation(self, name: str, conversation_id: str) -> Optional[Conversation]:
        return next((c for c in self.list_conversations(name) if c.id == conversation_id), None)

    def save_conversation(self, name: str, conversation: Conversation) -> Conversation:
        """Insert or update a conversation (its messages are trimmed to the newest)."""
        prepare_for_save(conversation, self.max_messages)
        with self._lock:
            data = self._read_all()
            profile = self._load(data, name)
            others = [c for c in profile.conversations if c.id != conversation.id]
            kept = sorted(others + [conversation], key=lambda c: c.updated, reverse=True)
            profile.conversations = kept[: self.max_conversations]
            profile.last_seen = _now()
            self._store(data, profile)
        return conversation

    def delete_conversation(self, name: str, conversation_id: str) -> None:
        with self._lock:
            data = self._read_all()
            if user_key(name) not in data:
                return
            profile = self._load(data, name)
            profile.conversations = [c for c in profile.conversations if c.id != conversation_id]
            self._store(data, profile)
