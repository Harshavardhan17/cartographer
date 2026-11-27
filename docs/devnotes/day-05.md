# Day 05: Temperature, top-p, and the myth of creative settings

Dev notes for this day's post: [read the post](https://harshakatkam.dev/temperature-and-the-creativity-myth).
Step numbers follow the full build guide; steps only the repository owner needs, such as publishing to GitHub, are left out. New here? Start with [how to use these notes](README.md).

---

**Today's build:** a sampling config, and a number for how much runs still vary

Today every request carries an explicit, documented sampling config instead of whatever the
provider defaults to, and a new `repeat` harness runs the same analysis N times and reports
how much of the answer was stable. The honest outcome is that the number is not 100%, and
the day ends by saying so in the repo.

Four terms first. At every step a model scores every token it could write next; those raw
scores are **logits**. **Sampling** is choosing one token from them. **Temperature** rescales
the scores before the choice (lower means the top token wins more often; 0 means always
take the top one). **Top-p** keeps only the most likely tokens whose probabilities add up to
`p` and drops the rest. A **seed** asks the provider to make its random choices the same way
twice, on a best-effort basis. A **reasoning model** writes hidden reasoning tokens before
its answer, and those tokens are paid for out of the same `max_tokens` budget.

Time: about an hour, plus a few minutes of repeat runs.

## Where you are starting from

`~/workspace/personal/cartographer` on `main`, from yesterday:

- `src/cartographer/records.py` — `Symbol`, `Finding`, `FileReport`, `REPORT_SCHEMA`,
  `RESPONSE_FORMAT`, `INSTRUCTION`, `REPAIR`, `parse_report`, `InvalidReport`.
- `src/cartographer/agent.py` — `post(messages, max_tokens=None, response_format=None)`,
  `ask`, `prompt_tokens`, `turn`, `describe_file(path, attempts=3)` with the repair loop,
  and a `main` that writes `maps/records.json`.
- `src/cartographer/budget.py` — `measure`, `Meter`, `METER`.
- `tests/test_records.py`, `tests/test_agent.py`, `tests/test_budget.py`, `tests/test_package.py`.

Run `describe_file` twice on the same file and you get two different symbol lists. Nothing
in the repo controls that, measures it, or admits it.

**Readiness check.** Before anything else, confirm the target Day 00 cloned is still in
place:

    echo "$CARTOGRAPHER_TARGET"                    # ends in /workspace/personal/targets/click
    git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD   # 8b19813f2bfca99f1018a587a8cf54fc959f2e5d

An empty first line means this terminal has not loaded your shell profile: run
`source ~/.zshrc` (or `~/.bashrc`). An error or a different SHA from the second means the
clone is missing or is not click 8.5.0: redo Day 00's Step 14.

## Files you will touch today

| File | New or edited | What it is for |
|---|---|---|
| `src/cartographer/config.py` | New | The sampling settings sent on every request (temperature, top-p, max tokens, seed, reasoning), with defaults and environment-variable overrides |
| `src/cartographer/agent.py` | Edited | `post` merges the sampling settings into every request body |
| `src/cartographer/repeat.py` | New | A command that analyses one file N times and reports which symbol names every run agreed on |
| `tests/test_config.py` | New | Tests the settings, the overrides, and that they really reach the request body |
| `tests/test_repeat.py` | New | Tests the agreement arithmetic |
| `docs/sampling.md` | New | Documents the config and records the measured agreement |

## Commands and tools today

