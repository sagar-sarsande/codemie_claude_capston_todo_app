---
name: doc-sync
description: Generate a technical profile page for a repository from a template, using only facts evidenced by repository files, local git information or the generation date. Use for documentation sync.
argument-hint: "[repo-path] [template-path]"
---

Arguments: repository path (default `.`), template path
(default `templates/Technical-App-Manifest-v1.md`).

Runs on demand and in the verify stage. Each run replaces the previous page, so one page is left.

Steps marked **(main session only)** delete files, run commands or write the page. The
`repo-scanner` agent preloads this skill: it does the scan in step 5 and follows the rules below,
and it never does a main session only step.

## Steps

1. **Delete the previous page (main session only).** Before anything else, delete every
   `* - Technical Profile (Auto-Generated).md` file in `docs/generated/`, so that a failed run
   leaves no stale page.
2. **Read the template.** Collect every `{{Placeholder}}`.
3. **Get the git information and the date (main session only).** See "Git information and date".
4. **Check the facts file (main session only).** If `app-facts.toml` exists in the repository
   root, parse it with `tomllib`. `utf-8-sig` accepts the byte-order mark that Windows
   PowerShell writes:
   `python -c "import tomllib; print(tomllib.loads(open('app-facts.toml', encoding='utf-8-sig').read()))"`
   Stop the run with an error naming `app-facts.toml`, and write no page, if the file is not valid
   TOML or any value in it is not text. A missing file is not an error.
5. **Scan the repository** with the `repo-scanner` agent. It returns, for each placeholder, a
   value and its `file:line` sources. Read in this order:
   1. `README.md`, configuration files (`requirements.txt`, `requirements-dev.txt`,
      `pyproject.toml`, `package.json`, `pom.xml`) and `app-facts.toml`;
   2. entry points, CI and container files, and other application code.
6. **Publish (main session only)** to
   `docs/generated/<App Name> - Technical Profile (Auto-Generated).md`, following "Page layout",
   with the Evidence table at the end. The output is a local Markdown page. Confluence publishing
   is out of scope.
7. **Report (main session only)** how many fields were filled and list those marked `Not Found`.

## Strict facts

- A value needs evidence from one of three sources: a repository file, local git information, or
  the generation date. Without it the value is `Not Found`. Nothing is guessed.
- Do not infer cloud provider, owners, criticality or coverage goals.
- Where sources disagree, code and configuration win over `README.md` prose. Cite the source that
  won.
- Environment variables: names only. No value appears anywhere on the page, including a default
  written in code.
- No secret values appear on the page. Never read `.env` or other secret files.
- Do not report pipeline tooling (agents, skills, hooks, pipeline documents) as part of the
  application.

## Scan scope

Scan the application only.

- From `README.md`, use only the "TODO API" section.
- Skip `.claude/`, `.sdlc/`, `.codemie/`, `.env`, `templates/`, `docs/` and `tests/doc_sync/`.
- Skip the pipeline's tool server files: `.mcp.json` and `.env.example`.
- Skip the pipeline documents: `CLAUDE.md`, `requirements.md`, `architecture.md`,
  `design-review.md`, `impl-plan.md`, `code-review.md`, `test-report.md`, `PR_DESCRIPTION.md` and
  `CHANGELOG.md`.
- Skip `.git/`, `.venv/`, `.pytest_cache/` and `__pycache__/`. Their contents are not repository
  files.
- Skip the task database, which holds the user's own text, and coverage data: `*.db`,
  `*.db-journal` and `.coverage`. If `TODO_DB_PATH` names another file inside the repository,
  skip that file too (the main session tells the scan its path, and keeps it off the page).
- Do not skip `README.md` or `app-facts.toml`.

## Where values come from

| Field | Source |
|-------|--------|
| Application Name, Current Version | `title` and `version` declared in the `FastAPI(...)` call in `app/main.py`. A framework default that the code does not declare is not evidence. |
| Description, language version | "TODO API" section of `README.md` |
| Endpoints, API Documentation | Route decorators and `docs_url` in `app/main.py` |
| Code Coverage Goal | `fail_under` in `pyproject.toml` |
| Service Owner, Business Impact, On-Call Rotation, JIRA Board, Maintainers | `app-facts.toml` only, never git authors or any other file |
| Cloud Provider, Infrastructure, Deployment Pipeline | `Not Found`: the repository has no container, cloud or CI files |
| Main Branch, GitHub Repository | Local git information, from the main session |
| Last Updated | Generation date, from the main session |

## Facts file values

The keys are `service_owner`, `business_impact`, `on_call_rotation`, `jira_board` and
`maintainers`. A missing file, a missing key, or an empty or whitespace-only value gives
`Not Found`.

Any other value is written as it is, with two changes so that it cannot break the page layout:
each `|` becomes `\|`, and each line break becomes `<br>`. Its source is the `app-facts.toml` line
that defines the key.

## Git information and date

Run these read-only commands in the repository root.

| Fact | Command | Value | If there is no result |
|------|---------|-------|-----------------------|
| Main Branch | `git branch --list main` | `main`, whichever branch is checked out | `Not Found` |
| GitHub Repository | `git remote`, then `git remote get-url <name>`, preferring `origin` | The URL, cleaned as below | `Not Found` |

Before using a remote URL, remove all user information before the `@` (a user name, password or
token, including a token with no password) and any query string. This applies to `http`, `https`
and `ssh` URLs, including the `user@host:path` form of ssh.

Last Updated is the local date of this run, as `YYYY-MM-DD`.

## Page layout

The page checks in `tests/doc_sync/` parse this layout.

**Heading.** The template's level-1 heading is replaced by
`# <App Name> - Technical Profile (Auto-Generated)`. The same text plus `.md` is the file name.

**Body.** Keep every template section, field label and piece of fixed text. Replace each
placeholder with a value or `Not Found`, so that none remains.

**One line per field.** A value is never wrapped onto a second line. A field with several values
lists them on that line, separated by `; `, for example
`- **Endpoints:** POST /tasks; GET /tasks`.

**Evidence table.** It is the last thing on the page, under the heading `## Evidence`, with
exactly these two columns:

| Field | Source |
|-------|--------|
| Application Name | `app/main.py:12` |
| Dependency List | `requirements.txt:1`; `requirements.txt:2` |
| Main Branch | `git branch --list main` |
| Last Updated | generation date |

The line numbers and fields above only illustrate the layout.

- One row for each field whose value is not `Not Found`, in page order. A `Not Found` field has
  no row.
- `Field` is the template's field label without the bold marks and colon, for example
  `Environment Variables (names only)`.
- `Source` holds one or more sources, separated by `; `. Each source takes one of three forms:
  - `file:line` in backticks: the path from the repository root with `/`, then one line number.
    Cite several lines as several sources, not as a range.
  - a git command in backticks: `git branch --list main` or `git remote get-url <name>`, with the
    real remote name.
  - the words `generation date`, without backticks.
- Each field accepts only its own kind of source, and the page checks enforce it:

  | Field | Accepted source |
  |-------|-----------------|
  | Main Branch | `git branch --list main` |
  | GitHub Repository | `git remote get-url <name>` |
  | Last Updated | generation date |
  | The five facts file fields | the `app-facts.toml:line` that defines the field's key |
  | Every other field | `file:line` in a file inside the scan scope |
