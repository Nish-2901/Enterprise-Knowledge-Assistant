"""Tests for the chat stores (no Streamlit needed).

Behaviour tests run against BOTH stores (JSON and SQLite), so they must act
the same. Store-specific tests follow at the end.
"""
import json
import sqlite3
import threading
from dataclasses import replace

import pytest

from config import Settings
from src.chat_store import open_chat_store
from src.sqlite_store import SqliteUserStore
from src.user_store import Conversation, JsonUserStore, make_title, normalize_username, user_key


# ---- Name rules ----------------------------------------------------------
def test_normalize_trims_and_collapses_spaces():
    assert normalize_username("  Priya   Sharma ") == "Priya Sharma"


@pytest.mark.parametrize("bad", ["", "   ", None, "x" * 41, "<script>", "a/b"])
def test_normalize_rejects_bad_names(bad):
    with pytest.raises(ValueError):
        normalize_username(bad)


def test_user_key_is_case_insensitive():
    assert user_key("Priya") == user_key("PRIYA ")


def test_make_title_truncates_long_questions():
    assert make_title("  short  ") == "short"
    assert make_title("x" * 100).endswith("…") and len(make_title("x" * 100)) == 48


# ---- Behaviour shared by both stores ------------------------------------
@pytest.fixture(params=["json", "sqlite"])
def make_store(request, tmp_path):
    """make_store(**limits) -> a store; calling it again reopens the same data (an app restart)."""
    def _make(**kw):
        if request.param == "json":
            return JsonUserStore(tmp_path / "users.json", **kw)
        return SqliteUserStore(tmp_path / "chats.db", **kw)
    return _make


def _msgs(*questions):
    out = []
    for q in questions:
        out += [{"role": "user", "content": q, "sources": []},
                {"role": "assistant", "content": f"answer to {q}", "route": "docs",
                 "sources": [{"source": "Leave_Policy.pdf", "pages": [1], "sections": ["3. Annual Leave"],
                              "snippet": "24 days"}]}]
    return out


def test_sign_in_remembers_user_across_restarts(make_store):
    first = make_store().sign_in("Priya")
    assert first.visits == 1 and not first.is_returning

    again = make_store().sign_in("priya")  # new store object = app restart
    assert again.visits == 2 and again.is_returning
    assert again.display_name == "priya"
    assert again.first_seen == first.first_seen


def test_conversations_are_saved_titled_and_reopened(make_store):
    store = make_store()
    store.sign_in("Arun")
    first = store.save_conversation("Arun", Conversation(messages=_msgs("How much annual leave do I get?")))
    assert first.title == "How much annual leave do I get?"

    again = make_store().get_conversation("arun", first.id)  # after a restart
    assert again.messages == _msgs("How much annual leave do I get?")  # sources and route kept
    again.messages += _msgs("What about carry-forward?")
    store.save_conversation("Arun", again)
    reopened = store.get_conversation("Arun", first.id)
    assert len(reopened.messages) == 4 and reopened.title == first.title


def test_conversations_listed_newest_first_and_deletable(make_store):
    store = make_store()
    a = store.save_conversation("Arun", Conversation(messages=_msgs("first")))
    b = store.save_conversation("Arun", Conversation(messages=_msgs("second")))
    store.save_conversation("Arun", a)  # continuing "a" makes it the newest
    assert [c.id for c in store.list_conversations("Arun")][0] == a.id

    store.delete_conversation("Arun", a.id)
    assert [c.id for c in store.list_conversations("Arun")] == [b.id]


def test_limits_trim_messages_and_old_conversations(make_store):
    store = make_store(max_messages=3, max_conversations=2)
    conv = store.save_conversation("Arun", Conversation(messages=_msgs("1", "2")))
    assert len(store.get_conversation("Arun", conv.id).messages) == 3
    for q in ("x", "y", "z"):
        store.save_conversation("Arun", Conversation(messages=_msgs(q)))
    assert len(store.list_conversations("Arun")) == 2


