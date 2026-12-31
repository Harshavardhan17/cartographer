# Day 16: By default, LangGraph keeps only the last write

Dev notes for this day's post: [read the post](https://harshakatkam.dev/langgraph-keeps-the-last-write).
Step numbers follow the full build guide; steps only the repository owner needs, such as publishing to GitHub, are left out. New here? Start with [how to use these notes](README.md).

---

**Today's build:** the state schema, and the reducers that decide what merging means

Yesterday's graph had a state object with five keys and no opinions. Every key overwrote. That
was correct while the control flow was a straight line and each key had exactly one writer, and
it stops being correct the moment anything runs twice or two nodes touch the same key.

Today the schema moves into its own module, four of its keys get a merge rule, and the scan
starts recording what it read and what the map says it is unsure of. Nothing branches yet.
The point of doing this before the branch is that a reducer is a pure function, and a pure
function is much easier to get right when nothing is looping over it.

Three words carry the whole day, so here they are in plain terms before any code:

- **State** is the one dictionary a graph passes from step to step. Every node reads what it
  needs out of it and hands back only the keys it changed.
- A **node** is one named step in the graph — here, a plain Python function that takes the
  state and returns a small dictionary of updates.
- A **reducer** is the function that decides how a node's update is merged into the value the
  state already holds for that key. A key with no reducer is simply overwritten.

A pure function is one whose result depends only on its arguments and which changes nothing
outside itself — no network, no files, no hidden variables. That is what makes it testable in
one line.

Time: about two hours, and most of the value is in the two probes at the start.

## Where you are starting from

`~/workspace/personal/cartographer` on `main`, from yesterday:

- `src/cartographer/graph.py` — `Scan` (a flat `TypedDict`: `root`, `max_turns`, `transcript`,
  `digest`, `repo_map`), `explore_repo`, `digest_transcript`, `synthesise_map`, `BUILDER`,
  `SCAN`, `start`, `finished`, `map_repo`, `main`.
- `src/cartographer/mapper.py` — `MAPS`, `TASK`, `evidence`, `synthesise`, `render`, `map_repo`,
  `opening`, `save`, `main`. Untouched today.
- `src/cartographer/records.py` — `Symbol`, `Finding`, `FileReport`, `RepoMap`, `CONFIDENCES`,
  the schemas, `parse_map`.
- `src/cartographer/agent.py` — `Message` (which is `dict[str, Any]`), `post`, `explore`, the
  rest.
- `tests/test_graph.py` with `TURNS`, `install(fail_at=...)` and ten tests, `SAMPLE` in
  `tests/test_mapper.py`, and `call_of` in `tests/test_client.py`.
- `docs/graph.md`.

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
| `src/cartographer/state.py` | New | Owns the `Scan` schema, the two reducers `union` and `by_location`, the derivations `files_read` and `open_questions`, and the `start` constructor. No HTTP, no prompts, no graph. |
| `src/cartographer/graph.py` | Edited | Drops its own `Scan` and `start`, imports them from `state.py`, two nodes write the new keys, a new `summary` line, and `main` also prints the state after each step. |
| `tests/test_state.py` | New | Offline tests for every reducer and derivation, plus four that run a throwaway graph over the real `Scan`. |
| `tests/test_graph.py` | Edited | A `read_file` turn in `TURNS`, and one new test. |
| `docs/state.md` | New | The rule for each key and why, what your version does, and the measurements. |

## Commands and tools today

| Command | What it does |
|---|---|
| `echo "$CARTOGRAPHER_TARGET"` | Readiness check, part one: prints the path of the pinned click checkout |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Readiness check, part two: prints the target's commit, which must be click `8.5.0`'s |
| `cd ~/workspace/personal/cartographer` | Moves you into the project |
| `git checkout main` | Switches to the main branch, which holds every finished day |
| `git checkout -b day-16-state-schema` | Creates today's branch and switches to it |
| `git branch --show-current` | Prints the branch you are on |
| `uv run python -c "..."` | Runs a few lines of Python inside the project's environment: the two reducer probes, your `langgraph` version, and each step's quick check |
| `uv run python -m cartographer.graph` | Runs the graph's `main`; with no repository named it only prints its usage line |
| `uv run pytest -q tests/test_state.py` | Runs only the new state tests |
| `uv run pytest -q tests/test_graph.py` | Runs only the graph tests |
| `uv run pytest -q` | Runs the whole test suite quietly |
| `uv run ruff check . && uv run ruff format .` | Lints every file, then reformats them if the lint passed |
| `uv run mypy src` | Type-checks the package in strict mode |
| `export CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"` | Points the file tools' default sandbox at the click checkout, for this shell |
| `read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k` | Asks for your API key without echoing it and exports it for this shell only (zsh syntax) |
| `export CARTOGRAPHER_MAX_TOKENS=8192` | Raises the reply cap for this shell, so a long map is not cut off |
| `uv run python two_reads.py "$CARTOGRAPHER_TARGET"` | Runs two real explorations that write one key, with and without a rule |
| `rm two_reads.py` | Removes that script; it is an experiment, not part of the project |
| `uv run python -m cartographer.graph "$CARTOGRAPHER_TARGET"` | Maps click, printing the state after each step |
| `git add -A` | Stages every change, new files included |
| `git commit -m "..."` | Records the staged changes as one commit |
| `git merge day-16-state-schema` | Brings today's branch onto `main` (run after `git checkout main`) |
| `git tag day-16` | Puts a local bookmark on the finished day |
| `git log --oneline -1` | Shows the newest commit, with its tag |
| `git diff day-15 -- src/cartographer/mapper.py` | Shows any change to `mapper.py` since yesterday's tag; it must print nothing |
| `grep -c "Annotated\[" src/cartographer/state.py` | Counts the annotated keys in the schema |

