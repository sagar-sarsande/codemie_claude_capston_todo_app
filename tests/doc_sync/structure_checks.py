import re
from dataclasses import dataclass
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
TEMPLATE_PATH = REPOSITORY_ROOT / "templates" / "Technical-App-Manifest-v1.md"
GENERATED_DIR = REPOSITORY_ROOT / "docs" / "generated"

_PLACEHOLDER = re.compile(r"\{\{.*?\}\}")
_BULLET = re.compile(r"- \*\*(?P<label>.+?):\*\*(?P<value>.*)")
_CELL_BORDER = re.compile(r"(?<!\\)\|")


@dataclass(frozen=True)
class TemplateField:
    section: str
    label: str
    text_after_value: str


def page_title(app_name: str) -> str:
    return f"{app_name} - Technical Profile (Auto-Generated)"


def split_sections(text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {}
    lines: list[str] | None = None
    for line in text.splitlines():
        if line.startswith("## "):
            lines = sections.setdefault(line.rstrip(), [])
        elif lines is not None:
            lines.append(line)
    return sections


def parse_field(line: str) -> tuple[str, str] | None:
    bullet = _BULLET.fullmatch(line.rstrip())
    if bullet:
        return bullet["label"], bullet["value"].strip()
    if line.startswith("|"):
        cells = [cell.strip() for cell in _CELL_BORDER.split(line.strip())[1:-1]]
        if len(cells) == 2:
            return cells[0], cells[1]
    return None


def read_template_fields(template_text: str) -> list[TemplateField]:
    fields = []
    for section, lines in split_sections(template_text).items():
        for line in lines:
            if not _PLACEHOLDER.search(line):
                continue
            parsed = parse_field(line)
            placeholder = _PLACEHOLDER.match(parsed[1]) if parsed else None
            if parsed is None or placeholder is None:
                raise ValueError(f"Template line is not a field the checks can read: {line}")
            label, value = parsed
            fields.append(TemplateField(section, label, value[placeholder.end() :].strip()))
    return fields


def values_of(field: TemplateField, sections: dict[str, list[str]]) -> list[str]:
    parsed = map(parse_field, sections.get(field.section, []))
    return [found[1] for found in parsed if found and found[0] == field.label]


def read_real_page() -> str:
    pages = sorted(GENERATED_DIR.glob("*.md"))
    assert len(pages) == 1, f"Expected exactly one page in {GENERATED_DIR}, found {len(pages)}"
    return pages[0].read_text(encoding="utf-8-sig")


def check_file_name(page: Path, app_name: str) -> list[str]:
    expected = f"{page_title(app_name)}.md"
    if page.name != expected:
        return [f"The page file is '{page.name}', expected '{expected}'"]
    return []


def check_heading(page_text: str, app_name: str) -> list[str]:
    expected = f"# {page_title(app_name)}"
    headings = [line.rstrip() for line in page_text.splitlines() if line.startswith("# ")]
    if headings != [expected]:
        return [f"The level-1 headings are {headings}, expected only '{expected}'"]
    return []


def check_fields(page_text: str, template_text: str) -> list[str]:
    page_sections = split_sections(page_text)
    problems = [
        f"Section '{section}' is missing"
        for section in split_sections(template_text)
        if section not in page_sections
    ]
    for field in read_template_fields(template_text):
        values = values_of(field, page_sections)
        where = f"Field '{field.label}' in section '{field.section}'"
        if not values:
            problems.append(f"{where} is missing or not in the template's layout")
        elif len(values) > 1:
            problems.append(f"{where} appears {len(values)} times")
        elif not values[0].removesuffix(field.text_after_value).strip():
            problems.append(f"{where} has no value")
        elif not values[0].endswith(field.text_after_value):
            problems.append(f"{where} has lost the template's text '{field.text_after_value}'")
    return problems


def check_placeholders(page_text: str) -> list[str]:
    return [f"Placeholder {found} remains" for found in _PLACEHOLDER.findall(page_text)]


def check_structure(generated_dir: Path, template_text: str, app_name: str) -> list[str]:
    pages = sorted(generated_dir.glob("*.md"))
    if len(pages) != 1:
        names = [page.name for page in pages]
        return [f"Expected exactly one page in {generated_dir}, found {len(pages)}: {names}"]
    page_text = pages[0].read_text(encoding="utf-8-sig")
    return [
        *check_file_name(pages[0], app_name),
        *check_heading(page_text, app_name),
        *check_fields(page_text, template_text),
        *check_placeholders(page_text),
    ]
