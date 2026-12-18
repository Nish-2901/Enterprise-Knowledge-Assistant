"""Streamlit interface for the Enterprise Knowledge Assistant.

Run with:  streamlit run app.py

Sign-in (AUTH_MODE in .env):
- name   : type any name. The name and open chat are kept in the URL
           (?user=<name>&chat=<id>) so a refresh keeps you signed in.
- github : "Sign in with GitHub" (OAuth, see src/github_auth.py). The URL
           then holds a random, expiring session token instead of the name,
           so nobody can sign in as someone else by editing the address.

Like a chatbot, each user has a list of past conversations in the sidebar
that can be reopened and continued; they are saved in the chat store
(storage/chats.db by default).
"""
from __future__ import annotations

import logging
import re
import sqlite3
import threading
from dataclasses import asdict

import streamlit as st

from config import settings
from src.ingestion import index_is_stale, run_ingestion, saved_manifest
from src.llm import friendly_llm_error
from src.logging_setup import setup_logging
from src.memory import ConversationMemory
from src.schemas import IndexNotFoundError, LLMConfigError, RAGResponse, SourceRef
from src.ui_components import (
    STARTER_TOPICS,
    app_title,
    conversation_badge,
    github_sign_in_button,
    hero,
    inject_styles,
    login_intro,
    starter_card,
    user_chip,
)
from src.chat_store import open_chat_store
from src.github_auth import (
    GitHubAuthError,
    LoginStates,
    SessionStore,
    authorize_url,
    exchange_code,
    fetch_user,
)
from src.user_store import ChatStore, Conversation, normalize_username

setup_logging(settings.log_dir, settings.log_level)
logger = logging.getLogger("app")

st.set_page_config(page_title="Lumora Knowledge Assistant", page_icon="📘", layout="wide")

CHAT_RECALL_TURNS = 20  # how far back "what did I ask before?" can look
GITHUB_AUTH = settings.auth_mode.lower() == "github"
REDIRECT_URI = settings.app_url.rstrip("/")  # must match the OAuth App's callback URL


# ----------------------------------------------------------------------
# Resources
# ----------------------------------------------------------------------
@st.cache_resource(show_spinner="Loading the knowledge base and models…")
def load_assistant():
    from src.rag_pipeline import KnowledgeAssistant  # heavy imports, load once

    return KnowledgeAssistant(settings)


@st.cache_resource
def index_build_lock() -> threading.Lock:
    return threading.Lock()


def load_or_build_assistant():
    """Load the assistant; on a fresh install (no index yet, e.g. on Streamlit
    Cloud or in a new Docker volume) build the index first, once."""
    try:
        return load_assistant()
    except IndexNotFoundError:
        pass
    with index_build_lock():
        try:  # another session may have built it while this one waited
            return load_assistant()
        except IndexNotFoundError:
            pass
        with st.spinner("First start: building the search index from the documents (about a minute)…"):
            report = run_ingestion(settings)
        logger.info("First-start index build: %d files, %d chunks in %.1fs",
                    len(report.files), report.n_chunks, report.seconds)
    return load_assistant()


@st.cache_resource
def auth_tokens() -> tuple[LoginStates, SessionStore]:
    """Shared by all sessions: one-time login states and app session tokens."""
    return LoginStates(), SessionStore()


@st.cache_resource
def get_user_store() -> ChatStore:
    """SQLite by default (storage/chats.db); CHAT_STORE=json uses storage/users.json."""
    return open_chat_store(settings)


# ----------------------------------------------------------------------
# Session and user handling
# ----------------------------------------------------------------------
def init_state() -> None:
    st.session_state.setdefault("messages", [])  # what the UI renders
    st.session_state.setdefault("memory", ConversationMemory(settings.memory_turns))
    st.session_state.setdefault("pending_question", None)
    st.session_state.setdefault("conversation_id", None)  # None = new chat, not saved yet


