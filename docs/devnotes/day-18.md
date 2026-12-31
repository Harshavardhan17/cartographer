# Day 18: The loop needs a limit the model does not control

Dev notes for this day's post: [read the post](https://harshakatkam.dev/cycles-are-the-point).
Step numbers follow the full build guide; steps only the repository owner needs, such as publishing to GitHub, are left out. New here? Start with [how to use these notes](README.md).

---

**Today's build:** one edge points backwards, and everything about bounds changes

On Day 17 the follow-up read the files the map named and then the run ended. Today its outgoing edge points at
`digest` instead, so the map is written again with what was read.

That makes a loop. Its goal is that every file the map names has been read. The model writes the map, so the model
can keep that goal out of reach. Most of today is about the two limits the model does not control. Before the loop, one
fix: a map that is too long to finish.

A few words used all day, defined once. A **graph** is the scan written as named steps and the
arrows between them. A **node** is one step: a Python function that reads the shared state and
returns the keys it changed. An **edge** is an arrow saying which node runs next. The **state**
is the one dictionary every node reads from and writes to. A **cycle** is an edge that points
back to a node that already ran, so the same steps can run again.

Time: about three hours. Do steps 2 and 3 before you change any wiring.

## Where you are starting from

`~/workspace/personal/cartographer` on `main`, from yesterday:

- `src/cartographer/state.py` — `Scan`, its reducers, `files_read`, `open_questions(repo_map, visited)`, `start`.
- `src/cartographer/graph.py` — four nodes, `route_after_synthesis`, `summary`, `BUILDER`, `SCAN`, `finished`,
  `map_repo`, `main`. `expand` leads to `END`.
- `src/cartographer/records.py` — `MAP_SCHEMA` and `MAP_INSTRUCTION`.
- `tests/test_graph.py` — `TURNS`, `READ_MAP`, `install(...)`. `tests/test_routing.py` — `OPEN`, `UNREAD_TURNS`,
  `follow_up`, `nodes_run`.

**Check the target is ready.** The repository the agent maps was cloned and pinned on day 00.
Confirm it is still in place before you start:

    echo "$CARTOGRAPHER_TARGET"
    git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD

The first line should print the expanded path of `~/workspace/personal/targets/click`, the second
`8b19813f2bfca99f1018a587a8cf54fc959f2e5d`, the commit behind click's `8.5.0` tag. An empty first
line means your shell profile is not setting the variable; a different commit means the checkout has
moved. Either way, go back to day 00's clone step before continuing.

## Files you will touch today

| File | New or edited | What it is for |
|---|---|---|
| `src/cartographer/records.py` | edited | the map may list at most 20 findings |
| `src/cartographer/state.py` | edited | two limits and two counters |
| `src/cartographer/graph.py` | edited | the edge back, the counters, the router with two limits, and the framework limit |
| `tests/test_cycles.py` | new | the endless loop, the limits, and what each map request carries |
| `tests/test_graph.py`, `tests/test_routing.py` | edited | the stand-in counts its calls; a second look is followed by a second map |
| `docs/cycles.md` | new | the checks, the real runs, and what they showed |
| `docs/routing.md` | edited | one note that points here |

## Commands and tools today

| Command | What it does |
|---|---|
| `echo "$CARTOGRAPHER_TARGET"` | Readiness check, part one: prints the path of the pinned click checkout |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Readiness check, part two: prints the target's commit, which must be click `8.5.0`'s |
| `cd ~/workspace/personal/cartographer` | Moves you into the project |
| `git checkout main` | Switches to the main branch, which holds every finished day |
| `git checkout -b day-18-bounded-cycle` | Creates today's branch and switches to it |
| `git branch --show-current` | Prints the branch you are on |
| `uv run python -c "..."` | Runs a few lines of Python inside the project's environment: the two runaway-loop probes, and each step's quick check |
| `grep -n 'add_edge("expand"' src/cartographer/graph.py` | Shows where the follow-up node's edge points; it must be `digest` |
| `grep -n "METER" src/cartographer/graph.py` | Shows every place the meter is read, so you can check the router is not one of them |
| `uv run python -m cartographer.graph` | Runs the graph's `main`; with no repository named it only prints its usage line |
| `uv run pytest -q tests/test_routing.py` | Runs only the routing tests |
| `uv run pytest -q tests/test_graph.py` | Runs only the graph tests |
| `uv run pytest -q tests/test_cycles.py` | Runs only the new cycle tests |
| `uv run pytest -q` | Runs the whole test suite quietly |
| `uv run ruff check . && uv run ruff format .` | Lints every file, then reformats them if the lint passed |
| `uv run mypy src` | Type-checks the package in strict mode |
| `export CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"` | Points the file tools' default sandbox at the click checkout, for this shell |
| `read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k` | Asks for your API key without echoing it and exports it for this shell only (zsh syntax) |
| `export CARTOGRAPHER_MAX_TOKENS=8192` | Raises the reply cap for this shell |
| `uv run python -m cartographer.graph "$CARTOGRAPHER_TARGET"` | Maps click, printing the counters after each step and a `stopped` line with the reason |
| `git add -A` | Stages every change, new files included |
| `git commit -m "..."` | Records the staged changes as one commit |
| `git merge day-18-bounded-cycle` | Brings today's branch onto `main` (run after `git checkout main`) |
| `git tag day-18` | Puts a local bookmark on the finished day |
| `git log --oneline -1` | Shows the newest commit, with its tag |

