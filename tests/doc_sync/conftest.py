import re
from collections.abc import Callable
from pathlib import Path

import pytest

from app.main import app
from structure_checks import TEMPLATE_PATH, page_title, parse_field

NOT_FOUND = "Not Found"
PageWriter = Callable[..., Path]

# Placeholder -> (value, sources). A placeholder that is not listed is Not Found, as are
# the facts file fields, which are blank in app-facts.toml.
_SAMPLE_VALUES: dict[str, tuple[str, list[str]]] = {
    "App_Name": ("TODO API", ["`app/main.py:1`"]),
    "Description": ("A REST API for one user's task list.", ["`README.md:1`"]),
    "Language_Runtime": ("Python 3.11 or later", ["`README.md:1`"]),
    "Frameworks": (
        "FastAPI 0.167.0; Pydantic 2.14.4",
        ["`requirements.txt:1`", "`requirements.txt:2`"],
    ),
    "Primary_Database": ("SQLite", ["`app/store.py:1`"]),
    "Entry_Points": ("app.main:app", ["`app/main.py:1`"]),
    "Endpoints": ("POST /tasks; GET /tasks; GET /tasks/{task_id}", ["`app/main.py:1`"]),
    "Dependencies": (
        "fastapi; pydantic; starlette; uvicorn",
        [f"`requirements.txt:{line}`" for line in range(1, 5)],
    ),
    "Main_Branch": ("main", ["`git branch --list main`"]),
    "Build_Tool": ("pip", ["`requirements-dev.txt:1`"]),
    "Env_Variables": ("TODO_DB_PATH", ["`app/main.py:1`"]),
    "Test_Frameworks": (
        "pytest; pytest-cov",
        ["`requirements-dev.txt:3`", "`requirements-dev.txt:4`"],
    ),
    "Coverage_Goal": ("85%", ["`pyproject.toml:6`"]),
    "Logging": ("Python logging", ["`app/main.py:1`"]),
    "API_Docs": ("/docs", ["`app/main.py:1`"]),
    "Version": ("1.0.0", ["`app/main.py:1`"]),
    "Last_Updated": ("2026-12-24", ["generation date"]),
}


def _value_of(placeholder: str) -> str:
    return _SAMPLE_VALUES.get(placeholder, (NOT_FOUND, []))[0]


def _evidence_table(template_text: str) -> str:
    rows = ["## Evidence", "", "| Field | Source |", "|-------|--------|"]
    for label, value in filter(None, map(parse_field, template_text.splitlines())):
        placeholder = re.match(r"\{\{(\w+)\}\}", value)
        if placeholder and placeholder[1] in _SAMPLE_VALUES:
            rows.append(f"| {label} | {'; '.join(_SAMPLE_VALUES[placeholder[1]][1])} |")
    return "\n".join(rows) + "\n"


@pytest.fixture
def app_name() -> str:
    return app.title


@pytest.fixture
def template_text() -> str:
    return TEMPLATE_PATH.read_text(encoding="utf-8")


@pytest.fixture
def sample_page(template_text: str, app_name: str) -> str:
    _, body = template_text.split("\n", 1)
    body = re.sub(r"\{\{(\w+)\}\}", lambda found: _value_of(found[1]), body)
    return f"# {page_title(app_name)}\n{body}\n{_evidence_table(template_text)}"


@pytest.fixture
def generated_dir(tmp_path: Path) -> Path:
    return tmp_path / "generated"


@pytest.fixture
def write_page(generated_dir: Path, app_name: str) -> PageWriter:
    def write(text: str, name: str = f"{page_title(app_name)}.md") -> Path:
        generated_dir.mkdir(exist_ok=True)
        path = generated_dir / name
        path.write_text(text, encoding="utf-8")
        return path

    return write
