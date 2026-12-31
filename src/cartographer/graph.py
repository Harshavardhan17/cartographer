import pathlib
import sys
from typing import Any

from langgraph.graph import END, START, StateGraph
from typing_extensions import TypedDict

from cartographer import agent, mapper, tools
from cartographer.agent import Message
from cartographer.records import RepoMap


class Scan(TypedDict):
    root: str
    max_turns: int
    transcript: list[Message]
    digest: str
    repo_map: RepoMap | None


def explore_repo(state: Scan) -> dict[str, Any]:
    tools.set_sandbox(pathlib.Path(state["root"]))
    return {"transcript": agent.explore(mapper.TASK, max_turns=state["max_turns"])}


def digest_transcript(state: Scan) -> dict[str, Any]:
    return {"digest": mapper.evidence(state["transcript"])}


def synthesise_map(state: Scan) -> dict[str, Any]:
    return {"repo_map": mapper.synthesise(pathlib.Path(state["root"]).name, state["digest"])}


BUILDER = StateGraph(Scan)
BUILDER.add_node("explore", explore_repo)
BUILDER.add_node("digest", digest_transcript)
BUILDER.add_node("synthesise", synthesise_map)
BUILDER.add_edge(START, "explore")
BUILDER.add_edge("explore", "digest")
BUILDER.add_edge("digest", "synthesise")
BUILDER.add_edge("synthesise", END)

SCAN = BUILDER.compile()


def start(root: pathlib.Path, max_turns: int) -> Scan:
    return {
        "root": str(root.resolve()),
        "max_turns": max_turns,
        "transcript": [],
        "digest": "",
        "repo_map": None,
    }


def finished(state: dict[str, Any]) -> RepoMap:
    produced: RepoMap | None = state.get("repo_map")
    if produced is None:
        raise RuntimeError("the scan finished without producing a map")
    return produced


def map_repo(root: pathlib.Path, max_turns: int = 14) -> RepoMap:
    return finished(SCAN.invoke(start(root, max_turns)))


def main() -> None:
    root = mapper.opening("cartographer.graph")

    written: dict[str, Any] = {}
    for update in SCAN.stream(start(root, 14), stream_mode="updates"):
        for node, wrote in update.items():
            print(f"node       {node} wrote {sorted(wrote)}", file=sys.stderr)
            written.update(wrote)
    mapper.save(root, finished(written))


if __name__ == "__main__":
    main()
