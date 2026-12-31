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


class Scan(TypedDict):
    root: str
    max_turns: int
    transcript: Annotated[list[Message], operator.add]
    visited: Annotated[list[str], union]
    symbols: Annotated[list[Symbol], by_location]
    asked: Annotated[list[str], operator.add]
    digest: str
    questions: list[str]
    repo_map: RepoMap | None


def files_read(messages: list[Message]) -> list[str]:
    requested: dict[str, str] = {}
    paths: list[str] = []
    for message in messages:
        for call in message.get("tool_calls") or []:
            if call["function"]["name"] in READS:
                requested[call["id"]] = call["function"].get("arguments") or "{}"
        arguments = requested.get(message.get("tool_call_id", ""))
        if arguments is not None and not str(message["content"]).startswith("error:"):
            paths.append(json.loads(arguments)["path"])
    return union([], paths)


def open_questions(repo_map: RepoMap, visited: list[str]) -> list[str]:
    read = {pathlib.PurePosixPath(path) for path in visited}
    return [
        f"{found.file}:{found.line} {found.name} - {found.role}"
        for found in repo_map.key_symbols
        if pathlib.PurePosixPath(found.file) not in read
    ]


def start(root: pathlib.Path, max_turns: int) -> Scan:
    return {
        "root": str(root.resolve()),
        "max_turns": max_turns,
        "transcript": [],
        "visited": [],
        "symbols": [],
        "asked": [],
        "digest": "",
        "questions": [],
        "repo_map": None,
    }
