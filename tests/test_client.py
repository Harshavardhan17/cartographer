import asyncio
import pathlib
from typing import Any

import pytest
from mcp import Client

from cartographer import client, probe, server


def one_turn(message: dict[str, Any]) -> dict[str, Any]:
    return {"choices": [{"message": message}]}


def call_of(identifier: str, name: str, arguments: str) -> dict[str, Any]:
    return {
        "id": identifier,
        "type": "function",
        "function": {"name": name, "arguments": arguments},
    }


def replies(monkeypatch: pytest.MonkeyPatch, turns: list[dict[str, Any]]) -> list[list[Any]]:
    seen: list[list[Any]] = []

    def fake_post(messages: list[Any], **keywords: Any) -> dict[str, Any]:
        seen.append(list(messages))
        return one_turn(turns.pop(0))

    monkeypatch.setattr(client.agent, "post", fake_post)
    return seen


def ask(question: str, max_turns: int = 6) -> str:
    return asyncio.run(client.answer(question, max_turns=max_turns))


async def listed_by_the_client() -> list[dict[str, Any]]:
    async with Client(server.mcp) as connected:
        return await client.offered(connected)


async def listed_by_the_server() -> list[str]:
    async with Client(server.mcp) as connected:
        return [tool.name for tool in probe.items(await connected.list_tools(), "tools")]


def test_the_translation_is_a_rename_not_a_conversion() -> None:
    schemas = asyncio.run(listed_by_the_client())
    outline = next(
        schema for schema in schemas if schema["function"]["name"] == "outline_python_file"
    )

    parameters = outline["function"]["parameters"]

    assert outline["type"] == "function"
    assert parameters["type"] == "object"
    assert parameters["required"] == list(parameters["properties"])
    assert "read_python_symbol" in outline["function"]["description"]
    assert parameters["properties"]["path"]["type"] == "string"


def test_the_client_offers_everything_the_server_has_except_the_expensive_one() -> None:
    served = set(asyncio.run(listed_by_the_server()))
    offered = [schema["function"]["name"] for schema in asyncio.run(listed_by_the_client())]

    assert set(client.CHEAP) | {"map_repo"} == served
    assert sorted(offered) == sorted(client.CHEAP)


def test_the_outline_is_attached_before_the_question(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    seen = replies(monkeypatch, [{"content": "src/app.py defines greet"}])

    reply = ask("where does greeting happen")

    first = seen[0]
    assert [message["role"] for message in first] == ["system", "user", "user"]
    assert "src/app.py: 2 symbols across 5 lines" in first[1]["content"]
    assert "constant VALUE" in first[1]["content"]
    assert first[2]["content"] == "where does greeting happen"
    assert reply == "src/app.py defines greet"


def test_one_tool_message_comes_back_per_call_id(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    seen = replies(
        monkeypatch,
        [
            {
                "content": None,
                "tool_calls": [
                    call_of(
                        "c1",
                        "read_python_symbol",
                        '{"path": "src/app.py", "name": "greet"}',
                    ),
                    call_of("c2", "outline_python_file", '{"path": "src/app.py"}'),
                ],
            },
            {"content": "greet is at src/app.py:4"},
        ],
    )

    reply = ask("what does greet do")

    sent = seen[-1]
    assert [message["role"] for message in sent][-3:] == ["assistant", "tool", "tool"]
    assert [requested["id"] for requested in sent[-3]["tool_calls"]] == ["c1", "c2"]
    assert [message["tool_call_id"] for message in sent if message["role"] == "tool"] == [
        "c1",
        "c2",
    ]
    greeting = next(message for message in sent if message.get("tool_call_id") == "c1")
    assert "def greet" in greeting["content"]
    assert reply == "greet is at src/app.py:4"


def test_a_tool_error_arrives_as_a_message_not_an_exception(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    seen = replies(
        monkeypatch,
        [
            {
                "content": None,
                "tool_calls": [
                    call_of(
                        "c1",
                        "read_python_symbol",
                        '{"path": "src/app.py", "name": "nope"}',
                    )
                ],
            },
            {"content": "there is no symbol by that name"},
        ],
    )

    ask("what does nope do")

    result = next(message for message in seen[-1] if message["role"] == "tool")

    assert "src/app.py has no symbol named 'nope'" in result["content"]
    assert "greet" in result["content"]


def test_a_tool_the_client_did_not_offer_never_reaches_the_server(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    seen = replies(
        monkeypatch,
        [
            {
                "content": None,
                "tool_calls": [
                    call_of(
                        "c1",
                        "map_repo",
                        '{"root": "/", "max_turns": 20, "commit": "", "request_state": ""}',
                    )
                ],
            },
            {"content": "I will use the cheap tools instead"},
        ],
    )

    ask("give me a full map of everything")

    result = next(message for message in seen[-1] if message["role"] == "tool")

    assert result["content"].startswith("error: there is no tool named 'map_repo'")
    assert "outline_python_file" in result["content"]


def test_malformed_arguments_do_not_end_the_run(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    seen = replies(
        monkeypatch,
        [
            {
                "content": None,
                "tool_calls": [call_of("c1", "outline_python_file", '{"path": ')],
            },
            {"content": "I will try that again"},
        ],
    )

    ask("outline the app")

    result = next(message for message in seen[-1] if message["role"] == "tool")

    assert result["content"].startswith("error:")
    assert "not valid JSON" in result["content"]


def test_the_client_stops_at_the_turn_limit_and_still_answers(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    choices: list[str] = []

    def fake_post(messages: list[Any], **keywords: Any) -> dict[str, Any]:
        choice = str(keywords.get("tool_choice", "auto"))
        choices.append(choice)
        if choice == "none":
            return one_turn({"content": "ran out of budget"})
        return one_turn(
            {
                "content": None,
                "tool_calls": [call_of("c1", "outline_python_file", '{"path": "src/app.py"}')],
            }
        )

    monkeypatch.setattr(client.agent, "post", fake_post)

    reply = ask("loop forever", max_turns=3)

    assert choices == ["auto", "auto", "auto", "none"]
    assert reply == "ran out of budget"
