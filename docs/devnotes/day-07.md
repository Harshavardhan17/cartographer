# Day 07: I gave it a repo it had never seen. It found the front door

Dev notes for this day's post: [read the post](https://harshakatkam.dev/week-one-payoff-first-map).
Step numbers follow the full build guide; steps only the repository owner needs, such as publishing to GitHub, are left out. New here? Start with [how to use these notes](README.md).

---

**Today's build:** the first map, and an honest score for it

Today the week's pieces become one command: point `cartographer` at a public repository it
has never seen and get a markdown onboarding map out, plus a written review of what it got
right, what it missed, and what it invented. Ends with the first working version tagged and a named list of
weaknesses.

Two terms for today. **Synthesis** is the second phase of a run: turning everything the
explorer read into the finished map, in a separate model call. A **digest** is the plain-text
summary of the exploration that synthesis works from. And a **hallucination**, in the
primer's words, is a fluent, plausible answer the model produced without the facts to back
it.

Time: about two hours, plus however long you spend reviewing the map honestly. Do not skip
that part; it is the deliverable.

## Where you are starting from

`~/workspace/personal/cartographer` on `main`, from yesterday:

- `src/cartographer/tools.py` — `SANDBOX`, `set_sandbox`, `resolve`, `list_files`,
  `read_file`, `TOOL_SCHEMAS`, `HANDLERS`, `dispatch`, `ToolError`.
- `src/cartographer/agent.py` — `Message`, `post(messages, max_tokens, response_format,
  tools, tool_choice)`, `ask`, `prompt_tokens`, `turn`, `describe_file`,
  `explore(task, max_turns=12)`, and a `main` that takes a task string.
- `src/cartographer/records.py` — `Symbol`, `Finding`, `FileReport`, `json_object`,
  `SYMBOL_SCHEMA`, `FINDING_SCHEMA`, `REPORT_SCHEMA`, `STRUCTURED`, `RESPONSE_FORMAT`,
  `INSTRUCTION`, `REPAIR`, `strip_fences`, `require`, `one_of`, `to_symbol`, `to_finding`,
  `load_object`, `parse_report`.
- `src/cartographer/config.py`, `src/cartographer/budget.py`, `src/cartographer/repeat.py`.
- `tests/` — seven files, all offline.
- `docs/measurements.md`, `docs/sampling.md`.

The agent can explore a repository and answer a question about it in prose. It cannot
produce an artefact, and nobody has yet written down how wrong it is.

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
| `src/cartographer/records.py` | Edited (appended) | The `RepoMap` record, its schema, the synthesis instruction, and `parse_map` |
| `src/cartographer/mapper.py` | New | The product: explore a repository, flatten what was read into a digest, synthesise a map, render it as Markdown, write it to `maps/` |
| `tests/test_mapper.py` | New | Offline tests of the rendering and of the digest |
| `docs/measurements.md` | Edited | A row per end-to-end run |
| `docs/reviews/click-<sha>.md` | New | Your hand-written review of the first map: correct, missed, invented |
| `~/workspace/personal/targets/httpx` | New, outside the repo | A second target, `encode/httpx` pinned to 0.28.1, that the agent was never tuned on |

## Commands and tools today

| Command | What it does |
|---|---|
| `echo "$CARTOGRAPHER_TARGET"` | Readiness check, part one: prints the target's path |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Readiness check, part two: prints the target's commit |
| `cd ~/workspace/personal/cartographer` | Moves to the repo root |
| `git checkout main` | Switches to the main branch |
| `git checkout -b day-07-first-map` | Creates today's branch and switches to it |
| `git branch --show-current` | Prints the branch you are on |
| `uv run python -c "from cartographer.records import MAP_SCHEMA; ..."` | Prints the map schema's required fields |
| `uv run python -c "import cartographer.mapper"` | Imports the new module, proving it has no errors |
| `uv run python -m cartographer.mapper` | With no repository named, prints the usage line and makes no request |
| `uv run mypy src` | Type-checks the package |
| `uv run pytest -q` | Runs every test |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Prints the target's commit, to name the review file after |
| `uv run python -m cartographer.mapper "$CARTOGRAPHER_TARGET"` | Explores click, synthesises the map, prints it and writes it to `maps/` |
| `git clone --branch 0.28.1 --depth 1 https://github.com/encode/httpx ~/workspace/personal/targets/httpx` | Downloads httpx at the pinned 0.28.1 release, latest commit only |
| `git -C ~/workspace/personal/targets/httpx rev-parse HEAD` | Prints httpx's commit, which must be `26d48e06...` |
| `uv run python -m cartographer.mapper ~/workspace/personal/targets/httpx` | Maps the second repository |
| `mkdir -p docs/reviews` | Creates the folder for your written reviews |
| `uv run ruff check . && uv run ruff format .` | Lints, then formats every file |
| `git add -A` | Stages every new and changed file |
| `git commit -m "..."` | Records today's work as one commit |
| `git checkout main` | Switches back to the main branch |
| `git merge day-07-first-map` | Brings today's branch onto `main` |
| `git tag day-07` | Bookmarks the finished day |
| `git log --oneline -3` | Shows the last three commits |
| `git tag -l` | Lists every tag, to confirm `day-00` through `day-07` |
| `git log --oneline --first-parent main \| head -8` | Shows the week's history, one line per day |
| `git status --short` | Confirms `maps/` is ignored |

