import re
from collections.abc import Callable
from pathlib import Path

import pytest

from structure_checks import (
    GENERATED_DIR,
    TEMPLATE_PATH,
    check_structure,
    parse_field,
    read_template_fields,
    split_sections,
)

PageWriter = Callable[..., Path]
Problems = Callable[[str], list[str]]


@pytest.fixture
def problems_in(
    write_page: PageWriter, generated_dir: Path, template_text: str, app_name: str
) -> Problems:
    def check(page_text: str) -> list[str]:
        write_page(page_text)
        return check_structure(generated_dir, template_text, app_name)

    return check


def change_field_line(page_text: str, label: str, change: Callable[[str], str]) -> str:
    lines = page_text.split("\n")
    index = next(
        number
        for number, line in enumerate(lines)
        if (found := parse_field(line)) and found[0] == label
    )
    lines[index] = change(lines[index])
    return "\n".join(lines)


def without_value(line: str) -> str:
    if line.startswith("|"):
        found = parse_field(line)
        assert found
        return f"| {found[0]} |  |"
    fixed_text = " (via Claude Doc Sync)" if "(via Claude Doc Sync)" in line else ""
    return line[: line.index(":**") + 3] + fixed_text


def test_template_fields_are_read(template_text: str) -> None:
    fields = read_template_fields(template_text)

    placeholders_below_the_heading = len(re.findall(r"\{\{", template_text)) - 1
    assert len(fields) == placeholders_below_the_heading
    assert len(split_sections(template_text)) == 7
    assert {field.section for field in fields} == set(split_sections(template_text))
    assert {"Application Name", "Language/Runtime", "Last Updated"} <= {
        field.label for field in fields
    }


def test_template_line_the_checks_cannot_read_is_an_error(template_text: str) -> None:
    with pytest.raises(ValueError, match="not a field the checks can read"):
        read_template_fields(template_text + "\nOwned by {{Team}}\n")


def test_sample_page_passes(problems_in: Problems, sample_page: str) -> None:
    assert problems_in(sample_page) == []


def test_sample_page_has_an_evidence_row_for_each_stated_value(
    sample_page: str, template_text: str
) -> None:
    page_sections = split_sections(sample_page)
    stated = []
    for field in read_template_fields(template_text):
        section = page_sections[field.section]
        values = dict(found for line in section if (found := parse_field(line)))
        if not values[field.label].startswith("Not Found"):
            stated.append(field.label)
    evidence = page_sections["## Evidence"]
    rows = [parse_field(line) for line in evidence if line.startswith("|")]

    assert list(page_sections)[-1] == "## Evidence"
    assert rows[0] == ("Field", "Source")
    assert [row[0] for row in rows[2:] if row] == stated


@pytest.mark.parametrize("create_folder", [False, True])
def test_missing_page_fails(
    generated_dir: Path, template_text: str, app_name: str, create_folder: bool
) -> None:
    if create_folder:
        generated_dir.mkdir()

    problems = check_structure(generated_dir, template_text, app_name)

    assert len(problems) == 1
    assert "found 0" in problems[0]


def test_second_page_fails(
    problems_in: Problems, write_page: PageWriter, sample_page: str
) -> None:
    write_page(sample_page, "Old App - Technical Profile (Auto-Generated).md")

    problems = problems_in(sample_page)

    assert len(problems) == 1
    assert "found 2" in problems[0]


@pytest.mark.parametrize(
    "name",
    [
        "Other - Technical Profile (Auto-Generated).md",
        "todo api - Technical Profile (Auto-Generated).md",
        "TODO API.md",
    ],
)
def test_wrong_file_name_fails(
    write_page: PageWriter,
    generated_dir: Path,
    template_text: str,
    app_name: str,
    sample_page: str,
    name: str,
) -> None:
    write_page(sample_page, name)

    problems = check_structure(generated_dir, template_text, app_name)

    assert len(problems) == 1
    assert f"The page file is '{name}'" in problems[0]


