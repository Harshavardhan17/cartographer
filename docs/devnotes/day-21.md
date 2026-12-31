# Day 21: The whole explorer, rebuilt as a graph with an approval gate

Dev notes for this day's post: [read the post](https://harshakatkam.dev/week-three-payoff-the-graph).
Step numbers follow the full build guide; steps only the repository owner needs, such as publishing to GitHub, are left out. New here? Start with [how to use these notes](README.md).

---

**Today's build:** one graph, one entry point, one thread

Today the old script goes, and everything that maps a repository uses the graph: the command line and the MCP server.
Both stop at the same question. The server can show a waiting map. It cannot approve it.

Then you compare the graph with the old script, with real runs, and write down what the comparison does not show.

Time: about three hours.

## Where you are starting from

`~/workspace/personal/cartographer` on `main`, with Day 20 merged:

- `src/cartographer/mapper.py` — helpers the graph uses, and also the old script: `map_repo` and `main`.
- `src/cartographer/graph.py` — six nodes, and a `main` with `--resume`, `--show`, `--approve` and `--reject`.
- `src/cartographer/server.py` — `map_repo` with its checks: the key, the allowed folders, the question about the commit,
  the lock. Its worker `rendered_map` still calls the old script.
- `tests/test_graph.py` — the Day 15 test that compares the graph with the old script.

**Check the target is ready.** The repository the agent maps was cloned and pinned on day 00.
Confirm it is still in place before you start:

    echo "$CARTOGRAPHER_TARGET"
    git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD

The first line should print the expanded path of `~/workspace/personal/targets/click`, the second
`8b19813f2bfca99f1018a587a8cf54fc959f2e5d`, the commit behind click's `8.5.0` tag. An empty first
line means your shell profile is not setting the variable; a different commit means the checkout has
moved. Either way, go back to day 00's clone step before continuing.

Every run today is on this target, so that it can be compared with the earlier days.

## Files you will touch today

| File | New or edited | What it is for |
|---|---|---|
| `src/cartographer/mapper.py` | edited | loses `map_repo` and `main`; the helpers stay |
| `src/cartographer/state.py`, `src/cartographer/revisions.py` | edited | the state keeps which commit was read |
| `src/cartographer/checkpoints.py` | edited | another folder for saved scans, and a readable error |
| `src/cartographer/graph.py` | edited | `scan` and `waiting_map`, shared by the command and the server |
| `src/cartographer/server.py` | edited | `map_repo` runs the graph and returns the waiting map |
| `pyproject.toml` | edited | the command `cartographer` |
| `tests/test_graph.py` | edited | the comparison keeps its meaning without the old script |
| `tests/test_server.py`, `tests/test_approval.py`, `tests/test_durability.py` | edited | the same checks on the new worker |
| `tests/test_server_approval.py` | new | what the server does at the question, and that it cannot answer it |
| `docs/week-three.md` | new | what the week added, all the numbers, and what they do not show |
| `docs/` (`approval`, `durability`, `graph`, `mcp`) | edited | the new command, and who is asked |

## Commands and tools today

| Command | What it does |
|---|---|
| `echo "$CARTOGRAPHER_TARGET"` | Readiness check, part one: prints the path of the pinned click checkout |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Readiness check, part two: prints the target's commit, which must be click `8.5.0`'s |
| `cd ~/workspace/personal/cartographer` | Moves you into the project |
| `git checkout main` | Switches to the main branch, which holds every finished day |
| `git checkout -b day-21-one-graph` | Creates today's branch and switches to it |
| `git branch --show-current` | Prints the branch you are on |
| `uv pip install -e ".[dev]"` | Reinstalls the project with its dev tools, which writes the new `cartographer` command into `.venv` |
| `uv run pytest -q` | Runs the whole test suite quietly |
| `read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k` | Asks for your API key without echoing it and exports it for this shell only (zsh syntax) |
| `uv run ruff check . && uv run ruff format .` | Lints every file, then reformats them if the lint passed |
| `uv run mypy src` | Type-checks the package in strict mode |
| `git add -A` | Stages every change, new files included |
| `git commit -m "..."` | Records the staged changes as one commit |
| `git merge day-21-one-graph` | Brings today's branch onto `main` (run after `git checkout main`) |
| `git tag day-21` | Puts a local bookmark on the finished day |
| `git log --oneline -1` | Shows the newest commit, with its tag |
| `git grep -n "mapper.map_repo\|cartographer.mapper"` | Finds everything that still points at the old script |
| `git show day-20:src/cartographer/mapper.py` | Prints a file as it was on that day |
| `export CARTOGRAPHER_MAX_TOKENS=8192` | Raises the reply cap for this shell |
| `uv run cartographer "$CARTOGRAPHER_TARGET"` | Scans click, then stops at the question |
| `uv run cartographer --show "$CARTOGRAPHER_TARGET"` | Prints the waiting map and how to answer |
| `uv run python -m cartographer.probe` | Lists what the MCP server offers |

