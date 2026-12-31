# Day 27: My agent is free. I built a spending limit anyway

Dev notes for this day's post: [read the post](https://harshakatkam.dev/a-spending-limit-for-a-free-agent).
Step numbers follow the full build guide; steps only the repository owner needs, such as publishing to GitHub, are left out. New here? Start with [how to use these notes](README.md).

---

**Today's build:** paid models only with a name and a limit

Today the agent learns to refuse a request. It uses a free model by default. A paid one needs its name and a limit in US dollars, and the
limit is checked before each request. Exploring and writing the map can also use two different models.

- A **token** is a piece of a word. Providers count tokens in and tokens out, and have a price for each.
- **List price** is the price in the public list. It is not always what you pay.
- **Reserve** here means: count the most that a request can cost, before it is sent.

Nothing in this day needs a paid model.

Time: about two hours.

## Files you will touch today

| File | New or edited | What it is for |
|---|---|---|
| `src/cartographer/spending.py` | new | what is free, the limit, and the public price list |
| `src/cartographer/budget.py` | edited | the meter reads the cost from the answers, for each model |
| `src/cartographer/agent.py` | edited | asks before each request, takes a model for exploring, and keeps the reason of a refusal |
| `src/cartographer/mapper.py`, `src/cartographer/graph.py`, `src/cartographer/server.py` | edited | print both models, and show a refusal as a sentence |
| `tests/test_spending.py` | new | everything that must not be sent |
| `tests/test_budget.py`, `tests/test_agent.py` | edited | the new meter, and the new argument of `post` |
| `docs/cost.md` | new | the rules, one scan, one refusal, and the arithmetic |

## Commands and tools today

| Command | What it does |
|---|---|
| `echo "$CARTOGRAPHER_TARGET"` | Prints the path of the click checkout the agent studies |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Prints the commit that checkout is on; it must be the pinned `8b19813f…` |
| `cd ~/workspace/personal/cartographer` | Moves into the project |
| `git checkout main` | Switches to the main branch, where Day 26 ended |
| `git checkout -b day-27-cost-control` | Creates today's branch and switches to it |
| `git branch --show-current` | Prints the name of the branch you are on |
| `uv run pytest -q` | Runs the whole test suite |
| `read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k` | Asks for the API key without showing it or saving it in history, and hands it to the programs you run (zsh syntax) |
| `uv run ruff check .` | Lints the code |
| `uv run ruff format .` | Rewrites files into the project's standard formatting |
| `uv run mypy src` | Type-checks the package |
| `git diff main` | Shows everything you changed today, for a last read before committing |
| `git add -A` | Stages every change, new files included |
| `git commit -m "..."` | Records the staged changes as one commit |
| `git tag day-27` | Bookmarks today's commit locally |
| `git merge --ff-only day-27-cost-control` | Moves `main` forward to today's branch (run after `git checkout main`) |
| `git log --oneline -1` | Shows the latest commit in one line |
| `uv run python -m cartographer.spending` | Saves the public price list, without your key, and shows your settings |
| `uv run pytest -q tests/test_spending.py` | Runs today's test file |
| `export CARTOGRAPHER_MAX_TOKENS=8192` | Raises the reply cap for this shell |
| `CARTOGRAPHER_EXPLORE_MODEL="..." uv run cartographer "$CARTOGRAPHER_TARGET"` | A scan that explores with another model |

New tools today: none.

## Where you are starting from

`~/workspace/personal/cartographer` on `main`, with Day 26 merged:

- `src/cartographer/agent.py` — `post` makes every request to the model, and always to the same one.
- `src/cartographer/budget.py` — `Meter` multiplies tokens by two prices from settings. Both are zero if nobody sets them.
- `src/cartographer/checkpoints.py` — `private_folder`.

So the last line of a run says `$0.0000`, whatever model you use. And an empty `CARTOGRAPHER_MODEL` is sent as an empty name.

