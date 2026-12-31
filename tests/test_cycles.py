import json
import pathlib
from dataclasses import asdict, replace
from typing import Any

import pytest
from langgraph.errors import GraphRecursionError

from cartographer import graph, records
from test_graph import READ_MAP, TURNS, install
from test_mapper import SAMPLE
from test_routing import OPEN, UNREAD_TURNS, nodes_run, second_look


def never_settles(passes: int) -> list[dict[str, Any]]:
    """The follow-up always opens the wrong file, so the same question comes back."""
    return UNREAD_TURNS + second_look("src/app.py") * passes


def at(passes: int, calls: int, questions: list[str]) -> str:
    state = graph.start(pathlib.Path("."), 4, max_passes=2, max_calls=24)
    state.update({"passes": passes, "calls": calls, "questions": questions})
    return graph.route_after_synthesis(state)


@pytest.mark.parametrize(
    ("passes", "calls", "label"),
    [(1, 23, "expand"), (2, 6, "exhausted"), (0, 24, "exhausted")],
)
def test_an_open_question_goes_back_only_while_both_limits_hold(
    passes: int, calls: int, label: str
) -> None:
    assert at(passes, calls, [OPEN]) == label


def test_a_scan_with_nothing_open_is_done_even_when_both_limits_are_spent() -> None:
    assert at(2, 24, []) == "done"


def test_without_the_limits_only_the_framework_stops_the_loop_and_there_is_no_map(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    sent = install(monkeypatch, turns=never_settles(50))
    endless = graph.start(repo, 4, max_passes=10**9, max_calls=10**9)

    with pytest.raises(GraphRecursionError):
        graph.SCAN.invoke(endless, {"recursion_limit": 60})

    assert len(sent) == len(TURNS) + 19 * 3


def test_the_pass_limit_stops_the_same_loop_and_keeps_the_map(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    install(monkeypatch, turns=never_settles(50))

    nodes = nodes_run(repo)

    assert nodes == ["explore", "digest", "synthesise"] + ["expand", "digest", "synthesise"] * 2 + [
        "approve"
    ]
    assert len(nodes) < graph.backstop(2)


def test_the_call_limit_stops_a_scan_that_still_has_passes_left(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    sent = install(monkeypatch, turns=never_settles(50))

    final = graph.SCAN.invoke(graph.start(repo, 4, max_passes=9, max_calls=7))

    assert (final["passes"], final["calls"], len(sent)) == (1, 7, 7)
    assert final["repo_map"].key_symbols


def test_each_scan_counts_only_its_own_calls(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    for _ in range(2):
        sent = install(monkeypatch, turns=never_settles(2))
        final = graph.SCAN.invoke(graph.start(repo, 4))

        assert final["calls"] == len(sent) == len(TURNS) + 2 * 3


def test_the_second_map_replaces_the_first_and_can_settle_the_question(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    corrected = {"content": json.dumps(asdict(READ_MAP))}
    install(monkeypatch, turns=UNREAD_TURNS + second_look("README.md")[:-1] + [corrected])

    final = graph.SCAN.invoke(graph.start(repo, 4))

    assert final["repo_map"] == READ_MAP
    assert final["questions"] == []
    assert final["passes"] == 1


def test_every_map_request_carries_everything_read_so_far(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    sent = install(monkeypatch, turns=never_settles(2))

    graph.SCAN.invoke(graph.start(repo, 4))

    maps = [messages[1]["content"] for messages, keywords in sent if "response_format" in keywords]
    assert [text.count("--- read_file(") for text in maps] == [1, 2, 3]


def test_the_model_is_asked_for_a_limited_number_of_findings() -> None:
    assert f"At most {records.MAX_FINDINGS}" in records.MAP_INSTRUCTION
    assert records.MAP_SCHEMA["properties"]["findings"]["maxItems"] == records.MAX_FINDINGS


def test_a_map_with_too_many_findings_is_still_accepted() -> None:
    crowded = replace(SAMPLE, findings=SAMPLE.findings[:1] * (records.MAX_FINDINGS + 1))

    assert records.parse_map(json.dumps(asdict(crowded))) == crowded