New tools today: none

## Step 1 — Start a branch for today

**Where:** the repo root, `~/workspace/personal/cartographer`.
**Why this step exists:** one branch per day, merged the same day.

**Run this:**

    cd ~/workspace/personal/cartographer
    git checkout main
    git checkout -b day-07-first-map

**What each part does:** `cd` moves to the repo root; `git checkout main` switches to the
main branch, which holds every finished day; `git checkout -b day-07-first-map` creates today's
branch from it and switches to it (`-b` is "create, then switch").

**Check it:** `git branch --show-current` prints `day-07-first-map`.

## Step 2 — Extend `src/cartographer/records.py` with the map

**Where:** `src/cartographer/records.py` — edit to an existing file. Append to the end of the
file, after `parse_report`.
**Why this change exists:** append to the file. The schema helpers from the
structured-records day pay off here: the map reuses `SYMBOL_SCHEMA` and `FINDING_SCHEMA`
unchanged, so a `Symbol` means the same thing in a file report and in a map.

**Add this code:**

    @dataclass
    class RepoMap:
        repository: str
        entry_points: list[str]
        key_symbols: list[Symbol]
        data_flow: list[str]
        first_change: str
        findings: list[Finding]

    MAP_SCHEMA = json_object(
        {
            "repository": {"type": "string"},
            "entry_points": {"type": "array", "items": {"type": "string"}},
            "key_symbols": {"type": "array", "items": SYMBOL_SCHEMA},
            "data_flow": {"type": "array", "items": {"type": "string"}},
            "first_change": {"type": "string"},
            "findings": {"type": "array", "items": FINDING_SCHEMA},
        }
    )

    MAP_RESPONSE_FORMAT: dict[str, Any] | None = (
        {
            "type": "json_schema",
            "json_schema": {"name": "repo_map", "strict": True, "schema": MAP_SCHEMA},
        }
        if STRUCTURED
        else None
    )

    MAP_INSTRUCTION = """You are writing the onboarding map for a repository, from notes
    someone else took while reading it.

    You did not read the repository yourself. Everything you are given below is a tool
    call and what that call returned. Use nothing else. Where the notes do not establish
    something, record it as a finding with low confidence rather than filling the gap.

    Return one JSON object with exactly these keys, and nothing else:

    "repository": the name you were given.
    "entry_points": paths a newcomer should open first, most important first.
    "key_symbols": the definitions that carry the weight. Each has name, kind (module,
    class, function, constant or entrypoint), file, line (a number that appears in the
    notes), and role.
    "data_flow": ordered steps describing how input reaches the work, one sentence each.
    "first_change": where a newcomer's first change would most likely go, and why.
    "findings": claim, evidence (name the file and line the notes showed you), and
    confidence, which is "high" only when the notes contain the line you are citing.
    """

    def to_strings(items: list[Any], field: str) -> list[str]:
        strings: list[str] = []
        for item in items:
            if not isinstance(item, str):
                raise InvalidReport(
                    f"every entry in {field!r} must be a string, got {type(item).__name__}"
                )
            strings.append(item)
        return strings

    def parse_map(text: str) -> RepoMap:
        payload = load_object(text)
        return RepoMap(
            repository=require(payload, "repository", str),
            entry_points=to_strings(require(payload, "entry_points", list), "entry_points"),
            key_symbols=[to_symbol(item) for item in require(payload, "key_symbols", list)],
            data_flow=to_strings(require(payload, "data_flow", list), "data_flow"),
            first_change=require(payload, "first_change", str),
            findings=[to_finding(item) for item in require(payload, "findings", list)],
        )

