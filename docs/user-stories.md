# User Stories

## Input

Stage 1 works on the items listed below the examples, one per line. Add yours here.

```
- Jira: ABC-123                     a Jira issue key
- Confluence: Page title            a Confluence page title
- Confluence: SPACEKEY / Page title when the title exists in several spaces
- Story: US-3                       a story written in this file under "## US-3"
- Requirement: one sentence         a requirement written on the line itself
```

- Story: US-1
- Story: US-2

## US-1: Manage my TODO list (sample story)

**As** a busy professional
**I want** to manage my tasks through a REST API
**so that** I can track what needs doing from any client.

Acceptance criteria:

1. I can create a task with a title.
2. I can list my tasks and view a single task.
3. I can edit a task and mark it complete.
4. I can delete a task.
5. Asking for a task that does not exist gives a clear "not found" error.
6. Invalid input is rejected with an explanation.
7. Tasks survive a restart of the service.

## US-2: Automated Documentation Sync

**As** a developer
**I want** a technical profile of my application generated from its repository
**so that** the documentation matches the code.

Acceptance criteria:

1. The template's placeholders define which facts are collected.
2. The repository is scanned, prioritising config files and the README.
3. Information not found in the code is marked `Not Found`, never guessed.
4. The page is published as `[App Name] - Technical Profile (Auto-Generated)`.
5. Only environment variable names appear, never values.
