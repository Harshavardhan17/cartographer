import json
import os
import pathlib
from collections.abc import Callable
from typing import Any

from cartographer import symbols, trust
from cartographer.budget import SKIP_DIRECTORIES
from cartographer.records import json_object

MAX_LINES = 400
MAX_MATCHES = 200
PYTHON_SUFFIXES = {".py", ".pyi"}

SANDBOX = pathlib.Path(os.environ.get("CARTOGRAPHER_ROOT", ".")).resolve()


class ToolError(Exception):
    pass


def set_sandbox(root: pathlib.Path) -> None:
    global SANDBOX
    SANDBOX = root.resolve()


def resolve(path: str) -> pathlib.Path:
    candidate = (SANDBOX / path).resolve()
    if candidate != SANDBOX and SANDBOX not in candidate.parents:
        raise ToolError(f"{path} resolves outside the sandbox root {SANDBOX}")
    if not candidate.is_file():
        raise ToolError(f"{path} is not a readable file")
    try:
        trust.readable(candidate.relative_to(SANDBOX))
    except trust.TrustError as error:
        raise ToolError(str(error)) from error
    size = candidate.stat().st_size
    if size > trust.MAX_BYTES:
        raise ToolError(
            f"{path} is {size} bytes, over the {trust.MAX_BYTES} byte cap; this reader "
            f"opens source files, not bundles or data dumps"
        )
    return candidate


def openable(path: str) -> bool:
    try:
        resolve(path)
    except ToolError:
        return False
    return True


def list_files(pattern: str = "*.py") -> str:
    requested = pathlib.PurePath(pattern)
    if requested.is_absolute() or ".." in requested.parts:
        raise ToolError(
            f"{pattern} can leave the sandbox root; use a pattern relative to the "
            "repository root, without '..', such as 'src/**/*.py'"
        )
    matches = [
        found.relative_to(SANDBOX).as_posix()
        for found in sorted(SANDBOX.rglob(pattern))
        if found.is_file() and not SKIP_DIRECTORIES.intersection(found.relative_to(SANDBOX).parts)
    ]
    if not matches:
        return f"no files match {pattern!r}"
    shown = matches[:MAX_MATCHES]
    omitted = len(matches) - len(shown)
    tail = "" if omitted == 0 else f"\n... and {omitted} more, narrow the pattern"
    return "\n".join(shown) + tail


def read_file(path: str, start: int = 1, end: int | None = None) -> str:
    if start < 1:
        raise ToolError(f"start is 1-based; got {start}")
    if end is not None and end < start:
        raise ToolError(f"end={end} is before start={start}")
    source = resolve(path).read_text(errors="replace")
    total = len(source.splitlines())
    if start > total:
        raise ToolError(f"{path} has {total} lines, so start={start} is past the end")
    last = min(total if end is None else end, start + MAX_LINES - 1, total)
    header = f"{path} lines {start}-{last} of {total}"
    return f"{header}\n{symbols.numbered(source, start, last)}"


def parsed(path: str) -> tuple[str, list[symbols.Span]]:
    resolved = resolve(path)
    if resolved.suffix not in PYTHON_SUFFIXES:
        raise ToolError(f"{path} is not Python source; read it with read_file instead")
    source = resolved.read_text(errors="replace")
    try:
        return source, symbols.index(source)
    except SyntaxError as error:
        raise ToolError(f"{path} does not parse as Python: {error}") from error


def outline(path: str) -> str:
    source, spans = parsed(path)
    total = len(source.splitlines())
    if not spans:
        raise ToolError(f"{path} defines no symbols; read it with read_file instead")
    header = f"{path}: {len(spans)} symbols across {total} lines"
    return f"{header}\n{symbols.render(spans)}"


def read_symbol(path: str, name: str) -> str:
    source, spans = parsed(path)
    found = symbols.matches(spans, name)
    if not found:
        available = ", ".join(span.name for span in spans[:40]) or "nothing"
        raise ToolError(f"{path} has no symbol named {name!r}. It defines: {available}")
    if len(found) > 1:
        candidates = ", ".join(span.name for span in found)
        raise ToolError(f"{name!r} is ambiguous in {path}; ask for one of: {candidates}")
    span = found[0]
    if span.length > MAX_LINES:
        raise ToolError(
            f"{path}:{span.name} is {span.length} lines, over the {MAX_LINES} line cap; "
            f"read it with read_file from line {span.start}"
        )
    header = f"{path} {span.kind} {span.name} lines {span.start}-{span.end}"
    return f"{header}\n{symbols.numbered(source, span.start, span.end)}"


def function_tool(name: str, description: str, parameters: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": json_object(parameters),
        },
    }


