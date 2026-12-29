---
description: Stage 8 - PR description and changelog, then push, pull request and review on GitHub
disable-model-invocation: true
---

1. Requires `verify` approved. Use the `pr-author` agent.
2. Run `git remote get-url origin`. If there is no remote, ask me for the GitHub repository
   and add it only after I answer.
3. Show me `PR_DESCRIPTION.md`. Tell me that `APPROVE pr` will also push the branch to that
   repository, open a pull request and post a review on it, and that everything committed
   goes there, including Jira or Confluence text copied into `requirements.md`. Then stop
   and ask me to type `APPROVE pr`.
4. After it is recorded, commit, then publish.

## Publish

1. **Push** with git, not the server's `push_files`, which would make new commits that the
   local branch does not have. If the remote has no `main`
   (`git ls-remote --heads origin main` prints nothing), run `git push -u origin main`.
   Then `git push -u origin feature/todo-api`. Never force; if a push is rejected, stop and
   tell me.
2. **Pull request**, with the `github` server: `list_pull_requests` for an open one from
   `feature/todo-api`. Update it with `update_pull_request`, or else
   `create_pull_request` with base `main` and `PR_DESCRIPTION.md` as the body.
3. **Review**: have the `code-reviewer` agent review `git diff main...HEAD`. Post its
   findings as one review: `pull_request_review_write` to open it,
   `add_comment_to_pending_review` for each finding tied to a changed line, then submit it
   with event `COMMENT`. Never approve or merge: that is mine to do.
4. Give me the pull request URL and the findings. If one needs a code change, ask before
   making it; a fix goes through stages 5 to 8 again.

If the `github` server is not connected, say so and point me to `docs/mcp-setup.md`. Do not
work around it.
