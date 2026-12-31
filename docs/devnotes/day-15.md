# Day 15: Chains break. Why LangGraph exists

Dev notes for this day's post: [read the post](https://harshakatkam.dev/chains-break-why-langgraph).
Step numbers follow the full build guide; steps only the repository owner needs, such as publishing to GitHub, are left out. New here? Start with [how to use these notes](README.md).

---

**Today's build:** the same three steps, wired instead of called

Today the scan becomes a graph. Not a better scan: the *same* scan, sending byte-identical
requests, with the three steps declared as nodes and edges instead of called one after another.

The day is one new module of wiring, the test that proves the requests did not move, and one
experiment: break both versions at the same place on purpose, and count what it costs to finish.
The graph you commit today does nothing new. The experiment shows what it makes possible.

Four words you will meet in every step, in plain terms:

- A **graph** here is a program described as a set of steps plus the arrows between them,
  instead of as one function calling the next.
- A **node** is one of those steps. In LangGraph it is an ordinary Python function.
- An **edge** is an arrow: "when this node finishes, run that one".
- The **state** is one shared dictionary that every node reads from and writes to. It is the
  only way values travel between nodes.

Time: about two hours, most of it reading your installed version rather than typing.

## Where you are starting from

`~/workspace/personal/cartographer` on `main`, with yesterday's work merged and tagged `day-14`:

- `src/cartographer/agent.py` — `Message`, `post(messages, max_tokens, response_format, tools,
  tool_choice)`, `ask`, `prompt_tokens`, `turn`, `describe_file`, `explore(task, max_turns=12)`,
  `SYSTEM`, `EXPLORER`, `OUT_OF_TURNS`, `TRANSCRIPT`.
- `src/cartographer/mapper.py` — `MAPS`, `TASK`, `evidence`, `synthesise`, `render`,
  `map_repo(root, max_turns=14)`, `main`. Note its import line:
  `from cartographer.agent import Message, explore, post`.
- `src/cartographer/client.py` — `CHEAP`, `ASKER`, `function_schema`, `offered`, `attachment`,
  `invoke`, `answer`, `main`.
- `src/cartographer/server.py`, `trust.py`, `mrtr.py`, `revisions.py`, `tools.py`,
  `records.py`, `symbols.py`, `budget.py`, `config.py`, `probe.py`.
- `tests/conftest.py` with `APP`, `repo`, `checkout`, `add_commit`; fourteen test files, all
  offline.
- `docs/` — `mcp.md`, `mcp-primitives.md`, `tool-design.md`, `mrtr.md`, `security.md`,
  `measurements.md`, `sampling.md`, `week-two.md`, `reviews/`.
- Three known limitations, numbered 2, 6 and 10 in the README's list: one-shot runs, nothing carried
  between runs, and a control flow that is a straight line with no way back.

Those three limitations are today's premise. `mapper.map_repo` is three function calls:

    def map_repo(root: pathlib.Path, max_turns: int = 14) -> RepoMap:
        tools.set_sandbox(root)
        return synthesise(root.name, evidence(explore(TASK, max_turns=max_turns)))

Read it as a control-flow question rather than a style question. Where would you put a retry of
only the exploration? Where would a second pass over one file go? What would you resume from if
the process died between `explore` and `synthesise`? There is no answer to any of those, because
the composition operator is function application and function application has no seam.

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
| `pyproject.toml`, `uv.lock` | edited (by `uv add`) | record `langgraph` as a dependency, pinned below 2.0 |
| `src/cartographer/graph.py` | new | the scan's three steps declared as a LangGraph graph, plus a command-line entry point |
| `tests/test_graph.py` | new | offline tests proving the graph produces exactly what `mapper.map_repo` produces |
| `docs/graph.md` | new | what you installed, what the graph looks like, and what a failure costs |
| `src/cartographer/mapper.py` | edited | its `main` splits into `opening` and `save`, so both commands share them. `map_repo` is **not** touched |

## Commands and tools today

| Command | What it does |
|---|---|
| `echo "$CARTOGRAPHER_TARGET"` | Readiness check, part one: prints the path of the pinned click checkout |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Readiness check, part two: prints the commit the target is on, which must be click `8.5.0`'s |
| `cd ~/workspace/personal/cartographer` | Moves you into the project, so every later command acts on it |
| `git checkout main` | Switches to the main branch, which holds every finished day |
| `git checkout -b day-15-first-graph` | Creates today's branch and switches to it |
| `git branch --show-current` | Prints the branch you are on |
| `uv add "langgraph>=1.2,<2"` | Installs LangGraph into the project's environment and records it, with its version range, in `pyproject.toml` and `uv.lock` |
| `git diff --stat` | Lists which files changed and by how many lines, to confirm `uv add` wrote both files |
| `uv run python -c "..."` | Runs a few lines of Python inside the project's environment: the installed versions, `langgraph.graph.__all__`, the stream payload probe, and each step's quick check |
| `uv run python -m cartographer.graph` | Runs the new module's `main`; with no repository named it only prints its usage line |
| `uv run pytest -q` | Runs the whole test suite quietly, one character per test |
| `export CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"` | Points the file tools' default sandbox at the click checkout, for this shell |
| `read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k` | Asks for your API key without echoing it and exports it for this shell only (zsh syntax) |
| `export CARTOGRAPHER_MAX_TOKENS=8192` | Raises the reply cap for this shell, so a long map is not cut off |
| `uv run python -m cartographer.graph "$CARTOGRAPHER_TARGET"` | Maps click with the graph, printing one line per node as it finishes |
| `uv run python break_it.py "$CARTOGRAPHER_TARGET"` | Breaks the function and the graph on purpose, and counts what each needs to finish |
| `rm break_it.py` | Removes that script; it is an experiment, not part of the project |
| `uv run ruff check . && uv run ruff format .` | Lints every file, then reformats them if the lint passed |
| `uv run mypy src` | Type-checks the package in strict mode |
| `git add -A` | Stages every change, new files included |
| `git commit -m "..."` | Records the staged changes as one commit |
| `git merge day-15-first-graph` | Brings today's branch onto `main` (run after `git checkout main`) |
| `git tag day-15` | Puts a local bookmark on the finished day |
| `git log --oneline -1` | Shows the newest commit, with its tag |
| `git diff day-14 -- src/cartographer/mapper.py` | Shows what changed in `mapper.py` since yesterday's tag; `map_repo` must not be in it |

