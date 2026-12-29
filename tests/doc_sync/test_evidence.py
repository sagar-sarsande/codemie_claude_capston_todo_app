import re
import tomllib
from collections.abc import Callable
from pathlib import Path

import pytest

from evidence_checks import FACTS_PATH, check_evidence, check_facts, check_fixed_fields
from structure_checks import REPOSITORY_ROOT, TEMPLATE_PATH, check_structure, read_real_page

FactsWriter = Callable[[str], Path]
FACT_FIELDS = {
    "Service Owner": "service_owner",
    "Business Impact": "business_impact",
    "On-Call Rotation": "on_call_rotation",
    "JIRA Board": "jira_board",
    "Maintainers": "maintainers",
}


def set_value(page_text: str, label: str, value: str) -> str:
    pattern = rf"^(- \*\*{re.escape(label)}:\*\* |\| {re.escape(label)} \| ).*?((?: \|)?)$"
    changed, count = re.subn(
        pattern, lambda found: found[1] + value + found[2], page_text, count=1, flags=re.MULTILINE
    )
    assert count == 1
    return changed


def evidence_row(page_text: str, label: str) -> str:
    table = page_text.split("## Evidence\n")[1]
    return next(line for line in table.splitlines() if line.startswith(f"| {label} |"))


def with_sources(page_text: str, label: str, sources: str) -> str:
    return page_text.replace(evidence_row(page_text, label), f"| {label} | {sources} |")


@pytest.fixture
def evidence_problems(template_text: str) -> Callable[[str], list[str]]:
    def check(page_text: str) -> list[str]:
        return check_evidence(page_text, template_text, REPOSITORY_ROOT)

    return check


@pytest.fixture
def write_facts(tmp_path: Path) -> FactsWriter:
    def write(text: str) -> Path:
        path = tmp_path / "app-facts.toml"
        path.write_bytes(text.encode("utf-8"))
        return path

    return write


def test_sample_page_passes(
    sample_page: str,
    template_text: str,
    evidence_problems: Callable[[str], list[str]],
    write_facts: FactsWriter,
) -> None:
    blank_facts = write_facts("".join(f'{key} = ""\n' for key in FACT_FIELDS.values()))

    assert evidence_problems(sample_page) == []
    assert check_facts(sample_page, template_text, blank_facts) == []
    assert check_fixed_fields(sample_page, template_text) == []


@pytest.mark.parametrize("label", ["Application Name", "Main Branch", "Last Updated", "Frameworks"])
def test_missing_evidence_row_fails(
    sample_page: str, evidence_problems: Callable[[str], list[str]], label: str
) -> None:
    page = sample_page.replace(evidence_row(sample_page, label) + "\n", "")

    assert evidence_problems(page) == [f"Field '{label}' has a value but no Evidence row"]


@pytest.mark.parametrize(
    ("label", "sources"),
    [
        ("Main Branch", "`git branch --list main`"),
        ("Last Updated", "generation date"),
        ("Frameworks", "`app/main.py:1`; `requirements.txt:1`"),
    ],
)
def test_source_that_fits_the_field_passes(
    sample_page: str,
    evidence_problems: Callable[[str], list[str]],
    label: str,
    sources: str,
) -> None:
    assert evidence_problems(with_sources(sample_page, label, sources)) == []


def with_repository_url(page_text: str, source: str) -> str:
    page = set_value(page_text, "GitHub Repository", "https://github.com/owner/repo.git")
    return f"{page}| GitHub Repository | {source} |\n"


@pytest.mark.parametrize("remote", ["origin", "up-stream"])
def test_repository_url_can_cite_any_remote(
    sample_page: str, evidence_problems: Callable[[str], list[str]], remote: str
) -> None:
    page = with_repository_url(sample_page, f"`git remote get-url {remote}`")

    assert evidence_problems(page) == []


@pytest.mark.parametrize("source", ["`git remote get-url <name>`", "`app/main.py:1`"])
def test_repository_url_needs_a_real_remote_command(
    sample_page: str, evidence_problems: Callable[[str], list[str]], source: str
) -> None:
    problems = evidence_problems(with_repository_url(sample_page, source))

    assert len(problems) == 1
    assert "is not `git remote get-url <name>`" in problems[0]


