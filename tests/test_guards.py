import json
import pathlib
from collections.abc import Callable
from dataclasses import asdict
from typing import Any

import pytest

from cartographer import agent, client, graph, guards, mapper, probe, server
from cartographer.records import InvalidReport
from test_client import call_of
from test_graph import READ_MAP, TURNS, command
from test_server import answered, call

RECORDED = json.loads(
    (pathlib.Path(__file__).parent / "recorded" / "day-24-one-reply.json").read_text()
)["calls"]
WHOLE_MAP = json.dumps(asdict(READ_MAP))
INSIDE_A_STRING = WHOLE_MAP.index(READ_MAP.first_change) + 9
HALF_MAP = WHOLE_MAP[:INSIDE_A_STRING]
LONGER_HALF = WHOLE_MAP[: WHOLE_MAP.index(READ_MAP.findings[0].evidence) + 3]

Script = Callable[..., list[Any]]


@pytest.fixture
def replies(monkeypatch: pytest.MonkeyPatch) -> Script:
    """Script the model with the reason that it stopped for."""

    def script(*bodies: tuple[dict[str, Any], str | None]) -> list[Any]:
        remaining, sent = list(bodies), []

        def post(messages: list[Any], **keywords: Any) -> dict[str, Any]:
            sent.append(json.loads(json.dumps(messages)))
            message, reason = remaining.pop(0)
            return {"choices": [{"message": message, "finish_reason": reason}]}

        monkeypatch.setattr(agent, "post", post)
        monkeypatch.setattr(mapper, "post", post)
        return sent

    return script


def asks(*calls: tuple[str, str]) -> dict[str, Any]:
    made = [call_of(f"c{number}", *one) for number, one in enumerate(calls)]
    return {"content": None, "tool_calls": made}


def results(messages: list[Any]) -> list[str]:
    return [message["content"] for message in messages if message["role"] == "tool"]


def test_a_cut_map_stops_after_one_request_and_is_not_called_bad_json(replies: Script) -> None:
    sent = replies(({"content": HALF_MAP}, "length"), ({"content": WHOLE_MAP}, "stop"))

    with pytest.raises(guards.CutOffError, match="Raise CARTOGRAPHER_MAX_TOKENS") as caught:
        mapper.synthesise("sample", "notes")

    assert len(sent) == 1
    assert "JSON" not in str(caught.value)


def test_a_cut_map_that_happens_to_be_valid_is_refused_too(replies: Script) -> None:
    replies(({"content": WHOLE_MAP}, "length"))

    with pytest.raises(guards.CutOffError):
        mapper.synthesise("sample", "notes")


@pytest.mark.parametrize("reason", ["stop", "tool_calls", None])
def test_any_other_reason_to_stop_changes_nothing(reason: str | None, replies: Script) -> None:
    replies(({"content": WHOLE_MAP}, reason))

    assert mapper.synthesise("sample", "notes") == READ_MAP


def test_the_same_broken_json_twice_stops_although_the_position_moved(replies: Script) -> None:
    """The two errors of Day 17 were at character 28514 and 28506."""
    sent = replies(
        ({"content": HALF_MAP}, None), ({"content": LONGER_HALF}, None), ({"content": ""}, None)
    )

    with pytest.raises(guards.SameFailureError, match="in the same way again: not JSON"):
        mapper.synthesise("sample", "notes")

    assert len(sent) == 2


def test_a_repair_that_fails_in_another_way_may_go_on(replies: Script) -> None:
    missing = json.dumps({"repository": "sample"})
    sent = replies(
        ({"content": HALF_MAP}, None), ({"content": missing}, None), ({"content": WHOLE_MAP}, None)
    )

    assert mapper.synthesise("sample", "notes") == READ_MAP
    assert len(sent) == 3


def test_numbers_matter_when_the_error_is_not_about_json() -> None:
    repairs = guards.Repairs()
    repairs.failed(InvalidReport("key_symbols[3].line must be an integer"))
    repairs.failed(InvalidReport("key_symbols[4].line must be an integer"))

    with pytest.raises(guards.SameFailureError):
        repairs.failed(InvalidReport("key_symbols[4].line must be an integer"))