| Command | What it does |
|---|---|
| `echo "$CARTOGRAPHER_TARGET"` | Readiness check, part one: prints the target's path |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Readiness check, part two: prints the target's commit |
| `cd ~/workspace/personal/cartographer` | Moves to the repo root |
| `git checkout main` | Switches to the main branch |
| `git checkout -b day-05-sampling-config` | Creates today's branch and switches to it |
| `git branch --show-current` | Prints the branch you are on |
| `uv run python -c "from cartographer.config import SAMPLING; print(SAMPLING)"` | Prints the sampling config the program will send |
| `CARTOGRAPHER_SEED=7 uv run python -c "..."` | The same with a seed set for that one command, to see the override work |
| `uv run mypy src` | Type-checks the package |
| `uv run python -m cartographer.repeat` | With no file named, prints the usage line and makes no request |
| `uv run pytest tests/test_config.py -q` | Runs only the config tests |
| `uv run pytest -q` | Runs every test |
| `uv run python -m cartographer.repeat src/cartographer/budget.py 3` | Analyses one file three times and reports how much the runs agreed |
| `CARTOGRAPHER_TEMPERATURE=1.0 uv run python -m cartographer.repeat src/cartographer/budget.py 3` | The same at a higher temperature |
| `uv run python -m cartographer.repeat src/cartographer/budget.py 5` | The same five times, when three runs agree completely |
| `CARTOGRAPHER_SEED=42 uv run python -m cartographer.repeat src/cartographer/budget.py 3` | The same with a seed, to test whether a seed makes runs repeat |
| `uv run ruff check . && uv run ruff format .` | Lints, then formats every file |
| `git add -A` | Stages every new and changed file |
| `git commit -m "..."` | Records today's work as one commit |
| `git checkout main` | Switches back to the main branch |
| `git merge day-05-sampling-config` | Brings today's branch onto `main` |
| `git tag day-05` | Bookmarks the finished day |
| `git log --oneline -3` | Shows the last three commits |
| `grep -rln "temperature" src/` | Confirms the temperature is set in one place only |

New tools today: none

## Step 1 — Start a branch for today

**Where:** the repo root, `~/workspace/personal/cartographer`.
**Why this step exists:** one branch per day, merged the same day.

**Run this:**

    cd ~/workspace/personal/cartographer
    git checkout main
    git checkout -b day-05-sampling-config

**What each part does:** `cd` moves to the repo root; `git checkout main` switches to the
main branch, which holds every finished day; `git checkout -b day-05-sampling-config` creates today's
branch from it and switches to it (`-b` is "create, then switch").

**Check it:** `git branch --show-current` prints `day-05-sampling-config`.

## Step 2 — Write `src/cartographer/config.py`

**Where:** `src/cartographer/config.py` — new file.
**Why this file exists:** new module. Small on purpose: it holds the request knobs, nothing
else, so that "what settings produced this map" is answerable by reading one file.

**Add this code:**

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

**What each part does:**

*Imports.* `os` for environment variables, `dataclass` for the settings class, `Any` for
the type of a request body.

*`optional_int(name)`.* Reads an environment variable that may be absent. `.get(name, "")`
returns an empty string if it is missing, and `.strip()` turns a value of only spaces into
an empty string too. An empty string is "falsy" in Python, so `int(raw) if raw else None`
returns `None` for blank and a number otherwise.

*`Sampling`.* The five settings, each with its default. `frozen=True` means a settings
object cannot be changed after it is created, so nothing can quietly alter the config
halfway through a run.

- `temperature: float = 0.0` — always take the top-scoring token.
- `top_p: float = 1.0` — keep every token; no truncation.
- `max_tokens: int = 2048` — the most the model may write in one reply.
- `seed: int | None = None` — no seed unless you set one.
- `reasoning: bool = False` — ask the model not to write hidden reasoning first.

*`payload()`.* Returns the settings as the fields to merge into a request body.
Temperature, top-p, max tokens and reasoning (as `{"enabled": false}`, the shape OpenRouter
expects) are always included. `seed` is added only when it has a value.

*`__str__()`.* What `print(SAMPLING)` shows: all five on one line, with `unset` instead of
`None` for a missing seed. This line is printed by later commands so every result carries
the config that produced it.

