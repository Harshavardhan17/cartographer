import json
import os
import pathlib
from collections.abc import Callable
from typing import Any

from cartographer.budget import SKIP_DIRECTORIES

MAX_LINES = 400
MAX_MATCHES = 200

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
    return candidate


def list_files(pattern: str = "*.py") -> str:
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
    lines = resolve(path).read_text(errors="replace").splitlines()
    if start > len(lines):
        raise ToolError(f"{path} has {len(lines)} lines, so start={start} is past the end")
    last = len(lines) if end is None else min(end, len(lines))
    window = lines[start - 1 : last][:MAX_LINES]
    numbered = "\n".join(f"{start + offset:5}  {line}" for offset, line in enumerate(window))
    header = f"{path} lines {start}-{start + len(window) - 1} of {len(lines)}"
    return f"{header}\n{numbered}"


TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": (
                "List files in the repository whose path matches a glob pattern, "
                "relative to the repository root. Call this before reading anything, "
                "to see the shape of the repository. Returns at most 200 paths."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {
                        "type": "string",
                        "description": "A glob such as '*.py', 'src/**/*.py' or 'README*'.",
                    }
                },
                "required": ["pattern"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": (
                "Read one slice of one file, returned as numbered lines. Ask for the "
                "narrowest slice that answers your question: reading a whole large file "
                "spends context you will need later. Returns at most 400 lines."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path relative to the repository root.",
                    },
                    "start": {
                        "type": "integer",
                        "description": "First line to return, counting from 1.",
                    },
                    "end": {
                        "type": "integer",
                        "description": "Last line to return, inclusive.",
                    },
                },
                "required": ["path", "start", "end"],
                "additionalProperties": False,
            },
        },
    },
]

HANDLERS: dict[str, Callable[..., str]] = {
    "list_files": list_files,
    "read_file": read_file,
}


def dispatch(name: str, arguments: str) -> str:
    handler = HANDLERS.get(name)
    if handler is None:
        return f"error: there is no tool named {name!r}. Tools: {', '.join(sorted(HANDLERS))}"
    try:
        parsed = json.loads(arguments or "{}")
    except json.JSONDecodeError as error:
        return f"error: the arguments for {name} were not valid JSON: {error}"
    if not isinstance(parsed, dict):
        return f"error: the arguments for {name} must be a JSON object"
    try:
        return handler(**parsed)
    except TypeError as error:
        return f"error: wrong arguments for {name}: {error}"
    except ToolError as error:
        return f"error: {error}"
    except Exception as error:
        return f"error: {name} raised {type(error).__name__}: {error}"
