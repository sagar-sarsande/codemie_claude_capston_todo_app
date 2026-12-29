# Implementation plan

Plan for stage 5, written from the approved `architecture.md`. `FR-n`, `NFR-n` and `A-n` refer to
`requirements.md`; `C-n` and `OQ-n` to `architecture.md`; `DR-n` and `V-1` to `design-review.md`.
"Section n" means a section of `architecture.md`.

## 1. Conventions

- **Priority:** P1 is on the critical path to a working API. P2 is required but off that path. P3 is
  the closing check. Every task is required whatever its priority.
- **Environment:** every `python` command runs inside `.venv`, or as `.venv\Scripts\python.exe`.
- **Partial test runs** use `--no-cov`, because one test file alone does not reach the 85% gate.
- **Real page tests** have `real_page` in their name. They fail until stage 7 generates the page,
  because the gate does not allow writing `docs/generated/` before `implementation` is approved.
- Approved documents are not edited. If the design proves wrong or incomplete, the implementer
  stops and reports it.

## 2. Task order

| ID | Task | Depends on | Priority | Blocked by |
|----|------|------------|----------|------------|
| T-01 | Virtual environment and pinned dependencies | none | P1 | H-1 (pypi.org) |
| T-02 | Empty facts file | none | P2 | nothing |
| T-03 | Correct the `doc-sync` skill | none | P2 | nothing |
| T-04 | Correct the `repo-scanner` and `verifier` agents | T-03 | P2 | nothing |
| T-05 | pytest and coverage configuration | T-01 | P1 | T-01 |
| T-06 | Request and response models | T-05 | P1 | T-05 |
| T-07 | Task store | T-05 | P1 | T-05 |
| T-08 | App skeleton, startup and test fixtures | T-07 | P1 | T-07 |
| T-09 | Create, list and get routes | T-06, T-08 | P1 | T-06, T-08 |
| T-10 | Update and delete routes | T-09 | P1 | T-09 |
| T-11 | Error handlers | T-10 | P1 | T-10 |
| T-12 | Host check | T-11 | P1 | T-11 |
| T-13 | Cross-origin tests | T-11 | P2 | T-11 |
| T-14 | `README.md` "TODO API" section | T-12 | P2 | T-12 |
| T-15 | Page checks: structure and sample page | T-03, T-08 | P2 | T-03, T-08 |
| T-16 | Page checks: secrets and environment values | T-15 | P2 | T-15 |
| T-17 | Page checks: evidence, facts and fixed fields | T-02, T-15 | P2 | T-02, T-15 |
| T-18 | Whole-stage check | T-04, T-13, T-14, T-16, T-17 | P3 | all earlier tasks |

### Parallel work and batches

A batch holds tasks whose dependencies are all in earlier batches. Tasks in one batch touch
different files, so they can run in parallel.

| Batch | Tasks |
|-------|-------|
| 1 | T-01, T-02, T-03 |
| 2 | T-04, T-05 |
| 3 | T-06, T-07 |
| 4 | T-08 |
| 5 | T-09, T-15 |
| 6 | T-10, T-16, T-17 |
| 7 | T-11 |
| 8 | T-12, T-13 |
| 9 | T-14 |
| 10 | T-18 |

- T-08 to T-12 all change `app/main.py`, so they run one after another.
- Critical path: T-01, T-05, T-07, T-08, T-09, T-10, T-11, T-12, T-14, T-18.
- While H-1 is open, only T-02, T-03 and T-04 can be done.

## 3. Human actions

These are not implementer tasks.

| ID | Action | Effect |
|----|--------|--------|
| H-1 | Restore access to pypi.org (C-1, V-1). Current state: Not Found. | Blocks T-01 and, through it, T-05 to T-18. Stage 7 needs it again for the README check. |
| H-2 | Add `Read(./.env)` to `permissions.deny` in `.claude/settings.json` (OQ-7). It is not in that file now. | Blocks no task. Do it before the first Doc Sync run in stage 7. |

## 4. Tasks

### T-01 Virtual environment and pinned dependencies

