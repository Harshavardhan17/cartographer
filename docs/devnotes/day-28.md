# Day 28: Seven ways my agent failed without an error

Dev notes for this day's post: [read the post](https://harshakatkam.dev/seven-ways-my-agent-failed).
Step numbers follow the full build guide; steps only the repository owner needs, such as publishing to GitHub, are left out. New here? Start with [how to use these notes](README.md).

---

**Today's build:** failures without an error, and three guards

Today you look for things that went wrong in your saved runs and told you nothing. Then you build three guards: for a reply that was cut off, for a
repair that fails twice in the same way, and for refused calls in a row. The limit comes from your own data.

- A **guard** is a check in the code that stops the run with a reason, or tells the model what happened.
- `finish_reason` is a field in each answer. It says why the model stopped: it was done, it wants a tool, or it reached the limit.
- An **exploration** is one conversation of the agent with its tools.

A guard must never turn a failure into a success.

Time: about two hours, and more if you have many saved runs.

## Where you are starting from

`~/workspace/personal/cartographer` on `main`, with Day 27 merged:

- `src/cartographer/agent.py` — `post` makes every request, `explore` runs the tools, `describe_file` has a loop that repairs a reply.
- `src/cartographer/mapper.py` — `synthesise` writes the map, with the same kind of loop.
- `src/cartographer/graph.py` and `server.py` — both have a list of errors that they show as a sentence.
- `.cartographer/scans.sqlite` in each folder where a scan is waiting. It has the whole conversation.

**Check the target first.** Every day opens with the same two lines. The target is
`pallets/click`, cloned once on day 00 into `~/workspace/personal/targets/click` at tag `8.5.0`,
with its path in `CARTOGRAPHER_TARGET`:

    echo "$CARTOGRAPHER_TARGET"
    git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD

The first prints a path ending in `/workspace/personal/targets/click`; the second prints
`8b19813f2bfca99f1018a587a8cf54fc959f2e5d`. If either is wrong, go back to day 00's clone step
and fix it there; do not clone click again today.

## Files you will touch today

| File | New or edited | What it is for |
|---|---|---|
| `src/cartographer/guards.py` | new | the three guards, and what they say |
| `src/cartographer/agent.py`, `src/cartographer/mapper.py`, `src/cartographer/client.py` | edited | where the guards are asked |
| `src/cartographer/graph.py`, `src/cartographer/server.py` | edited | a guard that stops the run is shown as a sentence |
| `tests/test_guards.py` | new | each guard, on its recorded case and on healthy ones |
| `tests/recorded/day-24-one-reply.json` | new | the 151 calls of one real reply, and which were refused |
| `docs/failures.md` | new | the seven failures, the guards, where the limit comes from, and what they miss |

## Commands and tools today

| Command | What it does |
|---|---|
| `echo "$CARTOGRAPHER_TARGET"` | Prints the path of the click checkout the agent studies |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Prints the commit that checkout is on; it must be the pinned `8b19813f…` |
| `cd ~/workspace/personal/cartographer` | Moves into the project |
| `git checkout main` | Switches to the main branch, where Day 27 ended |
| `git checkout -b day-28-guardrails` | Creates today's branch and switches to it |
| `git branch --show-current` | Prints the name of the branch you are on |
| `uv run pytest -q tests/test_guards.py` | Runs today's test file quietly |
| `uv run pytest -q` | Runs the whole test suite |
| `read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k` | Asks for the API key without showing it or saving it in history, and hands it to the programs you run (zsh syntax) |
| `uv run ruff check .` | Lints the code |
| `uv run ruff format .` | Rewrites files into the project's standard formatting |
| `uv run mypy src` | Type-checks the package |
| `git diff main` | Shows everything you changed today, for a last read before committing |
| `git add -A` | Stages every change, new files included |
| `git commit -m "..."` | Records the staged changes as one commit |
| `git tag day-28` | Bookmarks today's commit locally |
| `git merge --ff-only day-28-guardrails` | Moves `main` forward to today's branch (run after `git checkout main`) |
| `git log --oneline -1` | Shows the latest commit in one line |
| `export CARTOGRAPHER_MAX_TOKENS=8192` | Raises the reply cap for this shell |
| `uv run cartographer "$CARTOGRAPHER_TARGET"` | Scans click, then stops at the question |
| `uv run cartographer --resume "$CARTOGRAPHER_TARGET"` | Goes on with a scan that a guard stopped |

New tools today: none.

## Step 1 — Create today's branch

**Where:** the repository root.
**Why this step exists:** one branch per day.

