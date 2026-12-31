import contextlib
import functools
import itertools
import json
import pathlib
import sys
import time
from collections.abc import Callable, Iterator, Mapping
from typing import Any

from opentelemetry import trace
from opentelemetry.trace import Span, Status, StatusCode

from cartographer import checkpoints, tools

TRACES = checkpoints.DATABASE.with_name("traces")
TRACER: trace.Tracer = trace.get_tracer("cartographer")
LONGEST = 200

OPERATION = "gen_ai.operation.name"
INPUT = "gen_ai.usage.input_tokens"
OUTPUT = "gen_ai.usage.output_tokens"
PASS = "cartographer.pass"
PATH = "cartographer.path"
SIZE = "cartographer.result_characters"
ALLOWED = {
    OPERATION: str,
    "gen_ai.provider.name": str,
    "gen_ai.request.model": str,
    "gen_ai.response.model": str,
    "gen_ai.tool.name": str,
    INPUT: int,
    OUTPUT: int,
    "error.type": str,
    PASS: int,
    PATH: str,
    SIZE: int,
    "cartographer.messages": int,
    "cartographer.refused": bool,
    "cartographer.taken": str,
    "cartographer.open_questions": int,
    "cartographer.requests_so_far": int,
}


def clean(attributes: Mapping[str, object]) -> dict[str, Any]:
    """Only known keys, only the expected type, only short lines. Everything else is dropped."""
    return {
        key: value
        for key, value in attributes.items()
        if type(value) is ALLOWED.get(key)
        and not (isinstance(value, str) and (len(value) > LONGEST or not value.isprintable()))
    }


@contextlib.contextmanager
def span(name: str, **attributes: object) -> Iterator[Span]:
    """An error leaves its type and nothing else: its message may quote a file or a whole map."""
    with TRACER.start_as_current_span(
        name, record_exception=False, set_status_on_exception=False
    ) as current:
        note(current, attributes)
        try:
            yield current
        except BaseException as error:
            note(current, {"error.type": type(error).__name__})
            current.set_status(Status(StatusCode.ERROR))
            raise


def note(current: Span, attributes: Mapping[str, object]) -> None:
    current.set_attributes(clean(attributes))


def step(name: str, node: Callable[..., Any]) -> Any:
    @functools.wraps(node)
    def traced(state: Any) -> Any:
        with span(f"step {name}", **{PASS: state["passes"]}):
            return node(state)

    return traced


def decision(router: Callable[[Any], str]) -> Callable[[Any], str]:
    @functools.wraps(router)
    def traced(state: Any) -> str:
        with span(f"decide {router.__name__}") as current:
            taken = router(state)
            questions, calls = len(state["questions"]), state["calls"]
            reasons = {
                "open_questions": questions,
                "requests_so_far": calls,
                "pass": state["passes"],
            }
            note(current, {f"cartographer.{key}": value for key, value in reasons.items()})
            note(current, {"cartographer.taken": taken})
            return taken

    return traced


def model_call(model: str, messages: int) -> contextlib.AbstractContextManager[Span]:
    named = {OPERATION: "chat", "gen_ai.provider.name": "openrouter", "gen_ai.request.model": model}
    return span(f"chat {model}", **named, **{"cartographer.messages": messages})


def used(current: Span, body: Mapping[str, Any]) -> None:
    usage = body.get("usage") or {}
    note(
        current,
        {
            "gen_ai.response.model": body.get("model"),
            INPUT: usage.get("prompt_tokens"),
            OUTPUT: usage.get("completion_tokens"),
        },
    )


def tool_call(name: str, arguments: str) -> str:
    """Run a tool. The trace gets its name, its file if it may be opened, and the size."""
    known = name if name in tools.advertised() else "unknown"
    named = {OPERATION: "execute_tool", "gen_ai.tool.name": known}
    with span(f"execute_tool {known}", **named) as current:
        result = tools.dispatch(name, arguments)
        with contextlib.suppress(ValueError, AttributeError, TypeError):
            path = json.loads(arguments).get("path")
            note(current, {PATH: path} if tools.openable(path) else {})
        note(current, {SIZE: len(result), "cartographer.refused": result.startswith("error:")})
        return result


def line(done: Any) -> str:
    """One finished span as one line. It is filtered a second time, whoever wrote the span."""
    own, parent = done.get_span_context(), done.parent
    return (
        json.dumps(
            {
                "name": done.name,
                "id": trace.format_span_id(own.span_id),
                "parent": trace.format_span_id(parent.span_id) if parent else None,
                "start": done.start_time,
                "seconds": (done.end_time - done.start_time) / 1e9,
                "attributes": clean(done.attributes or {}),
            }
        )
        + "\n"
    )


@contextlib.contextmanager
def file_tracer(path: pathlib.Path) -> Iterator[trace.Tracer]:
    """The one place that knows the SDK. The global provider stays as it is, so nobody else's
    spans land in this file."""
    from opentelemetry.sdk.trace import TracerProvider  # type: ignore[import-not-found]
    from opentelemetry.sdk.trace.export import (  # type: ignore[import-not-found]
        ConsoleSpanExporter,
        SimpleSpanProcessor,
    )

    with path.open("w") as out:
        provider = TracerProvider()
        provider.add_span_processor(
            SimpleSpanProcessor(ConsoleSpanExporter(out=out, formatter=line))
        )
        try:
            yield provider.get_tracer("cartographer")
        finally:
            provider.shutdown()


