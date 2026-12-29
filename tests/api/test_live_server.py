"""Runs the documented Uvicorn command as a real process and calls it over a local socket."""

import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
START_TIMEOUT_SECONDS = 30.0
# Without this, a proxy set in the environment would receive the calls to 127.0.0.1.
DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def call(
    url: str,
    method: str = "GET",
    body: Mapping[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
) -> tuple[int, Any]:
    request = urllib.request.Request(
        url,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json", **(headers or {})},
        method=method,
    )
    try:
        with DIRECT.open(request, timeout=10) as response:
            status, content = response.status, response.read()
    except urllib.error.HTTPError as error:
        with error:
            status, content = error.code, error.read()
    return status, json.loads(content) if content else None


def wait_until_ready(base_url: str, service: subprocess.Popen[bytes], log_path: Path) -> None:
    deadline = time.monotonic() + START_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        assert service.poll() is None, log_path.read_text(errors="replace")
        try:
            call(f"{base_url}/tasks")
            return
        except urllib.error.URLError:
            time.sleep(0.1)
    raise AssertionError(log_path.read_text(errors="replace"))


@contextmanager
def running_service(db_path: Path, log_path: Path) -> Iterator[str]:
    port = free_port()
    command = [sys.executable, "-m", "uvicorn", "app.main:app"]
    command += ["--host", "127.0.0.1", "--port", str(port)]
    with log_path.open("ab") as log:
        service = subprocess.Popen(
            command,
            cwd=PROJECT_ROOT,
            env={**os.environ, "TODO_DB_PATH": str(db_path)},
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            base_url = f"http://127.0.0.1:{port}"
            wait_until_ready(base_url, service, log_path)
            yield base_url
        finally:
            service.terminate()
            service.wait(timeout=10)


def test_tasks_survive_a_restart_of_the_real_service(db_path: Path, tmp_path: Path) -> None:
    log_path = tmp_path / "service.log"
    with running_service(db_path, log_path) as base_url:
        assert call(f"{base_url}/tasks") == (200, [])
        kept_status, kept = call(f"{base_url}/tasks", "POST", {"title": "Send report"})
        gone_status, gone = call(f"{base_url}/tasks", "POST", {"title": "Delete me"})
        assert (kept_status, gone_status) == (201, 201)
        patched_status, patched = call(
            f"{base_url}/tasks/{kept['id']}", "PATCH", {"status": "done"}
        )
        assert (patched_status, patched["status"]) == (200, "done")
        assert call(f"{base_url}/tasks/{gone['id']}", "DELETE") == (204, None)

    with running_service(db_path, log_path) as base_url:
        assert call(f"{base_url}/tasks") == (200, [patched])
        assert call(f"{base_url}/tasks/{kept['id']}") == (200, patched)

    assert f"Database path: {db_path.resolve()}" in log_path.read_text(errors="replace")


def test_real_service_answers_bad_requests_with_json_errors(db_path: Path, tmp_path: Path) -> None:
    with running_service(db_path, tmp_path / "service.log") as base_url:
        assert call(f"{base_url}/tasks/999") == (404, {"detail": "Task not found"})
        status, body = call(f"{base_url}/tasks", "POST", {"title": ""})
        assert status == 422
        assert [error["loc"] for error in body["detail"]] == [["body", "title"]]
        rejected = call(f"{base_url}/tasks", headers={"Host": "evil.example"})
        assert rejected == (400, {"detail": "Invalid Host header: use 127.0.0.1 or localhost"})
        assert call(f"{base_url}/tasks") == (200, [])
