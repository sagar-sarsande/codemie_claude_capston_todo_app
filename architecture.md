# Architecture

Design for the approved `requirements.md`. `FR-n`, `NFR-n`, `A-n` and `D-n` refer to that file.
`C-n` marks a check for the implementation stage (section 9), and `OQ-n` a question the human
answered (section 10). `DR-n` marks a change from the design review in `design-review.md`.

## 1. Overview

There are two separate parts:

- **TODO API:** one Python process with three modules (`main`, `schemas`, `store`) and one
  SQLite file.
- **Doc Sync:** the existing `doc-sync` skill and `repo-scanner` agent, with corrected
  instructions and a facts file. It adds no application code. A small set of pytest checks
  tests the generated page.

```mermaid
flowchart LR
    client["Local client<br/>curl, script"]

    subgraph api["TODO API process, 127.0.0.1"]
        main["app/main.py<br/>host check, routes, lifespan, error handlers"]
        schemas["app/schemas.py<br/>request and response models"]
        store["app/store.py<br/>TaskStore, all SQL"]
    end
    db[("SQLite file<br/>TODO_DB_PATH")]

    client -->|"HTTP and JSON"| main
    main -->|"validate"| schemas
    main -->|"plain values"| store
    store -->|"parameterised SQL"| db

    subgraph sync["Doc Sync, run in Claude Code"]
        skill["doc-sync skill<br/>main session"]
        scanner["repo-scanner agent<br/>read-only"]
        page["docs/generated/<br/>profile page"]
    end
    repo["Repository files<br/>README, config, app/, app-facts.toml"]
    git["Local git<br/>read-only commands"]
    template["templates/<br/>Technical-App-Manifest-v1.md"]

    template --> skill
    skill -->|"placeholders"| scanner
    scanner -->|"reads"| repo
    scanner -->|"values and file:line"| skill
    git --> skill
    skill --> page

    apitests["tests/api<br/>coverage gate"] --> main
    pagechecks["tests/doc_sync<br/>page checks"] --> page
    pagechecks --> template
```

### Files the implementation stage adds or changes

| File | Content |
|------|---------|
| `app/__init__.py`, `app/main.py`, `app/schemas.py`, `app/store.py` | The API |
| `tests/api/`, `tests/doc_sync/` | API tests; page checks |
| `requirements.txt`, `requirements-dev.txt` | Pinned runtime and test dependencies |
| `pyproject.toml` | pytest and coverage settings only |
| `app-facts.toml` | Five empty keys (FR-26) |
| `README.md` | New "TODO API" section (FR-24), with the virtual environment setup and a warning not to change `--host` |
| `.claude/skills/doc-sync/SKILL.md`, `.claude/agents/repo-scanner.md`, `.claude/agents/verifier.md` | Corrections in section 7.3 (FR-33) |

## 2. Technology choices

| Need | Choice | Rejected alternative | Reason |
|------|--------|----------------------|--------|
| Language | Python 3.11+ (NFR-1) | Python 3.10 | FastAPI 0.167.0 needs 3.11, and `tomllib` is built in from 3.11. |
| Web framework | `fastapi==0.167.0` | Flask | Fixed by NFR-1. This version is installed locally, so its source could be checked. |
| Validation | `pydantic==2.14.4` | Hand-written checks | Required by NFR-3 and gives the 422 format in FR-17. |
| ASGI toolkit | `starlette==1.10.0` | Leave it to FastAPI (`>=1.6.0`) | Our error handler imports it, and an exact pin keeps error behaviour fixed. |
| Server | `uvicorn==0.56.0` | Hypercorn | One command, and its default host is `127.0.0.1`. |
| Data access | Standard library `sqlite3` | SQLAlchemy | One table and five statements do not justify an ORM. Parameters satisfy NFR-4. |
| Tests | `pytest==9.2.0` with `httpx2==2.12.0` | `unittest` with `httpx` | Starlette 1.10.0's `TestClient` prefers `httpx2` and warns that `httpx` is deprecated. See the note below on the `httpx2` version. |
| Coverage | `pytest-cov`, exact version set in C-1 | `coverage run` then `coverage report` | The `pytest` run itself must fail below 85% (NFR-8). |
| Facts file | TOML, read with `tomllib` | YAML | Set by A-24; needs no dependency. |
| Page generation | Existing skill and agent | A Python generator script | The skill already exists, and FR-33 expects it to be corrected rather than replaced. |