def test_the_reply_of_day_24_runs_until_eight_refusals_and_then_no_more(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    remaining = iter(RECORDED)
    ran: list[str] = []

    def replay(name: str, arguments: str) -> str:
        recorded = next(remaining)
        assert (name, arguments) == (recorded[0], recorded[1])
        ran.append(recorded[2])
        return str(recorded[2])

    monkeypatch.setattr(agent.tracing, "tool_call", replay)
    calls = [call_of(f"c{number}", name, given) for number, (name, given, _) in enumerate(RECORDED)]

    answers = agent.run_calls(16, calls)

    refused = [result for result in ran if result != "read"]
    assert (len(RECORDED), len(refused)) == (151, 8)
    assert ran[-8:] == refused
    assert [answer["tool_call_id"] for answer in answers] == [made["id"] for made in calls]
    assert answers[len(ran)]["content"].startswith("error: not run. The 8 calls before this one")
    assert "is past the end" in answers[len(ran)]["content"]
    assert f"turn 16: {151 - len(ran)} calls not run" in capsys.readouterr().err


def test_seven_refusals_in_a_row_do_not_stop_the_next_call(repo: pathlib.Path) -> None:
    bad, good = ("read_file", '{"path": "gone.py"}'), ("read_file", '{"path": "README.md"}')

    answers = [
        m["content"]
        for m in agent.run_calls(1, asks(*[bad] * 7, good, *[bad] * 7, good)["tool_calls"])
    ]

    assert sum("# hello" in answer for answer in answers) == 2
    assert not any("not run" in answer for answer in answers)


def test_the_next_reply_starts_with_a_clean_count(repo: pathlib.Path, replies: Script) -> None:
    bad = ("read_file", '{"path": "gone.py"}')
    sent = replies(
        (asks(*[bad] * 12), "tool_calls"),
        (asks(("read_file", '{"path": "README.md"}')), "tool_calls"),
        ({"content": "done"}, "stop"),
    )

    agent.explore("look around")

    assert sum("not run" in result for result in results(sent[1])) == 4
    assert "# hello" in results(sent[2])[-1]


def test_the_model_is_told_that_its_reply_was_cut_and_its_calls_still_run(
    repo: pathlib.Path, replies: Script, capsys: pytest.CaptureFixture[str]
) -> None:
    sent = replies(
        (asks(("read_file", '{"path": "README.md"}'), ("read_file", '{"path": "src/')), "length"),
        ({"content": "done"}, "stop"),
    )

    agent.explore("look around")

    assert "# hello" in results(sent[1])[0]
    assert "not valid JSON" in results(sent[1])[1]
    assert sent[1][-1] == {"role": "user", "content": guards.CUT_REPLY}
    assert "[guard] turn 1 was cut off" in capsys.readouterr().err


@pytest.mark.parametrize("turns", [0, 3])
def test_a_cut_conclusion_reaches_the_map_writer_marked_as_cut(turns: int, replies: Script) -> None:
    replies(({"content": "it starts in"}, "length"))

    messages = agent.explore("look around", max_turns=turns)

    assert messages[-1]["content"] == f"it starts in\n\n{guards.CUT_ANSWER}"
    assert guards.CUT_ANSWER in mapper.evidence(messages)


def test_a_whole_conclusion_is_not_marked(replies: Script) -> None:
    replies(({"content": "it starts in app.py"}, "stop"))

    assert agent.explore("look around")[-1]["content"] == "it starts in app.py"


def test_a_cut_map_ends_the_command_with_the_reason_and_the_scan_can_go_on(
    desk: pathlib.Path, repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch, replies: Script
) -> None:
    explored = [(turn, "stop") for turn in TURNS[:-1]]
    replies(*explored, ({"content": HALF_MAP}, "length"))
    with pytest.raises(SystemExit, match="cut off at the reply limit"):
        command(monkeypatch, repo)
    assert graph.waiting_map(repo) is None

    sent = replies(({"content": WHOLE_MAP}, "stop"))
    command(monkeypatch, "--resume", repo)

    assert len(sent) == 1
    assert graph.waiting_map(repo) is not None


def test_a_cut_map_is_a_readable_refusal_through_the_server(
    desk: pathlib.Path, checkout: pathlib.Path, monkeypatch: pytest.MonkeyPatch, replies: Script
) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "not-a-real-key")
    monkeypatch.setattr(server, "SERVING", checkout.resolve())
    replies(*[(turn, "stop") for turn in TURNS[:-1]], ({"content": HALF_MAP}, "length"))

    result = call("map_repo", answered(checkout))

    assert probe.failed(result) is True
    assert "cut off at the reply limit" in probe.text_of(result)


def test_an_answer_of_the_client_says_when_it_was_cut(
    repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch, replies: Script
) -> None:
    replies(({"content": "it is in"}, "length"))

    assert guards.CUT_ANSWER in client.asyncio.run(client.answer("where is it"))
