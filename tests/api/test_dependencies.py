import re
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PINNED = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*==[0-9][A-Za-z0-9.+!-]*")


@pytest.mark.parametrize("name", ["requirements.txt", "requirements-dev.txt"])
def test_every_requirement_is_pinned_to_an_exact_version(name: str) -> None:
    text = (PROJECT_ROOT / name).read_text(encoding="utf-8")
    lines = [line.strip() for line in text.splitlines()]
    requirements = [line for line in lines if line and not line.startswith(("#", "-r "))]

    assert requirements
    assert [line for line in requirements if not PINNED.fullmatch(line)] == []


@pytest.mark.parametrize(
    "line", ["fastapi", "fastapi>=0.1", "fastapi~=1.0", "fastapi==1.*", "fastapi==1.0,<2"]
)
def test_the_pin_check_rejects_a_loose_requirement(line: str) -> None:
    assert not PINNED.fullmatch(line)
