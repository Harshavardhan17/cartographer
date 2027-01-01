# Day 26: Observability: tracing a run you can actually debug

Dev notes for this day's post: [read the post](https://harshakatkam.dev/tracing-an-agent-run).
Step numbers follow the full build guide; steps only the repository owner needs, such as publishing to GitHub, are left out. New here? Start with [how to use these notes](README.md).

---

**Today's build:** a trace with sizes and tokens, and no content

Today a scan can record what each step did: how long it took, how many tokens it used, and which tool result was sent to the model
most often. You also make sure that the record contains no prompts, no code and no keys.

- A **span** is one piece of work with a name, a start, an end, some values and a parent.
- A **trace** is the tree that the spans of one run make.
- **OpenTelemetry** is an open standard for this. Its **API** is what your code calls. Its **SDK** is what writes the spans somewhere.

One new dependency, `opentelemetry-sdk`. The API is already installed, because the MCP library uses it. Everything up to step 6 works without the SDK.

Time: about two hours.

## Files you will touch today

| File | New or edited | What it is for |
|---|---|---|
| `src/cartographer/tracing.py` | new | the spans, the list of allowed values, the file, and the reader |
| `src/cartographer/agent.py` | edited | each request and each tool call gets a span |
| `src/cartographer/graph.py` | edited | each step and the decision get a span, and the option `--trace` |
| `src/cartographer/checkpoints.py` | edited | the private folder as a function of its own |
| `tests/test_tracing.py` | new | the tree, the privacy rules, and the tables |
| `tests/test_agent.py` | edited | the tools are now called through `tracing` |
| `docs/tracing.md` | new | what is recorded, what never is, and how to read it |
| `docs/security.md` | edited | what a trace can hold |
| `pyproject.toml`, `uv.lock` | edited (by `uv add`) | `opentelemetry-sdk` |

## Commands and tools today

| Command | What it does |
|---|---|
| `echo "$CARTOGRAPHER_TARGET"` | Prints the path of the click checkout the agent studies |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Prints the commit that checkout is on; it must be the pinned `8b19813f…` |
| `cd ~/workspace/personal/cartographer` | Moves into the project |
| `git checkout main` | Switches to the main branch, where Day 25 ended |
| `git checkout -b day-26-tracing` | Creates today's branch and switches to it |
| `git branch --show-current` | Prints the name of the branch you are on |
| `read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k` | Asks for the API key without showing it or saving it in history, and hands it to the programs you run (zsh syntax) |
| `uv run ruff check .` | Lints the code |
| `uv run ruff format .` | Rewrites files into the project's standard formatting |
| `uv run mypy src` | Type-checks the package |
| `uv run pytest -q` | Runs the whole test suite |
| `git add -A` | Stages every change, new files included |
| `git commit -m "..."` | Records the staged changes as one commit |
| `git tag day-26` | Bookmarks today's commit locally |
| `git merge --ff-only day-26-tracing` | Moves `main` forward to today's branch (run after `git checkout main`) |
| `git diff day-25 day-26` | Shows everything today changed |
| `uv run pytest -q tests/test_tracing.py` | Runs today's test file |
| `uv add "opentelemetry-sdk==1.46.2"` | Installs the part of OpenTelemetry that writes spans |
| `export CARTOGRAPHER_MAX_TOKENS=8192` | Raises the reply cap for this shell |
| `uv run cartographer --trace "$CARTOGRAPHER_TARGET"` | Scans click and records what each step did |
| `uv run python -m cartographer.tracing` | Prints the newest trace: a tree and two tables |
| `rm -r .cartographer/traces` | Deletes all traces |

