import sqlite3
import threading
from collections.abc import Callable, Iterator
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from app import store as store_module
from app.store import TaskStore

NOON = datetime(2026, 6, 15, 12, 0, 0, tzinfo=UTC)
UNUSABLE_IDS = [0, -1, 2**63, -(2**63) - 1, 10**100]
MISSING_IDS = [999, 2**63 - 1, *UNUSABLE_IDS]


class Clock:
    def __init__(self) -> None:
        self.time = NOON

    def __call__(self) -> datetime:
        return self.time


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    fake = Clock()
    monkeypatch.setattr(store_module, "now", fake)
    return fake


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "tasks.db"


@pytest.fixture
def store(db_path: Path) -> TaskStore:
    return TaskStore(db_path)


def add(store: TaskStore, **fields: Any) -> dict[str, Any]:
    values = {
        "title": "Send report",
        "description": None,
        "status": "todo",
        "priority": "medium",
        "due_date": None,
        **fields,
    }
    return store.create(**values)


@pytest.fixture
def other_connection(db_path: Path, store: TaskStore) -> Iterator[sqlite3.Connection]:
    with closing(sqlite3.connect(db_path, timeout=0, isolation_level=None)) as connection:
        yield connection


def test_create_returns_the_stored_task(store: TaskStore, clock: Clock) -> None:
    task = add(store, description="Weekly", due_date="2026-06-20")

    assert task == {
        "id": 1,
        "title": "Send report",
        "description": "Weekly",
        "status": "todo",
        "priority": "medium",
        "due_date": "2026-06-20",
        "created_at": "2026-06-15T12:00:00.000000Z",
        "updated_at": "2026-06-15T12:00:00.000000Z",
    }
    assert store.get(1) == task


def test_timestamps_default_to_the_current_utc_time(store: TaskStore) -> None:
    before = datetime.now(UTC)
    task = add(store)
    after = datetime.now(UTC)

    created_at = datetime.fromisoformat(task["created_at"])
    assert task["created_at"].endswith("Z")
    assert before <= created_at <= after


def test_list_is_empty_without_tasks(store: TaskStore) -> None:
    assert store.list_all() == []


def test_list_is_newest_first_with_equal_timestamps_by_highest_id(
    store: TaskStore, clock: Clock
) -> None:
    newest_time = add(store, title="newest time")
    clock.time = NOON - timedelta(microseconds=1)
    older_low_id = add(store, title="older, lower id")
    older_high_id = add(store, title="older, higher id")

    assert store.list_all() == [newest_time, older_high_id, older_low_id]


def test_get_of_a_missing_id_reports_no_match(store: TaskStore) -> None:
    add(store)

    assert [store.get(task_id) for task_id in MISSING_IDS] == [None] * len(MISSING_IDS)


def test_update_of_a_missing_id_reports_no_match_and_changes_nothing(store: TaskStore) -> None:
    task = add(store)

    results = [store.update(task_id, {"title": "Changed"}) for task_id in MISSING_IDS]

    assert results == [None] * len(MISSING_IDS)
    assert store.list_all() == [task]


def test_delete_of_a_missing_id_reports_no_match_and_changes_nothing(store: TaskStore) -> None:
    task = add(store)

    assert [store.delete(task_id) for task_id in MISSING_IDS] == [False] * len(MISSING_IDS)
    assert store.list_all() == [task]


@pytest.mark.parametrize("task_id", UNUSABLE_IDS)
def test_an_id_out_of_range_is_answered_without_opening_the_database(
    store: TaskStore, db_path: Path, task_id: int
) -> None:
    db_path.unlink()

    assert store.get(task_id) is None
    assert store.update(task_id, {}) is None
    assert store.delete(task_id) is False
    assert not db_path.exists()


def test_delete_removes_only_that_task(store: TaskStore) -> None:
    kept = add(store, title="kept")
    removed = add(store, title="removed")

    assert store.delete(removed["id"]) is True
    assert store.delete(removed["id"]) is False
    assert store.get(removed["id"]) is None
    assert store.list_all() == [kept]


def test_update_changes_only_the_fields_given(store: TaskStore, clock: Clock) -> None:
    task = add(store, description="Weekly", due_date="2026-06-20")
    clock.time = NOON + timedelta(hours=1)

    updated = store.update(task["id"], {"status": "done"})

    assert updated == {**task, "status": "done", "updated_at": "2026-06-15T13:00:00.000000Z"}
    assert store.get(task["id"]) == updated


def test_update_writes_all_five_editable_fields_and_clears_with_none(
    store: TaskStore, clock: Clock
) -> None:
    task = add(store, description="Weekly", due_date="2026-06-20")
    clock.time = NOON + timedelta(hours=1)
    changes = {
        "title": "New title",
        "description": None,
        "status": "in_progress",
        "priority": "high",
        "due_date": None,
    }

    store.update(task["id"], changes)

    assert store.get(task["id"]) == {
        **task,
        **changes,
        "updated_at": "2026-06-15T13:00:00.000000Z",
    }


@pytest.mark.parametrize(
    "changes",
    [
        {},
        {"title": "Send report"},
        {"description": None},
        {"status": "todo", "priority": "medium", "due_date": "2026-06-20"},
    ],
)
def test_unchanged_update_keeps_updated_at(
    store: TaskStore, clock: Clock, changes: dict[str, str | None]
) -> None:
    task = add(store, due_date="2026-06-20")
    clock.time = NOON + timedelta(hours=1)

    assert store.update(task["id"], changes) == task
    assert store.get(task["id"]) == task