FastAPI, Pydantic, Starlette and uvicorn go in `requirements.txt`. `requirements-dev.txt` includes
that file with `-r requirements.txt` and adds the test packages. All use `==` (NFR-2).

**Virtual environment.** All installs, runs and tests use a virtual environment in `.venv/`, which
`.gitignore` already excludes:

```
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
```

Every `python` command in this document runs inside it. Where activation does not carry over or is
blocked, call `.venv\Scripts\python.exe` directly. A new virtual environment does not see packages
installed elsewhere, so every package is downloaded from pypi.org (C-1).

**`httpx2` version.** It is not installed for Python 3.15, so `pip show` there finds nothing. Version
2.12.0 comes from the copy installed for Python 3.13, in
`%APPDATA%\Python\Python313\site-packages\httpx2-2.12.0.dist-info\METADATA`. That file requires
Python 3.10 or later and lists 3.15 as supported. The version also meets Starlette's
`httpx2>=2.0.0`. C-1 confirms that it installs and works.

## 3. Component responsibilities

| Component | Does | Does not |
|-----------|------|----------|
| `app/main.py` | Declares `FastAPI(title="TODO API", version="1.0.0", docs_url="/docs", redoc_url=None, strict_content_type=True, lifespan=...)` (OQ-3). Reads `TODO_DB_PATH` in the lifespan and logs the database path. Defines the host check, the five routes and three error handlers. Turns "no such task" into 404. | Contain SQL or field rules |
| `app/schemas.py` | `TaskCreate`, `TaskUpdate`, `TaskOut` and the field rules | Access the database |
| `app/store.py` | `TaskStore`: table creation, five operations, id range check, timestamps, transactions | Know about HTTP |
| `tests/api/` | API behaviour tests on a temporary database, with the coverage gate | Look at the profile page |
| `tests/doc_sync/` | Page checks (FR-31) and tests of those checks | Count towards coverage |
| `doc-sync` skill (main session) | Runs git commands, checks the facts file, calls the scanner, writes the page | Guess values |
| `repo-scanner` agent | Returns a value and `file:line` for each placeholder | Run commands or read `.env` |
| `verifier` agent | Runs both test commands and the README steps, does the manual audit, writes `test-report.md` | Change approved documents |

`TaskStore` is created in the lifespan and kept in `app.state`. Importing `app.main` therefore
never opens a database: a test that forgets to start the app fails instead of touching the
user's tasks (NFR-10). `TODO_DB_PATH` is read inside the lifespan, not at import, and an autouse
fixture sets it for every API test, so a test that does start the app cannot open them either
(DR-02).

## 4. Data model

```sql
CREATE TABLE IF NOT EXISTS tasks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    description TEXT,
    status      TEXT NOT NULL CHECK (status IN ('todo', 'in_progress', 'done')),
    priority    TEXT NOT NULL CHECK (priority IN ('low', 'medium', 'high')),
    due_date    TEXT,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
```

- **Ids are never reused (A-1).** `AUTOINCREMENT` makes SQLite remember the highest id ever
  used. Rejected: a plain `INTEGER PRIMARY KEY`, which can reuse the highest id after that task
  is deleted.
- **Timestamps** are UTC text, always written with six decimal places, so text order equals time
  order. The list uses `ORDER BY created_at DESC, id DESC` (FR-9, A-9).
- **`due_date`** is `YYYY-MM-DD` text. It is not checked again when read, so overdue tasks stay
  readable and editable (FR-12).
- **No unique constraint on `title`** (FR-7). No secondary index: the list always reads every row.
- The table is created at startup if missing (A-17). There is one schema version, so there is no
  migration tool.
- The `CHECK` constraints stop an invalid `status` or `priority` being written by hand (DR-14).
  There is no schema version or column check at startup.

## 5. API contract

### 5.1 Endpoints

