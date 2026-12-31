# Day 19: How an agent survives being killed halfway

Dev notes for this day's post: [read the post](https://harshakatkam.dev/checkpointing-survive-a-crash).
Step numbers follow the full build guide; steps only the repository owner needs, such as publishing to GitHub, are left out. New here? Start with [how to use these notes](README.md).

---

**Today's build:** the scan that survives the terminal

Today a scan that is killed can be continued in a new process. On Day 15 a failed step was continued with a saver in
memory. That saver is gone when the process is, so today the state goes into a file.

Three words, in plain terms:

- A **checkpoint** is the whole state, saved after a step.
- A **saver**, or checkpointer, is what stores checkpoints. Where it stores them decides what you can survive.
- A **thread** is LangGraph's name for one run in the saver.

Time: about two and a half hours, including killing a scan twice.

## Where you are starting from

`~/workspace/personal/cartographer` on `main`, with Day 18 merged:

- `src/cartographer/graph.py` — four nodes, the router with its two limits, `BUILDER`, `SCAN`, `finished`, `backstop`,
  `map_repo`, `main`. Nothing is saved while it runs.
- `src/cartographer/mapper.py` — `opening` and `save`, which every command shares.
- `src/cartographer/records.py` — `RepoMap`, `Symbol`, `Finding`.
- `tests/test_graph.py` — `TURNS`, `READ_MAP`, `install(...)`.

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
| `pyproject.toml`, `uv.lock` | edited (by `uv add`) | the saver that writes to SQLite |
| `src/cartographer/checkpoints.py` | new | where the state is saved, under which name, and who can read it |
| `src/cartographer/graph.py` | edited | `drive`, and a `main` with `--resume` |
| `src/cartographer/budget.py` | edited | the agent's tools skip the checkpoint folder |
| `.gitignore` | edited | keeps the checkpoint folder out of git |
| `tests/test_durability.py` | new | kills real processes, with a scripted model |
| `tests/test_graph.py` | edited | one test now runs in a temporary folder |
| `docs/durability.md` | new | what is saved, how to delete it, and what the kills cost |

## Commands and tools today

| Command | What it does |
|---|---|
| `echo "$CARTOGRAPHER_TARGET"` | Readiness check, part one: prints the path of the pinned click checkout |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Readiness check, part two: prints the target's commit, which must be click `8.5.0`'s |
| `cd ~/workspace/personal/cartographer` | Moves you into the project |
| `git checkout main` | Switches to the main branch, which holds every finished day |
| `git checkout -b day-19-durability` | Creates today's branch and switches to it |
| `git branch --show-current` | Prints the branch you are on |
| `uv add langgraph-checkpoint-sqlite` | Installs the saver that writes checkpoints to a SQLite file and records it in `pyproject.toml` and `uv.lock` |
| `git diff --stat pyproject.toml uv.lock` | Confirms `uv add` changed both files |
| `uv run pytest -q` | Runs the whole test suite quietly |
| `uv run pytest -q tests/test_durability.py` | Runs only the new durability tests |
| `export CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"` | Points the file tools' default sandbox at the click checkout, for this shell |
| `read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k` | Asks for your API key without echoing it and exports it for this shell only (zsh syntax) |
| `uv run ruff check . && uv run ruff format .` | Lints every file, then reformats them if the lint passed |
| `uv run mypy src` | Type-checks the package in strict mode |
| `git add -A` | Stages every change, new files included |
| `git commit -m "..."` | Records the staged changes as one commit |
| `git merge day-19-durability` | Brings today's branch onto `main` (run after `git checkout main`) |
| `git tag day-19` | Puts a local bookmark on the finished day |
| `git log --oneline -1` | Shows the newest commit, with its tag |
| `git status` | Shows what git sees as changed; after a scan it must not list `.cartographer/` |
| `export CARTOGRAPHER_MAX_TOKENS=8192` | Raises the reply cap for this shell |
| `.venv/bin/python -m cartographer.graph "$CARTOGRAPHER_TARGET" & echo $!` | Starts a scan in the background and prints its process id |
| `kill -9 <pid>` | Kills that one process. Use the id you were shown, never a name |
| `uv run python -m cartographer.graph --resume "$CARTOGRAPHER_TARGET"` | Continues the saved scan in a new process |
| `ls -la .cartographer` | Shows the checkpoint files |
| `rm -r .cartographer` | Deletes every saved scan |