- **Files:** `requirements.txt`, `requirements-dev.txt` (`.venv/` is created, not committed)
- **Covers:** NFR-1, NFR-2, C-1, V-1
- **Depends on:** none. **Blocked by:** H-1. **Priority:** P1
- **Work:** Create `.venv`. Pin the versions in section 2. Choose and pin a `pytest-cov` version.
  `requirements-dev.txt` includes `-r requirements.txt`. If a test package does not support
  Python 3.15, create `.venv` with Python 3.13 (C-1) and say so.
- **Done when:** `python -m pip install -r requirements-dev.txt` and `python -m pip check` succeed
  in `.venv`; FastAPI, Pydantic, Starlette, uvicorn, pytest, `pytest_cov` and `httpx2` all import;
  every package line uses `==`; the Python version used is reported.

### T-02 Empty facts file

- **Files:** `app-facts.toml`
- **Covers:** FR-26, A-24
- **Depends on:** none. **Priority:** P2
- **Done when:** `tomllib` reads exactly `service_owner`, `business_impact`, `on_call_rotation`,
  `jira_board` and `maintainers`, each `""`, with no sample values.

### T-03 Correct the `doc-sync` skill

- **Files:** `.claude/skills/doc-sync/SKILL.md`
- **Covers:** FR-20 to FR-23, FR-25 to FR-29, FR-33; DR-03, DR-04, DR-08, DR-09, DR-19; OQ-8
- **Depends on:** none. **Priority:** P2
- **Work:** Make every change in the `doc-sync/SKILL.md` row of section 7.3, following sections 7.1,
  7.2 and 7.4. Also fix the layout that T-15 to T-17 parse, which section 7 does not set: the
  Evidence table columns, how a field with several values is written on one line, and how one field
  cites several sources.
- **Done when:** each item in that row and each step of section 7.1 can be pointed to in the file,
  including: delete the old page first; stop on invalid TOML or a non-text facts value; escape `|`
  and line breaks; remove all URL user information and query strings; the three source forms; the
  delete, git and publish steps marked main session only.

### T-04 Correct the `repo-scanner` and `verifier` agents

- **Files:** `.claude/agents/repo-scanner.md`, `.claude/agents/verifier.md`
- **Covers:** FR-32, FR-33; DR-07, V-1
- **Depends on:** T-03. **Priority:** P2
- **Work:** Make the two changes in section 7.3. The verifier instructions include both test
  commands, the manual audit of every value and every `Not Found`, and the README check in a new
  temporary virtual environment with a temporary `TODO_DB_PATH` (section 8).
- **Done when:** each item in both rows of section 7.3 can be pointed to in the files, and the
  `tools:` line of `repo-scanner` is unchanged.
- **Note:** start a new Claude Code session before stage 7 so that the changed agent files are
  loaded.

### T-05 pytest and coverage configuration

- **Files:** `pyproject.toml`, `app/__init__.py`
- **Covers:** NFR-8, A-32; C-1, DR-17
- **Depends on:** T-01. **Priority:** P1
- **Work:** `testpaths = ["tests/api"]`, coverage of `app` on by default, `fail_under = 85`,
  `precision = 2`.
- **Done when:** with a generated throwaway module under the same settings, 84.99% fails, 85.00%
  passes and `--no-cov` turns the gate off. The throwaway files are deleted.

### T-06 Request and response models

- **Files:** `app/schemas.py`, `tests/api/test_schemas.py`
- **Covers:** FR-1 to FR-6, FR-14, FR-15, NFR-3; sections 5.2, 6.2, 6.3
- **Depends on:** T-05. **Priority:** P1
- **Work:** `TaskCreate`, `TaskUpdate`, `TaskOut`, the replaceable "today" function, the
  `due_date` format check, and the "before" validator that drops the three ignored fields only from
  a dictionary and never parses bytes or text.
- **Done when:** `python -m pytest tests/api/test_schemas.py --no-cov` passes, covering: title
  trimming and 1, 200, 201 and blank; description 2,000 and 2,001; each enum and a bad value;
  `due_date` yesterday, today, later, a number and a date-time; `null` per field on create and
  update; an unknown field; `id`, `created_at` and `updated_at` ignored.