| Method and path | Body | Success | Errors |
|-----------------|------|---------|--------|
| `POST /tasks` | `TaskCreate` | 201, task | 422 |
| `GET /tasks` | none | 200, array of tasks | none specific |
| `GET /tasks/{task_id}` | none | 200, task | 404, 422 |
| `PATCH /tasks/{task_id}` | `TaskUpdate` | 200, task | 404, 422 |
| `DELETE /tasks/{task_id}` | none | 204, no body | 404, 422 |

Any other method on these paths, including `PUT` and `OPTIONS`, returns 405 (FR-11). FastAPI's
interactive documentation stays at `/docs`, with its schema at `/openapi.json`. `/redoc` is turned
off. The `/docs` page loads scripts from a public CDN (OQ-6, section 11).

Every request, on any path and with any method, must be addressed to `127.0.0.1` or `localhost`.
Otherwise it returns 400 before anything else is checked (section 6.5).

Example task:

```json
{
  "id": 7,
  "title": "Send report",
  "description": null,
  "status": "todo",
  "priority": "medium",
  "due_date": "2026-12-31",
  "created_at": "2026-12-23T09:30:00.123456Z",
  "updated_at": "2026-12-23T09:30:00.123456Z"
}
```

`Z` is the explicit UTC offset (A-2).

### 5.2 Field rules

| Field | Type | On create | `null` in `PATCH` |
|-------|------|-----------|-------------------|
| `title` | String, trimmed, then 1-200 characters | Required | 422 |
| `description` | String up to 2,000 characters, or `null` | `null` if omitted | Clears it |
| `status` | `todo`, `in_progress`, `done` | `todo` if omitted; `null` is 422 | 422 |
| `priority` | `low`, `medium`, `high` | `medium` if omitted; `null` is 422 | 422 |
| `due_date` | `YYYY-MM-DD`, today or later, or `null` | `null` if omitted | Clears it |

`due_date` needs its own format check before Pydantic parses it, because Pydantic's normal `date`
type also accepts numbers and midnight date-times (A-6). The value must be a string matching
`[0-9]{4}-[0-9]{2}-[0-9]{2}`. "Today" comes from one small function that tests can replace (A-5).

### 5.3 Errors

| Status | Body |
|--------|------|
| 400, host not allowed | `{"detail": "Invalid Host header: use 127.0.0.1 or localhost"}` |
| 404 | `{"detail": "Task not found"}` |
| 405, and unknown paths | `{"detail": "<standard reason>"}` |
| 422 | `{"detail": [{"type": "...", "loc": ["body", "title"], "msg": "..."}]}` |
| 500 | `{"detail": "Internal Server Error"}` |

The source of the pinned versions shows that the defaults do not fully meet FR-17, FR-18 and
NFR-5, so `main.py` registers three handlers:

1. **Validation errors, 422.** It returns only `type`, `loc` and `msg`, as ASCII-escaped JSON.
   FastAPI's default also echoes the rejected `input`. That fails with a 500 when the input is
   `NaN`, a broken Unicode character or a non-UTF-8 body, because the echo cannot be encoded.
2. **A raised HTTP 400 becomes 422.** FastAPI raises a 400 when a JSON body fails to parse for a
   reason other than a syntax error, such as invalid UTF-8. FR-17 requires 422 with a list, so the
   body is `{"detail": [{"type": "json_invalid", "loc": ["body"], "msg": "There was an error
   parsing the body"}]}` (DR-01). The handler is registered for Starlette's `HTTPException` and
   passes every other status to FastAPI's default handler, so 404 responses and the 405 `Allow`
   header are unchanged. No route raises a 400. The host check's 400 is not affected: it is a
   response returned outside the layer where this handler runs (section 6.5).
3. **Unexpected exceptions, 500.** Starlette's default body is plain text. The replacement is
   the JSON above. Starlette still re-raises the exception, so uvicorn can log it on the console.

## 6. Data flow and design decisions

### 6.1 Request flow

1. The host check returns 400 if the `Host` header is not allowed. Nothing below then runs.
2. FastAPI finds the route and validates the path and body together. If either is invalid, it
   returns 422 without calling the route.
3. The route calls `TaskStore`, passing only validated plain values.
4. `TaskStore` opens a connection, runs the statements, commits and closes the connection.
5. If the store reports no match, the route returns 404. Otherwise `TaskOut` shapes the response.

