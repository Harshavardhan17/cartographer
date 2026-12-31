import asyncio
import os
import pathlib
import shlex
import sys
import threading
from collections.abc import Callable
from urllib.parse import quote

import httpx
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ResourceNotFoundError, ToolError

from cartographer import checkpoints, graph, mrtr, revisions, tools, trust
from cartographer.budget import source_files
from cartographer.records import InvalidReport
from cartographer.state import Scan

INDEX_URI = "cartographer://index"
OUTLINE_URI = "cartographer://outline"

MAX_INDEXED = 500
MAX_OUTLINED = 200
MAX_TURNS = 20
SERVING = tools.SANDBOX
MAPPING = threading.Lock()
REFUSALS = (
    tools.ToolError,
    mrtr.StateError,
    revisions.RevisionError,
    trust.TrustError,
    InvalidReport,
    graph.ScanError,
    checkpoints.CheckpointError,
    httpx.HTTPError,
)

mcp = MCPServer("cartographer")


def attempt[Result](
    action: Callable[..., Result], *arguments: object, refusal: type[Exception] = ToolError
) -> Result:
    try:
        return action(*arguments)
    except REFUSALS as error:
        message = str(error).replace("with read_file", "with read_repo_file")
        raise refusal(message) from error


def source_paths() -> list[str]:
    found = (path.relative_to(tools.SANDBOX).as_posix() for path in source_files(tools.SANDBOX))
    return sorted(path for path in found if tools.openable(path))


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


def rendered_map(root: pathlib.Path, max_turns: int, commit: str) -> str:
    with MAPPING:
        previous = tools.SANDBOX
        try:
            waiting = graph.waiting_map(root)
            return for_a_person(waiting or graph.scan(root, max_turns, commit, carry_on=True))
        finally:
            tools.set_sandbox(previous)


def for_a_person(waiting: Scan) -> str:
    folder = shlex.quote(str(checkpoints.DATABASE.parent.parent.absolute()))
    return (
        f"This map is waiting for a person. Nobody has approved it, and it has not been "
        f"written to a file. Show it to them. This server cannot approve it; they answer in "
        f"a terminal:\n\n"
        f"    cd {folder} && cartographer --show {shlex.quote(waiting['root'])}\n\n"
        f"{graph.shown(waiting)}"
    )


def mapped(target: pathlib.Path, budget: int, request: str, commit: str, request_state: str) -> str:
    if not (target / ".git").exists():
        raise revisions.RevisionError(
            f"{target} is not a git checkout. cartographer pins every map to a commit, "
            f"so it maps git repositories only."
        )
    waiting = graph.waiting_map(target)
    if waiting:
        return for_a_person(waiting)
    head = revisions.commit_for(target, "HEAD")
    if not commit:
        return mrtr.input_required(
            f"which revision of {target.name} should be mapped",
            revisions.candidates(target, head),
            mrtr.seal({"head": head}, request=request),
        )
    if mrtr.unseal(request_state, request=request)["head"] != head:
        raise mrtr.StateError(
            f"HEAD is now {head[:12]}, which is not what those revisions were listed "
            f"from; call again with an empty request_state"
        )
    sha = revisions.commit_for(target, commit)
    if sha != head:
        raise revisions.RevisionError(
            f"{commit} is {sha[:12]}, but the files on disk are HEAD {head[:12]}; "
            f"check that revision out first, or answer HEAD"
        )
    return rendered_map(target, budget, revisions.label(target))


@mcp.tool()
async def map_repo(root: str, max_turns: int, commit: str, request_state: str) -> str:
    """Explore a repository from scratch and draft a full onboarding map: entry points,
    the symbols that carry the weight, how data moves, where a first change would go, and
    the evidence behind each claim. The draft waits for a person, who approves or rejects
    it in a terminal; no tool here can do that. While one is waiting, this returns it again
    at no cost. Takes an absolute path to a git checkout on this
    machine and a turn budget between 1 and 20 - higher values are clamped. Pass commit
    and request_state as empty strings on the first call: the server replies with the
    revisions it can map and a request_state string, and you call it again with the
    person's answer in commit and that string copied verbatim into request_state. commit
    takes one ref or sha, not the whole line the server printed. This is the expensive
    tool: it makes many model calls and takes a minute or more. For a question about one
    file or one symbol, use outline_python_file and read_python_symbol instead.
    """
    if not os.environ.get("OPENROUTER_API_KEY"):
        raise ToolError(
            "OPENROUTER_API_KEY is not set in this server's environment. A server launched "
            "by an editor may not inherit your shell's exports."
        )
    target = attempt(trust.permitted_root, pathlib.Path(root), SERVING)
    if not target.is_dir():
        raise ToolError(f"{root} is not a directory")
    budget = min(max(max_turns, 1), MAX_TURNS)
    request = mrtr.request_digest("map_repo", {"root": str(target), "max_turns": budget})
    return await asyncio.to_thread(attempt, mapped, target, budget, request, commit, request_state)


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


@mcp.prompt()
def onboarding_questions(question: str) -> str:
    """Answer a newcomer's question about this repository, grounded in the code."""
    return (
        f"Question about this repository: {question}\n\n"
        f"Attach {OUTLINE_URI} first. It is every symbol in the repository with its line "
        f"range, and it will usually tell you which file to open. Then use "
        f"outline_python_file and read_python_symbol to read only the definitions you "
        f"need, and read_repo_file for anything that is not Python.\n\n"
        f"Answer with file paths and the line numbers the tools returned. Where the "
        f"repository does not answer the question, say so; do not fill the gap. Do not "
        f"call map_repo unless the question is asking for a whole overview - it is slow "
        f"and it spends model tokens."
    )


def main() -> None:
    print(f"[cartographer] serving {tools.SANDBOX}", file=sys.stderr)
    mcp.run()


if __name__ == "__main__":
    main()
