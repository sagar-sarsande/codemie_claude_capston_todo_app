# Claude Agentic SDLC Capstone

A Claude Code pipeline that takes a user story to a reviewed PR with a human approving
every stage. It builds a TODO REST API (Python, FastAPI, SQLite), then documents it
automatically.

## Start to end

| | Files |
|---|---|
| **Starts with** | `docs/user-stories.md` (US-1 TODO API, US-2 Documentation Sync), `templates/Technical-App-Manifest-v1.md` |
| **Ends with** | `app/`, `tests/`, `docs/generated/`, `test-report.md`, `PR_DESCRIPTION.md`, `CHANGELOG.md` |

"End" means `pr` is approved, committed on `feature/todo-api`, pushed to GitHub and opened
as a reviewed pull request (`docs/mcp-setup.md`). The pipeline does not merge into `main`.

```mermaid
flowchart TD
    start(["Start: docs/user-stories.md"])
    s1["1. requirements<br/>requirements.md"]
    s2["2. architecture<br/>architecture.md"]
    s3["3. design-review<br/>design-review.md"]
    s4["4. impl-plan<br/>impl-plan.md"]
    s5["5. implementation<br/>app/ and tests/"]
    s6["6. review<br/>code-review.md"]
    s7["7. verify<br/>test-report.md, docs/generated/"]
    s8["8. pr<br/>PR_DESCRIPTION.md, CHANGELOG.md"]
    done(["End: reviewed pull request on GitHub"])

    start --> s1
    s1 -->|APPROVE requirements| s2
    s2 -->|APPROVE architecture| s3
    s3 -->|APPROVE design-review| s4
    s4 -->|APPROVE impl-plan| s5
    s5 -->|APPROVE implementation| s6
    s6 -->|APPROVE review| s7
    s7 -->|APPROVE verify| s8
    s8 -->|APPROVE pr| done

    template["templates/Technical-App-Manifest-v1.md"] -.->|doc-sync skill| s7
```

## Before the first run

- You need Claude Code and `python` on your PATH (the gate hook runs it).
- `main` needs a commit holding the pipeline files, and stage work happens on
  `feature/todo-api`. The orchestrator checks this and asks before creating either.
- If you run single steps instead, do it yourself:

  ```
  git add -A
  git commit -m "Add agentic SDLC pipeline"
  git switch -c feature/todo-api
  ```

## How to run

```mermaid
flowchart LR
    you([You]) --> choice{Whole flow or one step?}
    choice -->|Whole flow| orch["sdlc-orchestrator<br/>/sdlc-run"]
    choice -->|One step| cmd["/sdlc-N-name"]
    orch -->|follows each in order| cmd
    cmd --> agent["Stage agent"]
    agent --> output["Stage output"]
    output --> gate{{"You type APPROVE stage"}}
```

### Whole flow

From a terminal in this folder:

```
claude --agent sdlc-orchestrator
```

then type `start`. In a session that is already open, run `/sdlc-run` instead.

One launch covers all 8 stages, but it still stops at each one for your answers and
approval. Typing `APPROVE <stage>` records the approval, commits and starts the next
stage. To resume later, launch it again: it continues at the first unapproved stage.

### Single step

Start `claude` and run the command for the stage you want:

| Command | Agent | Output |
|---------|-------|--------|
| `/sdlc-1-requirements` | requirements-analyst | `requirements.md` |
| `/sdlc-2-architecture` | architect | `architecture.md` |
| `/sdlc-3-design-review` | design-reviewer | `design-review.md` |
| `/sdlc-4-plan` | planner | `impl-plan.md` |
| `/sdlc-5-implement [task IDs]` | implementer | `app/`, `tests/` |
| `/sdlc-6-review` | code-reviewer | `code-review.md` |
| `/sdlc-7-verify` | verifier | `test-report.md`, `docs/generated/` |
| `/sdlc-8-pr` | pr-author | `PR_DESCRIPTION.md`, `CHANGELOG.md` |

Use the command rather than calling the agent directly. The command asks you the
questions and requests the approval, which the agent cannot do on its own. A step only
runs once the stages before it are approved.

`/sdlc-status` shows progress at any time.

## What happens in one stage

```mermaid
sequenceDiagram
    actor H as You
    participant M as Main session
    participant A as Stage agent
    participant G as Gate hook

    H->>M: Run a stage
    M->>A: Do the stage work
    A-->>M: Output and open questions
    M->>H: Questions and summary
    loop Until you are satisfied
        H->>M: Answers or changes
        M->>A: Revise
    end
    H->>G: APPROVE stage
    G->>G: Record approval and document hashes
    G-->>M: Approval recorded
    M->>M: Commit
```

Only a message you type, containing `APPROVE <stage>` and nothing else, records an
approval.

## What the gate enforces

- Later-stage files cannot be written until earlier stages are approved.
- Editing an approved document blocks later work until it is approved again.
- Re-approving a changed document clears the approvals of all later stages.
- Claude's file and shell tools are blocked from changing the approval record and the hook.
- Common secret formats are rejected on write.

It is a guardrail, not a sandbox: a shell command can still write other files.

## Copilot feature mapping

| Capstone (Copilot) | Here (Claude Code) |
|--------------------|--------------------|
| Instructions | `CLAUDE.md`, `.claude/rules/` |
| Prompts | `.claude/commands/` |
| Agents | `.claude/agents/` |
| Skills | `.claude/skills/` |
| Hooks | `.claude/settings.json`, `.claude/hooks/sdlc.py` |

## TODO API

TODO API is a REST API for keeping a list of tasks, built with Python, FastAPI and SQLite.
Clients can create, list, read, update and delete tasks, each with a title, description,
status, priority and due date. It is a single-user service with no login, meant to be used
only from the machine it runs on.

It needs Python 3.11 or later.

### Set up

The commands below are for Windows PowerShell, run from the repository root:

```
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If activation is blocked, skip the second line and type `.venv\Scripts\python.exe` in place of
`python` in this and every later command.

### Run

```
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The API is then at `http://127.0.0.1:8000`; `GET /tasks` lists the tasks. Interactive API
documentation is at `http://127.0.0.1:8000/docs` (that page loads its scripts from a public
CDN). Press Ctrl+C to stop the service.

**Do not change `--host`.** The API has no login, and listening on `127.0.0.1` is what keeps
other machines out. With another address, such as `0.0.0.0`, they can read and change your
tasks: the API's `Host` header check does not stop them.

### Database file

The `TODO_DB_PATH` environment variable sets the SQLite database file. If it is unset or
empty, the service uses `todo.db` in the directory it is started from. The file is created if
it is missing, but its folder must already exist. To use another file, set the variable before
starting the service, for example `$env:TODO_DB_PATH = "$HOME\my-tasks.db"`.

### Test

```
python -m pip install -r requirements-dev.txt
python -m pytest
```

This runs the API tests and fails if they cover less than 85% of `app/`. The tests use
temporary database files, not yours.

## Jira, Confluence and GitHub

Stage 1 can start from a Jira key or a Confluence page title listed under `## Input` in
`docs/user-stories.md`. See `docs/mcp-setup.md`.