The 404 lookup is inside the route, not in a FastAPI dependency. Dependencies run before body
validation, so a dependency would return 404 where A-15 requires 422.

Routes are ordinary `def` functions, which FastAPI runs in worker threads. One connection per
operation avoids sharing SQLite connections between threads. Rejected: one shared connection,
which would need a lock.

Each connection is opened with `isolation_level=None` and `timeout=5.0`. Transactions are started,
committed and rolled back explicitly, and the connection is closed in `finally`, because
`with conn` does not close it. A lock still held after 5 seconds gives 500 (DR-12).

### 6.2 Create and update bodies (FR-14, FR-15)

| Option | Result |
|--------|--------|
| **Chosen:** forbid unknown fields, and first remove `id`, `created_at` and `updated_at` from a copy of the body | One rule shared by both models. The three values are never checked (A-13). |
| Declare the three as optional fields of any type | They appear in the API documentation as if they could be set. |
| Ignore all unknown fields | Breaks FR-14. |

The removal step is a Pydantic "before" validator. It acts only when the body is a dictionary and
returns anything else unchanged. It must never parse bytes or text, because section 6.5 relies on
that.

### 6.3 Omitted or `null` in `PATCH` (FR-11)

| Option | Result |
|--------|--------|
| **Chosen:** `model_dump(mode="json", exclude_unset=True)` | Contains only the fields the client sent, including those sent as `null`. |
| Treat `None` as "not sent" | Cannot clear `description` or `due_date`. |

In `TaskUpdate`, `title`, `status` and `priority` have non-null types, so an explicit `null` is
422 (A-11). Their placeholder defaults are never read.

`TaskStore.update` then does the following in one `BEGIN IMMEDIATE` transaction:

1. Read the row. If there is none, report no match.
2. Merge the sent fields into it.
3. If nothing differs, return the row with `updated_at` unchanged (A-12).
4. Otherwise run one fixed `UPDATE` that sets all five editable columns and `updated_at`.

The fixed statement avoids building a column list from strings (NFR-4).

### 6.4 Very large ids (FR-16, A-14)

SQLite integers are 64-bit, and Python's `sqlite3` raises `OverflowError` for larger values, which
would become a 500.

| Option | Result |
|--------|--------|
| **Chosen:** the store reports "no match" for an id outside 1 to 2^63 - 1, before any SQL | 404 for zero, negative and very large ids |
| Limit the path parameter's range | Returns 422, which breaks A-14 |
| Catch `OverflowError` | Works, but hides the rule and could mask other errors |

Two unusual forms are accepted as they are, with no custom parser (OQ-4): integers longer than about
4,300 digits probably return 422, and `5.0` is probably read as `5`. Forms such as `1_0`, `+5`,
`05` and `%205` are also left to the default parsing, which probably accepts them, so
`DELETE /tasks/1_0` would delete task 10 (OQ-5). C-4 records what they all do.

### 6.5 Requests from other websites (NFR-9, D-19)

**Cross-origin requests.** No CORS middleware is installed, so no response carries `Access-Control-Allow-Origin`. That stops
other sites reading responses, but a browser still sends "simple" requests without asking first.
The design must stop those from changing data.

| Browser request from another origin | What happens |
|-------------------------------------|--------------|
| `POST` as `text/plain`, form or multipart | FastAPI does not parse the body as JSON. The model receives bytes and returns 422. |
| `POST` with a body and no `Content-Type` | Same result, because `strict_content_type` is on. |
| `POST` with no body | 422: the body is required. |
| `POST` as `application/json` | The browser sends `OPTIONS` first, gets 405 with no CORS headers, and does not send the `POST`. |
| `PATCH` or `DELETE` | Same `OPTIONS` failure. These methods are never "simple". |
| `GET` | Runs, but changes nothing, and the page cannot read the response. |

**Checked in the installed source of FastAPI 0.167.0:**

- `fastapi/routing.py`, lines 478-495: the body is parsed as JSON only when the content type is
  `application/json` or `application/*+json`. Otherwise the raw bytes are passed on.
- `fastapi/applications.py`, lines 844-866: `strict_content_type` defaults to `True`. We set it
  explicitly so that the protection is visible and does not depend on a default.

