# Code review (stage 6)

Scope: `main...HEAD` on `feature/todo-api` plus uncommitted changes. Reviewed on 2026-12-24
by the `code-reviewer` agent using the `peer-review` skill. Findings 1 and 8 were also
checked by the main session.

## Verdict

No blocker or high-severity finding. 1 medium and 8 low. The human chose to fix all of them.
Findings 1 to 7 and 9 are fixed; finding 8 is closed by the stage 6 commit. The fixes were
tested but not reviewed a second time.

## Findings

Line numbers refer to the code as reviewed, before the fixes.

| # | Severity | Where | Problem | How verified | Outcome |
|---|----------|-------|---------|--------------|---------|
| 1 | Medium | `tests/doc_sync/secret_checks.py:25-27` | The secret check needed `=` directly after `secret`, `token`, `password` or `api_key`, so `SECRET_KEY=`, `AccountKey=`, `password: value` and `Authorization: Bearer` lines passed, against FR-31. | Reproduced | Fixed: name suffixes and `account_key`, a colon form and an authorization-header form. Tests added. |
| 2 | Low | `app/store.py:9`, `:116-121` | Under 16 concurrent clients some writes returned 500 (`database is locked`). | Reproduced | Fixed: writes queue on a lock in `TaskStore`. 3 runs of 700 requests with 16 clients on a real server: no 500. |
| 3 | Low | `tests/doc_sync/evidence_checks.py:67-94` | Any source was accepted for any field. | Reproduced | Fixed: git, date and facts file fields accept only their own source, and skipped files cannot be cited. `SKILL.md` states the rule. |
| 4 | Low | `.claude/skills/doc-sync/SKILL.md:56-63` | `todo.db` and `.coverage` were inside the scan scope. | Read only | Fixed in the skill's skip list. |
| 5 | Low | `app/store.py:116` | Deleting the database while the service ran created an empty file without the table. | Reproduced | Fixed: requests return 500, the server log says the file is missing, and no file is created. A restart creates a new one. |
| 6 | Low | `SKILL.md:25`, `evidence_checks.py:106` | A facts file with a byte-order mark failed to parse. | Reproduced (`tomllib`) | Fixed: both read it as `utf-8-sig`. |
| 7 | Low | `tests/doc_sync/structure_checks.py:92` | Removing the template's fixed text passed. | Reproduced | Fixed. Test added. |
| 8 | Low | `.sdlc/approvals.json`, `.claude/settings.json` | Approval records for stages 3 to 5 and a `Read(./.env)` deny rule were uncommitted. | `git log --stat` | The human confirmed. Both go into the stage 6 commit. |
| 9 | Low | `tests/doc_sync/`, `tests/api/` | Duplicated test code. | Read only | Fixed: `values_of` and `read_real_page` in `structure_checks.py`, `create` in `tests/api/helpers.py`. |

## Limits of the fixes

- Finding 2: the lock covers one server process. If another process holds the database,
  queued writes wait their turn, so some fail later than the 5 s in `architecture.md` 6.1.
- Finding 3: the check cannot tell whether a cited line supports the value. The manual audit
  (FR-32) still does that. A database named through `TODO_DB_PATH` without `.db` is skipped
  by the skill but not rejected by the check.
- Finding 1: text such as `token: checking` in page prose would now be reported.

## Peer-review checklist

| Area | Result | Note |
|------|--------|------|
| Correctness | PASS | |
| Security | PASS | Input validation passes; SQL is parameterised. |
| Error handling | PASS | |
| Test coverage | PASS | Line coverage of `app/` is 100%. |
| Code clarity | PASS | |
| DRY | PASS | |
| Dependency safety | PASS | `pip-audit` 2.10.1 on both requirements files: no known vulnerabilities. |

## Test results after the fixes (`.venv`, Python 3.15.2)

| Command | Result |
|---------|--------|
| `python -m pytest` | 494 passed; `app/` coverage 100% |
| `python -m pytest tests/doc_sync --no-cov -k "not real_page"` | 174 passed, 5 deselected |
| `python -m pytest tests/doc_sync --no-cov` | 174 passed, 5 failed |

The five failures are the `real_page` tests: `docs/generated/` has no page until stage 7.

## Observations (no change made)

- `/tasks/` and `/tasks/1/` answer 307 with no body; `architecture.md` does not mention it.
- A title made only of a zero-width space (U+200B) is accepted.

## Not checked

- A real Doc Sync run and the manual fact audit (stage 7).
- README steps in a fresh virtual environment (stage 7).
- Python 3.11 to 3.14.
- Behaviour in a real browser, including `/docs`.
- The gate hook and the SDLC command files.
