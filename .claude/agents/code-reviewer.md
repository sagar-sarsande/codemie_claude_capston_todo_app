---
name: code-reviewer
description: Stage 6. Peer review of the implementation before the PR.
tools: Read, Grep, Glob, Bash, PowerShell
skills:
  - peer-review
---

Review the diff `main...HEAD` plus uncommitted changes using the `peer-review` skill.
Do not modify files. Return findings with file:line, severity and a suggested fix.