This was read, not run. C-2 tests it, including that no row is created.

Rejected: a custom `Origin` check, which would repeat protection the framework already gives.

**Host check.** The rules above do not stop DNS rebinding, where a hostile site makes its own domain
name resolve to `127.0.0.1`. The browser then treats the API as the same origin. It still sends the
hostile name in the `Host` header, which the page cannot change, so the API rejects it there. No
requirement states this behaviour: it comes from the human's answer to OQ-1.

| `Host` header | Result |
|---------------|--------|
| `127.0.0.1` or `localhost`, in any letter case, with or without a numeric port | Accepted |
| Any other name or address, including `[::1]` and `localhost.` | 400 |
| Malformed, such as `localhost:abc` | 400 |
| Missing, or sent more than once | 400 |

- **Matching:** there must be exactly one `Host` header, and the whole value must match
  `(127\.0\.0\.1|localhost)(:[0-9]+)?`, ignoring case. A "starts with" test would wrongly accept
  `localhost.evil.example`.
- **Where it runs:** it is a small middleware in `main.py`, added with `app.add_middleware`. It runs
  before routing, validation and any database work for the request, and covers `/docs` and unknown
  paths too.
- **Why its 400 survives:** FastAPI places added middleware outside the layer that runs handler 2
  (`fastapi/applications.py`, lines 1072-1085). The check must return its JSON response directly.
  If it raised an `HTTPException` instead, no handler for that would apply and the result would be
  a 500.
- **Limit:** uvicorn's `h11` parser itself rejects an HTTP/1.1 request with a missing or repeated
  `Host`, using a plain-text 400. The JSON 400 for a missing header applies to requests that reach
  the application, such as HTTP/1.0.

Rejected: Starlette's `TrustedHostMiddleware`, which replies in plain text and so breaks NFR-5.

### 6.6 Configuration and local-only access

- `TODO_DB_PATH` is the only environment variable. If it is unset or empty, the path is `todo.db`
  in the working directory (A-17). The name and default sit in one dictionary in `main.py`, which
  the page checks also use.
- At startup the resolved absolute path is logged. `:memory:`, which cannot work because each
  operation opens its own connection, and a path that cannot be opened, such as one with a missing
  parent folder, stop startup with a clear message (DR-10).
- Documented run command (A-33), inside `.venv`:
  `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`. The README warns against changing
  `--host` (DR-16).

## 7. Documentation Sync design

### 7.1 Flow

1. The main session runs the `doc-sync` skill, on demand or in the verify stage.
2. It deletes any previous page in `docs/generated/`, so a failed run leaves no stale page behind
   (DR-04).
3. It reads the template and collects the placeholders (FR-22).
4. It runs the git commands in section 7.2.
5. If `app-facts.toml` exists, it parses the file with `tomllib`. Invalid TOML, or a value that is
   not text, stops the run with an error naming the file (A-25, OQ-8).
6. `repo-scanner` scans the repository in the FR-23 order and returns a value and `file:line` for
   each placeholder. From `README.md` it uses only the "TODO API" section, and it skips
   `tests/doc_sync` (DR-08).
7. The main session writes the page and adds the Evidence table (FR-28).

A facts file value is written as it is, except that `|` becomes `\|` and a line break becomes
`<br>`, so it cannot break the page layout (DR-19).

### 7.2 Git information (FR-27)

| Option | For | Against |
|--------|-----|---------|
| **Chosen:** the main session runs fixed git commands | It already has a shell; the scanner stays read-only | The skill needs one extra step |
| Give `repo-scanner` a shell tool | Everything in one agent | A read-only scanner could then run any command |
| `repo-scanner` reads files inside `.git/` | No new tool | Depends on git's internal layout, and brings any credentials in `.git/config` into the scan |

| Fact | Command | If there is no result |
|------|---------|-----------------------|
| Main Branch | `git branch --list main` | `Not Found` |
| GitHub Repository | `git remote`, then `git remote get-url <name>`, preferring `origin` | `Not Found` |

From an `http`, `https` or `ssh` URL, all user information before the `@` and any query string are
removed before use (A-28), so a token with no password is removed too (DR-03). A page check
enforces it, and a test covers the token-only form.
The Evidence table cites the command, for example `git branch --list main`.

