from typing import Any

from fastapi.testclient import TestClient


def create(client: TestClient, **fields: Any) -> dict[str, Any]:
    response = client.post("/tasks", json={"title": "Send report", **fields})
    assert response.status_code == 201
    return response.json()
