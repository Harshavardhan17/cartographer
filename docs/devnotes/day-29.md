# Day 29: The line I refuse to cross: it writes docs, never code

Dev notes for this day's post: [read the post](https://harshakatkam.dev/the-line-i-refuse-to-cross).
Step numbers follow the full build guide; steps only the repository owner needs, such as publishing to GitHub, are left out. New here? Start with [how to use these notes](README.md).

---

**Today's build:** it writes documents, and a test says so

cartographer writes documents and no code. Until today that was true because nobody had written the code that would break it. Today a test
fails if it stops being true, and the command refuses to put its files into the repository that it reads.

- A **boundary** here is a rule that a test or the program checks. A sentence in the README is not one.
- A **syntax tree** is the structure of a program, as Python itself sees it.
- An **audit hook** is a function that Python calls each time it opens a file, starts a program, or does something similar.

No new dependency. Time: about two hours.

## Where you are starting from

`~/workspace/personal/cartographer` on `main`, with Day 28 merged:

- `src/cartographer/mapper.py` — `save` writes the map into `maps/`, in the folder where you are.
- `src/cartographer/checkpoints.py` — `private_folder` makes `.cartographer/`, in the same folder.
- `src/cartographer/revisions.py` — runs `git` to find the commit and to see if there are changes.
- `src/cartographer/graph.py` and `server.py` — start a scan, and show some errors as a sentence.

Try it before you change anything: start a scan inside a copy of a repository, and look at `git status` there afterwards.

**Check the target first.** Every day opens with the same two lines. The target is
`pallets/click`, cloned once on day 00 into `~/workspace/personal/targets/click` at tag `8.5.0`,
with its path in `CARTOGRAPHER_TARGET`:

    echo "$CARTOGRAPHER_TARGET"
    git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD

The first prints a path ending in `/workspace/personal/targets/click`; the second prints
`8b19813f2bfca99f1018a587a8cf54fc959f2e5d`. If either is wrong, go back to day 00's clone step
and fix it there; do not clone click again today.

## Files you will touch today

| File | New or edited | What it is for |
|---|---|---|
| `src/cartographer/boundary.py` | new | says if a place is inside a repository, refuses, and creates a file without replacing one |
| `src/cartographer/checkpoints.py`, `src/cartographer/graph.py`, `src/cartographer/server.py`, `src/cartographer/agent.py` | edited | ask before the first request |
| `src/cartographer/mapper.py` | edited | a map is a new file, and never goes through a link |
| `src/cartographer/revisions.py` | edited | git may no longer update its own index |
| `tests/test_boundary.py` | new | the two lists, before and after, the witness, and the refusals |
| `tests/test_graph.py` | edited | one test that ran inside the repository now runs outside |
| `docs/boundary.md` | new | what it writes, what proves it, and what it is not |
| `docs/security.md` | edited | one line about it |

## Commands and tools today

| Command | What it does |
|---|---|
| `echo "$CARTOGRAPHER_TARGET"` | Prints the path of the click checkout the agent studies |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Prints the commit that checkout is on; it must be the pinned `8b19813f…` |
| `cd ~/workspace/personal/cartographer` | Moves into the project |
| `git checkout main` | Switches to the main branch, where Day 28 ended |
| `git checkout -b day-29-write-boundary` | Creates today's branch and switches to it |
| `uv run pytest -q` | Runs the whole test suite |
| `uv run ruff check .` | Lints the code |
| `uv run ruff format .` | Rewrites files into the project's standard formatting |
| `uv run mypy src` | Type-checks the package |
| `git diff main` | Shows everything you changed today, for a last read before committing |
| `git add -A` | Stages every change, new files included |
| `git commit -m "..."` | Records the staged changes as one commit |
| `git tag day-29` | Bookmarks today's commit locally |
| `git merge --ff-only day-29-write-boundary` | Moves `main` forward to today's branch (run after `git checkout main`) |
| `git log --oneline -1` | Shows the latest commit in one line |
| `uv run pytest -q tests/test_boundary.py` | Runs today's test file |
| `git clone "$CARTOGRAPHER_TARGET" /tmp/click-copy` | Makes a copy of click that you may damage |
| `uv run --project ~/workspace/personal/cartographer cartographer .` | Starts a scan of the folder you are in |

New tools today: none.

