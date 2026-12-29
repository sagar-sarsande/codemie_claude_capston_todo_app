from datetime import date
from typing import Any

import pytest
from fastapi import FastAPI
from pydantic import BaseModel, ValidationError

from app import schemas
from app.schemas import TaskCreate, TaskOut, TaskUpdate

TaskBody = TaskCreate | TaskUpdate
TODAY = date(2026, 6, 15)
BOTH_MODELS = [TaskCreate, TaskUpdate]


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(schemas, "today", lambda: TODAY)


def body_for(model: type[TaskBody], **fields: Any) -> dict[str, Any]:
    required = {"title": "Send report"} if model is TaskCreate else {}
    return {**required, **fields}


def rejected_locations(model: type[BaseModel], body: object) -> list[tuple[Any, ...]]:
    with pytest.raises(ValidationError) as caught:
        model.model_validate(body)
    return [error["loc"] for error in caught.value.errors()]


def test_create_with_only_a_title_gets_the_defaults() -> None:
    task = TaskCreate.model_validate({"title": "Send report"})

    assert task.model_dump(mode="json") == {
        "title": "Send report",
        "description": None,
        "status": "todo",
        "priority": "medium",
        "due_date": None,
    }


def test_create_without_a_title_is_rejected() -> None:
    assert rejected_locations(TaskCreate, {}) == [("title",)]


@pytest.mark.parametrize("model", BOTH_MODELS)
def test_title_is_trimmed(model: type[TaskBody]) -> None:
    task = model.model_validate({"title": " \t Send report \r\n "})

    assert task.title == "Send report"


@pytest.mark.parametrize("model", BOTH_MODELS)
@pytest.mark.parametrize("title", ["x", "x" * 200, "  " + "x" * 200 + "  "])
def test_title_of_1_to_200_characters_after_trimming_is_accepted(
    model: type[TaskBody], title: str
) -> None:
    assert model.model_validate({"title": title}).title == title.strip()


@pytest.mark.parametrize("model", BOTH_MODELS)
@pytest.mark.parametrize("title", ["x" * 201, "", "   ", "\t\n", 5, True, ["x"], {}])
def test_blank_too_long_or_non_text_title_is_rejected(
    model: type[TaskBody], title: object
) -> None:
    assert rejected_locations(model, {"title": title}) == [("title",)]


@pytest.mark.parametrize("model", BOTH_MODELS)
@pytest.mark.parametrize("description", ["", "  padded  ", "x" * 2000])
def test_description_up_to_2000_characters_is_kept_as_sent(
    model: type[TaskBody], description: str
) -> None:
    task = model.model_validate(body_for(model, description=description))

    assert task.description == description


@pytest.mark.parametrize("model", BOTH_MODELS)
@pytest.mark.parametrize("description", ["x" * 2001, 5])
def test_too_long_or_non_text_description_is_rejected(
    model: type[TaskBody], description: object
) -> None:
    body = body_for(model, description=description)

    assert rejected_locations(model, body) == [("description",)]


@pytest.mark.parametrize("model", BOTH_MODELS)
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("status", "todo"),
        ("status", "in_progress"),
        ("status", "done"),
        ("priority", "low"),
        ("priority", "medium"),
        ("priority", "high"),
    ],
)
def test_each_status_and_priority_is_accepted(
    model: type[TaskBody], field: str, value: str
) -> None:
    task = model.model_validate(body_for(model, **{field: value}))

    assert getattr(task, field) == value


@pytest.mark.parametrize("model", BOTH_MODELS)
@pytest.mark.parametrize("field", ["status", "priority"])
@pytest.mark.parametrize("value", ["urgent", "DONE", "Low", "", 1])
def test_unknown_status_or_priority_is_rejected(
    model: type[TaskBody], field: str, value: object
) -> None:
    body = body_for(model, **{field: value})

    assert rejected_locations(model, body) == [(field,)]


@pytest.mark.parametrize("model", BOTH_MODELS)
@pytest.mark.parametrize("due_date", ["2026-06-15", "2026-06-16", "9999-12-31"])
def test_due_date_today_or_later_is_accepted(model: type[TaskBody], due_date: str) -> None:
    task = model.model_validate(body_for(model, due_date=due_date))

    assert task.due_date == date.fromisoformat(due_date)


@pytest.mark.parametrize("model", BOTH_MODELS)
@pytest.mark.parametrize(
    "due_date",
    [
        "2026-06-14",
        20261231,
        1798675200,
        1798675200.0,
        True,
        "1798675200",
        "2026-12-31T00:00:00",
        "2026-12-31T00:00:00Z",
        "2026-12-31 00:00:00",
        "2026-12-31\n",
        " 2026-12-31",
        "31-12-2026",
        "20261231",
        "2026-1-5",
        "2027-02-29",
        "2026-13-01",
        "0000-01-01",
        "٢٠٢٦-12-31",
        "",
    ],
)
def test_past_or_wrongly_formatted_due_date_is_rejected(
    model: type[TaskBody], due_date: object
) -> None:
    body = body_for(model, due_date=due_date)

    assert rejected_locations(model, body) == [("due_date",)]


