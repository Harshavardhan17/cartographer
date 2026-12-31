# Day 17: The conditional edge that replaces your if

Dev notes for this day's post: [read the post](https://harshakatkam.dev/the-conditional-edge).
Step numbers follow the full build guide; steps only the repository owner needs, such as publishing to GitHub, are left out. New here? Start with [how to use these notes](README.md).

---

**Today's build:** the routing decision moves out of the node

The map can name a symbol in a file the scan never opened. Today the scan does something about it: one
conditional edge, one new node, and a follow-up pass that goes back and reads that file.

Yesterday's `questions` came from the findings the model marked as low confidence. In four real maps there were
104 findings and none was low, so a branch on that list would never run. Today `questions` changes to something
the code can check.

The interesting part is not the follow-up. It is where the *decision* to run it lives. Today it
goes in the wiring, as a function that takes a state and returns a label, and the whole point of
that arrangement is that you can call it with a dictionary and assert on the answer.

Three words carry the whole day, so here they are in plain terms before any code. A **node** is
one named step of the graph: a Python function that reads the shared state and returns the keys it
changed. An **edge** is an arrow from one node to the next. A **conditional edge** is an arrow
whose destination is chosen at run time, by a small function called a **router** that looks at the
state and returns a label saying where to go.

Time: about two and a half hours, including the three probes at the start.

## Where you are starting from

`~/workspace/personal/cartographer` on `main`, from yesterday:

- `src/cartographer/state.py` — `union`, `by_location`, `Scan`, `files_read`, `open_questions`, `start`.
- `src/cartographer/graph.py` — three nodes, `summary`, `BUILDER`, `SCAN`, `finished`, `map_repo`, `main`. The
  wiring is `START -> explore -> digest -> synthesise -> END`.
- `src/cartographer/mapper.py` — `TASK`, `evidence`, `synthesise`, `render`, `map_repo`, `opening`, `save`, `main`.
- `tests/test_graph.py` — `TURNS` and `install(...)`. `SAMPLE` is in `tests/test_mapper.py` and `call_of` in
  `tests/test_client.py`.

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
| `src/cartographer/state.py` | edited | `open_questions` now lists symbols in files that were never read |
| `src/cartographer/mapper.py` | edited | gains the `FOLLOW_UP` prompt for the second pass |
| `src/cartographer/graph.py` | edited | gains the `expand` node, the router, and the conditional edge |
| `tests/test_routing.py` | new | tests the router alone, and both paths of the graph |
| `tests/test_graph.py`, `tests/test_state.py` | edited | the scripted map names a file that was read; one test changes with `open_questions` |
| `docs/routing.md` | new | the decision, the runs, and what your version does |

## Commands and tools today

| Command | What it does |
|---|---|
| `echo "$CARTOGRAPHER_TARGET"` | Readiness check, part one: prints the path of the pinned click checkout |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Readiness check, part two: prints the target's commit, which must be click `8.5.0`'s |
| `cd ~/workspace/personal/cartographer` | Moves you into the project |
| `git checkout main` | Switches to the main branch, which holds every finished day |
| `git checkout -b day-17-conditional-edge` | Creates today's branch and switches to it |
| `git branch --show-current` | Prints the branch you are on |
| `uv run python -c "..."` | Runs a few lines of Python inside the project's environment: the routing probes, and each step's quick check |
| `uv run pytest -q` | Runs the whole test suite quietly |
| `grep -n "add_edge(\"synthesise\"" src/cartographer/graph.py` | Searches `graph.py` for a static edge out of `synthesise`; it must find none |
| `uv run pytest -q tests/test_routing.py` | Runs only the new routing tests |
| `uv run ruff check . && uv run ruff format .` | Lints every file, then reformats them if the lint passed |
| `uv run mypy src` | Type-checks the package in strict mode |
| `export CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"` | Points the file tools' default sandbox at the click checkout, for this shell |
| `read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k` | Asks for your API key without echoing it and exports it for this shell only (zsh syntax) |
| `export CARTOGRAPHER_MAX_TOKENS=8192` | Raises the reply cap for this shell |
| `uv run python -m cartographer.graph "$CARTOGRAPHER_TARGET"` | Maps click; an extra `node` and `state` line means the follow-up ran |
| `git add -A` | Stages every change, new files included |
| `git commit -m "..."` | Records the staged changes as one commit |
| `git merge day-17-conditional-edge` | Brings today's branch onto `main` (run after `git checkout main`) |
| `git tag day-17` | Puts a local bookmark on the finished day |
| `git log --oneline -1` | Shows the newest commit, with its tag |
| `grep -rn "then=" src/ tests/` | Searches the code and tests for the removed `then=` argument; it must find nothing |

