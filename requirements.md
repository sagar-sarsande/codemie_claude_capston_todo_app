# Requirements

Source: `docs/user-stories.md` (US-1, US-2) and the human's answers in the decision log.

- `[D-n]` points to the decision log, and `[US-n AC n]` to a story's acceptance criterion.
- `[rules]` points to `.claude/rules/python.md`, and `[skill]` to
  `.claude/skills/doc-sync/SKILL.md`.
- `ASSUMPTION (A-n)` marks a choice the human has not explicitly made.

## 1. Scope

- **US-1:** a REST API for one user's TODO list, run on the user's own machine, built with
  Python, FastAPI and SQLite (fixed by `CLAUDE.md`).
- **US-2:** Documentation Sync, which scans this repository and generates its technical
  profile as a local Markdown page from `templates/Technical-App-Manifest-v1.md`.

## 2. Functional requirements

### 2.1 Task data

**FR-1** A task is returned with exactly these fields: `id`, `title`, `description`, `status`,
`priority`, `due_date`, `created_at`, `updated_at`. [D-2]

- ASSUMPTION (A-1): `id` is a positive integer assigned by the service and never reused,
  including after a delete.
- ASSUMPTION (A-2): `created_at` and `updated_at` are UTC ISO 8601 date-times with an
  explicit offset.
- ASSUMPTION (A-3): an unset `description` or `due_date` is returned as `null`, not omitted.

**FR-2** `title` is required on create. It is stored and returned with leading and trailing
whitespace removed, and must then be 1 to 200 characters. A missing, `null`, non-string, blank
or 201-character title returns 422; 1 and 200 characters are accepted. [D-9] [US-1 AC 1, 6]

**FR-3** `description` is an optional string of at most 2,000 characters: 2,000 are accepted
and 2,001 return 422. [D-2, D-9]

- ASSUMPTION (A-4): it is stored as sent, without trimming, and an empty string is kept as an
  empty string.

**FR-4** `priority` is `low`, `medium` or `high`, and is `medium` when omitted on create. Any
other value returns 422. [D-2]

**FR-5** `status` is `todo`, `in_progress` or `done`. Any status can be changed to any other,
including from `done`. Any other value returns 422. A task is complete when its status is
`done`. [D-3] [US-1 AC 3]

**FR-6** `due_date` is optional and holds a date without a time. A date earlier than today
returns 422 whenever it is sent, on create or update, even if it equals the stored value.
Today and later dates are accepted. [D-2, D-5]

- ASSUMPTION (A-5): "today" is the local calendar date of the machine running the service.
- ASSUMPTION (A-6): the only accepted format is `YYYY-MM-DD`; date-times and numbers return
  422.

**FR-7** Several tasks may have the same title. Creating or renaming a task to a title already
in use succeeds. [D-4]

### 2.2 Operations

- ASSUMPTION (A-7): the paths are `/tasks` and `/tasks/{task_id}`, create returns 201, and
  list returns a plain JSON array.

**FR-8** `POST /tasks` with a valid body returns 201 and the new task. The body holds `title`
and optionally `description`, `status`, `priority` and `due_date`. `status` may be any of its
three values and is `todo` when omitted. `updated_at` equals `created_at`.
[D-2, D-11] [US-1 AC 1]

- ASSUMPTION (A-8): on create, `null` for `description` or `due_date` means unset; `null` for
  `status` or `priority` returns 422.

**FR-9** `GET /tasks` returns 200 and every task, newest `created_at` first, with no filtering
or paging. With no tasks it returns `[]`. [D-7] [US-1 AC 2]

- ASSUMPTION (A-9): tasks with the same `created_at` are ordered by `id`, highest first.
- ASSUMPTION (A-10): unknown query parameters are ignored.

**FR-10** `GET /tasks/{task_id}` returns 200 and the matching task. [US-1 AC 2]

**FR-11** `PATCH /tasks/{task_id}` changes only the fields sent (`title`, `description`,
`status`, `priority`, `due_date`), under the rules in FR-2 to FR-6, and returns 200 and the
updated task. Omitted fields keep their values. `null` clears `description` or `due_date`. A
rejected request changes nothing. `PUT` is not supported and returns 405. [D-6] [US-1 AC 3]

