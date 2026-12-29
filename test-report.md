# Test report (stage 7)

Date: 2026-12-24. Branch: `feature/todo-api`. Commit under test: `022e98a` plus the
uncommitted files listed in section 1. Python 3.15.2 on Windows 11.

## Summary

| Check | Result |
|-------|--------|
| `python -m pytest` | 510 passed, `app/` line coverage 100.00% |
| `python -m pytest tests/doc_sync --no-cov` | 179 passed |
| Page audit: 17 stated values | All match the code, configuration or git. 2 incomplete citations found and fixed (A-1, A-2) |
| Page audit: 13 `Not Found` fields | All confirmed. 1 judgement call recorded (J-1) |
| Page audit: structure, placeholders, tooling, secrets | Passed |
| README steps in a new temporary environment | `GET /tasks` answered 200 |

No test failed. No application file was changed. After the audit, two citations were added to
the page at the human's request (section 7).

## 1. Tests added

| File | Added | Why |
|------|-------|-----|
| `tests/api/test_live_server.py` (new, 2 tests) | Starts `uvicorn app.main:app` as a real process on 127.0.0.1, calls it over a socket, stops it, starts it again on the same database | No test ran the service outside `TestClient` (FR-19, FR-24) |
| `tests/api/test_update_delete.py` (7 tests) | All six changes between the three statuses; rename to a title already in use | Only some status changes were tested (FR-5); the rename response was not asserted (FR-7) |
| `tests/api/test_dependencies.py` (new, 7 tests) | Every requirement is pinned with `==` | No test for NFR-2 |

The API tests went from 494 (the count in `code-review.md`) to 510. The live server tests use
a temporary database and stop only the processes they start.

## 2. `python -m pytest`

Command: `.\.venv\Scripts\python.exe -m pytest` (exit code 0)

```
============================= test session starts =============================
platform win32 -- Python 3.15.2, pytest-9.2.0, pluggy-1.7.0
rootdir: C:\Users\SagarSarsande\Desktop\Capston_Projects\claude_capston_project
configfile: pyproject.toml
testpaths: tests/api
plugins: anyio-4.16.0, platformdirs-4.16.0, cov-7.1.0
collected 510 items

tests\api\test_create_read.py ...................................        [  6%]
tests\api\test_cross_origin.py .................                         [ 10%]
tests\api\test_dependencies.py .......                                   [ 11%]
tests\api\test_errors.py ............................................... [ 20%]
.....................................................                    [ 31%]
tests\api\test_host_check.py ........................................... [ 39%]
............................                                             [ 45%]
tests\api\test_live_server.py ..                                         [ 45%]
tests\api\test_schemas.py .............................................. [ 54%]
........................................................................ [ 68%]
...............................................                          [ 77%]
tests\api\test_startup.py .................                              [ 81%]
tests\api\test_store.py ....................................             [ 88%]
tests\api\test_update_delete.py ........................................ [ 96%]
....................                                                     [100%]

=============================== tests coverage ================================
_______________ coverage: platform win32, python 3.15.2-final-0 _______________

Name              Stmts   Miss    Cover   Missing
-------------------------------------------------
app\__init__.py       0      0  100.00%
app\main.py          95      0  100.00%
app\schemas.py       43      0  100.00%
app\store.py         82      0  100.00%
-------------------------------------------------
TOTAL               220      0  100.00%
Required test coverage of 85.0% reached. Total coverage: 100.00%
============================ 510 passed in 19.00s =============================
```

### Coverage gate failing below 85%

A deliberate partial run, to show that the gate fails the run:
`.\.venv\Scripts\python.exe -m pytest tests/api/test_dependencies.py -q` (exit code 1).
Last lines:

```
TOTAL               220    107  51.36%
FAIL Required test coverage of 85.0% not reached. Total coverage: 51.36%
7 passed in 0.35s
```

### The user's database

`todo.db` in the repository root was 12288 bytes, last written
`2026-12-24T08:23:54.7285769Z`, both before the test runs and after them (NFR-10). Its
contents were not opened.

## 3. `python -m pytest tests/doc_sync --no-cov`

Command: `.\.venv\Scripts\python.exe -m pytest tests/doc_sync --no-cov` (exit code 0)