**What each part does:**

*`RepoMap`.* The finished product as a record, one field per thing the README promised:
`repository` (its name), `entry_points` (paths to open first), `key_symbols` (the
definitions that carry the weight, as `Symbol` records), `data_flow` (ordered steps from
input to work), `first_change` (where a newcomer's first edit goes) and `findings` (claims
with evidence and confidence, as `Finding` records).

*`MAP_SCHEMA`.* The JSON Schema for that record, built with the same `json_object` helper,
so every field is required and nothing extra is allowed. An array of plain strings is
`{"type": "array", "items": {"type": "string"}}`; the symbol and finding arrays reuse the
existing schemas.

*`MAP_RESPONSE_FORMAT`.* The `response_format` value for the synthesis request, built
exactly like `RESPONSE_FORMAT`, under the name `repo_map`, and switched off by the same
`CARTOGRAPHER_STRUCTURED=0`.

*`MAP_INSTRUCTION`.* The system message for synthesis.

- The first paragraph frames the job: write the map from someone else's notes.
- The second is the one that matters most. It tells the model it did not read the
  repository, that the notes are tool calls and their results, to use nothing else, and to
  turn a gap into a low-confidence finding instead of filling it.
- The rest names each key and what goes in it. Two lines tighten the evidence rule: a
  symbol's `line` must be a number that appears in the notes, and `high` confidence is
  allowed only when the notes contain the cited line.

*`to_strings(items, field)`.* Checks that every element of a list is a string and returns
them as a typed list, or raises an error naming the field and the type that arrived.

*`parse_map(text)`.* The map's equivalent of `parse_report`: load the JSON object, then build
a `RepoMap` field by field with `require`, `to_strings`, `to_symbol` and `to_finding`, so
every error message is one the model can act on during repair.

`to_strings` raises rather than coercing with `str(item)`. A model that returns
`{"path": "src/app.py"}` where a string was asked for has misunderstood the contract, and
coercing it to `"{'path': 'src/app.py'}"` hides that until it reaches the rendered map.

**Check it:** `uv run python -c "from cartographer.records import MAP_SCHEMA; print(MAP_SCHEMA['required'])"`
prints the six field names.

## Step 3 — Start `src/cartographer/mapper.py`

**Where:** `src/cartographer/mapper.py` — new file. Steps 3 to 5 build it in order.
**Why this file exists:** new module, and the shape of the whole product. Note the name:
`map.py` would shadow the builtin every time you imported it, and this file survives the
rest of the series.

**Add this code:**

    import json
    import pathlib
    import sys
    from dataclasses import asdict

    from cartographer import tools
    from cartographer.agent import Message, explore, post
    from cartographer.budget import METER, measure
    from cartographer.config import SAMPLING
    from cartographer.records import (
        MAP_INSTRUCTION,
        MAP_RESPONSE_FORMAT,
        REPAIR,
        InvalidReport,
        RepoMap,
        parse_map,
    )

    MAPS = pathlib.Path("maps")

    TASK = """Map this repository for someone who has never seen it and has to make a
    change in it this week.

    Find the entry points, the handful of files that carry the weight, how data moves
    from an entry point to the work, and where a first change would most likely go.
    Read enough to be specific about paths and line numbers.
    """

**What each part does:**

*Imports.* `json` and `asdict` save the map as JSON; `pathlib` and `sys` handle paths and
the command line. `tools` is imported as a module (not just names from it) because the
mapper calls `tools.set_sandbox`, which changes a variable inside that module. From the
earlier days: the `Message` type, the `explore` loop and `post`; the meter and `measure`;
the config; and the map's instruction, response format, repair prompt, exception, record
type and parser.

*`MAPS`.* The output folder, ignored by git since the first commit.

*`TASK`.* The user message that starts exploration. It names the reader (someone who must
make a change this week), the four things to find, which match the map's fields, and asks
for specific paths and line numbers, which are what make claims checkable.

**Check it:** `uv run python -c "import cartographer.mapper"` runs silently.

## Step 4 — Add the digest and the synthesis call

**Where:** `src/cartographer/mapper.py` — edit; add at the bottom.
**Why this change exists:** then the piece that makes the day work — exploration and
synthesis are **two separate calls**, not one.

