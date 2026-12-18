"""Tests for GitHub sign-in helpers, with a fake HTTP client (no network)."""
from dataclasses import replace
from urllib.parse import parse_qs, urlparse

import pytest

from config import Settings
from src.github_auth import (
    SCOPE,
    GitHubAuthError,
    LoginStates,
    SessionStore,
    authorize_url,
    exchange_code,
    fetch_user,
)


class FakeResponse:
    def __init__(self, data, status_code=200):
        self._data, self.status_code = data, status_code

    def json(self):
        if isinstance(self._data, Exception):
            raise self._data
        return self._data


class FakeHTTP:
    def __init__(self, response):
        self.response, self.calls = response, []

    def post(self, url, **kw):
        self.calls.append(("POST", url, kw))
        return self.response

    def get(self, url, **kw):
        self.calls.append(("GET", url, kw))
        return self.response


def test_authorize_url_has_client_callback_state_and_minimal_scope():
    url = authorize_url("abc123", "http://localhost:8501", "s3cr3t-state")
    q = parse_qs(urlparse(url).query)
    assert url.startswith("https://github.com/login/oauth/authorize?")
    assert q["client_id"] == ["abc123"] and q["redirect_uri"] == ["http://localhost:8501"]
    assert q["state"] == ["s3cr3t-state"] and q["scope"] == [SCOPE] == ["read:user"]


def test_exchange_code_sends_secret_server_side_and_returns_token():
    http = FakeHTTP(FakeResponse({"access_token": "gho_x", "token_type": "bearer"}))
    assert exchange_code("the-code", "id", "secret", "http://localhost:8501", http=http) == "gho_x"
    method, url, kw = http.calls[0]
    assert method == "POST" and url == "https://github.com/login/oauth/access_token"
    assert kw["data"]["client_secret"] == "secret" and kw["data"]["code"] == "the-code"
    assert kw["headers"]["Accept"] == "application/json"


@pytest.mark.parametrize("reply", [
    FakeResponse({"error": "bad_verification_code", "error_description": "The code passed is incorrect or expired."}),
    FakeResponse(ValueError("not json")),
])
def test_exchange_code_errors_become_friendly(reply):
    with pytest.raises(GitHubAuthError):
        exchange_code("c", "id", "secret", "http://x", http=FakeHTTP(reply))


def test_fetch_user_reads_profile_with_bearer_token():
    http = FakeHTTP(FakeResponse({"login": "octocat", "id": 1, "name": "The Octocat", "avatar_url": "u"}))
    user = fetch_user("gho_x", http=http)
    assert (user.login, user.id, user.name) == ("octocat", 1, "The Octocat")
    assert http.calls[0][2]["headers"]["Authorization"] == "Bearer gho_x"


def test_fetch_user_rejects_error_reply():
    with pytest.raises(GitHubAuthError):
        fetch_user("bad", http=FakeHTTP(FakeResponse({"message": "Bad credentials"}, status_code=401)))


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def test_login_state_is_one_time_and_expires():
    clock = Clock()
    states = LoginStates(ttl_seconds=600, clock=clock)
    a, b = states.new(), states.new()
    assert a != b and len(a) >= 32
    assert states.consume(a) is True
    assert states.consume(a) is False            # replay is refused
    assert states.consume("forged") is False and states.consume(None) is False
    clock.now += 601
    assert states.consume(b) is False            # expired


def test_session_tokens_map_to_user_expire_and_revoke():
    clock = Clock()
    sessions = SessionStore(ttl_seconds=3600, clock=clock)
    t = sessions.create("octocat")
    assert sessions.username(t) == "octocat"
    assert sessions.username("guess") is None and sessions.username(None) is None
    sessions.revoke(t)
    assert sessions.username(t) is None
    t2 = sessions.create("octocat")
    clock.now += 3601
    assert sessions.username(t2) is None


def test_github_mode_requires_client_credentials():
    bad = replace(Settings(), auth_mode="github", github_client_id="", github_client_secret="")
    assert "GITHUB_CLIENT_ID" in " ".join(bad.validate())
    ok = replace(Settings(), auth_mode="github", github_client_id="id", github_client_secret="secret")
    assert not [p for p in ok.validate() if "GITHUB" in p or "AUTH_MODE" in p]
    assert "AUTH_MODE" in " ".join(replace(Settings(), auth_mode="facebook").validate())