@contextlib.contextmanager
def recording(root: pathlib.Path) -> Iterator[pathlib.Path]:
    global TRACER
    checkpoints.private_folder(TRACES.parent)
    TRACES.mkdir(mode=0o700, exist_ok=True)
    path = TRACES / f"{checkpoints.thread_name(root)}-{time.strftime('%Y%m%d-%H%M%S')}.jsonl"
    before = TRACER
    with file_tracer(path) as TRACER:
        try:
            with span("scan"):
                yield path
        finally:
            TRACER = before
    print(f"trace      {path}", file=sys.stderr)


Row = dict[str, Any]


def read(path: pathlib.Path) -> list[Row]:
    rows = [json.loads(text) for text in path.read_text().splitlines()]
    return sorted(rows, key=lambda row: row["start"])


def under(rows: list[Row], parent: Row) -> list[Row]:
    children = [row for row in rows if row["parent"] == parent["id"]]
    return [found for child in children for found in (child, *under(rows, child))]


def tokens(rows: list[Row], key: str) -> int:
    return sum(row["attributes"].get(key, 0) for row in rows)


def about(row: Row) -> str:
    found = row["attributes"]
    shown = [found[key] for key in (PATH, "cartographer.taken", "error.type") if key in found]
    shown += [f"{found[INPUT]:,} in, {found.get(OUTPUT, 0):,} out"] if INPUT in found else []
    shown += [f"{found[SIZE]:,} characters"] if SIZE in found else []
    return ", ".join(shown)


def tree(rows: list[Row], parent: str | None = None, depth: int = 0) -> list[str]:
    lines: list[str] = []
    for row in rows:
        if row["parent"] == parent:
            name = f"{'  ' * depth}{row['name']}"
            lines.append(f"{name:<44} {row['seconds']:8.2f} s  {about(row)}".rstrip())
            lines += tree(rows, row["id"], depth + 1)
    return lines


def steps(rows: list[Row]) -> list[str]:
    """Time and tokens for each step, in the order they ran."""
    lines = [
        f"{'step':<20} {'pass':>4} {'requests':>8} {'tokens in':>10} {'share':>6} {'seconds':>8}"
    ]
    every = max(tokens(rows, INPUT), 1)
    for row in rows:
        if row["name"].startswith("step "):
            inside = under(rows, row)
            spent = tokens(inside, INPUT)
            requests = sum(is_model_call(found) for found in inside)
            lines.append(
                f"{row['name'].removeprefix('step '):<20} {row['attributes'].get(PASS, 0):>4} "
                f"{requests:>8} {spent:>10,} {spent / every:>6.0%} {row['seconds']:>8.1f}"
            )
    return lines


def resent(rows: list[Row]) -> list[tuple[int, int, Row]]:
    """For each tool result: characters times the later requests that had it in them, and how many.

    A result is in every later request of the same exploring step, and in every later request
    that writes the map."""
    parents = {row["id"]: row for row in rows}
    found = []
    for row in rows:
        if SIZE in row["attributes"]:
            later = [
                call
                for call in rows
                if is_model_call(call)
                and call["start"] > row["start"]
                and (call["parent"] == row["parent"] or writes_map(parents.get(call["parent"])))
            ]
            found.append((row["attributes"][SIZE] * len(later), len(later), row))
    return sorted(found, key=lambda item: -item[0])


def is_model_call(row: Row) -> bool:
    return bool(row["attributes"].get(OPERATION) == "chat")


def writes_map(row: Row | None) -> bool:
    return row is not None and row["name"] == "step synthesise"


def largest(rows: list[Row], shown: int = 10) -> list[str]:
    found = resent(rows)
    every = max(sum(total for total, _, _ in found), 1)
    lines = [f"{'characters':>10} {'x sent':>6} {'= total':>12} {'share':>6}  tool"]
    for total, times, row in itertools.islice(found, shown):
        attributes = row["attributes"]
        what = f"{row['name'].removeprefix('execute_tool ')} {attributes.get(PATH, '')}".rstrip()
        lines.append(
            f"{attributes[SIZE]:>10,} {times:>6} {total:>12,} {total / every:>6.0%}  {what}"
        )
    return lines


def main() -> None:
    files = [pathlib.Path(name) for name in sys.argv[1:]] or sorted(
        TRACES.glob("*.jsonl"), key=lambda path: path.stat().st_mtime
    )[-1:]
    if len(files) != 1 or not files[0].is_file():
        sys.exit("usage: python -m cartographer.tracing [TRACE.jsonl]; there is no trace here yet")
    rows = read(files[0])
    for part in (tree(rows), steps(rows), largest(rows)):
        print("\n".join(part), end="\n\n")


if __name__ == "__main__":
    main()
