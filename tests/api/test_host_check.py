import asyncio
import json
from collections.abc import Callable, MutableMapping
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import app

ClientFactory = Callable[..., TestClient]

REJECTION = {"detail": "Invalid Host header: use 127.0.0.1 or localhost"}
REJECTED_HOST = "evil.example"

ACCEPTED_HOSTS = [
    f"{name}{port}"
    for name in ["127.0.0.1", "localhost", "LOCALHOST", "LocalHost"]
    for port in ["", ":80", ":8000", ":65535"]
]

OTHER_NAMES_AND_ADDRESSES = [
    "evil.example",
    "evil.example:8000",
    "testserver",
    "localhost.",
    "localhost.:8000",
    "127.0.0.1.",
    "localhost.evil.example",
    "127.0.0.1.evil.example",
    "evil.localhost",
    "notlocalhost",
    "[::1]",
    "[::1]:8000",
    "::1",
    "0.0.0.0",
    "127.0.0.2",
    "127.1",
    "127x0x0x1",
    "192.168.1.10:8000",
]

MALFORMED_HOSTS = [
    "",
    ":8000",
    "localhost:",
    "localhost:abc",
    "localhost:8000x",
    "localhost:-1",
    "localhost:80:80",
    "localhost:8000.evil.example",
    "localhost evil.example",
    "localhost,evil.example",
    "localhost/tasks",
    "user@localhost",
    "http://localhost",
]


def assert_is_host_rejection(status: int, content_type: str, body: bytes) -> None:
    assert status == 400
    assert content_type == "application/json"
    assert json.loads(body) == REJECTION


def assert_rejected(response: Any) -> None:
    assert_is_host_rejection(
        response.status_code, response.headers["content-type"], response.content
    )


def call_app(method: str, path: str, hosts: list[bytes], body: bytes) -> tuple[int, str, bytes]:
    """Calls the application directly, for Host headers that TestClient cannot send."""
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.0",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "root_path": "",
        "query_string": b"",
        "headers": [(b"host", host) for host in hosts] + [(b"content-type", b"application/json")],
        "client": ("127.0.0.1", 50000),
        "server": ("127.0.0.1", 8000),
    }
    sent: list[MutableMapping[str, Any]] = []

    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message: MutableMapping[str, Any]) -> None:
        sent.append(message)

    asyncio.run(app(scope, receive, send))
    start, *chunks = sent
    content_type = dict(start["headers"])[b"content-type"].decode()
    return start["status"], content_type, b"".join(chunk["body"] for chunk in chunks)


@pytest.mark.parametrize("host", ACCEPTED_HOSTS)
def test_local_host_is_accepted(client: TestClient, host: str) -> None:
    response = client.post("/tasks", json={"title": "x"}, headers={"Host": host})

    assert response.request.headers["host"] == host
    assert response.status_code == 201


@pytest.mark.parametrize("host", OTHER_NAMES_AND_ADDRESSES + MALFORMED_HOSTS)
def test_other_or_malformed_host_is_rejected(client: TestClient, host: str) -> None:
    response = client.post("/tasks", json={"title": "x"}, headers={"Host": host})

    assert response.request.headers["host"] == host
    assert_rejected(response)
    assert client.get("/tasks").json() == []


@pytest.mark.parametrize(
    "hosts",
    [
        pytest.param([], id="missing"),
        pytest.param([b"localhost", b"localhost"], id="same value twice"),
        pytest.param([b"localhost", b"evil.example"], id="allowed then other"),
        pytest.param([b"evil.example", b"localhost"], id="other then allowed"),
        pytest.param([b"localhost\n"], id="trailing line break"),
        pytest.param([b" localhost"], id="leading space"),
        pytest.param([b"localhost:\xb2"], id="non-ASCII digit as port"),
    ],
)
def test_missing_repeated_or_unsendable_host_is_rejected(
    client: TestClient, hosts: list[bytes]
) -> None:
    status, content_type, body = call_app("POST", "/tasks", hosts, b'{"title": "x"}')

    assert_is_host_rejection(status, content_type, body)
    assert client.get("/tasks").json() == []


def test_direct_call_with_one_allowed_host_reaches_the_route(client: TestClient) -> None:
    status, _, _ = call_app("POST", "/tasks", [b"localhost"], b'{"title": "x"}')

    assert status == 201
    assert [task["title"] for task in client.get("/tasks").json()] == ["x"]


@pytest.mark.parametrize(
    ("method", "path", "content"),
    [
        pytest.param("POST", "/tasks", b'{"title": "x"}', id="valid POST"),
        pytest.param("POST", "/tasks", b'{"title": ""}', id="invalid body"),
        pytest.param("POST", "/tasks", b"{", id="malformed JSON"),
        pytest.param("POST", "/tasks", b'{"title": "\xff"}', id="non-UTF-8 body"),
        pytest.param("GET", "/tasks", b"", id="list"),
        pytest.param("GET", "/tasks/1", b"", id="get"),
        pytest.param("GET", "/tasks/999", b"", id="missing task"),
        pytest.param("GET", "/tasks/abc", b"", id="invalid id"),
        pytest.param("PATCH", "/tasks/1", b'{"status": "done"}', id="update"),
        pytest.param("DELETE", "/tasks/1", b"", id="delete"),
        pytest.param("PUT", "/tasks/1", b"", id="method not allowed"),
        pytest.param("OPTIONS", "/tasks", b"", id="preflight"),
        pytest.param("GET", "/nope", b"", id="unknown path"),
        pytest.param("GET", "/docs", b"", id="docs"),
        pytest.param("GET", "/openapi.json", b"", id="schema"),
    ],
)
def test_rejected_host_is_checked_before_anything_else(
    client: TestClient, method: str, path: str, content: bytes
) -> None:
    task = client.post("/tasks", json={"title": "Send report"}).json()

    response = client.request(
        method,
        path,
        content=content,
        headers={"Host": REJECTED_HOST, "Content-Type": "application/json"},
    )

    assert_rejected(response)
    assert client.get("/tasks").json() == [task]


def test_rejected_host_is_answered_without_opening_a_database(
    make_client: ClientFactory, db_path: Path
) -> None:
    # Not entered as a context manager, so the app has no store for a route to use.
    client = make_client(raise_server_exceptions=False)

    response = client.get("/tasks", headers={"Host": REJECTED_HOST})

    assert_rejected(response)
    assert not db_path.exists()
