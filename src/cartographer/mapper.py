import itertools
import json
import pathlib
import sys
from dataclasses import asdict

from cartographer import boundary, guards, tools, trust
from cartographer.agent import EXPLORE_MODEL, MODEL, Message, post
from cartographer.budget import METER, measure
from cartographer.config import SAMPLING
from cartographer.records import (
    MAP_INSTRUCTION,
    MAP_RESPONSE_FORMAT,
    REPAIR,
    InvalidReport,
    RepoMap,
    parse_map,
)

MAPS = pathlib.Path("maps")

TASK = """Map this repository for someone who has never seen it and has to make a
change in it this week.

Find the entry points, the handful of files that carry the weight, how data moves
from an entry point to the work, and where a first change would most likely go.
Read enough to be specific about paths and line numbers.
"""

PART = """You are one of {count} agents that share this repository. You can open only the files
below. The others are being read by agents you cannot talk to.

Describe what your files do, with paths and line numbers. Where something your files
use is defined in a file you cannot open, name it and say that you did not see it.

{paths}
"""

FOLLOW_UP = """A map of this repository names the symbols below, but nobody opened the files
they are in. Check them.

Read each symbol where the map says it is. Say whether its name, its line and its
description match the code, and quote the line that shows it. If it is not there, say so.

Check only these. Do not map the rest of the repository again.

{questions}
"""

REVIEW = """A person read a map of this repository and sent it back. They wrote:

{note}

Read what you need in the repository to put that right. Say what you found, with paths
and line numbers. If the code does not support what they wrote, say so.

Do not map the rest of the repository again.
"""

NOTES = """--- what a person said about an earlier version of this map ---
{notes}
Put this right in the map, as far as the notes above support it."""


def evidence(messages: list[Message]) -> str:
    label = trust.marker()
    lines: list[str] = [trust.PREAMBLE.format(marker=label), ""]
    pending: dict[str, str] = {}
    for message in messages:
        if message["role"] == "assistant":
            for call in message.get("tool_calls") or []:
                name = call["function"]["name"]
                arguments = call["function"].get("arguments") or "{}"
                pending[call["id"]] = f"{name}({arguments})"
        elif message["role"] == "tool":
            lines.append(f"--- {pending.get(message['tool_call_id'], 'tool result')} ---")
            lines.append(trust.fence(label, str(message["content"])))
    summary = str(messages[-1].get("content") or "") if messages else ""
    if summary:
        lines.append("--- what the explorer concluded ---")
        lines.append(summary)
    return "\n".join(lines)


def evidence_of_each(messages: list[Message]) -> str:
    """The same for several explorations in a row, with what each one concluded."""
    starts = [number for number, message in enumerate(messages) if message["role"] == "system"]
    ends = [*starts[1:], len(messages)]
    return "\n\n".join(evidence(messages[start:end]) for start, end in zip(starts, ends))


def synthesise(repository: str, digest: str, attempts: int = 3) -> RepoMap:
    messages: list[Message] = [
        {"role": "system", "content": MAP_INSTRUCTION},
        {
            "role": "user",
            "content": f"Repository: {repository}\n\nEverything that was read:\n\n{digest}",
        },
    ]
    repairs = guards.Repairs()
    for attempt in range(1, attempts + 1):
        body = guards.whole(post(messages, response_format=MAP_RESPONSE_FORMAT))
        reply = str(body["choices"][0]["message"]["content"])
        messages.append({"role": "assistant", "content": reply})
        try:
            return parse_map(reply)
        except InvalidReport as error:
            print(f"[repair {attempt}/{attempts}] {error}", file=sys.stderr)
            if attempt == attempts:
                raise
            repairs.failed(error)
            messages.append({"role": "user", "content": REPAIR.format(error=error)})
    raise InvalidReport(f"attempts must be at least 1, got {attempts}")


def render(repo_map: RepoMap) -> str:
    lines = [f"# {repo_map.repository}", "", "## Entry points", ""]
    lines += [f"- `{entry}`" for entry in repo_map.entry_points] or ["- none identified"]
    lines += ["", "## The files that carry the weight", ""]
    lines += [
        f"- `{found.file}:{found.line}` **{found.name}** ({found.kind}) - {found.role}"
        for found in repo_map.key_symbols
    ] or ["- none identified"]
    lines += ["", "## How data moves", ""]
    lines += [f"{index}. {step}" for index, step in enumerate(repo_map.data_flow, start=1)] or [
        "1. not established"
    ]
    lines += ["", "## Where a first change goes", "", repo_map.first_change]
    lines += ["", "## Claims, and what they rest on", ""]
    for finding in repo_map.findings:
        flag = "" if finding.confidence == "high" else " *(low confidence)*"
        lines.append(f"- {finding.claim}{flag}")
        lines.append(f"  - evidence: {finding.evidence}")
    return "\n".join(lines) + "\n"


def folder(argument: str) -> pathlib.Path:
    root = pathlib.Path(argument).resolve()
    if not root.is_dir():
        sys.exit(f"{root} is not a directory")
    return root


def header(root: pathlib.Path) -> None:
    files, characters = measure(root)
    print(f"repository {root}", file=sys.stderr)
    print(f"size       {files} source files, {characters} characters", file=sys.stderr)
    print(f"config     {SAMPLING}", file=sys.stderr)
    print(f"models     explore {EXPLORE_MODEL}, map {MODEL}", file=sys.stderr)
    print(f"toolset    {', '.join(tools.advertised())}", file=sys.stderr)


def unused_name(name: str) -> str:
    numbered = (f"{name}-{number}" for number in itertools.count(2))
    for candidate in itertools.chain([name], numbered):
        places = [MAPS / f"{candidate}{suffix}" for suffix in (".md", ".json")]
        if not any(place.exists(follow_symlinks=False) for place in places):
            return candidate
    raise AssertionError("itertools.count never ends")


def save(root: pathlib.Path, repo_map: RepoMap) -> None:
    markdown = render(repo_map)

    MAPS.mkdir(exist_ok=True)
    name = unused_name(root.name)
    boundary.write_new(MAPS / f"{name}.md", markdown)
    boundary.write_new(MAPS / f"{name}.json", json.dumps(asdict(repo_map), indent=2))

    print(markdown)
    print(f"wrote maps/{name}.md", file=sys.stderr)
    print(f"[meter] {METER}", file=sys.stderr)
