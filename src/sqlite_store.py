"""SQLite chat store: users, conversations and messages in three tables.

Why SQLite instead of one JSON file:
- Concurrent use: SQLite locks the database file itself, so several browser
  sessions, or even several app processes, can save at the same time without
  overwriting each other. (The JSON store's lock only covers one process.)
- Small writes: saving a chat touches that chat's rows, not every user's data.
- Queries: listing one user's chats is an indexed lookup, not a full read.
- Still no infrastructure: SQLite ships with Python and the whole database is
  one file (storage/chats.db), so the app keeps running fully locally.

Each method opens its own short-lived connection, because Streamlit serves
sessions from different threads and a sqlite3 connection must not be shared
between threads.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any, Iterator, Optional

from .user_store import (
    Conversation,
    UserProfile,
    _now,
    normalize_username,
    prepare_for_save,
    user_key,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_key     TEXT PRIMARY KEY,          -- case-folded name: 'priya'
    display_name TEXT NOT NULL,             -- as last typed: 'Priya'
    first_seen   TEXT NOT NULL,
    last_seen    TEXT NOT NULL,
    visits       INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS conversations (
    id       TEXT PRIMARY KEY,              -- the conversation ID shown in the UI
    user_key TEXT NOT NULL REFERENCES users(user_key) ON DELETE CASCADE,
    title    TEXT NOT NULL,
    created  TEXT NOT NULL,
    updated  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_conversations_user
    ON conversations(user_key, updated DESC);

CREATE TABLE IF NOT EXISTS messages (
    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    position        INTEGER NOT NULL,       -- order within the conversation
    role            TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content         TEXT NOT NULL,
    route           TEXT,                   -- 'docs' or 'chat' (assistant only)
    sources_json    TEXT NOT NULL DEFAULT '[]',
    PRIMARY KEY (conversation_id, position)
);
"""


