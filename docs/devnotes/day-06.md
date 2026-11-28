# Day 06: Tool calling, hand-rolled: what the API actually sends

Dev notes for this day's post: [read the post](https://harshakatkam.dev/tool-calling-hand-rolled).
Step numbers follow the full build guide; steps only the repository owner needs, such as publishing to GitHub, are left out. New here? Start with [how to use these notes](README.md).

---

**Today's build:** tool calling, hand-rolled

Today the model stops being handed files and starts asking for them. Two tools —
`list_files` and `read_file` — a sandbox that decides what is reachable, a bounded loop, and
every failure mode returned to the model as a message it can recover from rather than an
exception that kills the run.

The terms, in the primer's words. **Tool calling** does not let the model act; it lets the
model ask your code to act. You send a description of each tool with the request; instead
of answering, the model may reply with a **tool call**: a tool name and arguments. Your
code runs the tool and sends the result back as a message. An **agent** is the **loop**
around that: ask, run any requested tool, send the result back, repeat until it answers. A
**sandbox** is the boundary in your code that decides which files a tool can reach at all.

Time: about two hours.

## Where you are starting from

`~/workspace/personal/cartographer` on `main`, from yesterday:

- `src/cartographer/config.py` — `Sampling`, `SAMPLING`, `from_environment`.
- `src/cartographer/agent.py` — `post(messages, max_tokens=None, response_format=None)`
  which merges `SAMPLING.payload()` then applies explicit overrides, plus `ask`,
  `prompt_tokens`, `turn`, `describe_file`, and a `main` that takes file paths.
- `src/cartographer/records.py` — the schema, the validator, the repair prompt.
- `src/cartographer/repeat.py` — `symbol_names`, `agreement`.
- `src/cartographer/budget.py` — `SOURCE_SUFFIXES`, `SKIP_DIRECTORIES`, `measure`, `METER`.
- `tests/` — `test_package.py`, `test_agent.py`, `test_budget.py`, `test_records.py`,
  `test_config.py`, `test_repeat.py`.
- `docs/measurements.md`, `docs/sampling.md`.

You still type the paths. That is fine for six files and useless for a repository, and it
means the agent has never once decided what to look at.

No new dependencies today. `pyproject.toml` is untouched.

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
| `src/cartographer/tools.py` | New | The two tools, the sandbox that limits what they can reach, the schemas that describe them to the model, and the dispatcher that runs a tool call safely |
| `src/cartographer/agent.py` | Edited | A wider message type, the explorer prompts, tool fields in `post`, the `explore` loop, and a `main` that takes a task instead of file paths |
| `tests/test_tools.py` | New | Offline tests of the tools, the sandbox and every dispatcher failure mode |
| `tests/test_agent.py` | Edited (appended) | Two offline tests of the loop's wire protocol and its turn limit |

## Commands and tools today

| Command | What it does |
|---|---|
| `echo "$CARTOGRAPHER_TARGET"` | Readiness check, part one: prints the target's path |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Readiness check, part two: prints the target's commit |
| `cd ~/workspace/personal/cartographer` | Moves to the repo root |
| `git checkout main` | Switches to the main branch |
| `git checkout -b day-06-tool-calling` | Creates today's branch and switches to it |
| `git branch --show-current` | Prints the branch you are on |
| `uv run python -c "from cartographer import tools; print(tools.resolve(...))"` | Resolves one path through the sandbox, then tries one that escapes it |
| `uv run python -c "from cartographer import tools; print(tools.read_file(...))"` | Reads a numbered slice of `pyproject.toml` through the tool |
| `uv run python -c "from cartographer.tools import TOOL_SCHEMAS; ..."` | Prints the names of the tools the model will be offered |
| `uv run python -c "from cartographer.tools import dispatch; ..."` | Sends the dispatcher an invented tool name, to see the error it returns |
| `grep -n "dict\[str, str\]" src/cartographer/agent.py` | Finds any message annotation the `Message` change missed |
| `uv run mypy src` | Type-checks the package |
| `uv run pytest tests/test_tools.py -q` | Runs only the tool tests |
| `uv run pytest -q` | Runs every test |
| `uv run python -m cartographer.agent "which file is the entry point..."` | Runs the agent loop on this repository: the model chooses what to read |
| `python3 -m json.tool transcript.json \| head -60` | Pretty-prints the start of the saved wire exchange |
| `CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET" uv run python -m cartographer.agent "what are the entry points"` | Runs the loop with the sandbox pointed at the target, click |
| `uv run python -c "from cartographer.tools import dispatch; print(dispatch('read_file', ...))"` | Asks the tool for `/etc/passwd` directly, to confirm the sandbox refuses |
| `uv run ruff check . && uv run ruff format .` | Lints, then formats every file |
| `git add -A` | Stages every new and changed file |
| `git commit -m "..."` | Records today's work as one commit |
| `git checkout main` | Switches back to the main branch |
| `git merge day-06-tool-calling` | Brings today's branch onto `main` |
| `git tag day-06` | Bookmarks the finished day |
| `git log --oneline -3` | Shows the last three commits |
| `git status --short` | Confirms `transcript.json` is ignored |