**Run this:**

    git checkout main
    git checkout -b day-28-guardrails

**What each part does:** it starts today's branch from the end of Day 27.

**Check it:** `git branch --show-current` prints the new name.

## Step 2 — Look for what told you nothing

**Where:** your saved scans and logs.
**Why this step exists:** you know the failures that raised an error. You want the others.

Go through the runs that you were happy with, too. For each exploration, count the calls, the refused ones, and the longest row of refused calls in one reply. Look for replies that
used the whole reply limit. Write each thing down with its day.

The recorded build found these:

| # | Day | What happened | Why nothing said so | Guard today |
|---|---|---|---|---|
| 1 | 24 | Two replies in one scan were cut off in the middle | The field that says so was never read | **new:** the model is told |
| 2 | 24 | One reply asked for 121 places past the end of files, one after the other | Each refusal was a normal answer | **new:** after 8, the rest is not run |
| 3 | 21 | The old script put four symbols with line 0 in its map, from files it never opened | The map had the right form | yes, since Day 18: the scan goes back and reads them |
| 4 | 22 | Three notes for the next scan said `lines None-None` | It is a valid sentence | fixed, with a test |
| 5 | 23 | Two new search tools were offered in every request and never used | Not using a tool is allowed | **none** |
| 6 | 16 | It marked 104 of 104 findings with high confidence | "high" is an allowed value | **none:** nothing depends on that field |
| 7 | 27 | The meter printed `$0.0000`, and would have for any model | Zero is a number | fixed: the cost is read from the answer |

**Check it:** for each failure you can say why nothing complained.

## Step 3 — The guards

**Where:** `src/cartographer/guards.py` — new file.
**Why this file exists:** the three rules, in one place, with their words.

**Add this code:**

    import re
    import sys
    from collections.abc import Mapping
    from typing import Any

    REFUSED_IN_A_ROW = 8

    CUT_REPLY = """Your last reply was cut off at the reply limit, so you may not have asked for everything
    you wanted, and the last call may be incomplete. The calls that arrived were run. Ask for less
    at once."""

    CUT_ANSWER = "[This answer was cut off at the reply limit. What it did not get to is not known.]"

    NOT_RUN = (
        "error: not run. The {count} calls before this one in the same reply were all refused, the last "
        "with: {reason} Read the reason, then ask again for what you still need."
    )

    class GuardError(Exception):
        """The run stops here, and says why."""

    class CutOffError(GuardError):
        pass

    class SameFailureError(GuardError):
        pass

    def was_cut(body: Mapping[str, Any]) -> bool:
        """The provider says that the model stopped because of the limit, and not because it was done."""
        return bool(body["choices"][0].get("finish_reason") == "length")

    def whole(body: Mapping[str, Any]) -> Mapping[str, Any]:
        """For a reply that is worth nothing if a part is missing."""
        if was_cut(body):
            length = len(str(body["choices"][0]["message"].get("content") or ""))
            raise CutOffError(
                f"the reply was cut off at the reply limit, after {length} characters. The same request "
                f"would be cut off again, so it is not repeated. Raise CARTOGRAPHER_MAX_TOKENS"
            )
        return body

    class Repairs:
        """Lets a model try again as long as the failure changes."""

        def __init__(self) -> None:
            self.last = ""

        def failed(self, error: Exception) -> None:
            said = str(error)
            kind = re.sub(r"\d+", "N", said) if said.startswith("not JSON") else said
            if kind == self.last:
                raise SameFailureError(f"the repair failed in the same way again: {said}") from error
            self.last = kind

    class Refusals:
        """Counts refused calls in a row, inside one reply of the model."""

        def __init__(self) -> None:
            self.row = 0
            self.reason = ""
            self.skipped = 0

        def instead(self) -> str | None:
            """What to answer in place of running the next call, if it should not be run."""
            if self.row < REFUSED_IN_A_ROW:
                return None
            self.skipped += 1
            return NOT_RUN.format(count=self.row, reason=self.reason)

        def saw(self, result: str) -> None:
            refused = result.startswith("error:")
            self.row = self.row + 1 if refused else 0
            self.reason = result.splitlines()[0][:200] if refused else ""

    def report(text: str) -> None:
        print(f"[guard] {text}", file=sys.stderr)

**What each part does:**

- `whole` is for a reply that is worth nothing if a part is missing. It stops the run and says what to raise.
- `Repairs` lets a repair go on as long as the failure changes. For broken JSON the position is left out of the comparison, because it moves a little.
- `Refusals` counts refused calls in a row, in one reply. From the ninth on, `instead` gives the answer that the call gets in place of being run.
- `REFUSED_IN_A_ROW` is 8. Yours may be different. Count first.

