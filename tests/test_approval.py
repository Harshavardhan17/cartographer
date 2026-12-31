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


def test_the_question_carries_the_whole_map(
    desk: pathlib.Path, repo: pathlib.Path, monkeypatch: Any
) -> None:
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
        printed = capsys.readouterr()
        assert printed.out.startswith(mapper.render(READ_MAP).rstrip())
        assert f"--approve {repo}" in printed.err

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

    assert graph.SCAN.invoke(graph.start(repo, 4))["repo_map"] == READ_MAP
    assert not (desk / "maps").exists()


def test_the_compile_option_stops_without_a_question(
    desk: pathlib.Path, repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch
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