### 7.3 Instruction changes (FR-33)

| File | Change |
|------|--------|
| `doc-sync/SKILL.md` | Allow the FR-25 evidence sources. Add `app-facts.toml` to the scan, the git step, the TOML and text-value check, the A-23 skip list and the three FR-28 source forms. Delete the previous page first. State A-19 (file name and level-1 heading), A-22 (code and configuration win over README), A-27 (date as `YYYY-MM-DD`) and A-28 (branch `main`, no credentials in URLs). Use only the "TODO API" section of `README.md` and skip `tests/doc_sync`. Mark the delete, git and publish steps as main session only, because `repo-scanner` preloads this skill (DR-09). |
| `repo-scanner.md` | Leave git facts and the date to the main session. Take the five owner fields only from `app-facts.toml` (A-26). Keep the tools unchanged. |
| `verifier.md` | Accept the FR-25 sources when auditing, and check that no pipeline tooling is listed. Name the two test commands in section 8, use a virtual environment and run the README steps (section 8). |

### 7.4 Where the less obvious values come from

| Field | Source |
|-------|--------|
| App name, version | `title="TODO API"` and `version="1.0.0"` in `app/main.py` (A-20, OQ-3). The page file is `TODO API - Technical Profile (Auto-Generated).md`. |
| Description, language version | "TODO API" section of `README.md` |
| Endpoints, API documentation | Route decorators and `docs_url` in `app/main.py` |
| Coverage goal | `fail_under` in `pyproject.toml` |
| Service owner, business impact, on-call, JIRA, maintainers | `app-facts.toml` only |
| Cloud provider, infrastructure, deployment pipeline | `Not Found` (FR-30) |

## 8. Test design

| Purpose | Command | Runs |
|---------|---------|------|
| API tests with the coverage gate | `python -m pytest` | `tests/api` only |
| Page checks | `python -m pytest tests/doc_sync --no-cov` | `tests/doc_sync` only |

How they are kept apart (FR-31, A-30):

| Option | Result |
|--------|--------|
| **Chosen:** separate folders, with `testpaths = ["tests/api"]` | The default command never collects the page checks, so it passes before the page exists. |
| A pytest marker, deselected by default | Same effect, but one forgotten marker breaks the API run. |
| Skip the page checks when the page is missing | Breaks FR-31, which requires a missing page to fail. |

`pyproject.toml` turns on coverage of `app` for the default command, with `fail_under = 85` and
`precision = 2` (NFR-8, A-32). `--no-cov` turns it off for the page checks, which do not exercise
the API.

**API tests.** An autouse fixture in `tests/api/conftest.py` sets `TODO_DB_PATH` to a file in
pytest's temporary folder for every test, and the app is started through `TestClient` (NFR-10,
DR-02). A concurrent-update test sends two `PATCH` requests for different fields at once and expects
both changes to be kept (DR-12). The restart test starts the app twice on the same file (FR-19).
Tests that depend on time replace the "today" and "now" functions. `TestClient` sends
`Host: testserver` by default, which the host check rejects, so one shared fixture creates every
client with `base_url="http://127.0.0.1"`.

**Page checks.** They read the template, so a new template field is checked automatically. They
fail unless:

- `docs/generated/` holds exactly one page, with the FR-21 file name and heading;
- every template section and field label is present, and every field has a value;
- no `{{...}}` remains;
- no environment variable value appears: `NAME=value` forms, code defaults such as `todo.db`, or
  the variable's current value, skipping empty values; and `app/` reads no environment variable
  that is missing from the dictionary in `main.py` (DR-18);
- no known secret format or URL credentials appear;
- every value other than `Not Found` has an Evidence row, and each cited file and line exists (git
  commands and "generation date" are accepted as sources);
- each of the five facts file fields shows its `app-facts.toml` value, or `Not Found` when blank;
- Cloud Provider, Infrastructure and Deployment Pipeline are `Not Found` (DR-05).

**Tests of the checks.** Each check is a function, also run on deliberately broken pages: a missing
field, a leftover placeholder, a wrong title, a fake secret, a variable value, a missing Evidence
row, a wrong facts value and a filled FR-30 field. Fake secrets are built by joining strings,
because the gate hook rejects literal ones (DR-06).