## Step 4 — Where they are asked

**Where:** `src/cartographer/agent.py` and `src/cartographer/mapper.py` — edits.
**Why this change exists:** a rule that nobody asks is a note.

**Add this code** in `agent.py`, in place of `explore`:

    def explore(task: str, max_turns: int = 12) -> list[Message]:
        messages: list[Message] = [
            {"role": "system", "content": EXPLORER},
            {"role": "user", "content": task},
        ]
        for number in range(1, max_turns + 1):
            body = post(messages, tools=TOOL_SCHEMAS, model=EXPLORE_MODEL)
            reply: Message = body["choices"][0]["message"]
            calls = reply.get("tool_calls") or []

            if not calls:
                messages.append(conclusion(body))
                return messages

            messages.append(
                {"role": "assistant", "content": reply.get("content") or "", "tool_calls": calls}
            )
            messages += run_calls(number, calls)
            if guards.was_cut(body):
                guards.report(f"turn {number} was cut off at the reply limit; the model is told")
                messages.append({"role": "user", "content": guards.CUT_REPLY})

        messages.append({"role": "user", "content": OUT_OF_TURNS})
        body = post(messages, tools=TOOL_SCHEMAS, tool_choice="none", model=EXPLORE_MODEL)
        messages.append(conclusion(body))
        return messages

    def conclusion(body: dict[str, Any]) -> Message:
        """What the exploration ends with. If it is not whole, it says so to whoever reads it."""
        content = str(body["choices"][0]["message"].get("content") or "")
        if guards.was_cut(body):
            guards.report("the conclusion was cut off at the reply limit; it is marked")
            content = f"{content}\n\n{guards.CUT_ANSWER}"
        return {"role": "assistant", "content": content}

    def run_calls(number: int, calls: list[dict[str, Any]]) -> list[Message]:
        """One result for each call. After many refusals in a row, the rest are answered and not run."""
        refusals = guards.Refusals()
        results: list[Message] = []
        for call in calls:
            name = call["function"]["name"]
            arguments = call["function"].get("arguments") or "{}"
            result = refusals.instead()
            if result is None:
                result = tracing.tool_call(name, arguments)
                refusals.saw(result)
                first = result.splitlines()[0] if result else "(empty)"
                print(f"turn {number:2}  {name}({arguments[:80]})", file=sys.stderr)
                print(f"         -> {first[:90]}", file=sys.stderr)
            results.append({"role": "tool", "tool_call_id": call["id"], "content": result})
        if refusals.skipped:
            guards.report(
                f"turn {number}: {refusals.skipped} calls not run, after {refusals.row} refusals"
            )
        return results

**What each part does:**

- A cut reply with tool calls is used, and the model is told.
- `conclusion` marks a last answer that was cut. The map writer will read that mark.
- `run_calls` gives one answer to each call, also to the ones that are not run. The protocol needs that.

**Add this code** in `mapper.py`, in place of `synthesise`:

    def synthesise(repository: str, digest: str, attempts: int = 3) -> RepoMap:
        messages: list[Message] = [
            {"role": "system", "content": MAP_INSTRUCTION},
            {
                "role": "user",
                "content": f"Repository: {repository}\n\nEverything that was read:\n\n{digest}",
            },
        ]
        repairs = guards.Repairs()
        for attempt in range(1, attempts + 1):
            body = guards.whole(post(messages, response_format=MAP_RESPONSE_FORMAT))
            reply = str(body["choices"][0]["message"]["content"])
            messages.append({"role": "assistant", "content": reply})
            try:
                return parse_map(reply)
            except InvalidReport as error:
                print(f"[repair {attempt}/{attempts}] {error}", file=sys.stderr)
                if attempt == attempts:
                    raise
                repairs.failed(error)
                messages.append({"role": "user", "content": REPAIR.format(error=error)})
        raise InvalidReport(f"attempts must be at least 1, got {attempts}")

Do the same in `describe_file`: make a `guards.Repairs()` before the loop, and call `failed` before the next try. In `ask`, put `guards.whole(...)` around `post(...)`. In `client.py`, give back
`agent.conclusion(body)["content"]` in both places where an answer ends.

Then add `guards.GuardError` to the lists of errors in `graph.py` and `server.py`. In `graph.py`, add `InvalidReport` too:

**Add this code:**

    REFUSALS = (
        ScanError,
        checkpoints.CheckpointError,
        revisions.RevisionError,
        spending.SpendingError,
        guards.GuardError,
        InvalidReport,
    )

**Check it:** `uv run pytest -q` passes, and `uv run mypy src` is clean.

## Step 5 — Test them on what happened

**Where:** `tests/test_guards.py` and `tests/recorded/day-24-one-reply.json` — new files.
**Why this step exists:** a made-up case tests what you imagined.

Save the calls of your worst reply as a small file: name, arguments, and `read` or the first line of the refusal. No file contents. The recorded one is
[in the repository](https://github.com/Harshavardhan17/cartographer/blob/main/tests/recorded/day-24-one-reply.json).

**Add this code** as `tests/test_guards.py`:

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

**What each part does:**

- **`test_the_reply_of_day_24_...`** plays the recorded reply. The first 30 calls worked. Eight refusals are allowed, and then nothing more is run.
- **`test_seven_refusals_in_a_row_...`** checks the healthy side of the limit.
- **`test_a_repair_that_fails_in_another_way_may_go_on`** must stay green, or the guard is too strict.
- **`..._and_the_scan_can_go_on`** stops at a cut map, and then uses `--resume`.
- The others check the marks, the message to the model, the server and the client.

**Check it:**

    uv run pytest -q

Everything passes: 439 in the recorded build, and one test is skipped until the model from Day 23 is on your disk.

## Step 6 — Run them over the healthy runs

**Where:** your saved scans.
**Why this step exists:** a guard that stops a good run is worse than none.

Give each saved reply to `Refusals`, with the results that it really got. Count the calls that would not have been run, and how many of those had worked.

**Check it:** in the recorded build, 23 explorations did not change. In the others 159 calls would not have been run, and none of them had worked.

## Step 7 — One real scan

**Where:** the repository root.
**Why this step exists:** it shows that the guards do not get in the way of this one scan. It shows no more than that.

**Run this:**

    export CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"
    export CARTOGRAPHER_MAX_TOKENS=8192
    read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k

    uv run cartographer "$CARTOGRAPHER_TARGET"

**What each part does:** at most 36 requests. It stops at the question.

**Check it:** look for lines that begin with `[guard]`. In the recorded build there were none.

## Step 8 — Write `docs/failures.md`

**Where:** `docs/failures.md` — new file.
**Why this file exists:** the next person should know which failures have a guard, and which do not.

This is the recorded build's version. Use your own failures.

**Add this code:**

    # Failures without an error

    Seven things went wrong in real scans of this project, and nothing stopped or complained. Each was found later, by reading or by counting.

    | # | Day | What happened | Why nothing said so | Guard today |
    |---|---|---|---|---|
    | 1 | 24 | Two replies in one scan were cut off in the middle | The field that says so was never read | **new:** the model is told |
    | 2 | 24 | One reply asked for 121 places past the end of files, one after the other | Each refusal was a normal answer | **new:** after 8, the rest is not run |
    | 3 | 21 | The old script put four symbols with line 0 in its map, from files it never opened | The map had the right form | yes, since Day 18: the scan goes back and reads them |
    | 4 | 22 | Three notes for the next scan said `lines None-None` | It is a valid sentence | fixed, with a test |
    | 5 | 23 | Two new search tools were offered in every request and never used | Not using a tool is allowed | **none** |
    | 6 | 16 | It marked 104 of 104 findings with high confidence | "high" is an allowed value | **none:** nothing depends on that field |
    | 7 | 27 | The meter printed `$0.0000`, and would have for any model | Zero is a number | fixed: the cost is read from the answer |

    Two of the seven still have no guard.

    - **Tools that are not used.** A trace or a count shows it. The agent cannot know that a tool would have helped.
    - **Confidence.** The model's own opinion of its work did not tell good claims from bad ones, so nothing reads it. It is still in the map.

    ## One more, which was loud and said the wrong thing

    On Days 8, 17 and 24, a map was longer than the reply limit and was cut off. That did raise an error: *not JSON*. So the program asked the model to repair its
    JSON. The model wrote the same long map again, and it was cut off again. Three times on each day. The JSON was never the problem.

    ## The three guards

    They are in `src/cartographer/guards.py`. None of them turns a failure into a success. Each one stops with a reason, or tells the model.

    **A reply that was cut off.** The provider says why a model stopped, in `finish_reason`. If it says `length`:

    - A map is refused at once. There is no repair, because the same request would be cut again. The scan is saved, and can go on with
      `--resume` after `CARTOGRAPHER_MAX_TOKENS` is raised.
    - A reply with tool calls is used, because the calls that arrived are whole or give an error of their own. The model is told that it was cut off, and to ask for less.
    - The last answer of an exploration is kept and marked. Whoever writes the map can see that something is missing.

    **A repair that fails in the same way twice.** It stops. Errors about broken JSON are compared without their position, because the position moves a little. All other errors must be
    exactly the same.

    **Refused calls in a row.** After 8 refused calls in one reply, the rest of that reply is not run. Each call still gets an answer, which says so and gives the reason of
    the last refusal. The next reply starts at zero.

    ## Where the number 8 comes from

    From 29 saved explorations with 220 replies that had tool calls. In the 23 that are not one of the two cases below, there were never more than **3** refused calls in a row
    in one reply. In the scan with the failure, there were **121**. The split scan of Day 24, where agents asked for files of others, had 17 or 18 in three of its five
    explorations. Eight is between, and nearer to the healthy side.

    Then all of them were run through the guards again, offline:

    | Saved | Result |
    |---|---|
    | 23 explorations | nothing changes |
    | the scan with 121 refusals | 113 calls are not run. All 113 had been refused |
    | the five explorations of the split scan | 46 calls are not run, in three of them. All 46 had been refused |
    | 9 cut answers of Days 8, 17 and 24 | they stop after the first answer, or after the second if `finish_reason` is missing |

    **That scan with 121 refusals made a good map in the end:** 41 names and 41 lines were right. The guard would not have stopped it. It would have told the model earlier.

    `finish_reason` was not saved with these explorations. (The request logs of Days 14 to 18 have it, and those of Day 17 say `length` three times. Corrected on Day 30.) For the older scans, a reply counts as cut off if it used the whole reply limit. The three answers of Day 8 were saved whole,
    and all say `length`.

    ## One real scan with the guards

    31 December 2026, click `8.5.0`, planned first, one run. 16 requests, 682,122 tokens in, cost 0. It stopped at the question and was not
    answered. 68 tool calls, 5 refused, never two in a row. The map has 27 symbols, all names and lines right by the
    rule of `docs/evals.md`, and scores 0.88.

    **No guard fired.** That shows only that they did not get in the way of this one scan. All 16 answers had a `finish_reason`, so the provider does send it.

    ## What they do not catch

    - A reply that is cut off by a provider that does not say so.
    - Useless calls that succeed. In the same scan of Day 24, one reply read a file in 155 small pieces.
    - A claim that is wrong.

**What each part does:** two rows of the first table say **none**. Leave such rows in.

**Check it:** each failure has a day, and you can show the file it comes from.

## Step 10 — Lint, types, tests

**Where:** the repository root — commands only.
**Why this step exists:** CI runs these on every push; run them first.

**Run this:**

    uv run ruff check . && uv run ruff format .
    uv run mypy src
    uv run pytest -q

- `uv run ruff check .` lints the project; `&& uv run ruff format .` then reformats it, only if
  the lint passed.
- `uv run mypy src` type-checks the source.
- `uv run pytest -q` runs every test.

**Check it:** all three exit without errors: ruff prints `All checks passed!`, mypy prints
`Success: no issues found`, and pytest ends with only passes. Anything else names the file and
line to fix.

## Step 11 — Commit, tag the day, merge

**Where:** the repository root — commands only.
**Why this step exists:** one branch per day, merged the same day, so the day is one diff and one
tag.

Look in `git diff main` for an `except GuardError` that goes on as if nothing happened. There should be none.

**Run this:**

    git add -A
    git commit -m "Day-28 | <your name> | Add. Three guards for failures that raise no error, with limits from saved runs"
    git tag day-28
    git checkout main
    git merge --ff-only day-28-guardrails

- `git add -A` stages every change, including the new files.
- `git commit -m "..."` records them as one commit, in the series' commit format from Day 00, Step 12; `Add` because the guards are new.
- `git tag day-28` bookmarks today's commit locally, so `git diff day-27 day-28` shows the whole
  day.
- `git checkout main` then `git merge --ff-only day-28-guardrails` moves `main` forward to
  today's branch, refusing rather than inventing a merge commit if `main` moved.

**Check it:** `git log --oneline -1` on `main` shows today's commit.

## Before you call it done

- `uv run pytest -q` green with no `OPENROUTER_API_KEY` set
- Each failure has a day, and none is invented
- The limit comes from a count, and you wrote down how many runs you counted
- You ran the guards over healthy runs, and no call that had worked was lost
- A cut map stops with the true reason, and `--resume` goes on
- You wrote down which failures still have no guard
