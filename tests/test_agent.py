import json
import pathlib

import pytest

from cartographer import agent, records, tools

GOOD = json.dumps({"symbols": [], "findings": []})
BAD = "Sure! Here is what I found: the file defines two functions."


def test_describe_file_repairs_an_unparseable_reply(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    replies = [BAD, GOOD]
    sent: list[list[dict[str, str]]] = []

    def fake_ask(
        messages: list[dict[str, str]], response_format: dict[str, object] | None = None
    ) -> str:
        sent.append([dict(message) for message in messages])
        return replies.pop(0)

    monkeypatch.setattr(agent, "ask", fake_ask)
    target = tmp_path / "sample.py"
    target.write_text("VALUE = 1\n")

    report = agent.describe_file(target)

    assert report == records.FileReport(symbols=[], findings=[])
    assert len(sent) == 2
    assert sent[1][-2]["content"] == BAD
    assert "not JSON" in sent[1][-1]["content"]


def test_describe_file_gives_up_after_the_last_attempt(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    calls = 0

    def always_bad(
        messages: list[dict[str, str]], response_format: dict[str, object] | None = None
    ) -> str:
        nonlocal calls
        calls += 1
        return BAD

    monkeypatch.setattr(agent, "ask", always_bad)
    target = tmp_path / "sample.py"
    target.write_text("VALUE = 1\n")

    with pytest.raises(records.InvalidReport):
        agent.describe_file(target, attempts=2)

    assert calls == 2


def test_explore_returns_one_tool_message_per_call(monkeypatch: pytest.MonkeyPatch) -> None:
    turns = [
        {
            "choices": [
                {
                    "message": {
                        "content": None,
                        "tool_calls": [
                            {
                                "id": "call_1",
                                "type": "function",
                                "function": {
                                    "name": "list_files",
                                    "arguments": '{"pattern": "*.py"}',
                                },
                            },
                            {
                                "id": "call_2",
                                "type": "function",
                                "function": {"name": "invented", "arguments": "{}"},
                            },
                        ],
                    }
                }
            ]
        },
        {"choices": [{"message": {"content": "src/app.py is the entry point"}}]},
    ]
    monkeypatch.setattr(agent, "post", lambda *args, **kwargs: turns.pop(0))
    monkeypatch.setattr(tools, "dispatch", lambda name, arguments: f"result of {name}")

    messages = agent.explore("map this repository")

    assert [message["role"] for message in messages] == [
        "system",
        "user",
        "assistant",
        "tool",
        "tool",
        "assistant",
    ]
    assert [m["tool_call_id"] for m in messages if m["role"] == "tool"] == [
        "call_1",
        "call_2",
    ]
    assert messages[2]["tool_calls"][0]["id"] == "call_1"
    assert messages[2]["content"] == ""
    assert messages[-1]["content"] == "src/app.py is the entry point"


def test_explore_stops_at_the_turn_limit_and_still_answers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tool_turn = {
        "choices": [
            {
                "message": {
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "call_1",
                            "type": "function",
                            "function": {
                                "name": "list_files",
                                "arguments": '{"pattern": "*.py"}',
                            },
                        }
                    ],
                }
            }
        ]
    }
    final_turn = {"choices": [{"message": {"content": "ran out of budget"}}]}
    choices: list[str] = []

    def fake_post(
        messages: list[dict[str, object]],
        max_tokens: int | None = None,
        response_format: dict[str, object] | None = None,
        tools: list[dict[str, object]] | None = None,
        tool_choice: str = "auto",
        model: str | None = None,
    ) -> dict[str, object]:
        choices.append(tool_choice)
        return final_turn if tool_choice == "none" else tool_turn

    monkeypatch.setattr(agent, "post", fake_post)
    monkeypatch.setattr(tools, "dispatch", lambda name, arguments: "listed 3 files")

    messages = agent.explore("loop forever", max_turns=3)

    assert sum(1 for message in messages if message["role"] == "tool") == 3
    assert choices == ["auto", "auto", "auto", "none"]
    assert messages[-1]["content"] == "ran out of budget"
