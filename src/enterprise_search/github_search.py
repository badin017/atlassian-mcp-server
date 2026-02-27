"""GitHub Enterprise Server REST API client for code, issues, and PR search."""

from __future__ import annotations

import os
from typing import Any

import httpx


def _client() -> httpx.AsyncClient:
    github_url = os.environ["GITHUB_URL"].rstrip("/")
    token = os.environ["GITHUB_TOKEN"]
    verify_ssl = os.environ.get("VERIFY_SSL", "true").lower() != "false"
    # GitHub Enterprise Server exposes the REST API at /api/v3
    base_url = f"{github_url}/api/v3"
    return httpx.AsyncClient(
        base_url=base_url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        verify=verify_ssl,
        timeout=15.0,
    )


def _org() -> str:
    return os.environ["GITHUB_ORG"]


def _base_url() -> str:
    return os.environ["GITHUB_URL"].rstrip("/")


def _format_code_result(item: dict[str, Any]) -> dict[str, str]:
    repo = item.get("repository", {})
    return {
        "source": "github_code",
        "title": item.get("name", ""),
        "repo": repo.get("full_name", ""),
        "path": item.get("path", ""),
        "url": item.get("html_url", ""),
        "excerpt": "",  # Code search API returns file name/path only; content fetched separately
    }


def _format_issue_result(item: dict[str, Any]) -> dict[str, str]:
    is_pr = "pull_request" in item
    return {
        "source": "github_pr" if is_pr else "github_issue",
        "title": item.get("title", ""),
        "number": str(item.get("number", "")),
        "state": item.get("state", ""),
        "url": item.get("html_url", ""),
        "repo": item.get("repository_url", "").split("/repos/")[-1] if item.get("repository_url") else "",
        "excerpt": (item.get("body") or "")[:300].replace("\n", " "),
    }


async def search_github(
    query: str,
    repo: str | None = None,
    limit: int = 10,
) -> list[dict[str, str]]:
    """
    Search GitHub Enterprise for code, issues, and pull requests in parallel.

    Args:
        query: Natural language / keyword search query.
        repo: Optional repository name (e.g. "my-service") to restrict results.
              Searches across the configured org if not provided.
        limit: Max results per category (code, issues, PRs); default 10 each.

    Returns:
        Combined list of result dicts. Each dict has at minimum:
        source, title, url, excerpt. Code results also have repo and path.
        Issue/PR results also have number, state, and repo.
    """
    import asyncio

    org = _org()
    scope = f"repo:{org}/{repo}" if repo else f"org:{org}"

    code_query = f"{query} {scope}"
    issue_query = f"{query} {scope} is:issue"
    pr_query = f"{query} {scope} is:pr"

    async with _client() as client:
        code_task = client.get(
            "/search/code",
            params={"q": code_query, "per_page": limit},
        )
        issue_task = client.get(
            "/search/issues",
            params={"q": issue_query, "per_page": limit, "sort": "updated"},
        )
        pr_task = client.get(
            "/search/issues",
            params={"q": pr_query, "per_page": limit, "sort": "updated"},
        )

        code_resp, issue_resp, pr_resp = await asyncio.gather(
            code_task, issue_task, pr_task, return_exceptions=True
        )

    results: list[dict[str, str]] = []

    if not isinstance(code_resp, Exception):
        try:
            code_resp.raise_for_status()
            for item in code_resp.json().get("items", []):
                results.append(_format_code_result(item))
        except Exception:
            pass

    if not isinstance(issue_resp, Exception):
        try:
            issue_resp.raise_for_status()
            for item in issue_resp.json().get("items", []):
                results.append(_format_issue_result(item))
        except Exception:
            pass

    if not isinstance(pr_resp, Exception):
        try:
            pr_resp.raise_for_status()
            for item in pr_resp.json().get("items", []):
                results.append(_format_issue_result(item))
        except Exception:
            pass

    return results


async def get_github_file(repo: str, path: str, ref: str = "HEAD") -> dict[str, str]:
    """
    Fetch the raw content of a file from a GitHub repository.

    Args:
        repo: Repository full name, e.g. "my-org/my-service".
        path: File path within the repo.
        ref: Branch, tag, or commit SHA (default "HEAD").

    Returns:
        Dict with keys: source, repo, path, url, content.
    """
    import base64

    base = _base_url()
    async with _client() as client:
        resp = await client.get(f"/repos/{repo}/contents/{path}", params={"ref": ref})
        resp.raise_for_status()
        data = resp.json()

    raw_content = data.get("content", "")
    try:
        content = base64.b64decode(raw_content).decode("utf-8", errors="replace")
    except Exception:
        content = raw_content

    return {
        "source": "github_file",
        "repo": repo,
        "path": path,
        "url": data.get("html_url", f"{base}/{repo}/blob/{ref}/{path}"),
        "content": content,
    }