```
============================= test session starts =============================
platform win32 -- Python 3.15.2, pytest-9.2.0, pluggy-1.7.0
rootdir: C:\Users\SagarSarsande\Desktop\Capston_Projects\claude_capston_project
configfile: pyproject.toml
plugins: anyio-4.16.0, platformdirs-4.16.0, cov-7.1.0
collected 179 items

tests\doc_sync\test_evidence.py ........................................ [ 22%]
................................................                         [ 49%]
tests\doc_sync\test_secrets.py ......................................... [ 72%]
........................                                                 [ 85%]
tests\doc_sync\test_structure.py ..........................              [100%]

============================= 179 passed in 1.11s =============================
```

## 4. Page audit

Page: `docs/generated/TODO API - Technical Profile (Auto-Generated).md`. Each cited line was
printed from the file and compared by hand.

### 4.1 Stated values

| Field | Value on the page | Evidence checked | Result |
|-------|-------------------|------------------|--------|
| Application Name | TODO API | `app/main.py:91` `title="TODO API",` | Matches |
| Description | TODO API is a REST API for keeping a list of tasks ... only from the machine it runs on. | `README.md:152-155` | Matches word for word |
| Language/Runtime | Python 3.11 or later | `README.md:157` "It needs Python 3.11 or later." | Matches |
| Frameworks | FastAPI; Starlette; Pydantic | `app/main.py:11`, `:15`, `app/schemas.py:5` (imports); `requirements.txt:1-3` | Matches |
| Primary Database | SQLite | `app/store.py:1` `import sqlite3`, `:135` `sqlite3.connect(`; `README.md:152` | Matches |
| Entry Points | `app.main:app`, run with `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000` | `app/main.py:90` `app = FastAPI(`; `README.md:175` | Matches |
| Endpoints | POST /tasks; GET /tasks; GET, PATCH and DELETE /tasks/{task_id} | `app/main.py:137`, `:142`, `:147`, `:155`, `:165` (the five route decorators; there are no others) | Matches |
| Dependency List | fastapi==0.167.0; pydantic==2.14.4; starlette==1.10.0; uvicorn==0.56.0; httpx2==2.12.0 (dev); pytest==9.2.0 (dev); pytest-cov==7.1.0 (dev) | `requirements.txt:1-4`; `requirements-dev.txt:2-4` | Matches; no pin is left out |
| Main Branch | main | `git branch --list main` gave `  main`; the checked-out branch is `feature/todo-api` | Matches |
| Build Tool | pip | `README.md:166`, `:196` (`python -m pip install`) | Matches |
| Environment Variables (names only) | TODO_DB_PATH | `app/main.py:22`, `:45`; `README.md:188` | Matches; name only |
| Test Frameworks | pytest; pytest-cov | `requirements-dev.txt:3`, `:4`; `pyproject.toml:1` `[tool.pytest.ini_options]` | Matches |
| Code Coverage Goal | 85% | `pyproject.toml:6` `fail_under = 85` | Matches |
| Observability/Logging | Python logging through the `uvicorn.error` logger; the database path is logged at startup | `app/main.py:2`, `:37`, `:52`, `:64` | Matches (`:64` added, see A-1) |
| API Documentation | Interactive API documentation at /docs (http://127.0.0.1:8000/docs) | `app/main.py:93` `docs_url="/docs",`; `README.md:178`, `:179` | Matches (`:178` added, see A-2) |
| Current Version | 1.0.0 | `app/main.py:92` `version="1.0.0",` | Matches |
| Last Updated | 2026-12-24 | generation date; the local date of this audit is 2026-12-24 | Matches |

### 4.2 `Not Found` fields

| Field | What was checked for evidence | Result |
|-------|-------------------------------|--------|
| Service Owner | `app-facts.toml:1` is `""` | Confirmed |
| Business Impact | `app-facts.toml:2` is `""` | Confirmed |
| Cloud Provider | No container, cloud or CI file found; nothing in `app/` or the configuration files names a provider | Confirmed |
| Infrastructure | Same search | Confirmed |
| Upstream Dependencies | No outbound call or HTTP client in `app/`; see J-1 | Confirmed |
| Downstream Consumers | `README.md` says "Clients can ..." and names no consumer | Confirmed |
| External APIs | No outbound call in `app/`; `httpx2` is a development dependency; see J-1 | Confirmed |
| Deployment Pipeline | No CI file found | Confirmed |
| Security Scanning | No scanner is configured in the files the skill scans. The `pip-audit` run is recorded only in `code-review.md`, which the skill skips | Confirmed |
| GitHub Repository | `git remote` printed nothing | Confirmed |
| JIRA Board | `app-facts.toml:4` is `""` | Confirmed |
| On-Call Rotation | `app-facts.toml:3` is `""` | Confirmed |
| Maintainers | `app-facts.toml:5` is `""`; git authors are not an accepted source | Confirmed |

### 4.3 Page rules

| Rule | Result |
|------|--------|
| All seven template sections and all 30 fields present | Passed |
| File name and level-1 heading | Passed |
| No `{{placeholder}}` left | Passed |
| Evidence table last, one row per stated value, page order, none for `Not Found` | Passed (17 rows) |
| No agent, skill, hook or pipeline document listed as part of the application | Passed. "(via Claude Doc Sync)" is the template's own text |
| No secret and no environment variable value; the default `todo.db` does not appear | Passed |

## 5. README check

Environment: `python -m venv <temp>\venv` under `%LOCALAPPDATA%\Temp`, outside the
repository, with `TODO_DB_PATH` set to `<temp>\tasks.db`. Activation worked. Lines marked
`[...]` are omitted; everything else is as printed.

```
temp folder: C:\Users\SagarSarsande\AppData\Local\Temp\readme-check-0e3f0f5990a2434787d0b09f727804d1
> python -m venv <temp>\venv
exit=0
> <temp>\venv\Scripts\Activate.ps1
activated
python -> C:\Users\SagarSarsande\AppData\Local\Temp\readme-check-0e3f0f5990a2434787d0b09f727804d1\venv\Scripts\python.exe
> python -m pip install -r requirements.txt
[... download and collection lines ...]
Successfully installed annotated-doc-0.0.7 annotated-types-0.8.0 anyio-4.16.0 click-8.5.1 fastapi-0.167.0 h11-0.16.0 idna-3.22 opentelemetry-api-1.46.2 pydantic-2.14.4 pydantic-core-2.50.5 starlette-1.10.0 typing-extensions-4.16.0 typing-inspection-0.4.5 uvicorn-0.56.0
[... pip upgrade notice ...]
exit=0
port 8000 listeners before start: 0
> python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
started process id 6812
> GET http://127.0.0.1:8000/tasks
status=200 body=[]
> GET http://127.0.0.1:8000/docs
status=200
listen address: 127.0.0.1
database file created: True
child process ids of the service: 38752,34736
port 8000 listeners after stop: 0
--- service stdout
INFO:     127.0.0.1:55169 - "GET /tasks HTTP/1.1" 200 OK
INFO:     127.0.0.1:55169 - "GET /docs HTTP/1.1" 200 OK
--- service stderr
INFO:     Started server process [34736]
INFO:     Waiting for application startup.
INFO:     Database path: C:\Users\SagarSarsande\AppData\Local\Temp\readme-check-0e3f0f5990a2434787d0b09f727804d1\tasks.db
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
> python -m pip install -r requirements-dev.txt
[... download and collection lines ...]
Successfully installed colorama-0.4.6 coverage-7.18.0 httpcore2-2.12.0 httpx2-2.12.0 iniconfig-2.3.1 packaging-26.4 pluggy-1.7.0 pygments-2.21.1 pytest-9.2.0 pytest-cov-7.1.0 truststore-0.10.5
[... pip upgrade notice ...]
exit=0
> python -m pytest
[... test progress and coverage table, same files as section 2 ...]
TOTAL               220      0  100.00%
Required test coverage of 85.0% reached. Total coverage: 100.00%
============================ 510 passed in 19.54s =============================
exit=0
temp folder still exists: False
```

Differences from the README text:

- The environment was created in a temporary folder, not in `.venv`.
- The service was started in the background and stopped by its process id, not with Ctrl+C.

A first attempt stopped before installing or starting anything: the check script compared
the short (8.3) form of `%TEMP%` with the long path of `python`, and aborted itself. Its
folder was deleted, and the run above is the second attempt.

## 6. Requirement-to-test table

Test names are in `tests/api/` or `tests/doc_sync/`. "Manual" means checked by hand here.

| Requirement | Tests or check |
|-------------|----------------|
| FR-1 task fields, ids | `test_create_with_only_a_title_returns_201_with_the_defaults`, `test_stored_task_with_a_past_due_date_is_returned_with_all_eight_fields`, `test_deleted_id_is_not_reused_before_or_after_a_restart` |
| FR-2 title | `test_title_is_trimmed`, `test_title_of_1_to_200_characters_after_trimming_is_accepted`, `test_blank_too_long_or_non_text_title_is_rejected`, `test_invalid_create_returns_422_and_stores_nothing` |
| FR-3 description | `test_description_up_to_2000_characters_is_kept_as_sent`, `test_too_long_or_non_text_description_is_rejected` |
| FR-4 priority | `test_each_status_and_priority_is_accepted`, `test_unknown_status_or_priority_is_rejected` |
| FR-5 status | `test_patch_allows_every_change_of_status` (new), `test_patch_can_reopen_a_done_task`, `test_unknown_status_or_priority_is_rejected` |
| FR-6 due date | `test_due_date_today_or_later_is_accepted`, `test_past_or_wrongly_formatted_due_date_is_rejected`, `test_today_is_the_local_calendar_date`, `test_overdue_task_rejects_its_own_past_due_date_sent_back` |
| FR-7 duplicate titles | `test_two_tasks_may_have_the_same_title`, `test_patch_may_rename_a_task_to_a_title_in_use` (new), `test_duplicate_titles_are_allowed` |
| FR-8 create | `test_create_with_every_field_returns_the_values_sent`, `test_null_means_unset_on_create` |
| FR-9 list | `test_list_with_no_tasks_returns_an_empty_array`, `test_list_returns_the_newest_task_first`, `test_list_ignores_unknown_query_parameters` |
| FR-10 get | `test_get_returns_the_matching_task`, `test_get_of_a_missing_task_returns_404` |
| FR-11 patch | `test_patch_changes_only_the_field_sent`, `test_patch_with_null_clears_an_optional_field`, `test_patch_with_null_for_a_required_field_returns_422_and_changes_nothing`, `test_rejected_patch_changes_nothing`, `test_patch_that_changes_no_value_keeps_updated_at`, `test_put_returns_405_and_changes_nothing` |
| FR-12 overdue task | `test_overdue_task_can_be_completed_and_keeps_its_due_date` |
| FR-13 delete | `test_delete_returns_204_with_no_body_and_the_task_is_gone`, `test_delete_of_a_missing_task_returns_404_and_deletes_nothing` |
| FR-14 unknown fields | `test_unknown_field_is_rejected`, `test_rejected_patch_changes_nothing` |
| FR-15 server-set fields | `test_create_ignores_the_id_and_timestamps_sent`, `test_patch_ignores_the_id_and_timestamps_sent`, `test_fetched_task_sent_back_whole_is_accepted_and_unchanged` |
| FR-16 not found | `test_get_of_a_missing_task_returns_404`, `test_patch_of_a_missing_task_returns_404_and_creates_nothing`, `test_integer_id_that_no_task_can_have_returns_404` |
| FR-17 invalid input | `test_malformed_json_returns_422_with_the_position`, `test_get_with_an_id_that_is_not_an_integer_returns_422`, `test_invalid_body_on_a_missing_task_returns_422_not_404`, `test_unencodable_input_returns_422_and_changes_nothing` |
| FR-18 500 | `test_store_error_returns_500_with_a_generic_json_body`, `test_500_body_does_not_include_the_error_message` |
| FR-19 persistence | `test_all_fields_are_identical_after_a_restart`, `test_data_is_identical_after_reopening`, `test_tasks_survive_a_restart_of_the_real_service` (new) |
| FR-20 page generated | `test_real_page_has_the_template_structure`; the Doc Sync run itself was done before this stage |
| FR-21 title and file name | `test_real_page_has_the_template_structure`, `test_wrong_file_name_fails`, `test_wrong_title_fails` |
| FR-22 sections and fields | `test_real_page_has_the_template_structure`, `test_each_missing_section_fails`, `test_leftover_placeholder_fails` |
| FR-23 scan order | No test. The order of a scan cannot be checked from the page |
| FR-24 README section | README check (section 5); `test_tasks_survive_a_restart_of_the_real_service` |
| FR-25 evidence only | `test_real_page_cites_existing_evidence` (source form and existence); manual audit (values) |
| FR-26 facts file | `test_real_page_shows_the_facts_file_values`, `test_filled_fact_is_shown_as_written`, `test_blank_or_missing_fact_must_show_not_found`, `test_unusable_facts_file_fails` |
| FR-27 git facts and date | `test_source_that_fits_the_field_passes`, `test_bad_source_fails` (source form); manual audit (values) |
| FR-28 Evidence table | `test_real_page_cites_existing_evidence`, `test_missing_evidence_row_fails` |
| FR-29 names only | `test_real_page_has_no_environment_values_or_secrets`, `test_the_application_reads_only_listed_variables`; manual audit |
| FR-30 fixed `Not Found` | `test_real_page_states_nothing_about_cloud_or_deployment`, `test_filled_fixed_field_fails` |
| FR-31 automated page checks | All of `tests/doc_sync/` |
| FR-32 manual audit | Section 4 |
| FR-33 instruction updates | Manual: `SKILL.md`, `repo-scanner.md` and `verifier.md` allow the three sources, the facts file and the git source forms |
| NFR-1 stack | Both test commands, on Python 3.15.2 only |
| NFR-2 pinned versions | `test_every_requirement_is_pinned_to_an_exact_version` (new) |
| NFR-3 type hints and validation | Code review (stage 6); no test |
| NFR-4 safe SQL | `test_title_with_quotes_and_sql_keywords_is_returned_unchanged`, `test_title_with_quotes_and_sql_keywords_is_unchanged` |
| NFR-5 JSON errors | `test_errors.py`, `test_host_check.py`, `test_real_service_answers_bad_requests_with_json_errors` (new) |
| NFR-6 no secrets in code | Manual: the three modules in `app/` hold none and read their one setting from the environment |
| NFR-7 happy and failure tests | The rows above |
| NFR-8 coverage gate | Section 2: 100.00% passes, and a 51.36% run fails |
| NFR-9 local only | `test_cross_origin.py`, `test_host_check.py`; README check (listens on 127.0.0.1 only) |
| NFR-10 user's tasks untouched | Temporary database fixture; `todo.db` unchanged (section 2) |

## 7. Failures, findings and gaps

### Failures

No test and no README step failed.

### Audit findings (fixed)

Found by the verifier and fixed by the main session afterwards. The page checks were run again.

| ID | Severity | Finding | Fix |
|----|----------|---------|-----|
| A-1 | Low | Observability/Logging says the path is logged "at startup". The cited lines (`app/main.py:2`, `:37`, `:52`) show the logger and the log call, not when it runs. | Added `app/main.py:64` (`_open_store()` inside `lifespan`). |
| A-2 | Low | API Documentation says "Interactive API documentation". Only `README.md:179` was cited, and "Interactive" is on line 178. | Added `README.md:178`. |

### Judgement call for the reviewer

- J-1: `README.md:179-180` says the `/docs` page loads its scripts from a public CDN. No CDN
  is named, and the browser loads it, not the application's code. `Not Found` for Upstream
  Dependencies and External APIs was accepted on that basis.

### Gaps: not tested or not run

- Python 3.11 to 3.14. Only 3.15.2 was run.
- Behaviour in a real browser, including whether `/docs` renders and can send requests.
- Stopping the service with Ctrl+C. It was ended by process id, so a graceful shutdown of the
  real process was not run; the shutdown handler is tested only through `TestClient`.
- The README path for blocked activation, and its `$env:TODO_DB_PATH = "$HOME\my-tasks.db"`
  example, as written.
- The automated page checks do not compare a value with the content of its cited line. Only
  the manual audit does, so it is needed again after each Doc Sync run.
- No automated test of the Doc Sync skill's own steps: deleting the old page, stopping on a
  bad facts file, and removing credentials from a remote URL. With no remote, URL cleaning
  did not run on real data.
- The real-page secret check compares against the current `TODO_DB_PATH` only when it is set.
  It was not set for this run, so the default value and the patterns were what was checked.
- Load and multi-process database access were not tested in this stage.

### Note on the session

The first shell command of this stage was blocked by the SDLC gate hook, because a filter in
it named the approval-state folder (it was meant to leave that folder out of a file list).
The command was dropped and the git information was read without the filter. Nothing in the
approval state, the hooks or the settings was read or changed.