**Add this code:**

    def evidence(messages: list[Message]) -> str:
        lines: list[str] = []
        pending: dict[str, str] = {}
        for message in messages:
            if message["role"] == "assistant":
                for call in message.get("tool_calls") or []:
                    name = call["function"]["name"]
                    arguments = call["function"].get("arguments") or "{}"
                    pending[call["id"]] = f"{name}({arguments})"
            elif message["role"] == "tool":
                lines.append(f"--- {pending.get(message['tool_call_id'], 'tool result')} ---")
                lines.append(str(message["content"]))
        summary = str(messages[-1].get("content") or "") if messages else ""
        if summary:
            lines.append("--- what the explorer concluded ---")
            lines.append(summary)
        return "\n".join(lines)

    def synthesise(repository: str, digest: str, attempts: int = 3) -> RepoMap:
        messages: list[Message] = [
            {"role": "system", "content": MAP_INSTRUCTION},
            {
                "role": "user",
                "content": f"Repository: {repository}\n\nEverything that was read:\n\n{digest}",
            },
        ]
        for attempt in range(1, attempts + 1):
            body = post(messages, response_format=MAP_RESPONSE_FORMAT)
            reply = str(body["choices"][0]["message"]["content"])
            messages.append({"role": "assistant", "content": reply})
            try:
                return parse_map(reply)
            except InvalidReport as error:
                print(f"[repair {attempt}/{attempts}] {error}", file=sys.stderr)
                if attempt == attempts:
                    raise
                messages.append({"role": "user", "content": REPAIR.format(error=error)})
        raise InvalidReport(f"attempts must be at least 1, got {attempts}")

**What each part does:**

*`evidence(messages)`.* Flattens the explorer's transcript into the digest: one string of
tool calls and what they returned.

- `lines` collects the output; `pending` maps each call id to a readable label such as
  `read_file({"path": "setup.py"})`.
- For an `assistant` message, every tool call it issued is recorded in `pending` under its
  id. `message.get("tool_calls") or []` copes with messages that have none, and
  `.get("arguments") or "{}"` copes with a call that arrived with no argument string, the
  same guard the explore loop uses.
- For a `tool` message, a header line is written using the label of the call with the same
  id (or `tool result` if the id is unknown), followed by the result itself.
- `system` and `user` messages match neither branch, so the brief and the task are left
  out on purpose.
- The last message is the explorer's final answer. If it has text, it is appended under its
  own heading.
- The lines are joined with line breaks into one string.

*`synthesise(repository, digest, attempts=3)`.* One model call that turns the digest into a
`RepoMap`, with the same repair loop as `describe_file`.

- `messages` is a fresh, two-message conversation: the map instruction as system message,
  and a user message holding the repository name and the digest.
- Each attempt calls `post` with the map's response format and **no tools**, takes the text,
  and appends it as an assistant message, so a rejected answer stays in view.
- `parse_map(reply)` returns the map if it validates.
- On `InvalidReport`, it logs the attempt, gives up on the last one, and otherwise appends
  the repair prompt as the next user message and tries again.
- The final `raise` covers `attempts=0`, as before.

Why two calls instead of asking the exploring model to finish with a schema-shaped answer:

- A run that explores well and then emits bad JSON is a different failure from a run that
  explores badly. Split them and the stderr tells you which one you had.
- The synthesis call carries no `tools`, so nothing in it can trigger another tool round and
  restart the exploration you were trying to end.
- `evidence` flattens the transcript into text, so the synthesis request contains no
  `tool_calls` or `tool` messages at all. That sidesteps the whole class of "history
  references tools that are not declared in this request" errors.

The cost is that the digest is long. That is a real tradeoff and the post should say so —
it is also the thing that makes tool descriptions worth rewriting next week.

## Step 5 — Add rendering, `map_repo` and `main`

**Where:** `src/cartographer/mapper.py` — edit; add at the bottom. This completes the file.
**Why this change exists:** the record has to become something a person reads, and the
whole flow needs a command.