@pytest.mark.parametrize(
    ("label", "sources", "problem"),
    [
        ("Frameworks", "`app/missing.py:1`", "cited file 'app/missing.py' does not exist"),
        ("Frameworks", "`app:1`", "cited file 'app' does not exist"),
        ("Frameworks", "`app/main.py:100000`", "cited line app/main.py:100000 does not exist"),
        (
            "Frameworks",
            "`app/main.py:1`; `app/missing.py:1`",
            "cited file 'app/missing.py' does not exist",
        ),
        ("Frameworks", "`app\\main.py:1`", "is not a path from the repository root"),
        ("Frameworks", "`../README.md:1`", "is not a path from the repository root"),
        ("Frameworks", "`/etc/hosts:1`", "is not a path from the repository root"),
        ("Frameworks", "`app/main.py`", "is not a file:line"),
        ("Frameworks", "app/main.py:1", "is not a file:line"),
        ("Frameworks", "`app/main.py:0`", "is not a file:line"),
        ("Frameworks", "`app/main.py:1-3`", "is not a file:line"),
        ("Frameworks", "a guess", "is not a file:line"),
        ("Frameworks", "", "is not a file:line"),
        ("Frameworks", "generation date", "is not a file:line"),
        ("Frameworks", "`git branch --list main`", "is not a file:line"),
        ("Frameworks", "`CLAUDE.md:1`", "is outside what Doc Sync scans"),
        ("Frameworks", "`claude.md:1`", "is outside what Doc Sync scans"),
        ("Frameworks", "`docs/user-stories.md:1`", "is outside what Doc Sync scans"),
        ("Frameworks", "`tests/doc_sync/conftest.py:1`", "is outside what Doc Sync scans"),
        ("Frameworks", "`todo.db:1`", "is outside what Doc Sync scans"),
        ("Frameworks", "`.coverage:1`", "is outside what Doc Sync scans"),
        ("Frameworks", "`.mcp.json:1`", "is outside what Doc Sync scans"),
        ("Frameworks", "`.env.example:1`", "is outside what Doc Sync scans"),
        ("Main Branch", "`app/main.py:1`", "is not `git branch --list main`"),
        ("Main Branch", "generation date", "is not `git branch --list main`"),
        ("Main Branch", "`git log`", "is not `git branch --list main`"),
        ("Main Branch", "`git remote get-url origin`", "is not `git branch --list main`"),
        ("Last Updated", "`app/main.py:1`", "is not 'generation date'"),
    ],
)
def test_bad_source_fails(
    sample_page: str,
    evidence_problems: Callable[[str], list[str]],
    label: str,
    sources: str,
    problem: str,
) -> None:
    problems = evidence_problems(with_sources(sample_page, label, sources))

    assert len(problems) == 1
    assert problems[0].startswith(f"Evidence for '{label}': ")
    assert problem in problems[0]


def facts_line(key: str) -> int:
    lines = FACTS_PATH.read_text(encoding="utf-8-sig").splitlines()
    return next(number for number, line in enumerate(lines, 1) if line.startswith(key))


@pytest.mark.parametrize(("label", "key"), FACT_FIELDS.items())
def test_fact_field_can_cite_only_the_line_that_defines_it(
    sample_page: str, evidence_problems: Callable[[str], list[str]], label: str, key: str
) -> None:
    page = set_value(sample_page, label, "Team Blue")
    other_key = next(other for other in FACT_FIELDS.values() if other != key)

    assert evidence_problems(f"{page}| {label} | `app-facts.toml:{facts_line(key)}` |\n") == []
    for source in [f"`app-facts.toml:{facts_line(other_key)}`", "`app/main.py:1`"]:
        problems = evidence_problems(f"{page}| {label} | {source} |\n")

        assert problems == [
            f"Evidence for '{label}': must cite the line of app-facts.toml that defines '{key}'"
        ]