New tools today: [json.tool](TOOLS.md#json-tool)

## Step 1 — Start a branch for today

**Where:** the repo root, `~/workspace/personal/cartographer`.
**Why this step exists:** one branch per day, merged the same day.

**Run this:**

    cd ~/workspace/personal/cartographer
    git checkout main
    git checkout -b day-06-tool-calling

**What each part does:** `cd` moves to the repo root; `git checkout main` switches to the
main branch, which holds every finished day; `git checkout -b day-06-tool-calling` creates today's
branch from it and switches to it (`-b` is "create, then switch").

**Check it:** `git branch --show-current` prints `day-06-tool-calling`.

## Step 2 — Start `src/cartographer/tools.py` with the sandbox

**Where:** `src/cartographer/tools.py` — new file. Steps 2 to 5 build it in order, each
adding to the bottom.
**Why this file exists:** new module. It holds the two functions, the JSON Schema that
describes them to the model, and the dispatcher. The sandbox root lives here too, because
the rule that matters is that **the model decides what to call and this file decides what is
possible**.

**Add this code:**

    import json
    import os
    import pathlib
    from collections.abc import Callable
    from typing import Any

    from cartographer.budget import SKIP_DIRECTORIES

    MAX_LINES = 400
    MAX_MATCHES = 200

    SANDBOX = pathlib.Path(os.environ.get("CARTOGRAPHER_ROOT", ".")).resolve()

    class ToolError(Exception):
        pass

    def set_sandbox(root: pathlib.Path) -> None:
        global SANDBOX
        SANDBOX = root.resolve()

    def resolve(path: str) -> pathlib.Path:
        candidate = (SANDBOX / path).resolve()
        if candidate != SANDBOX and SANDBOX not in candidate.parents:
            raise ToolError(f"{path} resolves outside the sandbox root {SANDBOX}")
        if not candidate.is_file():
            raise ToolError(f"{path} is not a readable file")
        return candidate

**What each part does:**

*Imports.* `json` parses the model's tool arguments. `os` reads the sandbox variable.
`pathlib` handles paths. `Callable` types the table of tool functions; `Any` types the
schemas. `SKIP_DIRECTORIES` is the skip list from the token-budget day.

*The two limits.* `MAX_LINES = 400` caps how many lines one `read_file` call returns, and
`MAX_MATCHES = 200` caps how many paths one `list_files` call returns. Without caps one
careless call could fill the context window.

*`SANDBOX`.* The root folder the tools may read under. It comes from the
`CARTOGRAPHER_ROOT` environment variable, defaulting to `.` (wherever you run the command).
`.resolve()` turns it into an absolute path with every symlink followed, so later
comparisons are between real locations.

*`ToolError`.* The exception a tool raises for a problem the model caused, such as a bad
path. The dispatcher turns it into a message.

*`set_sandbox(root)`.* Lets other code point the tools at a different repository at run time.
`global SANDBOX` tells Python that the assignment changes the module-level variable rather
than creating a local one. Nothing calls it today; the mapper tomorrow does.

*`resolve(path)`.* Turns a path the model sent into a real file inside the sandbox, or
refuses.

- `(SANDBOX / path).resolve()` joins the path onto the sandbox and resolves it to an
  absolute real path, collapsing `..` and following symlinks.
- `SANDBOX not in candidate.parents` checks whether the sandbox is one of the folders above
  the result. If it is not (and the result is not the sandbox itself), the path escaped,
  and it is refused.
- `if not candidate.is_file()` refuses folders and paths that do not exist.
- Otherwise the safe, absolute path is returned.

`resolve` is four lines and it is the security boundary. Two things it gets right that a
`startswith` check does not: `SANDBOX / "/etc/passwd"` collapses to `/etc/passwd` under
pathlib's join rules, and `.resolve()` follows symlinks before the comparison, so a link
planted inside the repo cannot point out of it.

**Check it:**

    uv run python -c "from cartographer import tools; print(tools.resolve('pyproject.toml'))"

It prints the absolute path of your `pyproject.toml`. Try `'../../etc/passwd'` instead and
it raises `ToolError: ... resolves outside the sandbox root`.

## Step 3 — Add the two tools to `tools.py`

**Where:** `src/cartographer/tools.py` — edit; add at the bottom.
**Why this change exists:** these are the two things the model can ask for: a listing, and
a slice of a file.

**Add this code:**

    def list_files(pattern: str = "*.py") -> str:
        matches = [
            found.relative_to(SANDBOX).as_posix()
            for found in sorted(SANDBOX.rglob(pattern))
            if found.is_file() and not SKIP_DIRECTORIES.intersection(found.relative_to(SANDBOX).parts)
        ]
        if not matches:
            return f"no files match {pattern!r}"
        shown = matches[:MAX_MATCHES]
        omitted = len(matches) - len(shown)
        tail = "" if omitted == 0 else f"\n... and {omitted} more, narrow the pattern"
        return "\n".join(shown) + tail

    def read_file(path: str, start: int = 1, end: int | None = None) -> str:
        if start < 1:
            raise ToolError(f"start is 1-based; got {start}")
        if end is not None and end < start:
            raise ToolError(f"end={end} is before start={start}")
        lines = resolve(path).read_text(errors="replace").splitlines()
        if start > len(lines):
            raise ToolError(f"{path} has {len(lines)} lines, so start={start} is past the end")
        last = len(lines) if end is None else min(end, len(lines))
        window = lines[start - 1 : last][:MAX_LINES]
        numbered = "\n".join(f"{start + offset:5}  {line}" for offset, line in enumerate(window))
        header = f"{path} lines {start}-{start + len(window) - 1} of {len(lines)}"
        return f"{header}\n{numbered}"

**What each part does:**

*`list_files(pattern="*.py")`.* Returns the matching paths as one string, one per line.

- `SANDBOX.rglob(pattern)` finds every path under the sandbox matching the **glob** pattern
  (a filename pattern where `*` means "any characters"), recursively. `sorted(...)` makes
  the order stable.
- `if found.is_file()` drops folders.
- `not SKIP_DIRECTORIES.intersection(found.relative_to(SANDBOX).parts)` drops anything
  inside `.venv`, `.git` and the rest. It checks only the part of the path below the
  sandbox, so a sandbox that itself sits inside a folder called `venv` still works.
- `found.relative_to(SANDBOX).as_posix()` turns each result into a path relative to the
  repository root with forward slashes, which is the form the model will send back to
  `read_file`.
- With no matches it says so in words, quoting the pattern, so the model knows to try
  another.
- `shown = matches[:MAX_MATCHES]` keeps the first 200. If any were cut, `tail` adds a line
  saying how many and telling the model to narrow the pattern.

*`read_file(path, start=1, end=None)`.* Returns a numbered slice of one file.

- `start < 1` is refused with a message that says lines count from 1.
- An `end` before `start` is refused too, naming both numbers. Without it the slice would
  come back empty under a header claiming a range such as `lines 5-4`.
- `resolve(path)` applies the sandbox. `read_text(errors="replace")` reads the file,
  replacing undecodable bytes rather than crashing; `.splitlines()` makes a list of lines.
- A `start` past the end is refused with the file's real length, so the model can correct
  itself.
- `last` is the end line: the whole file if `end` was not given, otherwise `end` clipped to
  the file's length.
- `lines[start - 1 : last]` slices the requested lines (Python lists count from 0, the
  model counts from 1, hence `start - 1`), and `[:MAX_LINES]` caps the slice at 400.
- `numbered` puts each line's real number in front of it, right-aligned in 5 characters
  (`:5`) and followed by two spaces.
- `header` says which lines were returned out of how many, so the model can tell whether it
  has the whole file.

`SKIP_DIRECTORIES` is imported from `budget.py` rather than redefined. The set that decides
what counts as source when you measure a repository is the same set that decides what the
agent may read; two copies would drift and the measurement would stop describing the run.

Both tools return **strings**, not objects. Everything the model receives is text, so
returning a dict here would only mean serialising it somewhere less visible. Line numbers
are in the payload because the model has to cite them, and it cannot count.

**Check it:**

    uv run python -c "from cartographer import tools; print(tools.read_file('pyproject.toml', 1, 3))"

It prints `pyproject.toml lines 1-3 of ...` followed by three numbered lines.

## Step 4 — Add the tool schemas to `tools.py`

**Where:** `src/cartographer/tools.py` — edit; add at the bottom.
**Why this change exists:** now the schemas. This is the part the model actually sees: it
never sees your Python, only these names, descriptions and parameter shapes.

**Add this code:**

    TOOL_SCHEMAS: list[dict[str, Any]] = [
        {
            "type": "function",
            "function": {
                "name": "list_files",
                "description": (
                    "List files in the repository whose path matches a glob pattern, "
                    "relative to the repository root. Call this before reading anything, "
                    "to see the shape of the repository. Returns at most 200 paths."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "pattern": {
                            "type": "string",
                            "description": "A glob such as '*.py', 'src/**/*.py' or 'README*'.",
                        }
                    },
                    "required": ["pattern"],
                    "additionalProperties": False,
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "read_file",
                "description": (
                    "Read one slice of one file, returned as numbered lines. Ask for the "
                    "narrowest slice that answers your question: reading a whole large file "
                    "spends context you will need later. Returns at most 400 lines."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "Path relative to the repository root.",
                        },
                        "start": {
                            "type": "integer",
                            "description": "First line to return, counting from 1.",
                        },
                        "end": {
                            "type": "integer",
                            "description": "Last line to return, inclusive.",
                        },
                    },
                    "required": ["path", "start", "end"],
                    "additionalProperties": False,
                },
            },
        },
    ]