New tools today: [langgraph](TOOLS.md#langgraph)

## Step 1 — Start a branch for the day

**Where:** the repo root, `~/workspace/personal/cartographer`
**Why this step exists:** every day of the build lives on its own branch, so the day's change is
one diff you can read back on its own.

**Run this:**

    cd ~/workspace/personal/cartographer
    git checkout main
    git checkout -b day-15-first-graph

**What each part does:**

- `cd ~/workspace/personal/cartographer` moves you into the project. Every later command assumes
  you are here.
- `git checkout main` switches to the main branch, which holds every finished day, yesterday's
  included.
- `git checkout -b day-15-first-graph` creates a new branch called `day-15-first-graph` from
  there and switches to it. `-b` means "create it first".

**Check it:**

    git branch --show-current

It should print `day-15-first-graph`. If it prints `main`, the `-b` command failed — usually
because a branch with that name already exists from an earlier attempt.

## Step 2 — Install LangGraph, and know where its real docs are

**Where:** the repo root
**Why this step exists:** LangGraph is the one new library this week, and the place you read
about it matters as much as the install.

The documentation moved. Pages under `langchain-ai.github.io/langgraph` now redirect to the new site, so
older tutorials may link to a page that has changed since. The live places are:

- https://docs.langchain.com/oss/python/langgraph/overview
- https://reference.langchain.com/python/langgraph/

**Run this:**

    uv add "langgraph>=1.2,<2"

**What each part does:**

- `uv add` installs a package into the project's virtual environment *and* writes it into
  `pyproject.toml` and `uv.lock`, so anyone who clones the repo gets the same version.
- `"langgraph>=1.2,<2"` is a version range: at least 1.2, below 2. The quotes stop your shell
  reading `<` and `>` as file redirection.

The recorded build installed `1.3.6`. Adding it took `uv.lock` from 53 packages to 76. One of them is
`langsmith`, a tracing client; leave the `LANGSMITH_` variables unset if you do not want tracing.

**Check it:**

    git diff --stat

You should see `pyproject.toml` and `uv.lock` changed. If `uv.lock` did not change, the install
did not happen — read the error `uv add` printed.

## Step 3 — Write down what you actually installed

**Where:** the repo root
**Why this step exists:** this is the one library in the project whose names have moved, so the
version you have is a fact to record, not to remember. Both outputs go into `docs/graph.md` in
step 14.

**Run this:**

    uv run python -c "
    from importlib.metadata import version
    for name in ('langgraph', 'langgraph-checkpoint', 'langchain-core'):
        try:
            print(name, version(name))
        except Exception as error:
            print(name, 'not installed', error)
    "

    uv run python -c "
    import langgraph.graph as graph
    print(sorted(graph.__all__))
    "

**What each part does:**

- `uv run python -c "..."` runs a short Python program inside the project's environment. `-c`
  means "the program is this string" rather than a file.
- `from importlib.metadata import version` imports the standard-library function that reads an
  installed package's version number.
- The `for` loop asks for three packages: `langgraph` itself, `langgraph-checkpoint` (installed
  alongside it, and the home of the save-and-resume machinery later in the week), and
  `langchain-core` (a shared base it depends on).
- `try` / `except Exception as error` prints `not installed` instead of crashing if one of them is
  missing, so you still see the other two.
- The second program imports the `langgraph.graph` module under the short name `graph`, and
  prints its `__all__` — the list of names the module officially exports — sorted so the output
  is stable.

**Check it:** the first program prints three lines, each a package name and a version. The second
should print exactly six names: `END`, `MessageGraph`, `MessagesState`, `START`, `StateGraph`,
`add_messages`. If a tutorial you are following imports `Graph` or `CompiledGraph` from there, it
is describing an older version — both are gone.

Keep both outputs; they go into `docs/graph.md`. A version number in a document beats a version
number in your memory.

What else has moved, checked against `langgraph` 1.3.6 in December 2026:

- `Graph` and `CompiledGraph` raise `ImportError` from `langgraph.graph`.
- `AgentState` and `AgentStatePydantic` raise `ImportError` from `langgraph.prebuilt`. The migration guide
  points to `langchain.agents.AgentState`.
- `create_react_agent` still imports. The guide deprecates it in favour of `create_agent` from
  `langchain.agents`, where `prompt=` is `system_prompt=`.
- `add_conditional_edges(..., then=...)` is a `TypeError`. The signature is `(source, path, path_map=None)`.
- `StateGraph(config_schema=, input=, output=)` still work with a deprecation warning. The new names are
  `context_schema`, `input_schema` and `output_schema`.
- The guide says to remove `ValidationNode` and `MessageGraph`, but both still import. Build on neither.

## Step 4 — Create `graph.py` with its imports and the state schema

**Where:** `src/cartographer/graph.py` — new file
**Why this file exists:** it is the scan rebuilt as a graph. Notice what will *not* be in it: no
HTTP, no prompt, no schema, no parsing. Every line of work is a call into a function that already
existed and is already tested. This file is wiring.

Create the file and put this at the top:

**Add this code:**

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

**What each part does:**

- `pathlib` handles paths and `sys` gives access to stderr. `Any` is the type hint for "a value of any
  type", used in the nodes' return types.
- `from langgraph.graph import END, START, StateGraph` brings in the three LangGraph pieces the
  day needs. `StateGraph` is the builder you declare nodes and edges on. `START` and `END` are
  **sentinels** — special marker values that stand for "before the first node" and "after the
  last node", so you can draw edges from and to them.
- `from typing_extensions import TypedDict`. A **`TypedDict`** is a dictionary type with a fixed
  set of named keys, each with a declared type. It comes
  from `typing_extensions`, as in the documentation's examples. That package arrives with LangGraph.
- `from cartographer import agent, mapper, tools` imports the *modules*, not the names inside
  them. This is the same rule as the day `map_repo` went onto the server: import the module and a
  test can replace an attribute on it, import the name and the call site keeps its own private
  reference. It matters more here than it did there, because `mapper.py` binds `post` by name at
  import, and today's test has to know that.
- `from cartographer.agent import Message` is the one name imported directly. `Message` is a type
  (a message dictionary on the wire), only used in an annotation, so nothing ever needs to patch
  it.
- `RepoMap` is the typed map record from `records.py`.
- `class Scan(TypedDict)` is the **state schema**: every value that has to survive from one step
  to the next, named and typed. `root` is the repository path as a string, `max_turns` the
  exploration budget, `transcript` the list of messages exploration produced, `digest` the
  flattened evidence text built from that transcript, and `repo_map` the finished map — or `None`
  until synthesis has run, which is why its type is `RepoMap | None`.

A dataclass is the documented alternative when you want default values, and Pydantic when you need
validation. The docs prefer `TypedDict` or a dataclass for speed, and say that `create_agent` does not
accept Pydantic state.

**Check it:**

    uv run python -c "from cartographer.graph import Scan; print(sorted(Scan.__annotations__))"

It should print `['digest', 'max_turns', 'repo_map', 'root', 'transcript']`. An `ImportError`
naming `langgraph` means step 2 did not install it into this environment.

## Step 5 — Add the three nodes

**Where:** `src/cartographer/graph.py` — edit, add below the `Scan` class
**Why this change exists:** each node is one of the three calls `mapper.map_repo` makes, rewritten
to read its inputs from the state instead of from the call before it.

**Add this code:**

    def explore_repo(state: Scan) -> dict[str, Any]:
        tools.set_sandbox(pathlib.Path(state["root"]))
        return {"transcript": agent.explore(mapper.TASK, max_turns=state["max_turns"])}

    def digest_transcript(state: Scan) -> dict[str, Any]:
        return {"digest": mapper.evidence(state["transcript"])}

    def synthesise_map(state: Scan) -> dict[str, Any]:
        return {"repo_map": mapper.synthesise(pathlib.Path(state["root"]).name, state["digest"])}

**What each part does:**

- Every node has the same signature: it takes the current state (`state: Scan`) and returns a
  dictionary (`dict[str, Any]`).
- `explore_repo` first points the file tools at the repository named in the state —
  `tools.set_sandbox` is the function that sets the one directory the tools may read from — then
  runs the existing tool-calling loop, `agent.explore`, with the existing mapping task
  `mapper.TASK` and the turn budget from the state. It returns the message list under the key
  `transcript`.
- `digest_transcript` reads `transcript` out of the state and hands it to `mapper.evidence`, which
  flattens the tool calls and their results into one block of text. It returns that under
  `digest`.
- `synthesise_map` reads `root` (and keeps only the directory name with `.name`) and `digest`,
  hands both to `mapper.synthesise` — the call that turns the evidence into a typed `RepoMap` —
  and returns it under `repo_map`.

Three nodes, and each one is the same shape: read what it needs out of the state, return only
the keys it wrote. Returning a partial dictionary rather than the whole state is the contract —
the node says what changed and the graph merges it, which is why a node does not need to know
what any other node put there.

That shape is the seam the function version does not have. `digest_transcript` takes a
`transcript` from the state, so it does not care whether that transcript came from a fresh
exploration, from a previous run, or from a fixture. Nothing about that is true of
`evidence(explore(...))`.

**Check it:**

    uv run python -c "from cartographer import graph; print(graph.digest_transcript({'transcript': []}))"

You should see a dictionary with one key, `digest`, holding the evidence preamble text. That is a
node called by hand with a hand-built state — no graph, no model.

## Step 6 — Wire the nodes into a graph and compile it

**Where:** `src/cartographer/graph.py` — edit, add below the three nodes
**Why this change exists:** the nodes are just functions until something says which one runs first
and which follows which.

**Add this code:**

    BUILDER = StateGraph(Scan)
    BUILDER.add_node("explore", explore_repo)
    BUILDER.add_node("digest", digest_transcript)
    BUILDER.add_node("synthesise", synthesise_map)
    BUILDER.add_edge(START, "explore")
    BUILDER.add_edge("explore", "digest")
    BUILDER.add_edge("digest", "synthesise")
    BUILDER.add_edge("synthesise", END)

    SCAN = BUILDER.compile()

**What each part does:**

- `StateGraph(Scan)` creates a graph builder whose state has the shape of `Scan`.
- The three `add_node` lines register each function under a name. The names — `explore`,
  `digest`, `synthesise` — are the canonical node names for the rest of the series; the functions
  behind them carry longer descriptive names.
- The four `add_edge` lines draw the arrows: `START -> explore -> digest -> synthesise -> END`. The
  edge from `START` is required — a graph with no entry point has nothing to run.
- `BUILDER.compile()` turns the declaration into a runnable object. Compiling validates the
  wiring: there must be an edge from `START`, and every edge must join nodes that exist. Doing it at
  import means a mistyped name in an edge is a `ValueError` when the module loads.

Both objects are module-level constants with no annotation, so the types are inferred.

**Check it:**

    uv run python -c "from cartographer import graph; print(type(graph.SCAN).__name__)"

It prints the class name of the compiled graph, `CompiledStateGraph` on `1.3.6`.

## Step 7 — Add the initial-state constructor and `map_repo`

**Where:** `src/cartographer/graph.py` — edit, add below `SCAN = BUILDER.compile()`
**Why this change exists:** a graph needs a starting state, and the rest of the project needs a
function with the same signature as `mapper.map_repo` so the two can be compared.

**Add this code:**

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

**What each part does:**

- `start` builds the initial state with every key of `Scan` present. `root.resolve()` turns the
  path into an absolute one, and `str(...)` stores it as text. The three output keys start empty:
  an empty transcript, an empty digest, no map.
- `finished` reads the map out of a state. `state.get("repo_map")` gives `None` if the key is missing, and
  the `if` turns "no map" into a clear error instead of a `None` leaking out to the caller.
- `map_repo` runs the whole graph once with `SCAN.invoke(...)`. `invoke` takes the first state, runs every
  node in edge order and returns the final state, which goes straight to `finished`.

`start` exists as a function rather than a literal at every call site because the initial state
has to name every key in `Scan`, and a graph invoked with a key missing is a `KeyError` from
whichever node reads it first. One constructor, one place to update when the schema grows.

`map_repo` keeps the signature of the function it shadows — same parameters, same return type —
which is what lets a test run both and compare them.

**Check it:**

    uv run python -c "import pathlib; from cartographer import graph; print(graph.start(pathlib.Path('.'), 4))"

You should see the five keys, with `root` an absolute path to your repo.

## Step 8 — Add a command-line entry point that streams each step

**Where:** `src/cartographer/mapper.py` — edit; then `src/cartographer/graph.py` — edit, at the end
**Why this change exists:** so `python -m cartographer.graph REPO_ROOT` runs the graph and shows each node as it
finishes. The start and the end of that command are the same as the mapper's, so they move into two
functions that both commands call, instead of being copied.

In `mapper.py`, replace everything from `def main()` to the end of the file. Do not touch `map_repo`.

**Add this code** to `mapper.py`:

    def opening(module: str) -> pathlib.Path:
        if len(sys.argv) != 2:
            sys.exit(f"usage: python -m {module} REPO_ROOT")
        root = pathlib.Path(sys.argv[1]).resolve()
        if not root.is_dir():
            sys.exit(f"{root} is not a directory")

        files, characters = measure(root)
        print(f"repository {root}", file=sys.stderr)
        print(f"size       {files} source files, {characters} characters", file=sys.stderr)
        print(f"config     {SAMPLING}", file=sys.stderr)
        print(f"toolset    {', '.join(tools.advertised())}", file=sys.stderr)
        return root

    def save(root: pathlib.Path, repo_map: RepoMap) -> None:
        markdown = render(repo_map)

        MAPS.mkdir(exist_ok=True)
        MAPS.joinpath(f"{root.name}.md").write_text(markdown)
        MAPS.joinpath(f"{root.name}.json").write_text(json.dumps(asdict(repo_map), indent=2))

        print(markdown)
        print(f"wrote maps/{root.name}.md", file=sys.stderr)
        print(f"[meter] {METER}", file=sys.stderr)

    def main() -> None:
        root = opening("cartographer.mapper")
        save(root, map_repo(root))

    if __name__ == "__main__":
        main()

**What each part does:**

- `opening(module)` is the first half of the old `main`: check that there is one argument and that it is a
  directory, then print the run's header to stderr. `module` is only there so the usage line names the
  right command. It returns the repository path.
- `save(root, repo_map)` is the second half: render the map, write the `.md` and `.json` files, print the map
  to stdout and the meter to stderr.
- `main` is now those two with `map_repo` between them. It prints and writes what it did before.

Then add the graph's own `main`.

**Add this code** to the end of `graph.py`:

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

**What each part does:**

- `mapper.opening(...)` checks the argument and prints the header.
- `SCAN.stream(start(root, 14), stream_mode="updates")` runs the graph like `invoke`, but hands you
  something after each node. With `"updates"`, each item is a dictionary from the node's name to what that
  node returned. `14` is the turn budget `mapper.map_repo` defaults to.
- The inner loop prints one `node ... wrote [...]` line for each step and collects what was written.
- `mapper.save(root, finished(written))` stops with an error if there is no map, and otherwise saves it.

`StreamMode` has eight values on `1.3.6`: `values`, `updates`, `checkpoints`, `tasks`, `debug`, `messages`,
`custom` and `tools`. `checkpoints` yields nothing until the graph has a **checkpointer**, the component that
saves the state after each node.

**Check it:**

    uv run python -m cartographer.graph

With no argument it prints the usage line and exits. The real run comes in step 13.

## Step 9 — Confirm the stream payload shape yourself

**Where:** the repo root
**Why this step exists:** the loop in step 8 assumes a shape for each streamed update. Confirm it
on your installed version before you trust the loop.

**Run this:**

    uv run python -c "
    from typing_extensions import TypedDict
    from langgraph.graph import END, START, StateGraph

    class S(TypedDict):
        n: int

    b = StateGraph(S)
    b.add_node('double', lambda state: {'n': state['n'] * 2})
    b.add_edge(START, 'double')
    b.add_edge('double', END)
    g = b.compile()
    for update in g.stream({'n': 3}, stream_mode='updates'):
        print(repr(update))
    "

**What each part does:**

- The two imports are the same ones `graph.py` uses.
- `class S(TypedDict)` is the smallest possible state: one integer key, `n`.
- `b = StateGraph(S)` starts a builder; `add_node('double', lambda state: {'n': state['n'] * 2})`
  registers a one-line node that reads `n` and returns it doubled — the same "return only what you
  wrote" shape as the real nodes.
- The two `add_edge` calls make the graph `START -> double -> END`, and `compile()` makes it
  runnable.
- The `for` loop streams it with input `{'n': 3}` and prints each update with `repr`, so you see
  the exact Python structure rather than a friendly rendering.

**Check it:** you should see one dictionary keyed by the node name, whose value is the dictionary
that node returned — `{'double': {'n': 6}}`. Write what you actually saw into `docs/graph.md`.

## Step 10 — Create the test file and its scripted model

**Where:** `tests/test_graph.py` — new file
**Why this file exists:** to prove offline that the graph and the function do the same thing. The real graph,
the real `explore` loop, the real `evidence` and `synthesise` run. Only the HTTP call is replaced.

**Add this code:**

    import json
    import pathlib
    from dataclasses import asdict
    from typing import Any

    import pytest
    from langgraph.checkpoint.memory import InMemorySaver

    from cartographer import agent, graph, mapper, tools, trust
    from test_mapper import SAMPLE

    TURNS: list[dict[str, Any]] = [
        {
            "content": None,
            "tool_calls": [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {"name": "list_files", "arguments": '{"pattern": "*.py"}'},
                }
            ],
        },
        {"content": "src/app.py is the entry point"},
        {"content": json.dumps(asdict(SAMPLE))},
    ]

