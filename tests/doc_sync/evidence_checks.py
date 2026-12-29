import re
import tomllib
from pathlib import Path

from structure_checks import (
    REPOSITORY_ROOT,
    parse_field,
    read_template_fields,
    split_sections,
    values_of,
)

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
_DATE_FIELD = "Last Updated"
_DATE_SOURCE = "generation date"
# Field -> (the only source it can have, how that source is written).
_GIT_SOURCES = {
    "Main Branch": (re.compile(r"`git branch --list main`"), "`git branch --list main`"),
    "GitHub Repository": (
        re.compile(r"`git remote get-url [^\s`<>]+`"),
        "`git remote get-url <name>`",
    ),
}
# What the doc-sync skill tells the scan to skip.
_SKIPPED_TOP_FOLDERS = {
    ".claude",
    ".sdlc",
    ".codemie",
    ".git",
    ".venv",
    ".pytest_cache",
    "templates",
    "docs",
}
_SKIPPED_FILES = {
    ".env",
    ".env.example",
    ".mcp.json",
    ".coverage",
    "claude.md",
    "requirements.md",
    "architecture.md",
    "design-review.md",
    "impl-plan.md",
    "code-review.md",
    "test-report.md",
    "pr_description.md",
    "changelog.md",
}
_SKIPPED_SUFFIXES = (".db", ".db-journal")


def _field_values(page_text: str, template_text: str) -> dict[str, str]:
    sections = split_sections(page_text)
    return {
        field.label: value.removesuffix(field.text_after_value).strip()
        for field in read_template_fields(template_text)
        for value in values_of(field, sections)
    }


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


def _is_skipped(path: Path) -> bool:
    # Lower case, because Windows opens a file under any spelling of its name.
    parts = [part.lower() for part in path.parts]
    return (
        parts[0] in _SKIPPED_TOP_FOLDERS
        or parts[:2] == ["tests", "doc_sync"]
        or "__pycache__" in parts
        or parts[-1] in _SKIPPED_FILES
        or parts[-1].endswith(_SKIPPED_SUFFIXES)
    )


def _check_file_source(label: str, path_text: str, line: int, repository_root: Path) -> str | None:
    path = Path(path_text)
    if "\\" in path_text or not path.parts or path.anchor or ".." in path.parts:
        return f"'{path_text}' is not a path from the repository root written with '/'"
    if _is_skipped(path):
        return f"'{path_text}' is outside what Doc Sync scans"
    cited = repository_root / path
    if not cited.is_file():
        return f"cited file '{path_text}' does not exist"
    lines = cited.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    if line > len(lines):
        return f"cited line {path_text}:{line} does not exist, the file has {len(lines)} lines"
    key = _FACT_KEYS.get(label)
    if key:
        defines_key = re.compile(rf"\s*[\"']?{key}[\"']?\s*=")
        if path.as_posix() != FACTS_PATH.name or not defines_key.match(lines[line - 1]):
            return f"must cite the line of {FACTS_PATH.name} that defines '{key}'"
    return None


def _check_source(label: str, source: str, repository_root: Path) -> str | None:
    if label == _DATE_FIELD:
        return None if source == _DATE_SOURCE else f"'{source}' is not '{_DATE_SOURCE}'"
    if label in _GIT_SOURCES:
        pattern, written = _GIT_SOURCES[label]
        return None if pattern.fullmatch(source) else f"'{source}' is not {written}"
    cited = _FILE_SOURCE.fullmatch(source)
    if cited:
        return _check_file_source(label, cited["path"], int(cited["line"]), repository_root)
    return f"'{source}' is not a file:line"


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
            problem = _check_source(label, source.strip(), repository_root)
            if problem:
                problems.append(f"Evidence for '{label}': {problem}")
    return problems


def _as_written_on_the_page(fact: str) -> str:
    return re.sub(r"\r\n|\r|\n", "<br>", fact.replace("|", r"\|")).strip()


def check_facts(page_text: str, template_text: str, facts_path: Path) -> list[str]:
    facts: dict[str, object] = {}
    if facts_path.exists():
        try:
            # utf-8-sig: Windows PowerShell saves a byte-order mark, which tomllib rejects.
            facts = tomllib.loads(facts_path.read_text(encoding="utf-8-sig"))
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