def open_conversation(conversation: Conversation | None) -> None:
    """Show a saved conversation (or a fresh one) and rebuild its memory."""
    messages = [dict(m) for m in conversation.messages] if conversation else []
    st.session_state.conversation_id = conversation.id if conversation else None
    st.session_state.messages = messages
    st.session_state.memory = ConversationMemory.from_messages(messages, settings.memory_turns)
    if conversation:
        st.query_params["chat"] = conversation.id
        logger.info("Opened conversation %s (%d messages)", conversation.id, len(messages))
    else:
        st.query_params.pop("chat", None)


def sign_in(name: str, conversation_id: str | None = None, session_token: str | None = None) -> None:
    """Remember the user and, if given, reopen one of their conversations."""
    store = get_user_store()
    profile = store.sign_in(name)
    st.session_state.user = profile.display_name
    st.session_state.returning = profile.is_returning
    # Survives a browser refresh: the verified session token in GitHub mode,
    # the plain name in name mode.
    if session_token:
        st.session_state.session_token = session_token
        st.query_params["session"] = session_token
        st.query_params.pop("user", None)
    else:
        st.query_params["user"] = profile.display_name
    conversation = store.get_conversation(profile.display_name, conversation_id) if conversation_id else None
    open_conversation(conversation)
    logger.info("User signed in: %s (visit %d)", profile.display_name, profile.visits)


def sign_out() -> None:
    if GITHUB_AUTH:
        auth_tokens()[1].revoke(st.session_state.get("session_token"))
    for key in ("user", "returning", "messages", "memory", "pending_question", "conversation_id",
                "session_token", "oauth_state"):
        st.session_state.pop(key, None)
    st.query_params.clear()


def finish_github_sign_in() -> None:
    """Handle GitHub's redirect back to the app (?code=...&state=...)."""
    params = st.query_params
    code, state, error = params.get("code"), params.get("state"), params.get("error")
    chat = params.get("chat")
    st.query_params.clear()  # never leave the one-time code in the address bar
    st.session_state.pop("oauth_state", None)  # each attempt gets a fresh state
    states, sessions = auth_tokens()
    if error:
        st.session_state.auth_error = "GitHub sign-in was cancelled." if error == "access_denied" \
            else f"GitHub sign-in failed: {params.get('error_description') or error}"
        return
    if not states.consume(state):
        st.session_state.auth_error = "That sign-in link has expired or was already used. Please try again."
        logger.warning("GitHub callback with an unknown or expired state")
        return
    try:
        token = exchange_code(code, settings.github_client_id, settings.github_client_secret, REDIRECT_URI)
        user = fetch_user(token)
    except GitHubAuthError as exc:
        st.session_state.auth_error = str(exc)
        logger.warning("GitHub sign-in failed: %s", exc)
        return
    try:
        sign_in(user.login, chat, session_token=sessions.create(user.login))
    except ValueError:  # a GitHub login the name rules don't accept (shouldn't happen)
        st.session_state.auth_error = f"The GitHub username '{user.login}' can't be used here."
        return
    logger.info("GitHub sign-in: %s (id %s)", user.login, user.id)


def current_user() -> str | None:
    """The signed-in user, restored from the URL after a refresh."""
    if st.session_state.get("user"):
        return st.session_state.user
    if GITHUB_AUTH:
        if "code" in st.query_params or "error" in st.query_params:
            finish_github_sign_in()
        else:
            token = st.query_params.get("session")
            username = auth_tokens()[1].username(token)
            if username:
                sign_in(username, st.query_params.get("chat"), session_token=token)
            elif token:  # expired or from before a restart
                st.query_params.clear()
                st.session_state.auth_error = "Your session has expired. Please sign in again."
        return st.session_state.get("user")
    from_url = st.query_params.get("user")
    if from_url:
        try:
            sign_in(from_url, st.query_params.get("chat"))
            return st.session_state.user
        except ValueError:
            st.query_params.clear()  # ignore a hand-edited, invalid name
    return None