def test_title_with_quotes_and_sql_keywords_is_unchanged(store: TaskStore) -> None:
    title = """Robert'); DROP TABLE tasks; -- "SELECT" * FROM 'x' WHERE 1=1 :title ?"""

    created = add(store, title=title, description=title)
    store.update(created["id"], {"status": "done"})

    stored = store.get(created["id"])
    assert stored is not None
    assert (stored["title"], stored["description"]) == (title, title)

    renamed = add(store)
    store.update(renamed["id"], {"title": title})
    assert [task["title"] for task in store.list_all()] == [title, title]


def test_duplicate_titles_are_allowed(store: TaskStore) -> None:
    first = add(store, title="Same")
    second = add(store, title="Same")
    third = add(store, title="Other")

    store.update(third["id"], {"title": "Same"})

    assert first["id"] != second["id"]
    assert [task["title"] for task in store.list_all()] == ["Same"] * 3


@pytest.mark.parametrize("field", ["status", "priority"])
def test_check_constraint_rejects_a_bad_value_and_nothing_is_written(
    store: TaskStore, field: str
) -> None:
    with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
        add(store, **{field: "urgent"})
    assert store.list_all() == []

    task = add(store)
    with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
        store.update(task["id"], {"title": "Changed", field: "urgent"})
    assert store.list_all() == [task]


@pytest.mark.parametrize(
    "statement",
    ["UPDATE tasks SET status = 'urgent'", "UPDATE tasks SET priority = 'urgent'"],
)
def test_check_constraint_rejects_a_bad_value_written_by_hand(
    store: TaskStore, other_connection: sqlite3.Connection, statement: str
) -> None:
    add(store)

    with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
        other_connection.execute(statement)


def test_data_is_identical_after_reopening(db_path: Path, store: TaskStore) -> None:
    add(store, title="  as given  ", description="", due_date="2000-01-01")
    add(store, description="line one\nline two é", status="done", priority="low")
    before = store.list_all()

    reopened = TaskStore(db_path)

    assert reopened.list_all() == before


def test_a_deleted_newest_id_is_not_reused_before_or_after_reopening(
    db_path: Path, store: TaskStore
) -> None:
    add(store)
    second = add(store)["id"]
    store.delete(second)

    third = add(store)["id"]
    store.delete(third)
    fourth = add(TaskStore(db_path))["id"]

    assert second < third < fourth


def test_no_connection_is_left_open(tmp_path: Path, db_path: Path, store: TaskStore) -> None:
    task = add(store)
    store.list_all()
    store.get(task["id"])
    store.update(task["id"], {"status": "done"})
    store.update(999, {})
    with pytest.raises(sqlite3.IntegrityError):
        add(store, status="urgent")
    store.delete(task["id"])

    db_path.rename(tmp_path / "moved.db")


def test_update_holds_the_write_lock_from_before_it_reads(
    store: TaskStore,
    other_connection: sqlite3.Connection,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = add(store)
    blocked: list[str] = []

    def try_to_write_during_the_update() -> datetime:
        with pytest.raises(sqlite3.OperationalError) as caught:
            other_connection.execute("BEGIN IMMEDIATE")
        blocked.append(str(caught.value))
        return NOON

    monkeypatch.setattr(store_module, "now", try_to_write_during_the_update)

    store.update(task["id"], {"status": "done"})

    assert blocked == ["database is locked"]


def test_store_cannot_be_opened_in_a_missing_folder(tmp_path: Path) -> None:
    with pytest.raises(sqlite3.OperationalError):
        TaskStore(tmp_path / "missing" / "tasks.db")

    assert not (tmp_path / "missing").exists()


def test_a_write_waits_for_an_earlier_write_past_the_busy_timeout(
    store: TaskStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    task = add(store)
    monkeypatch.setattr(store_module, "_BUSY_TIMEOUT_SECONDS", 0)
    holding = threading.Event()
    release = threading.Event()

    def hold_the_update_open() -> datetime:
        holding.set()
        release.wait(timeout=5)
        return NOON

    monkeypatch.setattr(store_module, "now", hold_the_update_open)
    earlier = threading.Thread(target=store.update, args=(task["id"], {"status": "done"}))
    earlier.start()
    assert holding.wait(timeout=5)
    monkeypatch.setattr(store_module, "now", lambda: NOON)
    threading.Timer(0.2, release.set).start()

    later = add(store, title="later")
    earlier.join(timeout=5)

    assert [found["status"] for found in store.list_all() if found["id"] == task["id"]] == ["done"]
    assert store.get(later["id"]) == later


@pytest.mark.parametrize(
    "operation",
    [
        lambda store: add(store),
        lambda store: store.list_all(),
        lambda store: store.get(1),
        lambda store: store.update(1, {"status": "done"}),
        lambda store: store.delete(1),
    ],
    ids=["create", "list", "get", "update", "delete"],
)
def test_a_database_lost_while_running_is_an_error_and_is_not_replaced(
    store: TaskStore, db_path: Path, operation: Callable[[TaskStore], object]
) -> None:
    add(store)
    db_path.unlink()

    with pytest.raises(sqlite3.OperationalError, match="is missing"):
        operation(store)
    assert not db_path.exists()