New tools today: none

## Step 1 — Start a branch for today

**Where:** the repo root, `~/workspace/personal/cartographer`
**Why this step exists:** one branch per day keeps today's diff readable on its own.

**Run this:**

    cd ~/workspace/personal/cartographer
    git checkout main
    git checkout -b day-18-bounded-cycle

**What each part does:**

- `cd ~/workspace/personal/cartographer` moves you into the project, so every later command runs
  against it.
- `git checkout main` switches to the main branch, which holds every finished day, yesterday's
  included.
- `git checkout -b day-18-bounded-cycle` creates a new branch with that name from there and switches
  to it. `-b` is "create, then switch".

**Check it:**

    git branch --show-current

It should print `day-18-bounded-cycle`. If it prints `main`, the last command failed — usually
because the branch already exists; `git checkout day-18-bounded-cycle` switches to it instead.

## Step 2 — Watch the framework stop a loop that never ends

**Where:** the repo root, `~/workspace/personal/cartographer`
**Why this step exists:** a graph that never terminates is a real thing you can build in four
lines, so build it and watch what stops it. Do not read a default off a blog post; the number is
a property of your installed version.

**Run this:**

    uv run python -c "
    import operator
    from typing import Annotated
    from typing_extensions import TypedDict
    from langgraph.graph import START, StateGraph

    runs = []

    class S(TypedDict):
        steps: Annotated[list[int], operator.add]

    def forever(state):
        runs.append(1)
        return {'steps': [1]}

    b = StateGraph(S)
    b.add_node('forever', forever)
    b.add_edge(START, 'forever')
    b.add_conditional_edges('forever', lambda state: 'forever', {'forever': 'forever'})
    g = b.compile()
    try:
        g.invoke({'steps': []})
    except Exception as error:
        print('stopped by', type(error).__name__)
        print(error)
    print('the node ran', len(runs), 'times')
    "

**What each part does:**

- `uv run python -c "..."` runs the quoted text as a Python program inside the project's virtual
  environment, so it uses the `langgraph` version your project installed and not some other one.
- `import operator`, `Annotated`, `TypedDict`, `START`, `StateGraph` — the same pieces the
  project's own graph uses. `TypedDict` comes from `typing_extensions`, which is the form the
  LangGraph documentation uses.
- `runs = []` is a plain list outside the graph. The node appends to it every time it runs, so
  after the graph stops you can count executions without trusting anything the graph reports.
- `class S(TypedDict)` with `steps: Annotated[list[int], operator.add]` is a one-key state. The
  `Annotated[..., operator.add]` part attaches a **reducer** — the function that decides how a
  node's returned value is merged into the value already in the state. `operator.add` on two lists
  joins them, so each run appends.
- `def forever(state)` is the node: record one run, return `{'steps': [1]}`.
- `b = StateGraph(S)` starts a graph over that state; `add_node('forever', forever)` registers the
  function under the name `'forever'`; `add_edge(START, 'forever')` makes it the first node.
- `add_conditional_edges('forever', lambda state: 'forever', {'forever': 'forever'})` is the trap.
  A **conditional edge** calls a routing function after the node and goes wherever it says. This
  one always says `'forever'`, and the third argument maps that label to the node of the same name.
  Nothing ever routes to an end.
- `g = b.compile()` checks the wiring and produces a runnable graph.
- `try: g.invoke({'steps': []})` runs it from an empty list. `except Exception as error` catches
  whatever stops it; the two `print` lines show the exception's class name and its full message.