New tools today: [opentelemetry](TOOLS.md#opentelemetry)

## Where you are starting from

`~/workspace/personal/cartographer` on `main`, with Day 25 merged:

- `src/cartographer/agent.py` — `post` makes every request to the model. `explore` runs the tools.
- `src/cartographer/graph.py` — the steps, `route_after_synthesis`, which decides about a second look, and the command.
- `src/cartographer/tools.py` — `dispatch` runs a tool. `openable` says if a file may be read.
- `src/cartographer/checkpoints.py` — the private `.cartographer/` folder.

The command prints a line for each tool call and each step. The lines do not say which step a call belongs to.

**Check the target first.** Every day opens with the same two lines. The target is
`pallets/click`, cloned once on day 00 into `~/workspace/personal/targets/click` at tag `8.5.0`,
with its path in `CARTOGRAPHER_TARGET`:

    echo "$CARTOGRAPHER_TARGET"
    git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD

The first prints a path ending in `/workspace/personal/targets/click`; the second prints
`8b19813f2bfca99f1018a587a8cf54fc959f2e5d`. If either is wrong, go back to day 00's clone step
and fix it there; do not clone click again today.

## Before you write code

**One question.** Write down what the trace should answer. The recorded build asked: *which single tool result put the most text into the
requests, counted once for each request it was sent in, and which step used the most input tokens?*

**One rule.** No prompt, no file content, no tool result, no map and no key in the trace. Not even with a switch.

## Step 1 — Create today's branch

**Where:** the repository root.
**Why this step exists:** one branch per day.

**Run this:**

    git checkout main
    git checkout -b day-26-tracing

**What each part does:** it starts today's branch from the end of Day 25.

**Check it:** `git branch --show-current` prints the new name.

## Step 2 — The private folder as a function

**Where:** `src/cartographer/checkpoints.py` — edit to an existing file.
**Why this change exists:** traces go into the same private folder. Do not write that code twice.

**Add this code** above `private_database`, and call it there in place of the two lines it came from:

    def private_folder(folder: pathlib.Path) -> None:
        folder.mkdir(mode=0o700, exist_ok=True)
        folder.joinpath(".gitignore").write_text("*\n")

**What each part does:** only you can open the folder, and git ignores all of it.

**Check it:** `uv run pytest -q tests/test_durability.py` passes.

## Step 3 — The tracing module

**Where:** `src/cartographer/tracing.py` — new file.
**Why this file exists:** everything about traces is here, so that one file has to change if the names of the standard change.

**Add this code:**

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

**What each part does:**

- `ALLOWED` and `clean` are the rule. A value is kept if its key is in the list, its type is right, and it is one short line.
- `span` opens a span. The two `False` values are important. By default OpenTelemetry saves the message of an error, and the question that stops
  the graph is an error that contains the whole map.
- `step`, `decision`, `model_call` and `tool_call` are the four kinds. A wrong tool name becomes `unknown`, and a path is kept only if it may be
  opened.
- `line` turns a finished span into one line of JSON, and applies the rule again.
- `file_tracer` is the only place that knows the SDK. It does not set the global tracer, because the MCP library makes spans with that one.
- `recording` turns tracing on for one command.
- `tree`, `steps` and `largest` print a trace. `resent` multiplies the size of a result by the number of later requests that carried it.

**Check it:** `uv run mypy src`. Until step 7 it needs the two `type: ignore` comments.

## Step 4 — Spans in the agent and the graph

**Where:** `src/cartographer/agent.py` and `src/cartographer/graph.py` — edits.
**Why this change exists:** a span has to be open while the work happens. Then everything inside becomes its child.

In `agent.py`, import `tracing`. Replace the end of `post`, from the request on:

**Add this code:**

        with tracing.model_call(MODEL, len(messages)) as current:
            response = httpx.post(
                OPENROUTER_URL,
                headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"},
                json=payload,
                timeout=120.0,
            )
            response.raise_for_status()
            body: dict[str, Any] = response.json()
            METER.record(body.get("usage") or {})
            tracing.used(current, body)
        return body

In `explore`, call `tracing.tool_call(name, arguments)` where `dispatch` was.

In `graph.py`, wrap each step and the router:

**Add this code:**

    BUILDER.add_node("explore", tracing.step("explore", explore_repo))
    BUILDER.add_node("explore_part", tracing.step("explore_part", explore_part))
    BUILDER.add_node("digest", tracing.step("digest", digest_transcript))
    BUILDER.add_node("synthesise", tracing.step("synthesise", metered(synthesise_map)))
    BUILDER.add_node("expand", tracing.step("expand", expand_context))
    BUILDER.add_node("approve", tracing.step("approve", approve_map))
    BUILDER.add_node("publish", tracing.step("publish", publish_map))

**Add this code** in place of the edge after `synthesise`:

    BUILDER.add_conditional_edges(
        "synthesise",
        tracing.decision(route_after_synthesis),
        {"expand": "expand", "done": "approve", "exhausted": "approve"},
    )

Then add the option in `arguments`:

**Add this code:**

        parser.add_argument("--trace", action="store_true", help="record steps, time and tokens")

and turn it on in `main`. The body of the old `main` moves into `run`:

**Add this code:**

    def main() -> None:
        chosen = arguments()
        traced = tracing.recording(chosen.root) if chosen.trace else contextlib.nullcontext()
        try:
            with traced:
                run(chosen.root, chosen)
        except (ScanError, checkpoints.CheckpointError, revisions.RevisionError) as error:
            sys.exit(str(error))

    def run(root: pathlib.Path, chosen: argparse.Namespace) -> None:

**What each part does:** without `--trace` the spans go nowhere, and cost almost nothing.

**Check it:** `uv run pytest -q` passes. In `tests/test_agent.py`, two tests replace `agent.dispatch`. Change them to `tools.dispatch`.

## Step 5 — Test the privacy rule

**Where:** `tests/test_tracing.py` — new file.
**Why this file exists:** nobody reads a trace to look for a leak.

**Add this code:**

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

    from cartographer import agent, graph, tracing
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

**What each part does:**

- `StandInTracer` is a **stand-in** for the SDK. It keeps what our code hands over. `is_recording` must return `True`. In the recorded build it did
  not at first, so errors were never offered to it, and the privacy test passed with the leak in place.
- **`test_no_prompt_file_result_claim_or_key_...`** runs a scripted scan and looks for private text in every span, before the filter.
- **`..._does_not_put_the_map_into_the_trace`** is the leak through the exception.
- **`..._unless_it_is_a_readable_file`** calls tools with secrets as arguments.
- The others check the parents, the decision, two agents at once, the private file, and the sums in the tables.

**Check it:**

    uv run pytest -q

Everything passes: 338 in the recorded build, and one test is skipped until the model from Day 23 is on your disk.

## Step 6 — Break it

**Where:** `src/cartographer/tracing.py`.
**Why this step exists:** a privacy test that cannot fail is worse than none.

Remove `record_exception=False, set_status_on_exception=False` from `span`, and run the tests.

**Check it:** three tests fail. Put it back.

## Step 7 — Install the SDK

**Where:** the repository root.
**Why this step exists:** the API makes spans. The SDK writes them.

**Run this:**

    uv add "opentelemetry-sdk==1.46.2"

**What each part does:** it installs two small packages, 0.37 MB together. The version is the one of the API that is already there.

In `file_tracer`, the two imports no longer need a comment.

**Add this code** there, in place of the old imports:

        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor

Now the tests can use the real SDK. In `tests/test_tracing.py`, import `SpanProcessor` and `TracerProvider` from `opentelemetry.sdk.trace`, and `mapper` from `cartographer`.

**Add this code** at the end of the file:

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

**What each part does:**

- `written` runs a scripted scan with `--trace` and nothing replaced. The tests read the file that it leaves.
- **`test_the_real_file_holds_no_line_of_code_...`** looks for each line of the sample code, the prompt and the map, and for the key.
- **`test_an_error_gives_the_real_span_...`** asks the real span: no event, no message, only the type.
- **`test_spans_of_others_...`** makes a span with the global tracer. It must not land in our file.
- **`test_a_scan_that_dies_...`** is the case where you need a trace most.

In the recorded build this installed `opentelemetry-sdk` 1.46.2 and `opentelemetry-semantic-conventions` 0.67b2, and changed no other package.

**Check it:** `uv run mypy src` is clean, and `uv run pytest -q` passes: 343 in the recorded build. Repeat step 6. Four fail now, and one of them uses the real SDK.

## Step 8 — One traced scan

**Where:** the repository root.
**Why this step exists:** now the question gets its answer.

**Run this:**

    export CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"
    export CARTOGRAPHER_MAX_TOKENS=8192
    read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k

    uv run cartographer --trace "$CARTOGRAPHER_TARGET"
    uv run python -m cartographer.tracing

**What each part does:** the scan makes at most 36 requests and stops at the question. The second command prints the tree and the tables.

**Check it:** the first row of the last table is the answer to the first half of the question, and the largest share in the table of the steps is the
second half. Then open the trace file and look for a line of code. There must be none.

In the recorded run, the first row was the outline of `core.py`: 7,465 characters, sent 15 times. The step was `explore`, with 73% of the input tokens. Yours will differ.

## Step 9 — Write `docs/tracing.md`

**Where:** `docs/tracing.md` — new file. Add a line to `docs/security.md`.
**Why this file exists:** who shares a trace must know what is in it.

This is the recorded build's version. Use your own run.

**Add this code:**

    # Tracing a scan

        uv run cartographer --trace REPO_ROOT
        uv run python -m cartographer.tracing

    The first records what each step did. The second reads the newest trace and prints it. Without `--trace` nothing is recorded.

    The spans are written by `opentelemetry-sdk` 1.46.2. It is pinned to the version of the API that the MCP library brings.

    ## What is recorded

    A trace is a tree of spans. A span has a name, a start, an end, a parent and some attributes.

    | Span | Made for | Attributes |
    |---|---|---|
    | `scan` | the whole command | |
    | `step NAME` | each step of the graph | which pass |
    | `decide route_after_synthesis` | the choice after a map was written | what was chosen, open questions, requests so far, pass |
    | `chat MODEL` | each request to the model | model asked for, model that answered, tokens in and out, number of messages |
    | `execute_tool NAME` | each tool call | the tool, the file if it may be opened, the size of the result, if it was refused |

    The names that start with `gen_ai.` follow the OpenTelemetry conventions for generative AI. They are still marked as in development, so
    all of them are in one file, `src/cartographer/tracing.py`. Names of our own start with `cartographer.`.

    ## What never gets in

    **No prompt, no file content, no tool result, no map and no key.** There is no switch to turn that on.

    - Only the attributes in the list `ALLOWED` are kept, only with the expected type, and only as one short line. The list is applied when a span is
      filled, and again when it is written to the file.
    - A path is recorded only if the reader may open that file. What a tool was asked for is not recorded otherwise. A search text or a wrong path
      could be anything.
    - **An error leaves its type and not its message.** OpenTelemetry records the message and the stack by default. Here that would have been a leak:
      the question for a person stops the graph with an exception, and that exception contains the whole map.

    File names of the repository are in the trace. If those are secret, do not share it.

    So `step approve` shows `GraphInterrupt`. That is the normal end of a scan that waits for an answer.

    ## Where it is

    `.cartographer/traces/`, in the same private folder as the saved scans, one file for each scan, ignored by git. `rm -r .cartographer/traces` deletes
    them. They are not deleted when a map is approved. Nothing is sent anywhere.

    The tracer is our own, and the global one of OpenTelemetry is not touched. The MCP library in this project also makes spans, with the global one. If
    we set it, its spans would land in this file, and the list above would be the only thing between them and the disk.

    ## What the reader prints

    1. The tree, with time and tokens.
    2. A table of the steps: requests, tokens in, share, seconds.
    3. The tool results that cost the most. A model has no memory between requests, so every request sends the whole conversation again. A result of
       10,000 characters that is followed by 9 requests is sent 9 times. The table counts that. It counts characters, because the provider reports tokens
       only for a whole request.

    ## One real scan

    The question was fixed before the scan: *which single tool result put the most text into the requests, counted once for each request it was sent
    in, and which step used the most input tokens?*

    1 January 2027, click `8.5.0`, free model, planned first, one run. 20 requests, 579,569 tokens in, 14,285 out. It went back once for six symbols
    in files it had not read, and stopped at the question. It was not answered.

    | Step | Pass | Requests | Tokens in | Share |
    |---|---|---|---|---|
    | explore | 0 | 15 | 424,765 | 73% |
    | write the map | 0 | 1 | 58,986 | 10% |
    | second look | 0 | 3 | 25,440 | 4% |
    | write the map | 1 | 1 | 70,378 | 12% |

    | Tool result | Characters | Times sent | Total | Share |
    |---|---|---|---|---|
    | `outline` of `core.py` | 7,465 | 15 | 111,975 | 7% |
    | `read_file`, `pyproject.toml` | 6,970 | 15 | 104,550 | 6% |
    | `read_symbol` in `core.py` | 8,361 | 12 | 100,332 | 6% |
    | `read_file`, part of `core.py` | 8,159 | 12 | 97,908 | 6% |
    | `read_file`, `__init__.py` | 6,193 | 14 | 86,702 | 5% |
    | ... | | | | |
    | `read_symbol` in `parser.py` | 13,028 | 3 | 39,084 | 2% |

    There were 126 tool results. The table shows the first five and number ten.

    - **Which tool result?** The outline of `src/click/core.py`. It came early, so it was sent 15 times. It is 7% of all tool text that was sent.
    - **Which step?** Exploring, with 73% of the input tokens.
    - **The largest result is only number ten.** It has 13,028 characters, but it came in the second look and was sent three times.

    **Found afterwards, and not part of the question:** no single result explains the run. But 102 of the 126 results are from `core.py`, and together
    they are 70% of the tool text that was sent.

    **The second count agrees.** Requests and tokens were also counted at the network call: 20 and 579,569, the same as in the trace.

    **Nothing private was found.** 3,031 different lines of 30 or more characters, from the conversation, the prompt and the map, were looked for in the
    trace file. None was in it. The file has 156 spans and 54,983 bytes.

    The map has 15 symbols. All names and lines are right by the rule of `docs/evals.md`, and it scores 0.89.

    What this does not show: why the scan of Day 20 was so large. That one was not traced. The seconds in this trace are not the speed of the
    agent either, because the runner kept at least four seconds between two requests.

**What each part does:** first what is recorded, then what never is, then how to delete it.

**Check it:** every number in the file comes from your own run.

## Step 11 — Lint, types, tests

**Where:** the repository root.
**Why this step exists:** the same three gates CI runs on every push.

**Run this:**

    uv run ruff check . && uv run ruff format .
    uv run mypy src
    uv run pytest -q

**What each part does:** `ruff check .` lints and `ruff format .` reformats; `mypy src` checks the
type hints; `pytest -q` runs the whole suite, not just today's file.

**Check it:** all three clean.

## Step 12 — Commit, tag the day, merge

**Where:** the repository root.
**Why this step exists:** one branch, one commit per day, so the diff is the record.

**Run this:**

    git add -A
    git commit -m "Day-26 | <your name> | Add. Traces with steps, sizes and tokens, and no content"
    git tag day-26
    git checkout main
    git merge --ff-only day-26-tracing

**What each part does:** `git add -A` stages every change, including the new files;
`git commit -m` records them as one commit, in the series' commit format from Day 00, Step 12; `Add` because tracing is new;
`git tag day-26` bookmarks today's commit locally, so `git diff day-25 day-26` shows the whole day;
`git checkout main` then `git merge --ff-only day-26-tracing` moves `main` forward to today's
branch, refusing rather than inventing a merge commit if `main` moved.

**Check it:** in `git diff day-25 day-26` there is no `gen_ai.` outside `tracing.py`, and no trace file.

## Before you call it done

- `uv run pytest -q` green with no `OPENROUTER_API_KEY` set
- You saw the privacy test fail when you put the leak back
- The question was written down before the scan
- The trace answers it, or you say that it does not
- No line of code, prompt or map is in the trace file
- `git status` never shows `.cartographer/`
- You can say why the largest file is not always the most expensive one
