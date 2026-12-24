import sqlite3
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_MAX_ID = 2**63 - 1
_BUSY_TIMEOUT_SECONDS = 5.0

_CREATE_TABLE = """
    CREATE TABLE IF NOT EXISTS tasks (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        title       TEXT NOT NULL,
        description TEXT,
        status      TEXT NOT NULL CHECK (status IN ('todo', 'in_progress', 'done')),
        priority    TEXT NOT NULL CHECK (priority IN ('low', 'medium', 'high')),
        due_date    TEXT,
        created_at  TEXT NOT NULL,
        updated_at  TEXT NOT NULL
    )
"""
_INSERT = """
    INSERT INTO tasks (title, description, status, priority, due_date, created_at, updated_at)
    VALUES (:title, :description, :status, :priority, :due_date, :created_at, :updated_at)
"""
_SELECT_ALL = "SELECT * FROM tasks ORDER BY created_at DESC, id DESC"
_SELECT_ONE = "SELECT * FROM tasks WHERE id = ?"
_UPDATE = """
    UPDATE tasks
    SET title = :title, description = :description, status = :status,
        priority = :priority, due_date = :due_date, updated_at = :updated_at
    WHERE id = :id
"""
_DELETE = "DELETE FROM tasks WHERE id = ?"


def now() -> datetime:
    return datetime.now(UTC)


def _timestamp() -> str:
    return now().strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _can_be_an_id(task_id: int) -> bool:
    return 1 <= task_id <= _MAX_ID


def _fetch(connection: sqlite3.Connection, task_id: int) -> dict[str, Any] | None:
    row = connection.execute(_SELECT_ONE, (task_id,)).fetchone()
    return None if row is None else dict(row)


class TaskStore:
    def __init__(self, path: str | Path) -> None:
        self._path = path
        with self._transaction() as connection:
            connection.execute(_CREATE_TABLE)

    def create(
        self,
        *,
        title: str,
        description: str | None,
        status: str,
        priority: str,
        due_date: str | None,
    ) -> dict[str, Any]:
        with self._transaction() as connection:
            created_at = _timestamp()
            task = {
                "title": title,
                "description": description,
                "status": status,
                "priority": priority,
                "due_date": due_date,
                "created_at": created_at,
                "updated_at": created_at,
            }
            cursor = connection.execute(_INSERT, task)
            return {"id": cursor.lastrowid, **task}

    def list_all(self) -> list[dict[str, Any]]:
        with self._transaction() as connection:
            return [dict(row) for row in connection.execute(_SELECT_ALL)]

    def get(self, task_id: int) -> dict[str, Any] | None:
        if not _can_be_an_id(task_id):
            return None
        with self._transaction() as connection:
            return _fetch(connection, task_id)

    def update(self, task_id: int, changes: Mapping[str, str | None]) -> dict[str, Any] | None:
        if not _can_be_an_id(task_id):
            return None
        with self._transaction(lock_for_write=True) as connection:
            current = _fetch(connection, task_id)
            if current is None:
                return None
            merged = {**current, **changes}
            if merged == current:
                return current
            merged["updated_at"] = _timestamp()
            connection.execute(_UPDATE, merged)
            return merged

    def delete(self, task_id: int) -> bool:
        if not _can_be_an_id(task_id):
            return False
        with self._transaction() as connection:
            return connection.execute(_DELETE, (task_id,)).rowcount == 1

    @contextmanager
    def _transaction(self, *, lock_for_write: bool = False) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(
            self._path, timeout=_BUSY_TIMEOUT_SECONDS, isolation_level=None
        )
        try:
            connection.row_factory = sqlite3.Row
            connection.execute("BEGIN IMMEDIATE" if lock_for_write else "BEGIN")
            try:
                yield connection
            except BaseException:
                connection.rollback()
                raise
            connection.commit()
        finally:
            connection.close()
