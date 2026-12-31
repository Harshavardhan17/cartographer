import json
import pathlib
import sys
from dataclasses import asdict, replace
from typing import Any

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from cartographer import agent, graph, mapper, tools, trust
from cartographer.budget import METER
from cartographer.records import RepoMap
from test_client import call_of
from test_mapper import SAMPLE

READ_APP = '{"path": "src/app.py", "start": 1, "end": 5}'


def map_naming(path: str) -> RepoMap:
    return replace(SAMPLE, key_symbols=[replace(SAMPLE.key_symbols[0], file=path)])


READ_MAP = map_naming("src/app.py")
TURNS: list[dict[str, Any]] = [
    {"content": None, "tool_calls": [call_of("call_1", "list_files", '{"pattern": "*.py"}')]},
    {"content": None, "tool_calls": [call_of("call_2", "read_file", READ_APP)]},
    {"content": "src/app.py is the entry point"},
    {"content": json.dumps(asdict(READ_MAP))},
]


def install(
    monkeypatch: pytest.MonkeyPatch,
    fail_at: int | None = None,
    turns: list[dict[str, Any]] = TURNS,
) -> list[Any]:
    """Script the model. Request number fail_at raises once; every request is recorded."""
    remaining = list(turns)
    sent: list[Any] = []

    def fake_post(messages: list[Any], **keywords: Any) -> dict[str, Any]:
        sent.append(json.loads(json.dumps([messages, keywords])))
        if len(sent) == fail_at:
            raise ConnectionError("dropped on purpose")
        METER.record({})
        return {"choices": [{"message": remaining.pop(0)}]}

    monkeypatch.setattr(agent, "post", fake_post)
    monkeypatch.setattr(mapper, "post", fake_post)
    return sent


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


def test_each_node_runs_once_and_in_order(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    install(monkeypatch)

    updates = list(graph.SCAN.stream(graph.start(repo, 4), stream_mode="updates"))

    assert [list(update) for update in updates] == [
        ["explore"],
        ["digest"],
        ["synthesise"],
        ["approve"],
    ]


def test_the_state_hands_each_node_what_the_last_one_wrote(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    install(monkeypatch)

    final = graph.SCAN.invoke(graph.start(repo, 4))

    roles = [message["role"] for message in final["transcript"]]
    assert roles == ["system", "user", "assistant", "tool", "assistant", "tool", "assistant"]
    assert '--- list_files({"pattern": "*.py"}) ---' in final["digest"]
    assert final["repo_map"] == READ_MAP


def test_the_scan_records_what_it_read_and_the_symbols_it_named(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    install(monkeypatch)

    final = graph.SCAN.invoke(graph.start(repo, 4))

    assert final["visited"] == ["src/app.py"]
    assert final["symbols"] == READ_MAP.key_symbols
    assert final["questions"] == final["asked"] == []


def test_the_first_node_points_the_tools_at_the_root_the_state_names(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    install(monkeypatch)
    monkeypatch.setattr(tools, "SANDBOX", (repo / "src").resolve())

    graph.SCAN.invoke(graph.start(repo, 4))

    assert tools.SANDBOX == repo.resolve()


def test_an_initial_state_missing_a_key_fails_at_the_node_that_needs_it(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    install(monkeypatch)
    incomplete = dict(graph.start(repo, 4))
    del incomplete["max_turns"]

    with pytest.raises(KeyError, match="max_turns"):
        graph.SCAN.invoke(incomplete)


def test_without_a_saver_a_failed_graph_starts_again_from_the_first_node(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    install(monkeypatch, fail_at=len(TURNS))
    with pytest.raises(ConnectionError):
        graph.SCAN.invoke(graph.start(repo, 4))

    sent = install(monkeypatch)
    graph.SCAN.invoke(graph.start(repo, 4))

    assert len(sent) == len(TURNS)


def test_with_a_saver_the_same_graph_repeats_only_the_step_that_failed(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    saved_scan = graph.BUILDER.compile(checkpointer=InMemorySaver())
    config: Any = {"configurable": {"thread_id": "one-scan"}}
    sent = install(monkeypatch, fail_at=len(TURNS))
    with pytest.raises(ConnectionError):
        saved_scan.invoke(graph.start(repo, 4), config)
    assert saved_scan.get_state(config).next == ("synthesise",)

    final = saved_scan.invoke(None, config)

    assert len(sent) == len(TURNS) + 1
    assert sent[-1] == sent[-2]
    assert final["repo_map"] == READ_MAP


def test_a_scan_that_wrote_no_map_is_an_error_and_not_an_empty_result() -> None:
    with pytest.raises(RuntimeError, match="without producing a map"):
        graph.finished({"transcript": [], "digest": ""})


def command(monkeypatch: pytest.MonkeyPatch, *arguments: Any) -> None:
    monkeypatch.setattr(sys, "argv", ["graph", *map(str, arguments)])
    graph.main()


def test_the_command_writes_both_files_after_a_yes_and_names_its_steps(
    monkeypatch: pytest.MonkeyPatch,
    repo: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    install(monkeypatch)
    monkeypatch.chdir(repo)

    command(monkeypatch, repo)
    command(monkeypatch, "--approve", repo)

    printed = capsys.readouterr()
    assert (repo / "maps" / f"{repo.name}.md").read_text() == mapper.render(READ_MAP)
    assert json.loads((repo / "maps" / f"{repo.name}.json").read_text()) == asdict(READ_MAP)
    assert printed.err.count("node       ") == 5
    assert "visited   1  symbols   1  open  0  asked  0" in printed.err