def persist_conversation() -> None:
    """Save the open chat (text and sources only); the first save creates it."""
    store = get_user_store()
    user = st.session_state.user
    cid = st.session_state.conversation_id
    conversation = (store.get_conversation(user, cid) if cid else None) or Conversation()
    conversation.messages = [
        {k: m[k] for k in ("role", "content", "sources", "route") if k in m}
        for m in st.session_state.messages
    ]
    try:
        saved = store.save_conversation(user, conversation)
    except (OSError, sqlite3.Error, PermissionError):
        logger.exception("Couldn't save conversation for %s", user)
        st.toast("Couldn't save this conversation. The answer is shown but won't be kept.")
        return
    if saved.id != cid:
        logger.info("Started conversation %s for %s", saved.id, user)
    logger.info("Saved conversation %s for %s (%d messages)", saved.id, user, len(saved.messages))
    st.session_state.conversation_id = saved.id
    st.query_params["chat"] = saved.id


def new_chat() -> None:
    open_conversation(None)


def delete_current_chat() -> None:
    if st.session_state.conversation_id:
        get_user_store().delete_conversation(st.session_state.user, st.session_state.conversation_id)
    open_conversation(None)


def rebuild_index() -> None:
    with st.spinner("Reading documents and building the index…"):
        try:
            report = run_ingestion(settings)
        except Exception as exc:
            st.sidebar.error(f"Index build failed: {exc}")
            return
    load_assistant.clear()
    msg = f"Indexed {len(report.files)} files into {report.n_chunks} chunks."
    if report.errors:
        msg += f" Skipped {len(report.errors)} file(s): " + "; ".join(report.errors)
    st.session_state.index_message = msg
    st.rerun()


# ----------------------------------------------------------------------
# Rendering helpers
# ----------------------------------------------------------------------
def render_sources(sources: list[SourceRef], expanded: bool = False) -> None:
    if not sources:
        return
    with st.expander(f"Sources ({len(sources)})", expanded=expanded):
        for ref in sources:
            st.markdown(f"**📄 {ref.label()}**")
            if ref.sections:
                st.caption("Section: " + "; ".join(ref.sections))
            # Drop Markdown heading markers so a snippet from a .md file isn't a giant title.
            snippet = re.sub(r"(?m)^\s*#+\s*", "", ref.snippet)
            st.markdown(f"> {snippet}")


def render_debug(response: RAGResponse) -> None:
    with st.expander("Retrieval details"):
        if len(response.sub_questions) > 1:
            st.markdown(f"**Split into {len(response.sub_questions)} questions** (each searched separately):")
            st.markdown("\n".join(f"{i}. {q}" for i, q in enumerate(response.sub_questions, start=1)))
        else:
            st.markdown(f"**Search query used:** {response.standalone_question}")
        if response.timings:
            st.caption("  ".join(f"{k}: {v:.2f}s" for k, v in response.timings.items()))

        if response.context_chunks:
            st.markdown("**Passages given to the LLM** (numbers match the [n] citations)")
            for i, c in enumerate(response.context_chunks, start=1):
                page = f", p. {c.page}" if c.page else ""
                score = "n/a" if c.rerank_score is None else f"{c.rerank_score:.2f}"
                st.markdown(f"[{i}] `{c.source}{page}` — {c.section or 'no section'} (relevance {score})")

        if response.candidates:
            st.markdown("**All hybrid-search candidates**")
            st.dataframe(
                [{
                    "source": c.source,
                    "section": c.section,
                    "found by": c.found_by,
                    "vector rank": c.vector_rank,
                    "bm25 rank": c.bm25_rank,
                    "rrf score": round(c.rrf_score, 4),
                    "rerank score": None if c.rerank_score is None else round(c.rerank_score, 3),
                } for c in response.candidates],
                hide_index=True,
                use_container_width=True,
            )


AVATARS = {"user": ":material/person:", "assistant": ":material/forum:"}


def render_message(msg: dict, show_debug: bool, latest: bool = False) -> None:
    with st.chat_message(msg["role"], avatar=AVATARS[msg["role"]]):
        st.markdown(msg["content"])
        if msg.get("route") == "chat":
            st.caption(":material/history: Answered from our conversation")
        # The latest answer shows its sources open; older ones stay collapsed.
        render_sources([SourceRef(**s) for s in msg.get("sources", [])], expanded=latest)
        # Retrieval details exist only for answers given in this browser session.
        response: RAGResponse | None = msg.get("response")
        if response is not None and show_debug:
            render_debug(response)