def test_users_are_kept_separate(make_store):
    store = make_store()
    store.sign_in("Arun")
    store.sign_in("Meena")
    conv = store.save_conversation("Arun", Conversation(messages=_msgs("hi")))
    assert store.list_conversations("Meena") == []
    assert store.get_conversation("Meena", conv.id) is None  # can't open someone else's chat by ID
    assert store.get("Nobody") is None


# ---- JSON store only -----------------------------------------------------
def test_json_legacy_single_chat_file_is_migrated(tmp_path):
    path = tmp_path / "users.json"
    path.write_text(json.dumps({"priya": {"display_name": "Priya", "visits": 1,
                                          "messages": _msgs("Old question")}}), encoding="utf-8")
    store = JsonUserStore(path)
    store.sign_in("Priya")
    convs = store.list_conversations("Priya")
    assert len(convs) == 1 and convs[0].title == "Old question"
    assert store.get_conversation("Priya", convs[0].id) is not None  # id is stable after migration


def test_json_corrupt_file_is_treated_as_empty(tmp_path):
    path = tmp_path / "users.json"
    path.write_text("{not json", encoding="utf-8")
    store = JsonUserStore(path)
    assert store.get("Priya") is None
    assert store.sign_in("Priya").visits == 1  # and the file is rewritten


# ---- SQLite store only ---------------------------------------------------
def test_sqlite_concurrent_writers_lose_nothing(tmp_path):
    """Eight sessions, each with its own store object (like separate processes),
    save at the same time. Every conversation must survive."""
    path = tmp_path / "chats.db"
    SqliteUserStore(path)  # create the schema first
    errors = []

    def session(i):
        try:
            store = SqliteUserStore(path)
            for j in range(5):
                store.save_conversation(f"User {i}", Conversation(messages=_msgs(f"q{i}-{j}")))
        except Exception as exc:  # pragma: no cover - reported below
            errors.append(exc)

    threads = [threading.Thread(target=session, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    store = SqliteUserStore(path)
    assert all(len(store.list_conversations(f"User {i}")) == 5 for i in range(8))


def test_sqlite_refuses_to_overwrite_another_users_conversation(tmp_path):
    store = SqliteUserStore(tmp_path / "chats.db")
    conv = store.save_conversation("Arun", Conversation(messages=_msgs("mine")))
    with pytest.raises(PermissionError):
        store.save_conversation("Meena", Conversation(id=conv.id, messages=_msgs("hijack")))
    assert store.get_conversation("Arun", conv.id).messages == _msgs("mine")


def test_sqlite_deleting_a_conversation_deletes_its_messages(tmp_path):
    path = tmp_path / "chats.db"
    store = SqliteUserStore(path)
    conv = store.save_conversation("Arun", Conversation(messages=_msgs("a", "b")))
    store.delete_conversation("Arun", conv.id)
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 0


def test_switching_to_sqlite_imports_json_chats_once(tmp_path):
    settings = replace(Settings(), storage_dir=tmp_path, chat_store="sqlite")
    old = JsonUserStore(settings.users_path)
    old.sign_in("Priya")
    conv = old.save_conversation("Priya", Conversation(messages=_msgs("How much annual leave do I get?")))

    store = open_chat_store(settings)
    imported = store.get_conversation("Priya", conv.id)
    assert imported is not None and imported.messages == conv.messages  # same ID and content
    assert store.get("Priya").visits == 1

    store.save_conversation("Priya", Conversation(messages=_msgs("new question")))
    again = open_chat_store(settings)  # restart: must not import a second time
    assert len(again.list_conversations("Priya")) == 2
    assert settings.users_path.exists()  # JSON file kept as a backup


def test_chat_store_setting_is_validated():
    assert "CHAT_STORE" in " ".join(replace(Settings(), chat_store="mongo").validate())