New tools today: none

## Step 1 — Create today's branch

**Where:** the repository root, `~/workspace/personal/cartographer`
**Why this step exists:** one branch per day keeps the day's change readable as a single diff.

**Run this:**

    cd ~/workspace/personal/cartographer
    git checkout main
    git checkout -b day-21-one-graph

**What each part does:**

- `cd ~/workspace/personal/cartographer` moves you into the project, so every later command runs
  against it.
- `git checkout main` switches to the main branch, which holds every finished day, yesterday's
  included.
- `git checkout -b day-21-one-graph` creates a new branch with that name from there and switches
  to it. `-b` is "create, then switch".

**Check it:**

    git branch --show-current

It should print `day-21-one-graph`.

## Step 2 — Run the old script one last time

**Where:** the repository root.
**Why this step exists:** once it is gone you cannot measure it. Run it with the settings you will use for the graph.

**Run this:**

    export CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"
    export CARTOGRAPHER_MAX_TOKENS=8192
    read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k

    uv run python -m cartographer.mapper "$CARTOGRAPHER_TARGET"

**What each part does:** the last line is the three nested calls from week one. At most 18 requests. It writes its map
without asking.

**Check it:** note the `[meter]` line and the name of the file it wrote. The recorded run took 16 requests and 406,384
tokens in.

## Step 3 — Remove it

**Where:** `src/cartographer/mapper.py` — edit to an existing file.
**Why this change exists:** two ways to do one job have to be kept correct twice, and only one of them asks a person.

Delete `map_repo`, `main` and the last two lines with `__name__`. Change the import from `cartographer.agent` to
`Message, post`. Everything else stays, because the graph uses it.

**Run this:**

    git grep -n "mapper.map_repo\|cartographer.mapper"

**What each part does:** it finds what still points at the old script. In code, that is the server and two test files.

**Check it:** the next steps fix each of them.

## Step 4 — Remember which commit was read

**Where:** `src/cartographer/revisions.py` and `src/cartographer/state.py` — edit.
**Why this change exists:** a waiting map can be read days later. It has to say which code it is about.

**Add this code** at the end of `revisions.py`:

    def label(root: pathlib.Path) -> str:
        if not (root / ".git").exists():
            return "no recorded commit"
        head = commit_for(root, "HEAD")
        return f"{head} plus uncommitted changes" if dirty(root) else head

In `state.py`, add `commit: str` under `gated` in `Scan`, add the argument `commit: str = ""` to `start`, and set
`"commit": commit` in what it returns.

**What each part does:** `label` gives the commit, and adds a note if there are uncommitted changes. A folder without git
gets a plain sentence.

**Check it:** `uv run mypy src` is clean for these two files.

## Step 5 — A folder for saved scans, and an error you can read

**Where:** `src/cartographer/checkpoints.py` — edit to an existing file.
**Why this change exists:** an editor may start the server in a folder where it cannot write.