## Step 1 — Create today's branch

**Where:** the repository root.
**Why this step exists:** one branch per day.

**Run this:**

    git checkout main
    git checkout -b day-29-write-boundary

**What each part does:** it starts today's branch from the end of Day 28.

**Check it:** `git branch --show-current` prints the new name.

## Step 2 — Inside, or outside

**Where:** `src/cartographer/boundary.py` — new file.
**Why this file exists:** one place knows what "inside the repository" means.

**Add this code:**

    import pathlib
    from collections.abc import Sequence

    ASK = "--write-inside"

    class BoundaryError(Exception):
        pass

    def inside(place: pathlib.Path, root: pathlib.Path) -> bool:
        """Also through links: both are followed first."""
        place, root = place.resolve(), root.resolve()
        return place == root or root in place.parents

    def keep_out(root: pathlib.Path, places: Sequence[pathlib.Path], instead: str) -> None:
        """Refuse before anything is written, if it would land in the repository that is read."""
        wrong = [str(place.absolute()) for place in places if inside(place, root)]
        if wrong:
            raise BoundaryError(
                f"{' and '.join(wrong)} would be inside {root}, the repository that is being read. "
                f"Nothing was written. {instead}"
            )

    def write_new(path: pathlib.Path, text: str) -> None:
        """Create a file. Never replace one, and never follow a link that is already there."""
        with path.open("x") as out:
            out.write(text)

**What each part does:**

- `inside` follows links first. A folder called `maps` may point somewhere else.
- `keep_out` refuses, names the places, and says what to do instead.
- `write_new` creates a file. With the mode `x`, Python fails if there is one already, and does not follow a link.

## Step 3 — Ask before the first request

**Where:** `src/cartographer/checkpoints.py`, `src/cartographer/graph.py`, `src/cartographer/server.py` and `src/cartographer/agent.py` — edits.
**Why this change exists:** a refusal after 20 requests would be too late.

**Add this code** in `checkpoints.py`, above `private_folder`, and import `boundary`:

    def keep_state_out(root: pathlib.Path) -> None:
        """The saved scan holds source code. It goes into the repository only if somebody chose that."""
        if not os.environ.get(STATE_VARIABLE, "").strip():
            boundary.keep_out(
                root,
                [DATABASE.parent],
                f"Start from another folder, or set {STATE_VARIABLE} to the folder that should hold it.",
            )

**Add this code** in `graph.py`, above `run`:

    def keep_maps_out(root: pathlib.Path) -> None:
        boundary.keep_out(
            root,
            [mapper.MAPS],
            f"Start from another folder, or add {boundary.ASK} if you want the map there.",
        )

Then, in `graph.py`:

- Give `scan` the argument `write_inside: bool = False`. If it is false, the first line is `checkpoints.keep_state_out(root)`.
- In `run`, before a new scan, and in `answer`, before an approval, call `keep_maps_out(root)` unless `chosen.write_inside` is true.
- In `main`, do the same for the state before a trace begins, because a trace makes the folder.
- In `carry_on`, stop first if there is no saved scan. Before, `--resume` made the private folder only to find it empty.
- Add the option:

        parser.add_argument(
            boundary.ASK, action="store_true", help="allow maps/ and .cartographer/ in REPO_ROOT"
        )

In `server.py`, make `checkpoints.keep_state_out(target)` the first line of `mapped`. In `agent.py`, check `TRANSCRIPT` in `main`. Add `boundary.BoundaryError` to the lists of errors in `graph.py` and `server.py`.

**What each part does:**

- The map and the private folder have different rules. The map needs `--write-inside`. The private folder may also be named in `CARTOGRAPHER_STATE_IN`, because that is a decision too.
- A scan that is already saved inside can still be shown, continued or rejected. Approving it needs the option.

**Check it:** one test in `tests/test_graph.py` fails now, because it ran inside the repository. Give it the `desk` fixture, and look for the map there.

## Step 4 — Nothing is replaced, and git only reads

**Where:** `src/cartographer/mapper.py` and `src/cartographer/revisions.py` — edits.
**Why this change exists:** both were almost right.

