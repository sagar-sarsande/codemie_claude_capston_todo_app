import re
import tomllib
from pathlib import Path

from structure_checks import REPOSITORY_ROOT, parse_field, read_template_fields, split_sections

FACTS_PATH = REPOSITORY_ROOT / "app-facts.toml"

_NOT_FOUND = "Not Found"
_EVIDENCE_SECTION = "## Evidence"
_FACT_KEYS = {
    "Service Owner": "service_owner",
    "Business Impact": "business_impact",
    "On-Call Rotation": "on_call_rotation",
    "JIRA Board": "jira_board",
    "Maintainers": "maintainers",
}
_FIXED_NOT_FOUND = ("Cloud Provider", "Infrastructure", "Deployment Pipeline")
_FILE_SOURCE = re.compile(r"`(?P<path>[^`]+):(?P<line>[1-9][0-9]*)`")
_GIT_SOURCE = re.compile(r"`git (?:branch --list main|remote get-url [^\s`<>]+)`")
_DATE_SOURCE = "generation date"


def _field_values(page_text: str, template_text: str) -> dict[str, str]:
    sections = split_sections(page_text)
    values = {}
    for field in read_template_fields(template_text):
        for parsed in map(parse_field, sections.get(field.section, [])):
            if parsed and parsed[0] == field.label:
                values[field.label] = parsed[1].removesuffix(field.text_after_value).strip()
    return values


def _evidence_rows(page_text: str) -> tuple[list[tuple[str, str]], list[str]]:
    sections = split_sections(page_text)
    if _EVIDENCE_SECTION not in sections:
        return [], [f"Section '{_EVIDENCE_SECTION}' is missing"]
    problems = []
    if list(sections)[-1] != _EVIDENCE_SECTION:
        problems.append("The Evidence table is not the last thing on the page")
    table = []
    for line in filter(str.strip, sections[_EVIDENCE_SECTION]):
        row = parse_field(line) if line.startswith("|") else None
        if row is None:
            problems.append(f"Not a two-column Evidence row: {line}")
        else:
            table.append(row)
    if len(table) < 2 or table[0] != ("Field", "Source") or table[1][0].strip("-:"):
        problems.append("The Evidence table does not start with the columns 'Field' and 'Source'")
        return [], problems
    return table[2:], problems


def _check_file_source(path_text: str, line: int, repository_root: Path) -> str | None:
    path = Path(path_text)
    if "\\" in path_text or path.anchor or ".." in path.parts:
        return f"'{path_text}' is not a path from the repository root written with '/'"
    cited = repository_root / path
    if not cited.is_file():
        return f"cited file '{path_text}' does not exist"
    line_count = len(cited.read_text(encoding="utf-8", errors="replace").splitlines())
    if line > line_count:
        return f"cited line {path_text}:{line} does not exist, the file has {line_count} lines"
    return None


def _check_source(source: str, repository_root: Path) -> str | None:
    if source == _DATE_SOURCE or _GIT_SOURCE.fullmatch(source):
        return None
    cited = _FILE_SOURCE.fullmatch(source)
    if cited:
        return _check_file_source(cited["path"], int(cited["line"]), repository_root)
    return f"'{source}' is not a file:line, a git command or '{_DATE_SOURCE}'"


def check_evidence(page_text: str, template_text: str, repository_root: Path) -> list[str]:
    values = _field_values(page_text, template_text)
    rows, problems = _evidence_rows(page_text)
    labels = [label for label, _ in rows]
    for label, value in values.items():
        if value != _NOT_FOUND and label not in labels:
            problems.append(f"Field '{label}' has a value but no Evidence row")
    for label in dict.fromkeys(labels):
        if labels.count(label) > 1:
            problems.append(f"Field '{label}' has {labels.count(label)} Evidence rows")
    for label, sources in rows:
        if label not in values:
            problems.append(f"Evidence row '{label}' names no field on the page")
        elif values[label] == _NOT_FOUND:
            problems.append(f"Field '{label}' is Not Found but has an Evidence row")
        for source in sources.split(";"):
            problem = _check_source(source.strip(), repository_root)
            if problem:
                problems.append(f"Evidence for '{label}': {problem}")
    return problems


def _as_written_on_the_page(fact: str) -> str:
    return re.sub(r"\r\n|\r|\n", "<br>", fact.replace("|", r"\|")).strip()


def check_facts(page_text: str, template_text: str, facts_path: Path) -> list[str]:
    facts: dict[str, object] = {}
    if facts_path.exists():
        try:
            facts = tomllib.loads(facts_path.read_text(encoding="utf-8"))
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
            return [f"{facts_path.name} is not valid TOML: {error}"]
    problems = [
        f"{facts_path.name}: the value of '{key}' is not text"
        for key, value in facts.items()
        if not isinstance(value, str)
    ]
    if problems:
        return problems
    values = _field_values(page_text, template_text)
    for label, key in _FACT_KEYS.items():
        fact = str(facts.get(key, ""))
        expected = _as_written_on_the_page(fact) if fact.strip() else _NOT_FOUND
        if values.get(label) != expected:
            problems.append(
                f"Field '{label}' shows {values.get(label)!r}, "
                f"but {facts_path.name} gives {expected!r}"
            )
    return problems


def check_fixed_fields(page_text: str, template_text: str) -> list[str]:
    values = _field_values(page_text, template_text)
    return [
        f"Field '{label}' shows {values.get(label)!r}, expected '{_NOT_FOUND}'"
        for label in _FIXED_NOT_FOUND
        if values.get(label) != _NOT_FOUND
    ]
