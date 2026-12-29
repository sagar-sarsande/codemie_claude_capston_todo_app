# Design review

Review of `architecture.md` against `requirements.md` and `docs/user-stories.md`, done on
2026-12-24 by the `design-reviewer` agent.

## Result

No blockers. 1 High, 9 Medium and 9 Low findings.

| Decision | Count | Findings |
|----------|-------|----------|
| Accepted | 17 | DR-01 to DR-10, DR-12, DR-13, DR-15 to DR-19 |
| Accepted in part | 1 | DR-14 |
| Rejected | 1 | DR-11 |
| Deferred | 0 | none |

The human also asked for Python to run in a virtual environment (V-1), which is accepted.

Decisions were made by the human, who was shown the findings with a recommendation for each and
accepted the recommendations.

**Limits of the review:** no code was run. A search of the installed library folders was denied, so
the reviewer did not verify the FastAPI and Starlette line references in sections 5.3 and 6.5 of
`architecture.md`, and its statements about library behaviour come from its own knowledge. Checks
C-1 to C-9 test the behaviour in the implementation stage.

## Findings

| ID | Severity | Finding | Decision | Change in `architecture.md` (section) |
|----|----------|---------|----------|----------------------------------------|
| DR-01 | High | The 400-to-422 response had no defined body, so a non-UTF-8 JSON body could return a text `detail` instead of the list FR-17 requires. | Accepted | Body defined; handler passes other statuses through (5.3, C-3) |
| DR-02 | Medium | A test that starts the app without setting `TODO_DB_PATH` would open the user's database (NFR-10). | Accepted | Autouse fixture; variable read in the lifespan (3, 8) |
| DR-03 | Medium | Removing only `user:password@` leaves a token-only URL such as `https://TOKEN@host` on the page. | Accepted | All user information and query strings removed (7.2) |
| DR-04 | Medium | A failed run left the previous page, which would still pass the checks. | Accepted | Old page deleted before generating (7.1, 8) |
| DR-05 | Medium | No automated check covered the Evidence table, facts file values or the fixed `Not Found` fields. | Accepted | Three checks added (8) |
| DR-06 | Medium | The page checks were never tested, so a check that cannot fail would look like a pass. | Accepted | Checks run on broken pages (8) |
| DR-07 | Medium | Nothing verified that following the README starts the service (FR-24). | Accepted | Verifier runs the steps in a new virtual environment (8) |
| DR-08 | Medium | Pipeline text in `README.md` and `tests/doc_sync` could be reported as part of the application. | Accepted | Only the "TODO API" section used; `tests/doc_sync` skipped (7.1, 7.3) |
| DR-09 | Medium | The planned skill changes omitted A-19, A-22, A-27 and A-28. | Accepted | Rules listed; main-session steps marked (7.3) |
| DR-10 | Medium | A wrong database path failed silently, and `:memory:` started and then returned 500. | Accepted | Path logged; startup fails with a message (6.6, C-9) |
| DR-11 | Low | Ids such as `1_0`, `+5`, `05` and `%205` are probably accepted, although FR-17 wants 422 for non-integers. | **Rejected** | No change to parsing. C-4 records the behaviour (6.4, OQ-5) |
| DR-12 | Low | SQLite transaction mode, timeout and connection closing were unstated. | Accepted | Settings stated; concurrent-update test (6.1, 8) |
| DR-13 | Low | Without a version check, one client can overwrite another's edit. | Accepted | Recorded as an accepted risk (11) |
| DR-14 | Low | The schema was trusted without checks. | **In part** | `CHECK` constraints on `status` and `priority` (4). No schema version or column check |
| DR-15 | Low | `/redoc` and `/openapi.json` were not in the design, and `/docs` loads CDN scripts. | Accepted | `/redoc` off; `/openapi.json` and the risk recorded (5.1, 11) |
| DR-16 | Low | The host check does not restrict access if `--host` changes, and body size is unlimited. | Accepted | Recorded as risks; README warning (6.6, 11) |
| DR-17 | Low | The 84.99% check could not be run as written, and nothing tested the 500 handler. | Accepted | Throwaway module; new check (C-1, C-8) |
| DR-18 | Low | An unset variable's empty value would match any page, and reads outside `main.py` were missed. | Accepted | Empty values skipped; other reads fail the check (8) |
| DR-19 | Low | Non-text and multi-line facts file values were undefined. | Accepted | Non-text stops the run; `\|` and line breaks escaped (7.1) |
| V-1 | Request | The design had no virtual environment. | Accepted | `.venv` setup and use (2, 6.6, 8, C-1) |

V-1 has one consequence: `.venv` starts empty, so stage 5 needs access to pypi.org for every
package, not only `pytest-cov` and `httpx2`.

## Questions answered

| ID | Question | Answer |
|----|----------|--------|
| Q1 (OQ-5) | Should ids such as `1_0`, `+5`, `05` and `%205` be accepted, or return 422? | Leave them to the default parsing, so `DELETE /tasks/1_0` would delete task 10. |
| Q2 (OQ-6) | Keep `/docs` with CDN scripts? | Keep it, with `/redoc` off. |
| Q3 (OQ-7) | Enforce "`.env` is never read", or rely on instructions? | Enforce it with a deny rule. |
| Q4 (OQ-8) | Facts file value that is not text: error or `Not Found`? | Stop with an error. |

## Open action for the human

Add `Read(./.env)` to `permissions.deny` in `.claude/settings.json` (Q3). Only the human may change
that file. Not done at the time of this review.
