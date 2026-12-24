import ast
import re
from collections.abc import Iterator, Mapping
from pathlib import Path

from structure_checks import parse_field

APP_DIR = Path(__file__).resolve().parents[2] / "app"

# The one function allowed to read a variable whose name is not written out. Its calls are
# checked instead.
_SETTING_READER = "_read_setting"
_ENVIRONMENT_MAPPINGS = {"environ", "environb"}
_ENVIRONMENT_GETTERS = {"getenv", "getenvb"}
_MAPPING_READS = {"get", "pop", "setdefault", "__getitem__"}

_SECRET_NAME = r"(?:password|passwd|secret|token|api[_-]?key|account[_-]?key)"
_SECRET_FORMATS = {
    "a private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY"),
    "an AWS access key id": re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    "a GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}|\bgithub_pat_[A-Za-z0-9_]{22,}"),
    "an API key starting sk-": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    "a Slack token": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    "a Google API key": re.compile(r"\bAIza[0-9A-Za-z_-]{35}"),
    "a JSON web token": re.compile(r"\beyJ[\w-]{8,}\.eyJ[\w-]{8,}\.[\w-]{8,}"),
    "a password, secret or token assignment": re.compile(
        rf"(?i){_SECRET_NAME}[\w-]*[`*\"']*\s*=\s*[`*\"']*[^\s`*\"';|]{{6,}}"
    ),
    # No '*' before the colon, so that a bold field label is not read as a secret.
    "a password, secret or token after a colon": re.compile(
        rf"(?i){_SECRET_NAME}(?:[_-][A-Za-z0-9]+)*[`\"']?\s*:\s*[`\"']*[^\s`*\"';|]{{6,}}"
    ),
    "an authorization header": re.compile(
        r"(?i)authorization[`*\"']*\s*:\s*[`*\"']*(?:bearer|basic)\s+[A-Za-z0-9._~+/=-]{8,}"
    ),
}
_URL_WITH_USER = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://[^\s/?#`\"'<>|]*@")
_SSH_ADDRESS = re.compile(r"[\w.+-]+@[\w.-]+:[\w~/.-]+")


def _lines(page_text: str) -> Iterator[tuple[int, str]]:
    return enumerate(page_text.splitlines(), start=1)


def check_environment_values(
    page_text: str, defaults: Mapping[str, str], environ: Mapping[str, str]
) -> list[str]:
    # The matched text is never put in a message: it may be the secret itself.
    problems = []
    for name, default in defaults.items():
        assignment = re.compile(rf"\b{re.escape(name)}[`*\"']*\s*=\s*[`*\"']*[^\s`*\"';|]")
        values = {"default": default, "current": environ.get(name, "")}
        for number, line in _lines(page_text):
            if assignment.search(line):
                problems.append(f"Line {number} gives a value to {name}")
            problems.extend(
                f"Line {number} contains the {kind} value of {name}"
                for kind, value in values.items()
                if value and value in line
            )
    return problems


def check_secrets(page_text: str) -> list[str]:
    return [
        f"Line {number} looks like {kind}"
        for number, line in _lines(page_text)
        for kind, pattern in _SECRET_FORMATS.items()
        if pattern.search(line)
    ]


def check_url_credentials(page_text: str) -> list[str]:
    problems = []
    for number, line in _lines(page_text):
        if _URL_WITH_USER.search(line) or _SSH_ADDRESS.search(line):
            problems.append(f"Line {number} has a URL with user information before the '@'")
        field = parse_field(line)
        # Only the remote URL: other links, such as a JIRA board, may need a query string.
        if field and field[0] == "GitHub Repository" and "?" in field[1]:
            problems.append(f"Line {number} has a repository URL with a query string")
    return problems


def _literal(node: ast.expr | None) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str | bytes):
        return node.value if isinstance(node.value, str) else node.value.decode()
    return None


def _first_argument(call: ast.Call) -> ast.expr | None:
    if call.args:
        return call.args[0]
    return next((keyword.value for keyword in call.keywords if keyword.arg == "key"), None)


def _name_read(node: ast.expr, parents: Mapping[ast.AST, ast.AST], is_getter: bool) -> str | None:
    """Return the variable name read at this use of the environment, if it is written out."""
    parent = parents[node]
    if is_getter:
        if isinstance(parent, ast.Call) and parent.func is node:
            return _literal(_first_argument(parent))
        return None
    if isinstance(parent, ast.Subscript):
        return _literal(parent.slice)
    if isinstance(parent, ast.Attribute) and parent.attr in _MAPPING_READS:
        call = parents[parent]
        if isinstance(call, ast.Call) and call.func is parent:
            return _literal(_first_argument(call))
    if isinstance(parent, ast.Compare) and isinstance(parent.ops[0], ast.In | ast.NotIn):
        return _literal(parent.left)
    return None


def _inside_setting_reader(node: ast.AST, parents: Mapping[ast.AST, ast.AST]) -> bool:
    while node in parents:
        node = parents[node]
        if isinstance(node, ast.FunctionDef) and node.name == _SETTING_READER:
            return True
    return False


def _os_imports(tree: ast.Module) -> tuple[set[str], dict[str, str]]:
    modules: set[str] = set()
    members: dict[str, str] = {}
    wanted = _ENVIRONMENT_MAPPINGS | _ENVIRONMENT_GETTERS
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.asname or alias.name for alias in node.names if alias.name == "os")
        elif isinstance(node, ast.ImportFrom) and node.module == "os":
            for alias in node.names:
                if alias.name == "*":
                    members.update({name: name for name in wanted})
                elif alias.name in wanted:
                    members[alias.asname or alias.name] = alias.name
    return modules, members


def _environment_reads(tree: ast.Module, is_main: bool) -> Iterator[tuple[int, str | None]]:
    parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    modules, members = _os_imports(tree)
    for node in ast.walk(tree):
        used = None
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            used = members.get(node.id)
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            if node.value.id in modules:
                used = node.attr
        if isinstance(node, ast.expr) and used in _ENVIRONMENT_MAPPINGS | _ENVIRONMENT_GETTERS:
            name = _name_read(node, parents, used in _ENVIRONMENT_GETTERS)
            if name is not None or not (is_main and _inside_setting_reader(node, parents)):
                yield node.lineno, name
        if isinstance(node, ast.Call):
            function = node.func
            called = getattr(function, "id", getattr(function, "attr", None))
            if called == _SETTING_READER:
                yield node.lineno, _literal(_first_argument(node))


def check_environment_reads(app_dir: Path, defaults: Mapping[str, str]) -> list[str]:
    sources = sorted(app_dir.rglob("*.py"))
    if not sources:
        return [f"No Python files found in {app_dir}"]
    problems = []
    for source in sources:
        tree = ast.parse(source.read_text(encoding="utf-8-sig"))
        relative = source.relative_to(app_dir)
        for line, name in _environment_reads(tree, relative.as_posix() == "main.py"):
            where = f"{relative.as_posix()}:{line}"
            if name is None:
                problems.append(f"{where} reads the environment in a way the check cannot follow")
            elif name not in defaults:
                problems.append(f"{where} reads {name}, which is not in the dictionary in main.py")
    return problems
