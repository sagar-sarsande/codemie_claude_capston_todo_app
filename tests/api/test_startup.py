import logging
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import ENVIRONMENT_DEFAULTS, app

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ClientFactory = Callable[..., TestClient]


def start(make_client: ClientFactory) -> None:
    with make_client():
        pass


@pytest.fixture
def working_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    directory = tmp_path / "work"
    directory.mkdir()
    monkeypatch.chdir(directory)
    return directory


@pytest.mark.parametrize("configured", [None, "", "other.db"])
def test_importing_the_app_creates_no_database(
    working_directory: Path, configured: str | None
) -> None:
    environment = {**os.environ, "PYTHONPATH": str(PROJECT_ROOT)}
    del environment["TODO_DB_PATH"]
    if configured is not None:
        environment["TODO_DB_PATH"] = configured

    subprocess.run(
        [sys.executable, "-c", "import app.main"],
        cwd=working_directory,
        env=environment,
        check=True,
    )

    assert list(working_directory.iterdir()) == []


def test_the_only_environment_variable_is_the_database_path() -> None:
    assert ENVIRONMENT_DEFAULTS == {"TODO_DB_PATH": "todo.db"}


@pytest.mark.parametrize("configured", [None, ""])
def test_unset_or_empty_path_means_todo_db_in_the_working_directory(
    make_client: ClientFactory,
    working_directory: Path,
    monkeypatch: pytest.MonkeyPatch,
    configured: str | None,
) -> None:
    if configured is None:
        monkeypatch.delenv("TODO_DB_PATH")
    else:
        monkeypatch.setenv("TODO_DB_PATH", configured)

    start(make_client)

    assert [entry.name for entry in working_directory.iterdir()] == ["todo.db"]


def test_the_configured_path_is_used(make_client: ClientFactory, db_path: Path) -> None:
    assert not db_path.exists()

    start(make_client)

    assert db_path.is_file()


def test_the_absolute_database_path_is_logged(
    make_client: ClientFactory,
    working_directory: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("TODO_DB_PATH", "relative.db")
    caplog.set_level(logging.INFO, logger="uvicorn.error")

    start(make_client)

    expected = f"Database path: {working_directory.resolve() / 'relative.db'}"
    assert expected in caplog.messages


def test_in_memory_database_stops_startup(
    make_client: ClientFactory,
    working_directory: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TODO_DB_PATH", ":memory:")

    with pytest.raises(RuntimeError, match="TODO_DB_PATH cannot be ':memory:'"):
        start(make_client)

    assert list(working_directory.iterdir()) == []


def test_missing_parent_folder_stops_startup(
    make_client: ClientFactory, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "missing" / "tasks.db"
    monkeypatch.setenv("TODO_DB_PATH", str(path))

    with pytest.raises(RuntimeError) as caught:
        start(make_client)

    message = str(caught.value)
    assert f"Cannot open the database at '{path.resolve()}'" in message
    assert "TODO_DB_PATH" in message
    assert "parent folder must exist" in message
    assert not path.parent.exists()


def test_file_that_is_not_a_database_stops_startup_and_is_kept(
    make_client: ClientFactory, db_path: Path
) -> None:
    content = b"not a database " * 100
    db_path.write_bytes(content)

    with pytest.raises(RuntimeError, match="Cannot open the database"):
        start(make_client)

    assert db_path.read_bytes() == content


@pytest.mark.parametrize(("path", "status"), [("/docs", 200), ("/openapi.json", 200), ("/redoc", 404)])
def test_documentation_pages(client: TestClient, path: str, status: int) -> None:
    assert client.get(path).status_code == status


def test_declared_name_and_version(client: TestClient) -> None:
    assert client.get("/openapi.json").json()["info"] == {"title": "TODO API", "version": "1.0.0"}


def test_shutdown_clears_the_store(make_client: ClientFactory) -> None:
    with make_client():
        assert hasattr(app.state, "store")

    assert not hasattr(app.state, "store")


def test_a_client_that_was_not_started_cannot_reach_an_earlier_database(
    make_client: ClientFactory, db_path: Path
) -> None:
    with make_client() as started:
        assert started.post("/tasks", json={"title": "Earlier"}).status_code == 201
    content = db_path.read_bytes()

    with pytest.raises(AttributeError, match="store"):
        make_client().post("/tasks", json={"title": "Later"})

    assert db_path.read_bytes() == content
