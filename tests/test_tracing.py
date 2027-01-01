import contextlib
import itertools
import json
import pathlib
import stat
import threading
from collections.abc import Callable, Iterator
from dataclasses import asdict, replace
from typing import Any

import pytest
from opentelemetry import trace
from opentelemetry.context import get_current
from opentelemetry.sdk.trace import SpanProcessor, TracerProvider

from cartographer import agent, graph, mapper, tracing
from cartographer.records import Finding
from conftest import APP
from test_client import call_of
from test_graph import READ_MAP, TURNS, command

SECRET = "sk-test-0000-not-a-real-key"
CLAIM = "a-claim-that-only-the-map-has"
MAP = replace(READ_MAP, findings=[Finding(CLAIM, "src/app.py:4", "high")])


class StandInSpan(trace.NonRecordingSpan):
    """A STAND-IN for a span of the SDK: enough to see what our code hands over."""

    def __init__(self, name: str, parent: Any, number: int, done: list[Any]) -> None:
        super().__init__(trace.SpanContext(1, number, is_remote=False))
        self.name, self.parent, self.done = name, parent, done
        self.start_time, self.end_time = number * 1_000_000_000, 0
        self.attributes: dict[str, Any] = {}
        self.said: list[Any] = []

    def is_recording(self) -> bool:
        return True

    def set_attributes(self, attributes: Any) -> None:
        self.attributes |= dict(attributes)

    def set_status(self, *status: Any, **more: Any) -> None:
        self.said.append([getattr(part, "description", part) for part in status])

    def record_exception(self, exception: Any, *_: Any, **__: Any) -> None:
        self.said.append(str(exception))


class StandInTracer(trace.NoOpTracer):
    def __init__(self) -> None:
        self.done: list[StandInSpan] = []
        self.numbers = itertools.count(1)
        self.lock = threading.Lock()

    @contextlib.contextmanager
    def start_as_current_span(self, name: str, *_: Any, **options: Any) -> Iterator[Any]:  # type: ignore[override]
        above = trace.get_current_span(get_current()).get_span_context()
        with self.lock:
            opened = StandInSpan(
                name, above if above.is_valid else None, next(self.numbers), self.done
            )
        with trace.use_span(
            opened,
            record_exception=options.get("record_exception", True),
            set_status_on_exception=options.get("set_status_on_exception", True),
        ):
            try:
                yield opened
            finally:
                with self.lock:
                    opened.end_time = next(self.numbers) * 1_000_000_000
                    self.done.append(opened)

    def rows(self) -> list[tracing.Row]:
        found = [json.loads(tracing.line(one)) for one in self.done]
        return sorted(found, key=lambda row: row["start"])

    def everything(self) -> str:
        """All that reached a span, before the filter that writes the file."""
        return repr([(one.name, one.attributes, one.said) for one in self.done])


@pytest.fixture
def traced(monkeypatch: pytest.MonkeyPatch) -> StandInTracer:
    tracer = StandInTracer()
    monkeypatch.setattr(tracing, "TRACER", tracer)
    return tracer


class Reply:
    def __init__(self, message: dict[str, Any]) -> None:
        usage = {"prompt_tokens": 100, "completion_tokens": 7}
        self.body = {"model": "served/model", "choices": [{"message": message}], "usage": usage}

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict[str, Any]:
        return self.body


@pytest.fixture
def scripted(monkeypatch: pytest.MonkeyPatch) -> Callable[[list[dict[str, Any]]], None]:
    """Script the provider below agent.post, so that the real model span is used."""
    monkeypatch.setenv("OPENROUTER_API_KEY", SECRET)

    def script(turns: list[dict[str, Any]]) -> None:
        remaining = list(turns)
        monkeypatch.setattr(agent.httpx, "post", lambda *_, **__: Reply(remaining.pop(0)))

    script([*TURNS[:-1], {"content": json.dumps(asdict(MAP))}])
    return script


def scanned(repo: pathlib.Path) -> None:
    graph.scan(repo, 4, "one")


def named(rows: list[tracing.Row], name: str) -> tracing.Row:
    return next(row for row in rows if row["name"] == name)