# ----------------------------------------------------------------------
# Screens
# ----------------------------------------------------------------------
def login_screen() -> None:
    _, middle, _ = st.columns([1, 2, 1])
    with middle:
        login_intro(github=GITHUB_AUTH)
        if GITHUB_AUTH:
            if "auth_error" in st.session_state:
                st.error(st.session_state.pop("auth_error"))
            if "oauth_state" not in st.session_state:
                st.session_state.oauth_state = auth_tokens()[0].new()
            with st.container(key="login"):
                github_sign_in_button(authorize_url(settings.github_client_id, REDIRECT_URI,
                                                    st.session_state.oauth_state))
                st.caption("Only your public GitHub profile (username) is read. "
                           "The app gets no access to your repositories.")
            return
        with st.container(key="login"):
            with st.form("login_form", border=True):
                name = st.text_input("What should I call you?", placeholder="Your name", max_chars=40)
                submitted = st.form_submit_button("Continue", type="primary", use_container_width=True)
        if submitted:
            try:
                sign_in(normalize_username(name))
            except ValueError as exc:
                st.error(str(exc))
                return
            st.rerun()


def sidebar(assistant) -> tuple[int, float, bool]:
    with st.sidebar:
        st.header("Knowledge base")
        if "index_message" in st.session_state:
            st.success(st.session_state.pop("index_message"))

        if assistant is not None:
            built = saved_manifest(settings)
            st.caption(f"{len(assistant.documents)} documents, {assistant.n_chunks} chunks")
            with st.expander("Indexed documents"):
                for name in assistant.documents:
                    st.markdown(f"- {name}")
            if not assistant.reranker.available:
                st.warning("Reranker model couldn't load, so answers use hybrid-search order only. "
                           "Check your internet connection for the first model download, then restart.")
            if built and index_is_stale(settings):
                st.warning("Documents changed since the last build. Rebuild to include them.")

        if st.button("Rebuild index", use_container_width=True):
            rebuild_index()

        st.divider()
        chat_history_panel()
        with st.container(key="advanced"):
            with st.expander("Advanced settings", icon=":material/settings:"):
                top_n = st.slider("Passages sent to the LLM", 1, 8, settings.rerank_top_n,
                                  help="How many reranked chunks are used as context.")
                min_score = st.slider("Minimum relevance", 0.0, 0.5, settings.rerank_min_score, 0.01,
                                      help="Chunks scoring below this after reranking are discarded. "
                                           "If none pass, the assistant says the answer wasn't found.")
                show_debug = st.toggle("Show retrieval details", value=False)
                turns = len(st.session_state.memory)
                st.caption(f"Remembering the last {min(turns, settings.memory_turns)} of {turns} exchanges")
                if assistant is not None:
                    st.caption(f"Model: {assistant.llm_label}")

        with st.container(key="sidebar_footer"):
            user_chip(st.session_state.user, via="GitHub" if GITHUB_AUTH else "")
            if st.button("Sign out" if GITHUB_AUTH else "Switch user", icon=":material/logout:",
                         use_container_width=True):
                sign_out()
                st.rerun()
            if st.button("Clear conversation", use_container_width=True, type="primary",
                         help="Delete this conversation and start a new one."):
                delete_current_chat()
                st.rerun()
    return top_n, min_score, show_debug


def chat_history_panel() -> None:
    """'New chat' plus the user's past conversations, newest first."""
    if st.button("New chat", icon=":material/add:", use_container_width=True, key="new_chat"):
        new_chat()
        st.rerun()
    conversations = get_user_store().list_conversations(st.session_state.user)
    if not conversations:
        return
    st.caption("Recent chats")
    box = st.container(height=260, border=False) if len(conversations) > 6 else st.container()
    with box, st.container(key="chat_list"):
        for conv in conversations:
            active = conv.id == st.session_state.conversation_id
            if st.button(conv.title, key=f"conv-{conv.id}", use_container_width=True,
                         icon=":material/chat_bubble:" if active else ":material/chat_bubble_outline:",
                         type="tertiary" if not active else "secondary"):
                if not active:
                    open_conversation(conv)
                    st.rerun()