**Check the target first.** Every day opens with the same two lines. The target is
`pallets/click`, cloned once on day 00 into `~/workspace/personal/targets/click` at tag `8.5.0`,
with its path in `CARTOGRAPHER_TARGET`:

    echo "$CARTOGRAPHER_TARGET"
    git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD

The first prints a path ending in `/workspace/personal/targets/click`; the second prints
`8b19813f2bfca99f1018a587a8cf54fc959f2e5d`. If either is wrong, go back to day 00's clone step
and fix it there; do not clone click again today.

## Step 1 — Set a limit where the key is

**Where:** the site of your provider.
**Why this step exists:** code can be wrong. The limit on the key works also when yours does not.

On OpenRouter you can set a credit limit for each key. Do it by hand, before the rest of this day.

## Step 2 — Create today's branch

**Where:** the repository root.
**Why this step exists:** one branch per day.

**Run this:**

    git checkout main
    git checkout -b day-27-cost-control

**What each part does:** it starts today's branch from the end of Day 26.

**Check it:** `git branch --show-current` prints the new name.

## Step 3 — What is free, and what fits

**Where:** `src/cartographer/spending.py` — new file.
**Why this file exists:** one place decides if a request may be sent.

**Add this code:**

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

**What each part does:**

- `named` treats an empty setting as no setting.
- `known_price` returns nothing if a price is missing, below zero or not a number. In the public list, some entries have a price of `-1`.
- `is_free` wants the name **and** the price. A price of zero alone is not enough.
- `cost_limit` gives zero for everything that is not a real limit. Zero means: no paid model.
- `reserve` runs before a request. It counts one token for each byte you send, and the whole reply cap. `settle` puts the real cost in its place.
- `warnings` reads the list for reasons why a model would refuse your requests.
- `save_prices` fetches the public list. It sends no key.

**Check it:** `uv run mypy src` is clean.

## Step 4 — A meter that reads

**Where:** `src/cartographer/budget.py` — edit to an existing file.
**Why this change exists:** the answer says what it cost. There is nothing to multiply.

**Add this code** in place of `Meter` and `METER`:

    @dataclass
    class Spend:
        calls: int = 0
        input_tokens: int = 0
        output_tokens: int = 0
        cost: float = 0.0

        def __str__(self) -> str:
            return (
                f"{self.calls} calls  in {self.input_tokens}  "
                f"out {self.output_tokens}  ${self.cost:.4f}"
            )

    @dataclass
    class Meter(Spend):
        """What the answers reported, in all and for each model that answered."""

        by_model: dict[str, Spend] = field(default_factory=dict)

        def record(self, usage: dict[str, Any], model: str = "unknown") -> None:
            with COUNTING:
                for spend in (self, self.by_model.setdefault(model, Spend())):
                    spend.calls += 1
                    spend.input_tokens += usage.get("prompt_tokens") or 0
                    spend.output_tokens += usage.get("completion_tokens") or 0
                    spend.cost += usage.get("cost") or 0.0

        def __str__(self) -> str:
            models = [f"{spend}  {model}" for model, spend in sorted(self.by_model.items())]
            return "\n        ".join([super().__str__(), *(models if len(models) > 1 else [])])

    METER = Meter()

**What each part does:** it adds up the numbers of the answers, in all and for each model. The two price settings are gone.

**Add this code** in `tests/test_budget.py`, in place of the last test:

    def test_the_meter_adds_up_what_the_answers_say_for_each_model() -> None:
        meter = budget.Meter()
        meter.record({"prompt_tokens": 10, "completion_tokens": 1, "cost": 0.5}, "a")
        meter.record({"prompt_tokens": 20, "completion_tokens": 2, "cost": 0}, "b")
        meter.record({"prompt_tokens": 30, "completion_tokens": None, "cost": 0.25}, "a")

        assert (meter.calls, meter.input_tokens, meter.output_tokens, meter.cost) == (3, 60, 3, 0.75)
        assert meter.by_model["a"] == budget.Spend(2, 40, 1, 0.75)
        assert "1 calls  in 20  out 2  $0.0000  b" in str(meter)