def test_each_call_is_under_the_step_that_made_it(
    desk: pathlib.Path, repo: pathlib.Path, traced: StandInTracer, scripted: Any
) -> None:
    with tracing.span("scan"):
        scanned(repo)

    rows = traced.rows()
    scan = named(rows, "scan")
    explore, synthesise = named(rows, "step explore"), named(rows, "step synthesise")
    assert explore["parent"] == synthesise["parent"] == scan["id"]
    assert scan["parent"] is None
    calls = [row["parent"] for row in rows if tracing.is_model_call(row)]
    assert calls == [explore["id"]] * 3 + [synthesise["id"]]
    assert named(rows, "execute_tool read_file")["parent"] == explore["id"]


def test_a_model_call_has_its_tokens_and_a_tool_call_its_file_and_size(
    desk: pathlib.Path, repo: pathlib.Path, traced: StandInTracer, scripted: Any
) -> None:
    scanned(repo)

    model = next(row for row in traced.rows() if tracing.is_model_call(row))["attributes"]
    assert (model[tracing.INPUT], model[tracing.OUTPUT]) == (100, 7)
    assert model["gen_ai.request.model"] == agent.MODEL
    assert model["gen_ai.response.model"] == "served/model"
    tool = named(traced.rows(), "execute_tool read_file")["attributes"]
    assert tool[tracing.PATH] == "src/app.py"
    assert tool[tracing.SIZE] > len(APP)
    assert tool["cartographer.refused"] is False


def test_no_prompt_file_result_claim_or_key_reaches_a_span(
    desk: pathlib.Path, repo: pathlib.Path, traced: StandInTracer, scripted: Any
) -> None:
    scanned(repo)

    seen = traced.everything()
    for private in (
        "hello {name}",
        "greet",
        "VALUE",
        "Map this repository",
        CLAIM,
        SECRET,
        "Bearer",
    ):
        assert private not in seen
    assert "step approve" in seen


def test_the_question_that_stops_the_graph_does_not_put_the_map_into_the_trace(
    desk: pathlib.Path, repo: pathlib.Path, traced: StandInTracer, scripted: Any
) -> None:
    scanned(repo)

    approve = next(one for one in traced.done if one.name == "step approve")
    assert approve.attributes["error.type"] == "GraphInterrupt"
    assert CLAIM not in repr(approve.said)


def test_an_error_leaves_its_type_and_not_its_message(traced: StandInTracer) -> None:
    with pytest.raises(ValueError), tracing.span("step x"):
        raise ValueError("the file says: hunter2")

    assert traced.done[0].attributes == {"error.type": "ValueError"}
    assert "hunter2" not in traced.everything()


def test_only_known_keys_of_the_right_type_are_kept() -> None:
    kept = {tracing.PATH: "src/app.py", tracing.SIZE: 3, "cartographer.refused": True}

    assert tracing.clean(kept) == kept
    assert tracing.clean({"gen_ai.input.messages": "text", "anything": 1}) == {}
    assert tracing.clean({tracing.SIZE: "3", tracing.PATH: 3, tracing.INPUT: None}) == {}
    assert tracing.clean({tracing.PATH: "two\nlines"}) == {}
    assert tracing.clean({tracing.PATH: "x" * 500}) == {}


def test_the_writer_filters_again_whoever_filled_the_span(traced: StandInTracer) -> None:
    with tracing.span("scan") as current:
        current.set_attributes({"gen_ai.input.messages": "private", tracing.SIZE: 3})

    assert traced.rows()[0]["attributes"] == {tracing.SIZE: 3}


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("read_file", '{"path": ".env"}'),
        ("read_file", '{"path": "../../etc/passwd"}'),
        ("read_file", '{"path": "token=hunter2"}'),
        ("read_file", '{"path": '),
        ("read_file", "[]"),
        ("hunter2", '{"path": "nowhere"}'),
        ("list_files", '{"pattern": "hunter2*"}'),
    ],
)
def test_what_a_tool_was_asked_is_not_recorded_unless_it_is_a_readable_file(
    name: str, arguments: str, repo: pathlib.Path, traced: StandInTracer
) -> None:
    (repo / ".env").write_text("hunter2")

    result = tracing.tool_call(name, arguments)

    seen = traced.everything()
    assert not any(text in seen for text in ("hunter2", "passwd", ".env"))
    assert tracing.PATH not in traced.done[0].attributes
    assert traced.done[0].attributes[tracing.SIZE] == len(result)