New tools today: none

## Step 1 — Create today's branch

**Where:** the repository root, `~/workspace/personal/cartographer`.
**Why this step exists:** one branch per day keeps today's change readable as one diff, and
starting from `main` means you build on yesterday's finished graph.

**Run this:**

    cd ~/workspace/personal/cartographer
    git checkout main
    git checkout -b day-16-state-schema

**What each part does:**

- `cd ~/workspace/personal/cartographer` moves you into the project, so every later command runs
  against it.
- `git checkout main` switches to the main branch, which holds every finished day, yesterday's
  included.
- `git checkout -b day-16-state-schema` creates a new branch with that name from there and switches
  to it. `-b` is "create, then switch".

**Check it:**

    git branch --show-current

It should print `day-16-state-schema`. If it prints `main`, the last command failed — usually
because a branch with that name already exists; `git branch` lists them.

## Step 2 — Find out what the default merge actually is

**Where:** the repository root. Nothing is saved to a file; this is a probe.
**Why this step exists:** this is the step people skip, and it is the whole day. Before you
write a single reducer, watch with your own installed `langgraph` what happens when two nodes
write the same key — once with a reducer and once without.

**Run this:**

    uv run python -c "
    import operator
    from typing import Annotated
    from typing_extensions import TypedDict
    from langgraph.graph import END, START, StateGraph

    class S(TypedDict):
        plain: list[str]
        added: Annotated[list[str], operator.add]

    def first(state):
        return {'plain': ['a'], 'added': ['a']}

    def second(state):
        return {'plain': ['b'], 'added': ['b']}

    b = StateGraph(S)
    b.add_node('first', first)
    b.add_node('second', second)
    b.add_edge(START, 'first')
    b.add_edge('first', 'second')
    b.add_edge('second', END)
    print(b.compile().invoke({'plain': [], 'added': []}))
    "

**What each part does:**

- `uv run python -c "..."` runs the quoted text as a Python program inside the project's
  virtual environment, so it uses exactly the `langgraph` you installed yesterday.
- `import operator` brings in the standard-library module of operator functions;
  `operator.add(a, b)` is just `a + b`, which for two lists means "join them".
- `from typing import Annotated` is the standard way to attach extra information to a type.
  `Annotated[list[str], operator.add]` still means "a list of strings" to a type checker, and
  LangGraph reads the second item as that key's reducer.
- `from typing_extensions import TypedDict` — the form the LangGraph documentation uses. A
  `TypedDict` describes a dictionary's keys and their types; at runtime it is an ordinary dict.
- `from langgraph.graph import END, START, StateGraph` — `StateGraph` is the builder for a graph
  over a state schema; `START` and `END` are the sentinel names for "where the run begins" and
  "where it finishes".
- `class S(TypedDict)` declares the probe's state: `plain` has no annotation, so no reducer;
  `added` carries `operator.add`.
- `first` and `second` are the two nodes. Each returns both keys with a one-letter list, so the
  only difference between the keys is the annotation.
- `b = StateGraph(S)` starts a builder for that schema. `add_node` registers each function under
  a name; the three `add_edge` calls wire `START -> first -> second -> END`, a straight line.
- `b.compile()` checks the wiring and produces a runnable graph; `.invoke({...})` runs it once
  from the given initial state and returns the final state, which `print` shows.

**Check it:** write down exactly what it printed. On `langgraph` 1.3.6 you should see `plain`
holding one element (`['b']`) and `added` holding two (`['a', 'b']`) — the annotated key merged,
the unannotated one was replaced. That asymmetry is not a quirk to work around. It is the
design: **a key with no reducer means "the newest writer is right", and a key with a reducer
means whatever the reducer says.** If your output differs, that observation is the one to keep,
not this paragraph. The output goes into `docs/state.md` in step 17.

This is about steps that run one after the other. If two nodes run in the **same** step and both write a key
with no reducer, LangGraph raises `InvalidUpdateError`. Step 14 has a test for that.

## Step 3 — Confirm which argument is which in a reducer

**Where:** the repository root. Another probe.
**Why this step exists:** you are about to write two reducers. A reducer receives two values,
and getting them the wrong way round silently reverses your merge.

**Run this:**

    uv run python -c "
    from typing import Annotated
    from typing_extensions import TypedDict
    from langgraph.graph import END, START, StateGraph

    def watch(left, right):
        print('left =', left, ' right =', right)
        return left + right

    class S(TypedDict):
        seen: Annotated[list[str], watch]

    b = StateGraph(S)
    b.add_node('one', lambda state: {'seen': ['x']})
    b.add_node('two', lambda state: {'seen': ['y']})
    b.add_edge(START, 'one')
    b.add_edge('one', 'two')
    b.add_edge('two', END)
    b.compile().invoke({'seen': []})
    "

**What each part does:**

- `watch(left, right)` is a reducer that prints both arguments before joining them, so every
  merge LangGraph performs is visible.
- `seen: Annotated[list[str], watch]` makes `watch` the reducer for the one key in this schema.
- The two nodes are `lambda` functions — one-line anonymous functions — that each return one new
  item for `seen`.
- The edges and `compile().invoke(...)` are the same straight line as step 2. Nothing is printed
  at the end; the output you want comes from inside `watch`.

**Check it:** on `1.3.6` it prints three lines:

    left = []  right = []
    left = []  right = ['x']
    left = ['x']  right = ['y']

The first is the starting value itself, which goes through the reducer too. The documented contract is `reducer(left=current, right=update)`: the accumulated value
on the left, the thing a node just returned on the right. Name your parameters `left` and
`right` and you never have to remember which way round it is. This output also goes into
`docs/state.md` in step 17.

## Step 4 — Create `state.py` with the two reducers