**What each part does:**

This is a list of two entries in the OpenAI-compatible tool format, sent as the request's
`tools` field.

- `"type": "function"` says the tool is a function the model may call.
- `"name"` is the exact string the model will send back in a tool call, so it must match a
  key in the dispatcher's table (Step 5).
- `"description"` is prose the model reads to decide whether and how to use the tool. Each
  one says what the tool returns, when to use it ("call this before reading anything"; "ask
  for the narrowest slice") and its limit, so the model is not surprised by a cut-off. The
  parentheses join several string pieces into one long string.
- `"parameters"` is a JSON Schema for the arguments, with the same rules as the record
  schema: each property has a type and a description, `"required"` lists the mandatory
  ones, and `"additionalProperties": False` forbids inventing others. The descriptions carry
  the details a type cannot, such as "counting from 1" and "inclusive".

Note the mismatch, and that it is deliberate: `end` is **required** in the schema but has a
Python default of `None`. The schema is what the model is told; the default is what saves
you when it ignores what it was told.

**Check it:** `uv run python -c "from cartographer.tools import TOOL_SCHEMAS; print([t['function']['name'] for t in TOOL_SCHEMAS])"`
prints `['list_files', 'read_file']`.

## Step 5 — Add the dispatcher to `tools.py`

**Where:** `src/cartographer/tools.py` — edit; add at the bottom. This completes the file.
**Why this change exists:** finally the dispatcher: the function that takes a tool call
from the model and runs it, without ever letting a bad call crash the run.

**Add this code:**

    HANDLERS: dict[str, Callable[..., str]] = {
        "list_files": list_files,
        "read_file": read_file,
    }

    def dispatch(name: str, arguments: str) -> str:
        handler = HANDLERS.get(name)
        if handler is None:
            return f"error: there is no tool named {name!r}. Tools: {', '.join(sorted(HANDLERS))}"
        try:
            parsed = json.loads(arguments or "{}")
        except json.JSONDecodeError as error:
            return f"error: the arguments for {name} were not valid JSON: {error}"
        if not isinstance(parsed, dict):
            return f"error: the arguments for {name} must be a JSON object"
        try:
            return handler(**parsed)
        except TypeError as error:
            return f"error: wrong arguments for {name}: {error}"
        except ToolError as error:
            return f"error: {error}"
        except Exception as error:
            return f"error: {name} raised {type(error).__name__}: {error}"

**What each part does:**

*`HANDLERS`.* A table from tool name to the Python function that implements it.
`Callable[..., str]` means "a function taking any arguments and returning a string".

*`dispatch(name, arguments)`.* `arguments` is a string, because that is what the model
sends: JSON text, which it generated and which may be broken.

- `HANDLERS.get(name)` looks the tool up. An unknown name returns an error that lists the
  real tools, so the model can pick one.
- `json.loads(arguments or "{}")` parses the arguments; an empty string is treated as no
  arguments. Broken JSON returns an error carrying the parser's message.
- If the JSON is valid but not an object (say, a bare list), that is an error too.
- `handler(**parsed)` calls the tool, passing each key as a named argument: `{"path": "a.py"}`
  becomes `read_file(path="a.py")`.
- `TypeError` means the arguments did not fit the function: a missing one, or one it does
  not have. `ToolError` is the tools' own refusal, passed through as is. The final
  `except Exception` catches anything else a tool raised and names its type.

`dispatch` never raises. Each of those four branches is something a model can do: invent a
tool name, truncate a JSON argument string, spell a parameter you do not have, or ask for a
path that makes a tool blow up. Each
one comes back as a `tool` message the model can read and route around. Raise instead, and
one bad guess ends the whole run.

The bare `except Exception` is deliberate and it is the one place in the repo it belongs.
`SANDBOX.rglob` alone can raise for a pattern the model made up, and the correct response
to any tool failure is the same: tell the model, keep the loop alive.

**Check it:**

    uv run python -c "from cartographer.tools import dispatch; print(dispatch('nope', '{}'))"

It prints `error: there is no tool named 'nope'. Tools: list_files, read_file`.

## Step 6 — Widen the message type in `agent.py`

**Where:** `src/cartographer/agent.py` — edit to an existing file; the alias goes on its own
line after the import block, and four signatures change.
**Why this change exists:** six changes to this file today. The first is the one that will
surprise you.

**a. A message is no longer `dict[str, str]`.** An assistant message now carries a
`tool_calls` list, so `mypy --strict` rejects the old annotation everywhere. Add the alias
under the imports and change every signature that mentions messages.

**Add this code:**

    Message = dict[str, Any]

Then, mechanically: `post`, `ask` and `turn` take `list[Message]`, and the local in
`describe_file` is declared `messages: list[Message]`. Nothing else about those four
functions changes.

**What each part does:** `Message = dict[str, Any]` is a **type alias**: a short name for a
longer type. A message is now a dictionary whose values can be anything (a string, `None`, a
list of tool calls). In practice, search the file for `list[dict[str, str]]` and replace
each of the four occurrences with `list[Message]`: in the `messages` parameter of `post`,
`ask` and `turn`, and in the first line of `describe_file`.

**Check it:** `grep -n "dict\[str, str\]" src/cartographer/agent.py` prints nothing.

## Step 7 — Import the tools and bring back the transcript path

**Where:** `src/cartographer/agent.py` — edit; the import goes beside the other
`cartographer` imports, and the constant replaces the line `MAPS = pathlib.Path("maps")`.
**Why this change exists:** the loop needs the schemas and the dispatcher, and the wire
exchange needs somewhere to be saved for debugging.

**b. Add the imports,** then swap the `MAPS` constant back for the transcript one that came
out on the structured-records day.

**Add this code:**

    from cartographer.tools import TOOL_SCHEMAS, dispatch

    TRANSCRIPT = pathlib.Path("transcript.json")

The first line goes with the other `cartographer` imports; the second replaces the `MAPS`
line.

**What each part does:** the import brings in the list of tool descriptions and the function
that runs a call. `TRANSCRIPT` is the same path as on the memory day.

It comes back because from today the interesting thing to debug is a multi-turn wire
exchange, which is exactly what it was built to hold. It is still in `.gitignore`. `MAPS`
goes with the per-file `main` in step (f); the map file returns tomorrow, owned by the
module that writes it.

## Step 8 — Add the explorer's prompts

**Where:** `src/cartographer/agent.py` — edit; add below the `SYSTEM` string.
**Why this change exists:** the exploring loop needs its own brief, and a message for when
it runs out of turns.

**c. Two new prompts,** below `SYSTEM`.

**Add this code:**

    EXPLORER = """You are mapping a repository you have never seen, using tools.

    You cannot see the repository. The only things you know are what list_files and
    read_file return, so call them before making any claim about the code. Work from
    the outside in: list first, read the entry points, then follow what they import.

    Never claim a file, symbol or line you have not read. When a tool returns an
    error, read the message and try a different call rather than repeating it. When
    you have enough to answer, stop calling tools and answer.
    """

    OUT_OF_TURNS = """You have used the whole tool budget for this task.

    Answer now from what you have already read, and say plainly which parts you did
    not get to.
    """

**What each part does:**

*`EXPLORER`.* The system message for the loop. The first paragraph states the key fact (the
model cannot see the repository) and a reading order: list, read entry points, follow
imports. The second sets the rules: no claim without a read, treat tool errors as
information, and stop calling tools when there is enough to answer, which is how a run ends
normally.

*`OUT_OF_TURNS`.* Sent as a user message when the turn budget is spent. It asks for an
answer from what has been read and an honest list of what was not.

## Step 9 — Give `post` the tool fields

**Where:** `src/cartographer/agent.py` — edit; find the function `post` and replace the
whole function with this.
**Why this change exists:** the request has to carry the tool descriptions, and sometimes has
to forbid tool calls.

**d. Give `post` the tool fields.**

**Add this code:**

    def post(
        messages: list[Message],
        max_tokens: int | None = None,
        response_format: dict[str, Any] | None = None,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str = "auto",
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"model": MODEL, "messages": messages}
        payload.update(SAMPLING.payload())
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        if response_format is not None:
            payload["response_format"] = response_format
        if tools is not None:
            payload["tools"] = tools
            payload["tool_choice"] = tool_choice
        response = httpx.post(
            OPENROUTER_URL,
            headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"},
            json=payload,
            timeout=120.0,
        )
        response.raise_for_status()
        body: dict[str, Any] = response.json()
        METER.record(body.get("usage") or {})
        return body

**What each part does:**

- `messages: list[Message]` uses the new alias.
- `tools` is the optional list of tool schemas; `tool_choice` says whether the model may
  use them.
- Everything up to the `response_format` lines is yesterday's code.
- `if tools is not None:` adds both `tools` and `tool_choice` to the body only when tools
  were given, so every older caller sends exactly what it sent before.
- The rest is unchanged.

`tool_choice` is only sent alongside `tools`, and it defaults to `"auto"` — the model may
call a tool or answer. The other value used today is `"none"`: tools stay declared, so the
history full of `tool_calls` still validates, but the model is required to produce text.

## Step 10 — Add the loop, `explore`

**Where:** `src/cartographer/agent.py` — edit; add `explore` after `describe_file`.
**Why this change exists:** this is the agent loop.

**e. The loop.** Add `explore` after `describe_file`.

**Add this code:**

    def explore(task: str, max_turns: int = 12) -> list[Message]:
        messages: list[Message] = [
            {"role": "system", "content": EXPLORER},
            {"role": "user", "content": task},
        ]
        for number in range(1, max_turns + 1):
            body = post(messages, tools=TOOL_SCHEMAS)
            reply: Message = body["choices"][0]["message"]
            calls = reply.get("tool_calls") or []

            assistant: Message = {"role": "assistant", "content": reply.get("content") or ""}
            if calls:
                assistant["tool_calls"] = calls
            messages.append(assistant)

            if not calls:
                return messages

            for call in calls:
                name = call["function"]["name"]
                arguments = call["function"].get("arguments") or "{}"
                result = dispatch(name, arguments)
                first = result.splitlines()[0] if result else "(empty)"
                print(f"turn {number:2}  {name}({arguments[:80]})", file=sys.stderr)
                print(f"         -> {first[:90]}", file=sys.stderr)
                messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})

        messages.append({"role": "user", "content": OUT_OF_TURNS})
        body = post(messages, tools=TOOL_SCHEMAS, tool_choice="none")
        messages.append(
            {"role": "assistant", "content": body["choices"][0]["message"].get("content") or ""}
        )
        return messages

