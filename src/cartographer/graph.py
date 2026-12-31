import pathlib
import sys
from collections.abc import Callable, Mapping
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from cartographer import agent, checkpoints, mapper, tools
from cartographer.budget import METER
from cartographer.records import RepoMap
from cartographer.state import Scan, files_read, open_questions, start, union


def explore_repo(state: Scan) -> dict[str, Any]:
    tools.set_sandbox(pathlib.Path(state["root"]))
    messages = agent.explore(mapper.TASK, max_turns=state["max_turns"])
    return {"transcript": messages, "visited": files_read(messages)}


def digest_transcript(state: Scan) -> dict[str, Any]:
    return {"digest": mapper.evidence(state["transcript"])}


def synthesise_map(state: Scan) -> dict[str, Any]:
    produced = mapper.synthesise(pathlib.Path(state["root"]).name, state["digest"])
    questions = open_questions(produced, state["visited"])
    return {
        "repo_map": produced,
        "symbols": produced.key_symbols,
        "questions": questions,
        "asked": questions,
    }


def expand_context(state: Scan) -> dict[str, Any]:
    tools.set_sandbox(pathlib.Path(state["root"]))
    task = mapper.FOLLOW_UP.format(questions="\n".join(f"- {q}" for q in state["questions"]))
    messages = agent.explore(task, max_turns=state["max_turns"])
    read = files_read(messages)
    return {
        "transcript": messages,
        "visited": read,
        "questions": open_questions(finished(state), union(state["visited"], read)),
        "passes": 1,
    }


def route_after_synthesis(state: Scan) -> str:
    if not state["questions"]:
        return "done"
    if state["passes"] >= state["max_passes"]:
        return "exhausted"
    if state["calls"] >= state["max_calls"]:
        return "exhausted"
    return "expand"


def metered(node: Callable[[Scan], dict[str, Any]]) -> Any:
    def counted(state: Scan) -> dict[str, Any]:
        before = METER.calls
        update = node(state)
        return {**update, "calls": METER.calls - before}

    return counted


def summary(state: Scan) -> str:
    return (
        f"pass {state['passes']}  calls {state['calls']:3}  "
        f"messages {len(state['transcript']):3}  visited {len(state['visited']):3}  "
        f"symbols {len(state['symbols']):3}  open {len(state['questions']):2}  "
        f"asked {len(state['asked']):2}"
    )


BUILDER = StateGraph(Scan)
BUILDER.add_node("explore", metered(explore_repo))
BUILDER.add_node("digest", digest_transcript)
BUILDER.add_node("synthesise", metered(synthesise_map))
BUILDER.add_node("expand", metered(expand_context))
BUILDER.add_edge(START, "explore")
BUILDER.add_edge("explore", "digest")
BUILDER.add_edge("digest", "synthesise")
BUILDER.add_conditional_edges(
    "synthesise",
    route_after_synthesis,
    {"expand": "expand", "done": END, "exhausted": END},
)
BUILDER.add_edge("expand", "digest")

SCAN = BUILDER.compile()


def finished(state: Mapping[str, object]) -> RepoMap:
    produced = state.get("repo_map")
    if not isinstance(produced, RepoMap):
        raise RuntimeError("the scan finished without producing a map")
    return produced


def backstop(max_passes: int) -> int:
    return 8 + 4 * max_passes


def map_repo(root: pathlib.Path, max_turns: int = 14) -> RepoMap:
    first = start(root, max_turns)
    return finished(SCAN.invoke(first, {"recursion_limit": backstop(first["max_passes"])}))


def drive(compiled: Any, entry: Scan | None, config: RunnableConfig) -> Scan:
    final: Scan = compiled.get_state(config).values
    item: Any
    for mode, item in compiled.stream(
        entry, config, stream_mode=["updates", "values"], durability="sync"
    ):
        if mode == "updates":
            for node, wrote in item.items():
                print(f"node       {node} wrote {sorted(wrote)}", file=sys.stderr)
        else:
            final = item
            print(f"state      {summary(final)}", file=sys.stderr)
    return final


def main() -> None:
    resume = "--resume" in sys.argv[1:]
    if resume:
        sys.argv.remove("--resume")
    root = mapper.opening("cartographer.graph [--resume]")

    first = start(root, 14)
    thread = checkpoints.thread_name(root)
    config = checkpoints.run_config(thread, backstop(first["max_passes"]))
    with checkpoints.durable_saver(checkpoints.DATABASE) as saver:
        compiled = BUILDER.compile(checkpointer=saver)
        saved = compiled.get_state(config)
        if resume and not saved.values:
            sys.exit(f"there is no saved scan of {root}")
        if saved.values and not resume:
            sys.exit(
                f"an unfinished scan of {root} is saved. Continue it with --resume, "
                f"or delete {checkpoints.DATABASE.parent}/ to start again"
            )
        if resume:
            print(f"resuming   at {', '.join(saved.next) or 'the end'}", file=sys.stderr)
        final = drive(compiled, None if resume else first, config)
        print(
            f"stopped    {route_after_synthesis(final)}, {len(final['questions'])} still open",
            file=sys.stderr,
        )
        mapper.save(root, finished(final))
        saver.delete_thread(thread)


if __name__ == "__main__":
    main()