def test_today_is_the_local_calendar_date(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.undo()

    before = date.today()
    result = schemas.today()

    assert before <= result <= date.today()


@pytest.mark.parametrize("field", ["description", "due_date"])
def test_null_means_unset_on_create(field: str) -> None:
    task = TaskCreate.model_validate(body_for(TaskCreate, **{field: None}))

    assert getattr(task, field) is None


@pytest.mark.parametrize("field", ["description", "due_date"])
def test_null_is_kept_as_a_change_on_update(field: str) -> None:
    task = TaskUpdate.model_validate({field: None})

    assert task.model_dump(mode="json", exclude_unset=True) == {field: None}


@pytest.mark.parametrize("model", BOTH_MODELS)
@pytest.mark.parametrize("field", ["title", "status", "priority"])
def test_null_title_status_or_priority_is_rejected(
    model: type[TaskBody], field: str
) -> None:
    body = body_for(model, **{field: None})

    assert rejected_locations(model, body) == [(field,)]


@pytest.mark.parametrize(
    ("body", "changes"),
    [
        ({}, {}),
        ({"status": "done"}, {"status": "done"}),
        ({"title": " New "}, {"title": "New"}),
        ({"due_date": "2026-06-20"}, {"due_date": "2026-06-20"}),
    ],
)
def test_update_dump_holds_only_the_fields_sent(
    body: dict[str, Any], changes: dict[str, Any]
) -> None:
    task = TaskUpdate.model_validate(body)

    assert task.model_dump(mode="json", exclude_unset=True) == changes


def openapi_body_schema(model: type[TaskBody]) -> dict[str, Any]:
    app = FastAPI()

    @app.patch("/body")
    def take_body(body: model) -> None:  # type: ignore[valid-type]  # FastAPI reads it at run time
        pass

    return app.openapi()["components"]["schemas"][model.__name__]


def test_openapi_update_schema_shows_no_default_for_non_null_fields() -> None:
    schema = openapi_body_schema(TaskUpdate)
    properties = schema["properties"]

    for field in ["title", "status", "priority"]:
        assert "default" not in properties[field]
    assert "required" not in schema
    assert (properties["title"]["minLength"], properties["title"]["maxLength"]) == (1, 200)
    assert properties["status"]["enum"] == ["todo", "in_progress", "done"]
    assert properties["priority"]["enum"] == ["low", "medium", "high"]


def test_openapi_create_schema_still_shows_the_defaults() -> None:
    properties = openapi_body_schema(TaskCreate)["properties"]

    assert properties["status"]["default"] == "todo"
    assert properties["priority"]["default"] == "medium"


@pytest.mark.parametrize("model", BOTH_MODELS)
@pytest.mark.parametrize("field", ["titel", "ID", "createdAt"])
def test_unknown_field_is_rejected(model: type[TaskBody], field: str) -> None:
    body = body_for(model, **{field: "x"})

    assert rejected_locations(model, body) == [(field,)]


@pytest.mark.parametrize("model", BOTH_MODELS)
@pytest.mark.parametrize(
    "server_set",
    [
        {"id": 99, "created_at": "2020-01-01T00:00:00.000000Z", "updated_at": "2020-01-01T00:00:00.000000Z"},
        {"id": "abc", "created_at": None, "updated_at": [1]},
    ],
)
def test_id_and_timestamps_are_ignored_without_being_checked(
    model: type[TaskBody], server_set: dict[str, Any]
) -> None:
    body = body_for(model, status="done", **server_set)
    original = dict(body)

    task = model.model_validate(body)

    assert set(task.model_dump(exclude_unset=True)) == set(original) - set(server_set)
    assert body == original


@pytest.mark.parametrize("model", BOTH_MODELS)
@pytest.mark.parametrize("from_attributes", [False, True])
@pytest.mark.parametrize(
    "body",
    [b'{"title": "x"}', bytearray(b'{"title": "x"}'), '{"title": "x"}', None, [], 1],
)
def test_a_body_that_is_not_a_dictionary_is_never_parsed(
    model: type[TaskBody], from_attributes: bool, body: object
) -> None:
    with pytest.raises(ValidationError) as caught:
        model.model_validate(body, from_attributes=from_attributes)

    assert [error["loc"] for error in caught.value.errors()] == [()]


def test_stored_task_with_a_past_due_date_is_returned_with_all_eight_fields() -> None:
    stored = {
        "id": 7,
        "title": "Send report",
        "description": None,
        "status": "todo",
        "priority": "medium",
        "due_date": "2020-01-01",
        "created_at": "2019-12-23T09:30:00.000000Z",
        "updated_at": "2019-12-23T09:30:00.000000Z",
    }

    assert TaskOut.model_validate(stored).model_dump(mode="json") == stored


def test_stored_task_with_an_invalid_status_is_not_returned() -> None:
    stored = {
        "id": 7,
        "title": "Send report",
        "description": None,
        "status": "urgent",
        "priority": "medium",
        "due_date": None,
        "created_at": "2026-12-23T09:30:00.000000Z",
        "updated_at": "2026-12-23T09:30:00.000000Z",
    }

    assert rejected_locations(TaskOut, stored) == [("status",)]
