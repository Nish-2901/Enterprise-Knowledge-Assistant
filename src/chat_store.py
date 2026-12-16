"""Pick the chat store from configuration (CHAT_STORE=sqlite|json).

On the first start with SQLite, chats saved earlier in the JSON file are
copied into the database once, so switching loses nothing. The JSON file is
left untouched as a backup.
"""
from __future__ import annotations

import logging

from config import Settings

from .sqlite_store import SqliteUserStore
from .user_store import ChatStore, JsonUserStore

logger = logging.getLogger(__name__)


def open_chat_store(settings: Settings) -> ChatStore:
    if settings.chat_store.lower() == "json":
        logger.info("Chat store: JSON file %s", settings.users_path)
        return JsonUserStore(settings.users_path)

    store = SqliteUserStore(settings.chats_db_path)
    logger.info("Chat store: SQLite database %s", settings.chats_db_path)
    if settings.users_path.exists() and store.is_empty():
        profiles = JsonUserStore(settings.users_path).all_profiles()
        if profiles:
            n_chats = sum(len(p.conversations) for p in profiles.values())
            store.import_profiles(profiles)
            logger.info("Imported %d users and %d conversations from %s",
                        len(profiles), n_chats, settings.users_path)
    return store
