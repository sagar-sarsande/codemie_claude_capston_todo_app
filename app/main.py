import json
import logging
import os
import re
import sqlite3
from collections.abc import AsyncIterator, Mapping, Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from starlette.datastructures import Headers
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Receive, Scope, Send

from app.schemas import TaskCreate, TaskOut, TaskUpdate
from app.store import TaskStore

ENVIRONMENT_DEFAULTS = {"TODO_DB_PATH": "todo.db"}

# Without an example, /docs pre-fills every field, and sending that changes all of them.
_UPDATE_EXAMPLES = {"complete": {"summary": "Mark a task done", "value": {"status": "done"}}}

_BODY_PARSE_ERROR = {
    "type": "json_invalid",
    "loc": ["body"],
    "msg": "There was an error parsing the body",
}

# Matched against the whole value: a prefix test would accept localhost.evil.example.
_ALLOWED_HOST = re.compile(r"(127\.0\.0\.1|localhost)(:[0-9]+)?", re.IGNORECASE | re.ASCII)

# Uvicorn's logger, so that the message reaches the console under the documented run command.
_logger = logging.getLogger("uvicorn.error")


def _read_setting(name: str) -> str:
    return os.environ.get(name) or ENVIRONMENT_DEFAULTS[name]


def _open_store() -> TaskStore:
    configured = _read_setting("TODO_DB_PATH")
    if configured == ":memory:":
        raise RuntimeError(
            "TODO_DB_PATH cannot be ':memory:': each operation opens its own connection, "
            "so tasks would be lost. Set it to a file path."
        )
    path = Path(configured).resolve()
    _logger.info("Database path: %s", path)
    try:
        return TaskStore(path)
    except sqlite3.Error as error:
        raise RuntimeError(
            f"Cannot open the database at '{path}' ({error}). Check TODO_DB_PATH: "
            "the parent folder must exist and the path must be a SQLite file or a new file."
        ) from error


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.store = _open_store()
    try:
        yield
    finally:
        del app.state.store


class HostCheckMiddleware:
    """Rejects DNS rebinding, where a hostile site's own domain resolves to 127.0.0.1."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            hosts = Headers(scope=scope).getlist("host")
            if len(hosts) != 1 or not _ALLOWED_HOST.fullmatch(hosts[0]):
                # Returned, not raised: no exception handler applies outside this middleware.
                response = JSONResponse(
                    {"detail": "Invalid Host header: use 127.0.0.1 or localhost"}, status_code=400
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)


app = FastAPI(
    title="TODO API",
    version="1.0.0",
    docs_url="/docs",
    redoc_url=None,
    strict_content_type=True,
    lifespan=lifespan,
)
app.add_middleware(HostCheckMiddleware)


def _validation_error_response(errors: Sequence[Mapping[str, Any]]) -> Response:
    detail = [{key: error[key] for key in ("type", "loc", "msg")} for error in errors]
    # json.dumps escapes non-ASCII, so a field name echoed in loc can always be encoded.
    return Response(
        json.dumps({"detail": detail}), status_code=422, media_type="application/json"
    )


# FastAPI's default also echoes the rejected input, which cannot always be encoded.
@app.exception_handler(RequestValidationError)
async def _handle_invalid_request(request: Request, error: RequestValidationError) -> Response:
    return _validation_error_response(error.errors())


# FastAPI raises a 400 when a body cannot be parsed for a reason other than bad JSON syntax.
@app.exception_handler(StarletteHTTPException)
async def _handle_http_error(request: Request, error: StarletteHTTPException) -> Response:
    if error.status_code == 400:
        return _validation_error_response([_BODY_PARSE_ERROR])
    return await http_exception_handler(request, error)


@app.exception_handler(Exception)
async def _handle_unexpected_error(request: Request, error: Exception) -> Response:
    return JSONResponse({"detail": "Internal Server Error"}, status_code=500)


def _store() -> TaskStore:
    store: TaskStore = app.state.store
    return store


def _task_not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="Task not found")


@app.post("/tasks", status_code=201)
def create_task(body: TaskCreate) -> TaskOut:
    return TaskOut.model_validate(_store().create(**body.model_dump(mode="json")))


@app.get("/tasks")
def list_tasks() -> list[TaskOut]:
    return [TaskOut.model_validate(task) for task in _store().list_all()]


@app.get("/tasks/{task_id}")
def get_task(task_id: int) -> TaskOut:
    task = _store().get(task_id)
    if task is None:
        raise _task_not_found()
    return TaskOut.model_validate(task)


@app.patch("/tasks/{task_id}")
def update_task(
    task_id: int, body: Annotated[TaskUpdate, Body(openapi_examples=_UPDATE_EXAMPLES)]
) -> TaskOut:
    task = _store().update(task_id, body.model_dump(mode="json", exclude_unset=True))
    if task is None:
        raise _task_not_found()
    return TaskOut.model_validate(task)


@app.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int) -> None:
    if not _store().delete(task_id):
        raise _task_not_found()
