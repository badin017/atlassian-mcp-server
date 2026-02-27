# Enterprise MCP Server for VS Code Copilot

A [Model Context Protocol](https://modelcontextprotocol.io) (MCP) server that gives GitHub Copilot in VS Code direct access to your internal Confluence, Jira, and GitHub Enterprise. When you ask Copilot a question, it searches these sources first before falling back to its own knowledge.

## What It Does

- **`search_enterprise`** — parallel search across all three sources at once
- **`search_confluence`** — CQL-powered full-text search across Confluence pages
- **`get_confluence_page`** — fetch the full content of a specific page
- **`search_jira`** — JQL-powered issue search (title, description, comments)
- **`get_jira_issue`** — fetch full issue details including comments and status
- **`search_github`** — search code, issues, and pull requests across your GitHub org

## Requirements

- Python 3.10+ (Python 3.13 recommended — use `python3.13` if your system default is older)
- VS Code 1.99+ with GitHub Copilot Chat extension
- Access to your company's Confluence, Jira, and/or GitHub Enterprise

## Setup

### 1. Install dependencies

```bash
cd confluent-mcp
# Use python3.13 (or any Python >=3.10) — the mcp package requires it
python3.13 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure credentials

```bash
cp .env.example .env
```

Edit `.env` with your actual internal URLs and credentials:

```
CONFLUENCE_URL=https://confluence.yourcompany.internal
CONFLUENCE_USERNAME=your.name@company.com
CONFLUENCE_API_TOKEN=your_token_or_password

JIRA_URL=https://jira.yourcompany.internal
JIRA_USERNAME=your.name@company.com
JIRA_API_TOKEN=your_token_or_password

GITHUB_URL=https://github.yourcompany.internal
GITHUB_TOKEN=your_pat
GITHUB_ORG=your-org-name
```

**For Confluence/Jira Server (older on-prem):** use your regular password as the token.  
**For Confluence/Jira Data Center with API tokens enabled:** generate a token in your Atlassian profile settings.  
**For GitHub Enterprise Server:** create a Personal Access Token with `repo`, `read:org`, and `read:user` scopes.

> If your internal servers use self-signed TLS certificates, set `VERIFY_SSL=false` in `.env`.

### 3. Test the server

```bash
python -m enterprise_search.server
```

You should see the FastMCP server start and list its tools.

### 4. Connect to VS Code Copilot

The `.vscode/mcp.json` file is already configured. Open this project in VS Code and it will automatically detect the server.

Restart VS Code, open Copilot Chat, and switch to **Agent mode**. You should see the `enterprise-search` server listed in the tools panel.

## How to Use

In Copilot Chat (Agent mode), just ask naturally:

> "How does our authentication service work?"
> "Find the Jira issue about the payment gateway timeout"
> "Show me examples of how we use the `UserService` class"

Copilot will automatically call `search_enterprise` and cite internal results before answering.

## Troubleshooting

| Problem | Solution |
|---|---|
| Server not appearing in Copilot | Check VS Code Output > MCP for errors; ensure `.venv` is activated |
| SSL errors | Set `VERIFY_SSL=false` in `.env` for self-signed certs |
| 401 Unauthorized | Verify username + token in `.env`; test with `curl` |
| No results from GitHub | Ensure PAT has `repo` and `read:org` scopes |
| Confluence returns HTML | The server strips HTML automatically; verify `CONFLUENCE_URL` has no trailing slash |
