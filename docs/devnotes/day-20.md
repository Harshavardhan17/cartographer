# Day 20: Interrupt, inspect, resume: keeping a human in the loop

Dev notes for this day's post: [read the post](https://harshakatkam.dev/human-in-the-loop-interrupt).
Step numbers follow the full build guide; steps only the repository owner needs, such as publishing to GitHub, are left out. New here? Start with [how to use these notes](README.md).

---

**Today's build:** the map does not reach disk until a person says so

Today the scan stops before it writes its map, and asks a person. The program does not wait. It saves the question in the
checkpoint file from Day 19 and ends. The answer can come later, from another terminal.

Time: about three hours, including reading a real map and deciding.

## Where you are starting from

`~/workspace/personal/cartographer` on `main`, with Day 19 merged:

- `src/cartographer/graph.py` — four nodes and the router. After the graph ends, `main` calls `mapper.save` and deletes
  the saved scan.
- `src/cartographer/checkpoints.py` — the saver in a private folder.
- `src/cartographer/mapper.py` — `opening`, `save`, the prompts `TASK` and `FOLLOW_UP`.
- `tests/` — `TURNS`, `READ_MAP` and `install` in `test_graph.py`, `desk` in `test_durability.py`.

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
| `src/cartographer/state.py` | edited | `gated`, whether to ask, and `notes`, what a person wrote |
| `src/cartographer/mapper.py` | edited | two prompts for a rejection, and `save` never writes over an old map |
| `src/cartographer/graph.py` | edited | the step that asks, the step that writes, and the command line for answers |
| `tests/test_approval.py` | new | scripted answers: what each one does, and what it must not do |
| `tests/conftest.py`, `tests/test_graph.py`, `tests/test_durability.py`, `tests/test_routing.py`, `tests/test_cycles.py` | edited | shared helpers, and one more step at the end of each run |
| `docs/approval.md` | new | the question, the answers, and the real map that was judged |
| `docs/durability.md` | edited | a scan that waits is on disk too |

## Commands and tools today

| Command | What it does |
|---|---|
| `echo "$CARTOGRAPHER_TARGET"` | Readiness check, part one: prints the path of the pinned click checkout |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Readiness check, part two: prints the target's commit, which must be click `8.5.0`'s |
| `cd ~/workspace/personal/cartographer` | Moves you into the project |
| `git checkout main` | Switches to the main branch, which holds every finished day |
| `git checkout -b day-20-approval-gate` | Creates today's branch and switches to it |
| `git branch --show-current` | Prints the branch you are on |
| `uv run pytest -q tests/test_approval.py` | Runs only the new approval tests |
| `uv run pytest -q` | Runs the whole test suite quietly |
| `read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k` | Asks for your API key without echoing it and exports it for this shell only (zsh syntax) |
| `uv run ruff check . && uv run ruff format .` | Lints every file, then reformats them if the lint passed |
| `uv run mypy src` | Type-checks the package in strict mode |
| `git add -A` | Stages every change, new files included |
| `git commit -m "..."` | Records the staged changes as one commit |
| `git merge day-20-approval-gate` | Brings today's branch onto `main` (run after `git checkout main`) |
| `git tag day-20` | Puts a local bookmark on the finished day |
| `git log --oneline -1` | Shows the newest commit, with its tag |
| `export CARTOGRAPHER_MAX_TOKENS=8192` | Raises the reply cap for this shell |
| `uv run python -m cartographer.graph "$CARTOGRAPHER_TARGET"` | Scans click, then stops at the question |
| `uv run python -m cartographer.graph --show "$CARTOGRAPHER_TARGET"` | Prints the map that is waiting |
| `uv run python -m cartographer.graph --approve "$CARTOGRAPHER_TARGET"` | Writes that map to `maps/` |
| `uv run python -m cartographer.graph --reject "..." "$CARTOGRAPHER_TARGET"` | Sends it back once, with your reason |

New tools today: none

Three words this day leans on, defined once here:

- **Human-in-the-loop** means a person makes a decision *inside* the run, and the run cannot go past
  that point without it.
- An **interrupt** is LangGraph's pause: a node calls `interrupt(value)`, the run stops and saves a
  checkpoint, and `value` is shown to whoever is waiting. The run continues only when someone
  **resumes** it with an answer.