New tools today: none

## Step 1 — Start a branch for today

**Where:** the repository root, `~/workspace/personal/cartographer`.
**Why this step exists:** every day gets its own branch, merged the same day, so the history reads
as one change per day.

**Run this:**

    cd ~/workspace/personal/cartographer
    git checkout main
    git checkout -b day-17-conditional-edge

**What each part does:**

- `cd ~/workspace/personal/cartographer` moves you into the project, so every later command runs
  against it.
- `git checkout main` switches to the main branch, which holds every finished day, yesterday's
  included.
- `git checkout -b day-17-conditional-edge` creates a new branch with that name from there and switches
  to it. `-b` is "create, then switch".

**Check it:**

    git branch --show-current

It should print `day-17-conditional-edge`. If `git checkout main` complained about local changes,
you have uncommitted work from yesterday; commit it on yesterday's branch before going on.

## Step 2 — Probe (a): prove that `then=` is gone

**Where:** the repository root.
**Why this step exists:** you are about to write a conditional edge, and the version you installed
decides which arguments it takes — not the tutorial you read.

Older tutorials pass a `then=` argument to `add_conditional_edges` constantly. Before you write a
conditional edge of your own, find out what your installed version does with it. It is not a
deprecation warning:

**Run this:**

    uv run python -c "
    from typing_extensions import TypedDict
    from langgraph.graph import END, START, StateGraph

    class S(TypedDict):
        n: int

    b = StateGraph(S)
    b.add_node('a', lambda state: {'n': state['n']})
    b.add_node('b', lambda state: {'n': state['n']})
    b.add_edge(START, 'a')
    try:
        b.add_conditional_edges('a', lambda state: 'b', {'b': 'b'}, then='b')
    except TypeError as error:
        print('TypeError:', error)
    "

**What each part does:**

- `uv run python -c "..."` runs the quoted Python inside the project's virtual environment, so it
  uses the `langgraph` you installed and not some other copy on your machine.
- `from typing_extensions import TypedDict` and the `langgraph.graph` import bring in the three
  things every graph needs: a way to declare the state's shape, the `StateGraph` builder, and the
  `START`/`END` sentinels (special markers meaning "where the run begins" and "where it stops").
- `class S(TypedDict): n: int` declares a throwaway state with one integer key. The real `Scan`
  would work too, but a one-key state keeps the probe about the API, not about the project.
- `b = StateGraph(S)` creates a builder for a graph over that state.
- The two `add_node` lines register nodes called `a` and `b`. Each is a `lambda` that returns `n`
  unchanged, because what the nodes do is irrelevant here.
- `b.add_edge(START, 'a')` gives the graph an entry point.
- Inside `try`, `add_conditional_edges('a', lambda state: 'b', {'b': 'b'}, then='b')` attaches a
  conditional edge to `a`: the router always returns the label `'b'`, the dictionary maps label
  `'b'` to node `b`, and `then='b'` is the old argument under test.
- `except TypeError as error: print('TypeError:', error)` catches the failure and prints its
  message, so the probe shows you the exact text instead of a traceback.

**Check it:**

You should see one line starting `TypeError:` and naming `then` as an unexpected keyword argument.
The current signature is `add_conditional_edges(source, path, path_map=None)`. Three parameters,
and `then` is not one of them. If nothing prints, your version still accepts `then=`; write down
the version you have, because this day was checked on `langgraph` 1.3.6. Save the
output for `docs/routing.md` in step 17.

## Step 3 — Probe (b): a static edge and a `Command` on the same node

**Where:** the repository root.
**Why this step exists:** it shows a routing trap that raises no error.

There is a second way to route in LangGraph: a node can return a `Command`, an object that carries
both a state update and the name of the node to go to next. This probe shows what happens when such a node also has a normal edge.

**Run this:**

    uv run python -c "
    import operator
    from typing import Annotated, Literal
    from typing_extensions import TypedDict
    from langgraph.graph import END, START, StateGraph
    from langgraph.types import Command

    class S(TypedDict):
        seen: Annotated[list[str], operator.add]

    def chooser(state) -> Command[Literal['left']]:
        return Command(update={'seen': ['chooser']}, goto='left')

    b = StateGraph(S)
    b.add_node('chooser', chooser)
    b.add_node('left', lambda state: {'seen': ['left']})
    b.add_node('right', lambda state: {'seen': ['right']})
    b.add_edge(START, 'chooser')
    b.add_edge('chooser', 'right')
    b.add_edge('left', END)
    b.add_edge('right', END)
    print(b.compile().invoke({'seen': []}))
    "

