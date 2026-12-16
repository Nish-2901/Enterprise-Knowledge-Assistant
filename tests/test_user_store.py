"""Tests for the remembered-username store (no Streamlit needed)."""
import pytest

from src.user_store import Conversation, UserStore, make_title, normalize_username, user_key


def test_normalize_trims_and_collapses_spaces():
    assert normalize_username("  Priya   Sharma ") == "Priya Sharma"


@pytest.mark.parametrize("bad", ["", "   ", None, "x" * 41, "<script>", "a/b"])
def test_normalize_rejects_bad_names(bad):
    with pytest.raises(ValueError):
        normalize_username(bad)


def test_user_key_is_case_insensitive():
    assert user_key("Priya") == user_key("PRIYA ")


def test_sign_in_remembers_user_across_store_instances(tmp_path):
    path = tmp_path / "users.json"
    first = UserStore(path).sign_in("Priya")
    assert first.visits == 1 and not first.is_returning

    again = UserStore(path).sign_in("priya")  # new store = app restart
    assert again.visits == 2 and again.is_returning
    assert again.display_name == "priya"
    assert again.first_seen == first.first_seen


def _msgs(*questions):
    out = []
    for q in questions:
        out += [{"role": "user", "content": q, "sources": []},
                {"role": "assistant", "content": f"answer to {q}", "sources": []}]
    return out


def test_conversations_are_saved_titled_and_reopened(tmp_path):
    store = UserStore(tmp_path / "users.json")
    store.sign_in("Arun")
    first = store.save_conversation("Arun", Conversation(messages=_msgs("How much annual leave do I get?")))
    assert first.title == "How much annual leave do I get?"

    # Continue the same conversation later (new store = app restart)
    again = UserStore(tmp_path / "users.json").get_conversation("arun", first.id)
    again.messages += _msgs("What about carry-forward?")
    store.save_conversation("Arun", again)
    reopened = store.get_conversation("Arun", first.id)
    assert len(reopened.messages) == 4 and reopened.title == first.title


def test_conversations_listed_newest_first_and_deletable(tmp_path):
    store = UserStore(tmp_path / "users.json")
    a = store.save_conversation("Arun", Conversation(messages=_msgs("first")))
    b = store.save_conversation("Arun", Conversation(messages=_msgs("second")))
    store.save_conversation("Arun", a)  # continuing "a" makes it the newest
    assert [c.id for c in store.list_conversations("Arun")][0] == a.id

    store.delete_conversation("Arun", a.id)
    assert [c.id for c in store.list_conversations("Arun")] == [b.id]


def test_limits_trim_messages_and_old_conversations(tmp_path):
    store = UserStore(tmp_path / "users.json", max_messages=3, max_conversations=2)
    conv = store.save_conversation("Arun", Conversation(messages=_msgs("1", "2")))
    assert len(store.get_conversation("Arun", conv.id).messages) == 3
    for q in ("x", "y", "z"):
        store.save_conversation("Arun", Conversation(messages=_msgs(q)))
    assert len(store.list_conversations("Arun")) == 2


def test_users_are_kept_separate(tmp_path):
    store = UserStore(tmp_path / "users.json")
    store.sign_in("Arun")
    store.sign_in("Meena")
    store.save_conversation("Arun", Conversation(messages=_msgs("hi")))
    assert store.list_conversations("Meena") == []
    assert store.get("Nobody") is None


def test_legacy_single_chat_file_is_migrated(tmp_path):
    import json
    path = tmp_path / "users.json"
    path.write_text(json.dumps({"priya": {"display_name": "Priya", "visits": 1,
                                          "messages": _msgs("Old question")}}), encoding="utf-8")
    store = UserStore(path)
    store.sign_in("Priya")
    convs = store.list_conversations("Priya")
    assert len(convs) == 1 and convs[0].title == "Old question"
    assert store.get_conversation("Priya", convs[0].id) is not None  # id is stable after migration


def test_make_title_truncates_long_questions():
    assert make_title("  short  ") == "short"
    assert make_title("x" * 100).endswith("…") and len(make_title("x" * 100)) == 48



def test_corrupt_file_is_treated_as_empty(tmp_path):
    path = tmp_path / "users.json"
    path.write_text("{not json", encoding="utf-8")
    store = UserStore(path)
    assert store.get("Priya") is None
    assert store.sign_in("Priya").visits == 1  # and the file is rewritten