- A **`Command`** is a value a node can return instead of a plain dictionary. It can carry a state
  update *and* name the next node (`goto=`), and it is also how you hand an answer back to a paused
  run (`resume=`).

## Step 1 — Create today's branch

**Where:** the repository root, `~/workspace/personal/cartographer`
**Why this step exists:** one branch per day keeps the day's change readable as a single diff.

**Run this:**

    cd ~/workspace/personal/cartographer
    git checkout main
    git checkout -b day-20-approval-gate

**What each part does:**

- `cd ~/workspace/personal/cartographer` moves you into the project, so every later command runs
  against it.
- `git checkout main` switches to the main branch, which holds every finished day, yesterday's
  included.
- `git checkout -b day-20-approval-gate` creates a new branch with that name from there and switches
  to it. `-b` is "create, then switch".

**Check it:**

    git branch --show-current

It should print `day-20-approval-gate`.

## Step 2 — Two new keys in the state

**Where:** `src/cartographer/state.py` — edit to an existing file.
**Why this change exists:** the graph has to know whether there is someone to ask, and has to keep what they write.

Replace the `Scan` class and `start`.

**Add this code:**

    class Scan(TypedDict):
        root: str
        max_turns: int
        max_passes: int
        max_calls: int
        gated: bool
        transcript: Annotated[list[Message], operator.add]
        visited: Annotated[list[str], union]
        symbols: Annotated[list[Symbol], by_location]
        asked: Annotated[list[str], operator.add]
        notes: Annotated[list[str], operator.add]
        passes: Annotated[int, operator.add]
        calls: Annotated[int, operator.add]
        digest: str
        questions: list[str]
        repo_map: RepoMap | None

    def start(
        root: pathlib.Path,
        max_turns: int,
        max_passes: int = 2,
        max_calls: int = 24,
        gated: bool = False,
    ) -> Scan:
        return {
            "root": str(root.resolve()),
            "max_turns": max_turns,
            "max_passes": max_passes,
            "max_calls": max_calls,
            "gated": gated,
            "transcript": [],
            "visited": [],
            "symbols": [],
            "asked": [],
            "notes": [],
            "passes": 0,
            "calls": 0,
            "digest": "",
            "questions": [],
            "repo_map": None,
        }

**What each part does:**

- `gated` is a setting. It is `False` by default, because a test or another program cannot answer. The command sets it
  to `True`.
- `notes` holds what a person wrote when rejecting. It has `operator.add`, so a second note does not remove the first.

## Step 3 — Prompts for a rejection

**Where:** `src/cartographer/mapper.py` — edit: add below `FOLLOW_UP`.
**Why this change exists:** a person's note is not a list of unread symbols, so it needs its own task.

**Add this code:**

    REVIEW = """A person read a map of this repository and sent it back. They wrote:

    {note}

    Read what you need in the repository to put that right. Say what you found, with paths
    and line numbers. If the code does not support what they wrote, say so.

    Do not map the rest of the repository again.
    """

    NOTES = """--- what a person said about an earlier version of this map ---
    {notes}
    Put this right in the map, as far as the notes above support it."""

**What each part does:**

- `REVIEW` is the task for the second look. It has the note, and asks for paths and line numbers.
- `NOTES` goes at the end of what the map is written from. Without it, a note about the map itself, such as "these names
  are wrong", would never reach the step that writes names.

## Step 4 — Never write over an old map

**Where:** `src/cartographer/mapper.py` — edit to an existing file.
**Why this change exists:** an approval must not destroy a map you kept.

Replace `opening`, `save` and `main`, and import `itertools`.

