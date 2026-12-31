import pathlib
import sys
from collections.abc import Callable
from urllib.parse import quote

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ResourceNotFoundError, ToolError

from cartographer import tools
from cartographer.budget import source_files

INDEX_URI = "cartographer://index"
OUTLINE_URI = "cartographer://outline"

MAX_INDEXED = 500
MAX_OUTLINED = 200

mcp = MCPServer("cartographer")


def attempt(
    action: Callable[..., str], *arguments: object, refusal: type[Exception] = ToolError
) -> str:
    try:
        return action(*arguments)
    except tools.ToolError as error:
        message = str(error).replace("with read_file", "with read_repo_file")
        raise refusal(message) from error


def source_paths() -> list[str]:
    return sorted(
        path.relative_to(tools.SANDBOX).as_posix() for path in source_files(tools.SANDBOX)
    )


@mcp.tool()
def list_repo_files(pattern: str) -> str:
    """List files in the repository this server was started against, whose path matches
    a glob pattern such as '*.py' or 'src/**/*.py'. Paths come back relative to the
    repository root. Start here: it is the cheapest way to learn the shape of a
    repository you have not seen. For any Python file this returns, call
    outline_python_file next rather than reading it. Returns at most 200 paths, so
    narrow the pattern if you hit the cap.
    """
    return attempt(tools.list_files, pattern)


@mcp.tool()
def outline_python_file(path: str) -> str:
    """List every symbol a Python file defines - classes, functions, methods and module
    constants - one per line with its line range, and no source code at all. Costs a few
    dozen lines instead of the whole file and tells you which symbol is worth reading.
    Call this before read_python_symbol. Only works on Python; use read_repo_file for
    anything else.
    """
    return attempt(tools.outline, path)


@mcp.tool()
def read_python_symbol(path: str, name: str) -> str:
    """Read the source of one named symbol from a Python file, as numbered lines,
    including its decorators. Spell the name exactly as outline_python_file printed it: a
    method is 'ClassName.method'. This is the cheapest way to read code, because it
    returns one definition instead of one file. Refuses a symbol over 400 lines and tells
    you which line it starts on.
    """
    return attempt(tools.read_symbol, path, name)


@mcp.tool()
def read_repo_file(path: str, start: int, end: int) -> str:
    """Read a slice of any file in the repository, as numbered lines, from start to end
    inclusive and counting from 1. Use this only for files outline_python_file cannot
    handle - a README, a pyproject.toml, a data file - or when read_python_symbol has
    told you a definition is too long to return whole. Returns at most 400 lines.
    """
    return attempt(tools.read_file, path, start, end)


@mcp.resource(INDEX_URI)
def index() -> str:
    """The repository this server is serving: its root, how many source files are under
    it, and a repo:// URI for each one.
    """
    paths = source_paths()
    shown = paths[:MAX_INDEXED]
    omitted = len(paths) - len(shown)
    tail = "" if omitted == 0 else f"\n... and {omitted} more source files"
    listed = "\n".join(f"repo://{quote(path, safe='')}" for path in shown)
    return f"root {tools.SANDBOX}\nsource files {len(paths)}\n\n{listed}{tail}"


@mcp.resource(OUTLINE_URI)
def repository_outline() -> str:
    """Every symbol defined by every Python file under the repository root, file by file,
    with line ranges and no source code. The shape of the whole repository in one
    attachment.
    """
    sections: list[str] = []
    for path in source_paths():
        if pathlib.Path(path).suffix not in tools.PYTHON_SUFFIXES:
            continue
        if len(sections) >= MAX_OUTLINED:
            sections.append(f"... more Python files, over the {MAX_OUTLINED} file cap")
            break
        section = outline_section(path)
        if section:
            sections.append(section)
    return "\n\n".join(sections) or "no Python files under this root"


def outline_section(path: str) -> str:
    try:
        return tools.outline(path) if tools.parsed(path)[1] else ""
    except tools.ToolError as error:
        return f"error: {error}"


@mcp.resource("repo://{path}")
def repo_file(path: str) -> str:
    """One file from the repository, verbatim, with no line numbers. Fill this template
    from a repo:// URI listed by cartographer://index.
    """
    return attempt(file_text, path, refusal=ResourceNotFoundError)


def file_text(path: str) -> str:
    return tools.resolve(path).read_text(errors="replace")


@mcp.prompt()
def explain_symbol(path: str, name: str) -> str:
    """Explain one symbol in the repository, grounded in what the tools return."""
    return (
        f"Explain {name} in {path}.\n\n"
        f"Call outline_python_file on {path} first if you need the exact spelling of the "
        f"name, then read_python_symbol to get the definition. Say what it does, what "
        f"depends on it, and what would break if it were deleted. Cite the line numbers "
        f"the tool returned. Where the code does not tell you, say so rather than "
        f"guessing."
    )


def main() -> None:
    print(f"[cartographer] serving {tools.SANDBOX}", file=sys.stderr)
    mcp.run()


if __name__ == "__main__":
    main()