**Add this code** in place of the whole file:

    import contextlib
    import hashlib
    import os
    import pathlib
    import sqlite3
    from collections.abc import Iterator

    from langchain_core.runnables import RunnableConfig
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
    from langgraph.checkpoint.sqlite import SqliteSaver

    from cartographer.records import Finding, RepoMap, Symbol

    STATE_VARIABLE = "CARTOGRAPHER_STATE_IN"
    DATABASE = pathlib.Path(os.environ.get(STATE_VARIABLE, ".")) / ".cartographer" / "scans.sqlite"
    SAVED_TYPES = [(kind.__module__, kind.__name__) for kind in (RepoMap, Symbol, Finding)]

    class CheckpointError(Exception):
        pass

    def thread_name(root: pathlib.Path) -> str:
        fingerprint = hashlib.sha256(str(root.resolve()).encode()).hexdigest()[:8]
        return f"{root.name}-{fingerprint}"

    def run_config(thread: str, recursion_limit: int) -> RunnableConfig:
        return {"configurable": {"thread_id": thread}, "recursion_limit": recursion_limit}

    @contextlib.contextmanager
    def durable_saver(database: pathlib.Path) -> Iterator[SqliteSaver]:
        try:
            database.parent.mkdir(mode=0o700, exist_ok=True)
            database.parent.joinpath(".gitignore").write_text("*\n")
            opened = sqlite3.connect(database, check_same_thread=False)
        except (OSError, sqlite3.Error) as error:
            raise CheckpointError(
                f"a scan cannot be saved in {database.parent.absolute()} ({error}). "
                f"Set {STATE_VARIABLE} to a folder you can write to"
            ) from error
        with contextlib.closing(opened) as connection:
            connection.execute("PRAGMA secure_delete = ON")
            serde = JsonPlusSerializer(allowed_msgpack_modules=SAVED_TYPES)
            yield SqliteSaver(connection, serde=serde)

**What each part does:**

- `CARTOGRAPHER_STATE_IN` names the folder that `.cartographer/` goes into. The last part of the path stays the same, so
  the agent's tools still refuse to open it.
- `CheckpointError` says where saving failed and what to set.

**Check it:** `uv run pytest -q tests/test_durability.py`.

## Step 6 — One function that scans, for everyone

**Where:** `src/cartographer/graph.py` — edit to an existing file.
**Why this change exists:** the command and the server must not have two copies of the same rules.

Delete `map_repo`. Add this above `ask`, and change the command name in `ask` and `arguments` to `cartographer`.

**Add this code:**

    class ScanError(Exception):
        pass

    @contextlib.contextmanager
    def saved_scan(root: pathlib.Path) -> Iterator[tuple[Any, SqliteSaver, RunnableConfig]]:
        thread = checkpoints.thread_name(root)
        config = checkpoints.run_config(thread, backstop(start(root, 1)["max_passes"]))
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

    def scan(root: pathlib.Path, max_turns: int, commit: str, carry_on: bool = False) -> Scan:
        """Run until the question. Never answers it."""
        with saved_scan(root) as (compiled, saver, config):
            saved: Any = compiled.get_state(config)
            if saved.interrupts:
                raise ScanError(f"a map of {root} is already waiting for an answer")
            entry: Scan | None = None
            if not saved.next:
                saver.delete_thread(checkpoints.thread_name(root))
                entry = start(root, max_turns, gated=True, commit=commit)
            elif not carry_on or saved.values["commit"] != commit:
                raise ScanError(
                    f"an unfinished scan of {root} is saved. Continue it in a terminal with "
                    f"--resume, or delete {checkpoints.DATABASE.parent.absolute()} to start again"
                )
            drive(compiled, entry, config)
            final: Scan = compiled.get_state(config).values
            return final

**What each part does:**

- `saved_scan` opens the checkpoint file and gives you the graph for one repository.
- `shown` is the map as text, with the repository and the commit at the end.
- `waiting_map` returns the state if a question is waiting, and creates nothing if there is no file.
- `scan` runs until the question, and never answers it. It refuses to replace a map that is waiting. With `carry_on` it
  continues a scan that stopped, but only for the same commit.

Then replace `main`.

