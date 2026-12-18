"""Sign in with GitHub (OAuth 2.0 web flow).

Streamlit's built-in ``st.login`` only supports OpenID Connect, which GitHub
does not offer, so the standard GitHub OAuth flow is implemented here:

  1. The app sends the browser to GitHub's authorize page with the app's
     client ID, its callback URL and a random one-time ``state``.
  2. The user approves; GitHub redirects back to the app with ``?code=...&state=...``.
  3. The server checks ``state`` (blocks forged logins), then exchanges the
     code for an access token using the client *secret*, which never reaches
     the browser.
  4. The token is used once to read the user's GitHub profile; the verified
     GitHub username becomes the app username. The token is not stored.
  5. The app issues its own random session token (in the URL, so a browser
     refresh keeps you signed in) that expires after a few hours.

Only the ``read:user`` scope is requested: public profile, no repository access.
Kept free of Streamlit imports so it can be unit-tested with a fake HTTP client.
"""
from __future__ import annotations

import secrets
import threading
import time
from dataclasses import dataclass
from typing import Callable, Optional
from urllib.parse import urlencode

AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
TOKEN_URL = "https://github.com/login/oauth/access_token"
USER_URL = "https://api.github.com/user"
SCOPE = "read:user"
HTTP_TIMEOUT = 10


class GitHubAuthError(Exception):
    """A sign-in step failed; the message is safe to show to the user."""


@dataclass(frozen=True)
class GitHubUser:
    login: str            # unique GitHub username, e.g. "octocat"
    id: int
    name: str = ""        # display name, may be empty
    avatar_url: str = ""


def authorize_url(client_id: str, redirect_uri: str, state: str) -> str:
    """Where to send the browser to start signing in."""
    return AUTHORIZE_URL + "?" + urlencode({
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "scope": SCOPE,
        "state": state,
        "allow_signup": "true",
    })


def exchange_code(code: str, client_id: str, client_secret: str, redirect_uri: str, http=None) -> str:
    """Swap the one-time code from the callback for an access token (server to server)."""
    http = http or _requests()
    try:
        resp = http.post(
            TOKEN_URL,
            data={"client_id": client_id, "client_secret": client_secret,
                  "code": code, "redirect_uri": redirect_uri},
            headers={"Accept": "application/json"},
            timeout=HTTP_TIMEOUT,
        )
        data = resp.json()
    except Exception as exc:  # network error or non-JSON reply
        raise GitHubAuthError("Couldn't reach GitHub to finish signing in. Please try again.") from exc
    if "access_token" not in data:
        # e.g. bad_verification_code (code expired/reused), incorrect_client_credentials
        reason = data.get("error_description") or data.get("error") or "unknown error"
        raise GitHubAuthError(f"GitHub sign-in failed: {reason}")
    return data["access_token"]


def fetch_user(token: str, http=None) -> GitHubUser:
    """Read the signed-in user's public profile."""
    http = http or _requests()
    try:
        resp = http.get(
            USER_URL,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
            timeout=HTTP_TIMEOUT,
        )
        data = resp.json()
    except Exception as exc:
        raise GitHubAuthError("Couldn't read your GitHub profile. Please try again.") from exc
    if getattr(resp, "status_code", 200) != 200 or "login" not in data:
        raise GitHubAuthError("GitHub didn't return a user profile. Please try again.")
    return GitHubUser(login=data["login"], id=int(data.get("id", 0)),
                      name=data.get("name") or "", avatar_url=data.get("avatar_url") or "")


def _requests():
    import requests

    return requests


class _ExpiringTokens:
    """Random tokens kept in server memory until they expire (thread-safe)."""

    def __init__(self, ttl_seconds: float, clock: Callable[[], float] = time.monotonic):
        self.ttl = ttl_seconds
        self._clock = clock
        self._items: dict[str, tuple[float, str]] = {}
        self._lock = threading.Lock()

    def _purge(self) -> None:
        now = self._clock()
        for key in [k for k, (expires, _) in self._items.items() if expires <= now]:
            del self._items[key]

    def _issue(self, value: str) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._purge()
            self._items[token] = (self._clock() + self.ttl, value)
        return token


class LoginStates(_ExpiringTokens):
    """One-time ``state`` values that prove a callback answers our own request."""

    def __init__(self, ttl_seconds: float = 600, clock: Callable[[], float] = time.monotonic):
        super().__init__(ttl_seconds, clock)

    def new(self) -> str:
        return self._issue("")

    def consume(self, state: Optional[str]) -> bool:
        """True once for a valid, unexpired state; the state can't be reused."""
        with self._lock:
            self._purge()
            return bool(state) and self._items.pop(state, None) is not None


class SessionStore(_ExpiringTokens):
    """App session tokens -> username, so a refresh doesn't sign you out.

    Kept in server memory: restarting the app signs everyone out, which is
    acceptable here and means no session data is written to disk.
    """

    def __init__(self, ttl_seconds: float = 8 * 3600, clock: Callable[[], float] = time.monotonic):
        super().__init__(ttl_seconds, clock)

    def create(self, username: str) -> str:
        return self._issue(username)

    def username(self, token: Optional[str]) -> Optional[str]:
        if not token:
            return None
        with self._lock:
            self._purge()
            item = self._items.get(token)
        return item[1] if item else None

    def revoke(self, token: Optional[str]) -> None:
        with self._lock:
            self._items.pop(token or "", None)