def test_the_decision_says_what_it_was_based_on(
    desk: pathlib.Path, repo: pathlib.Path, traced: StandInTracer, scripted: Any
) -> None:
    unread = replace(MAP, key_symbols=[replace(MAP.key_symbols[0], file="README.md")])
    again = [call_of("c", "read_file", '{"path": "README.md"}')]
    scripted(
        [
            *TURNS[:-1],
            {"content": json.dumps(asdict(unread))},
            {"content": None, "tool_calls": again},
            {"content": "read it"},
            {"content": json.dumps(asdict(unread))},
        ]
    )
    scanned(repo)

    rows = [row for row in traced.rows() if row["name"] == "decide route_after_synthesis"]
    taken = [
        (row["attributes"]["cartographer.taken"], row["attributes"]["cartographer.open_questions"])
        for row in rows
    ]
    assert taken == [("expand", 1), ("done", 0)]


def test_agents_at_the_same_time_keep_their_calls_apart(
    desk: pathlib.Path, repo: pathlib.Path, traced: StandInTracer
) -> None:
    together = threading.Barrier(2, timeout=5)

    def one(state: dict[str, Any]) -> dict[str, Any]:
        together.wait()
        tracing.tool_call("read_file", json.dumps({"path": state["file"]}))
        together.wait()
        return {}

    work = tracing.step("explore_part", one)
    files = ["src/app.py", "README.md"]
    threads = [threading.Thread(target=work, args=({"passes": 0, "file": file},)) for file in files]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    rows = traced.rows()
    parts = [row for row in rows if row["name"] == "step explore_part"]
    assert [len(tracing.under(rows, part)) for part in parts] == [1, 1]


def test_without_the_flag_nothing_is_recorded(
    desk: pathlib.Path, repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch, scripted: Any
) -> None:
    command(monkeypatch, repo)

    assert not tracing.TRACES.exists()


def test_a_recorded_scan_leaves_one_private_file(
    desk: pathlib.Path,
    repo: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    scripted: Any,
    capsys: pytest.CaptureFixture[str],
) -> None:
    tracer = StandInTracer()

    @contextlib.contextmanager
    def to_file(path: pathlib.Path) -> Iterator[Any]:
        yield tracer
        path.write_text("".join(tracing.line(one) for one in tracer.done))

    monkeypatch.setattr(tracing, "file_tracer", to_file)
    before = tracing.TRACER

    command(monkeypatch, "--trace", repo)

    (left,) = tracing.TRACES.iterdir()
    assert f"trace      {left}" in capsys.readouterr().err
    assert stat.S_IMODE(left.parent.stat().st_mode) == 0o700
    assert (left.parent.parent / ".gitignore").read_text() == "*\n"
    assert not any(text in left.read_text() for text in (CLAIM, SECRET, "hello {name}"))
    assert tracing.TRACER is before
    monkeypatch.setattr("sys.argv", ["tracing"])
    tracing.main()
    assert "step explore" in capsys.readouterr().out


def row(name: str, number: int, parent: int | None, **attributes: Any) -> tracing.Row:
    known = {"tokens": tracing.INPUT, "size": tracing.SIZE, "op": tracing.OPERATION}
    found = {known[key]: value for key, value in attributes.items()}
    return {
        "name": name,
        "id": str(number),
        "parent": None if parent is None else str(parent),
        "start": number,
        "seconds": 1.0,
        "attributes": found,
    }


STORY = [
    row("scan", 1, None),
    row("step explore", 2, 1),
    row("chat m", 3, 2, op="chat", tokens=10),
    row("execute_tool list_files", 4, 2, size=100),
    row("chat m", 5, 2, op="chat", tokens=20),
    row("execute_tool read_file", 6, 2, size=150),
    row("chat m", 7, 2, op="chat", tokens=30),
    row("step synthesise", 8, 1),
    row("chat m", 9, 8, op="chat", tokens=40),
    row("step expand", 10, 1),
    row("chat m", 11, 10, op="chat", tokens=50),
    row("execute_tool read_file", 12, 10, size=7),
    row("step synthesise", 13, 1),
    row("chat m", 14, 13, op="chat", tokens=50),
]