**Add this code:**

    def folder(argument: str) -> pathlib.Path:
        root = pathlib.Path(argument).resolve()
        if not root.is_dir():
            sys.exit(f"{root} is not a directory")
        return root

    def header(root: pathlib.Path) -> None:
        files, characters = measure(root)
        print(f"repository {root}", file=sys.stderr)
        print(f"size       {files} source files, {characters} characters", file=sys.stderr)
        print(f"config     {SAMPLING}", file=sys.stderr)
        print(f"toolset    {', '.join(tools.advertised())}", file=sys.stderr)

    def unused_name(name: str) -> str:
        numbered = (f"{name}-{number}" for number in itertools.count(2))
        for candidate in itertools.chain([name], numbered):
            if not any(MAPS.joinpath(f"{candidate}{suffix}").exists() for suffix in (".md", ".json")):
                return candidate
        raise AssertionError("itertools.count never ends")

    def save(root: pathlib.Path, repo_map: RepoMap) -> None:
        markdown = render(repo_map)

        MAPS.mkdir(exist_ok=True)
        name = unused_name(root.name)
        MAPS.joinpath(f"{name}.md").write_text(markdown)
        MAPS.joinpath(f"{name}.json").write_text(json.dumps(asdict(repo_map), indent=2))

        print(markdown)
        print(f"wrote maps/{name}.md", file=sys.stderr)
        print(f"[meter] {METER}", file=sys.stderr)

    def main() -> None:
        if len(sys.argv) != 2:
            sys.exit("usage: python -m cartographer.mapper REPO_ROOT")
        root = folder(sys.argv[1])
        header(root)
        save(root, map_repo(root))

**What each part does:**

- `folder` and `header` are the two halves of the old `opening`. The graph command now has several flags, so it reads its
  arguments itself and only shares these two.
- `unused_name` returns `click` if neither `click.md` nor `click.json` exists, then `click-2`, `click-3` and so on.
- `save` uses that name for both files.

## Step 5 — The step that asks, and the step that writes

**Where:** `src/cartographer/graph.py` — edit to an existing file.
**Why this change exists:** you can only put a person in front of something that is a step.

Import `Command` and `interrupt` from `langgraph.types`, `asdict` from `dataclasses`, and `Literal` from `typing`. Add both
functions above `metered`.

**Add this code:**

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
        mapper.save(pathlib.Path(state["root"]), finished(state))
        return {}

**What each part does:**

- If nobody can answer, the graph ends. Nothing is written; the caller gets the map.
- `interrupt({...})` stops the run and saves the dictionary with it. It carries the whole map and the symbols whose files
  were not read.
- When an answer arrives, this function runs again from its first line, and `interrupt` returns the answer. So nothing
  before it may have an effect.
- `is True` means that only a real yes counts.
- A rejection keeps the note, clears `questions` so that the second look is about the note, and allows exactly one more
  pass.
- `Command(goto=...)` chooses the next step. The `Literal` in the return type tells LangGraph which arrows to draw.
- `publish_map` is the only place in the graph that writes a map.

## Step 6 — Bring the note to both places

**Where:** `src/cartographer/graph.py` — edit to an existing file.
**Why this change exists:** the second look needs a task, and the new map needs the reason.

**Add this code** in place of `digest_transcript` and `expand_context`:

    def digest_transcript(state: Scan) -> dict[str, Any]:
        digest = mapper.evidence(state["transcript"])
        if state["notes"]:
            notes = "\n".join(f"- {note}" for note in state["notes"])
            digest = f"{digest}\n{mapper.NOTES.format(notes=notes)}"
        return {"digest": digest}

    def expand_context(state: Scan) -> dict[str, Any]:
        tools.set_sandbox(pathlib.Path(state["root"]))
        if state["questions"]:
            task = mapper.FOLLOW_UP.format(questions="\n".join(f"- {q}" for q in state["questions"]))
        else:
            task = mapper.REVIEW.format(note=state["notes"][-1])
        messages = agent.explore(task, max_turns=state["max_turns"])
        read = files_read(messages)
        return {
            "transcript": messages,
            "visited": read,
            "questions": open_questions(finished(state), union(state["visited"], read)),
            "passes": 1,
        }

**What each part does:**

- `digest_transcript` puts every note at the end of what the map is written from.
- `expand_context` uses `FOLLOW_UP` when there are unread files, and `REVIEW` when there are none, which is the case after
  a rejection.

## Step 7 — Wire them in

**Where:** `src/cartographer/graph.py` — edit to an existing file.
**Why this change exists:** both ways of stopping must now lead to the question.

