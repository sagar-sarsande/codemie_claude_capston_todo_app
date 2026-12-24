from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app import store as store_module

NOON = datetime(2026, 6, 15, 12, 0, 0, tzinfo=UTC)


def create(client: TestClient, **fields: Any) -> dict[str, Any]:
    response = client.post("/tasks", json={"title": "Send report", **fields})
    assert response.status_code == 201
    return response.json()


def set_creation_times(monkeypatch: pytest.MonkeyPatch, *times: datetime) -> None:
    remaining = iter(times)
    monkeypatch.setattr(store_module, "now", lambda: next(remaining))


def test_create_with_only_a_title_returns_201_with_the_defaults(client: TestClient) -> None:
    response = client.post("/tasks", json={"title": "Send report"})

    assert response.status_code == 201
    task = response.json()
    created_at = task["created_at"]
    assert task == {
        "id": 1,
        "title": "Send report",
        "description": None,
        "status": "todo",
        "priority": "medium",
        "due_date": None,
        "created_at": created_at,
        "updated_at": created_at,
    }
    assert created_at.endswith("Z")
    assert datetime.fromisoformat(created_at).utcoffset() == timedelta(0)


def test_create_with_every_field_returns_the_values_sent(client: TestClient) -> None:
    task = create(
        client,
        title="  Plan offsite  ",
        description="Book a room",
        status="done",
        priority="high",
        due_date="9999-12-31",
    )

    assert task["title"] == "Plan offsite"
    assert task["description"] == "Book a room"
    assert task["status"] == "done"
    assert task["priority"] == "high"
    assert task["due_date"] == "9999-12-31"
    assert client.get(f"/tasks/{task['id']}").json() == task


def test_create_ignores_the_id_and_timestamps_sent(client: TestClient) -> None:
    sent = "2000-01-01T00:00:00.000000Z"

    task = create(client, id=99, created_at=sent, updated_at=sent)

    assert task["id"] == 1
    assert task["created_at"] != sent
    assert task["updated_at"] != sent


def test_title_with_quotes_and_sql_keywords_is_returned_unchanged(client: TestClient) -> None:
    title = """Robert'); DROP TABLE tasks;-- "SELECT" """.strip()

    task = create(client, title=title)

    assert task["title"] == title
    assert client.get("/tasks").json() == [task]


def test_two_tasks_may_have_the_same_title(client: TestClient) -> None:
    first = create(client)
    second = create(client)

    assert first["id"] != second["id"]


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({}, "title"),
        ({"title": None}, "title"),
        ({"title": "   "}, "title"),
        ({"title": "x" * 201}, "title"),
        ({"title": 5}, "title"),
        ({"title": "x", "description": "x" * 2001}, "description"),
        ({"title": "x", "status": "urgent"}, "status"),
        ({"title": "x", "status": None}, "status"),
        ({"title": "x", "priority": "urgent"}, "priority"),
        ({"title": "x", "due_date": "2000-01-01"}, "due_date"),
        ({"title": "x", "due_date": "9999-12-31T00:00:00"}, "due_date"),
        ({"title": "x", "titel": "x"}, "titel"),
    ],
)
def test_invalid_create_returns_422_and_stores_nothing(
    client: TestClient, body: dict[str, Any], field: str
) -> None:
    response = client.post("/tasks", json=body)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", field]]
    assert client.get("/tasks").json() == []


@pytest.mark.parametrize("content", [b"", b"{", b'[{"title": "x"}]', b'"x"'])
def test_create_without_a_json_object_returns_422_and_stores_nothing(
    client: TestClient, content: bytes
) -> None:
    response = client.post(
        "/tasks", content=content, headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)
    assert client.get("/tasks").json() == []


def test_list_with_no_tasks_returns_an_empty_array(client: TestClient) -> None:
    response = client.get("/tasks")

    assert response.status_code == 200
    assert response.json() == []


def test_list_returns_the_newest_task_first(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_creation_times(
        monkeypatch, NOON, NOON + timedelta(seconds=1), NOON - timedelta(seconds=1), NOON
    )
    middle = create(client, title="middle")
    newest = create(client, title="newest")
    oldest = create(client, title="oldest")
    middle_with_higher_id = create(client, title="middle again")

    response = client.get("/tasks")

    assert response.status_code == 200
    assert response.json() == [newest, middle_with_higher_id, middle, oldest]


@pytest.mark.parametrize("query", ["status=done", "limit=1&offset=1", "sort=id&unknown="])
def test_list_ignores_unknown_query_parameters(client: TestClient, query: str) -> None:
    create(client, title="first")
    create(client, title="second")

    response = client.get(f"/tasks?{query}")

    assert response.status_code == 200
    assert response.json() == client.get("/tasks").json()
    assert len(response.json()) == 2


@pytest.mark.parametrize("method", ["PUT", "PATCH", "DELETE"])
def test_unsupported_method_on_the_task_list_returns_405_and_changes_nothing(
    client: TestClient, method: str
) -> None:
    create(client, title="first")
    before = client.get("/tasks").json()

    response = client.request(method, "/tasks", json={"title": "second"})

    assert response.status_code == 405
    assert client.get("/tasks").json() == before


def test_get_returns_the_matching_task(client: TestClient) -> None:
    first = create(client, title="first")
    create(client, title="second")

    response = client.get(f"/tasks/{first['id']}")

    assert response.status_code == 200
    assert response.json() == first


@pytest.mark.parametrize("task_id", [999, 0, -1, 2**63])
def test_get_of_a_missing_task_returns_404(client: TestClient, task_id: int) -> None:
    create(client)

    response = client.get(f"/tasks/{task_id}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Task not found"}


def test_get_with_an_id_that_is_not_an_integer_returns_422(client: TestClient) -> None:
    response = client.get("/tasks/abc")

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["path", "task_id"]]
