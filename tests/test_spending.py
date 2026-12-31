import json
import math
import pathlib
import subprocess
import sys
from typing import Any

import httpx
import pytest

from cartographer import agent, probe, server, spending
from cartographer.budget import Meter
from test_graph import TURNS, command
from test_server import answered, call

PAID = "vendor/large"
LISTED = [
    {"id": PAID, "pricing": {"prompt": "0.000001", "completion": "0.00001"}},
    {"id": "vendor/per-request", "pricing": {"prompt": "0", "completion": "0", "request": "0.5"}},
    {"id": "vendor/zero", "pricing": {"prompt": "0", "completion": "0"}},
    {"id": "router/auto", "pricing": {"prompt": "-1", "completion": "-1"}},
    {"id": "vendor/half-listed", "pricing": {"prompt": "0"}},
    {"id": "vendor/odd", "pricing": {"prompt": "nan", "completion": "0"}},
    {"id": "vendor/small:free", "pricing": {"prompt": "0", "completion": "0"}},
    {"id": "vendor/no-longer:free", "pricing": {"prompt": "0.000001", "completion": "0"}},
]
PRICES = {entry["id"]: entry for entry in LISTED}


class Sent(list[Any]):
    """Every request that got as far as the network. The answer is scripted."""

    cost: Any = 0


