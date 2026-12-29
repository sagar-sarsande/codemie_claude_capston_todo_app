import os
from collections.abc import Callable
from pathlib import Path

import pytest

from app.main import ENVIRONMENT_DEFAULTS
from secret_checks import (
    APP_DIR,
    check_environment_reads,
    check_environment_values,
    check_secrets,
    check_url_credentials,
)
from structure_checks import read_real_page

AppWriter = Callable[..., Path]

# Fake secrets are joined from parts, so that no file holds one.
FAKE_SECRETS = {
    "a private key": "-----BEGIN " + "RSA PRIVATE KEY-----",
    "an AWS access key id": "AKIA" + "ABCD1234" * 2,
    "a GitHub token": "ghp_" + "a1B2c3" * 6,
    "an API key starting sk-": "sk-" + "a1B2c3" * 6,
    "a Slack token": "xoxb-" + "1234567890-abcdef",
    "a Google API key": "AIza" + "a1B2c" * 7,
    "a JSON web token": ".".join(["eyJ" + "a1B2c3d4", "eyJ" + "e5F6g7h8", "i9J0k1L2m3"]),
    "a password, secret or token assignment": "password" + " = " + "hunter2hunter2",
}
# Further forms of the assignment, colon and header formats.
ASSIGNMENT = "a password, secret or token assignment"
AFTER_A_COLON = "a password, secret or token after a colon"
HEADER = "an authorization header"
FAKE_VALUE = "a1B2c3" * 3
MORE_FAKE_SECRETS = [
    (ASSIGNMENT, "SECRET_KEY" + "=" + FAKE_VALUE),
    (ASSIGNMENT, "AWS_SECRET_ACCESS_KEY" + "=" + FAKE_VALUE),
    (ASSIGNMENT, "CLIENT_SECRET_VALUE" + " = " + FAKE_VALUE),
    (ASSIGNMENT, "AccountKey" + "=" + FAKE_VALUE),
    (AFTER_A_COLON, "password" + ": " + FAKE_VALUE),
    (AFTER_A_COLON, "client_secret" + ": " + FAKE_VALUE),
    (AFTER_A_COLON, '"api_key"' + ': "' + FAKE_VALUE + '"'),
    (HEADER, "Authorization" + ": Bearer " + FAKE_VALUE),
    (HEADER, "`Authorization" + ": Basic " + FAKE_VALUE + "`"),
]
CREDENTIAL_URLS = [
    "https://" + "user:password" + "@github.com/owner/repo.git",
    "https://" + "0123456789abcdef" + "@github.com/owner/repo.git",
    "http://" + "user" + "@localhost:8000/repo",
    "ssh://" + "git" + "@github.com/owner/repo.git",
    "git" + "@github.com:owner/repo.git",
]


def with_line(page_text: str, line: str) -> str:
    return f"{page_text}\n{line}\n"


def line_number_of_addition(page_text: str) -> int:
    return len(with_line(page_text, "x").splitlines())


def all_problems(page_text: str, environ: dict[str, str]) -> list[str]:
    return [
        *check_environment_values(page_text, ENVIRONMENT_DEFAULTS, environ),
        *check_secrets(page_text),
        *check_url_credentials(page_text),
    ]


def test_sample_page_passes(sample_page: str) -> None:
    assert "TODO_DB_PATH" in sample_page
    assert all_problems(sample_page, {}) == []


@pytest.mark.parametrize(
    "line",
    [
        "TODO_DB_PATH=other.db",
        "TODO_DB_PATH = /var/data/tasks",
        'TODO_DB_PATH="other.db"',
        "`TODO_DB_PATH`=`other.db`",
        "- **Environment Variables (names only):** TODO_DB_PATH=x",
        '$env:TODO_DB_PATH = "C:/data/tasks.db"',
    ],
)
def test_name_equals_value_fails(sample_page: str, line: str) -> None:
    problems = check_environment_values(with_line(sample_page, line), ENVIRONMENT_DEFAULTS, {})

    number = line_number_of_addition(sample_page)
    assert f"Line {number} gives a value to TODO_DB_PATH" in problems


@pytest.mark.parametrize("line", ["TODO_DB_PATH", "TODO_DB_PATH=", 'TODO_DB_PATH=""'])
def test_name_without_a_value_passes(sample_page: str, line: str) -> None:
    page = with_line(sample_page, line)

    assert check_environment_values(page, ENVIRONMENT_DEFAULTS, {}) == []


def test_code_default_fails(sample_page: str) -> None:
    page = with_line(sample_page, "Tasks are kept in todo.db by default.")

    problems = check_environment_values(page, ENVIRONMENT_DEFAULTS, {})

    number = line_number_of_addition(sample_page)
    assert problems == [f"Line {number} contains the default value of TODO_DB_PATH"]


def test_current_value_fails_without_being_repeated_in_the_message(sample_page: str) -> None:
    current = r"C:\Users\someone\private\tasks.sqlite"
    page = with_line(sample_page, f"Stored at {current}")

    problems = check_environment_values(page, ENVIRONMENT_DEFAULTS, {"TODO_DB_PATH": current})

    number = line_number_of_addition(sample_page)
    assert problems == [f"Line {number} contains the current value of TODO_DB_PATH"]


def test_empty_values_do_not_cause_a_failure(sample_page: str) -> None:
    assert check_environment_values(sample_page, {"TODO_DB_PATH": ""}, {"TODO_DB_PATH": ""}) == []


