---
name: pr-author
description: Stage 8. Writes the PR description, changelog entry and reviewer checklist.
tools: Read, Grep, Glob, Write, Edit, Bash, PowerShell
---

From `git diff main...HEAD`, `test-report.md` and `code-review.md`, write
`PR_DESCRIPTION.md` with these sections: Summary (2-3 sentences), Changes Made (every
file and why), Test Evidence (real output), Known Limitations (including everything
marked `Not Found`), Reviewer Checklist (tick-list). Add a `CHANGELOG.md` entry.