**Check it:** `uv run pytest -q tests/test_budget.py` passes.

## Step 5 — Ask before each request

**Where:** `src/cartographer/agent.py` — edit to an existing file.
**Why this change exists:** `post` is the only place that sends anything, so the question belongs there.

**Add this code** in place of the line with `MODEL`:

    MODEL = spending.named("CARTOGRAPHER_MODEL", spending.OUR_MODEL)
    EXPLORE_MODEL = spending.named("CARTOGRAPHER_EXPLORE_MODEL", MODEL)

**Add this code** in place of `post`:

    def explained(response: httpx.Response, model: str) -> None:
        """An error status, with the reason that the provider gave. It is easy to lose."""
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            said = " ".join(response.text.split())[:400] or "no reason given"
            raise httpx.HTTPStatusError(
                f"{response.status_code} for {model}: {said}", request=error.request, response=response
            ) from None

    def post(
        messages: list[Message],
        max_tokens: int | None = None,
        response_format: dict[str, Any] | None = None,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str = "auto",
        model: str | None = None,
    ) -> dict[str, Any]:
        chosen = MODEL if model is None else model
        payload: dict[str, Any] = {"model": chosen, "messages": messages}
        payload.update(SAMPLING.payload())
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        if response_format is not None:
            payload["response_format"] = response_format
        if tools is not None:
            payload["tools"] = tools
            payload["tool_choice"] = tool_choice
        reserved = spending.WALLET.reserve(chosen, payload)
        with tracing.model_call(chosen, len(messages)) as current:
            response = httpx.post(
                OPENROUTER_URL,
                headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"},
                json=payload,
                timeout=120.0,
            )
            explained(response, chosen)
            body: dict[str, Any] = response.json()
            usage = body.get("usage") or {}
            METER.record(usage, str(body.get("model") or chosen))
            tracing.used(current, body)
        spending.WALLET.settle(chosen, reserved, usage)
        return body

In `explore`, give `model=EXPLORE_MODEL` to both calls of `post`. The second one is the last request, when the turns are used up. It is easy to miss.

**What each part does:**

- `reserve` comes before the network. If it refuses, nothing is sent.
- `explained` keeps the text of a refusal. In the recorded build only the number was kept, and so the reason for a refusal was lost.

Then add `spending.SpendingError` to the errors that `graph.py` and `server.py` show as a sentence. `graph.py` has a list for them now:

**Add this code:**

    REFUSALS = (
        ScanError,
        checkpoints.CheckpointError,
        revisions.RevisionError,
        spending.SpendingError,
    )

## Step 6 — Test what must not be sent

**Where:** `tests/test_spending.py` — new file.
**Why this file exists:** a mistake here costs money.

**Add this code:**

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

**What each part does:**

- `sent` stands in for the network and keeps every request that got that far. Most tests end with `sent == []`.
- **`test_without_a_real_limit_...`** tries six models with seven kinds of missing or broken limits.
- **`..._without_a_known_price_is_still_refused`** has a high limit, and unknown prices.
- **`..._empty_setting_gives_the_free_model_...`** starts a new Python with an empty setting.
- **`..._before_the_request_that_could_pass_it`** checks that the second request is not sent.
- **`..._that_failed_stays_counted`** loses an answer, and counts the most it could cost.
- The others check a free model that costs something, the two models of one scan, the server, and that the list is fetched without a key.

**Check it:**

    uv run pytest -q

Everything passes: 416 in the recorded build, and one test is skipped until the model from Day 23 is on your disk.

## Step 7 — Look at the list

**Where:** the repository root.
**Why this step exists:** the list says more than prices.

**Run this:**

    uv run python -m cartographer.spending
    CARTOGRAPHER_EXPLORE_MODEL=prime-intellect/intellect-4:free uv run python -m cartographer.spending