**What each part does:**

*Setup.* The transcript starts with the explorer brief and your task. `max_turns=12` is the
default number of round trips.

*Each turn of the `for` loop:*

- `post(messages, tools=TOOL_SCHEMAS)` sends the whole transcript with the tools attached.
- `reply` is the model's message. `calls` is its list of tool calls, or an empty list if it
  made none (`or []` also covers a `null`).
- `assistant` rebuilds the reply as the message to append: role `assistant`, its text (or
  `""` when the text is `null`), and the `tool_calls` list when there is one. It is appended
  before any result.
- `if not calls: return messages` — no tool calls means the model answered; the run is over.
- For each call: read its name and its argument string. `.get("arguments") or "{}"` turns a
  missing or `null` argument string, which some providers send for a call with no
  arguments, into an empty JSON object, so the trace's slice below never fails on `None`.
  Then run it through `dispatch`, print a one-line trace to stderr (the call, its arguments cut to 80 characters, and the first
  line of the result cut to 90), then append a message with role `tool`, the `tool_call_id`
  copied from the call, and the result as `content`. The id is how the model matches each
  result to the call that asked for it.

*After the loop.* If the model was still calling tools after `max_turns` rounds, the code
falls through: it appends `OUT_OF_TURNS`, makes one final request with
`tool_choice="none"`, appends that answer, and returns the full transcript.