*`from_environment()`.* Builds a `Sampling` from five environment variables, each falling
back to the same default as the class. Reasoning is on only when `CARTOGRAPHER_REASONING`
is exactly `1`. `float(...)` and `int(...)` convert the text the
environment holds into numbers.

*`SAMPLING`.* The one config the program uses, built once when the module is first
imported. Set the variables before you run a command, not during.

Five decisions to be able to defend:

- **`temperature=0.0` and `top_p=1.0` are sent explicitly, not left to the default.** You
  do not control the provider's default and it can change under you. An unset parameter is
  an undocumented one.
- **Only one of the two should ever move.** `temperature` rescales the logits, `top_p`
  truncates the tail. Turning both down means two different mechanisms fighting over the
  same distribution, and no way to attribute a change to either. Leave `top_p` at 1.0 and
  move `temperature`, or the reverse — not both.
- **`seed` is omitted entirely when unset,** rather than sent as `null`. It is a
  best-effort field: a provider may honour it, ignore it, or not see it at all when a
  router picks a different backend for the second request. Sending it and getting different
  output is not a bug you can file.
- **`max_tokens` lives here too,** because a truncated answer is a reproducibility problem
  wearing a different hat. Yesterday's repair loop cannot distinguish "the model wrote bad
  JSON" from "the model wrote good JSON and got cut off at 512 tokens".
- **`reasoning` is off, and sent explicitly.** The default model is a reasoning model. Left
  at the provider's default it spent the whole 2048-token budget on hidden reasoning while
  describing one file and returned an empty answer (`finish_reason=length`), which the
  repair loop could only call "not JSON". Asking for low reasoning effort changed nothing;
  `{"enabled": false}` brought the same request under a thousand tokens.

Before you add any field this module does not already send, read
`https://openrouter.ai/docs/api-reference/parameters` — the parameter set and which of them
a given provider honours is the fastest-rotting fact in this repo.

**Check it:**

    uv run python -c "from cartographer.config import SAMPLING; print(SAMPLING)"

It prints `temperature=0.0 top_p=1.0 max_tokens=2048 seed=unset reasoning=off`. Prefix the command with
`CARTOGRAPHER_SEED=7` and the end changes to `seed=7`.

## Step 3 — Merge the config into every request in `agent.py`

**Where:** `src/cartographer/agent.py` — edit to an existing file, in two places.
**Why this change exists:** every request must carry the documented settings, and the one
caller that needs a different `max_tokens` (the token counter) must still win.

**a. Add the import,** next to the `METER` import.

**Add this code:**

    from cartographer.config import SAMPLING

That makes the shared config from Step 2 available inside `agent.py`.

**b. Replace the first three lines of `post`** so the config is merged in before any
explicit override. Find `def post(`; replace everything from that line down to and
including the `if response_format is not None:` block with this.

**Add this code:**

    def post(
        messages: list[dict[str, str]],
        max_tokens: int | None = None,
        response_format: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"model": MODEL, "messages": messages}
        payload.update(SAMPLING.payload())
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        if response_format is not None:
            payload["response_format"] = response_format

**What each part does:**

- The signature and the `payload` line are unchanged from yesterday.
- `payload.update(SAMPLING.payload())` is the one new line. `update` copies every key from
  the sampling fields into the request body, so temperature, top-p, max tokens, reasoning and
  (if set) seed are now sent on every request.
- `if max_tokens is not None: payload["max_tokens"] = max_tokens` runs after the merge, so
  an explicit argument overwrites the config's 2048.
- The `response_format` lines are unchanged.

The rest of `post` is unchanged. The order is the whole point: the config is the floor, an
explicit argument wins. `prompt_tokens` still passes `max_tokens=1` and still gets a
one-token completion, which it would not if the update ran second.

**Check it:** `uv run mypy src` reports no errors.

## Step 4 — Write `src/cartographer/repeat.py`

**Where:** `src/cartographer/repeat.py` — new file.
**Why this file exists:** new module. It answers one question — of the symbols the model
found, how many did it find *every* time — and it answers it with a number.

