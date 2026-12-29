import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from itertools import permutations
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app import schemas as schemas_module
from app import store as store_module
from helpers import create

NOON = datetime(2026, 6, 15, 12, 0, 0, tzinfo=UTC)
MISSING_IDS = [999, 0, -1, 2**63]
STATUSES = ["todo", "in_progress", "done"]
ClientFactory = Callable[..., TestClient]


def create_full(client: TestClient, **fields: Any) -> dict[str, Any]:
    return create(
        client,
        **{
            "description": "Quarterly numbers",
            "status": "in_progress",
            "priority": "high",
            "due_date": "9999-12-30",
            **fields,
        },
    )


def fetch(client: TestClient, task_id: int) -> dict[str, Any]:
    response = client.get(f"/tasks/{task_id}")
    assert response.status_code == 200
    return response.json()


def set_clock(monkeypatch: pytest.MonkeyPatch, moment: datetime) -> None:
    monkeypatch.setattr(store_module, "now", lambda: moment)


def set_today(monkeypatch: pytest.MonkeyPatch, day: date) -> None:
    monkeypatch.setattr(schemas_module, "today", lambda: day)


def without_update_time(task: dict[str, Any]) -> dict[str, Any]:
    return {name: value for name, value in task.items() if name != "updated_at"}


@pytest.mark.parametrize(
    ("field", "value", "stored"),
    [
        ("title", "  New title  ", "New title"),
        ("description", "New text", "New text"),
        ("description", "", ""),
        ("status", "done", "done"),
        ("priority", "low", "low"),
        ("due_date", "9999-12-31", "9999-12-31"),
    ],
)
def test_patch_changes_only_the_field_sent(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, field: str, value: str, stored: str
) -> None:
    set_clock(monkeypatch, NOON)
    task = create_full(client)
    set_clock(monkeypatch, NOON + timedelta(hours=1))

    response = client.patch(f"/tasks/{task['id']}", json={field: value})

    assert response.status_code == 200
    updated = response.json()
    assert updated == {**task, field: stored, "updated_at": "2026-06-15T13:00:00.000000Z"}
    assert fetch(client, task["id"]) == updated


@pytest.mark.parametrize("status", ["todo", "in_progress"])
def test_patch_can_reopen_a_done_task(client: TestClient, status: str) -> None:
    task = create(client, status="done")

    response = client.patch(f"/tasks/{task['id']}", json={"status": status})

    assert response.status_code == 200
    assert response.json()["status"] == status


@pytest.mark.parametrize(("before", "after"), list(permutations(STATUSES, 2)))
def test_patch_allows_every_change_of_status(
    client: TestClient, before: str, after: str
) -> None:
    task = create(client, status=before)

    response = client.patch(f"/tasks/{task['id']}", json={"status": after})

    assert response.status_code == 200
    assert fetch(client, task["id"])["status"] == after


def test_patch_may_rename_a_task_to_a_title_in_use(client: TestClient) -> None:
    create(client, title="Same")
    task = create(client, title="Other")

    response = client.patch(f"/tasks/{task['id']}", json={"title": "Same"})

    assert response.status_code == 200
    assert [found["title"] for found in client.get("/tasks").json()] == ["Same", "Same"]


def test_patch_leaves_other_tasks_alone(client: TestClient) -> None:
    other = create(client, title="other")
    task = create(client)

    client.patch(f"/tasks/{task['id']}", json={"title": "other"})

    assert fetch(client, other["id"]) == other


@pytest.mark.parametrize("field", ["description", "due_date"])
def test_patch_with_null_clears_an_optional_field(client: TestClient, field: str) -> None:
    task = create_full(client)

    response = client.patch(f"/tasks/{task['id']}", json={field: None})

    assert response.status_code == 200
    assert response.json()[field] is None
    assert without_update_time(response.json()) == without_update_time({**task, field: None})
    assert fetch(client, task["id"]) == response.json()


