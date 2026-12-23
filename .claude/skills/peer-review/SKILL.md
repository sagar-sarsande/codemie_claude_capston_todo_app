---
name: peer-review
description: The capstone's code review checklist. Use when reviewing the implementation before a PR.
---

Answer each question with PASS or FAIL and evidence (`file:line`).

| Area | Question |
|------|----------|
| Correctness | Does each component behave as specified in `requirements.md`? |
| Security | Are secrets excluded from output? Is user input validated? |
| Error Handling | Are API failures, missing files and empty data handled gracefully? |
| Test Coverage | Do tests cover the happy path and the not-found / missing-field cases? |
| Code Clarity | Are names self-explanatory and the logic easy to follow without comments? |
| DRY Principle | Is there duplicated logic that belongs in a shared function? |
| Dependency Safety | Are any pinned versions known to be vulnerable? Run `pip-audit`; if it cannot run, say "not verified". |
