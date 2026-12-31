import argparse
import contextlib
import json
import pathlib
import shlex
import sys
import time
from collections.abc import Callable, Iterator, Mapping
from dataclasses import asdict
from typing import Any, Literal

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, Send, interrupt

from cartographer import (
    agent,
    boundary,
    checkpoints,
    guards,
    imports,
    mapper,
    memory,
    revisions,
    spending,
    tools,
    tracing,
)
from cartographer.budget import METER
from cartographer.records import InvalidReport, RepoMap
from cartographer.state import Part, Scan, open_questions, parts_read, start, union


def share(state: Scan) -> str | list[Send]:
    """One agent for the whole repository, or one for each top folder."""
    if not state["by_folder"]:
        return "explore"
    tools.set_sandbox(pathlib.Path(state["root"]))
    parts = imports.by_folder(tools.source_paths())
    turns = max((state["max_turns"] + 1) // len(parts) - 1, 1)
    return [
        Send("explore_part", {**state, "max_turns": turns, "files": part, "count": len(parts)})
        for part in parts
    ]


def explore_part(state: Part) -> dict[str, Any]:
    tools.set_sandbox(pathlib.Path(state["root"]))
    task = mapper.PART.format(count=state["count"], paths="\n".join(state["files"]))
    with tools.only(state["files"]):
        return look(state, f"{mapper.TASK}\n{task}")


def explore_repo(state: Scan) -> dict[str, Any]:
    tools.set_sandbox(pathlib.Path(state["root"]))
    remembered = memory.recall(pathlib.Path(state["root"])) if state["gated"] else ""
    task = f"{mapper.TASK}\n{remembered}" if remembered else mapper.TASK
    return look(state, task)


def look(state: Scan, task: str) -> dict[str, Any]:
    began = time.time()
    messages = agent.explore(task, max_turns=state["max_turns"])
    parts = parts_read(messages)
    prints = memory.fingerprints(list(parts), since=began)
    if state["gated"]:
        memory.visit(state["root"], parts, prints)
    return {
        "transcript": messages,
        "visited": list(parts),
        "prints": prints,
        "calls": sum(message["role"] == "assistant" for message in messages),
    }


def digest_transcript(state: Scan) -> dict[str, Any]:
    together = mapper.evidence_of_each if state.get("by_folder") else mapper.evidence
    digest = together(state["transcript"])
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
    seen = look(state, task)
    return {
        **seen,
        "questions": open_questions(finished(state), union(state["visited"], seen["visited"])),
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
    memory.conclude(state, finished(state))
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
BUILDER.add_node("explore", tracing.step("explore", explore_repo))
BUILDER.add_node("explore_part", tracing.step("explore_part", explore_part))
BUILDER.add_node("digest", tracing.step("digest", digest_transcript))
BUILDER.add_node("synthesise", tracing.step("synthesise", metered(synthesise_map)))
BUILDER.add_node("expand", tracing.step("expand", expand_context))
BUILDER.add_node("approve", tracing.step("approve", approve_map))
BUILDER.add_node("publish", tracing.step("publish", publish_map))
BUILDER.add_conditional_edges(START, share, ["explore", "explore_part"])
BUILDER.add_edge("explore", "digest")
BUILDER.add_edge("explore_part", "digest")
BUILDER.add_edge("digest", "synthesise")
BUILDER.add_conditional_edges(
    "synthesise",
    tracing.decision(route_after_synthesis),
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


class ScanError(Exception):
    pass


REFUSALS = (
    ScanError,
    checkpoints.CheckpointError,
    revisions.RevisionError,
    spending.SpendingError,
    guards.GuardError,
    boundary.BoundaryError,
    InvalidReport,
)


@contextlib.contextmanager
def saved_scan(
    root: pathlib.Path, at_once: int = 1
) -> Iterator[tuple[Any, SqliteSaver, RunnableConfig]]:
    thread = checkpoints.thread_name(root)
    config = checkpoints.run_config(thread, backstop(start(root, 1)["max_passes"]), at_once)
    with checkpoints.durable_saver(checkpoints.DATABASE) as saver:
        yield BUILDER.compile(checkpointer=saver), saver, config


def shown(state: Scan) -> str:
    body = mapper.render(finished(state)).rstrip()
    return f"{body}\n\nMapped from {state['root']} at {state['commit']}\n"


def waiting_map(root: pathlib.Path) -> Scan | None:
    if not checkpoints.DATABASE.exists():
        return None
    with saved_scan(root) as (compiled, _, config):
        saved: Any = compiled.get_state(config)
        return saved.values if saved.interrupts else None


def scan(
    root: pathlib.Path,
    max_turns: int,
    commit: str,
    carry_on: bool = False,
    by_folder: bool = False,
    max_passes: int = 2,
    at_once: int = 1,
    write_inside: bool = False,
) -> Scan:
    """Run until the question. Never answers it."""
    if not write_inside:
        checkpoints.keep_state_out(root)
    with saved_scan(root, at_once) as (compiled, saver, config):
        saved: Any = compiled.get_state(config)
        if saved.interrupts:
            raise ScanError(f"a map of {root} is already waiting for an answer")
        entry: Scan | None = None
        if not saved.next:
            saver.delete_thread(checkpoints.thread_name(root))
            entry = start(
                root,
                max_turns,
                gated=True,
                commit=commit,
                by_folder=by_folder,
                max_passes=max_passes,
            )
        elif not carry_on or saved.values["commit"] != commit:
            raise ScanError(
                f"an unfinished scan of {root} is saved. Continue it in a terminal with "
                f"--resume, or delete {checkpoints.DATABASE.parent.absolute()} to start again"
            )
        drive(compiled, entry, config)
        final: Scan = compiled.get_state(config).values
        return final


def ask(root: pathlib.Path, state: Scan) -> None:
    where = shlex.quote(str(root))
    command = "cartographer"
    print(
        f"stopped    {route_after_synthesis(state)}, {len(state['questions'])} still open\n"
        f"waiting    for your answer. Nothing has been written to maps/.\n"
        f"read it    {command} --show {where}\n"
        f"approve    {command} --approve {where}\n"
        f"reject     {command} --reject 'what is wrong with it' {where}",
        file=sys.stderr,
    )


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="cartographer")
    parser.add_argument("root", type=mapper.folder, metavar="REPO_ROOT")
    parser.add_argument("--by-folder", action="store_true", help="one agent for each top folder")
    parser.add_argument("--at-once", type=int, default=1, help="how many of them run together")
    parser.add_argument("--turns", type=int, default=14, help="exploring turns, for all together")
    parser.add_argument("--passes", type=int, default=2, choices=(0, 1, 2), help="second looks")
    parser.add_argument("--trace", action="store_true", help="record steps, time and tokens")
    parser.add_argument(
        boundary.ASK, action="store_true", help="allow maps/ and .cartographer/ in REPO_ROOT"
    )
    parser.add_argument("--json", action="store_true", help="with --show: as JSON, to score it")
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--resume", action="store_true", help="continue a scan that died")
    choice.add_argument("--show", action="store_true", help="print the map that is waiting")
    choice.add_argument("--approve", action="store_true", help="write that map to maps/")
    choice.add_argument("--memory", action="store_true", help="print what the next scan is told")
    choice.add_argument("--forget", action="store_true", help="delete that memory")
    choice.add_argument("--reject", metavar="NOTE", help="send it back once, with your reason")
    return parser.parse_args()


def main() -> None:
    chosen = arguments()
    traced = tracing.recording(chosen.root) if chosen.trace else contextlib.nullcontext()
    try:
        if chosen.trace and not chosen.write_inside:
            checkpoints.keep_state_out(chosen.root)
        with traced:
            run(chosen.root, chosen)
    except REFUSALS as error:
        sys.exit(str(error))


def keep_maps_out(root: pathlib.Path) -> None:
    boundary.keep_out(
        root,
        [mapper.MAPS],
        f"Start from another folder, or add {boundary.ASK} if you want the map there.",
    )


def run(root: pathlib.Path, chosen: argparse.Namespace) -> None:
    if chosen.show or chosen.approve or chosen.reject is not None:
        answer(root, chosen)
    elif chosen.resume:
        carry_on(root)
    elif chosen.memory:
        print(memory.recall(root) or f"nothing is remembered about {root}")
    elif chosen.forget:
        print(f"deleted {memory.forget(root)} notes about {root}")
    elif waiting := waiting_map(root):
        ask(root, waiting)
        raise ScanError("this scan is waiting for an answer")
    else:
        if not chosen.write_inside:
            keep_maps_out(root)
        mapper.header(root)
        final = scan(
            root,
            chosen.turns,
            revisions.label(root),
            by_folder=chosen.by_folder,
            max_passes=chosen.passes,
            at_once=chosen.at_once,
            write_inside=chosen.write_inside,
        )
        ask(root, final)


def answer(root: pathlib.Path, chosen: argparse.Namespace) -> None:
    waiting = waiting_map(root)
    if waiting is None:
        raise ScanError(f"no map of {root} is waiting for an answer")
    if chosen.show:
        if chosen.json:
            print(json.dumps(asdict(finished(waiting)), indent=2))
            return
        print(shown(waiting))
        ask(root, waiting)
    elif chosen.approve:
        if not chosen.write_inside:
            keep_maps_out(root)
        carry_on(root, {"approved": True})
    elif chosen.reject.strip():
        carry_on(root, {"approved": False, "note": chosen.reject.strip()})
    else:
        raise ScanError("a rejection needs a reason")


def carry_on(root: pathlib.Path, reply: dict[str, Any] | None = None) -> None:
    if not checkpoints.DATABASE.exists():
        raise ScanError(f"there is no saved scan of {root}")
    with saved_scan(root) as (compiled, saver, config):
        saved: Any = compiled.get_state(config)
        if not saved.values:
            raise ScanError(f"there is no saved scan of {root}")
        if saved.interrupts and reply is None:
            ask(root, saved.values)
            raise ScanError("this scan is waiting for an answer")
        print(f"resuming   at {', '.join(saved.next) or 'the end'}", file=sys.stderr)
        drive(compiled, Command(resume=reply) if reply else None, config)
        after: Any = compiled.get_state(config)
        if after.interrupts:
            ask(root, after.values)
        else:
            saver.delete_thread(checkpoints.thread_name(root))


if __name__ == "__main__":
    main()
