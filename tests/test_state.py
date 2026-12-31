import pathlib
from typing import Any

import pytest
from langgraph.errors import InvalidUpdateError
from langgraph.graph import START, StateGraph

from cartographer.records import Symbol
from cartographer.state import Scan, by_location, files_read, open_questions, start, union
from test_client import call_of
from test_mapper import SAMPLE


def symbol(name: str, file: str, role: str) -> Symbol:
    return Symbol(name=name, kind="function", file=file, line=1, role=role)


def two_writers(first: dict[str, Any], second: dict[str, Any], parallel: bool = False) -> Any:
    """Run two nodes that write to the project's real Scan, and return the final state."""
    builder = StateGraph(Scan)
    builder.add_node("first", lambda _state: first)
    builder.add_node("second", lambda _state: second)
    builder.add_edge(START, "first")
    builder.add_edge(START if parallel else "first", "second")
    return builder.compile().invoke(start(pathlib.Path("."), 4))


def test_union_keeps_the_first_sighting_and_drops_the_repeat() -> None:
    assert union(["a.py", "b.py"], ["b.py", "c.py"]) == ["a.py", "b.py", "c.py"]


def test_reducers_do_not_change_the_value_they_were_handed() -> None:
    paths, symbols = ["a.py"], [symbol("greet", "a.py", "old")]

    union(paths, ["b.py"])
    by_location(symbols, [symbol("greet", "a.py", "new")])

    assert paths == ["a.py"]
    assert [found.role for found in symbols] == ["old"]


def test_by_location_replaces_the_earlier_record_and_keeps_its_position() -> None:
    first = [symbol("greet", "src/app.py", "unclear"), symbol("main", "src/app.py", "entry")]
    second = [symbol("greet", "src/app.py", "formats the greeting")]

    merged = by_location(first, second)

    assert [(found.name, found.role) for found in merged] == [
        ("greet", "formats the greeting"),
        ("main", "entry"),
    ]


def test_by_location_keeps_two_symbols_that_share_a_name_in_different_files() -> None:
    merged = by_location([symbol("main", "a.py", "one")], [symbol("main", "b.py", "two")])

    assert [(found.file, found.role) for found in merged] == [("a.py", "one"), ("b.py", "two")]


def test_files_read_counts_only_reads_that_returned_something() -> None:
    calls = [
        call_of("c1", "list_files", '{"pattern": "*.py"}'),
        call_of("c2", "outline", '{"path": "outlined.py"}'),
        call_of("c3", "read_file", '{"path": "read.py", "start": 1, "end": 9}'),
        call_of("c4", "read_symbol", '{"path": "read.py", "name": "greet"}'),
        call_of("c5", "read_file", '{"path": ".env", "start": 1, "end": 9}'),
        call_of("c6", "read_file", '{"path": "cut-off.py"'),
    ]
    results = ["read.py", "outlined.py: 1 symbol", "read.py lines 1-9", "read.py function greet"]
    results += ["error: .env is inside a dot-prefixed path", "error: the arguments were not JSON"]
    messages = [{"role": "assistant", "content": "", "tool_calls": calls}]
    for made, result in zip(calls, results, strict=True):
        messages.append({"role": "tool", "tool_call_id": made["id"], "content": result})

    assert files_read(messages) == ["read.py"]


def test_open_questions_are_the_symbols_in_files_that_were_never_read() -> None:
    asked = (
        "src/click/core.py:190 BaseCommand - the unit every command decorator eventually produces"
    )

    assert open_questions(SAMPLE, ["src/click/types.py"]) == [asked]
    assert open_questions(SAMPLE, ["./src/click/core.py"]) == []


def test_the_same_two_writes_merge_differently_in_each_key() -> None:
    final = two_writers(
        {"visited": ["a.py"], "asked": ["why?"], "transcript": [{"n": 1}], "digest": "first"},
        {"visited": ["b.py", "a.py"], "asked": ["why?"], "transcript": [{"n": 1}], "digest": "2"},
    )

    assert final["visited"] == ["a.py", "b.py"]
    assert final["asked"] == ["why?", "why?"]
    assert final["transcript"] == [{"n": 1}, {"n": 1}]
    assert final["digest"] == "2"


def test_the_scan_keeps_one_record_for_a_symbol_described_twice() -> None:
    final = two_writers(
        {"symbols": [symbol("greet", "a.py", "old")]},
        {"symbols": [symbol("greet", "a.py", "new")]},
    )

    assert [found.role for found in final["symbols"]] == ["new"]


def test_an_empty_list_wipes_a_key_that_has_no_reducer() -> None:
    final = two_writers({"questions": ["one", "two"]}, {"questions": []})

    assert final["questions"] == []


def test_two_nodes_in_the_same_step_cannot_both_write_a_key_with_no_reducer() -> None:
    assert two_writers({"visited": ["a"]}, {"visited": ["b"]}, parallel=True)["visited"] == [
        "a",
        "b",
    ]
    with pytest.raises(InvalidUpdateError, match="digest"):
        two_writers({"digest": "one"}, {"digest": "two"}, parallel=True)