@pytest.fixture
def sent(desk: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> Sent:
    requests = Sent()

    class Reply:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            usage = {"prompt_tokens": 1, "completion_tokens": 1, "cost": requests.cost}
            return {"choices": [{"message": {"content": "hi"}}], "usage": usage}

    def send(*_: Any, **keywords: Any) -> Reply:
        requests.append(keywords["json"])
        return Reply()

    monkeypatch.setattr(agent.httpx, "post", send)
    monkeypatch.setenv("OPENROUTER_API_KEY", "not-a-real-key")
    monkeypatch.setattr(spending, "WALLET", spending.Wallet())
    monkeypatch.delenv(spending.LIMIT_VARIABLE, raising=False)
    return requests


@pytest.fixture
def listed(desk: pathlib.Path) -> None:
    spending.PRICES.parent.mkdir()
    spending.PRICES.write_text(json.dumps({"saved": "2026-12-31", "models": LISTED}))


ASK = [{"role": "user", "content": "x" * 1000}]


@pytest.mark.parametrize("model", ["", " ", PAID, "vendor/zero", "vendor/unknown", "router/auto"])
@pytest.mark.parametrize("limit", [None, "", "0", "-5", "nan", "inf", "a lot"])
def test_without_a_real_limit_nothing_but_a_free_model_is_sent(
    model: str, limit: str | None, sent: Sent, listed: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    if limit is not None:
        monkeypatch.setenv(spending.LIMIT_VARIABLE, limit)

    with pytest.raises(spending.SpendingError, match="no cost limit is set"):
        agent.post(ASK, model=model)

    assert sent == []


@pytest.mark.parametrize(
    "model",
    ["", "vendor/unknown", "router/auto", "vendor/half-listed", "vendor/odd"],
)
def test_with_a_limit_a_model_without_a_known_price_is_still_refused(
    model: str, sent: Sent, listed: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(spending.LIMIT_VARIABLE, "100")

    with pytest.raises(spending.SpendingError, match="price of .* is not known"):
        agent.post(ASK, model=model)

    assert sent == []


def test_without_a_saved_list_every_paid_price_is_unknown(
    sent: Sent, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(spending.LIMIT_VARIABLE, "100")

    with pytest.raises(spending.SpendingError, match="save the price list"):
        agent.post(ASK, model=PAID)

    assert sent == []


@pytest.mark.parametrize(
    ("model", "free"),
    [
        ("vendor/small:free", True),
        ("vendor/not-listed:free", True),
        ("vendor/no-longer:free", False),
        ("vendor/zero", False),
        ("router/auto", False),
        ("vendor/free", False),
        ("", False),
    ],
)
def test_free_needs_the_name_and_no_other_price(model: str, free: bool) -> None:
    assert spending.is_free(model, PRICES) is free


@pytest.mark.parametrize("setting", [None, "", "  "])
def test_a_missing_or_empty_setting_gives_the_free_model_and_sends_its_name(
    setting: str | None, desk: pathlib.Path
) -> None:
    script = "from cartographer import agent; print(agent.MODEL, agent.EXPLORE_MODEL)"
    environment = {"PYTHONPATH": ":".join(sys.path), "PATH": ""}
    if setting is not None:
        environment |= {"CARTOGRAPHER_MODEL": setting, "CARTOGRAPHER_EXPLORE_MODEL": setting}

    done = subprocess.run(
        [sys.executable, "-c", script], env=environment, capture_output=True, text=True, check=True
    )

    assert done.stdout.split() == [spending.OUR_MODEL, spending.OUR_MODEL]
    assert spending.is_free(spending.OUR_MODEL, {})


def test_a_named_paid_model_with_a_limit_and_a_price_is_sent(
    sent: Sent, listed: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(spending.LIMIT_VARIABLE, "1")
    sent.cost = 0.01

    agent.post(ASK, model=PAID, max_tokens=100)

    assert [request["model"] for request in sent] == [PAID]
    assert math.isclose(spending.WALLET.spent, 0.01)


def test_the_limit_is_checked_before_the_request_that_could_pass_it(
    sent: Sent, listed: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One request may cost up to a little over 0.02: 2000 tokens out, and more than 1000 bytes in."""
    monkeypatch.setenv(spending.LIMIT_VARIABLE, "0.05")
    sent.cost = 0.02

    agent.post(ASK, model=PAID, max_tokens=2000)
    with pytest.raises(spending.SpendingError, match="was not sent"):
        agent.post(ASK, model=PAID, max_tokens=4000)

    assert len(sent) == 1


@pytest.mark.parametrize("cost", [None, "free", -1])
def test_an_answer_without_a_cost_is_counted_as_the_most_it_could_be(
    cost: Any, sent: Sent, listed: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(spending.LIMIT_VARIABLE, "1")
    monkeypatch.setattr(agent, "METER", _Ignored())
    sent.cost = cost

    agent.post(ASK, model=PAID, max_tokens=2000)

    assert spending.WALLET.spent > 0.02


class _Ignored(Meter):
    def record(self, usage: dict[str, Any], model: str = "unknown") -> None:
        return None


def test_a_request_that_failed_stays_counted(
    sent: Sent, listed: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    def lost(*_: Any, **__: Any) -> None:
        raise ConnectionError("no answer")

    monkeypatch.setenv(spending.LIMIT_VARIABLE, "1")
    monkeypatch.setattr(agent.httpx, "post", lost)

    with pytest.raises(ConnectionError):
        agent.post(ASK, model=PAID, max_tokens=2000)

    assert spending.WALLET.spent > 0.02


def test_a_free_model_that_costs_something_stops_the_run(sent: Sent) -> None:
    sent.cost = 0.001

    with pytest.raises(spending.SpendingError, match="should be free"):
        agent.post(ASK)


def test_a_fee_for_each_request_counts(
    sent: Sent, listed: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(spending.LIMIT_VARIABLE, "0.4")

    with pytest.raises(spending.SpendingError, match="up to \\$0.5000"):
        agent.post(ASK, model="vendor/per-request")


def test_exploring_and_writing_the_map_can_use_different_models(
    sent: Sent, repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    replies = list(TURNS)
    used: list[str] = []

    class Reply:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return {"choices": [{"message": replies.pop(0)}], "usage": {"cost": 0}}

    def send(*_: Any, **keywords: Any) -> Reply:
        used.append(keywords["json"]["model"])
        return Reply()

    monkeypatch.setattr(agent.httpx, "post", send)
    monkeypatch.setattr(agent, "EXPLORE_MODEL", "vendor/small:free")

    command(monkeypatch, repo)

    assert used == ["vendor/small:free"] * 3 + [agent.MODEL]


def test_a_paid_model_ends_the_command_with_a_reason_and_no_request(
    sent: Sent, repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(agent, "EXPLORE_MODEL", PAID)

    with pytest.raises(SystemExit, match="is not a free model"):
        command(monkeypatch, repo)

    assert sent == []


def test_a_paid_model_is_a_readable_refusal_through_the_server(
    sent: Sent, checkout: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(server, "SERVING", checkout.resolve())
    monkeypatch.setattr(agent, "EXPLORE_MODEL", PAID)

    result = call("map_repo", answered(checkout))

    assert probe.failed(result) is True
    assert "is not a free model" in probe.text_of(result)
    assert sent == []


def test_the_price_list_is_fetched_without_the_key(
    desk: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[Any] = []

    class Listing:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return {"data": LISTED}

    def get(*positional: Any, **keywords: Any) -> Listing:
        asked.append((positional, keywords))
        return Listing()

    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-test-not-real")
    monkeypatch.setattr(spending.httpx, "get", get)

    spending.save_prices()

    assert asked == [((spending.MODELS_URL,), {"timeout": 60.0})]
    assert spending.price_list().keys() == PRICES.keys()


def test_a_price_is_arithmetic_on_tokens() -> None:
    price = spending.known_price(PRICES[PAID])

    assert price is not None
    assert math.isclose(price.of(1_000_000, 100_000), 2.0)


def test_the_last_request_of_an_exploration_uses_the_exploring_model_too(
    sent: Sent, repo: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(agent, "EXPLORE_MODEL", "vendor/small:free")

    agent.explore("look around", max_turns=0)

    assert [(request["model"], request["tool_choice"]) for request in sent] == [
        ("vendor/small:free", "none")
    ]


def test_a_refused_request_keeps_the_reason_the_provider_gave(
    sent: Sent, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(url: str, **_: Any) -> httpx.Response:
        said = '{"error": {"message": "Reasoning is\n mandatory"}}' + "x" * 5000
        return httpx.Response(400, text=said, request=httpx.Request("POST", url))

    monkeypatch.setattr(agent.httpx, "post", refuse)

    with pytest.raises(httpx.HTTPStatusError) as caught:
        agent.post(ASK, model="vendor/small:free")

    assert str(caught.value).startswith("400 for vendor/small:free: ")
    assert "Reasoning is mandatory" in str(caught.value)
    assert len(str(caught.value)) < 500


@pytest.mark.parametrize(
    ("entry", "expected"),
    [
        ({"supported_parameters": ["tools"], "reasoning": {"mandatory": False}}, ""),
        ({"supported_parameters": ["tools"], "reasoning": None}, ""),
        ({"supported_parameters": ["tools"], "reasoning": {"mandatory": True}}, "reasoning off"),
        ({"supported_parameters": None}, "does not list tools"),
        (None, "not in the saved list"),
    ],
)
def test_the_list_warns_about_a_model_that_would_refuse_our_requests(
    entry: dict[str, Any] | None, expected: str
) -> None:
    found = spending.warnings("m", {} if entry is None else {"m": entry})

    assert expected in " ".join(found)
    assert bool(found) is bool(expected)
