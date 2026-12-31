import json
import math
import os
import pathlib
import sys
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

import httpx

from cartographer import checkpoints
from cartographer.config import SAMPLING

MODELS_URL = "https://openrouter.ai/api/v1/models"
PRICES = checkpoints.DATABASE.with_name("prices.json")
OUR_MODEL = "nvidia/nemotron-3.5-super-vl:free"
LIMIT_VARIABLE = "CARTOGRAPHER_COST_LIMIT"
FREE = ":free"


class SpendingError(Exception):
    pass


@dataclass(frozen=True)
class Price:
    """US dollars for one token, and for one request."""

    prompt: float
    completion: float
    request: float = 0.0

    def of(self, tokens_in: int, tokens_out: int) -> float:
        return self.request + self.prompt * tokens_in + self.completion * tokens_out


def named(variable: str, otherwise: str) -> str:
    """A model from the environment. An empty setting is no setting."""
    return os.environ.get(variable, "").strip() or otherwise


def known_price(entry: Mapping[str, Any]) -> Price | None:
    """The price in the public list, or None if any part is missing, below zero or no number."""
    listed = entry.get("pricing") or {}
    try:
        parts = [
            float(listed["prompt"]),
            float(listed["completion"]),
            float(listed.get("request") or 0),
        ]
    except (KeyError, TypeError, ValueError):
        return None
    return Price(*parts) if all(0 <= part < math.inf for part in parts) else None


def price_list() -> dict[str, Any]:
    """The saved list. Nothing here fetches one while a scan is running."""
    try:
        return {entry["id"]: entry for entry in json.loads(PRICES.read_text())["models"]}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def is_free(model: str, prices: Mapping[str, Any]) -> bool:
    """Its name says so, and the saved list does not say otherwise."""
    if not model.endswith(FREE):
        return False
    return model not in prices or known_price(prices[model]) == Price(0.0, 0.0)


def cost_limit() -> float:
    raw = os.environ.get(LIMIT_VARIABLE, "").strip()
    try:
        limit = float(raw)
    except ValueError:
        return 0.0
    return limit if 0 < limit < math.inf else 0.0


@dataclass
class Wallet:
    """What this process has spent, or may have. A request is counted before it is sent."""

    spent: float = 0.0
    lock: Any = field(default_factory=threading.Lock)

    def reserve(self, model: str, payload: Mapping[str, Any]) -> float:
        """Refuse the request, or set aside the most it can cost."""
        prices = price_list()
        if is_free(model, prices):
            return 0.0
        limit = cost_limit()
        if not limit:
            raise SpendingError(
                f"{model or 'a request without a model'} is not a free model, and no cost limit is "
                f"set. Set {LIMIT_VARIABLE} in US dollars, or use a model that ends in {FREE}"
            )
        price = known_price(prices.get(model, {}))
        if price is None:
            raise SpendingError(
                f"the price of {model} is not known, so it cannot be kept under the limit. "
                f"Run python -m cartographer.spending to save the price list"
            )
        most = price.of(len(json.dumps(payload).encode()), int(payload["max_tokens"]))
        with self.lock:
            if self.spent + most > limit:
                raise SpendingError(
                    f"this request to {model} could cost up to ${most:.4f}. ${self.spent:.4f} of the "
                    f"${limit:.2f} limit is used, so it was not sent"
                )
            self.spent += most
        return most

    def settle(self, model: str, reserved: float, usage: Mapping[str, Any]) -> None:
        """Replace the most it could cost by what it did cost, if the answer says so."""
        cost = usage.get("cost")
        if isinstance(cost, (int, float)) and cost >= 0:
            with self.lock:
                self.spent += float(cost) - reserved
        if not reserved and cost:
            raise SpendingError(f"{model} should be free, and the answer says it cost ${cost}")


WALLET = Wallet()


def warnings(model: str, prices: Mapping[str, Any]) -> list[str]:
    """What the saved list says that would make this agent's requests fail."""
    entry = prices.get(model)
    if entry is None:
        return ["it is not in the saved list"]
    found = []
    if "tools" not in (entry.get("supported_parameters") or []):
        found.append("it does not list tools, and exploring needs them")
    if (entry.get("reasoning") or {}).get("mandatory") and not SAMPLING.reasoning:
        found.append("it cannot turn reasoning off. Set CARTOGRAPHER_REASONING=1")
    return found


def save_prices() -> pathlib.Path:
    """Fetch the public list. It needs no key and none is sent."""
    response = httpx.get(MODELS_URL, timeout=60.0)
    response.raise_for_status()
    kept = ("id", "created", "context_length", "pricing", "supported_parameters", "reasoning")
    models = [{key: entry.get(key) for key in kept} for entry in response.json()["data"]]
    checkpoints.private_folder(PRICES.parent)
    saved = {"from": MODELS_URL, "saved": time.strftime("%Y-%m-%d"), "models": models}
    PRICES.write_text(json.dumps(saved, indent=1))
    return PRICES


def main() -> None:
    print(f"saved {save_prices()}, {len(price_list())} models", file=sys.stderr)
    for variable in ("CARTOGRAPHER_MODEL", "CARTOGRAPHER_EXPLORE_MODEL"):
        model = named(variable, OUR_MODEL)
        print(f"{variable:<28} {model}  {'free' if is_free(model, price_list()) else 'PAID'}")
        for warning in warnings(model, price_list()):
            print(f"{'':<28} warning: {warning}")
    print(f"{LIMIT_VARIABLE:<28} {cost_limit() or 'not set: paid models are refused'}")


if __name__ == "__main__":
    main()