**Add this code:**

    import collections
    import pathlib
    import sys

    from cartographer.agent import describe_file
    from cartographer.budget import METER
    from cartographer.config import SAMPLING
    from cartographer.records import FileReport

    def symbol_names(report: FileReport) -> set[str]:
        return {found.name for found in report.symbols}

    def agreement(runs: list[set[str]]) -> tuple[list[str], list[str]]:
        counts: collections.Counter[str] = collections.Counter()
        for names in runs:
            counts.update(names)
        stable = sorted(name for name, seen in counts.items() if seen == len(runs))
        variable = sorted(name for name, seen in counts.items() if seen < len(runs))
        return stable, variable

    def main() -> None:
        if len(sys.argv) not in (2, 3):
            sys.exit("usage: python -m cartographer.repeat FILE [RUNS]")
        path = pathlib.Path(sys.argv[1])
        run_count = int(sys.argv[2]) if len(sys.argv) == 3 else 3

        observed = [symbol_names(describe_file(path)) for _ in range(run_count)]
        stable, variable = agreement(observed)
        total = len(stable) + len(variable)

        print(f"file      {path}")
        print(f"config    {SAMPLING}")
        for index, names in enumerate(observed, start=1):
            print(f"run {index}     {len(names):3} symbols  {', '.join(sorted(names))}")
        print(f"stable    {len(stable):3}  {', '.join(stable)}")
        print(f"variable  {len(variable):3}  {', '.join(variable)}")
        if total:
            print(f"agreement {100 * len(stable) // total}% of distinct names seen in every run")
        print(f"[meter] {METER}", file=sys.stderr)

    if __name__ == "__main__":
        main()

**What each part does:**

*Imports.* `collections` provides `Counter`. Then the pieces built on earlier days: the
per-file analysis, the meter, the config, and the report type.

*`symbol_names(report)`.* Reduces a report to the set of its symbol names. The braces make
a **set comprehension**: a set has no duplicates and no order, which is exactly right for
"which names did this run find".

*`agreement(runs)`.* Takes one set of names per run.

- A `Counter` is a dictionary that counts. `counts.update(names)` adds one to the count of
  every name in a run.
- After the loop, each name's count is the number of runs that found it.
- `stable` is the names found in every run (`seen == len(runs)`); `variable` is the names
  found in some runs but not all. Both are sorted, so the output is the same order every
  time and tests can compare lists.

*`main()`.*

- `len(sys.argv) not in (2, 3)` accepts a file, optionally followed by a run count.
- `run_count` is that count, or 3 if it was not given.
- `observed` runs `describe_file` on the same file `run_count` times and keeps each run's
  name set. `_` is the conventional name for a loop variable you do not use.
- `total` is the number of distinct names seen across all runs.
- The prints show the file, the config line from Step 2, each run's names, the stable and
  variable lists, and the agreement: the stable names as a whole-number percentage of all
  distinct names. `if total:` skips that line when nothing was found at all, which would
  otherwise divide by zero.
- The meter goes to stderr, as everywhere else.

`agreement` compares *sets of names*, not the whole record. That is deliberate and it is
the weakest part of the measurement: two runs can agree perfectly on names while disagreeing
about every line number. It is the right first metric because it is unambiguous, and the
eval work later in the series replaces it with something that scores content. Say that in
the post rather than letting the number look stronger than it is.

**Check it:**

    uv run python -m cartographer.repeat

With no file it prints the usage line and exits without a request.

## Step 5 — Write `tests/test_config.py`

**Where:** `tests/test_config.py` — new file.
**Why this file exists:** the config is only worth having if it really reaches the request
body; these tests prove it does, without a network.

**Add this code:**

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

**What each part does:**

*`FakeResponse`.* A stand-in for an httpx response with only the two methods `post` uses:
`raise_for_status()` that never fails, and `json()` that returns a canned body.

