# Copilot Instructions — Enterprise Knowledge First

You have access to an `enterprise-search` MCP server that can search our internal
Confluence, Jira, and GitHub Enterprise instances. **Always call `search_enterprise`
before answering any technical question.**

## When to search enterprise sources first

Search enterprise sources before answering questions about:

- System architecture, service design, or infrastructure decisions
- Internal APIs, SDKs, libraries, or shared components
- Company processes, runbooks, playbooks, or operational procedures
- Incident history, post-mortems, or known issues
- Project requirements, acceptance criteria, or feature specifications
- Technical decisions, ADRs (Architecture Decision Records), or design docs
- Onboarding guides, team conventions, or coding standards
- Any acronym, service name, or concept that sounds company-specific

## Tool usage guidance

| Tool | When to use |
|---|---|
| `search_enterprise` | Default — searches Confluence + Jira + GitHub in parallel |
| `search_confluence_pages` | When you only need wiki/documentation |
| `get_confluence_page_content` | After finding a page, to read its full content |
| `search_jira_issues` | When looking for bugs, tasks, or project tracking |
| `get_jira_issue_detail` | After finding an issue, to read full description + comments |
| `search_github_enterprise` | When looking for code examples, open PRs, or GitHub issues |
| `get_github_file_content` | After finding a code file, to read its full source |

## Behaviour rules

1. Call `search_enterprise` first. Do not answer from training knowledge alone if the topic
   could plausibly be covered in internal documentation.
2. If `search_enterprise` returns results, **cite them** in your answer (title + link).
3. If no results are found, state that no internal documentation was found and then
   answer using your general knowledge, making clear what the source is.
4. When a search returns a Confluence page or GitHub file that is relevant, follow up with
   `get_confluence_page_content` or `get_github_file_content` to read the full content
   before answering.
5. Never fabricate internal URLs, ticket numbers, or page IDs.