**Add this code:**

    def render(repo_map: RepoMap) -> str:
        lines = [f"# {repo_map.repository}", "", "## Entry points", ""]
        lines += [f"- `{entry}`" for entry in repo_map.entry_points] or ["- none identified"]
        lines += ["", "## The files that carry the weight", ""]
        lines += [
            f"- `{found.file}:{found.line}` **{found.name}** ({found.kind}) - {found.role}"
            for found in repo_map.key_symbols
        ] or ["- none identified"]
        lines += ["", "## How data moves", ""]
        lines += [f"{index}. {step}" for index, step in enumerate(repo_map.data_flow, start=1)] or [
            "1. not established"
        ]
        lines += ["", "## Where a first change goes", "", repo_map.first_change]
        lines += ["", "## Claims, and what they rest on", ""]
        for finding in repo_map.findings:
            flag = "" if finding.confidence == "high" else " *(low confidence)*"
            lines.append(f"- {finding.claim}{flag}")
            lines.append(f"  - evidence: {finding.evidence}")
        return "\n".join(lines) + "\n"

    def map_repo(root: pathlib.Path, max_turns: int = 14) -> RepoMap:
        tools.set_sandbox(root)
        return synthesise(root.name, evidence(explore(TASK, max_turns=max_turns)))

    def main() -> None:
        if len(sys.argv) != 2:
            sys.exit("usage: python -m cartographer.mapper REPO_ROOT")
        root = pathlib.Path(sys.argv[1]).resolve()
        if not root.is_dir():
            sys.exit(f"{root} is not a directory")

        files, characters = measure(root)
        print(f"repository {root}", file=sys.stderr)
        print(f"size       {files} source files, {characters} characters", file=sys.stderr)
        print(f"config     {SAMPLING}", file=sys.stderr)

        repo_map = map_repo(root)
        markdown = render(repo_map)

        MAPS.mkdir(exist_ok=True)
        MAPS.joinpath(f"{root.name}.md").write_text(markdown)
        MAPS.joinpath(f"{root.name}.json").write_text(json.dumps(asdict(repo_map), indent=2))

        print(markdown)
        print(f"wrote maps/{root.name}.md", file=sys.stderr)
        print(f"[meter] {METER}", file=sys.stderr)

    if __name__ == "__main__":
        main()

**What each part does:**

*`render(repo_map)`.* Builds the Markdown map as a list of lines, then joins them.

- The first line is the repository name as a top-level heading, then a blank line and the
  "Entry points" heading.
- Each entry point becomes a bullet with the path in backticks (code formatting). The
  `[...] or ["- none identified"]` pattern uses the fact that an empty list is falsy: if
  there are no entry points, the fallback line is used instead, so no section is ever
  silently empty.
- Each key symbol becomes one bullet: the location as `file:line` in backticks first,
  because that is what a reader looks up, then the name in bold, the kind in brackets, and
  the role.
- Data-flow steps become a numbered list (`enumerate(..., start=1)` counts from 1), with
  "not established" as the fallback.
- The first-change paragraph goes in as is.
- Each finding becomes a bullet; anything not `high` gets an italic "(low confidence)" flag;
  its evidence goes on an indented bullet underneath.
- The trailing `+ "\n"` ends the file with a line break, as text files should.

*`map_repo(root, max_turns=14)`.* The product in two lines: point the tools at the
repository, then explore, flatten and synthesise. It allows two more turns than `explore`'s
default, because mapping a whole repository needs more reading than answering one question.

*`main()`.*

- Exactly one argument, the repository folder, resolved to an absolute path and checked to
  be a folder.
- `measure(root)` sizes the repository first, and three lines on stderr record the
  repository, its size and the sampling config.
- `map_repo` produces the record and `render` the Markdown.
- Both are written to `maps/`: `<name>.md` for people and `<name>.json` (via `asdict`) for
  programs.
- The Markdown goes to stdout; where it was written and the meter go to stderr.

`map_repo` is the function the rest of the series builds on, which is why it takes a root
and returns a `RepoMap` rather than printing. `main` is a thin shell around it: measuring,
rendering and writing. Printing the size next to the meter is the point of the whole week —
the repository is that many characters, and the run spent this many tokens, and the gap
between them is the reason the agent chooses what to read.

`maps/` has been in `.gitignore` since the first commit. The generated maps stay out of the
repo; the review you write about them goes in.

**Check it:** `uv run python -m cartographer.mapper` prints the usage line without making a
request, and `uv run mypy src` is clean.

## Step 6 — Write `tests/test_mapper.py`

**Where:** `tests/test_mapper.py` — new file.
**Why this file exists:** the map comes from a model and cannot be unit tested, but its
rendering and the digest it is built from can.