**Add this code** in place of the `BUILDER` block:

    BUILDER = StateGraph(Scan)
    BUILDER.add_node("explore", metered(explore_repo))
    BUILDER.add_node("digest", digest_transcript)
    BUILDER.add_node("synthesise", metered(synthesise_map))
    BUILDER.add_node("expand", metered(expand_context))
    BUILDER.add_node("approve", approve_map)
    BUILDER.add_node("publish", publish_map)
    BUILDER.add_edge(START, "explore")
    BUILDER.add_edge("explore", "digest")
    BUILDER.add_edge("digest", "synthesise")
    BUILDER.add_conditional_edges(
        "synthesise",
        route_after_synthesis,
        {"expand": "expand", "done": "approve", "exhausted": "approve"},
    )
    BUILDER.add_edge("expand", "digest")
    BUILDER.add_edge("publish", END)

**What each part does:**

- `"done"` and `"exhausted"` lead to `approve`. The router has not changed.
- `approve` has no edge of its own. Its `Command` says where to go. An extra edge would run that step as well, as on
  Day 17.

## Step 8 — Commands for the answers

**Where:** `src/cartographer/graph.py` — edit: replace `drive` and `main`.
**Why this change exists:** the answer comes from a new process, so it needs its own command.

Import `argparse` and `shlex`.

**Add this code:**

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

    def ask(root: pathlib.Path, state: Scan) -> None:
        where = shlex.quote(str(root))
        command = "python -m cartographer.graph"
        print(
            f"stopped    {route_after_synthesis(state)}, {len(state['questions'])} still open\n"
            f"waiting    for your answer. Nothing has been written to maps/.\n"
            f"read it    {command} --show {where}\n"
            f"approve    {command} --approve {where}\n"
            f"reject     {command} --reject 'what is wrong with it' {where}",
            file=sys.stderr,
        )

    def arguments() -> argparse.Namespace:
        parser = argparse.ArgumentParser(prog="python -m cartographer.graph")
        parser.add_argument("root", type=mapper.folder, metavar="REPO_ROOT")
        choice = parser.add_mutually_exclusive_group()
        choice.add_argument("--resume", action="store_true", help="continue a scan that died")
        choice.add_argument("--show", action="store_true", help="print the map that is waiting")
        choice.add_argument("--approve", action="store_true", help="write that map to maps/")
        choice.add_argument("--reject", metavar="NOTE", help="send it back once, with your reason")
        return parser.parse_args()

    def main() -> None:
        chosen = arguments()
        root: pathlib.Path = chosen.root
        if chosen.reject is not None and not chosen.reject.strip():
            sys.exit("a rejection needs a reason")
        first = start(root, 14, gated=True)
        thread = checkpoints.thread_name(root)
        config = checkpoints.run_config(thread, backstop(first["max_passes"]))
        with checkpoints.durable_saver(checkpoints.DATABASE) as saver:
            compiled = BUILDER.compile(checkpointer=saver)
            saved: Any = compiled.get_state(config)
            answering = chosen.show or chosen.approve or chosen.reject is not None
            entry: Scan | Command[Any] | None = None
            if answering and not saved.interrupts:
                sys.exit(f"no map of {root} is waiting for an answer")
            if chosen.show:
                print(mapper.render(finished(saved.values)))
                return
            if chosen.approve:
                entry = Command(resume={"approved": True})
            elif chosen.reject is not None:
                entry = Command(resume={"approved": False, "note": chosen.reject.strip()})
            elif saved.interrupts:
                ask(root, saved.values)
                sys.exit("this scan is waiting for an answer")
            elif chosen.resume and not saved.values:
                sys.exit(f"there is no saved scan of {root}")
            elif saved.next and not chosen.resume:
                sys.exit(
                    f"an unfinished scan of {root} is saved. Continue it with --resume, "
                    f"or delete {checkpoints.DATABASE.parent}/ to start again"
                )
            elif chosen.resume:
                print(f"resuming   at {', '.join(saved.next) or 'the end'}", file=sys.stderr)
            else:
                saver.delete_thread(thread)
                mapper.header(root)
                entry = first
            drive(compiled, entry, config)
            waiting: Any = compiled.get_state(config)
            if waiting.interrupts:
                ask(root, waiting.values)
            else:
                saver.delete_thread(thread)

**What each part does:**