**What each part does:**

- `import operator` and `Annotated` set up a **reducer**: a function that decides how a node's
  write is merged into what the state already holds. `seen: Annotated[list[str], operator.add]`
  says "append each node's list to the existing one", so the final `seen` is a record of every
  node that ran, in order.
- `Literal` and `from langgraph.types import Command` bring in the routing object and the type
  used to declare where it may go.
- `def chooser(state) -> Command[Literal['left']]` is a node that returns a `Command` instead of a
  dictionary. `Command(update={'seen': ['chooser']}, goto='left')` means "record that I ran, then
  go to `left`".
- The three `add_node` lines register `chooser` plus two leaf nodes that each record their own
  name.
- `add_edge(START, 'chooser')` is the entry point. `add_edge('chooser', 'right')` is the deliberate
  mistake: a **static edge** (an ordinary, always-taken arrow) out of the same node that also
  returns a `Command`.
- The last two `add_edge` lines send both leaves to `END`.
- `b.compile().invoke({'seen': []})` turns the builder into a runnable graph, runs it once from an
  empty `seen`, and prints the final state.

**Check it:**

`seen` should contain `chooser`, `left` **and** `right`. `Command` adds a *dynamic* edge. It does
not remove the static one you declared, so both fire. Record what you actually saw; if your
version behaves differently, that observation is the thing worth keeping, not this paragraph.

## Step 4 — Probe (c): the same graph with the static edge deleted

**Where:** the repository root.
**Why this step exists:** it shows the fix for probe (b), and what the `Command[Literal[...]]`
annotation is for.

**Run this:**

    uv run python -c "
    import operator
    from typing import Annotated, Literal
    from typing_extensions import TypedDict
    from langgraph.graph import END, START, StateGraph
    from langgraph.types import Command

    class S(TypedDict):
        seen: Annotated[list[str], operator.add]

    def chooser(state) -> Command[Literal['left', 'right']]:
        return Command(update={'seen': ['chooser']}, goto='left')

    b = StateGraph(S)
    b.add_node('chooser', chooser)
    b.add_node('left', lambda state: {'seen': ['left']})
    b.add_node('right', lambda state: {'seen': ['right']})
    b.add_edge(START, 'chooser')
    b.add_edge('left', END)
    b.add_edge('right', END)
    print(b.compile().invoke({'seen': []}))
    "

**What each part does:**

It is probe (b) with two differences. The line `b.add_edge('chooser', 'right')` is gone, so
`chooser` has no static outgoing edge at all. And the annotation widens to
`Command[Literal['left', 'right']]`, listing every node `chooser` is allowed to reach.

The annotation tells LangGraph which arrows to draw. On `1.3.6` the run goes to the right node without it, but
`get_graph()` then shows `chooser` leading to `END`. Keep the annotation, so that the drawing is right.

**Check it:**

`seen` should now be `chooser` then `left`, and no `right`. Put all three probe outputs into
`docs/routing.md` in step 17.

## Step 5 — Change what counts as an open question

**Where:** `src/cartographer/state.py` — edit to an existing file.
**Why this change exists:** the branch needs a list that is sometimes empty and sometimes not. The model's
confidence was always high. Whether a file was read is a fact the code already has.

Replace the whole `open_questions` function.

**Add this code:**

    def open_questions(repo_map: RepoMap, visited: list[str]) -> list[str]:
        read = {pathlib.PurePosixPath(path) for path in visited}
        return [
            f"{found.file}:{found.line} {found.name} - {found.role}"
            for found in repo_map.key_symbols
            if pathlib.PurePosixPath(found.file) not in read
        ]

**What each part does:**

- It takes the map and the list of files that were read.
- `read` holds those paths as `PurePosixPath` values, so `./src/a.py` and `src/a.py` count as the same file. A pure
  path is only text; it does not touch the disk.
- It returns one line for each symbol whose file is not in that set: the file, the line, the name and the role.
- It is a check on files, not on lines. A file counts as read even if only a part of it was.

In `graph.py`, `synthesise_map` must pass the second argument:

    questions = open_questions(produced, state["visited"])

**Check it:** run the tests in step 16. Until then `tests/test_state.py` fails, because its test still expects the
old meaning.

## Step 6 — Add the follow-up prompt to `mapper.py`

**Where:** `src/cartographer/mapper.py` — edit: add below `TASK`.
**Why this change exists:** a new prompt belongs beside the one it follows up.

