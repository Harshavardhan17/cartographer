# Day 24: I split one repository between five agents. Count the edges first

Dev notes for this day's post: [read the post](https://harshakatkam.dev/one-repository-five-agents).
Step numbers follow the full build guide; steps only the repository owner needs, such as publishing to GitHub, are left out. New here? Start with [how to use these notes](README.md).

---

**Today's build:** one agent, or one for each folder

Today you split a repository between several agents. First you count what the split would cut, without a model. Then you
build the split into the graph you have, so that the limits, the saved scan and the question for a person stay. Then you run
one scan of each kind, and keep what you get.

- An **agent** here is one run of `agent.explore`: ask, run a tool, send the result, repeat.
- A **part** is the list of files one agent may open.
- `Send` starts one copy of a graph step with its own input. LangGraph runs all copies, and then goes on once.
- A **context variable** is a setting that each thread has for itself.

Time: about three hours, and the time for two scans.

## Files you will touch today

| File | New or edited | What it is for |
|---|---|---|
| `src/cartographer/imports.py` | new | counts imports between files, splits a list of files, and counts what a split cuts |
| `src/cartographer/tools.py` | edited | `only`: which files this agent may open |
| `src/cartographer/graph.py` | edited | one more way to explore, and four options for the command |
| `src/cartographer/state.py`, `src/cartographer/mapper.py`, `src/cartographer/checkpoints.py`, `src/cartographer/budget.py` | edited | the input of one agent, its task, how many run at once, and a counter that threads can share |
| `tests/test_split.py` | new | the count, the walls, five at once, and the gate |
| `docs/parallelism.md` | new | how it works, the count, both scans, and what they do not show |
| `docs/security.md` | edited | the new check |

## Commands and tools today

| Command | What it does |
|---|---|
| `echo "$CARTOGRAPHER_TARGET"` | Prints the path of the click checkout the agent studies |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Prints the commit that checkout is on; it must be the pinned `8b19813f…` |
| `git checkout main` | Switches to the main branch, where Day 23 ended |
| `git checkout -b day-24-one-against-five` | Creates today's branch and switches to it |
| `read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k` | Asks for the API key without showing it or saving it in history, and hands it to the programs you run (zsh syntax) |
| `uv run pytest -q` | Runs the whole test suite |
| `uv run ruff check .` | Lints the code |
| `uv run ruff format .` | Rewrites files into the project's standard formatting |
| `uv run mypy src` | Type-checks the package |
| `git add -A` | Stages every change, new files included |
| `git commit -m "..."` | Records the staged changes as one commit |
| `git tag day-24` | Bookmarks today's commit locally |
| `git merge --ff-only day-24-one-against-five` | Moves `main` forward to today's branch (run after `git checkout main`) |
| `git log --oneline -1` | Shows the latest commit in one line |
| `uv run python -m cartographer.imports "$CARTOGRAPHER_TARGET"` | Counts the imports between files and what each way to split would cut |
| `uv run pytest -q tests/test_split.py` | Runs today's test file |
| `export CARTOGRAPHER_MAX_TOKENS=8192` | Raises the reply cap for this shell |
| `uv run cartographer --turns 24 --passes 0 "$CARTOGRAPHER_TARGET"` | One agent, 24 turns, no second look |
| `uv run cartographer --by-folder --turns 24 --passes 0 "$CARTOGRAPHER_TARGET"` | The same number of requests, divided between one agent for each top folder |

New tools today: none.

## Where you are starting from

`~/workspace/personal/cartographer` on `main`, with Day 23 merged:

- `src/cartographer/graph.py` — one agent explores, then `digest`, `synthesise`, `approve` and `publish`. `scan` runs it until the
  question.
- `src/cartographer/tools.py` — `resolve` decides what may be opened. `SANDBOX` is one global for the whole process.
- `src/cartographer/mapper.py` — `TASK`, and `evidence`, which turns a conversation into text for the map writer.
- `src/cartographer/checkpoints.py` — `run_config` and the saved scan.

**Check the target first.** Every day opens with the same two lines. The target is
`pallets/click`, cloned once on day 00 into `~/workspace/personal/targets/click` at tag `8.5.0`,
with its path in `CARTOGRAPHER_TARGET`:

    echo "$CARTOGRAPHER_TARGET"
    git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD

The first prints a path ending in `/workspace/personal/targets/click`; the second prints
`8b19813f2bfca99f1018a587a8cf54fc959f2e5d`. If either is wrong, go back to day 00's clone step
and fix it there; do not clone click again today.

**Start today's branch before you change anything**, from the repository root:

    git checkout main
    git checkout -b day-24-one-against-five

`git checkout main` starts you from the end of Day 23; `git checkout -b` creates today's
branch and switches to it, so every file below lands on it.

## Step 1 — Count the imports a split would cut

**Where:** `src/cartographer/imports.py` — new file.
**Why this file exists:** you can know this before you pay for a single request.

**Add this code:**

    import ast
    import pathlib
    import sys

    from cartographer import tools

    Edge = tuple[str, str]

    def module(path: str) -> str:
        parts = list(pathlib.PurePosixPath(path).with_suffix("").parts)
        parts = parts[1:] if parts[0] == "src" else parts
        return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)

    def imported(path: str, node: ast.AST) -> list[str]:
        """The dotted names one import statement may refer to, the longest first."""
        if isinstance(node, ast.Import):
            return [alias.name for alias in node.names]
        if not isinstance(node, ast.ImportFrom):
            return []
        base = [node.module] if node.module else []
        if node.level:
            inside = pathlib.PurePosixPath(path).name == "__init__.py"
            package = module(path).split(".")[: None if inside else -1]
            base = package[: len(package) - node.level + 1] + base
        return [".".join([*base, alias.name]) for alias in node.names]

    def edges(paths: list[str]) -> list[Edge]:
        """Pairs of files where the first imports the second. Counts each pair once."""
        owner = {module(path): path for path in paths if path.endswith(".py")}
        found: set[Edge] = set()
        for path in owner.values():
            try:
                tree = ast.parse(tools.resolve(path).read_text(errors="replace"))
            except SyntaxError:
                continue
            names = [name for node in ast.walk(tree) for name in imported(path, node)]
            targets = {owner.get(name) or owner.get(name.rpartition(".")[0]) for name in names}
            found |= {(path, target) for target in targets if target and target != path}
        return sorted(found)

    def striped(paths: list[str], count: int) -> list[list[str]]:
        """One file to each part in turn."""
        return [paths[start::count] for start in range(count) if paths[start::count]]

    def by_size(paths: list[str], count: int) -> list[list[str]]:
        """Neighbours stay together, and each part has about the same number of characters."""
        sizes = {path: tools.resolve(path).stat().st_size for path in paths}
        share = sum(sizes.values()) / count
        parts: list[list[str]] = [[] for _ in range(count)]
        seen = 0.0
        for path in paths:
            parts[min(int((seen + sizes[path] / 2) / share), count - 1)].append(path)
            seen += sizes[path]
        return [part for part in parts if part]

    def by_folder(paths: list[str]) -> list[list[str]]:
        """One part for each top folder, however many there are."""
        folders: dict[str, list[str]] = {}
        for path in paths:
            folders.setdefault(path.partition("/")[0] if "/" in path else ".", []).append(path)
        return list(folders.values())

    def cut(found: list[Edge], parts: list[list[str]]) -> int:
        owner = {path: number for number, part in enumerate(parts) for path in part}
        return sum(owner[left] != owner[right] for left, right in found)

    def main() -> None:
        if len(sys.argv) != 2:
            sys.exit("usage: python -m cartographer.imports REPO_ROOT")
        tools.set_sandbox(pathlib.Path(sys.argv[1]))
        paths = tools.source_paths()
        found = edges(paths)
        ways = {f"{count} parts, in turn": striped(paths, count) for count in (2, 5, 10)}
        ways |= {f"{count} parts, by size": by_size(paths, count) for count in (2, 5, 10)}
        ways |= {"by top folder": by_folder(paths)}
        print(f"{len(paths)} files, {len(found)} imports between them")
        for name, parts in ways.items():
            lost = cut(found, parts)
            print(f"{name:20} {len(parts):3} parts  cuts {lost:4} ({lost / max(len(found), 1):.0%})")

    if __name__ == "__main__":
        main()

**What each part does:**

- `imported` gives the full names an import may mean. For a relative import it works out the package first.
- `edges` gives pairs of files. A pair counts once. A file that is not valid Python is left out.
- `striped`, `by_size` and `by_folder` are three ways to split.
- `cut` counts the pairs whose two files are in different parts.