**Add this code:**

    from cartographer import mapper
    from cartographer.records import Finding, RepoMap, Symbol

    SAMPLE = RepoMap(
        repository="click",
        entry_points=["src/click/core.py", "src/click/decorators.py"],
        key_symbols=[
            Symbol(
                name="BaseCommand",
                kind="class",
                file="src/click/core.py",
                line=190,
                role="the unit every command decorator eventually produces",
            )
        ],
        data_flow=["argv arrives", "a Context is built", "the callback runs"],
        first_change="add a ParamType subclass in src/click/types.py",
        findings=[
            Finding(
                claim="core.py holds the command model",
                evidence="src/click/core.py:190",
                confidence="high",
            ),
            Finding(
                claim="plugins load lazily",
                evidence="not shown in the notes",
                confidence="low",
            ),
        ],
    )

    def test_render_places_every_entry_point_and_symbol_in_the_map() -> None:
        rendered = mapper.render(SAMPLE)

        assert "- `src/click/core.py`" in rendered
        assert "- `src/click/decorators.py`" in rendered
        assert "`src/click/core.py:190` **BaseCommand** (class)" in rendered
        assert "3. the callback runs" in rendered

    def test_render_flags_low_confidence_and_only_low_confidence() -> None:
        rendered = mapper.render(SAMPLE)

        assert rendered.count("*(low confidence)*") == 1
        assert "plugins load lazily *(low confidence)*" in rendered
        assert "core.py holds the command model\n" in rendered

    def test_render_survives_a_map_with_nothing_in_it() -> None:
        empty = RepoMap(
            repository="empty",
            entry_points=[],
            key_symbols=[],
            data_flow=[],
            first_change="unknown",
            findings=[],
        )

        rendered = mapper.render(empty)

        assert "- none identified" in rendered
        assert "1. not established" in rendered

    def test_evidence_pairs_each_result_with_the_call_that_produced_it() -> None:
        messages = [
            {"role": "system", "content": "explore"},
            {"role": "user", "content": "map this"},
            {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "id": "call_1",
                        "type": "function",
                        "function": {"name": "read_file", "arguments": '{"path": "setup.py"}'},
                    }
                ],
            },
            {"role": "tool", "tool_call_id": "call_1", "content": "    1  import setuptools"},
            {"role": "assistant", "content": "setup.py is the packaging entry point"},
        ]

        digest = mapper.evidence(messages)

        assert '--- read_file({"path": "setup.py"}) ---' in digest
        assert "    1  import setuptools" in digest
        assert "what the explorer concluded" in digest
        assert "map this" not in digest

**What each part does:**

*`SAMPLE`.* A hand-built `RepoMap` with two entry points, one symbol, three data-flow steps,
and one high- and one low-confidence finding. It is test data, not a claim about the real
repository: click 8.5.0 has `Command` at `core.py:959`, and `BaseCommand` only as a deprecated
alias.

*Entry points and symbols.* Each entry point appears as a bullet, the symbol appears as
`file:line`, bold name and kind, and the third data-flow step is numbered 3.

*Confidence flags.* Exactly one flag, on the low-confidence claim. The third assertion
checks the high-confidence claim's line ends straight after the claim (`\n`), with no
flag.

*An empty map.* Every list empty: the fallbacks must appear instead of empty sections.

*The digest.* A small transcript: system, user task, an assistant tool call, its result, and
a final answer. The digest must contain the call's label as a header, the result, and the
conclusion heading, and must not contain the task.

The last assertion is the one that matters. The digest carries **what the tools returned**,
not what the model was told to do. The only other thing in it is the explorer's own final
answer, under a heading that says so. So a claim in the map traces back either to bytes that
came off disk or to a conclusion the digest labels as the explorer's, never to the task.
Drop that property and "evidence" in the rendered map becomes decoration.

**Check it:**

    uv run pytest -q

`33 passed`: yesterday's twenty-nine plus these four.

## Step 7 — Run it against a repository it has never seen

**Where:** the repo root, with `OPENROUTER_API_KEY` set.
**Why this step exists:** run the whole agent against the target and record the commit,
because a map of a moving branch cannot be reviewed twice. The target, click 8.5.0, was
cloned on Day 00 and pinned; there is nothing to clone for it today.

**Run this:**

    git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD
    uv run python -m cartographer.mapper "$CARTOGRAPHER_TARGET"

**What each part does:**

- `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` prints the target's SHA,
  `8b19813f2bfca99f1018a587a8cf54fc959f2e5d`. Copy it down: the review file in Step 8 is
  named after it.
- `uv run python -m cartographer.mapper "$CARTOGRAPHER_TARGET"` explores the target, then
  writes and prints its map. The quotes keep the path in one piece.