**Add this code:**

    FOLLOW_UP = """A map of this repository names the symbols below, but nobody opened the files
    they are in. Check them.

    Read each symbol where the map says it is. Say whether its name, its line and its
    description match the code, and quote the line that shows it. If it is not there, say so.

    Check only these. Do not map the rest of the repository again.

    {questions}
    """

**What each part does:**

- The first paragraph says what is wrong: the map names these symbols, and nobody opened the files.
- The second says what to check: the name, the line and the description, with a quote as proof.
- "Check only these" keeps it from exploring the whole repository again.
- `{questions}` is filled by the node in step 7, one symbol on each line.

**Check it:**

    uv run python -c "from cartographer import mapper; print(mapper.FOLLOW_UP.format(questions='- x'))"

You should see the prompt with `- x` on its last line.

## Step 7 — Add the `expand` node to `graph.py`

**Where:** `src/cartographer/graph.py` — edit to an existing file.
**Why this change exists:** a new step of the scan is a new node here.

Add `union` to the import from `cartographer.state`, and add this below `synthesise_map`.

**Add this code:**

    def expand_context(state: Scan) -> dict[str, Any]:
        tools.set_sandbox(pathlib.Path(state["root"]))
        task = mapper.FOLLOW_UP.format(questions="\n".join(f"- {q}" for q in state["questions"]))
        messages = agent.explore(task, max_turns=state["max_turns"])
        read = files_read(messages)
        return {
            "transcript": messages,
            "visited": read,
            "questions": open_questions(finished(state), union(state["visited"], read)),
        }

**What each part does:**

- `tools.set_sandbox(...)` points the tools at the repository again. A node should not assume another one ran first.
- The prompt is filled with the open questions, one on each line.
- `agent.explore(...)` is the same loop the first pass uses, with the same turn budget.
- `transcript` and `visited` have merge rules, so this adds to them.
- `questions` has no rule, so it is replaced. It is worked out again from the same map and every file read so far.
  If the follow-up did not open a file, its symbols stay on the list.
- `finished(state)` gets the map out of the state, with an error if there is none.

`finished` now also receives a `Scan`, so change it to accept any mapping. Import `Mapping` from
`collections.abc` and replace the function:

    def finished(state: Mapping[str, object]) -> RepoMap:
        produced = state.get("repo_map")
        if not isinstance(produced, RepoMap):
            raise RuntimeError("the scan finished without producing a map")
        return produced

- `Mapping[str, object]` means "anything you can read by string key". `isinstance` then proves to `mypy` that the
  value is a `RepoMap`.

**Check it:** `uv run mypy src` is clean.

## Step 8 — Add the router

**Where:** `src/cartographer/graph.py` — edit to an existing file.
**Why this change exists:** the router is part of the wiring, so it lives beside the edges that use
it, not inside a node.

Add this function directly below `expand_context`:

**Add this code:**

    def route_after_synthesis(state: Scan) -> str:
        return "expand" if state["questions"] else "done"

**What each part does:**

- It takes the state and returns a string label. That is the whole contract of a router.
- `"expand" if state["questions"] else "done"` reads one key that `synthesise` has already
  written. If the list has something in it, go back and look. If it is empty, the scan is finished.

One line, no side effects, no model call, no writes. Every property worth having follows from
that: you can call it with a hand-built dictionary, the decision is reproducible, and the input to
the decision is visible in the state after the run.

**Check it:**

    uv run python -c "from cartographer import graph; print(graph.route_after_synthesis({'questions': ['x']}))"

It should print `expand`. Change `['x']` to `[]` and it should print `done`. That you can do this
at all, with no graph and no model, is the argument for the router being a function.

## Step 9 — Rewire the graph with a conditional edge

**Where:** `src/cartographer/graph.py` — edit to an existing file.
**Why this change exists:** the builder block is where the topology of the scan is declared.

Find the block that starts `BUILDER = StateGraph(Scan)` and ends `SCAN = BUILDER.compile()`, and
replace the whole block with the version below. **Make sure `BUILDER.add_edge("synthesise", END)`
is gone.** An old edge to `END` does not change the run, but it puts a wrong arrow in the drawing. An old edge to
any other node would run that node too, as in probe (b).

**Add this code:**

    BUILDER = StateGraph(Scan)
    BUILDER.add_node("explore", explore_repo)
    BUILDER.add_node("digest", digest_transcript)
    BUILDER.add_node("synthesise", synthesise_map)
    BUILDER.add_node("expand", expand_context)
    BUILDER.add_edge(START, "explore")
    BUILDER.add_edge("explore", "digest")
    BUILDER.add_edge("digest", "synthesise")
    BUILDER.add_conditional_edges(
        "synthesise",
        route_after_synthesis,
        {"expand": "expand", "done": END},
    )
    BUILDER.add_edge("expand", END)

    SCAN = BUILDER.compile()

