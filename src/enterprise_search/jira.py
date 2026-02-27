"""Jira REST API client supporting both Server and Data Center deployments."""

from __future__ import annotations

import os
from typing import Any

import httpx


def _client() -> httpx.AsyncClient:
    base_url = os.environ["JIRA_URL"].rstrip("/")
    username = os.environ["JIRA_USERNAME"]
    token = os.environ["JIRA_API_TOKEN"]
    verify_ssl = os.environ.get("VERIFY_SSL", "true").lower() != "false"
    return httpx.AsyncClient(
        base_url=base_url,
        auth=(username, token),
        verify=verify_ssl,
        timeout=15.0,
        headers={"Accept": "application/json"},
    )


def _format_issue(issue: dict[str, Any], base_url: str) -> dict[str, str]:
    fields = issue.get("fields", {})
    key = issue.get("key", "")
    summary = fields.get("summary", "No summary")
    status = fields.get("status", {}).get("name", "Unknown")
    assignee_obj = fields.get("assignee") or {}
    assignee = assignee_obj.get("displayName", "Unassigned")
    issue_type = fields.get("issuetype", {}).get("name", "")
    priority = fields.get("priority", {}).get("name", "") if fields.get("priority") else ""

    description = fields.get("description") or ""
    snippet = description[:300].replace("\n", " ") if description else ""

    url = f"{base_url}/browse/{key}"

    return {
        "source": "jira",
        "key": key,
        "title": summary,
        "status": status,
        "assignee": assignee,
        "type": issue_type,
        "priority": priority,
        "url": url,
        "excerpt": snippet,
    }


async def search_jira(query: str, project: str | None = None, limit: int = 10) -> list[dict[str, str]]:
    """
    Search Jira issues using JQL full-text search.

    Args:
        query: Natural language search query.
        project: Optional Jira project key to restrict results (e.g. "MYPROJ").
        limit: Maximum number of results (default 10).

    Returns:
        List of result dicts with keys: source, key, title, status, assignee,
        type, priority, url, excerpt.
    """
    jql_parts = [f'text ~ "{query}"']
    if project:
        jql_parts.append(f'AND project = "{project}"')
    jql = " ".join(jql_parts) + " ORDER BY updated DESC"

    base_url = os.environ["JIRA_URL"].rstrip("/")

    async with _client() as client:
        resp = await client.get(
            "/rest/api/2/search",
            params={
                "jql": jql,
                "maxResults": limit,
                "fields": "summary,status,assignee,issuetype,priority,description,comment",
            },
        )
        resp.raise_for_status()
        data = resp.json()

    issues = data.get("issues", [])
    return [_format_issue(issue, base_url) for issue in issues]


async def get_jira_issue(issue_key: str) -> dict[str, Any]:
    """
    Fetch full details of a Jira issue including all comments.

    Args:
        issue_key: The Jira issue key, e.g. "PROJ-123".

    Returns:
        Dict with keys: source, key, title, status, assignee, type, priority,
        url, description, comments (list of {author, body, created}).
    """
    base_url = os.environ["JIRA_URL"].rstrip("/")

    async with _client() as client:
        resp = await client.get(
            f"/rest/api/2/issue/{issue_key}",
            params={
                "fields": "summary,status,assignee,issuetype,priority,description,comment,labels,fixVersions,components",
            },
        )
        resp.raise_for_status()
        issue = resp.json()

    fields = issue.get("fields", {})
    comments_data = fields.get("comment", {}).get("comments", [])
    comments = [
        {
            "author": (c.get("author") or {}).get("displayName", "Unknown"),
            "body": c.get("body", ""),
            "created": c.get("created", ""),
        }
        for c in comments_data
    ]

    result = _format_issue(issue, base_url)
    result["description"] = fields.get("description") or ""
    result["comments"] = comments  # type: ignore[assignment]
    result["labels"] = ", ".join(fields.get("labels") or [])
    result["components"] = ", ".join(
        c.get("name", "") for c in (fields.get("components") or [])
    )

    return result