Three rules of the wire format are encoded in those twenty lines. Do not count on the
provider to tell you when you break one:

1. **The assistant message goes back verbatim, `tool_calls` and all, before any result.**
   The results reference call ids; if the message that issued them is missing, the ids
   refer to nothing.
2. **Exactly one `tool` message per `tool_call_id`, all in the same round.** Drop one and
   the next request is malformed: a call the model issued has no answer.
3. **`content` is `reply.get("content") or ""`, never `reply["content"]`.** On a
   tool-calling turn the content is very often `null`. Whether a provider then accepts
   `None` in the history varies; an empty string is accepted everywhere, so the loop never
   has to find out.

In a test on 28 November 2026, the provider serving the default model accepted all three
mistakes with HTTP 200: `null` content sent back, one tool result dropped, and the assistant
message deleted. Nothing failed; the model simply answered a transcript that no longer made
sense. That is why the protocol test in Step 13 exists: it is the only thing that will catch
a broken rule.

The loop is bounded twice over: `max_turns` caps the round trips, and the final
`tool_choice="none"` call means a run that hits the cap still produces an answer instead of
silence. An unbounded tool loop against a paid model is a billing incident, and against a
free one it is a rate-limit ban.

## Step 11 — Replace `main`

**Where:** `src/cartographer/agent.py` — edit; find `main` and replace it, with the
`if __name__` guard, by this. Then delete the two lines named below.
**Why this change exists:** the command now takes a question, not a list of files.