@pytest.mark.parametrize("field", ["title", "status", "priority"])
def test_patch_with_null_for_a_required_field_returns_422_and_changes_nothing(
    client: TestClient, field: str
) -> None:
    task = create_full(client)

    response = client.patch(f"/tasks/{task['id']}", json={field: None})

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", field]]
    assert fetch(client, task["id"]) == task


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("title", "   "),
        ("title", "x" * 201),
        ("description", "x" * 2001),
        ("status", "urgent"),
        ("priority", "urgent"),
        ("due_date", "2000-01-01"),
        ("due_date", 5),
        ("titel", "x"),
    ],
)
def test_rejected_patch_changes_nothing(client: TestClient, field: str, value: object) -> None:
    task = create_full(client)

    response = client.patch(
        f"/tasks/{task['id']}", json={"title": "Changed", "priority": "low", field: value}
    )

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", field]]
    assert fetch(client, task["id"]) == task


@pytest.mark.parametrize("body", [{}, {"status": "in_progress", "title": "Send report"}])
def test_patch_that_changes_no_value_keeps_updated_at(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, body: dict[str, Any]
) -> None:
    set_clock(monkeypatch, NOON)
    task = create_full(client)
    set_clock(monkeypatch, NOON + timedelta(hours=1))

    response = client.patch(f"/tasks/{task['id']}", json=body)

    assert response.status_code == 200
    assert response.json() == task


def test_overdue_task_can_be_completed_and_keeps_its_due_date(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_today(monkeypatch, date(2026, 6, 1))
    task = create(client, due_date="2026-06-10")
    set_today(monkeypatch, date(2026, 6, 20))

    response = client.patch(f"/tasks/{task['id']}", json={"status": "done"})

    assert response.status_code == 200
    assert response.json()["status"] == "done"
    assert response.json()["due_date"] == "2026-06-10"
    assert fetch(client, task["id"]) == response.json()


def test_overdue_task_rejects_its_own_past_due_date_sent_back(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_today(monkeypatch, date(2026, 6, 1))
    task = create(client, due_date="2026-06-10")
    set_today(monkeypatch, date(2026, 6, 20))

    response = client.patch(f"/tasks/{task['id']}", json={**task, "status": "done"})

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", "due_date"]]
    assert fetch(client, task["id"]) == task


@pytest.mark.parametrize("optional", [{}, {"description": "Text", "due_date": "9999-12-31"}])
def test_fetched_task_sent_back_whole_is_accepted_and_unchanged(
    client: TestClient, optional: dict[str, str]
) -> None:
    task = create(client, **optional)

    response = client.patch(f"/tasks/{task['id']}", json=fetch(client, task["id"]))

    assert response.status_code == 200
    assert response.json() == task


def test_patch_ignores_the_id_and_timestamps_sent(client: TestClient) -> None:
    first = create(client, title="first")
    second = create(client, title="second")

    response = client.patch(
        f"/tasks/{first['id']}",
        json={"id": second["id"], "created_at": "x", "updated_at": 5},
    )

    assert response.status_code == 200
    assert response.json() == first
    assert fetch(client, second["id"]) == second


@pytest.mark.parametrize("task_id", MISSING_IDS)
def test_patch_of_a_missing_task_returns_404_and_creates_nothing(
    client: TestClient, task_id: int
) -> None:
    task = create(client)

    response = client.patch(f"/tasks/{task_id}", json={"status": "done"})

    assert response.status_code == 404
    assert response.json() == {"detail": "Task not found"}
    assert client.get("/tasks").json() == [task]


@pytest.mark.parametrize("body", [{"status": "urgent"}, {"titel": "x"}, {"title": None}, []])
def test_invalid_body_on_a_missing_task_returns_422_not_404(
    client: TestClient, body: object
) -> None:
    response = client.patch("/tasks/999", json=body)

    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)


@pytest.mark.parametrize(
    "request_options",
    [
        {},
        {"content": b'{"status": "done"}'},
        {"content": b'{"status": "done"}', "headers": {"Content-Type": "text/plain"}},
    ],
    ids=["no body", "no content type", "text/plain"],
)
def test_patch_without_a_json_body_returns_422_and_changes_nothing(
    client: TestClient, request_options: dict[str, Any]
) -> None:
    task = create(client)

    response = client.patch(f"/tasks/{task['id']}", **request_options)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body"]]
    assert fetch(client, task["id"]) == task


@pytest.mark.parametrize("method", ["PATCH", "DELETE"])
def test_change_with_an_id_that_is_not_an_integer_returns_422(
    client: TestClient, method: str
) -> None:
    task = create(client)

    response = client.request(method, "/tasks/abc", json={"status": "done"})

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["path", "task_id"]]
    assert client.get("/tasks").json() == [task]