**Add this code** in `mapper.py`, in place of `unused_name` and `save`:

    def unused_name(name: str) -> str:
        numbered = (f"{name}-{number}" for number in itertools.count(2))
        for candidate in itertools.chain([name], numbered):
            places = [MAPS / f"{candidate}{suffix}" for suffix in (".md", ".json")]
            if not any(place.exists(follow_symlinks=False) for place in places):
                return candidate
        raise AssertionError("itertools.count never ends")

    def save(root: pathlib.Path, repo_map: RepoMap) -> None:
        markdown = render(repo_map)

        MAPS.mkdir(exist_ok=True)
        name = unused_name(root.name)
        boundary.write_new(MAPS / f"{name}.md", markdown)
        boundary.write_new(MAPS / f"{name}.json", json.dumps(asdict(repo_map), indent=2))

        print(markdown)
        print(f"wrote maps/{name}.md", file=sys.stderr)
        print(f"[meter] {METER}", file=sys.stderr)

**Add this code** in `revisions.py`, in place of `git`:

    def git(root: pathlib.Path, *arguments: str) -> str:
        finished = subprocess.run(
            ("git", "--no-optional-locks", "-c", "core.fsmonitor=false", "-C", str(root), *arguments),
            capture_output=True,
            text=True,
            check=False,
        )
        if finished.returncode != 0:
            detail = finished.stderr.strip() or f"git {arguments[0]} failed in {root}"
            raise RevisionError(detail.splitlines()[-1])
        return finished.stdout.strip()

**What each part does:**

- A link that points to nothing also counts as a name that is used.
- `git status` updates `.git/index` if the times of files have changed. `--no-optional-locks` switches that off.

## Step 5 — The proof

**Where:** `tests/test_boundary.py` — new file.
**Why this file exists:** the sentence "it writes documents, never code" should be able to fail.