class SqliteUserStore:
    """Chat store backed by one SQLite database file."""

    def __init__(self, path: Path, max_messages: int = 60, max_conversations: int = 30):
        self.path = Path(path)
        self.max_messages = max_messages            # per conversation
        self.max_conversations = max_conversations  # per user; oldest are dropped
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as conn:
            # WAL lets readers keep reading while one session writes.
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript(SCHEMA)

    # ------------------------------------------------------------------
    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        """One connection per call; commits on success, rolls back on error."""
        conn = sqlite3.connect(self.path, timeout=10)  # wait up to 10 s for a writer
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    @staticmethod
    def _messages(conn: sqlite3.Connection, conversation_id: str) -> list[dict[str, Any]]:
        rows = conn.execute(
            "SELECT role, content, route, sources_json FROM messages "
            "WHERE conversation_id = ? ORDER BY position",
            (conversation_id,),
        ).fetchall()
        out = []
        for r in rows:
            msg = {"role": r["role"], "content": r["content"], "sources": json.loads(r["sources_json"])}
            if r["route"]:
                msg["route"] = r["route"]
            out.append(msg)
        return out

    def _conversations(self, conn: sqlite3.Connection, key: str) -> list[Conversation]:
        rows = conn.execute(
            "SELECT id, title, created, updated FROM conversations "
            "WHERE user_key = ? ORDER BY updated DESC",
            (key,),
        ).fetchall()
        return [Conversation(id=r["id"], title=r["title"], created=r["created"], updated=r["updated"],
                             messages=self._messages(conn, r["id"])) for r in rows]

    def _profile(self, conn: sqlite3.Connection, key: str) -> Optional[UserProfile]:
        row = conn.execute("SELECT * FROM users WHERE user_key = ?", (key,)).fetchone()
        if row is None:
            return None
        return UserProfile(display_name=row["display_name"], first_seen=row["first_seen"],
                           last_seen=row["last_seen"], visits=row["visits"],
                           conversations=self._conversations(conn, key))

    @staticmethod
    def _ensure_user(conn: sqlite3.Connection, name: str) -> str:
        display = normalize_username(name)
        key = display.casefold()
        now = _now()
        conn.execute(
            "INSERT OR IGNORE INTO users (user_key, display_name, first_seen, last_seen, visits) "
            "VALUES (?, ?, ?, ?, 0)",
            (key, display, now, now),
        )
        return key

    # ---- ChatStore interface -------------------------------------------
    def get(self, name: str) -> Optional[UserProfile]:
        with self._transaction() as conn:
            return self._profile(conn, user_key(name))

    def sign_in(self, name: str) -> UserProfile:
        """Create the user or count another visit, keeping the latest spelling."""
        display = normalize_username(name)
        key, now = display.casefold(), _now()
        with self._transaction() as conn:
            conn.execute(
                "INSERT INTO users (user_key, display_name, first_seen, last_seen, visits) "
                "VALUES (?, ?, ?, ?, 1) "
                "ON CONFLICT(user_key) DO UPDATE SET display_name = excluded.display_name, "
                "last_seen = excluded.last_seen, visits = users.visits + 1",
                (key, display, now, now),
            )
            return self._profile(conn, key)

    def list_conversations(self, name: str) -> list[Conversation]:
        """Most recently updated first."""
        with self._transaction() as conn:
            return self._conversations(conn, user_key(name))

    def get_conversation(self, name: str, conversation_id: str) -> Optional[Conversation]:
        with self._transaction() as conn:
            row = conn.execute(
                "SELECT id, title, created, updated FROM conversations WHERE id = ? AND user_key = ?",
                (conversation_id, user_key(name)),
            ).fetchone()
            if row is None:  # unknown ID, or another user's conversation
                return None
            return Conversation(id=row["id"], title=row["title"], created=row["created"],
                                updated=row["updated"], messages=self._messages(conn, row["id"]))

    def save_conversation(self, name: str, conversation: Conversation) -> Conversation:
        """Insert or update a conversation and its messages in one transaction."""
        prepare_for_save(conversation, self.max_messages)
        with self._transaction() as conn:
            key = self._ensure_user(conn, name)
            cur = conn.execute(
                "INSERT INTO conversations (id, user_key, title, created, updated) VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET title = excluded.title, updated = excluded.updated "
                "WHERE conversations.user_key = excluded.user_key",
                (conversation.id, key, conversation.title, conversation.created, conversation.updated),
            )
            if cur.rowcount == 0:
                raise PermissionError("This conversation belongs to another user.")
            # Replace the message list (at most max_messages rows).
            conn.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation.id,))
            conn.executemany(
                "INSERT INTO messages (conversation_id, position, role, content, route, sources_json) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                [(conversation.id, i, m["role"], m["content"], m.get("route"),
                  json.dumps(m.get("sources", []), ensure_ascii=False))
                 for i, m in enumerate(conversation.messages)],
            )
            # Keep only the newest max_conversations for this user (messages cascade).
            conn.execute(
                "DELETE FROM conversations WHERE user_key = ? AND id NOT IN ("
                "  SELECT id FROM conversations WHERE user_key = ? ORDER BY updated DESC LIMIT ?)",
                (key, key, self.max_conversations),
            )
            conn.execute("UPDATE users SET last_seen = ? WHERE user_key = ?", (_now(), key))
        return conversation

    def delete_conversation(self, name: str, conversation_id: str) -> None:
        with self._transaction() as conn:
            conn.execute("DELETE FROM conversations WHERE id = ? AND user_key = ?",
                         (conversation_id, user_key(name)))

    # ---- One-time migration --------------------------------------------
    def is_empty(self) -> bool:
        with self._transaction() as conn:
            return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0

    def import_profiles(self, profiles: dict[str, UserProfile]) -> int:
        """Copy users and conversations (IDs, titles, timestamps kept) into the database."""
        with self._transaction() as conn:
            for profile in profiles.values():
                key = user_key(profile.display_name)
                conn.execute(
                    "INSERT OR IGNORE INTO users (user_key, display_name, first_seen, last_seen, visits) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (key, profile.display_name, profile.first_seen, profile.last_seen, profile.visits),
                )
                for conv in profile.conversations:
                    conn.execute(
                        "INSERT OR IGNORE INTO conversations (id, user_key, title, created, updated) "
                        "VALUES (?, ?, ?, ?, ?)",
                        (conv.id, key, conv.title, conv.created, conv.updated),
                    )
                    conn.executemany(
                        "INSERT OR IGNORE INTO messages "
                        "(conversation_id, position, role, content, route, sources_json) "
                        "VALUES (?, ?, ?, ?, ?, ?)",
                        [(conv.id, i, m["role"], m["content"], m.get("route"),
                          json.dumps(m.get("sources", []), ensure_ascii=False))
                         for i, m in enumerate(conv.messages[-self.max_messages:])],
                    )
        return len(profiles)
