import asyncio
import pathlib
from typing import Any

import httpx
import pytest
from mcp import Client

from cartographer import agent, checkpoints, graph, mapper, memory, probe, server, tools
from test_graph import READ_MAP, TURNS, command, install
from test_server import advertised_tools, answered, ask, call, resources, templates


@pytest.fixture
def served(
    desk: pathlib.Path, checkout: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> pathlib.Path:
    """A server for the checkout, with a scripted model and the real graph."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "not-a-real-key")
    monkeypatch.setattr(server, "SERVING", checkout.resolve())
    monkeypatch.setattr(tools, "SANDBOX", checkout.resolve())
    install(monkeypatch)
    return checkout.resolve()


def test_the_server_stops_at_the_question_and_writes_nothing(
    served: pathlib.Path, desk: pathlib.Path
) -> None:
    text = probe.text_of(call("map_repo", answered(served)))

    assert text.startswith("This map is waiting for a person.")
    assert mapper.render(READ_MAP).rstrip() in text
    assert f"cd {desk.resolve()} && cartographer --show {served}" in text
    assert "--approve" not in text
    assert not (desk / "maps").exists()


def test_a_waiting_map_is_shown_again_without_a_question_or_a_request(
    served: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = probe.text_of(call("map_repo", answered(served)))
    sent = install(monkeypatch, turns=[])

    again = probe.text_of(call("map_repo", ask(served)))

    assert again == first
    assert sent == []


def test_nothing_the_server_offers_can_answer_the_question(
    served: pathlib.Path, desk: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    request = answered(served)
    call("map_repo", request)
    install(monkeypatch, turns=[])

    for word in ("yes", "approve", "approved", "true", "--approve", "publish"):
        for field in ("commit", "request_state"):
            call("map_repo", request | {field: word})
    for tool in advertised_tools():
        properties = tool.input_schema["properties"]
        call(
            tool.name,
            {
                name: 1 if kind["type"] == "integer" else "approve"
                for name, kind in properties.items()
            },
        )

    assert graph.waiting_map(served) is not None
    assert not (desk / "maps").exists()
    assert [tool.name for tool in advertised_tools() if "approve" in str(tool.input_schema)] == []
    assert "approve" not in f"{resources()} {templates()}"


def test_a_person_answers_the_servers_map_in_a_terminal(
    served: pathlib.Path, desk: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    call("map_repo", answered(served))
    install(monkeypatch, turns=[])

    command(monkeypatch, "--approve", served)

    assert (desk / "maps" / "sample.md").read_text() == mapper.render(READ_MAP)
    assert graph.waiting_map(served) is None


def test_a_scan_the_provider_stopped_is_carried_on_by_the_next_call(
    served: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refused(*_: Any, **__: Any) -> None:
        raise httpx.HTTPError("429 Too Many Requests")

    request = answered(served)
    monkeypatch.setattr(mapper, "post", refused)
    assert "429" in probe.text_of(call("map_repo", request))
    sent = install(monkeypatch, turns=TURNS[-1:])

    text = probe.text_of(call("map_repo", request))

    assert text.startswith("This map is waiting for a person.")
    assert len(sent) == 1


def test_a_stopped_scan_of_another_commit_is_not_carried_on(
    served: pathlib.Path, monkeypatch: pytest.MonkeyPatch, add_commit: Any
) -> None:
    monkeypatch.setattr(
        agent, "post", lambda *_, **__: (_ for _ in ()).throw(httpx.HTTPError("429"))
    )
    call("map_repo", answered(served))
    add_commit("extra.py")
    sent = install(monkeypatch)

    result = call("map_repo", answered(served))

    assert probe.failed(result) is True
    assert "an unfinished scan" in probe.text_of(result)
    assert sent == []


def test_a_server_that_cannot_save_says_where_and_spends_nothing(
    served: pathlib.Path, monkeypatch: pytest.MonkeyPatch, desk: pathlib.Path
) -> None:
    (desk / "file").write_text("")
    request = answered(served)
    monkeypatch.setattr(checkpoints, "DATABASE", desk / "file" / ".cartographer" / "scans.sqlite")
    sent = install(monkeypatch)

    result = call("map_repo", request)

    assert probe.failed(result) is True
    assert checkpoints.STATE_VARIABLE in probe.text_of(result)
    assert sent == []


def test_two_calls_at_once_make_one_scan_and_both_get_its_map(
    served: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    request = answered(served)
    sent = install(monkeypatch)

    async def action() -> list[str]:
        async with Client(server.mcp) as client:
            both = [client.call_tool("map_repo", request) for _ in range(2)]
            return [probe.text_of(result) for result in await asyncio.gather(*both)]

    first, second = asyncio.run(action())

    assert first == second
    assert len(sent) == len(TURNS)


def test_a_scan_never_replaces_a_map_that_is_waiting(
    served: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    graph.scan(served, 4, "one")
    sent = install(monkeypatch)

    for carry_on in (False, True):
        with pytest.raises(graph.ScanError, match="already waiting"):
            graph.scan(served, 4, "one", carry_on=carry_on)

    assert sent == []


def test_a_map_from_the_server_leaves_notes_and_no_claims(
    served: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    call("map_repo", answered(served))

    told = memory.recall(served)

    assert "- src/app.py: lines 1-5" in told
    assert memory.CONCLUDED not in told


def test_memory_of_a_folder_the_server_may_not_read_stays_unread(
    served: pathlib.Path, monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    call("map_repo", answered(served))
    monkeypatch.setattr(server, "SERVING", tmp_path / "elsewhere")
    monkeypatch.setattr(memory, "recall", lambda _: pytest.fail("memory was read"))
    sent = install(monkeypatch)

    result = call("map_repo", ask(served))

    assert "is not under a root this server may read" in probe.text_of(result)
    assert sent == []
