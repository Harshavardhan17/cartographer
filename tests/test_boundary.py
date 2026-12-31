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
