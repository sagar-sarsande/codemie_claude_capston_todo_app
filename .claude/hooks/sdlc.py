"""HITL gate for the agentic SDLC pipeline.

gate     PreToolUse        block out-of-order writes, approval tampering and secrets
prompt   UserPromptSubmit  record an approval when the human types `APPROVE <stage>`
session  SessionStart      show pipeline status

This is a guardrail against skipping steps, not a security sandbox.
"""
import datetime
import hashlib
import json
import os
import re
import sys

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
STATE = os.path.join(ROOT, ".sdlc", "approvals.json")

STAGES = ["requirements", "architecture", "design-review", "impl-plan",
          "implementation", "review", "verify", "pr"]

# Documents whose approved content is pinned by hash.
PINNED = {
    "requirements": ["requirements.md"],
    "architecture": ["architecture.md"],
    "design-review": ["design-review.md", "architecture.md"],
    "impl-plan": ["impl-plan.md"],
}

# What must exist before a stage can be approved.
EVIDENCE = {
    "requirements": "requirements.md",
    "architecture": "architecture.md",
    "design-review": "design-review.md",
    "impl-plan": "impl-plan.md",
    "implementation": "app",
    "review": "code-review.md",
    "verify": "test-report.md",
    "pr": "PR_DESCRIPTION.md",
}

# (path pattern, stage being worked on). Writing needs the stage before it approved.
OWNERS = [
    (r"architecture\.md", "architecture"),
    (r"design-review\.md", "design-review"),
    (r"impl-plan\.md", "impl-plan"),
    (r"(app|tests)/.*|requirements(-dev)?\.txt|pytest\.ini|pyproject\.toml", "implementation"),
    (r"code-review\.md|docs/generated/.*", "review"),
    (r"test-report\.md", "verify"),
    (r"pr_description\.md|changelog\.md", "pr"),
]

PROTECTED = re.compile(r"(\.sdlc(/|$))|(\.claude/(hooks/|settings))")
SHELL_PROTECTED = re.compile(r"\.sdlc\b|\.claude[\\/]+(hooks|settings)|\bsdlc\.py\b", re.I)
SECRETS = re.compile(
    r"AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{36}|sk-ant-[A-Za-z0-9_-]{20,}"
    r"|ATATT3[A-Za-z0-9_=-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
)


def load():
    try:
        with open(STATE, encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        return {}


def digest(name):
    try:
        with open(os.path.join(ROOT, name), "rb") as handle:
            return hashlib.sha256(handle.read().replace(b"\r\n", b"\n")).hexdigest()
    except FileNotFoundError:
        return None


def blocker(approvals, stage, revisable=()):
    """Return why work on `stage` cannot start, or None. `revisable` files may differ."""
    latest = {}
    for earlier in STAGES[:STAGES.index(stage)]:
        if earlier not in approvals:
            return f"stage '{earlier}' is not approved"
        latest.update(approvals[earlier]["files"])
    for name, approved in latest.items():
        if name not in revisable and digest(name) != approved:
            return f"{name} changed after it was approved"
    return None


def deny(message):
    print(f"SDLC gate: {message}", file=sys.stderr)
    sys.exit(2)


def gate(event):
    tool = event.get("tool_name", "")
    args = event.get("tool_input", {})
    if tool in ("Bash", "PowerShell"):
        if SHELL_PROTECTED.search(args.get("command", "")):
            deny("shell commands may not touch approval state or the gate itself.")
        return
    path = args.get("file_path") or args.get("notebook_path")
    if not path:
        return
    full = os.path.realpath(os.path.join(ROOT, path))
    if not os.path.normcase(full).startswith(os.path.normcase(ROOT) + os.sep):
        return
    rel = os.path.relpath(full, ROOT).replace(os.sep, "/").lower()
    if PROTECTED.match(rel):
        deny(f"{rel} is protected. Only the human may change it.")
    if SECRETS.search(args.get("content") or args.get("new_string") or ""):
        deny(f"the content for {rel} looks like it holds a secret.")
    for pattern, stage in OWNERS:
        if re.fullmatch(pattern, rel):
            reason = blocker(load(), stage, PINNED.get(stage, ()))
            if reason:
                deny(f"cannot write {rel}: {reason}. Ask the human to review and "
                     "type `APPROVE <stage>`. Do not work around this.")


def approve(event):
    match = re.fullmatch(r"\s*APPROVE\s+([a-z-]+)\s*", event.get("prompt", ""))
    if not match:
        return
    stage = match.group(1)
    if stage not in STAGES:
        print(f"SDLC gate: unknown stage '{stage}'. Stages: {', '.join(STAGES)}")
        return
    approvals = load()
    reason = blocker(approvals, stage, PINNED.get(stage, ()))
    if not reason and not os.path.exists(os.path.join(ROOT, EVIDENCE[stage])):
        reason = f"{EVIDENCE[stage]} does not exist yet"
    if reason:
        print(f"SDLC gate: approval of '{stage}' NOT recorded: {reason}.")
        return
    files = {name: digest(name) for name in PINNED.get(stage, [])}
    if stage in approvals and approvals[stage]["files"] != files:
        for later in STAGES[STAGES.index(stage) + 1:]:
            approvals.pop(later, None)
    approvals[stage] = {
        "approved_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "files": files,
    }
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as handle:
        json.dump(approvals, handle, indent=2)
    print(f"SDLC gate: the human approved '{stage}'. Approval recorded.")


def status():
    approvals = load()
    print("SDLC pipeline status:")
    for stage in STAGES:
        mark = approvals.get(stage, {}).get("approved_at", "not approved")
        print(f"  {stage:15} {mark}")


def main():
    mode = sys.argv[1]
    if mode == "session":
        status()
        return
    event = json.load(sys.stdin)
    if mode == "gate":
        gate(event)
    elif mode == "prompt":
        approve(event)


if __name__ == "__main__":
    sys.stdin.reconfigure(encoding="utf-8")
    try:
        main()
    except Exception as error:  # fail closed: a broken gate must not open
        deny(f"internal error: {error!r}")
