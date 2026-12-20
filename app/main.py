"""
GitHub Gists API
================

A tiny web server built with FastAPI.

What it does:
    When you visit  http://localhost:8080/<username>
    it asks GitHub for that user's PUBLIC gists and returns them as JSON.

GitHub API used (docs: https://docs.github.com/en/rest/gists/gists#list-gists-for-a-user):
    GET https://api.github.com/users/{username}/gists

How a request flows through this file:
    1. A client calls  GET /octocat
    2. FastAPI routes it to the `list_user_gists` function below
    3. That function calls `fetch_gists_from_github`, which talks to GitHub
    4. We simplify GitHub's (large) response and send it back to the client
"""

import os  # used to read environment variables (e.g. an optional GitHub token)

import httpx  # an HTTP client library: lets our code call other web APIs (GitHub)
from fastapi import FastAPI, HTTPException, Path, Query  # FastAPI building blocks

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

# Base address of GitHub's public REST API.
GITHUB_API_URL = "https://api.github.com"

# How many seconds to wait for GitHub before giving up.
# Without a timeout, a slow GitHub could make our server hang forever.
REQUEST_TIMEOUT_SECONDS = 10.0

# GitHub usernames: letters, numbers and hyphens, 1 to 39 characters long.
# We check this up-front so obviously invalid input never reaches GitHub.
USERNAME_PATTERN = r"^[A-Za-z0-9-]{1,39}$"

# Create the FastAPI application object. Uvicorn (the web server) runs this.
# The title/description show up in the auto-generated docs at /docs.
app = FastAPI(
    title="GitHub Gists API",
    description="Returns a list of a GitHub user's public gists.",
    version="1.0.0",
)


# ---------------------------------------------------------------------------
# Helper: talk to GitHub
# ---------------------------------------------------------------------------

def fetch_gists_from_github(username: str, page: int, per_page: int) -> httpx.Response:
    """
    Call GitHub and return its raw response.

    Kept as a separate function so the tests can easily replace ("mock") it
    and run without needing internet access.
    """
    # Headers recommended by GitHub's API docs.
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }

    # OPTIONAL: if a GITHUB_TOKEN environment variable is set, send it.
    # Without a token GitHub allows ~60 requests/hour; with one, ~5000/hour.
    token = os.getenv("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    # Pagination values are passed straight through to GitHub,
    # which supports `page` and `per_page` query parameters natively.
    params = {"page": page, "per_page": per_page}

    url = f"{GITHUB_API_URL}/users/{username}/gists"
    return httpx.get(url, headers=headers, params=params, timeout=REQUEST_TIMEOUT_SECONDS)


def simplify_gist(gist: dict) -> dict:
    """
    GitHub returns a LOT of fields per gist. Keep only the useful ones,
    so our API's response is small and easy to read.
    """
    return {
        "id": gist.get("id"),
        "description": gist.get("description"),
        "url": gist.get("html_url"),  # link to view the gist in a browser
        # `files` is a dictionary keyed by filename; we only need the names.
        "files": list((gist.get("files") or {}).keys()),
        "created_at": gist.get("created_at"),
    }


# ---------------------------------------------------------------------------
# Routes (the URLs our API responds to)
# ---------------------------------------------------------------------------

# IMPORTANT: this route must be declared BEFORE "/{username}".
# FastAPI checks routes in order, and "/{username}" would otherwise
# treat "health" as a GitHub username.
@app.get("/health")
def health() -> dict:
    """Simple check that the server is running (useful for Docker/monitoring)."""
    return {"status": "ok"}


@app.get("/{username}")
def list_user_gists(
    # `Path(...)` describes the {username} part of the URL and validates it.
    # If it doesn't match the pattern, FastAPI automatically returns HTTP 422.
    username: str = Path(..., pattern=USERNAME_PATTERN, description="GitHub username"),
    # `Query(...)` describes optional ?page=..&per_page=.. URL parameters.
    # ge = "greater than or equal", le = "less than or equal".
    page: int = Query(1, ge=1, description="Page number (starts at 1)"),
    per_page: int = Query(30, ge=1, le=100, description="Gists per page (max 100)"),
) -> list[dict]:
    """Return the public gists for the given GitHub user."""

    # Step 1: ask GitHub. If the network fails (no internet, DNS issue,
    # timeout...), reply with 503 "Service Unavailable" instead of crashing.
    try:
        response = fetch_gists_from_github(username, page, per_page)
    except httpx.HTTPError:
        raise HTTPException(status_code=503, detail="Could not reach GitHub")

    # Step 2: check GitHub's status code FIRST, before reading the body.
    # (On errors GitHub sends a dict like {"message": "..."} instead of a
    # list, so reading it as a list of gists would crash.)
    if response.status_code == 404:
        raise HTTPException(status_code=404, detail="User not found")

    if response.status_code != 200:
        # Anything else (e.g. 403 when the rate limit is hit) is a problem
        # on GitHub's side, so we answer 502 "Bad Gateway".
        raise HTTPException(
            status_code=502,
            detail=f"GitHub API error (status {response.status_code})",
        )

    # Step 3: convert JSON text to Python objects and simplify each gist.
    gists = response.json()
    if page == 1 and not gists:
        raise HTTPException(status_code=404, detail="User not found")


    # FastAPI automatically turns the returned list back into JSON for the client.
    return [simplify_gist(gist) for gist in gists]