### T-07 Task store

- **Files:** `app/store.py`, `tests/api/test_store.py`
- **Covers:** FR-1, FR-7, FR-9, FR-11 to FR-13, FR-16, FR-19, NFR-4, NFR-10; C-5, C-6; DR-12,
  DR-14; sections 4, 6.1, 6.3, 6.4
- **Depends on:** T-05. **Priority:** P1
- **Work:** `TaskStore` with table creation and `CHECK` constraints, the five operations, the id
  range check, the replaceable "now" function and explicit transactions. Takes plain values only.
- **Done when:** `python -m pytest tests/api/test_store.py --no-cov` passes on temporary files,
  covering: list order including equal timestamps; an unchanged update keeps `updated_at`; ids 0,
  -1 and `2^63` report no match; a title with quotes and SQL keywords is unchanged; duplicate titles
  are allowed; `CHECK` rejects a bad value; data is identical after reopening; a deleted newest id
  is not reused, before and after reopening.

### T-08 App skeleton, startup and test fixtures

- **Files:** `app/main.py`, `tests/api/conftest.py`, `tests/api/test_startup.py`
- **Covers:** NFR-6, NFR-10, FR-19, A-17; C-9, DR-02, DR-10, DR-15; OQ-3, OQ-6; sections 3, 6.6
- **Depends on:** T-07. **Priority:** P1
- **Work:** The `FastAPI(...)` declaration in section 3, the lifespan, the one-entry environment
  variable dictionary, path logging and clear startup failures. In `conftest.py`, the autouse
  `TODO_DB_PATH` fixture and the shared client with `base_url="http://127.0.0.1"`.
- **Done when:** `python -m pytest tests/api/test_startup.py --no-cov` passes, covering: importing
  `app.main` creates no database; unset and empty both mean `todo.db` (tested in a temporary working
  directory); the path is logged; `:memory:` and a missing parent folder fail with a clear message;
  `/docs` and `/openapi.json` answer 200 and `/redoc` 404.

### T-09 Create, list and get routes

- **Files:** `app/main.py`, `tests/api/test_create_read.py`
- **Covers:** FR-7 to FR-10, FR-16, NFR-3, NFR-4, NFR-7; US-1 AC 1, 2, 5, 6
- **Depends on:** T-06, T-08. **Priority:** P1
- **Done when:** `python -m pytest tests/api/test_create_read.py --no-cov` passes, covering: 201 with
  defaults and equal timestamps ending in `Z`; `[]` when empty; newest first; unknown query
  parameters ignored; get 200 and 404; invalid create 422.

### T-10 Update and delete routes

- **Files:** `app/main.py`, `tests/api/test_update_delete.py`
- **Covers:** FR-11 to FR-13, FR-15, FR-16, FR-19, NFR-7; C-5, C-6, DR-12; US-1 AC 3, 4, 7
- **Depends on:** T-09. **Priority:** P1
- **Work:** The 404 lookup stays inside the route, not in a dependency (section 6.1).
- **Done when:** `python -m pytest tests/api/test_update_delete.py --no-cov` passes, covering:
  partial update; `null` clears or gives 422 by field; rejected request changes nothing; overdue
  task completed; a fetched task sent back whole; invalid body on a missing task is 422; `PUT` is
  405; delete is 204 and then get, patch and delete are 404; two concurrent `PATCH` requests keep
  both changes; all fields identical after a restart; a deleted id is not reused.

### T-11 Error handlers

- **Files:** `app/main.py`, `tests/api/test_errors.py`
- **Covers:** FR-17, FR-18, NFR-5, A-14 to A-16; C-3, C-4, C-8; DR-01, DR-11, DR-17; section 5.3
- **Depends on:** T-10. **Priority:** P1
- **Work:** The three handlers in section 5.3. No change to id parsing (DR-11 was rejected).
- **Done when:** `python -m pytest tests/api/test_errors.py --no-cov` passes, covering every case in
  C-3, C-4 and C-8, and `python -m pytest` passes with coverage at least 85%. What `5.0`, a
  5,000-digit id, `1_0`, `+5`, `05` and `%205` actually return is asserted and reported. A result
  other than the one OQ-4 accepted is reported to the human before going on.

