from typing import Any

import pytest

from cartographer import agent, config


class FakeResponse:
    def __init__(self, body: dict[str, Any]) -> None:
        self.body = body

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict[str, Any]:
        return self.body


def test_seed_is_omitted_until_you_set_one() -> None:
    assert "seed" not in config.Sampling().payload()
    assert config.Sampling(seed=7).payload()["seed"] == 7


def test_environment_overrides_every_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CARTOGRAPHER_TEMPERATURE", "0.7")
    monkeypatch.setenv("CARTOGRAPHER_TOP_P", "0.9")
    monkeypatch.setenv("CARTOGRAPHER_MAX_TOKENS", "512")
    monkeypatch.setenv("CARTOGRAPHER_SEED", "11")
    monkeypatch.setenv("CARTOGRAPHER_REASONING", "1")

    sampling = config.from_environment()

    assert sampling.temperature == 0.7
    assert sampling.top_p == 0.9
    assert sampling.max_tokens == 512
    assert sampling.seed == 11
    assert sampling.reasoning is True


def test_a_blank_seed_variable_is_not_a_seed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CARTOGRAPHER_SEED", "   ")

    assert config.from_environment().seed is None


def test_sampling_reaches_the_body_and_an_explicit_max_tokens_still_wins(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent: dict[str, Any] = {}

    def fake_post(
        url: str, headers: dict[str, str], json: dict[str, Any], timeout: float
    ) -> FakeResponse:
        sent.update(json)
        return FakeResponse({"choices": [{"message": {"content": "ok"}}], "usage": {}})

    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    monkeypatch.setattr(agent.httpx, "post", fake_post)

    agent.post([{"role": "user", "content": "hi"}], max_tokens=1)

    assert sent["temperature"] == agent.SAMPLING.temperature
    assert sent["top_p"] == agent.SAMPLING.top_p
    assert sent["reasoning"] == {"enabled": agent.SAMPLING.reasoning}
    assert sent["max_tokens"] == 1
