import os
from dataclasses import dataclass
from typing import Any


def optional_int(name: str) -> int | None:
    raw = os.environ.get(name, "").strip()
    return int(raw) if raw else None


@dataclass(frozen=True)
class Sampling:
    temperature: float = 0.0
    top_p: float = 1.0
    max_tokens: int = 2048
    seed: int | None = None
    reasoning: bool = False

    def payload(self) -> dict[str, Any]:
        fields: dict[str, Any] = {
            "temperature": self.temperature,
            "top_p": self.top_p,
            "max_tokens": self.max_tokens,
            "reasoning": {"enabled": self.reasoning},
        }
        if self.seed is not None:
            fields["seed"] = self.seed
        return fields

    def __str__(self) -> str:
        seed = "unset" if self.seed is None else str(self.seed)
        reasoning = "on" if self.reasoning else "off"
        return (
            f"temperature={self.temperature} top_p={self.top_p} "
            f"max_tokens={self.max_tokens} seed={seed} reasoning={reasoning}"
        )


def from_environment() -> Sampling:
    return Sampling(
        temperature=float(os.environ.get("CARTOGRAPHER_TEMPERATURE", "0")),
        top_p=float(os.environ.get("CARTOGRAPHER_TOP_P", "1")),
        max_tokens=int(os.environ.get("CARTOGRAPHER_MAX_TOKENS", "2048")),
        seed=optional_int("CARTOGRAPHER_SEED"),
        reasoning=os.environ.get("CARTOGRAPHER_REASONING", "0") == "1",
    )


SAMPLING = from_environment()
