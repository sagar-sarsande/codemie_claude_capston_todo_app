import sqlite3
from collections.abc import Callable
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.store import TaskStore

ClientFactory = Callable[..., TestClient]

EDITABLE_FIELDS = ["title", "description", "status", "priority", "due_date"]
CONTENT_TYPES = ["application/json", "text/plain"]
LONE_SURROGATE = '"\\ud800"'
NON_UTF8_BODY = b'{"title": "\xff"}'
BODY_PARSE_ERROR = {
    "detail": [
        {"type": "json_invalid", "loc": ["body"], "msg": "There was an error parsing the body"}
    ]
}


def body_with(field: str, raw_value: str) -> bytes:
    members = {"title": '"x"', field: raw_value}
    return ("{" + ", ".join(f'"{name}": {value}' for name, value in members.items()) + "}").encode()


UNENCODABLE_BODIES = [
    pytest.param(b"NaN", ["body"], id="NaN as the whole body"),
    # Pydantic cannot read such a name, so it rejects the body as a whole.
    pytest.param(body_with("\\ud800", "1"), ["body"], id="surrogate as a field name"),
    *[
        pytest.param(body_with(field, raw), ["body", field], id=f"{name} as {field}")
        for name, raw in [("NaN", "NaN"), ("surrogate", LONE_SURROGATE)]
        for field in EDITABLE_FIELDS
    ],
]


def create(client: TestClient, **fields: Any) -> dict[str, Any]:
    response = client.post("/tasks", json={"title": "Send report", **fields})
    assert response.status_code == 201
    return response.json()


def send(client: TestClient, method: str, content: bytes, content_type: str) -> Any:
    """POSTs to the collection, or PATCHes task 1."""
    url = "/tasks" if method == "POST" else "/tasks/1"
    return client.request(method, url, content=content, headers={"Content-Type": content_type})


def assert_is_validation_error(response: Any) -> None:
    assert response.status_code == 422
    assert response.headers["content-type"] == "application/json"
    assert response.content.isascii()
    detail = response.json()["detail"]
    assert isinstance(detail, list) and detail
    for error in detail:
        assert error.keys() == {"type", "loc", "msg"}


@pytest.mark.parametrize("method", ["POST", "PATCH"])
@pytest.mark.parametrize("content_type", CONTENT_TYPES)
@pytest.mark.parametrize(("content", "location"), UNENCODABLE_BODIES)
def test_unencodable_input_returns_422_and_changes_nothing(
    client: TestClient, method: str, content_type: str, content: bytes, location: list[str]
) -> None:
    task = create(client)

    response = send(client, method, content, content_type)

    assert_is_validation_error(response)
    expected = location if content_type == "application/json" else ["body"]
    assert [error["loc"] for error in response.json()["detail"]] == [expected]
    assert client.get("/tasks").json() == [task]


@pytest.mark.parametrize("method", ["POST", "PATCH"])
@pytest.mark.parametrize("content_type", CONTENT_TYPES)
def test_non_utf8_body_returns_422_and_changes_nothing(
    client: TestClient, method: str, content_type: str
) -> None:
    task = create(client)

    response = send(client, method, NON_UTF8_BODY, content_type)

    assert_is_validation_error(response)
    if content_type == "application/json":
        assert response.json() == BODY_PARSE_ERROR
    assert client.get("/tasks").json() == [task]


def test_json_number_too_long_to_parse_returns_422(client: TestClient) -> None:
    content = body_with("description", "1" * 5000)

    response = send(client, "POST", content, "application/json")

    assert response.status_code == 422
    assert response.json() == BODY_PARSE_ERROR
    assert client.get("/tasks").json() == []


def test_ignored_fields_may_hold_unencodable_values(client: TestClient) -> None:
    content = b'{"title": "x", "id": NaN, "created_at": "\\ud800", "updated_at": NaN}'

    response = send(client, "POST", content, "application/json")

    assert response.status_code == 201
    assert response.json()["id"] == 1


def test_validation_error_has_only_type_loc_and_msg(client: TestClient) -> None:
    response = client.post("/tasks", json={"title": "x", "status": "urgent"})

    assert response.status_code == 422
    assert response.json() == {
        "detail": [
            {
                "type": "literal_error",
                "loc": ["body", "status"],
                "msg": "Input should be 'todo', 'in_progress' or 'done'",
            }
        ]
    }


def test_validation_error_escapes_a_non_ascii_field_name(client: TestClient) -> None:
    response = client.post("/tasks", json={"title": "x", "titr\u00e9": 1})

    assert_is_validation_error(response)
    assert [error["loc"] for error in response.json()["detail"]] == [["body", "titr\u00e9"]]