- ASSUMPTION (A-11): `null` for `title`, `status` or `priority` returns 422.
- ASSUMPTION (A-12): `updated_at` changes only when a stored value changes. An empty body
  `{}`, or values equal to the stored ones, returns 200 with `updated_at` unchanged.

**FR-12** A task whose stored `due_date` has passed can still be read, updated and completed,
provided the request does not send that past date. For example, `PATCH` with only
`{"status": "done"}` returns 200 and keeps the old `due_date`. [D-5, D-6] [US-1 AC 3]

**FR-13** `DELETE /tasks/{task_id}` removes the task permanently and returns 204 with no body.
A later get, update or delete of that `id` returns 404, and the task is not listed. [D-8]
[US-1 AC 4]

### 2.3 Validation and errors

**FR-14** A create or update body containing an unknown field name, such as `titel`, returns
422 and changes nothing. [D-10] [US-1 AC 6]

**FR-15** `id`, `created_at` and `updated_at` in a create or update body are ignored: they
cause no error and change nothing. A task fetched from the API can therefore be sent back
whole with `PATCH`, unless its `due_date` has passed, in which case FR-6 returns 422. [D-10]

- ASSUMPTION (A-13): their values are not checked, so `{"id": "abc"}` causes no error. An `id`
  in the body never selects a different task from the one in the path.

**FR-16** A get, update or delete for an integer `task_id` that matches no task returns 404
with a JSON `detail` message saying the task was not found. [D-12] [US-1 AC 5]

- ASSUMPTION (A-14): this includes zero, negative and very large integers.

**FR-17** Invalid input, including malformed JSON and a non-integer `task_id`, returns 422 in
FastAPI's standard format: a `detail` list whose entries give the location and a message.
[D-12] [US-1 AC 6]

- ASSUMPTION (A-15): when a request is invalid and its task does not exist, 422 is returned
  rather than 404.

**FR-18** An unexpected failure returns 500 with a generic JSON body. [D-12]

- ASSUMPTION (A-16): the body is `{"detail": "Internal Server Error"}`.

### 2.4 Persistence

**FR-19** Tasks are stored in SQLite. After the service is stopped and started against the
same database, all tasks are returned with identical field values. [US-1 AC 7]

- ASSUMPTION (A-17): the database path comes from the environment variable `TODO_DB_PATH`,
  defaults to `todo.db`, and the file is created if missing.

### 2.5 Documentation Sync

**FR-20** Doc Sync generates the profile page of this repository. [US-2]

- ASSUMPTION (A-18): it runs on demand and in the verify stage, and each run overwrites the
  previous page, leaving one page.

**FR-21** The page is titled `<App Name> - Technical Profile (Auto-Generated)` and written to
`docs/generated/`. [skill] [US-2 AC 4]

- ASSUMPTION (A-19): that title is both the file name (with `.md`) and the level-1 heading,
  replacing the template's heading.
- ASSUMPTION (A-20): App Name and Current Version are the title and version declared in the
  FastAPI application code. A framework default that the code does not declare is not
  evidence.
- ASSUMPTION (A-21): the page is local Markdown only. Publishing to Confluence is out of scope,
  as the skill states.

**FR-22** The page keeps all seven template sections and every template field. Each
`{{Placeholder}}` is replaced by a value or `Not Found`, and none remains. [US-2 AC 1]

**FR-23** The scan reads the README, configuration files and the facts file (FR-26) first,
then entry points, CI and container files and other application code. [D-13] [US-2 AC 2]

- ASSUMPTION (A-22): where sources disagree, configuration and code win over README prose.
- ASSUMPTION (A-23): the scan skips `.claude/`, `.sdlc/`, `.codemie/`, `.env`, `templates/`,
  `docs/` and the pipeline documents (`CLAUDE.md`, `requirements.md`, `architecture.md`,
  `design-review.md`, `impl-plan.md`, `code-review.md`, `test-report.md`,
  `PR_DESCRIPTION.md`, `CHANGELOG.md`). It does not skip `README.md` or the facts file.