- The last `print` reports how many times the node actually ran.

**Check it:**

You should see a `stopped by ...` line naming an exception class, a message, and a run count. On `langgraph`
`1.3.6` that is `GraphRecursionError` after 10,007 runs. Write
down all three: the class name, the whole message, and the count. The program ending at all is the
point — the framework stopped a loop your code never would have. If it hangs, press `Ctrl-C` and
check you have `langgraph` installed with `uv run python -c "import langgraph"`.

## Step 3 — Run the same loop with a limit you chose

**Where:** the repo root, `~/workspace/personal/cartographer`
**Why this step exists:** the limit is passed in the **config dictionary** — the second argument
to `invoke`, which carries run settings rather than state — not as a keyword argument. You will use
exactly this form in the project.

**Run this:**

    uv run python -c "
    import operator
    from typing import Annotated
    from typing_extensions import TypedDict
    from langgraph.graph import START, StateGraph

    runs = []

    class S(TypedDict):
        steps: Annotated[list[int], operator.add]

    def forever(state):
        runs.append(1)
        return {'steps': [1]}

    b = StateGraph(S)
    b.add_node('forever', forever)
    b.add_edge(START, 'forever')
    b.add_conditional_edges('forever', lambda state: 'forever', {'forever': 'forever'})
    g = b.compile()
    try:
        g.invoke({'steps': []}, {'recursion_limit': 5})
    except Exception as error:
        print('stopped by', type(error).__name__)
    print('the node ran', len(runs), 'times')
    "

**What each part does:**

Everything is identical to step 2 except one line and one removal:

- `g.invoke({'steps': []}, {'recursion_limit': 5})` — the first dictionary is the starting state,
  the second is the config. `recursion_limit` is the framework's ceiling on how many steps one run
  may take.
- The `print(error)` line is gone because you already read the message in step 2; here only the
  class name and the run count matter.

**Check it:**

You should see the same exception class as step 2 and a much smaller run count, close to five.
Write both down. Two facts to take from this, and both matter more than the number itself.

The limit counts **supersteps**, not passes through your loop. A superstep is one round of the
graph running whichever nodes are scheduled next. A loop that costs three nodes per pass and a loop
that costs one will hit the same limit at wildly different pass counts, so this number is about the
shape of your graph and not about your problem.

And it stops the run rather than finishing it. Whatever it is called on your version, it is a
**backstop**: the thing that catches you when your own bound is wrong. If it ever fires in a real
run, you have a bug, not a tuning opportunity. Both outputs go into `docs/cycles.md` in step 14.

## Step 4 — Limit the findings, so a long map can finish

**Where:** `src/cartographer/records.py` — edit to an existing file.
**Why this change exists:** on Day 17 a map of click did not fit in 8,192 tokens. A loop writes the map more often, so
this comes first.

The first idea was to limit the symbols. The saved reply says otherwise: 24 symbols took about 4,100 characters, and
124 findings took more than 22,000 before the text was cut off.

Add the constant above `MAP_SCHEMA`, and use it in the last line of the schema.

**Add this code:**

    MAX_FINDINGS = 20

    MAP_SCHEMA = json_object(
        {
            "repository": {"type": "string"},
            "entry_points": {"type": "array", "items": {"type": "string"}},
            "key_symbols": {"type": "array", "items": SYMBOL_SCHEMA},
            "data_flow": {"type": "array", "items": {"type": "string"}},
            "first_change": {"type": "string"},
            "findings": {"type": "array", "items": FINDING_SCHEMA, "maxItems": MAX_FINDINGS},
        }
    )

**What each part does:**

- `maxItems` is the JSON Schema word for the longest allowed list. The provider may or may not enforce it.
- So the instruction says it as well. Put an `f` in front of the opening quotes of `MAP_INSTRUCTION`, and add this line
  at its end:

      At most {MAX_FINDINGS}: the ones a newcomer most needs before a first change.

- `parse_map` does not check it. Rejecting a map for being too long would ask for another long reply.

**Check it:**

    uv run python -c "from cartographer.records import MAP_INSTRUCTION; print(MAP_INSTRUCTION[-90:])"

It ends with `At most 20: ...`.

## Step 5 — Two limits and two counters in the state

**Where:** `src/cartographer/state.py` — edit to an existing file.
**Why this change exists:** the router reads only the state, so the numbers it compares must be there.

Replace the `Scan` class.