def test_last_line_of_a_file_can_be_cited_but_not_the_one_after(
    sample_page: str, evidence_problems: Callable[[str], list[str]]
) -> None:
    last = len((REPOSITORY_ROOT / "pyproject.toml").read_text(encoding="utf-8").splitlines())

    at_the_end = with_sources(sample_page, "Frameworks", f"`pyproject.toml:{last}`")
    past_the_end = with_sources(sample_page, "Frameworks", f"`pyproject.toml:{last + 1}`")

    assert evidence_problems(at_the_end) == []
    assert len(evidence_problems(past_the_end)) == 1


@pytest.mark.parametrize(
    ("row", "problem"),
    [
        ("| Cloud Provider | `app/main.py:1` |", "is Not Found but has an Evidence row"),
        ("| Owner | `app/main.py:1` |", "Evidence row 'Owner' names no field on the page"),
        ("| Main Branch | `git branch --list main` |", "Field 'Main Branch' has 2 Evidence rows"),
        ("| Main Branch | a | b |", "Not a two-column Evidence row"),
        ("Some text after the table.", "Not a two-column Evidence row"),
    ],
)
def test_wrong_evidence_row_fails(
    sample_page: str, evidence_problems: Callable[[str], list[str]], row: str, problem: str
) -> None:
    problems = evidence_problems(f"{sample_page}{row}\n")

    assert len(problems) == 1
    assert problem in problems[0]


def test_missing_evidence_table_fails(
    sample_page: str, evidence_problems: Callable[[str], list[str]]
) -> None:
    problems = evidence_problems(sample_page.split("## Evidence")[0])

    assert "Section '## Evidence' is missing" in problems
    assert "Field 'Application Name' has a value but no Evidence row" in problems


def test_wrong_evidence_columns_fail(
    sample_page: str, evidence_problems: Callable[[str], list[str]]
) -> None:
    problems = evidence_problems(sample_page.replace("| Field | Source |", "| Name | Source |"))

    assert "The Evidence table does not start with the columns 'Field' and 'Source'" in problems


def test_evidence_table_that_is_not_last_fails(
    sample_page: str, evidence_problems: Callable[[str], list[str]]
) -> None:
    problems = evidence_problems(f"{sample_page}\n## Notes\n")

    assert problems == ["The Evidence table is not the last thing on the page"]


@pytest.mark.parametrize(("label", "key"), FACT_FIELDS.items())
def test_filled_fact_is_shown_as_written(
    sample_page: str, template_text: str, write_facts: FactsWriter, label: str, key: str
) -> None:
    facts = write_facts(f'{key} = "Team Blue"\n')
    page = set_value(sample_page, label, "Team Blue")

    assert check_facts(page, template_text, facts) == []


@pytest.mark.parametrize(("label", "key"), FACT_FIELDS.items())
@pytest.mark.parametrize("shown", ["Team Red", "Not Found"])
def test_wrong_facts_value_fails(
    sample_page: str,
    template_text: str,
    write_facts: FactsWriter,
    label: str,
    key: str,
    shown: str,
) -> None:
    facts = write_facts(f'{key} = "Team Blue"\n')

    problems = check_facts(set_value(sample_page, label, shown), template_text, facts)

    assert problems == [
        f"Field '{label}' shows {shown!r}, but app-facts.toml gives 'Team Blue'"
    ]


@pytest.mark.parametrize(
    "facts_text",
    ['maintainers = ""\n', 'maintainers = "   "\n', 'maintainers = " \\t\\n "\n', "", None],
    ids=["blank", "spaces", "whitespace", "missing key", "missing file"],
)
def test_blank_or_missing_fact_must_show_not_found(
    sample_page: str,
    template_text: str,
    write_facts: FactsWriter,
    tmp_path: Path,
    facts_text: str | None,
) -> None:
    facts = tmp_path / "absent.toml" if facts_text is None else write_facts(facts_text)
    guessed = set_value(sample_page, "Maintainers", "Someone")

    assert check_facts(sample_page, template_text, facts) == []
    problems = check_facts(guessed, template_text, facts)
    assert len(problems) == 1
    assert "'Maintainers' shows 'Someone'" in problems[0]