@pytest.mark.parametrize(
    "heading",
    [
        "# Application Profile: TODO API",
        "# Other - Technical Profile (Auto-Generated)",
        "## TODO API - Technical Profile (Auto-Generated)",
        "# TODO API - Technical Profile (Auto-Generated)\n# TODO API",
    ],
)
def test_wrong_title_fails(problems_in: Problems, sample_page: str, heading: str) -> None:
    _, body = sample_page.split("\n", 1)

    problems = problems_in(f"{heading}\n{body}")

    assert any("level-1 headings" in problem for problem in problems)


def test_each_missing_field_fails(
    problems_in: Problems, sample_page: str, template_text: str
) -> None:
    for field in read_template_fields(template_text):
        page = change_field_line(sample_page, field.label, lambda line: "")

        assert problems_in(page) == [
            f"Field '{field.label}' in section '{field.section}' "
            "is missing or not in the template's layout"
        ]


def test_each_field_without_a_value_fails(
    problems_in: Problems, sample_page: str, template_text: str
) -> None:
    for field in read_template_fields(template_text):
        page = change_field_line(sample_page, field.label, without_value)

        assert problems_in(page) == [
            f"Field '{field.label}' in section '{field.section}' has no value"
        ]


def test_lost_fixed_text_fails(problems_in: Problems, sample_page: str) -> None:
    page = sample_page.replace(" (via Claude Doc Sync)", "")

    assert problems_in(page) == [
        "Field 'Last Updated' in section '## 7. Deployment Status' "
        "has lost the template's text '(via Claude Doc Sync)'"
    ]


def test_field_given_twice_fails(problems_in: Problems, sample_page: str) -> None:
    page = change_field_line(sample_page, "Cloud Provider", lambda line: f"{line}\n{line}")

    problems = problems_in(page)

    assert len(problems) == 1
    assert "'Cloud Provider'" in problems[0]
    assert "appears 2 times" in problems[0]


def test_unescaped_pipe_in_a_table_value_fails(
    problems_in: Problems, sample_page: str
) -> None:
    page = change_field_line(sample_page, "Frameworks", lambda line: "| Frameworks | a | b |")

    problems = problems_in(page)

    assert len(problems) == 1
    assert "'Frameworks'" in problems[0]


def test_escaped_pipe_in_a_table_value_passes(
    problems_in: Problems, sample_page: str
) -> None:
    page = change_field_line(sample_page, "Frameworks", lambda line: r"| Frameworks | a \| b |")

    assert problems_in(page) == []


def test_each_missing_section_fails(
    problems_in: Problems, sample_page: str, template_text: str
) -> None:
    for section in split_sections(template_text):
        problems = problems_in(sample_page.replace(f"{section}\n", ""))

        assert f"Section '{section}' is missing" in problems


@pytest.mark.parametrize("placeholder", ["{{Service_Owner}}", "{{ Unknown }}", "{{}}"])
def test_leftover_placeholder_fails(
    problems_in: Problems, sample_page: str, placeholder: str
) -> None:
    problems = problems_in(f"{sample_page}\n{placeholder}\n")

    assert problems == [f"Placeholder {placeholder} remains"]


def test_field_added_to_the_template_is_required(
    write_page: PageWriter,
    generated_dir: Path,
    template_text: str,
    app_name: str,
    sample_page: str,
) -> None:
    write_page(sample_page)
    longer_template = template_text + "- **Licence:** {{Licence}}\n"

    problems = check_structure(generated_dir, longer_template, app_name)

    assert len(problems) == 1
    assert "'Licence'" in problems[0]


def test_real_page_has_the_template_structure(app_name: str) -> None:
    template_text = TEMPLATE_PATH.read_text(encoding="utf-8")

    assert check_structure(GENERATED_DIR, template_text, app_name) == []