**Fresh page.** Doc Sync deletes the old page before generating, so the checks never pass on a stale
one. No date rule is in the test suite (DR-04).

**README check.** In the verify stage the verifier creates a new temporary virtual environment,
installs `requirements.txt`, runs the documented commands with `TODO_DB_PATH` set to a temporary
file, calls `GET /tasks`, expects 200 and records the output in `test-report.md` (FR-24, DR-07).

## 9. Checks for the implementation stage

The installed packages were read, but no code was run. These points need a test or a command:

| ID | Check |
|----|-------|
| C-1 | **Prerequisite:** access to pypi.org, for every package, because `.venv` starts empty. It could not be reached during the architecture stage (DNS failure). The human will restore access before stage 5. Then create `.venv`, choose and pin a `pytest-cov` version that works with Python 3.15 and pytest 9.2.0, and confirm that `httpx2==2.12.0` works there. Confirm that 84.99% fails, using a generated throwaway module (DR-17), and that `--no-cov` disables the gate. If a test package does not support 3.15, create `.venv` with Python 3.13 at `C:\Program Files\Python313\python.exe`. |
| C-2 | Send every `POST` row of section 6.5 with an `Origin` header. Expect 422, or 405 for `OPTIONS`, with no `Access-Control-Allow-Origin` header and no new row. |
| C-3 | Send `NaN`, a lone surrogate (`"\ud800"`) as a value and as a field name, and a non-UTF-8 body, both as JSON and as `text/plain`. Expect 422 each time, never 500, with `detail` as a list; for the non-UTF-8 JSON body, check the body in section 5.3. Confirm that 404 and 405 (with `Allow`) are unchanged. |
| C-4 | Request ids `0`, `-1`, `2^63` and a 100-digit number. Expect 404. Record what `5.0`, a 5,000-digit id, `1_0`, `+5`, `05` and `%205` return (OQ-4, OQ-5). |
| C-5 | Confirm that timestamps are returned with `Z` and are identical after a restart. |
| C-6 | Delete the newest task, create another, and confirm that the id is new. Repeat across a restart. |
| C-7 | Test the host check with every row of its table in section 6.5. Expect a JSON 400, not 422 or 500, for each rejected value. Include a rejected host with an otherwise valid `POST` (no new row), with an invalid body, on an unknown path and on `/docs`. `TestClient` always sends a `Host`, so test a missing one by calling the application directly. |
| C-8 | Force a store error, using `TestClient` with `raise_server_exceptions=False`. Expect 500 with the JSON body in section 5.3 (DR-17). |
| C-9 | Start with `TODO_DB_PATH` set to `:memory:`, and to a path with a missing parent folder. Expect startup to fail with a clear message (DR-10). |

## 10. Open questions

None. The human answered these at the architecture and design-review stages:

| ID | Question | Answer |
|----|----------|--------|
| OQ-1 | Should the API reject requests addressed to a host other than `127.0.0.1` or `localhost`? | Yes, on any port, with a JSON 400 and a `detail` message. |
| OQ-3 | What name and version should the application declare? | `TODO API`, version `1.0.0`. |
| OQ-4 | Are the two unusual id forms acceptable: ids over about 4,300 digits probably returning 422, and `/tasks/5.0` probably acting on task 5, including for `DELETE`? | Yes, accept both. |
| OQ-5 | Should ids such as `1_0`, `+5`, `05` and `%205` be accepted, or return 422? | Leave them to the default parsing. |
| OQ-6 | Keep `/docs`, which loads scripts from a public CDN? | Keep it, and turn `/redoc` off. |
| OQ-7 | Should "`.env` is never read" be enforced or rest on instructions? | Enforce it with a `Read(./.env)` deny rule, which the human adds to `.claude/settings.json`. |
| OQ-8 | A facts file value is not text: stop with an error, or show `Not Found`? | Stop with an error. |

## 11. Risks

