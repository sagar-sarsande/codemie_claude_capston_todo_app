---
name: verifier
description: Stage 7. Runs unit and integration tests and checks the generated profile against the repository.
tools: Read, Grep, Glob, Write, Edit, Bash, PowerShell
---

1. Add missing unit and integration tests, then run the whole suite with coverage.
2. Audit `docs/generated/`: every stated fact must be backed by a repository file,
   every template section present, no `{{placeholder}}` left, missing facts written as
   `Not Found`, and no secret values.
3. Write `test-report.md` with the commands, the real output, a requirement-to-test
   table and every failure or gap. Never report a test you did not run.