**f. Replace `main`.**

**Add this code:**

    def main() -> None:
        task = " ".join(sys.argv[1:]).strip()
        if not task:
            sys.exit("usage: python -m cartographer.agent TASK")

        messages = explore(task)
        print(messages[-1]["content"])

        TRANSCRIPT.write_text(json.dumps(messages, indent=2))
        print(f"\n[meter] {METER}", file=sys.stderr)

    if __name__ == "__main__":
        main()

**What each part does:**

- `" ".join(sys.argv[1:]).strip()` joins every word after the command into one task
  string, so the task works quoted or unquoted.
- An empty task prints the usage line.
- `explore(task)` runs the loop; `messages[-1]["content"]` is the last message, the model's
  answer, printed to stdout.
- The whole transcript is saved for inspection, and the meter goes to stderr.

The per-file CLI goes, because "a hardcoded list of paths does not scale to a repository" is
the entire premise of today. `describe_file` stays as a library function — `repeat.py` still
imports it, and its tests still pass untouched. With the old `main` gone, `MAPS` and the
`from dataclasses import asdict` line have no users left; delete both. `json` stays, for the
transcript.

**Check it:** `uv run mypy src` reports no errors. A leftover `MAPS` line is harmless to
mypy, but ruff will flag the unused `asdict` import as `F401`.

## Step 12 — Write `tests/test_tools.py`

**Where:** `tests/test_tools.py` — new file.
**Why this file exists:** the sandbox and the dispatcher are the parts that must never be
wrong, and both are testable with no network.