*The seed test.* A default `Sampling()` has no `seed` key in its payload; one built with
`seed=7` does.

*The override test.* `monkeypatch.setenv` sets an environment variable for this test only.
With all five set, `from_environment()` must return exactly those values, converted to
numbers. It calls `from_environment()` directly because the module-level `SAMPLING` was
already built at import.

*The blank-seed test.* A seed variable holding only spaces must count as no seed, not crash
on `int("   ")`.

*The request-body test.*

- `fake_post` has the same parameters `post` passes to `httpx.post`, records the JSON body
  into `sent`, and returns a fake response with an empty `usage`.
- `monkeypatch.setenv("OPENROUTER_API_KEY", "")` makes sure the variable exists, because
  `post` reads it before sending and would raise `KeyError` on a machine with no key loaded.
  It is set to an empty string on purpose: the fake never checks it, and the repository
  never holds anything that looks like a key, not even a fake one.
- `monkeypatch.setattr(agent.httpx, "post", fake_post)` replaces the network call.
- `agent.post(..., max_tokens=1)` runs the real `post`.
- The assertions: the body carried the configured temperature, top-p and reasoning, and `max_tokens`
  is the explicit `1`, not the config's 2048.

The last test is the one that would catch a real regression. It asserts on the request body
that actually leaves the process, so reordering those two lines in `post` — the exact
mistake this design invites — turns red instead of silently capping every calibration call
at 2048 tokens.

**Check it:** `uv run pytest tests/test_config.py -q` prints `4 passed`.

## Step 6 — Write `tests/test_repeat.py`

**Where:** `tests/test_repeat.py` — new file.
**Why this file exists:** the agreement number goes into the docs and the post, so the
arithmetic behind it is tested.

**Add this code:**

    from cartographer import repeat
    from cartographer.records import FileReport, Symbol

    def symbol(name: str) -> Symbol:
        return Symbol(name=name, kind="function", file="app.py", line=1, role="does a thing")

    def test_agreement_splits_names_by_whether_every_run_found_them() -> None:
        stable, variable = repeat.agreement([{"parse", "main"}, {"parse", "render"}, {"parse", "main"}])

        assert stable == ["parse"]
        assert variable == ["main", "render"]

    def test_identical_runs_leave_nothing_variable() -> None:
        stable, variable = repeat.agreement([{"a", "b"}, {"a", "b"}])

        assert stable == ["a", "b"]
        assert variable == []

    def test_symbol_names_collapses_repeated_definitions() -> None:
        report = FileReport(symbols=[symbol("main"), symbol("main"), symbol("run")], findings=[])

        assert repeat.symbol_names(report) == {"main", "run"}

**What each part does:**

- `symbol(name)` is a small helper that builds a `Symbol` where only the name matters.
- The first test: `parse` is in all three runs, so it is stable; `main` is in two and
  `render` in one, so both are variable, sorted alphabetically.
- The second: two identical runs leave nothing variable.
- The third: a report naming `main` twice still yields one `main`, because a set has no
  duplicates.

**Check it:** run everything:

    uv run pytest -q

`20 passed`: thirteen from yesterday plus four and three new.

## Step 7 — Confirm it works

**Where:** the repo root, with `OPENROUTER_API_KEY` set.
**Why this step exists:** this produces the numbers for `docs/sampling.md` and the post.

Three runs at the committed default, `temperature=0`.

**Run this:**

    uv run python -m cartographer.repeat src/cartographer/budget.py 3

**Check it:** expected shape. This is a real run from 27 November 2026; your names and
percentage may differ:

    file      src/cartographer/budget.py
    config    temperature=0.0 top_p=1.0 max_tokens=2048 seed=unset reasoning=off
    run 1      13 symbols  LARGE, METER, Meter, Meter.__str__, Meter.dollars, Meter.record, ...
    run 2      13 symbols  LARGE, METER, Meter, Meter.__str__, Meter.dollars, Meter.record, ...
    run 3      13 symbols  LARGE, METER, Meter, Meter.__str__, Meter.dollars, Meter.record, ...
    stable     13  LARGE, METER, Meter, Meter.__str__, Meter.dollars, Meter.record, ...
    variable    0
    agreement 100% of distinct names seen in every run
    [meter] 3 calls  in 2847  out 2803  $0.0000

