import json
import pathlib
from dataclasses import asdict
from typing import Any

import pytest

from cartographer import graph, tools
from test_client import call_of
from test_graph import TURNS, install, map_naming

OPEN = "README.md:190 BaseCommand - the unit every command decorator eventually produces"
UNREAD_MAP = {"content": json.dumps(asdict(map_naming("README.md")))}
UNREAD_TURNS = TURNS[:-1] + [UNREAD_MAP]


def second_look(path: str) -> list[dict[str, Any]]:
    arguments = json.dumps({"path": path, "start": 1, "end": 1})
    return [
        {"content": None, "tool_calls": [call_of("call_3", "read_file", arguments)]},
        {"content": "checked"},
        UNREAD_MAP,
    ]


def nodes_run(root: pathlib.Path) -> list[str]:
    updates = graph.SCAN.stream(graph.start(root, 4), stream_mode="updates")
    return [node for update in updates for node in update]


@pytest.mark.parametrize(("questions", "label"), [([], "done"), ([OPEN], "expand")])
def test_the_router_needs_only_a_dictionary(questions: list[str], label: str) -> None:
    state = graph.start(pathlib.Path("."), 4)
    state["questions"] = questions

    assert graph.route_after_synthesis(state) == label


def test_a_map_that_names_only_files_it_read_skips_the_follow_up(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    install(monkeypatch)

    assert nodes_run(repo) == ["explore", "digest", "synthesise", "approve"]


def test_a_map_that_names_an_unread_file_goes_back_for_it(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    install(monkeypatch, turns=UNREAD_TURNS + second_look("README.md"))

    assert nodes_run(repo)[3:] == ["expand", "digest", "synthesise", "approve"]


def test_the_follow_up_adds_to_the_state_and_closes_what_it_read(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    install(monkeypatch, turns=UNREAD_TURNS + second_look("README.md"))

    final = graph.SCAN.invoke(graph.start(repo, 4))

    assert [message["role"] for message in final["transcript"]].count("system") == 2
    assert final["visited"] == ["src/app.py", "README.md"]
    assert final["asked"] == [OPEN]
    assert final["questions"] == []


def test_a_follow_up_that_reads_something_else_leaves_the_question_open(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    install(monkeypatch, turns=UNREAD_TURNS + second_look("src/app.py"))

    final = graph.SCAN.invoke(graph.start(repo, 4, max_passes=1))

    assert final["questions"] == [OPEN]


def test_the_follow_up_is_asked_only_about_the_unread_symbols(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    both = map_naming("README.md")
    both.key_symbols.extend(map_naming("src/app.py").key_symbols)
    turns = TURNS[:-1] + [{"content": json.dumps(asdict(both))}] + second_look("README.md")
    sent = install(monkeypatch, turns=turns)

    graph.SCAN.invoke(graph.start(repo, 4))

    task = sent[len(TURNS)][0][1]["content"]
    assert f"- {OPEN}" in task
    assert "src/app.py" not in task


def test_the_follow_up_reads_the_scanned_repository_even_when_it_runs_first(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    install(monkeypatch, turns=second_look("README.md"))
    monkeypatch.setattr(tools, "SANDBOX", (repo / "src").resolve())
    state = graph.start(repo, 4)
    state.update({"repo_map": map_naming("README.md"), "questions": [OPEN]})

    wrote = graph.expand_context(state)

    assert wrote["visited"] == ["README.md"]
    assert wrote["questions"] == []
