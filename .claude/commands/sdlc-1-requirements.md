---
description: Stage 1 - requirements from the stories, Jira keys or Confluence pages listed under Input, with clarifying questions
disable-model-invocation: true
---

1. Use the `requirements-analyst` agent to resolve the `## Input` items in
   `docs/user-stories.md` and list open questions. If it cannot resolve an item, tell me
   why and stop.
2. Tell me each item and title it read, then ask me the questions with AskUserQuestion.
3. If `requirements.md` is already approved, tell me that approving a changed version
   clears all later approvals, and get my go-ahead before it is changed.
4. Have the agent write `requirements.md` with my answers.
5. Summarise it, then stop and ask me to type `APPROVE requirements`.
6. After the approval is recorded, commit.