**Check it:**

    uv run python -m cartographer.imports "$CARTOGRAPHER_TARGET"

At click `8.5.0` it prints 130 files and 153 imports, and that the split by folder cuts 92, the fewest with five parts.

Now write down what this count cannot see. Calls, for example, and documentation.

## Step 2 — A wall for each agent

**Where:** `src/cartographer/tools.py` — edit to an existing file.
**Why this change exists:** without it, every agent would read the same important files, and nothing would be split.

**Add this code** above `resolve`:

    PART: ContextVar[frozenset[str] | None] = ContextVar("PART", default=None)

    @contextlib.contextmanager
    def only(part: list[str] | None) -> Iterator[None]:
        """Let this agent open these files and no others. Each thread has its own setting."""
        before = PART.set(None if part is None else frozenset(part))
        try:
            yield
        finally:
            PART.reset(before)

In `resolve`, after the check with `trust.readable`, add:

        part = PART.get()
        if part is not None and candidate.relative_to(SANDBOX).as_posix() not in part:
            raise ToolError(f"{path} belongs to another agent; you cannot open it")

Import `contextlib`, `Iterator` and `ContextVar`.

**What each part does:**

- A normal global would be shared: the last agent to start would change the list for all of them. A `ContextVar` belongs to the
  thread.
- It is one more check after the old ones. A closed file stays closed, also if it is in the agent's own part.
- `SANDBOX` stays a global. That is safe here, because all agents of a scan have the same folder. Two scans of different folders
  must not share a process.

## Step 3 — The task and the text of several agents

**Where:** `src/cartographer/mapper.py`, `src/cartographer/state.py`, `src/cartographer/checkpoints.py` and `src/cartographer/budget.py` — edits.
**Why this change exists:** each agent must know what it can see, and the map writer needs what each of them concluded.

**Add this code** in `mapper.py`, above `FOLLOW_UP`:

    PART = """You are one of {count} agents that share this repository. You can open only the files
    below. The others are being read by agents you cannot talk to.

    Describe what your files do, with paths and line numbers. Where something your files
    use is defined in a file you cannot open, name it and say that you did not see it.

    {paths}
    """

**Add this code** in `mapper.py`, above `synthesise`:

    def evidence_of_each(messages: list[Message]) -> str:
        """The same for several explorations in a row, with what each one concluded."""
        starts = [number for number, message in enumerate(messages) if message["role"] == "system"]
        ends = [*starts[1:], len(messages)]
        return "\n\n".join(evidence(messages[start:end]) for start, end in zip(starts, ends))

**Add this code** in `state.py`, above `start`. Add `by_folder: bool` to `Scan`, and `by_folder=False` to `start`:

    class Part(Scan):
        """What one of several agents is given: the scan, and the files it may open."""

        files: list[str]
        count: int

**Add this code** in `checkpoints.py`, in place of `run_config`:

    def run_config(thread: str, recursion_limit: int, at_once: int = 1) -> RunnableConfig:
        return {
            "configurable": {"thread_id": thread},
            "recursion_limit": recursion_limit,
            "max_concurrency": at_once,
        }

In `budget.py`, add `COUNTING = threading.Lock()` and do the three additions in `Meter.record` inside `with COUNTING:`.

**What each part does:** `evidence` takes only the last conclusion of a conversation. With several agents that would drop all but
one, so `evidence_of_each` handles them one by one, each with its own fence.

## Step 4 — One more way to explore

**Where:** `src/cartographer/graph.py` — edit to an existing file.
**Why this change exists:** everything after exploring should stay the same graph, with the same gate.