**Add this code:**

    import ast
    import contextlib
    import hashlib
    import json
    import os
    import pathlib
    import stat
    import subprocess
    import sys

    import pytest

    import cartographer
    from cartographer import agent, boundary, checkpoints, graph, mapper, probe, server, tools
    from test_graph import READ_MAP, command, install
    from test_server import advertised_tools, answered, call, prompts, templates

    PACKAGE = pathlib.Path(cartographer.__file__).parent

    # Every place in the package that can change something outside the process, and why it is there.
    # A new one fails the test below. Add it here only after you decided that it should exist.
    CAN_WRITE = {
        ("agent.py", "main", "write_text"): "transcript.json, a command for developers",
        ("boundary.py", "write_new", "open"): "the only way that a map gets written",
        ("checkpoints.py", "private_folder", "mkdir"): "the private folder",
        ("checkpoints.py", "private_folder", "write_text"): "its .gitignore",
        ("checkpoints.py", "private_database", "sqlite3.connect"): "saved scans, memory and index",
        ("mapper.py", "save", "MAPS.mkdir"): "the folder for maps",
        ("revisions.py", "git", "subprocess.run"): "git, only for reading: see GIT_READS",
        ("spending.py", "save_prices", "write_text"): "the public price list",
        ("tracing.py", "file_tracer", "open"): "one trace",
        ("tracing.py", "recording", "mkdir"): "the folder for traces",
    }
    GIT_READS = {"rev-parse", "status", "for-each-ref"}

    METHODS = {
        "chmod", "hardlink_to", "mkdir", "open", "rename", "rmdir", "symlink_to", "touch", "unlink",
        "write_bytes", "write_text",
    }  # fmt: skip
    MODULES = {"ctypes", "multiprocessing", "os", "pty", "shutil", "sqlite3", "subprocess", "tempfile"}
    HARMLESS = {"os.environ", "os.environ.get", "os.pathsep", "sqlite3.Error", "sqlite3.Connection"}
    NAMES = {"__import__", "compile", "eval", "exec", "getattr", "open", "setattr"}

    def dotted(node: ast.expr) -> str:
        if isinstance(node, ast.Attribute):
            return f"{dotted(node.value)}.{node.attr}"
        return node.id if isinstance(node, ast.Name) else "?"

    def reads_only(call_: ast.Call) -> bool:
        """open() without a mode, or with a plain 'r'."""
        given = [*call_.args[-1:], *(word.value for word in call_.keywords if word.arg == "mode")]
        modes = [one.value for one in given if isinstance(one, ast.Constant)]
        return bool(modes) and all(mode in ("r", "rb") for mode in modes)

    def can_write(source: str) -> set[tuple[str, str]]:
        """The function and the call, for each call that may change something outside the process."""
        found: set[tuple[str, str]] = set()

        def visit(node: ast.AST, function: str) -> None:
            for child in ast.iter_child_nodes(node):
                inner = (
                    child.name
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
                    else function
                )
                if isinstance(child, ast.Call):
                    name = dotted(child.func)
                    last = name.rpartition(".")[2]
                    one_argument_replace = last == "replace" and len(child.args) == 1 and "." in name
                    if (
                        (name.partition(".")[0] in MODULES and name not in HARMLESS)
                        or name in NAMES
                        or (
                            last in METHODS
                            and "." in name
                            and not (last == "open" and reads_only(child))
                        )
                        or (one_argument_replace and not child.keywords and name != "?.replace")
                    ):
                        known = name.partition(".")[0] in {*MODULES, "MAPS"} or name in NAMES
                        found.add((inner, name if known else last))
                if isinstance(child, ast.ImportFrom) and child.module in MODULES:
                    found.add((inner, f"from {child.module} import"))
                visit(child, inner)

        visit(ast.parse(source), "")
        return found

    def test_every_place_that_can_write_is_on_the_list() -> None:
        found = {
            (path.name, function, name)
            for path in sorted(PACKAGE.rglob("*.py"))
            for function, name in can_write(path.read_text())
            if (name, path.name) not in {("getattr", "probe.py")}
        }

        assert found == CAN_WRITE.keys()

    @pytest.mark.parametrize(
        "line",
        [
            "path.write_text('x')",
            "path.write_bytes(b'x')",
            "path.open('w')",
            "path.open(mode='a')",
            "path.open(mode)",
            "open('x', 'w')",
            "path.unlink()",
            "path.rename(other)",
            "path.replace(other)",
            "path.chmod(0o777)",
            "os.remove('x')",
            "os.system('x')",
            "shutil.copy('a', 'b')",
            "subprocess.Popen(['x'])",
            "sqlite3.connect('x')",
            "tempfile.mkdtemp()",
            "getattr(path, 'write_' + 'text')('x')",
            "exec('x')",
            "from os import remove",
        ],
    )
    def test_the_list_would_notice_a_new_one(line: str) -> None:
        assert can_write(f"def new():\n    {line}\n")

    @pytest.mark.parametrize(
        "line",
        [
            "path.read_text()",
            "path.open('r')",
            "text.replace('a', 'b')",
            "os.environ.get('x')",
            "x.get()",
        ],
    )
    def test_the_list_does_not_complain_about_reading(line: str) -> None:
        assert can_write(f"def old():\n    {line}\n") == set()

    def test_git_is_only_asked_to_read() -> None:
        asked = {
            node.args[1].value
            for path in PACKAGE.rglob("*.py")
            for node in ast.walk(ast.parse(path.read_text()))
            if isinstance(node, ast.Call)
            and dotted(node.func) in ("git", "revisions.git")
            and isinstance(node.args[1], ast.Constant)
        }

        assert asked == GIT_READS

    # Every argument that a model can fill in, for each tool. None of them is something to be written.
    AGENT_TOOLS = {
        "list_files": {"pattern"},
        "outline": {"path"},
        "read_symbol": {"path", "name"},
        "read_file": {"path", "start", "end"},
        "search_text": {"text", "folder"},
        "search_code": {"query"},
    }
    SERVER_TOOLS = {
        "list_repo_files": {"pattern"},
        "outline_python_file": {"path"},
        "read_python_symbol": {"path", "name"},
        "read_repo_file": {"path", "start", "end"},
        "map_repo": {"root", "max_turns", "commit", "request_state"},
    }

    def test_no_tool_of_the_agent_takes_something_to_write() -> None:
        offered = {
            tool["function"]["name"]: set(tool["function"]["parameters"]["properties"])
            for name in tools.TOOLSETS
            for tool in tools.toolset(name)
        }

        assert offered == AGENT_TOOLS
        assert tools.HANDLERS.keys() == AGENT_TOOLS.keys()

    def test_no_tool_of_the_server_takes_something_to_write() -> None:
        offered = {tool.name: set(tool.input_schema["properties"]) for tool in advertised_tools()}

        assert offered == SERVER_TOOLS
        assert [probe.attribute(one, "name") for one in templates()] == ["repo_file"]
        assert len(prompts()) == 2

    Snapshot = dict[str, tuple[str, int, int]]

    def snapshot(root: pathlib.Path) -> Snapshot:
        """Contents, permissions and time of every file and folder, .git included."""
        found: Snapshot = {}
        for path in sorted([root, *root.rglob("*")]):
            about = path.lstat()
            content = path.read_bytes() if path.is_file() and not path.is_symlink() else b""
            found[str(path.relative_to(root))] = (
                hashlib.sha256(content).hexdigest(),
                stat.S_IMODE(about.st_mode),
                about.st_mtime_ns,
            )
        return found

    def git_state(root: pathlib.Path) -> list[str]:
        asked = (["status", "--porcelain"], ["rev-parse", "HEAD"], ["for-each-ref"], ["stash", "list"])
        return [
            subprocess.run(
                ["git", "--no-optional-locks", "-C", str(root), *one],
                capture_output=True,
                text=True,
                check=True,
            ).stdout
            for one in asked
        ]

    @pytest.fixture
    def scanned(
        desk: pathlib.Path, checkout: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> pathlib.Path:
        """A repository with a program, an uncommitted change, and times that git has not seen yet."""
        (checkout / "run.sh").write_text("#!/bin/sh\n")
        (checkout / "run.sh").chmod(0o755)
        (checkout / "README.md").write_text("# hello again\n")
        os.utime(checkout / "src" / "app.py", (1, 1))
        install(monkeypatch)
        return checkout.resolve()

    def test_a_whole_scan_with_a_yes_changes_nothing_in_the_repository(
        scanned: pathlib.Path, desk: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        before, git_before = snapshot(scanned), git_state(scanned)

        command(monkeypatch, scanned)
        command(monkeypatch, "--show", scanned)
        command(monkeypatch, "--approve", scanned)
        command(monkeypatch, "--memory", scanned)
        command(monkeypatch, "--forget", scanned)

        assert (desk / "maps" / "sample.md").read_text() == mapper.render(READ_MAP)
        assert snapshot(scanned) == before
        assert git_state(scanned) == git_before

    def test_a_scan_through_the_server_changes_nothing_in_the_repository(
        scanned: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("OPENROUTER_API_KEY", "not-a-real-key")
        monkeypatch.setattr(server, "SERVING", scanned)
        monkeypatch.setattr(tools, "SANDBOX", scanned)
        before, git_before = snapshot(scanned), git_state(scanned)

        text = probe.text_of(call("map_repo", answered(scanned)))
        for name, given in SERVER_TOOLS.items():
            if name != "map_repo":
                call(name, {word: 1 if word in ("start", "end") else "src/app.py" for word in given})

        assert "waiting for a person" in text
        assert snapshot(scanned) == before
        assert git_state(scanned) == git_before

    def test_every_file_that_a_scan_opens_for_writing_is_outside_the_repository(
        scanned: pathlib.Path, desk: pathlib.Path
    ) -> None:
        """Python itself reports each file that is opened, also by libraries. The model is scripted."""
        script = desk / "watched.py"
        script.write_text(
            """
    import json, os, sys
    import pytest
    from test_graph import command, install
    wrote = []
    def watch(event, given):
        if event == "open" and isinstance(given[0], (str, bytes, os.PathLike)):
            if given[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
                wrote.append(os.path.abspath(os.fsdecode(given[0])))
        elif event in ("sqlite3.connect", "os.mkdir", "os.remove", "os.chmod", "os.symlink", "os.link"):
            wrote.append(os.path.abspath(os.fsdecode(given[0])))
        elif event == "os.rename":
            wrote.extend(os.path.abspath(os.fsdecode(one)) for one in given[:2])
        elif event == "subprocess.Popen":
            started.append(list(given[1]))
    started = []
    patch = pytest.MonkeyPatch()
    install(patch)
    sys.addaudithook(watch)
    command(patch, sys.argv[1])
    command(patch, "--approve", sys.argv[1])
    print("WATCHED" + json.dumps([wrote, started]))
    """
        )
        paths = os.pathsep.join([str(pathlib.Path(__file__).parent), str(PACKAGE.parent), *sys.path])
        done = subprocess.run(
            [sys.executable, "-B", str(script), str(scanned)],
            env={"PYTHONPATH": paths, "PATH": os.environ["PATH"]},
            capture_output=True,
            text=True,
            check=True,
        )

        wrote, started = json.loads(done.stdout.partition("WATCHED")[2])
        assert any(path.endswith("maps/sample.md") for path in wrote)
        assert any(path.endswith("scans.sqlite") for path in wrote)
        assert [path for path in wrote if boundary.inside(pathlib.Path(path), scanned)] == []
        assert {argument[:2] == ["git", "--no-optional-locks"] for argument in started} == {True}

    @pytest.fixture
    def standing_in(scanned: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
        """The same, but the command is started inside the repository."""
        monkeypatch.chdir(scanned)
        monkeypatch.delenv(checkpoints.STATE_VARIABLE, raising=False)
        return scanned

    @pytest.mark.parametrize("where", [".", "src"])
    @pytest.mark.parametrize("extra", [[], ["--trace"]])
    def test_a_scan_from_inside_the_repository_is_refused_before_any_request(
        where: str, extra: list[str], standing_in: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        sent = install(monkeypatch)
        before = snapshot(standing_in)
        monkeypatch.chdir(standing_in / where)

        with pytest.raises(SystemExit) as caught:
            command(monkeypatch, *extra, standing_in)

        said = str(caught.value)
        assert (
            "the repository that is being read. Nothing was written. Start from another folder" in said
        )
        assert sent == []
        assert snapshot(standing_in) == before

    @pytest.mark.parametrize(
        "option",
        [["--memory"], ["--forget"], ["--show"], ["--resume"], ["--approve"], ["--reject", "no"]],
    )
    def test_no_other_option_leaves_a_folder_in_the_repository(
        option: list[str], standing_in: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        before = snapshot(standing_in)

        with contextlib.suppress(SystemExit):
            command(monkeypatch, *option, standing_in)

        assert snapshot(standing_in) == before

    def test_a_person_can_ask_for_it(
        standing_in: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        before = snapshot(standing_in)
        command(monkeypatch, "--write-inside", standing_in)
        with pytest.raises(SystemExit, match="or add --write-inside"):
            command(monkeypatch, "--approve", standing_in)
        command(monkeypatch, "--write-inside", "--approve", standing_in)

        after = snapshot(standing_in)
        new = {path.partition("/")[0] for path in after.keys() - before.keys()}
        assert new == {"maps", ".cartographer"}
        assert {path for path in before if path != "." and after[path] != before[path]} == set()

    def test_a_folder_that_is_a_link_into_the_repository_counts_as_inside(
        scanned: pathlib.Path, desk: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        (desk / "maps").symlink_to(scanned / "src")
        before = snapshot(scanned)

        with pytest.raises(SystemExit, match="would be inside"):
            command(monkeypatch, scanned)

        assert snapshot(scanned) == before

    def test_a_map_never_goes_through_a_link_that_is_already_there(
        scanned: pathlib.Path, desk: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        (desk / "maps").mkdir()
        (desk / "maps" / "sample.md").symlink_to(scanned / "not-there-yet.py")
        before = snapshot(scanned)

        command(monkeypatch, scanned)
        command(monkeypatch, "--approve", scanned)

        assert snapshot(scanned) == before
        assert (desk / "maps" / "sample-2.md").read_text() == mapper.render(READ_MAP)
        with pytest.raises(FileExistsError):
            boundary.write_new(desk / "maps" / "sample.md", "x")
        assert snapshot(scanned) == before

    def test_the_server_keeps_its_saved_scan_out_of_the_repository_too(
        standing_in: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("OPENROUTER_API_KEY", "not-a-real-key")
        monkeypatch.setattr(server, "SERVING", standing_in)
        sent = install(monkeypatch)
        before = snapshot(standing_in)

        result = call(
            "map_repo", {"root": str(standing_in), "max_turns": 6, "commit": "", "request_state": ""}
        )

        assert probe.failed(result) is True
        assert f"set {checkpoints.STATE_VARIABLE} to the folder" in probe.text_of(result)
        assert sent == []
        assert snapshot(standing_in) == before

    def test_a_folder_for_the_state_that_somebody_named_is_used(
        standing_in: pathlib.Path, desk: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv(checkpoints.STATE_VARIABLE, str(desk))

        checkpoints.keep_state_out(standing_in)

        monkeypatch.setenv(checkpoints.STATE_VARIABLE, " ")
        with pytest.raises(boundary.BoundaryError):
            checkpoints.keep_state_out(standing_in)

    def test_the_developer_command_does_not_leave_its_transcript_in_the_repository(
        standing_in: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(tools, "SANDBOX", standing_in)
        monkeypatch.setattr("sys.argv", ["agent", "look around"])
        sent = install(monkeypatch)

        with pytest.raises(SystemExit, match="would be inside"):
            agent.main()

        assert sent == []
        assert not (standing_in / "transcript.json").exists()

    def test_a_neighbour_with_a_similar_name_is_outside(tmp_path: pathlib.Path) -> None:
        assert not boundary.inside(tmp_path / "repo-maps", tmp_path / "repo")
        assert boundary.inside(tmp_path / "repo" / "maps", tmp_path / "repo")
        assert boundary.inside(tmp_path / "repo", tmp_path / "repo")
        assert boundary.inside(tmp_path / "other" / ".." / "repo" / "x", tmp_path / "repo")

    def test_a_scan_that_is_started_from_other_code_is_refused_too(standing_in: pathlib.Path) -> None:
        with pytest.raises(boundary.BoundaryError, match="Nothing was written"):
            graph.scan(standing_in, 4, "one")

**What each part does:**

- `CAN_WRITE` has every place that can change something outside the program, with the reason. The test wants the same set, no more and no less.
- **`test_the_list_would_notice_a_new_one`** tries 19 ways to write. If you know another one, add it.
- `AGENT_TOOLS` and `SERVER_TOOLS` have every argument that a model can fill in.
- `snapshot` takes content, permissions and time of every file, with `.git`.
- **`test_every_file_that_a_scan_opens_for_writing_...`** runs a scripted scan in a new Python with an audit hook. The hook sees files that libraries open, too.
- The others start the command in the wrong place: inside, below, through a link, and through the server.

**Check it:**

    uv run pytest -q

Everything passes: 488 in the recorded build, and one test is skipped until the model from Day 23 is on your disk.

## Step 6 — Break it

**Where:** a copy, or your working folder.
**Why this step exists:** you want to see it fail once.

Add a function with `path.write_text(text)` to any module, and run the test file. Then remove `"--no-optional-locks"` from `revisions.py`, and run it again.

**Check it:** the first change fails the list. The second fails the comparison. Take both out again.

## Step 7 — Start it in the wrong folder

**Where:** a copy of click.
**Why this step exists:** this is what most people will do.

**Run this:**

    git clone "$CARTOGRAPHER_TARGET" /tmp/click-copy
    cd /tmp/click-copy
    uv run --project ~/workspace/personal/cartographer cartographer .
    git status --short

**What each part does:** no key is needed. It stops before the first request.

**Check it:** you see `Nothing was written`, and `git status` prints nothing.

## Step 8 — Write `docs/boundary.md`

**Where:** `docs/boundary.md` — new file. Add a line to `docs/security.md`.
**Why this file exists:** someone who trusts this with a repository should know what the proof covers.

**Add this code:**

    # What it writes, and where

    cartographer reads a repository and writes a document about it. It never changes the repository.

    | It writes | Where | When |
    |---|---|---|
    | `NAME.md` and `NAME.json`, the map | `maps/`, in the folder where you started it | after a person said yes |
    | saved scans, notes, the search index, traces, the price list | `.cartographer/`, a private folder | while it works |
    | `transcript.json` | the folder where you started it | only `python -m cartographer.agent`, a command for developers |

    A map is a new file each time. An older one is never replaced.

    ## Not inside the repository

    If one of these folders would be inside the repository that is being read, the command stops **before the first request**, and nothing is written:

        .../click/maps would be inside .../click, the repository that is being read. Nothing was written.
        Start from another folder, or add --write-inside if you want the map there.

    **This is new since Day 29.** Before, `cd click && cartographer .` put `maps/` and `.cartographer/` into click. Git ignored only the second one.

    - **The map** goes into the repository only with `--write-inside`. The scan and the approval each need it.
    - **The private folder** holds source code. It goes there with `--write-inside`, or if you name a folder yourself in `CARTOGRAPHER_STATE_IN`.
    - **The MCP server** has no such option. If an editor starts it inside the repository, add `--env CARTOGRAPHER_STATE_IN=/a/folder`.
    - **A scan that is already saved inside** can still be shown, continued, rejected or deleted. Approving it needs the option.

    Links are followed first. A `maps` folder that is a link into the repository counts as inside.

    ## What proves it

    `tests/test_boundary.py`, with a scripted model and no network:

    1. **A list of every place in the package that can write.** There are ten. The test reads the syntax tree of the package and fails if there is an eleventh, or one less.
    2. **A list of every argument that a model can fill in,** for the tools of the agent and of the MCP server. None of them is something to be written. A new tool or argument fails
       the test until someone has looked at it.
    3. **Before and after.** A repository is scanned, approved, and used through the server. Then the content, the permissions and the time of every file are compared, `.git` included,
       and what git says about it.
    4. **Python as a witness.** During a whole scan, Python reports every file that is opened for writing, also by libraries. None is inside the repository.

    The same comparison was made on copies of click `8.5.0`, 225 files and folders, with a scripted model. The code from Day 28 changed one of them. The code from Day 29 changed none.

    **It found something.** cartographer asks git if there are uncommitted changes. `git status` writes to `.git/index` when the times of files have changed. So a scan could change a file
    in the repository, although only one that git keeps for itself. Now git is started with `--no-optional-locks`, which switches that off.

    ## What it is not

    - **Not a sandbox.** The process runs with your rights. If its code tried to write somewhere, nothing would stop it.
    - **Not a protection against someone who changes the code.** They can change the list too. The test makes that visible in a diff. It does not prevent it.
    - **Not complete.** The list knows the usual ways to write in Python. The witness knows what happened in one scripted scan, and not what could happen.
    - **Two commands for developers do not check the folder:** the one that saves the public price list, and the one that compares two ways to search. Start them somewhere else.
    - **Another program runs.** `git` is started for three questions: which commit, which changes, which branches and tags.
    - **Not a promise about the text.** A map can be wrong, and a person can copy a wrong sentence into code.

    ## Why the line is there

    This is an opinion. A wrong sentence in a map is read by someone who has the code next to it, and can check it. A wrong line in the code runs, and others build on it. An agent that does not
    know when it is wrong should do the first and not the second. Other projects draw this line elsewhere, with good reasons.

**What each part does:** the section "What it is not" is as important as the proof. Do not shorten it.

**Check it:** the reason for the line is called an opinion.

## Step 10 — Lint, types, tests

**Where:** the repository root.
**Why this step exists:** the same gates that CI runs.

**Run this:**

    uv run ruff check . && uv run ruff format .
    uv run mypy src
    uv run pytest -q

**What each part does:** lint and format, type-check `src`, run every test. The boundary is one of the tests, so CI checks it without a new step.

**Check it:** all three are clean.

## Step 11 — Commit, tag the day, merge

**Where:** the repository root, on `day-29-write-boundary`.
**Why this step exists:** one branch per day, merged the same day, so the day is one diff and one
tag.

Look in `git diff main` for a new line in `CAN_WRITE`. Each one needs a reason that you would say out loud.

**Run this:**

    git add -A
    git commit -m "Day-29 | <your name> | Add. Nothing is written into the repository, with tests that fail if that changes"
    git tag day-29
    git checkout main
    git merge --ff-only day-29-write-boundary

- `git add -A` stages every change, including the new files.
- `git commit -m "..."` records them as one commit, in the series' commit format from Day 00, Step 12; `Add` because the boundary is new.
- `git tag day-29` bookmarks today's commit locally, so `git diff day-28 day-29` shows the whole
  day.
- `git checkout main` then `git merge --ff-only day-29-write-boundary` moves `main` forward to
  today's branch, refusing rather than inventing a merge commit if `main` moved.

**Check it:** `git log --oneline -1` on `main` shows today's commit, and `git status` is clean.

## Before you call it done

- `uv run pytest -q` green with no `OPENROUTER_API_KEY` set
- You added a way to write, and saw the list fail
- A scan from inside a repository stops before the first request
- `git status` in the scanned repository is the same before and after
- `docs/boundary.md` says that this is not a sandbox
- You call the reason for the line an opinion