- `drive` prints the steps. `__interrupt__` is how LangGraph reports the pause in the stream, and it is not a step.
- `ask` prints what is waiting and the three commands. `shlex.quote` keeps a path with spaces in one piece.
- `arguments` allows one of the four flags at a time.
- `Command(resume={...})` carries the answer in. `--approve` and `--reject` only work if a question is waiting.
- `--show` prints the map and changes nothing.
- A new scan does not replace one that is waiting. It prints the question again and stops.
- The saved scan is deleted only when no question is left, so a pause is never cleaned up.

**Check it:** `uv run python -m cartographer.graph --help` lists the flags.

## Step 9 — Update the older tests

**Where:** `tests/conftest.py`, `tests/test_graph.py`, `tests/test_durability.py`, `tests/test_routing.py`,
`tests/test_cycles.py` — edit.
**Why this change exists:** every run now ends with one more step, and the command no longer writes a map by itself.

- Add `"approve"` at the end of each expected list of nodes.
- Move the `desk` fixture to `conftest.py`, and `command` to `test_graph.py`, so that all files can use them.
- Where a test expects a written map, call `command(monkeypatch, "--approve", repo)` first. In
  `test_both_commands_...` the graph now prints five `node` lines.

**Check it:** `uv run pytest -q` passes.

## Step 10 — Test the answers

**Where:** `tests/test_approval.py` — new file.
**Why this file exists:** the most important facts are about what does not happen. The answers here are scripted. No person
is involved.