**Add this code** above `explore_repo`:

    def share(state: Scan) -> str | list[Send]:
        """One agent for the whole repository, or one for each top folder."""
        if not state["by_folder"]:
            return "explore"
        tools.set_sandbox(pathlib.Path(state["root"]))
        parts = imports.by_folder(tools.source_paths())
        turns = max((state["max_turns"] + 1) // len(parts) - 1, 1)
        return [
            Send("explore_part", {**state, "max_turns": turns, "files": part, "count": len(parts)})
            for part in parts
        ]

    def explore_part(state: Part) -> dict[str, Any]:
        tools.set_sandbox(pathlib.Path(state["root"]))
        task = mapper.PART.format(count=state["count"], paths="\n".join(state["files"]))
        with tools.only(state["files"]):
            return look(state, f"{mapper.TASK}\n{task}")

**Add this code** in place of `look`:

    def look(state: Scan, task: str) -> dict[str, Any]:
        began = time.time()
        messages = agent.explore(task, max_turns=state["max_turns"])
        parts = parts_read(messages)
        prints = memory.fingerprints(list(parts), since=began)
        if state["gated"]:
            memory.visit(state["root"], parts, prints)
        return {
            "transcript": messages,
            "visited": list(parts),
            "prints": prints,
            "calls": sum(message["role"] == "assistant" for message in messages),
        }

In `digest_transcript`, use `mapper.evidence_of_each` if `state.get("by_folder")`. Then change the wiring:

    BUILDER.add_node("explore", explore_repo)
    BUILDER.add_node("explore_part", explore_part)
    BUILDER.add_conditional_edges(START, share, ["explore", "explore_part"])
    BUILDER.add_edge("explore", "digest")
    BUILDER.add_edge("explore_part", "digest")

Take `metered` off `explore` and `expand`.

**What each part does:**

- `share` returns the name of a step, or one `Send` for each part. The turns are divided, so that all agents together make no more
  requests than one.
- `explore_part` puts up the wall and explores.
- `look` counts its own requests. The old way compared a counter before and after, and with several threads each agent would have
  counted the others.

Add `by_folder`, `max_passes` and `at_once` to `scan`, and pass `at_once` to `saved_scan` and `run_config`. Add the options.

**Add this code** in `arguments`:

        parser.add_argument("--by-folder", action="store_true", help="one agent for each top folder")
        parser.add_argument("--at-once", type=int, default=1, help="how many of them run together")
        parser.add_argument("--turns", type=int, default=14, help="exploring turns, for all together")
        parser.add_argument("--passes", type=int, default=2, choices=(0, 1, 2), help="second looks")

**Check it:** `uv run pytest -q` still passes. One of the tests from Day 15 checks that a normal scan sends the same requests as before.

## Step 5 — Test the walls and the gate

**Where:** `tests/test_split.py` — new file.
**Why this file exists:** "they cannot see each other's files" must be true when five run at once.

**Add this code:**

    import json
    import pathlib
    import re
    import threading
    from collections.abc import Callable
    from dataclasses import asdict
    from typing import Any

    import pytest

    from cartographer import agent, checkpoints, graph, imports, mapper, memory, tools
    from cartographer.budget import METER
    from test_client import call_of
    from test_graph import READ_MAP, command, map_naming

    FILES = {
        "docs/guide.md": "Use greet from src/app.py\n",
        "examples/demo.py": "from app import greet\n\ngreet('x')\n",
        "tests/test_app.py": "import app\nfrom app import greet\n",
    }
    PARTS = 5

    @pytest.fixture
    def root(desk: pathlib.Path, checkout: pathlib.Path) -> pathlib.Path:
        """A repository with five top folders, counting the files that are in none."""
        for path, text in FILES.items():
            (checkout / path).parent.mkdir()
            (checkout / path).write_text(text)
        tools.set_sandbox(checkout)
        return checkout.resolve()

    class Agents:
        """A scripted model for several agents: each reads its first file and reports."""

        def __init__(self, monkeypatch: pytest.MonkeyPatch, reads: str = "") -> None:
            self.tasks: list[str] = []
            self.results: list[str] = []
            self.digests: list[str] = []
            self.before: Callable[[str], None] = lambda path: None
            self.reads = reads
            self.reply = READ_MAP
            monkeypatch.setattr(agent, "post", self.post)
            monkeypatch.setattr(mapper, "post", self.post)

        def post(self, messages: list[Any], **keywords: Any) -> dict[str, Any]:
            METER.record({})
            if "response_format" in keywords:
                self.digests.append(messages[1]["content"])
                return {"choices": [{"message": {"content": json.dumps(asdict(self.reply))}}]}
            task = messages[1]["content"]
            own = re.search(r"did not see it\.\n\n(\S+)", task)
            path = self.reads or (own[1] if own else "src/app.py")
            if messages[-1]["role"] == "tool":
                self.results.append(messages[-1]["content"])
                return {"choices": [{"message": {"content": f"concluded from {path}"}}]}
            self.tasks.append(task)
            self.before(path)
            asked = json.dumps({"path": path, "start": 1, "end": 9})
            call = call_of(f"same-id-{len(path)}", "read_file", asked)
            return {"choices": [{"message": {"content": None, "tool_calls": [call]}}]}

    def split_scan(root: pathlib.Path, **options: Any) -> Any:
        return graph.scan(root, 24, "one", by_folder=True, **options)

    def test_an_import_is_a_pair_of_files_however_it_is_written(tmp_path: pathlib.Path) -> None:
        sources = {
            "src/pkg/__init__.py": "from .core import run\nfrom . import core\n",
            "src/pkg/core.py": "import os\nfrom .deep.low import x\n\ndef f():\n    from . import tools\n",
            "src/pkg/tools.py": "from pkg.core import run\nimport pkg.core\n",
            "src/pkg/deep/__init__.py": "",
            "src/pkg/deep/low.py": "from ..tools import t\nfrom .. import core\n",
            "tests/test_it.py": "import pkg\nfrom pkg import run\n",
            "tests/broken.py": "def (:\n",
        }
        for path, text in sources.items():
            (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / path).write_text(text)
        tools.set_sandbox(tmp_path)

        short = {
            (a.removeprefix("src/pkg/"), b.removeprefix("src/pkg/"))
            for a, b in imports.edges(tools.source_paths())
        }

        assert short == {
            ("__init__.py", "core.py"),
            ("core.py", "deep/low.py"),
            ("core.py", "tools.py"),
            ("tools.py", "core.py"),
            ("deep/low.py", "tools.py"),
            ("deep/low.py", "core.py"),
            ("tests/test_it.py", "__init__.py"),
        }

    def test_every_way_to_split_keeps_every_file_once(root: pathlib.Path) -> None:
        paths = tools.source_paths()
        for parts in (imports.striped(paths, 2), imports.by_size(paths, 2), imports.by_folder(paths)):
            assert sorted(path for part in parts for path in part) == paths
            assert all(parts)
        assert len(imports.by_folder(paths)) == PARTS

    def test_an_import_is_cut_when_its_files_are_in_different_parts() -> None:
        found = [("a", "b"), ("b", "c"), ("a", "c")]

        assert imports.cut(found, [["a", "b"], ["c"]]) == 2
        assert imports.cut(found, [["a", "b", "c"]]) == 0

    @pytest.mark.parametrize("turns", [14, 24])
    def test_all_agents_together_get_no_more_requests_than_one(turns: int, root: pathlib.Path) -> None:
        sends = graph.share(graph.start(root, turns, by_folder=True))

        assert isinstance(sends, list)
        assert len(sends) == PARTS
        assert sum(send.arg["max_turns"] + 1 for send in sends) == turns + 1
        assert graph.share(graph.start(root, turns)) == "explore"

    def test_an_agent_cannot_open_a_file_of_another_with_any_tool(root: pathlib.Path) -> None:
        with tools.only(["examples/demo.py"]):
            assert "greet" in tools.read_file("examples/demo.py")
            for refused in (
                lambda: tools.read_file("src/app.py"),
                lambda: tools.outline("src/../src/app.py"),
                lambda: tools.read_symbol("src/app.py", "greet"),
            ):
                with pytest.raises(tools.ToolError, match="belongs to another agent"):
                    refused()
            assert "src/app.py" not in tools.search_text("greet")
            assert tools.source_paths() == ["examples/demo.py"]
            with pytest.raises(tools.ToolError, match="outside the sandbox"):
                tools.read_file("../outside.py")

        assert "greet" in tools.read_file("src/app.py")

    def test_a_file_the_reader_never_opens_stays_closed_even_in_an_agents_own_part(
        root: pathlib.Path,
    ) -> None:
        (root / "docs" / ".env").write_text("SECRET=1\n")

        with tools.only(["docs/.env"]), pytest.raises(tools.ToolError, match="dot-prefixed"):
            tools.read_file("docs/.env")

    def test_five_at_once_keep_their_own_files_and_the_same_root(
        root: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        agents = Agents(monkeypatch)
        together = threading.Barrier(PARTS, timeout=5)
        seen: list[tuple[pathlib.Path, frozenset[str] | None]] = []

        def all_here(path: str) -> None:
            together.wait()
            seen.append((tools.SANDBOX, tools.PART.get()))
            together.wait()

        agents.before = all_here
        final = split_scan(root, at_once=PARTS)

        assert {sandbox for sandbox, _ in seen} == {root}
        assert len({part for _, part in seen}) == PARTS
        assert not any(result.startswith("error") for result in agents.results)
        assert sorted(final["visited"]) == sorted(["README.md", "src/app.py", *FILES])
        assert final["calls"] == 2 * PARTS + 1
        assert tools.PART.get() is None

    def test_an_agent_that_asks_for_a_file_of_another_is_told_so(
        root: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        agents = Agents(monkeypatch, reads="src/app.py")

        final = split_scan(root, max_passes=0)

        refused = [result for result in agents.results if "belongs to another agent" in result]
        assert len(refused) == PARTS - 1
        assert final["visited"] == ["src/app.py"]

    def test_the_map_writer_gets_every_conclusion_and_each_agents_text_is_fenced(
        root: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        agents = Agents(monkeypatch)

        split_scan(root)

        digest = agents.digests[0]
        for path in ("README.md", "src/app.py", *FILES):
            assert f"concluded from {path}" in digest
        markers = re.findall(r"^<<(UNTRUSTED-\w+)>>$", digest, flags=re.MULTILINE)
        assert len(markers) == len(set(markers)) == PARTS
        assert all(digest.count(f"<</{marker}>>") >= 1 for marker in markers)

    def test_the_split_scan_stops_at_the_same_question_and_a_person_can_answer(
        root: pathlib.Path, desk: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        Agents(monkeypatch)

        split_scan(root)

        assert graph.waiting_map(root) is not None
        assert not (desk / "maps").exists()
        command(monkeypatch, "--approve", root)
        assert (desk / "maps" / "sample.md").read_text() == mapper.render(READ_MAP)

    def test_a_second_look_is_one_agent_that_may_open_everything(
        root: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        agents = Agents(monkeypatch, reads="docs/guide.md")
        agents.reply = map_naming("src/app.py")

        def then_read_the_source(path: str) -> None:
            if len(agents.tasks) == PARTS:
                agents.reads = "src/app.py"

        agents.before = then_read_the_source
        final = split_scan(root)

        assert final["passes"] == 1
        assert len(agents.tasks) == PARTS + 1
        assert "src/app.py" in final["visited"]

    def test_a_split_scan_that_died_repeats_only_the_agents_that_had_not_finished(
        root: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        agents = Agents(monkeypatch)

        def fail_on_source(path: str) -> None:
            if path == "src/app.py":
                raise ConnectionError("dropped on purpose")

        agents.before = fail_on_source
        with pytest.raises(ConnectionError):
            split_scan(root)
        done = len(agents.results)
        again = Agents(monkeypatch)

        final = split_scan(root, carry_on=True)

        assert done >= 1
        assert len(again.tasks) == PARTS - done
        assert len(final["visited"]) == PARTS

    def test_every_agent_leaves_its_notes(root: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
        Agents(monkeypatch)
        split_scan(root, at_once=PARTS)

        told = memory.recall(root)

        assert all(f"- {path}: lines 1-" in told for path in ("README.md", "src/app.py", *FILES))

    def test_the_command_can_split_and_does_not_by_itself(
        root: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        agents = Agents(monkeypatch)
        command(monkeypatch, root)
        assert len(agents.tasks) == 1
        checkpoints.DATABASE.unlink()

        command(monkeypatch, "--by-folder", "--turns", "24", "--passes", "0", root)

        assert len(agents.tasks) == 1 + PARTS
        assert "waiting    for your answer" in capsys.readouterr().err

    def test_the_count_can_be_printed_without_a_model(
        root: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        monkeypatch.setattr("sys.argv", ["imports", str(root)])

        imports.main()

        printed = capsys.readouterr().out
        assert printed.startswith("5 files, 2 imports between them")
        assert re.search(r"by top folder +5 parts +cuts +2 \(100%\)", printed)

**What each part does:**

- `Agents` is a scripted model that answers each agent by the files in its task.
- **`test_five_at_once_...`** makes five agents wait for each other in the middle of a request. At that moment all five have the same
  root and five different lists of files.
- **`..._with_any_tool`** tries every tool that opens a file.
- **`..._stops_at_the_same_question_...`** checks that nothing is written before a yes.
- **`..._repeats_only_the_agents_that_had_not_finished`** stops a scan with an error and carries it on.
- The others check the count, the budget, the fences and the command.

**Check it:**

    uv run pytest -q

Everything passes: 291 in the recorded build, and one test is skipped when the embedding model is not on the machine.

## Step 6 — Plan two scans, then run them

**Where:** the repository root.
**Why this step exists:** the count says what is cut. Only a scan shows what the agents do about it.

Write down before you start: what is the same, what is not, and the most requests you allow. Look up the limit of your model. The
free one allows 20 requests a minute. The recorded build ran the agents one after the other, with a pause between requests, and so it
did not compare time.

**Run this:**

    export CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"
    export CARTOGRAPHER_MAX_TOKENS=8192
    read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k

    mkdir -p ~/scans/one ~/scans/five
    (cd ~/scans/one && ~/workspace/personal/cartographer/.venv/bin/cartographer --turns 24 --passes 0 "$CARTOGRAPHER_TARGET")
    (cd ~/scans/five && ~/workspace/personal/cartographer/.venv/bin/cartographer --by-folder --turns 24 --passes 0 "$CARTOGRAPHER_TARGET")

**What each part does:** each scan runs in a folder of its own, so that neither has notes from the other. At most 28 requests each.

**Check it:** count how often an agent was told `belongs to another agent`, and which file it wanted. In the recorded build that was
89 times, and the five-way scan ended without a map: the last reply was cut off three times. Yours may be different. Keep it either way.

## Step 7 — Write `docs/parallelism.md`

**Where:** `docs/parallelism.md` — new file. Add a line about the wall to `docs/security.md`.
**Why this file exists:** the count, the result and the differences between the two scans belong together.

This is the recorded build's version. Use your own runs.

**Add this code:**

    # One agent, or one for each folder

        uv run cartographer --by-folder REPO_ROOT

    gives each top folder of the repository to an agent of its own. It is not the default.

    | Option | Meaning |
    |---|---|
    | `--by-folder` | one agent for each top folder; files that are in no folder are one part too |
    | `--turns N` | exploring turns, for all agents together (14) |
    | `--passes N` | how many second looks are allowed, 0 to 2 (2) |
    | `--at-once N` | how many agents run at the same time (1) |

    ## How it works

        START -> explore_part (one for each folder) -> digest -> synthesise -> approve -> publish -> END

    Everything after exploring is the same graph: the same limits, the same question for a person, the same saved scan. The
    turns are divided, so that all agents together get no more requests than one agent would. A second look is one agent, and it
    may open everything. If the scan dies, only the agents that had not finished run again.

    ## What keeps the agents apart

    - **Files.** Each agent can open only its own files. The check is in `tools.resolve`, after all the old ones, so every tool that
      opens a file inherits it. `list_files` still shows every name.
    - **The setting belongs to the thread.** It is a `ContextVar`, not a global. A test runs five agents that wait for each other, and
      each still sees only its own files.
    - **The root is shared, and is the same for all.** `tools.SANDBOX` is one global for the whole process. All agents of a scan set it to
      the same folder, and the test checks it while all five are running. Two scans of different repositories must not run in one
      process. The command runs one, and the MCP server holds its lock for a whole scan.
    - **Text from outside.** What each agent read is fenced with its own marker before the map is written.

    ## Count the imports first

        uv run python -m cartographer.imports REPO_ROOT

    counts pairs of files where one imports the other, and how many of those pairs a split would separate. It needs no model.
    click `8.5.0`, 130 files:

    | Split | Parts | Imports cut, of 153 |
    |---|---|---|
    | Files in turn | 2 | 78 (51%) |
    | Files in turn | 5 | 129 (84%) |
    | Files in turn | 10 | 145 (95%) |
    | Neighbours, same size | 2 | 93 (61%) |
    | Neighbours, same size | 5 | 122 (80%) |
    | Neighbours, same size | 10 | 132 (86%) |
    | **By top folder** | 5 | **92 (60%)** |

    Splitting by folder cuts the fewest here. All 61 imports inside `src` stay together, because one agent gets all of `src`. The 92
    that are cut go from the tests (79) and the examples (13) into the library.

    **How it counts.** It reads the syntax tree of each Python file, also imports inside functions and under `TYPE_CHECKING`, and
    resolves relative ones. A pair counts once, however often it is imported.

    **What it misses:**

    - `import click` counts as a link to `click/__init__.py`. That is 52 of the 92. Which file the code really needs is not known.
    - Calls, inheritance and shared data are not counted.
    - Imports made from a string are not seen.
    - Links that are not imports. A page of documentation about `Command` depends on `core.py`, and the count says it depends on
      nothing.

    ## One real scan of each

    31 December 2026, click `8.5.0`, free model, planned before the first request, one run each. 48 requests in all, no rate limit.

    The same for both: commit, model, settings, reply cap of 8,192 tokens, the four default tools, empty memory, no second look, and
    at most 25 exploring requests.

    | | One agent | Five agents |
    |---|---|---|
    | Exploring requests, of 25 | 19 | 25 |
    | Tokens in, exploring | 1,527,663 | 578,116 |
    | Files opened, of 130 | 115 | 126 |
    | Calls refused, "belongs to another agent" | 0 | 89 |
    | Tokens into the map writer, first try | 401,529 | 340,535 |
    | Replies from the map writer | 1 | 3, all cut off at 8,192 tokens |
    | Map | 41 symbols | **none** |
    | Names and lines right, by the rule of `docs/evals.md` | 41 and 41 | |

    **The five agents produced no map.** They finished exploring. Then the map writer's reply was cut off at the reply cap, three
    times at the same character. The scan is saved at that step. It was not run again.

    This does not show that splitting caused it. One agent failed in the same way on Day 17. The
    map writer had fewer tokens to read here than with one agent.

    **The five read more for less.** They opened 126 files with 578,116 tokens. The single agent opened 115 with 1,527,663. (It also opened `LICENSE.txt`, which is not among the 130.) Five short
    conversations are sent again less often than one long one.

    **89 calls asked for a file of another agent.** 34 came from the agent with `README.md`, 37 from the one with `docs`, and 18 from
    the one with `tests`. The first two have no Python imports into `src` at all, so the count did not predict 71 of the 89.

    ## What was not the same

    - The five were told about each other and got a list of their files.
    - One agent cannot use the turns another left over. The single agent stopped by itself after 19 requests.
    - The map writer got five conclusions, not one.
    - The agents ran **one after the other**, and requests started at least four seconds apart, in both runs. The free model
      allows 20 requests a minute. So time was not compared, and whether five at once would be faster was not tested.

    One run each, one repository, one model. The single agent's map was checked for names and lines, not for whether its claims
    are true.

**What each part does:** it gives the result that failed the same space as the one that worked, and a list of what was not equal.

**Check it:** every number in the file comes from one of your own runs.

## Step 9 — Lint, types, tests

**Where:** the repository root
**Why this step exists:** the same three gates CI runs on every push.

**Run this:**

    uv run ruff check . && uv run ruff format .
    uv run mypy src
    uv run pytest -q

**What each part does:**

- `ruff check .` lints the whole repository; `&&` runs `ruff format .` only if the lint passed,
  and the formatter rewrites files to the house style.
- `mypy src` type-checks the package.
- `pytest -q` runs every test quietly, one dot per test.

**Check it:** all three clean.

## Step 10 — Commit, tag the day, merge

**Where:** the repository root
**Why this step exists:** one branch per day, merged the same day, so the day is one diff and one
tag.

**Run this:**

    git add -A
    git commit -m "Day-24 | <your name> | Add. One agent for each folder, and a count of what a split cuts"
    git tag day-24
    git checkout main
    git merge --ff-only day-24-one-against-five

**What each part does:**

- `git add -A` stages every new and changed file.
- `git commit -m "..."` records them as one commit, in the series' commit format from Day 00, Step 12; `Add` because it is new.
- `git tag day-24` bookmarks today's commit locally, so `git diff day-23 day-24` shows the whole day.
- `git checkout main` then `git merge --ff-only day-24-one-against-five` moves `main` forward to
  today's branch, refusing rather than inventing a merge commit if `main` moved.

**Check it:** `git log --oneline -1` on `main` shows today's commit, and `git status` is clean.

## Before you call it done

- `uv run pytest -q` green with no `OPENROUTER_API_KEY` set
- You counted the imports before the first request, and wrote down what the count misses
- Five agents at once keep their own files, and you can say why a global would not work
- The split scan stops at the same question as the normal one
- Both scans ran once, and `docs/parallelism.md` has them both, also if one failed
- You can name every difference between the two
- No scan is waiting on your disk that you have forgotten