**Where:** `src/cartographer/state.py` — new file
**Why this file exists:** it owns the schema, the reducers and the two derivations that turn a
transcript or a map into state. It knows nothing about HTTP, prompts or graphs, which is what
makes every function in it testable in one line.

Create the file and put this at the top. Steps 5, 6 and 7 each append to the end of it.

**Add this code:**

    import json
    import operator
    import pathlib
    from typing import Annotated

    from typing_extensions import TypedDict

    from cartographer.agent import Message
    from cartographer.records import RepoMap, Symbol

    READS = ("read_file", "read_symbol")

    def union(left: list[str], right: list[str]) -> list[str]:
        merged = list(left)
        for item in right:
            if item not in merged:
                merged.append(item)
        return merged

    def by_location(left: list[Symbol], right: list[Symbol]) -> list[Symbol]:
        merged = {(found.file, found.name): found for found in left}
        for found in right:
            merged[(found.file, found.name)] = found
        return list(merged.values())

**What each part does:**

- `import json` is for `files_read` in step 6. `operator` supplies `operator.add`, the append reducer. `pathlib`
  is for the `root` parameter of `start` in step 7. `Annotated` attaches a reducer to a key.
- `from typing_extensions import TypedDict` — the schema base class, imported the way the
  documentation does it.
- `from cartographer.agent import Message` — `Message` is `dict[str, Any]`, the raw
  OpenAI-wire message shape the transcript has used since the second day. `RepoMap` and `Symbol`
  are the typed records from `records.py`. These are the only project imports, so this module
  cannot cause an import cycle with `graph.py` or `mapper.py`.
- `READS` names the two tools that return code. `files_read` uses it.
- `union(left, right)` is an ordered set merge. `merged = list(left)` takes a **copy** of the
  accumulated list; the loop appends each new item from `right` only if it is not already
  there; the copy is returned. The copy matters: a reducer that changes `left` in place is
  changing the value the graph is holding.
- `by_location(left, right)` merges symbol records keyed by where they live. The dictionary
  comprehension builds `{(file, name): symbol}` from everything already held; the loop then
  writes each new symbol under its own `(file, name)` key, replacing any older record for the
  same definition; `list(merged.values())` turns it back into a list.
- It leans on one property of `dict`: reassigning an existing key keeps the key in its original
  position. So a symbol described again in a later pass keeps the place it had when it was first
  found and takes the newer description. That is a decision — later descriptions win because a
  later pass had more context — and the reason to write it as three lines here rather than an
  `if` inside a node is that here it has a name and a test. The key is `(file, name)` and not
  just `name`, because two files can each define a `main`.

**Check it:**

    uv run python -c "from cartographer.state import union; print(union(['a'], ['a', 'b']))"

It should print `['a', 'b']`. An `ImportError` means the file is not at
`src/cartographer/state.py`.

## Step 5 — Add the `Scan` schema to `state.py`

**Where:** `src/cartographer/state.py` — edit: append below `by_location`
**Why this change exists:** the schema is the design. Each key's annotation is its merge policy,
and putting them all in one class means one place to read what the state means.

**Add this code:**

    class Scan(TypedDict):
        root: str
        max_turns: int
        transcript: Annotated[list[Message], operator.add]
        visited: Annotated[list[str], union]
        symbols: Annotated[list[Symbol], by_location]
        asked: Annotated[list[str], operator.add]
        digest: str
        questions: list[str]
        repo_map: RepoMap | None

**What each part does:**

- `root` and `max_turns` are settings written once by `start`: the repository's resolved path
  as a string, and the turn budget for each exploration. No reducer — nothing writes them twice.
- `transcript: Annotated[list[Message], operator.add]` **appends**. A second exploration adds
  turns; it does not supersede the first.
- `visited: Annotated[list[str], union]` is a **set with an order** — the paths of files the
  model read. You want to know the file was read, once, and roughly when.
- `symbols: Annotated[list[Symbol], by_location]` is **keyed**. Two records about the same
  definition are one fact, not two.
- `asked: Annotated[list[str], operator.add]` **appends and keeps duplicates on purpose**. The
  same question arriving twice is the signal that a second pass did not help, and deduplicating
  it destroys exactly that signal.
- `digest`, `questions` and `repo_map` carry **no reducer**, deliberately. All three are derived
  from the state as it stands right now. A stale digest merged into a fresh one is not a richer
  digest, it is a corrupted one. `repo_map` is `RepoMap | None` because it does not exist until
  synthesis has run.

So: four merge policies — append, ordered set, keyed, and overwrite — spread over nine keys, and
chosen one key at a time.

`questions` and `asked` will be written with the same value by the same node in step 9, and they
will end up different. That is the schema doing work no node can see.

Note what is *not* here: `MessagesState`, and `add_messages` on the transcript. `MessagesState`
is LangGraph's prebuilt state, exactly `{"messages": Annotated[list[AnyMessage], add_messages]}`
— LangChain message objects, with identity-based merging. This project's transcript is a list of
raw OpenAI-wire dictionaries, built by hand since the second day, and `Message` is literally
`dict[str, Any]`. Adopting the prebuilt state here would mean converting every message in both
directions to gain a merge rule this project does not need. Use `MessagesState` when your
messages are LangChain messages. That is the whole criterion.

**Check it:**

    uv run python -c "from cartographer.state import Scan; print(list(Scan.__annotations__))"

It should list the nine keys in order, from `root` to `repo_map`.

## Step 6 — Add the two derivations to `state.py`

**Where:** `src/cartographer/state.py` — edit: append below `Scan`
**Why this change exists:** a derivation turns something the graph already has (a transcript, a
map) into a state value. Keeping them here, beside the schema, keeps them pure and testable.

