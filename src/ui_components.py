"""Presentational pieces of the Streamlit UI: icons, styles and static HTML.

Behaviour (buttons, state, the RAG call) stays in app.py; this module only
builds markup so the main script reads as a plain description of the page.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass
from html import escape
from pathlib import Path

import streamlit as st

STYLES_PATH = Path(__file__).resolve().parent.parent / "assets" / "styles.css"

# Lucide-style line icons (MIT licence), drawn with the current text colour.
_ICON_PATHS = {
    "chat": '<path d="M14 9a2 2 0 0 1-2 2H6l-4 4V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2z"/>'
            '<path d="M18 9h2a2 2 0 0 1 2 2v11l-4-4h-6a2 2 0 0 1-2-2v-1"/>',
    "calendar": '<rect width="18" height="18" x="3" y="4" rx="2"/>'
                '<path d="M16 2v4M8 2v4M3 10h18M8 14h.01M12 14h.01M16 14h.01M8 18h.01M12 18h.01M16 18h.01"/>',
    "plane": '<path d="M17.8 19.2 16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5'
             'l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.2'
             'c.4-.3.6-.7.5-1.2z"/>',
    "home": '<path d="M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8"/>'
            '<path d="M3 10a2 2 0 0 1 .709-1.528l7-5.999a2 2 0 0 1 2.582 0l7 5.999A2 2 0 0 1 21 10v9'
            'a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "shield": '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1'
              'c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/>'
              '<path d="m9 12 2 2 4-4"/>',
}


def icon(name: str, size: int = 24, color: str = "#2F5D50") -> str:
    """An <img> tag holding the SVG as a data URI (st.html strips inline <svg>)."""
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24" '
           f'fill="none" stroke="{color}" stroke-width="1.75" stroke-linecap="round" '
           f'stroke-linejoin="round">{_ICON_PATHS[name]}</svg>')
    data = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f'<img src="data:image/svg+xml;base64,{data}" width="{size}" height="{size}" alt="">'


@dataclass(frozen=True)
class StarterTopic:
    icon: str
    title: str
    question: str


STARTER_TOPICS = [
    StarterTopic("calendar", "Leave & holidays", "How much annual leave do I get?"),
    StarterTopic("plane", "Travel & expenses", "What is my hotel allowance?"),
    StarterTopic("home", "Remote work", "Can I work from home?"),
    StarterTopic("shield", "Code of conduct", "Can I accept a vendor gift?"),
]


def inject_styles() -> None:
    st.html(f"<style>{STYLES_PATH.read_text(encoding='utf-8')}</style>")


def app_title() -> None:
    st.html('<h1 class="lka-title">Lumora Knowledge Assistant</h1>')


def conversation_badge(conversation_id: str | None) -> None:
    """Shows which saved conversation is open (it is assigned on the first answer)."""
    if conversation_id:
        body = f'Conversation ID: <code>{escape(conversation_id)}</code>'
    else:
        body = "New conversation: an ID is assigned when you send your first message"
    st.html(f'<div class="lka-conv-id">{body}</div>')


def hero(user_name: str, returning: bool) -> None:
    eyebrow = '<p class="lka-eyebrow">Welcome back</p>' if returning else ""
    st.html(f"""
    <div class="lka-hero">
      <div class="lka-hero-icon">{icon("chat", 40, "#1F4A3F")}</div>
      {eyebrow}
      <h2 class="lka-hero-title">Hi {escape(user_name)}! How can I help you today?</h2>
      <p class="lka-hero-sub">I'm your employee knowledge assistant. Ask me anything about Lumora's
        company policies, benefits, leave, travel or IT.</p>
      <p class="lka-hero-hint">Not sure where to start? Try one of these questions.</p>
    </div>""")


def login_intro(github: bool = False) -> None:
    how = ("Sign in with your GitHub account to start." if github
           else "Tell me your name and I'll remember you next time.")
    st.html(f"""
    <div class="lka-hero lka-login">
      <div class="lka-hero-icon">{icon("chat", 40, "#1F4A3F")}</div>
      <h2 class="lka-hero-title">Welcome to Lumora</h2>
      <p class="lka-hero-sub">Your employee knowledge assistant for company policies, benefits,
        leave, travel and IT. {how}</p>
    </div>""")


GITHUB_MARK = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 16 16" fill="#FFFFFF">'
    '<path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49'
    '-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82'
    '.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15'
    '-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82'
    ' 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48'
    ' 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z"/></svg>'
)


def github_sign_in_button(url: str) -> None:
    """A plain link (same tab) to GitHub's authorize page, styled as a button."""
    mark = base64.b64encode(GITHUB_MARK.encode("utf-8")).decode("ascii")
    st.html(f"""
    <a class="lka-github-btn" href="{escape(url)}" target="_self">
      <img src="data:image/svg+xml;base64,{mark}" width="20" height="20" alt="">
      Sign in with GitHub
    </a>""")


def starter_card(topic: StarterTopic) -> None:
    st.html(f"""
    <div class="lka-card-body">
      <span class="lka-card-icon">{icon(topic.icon, 26)}</span>
      <span class="lka-card-title">{escape(topic.title)}</span>
      <span class="lka-card-question">{escape(topic.question)}</span>
    </div>""")


def user_chip(user_name: str, via: str = "") -> None:
    initial = escape(user_name[:1].upper())
    label = f"Signed in with {escape(via)} as" if via else "Signed in as"
    st.html(f"""
    <div class="lka-user">
      <span class="lka-avatar">{initial}</span>
      <span><span class="lka-user-label">{label}</span><br>
        <strong>{escape(user_name)}</strong></span>
    </div>""")
