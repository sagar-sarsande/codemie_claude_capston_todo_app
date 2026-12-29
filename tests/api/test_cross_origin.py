from typing import Any

import pytest
from fastapi.testclient import TestClient

OTHER_ORIGIN = "http://evil.example"
ORIGIN = {"Origin": OTHER_ORIGIN}
# Each body would create a task if the server read it as JSON or as a form.
JSON_TEXT = b'{"title": "planted"}'


@pytest.fixture
def seeded_task(client: TestClient) -> dict[str, Any]:
    response = client.post("/tasks", json={"title": "Send report"})
    assert response.status_code == 201
    return response.json()


def assert_no_cors_headers(response: Any) -> None:
    assert response.request.headers["origin"] == OTHER_ORIGIN
    assert "access-control-allow-origin" not in response.headers
    assert not [name for name in response.headers if name.startswith("access-control-")]


def assert_unchanged(client: TestClient, task: dict[str, Any]) -> None:
    assert client.get("/tasks").json() == [task]


def assert_body_rejected(response: Any, error_type: str) -> None:
    assert response.status_code == 422
    assert [(error["type"], error["loc"]) for error in response.json()["detail"]] == [
        (error_type, ["body"])
    ]


@pytest.mark.parametrize(
    ("content_type", "body"),
    [
        pytest.param("text/plain", JSON_TEXT, id="text"),
        pytest.param("text/plain;charset=UTF-8", JSON_TEXT, id="text with charset"),
        pytest.param("application/x-www-form-urlencoded", b"title=planted", id="form"),
        pytest.param("application/x-www-form-urlencoded", JSON_TEXT, id="form holding JSON"),
        pytest.param(
            "multipart/form-data; boundary=b",
            b'--b\r\nContent-Disposition: form-data; name="title"\r\n\r\nplanted\r\n--b--\r\n',
            id="multipart",
        ),
    ],
)
def test_simple_post_is_not_read_as_json(
    client: TestClient, seeded_task: dict[str, Any], content_type: str, body: bytes
) -> None:
    response = client.post(
        "/tasks", content=body, headers={**ORIGIN, "Content-Type": content_type}
    )

    assert_body_rejected(response, "model_attributes_type")
    assert_no_cors_headers(response)
    assert_unchanged(client, seeded_task)


def test_post_without_a_content_type_is_not_read_as_json(
    client: TestClient, seeded_task: dict[str, Any]
) -> None:
    response = client.post("/tasks", content=JSON_TEXT, headers=ORIGIN)

    assert "content-type" not in response.request.headers
    assert_body_rejected(response, "model_attributes_type")
    assert_no_cors_headers(response)
    assert_unchanged(client, seeded_task)


def test_post_without_a_body_is_rejected(
    client: TestClient, seeded_task: dict[str, Any]
) -> None:
    response = client.post("/tasks", headers=ORIGIN)

    assert response.request.content == b""
    assert_body_rejected(response, "missing")
    assert_no_cors_headers(response)
    assert_unchanged(client, seeded_task)


@pytest.mark.parametrize(
    ("requested_method", "url"),
    [
        pytest.param("POST", "/tasks", id="JSON POST"),
        pytest.param("PATCH", "/tasks/1", id="PATCH"),
        pytest.param("DELETE", "/tasks/1", id="DELETE"),
    ],
)
def test_preflight_is_refused(
    client: TestClient, seeded_task: dict[str, Any], requested_method: str, url: str
) -> None:
    response = client.options(
        url,
        headers={
            **ORIGIN,
            "Access-Control-Request-Method": requested_method,
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert response.status_code == 405
    assert response.json() == {"detail": "Method Not Allowed"}
    assert_no_cors_headers(response)
    assert_unchanged(client, seeded_task)


@pytest.mark.parametrize("url", ["/tasks", "/tasks/1"])
def test_get_runs_but_cannot_be_read_and_changes_nothing(
    client: TestClient, seeded_task: dict[str, Any], url: str
) -> None:
    response = client.get(url, headers=ORIGIN)

    assert response.status_code == 200
    assert_no_cors_headers(response)
    assert_unchanged(client, seeded_task)


@pytest.mark.parametrize(
    ("url", "host", "status"),
    [
        pytest.param("/docs", "127.0.0.1", 200, id="docs"),
        pytest.param("/openapi.json", "127.0.0.1", 200, id="schema"),
        pytest.param("/nope", "127.0.0.1", 404, id="unknown path"),
        pytest.param("/tasks/999", "127.0.0.1", 404, id="missing task"),
        pytest.param("/tasks", "evil.example", 400, id="rejected host"),
    ],
)
def test_no_other_response_allows_the_origin(
    client: TestClient, url: str, host: str, status: int
) -> None:
    response = client.get(url, headers={**ORIGIN, "Host": host})

    assert response.status_code == status
    assert_no_cors_headers(response)