**Add this code:**

    def files_read(messages: list[Message]) -> list[str]:
        requested: dict[str, str] = {}
        paths: list[str] = []
        for message in messages:
            for call in message.get("tool_calls") or []:
                if call["function"]["name"] in READS:
                    requested[call["id"]] = call["function"].get("arguments") or "{}"
            arguments = requested.get(message.get("tool_call_id", ""))
            if arguments is not None and not str(message["content"]).startswith("error:"):
                paths.append(json.loads(arguments)["path"])
        return union([], paths)

    def open_questions(repo_map: RepoMap) -> list[str]:
        return [
            f"{finding.evidence} - {finding.claim}"
            for finding in repo_map.findings
            if finding.confidence != "high"
        ]

**What each part does:**

- `files_read(messages)` walks a transcript and returns each file whose code came back, once, in first-seen
  order.
- For each tool call to `read_file` or `read_symbol`, it remembers the arguments under the call's id.
- When the matching `tool` message arrives, it looks at the result. `dispatch` starts every refusal with
  `error:`, so a file the reader refused, or a call with broken arguments, is not counted as read.
- `list_files` and `outline` do not count. Listing a file or seeing its symbol names is not reading it.
- `message.get("tool_call_id", "")` gives an empty string for messages that are not tool results, which matches
  nothing.
- `json.loads(arguments)` is safe here, because a call whose arguments did not parse has already been skipped.
- `union([], paths)` drops the repeats, with the reducer from step 4.
- `open_questions(repo_map)` builds one line per finding the map is not sure of, formatted
  `"<evidence> - <claim>"`, for example `src/app.py:9 - the greeting is never called`.
- It tests `!= "high"` rather than `== "low"`. `CONFIDENCES` has two values today, and if a third
  is ever added the safe default is to treat it as not-yet-understood rather than to silently
  drop it. That is the same rule as the validator: unknown means unresolved.

Note the near-collision in names, which is deliberate: the state key is `questions`, and the
helper that derives it is `open_questions`. They are different things, and both names are
correct.

**Check it:**

    uv run python -c "from cartographer.state import files_read; print(files_read([]))"

It should print `[]`. The real checks are the tests in step 13.

## Step 7 — Move `start` into `state.py`

**Where:** `src/cartographer/state.py` — edit: append below `open_questions`
**Why this change exists:** `start` builds the initial state. It belongs beside the schema it has
to match, so that adding a key means editing one file.

**Add this code:**

    def start(root: pathlib.Path, max_turns: int) -> Scan:
        return {
            "root": str(root.resolve()),
            "max_turns": max_turns,
            "transcript": [],
            "visited": [],
            "symbols": [],
            "asked": [],
            "digest": "",
            "questions": [],
            "repo_map": None,
        }

**What each part does:**

- `start(root, max_turns)` keeps yesterday's signature, so every caller is unchanged.
- `"root": str(root.resolve())` stores the absolute path as a string. A string, not a `Path`,
  because state should hold plain values.
- Every one of the nine keys is named, including the ones that now have reducers, each with its
  empty value: `[]` for lists, `""` for the digest, `None` for the map.
- Whether a reducer key can be left out of the initial state is a question your installed
  version can answer — put the probe in `docs/state.md` if you want it settled — but naming all
  nine means you never need the answer. And a `TypedDict` still validates nothing on the way in,
  so a forgotten key would surface as a `KeyError` from inside whichever node reads it first.

**Check it:**

    uv run python -c "import pathlib; from cartographer.state import start; print(sorted(start(pathlib.Path('.'), 4)))"

It should print the nine key names, sorted.

## Step 8 — Point `graph.py` at the new module

**Where:** `src/cartographer/graph.py` — edit to an existing file
**Why this change exists:** `graph.py` is the wiring. Today it stops defining the schema and
imports it instead, so `graph.py` holds what the scan *does* and `state.py` holds what it
*means*.

Open `src/cartographer/graph.py`. In the import block at the top, add this line after
`from cartographer.records import RepoMap`:

**Add this code:**

    from cartographer.state import Scan, files_read, open_questions, start

Then, in the same file:

1. Delete the whole `class Scan(TypedDict):` block (the five keys from yesterday).
2. Delete the whole `def start(root: pathlib.Path, max_turns: int) -> Scan:` function.
3. Delete the two import lines that only the old `Scan` used, which are now unused:
   `from typing_extensions import TypedDict` and `from cartographer.agent import Message`. Leave
   `from cartographer import agent, mapper, tools` alone — the nodes still call `agent.explore`.

**What each part does:**

- `from cartographer.state import Scan, files_read, open_questions, start` brings in the schema,
  the two derivations the nodes will call, and the constructor. Names, not the module, and for
  once that is not a lapse. Every node in this file takes a parameter called `state`, so
  `from cartographer import state` would be shadowed inside exactly the functions that need it.
  The module-import rule exists so a test can swap an attribute; nothing in `state.py` is ever
  patched, because nothing in it touches the network or the disk.
- Deleting the old `Scan` and `start` leaves one definition of each. Two copies would drift
  apart, and the graph would run on whichever one it happened to import.
- Deleting the two unused imports keeps `ruff check .` in step 19 clean; ruff reports an import
  nothing uses as `F401`.
- `graph.start` still works for the tests, because `graph.py` now imports the name `start`.

**Check it:**

    uv run python -c "from cartographer import graph, state; print(graph.Scan is state.Scan)"

It should print `True` — the graph now uses the one schema in `state.py`.

## Step 9 — Make two nodes write the new keys

**Where:** `src/cartographer/graph.py` — edit to an existing file
**Why this change exists:** the nodes are what fill the state. The exploration node now records
which files it read, and the synthesis node records symbols and open questions.

