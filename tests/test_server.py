import asyncio
import pathlib
import threading
import time
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from conftest import APP
from mcp import Client, MCPError

from cartographer import agent, probe, revisions, server, tools, trust
from cartographer.records import Finding, RepoMap, Symbol

SAMPLE_MAP = RepoMap(
    repository="click",
    entry_points=["src/click/core.py"],
    key_symbols=[
        Symbol(
            name="Command",
            kind="class",
            file="src/click/core.py",
            line=959,
            role="the unit every command decorator produces",
        )
    ],
    data_flow=["argv reaches Command.main", "a Context is built"],
    first_change="add a ParamType subclass in src/click/types.py",
    findings=[
        Finding(
            claim="core.py holds the command model",
            evidence="src/click/core.py:959",
            confidence="high",
        )
    ],
)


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


def ask(root: pathlib.Path, max_turns: int = 6) -> dict[str, Any]:
    return {"root": str(root), "max_turns": max_turns, "commit": "", "request_state": ""}


def answered(root: pathlib.Path, max_turns: int = 6, commit: str = "HEAD") -> dict[str, Any]:
    question = probe.text_of(call("map_repo", ask(root, max_turns)))
    return ask(root, max_turns) | {"commit": commit, "request_state": question.splitlines()[-1]}


@pytest.fixture
def repo(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> pathlib.Path:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text(APP)
    (tmp_path / "README.md").write_text("# hello\n")
    monkeypatch.setattr(tools, "SANDBOX", tmp_path.resolve())
    return tmp_path


@pytest.fixture
def stub_mapper(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> list[tuple[pathlib.Path, int]]:
    calls: list[tuple[pathlib.Path, int]] = []

    def fake_map_repo(root: pathlib.Path, max_turns: int = 14) -> RepoMap:
        calls.append((root, max_turns))
        tools.set_sandbox(root)
        return SAMPLE_MAP

    monkeypatch.setattr(tools, "SANDBOX", tmp_path.resolve())
    monkeypatch.setenv("OPENROUTER_API_KEY", "not-a-real-key")
    monkeypatch.setenv(trust.ROOTS_VARIABLE, str(tmp_path.resolve()))
    monkeypatch.setattr(server.mapper, "map_repo", fake_map_repo)
    return calls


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


def test_the_server_advertises_four_cheap_tools_and_one_expensive_one() -> None:
    assert sorted(tool.name for tool in advertised_tools()) == [
        "list_repo_files",
        "map_repo",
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


def test_map_repo_warns_about_what_it_costs_and_names_what_it_needs_back() -> None:
    expensive = named("map_repo")

    assert "a minute or more" in expensive.description
    assert "read_python_symbol" in expensive.description
    assert "empty strings on the first call" in expensive.description
    assert sorted(expensive.input_schema["required"]) == [
        "commit",
        "max_turns",
        "request_state",
        "root",
    ]


def test_the_first_call_asks_which_revision_and_spends_nothing(
    stub_mapper: list[tuple[pathlib.Path, int]], checkout: pathlib.Path
) -> None:
    result = call("map_repo", ask(checkout))
    text = probe.text_of(result)

    assert probe.failed(result) is False
    assert text.startswith("input required: which revision of sample should be mapped")
    assert f"HEAD {revisions.commit_for(checkout, 'HEAD')[:12]}" in text
    assert stub_mapper == []


def test_the_answer_plus_the_state_completes_the_map(
    stub_mapper: list[tuple[pathlib.Path, int]], checkout: pathlib.Path
) -> None:
    text = probe.text_of(call("map_repo", answered(checkout)))

    assert text.startswith("# click")
    assert "`src/click/core.py:959` **Command** (class)" in text
    assert "1. argv reaches Command.main" in text
    head = revisions.commit_for(checkout, "HEAD")
    assert text.endswith(f"Mapped from {checkout.resolve()} at {head}")
    assert stub_mapper == [(checkout.resolve(), 6)]


def test_a_map_of_uncommitted_changes_says_so(
    stub_mapper: list[tuple[pathlib.Path, int]], checkout: pathlib.Path
) -> None:
    (checkout / "src" / "app.py").write_text("VALUE = 2\n")

    text = probe.text_of(call("map_repo", answered(checkout)))

    assert text.endswith("plus uncommitted changes")


def test_map_repo_puts_back_the_root_the_other_tools_serve(
    monkeypatch: pytest.MonkeyPatch,
    stub_mapper: list[tuple[pathlib.Path, int]],
    checkout: pathlib.Path,
) -> None:
    served = checkout.parent / "served"
    served.mkdir()
    monkeypatch.setattr(tools, "SANDBOX", served.resolve())

    call("map_repo", answered(checkout))

    assert stub_mapper == [(checkout.resolve(), 6)]
    assert tools.SANDBOX == served.resolve()


def test_a_provider_failure_is_readable_and_leaves_the_served_root_alone(
    monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path, checkout: pathlib.Path
) -> None:
    def refused(*_: Any, **__: Any) -> dict[str, Any]:
        raise httpx.HTTPError("429 Too Many Requests")

    monkeypatch.setenv("OPENROUTER_API_KEY", "not-a-real-key")
    monkeypatch.setattr(server, "SERVING", checkout.resolve())
    monkeypatch.setattr(agent, "post", refused)

    result = call("map_repo", answered(checkout))

    assert probe.failed(result) is True
    assert "429 Too Many Requests" in probe.text_of(result)
    assert tools.SANDBOX == repo.resolve()


def test_a_cheap_tool_is_answered_while_a_map_is_running(
    monkeypatch: pytest.MonkeyPatch,
    stub_mapper: list[tuple[pathlib.Path, int]],
    checkout: pathlib.Path,
) -> None:
    finish = threading.Event()

    def held(root: pathlib.Path, max_turns: int = 14) -> RepoMap:
        assert finish.wait(timeout=5)
        return SAMPLE_MAP

    arguments = answered(checkout)

    async def action() -> tuple[bool, str]:
        async with Client(server.mcp) as client:
            mapping = asyncio.create_task(client.call_tool("map_repo", arguments))
            await asyncio.sleep(0.05)
            await client.call_tool("list_repo_files", {"pattern": "*.py"})
            still_mapping = not mapping.done()
            finish.set()
            return still_mapping, probe.text_of(await mapping)

    monkeypatch.setattr(server.mapper, "map_repo", held)

    still_mapping, text = asyncio.run(action())

    assert still_mapping
    assert text.startswith("# click")


def test_two_maps_never_run_at_the_same_time(
    monkeypatch: pytest.MonkeyPatch,
    stub_mapper: list[tuple[pathlib.Path, int]],
    checkout: pathlib.Path,
) -> None:
    running: list[pathlib.Path] = []
    overlaps: list[int] = []

    def slow(root: pathlib.Path, max_turns: int = 14) -> RepoMap:
        running.append(root)
        time.sleep(0.05)
        overlaps.append(len(running))
        running.remove(root)
        return SAMPLE_MAP

    arguments = answered(checkout)

    async def action() -> None:
        async with Client(server.mcp) as client:
            await asyncio.gather(*(client.call_tool("map_repo", arguments) for _ in range(2)))

    monkeypatch.setattr(server.mapper, "map_repo", slow)

    asyncio.run(action())

    assert overlaps == [1, 1]


def test_a_clamped_budget_still_matches_the_state_it_was_issued_with(
    stub_mapper: list[tuple[pathlib.Path, int]], checkout: pathlib.Path
) -> None:
    call("map_repo", answered(checkout, max_turns=500) | {"max_turns": 20})

    assert stub_mapper == [(checkout.resolve(), server.MAX_TURNS)]


def test_map_repo_refuses_a_root_that_is_not_a_directory(
    stub_mapper: list[tuple[pathlib.Path, int]], tmp_path: pathlib.Path
) -> None:
    result = call("map_repo", ask(tmp_path / "absent"))

    assert probe.failed(result) is True
    assert "not a directory" in probe.text_of(result)
    assert stub_mapper == []


def test_map_repo_names_the_variable_when_the_server_has_no_key(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    result = call("map_repo", ask(tmp_path))

    assert probe.failed(result) is True
    assert "OPENROUTER_API_KEY" in probe.text_of(result)


def test_a_state_string_issued_for_a_different_budget_is_refused(
    stub_mapper: list[tuple[pathlib.Path, int]], checkout: pathlib.Path
) -> None:
    result = call("map_repo", answered(checkout, max_turns=6) | {"max_turns": 9})

    assert probe.failed(result) is True
    assert "different request" in probe.text_of(result)
    assert stub_mapper == []


def test_an_answer_with_no_state_is_refused(
    stub_mapper: list[tuple[pathlib.Path, int]], checkout: pathlib.Path
) -> None:
    result = call("map_repo", ask(checkout) | {"commit": "HEAD"})

    assert probe.failed(result) is True
    assert "without echoing request_state" in probe.text_of(result)
    assert stub_mapper == []


def test_head_moving_invalidates_the_revisions_that_were_offered(
    stub_mapper: list[tuple[pathlib.Path, int]],
    checkout: pathlib.Path,
    add_commit: Callable[[str], None],
) -> None:
    retry = answered(checkout)
    add_commit("extra.py")

    result = call("map_repo", retry)

    assert probe.failed(result) is True
    assert "not what those revisions were listed from" in probe.text_of(result)
    assert stub_mapper == []


def test_a_directory_without_git_is_refused_before_the_question(
    stub_mapper: list[tuple[pathlib.Path, int]], tmp_path: pathlib.Path
) -> None:
    result = call("map_repo", ask(tmp_path))

    assert probe.failed(result) is True
    assert "is not a git checkout" in probe.text_of(result)
    assert stub_mapper == []


def test_a_revision_that_is_not_checked_out_is_refused(
    stub_mapper: list[tuple[pathlib.Path, int]],
    checkout: pathlib.Path,
    add_commit: Callable[[str], None],
) -> None:
    add_commit("extra.py")

    result = call("map_repo", answered(checkout, commit="HEAD~1"))

    assert probe.failed(result) is True
    assert "check that revision out first" in probe.text_of(result)
    assert stub_mapper == []


def test_the_onboarding_prompt_routes_to_the_cheap_path_first() -> None:
    text = probe.prompt_text(
        fetch_prompt("onboarding_questions", {"question": "how does argument parsing work"})
    )

    assert "how does argument parsing work" in text
    assert "cartographer://outline" in text
    assert "read_python_symbol" in text
    assert "Do not call map_repo" in text


@pytest.fixture
def only_the_checkout(
    monkeypatch: pytest.MonkeyPatch,
    stub_mapper: list[tuple[pathlib.Path, int]],
    checkout: pathlib.Path,
) -> list[tuple[pathlib.Path, int]]:
    monkeypatch.delenv(trust.ROOTS_VARIABLE)
    monkeypatch.setattr(server, "SERVING", checkout.resolve())
    return stub_mapper


def test_map_repo_refuses_a_root_the_launcher_did_not_allow(
    only_the_checkout: list[tuple[pathlib.Path, int]], checkout: pathlib.Path
) -> None:
    result = call("map_repo", ask(checkout.parent))

    assert probe.failed(result) is True
    assert "not under a root this server may read" in probe.text_of(result)
    assert only_the_checkout == []


def test_a_refused_root_does_not_reveal_whether_it_exists(
    only_the_checkout: list[tuple[pathlib.Path, int]], checkout: pathlib.Path
) -> None:
    absent = probe.text_of(call("map_repo", ask(checkout.parent / "absent")))
    present = probe.text_of(call("map_repo", ask(checkout.parent)))

    assert "not a directory" not in absent
    assert absent.split(" is not under")[1] == present.split(" is not under")[1]


def test_the_allowed_root_does_not_move_while_another_repository_is_being_mapped(
    monkeypatch: pytest.MonkeyPatch,
    only_the_checkout: list[tuple[pathlib.Path, int]],
    checkout: pathlib.Path,
    tmp_path: pathlib.Path,
) -> None:
    monkeypatch.setattr(tools, "SANDBOX", (tmp_path / "being-mapped").resolve())

    result = call("map_repo", ask(checkout))

    assert probe.text_of(result).startswith("input required:")


def test_the_index_lists_only_files_the_reader_will_open(repo: pathlib.Path) -> None:
    (repo / ".github").mkdir()
    (repo / ".github" / "build.yml").write_text("on: push\n")
    (repo / "outside.md").symlink_to("/etc/hosts")
    (repo / "data.yaml").write_text("0" * (trust.MAX_BYTES + 1))

    text = probe.text_of(read("cartographer://index"))

    assert "source files 2" in text
    assert "build.yml" not in text
    assert "outside.md" not in text
    assert "data.yaml" not in text