If every run instead prints three `[repair n/3] not JSON: Expecting value` lines and then
fails, the model returned an empty answer: it spent the whole `max_tokens` budget on hidden
reasoning before writing a word. That is why `reasoning` is in the config and off by
default. Check that the `config` line ends in `reasoning=off`.

If your three runs come back identical, as they did here, run it five times before believing
it:

    uv run python -m cartographer.repeat src/cartographer/budget.py 5

The point of the exercise is not to prove variance exists every time; it is to have a
harness that tells you when it does.

Then the same file with the temperature turned up:

    CARTOGRAPHER_TEMPERATURE=1.0 uv run python -m cartographer.repeat src/cartographer/budget.py 3

Agreement may drop. In the run behind these notes one of three runs left out
`Meter.__str__`, so 12 of 13 distinct names were stable: 1200 / 13 rounds down to 92%. Five
more runs at 1.0 all agreed. Note every number; they are the evidence for the post.

Finally, test whether a seed buys anything:

    CARTOGRAPHER_SEED=42 uv run python -m cartographer.repeat src/cartographer/budget.py 3

Each `NAME=value` before the command sets that variable for that one run only.

Record whatever you actually get. If agreement hits 100%, say so and say it was one file,
one model, one day: it is not a determinism guarantee, and the next request may be served by
a different backend entirely.

## Step 8 — Write `docs/sampling.md`

**Where:** `docs/sampling.md` — new file.
**Why this file exists:** the config has to be written down somewhere a reader of the repo
will find it.