@pytest.mark.parametrize(("kind", "secret"), FAKE_SECRETS.items(), ids=list(FAKE_SECRETS))
def test_fake_secret_fails_without_being_repeated_in_the_message(
    sample_page: str, kind: str, secret: str
) -> None:
    problems = check_secrets(with_line(sample_page, f"- **Maintainers:** {secret}"))

    assert problems == [f"Line {line_number_of_addition(sample_page)} looks like {kind}"]


@pytest.mark.parametrize(("kind", "secret"), MORE_FAKE_SECRETS)
def test_further_secret_forms_fail(sample_page: str, kind: str, secret: str) -> None:
    problems = check_secrets(with_line(sample_page, secret))

    assert problems == [f"Line {line_number_of_addition(sample_page)} looks like {kind}"]


@pytest.mark.parametrize(
    "line",
    [
        "- **Security Scanning:** secret scanning; token checks",
        "- **Security Scanning:** passwords: hashed by the gateway",
        "- **Endpoints:** POST /token; GET /tasks",
        "Send Authorization: Bearer token with each request.",
        "- **Maintainers:** someone@example.com; other@example.com",
        "- **JIRA Board:** https://jira.example.com/board?rapidView=12",
        "- **GitHub Repository:** https://github.com/owner/repo.git",
    ],
)
def test_ordinary_text_passes(sample_page: str, line: str) -> None:
    assert all_problems(with_line(sample_page, line), {}) == []


@pytest.mark.parametrize("url", CREDENTIAL_URLS)
def test_url_with_user_information_fails(sample_page: str, url: str) -> None:
    page = with_line(sample_page, f"- **GitHub Repository:** {url}")

    problems = check_url_credentials(page)

    number = line_number_of_addition(sample_page)
    assert problems == [f"Line {number} has a URL with user information before the '@'"]


def test_repository_url_with_a_query_string_fails(sample_page: str) -> None:
    line = "- **GitHub Repository:** https://github.com/owner/repo.git?ref=main"

    problems = check_url_credentials(with_line(sample_page, line))

    number = line_number_of_addition(sample_page)
    assert problems == [f"Line {number} has a repository URL with a query string"]


@pytest.fixture
def write_app(tmp_path: Path) -> AppWriter:
    def write(source: str, name: str = "extra.py") -> Path:
        directory = tmp_path / "app"
        directory.mkdir(exist_ok=True)
        (directory / name).write_text(source, encoding="utf-8")
        return directory

    return write


def test_the_application_reads_only_listed_variables() -> None:
    assert check_environment_reads(APP_DIR, ENVIRONMENT_DEFAULTS) == []


def test_the_application_check_notices_the_real_read_when_the_dictionary_is_empty() -> None:
    problems = check_environment_reads(APP_DIR, {})

    assert len(problems) == 1
    assert problems[0].startswith("main.py:")
    assert "reads TODO_DB_PATH" in problems[0]


@pytest.mark.parametrize(
    "source",
    [
        'import os\nos.getenv("OTHER")\n',
        'import os\nos.getenv(key="OTHER")\n',
        'import os\nos.environ["OTHER"]\n',
        'import os\nos.environ.get("OTHER", "x")\n',
        'import os\n"OTHER" in os.environ\n',
        'import os as system\nsystem.environ.get("OTHER")\n',
        'from os import environ\nenviron["OTHER"]\n',
        'from os import getenv as read\nread("OTHER")\n',
        'from os import *\ngetenv("OTHER")\n',
        '_read_setting("OTHER")\n',
        'from app import main\nmain._read_setting("OTHER")\n',
    ],
)
def test_reading_an_unlisted_variable_fails(write_app: AppWriter, source: str) -> None:
    problems = check_environment_reads(write_app(source), ENVIRONMENT_DEFAULTS)

    assert problems == [
        f"extra.py:{source.count(chr(10))} reads OTHER, which is not in the dictionary in main.py"
    ]


@pytest.mark.parametrize(
    "source",
    [
        "import os\nos.getenv(name)\n",
        "import os\nos.environ[name]\n",
        "import os\nsettings = dict(os.environ)\n",
        "import os\nread = os.getenv\n",
        "_read_setting(name)\n",
        "import os\ndef _read_setting(name):\n    return os.environ.get(name)\n",
    ],
)
def test_read_the_check_cannot_follow_fails(write_app: AppWriter, source: str) -> None:
    problems = check_environment_reads(write_app(source), ENVIRONMENT_DEFAULTS)

    assert problems == [
        f"extra.py:{source.count(chr(10))} reads the environment "
        "in a way the check cannot follow"
    ]


def test_listed_variable_and_the_setting_reader_in_main_pass(write_app: AppWriter) -> None:
    write_app('import os\nos.getenv("TODO_DB_PATH")\nos.getcwd()\n')
    app_dir = write_app(
        "import os\ndef _read_setting(name):\n    return os.environ.get(name)\n"
        '_read_setting("TODO_DB_PATH")\n',
        "main.py",
    )

    assert check_environment_reads(app_dir, ENVIRONMENT_DEFAULTS) == []


def test_missing_application_folder_fails(tmp_path: Path) -> None:
    problems = check_environment_reads(tmp_path / "absent", ENVIRONMENT_DEFAULTS)

    assert len(problems) == 1
    assert "No Python files" in problems[0]


def test_real_page_has_no_environment_values_or_secrets() -> None:
    assert all_problems(read_real_page(), dict(os.environ)) == []
