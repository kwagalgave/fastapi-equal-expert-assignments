"""
Automated tests for the GitHub Gists API.

Run them with:   pytest -v

Two kinds of tests live here:

1. INTEGRATION test  -> really calls GitHub using the example user "octocat".
                        Proves the whole thing works end-to-end.
                        Needs internet. Skip it with:  pytest -m "not integration"

2. UNIT tests        -> replace the GitHub call with a fake one ("mocking"),
                        so they are fast, run offline, and always give the
                        same result. Used to check error handling etc.
"""

import httpx
import pytest
from fastapi.testclient import TestClient  # lets us call the API without starting a real server

from app import main
from app.main import app

# A test "browser" that sends requests straight to our FastAPI app.
client = TestClient(app)


# ---------------------------------------------------------------------------
# Helper for unit tests
# ---------------------------------------------------------------------------

def fake_github(monkeypatch, status_code: int, json_body=None, calls: list | None = None):
    """
    Replace `fetch_gists_from_github` with a fake version for one test.

    `monkeypatch` is a built-in pytest tool that swaps something out
    temporarily and automatically restores it after the test finishes.

    `calls` (optional): a list we append the received arguments to,
    so a test can check what our API sent to "GitHub".
    """
    def _fake_fetch(username, page, per_page):
        if calls is not None:
            calls.append({"username": username, "page": page, "per_page": per_page})
        # Build a real httpx.Response object, just like GitHub would send back.
        return httpx.Response(status_code, json=json_body if json_body is not None else [])

    monkeypatch.setattr(main, "fetch_gists_from_github", _fake_fetch)


# Example of what GitHub returns for one gist (trimmed down).
SAMPLE_GIST = {
    "id": "abc123",
    "description": "Hello world",
    "html_url": "https://gist.github.com/abc123",
    "files": {"hello.py": {"filename": "hello.py"}},
    "created_at": "2020-01-01T00:00:00Z",
    "some_field_we_ignore": "...",
}


# ---------------------------------------------------------------------------
# 1. Integration test (real GitHub)
# ---------------------------------------------------------------------------

@pytest.mark.integration
def test_octocat_returns_public_gists():
    """The example user 'octocat' has public gists, so we expect a non-empty list."""
    response = client.get("/octocat")

    assert response.status_code == 200
    gists = response.json()
    assert isinstance(gists, list)
    assert len(gists) > 0
    # Every gist should have the fields our API promises.
    for gist in gists:
        assert gist["id"]
        assert gist["url"].startswith("https://gist.github.com/")
        assert isinstance(gist["files"], list)


# ---------------------------------------------------------------------------
# 2. Unit tests (fake GitHub)
# ---------------------------------------------------------------------------

def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_gists_are_simplified(monkeypatch):
    """GitHub's big response should be reduced to just the fields we care about."""
    fake_github(monkeypatch, 200, [SAMPLE_GIST])

    response = client.get("/octocat")

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": "abc123",
            "description": "Hello world",
            "url": "https://gist.github.com/abc123",
            "files": ["hello.py"],
            "created_at": "2020-01-01T00:00:00Z",
        }
    ]


def test_no_public_gists_returns_404(monkeypatch):
    fake_github(monkeypatch, 200, [])
    response = client.get("/someone")
    assert response.status_code == 404
    assert response.json() == {"detail": "User not found"}


def test_empty_later_page_returns_empty_list(monkeypatch):
    fake_github(monkeypatch, 200, [])
    response = client.get("/someone?page=2")
    assert response.status_code == 200
    assert response.json() == []


def test_github_error_body_does_not_crash(monkeypatch):
    """On errors GitHub sends a dict, not a list -> must give 502, not crash (500)."""
    fake_github(monkeypatch, 500, {"message": "Server Error"})
    response = client.get("/octocat")
    assert response.status_code == 502


def test_unknown_user_returns_404(monkeypatch):
    fake_github(monkeypatch, 404, {"message": "Not Found"})
    response = client.get("/this-user-does-not-exist")
    assert response.status_code == 404
    assert response.json() == {"detail": "User not found"}


def test_github_error_returns_502(monkeypatch):
    """e.g. GitHub rate limit (403) -> our API reports a bad gateway."""
    fake_github(monkeypatch, 403, {"message": "API rate limit exceeded"})
    response = client.get("/octocat")
    assert response.status_code == 502


def test_github_unreachable_returns_503(monkeypatch):
    """Simulate a network failure (e.g. no internet)."""
    def _broken_fetch(username, page, per_page):
        raise httpx.ConnectError("network down")

    monkeypatch.setattr(main, "fetch_gists_from_github", _broken_fetch)
    response = client.get("/octocat")
    assert response.status_code == 503


def test_pagination_params_are_passed_to_github(monkeypatch):
    calls = []
    fake_github(monkeypatch, 200, [SAMPLE_GIST], calls=calls)

    client.get("/octocat?page=2&per_page=5")

    assert calls == [{"username": "octocat", "page": 2, "per_page": 5}]


def capture_httpx_get(monkeypatch) -> dict:
    """
    Replace `httpx.get` with a fake that records what it was called with,
    so we can test `fetch_gists_from_github` without using the internet.
    """
    captured = {}

    def _fake_get(url, headers, params, timeout):
        captured.update(url=url, headers=headers, params=params, timeout=timeout)
        return httpx.Response(200, json=[])

    monkeypatch.setattr(main.httpx, "get", _fake_get)
    return captured


def test_fetch_calls_correct_github_url_without_token(monkeypatch):
    """Checks the URL, pagination params and headers we send to GitHub."""
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)  # make sure no token is set
    captured = capture_httpx_get(monkeypatch)

    main.fetch_gists_from_github("octocat", page=2, per_page=5)

    assert captured["url"] == "https://api.github.com/users/octocat/gists"
    assert captured["params"] == {"page": 2, "per_page": 5}
    assert captured["headers"]["Accept"] == "application/vnd.github+json"
    assert "Authorization" not in captured["headers"]  # no token -> no auth header
    assert captured["timeout"] == main.REQUEST_TIMEOUT_SECONDS


def test_fetch_sends_token_when_set(monkeypatch):
    """If GITHUB_TOKEN is set, it must be sent in the Authorization header."""
    monkeypatch.setenv("GITHUB_TOKEN", "dummy-token")  # fake token, test only
    captured = capture_httpx_get(monkeypatch)

    main.fetch_gists_from_github("octocat", page=1, per_page=30)

    assert captured["headers"]["Authorization"] == "Bearer dummy-token"


def test_invalid_username_returns_422():
    """Underscores are not allowed in GitHub usernames -> validation error."""
    response = client.get("/bad_name!")
    assert response.status_code == 422


def test_invalid_per_page_returns_422():
    """per_page must be between 1 and 100."""
    response = client.get("/octocat?per_page=500")
    assert response.status_code == 422