**Check it:** this is what a real run printed on stderr on 31 December 2026, shortened
(`...` marks lines left out):

    repository /Users/you/workspace/personal/targets/click
    size       142 source files, 1239879 characters
    config     temperature=0.0 top_p=1.0 max_tokens=2048 seed=unset reasoning=off
    ...
    turn  2  read_file({"path":"src/click/__init__.py"})
             -> src/click/__init__.py lines 1-144 of 144
    ...
    turn  3  read_file({"path":"src/click/core.py","start":1,"end":120})
             -> src/click/core.py lines 1-120 of 3799
    ...
    turn 13  read_file({"path":"src/click/_compat.py","start":1,"end":60})
             -> src/click/_compat.py lines 1-60 of 590
    wrote maps/click.md
    [meter] 15 calls  in 686761  out 5326  $0.0000

Thirteen turns of tool calls, a fourteenth request that answered instead of calling a tool,
and one synthesis request: fifteen calls. And on stdout, the map itself, also shortened:

    # click

    ## Entry points

    - `src/click/__init__.py`
    - `src/click/core.py`
    ...

    ## The files that carry the weight

    - `src/click/core.py:959` **Command** (class) - Core class representing a single command; holds callback, params, and implements main()/invoke().
    - `src/click/core.py:1484` **Command.main** (function) - Runtime entry point: reads sys.argv, builds context, parses args, invokes callback, handles exceptions and exit codes.
    - `src/click/utils.py:52` **click.echo** (function) - Prints to stdout/stderr with ANSI styling support; used in virtually every example.
    ...

    ## Claims, and what they rest on

    - The public API is re-exported from src/click/__init__.py
      - evidence: src/click/__init__.py lines 10-73 import Command, Group, option, argument, echo, and many other symbols from submodules
    ...

Your turns, symbols and line numbers can differ, and checking them against the real source is
Step 8's job. Two of the three symbol lines above are right. `echo` is not at `utils.py:52`; it is
at line 252, and the run only ever read lines 1 to 80 of that file.

Then run it against a second repository, one the agent was never tuned on, so the review
has more than one data point. This one is new today, so you clone it, once, next to the
target and pinned the same way: `encode/httpx`, the HTTP client cartographer itself uses,
at release `0.28.1`.

    git clone --branch 0.28.1 --depth 1 https://github.com/encode/httpx ~/workspace/personal/targets/httpx
    git -C ~/workspace/personal/targets/httpx rev-parse HEAD     # must print 26d48e0634e6ee9cdc0533996db289ce4b430177
    uv run python -m cartographer.mapper ~/workspace/personal/targets/httpx

- `git clone --branch 0.28.1 --depth 1 <url> <folder>` checks out only the commit tagged
  `0.28.1`, into `~/workspace/personal/targets/` beside click: outside the cartographer
  repository so it is never committed, and outside `/tmp` so a reboot does not delete it.
  Pinned for the same reason click is: a second data point is only useful if it holds still.
- `git -C ... rev-parse HEAD` prints its SHA, which must be
  `26d48e0634e6ee9cdc0533996db289ce4b430177`. Anything else means a different version is in
  that folder: delete it with `rm -rf ~/workspace/personal/targets/httpx` and clone again.
  `destination path ... already exists` means you cloned it before; just check the SHA.
- The last line maps it. httpx gets no variable of its own; later days that use it refer to
  it by this full path.

This run can fail, and the failure is worth recognising. Every reply is capped at 2048 output
tokens (`max_tokens` in the config line), and a long map does not fit. My httpx run, limited to
six turns to save free requests, explored without trouble and then printed this twice:

    [repair 1/3] not JSON: Unterminated string starting at: line 1 column 6695 (char 6694)
    [repair 2/3] not JSON: Unterminated string starting at: line 1 column 6695 (char 6694)

The object was cut off by the cap, and at temperature 0 the repair prompt produced the same
cut-off object again. I stopped it there, so there is no httpx map to review. The same cap can cut the
explorer's final answer short with no message at all, as it did on click. If you see this,
record the run as failed: it is a limitation of today's version, not a mistake in your code.
Putting `CARTOGRAPHER_MAX_TOKENS=4096` in front of the command raises the cap; I have not tested
whether that is enough for httpx.

Then record both runs. The table in `docs/measurements.md` from the token-budget day has
columns for size only, so add a second section at the bottom of that file for whole runs.

**Add this code:**

    ## End-to-end runs

    | repo | commit | model | characters | calls | tokens in | tokens out | turns used |
    |---|---|---|---|---|---|---|---|
    |  |  |  |  |  |  |  |  |

**What each part does:** one row per mapper run. `characters` comes from the `size` line the
run printed, `calls`, `tokens in` and `tokens out` from its `[meter]` line, and `turns used`
from counting its `turn` lines. `model` is the value of `CARTOGRAPHER_MODEL`, because the
same repository costs a different number of tokens on a different model. Those are the
first end-to-end numbers the project has.