**What each part does:**

- `InMemorySaver` is a checkpointer that keeps saved state in memory. Two tests need it.
- `from test_mapper import SAMPLE` reuses the finished `RepoMap` that `test_mapper.py` already builds, instead
  of writing a second one.
- `TURNS` is what the scripted model says, in order: a `list_files` call, a plain answer that ends the
  exploration, and the map as JSON text.

**Check it:** nothing to run yet.

## Step 11 — Add the stand-in for the HTTP call

**Where:** `tests/test_graph.py` — edit, add below `TURNS`
**Why this change exists:** the tests must never reach the network, must see what was sent, and must be able to
fail one request on purpose.

**Add this code:**

    def install(monkeypatch: pytest.MonkeyPatch, fail_at: int | None = None) -> list[Any]:
        """Script the model. Request number fail_at raises once; every request is recorded."""
        remaining = list(TURNS)
        sent: list[Any] = []

        def fake_post(messages: list[Any], **keywords: Any) -> dict[str, Any]:
            sent.append(json.loads(json.dumps([messages, keywords])))
            if len(sent) == fail_at:
                raise ConnectionError("dropped on purpose")
            return {"choices": [{"message": remaining.pop(0)}]}

        monkeypatch.setattr(agent, "post", fake_post)
        monkeypatch.setattr(mapper, "post", fake_post)
        return sent