**What each part does:** the first shows your settings. The second shows the same with another model for exploring.

**Check it:** both models are `free`. On 31 December 2026 the second command also warned that this model cannot turn reasoning off.

## Step 8 — One scan, and one with two models

**Where:** the repository root, a folder for each scan.
**Why this step exists:** you want to know what exploring costs in tokens, and if another model can do it.

Choose the second model by a rule that you write down first. Do not try several until one works.

**Run this:**

    export CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"
    export CARTOGRAPHER_MAX_TOKENS=8192
    read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k

    C=~/workspace/personal/cartographer/.venv/bin/cartographer
    mkdir -p ~/scans/ours && cd ~/scans/ours && $C "$CARTOGRAPHER_TARGET"
    mkdir -p ~/scans/two && cd ~/scans/two && CARTOGRAPHER_EXPLORE_MODEL="a-model:free" $C "$CARTOGRAPHER_TARGET"

**What each part does:** each scan makes at most 36 requests and stops at the question. Your code goes to a second provider in the second one. That is
fine for a public repository. Think about it for your own.

**Check it:** in the recorded build the first scan used 16 requests. The second one was refused at its first request, and was not repeated. If yours
works, compare it, and remember that it is one run each.

## Step 9 — Write `docs/cost.md`

**Where:** `docs/cost.md` — new file.
**Why this file exists:** the rules must be readable by someone who pays.

This is the recorded build's version. Use your own runs, and the prices of your day.

**Add this code:**

    # Cost

    cartographer uses a free model. It refuses any other, unless you name it **and** set a limit in US dollars.

        uv run python -m cartographer.spending

    saves the public price list of OpenRouter and shows your settings. It needs no key and sends none.

    | Setting | Meaning |
    |---|---|
    | `CARTOGRAPHER_MODEL` | the model that writes the map, and explores if nothing else is set |
    | `CARTOGRAPHER_EXPLORE_MODEL` | another model for exploring |
    | `CARTOGRAPHER_COST_LIMIT` | the most this process may spend, in US dollars. Not set means: no paid model |

    Nothing in this project chooses a model by its price.

    ## What counts as free

    The name must end in `:free`, **and** the saved list must not show another price. Everything else is paid, also if its price is unknown.

    A price of zero is not enough. On 31 December 2026 the public list had four models with a price of zero and no `:free` in the name, three of them for
    music. It also had nine entries with a price of **-1**. Most are routers, which pick a model for you, so their price is not known before. A check like
    `price <= 0` would call them free.

    ## When a request is refused

    Before each request, not after it:

    1. A paid model without a limit is refused. An empty limit, zero, a negative one, `inf` or a word are no limit.
    2. A paid model whose price is missing, below zero or not a number is refused.
    3. The most that the request can cost is added to what is spent: one token for each byte that is sent, and the whole reply cap. If that passes the
       limit, it is not sent.

    The first bound is far too high on purpose. It is replaced by the real cost when the answer reports one. If the answer has no cost, or never comes, the high
    number stays.

    If a free model reports a cost, the run stops.

    **What it does not do.** The limit is for one process. Two scans at the same time have two limits. It trusts the price list on your disk, which can be old. The
    last line of defence is a limit on the key itself, on the site of the provider.

    ## An empty setting

    Before Day 27, `CARTOGRAPHER_MODEL=""` was sent as an empty model name. OpenRouter documents that a request *without* a model uses the default of your account,
    which may be a paid one. What it does with an empty name was not tested. Now an empty setting is the same as none, and the free model is named in every
    request.

    ## One free scan, and one that was refused

    31 December 2026, click `8.5.0`, planned before the first request, one run each, 17 requests, all with a cost of 0.

    **Everything on our model.** 16 requests, 595,344 tokens in. It stopped at the question and was not answered. The map scores 0.84 with the
    program of `docs/evals.md`: all 22 names and lines are right, 7 of the 10 most used names, half of their files.

    | Part | Requests | Tokens in | Tokens out | Seconds |
    |---|---|---|---|---|
    | Exploring | 15 | 523,824 | 4,877 | 85 |
    | Writing the map | 1 | 71,520 | 2,829 | 30 |

    **Exploring on a second free model: refused.** The model was `prime-intellect/intellect-4:free`. It was chosen by a written rule from the public list: free, from another
    maker, with tools, at least 1,000,000 tokens, added last. The first request came back with status 400 in 0.1 seconds. It was not tried again.

    The likely reason: the list marks reasoning as **mandatory** for this model, and cartographer always sends `reasoning: {"enabled": false}`. The documentation says that such a
    model rejects this. It is not proven, because the code kept the status and not the text of the answer. It keeps the text now, and `cartographer.spending` warns about
    such a model before a scan.

    So there is no result about two models, and nothing here says that a cheaper model would have saved anything.

    ## What the scans would cost

    **This is arithmetic, not a bill.** Real token counts of free scans, times the list price of the paid version of the same model, `nvidia/nemotron-3.5-super-vl`, on
    31 December 2026: $0.15 for a million tokens in, $0.47 for a million out.

    | Scan of click | Requests | Tokens in | Tokens out | At list price |
    |---|---|---|---|---|
    | Day 23 | 11 | 133,493 | 7,266 | $0.02 |
    | Day 16 | 16 | 423,238 | 9,052 | $0.07 |
    | Day 22, no memory | 22 | 533,882 | 13,174 | $0.09 |
    | Day 27 | 16 | 595,344 | 7,706 | $0.09 |
    | Day 24, one agent, 24 turns | 20 | 1,929,192 | 41,145 | $0.31 |
    | Day 20 | 20 | 2,836,001 | 35,257 | $0.44 |

    The paid version may answer differently, and use another number of tokens. Discounts for repeated text are not counted.

