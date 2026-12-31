import asyncio
import pathlib
from typing import Any

import pytest
from mcp import Client, MCPError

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


def resources() -> list[Any]:
    return probe.items(rpc("list_resources"), "resources")


def templates() -> list[Any]:
    listed = rpc("list_resource_templates")
    return probe.items(listed, "resource_templates", "resourceTemplates")


def prompts() -> list[Any]:
    return probe.items(rpc("list_prompts"), "prompts")


def read(uri: str) -> Any:
    return rpc("read_resource", uri)


def read_error(uri: str) -> MCPError:
    async def action() -> MCPError:
        async with Client(server.mcp) as client:
            with pytest.raises(MCPError) as caught:
                await client.read_resource(uri)
        return caught.value

    return asyncio.run(action())


def fetch_prompt(name: str, arguments: dict[str, Any]) -> Any:
    return rpc("get_prompt", name, arguments)


APP = 'VALUE = 1\n\n\ndef greet(name: str) -> str:\n    return f"hello {name}"\n'


@pytest.fixture
def repo(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> pathlib.Path:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text(APP)
    (tmp_path / "README.md").write_text("# hello\n")
    monkeypatch.setattr(tools, "SANDBOX", tmp_path.resolve())
    return tmp_path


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


def test_the_server_advertises_the_four_read_tools() -> None:
    assert sorted(tool.name for tool in advertised_tools()) == [
        "list_repo_files",
        "outline_python_file",
        "read_python_symbol",
        "read_repo_file",
    ]


def test_every_tool_carries_a_description_and_describes_its_parameters() -> None:
    for tool in advertised_tools():
        assert len(tool.description) > 120, tool.name
        assert tool.input_schema["type"] == "object"
        assert tool.input_schema["required"] == list(tool.input_schema["properties"])


def test_only_the_two_repository_wide_views_are_concrete_resources() -> None:
    listed = sorted(probe.attribute(resource, "uri") for resource in resources())

    assert listed == ["cartographer://index", "cartographer://outline"]


def test_a_single_file_is_a_template_not_a_listed_resource() -> None:
    advertised = [probe.attribute(t, "uri_template", "uriTemplate") for t in templates()]

    assert advertised == ["repo://{path}"]


def test_the_index_names_the_root_and_a_uri_for_every_source_file(repo: pathlib.Path) -> None:
    text = probe.text_of(read("cartographer://index"))

    assert f"root {repo.resolve()}" in text
    assert "source files 2" in text
    assert "repo://src%2Fapp.py" in text
    assert "repo://README.md" in text


def test_every_file_uri_in_the_index_can_be_read(repo: pathlib.Path) -> None:
    index = probe.text_of(read("cartographer://index")).splitlines()
    uris = [line for line in index if line.startswith("repo://")]

    assert [probe.text_of(read(uri)) for uri in uris] == ["# hello", APP.strip()]


@pytest.mark.parametrize("uri", ["repo://gone.py", "repo://..%2Fsecret", "repo://%2Fetc%2Fpasswd"])
def test_a_file_the_server_will_not_serve_is_an_error_not_text(
    repo: pathlib.Path, uri: str
) -> None:
    assert read_error(uri).error.code == -32602


def test_one_broken_file_does_not_fail_the_repository_outline(repo: pathlib.Path) -> None:
    (repo / "src" / "broken.py").write_text("def oops(:\n")
    (repo / "src" / "__init__.py").write_text("")

    text = probe.text_of(read("cartographer://outline"))

    assert "error: src/broken.py does not parse as Python" in text
    assert "function greet" in text
    assert "__init__" not in text


def test_the_repository_wide_views_say_when_they_were_cut(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
) -> None:
    (repo / "src" / "zebra.py").write_text(APP)
    monkeypatch.setattr(server, "MAX_INDEXED", 1)
    monkeypatch.setattr(server, "MAX_OUTLINED", 1)

    assert "and 2 more source files" in probe.text_of(read("cartographer://index"))
    outlined = probe.text_of(read("cartographer://outline"))
    assert "over the 1 file cap" in outlined
    assert "zebra.py" not in outlined


def test_the_repository_outline_carries_symbols_and_no_source(repo: pathlib.Path) -> None:
    text = probe.text_of(read("cartographer://outline"))

    assert "src/app.py: 2 symbols across 5 lines" in text
    assert "constant VALUE" in text
    assert "function greet" in text
    assert "hello {name}" not in text
    assert "README" not in text


def test_a_tool_error_arrives_as_a_message_the_model_can_act_on(repo: pathlib.Path) -> None:
    unknown = call("read_python_symbol", {"path": "src/app.py", "name": "nope"})
    not_python = call("outline_python_file", {"path": "README.md"})

    assert probe.failed(unknown) is True
    assert "src/app.py has no symbol named 'nope'" in probe.text_of(unknown)
    assert "greet" in probe.text_of(unknown)
    assert "read it with read_repo_file" in probe.text_of(not_python)


def test_a_path_outside_the_root_never_returns_a_file(repo: pathlib.Path) -> None:
    result = call("read_repo_file", {"path": "/etc/passwd", "start": 1, "end": 5})
    text = probe.text_of(result)

    assert probe.failed(result) is True
    assert "outside the sandbox" in text
    assert "root:" not in text


def test_the_prompt_dictates_the_workflow_and_names_the_tools() -> None:
    text = probe.prompt_text(fetch_prompt("explain_symbol", {"path": "a.py", "name": "run"}))

    assert "Explain run in a.py" in text
    assert "outline_python_file" in text
    assert "read_python_symbol" in text
    assert "say so rather than guessing" in text


def test_the_prompt_is_advertised_with_both_of_its_arguments() -> None:
    prompt = next(found for found in prompts() if found.name == "explain_symbol")

    assert sorted(probe.attribute(argument, "name") for argument in prompt.arguments) == [
        "name",
        "path",
    ]