**FR-24** The implementation stage adds an application section to `README.md` with a
description of the TODO API and instructions to run it. The profile's Description comes from
that section, and pipeline tooling is not reported as part of the application. Following the
instructions starts a service that answers `GET /tasks` with 200. [D-14] [US-2 AC 2]

**FR-25** Every value on the page comes from a repository file, local git information or the
generation date. A fact without such evidence is `Not Found`; nothing is guessed. [D-13]
[US-2 AC 3]

**FR-26** A facts file in the repository supplies Service Owner, Business Impact, On-Call
Rotation, JIRA Board and Maintainers. The implementation stage adds it with all five fields
empty and no sample values; the human fills it in at any time. A filled field appears on the
page as written and is cited in the Evidence table. A blank field shows `Not Found`.
[D-13] [US-2 AC 3]

- ASSUMPTION (A-24): the file is `app-facts.toml` in the repository root, with the text keys
  `service_owner`, `business_impact`, `on_call_rotation`, `jira_board` and `maintainers`, each
  initially `""`.
- ASSUMPTION (A-25): a whitespace-only value, a missing key or a missing file also gives
  `Not Found`. A file that is not valid TOML stops Doc Sync with an error naming the file.
- ASSUMPTION (A-26): the facts file is the only source for these five fields. For example, git
  author names are not used as Maintainers.

**FR-27** Main Branch and GitHub Repository come from local git information, and Last Updated
is the date the page was generated. [D-13, D-18]

- ASSUMPTION (A-27): Last Updated uses the local date in the format `YYYY-MM-DD`.
- ASSUMPTION (A-28): Main Branch is the local branch `main`, not the branch checked out at
  generation time. With no remote configured, GitHub Repository is `Not Found`. Credentials in
  a remote URL are never shown.

**FR-28** The page ends with an Evidence table that gives the source of every value other than
`Not Found`: `file:line`, the git information used, or "generation date". [skill, D-13]

**FR-29** Only environment variable names appear on the page. It contains no environment
variable values, including defaults written in code, and no secret values. `.env` is never
read. [US-2 AC 5]

**FR-30** Cloud Provider, Infrastructure and Deployment Pipeline show `Not Found`, because the
repository holds no container, cloud or CI files. [D-17] [US-2 AC 3]

**FR-31** Automated checks on this repository's page fail if it is missing, lacks a template
section or field, still contains a placeholder, has the wrong title, or contains a secret or
environment variable value. [D-15] [US-2 AC 1, 4, 5]

- ASSUMPTION (A-29): the value check looks for `NAME=value` forms, the default values in code
  and current values of the application's variables, and known secret formats.
- ASSUMPTION (A-30): the page checks run after generation in the verify stage and can be run
  separately, so the API tests pass before the page exists.

**FR-32** In the verify stage a manual audit compares every stated value with its cited
evidence, confirms that each `Not Found` field has none, and records the result in
`test-report.md`. [D-15] [US-2 AC 3]

**FR-33** The implementation stage updates the Doc Sync instructions, which now conflict with
D-13. After the update they allow the evidence sources in FR-25, include the facts file in the
scan and use the source forms in FR-28. The conflicts are: [D-13]

- `.claude/skills/doc-sync/SKILL.md` accepts only evidence in a file, does not list the facts
  file and cites only `file:line`.
- `.claude/agents/repo-scanner.md` cites only `file:line`. It also has no tool that can run git
  commands, so the architecture must say how git information is obtained.
- `.claude/agents/verifier.md` requires a repository file behind every fact.

## 3. Non-functional requirements

**NFR-1** The application uses Python, FastAPI and SQLite. [`CLAUDE.md`]

- ASSUMPTION (A-31): Python 3.11 or later.

**NFR-2** Every dependency in `requirements.txt` is pinned to an exact version (`==`). [rules]

**NFR-3** Public functions have type hints, and every request body and path parameter is
validated with Pydantic or FastAPI types. Checked in code review. [rules]

**NFR-4** SQL is parameterised or issued through an ORM, never built from strings. A title
containing quotes and SQL keywords is stored and returned unchanged. [rules]

**NFR-5** Every error response has a JSON body and the matching status code, with no stack
trace or internal detail. [rules, D-12]

**NFR-6** No secrets are in the code; configuration comes from environment variables. [rules]