Find the three node functions `explore_repo`, `digest_transcript` and `synthesise_map`, and
replace all three with the versions below. `digest_transcript` is unchanged; it is included so
you can replace the block in one go.

**Add this code:**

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

**What each part does:**

- `explore_repo` points the file tools at the repository named in state
  (`tools.set_sandbox`), runs the tool-calling loop with the mapping task, and keeps the
  resulting message list in `messages`. It returns two keys: `transcript` (merged by
  `operator.add`) and `visited`, computed by `files_read` from the very same messages (merged by
  `union`). The node returns the transcript of *this* exploration only; the reducer is what
  joins it to anything already there.
- `digest_transcript` is yesterday's: it flattens the whole transcript into the evidence text
  the synthesis call reads.
- `synthesise_map` calls the existing synthesis function with the repository's folder name and
  the digest, getting a typed `RepoMap` back in `produced`. `open_questions(produced)` turns its
  low-confidence findings into strings.
- The returned dictionary writes four keys: the map itself, its `key_symbols` into `symbols`
  (merged by `by_location`), and the same `questions` list into both `questions` and `asked`.
- Look at those last two lines. The same list object goes to two keys. `questions` (no reducer)
  will hold what is open *now*; `asked` (`operator.add`) will hold every question the scan has
  ever raised, repeats included. The node does not know that and does not need to, and if you
  later decide that repeats should be collapsed you change one annotation rather than auditing
  every writer.

**Check it:**

    uv run python -c "from cartographer import graph; print(graph.SCAN is not None)"

It should print `True`. The graph is compiled when the module loads, so a typo in a node name
or a missing import fails right here rather than mid-run.

## Step 10 — Add a one-line `summary` of the state

**Where:** `src/cartographer/graph.py` — edit: add this function after `synthesise_map`, before
`BUILDER = StateGraph(Scan)`
**Why this change exists:** a run should show you the accumulating keys growing, step by step,
without adding logging to any node.

**Add this code:**

    def summary(state: dict[str, Any]) -> str:
        return (
            f"messages {len(state['transcript']):3}  visited {len(state['visited']):3}  "
            f"symbols {len(state['symbols']):3}  open {len(state['questions']):2}  "
            f"asked {len(state['asked']):2}"
        )

**What each part does:**

- `summary(state)` returns one line of counts: how many messages are in the transcript, how many
  files were visited, how many symbols are known, how many questions are open, how many have
  ever been asked.
- `:3` and `:2` inside the f-string braces pad each number to three or two characters, so the
  columns line up from one line to the next and growth is easy to see.
- The parentheses let three f-strings sit on three lines; Python joins adjacent string literals
  into one.
- It looks like a logging convenience and it is the instrument for the rest of the week: the
  moment anything branches or repeats, these five numbers are where you see it.

**Check it:**

    uv run python -c "import pathlib; from cartographer import graph; print(graph.summary(graph.start(pathlib.Path('.'), 4)))"

It should print `messages   0  visited   0  symbols   0  open  0  asked  0`.

## Step 11 — Print the state after each step

**Where:** `src/cartographer/graph.py` — edit to an existing file
**Why this change exists:** yesterday `main` printed which node ran. Today you also want to see what the state
looks like afterwards.

Find `def main() -> None:` and replace the whole function. The `if __name__ == "__main__":` block stays.

**Add this code:**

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

**What each part does:**

- `stream_mode=["updates", "values"]` asks for two views of the same run. Each item is then a pair: the name of
  the mode, and the item. `updates` is what one node wrote. `values` is the whole state after the step.
- For `updates` it prints the node line from yesterday. For `values` it keeps the state and prints `summary`.
- The first item is the starting state, before any node has run.
- `item: Any` tells `mypy` that the two modes give different types.
- `mapper.save(root, finished(final))` is as before: an error if there is no map, otherwise save it.

**Check it:**

    uv run python -m cartographer.graph

With no argument it prints the usage line and exits. The real run is step 20.

## Step 12 — Create `tests/test_state.py` with its helpers

**Where:** `tests/test_state.py` — new file
**Why this file exists:** it tests the merge rules with no model and no network.

**Add this code:**

    import pathlib
    from typing import Any

    import pytest
    from langgraph.errors import InvalidUpdateError
    from langgraph.graph import START, StateGraph

    from cartographer.records import Symbol
    from cartographer.state import Scan, by_location, files_read, open_questions, start, union
    from test_client import call_of
    from test_mapper import SAMPLE

    def symbol(name: str, file: str, role: str) -> Symbol:
        return Symbol(name=name, kind="function", file=file, line=1, role=role)

    def two_writers(first: dict[str, Any], second: dict[str, Any], parallel: bool = False) -> Any:
        """Run two nodes that write to the project's real Scan, and return the final state."""
        builder = StateGraph(Scan)
        builder.add_node("first", lambda _state: first)
        builder.add_node("second", lambda _state: second)
        builder.add_edge(START, "first")
        builder.add_edge(START if parallel else "first", "second")
        return builder.compile().invoke(start(pathlib.Path("."), 4))

**What each part does:**

- `call_of` and `SAMPLE` come from two existing test files: a tool call in the wire shape, and a finished map.
- `symbol(...)` builds a `Symbol` where only the name, file and role vary.
- `two_writers(first, second)` builds a two-node graph over the project's **real** `Scan`, so a rule deleted by
  accident fails here. Each node ignores the state and returns what the test gave it. With `parallel=True`
  both start from `START`, so they run in the same step.

**Check it:** `uv run pytest -q tests/test_state.py` reports `no tests ran`.

## Step 13 — Test the reducers and the derivations alone

**Where:** `tests/test_state.py` — edit: append below `two_writers`
**Why this change exists:** each one is a plain function, so each can be tested with plain values.

