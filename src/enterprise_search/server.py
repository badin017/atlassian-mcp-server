"""Enterprise MCP server — exposes Confluence, Jira, and GitHub as Copilot tools."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

# Load .env from the project root (two levels up from this file: src/enterprise_search/ → project root)
try:
    from dotenv import load_dotenv

    _env_path = Path(__file__).parent.parent.parent / ".env"
    load_dotenv(dotenv_path=_env_path)
except ImportError:
    pass

from mcp.server.fastmcp import FastMCP

from .confluence import get_confluence_page, search_confluence
from .github_search import get_github_file, search_github
from .jira import get_jira_issue, search_jira

mcp = FastMCP(
    name="enterprise-search",
    instructions=(
        "Use these tools to search internal company knowledge before answering. "
        "Always call search_enterprise first for any technical question that could "
        "be documented in Confluence, tracked in Jira, or found in GitHub."
    ),
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _is_configured(env_var: str) -> bool:
    return bool(os.environ.get(env_var))


def _results_to_markdown(results: list[dict[str, Any]]) -> str:
    if not results:
        return "_No results found._"
    lines: list[str] = []
    for r in results:
        source = r.get("source", "")
        title = r.get("title", r.get("key", "Untitled"))
        url = r.get("url", "")
        excerpt = r.get("excerpt", "")

        if source == "confluence":
            icon = "📄"
            meta = f"Space: {r.get('space', '')}"
        elif source == "jira":
            icon = "🎫"
            meta = f"{r.get('key', '')} · {r.get('status', '')} · {r.get('type', '')}"
        elif source == "github_code":
            icon = "💻"
            meta = f"{r.get('repo', '')} · {r.get('path', '')}"
        elif source == "github_issue":
            icon = "🐛"
            meta = f"{r.get('repo', '')} · #{r.get('number', '')} · {r.get('state', '')}"
        elif source == "github_pr":
            icon = "🔀"
            meta = f"{r.get('repo', '')} · #{r.get('number', '')} · {r.get('state', '')}"
        else:
            icon = "🔗"
            meta = ""

        lines.append(f"### {icon} [{title}]({url})")
        if meta:
            lines.append(f"_{meta}_")
        if excerpt:
            lines.append(f"\n{excerpt}")
        lines.append("")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

@mcp.tool()
async def search_enterprise(
    query: str,
    sources: str = "all",
) -> str:
    """
    Search all configured enterprise sources (Confluence, Jira, GitHub) in parallel.
    This is the primary tool — call it first before answering any technical question.

    Args:
        query: The search query. Use the user's original question or key terms from it.
        sources: Comma-separated list of sources to search: "confluence", "jira", "github",
                 or "all" (default). Example: "confluence,jira" to skip GitHub.

    Returns:
        Markdown-formatted list of results grouped by source, with titles, links, and excerpts.
    """
    source_list = [s.strip().lower() for s in sources.split(",")] if sources != "all" else ["confluence", "jira", "github"]

    tasks: list[asyncio.Task[list[dict[str, Any]]]] = []
    labels: list[str] = []

    async def safe_search(coro: Any, label: str) -> list[dict[str, Any]]:
        try:
            return await coro  # type: ignore[no-any-return]
        except Exception as exc:
            return [{"source": label, "title": f"Error: {exc}", "url": "", "excerpt": ""}]

    async with asyncio.TaskGroup() as tg:
        if "confluence" in source_list and _is_configured("CONFLUENCE_URL"):
            t = tg.create_task(safe_search(search_confluence(query), "confluence"))
            tasks.append(t)
            labels.append("confluence")
        if "jira" in source_list and _is_configured("JIRA_URL"):
            t = tg.create_task(safe_search(search_jira(query), "jira"))
            tasks.append(t)
            labels.append("jira")
        if "github" in source_list and _is_configured("GITHUB_URL"):
            t = tg.create_task(safe_search(search_github(query), "github"))
            tasks.append(t)
            labels.append("github")

    if not tasks:
        return "_No enterprise sources are configured. Set CONFLUENCE_URL, JIRA_URL, and/or GITHUB_URL in .env._"

    all_results: list[dict[str, Any]] = []
    for task in tasks:
        all_results.extend(task.result())

    if not all_results:
        return "_No results found across enterprise sources._"

    header = f"## Enterprise search results for: `{query}`\n\n"
    return header + _results_to_markdown(all_results)


@mcp.tool()
async def search_confluence_pages(
    query: str,
    space: str = "",
) -> str:
    """
    Search Confluence pages using CQL full-text search.

    Args:
        query: Keywords or phrase to search for in page content and titles.
        space: Optional Confluence space key to narrow results (e.g. "ENG", "OPS").

    Returns:
        Markdown-formatted list of matching pages with titles, space, URLs, and excerpts.
    """
    results = await search_confluence(query, space=space or None)
    return f"## Confluence results for: `{query}`\n\n" + _results_to_markdown(results)


@mcp.tool()
async def get_confluence_page_content(page_id: str) -> str:
    """
    Fetch the full text content of a specific Confluence page.

    Args:
        page_id: The numeric Confluence page ID (visible in the page URL as ?pageId=XXXXX).

    Returns:
        Full page content as plain text, with title and URL.
    """
    page = await get_confluence_page(page_id)
    return (
        f"# {page['title']}\n"
        f"**Space:** {page['space']}  \n"
        f"**URL:** {page['url']}\n\n"
        f"{page['body']}"
    )


@mcp.tool()
async def search_jira_issues(
    query: str,
    project: str = "",
) -> str:
    """
    Search Jira issues using JQL full-text search across summary, description, and comments.

    Args:
        query: Keywords or phrase to search for in issue content.
        project: Optional Jira project key to narrow results (e.g. "PLATFORM", "INFRA").

    Returns:
        Markdown-formatted list of matching issues with keys, status, assignee, and excerpts.
    """
    results = await search_jira(query, project=project or None)
    return f"## Jira results for: `{query}`\n\n" + _results_to_markdown(results)


@mcp.tool()
async def get_jira_issue_detail(issue_key: str) -> str:
    """
    Fetch complete details of a Jira issue including description and all comments.

    Args:
        issue_key: The Jira issue key, e.g. "PROJ-123".

    Returns:
        Full issue details as formatted text with status, assignee, description, and comments.
    """
    issue = await get_jira_issue(issue_key)
    lines = [
        f"# {issue['key']}: {issue['title']}",
        f"**Status:** {issue['status']}  ",
        f"**Type:** {issue['type']}  ",
        f"**Assignee:** {issue['assignee']}  ",
        f"**Priority:** {issue['priority']}  ",
    ]
    if issue.get("labels"):
        lines.append(f"**Labels:** {issue['labels']}  ")
    if issue.get("components"):
        lines.append(f"**Components:** {issue['components']}  ")
    lines.append(f"**URL:** {issue['url']}\n")

    if issue.get("description"):
        lines.append("## Description\n")
        lines.append(str(issue["description"]))

    comments = issue.get("comments", [])
    if comments:
        lines.append(f"\n## Comments ({len(comments)})\n")
        for c in comments:
            lines.append(f"**{c['author']}** _{c['created']}_")
            lines.append(str(c["body"]))
            lines.append("")

    return "\n".join(lines)


@mcp.tool()
async def search_github_enterprise(
    query: str,
    repo: str = "",
) -> str:
    """
    Search GitHub Enterprise for code, issues, and pull requests across the organisation.

    Args:
        query: Keywords, function names, error messages, or any search terms.
        repo: Optional repository name (without org prefix) to restrict the search.
              Example: "payments-service". Searches the entire org if empty.

    Returns:
        Markdown-formatted list of matching code files, issues, and PRs with links.
    """
    results = await search_github(query, repo=repo or None)
    return f"## GitHub results for: `{query}`\n\n" + _results_to_markdown(results)


@mcp.tool()
async def get_github_file_content(repo: str, path: str, ref: str = "HEAD") -> str:
    """
    Fetch the raw source code of a file from a GitHub repository.

    Args:
        repo: Repository full name including org, e.g. "my-org/payments-service".
        path: File path within the repository, e.g. "src/main/app.py".
        ref: Branch name, tag, or commit SHA to read from (default: HEAD/main).

    Returns:
        File content as plain text with repository, path, and URL metadata.
    """
    file = await get_github_file(repo, path, ref=ref)
    return (
        f"# `{file['path']}`\n"
        f"**Repo:** {file['repo']}  \n"
        f"**URL:** {file['url']}\n\n"
        f"```\n{file['content']}\n```"
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    mcp.run()