def test_facts_file_with_a_byte_order_mark_is_read(
    sample_page: str, template_text: str, write_facts: FactsWriter
) -> None:
    facts = write_facts('\ufeffmaintainers = "Team Blue"\n')
    page = set_value(sample_page, "Maintainers", "Team Blue")

    assert check_facts(page, template_text, facts) == []


@pytest.mark.parametrize(
    ("toml_value", "shown"),
    [
        ('"Ann | Bob"', r"Ann \| Bob"),
        ('"Ann\\nBob"', "Ann<br>Bob"),
        ('"Ann\\r\\nBob"', "Ann<br>Bob"),
        ('"""\nAnn\nBob | Cy\n"""', r"Ann<br>Bob \| Cy<br>"),
    ],
)
def test_pipes_and_line_breaks_in_a_fact_are_escaped(
    sample_page: str,
    template_text: str,
    write_facts: FactsWriter,
    toml_value: str,
    shown: str,
) -> None:
    facts = write_facts(f"maintainers = {toml_value}\n")
    page = set_value(sample_page, "Maintainers", shown)
    unescaped = set_value(
        sample_page, "Maintainers", tomllib.loads(facts.read_text("utf-8"))["maintainers"]
    )

    assert check_facts(page, template_text, facts) == []
    assert check_facts(unescaped, template_text, facts) != []


@pytest.mark.parametrize(
    ("facts_text", "problem"),
    [
        ("maintainers = \n", "app-facts.toml is not valid TOML"),
        ("maintainers = 5\n", "the value of 'maintainers' is not text"),
        ('jira_board = ["a"]\n', "the value of 'jira_board' is not text"),
    ],
)
def test_unusable_facts_file_fails(
    sample_page: str,
    template_text: str,
    write_facts: FactsWriter,
    facts_text: str,
    problem: str,
) -> None:
    problems = check_facts(sample_page, template_text, write_facts(facts_text))

    assert len(problems) == 1
    assert problem in problems[0]


@pytest.mark.parametrize("label", ["Cloud Provider", "Infrastructure", "Deployment Pipeline"])
def test_filled_fixed_field_fails(sample_page: str, template_text: str, label: str) -> None:
    problems = check_fixed_fields(set_value(sample_page, label, "AWS"), template_text)

    assert problems == [f"Field '{label}' shows 'AWS', expected 'Not Found'"]


def test_missing_fixed_or_fact_field_fails(
    sample_page: str, template_text: str, tmp_path: Path
) -> None:
    page = sample_page.replace("- **Maintainers:** Not Found\n", "").replace(
        "| Infrastructure | Not Found |\n", ""
    )

    assert len(check_facts(page, template_text, tmp_path / "absent.toml")) == 1
    assert len(check_fixed_fields(page, template_text)) == 1


def test_sample_page_with_filled_facts_passes_every_check(
    sample_page: str,
    template_text: str,
    app_name: str,
    evidence_problems: Callable[[str], list[str]],
    write_facts: FactsWriter,
    write_page: Callable[[str], Path],
    generated_dir: Path,
) -> None:
    facts = write_facts('maintainers = "Ann | Bob"\n')
    page = set_value(sample_page, "Maintainers", r"Ann \| Bob")
    page += f"| Maintainers | `app-facts.toml:{facts_line('maintainers')}` |\n"
    write_page(page)

    assert check_structure(generated_dir, template_text, app_name) == []
    assert check_facts(page, template_text, facts) == []
    assert evidence_problems(page) == []


def test_real_page_cites_existing_evidence() -> None:
    template_text = TEMPLATE_PATH.read_text(encoding="utf-8")

    assert check_evidence(read_real_page(), template_text, REPOSITORY_ROOT) == []


def test_real_page_shows_the_facts_file_values() -> None:
    template_text = TEMPLATE_PATH.read_text(encoding="utf-8")

    assert check_facts(read_real_page(), template_text, FACTS_PATH) == []


def test_real_page_states_nothing_about_cloud_or_deployment() -> None:
    template_text = TEMPLATE_PATH.read_text(encoding="utf-8")

    assert check_fixed_fields(read_real_page(), template_text) == []
