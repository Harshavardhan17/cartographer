import pathlib
import sys
from typing import Any

from langgraph.graph import END, START, StateGraph

from cartographer import agent, mapper, tools
from cartographer.records import RepoMap
from cartographer.state import Scan, files_read, open_questions, start


def explore_repo(state: Scan) -> dict[str, Any]:
    tools.set_sandbox(pathlib.Path(state["root"]))
    messages = agent.explore(mapper.TASK, max_turns=state["max_turns"])
    return {"transcript": messages, "visited": files_read(messages)}


def digest_transcript(state: Scan) -> dict[str, Any]:
    return {"digest": mapper.evidence(state["transcript"])}


def synthesise_map(state: Scan) -> dict[str, Any]:
    produced = mapper.synthesise(pathlib.Path(state["root"]).name, state["digest"])
    questions = open_questions(produced)
    return {
        "repo_map": produced,
        "symbols": produced.key_symbols,
        "questions": questions,
        "asked": questions,
    }


def summary(state: dict[str, Any]) -> str:
    return (
        f"messages {len(state['transcript']):3}  visited {len(state['visited']):3}  "
        f"symbols {len(state['symbols']):3}  open {len(state['questions']):2}  "
        f"asked {len(state['asked']):2}"
    )


BUILDER = StateGraph(Scan)
BUILDER.add_node("explore", explore_repo)
BUILDER.add_node("digest", digest_transcript)
BUILDER.add_node("synthesise", synthesise_map)
BUILDER.add_edge(START, "explore")
BUILDER.add_edge("explore", "digest")
BUILDER.add_edge("digest", "synthesise")
BUILDER.add_edge("synthesise", END)

SCAN = BUILDER.compile()


def finished(state: dict[str, Any]) -> RepoMap:
    produced: RepoMap | None = state.get("repo_map")
    if produced is None:
        raise RuntimeError("the scan finished without producing a map")
    return produced


def map_repo(root: pathlib.Path, max_turns: int = 14) -> RepoMap:
    return finished(SCAN.invoke(start(root, max_turns)))


def main() -> None:
    root = mapper.opening("cartographer.graph")

    final: dict[str, Any] = {}
    item: Any
    for mode, item in SCAN.stream(start(root, 14), stream_mode=["updates", "values"]):
        if mode == "updates":
            for node, wrote in item.items():
                print(f"node       {node} wrote {sorted(wrote)}", file=sys.stderr)
        else:
            final = item
            print(f"state      {summary(final)}", file=sys.stderr)
    mapper.save(root, finished(final))


if __name__ == "__main__":
    main()