**What each part does:** the last table is arithmetic. It says so, with the model and the date of the prices.

**Check it:** no sentence claims a saving that you did not measure.

## Step 11 — Lint, types, tests

**Where:** a terminal, in `~/workspace/personal/cartographer`.
**Why this step exists:** the same three checks CI runs on every push, run locally first.

**Run this:**

    uv run ruff check . && uv run ruff format .
    uv run mypy src
    uv run pytest -q

**What each part does:** `ruff check .` lints the project and `ruff format .` reformats it;
`mypy src` type-checks the source in strict mode; `pytest -q` runs every test.

**Check it:** all three succeed.

## Step 12 — Commit, tag the day, merge

**Where:** a terminal, in `~/workspace/personal/cartographer`.
**Why this step exists:** the day ends merged, so the next day starts from it.

Before you commit, look in `git diff main` for a price that is written into the code. There should be none.

**Run this:**

    git add -A
    git commit -m "Day-27 | <your name> | Add. A cost limit that is checked before each request, free models by default"
    git tag day-27
    git checkout main
    git merge --ff-only day-27-cost-control

**What each part does:** `git add -A` stages every change, including new and deleted files;
`git commit -m` records them as one commit, in the series' commit format from Day 00, Step 12; `Add` because the limit is new;
`git tag day-27` bookmarks today's commit locally, so `git diff day-26 day-27` shows the whole
day; `git checkout main` then `git merge --ff-only day-27-cost-control` moves `main` forward to
today's branch, refusing rather than inventing a merge commit if `main` moved.

**Check it:** `git log --oneline -1` on `main` shows today's commit.

## Before you call it done

- The key has a limit at the provider
- `uv run pytest -q` green with no `OPENROUTER_API_KEY` set
- An empty `CARTOGRAPHER_MODEL` gives the free model, by name
- A paid model without a limit is refused, and nothing is sent
- You can say why a price of zero is not enough
- The table at the end of `docs/cost.md` is called arithmetic
- You did not claim a saving