**What each part does:**

- `BUILDER = StateGraph(Scan)` and the first three `add_node` lines are unchanged: the builder
  over the real schema and the three nodes from the start of the week.
- `BUILDER.add_node("expand", expand_context)` registers the new node under the canonical name
  `expand`.
- The three `add_edge` lines are the unchanged straight line `START -> explore -> digest ->
  synthesise`.
- `add_conditional_edges("synthesise", route_after_synthesis, {...})` says: when `synthesise`
  finishes, call `route_after_synthesis` on the state and go wherever its label points. The first
  argument is the `source`, the second is the `path` (the router).
- `{"expand": "expand", "done": END}` is the third argument, `path_map`: it maps each label the
  router can return to a real destination. `"expand"` goes to the node of that name; `"done"` goes
  to the `END` sentinel.
- `BUILDER.add_edge("expand", END)` ends the run after the follow-up pass. Nothing re-synthesises
  yet; that is a later change.
- `SCAN = BUILDER.compile()` validates the wiring and produces the runnable graph, at import, so a
  mistyped node name fails when the module loads.

`path_map` is optional. Without it the router has to return real destinations — `"expand"` or the
`END` sentinel — and that works. With it the router returns a label from a vocabulary you chose,
and the mapping from vocabulary to topology lives in the wiring where the rest of the topology
already is.

Prefer the labels. `"done"` says why the scan is stopping; `END` says where it goes. Those are
different facts, and the day a second reason to stop appears you will want two labels pointing at
the same destination, which node names cannot express.

Nothing else in the file changes. `main` already prints a `summary` line per step, and that is
enough to see the branch: when the follow-up runs you get an extra line, `messages` and `visited` grow, and
`open` goes down. Resist adding a `print` to the router. A router that logs is a
router with a side effect, and the reason the decision is trustworthy is that it has none.

**Check it:**

    grep -n "add_edge(\"synthesise\"" src/cartographer/graph.py

It should match nothing. Then `uv run python -c "import cartographer.graph"` should exit silently.
A label the router returns that is not in `path_map` is a `KeyError`, but only when that branch is taken.

## Step 10 — `tests/test_graph.py`: a scripted map that needs no follow-up

**Where:** `tests/test_graph.py` — edit to an existing file.
**Why this change exists:** `SAMPLE` names `src/click/core.py`, which the scripted exploration never reads. Every
test here would now take the new path. These tests are about the straight one.

Import `replace` from `dataclasses` and `RepoMap` from `cartographer.records`. Add this above `TURNS`.

**Add this code:**

    def map_naming(path: str) -> RepoMap:
        return replace(SAMPLE, key_symbols=[replace(SAMPLE.key_symbols[0], file=path)])

    READ_MAP = map_naming("src/app.py")

**What each part does:**

- `replace(...)` from `dataclasses` copies a record with one field changed. `map_naming(path)` is `SAMPLE` with its
  one symbol moved to `path`.
- `READ_MAP` names `src/app.py`, which the script does read. Use it instead of `SAMPLE` in `TURNS` and in this
  file's assertions.

Two assertions change. In the test about what the scan records, nothing is open now:

    assert final["questions"] == final["asked"] == []

In `test_both_commands_...`, the `state` line ends with `open  0  asked  0`.

**Check it:** in step 16.

## Step 11 — `tests/test_graph.py`: let `install` take a script

**Where:** `tests/test_graph.py` — edit to an existing file.
**Why this change exists:** the routing tests need longer scripts, and one `install` is enough for both files.

**Add this code** in place of the first lines of `install`:

    def install(
        monkeypatch: pytest.MonkeyPatch,
        fail_at: int | None = None,
        turns: list[dict[str, Any]] = TURNS,
    ) -> list[Any]:
        """Script the model. Request number fail_at raises once; every request is recorded."""
        remaining = list(turns)

**What each part does:** `turns` defaults to `TURNS`, so every existing call still works.

**Check it:** in step 16.

## Step 12 — `tests/test_state.py`: the new meaning

**Where:** `tests/test_state.py` — edit to an existing file.
**Why this change exists:** the old test expected low-confidence findings.

Replace the `open_questions` test.

**Add this code:**

    def test_open_questions_are_the_symbols_in_files_that_were_never_read() -> None:
        asked = (
            "src/click/core.py:190 BaseCommand - the unit every command decorator eventually produces"
        )

        assert open_questions(SAMPLE, ["src/click/types.py"]) == [asked]
        assert open_questions(SAMPLE, ["./src/click/core.py"]) == []

