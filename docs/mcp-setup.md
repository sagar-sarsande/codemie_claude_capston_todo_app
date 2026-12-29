# Tool servers (MCP)

`.mcp.json` defines two servers for this project.

| Server | Used for | Credentials come from |
|--------|----------|-----------------------|
| `kb_confluence` | Jira issues and Confluence pages (the `mcp-atlassian` package, run with `uvx`) | `.env` |
| `github` | GitHub's hosted server: stage 8 opens and reviews the pull request | the `GITHUB_PAT` environment variable |

## Set up

The commands are for Windows PowerShell, run from the repository root. You need
[`uv`](https://docs.astral.sh/uv/), which provides `uvx`.

1. Create `.env` and fill in your Jira and Confluence details:

   ```
   Copy-Item .env.example .env
   ```

   Without `.env` the `kb_confluence` server does not start.

2. Create a GitHub personal access token, then save it for your user account:

   ```
   [Environment]::SetEnvironmentVariable('GITHUB_PAT', '<your token>', 'User')
   ```

   `.mcp.json` cannot read it from `.env`. Open a new terminal (or restart the IDE) so
   that Claude Code sees it.

3. Start `claude` in this folder, approve the two project servers when asked, and run
   `/mcp` to check that both are connected.

Never write a token into `.mcp.json`: it is committed.

## Give stage 1 its input

Add a line under `## Input` in `docs/user-stories.md`:

```
- Jira: ABC-123
- Confluence: Page title
```

Then run `/sdlc-1-requirements` (or `/sdlc-run`). Stage 1 reads the item, asks you its
open questions and writes `requirements.md`, including a copy of the source text. That
copy is committed with the repository.

If requirements were already approved, approving the changed version clears the approvals
of all later stages, and they are run again.

## Push, pull request and review (stage 8)

You need a GitHub repository. Either add it yourself, or give it to stage 8 when it asks:

```
git remote add origin https://github.com/<owner>/<repo>.git
```

An empty repository works best. A `main` that shares no history with the local one (for
example a repository created with a README) cannot take the pull request.

After you type `APPROVE pr`, stage 8:

1. pushes `main` (only if the repository has none) and `feature/todo-api` with `git push`.
   Git signs in with your own Git credentials, not `GITHUB_PAT`;
2. opens or updates the pull request with the `github` server, using `PR_DESCRIPTION.md`;
3. posts a review on it as comments. GitHub does not let an author approve their own pull
   request, so approving and merging stay with you or a teammate.

For a fine-grained token on that repository, "Pull requests: read and write" and
"Contents: read-only" are enough for these steps.

## Access

- `READ_ONLY_MODE=true` in `.env` keeps the Atlassian server from changing anything.
- The `github` server can do whatever your token allows. Give it only the access you need.
- The stage gate does not cover MCP tools. Claude Code's permission prompts do.
