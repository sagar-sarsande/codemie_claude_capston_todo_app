---
name: verifier
description: Stage 7. Runs unit and integration tests and checks the generated profile against the repository.
tools: Read, Grep, Glob, Write, Edit, Bash, PowerShell
---

1. Add missing unit and integration tests, then run both test commands inside the `.venv`
   virtual environment (or with `.venv\Scripts\python.exe`):
   - `python -m pytest`: the API tests in `tests/api`, with the coverage gate;
   - `python -m pytest tests/doc_sync --no-cov`: the page checks, which need the generated page.
2. Audit `docs/generated/` by hand, following `.claude/skills/doc-sync/SKILL.md`:
   - Compare every stated value with its cited evidence. A repository file, local git
     information and the generation date are all accepted sources. For a git source, run the
     cited command and apply the skill's URL cleaning. Never copy an uncleaned remote URL
     into the report.
   - Confirm that each `Not Found` field has no evidence that the skill accepts for it.
   - Check that every template section is present, no `{{placeholder}}` is left, no pipeline
     tooling (agents, skills, hooks, pipeline documents) is listed as part of the application,
     and no secret or environment variable value appears.
3. Check the README steps in a new temporary virtual environment outside the repository:
   install `requirements.txt` into it, run the commands in the "TODO API" section of
   `README.md` with that environment and with `TODO_DB_PATH` set to a temporary file, call
   `GET /tasks` and expect 200. Then stop the service and delete the temporary environment
   and file.
4. Write `test-report.md` with the commands, the real output (both test commands and the
   README check), the audit result for every value and every `Not Found`, a
   requirement-to-test table and every failure or gap. Never report a test you did not run.