**What each part does:** the symbol in `core.py` is open when another file was read, and closed when `core.py` was,
even when the path is written with `./` in front.

**Check it:** `uv run pytest -q tests/test_state.py` passes.

## Step 13 — `tests/test_routing.py`: the scripts

**Where:** `tests/test_routing.py` — new file.
**Why this file exists:** it tests the decision alone, and then both paths of the real graph.

**Add this code:**

    import json
    import pathlib
    from dataclasses import asdict
    from typing import Any

    import pytest

    from cartographer import graph, tools
    from test_client import call_of
    from test_graph import TURNS, install, map_naming

    OPEN = "README.md:190 BaseCommand - the unit every command decorator eventually produces"
    UNREAD_TURNS = TURNS[:-1] + [{"content": json.dumps(asdict(map_naming("README.md")))}]

    def follow_up(path: str) -> list[dict[str, Any]]:
        arguments = json.dumps({"path": path, "start": 1, "end": 1})
        return [
            {"content": None, "tool_calls": [call_of("call_3", "read_file", arguments)]},
            {"content": "checked"},
        ]

    def nodes_run(root: pathlib.Path) -> list[str]:
        updates = graph.SCAN.stream(graph.start(root, 4), stream_mode="updates")
        return [node for update in updates for node in update]

**What each part does:**

- `OPEN` is the question `open_questions` makes for a map that names `README.md`.
- `UNREAD_TURNS` is the usual script, except that the map names a file the exploration did not read.
- `follow_up(path)` is a second exploration: read one file, then answer.
- `nodes_run(root)` runs the real graph and lists the nodes in the order they ran.

**Check it:** `uv run pytest -q tests/test_routing.py` reports `no tests ran`.

## Step 14 — `tests/test_routing.py`: the router alone

**Where:** `tests/test_routing.py` — edit; add at the end.
**Why this change exists:** this is what moving the `if` was for.

**Add this code:**

    @pytest.mark.parametrize(("questions", "label"), [([], "done"), ([OPEN], "expand")])
    def test_the_router_needs_only_a_dictionary(questions: list[str], label: str) -> None:
        state = graph.start(pathlib.Path("."), 4)
        state["questions"] = questions

        assert graph.route_after_synthesis(state) == label

**What each part does:** it sets one key and checks the label, once for each path. No model, no graph.

**Check it:** `2 passed`.

## Step 15 — `tests/test_routing.py`: both paths

**Where:** `tests/test_routing.py` — edit; add at the end.
**Why this change exists:** a correct router is no use if the edge goes to the wrong place, or the follow-up is asked
the wrong thing.