**Add this code:**

    import pathlib
    import stat
    from dataclasses import asdict
    from typing import Any

    import pytest
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.types import Command

    from cartographer import checkpoints, graph, mapper
    from cartographer.state import Scan
    from test_graph import READ_MAP, TURNS, command, install
    from test_routing import OPEN, UNREAD_MAP, UNREAD_TURNS

    NOTE = "The greeting is wrong: say {name}."
    SECOND_MAP = [
        TURNS[1],
        {"content": "looked again"},
        {"content": TURNS[-1]["content"].replace("add a ParamType", "add a greeting")},
    ]

    @pytest.fixture
    def waiting(
        desk: pathlib.Path,
        repo: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> pathlib.Path:
        """A scripted scan that has stopped at the question. Returns the folder it ran in."""
        install(monkeypatch)
        command(monkeypatch, repo)
        install(monkeypatch, turns=[])
        return desk

    def test_a_finished_map_waits_and_nothing_is_written(
        capsys: pytest.CaptureFixture[str], waiting: pathlib.Path, repo: pathlib.Path
    ) -> None:
        printed = capsys.readouterr()

        assert not (waiting / "maps").exists()
        assert printed.out == ""
        assert f"--approve {repo}" in printed.err
        assert "Nothing has been written" in printed.err

    def test_the_question_carries_the_whole_map(repo: pathlib.Path, monkeypatch: Any) -> None:
        compiled: Any = graph.BUILDER.compile(checkpointer=InMemorySaver())
        config = checkpoints.run_config("one", 16)
        install(monkeypatch, turns=UNREAD_TURNS)

        compiled.invoke(graph.start(repo, 4, max_passes=0, gated=True), config)

        (question,) = compiled.get_state(config).interrupts
        assert question.value["map"] == asdict(graph.finished(compiled.get_state(config).values))
        assert question.value["unread"] == [OPEN]

    def test_showing_the_map_changes_nothing(
        waiting: pathlib.Path,
        repo: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        for _ in range(2):
            capsys.readouterr()
            command(monkeypatch, "--show", repo)
            assert capsys.readouterr().out.strip() == mapper.render(READ_MAP).strip()

        assert not (waiting / "maps").exists()

    def test_an_approval_writes_that_map_with_no_request_and_forgets_the_scan(
        waiting: pathlib.Path, repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        sent = install(monkeypatch, turns=[])

        command(monkeypatch, "--approve", repo)

        assert sent == []
        assert (waiting / "maps" / f"{repo.name}.md").read_text() == mapper.render(READ_MAP)
        with pytest.raises(SystemExit, match="is waiting for an answer"):
            command(monkeypatch, "--approve", repo)

    def test_a_rejection_writes_no_map_and_asks_again_about_a_new_one(
        waiting: pathlib.Path,
        repo: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        sent = install(monkeypatch, turns=SECOND_MAP)

        command(monkeypatch, "--reject", NOTE, repo)

        assert not (waiting / "maps").exists()
        assert len(sent) == len(SECOND_MAP)
        assert NOTE in sent[0][0][1]["content"]
        assert f"- {NOTE}" in sent[-1][0][1]["content"].split(mapper.NOTES.split("\n")[0])[1]
        capsys.readouterr()
        command(monkeypatch, "--show", repo)
        assert "add a greeting" in capsys.readouterr().out

    def test_a_rejection_buys_one_more_pass_and_not_an_endless_loop(
        waiting: pathlib.Path, repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        sent = install(monkeypatch, turns=[*SECOND_MAP[:2], UNREAD_MAP] * 5)

        command(monkeypatch, "--reject", NOTE, repo)

        assert len(sent) == 3
        assert not (waiting / "maps").exists()

    @pytest.mark.parametrize(
        ("arguments", "message"),
        [
            ([], "is waiting for an answer"),
            (["--resume"], "is waiting for an answer"),
            (["--reject", "  "], "needs a reason"),
        ],
    )
    def test_a_waiting_scan_is_not_restarted_or_answered_by_accident(
        arguments: list[str],
        message: str,
        waiting: pathlib.Path,
        repo: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        with pytest.raises(SystemExit, match=message):
            command(monkeypatch, *arguments, repo)

        command(monkeypatch, "--approve", repo)
        assert (waiting / "maps" / f"{repo.name}.md").exists()

    def test_only_a_real_yes_counts_as_an_approval(repo: pathlib.Path) -> None:
        state: Scan = graph.start(repo, 4, gated=True)
        state["repo_map"] = READ_MAP
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(graph, "interrupt", lambda _: {"approved": "no", "note": NOTE})
            answer = graph.approve_map(state)

        assert answer.goto == "expand"

    def test_an_earlier_map_is_never_overwritten(
        waiting: pathlib.Path, repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        kept = waiting / "maps" / f"{repo.name}.md"
        kept.parent.mkdir()
        kept.write_text("mine")

        command(monkeypatch, "--approve", repo)

        assert kept.read_text() == "mine"
        assert (kept.parent / f"{repo.name}-2.md").read_text() == mapper.render(READ_MAP)
        assert (kept.parent / f"{repo.name}-2.json").exists()

    def test_a_scan_that_waits_keeps_source_code_in_a_private_folder(
        waiting: pathlib.Path,
    ) -> None:
        folder = waiting / checkpoints.DATABASE.parent

        assert b"def greet" in b"".join(path.read_bytes() for path in folder.iterdir())
        assert stat.S_IMODE(folder.stat().st_mode) == 0o700

    def test_a_scan_nobody_can_answer_does_not_ask_and_writes_nothing(
        desk: pathlib.Path,
        repo: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        install(monkeypatch)

        assert graph.map_repo(repo) == READ_MAP
        assert not (desk / "maps").exists()

    def test_the_compile_option_stops_without_a_question(
        repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        compiled: Any = graph.BUILDER.compile(
            checkpointer=InMemorySaver(), interrupt_before=["approve"]
        )
        config = checkpoints.run_config("one", 16)
        install(monkeypatch)

        compiled.invoke(graph.start(repo, 4, gated=True), config)

        assert compiled.get_state(config).next == ("approve",)
        assert compiled.get_state(config).interrupts == ()

    def test_a_rejection_is_about_the_note_even_when_files_are_still_unread(
        desk: pathlib.Path, repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        compiled: Any = graph.BUILDER.compile(checkpointer=InMemorySaver())
        config = checkpoints.run_config("one", 16)
        install(monkeypatch, turns=UNREAD_TURNS)
        compiled.invoke(graph.start(repo, 4, max_passes=0, gated=True), config)
        sent = install(monkeypatch, turns=SECOND_MAP)

        compiled.invoke(Command(resume={"approved": False, "note": NOTE}), config)

        task = sent[0][0][1]["content"]
        assert NOTE in task
        assert OPEN not in task

    def test_a_scan_that_died_after_its_map_was_written_does_not_leak_into_the_next(
        waiting: pathlib.Path,
        repo: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        with monkeypatch.context() as patch:
            patch.setattr(checkpoints.SqliteSaver, "delete_thread", lambda *_: 1 / 0)
            with pytest.raises(ZeroDivisionError):
                command(patch, "--approve", repo)
        install(monkeypatch)
        capsys.readouterr()

        command(monkeypatch, repo)

        assert "messages   7" in capsys.readouterr().err.splitlines()[-6]

**What each part does:**

- `waiting` runs a scripted scan up to the question. After it, any request to the model would fail the test.
- The first tests check that nothing is written, that the question holds the whole map, and that `--show` changes nothing.
- An approval writes that map with no request. A second approval is refused.
- A rejection writes nothing, sends the note to both places, and asks again. A second one shows that it cannot start an
  endless loop.
- A waiting scan cannot be restarted or answered by accident, and an answer that is not a real yes is a no.
- An older map with the same name is kept.
- The last ones cover a scan nobody can answer, the compile option that stops without a question, a rejection with files
  still unread, and a scan that died just after its map was written.

**Check it:**

    uv run pytest -q

Everything passes: 213 in the recorded build.

## Step 11 — Run a real scan, read the map, and answer

**Where:** the repository root, with the click target from day 00.
**Why this step exists:** a scripted yes is not an approval. Read the map before you answer.

**Run this:**

    export CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"
    export CARTOGRAPHER_MAX_TOKENS=8192
    read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k

    uv run python -m cartographer.graph "$CARTOGRAPHER_TARGET"
    uv run python -m cartographer.graph --show "$CARTOGRAPHER_TARGET"

**What each part does:** the scan takes at most 36 requests and stops at the question. `--show` prints the map.

**Check it:** the recorded scan ended with:

    stopped    done, 0 still open
    waiting    for your answer. Nothing has been written to maps/.

Open at least five symbols in the source, and look for an important file that is missing. Then close the terminal, open a
new one in the same folder, and answer with one of these:

    uv run python -m cartographer.graph --approve "$CARTOGRAPHER_TARGET"
    uv run python -m cartographer.graph --reject "what is wrong, in full sentences" "$CARTOGRAPHER_TARGET"

`--approve` needs no key and makes no request. `--reject` needs the key, makes at most 18 requests, and asks you again.

The recorded scan was answered with a yes, in one word and with no reason. `--approve` made no request, wrote `maps/click.md` exactly as it had been shown, and removed the scan from the checkpoint file. A second `--show` then said that no map was waiting for an answer.

If you do not want to answer, delete the scan: `rm -r .cartographer`. It holds source code.

## Step 12 — Write `docs/approval.md`

**Where:** `docs/approval.md` — new file. In `docs/durability.md`, add that a finished scan waits in the same file.
**Why this file exists:** it says what an approval does, and what it does not mean.

This is the recorded build's version. Use your own map and your own answer.

**Add this code:**

    # A person approves the map

    `python -m cartographer.graph` does not write a map until a person says yes. It stops, saves the question, and exits. The
    answer can come later, from another terminal.

        python -m cartographer.graph --show REPO_ROOT                  print the map that is waiting
        python -m cartographer.graph --approve REPO_ROOT               write it to maps/
        python -m cartographer.graph --reject "what is wrong" REPO_ROOT   send it back once

    Run them in the folder where the scan was started. Docs: https://docs.langchain.com/oss/python/langgraph/interrupts

    ## What each answer does

    | Answer | Requests to the model | Then |
    |---|---|---|
    | approve | 0 | this exact map is written to `maps/`, and the saved scan is deleted |
    | reject, with a reason | at most 18 | one more look at the code, one new map, and the same question again |
    | none | 0 | it waits, for as long as the file is there |

    - A rejection writes nothing to `maps/`.
    - The reason goes to the model twice: as the task for the second look, and next to the notes the new map is written
      from. The new map is written from scratch. It does not see the old one, so the reason has to make sense on its own.
    - A map is never written over an older one. If `maps/click.md` exists, the new one is `maps/click-2.md`.

    **While nobody answers, the checkpoint file stays on disk.** It holds source code from the repository and everything the
    model wrote. For the scan below it is 19 MB. See `docs/durability.md` for where it is and how to delete it.

    ## Who is not asked

    `python -m cartographer.mapper` writes its map without asking. The MCP server's `map_repo` returns its map without
    asking. Only the graph command stops.

    ## A real scan that is waiting

    31 December 2026, click `8.5.0` (`8b19813f`), `nvidia/nemotron-3.5-super-vl:free`, `CARTOGRAPHER_MAX_TOKENS=8192`. One scan, 20
    requests, 2,836,001 tokens in. It went back once for three unread files, wrote its map again, and stopped at the
    question. Nothing was written to `maps/`, and the process ended.

    What a check of that map against click's source found, before anyone answered:

    - All 15 symbols are in the file the map names. Fourteen line numbers are right. `click.group` points at line 262,
      where its first overload starts; the function itself is at 293.
    - All 15 names have a `click.` prefix that is not in the files. `click.CliRunner` does not exist for users either: it is
      `click.testing.CliRunner`.
    - `src/click/types.py`, 1,422 lines of parameter types, is not in the map's files or symbols.
    - The data flow says that `main` calls `parse_args`. `make_context` does.
    - Two claims cite files the scan never opened, `_utils.py` and `shell_completion.py`. It only saw their outlines.
    - All 14 claims are marked high confidence. None was found to be false.

    ### The answer

    Approved. The author was shown the map and the list above, and said yes, without a reason. No request was made, and
`maps/click.md` was written exactly as shown, wrong names included. The gate asks for a reason only when the answer is no.

    ## Observed with langgraph 1.3.6

    - `interrupt(value)` inside a node stops the run. `get_state(config).interrupts` holds the value, in any process that opens
      the same checkpoint file. `Command(resume=answer)` runs the node again from its first line, and this time `interrupt`
      returns the answer. So nothing before it should have an effect.
    - Without a saver it does not raise. `invoke` returns with the question in `__interrupt__`, and there is nothing to
      resume.
    - `interrupt_before=["approve"]` also stops the run, but `.interrupts` is empty: no question, no value. The docs
      recommend it for debugging and not for approvals.
    - Continuing a waiting run with `None` stops at the same question again.

**What each part does:**

- The table has the cost of each answer.
- **Who is not asked** is there so nobody thinks every map was approved.
- **A real scan** lists what was wrong with the map before anyone answered.

**Check it:** the answer in the file is one that a person gave.

## Step 14 — Lint, types, tests

**Where:** the repository root
**Why this step exists:** the project's three quality gates, the same ones CI runs on every push.

**Run this:**

    uv run ruff check . && uv run ruff format .
    uv run mypy src
    uv run pytest -q

**What each part does:** `ruff check .` lints everything and `ruff format .` reformats in place (only
if the lint passed, because of `&&`); `mypy src` type-checks the package; `pytest -q` runs the suite
quietly.

**Check it:** all three clean.

## Step 15 — Commit, merge and tag the day

**Where:** the repository root.
**Why this step exists:** one branch per day, merged the same day, so every day is one diff you
can read back later.

Before you commit, read your own diff with `git diff` and check two things: nothing still sends
`synthesise` to `END` — both stopping labels point at `approve` — and `approve` has no `add_edge` of
its own. Those are the two lines that fail quietly.

**Run this:**

    git add -A
    git commit -m "Day-20 | <your name> | Add. Durable human approval before publishing"

Then bring the day onto your local `main` and tag it:

    git checkout main
    git merge day-20-approval-gate
    git tag day-20

**What each part does:**

- `git add -A` stages every change, including new and deleted files.
- `git commit -m "..."` records them as one commit, in the series' commit format from Day 00, Step 12; `Add` because the approval gate is new.
- `git checkout main` switches back to the main branch.
- `git merge day-20-approval-gate` brings today's commit onto `main`. Because `main` has not moved
  since you branched, git simply moves `main` forward to your commit (a **fast-forward**). If
  `main` already contains the branch, it prints `Already up to date.` and changes nothing.
- `git tag day-20` puts a local bookmark on the finished day, so `git diff day-19 day-20`
  shows exactly what today changed.

**Check it:**

    git log --oneline -1

The top commit is today's, with `tag: day-20` beside it, on `main`.

## Before you call it done

- A real scan stopped, and `maps/` had nothing new in it
- You read the map, checked it against the source, and answered from a new terminal
- After a rejection there was still no map in `maps/`
- `uv run pytest -q` green with no `OPENROUTER_API_KEY` set
- `git grep -n "input(" src/` matches nothing
- You can say what an approval does not prove
- No scan is waiting on your disk that you have forgotten