**Add this code:**

    # Sampling configuration

    Every request sends these explicitly. Defaults live in `src/cartographer/config.py`
    and every one is overridable by environment variable.

    | field | default | variable | why this value |
    |---|---|---|---|
    | `temperature` | 0.0 | `CARTOGRAPHER_TEMPERATURE` | greedy decoding; the least variance available from a parameter |
    | `top_p` | 1.0 | `CARTOGRAPHER_TOP_P` | no nucleus truncation, so temperature is the only knob in play |
    | `max_tokens` | 2048 | `CARTOGRAPHER_MAX_TOKENS` | enough for a file report; truncation reads as malformed JSON |
    | `seed` | unset | `CARTOGRAPHER_SEED` | omitted from the request entirely when unset |
    | `reasoning` | off | `CARTOGRAPHER_REASONING` (`1` = on) | a reasoning model's thinking counts against `max_tokens` |

    ## Why reasoning is off

    The default model is a reasoning model: it writes hidden reasoning before the answer, and
    those tokens come out of the same `max_tokens` budget. With reasoning left at the
    provider's default, describing `src/cartographer/budget.py` spent all 2048 tokens thinking
    and returned an empty answer (`finish_reason=length`), which the repair loop could only
    report as "not JSON". With `reasoning: {"enabled": false}` the same request finishes in
    under a thousand tokens. Asking for low reasoning effort made no difference on this model.

    ## Why there is no `min_p`

    Min-p keeps only tokens whose probability is at least a fraction of the top token's, so its
    cut-off adapts to how confident the model is. That makes it a better truncation knob than a
    fixed `top_p` when you want a high temperature, for brainstorming or other open-ended text
    ([Roush and Mahajani on min-p](https://www.thoughtworks.com/en-in/insights/blog/generative-ai/Min-p-sampling-for-LLMs)).
    Cartographer does not send it, for two reasons: at temperature 0 the top token always wins,
    so a filter on unlikely tokens changes nothing; and the default model does not list `min_p`
    among its supported parameters on OpenRouter, so it could be ignored without notice. If a
    future day raises the temperature on a model that supports it, move `min_p` instead of
    `top_p`, not both.

    ## What temperature 0 does and does not buy

    It makes token selection greedy: given identical logits, the same token wins every
    time. It does not make the logits identical. Batched inference, floating-point
    non-associativity and a router that may place two identical requests on two different
    backends all sit upstream of the sampler.

    So `temperature=0` is a variance reduction, not determinism, and the repo does not
    claim otherwise.

    ## Measured agreement

    `python -m cartographer.repeat FILE [RUNS]` runs the same analysis N times and reports
    how many distinct symbol names appeared in every run.

    | file | model | temperature | seed | runs | agreement |
    |---|---|---|---|---|---|
    |  |  |  |  |  |  |

    The metric compares names only. Two runs can agree here and still disagree on every
    line number, which is why the eval set later in the series scores content instead.

**What each part does:**

- The opening says where the defaults live and that every one can be overridden.
- The first table documents each field: its default, the variable that overrides it, and
  why that value. **Greedy decoding** means always taking the top-scoring token;
  **nucleus truncation** is what top-p does.
- "Why reasoning is off" records the failure that put the field there, so nobody turns it
  back on without knowing what it costs.
- "Why there is no `min_p`" answers the obvious question about the newer truncation knob
  before someone adds it to a model that ignores it.
- "What temperature 0 does and does not buy" is the honest limit: the sampler is
  deterministic, but the scores it is given can differ between two identical requests,
  because servers batch requests together, floating-point addition gives slightly
  different results in a different order, and a router can send the two requests to
  different machines.
- "Measured agreement" explains the command and holds the results table, plus the honest
  weakness of the metric.

Fill in the table from Step 7, one row per command you ran, including the temperature 1.0
row. A blank table committed is worse than no table.

**Check it:** at least two filled rows, one at a raised temperature.

## Step 9 — Lint, types, tests

**Where:** the repo root.
**Why this step exists:** run what CI runs.

**Run this:**

    uv run ruff check . && uv run ruff format .
    uv run mypy src
    uv run pytest -q

**What each part does:** lint and format, type-check, run all twenty tests.

**Check it:** all three clean.

## Step 10 — Commit, merge and tag the day

**Where:** the repo root.
**Why this step exists:** get the day onto `main`.

**Run this:**

    git add -A
    git commit -m "Day-05 | <your name> | Add. Explicit sampling config and run-to-run agreement check"

Then bring the day onto your local `main` and tag it:

    git checkout main
    git merge day-05-sampling-config
    git tag day-05

**What each part does:**

- `git add -A` stages every new and changed file; anything `.gitignore` lists is skipped.
- `git commit -m "..."` records them as one commit, in the series' commit format from Day 00, Step 12; `Add` because both are new.
- `git checkout main` switches back to the main branch.
- `git merge day-05-sampling-config` brings today's commit onto `main`. Because `main` has not moved since
  you branched, git simply moves `main` forward to your commit (a **fast-forward**), with no
  extra merge commit. If `main` already contains the branch, it prints `Already up to date.`
  and changes nothing.
- `git tag day-05` puts a local bookmark on the finished day, so `git diff day-04 day-05`
  shows exactly what today changed.

**Check it:** `git log --oneline -3` shows today's commit at the top, on `main`, with
`tag: day-05` beside it.

## Before you call it done

- `uv run python -m cartographer.repeat src/cartographer/budget.py 3` prints an agreement percentage
- `docs/sampling.md` has at least two filled rows, one of them at a raised temperature
- The request body test passes, and fails if you swap the two lines in `post`
- `grep -rln "temperature" src/` lists only `config.py` — no knob set at a call site
- `uv run mypy src` clean
- You can explain why `temperature=0` is not determinism without using the word "random"
- The post says runs still vary and gives the real number, not a rounded-up one