### T-12 Host check

- **Files:** `app/main.py`, `tests/api/test_host_check.py`
- **Covers:** NFR-9, NFR-5; OQ-1, C-7; section 6.5
- **Depends on:** T-11. **Priority:** P1
- **Done when:** `python -m pytest tests/api/test_host_check.py --no-cov` passes every row of the
  host table and every case in C-7, and `python -m pytest` still passes.

### T-13 Cross-origin tests

- **Files:** `tests/api/test_cross_origin.py`
- **Covers:** NFR-9, D-19; C-2
- **Depends on:** T-11. **Priority:** P2
- **Done when:** `python -m pytest tests/api/test_cross_origin.py --no-cov` passes every row of the
  cross-origin table: the stated status, no `Access-Control-Allow-Origin` header and no new or
  changed row. A need to change `app/` is reported as a design problem.

### T-14 `README.md` "TODO API" section

- **Files:** `README.md`
- **Covers:** FR-24, A-33, NFR-9; DR-16, V-1
- **Depends on:** T-12. **Priority:** P2
- **Work:** Description, Python version, virtual environment setup, run command, `TODO_DB_PATH`,
  test commands and the warning not to change `--host`. No pipeline tooling in this section. The
  description sentences do not mention `todo.db` or any other variable value, because they are
  copied to the profile page, where the page checks reject them.
- **Done when:** following the section as written, with `TODO_DB_PATH` set to a temporary file,
  starts a service that answers `GET /tasks` with 200. The command output is reported.

### T-15 Page checks: structure and sample page

- **Files:** `tests/doc_sync/conftest.py`, `tests/doc_sync/structure_checks.py`,
  `tests/doc_sync/test_structure.py`
- **Covers:** FR-21, FR-22, FR-31; DR-06
- **Depends on:** T-03, T-08. **Priority:** P2
- **Work:** Checks for exactly one page, its file name and heading, every template section and field
  label read from the template, a value in every field and no `{{...}}`. `conftest.py` builds one
  complete valid sample page, including the Evidence table in the T-03 layout, for T-15 to T-17.
- **Done when:** `python -m pytest tests/doc_sync/test_structure.py --no-cov -k "not real_page"`
  passes, including failures on a missing page, a second page, a wrong title, a missing field and a
  leftover placeholder. The `real_page` test fails because the page is missing, and does not skip.

### T-16 Page checks: secrets and environment values

- **Files:** `tests/doc_sync/secret_checks.py`, `tests/doc_sync/test_secrets.py`
- **Covers:** FR-29, FR-31, A-29; DR-03, DR-06, DR-18
- **Depends on:** T-15. **Priority:** P2
- **Work:** The environment value and secret checks in section 8, using the dictionary in
  `app/main.py`. Build fake secrets by joining strings, or the gate hook rejects the file.
- **Done when:** `python -m pytest tests/doc_sync/test_secrets.py --no-cov -k "not real_page"`
  passes, including failures on `NAME=value`, `todo.db`, the current value, a fake secret,
  `user:password@` and token-only URLs, and an `app/` sample reading an unlisted variable. An empty
  value does not cause a failure.

### T-17 Page checks: evidence, facts and fixed fields

- **Files:** `tests/doc_sync/evidence_checks.py`, `tests/doc_sync/test_evidence.py`
- **Covers:** FR-26, FR-28, FR-30, FR-31, A-25; DR-05, DR-06, DR-19
- **Depends on:** T-02, T-15. **Priority:** P2
- **Done when:** `python -m pytest tests/doc_sync/test_evidence.py --no-cov -k "not real_page"`
  passes, including failures on a missing Evidence row, a cited file or line that does not exist, a
  wrong facts value and a filled Cloud Provider, Infrastructure or Deployment Pipeline; and passes
  for git command and "generation date" sources, blank or whitespace facts values, a missing key or
  file, and escaped `|` and line breaks.

### T-18 Whole-stage check