**Add this code:**

    def test_union_keeps_the_first_sighting_and_drops_the_repeat() -> None:
        assert union(["a.py", "b.py"], ["b.py", "c.py"]) == ["a.py", "b.py", "c.py"]

    def test_reducers_do_not_change_the_value_they_were_handed() -> None:
        paths, symbols = ["a.py"], [symbol("greet", "a.py", "old")]

        union(paths, ["b.py"])
        by_location(symbols, [symbol("greet", "a.py", "new")])

        assert paths == ["a.py"]
        assert [found.role for found in symbols] == ["old"]

    def test_by_location_replaces_the_earlier_record_and_keeps_its_position() -> None:
        first = [symbol("greet", "src/app.py", "unclear"), symbol("main", "src/app.py", "entry")]
        second = [symbol("greet", "src/app.py", "formats the greeting")]

        merged = by_location(first, second)

        assert [(found.name, found.role) for found in merged] == [
            ("greet", "formats the greeting"),
            ("main", "entry"),
        ]

    def test_by_location_keeps_two_symbols_that_share_a_name_in_different_files() -> None:
        merged = by_location([symbol("main", "a.py", "one")], [symbol("main", "b.py", "two")])

        assert [(found.file, found.role) for found in merged] == [("a.py", "one"), ("b.py", "two")]

    def test_files_read_counts_only_reads_that_returned_something() -> None:
        calls = [
            call_of("c1", "list_files", '{"pattern": "*.py"}'),
            call_of("c2", "outline", '{"path": "outlined.py"}'),
            call_of("c3", "read_file", '{"path": "read.py", "start": 1, "end": 9}'),
            call_of("c4", "read_symbol", '{"path": "read.py", "name": "greet"}'),
            call_of("c5", "read_file", '{"path": ".env", "start": 1, "end": 9}'),
            call_of("c6", "read_file", '{"path": "cut-off.py"'),
        ]
        results = ["read.py", "outlined.py: 1 symbol", "read.py lines 1-9", "read.py function greet"]
        results += ["error: .env is inside a dot-prefixed path", "error: the arguments were not JSON"]
        messages = [{"role": "assistant", "content": "", "tool_calls": calls}]
        for made, result in zip(calls, results, strict=True):
            messages.append({"role": "tool", "tool_call_id": made["id"], "content": result})

        assert files_read(messages) == ["read.py"]

    def test_open_questions_picks_up_only_what_the_map_is_unsure_of() -> None:
        assert open_questions(SAMPLE) == ["not shown in the notes - plugins load lazily"]

**What each part does:**

- The first four check `union` and `by_location`: a repeat is dropped, the old value is not changed in place, a
  later description wins but keeps its position, and the same name in two files is two symbols.
- **`test_files_read_...`** has six calls: a listing, an outline, two reads of one file, a refused file and a
  call whose arguments were cut off. Only the file that was really read is returned, once.
- **`test_open_questions_...`** uses the one low-confidence finding in `SAMPLE`.

**Check it:** six tests pass.

## Step 14 — Test two nodes writing to the real state

**Where:** `tests/test_state.py` — edit: append at the end of the file
**Why this change exists:** the tests above prove the functions work. These prove that `Scan` uses them.

**Add this code:**

    def test_the_same_two_writes_merge_differently_in_each_key() -> None:
        final = two_writers(
            {"visited": ["a.py"], "asked": ["why?"], "transcript": [{"n": 1}], "digest": "first"},
            {"visited": ["b.py", "a.py"], "asked": ["why?"], "transcript": [{"n": 1}], "digest": "2"},
        )

        assert final["visited"] == ["a.py", "b.py"]
        assert final["asked"] == ["why?", "why?"]
        assert final["transcript"] == [{"n": 1}, {"n": 1}]
        assert final["digest"] == "2"

    def test_the_scan_keeps_one_record_for_a_symbol_described_twice() -> None:
        final = two_writers(
            {"symbols": [symbol("greet", "a.py", "old")]},
            {"symbols": [symbol("greet", "a.py", "new")]},
        )

        assert [found.role for found in final["symbols"]] == ["new"]

    def test_an_empty_list_wipes_a_key_that_has_no_reducer() -> None:
        final = two_writers({"questions": ["one", "two"]}, {"questions": []})

        assert final["questions"] == []

    def test_two_nodes_in_the_same_step_cannot_both_write_a_key_with_no_reducer() -> None:
        assert two_writers({"visited": ["a"]}, {"visited": ["b"]}, parallel=True)["visited"] == [
            "a",
            "b",
        ]
        with pytest.raises(InvalidUpdateError, match="digest"):
            two_writers({"digest": "one"}, {"digest": "two"}, parallel=True)

**What each part does:**

- **`test_the_same_two_writes_...`** writes four keys twice. `visited` keeps one of each, `asked` and
  `transcript` keep the repeat, `digest` keeps only the last. The second `visited` list is in another order on
  purpose: with a plain overwrite the answer would be different.
- **`test_the_scan_keeps_one_record_...`** checks the rule on `symbols`.
- **`test_an_empty_list_wipes_...`** is the surprising side of overwriting. For a conclusion it is right.
- **`test_two_nodes_in_the_same_step_...`** runs both nodes at once. `visited` merges. `digest` has no reducer, and
  LangGraph raises instead of choosing.

**Check it:** ten tests pass in this file.

## Step 15 — Give the scripted exploration a file to read

**Where:** `tests/test_graph.py` — edit to an existing file
**Why this change exists:** yesterday's script only called `list_files`, so `visited` would stay empty.

Import the helper with `from test_client import call_of`, and replace `TURNS`.