**What each part does:**

- `sent` records every request. `json.loads(json.dumps(...))` takes a copy, because the loop keeps adding to
  the same message list afterwards.
- If this is request number `fail_at`, it raises `ConnectionError`. It fails once and works the next time.
- Otherwise it returns the next scripted turn, shaped like an OpenRouter reply.
- The two `setattr` calls replace `post` in both modules. `mapper.py` imports `post` by name, so replacing only
  `agent.post` would leave the mapper making a real request.

**Check it:** nothing to run yet.

## Step 12 — Add the tests

**Where:** `tests/test_graph.py` — edit, add at the end of the file
**Why this change exists:** the first test is the claim the day rests on. Two others pin what a failure costs.

**Add this code:**

    def test_the_graph_and_the_function_send_the_same_requests_and_build_the_same_map(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        monkeypatch.setattr(trust, "marker", lambda: "UNTRUSTED-fixed")
        sent_by_graph = install(monkeypatch)
        by_graph = graph.map_repo(repo, max_turns=4)
        sent_by_function = install(monkeypatch)
        by_function = mapper.map_repo(repo, max_turns=4)

        assert len(sent_by_graph) == 3
        assert sent_by_graph == sent_by_function
        assert by_graph == by_function == SAMPLE

    def test_each_node_runs_once_and_in_order(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        install(monkeypatch)

        updates = list(graph.SCAN.stream(graph.start(repo, 4), stream_mode="updates"))

        assert [list(update) for update in updates] == [["explore"], ["digest"], ["synthesise"]]

    def test_the_state_hands_each_node_what_the_last_one_wrote(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        install(monkeypatch)

        final = graph.SCAN.invoke(graph.start(repo, 4))

        roles = [message["role"] for message in final["transcript"]]
        assert roles == ["system", "user", "assistant", "tool", "assistant"]
        assert '--- list_files({"pattern": "*.py"}) ---' in final["digest"]
        assert final["repo_map"] == SAMPLE

    def test_the_first_node_points_the_tools_at_the_root_the_state_names(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        install(monkeypatch)
        monkeypatch.setattr(tools, "SANDBOX", (repo / "src").resolve())

        graph.SCAN.invoke(graph.start(repo, 4))

        assert tools.SANDBOX == repo.resolve()

    def test_an_initial_state_missing_a_key_fails_at_the_node_that_needs_it(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        install(monkeypatch)
        incomplete = dict(graph.start(repo, 4))
        del incomplete["max_turns"]

        with pytest.raises(KeyError, match="max_turns"):
            graph.SCAN.invoke(incomplete)

    def test_without_a_saver_a_failed_graph_starts_again_from_the_first_node(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        install(monkeypatch, fail_at=3)
        with pytest.raises(ConnectionError):
            graph.map_repo(repo, max_turns=4)

        sent = install(monkeypatch)
        graph.map_repo(repo, max_turns=4)

        assert len(sent) == 3

    def test_with_a_saver_the_same_graph_repeats_only_the_step_that_failed(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        saved_scan = graph.BUILDER.compile(checkpointer=InMemorySaver())
        config: Any = {"configurable": {"thread_id": "one-scan"}}
        sent = install(monkeypatch, fail_at=3)
        with pytest.raises(ConnectionError):
            saved_scan.invoke(graph.start(repo, 4), config)
        assert saved_scan.get_state(config).next == ("synthesise",)

        final = saved_scan.invoke(None, config)

        assert len(sent) == 4
        assert sent[3] == sent[2]
        assert final["repo_map"] == SAMPLE

    def test_a_scan_that_wrote_no_map_is_an_error_and_not_an_empty_result() -> None:
        with pytest.raises(RuntimeError, match="without producing a map"):
            graph.finished({"transcript": [], "digest": ""})

    @pytest.mark.parametrize("module", [graph, mapper])
    def test_both_commands_write_the_same_files_and_only_the_graph_names_its_steps(
        module: Any,
        monkeypatch: pytest.MonkeyPatch,
        repo: pathlib.Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        install(monkeypatch)
        monkeypatch.setattr(mapper, "MAPS", repo / "maps")
        monkeypatch.setattr("sys.argv", ["scan", str(repo)])

        module.main()

        printed = capsys.readouterr()
        assert (repo / "maps" / f"{repo.name}.md").read_text() == mapper.render(SAMPLE)
        assert json.loads((repo / "maps" / f"{repo.name}.json").read_text()) == asdict(SAMPLE)
        assert printed.err.count("node       ") == (3 if module is graph else 0)

**What each part does:**

- **`..._send_the_same_requests_and_build_the_same_map`** runs both versions and compares everything they sent.
  Comparing only the maps would prove little, because a scripted model returns the same map whatever it is
  asked. `trust.marker` is random on every run, so the test fixes it.
- **`..._runs_once_and_in_order`** reads the node names from the stream.
- **`..._hands_each_node_what_the_last_one_wrote`** checks the transcript, the digest and the map in the final
  state.
- **`..._points_the_tools_at_the_root_the_state_names`** starts the sandbox in another folder and checks that
  `explore_repo` moves it.
- **`..._missing_a_key_fails_at_the_node_that_needs_it`** deletes `max_turns` and expects a `KeyError`. A
  `TypedDict` is a plain dictionary at runtime, so nothing checks it on the way in.
- **`test_without_a_saver_...`** fails the third request, then runs again and counts three requests. The plain
  graph keeps nothing.
- **`test_with_a_saver_...`** compiles the same `BUILDER` with an `InMemorySaver`. `thread_id` names the run.
  After the failure, `get_state(config).next` says which node is waiting, and `invoke(None, config)` carries on
  from there. Only one more request is sent, and it is the one that failed.
- **`..._wrote_no_map_is_an_error_...`** covers `finished`.
- **`test_both_commands_...`** runs both `main` functions and checks that they write the same two files.

`server.py` still calls `mapper.map_repo`, inside its lock, and puts the read root back afterwards. The graph
does neither, so keep it to the command line for now.

**Check it:**

    uv run pytest -q

Everything passes: 158 in the recorded build, ten of them in `test_graph.py`.

## Step 13 — Run it on a real repository, then break it on purpose

**Where:** the repo root, with the click target from day 00 at `"$CARTOGRAPHER_TARGET"`
**Why this step exists:** the tests use a scripted model. This uses a real one, and measures what a failure
costs. Expect about 45 requests, and 51 at most.

**Run this:**

    export CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"
    export CARTOGRAPHER_MAX_TOKENS=8192
    read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k

    uv run python -m cartographer.graph "$CARTOGRAPHER_TARGET"

**What each part does:**

- `CARTOGRAPHER_ROOT` sets the folder the tools may read. `CARTOGRAPHER_MAX_TOKENS` raises the reply cap. Each
  map in the recorded runs was longer than the default 2,048 tokens, so it would have been cut off.
- `read -rs` asks for the key without showing it, exports it for this shell and removes the temporary copy.
- The last line runs the whole graph.

**Check it:** the recorded run ended with these lines on stderr:

    node       explore wrote ['transcript']
    node       digest wrote ['digest']
    node       synthesise wrote ['repo_map']
    wrote maps/click.md

It took 8 requests and 504,681 tokens in. Yours will differ.

Now the experiment. Save this as `break_it.py` in the repo root. Do not commit it.

**Add this code:**

    import pathlib
    import sys
    from typing import Any

    from langgraph.checkpoint.memory import InMemorySaver

    from cartographer import agent, graph, mapper
    from cartographer.budget import METER

    real_post = agent.post

    def fail_once(*arguments: Any, **keywords: Any) -> Any:
        mapper.post = real_post
        raise ConnectionError("dropped on purpose")

    def attempt(label: str, action: Any) -> None:
        before = METER.calls
        try:
            action()
            print(f"{label}: finished after {METER.calls - before} requests")
        except ConnectionError as error:
            print(f"{label}: {error} after {METER.calls - before} requests")

    root = pathlib.Path(sys.argv[1]).resolve()
    saved = graph.BUILDER.compile(checkpointer=InMemorySaver())
    config: Any = {"configurable": {"thread_id": "break-it"}}

    mapper.post = fail_once
    attempt("function", lambda: mapper.map_repo(root, 8))
    attempt("function again", lambda: mapper.map_repo(root, 8))
    mapper.post = fail_once
    attempt("graph", lambda: saved.invoke(graph.start(root, 8), config))
    attempt("graph resumed", lambda: saved.invoke(None, config))

**What each part does:**

- `fail_once` stands in for the map request. It puts the real `post` back and raises, so the first map request
  fails before it is sent and the next one works. This is a failure you cause; nothing real is wrong.
- `attempt` runs one thing and prints how many model requests it used.
- `saved` is today's graph compiled with a saver. `config` names the run, so the second `invoke` finds it.
- The function is broken and run again. The graph is broken and then resumed with `invoke(None, config)`.

**Run this:**

    uv run python break_it.py "$CARTOGRAPHER_TARGET" 2>/dev/null
    rm break_it.py

**Check it:** the recorded build used a longer script with the same failure in the same place, which also saved
every request. Its results:

| | Before the failure | To get a map afterwards |
|---|---|---|
| Function | 9 requests | 10 requests, 176,781 tokens in |
| Graph with a saver | 9 requests | 1 request, 30,871 tokens in |

Both failed. Only the one with saved state could carry on. The saver here is memory inside the running program,
so it would not survive the program being killed.

## Step 14 — Write `docs/graph.md`

**Where:** `docs/graph.md` — new file
**Why this file exists:** it records what you installed, what the graph is, and what you measured.

This is the recorded build's version. Replace the versions and numbers with your own.

**Add this code:**

    # The scan as a graph

    `src/cartographer/graph.py` runs the same three steps as `mapper.map_repo`, declared as a LangGraph
    graph. It adds no prompt, no HTTP call and no parsing.

    Docs: https://docs.langchain.com/oss/python/langgraph/overview

    ## The graph

    | Node | Reads | Writes |
    |---|---|---|
    | `explore` | `root`, `max_turns` | `transcript` |
    | `digest` | `transcript` | `digest` |
    | `synthesise` | `root`, `digest` | `repo_map` |

    `START -> explore -> digest -> synthesise -> END`. No branches and no cycles.

    ## Installed when this was written

    - `langgraph` 1.3.6, `langgraph-checkpoint` 4.4.2, `langchain-core` 1.9.8. Adding `langgraph` took the lock
      file from 53 packages to 76.
    - One of those is `langsmith`, a tracing client. No `LANGSMITH_` or `LANGCHAIN_` variable was set for the
      runs below.
    - `sorted(langgraph.graph.__all__)`: `END`, `MessageGraph`, `MessagesState`, `START`, `StateGraph`,
      `add_messages`.
    - One raw `stream_mode="updates"` item: `{'double': {'n': 6}}`.

    ## What happens when a step fails

    Each run mapped click `8.5.0` (`8b19813f`) on 31 December 2026 with `nvidia/nemotron-3.5-super-vl:free`, at most 8
    exploring turns and `CARTOGRAPHER_MAX_TOKENS=8192`. The failure was caused on purpose: an exception raised
    just before the request that writes the map. Nothing real went wrong.

    | | Before the failure | To get a map afterwards |
    |---|---|---|
    | `mapper.map_repo` | 9 requests, 148,452 tokens in | run again: 10 requests, 176,781 tokens in, 57 s of model time |
    | The graph with a saver | 9 requests, 137,511 tokens in | resume: 1 request, 30,871 tokens in, 25 s of model time |

    - **The graph failed too**, at the same place. What differed is that the transcript and the digest were
      still there, and the saver knew that `synthesise` was next.
    - **The project's graph has no saver yet.** `SCAN` is compiled without one, and then a failure loses
      everything, as it does for the function. The run above compiled the same `BUILDER` with
      `InMemorySaver()`.
    - **`InMemorySaver` lives in the process.** This was a failed step in a live program. It would not survive
      the program being killed.
    - One run each. The two explorations were not identical, so compare the requests, not the exact tokens.

    `tests/test_graph.py` pins both cases with a scripted model: without a saver all three requests are sent
    again, and with one only the failed request is.

    `python -m cartographer.graph` was also run once with its normal 14 turns: 8 requests, 504,681 tokens in, and
    a finished map. The three maps that finished used 2,785, 3,704 and 2,838 output tokens. All are over the
    default cap of 2,048, so at the default they would have been cut off.

    ## The same scan, and how that is checked

    With the model scripted and the random fence marker fixed, the graph and the function send the same three
    requests, byte for byte, and build the same map. Comparing maps alone would prove little, because a scripted
    model returns the same map whatever it is asked.

    The server still calls `mapper.map_repo`, inside its lock, and puts the read root back afterwards. The graph
    does neither, so it is used only from the command line.

    ## Things to know

    - A `TypedDict` is a plain dict at runtime. A missing key is a `KeyError` from the first node that reads it,
      so `start()` is the one place that builds the first state.
    - `compile()` runs at import. An edge to a node that does not exist is a `ValueError` when the module loads.
    - `StreamMode` has eight values in this version. `updates` and `values` are the two useful here.
      `checkpoints` yields nothing without a saver.
    - `mapper.py` binds `post` by name, so a test must replace both `agent.post` and `mapper.post`.

**What each part does:**

- **The graph** lists what each node reads and writes, so you can see that each key has one writer.
- **What happens when a step fails** holds the measurements, says that the failure was caused on purpose, and
  says what the project's own graph cannot do yet.
- **The same scan** says how that was checked, and why the server still uses the function.

**Check it:** every number in the file is one you saw in your own output.

## Step 16 — Lint, type-check, test

**Where:** the repo root
**Why this step exists:** these are the project's three quality gates, the same ones CI runs on
every push. A day is not finished until all three are clean.

**Run this:**

    uv run ruff check . && uv run ruff format .
    uv run mypy src
    uv run pytest -q

**What each part does:**

- `ruff check .` lints the whole repository; `ruff format .` rewrites files into the project's
  formatting. The `&&` formats only if the lint passed.
- `mypy src` type-checks the package source (not the tests).
- `pytest -q` runs the whole suite quietly: one character per test, then a summary.

**Check it:** all three finish without errors.

If `mypy` complains in `graph.py`, look at the value coming out of `SCAN.invoke`. The annotated local in
`finished` settles its type.

## Step 17 — Commit, merge and tag the day

**Where:** the repo root
**Why this step exists:** one branch per day, merged the same day, so every day is one diff you
can read back later.

Before you commit, read your own diff with `git diff` and look for two things: any prompt text or
HTTP call that leaked into `graph.py` (if there is one, a node is doing work instead of wiring
it), and any change to `map_repo` in `mapper.py`. Only its `main` should have moved. Check too that
`break_it.py` is gone.

**Run this:**

    git add -A
    git commit -m "Day-15 | <your name> | Add. Scan as a three-node graph, same requests"

Then bring the day onto your local `main` and tag it:

    git checkout main
    git merge day-15-first-graph
    git tag day-15

**What each part does:**

- `git add -A` stages every change, including the new files.
- `git commit -m "..."` records them as one commit, in the series' commit format from Day 00, Step 12; `Refactor` because the structure changes and the output does not.
- `git checkout main` switches back to the main branch.
- `git merge day-15-first-graph` brings today's commit onto `main`. Because `main` has not moved
  since you branched, git simply moves `main` forward to your commit (a **fast-forward**). If
  `main` already contains the branch, it prints `Already up to date.` and changes nothing.
- `git tag day-15` puts a local bookmark on the finished day, so `git diff day-14 day-15` shows
  exactly what today changed.

**Check it:**

    git log --oneline -1

The top commit is today's, with `tag: day-15` beside it, on `main`.

## Before you call it done

- `python -m cartographer.graph "$CARTOGRAPHER_TARGET"` writes `maps/click.md` and prints three node lines
- `docs/graph.md` has your own versions and measurements
- `uv run pytest -q` green with no `OPENROUTER_API_KEY` set
- `git diff day-14 -- src/cartographer/mapper.py` does not touch `map_repo`
- `uv run mypy src` clean, `uv run ruff check .` clean
- You broke both versions yourself, and know how many requests each needed to finish
- You can say why the graph alone did not save anything
