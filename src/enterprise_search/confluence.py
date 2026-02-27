"""Confluence REST API client supporting both Server and Data Center deployments."""

from __future__ import annotations

import os
import re
from typing import Any

import httpx


def _client() -> httpx.AsyncClient:
    base_url = os.environ["CONFLUENCE_URL"].rstrip("/")
    username = os.environ["CONFLUENCE_USERNAME"]
    token = os.environ["CONFLUENCE_API_TOKEN"]
    verify_ssl = os.environ.get("VERIFY_SSL", "true").lower() != "false"
    return httpx.AsyncClient(
        base_url=base_url,
        auth=(username, token),
        verify=verify_ssl,
        timeout=15.0,
        headers={"Accept": "application/json"},
    )


def _strip_html(html: str) -> str:
    """Remove HTML tags and decode common entities."""
    text = re.sub(r"<[^>]+>", " ", html)
    text = (
        text.replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", '"')
        .replace("&#39;", "'")
        .replace("&nbsp;", " ")
    )
    return re.sub(r"\s{2,}", " ", text).strip()


def _format_result(item: dict[str, Any], base_url: str) -> dict[str, str]:
    space = item.get("space", {}).get("key", "")
    title = item.get("title", "Untitled")
    page_id = item.get("id", "")
    url = f"{base_url}/pages/viewpage.action?pageId={page_id}"

    excerpt = ""
    if "excerpt" in item:
        excerpt = _strip_html(item["excerpt"])
    elif "body" in item:
        storage = item["body"].get("storage", {}).get("value", "")
        excerpt = _strip_html(storage)[:300]

    return {
        "source": "confluence",
        "id": page_id,
        "title": title,
        "space": space,
        "url": url,
        "excerpt": excerpt,
    }


async def search_confluence(query: str, space: str | None = None, limit: int = 10) -> list[dict[str, str]]:
    """
    Search Confluence using CQL full-text search.

    Args:
        query: Natural language search query.
        space: Optional Confluence space key to restrict results.
        limit: Maximum number of results (default 10).

    Returns:
        List of result dicts with keys: source, id, title, space, url, excerpt.
    """
    cql_parts = [f'text ~ "{query}" AND type = page']
    if space:
        cql_parts.append(f'AND space = "{space}"')
    cql = " ".join(cql_parts) + " ORDER BY lastmodified DESC"

    base_url = os.environ["CONFLUENCE_URL"].rstrip("/")

    async with _client() as client:
        resp = await client.get(
            "/rest/api/content/search",
            params={
                "cql": cql,
                "limit": limit,
                "expand": "space,excerpt,metadata.labels",
            },
        )
        resp.raise_for_status()
        data = resp.json()

    results = data.get("results", [])
    return [_format_result(item, base_url) for item in results]


async def get_confluence_page(page_id: str) -> dict[str, str]:
    """
    Fetch the full content of a Confluence page by its ID.

    Args:
        page_id: The numeric Confluence page ID.

    Returns:
        Dict with keys: source, id, title, space, url, body (plain text).
    """
    base_url = os.environ["CONFLUENCE_URL"].rstrip("/")

    async with _client() as client:
        resp = await client.get(
            f"/rest/api/content/{page_id}",
            params={"expand": "body.storage,space,version,ancestors"},
        )
        resp.raise_for_status()
        item = resp.json()

    storage_value = item.get("body", {}).get("storage", {}).get("value", "")
    body_text = _strip_html(storage_value)

    return {
        "source": "confluence",
        "id": page_id,
        "title": item.get("title", "Untitled"),
        "space": item.get("space", {}).get("key", ""),
        "url": f"{base_url}/pages/viewpage.action?pageId={page_id}",
        "body": body_text,
    }