**Add this code:**

    from test_client import call_of
    from test_mapper import SAMPLE

    READ_APP = '{"path": "src/app.py", "start": 1, "end": 5}'

    TURNS: list[dict[str, Any]] = [
        {"content": None, "tool_calls": [call_of("call_1", "list_files", '{"pattern": "*.py"}')]},
        {"content": None, "tool_calls": [call_of("call_2", "read_file", READ_APP)]},
        {"content": "src/app.py is the entry point"},
        {"content": json.dumps(asdict(SAMPLE))},
    ]

**What each part does:**

- `READ_APP` is the arguments string for reading the first lines of the test repository's `src/app.py`.
- `TURNS` now has four turns. The new one is the `read_file` call.

Then make the counts follow the script. Replace each `fail_at=3` with `fail_at=len(TURNS)` and each
`len(...) == 3` with `== len(TURNS)`. In the saver test, use these two lines:

    assert len(sent) == len(TURNS) + 1
    assert sent[-1] == sent[-2]

And in the state test, the expected roles gain one more `"assistant", "tool"` pair.

**Check it:** `uv run pytest -q tests/test_graph.py` passes.

## Step 16 — Test what the scan records

**Where:** `tests/test_graph.py` — edit to an existing file
**Why this change exists:** to check the new keys on the real graph, from the first request to the map.