COARSE_TOOLS: list[dict[str, Any]] = [
    function_tool(
        "list_files",
        "List files in the repository whose path matches a glob pattern, relative to the "
        "repository root. Call this before reading anything, to see the shape of the "
        "repository. Returns at most 200 paths.",
        {
            "pattern": {
                "type": "string",
                "description": "A glob such as '*.py', 'src/**/*.py' or 'README*'.",
            }
        },
    ),
    function_tool(
        "read_file",
        "Read one slice of one file, returned as numbered lines. Ask for the narrowest "
        "slice that answers your question: reading a whole large file spends context you "
        "will need later. Returns at most 400 lines.",
        {
            "path": {
                "type": "string",
                "description": "Path relative to the repository root.",
            },
            "start": {
                "type": "integer",
                "description": "First line to return, counting from 1.",
            },
            "end": {"type": "integer", "description": "Last line to return, inclusive."},
        },
    ),
]


SYMBOL_TOOLS: list[dict[str, Any]] = [
    function_tool(
        "list_files",
        "List repository files whose path matches a glob pattern, relative to the "
        "repository root. Start here to learn the shape of the repository. For any Python "
        "file this returns, call outline next rather than reading it. Returns at most 200 "
        "paths.",
        {
            "pattern": {
                "type": "string",
                "description": "A glob such as '*.py', 'src/**/*.py' or 'README*'.",
            }
        },
    ),
    function_tool(
        "outline",
        "List every symbol a Python file defines - classes, functions, methods and module "
        "constants - one per line with its line range, and nothing else. Costs a few dozen "
        "lines instead of the whole file and tells you which symbol is worth reading. Call "
        "this before read_symbol. Only works on Python; use read_file for anything else.",
        {
            "path": {
                "type": "string",
                "description": "Path to a .py or .pyi file, relative to the repository root.",
            }
        },
    ),
    function_tool(
        "read_symbol",
        "Read the source of one named symbol from a Python file, as numbered lines with "
        "its decorators. Spell the name exactly as outline printed it: a method is "
        "'ClassName.method'. This is the cheapest way to read code, because it returns one "
        "definition instead of one file. Refuses a symbol over 400 lines and tells you "
        "which line it starts on.",
        {
            "path": {
                "type": "string",
                "description": "Path to a .py or .pyi file, relative to the repository root.",
            },
            "name": {
                "type": "string",
                "description": "A symbol name from outline, such as 'main' or 'Meter.record'.",
            },
        },
    ),
    function_tool(
        "read_file",
        "Read a slice of any file as numbered lines. Use this only for files outline "
        "cannot handle - a README, a pyproject.toml, a data file - or when read_symbol has "
        "told you a definition is too long to return whole. For Python code, outline "
        "followed by read_symbol costs a fraction of this. Returns at most 400 lines.",
        {
            "path": {
                "type": "string",
                "description": "Path relative to the repository root.",
            },
            "start": {
                "type": "integer",
                "description": "First line to return, counting from 1.",
            },
            "end": {"type": "integer", "description": "Last line to return, inclusive."},
        },
    ),
]


TOOLSETS: dict[str, list[dict[str, Any]]] = {"coarse": COARSE_TOOLS, "symbol": SYMBOL_TOOLS}


def toolset(name: str) -> list[dict[str, Any]]:
    if name not in TOOLSETS:
        raise ToolError(f"unknown toolset {name!r}; pick one of {', '.join(sorted(TOOLSETS))}")
    return list(TOOLSETS[name])


TOOL_SCHEMAS: list[dict[str, Any]] = toolset(os.environ.get("CARTOGRAPHER_TOOLSET", "symbol"))

HANDLERS: dict[str, Callable[..., str]] = {
    "list_files": list_files,
    "outline": outline,
    "read_symbol": read_symbol,
    "read_file": read_file,
}


def advertised() -> list[str]:
    return sorted(str(schema["function"]["name"]) for schema in TOOL_SCHEMAS)


def dispatch(name: str, arguments: str) -> str:
    handler = HANDLERS.get(name)
    if handler is None or name not in advertised():
        return f"error: there is no tool named {name!r}. Tools: {', '.join(advertised())}"
    try:
        parsed_arguments = json.loads(arguments or "{}")
    except json.JSONDecodeError as error:
        return f"error: the arguments for {name} were not valid JSON: {error}"
    if not isinstance(parsed_arguments, dict):
        return f"error: the arguments for {name} must be a JSON object"
    try:
        return handler(**parsed_arguments)
    except TypeError as error:
        return f"error: wrong arguments for {name}: {error}"
    except ToolError as error:
        return f"error: {error}"
    except Exception as error:
        return f"error: {name} raised {type(error).__name__}: {error}"
