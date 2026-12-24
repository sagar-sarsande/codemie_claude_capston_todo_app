from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import app

ClientFactory = Callable[..., TestClient]


@pytest.fixture(autouse=True)
def db_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "tasks.db"
    monkeypatch.setenv("TODO_DB_PATH", str(path))
    return path


@pytest.fixture
def make_client() -> ClientFactory:
    # The host check rejects TestClient's default host, so every client is created here.
    def make(**options: Any) -> TestClient:
        return TestClient(app, base_url="http://127.0.0.1", **options)

    return make


@pytest.fixture
def client(make_client: ClientFactory) -> Iterator[TestClient]:
    with make_client() as test_client:
        yield test_client