def test_put_returns_405_and_changes_nothing(client: TestClient) -> None:
    task = create(client)

    response = client.put(f"/tasks/{task['id']}", json={"title": "Replaced"})

    assert response.status_code == 405
    assert fetch(client, task["id"]) == task


def test_delete_returns_204_with_no_body_and_the_task_is_gone(client: TestClient) -> None:
    other = create(client, title="other")
    task = create(client)
    url = f"/tasks/{task['id']}"

    response = client.delete(url)

    assert response.status_code == 204
    assert response.content == b""
    assert client.get("/tasks").json() == [other]
    for after in (client.get(url), client.patch(url, json={}), client.delete(url)):
        assert after.status_code == 404
        assert after.json() == {"detail": "Task not found"}


@pytest.mark.parametrize("task_id", MISSING_IDS)
def test_delete_of_a_missing_task_returns_404_and_deletes_nothing(
    client: TestClient, task_id: int
) -> None:
    task = create(client)

    response = client.delete(f"/tasks/{task_id}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Task not found"}
    assert client.get("/tasks").json() == [task]


def test_concurrent_patches_keep_both_changes(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    task = create(client)
    fetch_row = store_module._fetch

    # Holding each transaction open after its read makes the two requests overlap.
    def slow_fetch(*arguments: Any) -> dict[str, Any] | None:
        row = fetch_row(*arguments)
        time.sleep(0.2)
        return row

    monkeypatch.setattr(store_module, "_fetch", slow_fetch)
    start_together = threading.Barrier(2)

    def patch(body: dict[str, str]) -> int:
        start_together.wait(timeout=5)
        return client.patch(f"/tasks/{task['id']}", json=body).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(patch, [{"title": "New title"}, {"priority": "high"}]))

    monkeypatch.setattr(store_module, "_fetch", fetch_row)
    assert statuses == [200, 200]
    updated = fetch(client, task["id"])
    assert (updated["title"], updated["priority"]) == ("New title", "high")


def test_all_fields_are_identical_after_a_restart(make_client: ClientFactory) -> None:
    with make_client() as first:
        full = create_full(first)
        create(first, title="""Robert'); DROP TABLE tasks;-- "SELECT" """)
        deleted = create(first, title="deleted")
        first.patch(f"/tasks/{full['id']}", json={"status": "done", "due_date": None})
        first.delete(f"/tasks/{deleted['id']}")
        before = first.get("/tasks").json()

    with make_client() as second:
        after = second.get("/tasks").json()
        assert [fetch(second, task["id"]) for task in after] == before

    assert len(before) == 2
    assert after == before


def test_deleted_id_is_not_reused_before_or_after_a_restart(make_client: ClientFactory) -> None:
    with make_client() as first:
        oldest = create(first)
        newest = create(first)
        assert first.delete(f"/tasks/{newest['id']}").status_code == 204
        replacement = create(first)
        assert first.delete(f"/tasks/{replacement['id']}").status_code == 204

    with make_client() as second:
        after_restart = create(second)
        assert second.get(f"/tasks/{newest['id']}").status_code == 404

    ids = [oldest["id"], newest["id"], replacement["id"], after_restart["id"]]
    assert ids == sorted(set(ids))


def test_docs_offer_only_a_small_example_for_patch(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()

    request_body = schema["paths"]["/tasks/{task_id}"]["patch"]["requestBody"]
    content = request_body["content"]["application/json"]
    assert request_body["required"] is True
    assert content["schema"] == {"$ref": "#/components/schemas/TaskUpdate"}
    assert [example["value"] for example in content["examples"].values()] == [{"status": "done"}]
    update_schema = schema["components"]["schemas"]["TaskUpdate"]
    assert not {"example", "examples", "required"} & update_schema.keys()


def test_the_patch_example_changes_only_the_status(client: TestClient) -> None:
    task = create_full(client)
    paths = client.get("/openapi.json").json()["paths"]
    content = paths["/tasks/{task_id}"]["patch"]["requestBody"]["content"]["application/json"]
    example = next(iter(content["examples"].values()))["value"]

    response = client.patch(f"/tasks/{task['id']}", json=example)

    assert response.status_code == 200
    assert without_update_time(response.json()) == without_update_time({**task, "status": "done"})