def test_tokens_are_added_up_for_the_step_that_spent_them() -> None:
    lines = [" ".join(line.split()) for line in tracing.steps(STORY)]

    assert lines[1] == "explore 0 3 60 30% 1.0"
    assert lines[2] == "synthesise 0 1 40 20% 1.0"
    assert lines[3] == "expand 0 1 50 25% 1.0"


def test_a_result_counts_once_for_each_later_request_that_carries_it() -> None:
    """The list went into 4 later requests, not into the one of the second look."""
    assert [(total, times, row["id"]) for total, times, row in tracing.resent(STORY)] == [
        (450, 3, "6"),
        (400, 4, "4"),
        (7, 1, "12"),
    ]
    assert tracing.largest(STORY, shown=1)[1].split()[:4] == ["150", "3", "450", "53%"]


def test_the_tree_is_indented_by_parent() -> None:
    lines = tracing.tree(STORY)

    assert lines[0].startswith("scan ")
    assert lines[1].startswith("  step explore ")
    assert lines[2].startswith("    chat m ")
    assert len(lines) == len(STORY)


# From here on the SDK is the real one, and nothing of the writing is replaced.


@pytest.fixture
def written(
    desk: pathlib.Path, repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch, scripted: Any
) -> pathlib.Path:
    """The file that a whole scripted scan leaves."""
    command(monkeypatch, "--trace", repo)
    (left,) = tracing.TRACES.iterdir()
    return left


def test_the_real_sdk_writes_the_same_tree(written: pathlib.Path) -> None:
    rows = tracing.read(written)

    scan, explore = named(rows, "scan"), named(rows, "step explore")
    assert scan["parent"] is None
    assert explore["parent"] == scan["id"]
    assert named(rows, "execute_tool read_file")["parent"] == explore["id"]
    assert [row["attributes"][tracing.INPUT] for row in rows if tracing.is_model_call(row)] == [
        100
    ] * 4
    assert len(tracing.under(rows, scan)) == len(rows) - 1


def test_the_real_file_holds_no_line_of_code_prompt_or_map_and_no_key(
    written: pathlib.Path,
) -> None:
    raw = written.read_text()
    private = [
        *APP.splitlines(),
        *mapper.TASK.splitlines(),
        *mapper.render(MAP).splitlines(),
        "hello {name}",
        CLAIM,
        SECRET,
        "Bearer",
    ]

    assert [text for text in private if len(text.strip()) > 5 and text.strip() in raw] == []
    assert set(json.loads(raw.splitlines()[0])) == {
        "name",
        "id",
        "parent",
        "start",
        "seconds",
        "attributes",
    }


def test_an_error_gives_the_real_span_no_message_and_no_stack() -> None:
    ended: list[Any] = []

    class Keep(SpanProcessor):
        def on_end(self, span: Any) -> None:
            ended.append(span)

    provider = TracerProvider()
    provider.add_span_processor(Keep())
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(tracing, "TRACER", provider.get_tracer("test"))
        with pytest.raises(ValueError), tracing.span("step x"):
            raise ValueError("the file says: hunter2")

    assert ended[0].events == ()
    assert ended[0].status.description is None
    assert dict(ended[0].attributes) == {"error.type": "ValueError"}


def test_spans_of_others_do_not_land_in_the_file(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_for_all: list[Any] = []
    monkeypatch.setattr(trace, "set_tracer_provider", set_for_all.append)
    with tracing.file_tracer(tmp_path / "one.jsonl") as ours:
        with trace.get_tracer("somebody-else").start_as_current_span("private"):
            pass
        with ours.start_as_current_span("scan"):
            pass

    assert [row["name"] for row in tracing.read(tmp_path / "one.jsonl")] == ["scan"]
    assert set_for_all == []


def test_a_scan_that_dies_leaves_the_spans_that_ended(
    desk: pathlib.Path, repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch, scripted: Any
) -> None:
    scripted(TURNS[:1])

    with pytest.raises(IndexError):
        command(monkeypatch, "--trace", repo)

    (left,) = tracing.TRACES.iterdir()
    rows = tracing.read(left)
    assert named(rows, "scan")["attributes"] == {"error.type": "IndexError"}
    assert named(rows, "execute_tool " + TURNS[0]["tool_calls"][0]["function"]["name"])
