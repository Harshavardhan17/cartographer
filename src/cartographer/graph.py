import argparse
import pathlib
import shlex
import sys
from collections.abc import Callable, Mapping
from dataclasses import asdict
from typing import Any, Literal

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from cartographer import agent, checkpoints, mapper, tools
from cartographer.budget import METER
from cartographer.records import RepoMap
from cartographer.state import Scan, files_read, open_questions, start, union


def explore_repo(state: Scan) -> dict[str, Any]:
    tools.set_sandbox(pathlib.Path(state["root"]))
    messages = agent.explore(mapper.TASK, max_turns=state["max_turns"])
    return {"transcript": messages, "visited": files_read(messages)}


def digest_transcript(state: Scan) -> dict[str, Any]:
    digest = mapper.evidence(state["transcript"])
    if state["notes"]:
        notes = "\n".join(f"- {note}" for note in state["notes"])
        digest = f"{digest}\n{mapper.NOTES.format(notes=notes)}"
    return {"digest": digest}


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
    if state["questions"]:
        task = mapper.FOLLOW_UP.format(questions="\n".join(f"- {q}" for q in state["questions"]))
    else:
        task = mapper.REVIEW.format(note=state["notes"][-1])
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


def approve_map(state: Scan) -> Command[Literal["publish", "expand", "__end__"]]:
    if not state["gated"]:
        return Command(goto="__end__")
    answer = interrupt(
        {
            "question": "Write this map to maps/?",
            "map": asdict(finished(state)),
            "unread": state["questions"],
        }
    )
    if answer["approved"] is True:
        return Command(goto="publish")
    return Command(
        update={
            "notes": [answer["note"]],
            "questions": [],
            "max_passes": state["passes"] + 1,
        },
        goto="expand",
    )


def publish_map(state: Scan) -> dict[str, Any]:
    mapper.save(pathlib.Path(state["root"]), finished(state))
    return {}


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
BUILDER.add_node("approve", approve_map)
BUILDER.add_node("publish", publish_map)
BUILDER.add_edge(START, "explore")
BUILDER.add_edge("explore", "digest")
BUILDER.add_edge("digest", "synthesise")
BUILDER.add_conditional_edges(
    "synthesise",
    route_after_synthesis,
    {"expand": "expand", "done": "approve", "exhausted": "approve"},
)
BUILDER.add_edge("expand", "digest")
BUILDER.add_edge("publish", END)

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


def drive(compiled: Any, entry: Scan | Command[Any] | None, config: RunnableConfig) -> None:
    item: Any
    for mode, item in compiled.stream(
        entry, config, stream_mode=["updates", "values"], durability="sync"
    ):
        if mode == "values":
            print(f"state      {summary(item)}", file=sys.stderr)
            continue
        for node, wrote in item.items():
            if node != "__interrupt__":
                print(f"node       {node} wrote {sorted(wrote or {})}", file=sys.stderr)


def ask(root: pathlib.Path, state: Scan) -> None:
    where = shlex.quote(str(root))
    command = "python -m cartographer.graph"
    print(
        f"stopped    {route_after_synthesis(state)}, {len(state['questions'])} still open\n"
        f"waiting    for your answer. Nothing has been written to maps/.\n"
        f"read it    {command} --show {where}\n"
        f"approve    {command} --approve {where}\n"
        f"reject     {command} --reject 'what is wrong with it' {where}",
        file=sys.stderr,
    )


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m cartographer.graph")
    parser.add_argument("root", type=mapper.folder, metavar="REPO_ROOT")
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--resume", action="store_true", help="continue a scan that died")
    choice.add_argument("--show", action="store_true", help="print the map that is waiting")
    choice.add_argument("--approve", action="store_true", help="write that map to maps/")
    choice.add_argument("--reject", metavar="NOTE", help="send it back once, with your reason")
    return parser.parse_args()


def main() -> None:
    chosen = arguments()
    root: pathlib.Path = chosen.root
    if chosen.reject is not None and not chosen.reject.strip():
        sys.exit("a rejection needs a reason")
    first = start(root, 14, gated=True)
    thread = checkpoints.thread_name(root)
    config = checkpoints.run_config(thread, backstop(first["max_passes"]))
    with checkpoints.durable_saver(checkpoints.DATABASE) as saver:
        compiled = BUILDER.compile(checkpointer=saver)
        saved: Any = compiled.get_state(config)
        answering = chosen.show or chosen.approve or chosen.reject is not None
        entry: Scan | Command[Any] | None = None
        if answering and not saved.interrupts:
            sys.exit(f"no map of {root} is waiting for an answer")
        if chosen.show:
            print(mapper.render(finished(saved.values)))
            return
        if chosen.approve:
            entry = Command(resume={"approved": True})
        elif chosen.reject is not None:
            entry = Command(resume={"approved": False, "note": chosen.reject.strip()})
        elif saved.interrupts:
            ask(root, saved.values)
            sys.exit("this scan is waiting for an answer")
        elif chosen.resume and not saved.values:
            sys.exit(f"there is no saved scan of {root}")
        elif saved.next and not chosen.resume:
            sys.exit(
                f"an unfinished scan of {root} is saved. Continue it with --resume, "
                f"or delete {checkpoints.DATABASE.parent}/ to start again"
            )
        elif chosen.resume:
            print(f"resuming   at {', '.join(saved.next) or 'the end'}", file=sys.stderr)
        else:
            saver.delete_thread(thread)
            mapper.header(root)
            entry = first
        drive(compiled, entry, config)
        waiting: Any = compiled.get_state(config)
        if waiting.interrupts:
            ask(root, waiting.values)
        else:
            saver.delete_thread(thread)


if __name__ == "__main__":
    main()