**NFR-7** Each API behaviour has a happy-path test and a not-found or invalid-input test.
[rules]

**NFR-8** Line coverage of `app/` is at least 85%, enforced in test configuration so that the
test run fails below it. 85.00% passes. [D-16]

- ASSUMPTION (A-32): coverage is compared at two decimals, so 84.99% fails rather than being
  rounded up.

**NFR-9** The service needs no login and is reachable only from the machine it runs on. [D-1]
Cross-origin browser access (CORS) is not enabled: a request or preflight `OPTIONS` request
carrying another origin's `Origin` header gets a response without an
`Access-Control-Allow-Origin` header. [D-19]

- ASSUMPTION (A-33): local-only access is met by the documented run command, which listens on
  `127.0.0.1`.

**NFR-10** Tests never read or change the user's own tasks.

- ASSUMPTION (A-34): tests use a temporary database.

## 4. Out of scope

- Login, multiple users and access from other machines. [D-1]
- Calls to the API from web pages served from another origin. [D-19]
- Any duplicate-title check. [D-4]
- Full replacement with `PUT`, soft delete and restore. [D-6, D-8]
- Filtering, searching, paging and choice of sort order. [D-7]
- Checking Doc Sync against other repositories. [D-15]
- Containers, CI and deployment. [D-17]
- ASSUMPTION (A-35): a user interface, due-date reminders and performance targets.

### Possible future work

- Container and CI files: "not now but we think for future". [D-17]

## 5. Open questions

None.

## 6. Decision log

The human's answers as relayed to the requirements stage on 2026-12-23. They replace all
earlier decisions.

| ID | Question | Human's answer |
|----|----------|----------------|
| D-1 | Who can use the API, and does it need a login? | One user, no login, local machine only. |
| D-2 | Which optional fields does a task have? | `description`, `due_date` and `priority` (`low`, `medium`, `high`; default `medium`). `id`, status, `created_at` and `updated_at` are always there. |
| D-3 | How is a task marked complete? | `status` of `todo`, `in_progress` or `done`, with any change allowed, including reopening. |
| D-4 | Can two tasks have the same title? | Yes. No duplicate check. |
| D-5 | Can a due date be in the past? | No. A past date is always rejected with 422 when sent, on create or update, even if equal to the stored value. Today or later is accepted. |
| D-6 | How does editing a task work? | First choice: full replacement (`PUT`). Final choice: partial update (`PATCH`) only, after being told that `PUT` combined with D-5 would stop overdue tasks being completed. Only the fields sent change; `null` clears `description` or `due_date`. |
| D-7 | What does listing tasks support? | All tasks, newest first; no filter or paging. |
| D-8 | What happens when a task is deleted? | Permanent; deleting again returns 404. |
| D-9 | What are the text rules for title and description? | Title trimmed, 1-200 characters, blank rejected; description up to 2,000 characters. |
| D-10 | What happens to fields the client cannot set? | Unknown names return 422; `id`, `created_at` and `updated_at` are ignored. |
| D-11 | Can `status` be set on create? | Yes, optionally, to any of the three values; default `todo`. |
| D-12 | What do error responses look like? | FastAPI's standard format: a `detail` message for 404 and a list of field problems for 422. Generic JSON 500 for unexpected failures. |
| D-13 | What can the profile use as a source of facts? | Repository files, local git information, the generation date, and a facts file for service owner, business impact, on-call rotation, JIRA board and maintainers. The file is added empty in the implementation stage and the human fills it in; blank fields show `Not Found`. No sample or invented values. |
| D-14 | Where does the application description come from? | A new application section in `README.md`, with run instructions. |
| D-15 | How is Doc Sync proven? | Automated checks on this repository's page plus a manual fact audit. |
| D-16 | What test coverage is required? | At least 85% line coverage of the application code; the test run fails below that. |
| D-17 | Are container or CI files included? | "not now but we think for future". Out of scope now. |
| D-18 | `CLAUDE.md` accepts only repository files as evidence, while D-13 also allows local git information and the generation date. Which applies to the profile page? | D-13 applies, and the exception is added to `CLAUDE.md`. |
| D-19 | Can web pages served from another origin call the API? | No, not for now. |