**Add this code:**

    class Scan(TypedDict):
        root: str
        max_turns: int
        max_passes: int
        max_calls: int
        transcript: Annotated[list[Message], operator.add]
        visited: Annotated[list[str], union]
        symbols: Annotated[list[Symbol], by_location]
        asked: Annotated[list[str], operator.add]
        passes: Annotated[int, operator.add]
        calls: Annotated[int, operator.add]
        digest: str
        questions: list[str]
        repo_map: RepoMap | None

**What each part does:**

- `max_passes` and `max_calls` are settings, written once by `start`.
- `passes` and `calls` have `operator.add`, the same rule that joins lists. A node returns `1` and means "one more".
  It does not have to read the old number first.

## Step 6 — Let `start` set them

**Where:** `src/cartographer/state.py` — edit to an existing file.
**Why this change exists:** every key needs a first value, and the limits need defaults.

**Add this code** in place of `start`:

    def start(root: pathlib.Path, max_turns: int, max_passes: int = 2, max_calls: int = 24) -> Scan:
        return {
            "root": str(root.resolve()),
            "max_turns": max_turns,
            "max_passes": max_passes,
            "max_calls": max_calls,
            "transcript": [],
            "visited": [],
            "symbols": [],
            "asked": [],
            "passes": 0,
            "calls": 0,
            "digest": "",
            "questions": [],
            "repo_map": None,
        }

**What each part does:** two trips back and 24 requests are the defaults. The counters start at zero.

**Check it:** `uv run python -c "import pathlib; from cartographer.state import start; print(start(pathlib.Path('.'), 4)['max_passes'])"`
prints `2`.

## Step 7 — Count each trip

**Where:** `src/cartographer/graph.py` — edit to an existing file.
**Why this change exists:** the node that is the trip back is the one that should count it.

**Add this code** in place of `expand_context`:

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

**What each part does:** only the last key is new. `"passes": 1` is added to the count by the rule from step 5.

## Step 8 — Two limits in the router, and a count of requests

**Where:** `src/cartographer/graph.py` — edit to an existing file.
**Why this change exists:** this is what stops the loop.

Import `Callable` from `collections.abc` and `METER` from `cartographer.budget`. Replace `route_after_synthesis`, and
add `metered` below it.

**Add this code:**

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

**What each part does:**

- Nothing open is checked first, so a scan that settles its last question on its last trip is `done`.
- If either limit is reached, it is `exhausted`. Otherwise it goes back.
- The router still reads only the state, so you can test it with a dictionary.
- `METER` counts every request in the process. `metered` wraps a node and reports the difference: the count after,
  minus the count before. A total would give a second scan the first one's requests.
- It returns `Any`, because LangGraph's type for a node is stricter than `Callable`.

**Check it:** the tests in step 12.

## Step 9 — Point the edge back

**Where:** `src/cartographer/graph.py` — edit to an existing file.
**Why this change exists:** this is the loop.

**Add this code** in place of the `BUILDER` block:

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

**What each part does:**

- The three nodes that call the model are wrapped in `metered`. `digest` is not, because it calls no model.
- `"exhausted": END` is a second label for the same destination. It records why the run ended.
- `BUILDER.add_edge("expand", "digest")` replaces the edge to `END`. It goes to `digest` and not to `synthesise`, so
  the new reading gets into the notes the map is written from.

**Check it:** `grep -n 'add_edge("expand"' src/cartographer/graph.py` shows `digest` only.

## Step 10 — The framework's limit, as an alarm

**Where:** `src/cartographer/graph.py` — edit to an existing file.
**Why this change exists:** if your own limits are broken, something still has to stop the run.

**Add this code** in place of `map_repo`:

    def backstop(max_passes: int) -> int:
        return 8 + 4 * max_passes

    def map_repo(root: pathlib.Path, max_turns: int = 14) -> RepoMap:
        first = start(root, max_turns)
        return finished(SCAN.invoke(first, {"recursion_limit": backstop(first["max_passes"])}))

**What each part does:**

- `backstop(max_passes)` allows more steps than a correct run can use. Two trips take 9 steps, and this gives 16.
- `{"recursion_limit": ...}` is the second argument of `invoke`. LangGraph counts steps, and a trip here is three.

## Step 11 — Show the counters, and why it stopped

**Where:** `src/cartographer/graph.py` — edit to an existing file.
**Why this change exists:** you should be able to see the loop, and the reason it ended.

`summary` gets the two counters at the front. Replace it and `main`.

