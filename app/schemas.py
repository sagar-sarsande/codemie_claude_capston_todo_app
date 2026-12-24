import re
from datetime import date
from typing import Annotated, Any, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

_SERVER_SET_FIELDS = frozenset({"id", "created_at", "updated_at"})
_DATE_TEXT = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def today() -> date:
    return date.today()


def _require_date_text(value: object) -> str:
    if not (isinstance(value, str) and _DATE_TEXT.fullmatch(value)):
        raise ValueError("due_date must be a string in the format YYYY-MM-DD")
    return value


def _reject_past_date(value: date) -> date:
    if value < today():
        raise ValueError("due_date must be today or later")
    return value


Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Description = Annotated[str, StringConstraints(max_length=2000)]
Status = Literal["todo", "in_progress", "done"]
Priority = Literal["low", "medium", "high"]
DueDate = Annotated[date, BeforeValidator(_require_date_text), AfterValidator(_reject_past_date)]


class _TaskBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # The host check design relies on bytes and text never being parsed here.
    @model_validator(mode="before")
    @classmethod
    def drop_server_set_fields(cls, body: object) -> object:
        if not isinstance(body, dict):
            return body
        return {name: value for name, value in body.items() if name not in _SERVER_SET_FIELDS}


class TaskCreate(_TaskBody):
    title: Title
    description: Description | None = None
    status: Status = "todo"
    priority: Priority = "medium"
    due_date: DueDate | None = None


def _hide_default(schema: dict[str, Any]) -> None:
    schema.pop("default", None)


class TaskUpdate(_TaskBody):
    # The non-null defaults are never read: dump with exclude_unset=True.
    # They are hidden from the schema so /docs does not suggest that omitted fields reset.
    title: Title = Field("", json_schema_extra=_hide_default)
    description: Description | None = None
    status: Status = Field("todo", json_schema_extra=_hide_default)
    priority: Priority = Field("medium", json_schema_extra=_hide_default)
    due_date: DueDate | None = None


class TaskOut(BaseModel):
    id: int
    title: str
    description: str | None
    status: Status
    priority: Priority
    due_date: str | None
    created_at: str
    updated_at: str