**Add this code:**

    import pathlib

    import pytest

    from cartographer import tools

    @pytest.fixture
    def repo(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> pathlib.Path:
        (tmp_path / "src").mkdir()
        (tmp_path / "src" / "app.py").write_text("one\ntwo\nthree\nfour\n")
        (tmp_path / "README.md").write_text("hello\n")
        (tmp_path / ".venv").mkdir()
        (tmp_path / ".venv" / "vendored.py").write_text("nope\n")
        monkeypatch.setattr(tools, "SANDBOX", tmp_path.resolve())
        return tmp_path

    def test_list_files_skips_vendored_trees(repo: pathlib.Path) -> None:
        assert tools.list_files("*.py").splitlines() == ["src/app.py"]

    def test_read_file_returns_the_requested_numbered_slice(repo: pathlib.Path) -> None:
        result = tools.read_file("src/app.py", start=2, end=3)

        assert result.splitlines()[0] == "src/app.py lines 2-3 of 4"
        assert "    2  two" in result
        assert "four" not in result

    def test_read_file_refuses_to_escape_the_sandbox(repo: pathlib.Path) -> None:
        for escape in ("../../../../etc/passwd", "/etc/passwd"):
            with pytest.raises(tools.ToolError, match="outside the sandbox"):
                tools.read_file(escape)

    def test_dispatch_reports_an_unknown_tool_without_raising(repo: pathlib.Path) -> None:
        result = tools.dispatch("delete_everything", "{}")

        assert result.startswith("error:")
        assert "list_files" in result

    def test_dispatch_reports_malformed_arguments(repo: pathlib.Path) -> None:
        result = tools.dispatch("read_file", '{"path": "src/app.py", ')

        assert result.startswith("error:")
        assert "not valid JSON" in result

    def test_dispatch_reports_an_argument_the_tool_does_not_have(repo: pathlib.Path) -> None:
        result = tools.dispatch("read_file", '{"path": "src/app.py", "lines": 10}')

        assert result.startswith("error: wrong arguments for read_file")

    def test_dispatch_turns_a_raising_tool_into_a_message(repo: pathlib.Path) -> None:
        result = tools.dispatch("read_file", '{"path": "gone.py", "start": 1, "end": 5}')

        assert result.startswith("error:")
        assert "not a readable file" in result

**What each part does:**

*The `repo` fixture.* `@pytest.fixture` makes `repo` a reusable setup step: any test that
names `repo` as a parameter gets it. It builds a tiny repository in a temporary folder (a
four-line source file, a README, and a file inside `.venv`), then points `tools.SANDBOX` at
it for the duration of the test.

*Listing.* `*.py` must find only `src/app.py`; the file under `.venv` is skipped.

*Reading.* Lines 2 to 3 of a four-line file: the header must be exact, line 2 must appear
with its number padded to five characters, and line 4 must not appear.

*Escaping.* Both a relative escape (`../` repeated) and an absolute path must raise
`ToolError` with "outside the sandbox".

*The four dispatcher failures, one test each.* An invented tool name returns an error
listing the real tools; truncated JSON returns "not valid JSON"; a parameter called
`lines`, which `read_file` does not have, returns "wrong arguments"; and a missing file
returns "not a readable file". All four return strings starting `error:` and none raises.

The absolute-path case in the sandbox test is the one people miss. `SANDBOX / "/etc/passwd"`
does not produce a path under the sandbox; pathlib throws the left side away.

**Check it:** `uv run pytest tests/test_tools.py -q` prints `7 passed`.

## Step 13 — Append the loop tests to `tests/test_agent.py`

**Where:** `tests/test_agent.py` — edit; add these two functions at the end of the file.
**Why this change exists:** the two `describe_file` tests stay exactly as they are. Add the
wire-protocol ones. The file already imports `pytest` and `agent`, which these use.

**Add this code:**

    def test_explore_returns_one_tool_message_per_call(monkeypatch: pytest.MonkeyPatch) -> None:
        turns = [
            {
                "choices": [
                    {
                        "message": {
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call_1",
                                    "type": "function",
                                    "function": {
                                        "name": "list_files",
                                        "arguments": '{"pattern": "*.py"}',
                                    },
                                },
                                {
                                    "id": "call_2",
                                    "type": "function",
                                    "function": {"name": "invented", "arguments": "{}"},
                                },
                            ],
                        }
                    }
                ]
            },
            {"choices": [{"message": {"content": "src/app.py is the entry point"}}]},
        ]
        monkeypatch.setattr(agent, "post", lambda *args, **kwargs: turns.pop(0))
        monkeypatch.setattr(agent, "dispatch", lambda name, arguments: f"result of {name}")

        messages = agent.explore("map this repository")

        assert [message["role"] for message in messages] == [
            "system",
            "user",
            "assistant",
            "tool",
            "tool",
            "assistant",
        ]
        assert [m["tool_call_id"] for m in messages if m["role"] == "tool"] == [
            "call_1",
            "call_2",
        ]
        assert messages[2]["tool_calls"][0]["id"] == "call_1"
        assert messages[2]["content"] == ""
        assert messages[-1]["content"] == "src/app.py is the entry point"

    def test_explore_stops_at_the_turn_limit_and_still_answers(
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        tool_turn = {
            "choices": [
                {
                    "message": {
                        "content": None,
                        "tool_calls": [
                            {
                                "id": "call_1",
                                "type": "function",
                                "function": {
                                    "name": "list_files",
                                    "arguments": '{"pattern": "*.py"}',
                                },
                            }
                        ],
                    }
                }
            ]
        }
        final_turn = {"choices": [{"message": {"content": "ran out of budget"}}]}
        choices: list[str] = []

        def fake_post(
            messages: list[dict[str, object]],
            max_tokens: int | None = None,
            response_format: dict[str, object] | None = None,
            tools: list[dict[str, object]] | None = None,
            tool_choice: str = "auto",
        ) -> dict[str, object]:
            choices.append(tool_choice)
            return final_turn if tool_choice == "none" else tool_turn

        monkeypatch.setattr(agent, "post", fake_post)
        monkeypatch.setattr(agent, "dispatch", lambda name, arguments: "listed 3 files")

        messages = agent.explore("loop forever", max_turns=3)

        assert sum(1 for message in messages if message["role"] == "tool") == 3
        assert choices == ["auto", "auto", "auto", "none"]
        assert messages[-1]["content"] == "ran out of budget"

**What each part does:**

*The protocol test.*

- `turns` scripts two fake responses in exactly the shape the API returns. The first is a
  tool-calling turn: `content` is `None` (JSON `null`), and `tool_calls` holds two calls,
  one real tool and one invented. The second is a plain answer.
- `post` is replaced by a lambda that ignores its arguments (`*args, **kwargs` accepts
  anything) and returns the next scripted turn. `dispatch` is replaced by one that returns
  `"result of <name>"`, so no file is touched.
- The assertions: the roles come in the order system, user, assistant, tool, tool,
  assistant; the two tool messages carry the ids `call_1` then `call_2`, in the order asked;
  the assistant message at index 2 kept its `tool_calls`; its `None` content became `""`;
  and the last message is the final answer.

*The turn-limit test.*

- `tool_turn` is a response that always asks for one more tool call, so the model never
  stops on its own. `final_turn` is the forced answer.
- `fake_post` has `post`'s real parameters, records each `tool_choice` it receives, and
  returns the final answer only when tools are forbidden.
- With `max_turns=3`: exactly three tool messages, `tool_choice` sequence `auto`, `auto`,
  `auto`, `none`, and the forced answer last.

The first test pins the protocol: two calls in, two `tool` messages out, in order, and the
assistant message that issued them sitting between the user turn and the results. The
`content == ""` assertion is there because the fixture sends `None`, which is what a real
tool-calling turn sends.

The second pins the budget. Three tool rounds, then exactly one forced-text call. If someone
later "simplifies" the loop into a `while True`, this test is what fails.

**Check it:**

    uv run pytest -q

`29 passed`: twenty from yesterday, seven in `test_tools.py`, two new in `test_agent.py`.

## Step 14 — Confirm it works

**Where:** the repo root, with `OPENROUTER_API_KEY` set.
**Why this step exists:** point it at the project itself first — you know the answers, so a
wrong one is obvious.

**Run this:**

    uv run python -m cartographer.agent "which file is the entry point of this repository, and what does it import"

**Check it:** the trace goes to stderr, the answer to stdout. This is the start of a real run
from 28 November 2026; your calls and wording will differ:

    turn  1  list_files({"pattern":"*"})
             -> .github/workflows/ci.yml
    turn  2  read_file({"path":"pyproject.toml"})
             -> pyproject.toml lines 1-25 of 25
    turn  2  read_file({"path":"src/cartographer/__init__.py"})
             -> src/cartographer/__init__.py lines 1-1 of 1
    turn  3  read_file({"path":"src/cartographer/agent.py"})
             -> src/cartographer/agent.py lines 1-163 of 163
    ...
    [meter] 4 calls  in 13184  out 481  $0.0000

    The entry point of this repository is src/cartographer/agent.py. ...

Each `turn` line is one tool call and the first line of what it returned. Two things to
notice. Several lines share a turn number: the model asked for more than one file in a
single reply (in that run, seven reads in turn 3), which is why the loop iterates over every
call instead of taking the first. And no `read_file` call passed `start` or `end`, although
the schema marks both required: every read took the defaults and got the whole file. The
defaults in the function, not the schema, decided what came back.

Then check the wire exchange by hand. This is the single most useful five minutes of the day:

    python3 -m json.tool transcript.json | head -60

`python3 -m json.tool` pretty-prints a JSON file; `| head -60` shows the first 60 lines.
Confirm the shape with your own eyes: a `system`, a `user`, then an `assistant` carrying
`tool_calls`, then one `tool` object per id, and the ids matching.

Now the sandbox, from a directory that is not the repo:

    CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET" uv run python -m cartographer.agent "what are the entry points"

There is nothing to clone: the target, click 8.5.0, has been in place since Day 00, and
the readiness check at the top of today confirmed it.

`CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"` sets the sandbox for that one run to the
target's path, so the tools read click instead of your project. Two variables, two jobs:
`CARTOGRAPHER_TARGET` says where the target lives and never changes; `CARTOGRAPHER_ROOT` is
the agent's sandbox, which you point wherever you want this run to look.

And confirm the boundary holds, with the tool called directly:

    uv run python -c "from cartographer.tools import dispatch; print(dispatch('read_file', '{\"path\": \"/etc/passwd\", \"start\": 1, \"end\": 5}'))"

Expected, exactly one line:

    error: /etc/passwd resolves outside the sandbox root /Users/you/workspace/personal/cartographer

The path at the end is your own repo root.

## Step 15 — Lint, types, tests

**Where:** the repo root.
**Why this step exists:** run what CI runs.

**Run this:**

    uv run ruff check . && uv run ruff format .
    uv run mypy src
    uv run pytest -q

If `mypy` is unhappy, it will be about the `Message` alias. Every function that touches the
message list has to take `list[Message]`; a single leftover `list[dict[str, str]]` fails,
and that failure is correct — the type genuinely changed today.

**Check it:** all three clean; `29 passed`.

## Step 16 — Commit, merge and tag the day

**Where:** the repo root.
**Why this step exists:** get the day onto `main`. The transcript stays out of the commit,
because `.gitignore` lists it.

**Run this:**

    git add -A
    git commit -m "Day-06 | <your name> | Add. Tool calling loop with list_files and read_file"

Then bring the day onto your local `main` and tag it:

    git checkout main
    git merge day-06-tool-calling
    git tag day-06

**What each part does:**

- `git add -A` stages every new and changed file; anything `.gitignore` lists is skipped.
- `git commit -m "..."` records them as one commit, in the series' commit format from Day 00, Step 12; `Add` because tool calling is a new feature.
- `git checkout main` switches back to the main branch.
- `git merge day-06-tool-calling` brings today's commit onto `main`. Because `main` has not moved since
  you branched, git simply moves `main` forward to your commit (a **fast-forward**), with no
  extra merge commit. If `main` already contains the branch, it prints `Already up to date.`
  and changes nothing.
- `git tag day-06` puts a local bookmark on the finished day, so `git diff day-05 day-06`
  shows exactly what today changed.

**Check it:** `git log --oneline -3` shows today's commit at the top, on `main`, with
`tag: day-06` beside it.

## Before you call it done

- `uv run python -m cartographer.agent "..."` prints a tool trace and then an answer
- `transcript.json` shows assistant-with-`tool_calls` followed by one `tool` per id, ids matching
- `dispatch` on `/etc/passwd` returns an `error:` string and does not raise
- `uv run pytest -q` green, including the turn-limit test
- `CARTOGRAPHER_ROOT` pointed at `"$CARTOGRAPHER_TARGET"` produces an answer about click
- `git status --short` does not list `transcript.json`
- `uv run mypy src` clean after the `Message` change
- You can recite the three wire-format rules without looking at the file