New tools today: [langgraph-checkpoint-sqlite](TOOLS.md#langgraph-checkpoint-sqlite)

Three words this day leans on, defined once here:

- A **checkpoint** is a saved copy of the graph's state, taken at a node boundary — the moment one
  node has finished and the next has not started.
- A **checkpointer** (LangGraph also calls it a *saver*) is the component that writes those
  checkpoints somewhere and reads them back.
- A **thread** is one run's sequence of checkpoints, and the **thread id** is the string that names
  it. Hand the graph the same thread id again and it finds the same saved state.

## Step 1 — Create today's branch

**Where:** the repository root, `~/workspace/personal/cartographer`
**Why this step exists:** one branch per day keeps the day's change readable as a single diff.

**Run this:**

    cd ~/workspace/personal/cartographer
    git checkout main
    git checkout -b day-19-durability

**What each part does:**

- `cd ~/workspace/personal/cartographer` moves you into the project, so every later command runs
  against it.
- `git checkout main` switches to the main branch, which holds every finished day, yesterday's
  included.
- `git checkout -b day-19-durability` creates a new branch with that name from there and switches
  to it. `-b` is "create, then switch".

**Check it:**

    git branch --show-current

It should print `day-19-durability`. If it prints `main`, the `-b` command failed — usually because
the branch already exists from an earlier attempt.

## Step 2 — Install the saver that writes to a file

**Where:** the repository root.
**Why this step exists:** LangGraph comes with a saver in memory only. The one for SQLite is a separate package.

**Run this:**

    uv add langgraph-checkpoint-sqlite

**What each part does:** it installs the package and records it in `pyproject.toml` and `uv.lock`. SQLite itself comes
with Python: a database in one file, with no server.

**Check it:** `git diff --stat` shows both files.

## Step 3 — Check that your own records come back

**Where:** the repository root. Nothing is saved to the project.
**Why this step exists:** the state holds a `RepoMap`, which is your class and not a plain dictionary. Find out what the
saver does with it before you depend on it.

**Run this:**

    uv run python -c "
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
    from cartographer.records import Symbol

    one = Symbol(name='greet', kind='function', file='app.py', line=4, role='says hello')
    serde = JsonPlusSerializer()
    print(serde.loads_typed(serde.dumps_typed(one)) == one)
    "

**What each part does:** `dumps_typed` turns the record into bytes and `loads_typed` turns it back. The savers use the
same two calls.

**Check it:** it prints `True`. On `langgraph` 1.3.6 it also logs `Deserializing unregistered type
cartographer.records.Symbol from checkpoint. This will be blocked in a future version.` Step 4 deals with that.

## Step 4 — Decide where the state lives

**Where:** `src/cartographer/checkpoints.py` — new file.
**Why this file exists:** every decision about the saved state is in one place.

**Add this code:**

    import contextlib
    import hashlib
    import pathlib
    import sqlite3
    from collections.abc import Iterator

    from langchain_core.runnables import RunnableConfig
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
    from langgraph.checkpoint.sqlite import SqliteSaver

    from cartographer.records import Finding, RepoMap, Symbol

    DATABASE = pathlib.Path(".cartographer") / "scans.sqlite"
    SAVED_TYPES = [(kind.__module__, kind.__name__) for kind in (RepoMap, Symbol, Finding)]

    def thread_name(root: pathlib.Path) -> str:
        fingerprint = hashlib.sha256(str(root.resolve()).encode()).hexdigest()[:8]
        return f"{root.name}-{fingerprint}"

    def run_config(thread: str, recursion_limit: int) -> RunnableConfig:
        return {"configurable": {"thread_id": thread}, "recursion_limit": recursion_limit}

    @contextlib.contextmanager
    def durable_saver(database: pathlib.Path) -> Iterator[SqliteSaver]:
        database.parent.mkdir(mode=0o700, exist_ok=True)
        database.parent.joinpath(".gitignore").write_text("*\n")
        with contextlib.closing(sqlite3.connect(database, check_same_thread=False)) as connection:
            connection.execute("PRAGMA secure_delete = ON")
            serde = JsonPlusSerializer(allowed_msgpack_modules=SAVED_TYPES)
            yield SqliteSaver(connection, serde=serde)

**What each part does:**

- `DATABASE` is inside a folder whose name starts with a dot. The agent's reader already refuses such paths.
- `SAVED_TYPES` lists your three records as pairs of module and class name.
- `thread_name` is the folder's name and eight characters of a hash of its full path. The same repository always gives
  the same name, so you never have to write one down.
- `run_config` puts the thread and the step limit in the one dictionary LangGraph takes.
- `mkdir(mode=0o700)` makes the folder readable by you only. The `.gitignore` inside it, with a single `*`, makes git
  ignore the folder wherever it is.
- `contextlib.closing` closes the connection at the end of the `with` block. `check_same_thread=False` is what the
  saver's own documentation uses; it has a lock.
- `PRAGMA secure_delete = ON` makes SQLite overwrite what it deletes. Without it, deleted source code stays in the file.
- `allowed_msgpack_modules` tells the saver which classes it may rebuild. The warning from step 3 goes away.

**Check it:** `uv run python -c "import pathlib; from cartographer.checkpoints import thread_name; print(thread_name(pathlib.Path('.')))"`
prints `cartographer-` and eight characters.

## Step 5 — Keep the agent's tools away from it

**Where:** `src/cartographer/budget.py` and `.gitignore` — edit.
**Why this change exists:** if you start a scan from inside the repository being scanned, the checkpoint folder is in it.

**Add this code** as the first entry of `SKIP_DIRECTORIES`:

    ".cartographer",

Add the line `.cartographer/` to `.gitignore` as well.

**What each part does:** `list_files` leaves out every folder in that set. Opening the file was already refused because
of the dot.

**Check it:** step 8 has a test for both.

## Step 6 — Save every step, and carry on

**Where:** `src/cartographer/graph.py` — edit to an existing file.
**Why this change exists:** this is where a run starts, or continues.

Import `RunnableConfig` from `langchain_core.runnables` and `checkpoints` from `cartographer`. Then replace `main`.

**Add this code:**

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

**What each part does:**

- `drive` runs the graph and prints each step, as `main` did before. `entry` is the first state for a new run, or `None`
  to continue the saved one.
- `durability="sync"` writes each step's state before the next step starts. The default, `async`, does not wait.
- `final` starts as the saved state, so a run that had already finished still has something to save.
- `--resume` is taken out of the arguments, and `mapper.opening` checks the rest.
- `compiled.get_state(config)` reads what is saved. `saved.next` holds the steps that would run next.
- `--resume` with nothing saved stops with a message. So does a new scan when an unfinished one is saved. Nothing is
  overwritten.
- `saver.delete_thread(thread)` comes after `mapper.save`. If the process dies between the two, the finished state is
  still there and `--resume` writes the map.

**Check it:** `uv run python -m cartographer.graph` prints the usage line, now with `[--resume]`.

## Step 7 — Run one older test in its own folder

**Where:** `tests/test_graph.py` — edit to an existing file.
**Why this change exists:** `main` now writes a checkpoint folder where it runs. A test must not leave one in the project.

In `test_both_commands_...`, replace the line that sets `MAPS` with:

    monkeypatch.chdir(repo)

**What each part does:** the test runs inside the temporary repository, so `maps/` and `.cartographer/` land there.

**Check it:** `uv run pytest -q` passes, and `ls .cartographer` finds nothing.

## Step 8 — Kill real processes in the tests

**Where:** `tests/test_durability.py` — new file.
**Why this file exists:** an error raised in a test is not a dead process. These tests start a process that kills itself
with a signal it cannot catch, and then continue in another one. The model is scripted.

**Add this code:**

    import pathlib
    import signal
    import subprocess
    import sys
    from typing import Any

    import pytest
    from langgraph.checkpoint.memory import InMemorySaver

    from cartographer import checkpoints, graph, tools
    from test_graph import READ_MAP, TURNS, install

    CONFIG = checkpoints.run_config("one-scan", 16)

    KILLED_AT_THE_MAP = """
    import os, signal, sys
    import pytest
    from langgraph.checkpoint.memory import InMemorySaver
    from cartographer import checkpoints, graph, mapper
    from test_graph import install

    install(pytest.MonkeyPatch())
    mapper.post = lambda *_, **__: os.kill(os.getpid(), signal.SIGKILL)
    if sys.argv.pop(1) == "memory":
        checkpoints.SqliteSaver = lambda *_, **__: InMemorySaver()
    graph.main()
    """

    @pytest.fixture
    def desk(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
        """The folder the command runs in, which is not the repository it scans."""
        folder = tmp_path_factory.mktemp("desk")
        monkeypatch.chdir(folder)
        return folder

    def killed(saver: str, repo: pathlib.Path) -> None:
        """Scan in another process that kills itself, by its own id, when it asks for the map."""
        child = subprocess.run(
            [sys.executable, "-c", KILLED_AT_THE_MAP, saver, str(repo)],
            env={"PYTHONPATH": str(pathlib.Path(__file__).parent)},
            capture_output=True,
            text=True,
        )
        assert child.returncode == -signal.SIGKILL, child.stderr
        assert "node       digest wrote" in child.stderr

    def command(monkeypatch: pytest.MonkeyPatch, *arguments: Any) -> None:
        monkeypatch.setattr(sys, "argv", ["graph", *map(str, arguments)])
        graph.main()

    def test_a_killed_scan_continues_in_a_new_process_with_only_the_missing_request(
        desk: pathlib.Path, repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        killed("sqlite", repo)
        sent = install(monkeypatch, turns=TURNS[-1:])

        command(monkeypatch, "--resume", repo)

        assert len(sent) == 1
        assert "--- read_file(" in sent[0][0][1]["content"]
        assert (desk / "maps" / f"{repo.name}.md").exists()

    def test_a_killed_scan_with_an_in_memory_saver_leaves_nothing_to_resume(
        desk: pathlib.Path, repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        killed("memory", repo)

        with pytest.raises(SystemExit, match="there is no saved scan"):
            command(monkeypatch, "--resume", repo)

    def test_an_interrupted_node_is_run_again_from_its_start(
        repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        compiled = graph.BUILDER.compile(checkpointer=InMemorySaver())
        install(monkeypatch, fail_at=3)
        with pytest.raises(ConnectionError):
            compiled.invoke(graph.start(repo, 4), CONFIG)
        assert compiled.get_state(CONFIG).next == ("explore",)

        sent = install(monkeypatch)
        final = compiled.invoke(None, CONFIG)

        assert len(sent) == len(TURNS)
        assert final["calls"] == len(TURNS)

    def test_a_new_scan_does_not_overwrite_an_unfinished_one(
        desk: pathlib.Path, repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        killed("sqlite", repo)
        sent = install(monkeypatch)

        with pytest.raises(SystemExit, match="Continue it with --resume"):
            command(monkeypatch, repo)

        assert sent == []

    def test_a_finished_scan_leaves_no_source_code_in_the_checkpoint_folder(
        desk: pathlib.Path, repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def stored() -> bytes:
            return b"".join(path.read_bytes() for path in (desk / ".cartographer").iterdir())

        killed("sqlite", repo)
        assert b"def greet" in stored()

        install(monkeypatch, turns=TURNS[-1:])
        command(monkeypatch, "--resume", repo)

        assert b"def greet" not in stored()

    def test_a_map_reloads_as_the_same_records_without_a_warning(
        tmp_path: pathlib.Path, repo: pathlib.Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        state = graph.start(repo, 4)
        state.update({"repo_map": READ_MAP, "symbols": READ_MAP.key_symbols})
        for write in (True, False):
            with checkpoints.durable_saver(tmp_path / "saved" / "scans.sqlite") as saver:
                compiled = graph.BUILDER.compile(checkpointer=saver)
                if write:
                    compiled.update_state(CONFIG, state, as_node="synthesise")
                else:
                    values = compiled.get_state(CONFIG).values

        assert values["repo_map"] == READ_MAP
        assert values["symbols"] == READ_MAP.key_symbols
        assert caplog.records == []

    def test_the_checkpoint_folder_is_private_and_out_of_reach_of_git_and_the_agent(
        repo: pathlib.Path,
    ) -> None:
        with checkpoints.durable_saver(repo / checkpoints.DATABASE) as saver:
            saver.setup()
        folder = repo / checkpoints.DATABASE.parent

        assert folder.stat().st_mode & 0o077 == 0
        assert (folder / ".gitignore").read_text() == "*\n"
        assert "scans.sqlite" not in tools.list_files("**/*")
        with pytest.raises(tools.ToolError, match="dot-prefixed"):
            tools.read_file(checkpoints.DATABASE.as_posix())

    def test_the_same_folder_always_gets_the_same_thread(tmp_path: pathlib.Path) -> None:
        (tmp_path / "a" / "click").mkdir(parents=True)
        (tmp_path / "b" / "click").mkdir(parents=True)

        first = checkpoints.thread_name(tmp_path / "a" / "click")

        assert first == checkpoints.thread_name(tmp_path / "b" / ".." / "a" / "click")
        assert first != checkpoints.thread_name(tmp_path / "b" / "click")

**What each part does:**

- `KILLED_AT_THE_MAP` is a small program. It scripts the model, replaces the map request with a kill of its own process
  id, and runs the real command. With `memory` it swaps in the saver from Day 15.
- `killed(...)` runs it, and checks that it died from `SIGKILL` and had finished the step before.
- `desk` is the folder the command runs in. It is not the repository being scanned.
- **`..._with_only_the_missing_request`** continues here, in another process. One request is sent, and it carries what
  the dead process had read.
- **`..._in_memory_saver_leaves_nothing_...`** is the same kill with the saver in memory.
- **`..._run_again_from_its_start`** fails the third request inside `explore`. All of its requests are sent again.
- **`..._does_not_overwrite_an_unfinished_one`** starts again without `--resume`. It stops before any request.
- **`..._leaves_no_source_code_...`** looks for a line of the scanned code in the raw files: there after the kill, gone
  after the scan is finished.
- **`..._without_a_warning`** writes a map in one connection and reads it in another.
- **`..._out_of_reach_of_git_and_the_agent`** checks the folder's permissions, its `.gitignore`, and both file tools.
- The last one checks the thread name.

**Check it:**

    uv run pytest -q

Everything passes: 197 in the recorded build.

## Step 9 — Kill a real scan, and continue it

**Where:** the repository root, with the click target from day 00.
**Why this step exists:** this is the claim of the day. Decide on your runs before you start. At most 52 requests for one
kill and one resume.

**Run this:**

    export CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"
    export CARTOGRAPHER_MAX_TOKENS=8192
    read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k

    .venv/bin/python -m cartographer.graph "$CARTOGRAPHER_TARGET" & echo $!

Wait for the line `node       digest wrote ['digest']`. Then, with the number that was printed first:

    kill -9 <that number>
    ls -la .cartographer
    uv run python -m cartographer.graph --resume "$CARTOGRAPHER_TARGET"

**What each part does:**

- `&` runs the scan in the background, and `echo $!` prints its process id. It uses `.venv/bin/python` directly, because
  with `uv run` the id would be the one of `uv`.
- `kill -9` sends `SIGKILL` to that one process. Use the id, never a name: a name can match other programs.
- After `digest`, the scan is waiting for the map. Everything it read has been saved.

**Check it:** the resumed run of the recorded build:

    resuming   at synthesise
    state      pass 0  calls  15  messages  83  visited  29  symbols   0  open  0  asked  0
    node       synthesise wrote ['asked', 'calls', 'questions', 'repo_map', 'symbols']
    state      pass 0  calls  16  messages  83  visited  29  symbols  31  open  0  asked  0
    stopped    done, 0 still open
    wrote maps/click.md
    [meter] 1 calls  in 70703  out 3163  $0.0000

One request. In the second recorded run the kill came after the fifth exploring turn. That one was `resuming   at
explore`, and it took 16 requests.

If you do not want to continue a killed scan, delete it: `rm -r .cartographer`. It holds source code.

## Step 10 — Write `docs/durability.md`

**Where:** `docs/durability.md` — new file.
**Why this file exists:** anyone who runs this should know what it leaves on their disk.

This is the recorded build's version. Use your own numbers.

**Add this code:**

    # Surviving a killed run

    `python -m cartographer.graph` saves its state to disk after every step. If the process dies, the scan can continue in
    a new one:

        uv run python -m cartographer.graph /path/to/the/repository
        uv run python -m cartographer.graph --resume /path/to/the/repository

    `python -m cartographer.mapper` and the MCP server's `map_repo` do not save anything. If they die, the run is lost.

    Docs: https://docs.langchain.com/oss/python/langgraph/checkpointers

    ## What is on disk, and how to delete it

    The file is `.cartographer/scans.sqlite`, in the folder where the command was started. **While a scan is unfinished, it
    holds source code from the scanned repository and everything the model wrote.** It is not encrypted.

    - The folder is readable only by you, and git ignores it.
    - The agent's file tools do not list it and refuse to open it.
    - When the map has been written, the saved scan is deleted and its space in the file is overwritten.
    - To delete everything yourself: `rm -r .cartographer`. Do it if you will not continue an unfinished scan. There may be
      `-wal` and `-shm` files next to the database after a kill, and they hold data too.

    ## Killed for real

    31 December 2026, click `8.5.0` (`8b19813f`), `nvidia/nemotron-3.5-super-vl:free`, `CARTOGRAPHER_MAX_TOKENS=8192`. Two runs, planned
    first, neither repeated. Each scan ran in its own process and was killed with `SIGKILL`, which a program cannot catch.
    Each was continued in a new process.

    | | Killed while waiting for the map | Killed in the middle of exploring |
    |---|---|---|
    | Requests sent before the kill | 16, the last one unanswered | 5 |
    | What was saved | 15 requests' worth: 83 messages, 29 files read | the starting state only |
    | Continued at | `synthesise` | `explore` |
    | Requests after the kill | **1** | **16**, all five again and the rest |
    | Finished | yes | yes |

    **A kill costs the step it lands in.** The state is saved between steps, and `explore` is one step with up to 15
    requests in it. A saver on disk does not change that. Smaller steps would.

    The request limit does not see what a kill lost. In the second run the state counted 16 requests at the end, and 21 had
    been sent.

    ## In memory is not on disk

    On Day 15 a failed step was continued with `InMemorySaver`, inside the same running program. That saver keeps its
    checkpoints in a dictionary. `tests/test_durability.py` kills a process that uses it, with a scripted model, and the
    next process finds nothing to resume. The same test with the file on disk needs only the one missing request.

    `MemorySaver` is the same class under an older name.

    ## Observed with langgraph 1.3.6 and langgraph-checkpoint-sqlite 3.2.0

    - `RepoMap`, `Symbol` and `Finding` come back from SQLite as the same records. With the default settings each type
      also logs a warning: "Deserializing unregistered type ... This will be blocked in a future version."
      `checkpoints.py` names the three types, and the warning is gone.
    - `durability` is `sync`, `async` or `exit`, and the default is `async`. With `sync` a step's state is written before
      the next step starts. With `exit` it is written when the run ends, so a killed run has nothing.
    - `SqliteSaver.from_conn_string()` returns a context manager. Passing it to `compile` without `with` is a `TypeError`.
    - SQLite does not overwrite deleted rows unless `secure_delete` is on. Without it, source code was still in the file
      after the scan was deleted.

    ## Things to know

    - A scan is found by the full path of the repository. If the code changes between the kill and `--resume`, the map is
      written from what was read before the change.
    - An unfinished scan is not overwritten. Starting the same repository again stops with a message.
    - Two scans of the same repository at the same time are not supported.

**What each part does:**

- **What is on disk** comes first, because it matters even to people who never kill anything.
- **Killed for real** has both runs, the good one and the bad one.
- **Observed** is what your versions do.

**Check it:** every number in the file is one you saw in your own output.

## Step 12 — Lint, types, tests

**Where:** the repository root
**Why this step exists:** the project's three quality gates, the same ones CI runs on every push.

**Run this:**

    uv run ruff check . && uv run ruff format .
    uv run mypy src
    uv run pytest -q

**What each part does:** `ruff check .` lints every file and `ruff format .` rewrites formatting in
place (the `&&` formats only if the lint passed). `mypy src` type-checks the package. `pytest -q`
runs the whole suite quietly.

**Check it:** all three clean.

## Step 13 — Commit, merge and tag the day

**Where:** the repository root.
**Why this step exists:** one branch per day, merged the same day, so every day is one diff you
can read back later.

Before you commit, run `git status` and check that `.cartographer/` is not listed and no `.sqlite`
file is about to be staged. A checkpoint file in a repository is a copy of
source code and model output.

**Run this:**

    git add -A
    git commit -m "Day-19 | <your name> | Add. Checkpoints so a killed run resumes from its last node"

Then bring the day onto your local `main` and tag it:

    git checkout main
    git merge day-19-durability
    git tag day-19

**What each part does:**

- `git add -A` stages every change, including new and deleted files.
- `git commit -m "..."` records them as one commit, in the series' commit format from Day 00, Step 12; `Add` because checkpointing is new.
- `git checkout main` switches back to the main branch.
- `git merge day-19-durability` brings today's commit onto `main`. Because `main` has not moved
  since you branched, git simply moves `main` forward to your commit (a **fast-forward**). If
  `main` already contains the branch, it prints `Already up to date.` and changes nothing.
- `git tag day-19` puts a local bookmark on the finished day, so `git diff day-18 day-19`
  shows exactly what today changed.

**Check it:**

    git log --oneline -1

The top commit is today's, with `tag: day-19` beside it, on `main`.

## Before you call it done

- You killed a real scan by its process id and continued it, and `maps/click.md` exists
- You know how many requests your kill cost, and which step it landed in
- `uv run pytest -q` green with no `OPENROUTER_API_KEY` set
- `git status` does not list `.cartographer/`
- No unfinished scan is left on your disk that you do not want: `ls -la .cartographer`
- `docs/durability.md` has your own versions and numbers
- You can say why a better saver would not have saved the requests inside `explore`