## Step 8 — Score it honestly in `docs/reviews/click-<sha>.md`

**Where:** `docs/reviews/click-<sha>.md` — new file; replace `<sha>` with the commit you
recorded (the first seven characters are enough).
**Why this file exists:** this file is the actual deliverable of week one. Open the map next
to the real repository and go line by line. Three buckets, no rounding up.

**Run this:**

    mkdir -p docs/reviews

That creates the folder; `-p` makes it safe if it already exists.

`docs/reviews/click-<sha>.md`:

**Add this code:**

    # Review: click at <sha>

    Model: <CARTOGRAPHER_MODEL>
    Config: <the config line the run printed>
    Cost: <the meter line the run printed>
    Turns used: <n> of 14

    ## Correct

    - <claim it made, and the file and line that confirms it>

    ## Missed

    - <something a newcomer needs that the map does not contain>

    ## Invented

    - <a claim that is not supported by anything it read, and what it should have said>

    ## Verdict

    <One paragraph. Would this have saved a newcomer time, or cost them time by being
    confidently wrong in a way they would not catch?>

**What each part does:**

- The header block records everything needed to reproduce the run: the model, the config
  line, the meter line, and how many of the 14 turns were used (count the `turn` lines on
  stderr).
- **Correct**: claims you confirmed yourself, each with the file and line.
- **Missed**: what a newcomer needs that the map lacks.
- **Invented**: claims nothing the run read supports, and what an honest map would have
  said instead.
- **Verdict**: one paragraph on whether the map helps or misleads.

Two rules for filling it in. Every "correct" entry needs a file and line you checked
yourself — a claim you did not verify goes under "invented" until you have. And an
invention counts even when the claim happens to be true, if nothing the agent read supports
it; a lucky guess is still a guess, and the eval work later in the series exists precisely
because you cannot tell the difference from the output.

Write one review per repository you mapped. A run that produced no map gets a row in
`docs/measurements.md` and no review.

**Check it:** every bullet placeholder replaced, and at least one entry under "Invented".

## Step 10 — Lint, types, tests

**Where:** the repo root.
**Why this step exists:** run what CI runs.

**Run this:**

    uv run ruff check . && uv run ruff format .
    uv run mypy src
    uv run pytest -q

**What each part does:** lint and format, type-check, run all thirty-three tests.

**Check it:** all three clean.

## Step 11 — Commit, merge and tag the day

**Where:** the repo root.
**Why this step exists:** the end of week one, and the end of the first working version.

**Run this:**

    git add -A
    git commit -m "Day-07 | <your name> | Add. First onboarding map end to end"

Then bring the day onto your local `main` and tag it:

    git checkout main
    git merge day-07-first-map
    git tag day-07

**What each part does:**

- `git add -A` stages every new and changed file; anything `.gitignore` lists is skipped.
- `git commit -m "..."` records them as one commit, in the series' commit format from Day 00, Step 12; `Add` because the map is new.
- `git checkout main` switches back to the main branch.
- `git merge day-07-first-map` brings today's commit onto `main`. Because `main` has not moved since
  you branched, git simply moves `main` forward to your commit (a **fast-forward**), with no
  extra merge commit. If `main` already contains the branch, it prints `Already up to date.`
  and changes nothing.
- `git tag day-07` puts a local bookmark on the finished day, so `git diff day-06 day-07`
  shows exactly what today changed.

**Check it:** `git log --oneline -3` shows today's commit at the top, on `main`, with
`tag: day-07` beside it.

## Before you call it done

- `uv run python -m cartographer.mapper "$CARTOGRAPHER_TARGET"` writes `maps/click.md` and prints it
- The map names at least one entry point that is genuinely the entry point
- `docs/reviews/` has a file per repository that produced a map, with all three buckets filled in and
  at least one entry under "invented" — if that bucket is empty, you were not looking
- `docs/measurements.md` has a row per run with the commit SHA
- `uv run pytest -q` green; `uv run mypy src` clean
- `git status --short` does not mention `maps/`
- `git tag -l` shows `day-00` through `day-07`
- `git log --oneline --first-parent main | head -8` reads as eight deliberate days, not eight "wip" commits
- You can name the weakness the next week attacks first, and say why it is the biggest one

`--first-parent` follows only `main`'s own line of history, so each day shows up as one
line: the day's commit if you merged locally, or the merge commit if you merged on GitHub.
