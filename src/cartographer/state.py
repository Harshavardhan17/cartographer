import json
import operator
import pathlib
from typing import Annotated

from typing_extensions import TypedDict

from cartographer.agent import Message
from cartographer.records import RepoMap, Symbol

READS = ("read_file", "read_symbol")


def union(left: list[str], right: list[str]) -> list[str]:
    merged = list(left)
    for item in right:
        if item not in merged:
            merged.append(item)
    return merged


def by_location(left: list[Symbol], right: list[Symbol]) -> list[Symbol]:
    merged = {(found.file, found.name): found for found in left}
    for found in right:
        merged[(found.file, found.name)] = found
    return list(merged.values())


def same_or_nothing(left: dict[str, str], right: dict[str, str]) -> dict[str, str]:
    """A file that changed between two looks has no one content to remember."""
    changed = {path: "" for path in left.keys() & right.keys() if left[path] != right[path]}
    return left | right | changed


class Scan(TypedDict):
    root: str
    max_turns: int
    max_passes: int
    max_calls: int
    gated: bool
    commit: str
    by_folder: bool
    transcript: Annotated[list[Message], operator.add]
    visited: Annotated[list[str], union]
    prints: Annotated[dict[str, str], same_or_nothing]
    symbols: Annotated[list[Symbol], by_location]
    asked: Annotated[list[str], operator.add]
    notes: Annotated[list[str], operator.add]
    passes: Annotated[int, operator.add]
    calls: Annotated[int, operator.add]
    digest: str
    questions: list[str]
    repo_map: RepoMap | None


def lines_shown(result: str) -> str:
    """The range in the first line of the result. The request may leave it out."""
    header = result.partition("\n")[0]
    return "lines " + header.rpartition(" lines ")[2].partition(" of ")[0]


def parts_read(messages: list[Message]) -> dict[str, list[str]]:
    """Each file that was opened, with the symbols or lines that came back."""
    requested: dict[str, str] = {}
    parts: dict[str, list[str]] = {}
    for message in messages:
        for call in message.get("tool_calls") or []:
            if call["function"]["name"] in READS:
                requested[call["id"]] = call["function"].get("arguments") or "{}"
        arguments = requested.get(message.get("tool_call_id", ""))
        if arguments is not None and not str(message["content"]).startswith("error:"):
            asked = json.loads(arguments)
            part = asked.get("name") or lines_shown(str(message["content"]))
            path = pathlib.PurePosixPath(asked["path"]).as_posix()
            parts.setdefault(path, []).append(part)
    return parts


def files_read(messages: list[Message]) -> list[str]:
    return list(parts_read(messages))


def open_questions(repo_map: RepoMap, visited: list[str]) -> list[str]:
    read = {pathlib.PurePosixPath(path) for path in visited}
    return [
        f"{found.file}:{found.line} {found.name} - {found.role}"
        for found in repo_map.key_symbols
        if pathlib.PurePosixPath(found.file) not in read
    ]


class Part(Scan):
    """What one of several agents is given: the scan, and the files it may open."""

    files: list[str]
    count: int


def start(
    root: pathlib.Path,
    max_turns: int,
    max_passes: int = 2,
    max_calls: int = 24,
    gated: bool = False,
    commit: str = "",
    by_folder: bool = False,
) -> Scan:
    return {
        "root": str(root.resolve()),
        "max_turns": max_turns,
        "max_passes": max_passes,
        "max_calls": max_calls,
        "gated": gated,
        "commit": commit,
        "by_folder": by_folder,
        "transcript": [],
        "visited": [],
        "prints": {},
        "symbols": [],
        "asked": [],
        "notes": [],
        "passes": 0,
        "calls": 0,
        "digest": "",
        "questions": [],
        "repo_map": None,
    }