**Add this code:**

    def main() -> None:
        chosen = arguments()
        root: pathlib.Path = chosen.root
        try:
            if chosen.show or chosen.approve or chosen.reject is not None:
                answer(root, chosen)
            elif chosen.resume:
                carry_on(root)
            elif waiting := waiting_map(root):
                ask(root, waiting)
                raise ScanError("this scan is waiting for an answer")
            else:
                mapper.header(root)
                ask(root, scan(root, 14, revisions.label(root)))
        except (ScanError, checkpoints.CheckpointError, revisions.RevisionError) as error:
            sys.exit(str(error))

    def answer(root: pathlib.Path, chosen: argparse.Namespace) -> None:
        waiting = waiting_map(root)
        if waiting is None:
            raise ScanError(f"no map of {root} is waiting for an answer")
        if chosen.show:
            print(shown(waiting))
            ask(root, waiting)
        elif chosen.approve:
            carry_on(root, {"approved": True})
        elif chosen.reject.strip():
            carry_on(root, {"approved": False, "note": chosen.reject.strip()})
        else:
            raise ScanError("a rejection needs a reason")

    def carry_on(root: pathlib.Path, reply: dict[str, Any] | None = None) -> None:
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

**What each part does:** `main` decides which of three things you want: answer, carry on, or scan. `carry_on` is the only
place in the package that passes an answer into the graph.

## Step 7 — A command with a name

**Where:** `pyproject.toml` — edit to an existing file.
**Why this change exists:** there is one way in now, so it gets a short name.

**Add this code** under `[project.scripts]`:

    cartographer = "cartographer.graph:main"

**Run this:**

    uv pip install -e ".[dev]"
    uv run cartographer --help

**What each part does:** the first line installs the project again, which creates the command.

**Check it:** the help lists `--resume`, `--show`, `--approve` and `--reject`.

## Step 8 — The server runs the graph

**Where:** `src/cartographer/server.py` — edit to an existing file.
**Why this change exists:** until now the server returned a map that nobody had been asked about.

Import `checkpoints` and `graph` instead of `mapper`, `Scan` from `cartographer.state`, and `shlex`. Add
`graph.ScanError` and `checkpoints.CheckpointError` to `REFUSALS`. Then replace `rendered_map`.

**Add this code:**

    def rendered_map(root: pathlib.Path, max_turns: int, commit: str) -> str:
        with MAPPING:
            previous = tools.SANDBOX
            try:
                waiting = graph.waiting_map(root)
                return for_a_person(waiting or graph.scan(root, max_turns, commit, carry_on=True))
            finally:
                tools.set_sandbox(previous)

    def for_a_person(waiting: Scan) -> str:
        folder = shlex.quote(str(checkpoints.DATABASE.parent.parent.absolute()))
        return (
            f"This map is waiting for a person. Nobody has approved it, and it has not been "
            f"written to a file. Show it to them. This server cannot approve it; they answer in "
            f"a terminal:\n\n"
            f"    cd {folder} && cartographer --show {shlex.quote(waiting['root'])}\n\n"
            f"{graph.shown(waiting)}"
        )

**What each part does:**

- The lock and the `finally` are as before: one scan at a time, and the served folder is put back.
- Inside the lock it looks for a waiting map first. If two calls arrive together, the second gets the map of the first.
- `for_a_person` says that nobody has approved the map, that this server cannot, and how to read it in a terminal. It
  does not print the command that approves.

In `mapped`, after the check for `.git`, add:

    waiting = graph.waiting_map(target)
    if waiting:
        return for_a_person(waiting)

and end the function with `return rendered_map(target, budget, revisions.label(target))`. In the description of `map_repo`,
say that the result is a draft which waits for a person, and that no tool can approve it.

**Do not add a tool that approves.** The one who calls a tool is usually a model. It would be accepting its own request.

**Check it:** `uv run python -m cartographer.probe` lists the same five tools as before.

## Step 9 — Keep what the Day 15 test proved

**Where:** `tests/test_graph.py` — edit to an existing file.
**Why this change exists:** the test compared the graph with a function that is gone. What it proved is still worth
checking.