- **Files:** none expected
- **Covers:** NFR-3, NFR-7, NFR-8, NFR-10
- **Depends on:** T-04, T-13, T-14, T-16, T-17. **Priority:** P3
- **Done when:** all of these are reported with real output:
  - `python -m pytest` passes with line coverage of `app/` at least 85%;
  - `python -m pytest tests/doc_sync --no-cov -k "not real_page"` passes;
  - `python -m pytest tests/doc_sync --no-cov` fails only in `real_page` tests, for the missing page;
  - public functions have type hints, and each API behaviour has a happy-path and a not-found or
    invalid-input test;
  - `git status` shows no `.venv/`, database or coverage file.

## 5. Left to later stages

| Item | Stage |
|------|-------|
| Run Doc Sync and generate the page (FR-20 to FR-23, FR-25, FR-27) | 7 |
| `real_page` tests pass (FR-31, US-2 AC 1, 4, 5) | 7 |
| Manual fact audit, recorded in `test-report.md` (FR-32) | 7 |
| README steps in a new temporary virtual environment (FR-24, DR-07) | 7 |

Doc Sync itself is instructions, not code. Deleting the old page, stopping on a bad facts file and
removing URL credentials while generating have no automated test of the skill: stage 6 reviews the
instructions, and stage 7 checks the resulting page.

## 6. Design review findings

| Finding | Where handled |
|---------|---------------|
| DR-01 | T-11 |
| DR-02 | T-08 |
| DR-03 | T-03, T-16 |
| DR-04 | T-03 |
| DR-05 | T-17 |
| DR-06 | T-15, T-16, T-17 |
| DR-07 | T-04; run in stage 7 |
| DR-08 | T-03 |
| DR-09 | T-03 |
| DR-10 | T-08 |
| DR-11 | Rejected: no parsing change. T-11 records the behaviour. |
| DR-12 | T-07, T-10 |
| DR-13 | No task: accepted risk in section 11 |
| DR-14 | T-07 adds the `CHECK` constraints. The rejected part (schema version or column check) has no task. |
| DR-15 | T-08 turns `/redoc` off. The CDN script risk is accepted, with no task. |
| DR-16 | T-14 adds the warning. Unlimited body size is an accepted risk, with no task. |
| DR-17 | T-05, T-11 |
| DR-18 | T-16 |
| DR-19 | T-03, T-17 |
| V-1 | T-01, T-04, T-14 |
| Open action (`Read(./.env)`) | H-2 |

## 7. Requirement coverage

| Requirement | Tasks |
|-------------|-------|
| FR-1 to FR-6 | T-06, T-07 |
| FR-7 to FR-10 | T-07, T-09 |
| FR-11 to FR-13 | T-07, T-10 |
| FR-14, FR-15 | T-06, T-10 |
| FR-16 | T-07, T-09, T-10 |
| FR-17, FR-18 | T-11 |
| FR-19 | T-07, T-08, T-10 |
| FR-20 to FR-23 | T-03, T-15; stage 7 |
| FR-24 | T-14, T-04; stage 7 |
| FR-25, FR-27 | T-03, T-04; stage 7 |
| FR-26 | T-02, T-03, T-17 |
| FR-28 to FR-30 | T-03, T-16, T-17 |
| FR-31 | T-15, T-16, T-17 |
| FR-32 | T-04; stage 7 |
| FR-33 | T-03, T-04 |
| NFR-1, NFR-2 | T-01 |
| NFR-3, NFR-4 | T-06, T-07, T-09, T-18 |
| NFR-5 | T-11, T-12 |
| NFR-6 | T-08 |
| NFR-7, NFR-8 | T-05, T-06 to T-13, T-18 |
| NFR-9 | T-12, T-13, T-14 |
| NFR-10 | T-07, T-08, T-18 |

| Check | C-1 | C-2 | C-3 | C-4 | C-5 | C-6 | C-7 | C-8 | C-9 |
|-------|-----|-----|-----|-----|-----|-----|-----|-----|-----|
| Task | T-01, T-05 | T-13 | T-11 | T-11 | T-07, T-10 | T-07, T-10 | T-12 | T-11 | T-08 |