**Add this code:**

    def test_the_scan_records_what_it_read_and_what_it_still_does_not_know(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        install(monkeypatch)

        final = graph.SCAN.invoke(graph.start(repo, 4))

        assert final["visited"] == ["src/app.py"]
        assert final["symbols"] == SAMPLE.key_symbols
        assert final["questions"] == ["not shown in the notes - plugins load lazily"]
        assert final["asked"] == final["questions"]

**What each part does:**

- `visited` has the file that was read, and nothing from the `list_files` call.
- `questions` has the one low-confidence finding in `SAMPLE`.
- `asked` equals `questions`, because nothing has run twice yet.

In `test_both_commands_...`, add one line at the end, so the new `state` line is checked too:

    assert ("visited   1  symbols   1  open  1  asked  1" in printed.err) == (module is graph)

**Check it:**

    uv run pytest -q

Everything passes: 169 in the recorded build.

## Step 17 — Write `docs/state.md`

**Where:** `docs/state.md` — new file
**Why this file exists:** it says why each key merges the way it does, and what you measured.

This is the recorded build's version. Fill in the measurements after step 20, with your own numbers.

**Add this code:**

    # The scan's state

    `src/cartographer/state.py` holds the state schema, and with it one rule for each key: what happens when the
    key is written twice.

    Docs: https://docs.langchain.com/oss/python/langgraph/graph-api

    ## The schema

    | Key | Rule | Why |
    |---|---|---|
    | `root`, `max_turns` | overwrite | settings, written once by `start` |
    | `transcript` | append (`operator.add`) | a later pass adds messages |
    | `visited` | `union` | a file read twice is still one file |
    | `symbols` | `by_location` | one record for each `(file, name)`; the later description wins |
    | `asked` | append (`operator.add`) | a repeated question means a pass did not answer it |
    | `digest`, `questions`, `repo_map` | overwrite | worked out again from the current state |

    A rule is a **reducer**: `reducer(left, right)`, where `left` is what the state holds and `right` is what the
    node returned. A key with no reducer is overwritten.

    `visited` lists files whose code came back from `read_file` or `read_symbol`. A refused read does not count, and
    neither does an outline.

    ## Two reads, one key

    Run on 31 December 2026 on click `8.5.0` (`8b19813f`), with `nvidia/nemotron-3.5-super-vl:free`. The overwrite was caused on
    purpose: two real explorations, one after the other, each wrote the files it had read to the same two keys.

    | | After the first step | The second step wrote | At the end |
    |---|---|---|---|
    | Key with no reducer | 5 files | 5 files | **5 files** |
    | Key with `union` | 5 files | 5 files | **9 files** |

    - Nine different files were read. `src/click/core.py` was read by both.
    - The plain key lost `pyproject.toml`, `README.md`, `src/click/__init__.py` and `src/click/decorators.py`. Nothing
      was raised or logged, and its length was 5 before and after.
    - 14 requests, 208,873 tokens in. One run.

    This is not a fault in the project's graph. No key in it is written by two steps yet.

    ## Observed with langgraph 1.3.6

    - Two nodes in a row, writing `['a']` then `['b']`: the plain key ends as `['b']`, the `operator.add` key as
      `['a', 'b']`.
    - The starting value goes through the reducer too: `left = []  right = []`, before any node runs.
    - Two nodes in the **same** step that write a key with no reducer raise `InvalidUpdateError`. The silent case is
      one step after another.
    - A node that returns `[]` for a key with no reducer empties it.

    ## A real scan

    `python -m cartographer.graph` on click, with `CARTOGRAPHER_MAX_TOKENS=8192`: 16 requests, 423,238 tokens in.

        state      messages   0  visited   0  symbols   0  open  0  asked  0
        state      messages  85  visited   6  symbols   0  open  0  asked  0
        state      messages  85  visited   6  symbols   0  open  0  asked  0
        state      messages  85  visited   6  symbols  35  open  0  asked  0

    **`open` is 0 because the model marked all 49 of its findings `high`.** In the four maps written on Day 15 and
    Day 16, 104 findings of 104 are `high`. `questions` is only as good as the model's willingness to say it is
    unsure, and in those four maps it never was.

    ## Why not MessagesState

    `MessagesState` has one key, `messages`, holding LangChain message objects merged by `add_messages`. This
    project's transcript is plain dictionaries, so it would mean converting every message for a rule that is not
    needed.

**What each part does:**

- **The schema** has one rule and one reason for each key.
- **Two reads, one key** is the experiment from step 20. It says the overwrite was caused on purpose.
- **Observed** is what the probes in steps 2 and 3 printed.
- **A real scan** has the state lines, and what an empty `open` count really means.

**Check it:** every number in the file is one you saw in your own output.

## Step 19 — Lint, types, tests

**Where:** the repository root.
**Why this step exists:** the same three gates CI runs on every push. Run them locally first.

**Run this:**

    uv run ruff check . && uv run ruff format .
    uv run mypy src
    uv run pytest -q

**What each part does:**

- `uv run ruff check .` lints every Python file under the current directory; `&& uv run ruff
  format .` reformats them, but only if the lint passed.
- `uv run mypy src` type-checks the package source (tests are not type-checked).
- `uv run pytest -q` runs the whole test suite; `-q` is quiet output, one character per test.

**Check it:** all three clean. If `ruff` reports `F401` in `graph.py`, an import the old `Scan` used is still there —
see step 8.

## Step 20 — Lose four files on purpose, then run the real scan

**Where:** the repository root, with the click target from day 00 at `"$CARTOGRAPHER_TARGET"`.
**Why this step exists:** the tests use made-up lists. This shows the overwrite with files a model really read.
Expect about 30 requests for both runs, and 32 at most.

Save this as `two_reads.py` in the repo root. Do not commit it.

**Add this code:**

    import pathlib
    import sys
    from typing import Annotated, Any

    from langgraph.graph import START, StateGraph
    from typing_extensions import TypedDict

    from cartographer import agent, mapper, state, tools

    OTHER = "Explain how shell completion works in this repository, with paths and line numbers."

    class Both(TypedDict):
        overwritten: list[str]
        merged: Annotated[list[str], state.union]

    def reading(task: str, turns: int) -> Any:
        def node(_state: Both) -> dict[str, list[str]]:
            paths = state.files_read(agent.explore(task, max_turns=turns))
            return {"overwritten": paths, "merged": paths}

        return node

    tools.set_sandbox(pathlib.Path(sys.argv[1]))
    builder = StateGraph(Both)
    builder.add_node("first", reading(mapper.TASK, 8))
    builder.add_node("second", reading(OTHER, 4))
    builder.add_edge(START, "first")
    builder.add_edge("first", "second")
    for snapshot in builder.compile().stream({}, stream_mode="values"):
        print({key: len(paths) for key, paths in snapshot.items()}, snapshot)

**What each part does:**

- `Both` has two keys that will receive the same lists. Only `merged` has a rule.
- `reading(task, turns)` makes a node that runs one real exploration and writes the files it read to both keys.
- The first node uses the normal mapping task. The second asks about something else, so it reads other files.
- `stream_mode="values"` prints both keys after each step, with their lengths.

**Run this:**

    export CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"
    export CARTOGRAPHER_MAX_TOKENS=8192
    read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k

    uv run python two_reads.py "$CARTOGRAPHER_TARGET" 2>/dev/null
    rm two_reads.py
    uv run python -m cartographer.graph "$CARTOGRAPHER_TARGET"

**What each part does:**

- The exports set the folder the tools may read, a higher reply cap, and the key, which is never shown.
- `2>/dev/null` hides the turn lines, so you see only the two keys.
- The last line runs the project's own graph.

**Check it:** the recorded build used a longer script that ran the same two explorations and also saved every
request. After the first step both keys had 5 files. At the end `overwritten` had 5 and `merged` had 9. Compare
the names as well as the lengths.

The real scan printed these state lines:

    state      messages   0  visited   0  symbols   0  open  0  asked  0
    state      messages  85  visited   6  symbols   0  open  0  asked  0
    state      messages  85  visited   6  symbols   0  open  0  asked  0
    state      messages  85  visited   6  symbols  35  open  0  asked  0

Your numbers will differ. `open` was 0 because the model marked every finding `high`. If yours is not 0, look at
what it was unsure of. `open` and `asked` must be equal, because nothing has been asked twice yet.

## Step 21 — Commit, merge and tag the day

**Where:** the repository root.
**Why this step exists:** one branch per day, merged the same day, so every day is one diff you
can read back later.

Before you commit, read your own diff with `git diff` and look for one thing specifically: any
`if` inside a node that decides how two values combine. If there is one, it belongs in a reducer,
and leaving it in the node is how the schema starts lying about what the state means. And
`git diff day-15 -- src/cartographer/mapper.py` should print nothing.

**Run this:**

    git add -A
    git commit -m "Day-16 | <your name> | Update. State with a merge rule for each key"

Then bring the day onto your local `main` and tag it:

    git checkout main
    git merge day-16-state-schema
    git tag day-16

**What each part does:**

- `git add -A` stages every change, including new and deleted files.
- `git commit -m "..."` records them as one commit, in the series' commit format from Day 00, Step 12; `Update` because it changes how the existing state merges.
- `git checkout main` switches back to the main branch.
- `git merge day-16-state-schema` brings today's commit onto `main`. Because `main` has not moved
  since you branched, git simply moves `main` forward to your commit (a **fast-forward**). If
  `main` already contains the branch, it prints `Already up to date.` and changes nothing.
- `git tag day-16` puts a local bookmark on the finished day, so `git diff day-15 day-16`
  shows exactly what today changed.

**Check it:**

    git log --oneline -1

The top commit is today's, with `tag: day-16` beside it, on `main`.

## Before you call it done

- `uv run pytest -q` green with no `OPENROUTER_API_KEY` set
- `docs/state.md` has your own measurements, and `two_reads.py` is gone
- `git diff day-15 -- src/cartographer/mapper.py` is empty
- `grep -c "Annotated\[" src/cartographer/state.py` prints 4 — one per annotated key
- a real run prints a `state` line after each step, and `open` equals `asked`
- you can say, without looking, which three keys have no reducer and why that is deliberate
- you can explain why `asked` keeps duplicates when `visited` does not