**Add this code:**

    def summary(state: Scan) -> str:
        return (
            f"pass {state['passes']}  calls {state['calls']:3}  "
            f"messages {len(state['transcript']):3}  visited {len(state['visited']):3}  "
            f"symbols {len(state['symbols']):3}  open {len(state['questions']):2}  "
            f"asked {len(state['asked']):2}"
        )

    def main() -> None:
        root = mapper.opening("cartographer.graph")

        first = start(root, 14)
        final = first
        item: Any
        for mode, item in SCAN.stream(
            first,
            {"recursion_limit": backstop(first["max_passes"])},
            stream_mode=["updates", "values"],
        ):
            if mode == "updates":
                for node, wrote in item.items():
                    print(f"node       {node} wrote {sorted(wrote)}", file=sys.stderr)
            else:
                final = item
                print(f"state      {summary(final)}", file=sys.stderr)
        print(
            f"stopped    {route_after_synthesis(final)}, {len(final['questions'])} still open",
            file=sys.stderr,
        )
        mapper.save(root, finished(final))

**What each part does:**

- `main` passes the framework limit to `stream` too.
- The `stopped` line asks the router once more about the final state, so it prints the same label the graph used.

**Check it:** `uv run python -m cartographer.graph` prints the usage line.

## Step 12 — Update the shared test helpers

**Where:** `tests/test_graph.py` and `tests/test_routing.py` — edit.
**Why this change exists:** the scripted model must count its calls as the real one does, and a second look is now
followed by a second map.

In `install`, add this line just before the `return` in `fake_post`, and import `METER` from `cartographer.budget`:

    METER.record({})

In `tests/test_routing.py`, `follow_up` becomes `second_look` and ends with a map. Rename its uses as well.

**Add this code:**

    OPEN = "README.md:190 BaseCommand - the unit every command decorator eventually produces"
    UNREAD_MAP = {"content": json.dumps(asdict(map_naming("README.md")))}
    UNREAD_TURNS = TURNS[:-1] + [UNREAD_MAP]

    def second_look(path: str) -> list[dict[str, Any]]:
        arguments = json.dumps({"path": path, "start": 1, "end": 1})
        return [
            {"content": None, "tool_calls": [call_of("call_3", "read_file", arguments)]},
            {"content": "checked"},
            UNREAD_MAP,
        ]

**What each part does:**

- `UNREAD_MAP` is the scripted map that names `README.md`. It is served after each second look.
- In the test for the way back, the nodes after the first three are now `expand`, `digest`, `synthesise`.
- In the test where the follow-up reads the wrong file, pass `max_passes=1`, so that one second look is enough.

**Check it:** `uv run pytest -q` passes.

## Step 13 — Test the loop, and the loop without limits

**Where:** `tests/test_cycles.py` — new file.
**Why this file exists:** the endless case should happen here first, with a scripted model.

