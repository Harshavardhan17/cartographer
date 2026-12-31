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