**Add this code** in place of the old comparison test:

    def three_calls(repo: pathlib.Path, max_turns: int) -> RepoMap:
        """The scan as it was before the graph: three calls, one inside the other."""
        tools.set_sandbox(repo)
        return mapper.synthesise(
            repo.name, mapper.evidence(agent.explore(mapper.TASK, max_turns=max_turns))
        )

    def test_a_scan_with_nothing_to_go_back_for_sends_the_same_requests_as_three_calls(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        monkeypatch.setattr(trust, "marker", lambda: "UNTRUSTED-fixed")
        sent_by_graph = install(monkeypatch)
        by_graph = graph.SCAN.invoke(graph.start(repo, 4))["repo_map"]
        sent_by_calls = install(monkeypatch)
        by_calls = three_calls(repo, 4)

        assert len(sent_by_graph) == len(TURNS)
        assert sent_by_graph == sent_by_calls
        assert by_graph == by_calls == READ_MAP

**What each part does:**

- `three_calls` is the old script in one expression, built from the helpers the graph uses today.
- The test compares every request that was sent. The graph may only do more when it has something to go back for.

Replace the test of both commands with one for the single command, and use `graph.SCAN.invoke(...)` where a test called
`graph.map_repo`.

**Check it:** `uv run pytest -q tests/test_graph.py` passes.

## Step 10 — Keep every check on the server

**Where:** `tests/test_server.py` — edit to an existing file.
**Why this change exists:** a protection does not stop mattering because the code behind it changed.

Change the stand-in from `mapper.map_repo` to `graph.scan`, and let it return a state with a finished map. Run it in a
temporary folder. Change only what the reply looks like in two tests. Do not delete any test.

**What each part does:** the tests for the key, the allowed folders, the commit question, the sealed state, the lock and
the folder that is put back all stay, and now they check the new worker.

**Check it:** `uv run pytest -q tests/test_server.py` passes with as many tests as before.

## Step 11 — Test the server at the question

**Where:** `tests/test_server_approval.py` — new file.
**Why this file exists:** "it cannot approve" is a claim, so it gets a test. The model and the answers are scripted.

**Add this code:**

    import asyncio
    import pathlib
    from typing import Any

    import httpx
    import pytest
    from mcp import Client

    from cartographer import agent, checkpoints, graph, mapper, probe, server, tools
    from test_graph import READ_MAP, TURNS, command, install
    from test_server import advertised_tools, answered, ask, call, resources, templates

    @pytest.fixture
    def served(
        desk: pathlib.Path, checkout: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> pathlib.Path:
        """A server for the checkout, with a scripted model and the real graph."""
        monkeypatch.setenv("OPENROUTER_API_KEY", "not-a-real-key")
        monkeypatch.setattr(server, "SERVING", checkout.resolve())
        monkeypatch.setattr(tools, "SANDBOX", checkout.resolve())
        install(monkeypatch)
        return checkout.resolve()

    def test_the_server_stops_at_the_question_and_writes_nothing(
        served: pathlib.Path, desk: pathlib.Path
    ) -> None:
        text = probe.text_of(call("map_repo", answered(served)))

        assert text.startswith("This map is waiting for a person.")
        assert mapper.render(READ_MAP).rstrip() in text
        assert f"cd {desk.resolve()} && cartographer --show {served}" in text
        assert "--approve" not in text
        assert not (desk / "maps").exists()

    def test_a_waiting_map_is_shown_again_without_a_question_or_a_request(
        served: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        first = probe.text_of(call("map_repo", answered(served)))
        sent = install(monkeypatch, turns=[])

        again = probe.text_of(call("map_repo", ask(served)))

        assert again == first
        assert sent == []

    def test_nothing_the_server_offers_can_answer_the_question(
        served: pathlib.Path, desk: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        request = answered(served)
        call("map_repo", request)
        install(monkeypatch, turns=[])

        for word in ("yes", "approve", "approved", "true", "--approve", "publish"):
            for field in ("commit", "request_state"):
                call("map_repo", request | {field: word})
        for tool in advertised_tools():
            properties = tool.input_schema["properties"]
            call(
                tool.name,
                {
                    name: 1 if kind["type"] == "integer" else "approve"
                    for name, kind in properties.items()
                },
            )

        assert graph.waiting_map(served) is not None
        assert not (desk / "maps").exists()
        assert [tool.name for tool in advertised_tools() if "approve" in str(tool.input_schema)] == []
        assert "approve" not in f"{resources()} {templates()}"

    def test_a_person_answers_the_servers_map_in_a_terminal(
        served: pathlib.Path, desk: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        call("map_repo", answered(served))
        install(monkeypatch, turns=[])

        command(monkeypatch, "--approve", served)

        assert (desk / "maps" / "sample.md").read_text() == mapper.render(READ_MAP)
        assert graph.waiting_map(served) is None

    def test_a_scan_the_provider_stopped_is_carried_on_by_the_next_call(
        served: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def refused(*_: Any, **__: Any) -> None:
            raise httpx.HTTPError("429 Too Many Requests")

        request = answered(served)
        monkeypatch.setattr(mapper, "post", refused)
        assert "429" in probe.text_of(call("map_repo", request))
        sent = install(monkeypatch, turns=TURNS[-1:])

        text = probe.text_of(call("map_repo", request))

        assert text.startswith("This map is waiting for a person.")
        assert len(sent) == 1

    def test_a_stopped_scan_of_another_commit_is_not_carried_on(
        served: pathlib.Path, monkeypatch: pytest.MonkeyPatch, add_commit: Any
    ) -> None:
        monkeypatch.setattr(
            agent, "post", lambda *_, **__: (_ for _ in ()).throw(httpx.HTTPError("429"))
        )
        call("map_repo", answered(served))
        add_commit("extra.py")
        sent = install(monkeypatch)

        result = call("map_repo", answered(served))

        assert probe.failed(result) is True
        assert "an unfinished scan" in probe.text_of(result)
        assert sent == []

    def test_a_server_that_cannot_save_says_where_and_spends_nothing(
        served: pathlib.Path, monkeypatch: pytest.MonkeyPatch, desk: pathlib.Path
    ) -> None:
        (desk / "file").write_text("")
        request = answered(served)
        monkeypatch.setattr(checkpoints, "DATABASE", desk / "file" / ".cartographer" / "scans.sqlite")
        sent = install(monkeypatch)

        result = call("map_repo", request)

        assert probe.failed(result) is True
        assert checkpoints.STATE_VARIABLE in probe.text_of(result)
        assert sent == []

    def test_two_calls_at_once_make_one_scan_and_both_get_its_map(
        served: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        request = answered(served)
        sent = install(monkeypatch)

        async def action() -> list[str]:
            async with Client(server.mcp) as client:
                both = [client.call_tool("map_repo", request) for _ in range(2)]
                return [probe.text_of(result) for result in await asyncio.gather(*both)]

        first, second = asyncio.run(action())

        assert first == second
        assert len(sent) == len(TURNS)

    def test_a_scan_never_replaces_a_map_that_is_waiting(
        served: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        graph.scan(served, 4, "one")
        sent = install(monkeypatch)

        for carry_on in (False, True):
            with pytest.raises(graph.ScanError, match="already waiting"):
                graph.scan(served, 4, "one", carry_on=carry_on)

        assert sent == []

**What each part does:**

- `served` is the real server and the real graph, with a scripted model.
- The first two check that it stops and writes nothing, and that asking again costs nothing.
- **`..._can_answer_the_question`** sends approving words in the arguments of `map_repo`, and then in every argument of every
  tool. The map must still be waiting.
- **`..._in_a_terminal`** answers from the command line, with a scripted yes.
- The next two stop a scan with an error. The next call carries it on, but not if the commit has changed.
- The last ones cover a folder that cannot be written, two calls at once, and a map that must not be replaced.

**Check it:**

    uv run pytest -q

Everything passes: 221 in the recorded build.

## Step 12 — Scan with the graph, and compare

**Where:** the repository root, in the same shell as step 2.
**Why this step exists:** it is the other half of the measurement. One run, planned, and kept whatever it shows.

**Run this:**

    uv run cartographer "$CARTOGRAPHER_TARGET"

**What each part does:** at most 36 requests. It stops at the question. You do not have to answer it to compare.

**Check it:** the recorded build made this scan through the MCP server, with the project's own client. It took 16
requests and 444,468 tokens in, and it went back for nothing.

Now open ten symbols from each map in the source. Check the name and the line. Look for symbols with a line number that
cannot be right. In the recorded old map there were four with line 0, all in files it had never opened.

## Step 13 — Write `docs/week-three.md`

**Where:** `docs/week-three.md` — new file. Update `docs/approval.md`, `docs/durability.md`, `docs/graph.md` and
`docs/mcp.md` where they describe the old script.
**Why this file exists:** it puts all the numbers in one place, with the ones that do not help.

This is the recorded build's version. Use your own runs.

**Add this code:**

    # Week three: one graph

    There is one way to map a repository now. The command `cartographer` and the MCP server's `map_repo` both run
    `graph.scan`, and both stop at the same question. The three nested calls from week one are gone from the package.

        START -> explore -> digest -> synthesise -> approve -> publish -> END
                              ^            |           |
                              +-- expand <-+-----------+

    `expand` is reached when the map names a file nobody read, or when a person rejects the map.

    ## What each day added

    | Day | Added | What it changes |
    |---|---|---|
    | 15 | the same three steps as a graph | each step has a name, and can be watched |
    | 16 | a rule for each key in the state | a later step no longer wipes what an earlier one wrote |
    | 17 | one branch | a decision that can be tested alone |
    | 18 | a loop with two limits | files the map names get read |
    | 19 | the state on disk | a killed scan can be continued |
    | 20 | a question for a person | nothing is written before a yes |

    It took 26 more packages (53 to 79 in the lock file). `mapper.py` and `graph.py` together are 434 lines. `mapper.py` alone was
    124 on Day 14.

    ## The graph and the old script, measured

    Every finished map of click from this week, with the model's own cost and a check against click's syntax tree. "Name in
    the file" means that the symbol exists in the file the map names. A leading `click.` is allowed, because users of the library
    write it so. This is the rule of the eval from Day 25, see `docs/evals.md`. "Line right" accepts each line where a declaration of
    that name starts.

    One name in the row of Day 20, `click.CliRunner`, is in the file, but users cannot use it under that name.
    Its `click.group` points at the first of several declarations, which counts as right here. `docs/approval.md` is stricter there.

    | Run on click `8.5.0` | Requests | Tokens in | Model time | Symbols | Name in the file | Line right |
    |---|---|---|---|---|---|---|
    | Day 15, three calls, 8 turns | 10 | 176,781 | 57 s | 27 | 27 | 26 |
    | Day 15, graph without the loop | 8 | 504,681 | 117 s | 26 | 26 | 26 |
    | Day 16, graph without the loop | 16 | 423,238 | 96 s | 35 | 35 | 31 |
    | Day 18, graph with the loop | 20 | 402,547 | 119 s | 37 | 37 | 37 |
    | Day 19, killed and continued | 16 | 520,614 | 98 s | 31 | 31 | 27 |
    | Day 19, killed earlier and continued | 21 | 469,545 | 97 s | 16 | 16 | 16 |
    | Day 20, graph, stopped at the question | 20 | 2,836,001 | 414 s | 15 | 15 | 15 |
    | **Day 21, graph, through the MCP server** | 16 | 444,468 | 112 s | 21 | 21 | 20 |
    | **Day 21, the old three calls** | 16 | 406,384 | 142 s | 26 | 26 | 20 |

    The last two rows were made for this comparison: the same model, the same settings, 14 turns, one after the other, one run
    each, planned first. The old script is the code as it was on Day 20.

    **Neither is clearly better.** All names are right in both. The graph's map has one wrong line of 21, and the script's map has six of 26. On
    the score of Day 25 the script is ahead, 0.91 against 0.83, because its map has more of the names and files that are used most.

    Nothing was open after the graph's first map, so it did not go back. In that case it
    sends the same requests as the three calls, and a test checks that. The differences between the two rows are the model's.

    **One difference is not chance.** Four of the script's six wrong lines are for symbols in files it had never opened, `types.py`,
    `utils.py`, `termui.py` and `testing.py`. All four have the line number 0. The script wrote that map to disk without a word.
    The graph has a check for exactly this. It would have gone back for those files, and then asked before writing.

    ## What this comparison cannot show

    - **Whether the graph makes better maps.** One run each is not enough, and no row stands out.
    - **Whether the claims are true, or what is missing.** Only names and lines were checked, by a program.
    - **A trend over the week.** The rows differ in turn limits, reply limits, prompts and code.
    - **Another repository.** All of this is click.
    - **What a person would decide.** The scan from Day 21 stopped at the question and has not been answered.

    The graph changes what happens when something goes wrong. Nothing here shows that the answers got better.

    ## Why the server cannot approve

    `map_repo` starts a scan, stops at the question and returns the waiting map. Asked again, it returns the same map without
    a request. There is no tool to approve or reject it.

    The one who calls an MCP tool is usually a model. A tool called "approve" would let the model that asked for the map also
    accept it. So the answer has to come from the command line. `tests/test_server_approval.py` calls every tool with
    approving words in every argument, and checks that the map is still waiting.

    **This is not a lock.** A model that can also run commands in your terminal can run this one too. The server does not
    offer it and does not print the command, but it cannot stop it.

**What each part does:**

- The big table has every finished map, not only the good ones.
- **What this comparison cannot show** is as long as the result on purpose.
- **Why the server cannot approve** says what the barrier is, and that it is not a lock.

**Check it:** every number in the file comes from one of your own runs.

## Step 15 — Lint, types, tests

**Where:** the repository root
**Why this step exists:** these are the project's quality gates, the same ones CI runs on every push.

**Run this:**

    uv run ruff check . && uv run ruff format .
    uv run mypy src
    uv run pytest -q

**What each part does:** lint and format, type-check `src`, run the suite.

**Check it:** all three clean.

## Step 16 — Commit, merge and tag the day

**Where:** the repository root.
**Why this step exists:** one branch per day, merged the same day, so every day is one diff you
can read back later.

Before you commit, read the diff with `git diff`. Check that nothing still imports
`mapper.map_repo`, that no test writes into the repository's own `maps/` or `.cartographer/`, and
that `.cartographer/` is still ignored.

**Run this:**

    git add -A
    git commit -m "Day-21 | <your name> | Update. One graph for the command and the server, with no approve tool"

Then bring the day onto your local `main` and tag it:

    git checkout main
    git merge day-21-one-graph
    git tag day-21

**What each part does:**

- `git add -A` stages every change, including new and deleted files.
- `git commit -m "..."` records them as one commit, in the series' commit format from Day 00, Step 12; `Update` because it changes how existing pieces run rather than adding a feature.
- `git checkout main` switches back to the main branch.
- `git merge day-21-one-graph` brings today's commit onto `main`. Because `main` has not moved
  since you branched, git simply moves `main` forward to your commit (a **fast-forward**). If
  `main` already contains the branch, it prints `Already up to date.` and changes nothing.
- `git tag day-21` puts a local bookmark on the finished day, so `git diff day-20 day-21`
  shows exactly what today changed.

**Check it:**

    git log --oneline -1

The top commit is today's, with `tag: day-21` beside it, on `main`.

## Before you call it done

- `git grep -n "mapper.map_repo" src tests` matches nothing
- The server lists five tools, and none of them approves
- `tests/test_server.py` has every test it had before
- `docs/week-three.md` has your own numbers, with the rows that do not help
- `uv run pytest -q` green with no `OPENROUTER_API_KEY` set
- You can say what the graph changed, and what you still do not know
- No scan is waiting on your disk that you have forgotten
