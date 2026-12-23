---
name: doc-sync
description: Generate a technical profile page for a repository from a template, using only facts found in the repository. Use for documentation sync.
argument-hint: "[repo-path] [template-path]"
---

Arguments: repository path (default `.`), template path
(default `templates/Technical-App-Manifest-v1.md`).

1. **Read the template.** Collect every `{{Placeholder}}`.
2. **Scan the repository** with the `repo-scanner` agent. Priority: `README.md`,
   `requirements.txt`, `package.json`, `pom.xml`, `pyproject.toml`, entry points,
   CI and container files.
3. **Extract under strict-fact rules:**
   - A value needs evidence in a file. Otherwise it is `Not Found`.
   - Do not infer cloud provider, owners, criticality or coverage goals.
   - Environment variables: names only, never values.
   - Scan the application only: skip `.claude/`, `.sdlc/` and pipeline documents.
4. **Publish** to `docs/generated/<app-name> - Technical Profile (Auto-Generated).md`,
   keeping the template structure, filling every placeholder, and appending an
   "Evidence" table mapping each value to `file:line`.
5. Report how many fields were filled and list those marked `Not Found`.

Confluence publishing is out of scope; the output is a local Markdown page.