**Add this code:**

    def test_a_map_that_names_only_files_it_read_skips_the_follow_up(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        install(monkeypatch)

        assert nodes_run(repo) == ["explore", "digest", "synthesise"]

    def test_a_map_that_names_an_unread_file_goes_back_for_it(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        install(monkeypatch, turns=UNREAD_TURNS + follow_up("README.md"))

        assert nodes_run(repo) == ["explore", "digest", "synthesise", "expand"]

    def test_the_follow_up_adds_to_the_state_and_closes_what_it_read(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        install(monkeypatch, turns=UNREAD_TURNS + follow_up("README.md"))

        final = graph.SCAN.invoke(graph.start(repo, 4))

        assert [message["role"] for message in final["transcript"]].count("system") == 2
        assert final["visited"] == ["src/app.py", "README.md"]
        assert final["asked"] == [OPEN]
        assert final["questions"] == []

    def test_a_follow_up_that_reads_something_else_leaves_the_question_open(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        install(monkeypatch, turns=UNREAD_TURNS + follow_up("src/app.py"))

        final = graph.SCAN.invoke(graph.start(repo, 4))

        assert final["questions"] == [OPEN]

    def test_the_follow_up_is_asked_only_about_the_unread_symbols(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        both = map_naming("README.md")
        both.key_symbols.extend(map_naming("src/app.py").key_symbols)
        turns = TURNS[:-1] + [{"content": json.dumps(asdict(both))}] + follow_up("README.md")
        sent = install(monkeypatch, turns=turns)

        graph.SCAN.invoke(graph.start(repo, 4))

        task = sent[len(TURNS)][0][1]["content"]
        assert f"- {OPEN}" in task
        assert "src/app.py" not in task

    def test_the_follow_up_reads_the_scanned_repository_even_when_it_runs_first(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        install(monkeypatch, turns=follow_up("README.md"))
        monkeypatch.setattr(tools, "SANDBOX", (repo / "src").resolve())
        state = graph.start(repo, 4)
        state.update({"repo_map": map_naming("README.md"), "questions": [OPEN]})

        wrote = graph.expand_context(state)

        assert wrote["visited"] == ["README.md"]
        assert wrote["questions"] == []

**What each part does:**

- The first two check the node order for each path. The only difference between them is the file the map names.
- **`..._closes_what_it_read`** checks that the second pass is added to the first: two system messages, two files.
  `asked` still holds the question, and `questions` is empty.
- **`..._leaves_the_question_open`** has a follow-up that reads the wrong file. The question must stay.
- **`..._only_about_the_unread_symbols`** checks the prompt. It names the unread symbol and not the other one.
- **`..._even_when_it_runs_first`** calls the node by itself, with the tools pointed at another folder.

**Check it:** `8 passed`.

## Step 16 — Run everything

**Where:** the repository root.
**Why this step exists:** steps 5 to 12 changed what several tests expect.

**Run this:**

    uv run pytest -q

**What each part does:** it runs the whole suite. An `IndexError` from `pop` means the graph asked the model more
often than the script has answers for, which usually means a map took the other path.

**Check it:** everything passes: 177 in the recorded build.

## Step 17 — Write `docs/routing.md`

**Where:** `docs/routing.md` — new file.
**Why this file exists:** it says what the scan decides, on what, and what happened when it was tried.

This is the recorded build's version. Fill in the runs after step 20, with your own results.

**Add this code:**

    # Routing

    After the map is written, the graph either ends or goes back once to read more.

        START -> explore -> digest -> synthesise -> END            label "done"
                                                \-> expand -> END  label "expand"

    Docs: https://docs.langchain.com/oss/python/langgraph/graph-api

    ## The decision

    `route_after_synthesis` reads one key, `questions`, and returns a label. It writes nothing and calls no model.

    `questions` lists the symbols the map names in files the scan never read. That is worked out by comparing two
    lists, so no model has a say in it.

    It used to list the findings the model marked as low confidence. In four real maps the model marked 104 findings
    and none of them low, so a branch on confidence would never have run.

    What this does not catch: a file counts as read even if only a part of it was read, and a wrong claim about a
    file that was read is not noticed.

    ## What happened on real repositories

    31 December 2026, `nvidia/nemotron-3.5-super-vl:free`, `CARTOGRAPHER_MAX_TOKENS=8192`. The first two runs were planned before
    either was started, and neither was repeated.

    | Run | Result | Branch | Requests | Tokens in |
    |---|---|---|---|---|
    | httpx `0.28.1`, a full scan | 25 files read, 24 symbols named, all in files it had read | `done` | 12 | 618,565 |
    | click `8.5.0`, a full scan | **failed**: the map was cut off at 8,192 tokens, three times | never reached | 14 | 374,222 |
    | click, **from the map saved on Day 16** | 7 of 35 symbols were in 4 files nobody had read | `expand` | 5 | 21,240 |

    - **No fresh scan has taken the `expand` branch yet.** The third run is not a fresh scan. It put Day 16's saved map
      and file list into the graph right after `synthesise`, and let the router and the follow-up run for real.
    - The follow-up read all four files, and `questions` went from 7 to 0.
    - In the click scan, each repair attempt was cut off at the same limit. Repairing cannot shorten a map that is too
      long for the cap.

    ## What the follow-up found

    Checked against click's source:

    | The map said | The code says |
    |---|---|
    | `click.echo` at `utils.py:70` | `echo`, at line 252 |
    | `click.get_current_context` at `globals.py:42` | `get_current_context`, at line 20 |
    | `click.prompt` at `termui.py:138` | `prompt`. Line 138 is where its first overload starts |
    | four exceptions in `exceptions.py` | names and lines are right |

    The follow-up reported all of these. It also gave 31 as the right line for `get_current_context`, which is wrong. A
    second look finds mistakes and can make its own.

    **None of it reaches the map.** The follow-up's answer goes into the transcript, and nothing writes the map again.

    ## Observed with langgraph 1.3.6

    - `add_conditional_edges(source, path, path_map=None)`. Passing `then=` is a `TypeError`.
    - A label that is not in `path_map` is a `KeyError` when that branch is taken.
    - A node with a static edge to `right` that also returns `Command(goto="left")` runs both: `chooser`, `left`,
      `right`. A conditional edge next to a static edge does the same.
    - A leftover static edge to `END` next to a conditional edge changes nothing in the run. It does put a wrong arrow
      in the drawing.
    - A node that returns `Command` without the `Command[Literal[...]]` annotation still goes to the right place. Only
      the drawing is wrong: it shows an edge to `END`.

    ## Conditional edge or Command

    Use a conditional edge when the choice can be read from the state. Use `Command` when one node has to update the
    state and choose where to go in the same step. The docs say not to mix either with a static edge on one node.

**What each part does:**

- **The decision** says what is compared, why confidence was dropped, and what the check misses.
- **What happened** lists every run, the failed one too, and says which one started from a saved map.
- **What the follow-up found** was checked against click's source, including its own mistake.
- **Observed** is what the probes printed.

**Check it:** every number in the file is one you saw in your own output.

## Step 19 — Lint, types, tests

**Where:** the repository root.
**Why this step exists:** the project's three quality gates, the same ones CI runs on every push.

**Run this:**

    uv run ruff check . && uv run ruff format .
    uv run mypy src
    uv run pytest -q

**What each part does:**

- `uv run ruff check .` lints the whole project (`.` is the current directory); `&& uv run ruff
  format .` then reformats it, but only if the lint passed.
- `uv run mypy src` type-checks the source package.
- `uv run pytest -q` runs every test quietly (`-q` prints dots and a summary instead of one line
  per test).

`route_after_synthesis` returning a bare `str` will satisfy `mypy` and will also let a typo
through. If you want the stronger version, annotate it `-> Literal["expand", "done"]` and keep
`path_map` keys in sync by hand; there is no mechanism that checks a label against the map.

**Check it:** all three exit cleanly. A `ruff format` that changed files is fine; re-run
`ruff check` afterwards to be sure it is still clean.

## Step 20 — Try it on a real repository

**Where:** the repository root, with the click target from day 00 at `"$CARTOGRAPHER_TARGET"`.
**Why this step exists:** only a real run shows which path a real map takes. Decide how many runs you will do before
you start, and keep every result. At most 33 requests for one scan.

**Run this:**

    export CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"
    export CARTOGRAPHER_MAX_TOKENS=8192
    read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k

    uv run python -m cartographer.graph "$CARTOGRAPHER_TARGET"

**What each part does:**

- The exports set the folder the tools may read, a higher reply cap, and the key, which is never shown.
- The last line runs the graph.

**Check it:** look at the last `node` line. `synthesise` means the scan took the `done` path. `expand` means it went
back, and the `state` line after it shows `visited` going up and `open` going down.

In the recorded build, a scan of httpx took the `done` path. A scan of click failed, because its map was longer than
8,192 tokens. To see the other path, the build then put the map saved on Day 16 into the graph after `synthesise`:

    before   messages  85  visited   6  symbols  35  open  7  asked  7
    after    messages 106  visited  10  symbols  35  open  0  asked  7

`symbols` does not change, because nothing writes the map again.

## Step 21 — Commit, merge and tag the day

**Where:** the repository root.
**Why this step exists:** one branch per day, merged the same day, so every day is one diff you
can read back later.

Before you commit, read your own diff with `git diff` and look for one thing: anything inside
`route_after_synthesis` other than reading state and returning a label. A model call, a log line
or a write in there is the whole design undone, and it will not look wrong when you read it three
weeks from now.

**Run this:**

    git add -A
    git commit -m "Day-17 | <your name> | Add. One branch that goes back for files the map names but never read"

Then bring the day onto your local `main` and tag it:

    git checkout main
    git merge day-17-conditional-edge
    git tag day-17

**What each part does:**

- `git add -A` stages every change, including new and deleted files.
- `git commit -m "..."` records them as one commit, in the series' commit format from Day 00, Step 12; `Add` because the follow-up pass is new.
- `git checkout main` switches back to the main branch.
- `git merge day-17-conditional-edge` brings today's commit onto `main`. Because `main` has not moved
  since you branched, git simply moves `main` forward to your commit (a **fast-forward**). If
  `main` already contains the branch, it prints `Already up to date.` and changes nothing.
- `git tag day-17` puts a local bookmark on the finished day, so `git diff day-16 day-17`
  shows exactly what today changed.

**Check it:**

    git log --oneline -1

The top commit is today's, with `tag: day-17` beside it, on `main`.

## Before you call it done

- `uv run pytest -q` green, with both branch tests in `tests/test_routing.py` passing
- `docs/routing.md` has your own runs, including any that failed
- `grep -n "add_edge(\"synthesise\"" src/cartographer/graph.py` matches nothing
- `grep -rn "then=" src/ tests/` matches nothing
- `route_after_synthesis` contains no `print`, no assignment to state, and no call into `agent`
- you can state the rule for choosing `Command` over a conditional edge in one sentence
- you can say why the scan does not branch on the model's confidence
