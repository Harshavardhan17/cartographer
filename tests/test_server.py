import asyncio
import pathlib
from typing import Any

import pytest
from mcp import Client

from cartographer import probe, server, tools


def rpc(method: str, *arguments: Any) -> Any:
    async def action() -> Any:
        async with Client(server.mcp) as client:
            return await getattr(client, method)(*arguments)

    return asyncio.run(action())


def advertised_tools() -> list[Any]:
    return probe.items(rpc("list_tools"), "tools")


def named(name: str) -> Any:
    return next(tool for tool in advertised_tools() if tool.name == name)


def call(name: str, arguments: dict[str, Any]) -> Any:
    return rpc("call_tool", name, arguments)


@pytest.fixture
def repo(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> pathlib.Path:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("VALUE = 1\n")
    (tmp_path / "README.md").write_text("# hello\n")
    monkeypatch.setattr(tools, "SANDBOX", tmp_path.resolve())
    return tmp_path


def test_the_server_advertises_exactly_the_tools_it_registered() -> None:
    assert sorted(tool.name for tool in advertised_tools()) == ["list_repo_files"]


def test_the_docstring_is_what_reaches_the_client_as_the_description() -> None:
    description = named("list_repo_files").description

    assert "glob" in description
    assert "at most 200 paths" in description
    assert len(description) > 120


def test_the_input_schema_is_generated_from_the_python_signature() -> None:
    schema = named("list_repo_files").input_schema

    assert schema["type"] == "object"
    assert list(schema["properties"]) == ["pattern"]
    assert schema["required"] == ["pattern"]


def test_calling_the_tool_returns_what_the_local_function_returns(repo: pathlib.Path) -> None:
    result = call("list_repo_files", {"pattern": "*.py"})

    assert probe.failed(result) is False
    assert probe.text_of(result) == tools.list_files("*.py")
    assert probe.text_of(result) == "src/app.py"


def test_a_pattern_that_matches_nothing_is_an_answer_not_a_failure(repo: pathlib.Path) -> None:
    result = call("list_repo_files", {"pattern": "*.rs"})

    assert probe.failed(result) is False
    assert probe.text_of(result) == "no files match '*.rs'"


def test_a_refused_pattern_reaches_the_client_as_a_readable_error(repo: pathlib.Path) -> None:
    result = call("list_repo_files", {"pattern": "../*"})

    assert probe.failed(result) is True
    assert "relative to the repository root" in probe.text_of(result)