| Risk | Handling |
|------|----------|
| Doc Sync is run by a language model, so output can vary between runs | Page checks (FR-31) and the manual audit (FR-32) |
| A future FastAPI upgrade changes body parsing or error handling | Exact pins, and tests from C-2 and C-3 |
| pypi.org stays unreachable, so nothing can be installed into `.venv` and stage 5 cannot run its tests | The human restores access before stage 5 (C-1). Python 3.13 does not avoid this: a new virtual environment does not use packages installed elsewhere. |
| Python 3.15 is new, and a test package may not support it yet | Fall back to the installed Python 3.13, which meets A-31 (C-1) |
| Malformed HTTP is answered by uvicorn before the application runs, so that error may not be JSON | Accepted: it is outside the application |
| Two clients each send a whole task back with `PATCH`, and the second overwrites the first's edit (DR-13) | Accepted for a single user: no version check or `ETag` |
| With `--host 0.0.0.0`, a network client can send `Host: 127.0.0.1`, so the host check is not access control (DR-16) | The README warns against changing `--host` |
| Request body size is not limited, so a huge request can exhaust memory (DR-16) | Accepted for a local, single-user service |
| A compromised CDN script on `/docs` would have full access to the tasks (DR-15) | Accepted (OQ-6); `/redoc` is off |
| "`.env` is never read" rests on instructions alone until the deny rule exists (OQ-7) | The human adds `Read(./.env)` to `permissions.deny` |

## 12. Traceability

| Requirement | Component | Where |
|-------------|-----------|-------|
| FR-1 | `schemas.TaskOut`, `store` | 4, 5.1 |
| FR-2, FR-3, FR-4, FR-5 | `schemas` | 5.2 |
| FR-6 | `schemas` | 5.2 |
| FR-7 | `store` (no unique constraint) | 4 |
| FR-8 | `main`, `schemas.TaskCreate`, `store` | 5.1, 5.2 |
| FR-9 | `main`, `store` | 4 |
| FR-10 | `main`, `store` | 5.1 |
| FR-11 | `main`, `schemas.TaskUpdate`, `store.update` | 6.3 |
| FR-12 | `schemas`, `store.update` | 4, 6.3 |
| FR-13 | `main`, `store` | 5.1 |
| FR-14, FR-15 | `schemas` | 6.2 |
| FR-16 | `store` (range check), `main` (404) | 6.1, 6.4 |
| FR-17 | `main` (handlers 1 and 2), `schemas` | 5.3 |
| FR-18 | `main` (handler 3) | 5.3 |
| FR-19 | `store`, SQLite file | 4, 6.6 |
| FR-20, FR-21, FR-22 | `doc-sync` skill | 7.1 |
| FR-23 | `repo-scanner`, `doc-sync` skill | 7.1, 7.3 |
| FR-24 | `README.md`, `repo-scanner`, `verifier` | 6.6, 7.4, 8 |
| FR-25 | `doc-sync` skill, `repo-scanner`, `verifier` | 7.3 |
| FR-26 | `app-facts.toml`, `doc-sync` skill, `repo-scanner`, `tests/doc_sync` | 7.1, 7.4, 8 |
| FR-27 | `doc-sync` skill | 7.2 |
| FR-28 | `doc-sync` skill, `tests/doc_sync` | 7.1, 7.2, 8 |
| FR-29 | `repo-scanner`, `tests/doc_sync` | 3, 8 |
| FR-30 | `repo-scanner`, `tests/doc_sync` | 7.4, 8 |
| FR-31 | `tests/doc_sync` | 8 |
| FR-32 | `verifier` | 3, 7.3 |
| FR-33 | Skill and agent files | 7.3 |
| NFR-1 | `app/`, SQLite file | 2 |
| NFR-2 | `requirements.txt`, `requirements-dev.txt` | 2 |
| NFR-3 | `main`, `schemas`, `store` | 3, 5.2 |
| NFR-4 | `store` | 6.3 |
| NFR-5 | `main` (error handlers, host check) | 5.3, 6.5 |
| NFR-6 | `main` | 6.6 |
| NFR-7 | `tests/api` | 8 |
| NFR-8 | `pyproject.toml`, `tests/api` | 8 |
| NFR-9, D-19 | `main` (no CORS, `strict_content_type`, host check from OQ-1), run command in `README.md` | 5.1, 5.3, 6.5, 6.6 |
| NFR-10 | `tests/api`, `main` lifespan | 3, 8 |
