# Agentic SDLC: TODO API + Automated Documentation Sync

The pipeline builds a TODO REST API (Python, FastAPI, SQLite), then the Doc Sync
agents scan it and generate its technical profile. Stories: `docs/user-stories.md`.
Its `## Input` list names what stage 1 works on: stories, Jira keys or Confluence page
titles. Tool servers are in `.mcp.json`; setup is in `docs/mcp-setup.md`.

## HITL rule (mandatory)

Work moves through 8 stages. Each ends with the human reviewing the output.

| # | Stage            | Command                | Agent                | Output |
|---|------------------|------------------------|----------------------|--------|
| 1 | requirements     | `/sdlc-1-requirements` | requirements-analyst | `requirements.md` |
| 2 | architecture     | `/sdlc-2-architecture` | architect            | `architecture.md` |
| 3 | design-review    | `/sdlc-3-design-review`| design-reviewer      | `design-review.md` |
| 4 | impl-plan        | `/sdlc-4-plan`         | planner              | `impl-plan.md` |
| 5 | implementation   | `/sdlc-5-implement`    | implementer          | `app/`, `tests/` |
| 6 | review           | `/sdlc-6-review`       | code-reviewer        | `code-review.md` |
| 7 | verify           | `/sdlc-7-verify`       | verifier             | `test-report.md`, `docs/generated/` |
| 8 | pr               | `/sdlc-8-pr`           | pr-author            | `PR_DESCRIPTION.md`, `CHANGELOG.md`, GitHub PR |

- Finish a stage by summarising what to review, then STOP and ask the human to type
  `APPROVE <stage>`. Do not start the next stage in the same turn.
- Never record, edit or simulate an approval. The hook in `.claude/hooks/sdlc.py`
  records it from the human's own message.
- "Looks good" or a question-dialog answer is not an approval. Ask for the exact command.
- If the gate blocks you, say so. Do not write the file through another tool.
- When a decision is the human's (scope, behaviour, trade-off), ask; do not assume.
- Subagents cannot question the human. They return open questions and the main
  session asks them.

## Git

- `main` holds the pipeline; feature work happens on `feature/todo-api`.
- Commit a stage's output after it is approved, including `.sdlc/approvals.json`.
- After `pr` is approved, stage 8 pushes `feature/todo-api` to `origin` and uses the `github`
  MCP server to open a PR into `main` and review it. The PR body is `PR_DESCRIPTION.md`.
  Never force-push, approve the PR or merge it.

## Facts

Never guess. Anything not evidenced by a file in the repository is written as `Not Found`.
Jira and Confluence content counts once stage 1 has copied it into `requirements.md`.
Exception: the generated profile page may also use local git information and its
generation date.