def starter_cards() -> None:
    for row in range(0, len(STARTER_TOPICS), 2):
        cols = st.columns(2, gap="small")
        for i, (col, topic) in enumerate(zip(cols, STARTER_TOPICS[row:row + 2]), start=row):
            with col, st.container(key=f"card-{i}"):
                starter_card(topic)
                if st.button(topic.question, key=f"ask-{i}"):
                    st.session_state.pending_question = topic.question
                    st.rerun()


def answer(assistant, question: str, top_n: int, min_score: float, show_debug: bool) -> None:
    user_msg = {"role": "user", "content": question}
    st.session_state.messages.append(user_msg)
    render_message(user_msg, show_debug)

    memory: ConversationMemory = st.session_state.memory
    with st.chat_message("assistant", avatar=AVATARS["assistant"]):
        try:
            with st.status("Thinking…", expanded=False) as status:
                response = assistant.ask(
                    question,
                    history=memory.window(),
                    full_history=memory.recent(CHAT_RECALL_TURNS),
                    user_name=st.session_state.user,
                    top_n=top_n,
                    min_score=min_score,
                    progress=lambda m: status.update(label=m),
                )
                status.update(label="Done", state="complete")
        except Exception as exc:
            logger.exception("Error answering question for %s", st.session_state.user)
            st.error(f"Couldn't generate an answer. {friendly_llm_error(exc)}")
            with st.expander("Error details"):
                st.code(str(exc))
            st.session_state.messages.pop()  # don't keep an unanswered question
            return

        st.markdown(response.answer)
        if response.route == "chat":
            st.caption(":material/history: Answered from our conversation")
        render_sources(response.sources, expanded=True)
        if show_debug:
            render_debug(response)

    st.session_state.messages.append({
        "role": "assistant",
        "content": response.answer,
        "sources": [asdict(s) for s in response.sources],
        "route": response.route,
        "response": response,  # kept in this session only, for retrieval details
    })
    memory.add_turn(question, response.answer)
    is_new = st.session_state.conversation_id is None
    persist_conversation()
    if is_new:
        st.rerun()  # redraw so the new chat shows up in the sidebar list


# ----------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------
def main() -> None:
    inject_styles()
    init_state()
    app_title()

    if current_user() is None:
        login_screen()
        return

    assistant, load_error = None, None
    try:
        assistant = load_or_build_assistant()
    except IndexNotFoundError as exc:
        load_error = str(exc)
    except LLMConfigError as exc:
        load_error = f"LLM configuration problem: {exc}"
    except ValueError as exc:
        load_error = str(exc)
    except Exception as exc:  # model download failure, corrupt index, …
        logger.exception("Failed to load assistant")
        load_error = f"Couldn't start the assistant: {exc}"

    top_n, min_score, show_debug = sidebar(assistant)

    if load_error:
        st.error(load_error)
        if "index" in load_error.lower():
            if st.button("Build index now", type="primary"):
                rebuild_index()
        st.stop()

    conversation_badge(st.session_state.conversation_id)

    if st.session_state.messages:
        msgs = st.session_state.messages
        # Open the sources of the most recent answer that has any.
        latest = max((i for i, m in enumerate(msgs) if m.get("sources")), default=-1)
        for i, msg in enumerate(msgs):
            render_message(msg, show_debug, latest=(i == latest))
    elif not st.session_state.pending_question:
        hero(st.session_state.user, st.session_state.get("returning", False))
        starter_cards()

    typed = st.chat_input("Ask me about a company policy...")
    question = typed or st.session_state.pending_question
    st.session_state.pending_question = None
    if not question:
        return

    question = question.strip()
    if len(question) > 2000:
        st.error("That question is too long. Please keep it under 2,000 characters.")
        return
    answer(assistant, question, top_n, min_score, show_debug)


main()