**Add this code:**

    import json
    import pathlib
    from dataclasses import asdict, replace
    from typing import Any

    import pytest
    from langgraph.errors import GraphRecursionError

    from cartographer import graph, records
    from test_graph import READ_MAP, TURNS, install
    from test_mapper import SAMPLE
    from test_routing import OPEN, UNREAD_TURNS, nodes_run, second_look

    def never_settles(passes: int) -> list[dict[str, Any]]:
        """The follow-up always opens the wrong file, so the same question comes back."""
        return UNREAD_TURNS + second_look("src/app.py") * passes

    def at(passes: int, calls: int, questions: list[str]) -> str:
        state = graph.start(pathlib.Path("."), 4, max_passes=2, max_calls=24)
        state.update({"passes": passes, "calls": calls, "questions": questions})
        return graph.route_after_synthesis(state)

    @pytest.mark.parametrize(
        ("passes", "calls", "label"),
        [(1, 23, "expand"), (2, 6, "exhausted"), (0, 24, "exhausted")],
    )
    def test_an_open_question_goes_back_only_while_both_limits_hold(
        passes: int, calls: int, label: str
    ) -> None:
        assert at(passes, calls, [OPEN]) == label

    def test_a_scan_with_nothing_open_is_done_even_when_both_limits_are_spent() -> None:
        assert at(2, 24, []) == "done"

    def test_without_the_limits_only_the_framework_stops_the_loop_and_there_is_no_map(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        sent = install(monkeypatch, turns=never_settles(50))
        endless = graph.start(repo, 4, max_passes=10**9, max_calls=10**9)

        with pytest.raises(GraphRecursionError):
            graph.SCAN.invoke(endless, {"recursion_limit": 60})

        assert len(sent) == len(TURNS) + 19 * 3

    def test_the_pass_limit_stops_the_same_loop_and_keeps_the_map(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        install(monkeypatch, turns=never_settles(50))

        nodes = nodes_run(repo)

        assert nodes == ["explore", "digest", "synthesise"] + ["expand", "digest", "synthesise"] * 2
        assert len(nodes) < graph.backstop(2)

    def test_the_call_limit_stops_a_scan_that_still_has_passes_left(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        sent = install(monkeypatch, turns=never_settles(50))

        final = graph.SCAN.invoke(graph.start(repo, 4, max_passes=9, max_calls=7))

        assert (final["passes"], final["calls"], len(sent)) == (1, 7, 7)
        assert final["repo_map"].key_symbols

    def test_each_scan_counts_only_its_own_calls(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        for _ in range(2):
            sent = install(monkeypatch, turns=never_settles(2))
            final = graph.SCAN.invoke(graph.start(repo, 4))

            assert final["calls"] == len(sent) == len(TURNS) + 2 * 3

    def test_the_second_map_replaces_the_first_and_can_settle_the_question(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        corrected = {"content": json.dumps(asdict(READ_MAP))}
        install(monkeypatch, turns=UNREAD_TURNS + second_look("README.md")[:-1] + [corrected])

        final = graph.SCAN.invoke(graph.start(repo, 4))

        assert final["repo_map"] == READ_MAP
        assert final["questions"] == []
        assert final["passes"] == 1

    def test_every_map_request_carries_everything_read_so_far(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        sent = install(monkeypatch, turns=never_settles(2))

        graph.SCAN.invoke(graph.start(repo, 4))

        maps = [messages[1]["content"] for messages, keywords in sent if "response_format" in keywords]
        assert [text.count("--- read_file(") for text in maps] == [1, 2, 3]

    def test_the_model_is_asked_for_a_limited_number_of_findings() -> None:
        assert f"At most {records.MAX_FINDINGS}" in records.MAP_INSTRUCTION
        assert records.MAP_SCHEMA["properties"]["findings"]["maxItems"] == records.MAX_FINDINGS

    def test_a_map_with_too_many_findings_is_still_accepted() -> None:
        crowded = replace(SAMPLE, findings=SAMPLE.findings[:1] * (records.MAX_FINDINGS + 1))

        assert records.parse_map(json.dumps(asdict(crowded))) == crowded

**What each part does:**

- `never_settles(passes)` is the endless case. The second look opens `src/app.py`, but the question is about
  `README.md`, so it comes back every time.
- `at(...)` builds a state with the given counters and asks the router.
- The first two tests are the router alone: each limit, and `done` before `exhausted`.
- **`test_without_the_limits_...`** sets both limits out of reach. LangGraph stops it at 60 steps with an error. The
  opening takes 3 steps, so that is 19 trips, with 3 requests each.
- **`test_the_pass_limit_...`** runs the same script with the normal limits. It stops after two trips, on a map.
- **`test_the_call_limit_...`** allows nine trips but only seven requests. It stops after one.
- **`test_each_scan_counts_only_its_own_calls`** runs two scans in one process.
- **`test_the_second_map_...`** checks that the new map replaces the old one.
- **`test_every_map_request_...`** counts the file reads in each map request: 1, then 2, then 3.
- The last two are about the limit on findings: it is asked for in both places, and a longer list is still accepted.

**Check it:**

    uv run pytest -q

Everything passes: 189 in the recorded build.

## Step 14 — Write `docs/cycles.md`

**Where:** `docs/cycles.md` — new file.
**Why this file exists:** it says what stops the loop, and what going back really changed.

This is the recorded build's version. Fill in the runs after step 17, with your own results. In `docs/routing.md`, change
the first sentence to say that the graph now loops, and link here.

**Add this code:**

    # The loop, and what stops it

        START -> explore -> digest -> synthesise -> END      label "done" or "exhausted"
                              ^            |
                              +-- expand <-+                 label "expand"

    After the follow-up reads the files the map named, the digest is built again from everything read so far, and the
    map is written again.

    Docs: https://docs.langchain.com/oss/python/langgraph/errors/GRAPH_RECURSION_LIMIT

    ## What is checked after each map

    | Check | Who controls it | Result |
    |---|---|---|
    | `questions` is empty | the map, which the model writes | `done` |
    | `passes >= max_passes` (2) | the graph counts | `exhausted` |
    | `calls >= max_calls` (24) | the graph counts | `exhausted` |
    | `recursion_limit` | LangGraph counts steps | an error, and no map from `invoke` |

    - The first check comes first, so a scan that settles its last question on its last pass is `done`.
    - The call limit is checked before a pass starts. A pass that has started is finished, so a scan can go over 24 by
      up to one pass.
    - `calls` is the sum of what each node spent, so a second scan in the same process starts from zero.
    - `backstop` sets the recursion limit to 16 for two passes. The longest allowed scan takes 9 steps. If this limit
      is ever hit, one of the other two is broken.

    ## A loop that never ends, caused on purpose

    `tests/test_cycles.py` scripts a model whose follow-up always opens the wrong file, so the same question comes back
    every time. With both limits set far out of reach, only LangGraph stops it, and `invoke` raises
    `GraphRecursionError` instead of returning a map. With the normal limits the same script stops after two passes and
    keeps the map.

    On `langgraph` 1.3.6 the built-in limit is 10,007 steps. A pass here is three steps, so that would be more than 3,300
    passes. This is arithmetic. Nobody ran it.

    No real run has needed the limits yet. Both runs below stopped as `done` after one pass.

    ## Long maps

    One scan of click on Day 17 failed because its map did not fit in 8,192 tokens. The first idea was to limit the number
    of symbols. The saved reply showed something else: 24 symbols took about 4,100 characters, and 124 findings took
    more than 22,000 before the text was cut off.

    So the map may now list at most 20 findings. The limit is in the instruction and in the response schema
    (`maxItems`). It is a request to the model and the provider. A longer list is still accepted, because rejecting it
    would only cost another long reply.

    The same notes were sent again with the new limit: 27 symbols, 20 findings, 3,276 tokens, finished in one request.

    ## Real runs

    31 December 2026, click `8.5.0`, `nvidia/nemotron-3.5-super-vl:free`, `CARTOGRAPHER_MAX_TOKENS=8192`. The three runs were planned
    first, and none was repeated. Names and lines were compared with click's syntax tree.

    | | Requests | Tokens in | Stopped |
    |---|---|---|---|
    | The map request that failed on Day 17 | 1 | 45,269 | finished |
    | The loop, from the map saved on Day 16 | 6 | 74,856 | `done` after 1 pass |
    | A fresh scan | 20 | 402,547 | `done` after 1 pass |

    ### Did going back correct the map?

    Day 17's follow-up found three names in the Day 16 map with a `click.` prefix that the files do not have, and two of
    them with a wrong line. In the map written again:

    | | Day 16 map | Written again |
    |---|---|---|
    | `echo` | `click.echo`, line 70 | `click.echo`, line **252**, correct |
    | `get_current_context` | `click.get_current_context`, line 42 | `click.get_current_context`, line **20**, correct |
    | `prompt` | `click.prompt`, line 138 | `click.prompt`, line 168, correct |
    | Symbols with a wrong line | 4 of 35 | 1 of 30 |
    | Names with the prefix | 7 of 35 | **30 of 30** |

    The lines were corrected. The names were not: the prefix spread to every symbol. `click.echo` is how a user of the
    library writes it, but `read_python_symbol` cannot find that name in the file.

    ### The fresh scan

    The first map named 34 symbols, 12 of them in three files that had not been read. All 34 names and lines were already
    right. The second map named 37 symbols, all in files that had been read, and put the prefix on 4 of them.

    So the loop did its job, which is to read every file the map names. By this check it did not make that map more
    accurate. The way back cost 4 of the 20 requests.

    ## What a pass costs

    Each map request carries everything read so far. In the fresh scan the first one was 39,277 tokens and the second
    45,545.

    As arithmetic: if every pass read as much as the first exploration, the map requests would cost 1, then 2, then 3
    units, which is `N(N+1)/2` units for N maps. In these runs a follow-up read far less than that, so the growth was
    small.

    ## Known gap

    `symbols` in the state keeps every symbol from every map, so names from an earlier map stay in it. The saved map is
    `repo_map`, which holds only the last one.

**What each part does:**

- **What is checked** says who controls each number.
- **Long maps** has the evidence for limiting findings and not symbols.
- **Real runs** compares every name and line with the source, including what got worse.
- **What a pass costs** keeps the measurement and the arithmetic apart.

**Check it:** every number in the file is one you saw in your own output.

## Step 16 — Lint, types, tests

**Where:** the repo root, `~/workspace/personal/cartographer`
**Why this step exists:** the project's three quality gates, the same ones CI runs on every push.

**Run this:**

    uv run ruff check . && uv run ruff format .
    uv run mypy src
    uv run pytest -q

**What each part does:**

- `uv run ruff check .` lints every Python file in the repo, tests included; `&& uv run ruff format .`
  then reformats them, only if the lint passed.
- `uv run mypy src` type-checks the package under `src/`.
- `uv run pytest -q` runs the whole suite; `-q` keeps the output to one line of dots plus a summary.

**Check it:**

All three come back clean. `mypy` will accept `route_after_synthesis` returning `str`. If you
tightened it to `Literal["expand", "done"]` on Day 17, remember to add `"exhausted"` — a label missing
from `path_map` is a runtime failure at the moment the branch is taken, which on a data-dependent
branch might be the tenth run rather than the first.

## Step 17 — Run it on a real repository

**Where:** the repository root, with the click target from day 00.
**Why this step exists:** only a real run shows whether going back helps. Decide how many runs you will do before you
start, and keep every result. At most 36 requests for one scan.

**Run this:**

    export CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"
    export CARTOGRAPHER_MAX_TOKENS=8192
    read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k

    uv run python -m cartographer.graph "$CARTOGRAPHER_TARGET"

**What each part does:** the exports set the folder the tools may read, a higher reply cap, and the key, which is
never shown. The last line runs the scan.

**Check it:** these are the `state` lines of the recorded fresh scan. It went back once.

    state      pass 0  calls   0  messages   0  visited   0  symbols   0  open  0  asked  0
    state      pass 0  calls  15  messages  59  visited   5  symbols   0  open  0  asked  0
    state      pass 0  calls  15  messages  59  visited   5  symbols   0  open  0  asked  0
    state      pass 0  calls  16  messages  59  visited   5  symbols  34  open 12  asked 12
    state      pass 1  calls  19  messages  77  visited   8  symbols  34  open  0  asked 12
    state      pass 1  calls  19  messages  77  visited   8  symbols  34  open  0  asked 12
    state      pass 1  calls  20  messages  77  visited   8  symbols  45  open  0  asked 12

It ended as `done`, with nothing open. Yours may not go back at all, or may end as `exhausted`.

Then open five symbols from your map in the source, and check the name and the line. `symbols  45` counts names from
both maps. The saved map has only the last one, which was 37.

## Step 18 — Commit, merge and tag the day

**Where:** the repository root.
**Why this step exists:** one branch per day, merged the same day, so every day is one diff you
can read back later.

Before you commit, read your own diff with `git diff` and look for a bound that depends on the
model. Any exit condition whose only input is something the model chose to say is not a bound — it
is a hope. `questions` being empty is a legitimate *success* condition, and it is not allowed to be
the last one.

**Run this:**

    git add -A
    git commit -m "Day-18 | <your name> | Update. Follow-up pass loops back into synthesis under a pass and call budget"

Then bring the day onto your local `main` and tag it:

    git checkout main
    git merge day-18-bounded-cycle
    git tag day-18

**What each part does:**

- `git add -A` stages every change, including new and deleted files.
- `git commit -m "..."` records them as one commit, in the series' commit format from Day 00, Step 12; `Update` because it changes where the second look leads.
- `git checkout main` switches back to the main branch.
- `git merge day-18-bounded-cycle` brings today's commit onto `main`. Because `main` has not moved
  since you branched, git simply moves `main` forward to your commit (a **fast-forward**). If
  `main` already contains the branch, it prints `Already up to date.` and changes nothing.
- `git tag day-18` puts a local bookmark on the finished day, so `git diff day-17 day-18`
  shows exactly what today changed.

**Check it:**

    git log --oneline -1

The top commit is today's, with `tag: day-18` beside it, on `main`.

## Before you call it done

- `uv run pytest -q` green, with `tests/test_cycles.py` and the two updated files
- `docs/cycles.md` has your own runs, and what got worse as well as what got better
- `grep -n 'add_edge("expand"' src/cartographer/graph.py` shows `digest`, not `END`
- `route_after_synthesis` checks understanding before either budget
- `grep -n "METER" src/cartographer/graph.py` shows it read inside `metered`, never in the router
- you can explain why `calls` is a sum of what each node spent, not a copy of the meter's total
- a real run prints a `stopped` line with `done` or `exhausted`
- you can explain why `passes` needs `operator.add` rather than `state["passes"] + 1`
- you can say what the framework's recursion limit counts, and why it is not your bound