def test_malformed_json_returns_422_with_the_position(client: TestClient) -> None:
    response = send(client, "POST", b"{", "application/json")

    assert response.status_code == 422
    assert response.json() == {
        "detail": [{"type": "json_invalid", "loc": ["body", 1], "msg": "JSON decode error"}]
    }


@pytest.mark.parametrize(
    ("url", "message"), [("/tasks/999", "Task not found"), ("/nope", "Not Found")]
)
def test_404_is_unchanged(client: TestClient, url: str, message: str) -> None:
    response = client.get(url)

    assert response.status_code == 404
    assert response.json() == {"detail": message}


@pytest.mark.parametrize(
    ("method", "url", "allowed"),
    [
        ("PUT", "/tasks/1", "GET"),
        ("OPTIONS", "/tasks/1", "GET"),
        ("PUT", "/tasks", "POST"),
        ("OPTIONS", "/tasks", "POST"),
    ],
)
def test_405_keeps_its_allow_header(
    client: TestClient, method: str, url: str, allowed: str
) -> None:
    response = client.request(method, url)

    assert response.status_code == 405
    assert response.json() == {"detail": "Method Not Allowed"}
    assert response.headers["allow"] == allowed


@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
@pytest.mark.parametrize(
    "task_id", ["0", "-1", str(2**63), "9" * 100], ids=["0", "-1", "2^63", "100 digits"]
)
def test_integer_id_that_no_task_can_have_returns_404(
    client: TestClient, method: str, task_id: str
) -> None:
    task = create(client)

    response = client.request(method, f"/tasks/{task_id}", json={"status": "done"})

    assert response.status_code == 404
    assert response.json() == {"detail": "Task not found"}
    assert client.get("/tasks").json() == [task]


# OQ-4 and OQ-5: these forms are left to the default parsing, so each one acts on a real task.
@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
@pytest.mark.parametrize(
    ("segment", "acts_on"), [("5.0", 5), ("1_0", 10), ("+5", 5), ("05", 5), ("%205", 5)]
)
def test_unusual_id_form_acts_on_a_task(
    client: TestClient, method: str, segment: str, acts_on: int
) -> None:
    for _ in range(11):
        create(client)
    before = {task["id"]: task for task in client.get("/tasks").json()}

    response = client.request(method, f"/tasks/{segment}", json={"status": "done"})

    assert response.request.url.raw_path == f"/tasks/{segment}".encode()
    after = {task["id"]: task for task in client.get("/tasks").json()}
    changed = [task_id for task_id in before if after.get(task_id) != before[task_id]]
    if method == "DELETE":
        assert response.status_code == 204
        assert changed == [acts_on]
        assert acts_on not in after
    else:
        assert response.status_code == 200
        assert response.json()["id"] == acts_on
        assert changed == ([acts_on] if method == "PATCH" else [])


@pytest.mark.parametrize("method", ["GET", "PATCH", "DELETE"])
def test_5000_digit_id_returns_422_and_changes_nothing(client: TestClient, method: str) -> None:
    task = create(client)

    response = client.request(method, f"/tasks/{'1' * 5000}", json={"status": "done"})

    assert_is_validation_error(response)
    assert [(error["type"], error["loc"]) for error in response.json()["detail"]] == [
        ("int_parsing_size", ["path", "task_id"])
    ]
    assert client.get("/tasks").json() == [task]


@pytest.mark.parametrize(
    ("method", "url", "body"),
    [
        ("POST", "/tasks", {"title": "x"}),
        ("GET", "/tasks", None),
        ("GET", "/tasks/1", None),
        ("PATCH", "/tasks/1", {"status": "done"}),
        ("DELETE", "/tasks/1", None),
    ],
)
def test_store_error_returns_500_with_a_generic_json_body(
    make_client: ClientFactory,
    db_path: Path,
    method: str,
    url: str,
    body: dict[str, str] | None,
) -> None:
    with make_client(raise_server_exceptions=False) as client:
        with closing(sqlite3.connect(db_path, isolation_level=None)) as connection:
            connection.execute("DROP TABLE tasks")

        response = client.request(method, url, json=body)

    assert response.status_code == 500
    assert response.headers["content-type"] == "application/json"
    assert response.json() == {"detail": "Internal Server Error"}


def test_500_body_does_not_include_the_error_message(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(store: TaskStore) -> None:
        raise RuntimeError("internal detail")

    monkeypatch.setattr(TaskStore, "list_all", fail)

    with make_client(raise_server_exceptions=False) as client:
        response = client.get("/tasks")

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal Server Error"}


def test_unexpected_error_is_still_raised_so_the_server_can_log_it(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(store: TaskStore) -> None:
        raise RuntimeError("internal detail")

    monkeypatch.setattr(TaskStore, "list_all", fail)

    with pytest.raises(RuntimeError, match="internal detail"):
        client.get("/tasks")
