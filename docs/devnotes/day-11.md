# Day 11: Build an MCP server you will actually keep using

Dev notes for this day's post: [read the post](https://harshakatkam.dev/build-an-mcp-server-worth-keeping).
Step numbers follow the full build guide; steps only the repository owner needs, such as publishing to GitHub, are left out. New here? Start with [how to use these notes](README.md).

---

**Today's build:** the server you actually keep installed

Today the server stops being a demo. `map_repo` goes on it — the expensive tool, the one that
spends model tokens — plus an onboarding prompt, a console entry point so an editor can launch
it, and the registration.

Most of the code is about what goes wrong when a tool takes a minute or more: it can block the
event loop, it changes process state other callers depend on, it can fail halfway, and it needs an
API key that the process launching it may not have.

Time: about two and a half hours, plus one editor restart.

## Where you are starting from

`~/workspace/personal/cartographer` on `main`, from yesterday:

- `src/cartographer/server.py` — `mcp`, `attempt`, `source_paths`, four tools
  (`list_repo_files`, `outline_python_file`, `read_python_symbol`, `read_repo_file`), two
  resources (`cartographer://index`, `cartographer://outline`), the `repo://{path}` template,
  the `explain_symbol` prompt, `main`.
- `src/cartographer/probe.py` — `items`, `attribute`, `text_of`, `prompt_text`, `failed`,
  `describe`, `main`.
- `src/cartographer/mapper.py` — `TASK`, `evidence`, `synthesise`, `render`,
  `map_repo(root, max_turns=14)`, `main`.
- `tests/test_server.py` — `rpc`, `advertised_tools`, `named`, `call`, `resources`,
  `templates`, `prompts`, `read`, `read_error`, `fetch_prompt`, the `repo` fixture, and twenty-one
  passing test cases.
- `docs/mcp.md`, `docs/mcp-primitives.md`, `docs/tool-design.md`.

Everything on the server is cheap: filesystem reads and an AST walk. The thing the project
exists to do — produce an onboarding map — is still reachable only from
`python -m cartographer.mapper`. Closing that is today.

A few words this page leans on, in the primer's sense. A **tool** is a function the model can
ask to have run; the model never runs it, your code does. An **MCP server** is a program that
offers tools, resources and prompts to any client that speaks the Model Context Protocol, and
an **MCP client** is the program on the other end — an editor, an inspector, or your own test.
**stdio** is the transport where the client launches the server as a subprocess and the two
exchange JSON-RPC messages over the server's standard input and output.

Before you change anything, check the target repository is in place. Every day runs the
agent against the same pinned copy of `click`, cloned on day 00:

    echo "$CARTOGRAPHER_TARGET"
    git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD

The first line prints the clone's absolute path, `~/workspace/personal/targets/click` with your
home directory filled in. The second prints `8b19813f2bfca99f1018a587a8cf54fc959f2e5d`, click's
release `8.5.0`. An empty first line means the variable is not in this shell: open a new terminal,
or redo day 00's target step.

## Files you will touch today

| File | New or edited | What it is for |
|---|---|---|
| `src/cartographer/server.py` | edited | gains the `map_repo` tool, the worker that runs it, two constants, and the `onboarding_questions` prompt |
| `pyproject.toml` | edited | a `[project.scripts]` entry so the server becomes one executable an editor can launch |
| `tests/test_server.py` | edited | a sample map, a fixture that replaces the expensive mapper, one replaced test and ten new ones |
| `docs/mcp.md` | edited | what the server did when tested, and a table for what a real editor does |
| `~/.claude.json` or `claude_desktop_config.json` | edited by a client, outside the repo | where your editor records that it should launch `cartographer-mcp`; never committed |

## Commands and tools today

| Command | What it does |
|---|---|
| `echo "$CARTOGRAPHER_TARGET"` | Prints the path of the pinned click checkout. |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Prints the commit the target is on; it must be click `8.5.0`'s. |
| `git checkout main` | Switches to the main branch, where yesterday's work was merged. |
| `git checkout -b day-11-server-worth-keeping` | Creates today's branch and switches to it. |
| `git branch --show-current` | Prints the branch you are on. |
| `uv run python -c "..."` | Runs a short Python check inside the project's environment; Steps 12 and 13 use it to call `map_repo` through an in-memory client. |
| `uv run python -m cartographer.probe` | Lists everything the server offers and calls one cheap tool. |
| `uv pip install -e ".[dev]"` | Reinstalls the project, which writes the new `cartographer-mcp` command into `.venv/bin/`. |
| `ls -l .venv/bin/cartographer-mcp` | Confirms the new command exists. |
| `.venv/bin/cartographer-mcp` | Starts the server exactly as an editor will; it waits on stdin until you press Ctrl-C. |
| `uv run pytest -q tests/test_server.py` | Runs only the server tests, quietly. |
| `uv run pytest -q` | Runs the whole test suite, quietly. |
| `CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET" uv run python -m cartographer.probe` | Runs the probe with the server serving click. |
| `read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k` | Loads your API key into this shell without echoing it or saving it anywhere (zsh; bash uses `read -rsp "OpenRouter key: " k`). |
| `claude mcp add --env CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET" --transport stdio cartographer -- <path>/.venv/bin/cartographer-mcp` | Registers the server with Claude Code under the name `cartographer`, serving click. |
| `claude mcp list` | Lists every registered server with its exact command. |
| `claude` | Starts Claude Code in this shell, so the server it launches inherits these variables. |
| `/mcp` | Typed inside a Claude Code session: shows the MCP servers it knows and their status. |
| `uv run ruff check . && uv run ruff format .` | Lints the project, then reformats it if the lint passed. |
| `uv run mypy src` | Type-checks the package in strict mode. |
| `git add -A` | Stages every change, new files included. |
| `git commit -m "..."` | Records the staged changes as one commit. |
| `git merge day-11-server-worth-keeping` | Brings today's branch into `main`. |
| `git tag day-11` | Names today's finished commit so you can return to it. |
| `git log --oneline -1` | Shows the newest commit in one line. |
| `git tag -l "day-*"` | Lists the day tags, to confirm today's is there. |

New tools today: [claude](TOOLS.md#claude), [cartographer](TOOLS.md#cartographer)

## Step 1 — Start a branch for the day

**Where:** `~/workspace/personal/cartographer`, in a terminal.
**Why this step exists:** every day's work lands on its own branch, so the day is one
reviewable diff.

**Run this:**

    cd ~/workspace/personal/cartographer
    git checkout main
    git checkout -b day-11-server-worth-keeping

**What each part does:**

- `cd ~/workspace/personal/cartographer` moves you into the project. Every relative path on
  this page is relative to this directory.
- `git checkout main` switches to `main`, where yesterday's work was merged.
- `git checkout -b day-11-server-worth-keeping` creates a new branch from `main` and switches
  to it. `-b` is "create, then switch".

**Check it:**

    git branch --show-current

It prints `day-11-server-worth-keeping`. If it prints `main`, the last command failed —
usually because the branch already exists from an earlier attempt.

## Step 2 — Give the server the imports and constants `map_repo` needs

**Where:** `src/cartographer/server.py` — edit to an existing file.
**Why this change exists:** it is the MCP server: the one module that puts a protocol boundary
around cartographer's tools so a client outside this process can call them.

Open the file. In its import block, put `import asyncio` and `import os` above `import pathlib`,
and `import threading` below `import sys`, so the standard-library imports stay alphabetical. Put
`import httpx` directly above `from mcp.server import MCPServer`. Change `from cartographer import
tools` to `from cartographer import mapper, tools`, and add the `InvalidReport` import below the
`source_files` one. Then add the
two constants directly below `MAX_OUTLINED = 200`, before the line
`mcp = MCPServer("cartographer")`.

Last, find yesterday's `attempt` and change its `except` line to
`except (tools.ToolError, InvalidReport, httpx.HTTPError) as error:`.

**Add this code:**

    import asyncio
    import os
    import threading

    import httpx

    from cartographer import mapper
    from cartographer.records import InvalidReport

    MAX_TURNS = 20
    MAPPING = threading.Lock()

**What each part does:**

- `import asyncio` brings in Python's standard library for asynchronous code. You need one
  thing from it today: `asyncio.to_thread`, which runs a blocking function on a worker thread.
- `import os` is for `os.environ`, the mapping of environment variables the process was
  started with. `map_repo` checks it for the API key before spending anything.
- `import threading` is for `threading.Lock`, the lock the worker thread takes.
- `import httpx` and `InvalidReport` are for `attempt`. A map can now fail because the provider
  refuses a request (`httpx.HTTPError`, which covers a rate limit and a timeout) or because the
  model never returned a valid map (`InvalidReport`). Adding both to the `except` line lets
  the client read the reason; otherwise the SDK hides it.
- `from cartographer import mapper` imports the week-one mapper **as a module object**, not
  `from cartographer.mapper import map_repo`. The difference decides whether today's tests
  need a network. A test can replace an attribute on a module (`server.mapper.map_repo =
  stub`), and every call written as `mapper.map_repo(...)` looks the attribute up at call time,
  so it gets the stub. Had you imported the function by name, `server.py` would hold its own
  reference to the original and patching the module would change nothing here.
- `MAX_TURNS = 20` is the ceiling on how many exploration turns one `map_repo` call may spend.
  A **turn** is one round trip to the model. A map can also use one forced answer and up to three
  synthesis requests, so 20 turns is up to 24 requests.
- `MAPPING = threading.Lock()` creates one lock shared by the whole process. A **lock** lets
  only one holder through at a time; anyone else who tries to enter waits until it is
  released. It exists because `mapper.map_repo` repoints a module-level global (more in
  Step 4). It is a *thread* lock, not an `asyncio.Lock`, because the code that repoints the
  global runs on a worker thread, and the lock has to be held by the thing doing the
  damage. Step 3 shows why that matters.

**Check it:**

    uv run python -c "from cartographer import server; print(server.MAX_TURNS, server.MAPPING)"

It prints `20` and something like `<unlocked _thread.lock object at 0x...>`. An
`ImportError` here means an import line went in with a typo; a circular-import error would
mean `mapper` imports `server`, which it must not.

## Step 3 — Add the worker that runs a map and puts the sandbox back

**Where:** `src/cartographer/server.py` — edit to an existing file.
**Why this change exists:** `server.py` is the MCP server; this addition is the blocking part of `map_repo`, kept in a plain
synchronous function so it can be handed to a worker thread, and so the sandbox restore lives
in exactly one place.

Find the tool function `read_repo_file` (the last of yesterday's four tools). Add this below
it, leaving two blank lines before and after, as with the other top-level functions.

**Add this code:**

    def rendered_map(root: pathlib.Path, max_turns: int) -> str:
        with MAPPING:
            previous = tools.SANDBOX
            try:
                return mapper.render(mapper.map_repo(root, max_turns=max_turns))
            finally:
                tools.set_sandbox(previous)

**What each part does:**

- `def rendered_map(root: pathlib.Path, max_turns: int) -> str:` takes an already-checked
  directory and a turn budget, and returns the finished map as markdown text. It has no
  decorator: the client never sees it. Only the tool in the next step does.
- `with MAPPING:` takes the lock for the whole map, and releases it when the block ends,
  however it ends. `mapper.map_repo` calls `tools.set_sandbox(root)`, and `tools.SANDBOX` is
  a module global; two concurrent maps would fight over it and produce a map of a repository
  neither caller asked about. The lock is taken *here*, inside the function the worker thread
  runs, rather than around the `await` in the tool. If a client cancels a call, the awaiting
  coroutine stops but the thread keeps going until the map finishes; a lock held by the
  coroutine would be released at that moment and let a second map start while the first
  thread is still repointing the sandbox. Held by the thread, it is released only when the
  sandbox has really been put back.
- `previous = tools.SANDBOX` remembers which repository the server is serving. `tools.SANDBOX`
  is the module-level path every reader tool is confined to; it was set from
  `CARTOGRAPHER_ROOT` when the process started.
- `mapper.map_repo(root, max_turns=max_turns)` is week one's whole pipeline: it calls
  `tools.set_sandbox(root)`, explores with the model, and synthesises a `RepoMap` record.
  `mapper.render(...)` turns that record into the markdown `mapper.main` used to write to
  `maps/`.
- `try: ... finally: tools.set_sandbox(previous)` puts the sandbox back whether the map
  succeeded, raised, or was interrupted. Without it, one `map_repo` call silently repoints
  every *other* tool on the server at the mapped repository for the rest of the process's
  life. The client would have no way to know: `list_repo_files` keeps answering, just about the
  wrong repository. There are two tests for this in Step 10.
- `return` inside the `try` hands the markdown back; the `finally` still runs before the
  function actually returns.

**Check it:** nothing to run yet on its own — Step 10's
`test_map_repo_puts_back_the_root_the_other_tools_serve` is this function's check.

## Step 4 — Add the `map_repo` tool

**Where:** `src/cartographer/server.py` — edit to an existing file.
**Why this change exists:** `server.py` is the MCP server, and this addition is the expensive tool, the one that produces the onboarding
map the project exists for, now callable by any MCP client instead of only from a terminal.

Add this directly below `rendered_map`.

**Add this code:**

    @mcp.tool()
    async def map_repo(root: str, max_turns: int) -> str:
        """Explore a repository from scratch and return a full onboarding map: entry points,
        the symbols that carry the weight, how data moves, where a first change would go, and
        the evidence behind each claim. Takes an absolute path to a repository on this
        machine, and a turn budget between 1 and 20 - higher values are clamped. This is the
        expensive tool: it makes many model calls and takes a minute or more. For a question
        about one file or one symbol, use outline_python_file and read_python_symbol instead.
        """
        if not os.environ.get("OPENROUTER_API_KEY"):
            raise ToolError(
                "OPENROUTER_API_KEY is not set in this server's environment. A server launched "
                "by an editor may not inherit your shell's exports."
            )
        target = pathlib.Path(root).expanduser().resolve()
        if not target.is_dir():
            raise ToolError(f"{root} is not a directory")
        budget = min(max(max_turns, 1), MAX_TURNS)
        return await asyncio.to_thread(attempt, rendered_map, target, budget)

**What each part does:**

- `@mcp.tool()` registers the function on the server. The SDK reads the function's name, its
  type hints and its docstring, and builds the tool listing a client receives: name
  `map_repo`, an input schema with two required fields (`root`, a string, and `max_turns`, an
  integer), and the docstring as the description.
- `async def` makes this a **coroutine function**: the SDK awaits it on the server's **event
  loop** — the single loop that runs all of the server's asynchronous work, one piece at a
  time, switching only at an `await`. `mapper.map_repo` blocks on `httpx.post` for a minute or
  more in total. Called directly inside an `async def`, that would hold the loop for the whole
  run, so the last line hands it to a thread. A plain `def` tool would also be safe on `mcp` 2.x,
  because the SDK runs those on a worker thread; version 1 did not. Measured with a two-second
  stand-in for the mapper, a cheap request was answered after 0.08 s with `def`, 2.06 s with
  `async def` and no thread, and 0.09 s with `async def` and `to_thread`.
- `root: str, max_turns: int` — two parameters and **no defaults**. A Python default would
  become an optional field in the generated schema, and an optional field is one the model can
  silently omit. Requiring `max_turns` forces the caller to state a budget.
  `root` is a tool argument because per-call state has to travel in the call.
  **Known gap:** nothing limits which directory a caller names, and what the agent reads there is
  sent to the model provider.
- The docstring is the description on the wire. It states what comes back, the units of the
  limit ("between 1 and 20"), the cost ("a minute or more"), and names the cheap tools to use
  instead — the description rules from the tool-design day, applied to the one tool where a
  wrong choice costs money.
- `if not os.environ.get("OPENROUTER_API_KEY"): raise ToolError(...)` — the key check comes first
  and raises the SDK's own error, so the client can read the message. `.get` returns `None` for
  a missing variable, and `not` is true for both `None` and an empty string, so
  `OPENROUTER_API_KEY=""` is refused here too. A client that launches this server as a subprocess
  may pass on only a limited set of environment variables. Without the check, `agent.post` raises
  a `KeyError` on its first line, and the client sees only `Error executing tool map_repo`. The
  message names the variable, because the person reading it is going to be confused.
- `target = pathlib.Path(root).expanduser().resolve()` turns the caller's string into an
  absolute path: `expanduser` turns a leading `~` into your home directory, `resolve` makes it
  absolute and follows symlinks. A relative `root` would be resolved against whatever directory
  the editor launched the server from, which is why the description asks for an absolute path.
- `if not target.is_dir(): raise ToolError(...)` refuses before anything is spent. It quotes the
  caller's own spelling, so the model can see what it sent.
- `budget = min(max(max_turns, 1), MAX_TURNS)` **clamps** the number: `max(..., 1)` lifts zero
  or a negative up to 1, and `min(..., MAX_TURNS)` cuts anything above 20 down to 20. The turn
  budget is a model-supplied number that controls how many paid calls you make, so it is not
  passed through.
- `return await asyncio.to_thread(attempt, rendered_map, target, budget)` runs
  `attempt(rendered_map, target, budget)` on a separate **thread** (a second line of execution
  inside the same process) and lets the event loop keep serving other requests while it waits.
  `attempt` is yesterday's shared helper: a provider error or an invalid map comes back as a
  message the client can read. The worker takes `MAPPING` itself (Step 3), so a second map that
  arrives while one is running waits on its own thread, and the event loop stays free either way.
- **No file is written.** `mapper.main` writes `maps/<name>.md` because it runs from the repo
  root and you asked it to. A server does not know its working directory — an editor may launch
  it from anywhere — so a relative write could land in any directory. The tool returns
  the markdown and the client keeps it.

One honest limit of this design: the lock serialises maps against maps, not against the cheap
tools. While a map is running, `tools.SANDBOX` points at the mapped repository, so a
`list_repo_files` call that arrives mid-map is answered about that repository. The `finally`
bounds the damage to the length of the run; it does not remove it. This was checked: a listing made
during a held map named click's files, and one made after it named the served project's. Write that down in your
notes rather than discovering it from a confusing answer.

**Check it:**

    uv run python -m cartographer.probe

The tool list now includes `tool     map_repo` between `list_repo_files` and
`outline_python_file`. If it is missing, the `@mcp.tool()` line is absent or the function
was pasted inside another function.

## Step 5 — Add the onboarding prompt

**Where:** `src/cartographer/server.py` — edit to an existing file.
**Why this change exists:** `server.py` is the MCP server, and this addition is the routing advice a person can pick from a menu, so a
narrow question goes to the cheap tools instead of the expensive one.

Find the prompt function `explain_symbol` from yesterday and add this directly below it, above
`def main()`.

**Add this code:**

    @mcp.prompt()
    def onboarding_questions(question: str) -> str:
        """Answer a newcomer's question about this repository, grounded in the code."""
        return (
            f"Question about this repository: {question}\n\n"
            f"Attach {OUTLINE_URI} first. It is every symbol in the repository with its line "
            f"range, and it will usually tell you which file to open. Then use "
            f"outline_python_file and read_python_symbol to read only the definitions you "
            f"need, and read_repo_file for anything that is not Python.\n\n"
            f"Answer with file paths and the line numbers the tools returned. Where the "
            f"repository does not answer the question, say so; do not fill the gap. Do not "
            f"call map_repo unless the question is asking for a whole overview - it is slow "
            f"and it spends model tokens."
        )

**What each part does:**

- `@mcp.prompt()` registers a **prompt**: a reusable message template the server offers. A
  prompt is the primitive the *user* controls — a person picks it out of a menu in the client,
  fills in the blanks, and the client sends the resulting text to the model. Nothing on the
  server calls a model here.
- `def onboarding_questions(question: str) -> str:` — one argument, so the client shows one
  blank to fill. The function name becomes the prompt's name and the docstring its description
  in the menu.
- The returned string is several f-string pieces that Python joins into one. Line by line:
  - `Question about this repository: {question}` puts the person's question first.
  - `Attach {OUTLINE_URI} first...` names the `cartographer://outline` resource (the constant
    from yesterday) and says why: it lists every symbol with its line range, so it usually
    points at the right file before anything is read.
  - `Then use outline_python_file and read_python_symbol ... and read_repo_file for anything
    that is not Python` names the cheap tools in the order they should be used.
  - `Answer with file paths and the line numbers the tools returned` asks for checkable
    citations rather than prose.
  - `Where the repository does not answer the question, say so; do not fill the gap` tells the
    model what to do at the edge of its evidence, which is where models invent.
  - `Do not call map_repo unless the question is asking for a whole overview` forbids the
    expensive tool for narrow questions, and says why.

Every line is routing. A user picks it from a menu; that is what makes a prompt the right
primitive for it rather than another paragraph inside a tool description.

**Check it:**

    uv run python -m cartographer.probe

The listing now ends its prompt section with `prompt   onboarding_questions` under
`prompt   explain_symbol`.

## Step 6 — Declare a console entry point

**Where:** `pyproject.toml` — edit to an existing file.
**Why this change exists:** it is the project's packaging definition: name, dependencies, and
now the commands installing the package creates.

Add this as a new section directly below the `[project.optional-dependencies]` block and above
`[build-system]`.

**Add this code:**

    [project.scripts]
    cartographer-mcp = "cartographer.server:main"

**What each part does:**

- `[project.scripts]` is the standard table for console commands. When the package is
  installed, the build backend (`hatchling`, from the first day's `pyproject.toml`) writes a
  small executable for each entry into the virtual environment's `bin/` directory.
- `cartographer-mcp = "cartographer.server:main"` means: create a command called
  `cartographer-mcp` that imports the module `cartographer.server` and calls its `main`
  function. `main` prints the served root to stderr and calls `mcp.run()`, which defaults to
  stdio.

This exists because an MCP client launches a **command**, and
`uv run python -m cartographer.server` is not one — it is three arguments and a working
directory assumption. A single absolute path to an executable that already knows its own
interpreter is the thing you can paste into an editor's config and have work.

**Check it:** Step 7 installs it and runs it.

## Step 7 — Reinstall, then start the command once by hand

**Where:** `~/workspace/personal/cartographer`, in a terminal.
**Why this step exists:** the script in Step 6 only appears once the package is reinstalled,
and you want to see it start cleanly before an editor tries.

**Run this:**

    uv pip install -e ".[dev]"
    ls -l .venv/bin/cartographer-mcp

Then:

    .venv/bin/cartographer-mcp

**What each part does:**

- `uv pip install -e ".[dev]"` reinstalls the project. `-e` is an **editable** install: the
  environment points at your `src/` directory, so code edits take effect without reinstalling —
  but new entry points still need this one reinstall to be written. `".[dev]"` means "this
  directory, plus the `dev` extras" (pytest, ruff, mypy).
- `ls -l .venv/bin/cartographer-mcp` confirms the executable now exists.
- `.venv/bin/cartographer-mcp` runs the server exactly as an editor will. On stdio it then sits
  waiting for JSON-RPC on its standard input, which is why it appears to hang.

**Check it:** you should see one line on stderr and then nothing:

    [cartographer] serving /Users/you/workspace/personal/cartographer

`Ctrl-C` out of it. If `ls` says "No such file", the reinstall did not pick up
`[project.scripts]` — check the section name is spelled exactly. If anything appears on
stdout, fix it first: under stdio nothing may go there that is not a valid MCP message.

The server serves the directory it was started in when `CARTOGRAPHER_ROOT` is not set. An editor
may start it anywhere, so always set that variable in the client's configuration.

## Step 8 — Add a sample map to the server tests

**Where:** `tests/test_server.py` — edit to an existing file.
**Why this change exists:** it tests the server through a real in-process MCP client, so what it
checks is what a client actually receives.

Open the file. Add `import threading` and `import time` below `import pathlib`, and `import httpx`
above `import pytest`. Change the existing `from cartographer import probe, server, tools` line to
`from cartographer import agent, probe, server, tools`, add the `records` import below it, then add `SAMPLE_MAP` below the imports
and above `def rpc(...)`.

**Add this code:**

    from cartographer.records import Finding, RepoMap, Symbol

    SAMPLE_MAP = RepoMap(
        repository="click",
        entry_points=["src/click/core.py"],
        key_symbols=[
            Symbol(
                name="Command",
                kind="class",
                file="src/click/core.py",
                line=959,
                role="the unit every command decorator produces",
            )
        ],
        data_flow=["argv reaches Command.main", "a Context is built"],
        first_change="add a ParamType subclass in src/click/types.py",
        findings=[
            Finding(
                claim="core.py holds the command model",
                evidence="src/click/core.py:959",
                confidence="high",
            )
        ],
    )

**What each part does:**

- `from cartographer.records import Finding, RepoMap, Symbol` imports the typed records from
  the structured-output day: `Symbol` (a named definition with its file and line), `Finding`
  (a claim, the evidence for it, and a confidence), and `RepoMap` (the whole map).
- `SAMPLE_MAP = RepoMap(...)` is a fixed, hand-written map, so the tests can check what
  `map_repo` renders without asking a model to produce one. Each field matches a section of
  `mapper.render`'s output: `repository` becomes the `# click` title, `entry_points` the entry
  list, `key_symbols` the weight-bearing symbols, `data_flow` the numbered steps,
  `first_change` the first-change paragraph, and `findings` the claims with their evidence.
- The values are deliberately specific — `line=959`, `"argv reaches Command.main"` — because
  Step 10 asserts on those exact strings in the rendered markdown. They match click `8.5.0`,
  where `class Command` starts on line 959 of `src/click/core.py`, but nothing reads the disk:
  this is test data.

**Check it:**

    uv run pytest -q tests/test_server.py

The same tests pass as yesterday, except `test_the_server_advertises_the_four_read_tools`, which
Step 10 replaces: nothing uses `SAMPLE_MAP` yet. A `TypeError` about an unexpected
keyword means a field name differs from the `RepoMap` definition in `records.py`.

## Step 9 — Add a fixture that replaces the expensive mapper

**Where:** `tests/test_server.py` — edit to an existing file.
**Why this change exists:** `tests/test_server.py` tests the server through a real client; this fixture makes every `map_repo` test run offline and for free, while still
reproducing the real mapper's one dangerous side effect.

Add this below the existing `repo` fixture.

**Add this code:**

    @pytest.fixture
    def stub_mapper(
        monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
    ) -> list[tuple[pathlib.Path, int]]:
        calls: list[tuple[pathlib.Path, int]] = []

        def fake_map_repo(root: pathlib.Path, max_turns: int = 14) -> RepoMap:
            calls.append((root, max_turns))
            tools.set_sandbox(root)
            return SAMPLE_MAP

        monkeypatch.setattr(tools, "SANDBOX", tmp_path.resolve())
        monkeypatch.setenv("OPENROUTER_API_KEY", "not-a-real-key")
        monkeypatch.setattr(server.mapper, "map_repo", fake_map_repo)
        return calls

**What each part does:**

- `@pytest.fixture` makes `stub_mapper` something a test asks for by naming it as a parameter;
  pytest runs this setup first and hands the test its return value.
- `monkeypatch` is pytest's tool for temporary changes: everything changed through it is put
  back after each test. `tmp_path` is a fresh empty directory per test.
- `calls: list[tuple[pathlib.Path, int]] = []` is the record of every call the stub receives,
  as `(root, max_turns)` pairs. Returning it lets a test assert on exactly what reached the
  mapper.
- `def fake_map_repo(root, max_turns=14) -> RepoMap:` has the same signature as the real
  `mapper.map_repo`, so `rendered_map` cannot tell the difference.
- `calls.append((root, max_turns))` records the call.
- `tools.set_sandbox(root)` reproduces the real mapper's side effect on purpose. A stub that
  skipped it would let the sandbox-restore test pass with the `finally` block deleted, and a
  test that cannot fail is worse than no test.
- `return SAMPLE_MAP` returns the fixed map from Step 8.
- `monkeypatch.setattr(tools, "SANDBOX", tmp_path.resolve())` points the sandbox at the empty
  temporary directory, and — because it goes through `monkeypatch` — restores the original
  after the test, even though `set_sandbox` inside the stub reassigns the global directly.
- `monkeypatch.setenv("OPENROUTER_API_KEY", "not-a-real-key")` gets past `map_repo`'s key
  check. The value is never sent anywhere, because the stub replaces everything that would
  send it.
- `monkeypatch.setattr(server.mapper, "map_repo", fake_map_repo)` swaps the real mapper for the
  stub on the module object `server.py` imported. This is why Step 2 imported `mapper` as a
  module.
- `return calls` hands the record to the test.

**Check it:**

    uv run pytest -q tests/test_server.py

The same result as Step 8. A fixture does nothing until a test names it.

## Step 10 — Replace the tool-name test, and add ten `map_repo` and prompt tests

**Where:** `tests/test_server.py` — edit to an existing file.
**Why this change exists:** `tests/test_server.py` tests the server through a real client; these tests pin the decisions in `map_repo` and the routing in
the new prompt, each as a check that fails if someone undoes it.

Find yesterday's `test_the_server_advertises_the_four_read_tools` and delete it. Put the first
test below in its place, then add the other ten after the last existing test in the file.

**Add this code:**

    def test_the_server_advertises_four_cheap_tools_and_one_expensive_one() -> None:
        assert sorted(tool.name for tool in advertised_tools()) == [
            "list_repo_files",
            "map_repo",
            "outline_python_file",
            "read_python_symbol",
            "read_repo_file",
        ]

    def test_map_repo_warns_about_what_it_costs_and_names_the_cheap_alternative() -> None:
        expensive = named("map_repo")

        assert "a minute or more" in expensive.description
        assert "read_python_symbol" in expensive.description
        assert sorted(expensive.input_schema["required"]) == ["max_turns", "root"]

    def test_map_repo_renders_the_map_it_was_given(
        stub_mapper: list[tuple[pathlib.Path, int]], tmp_path: pathlib.Path
    ) -> None:
        target = tmp_path / "click"
        target.mkdir()

        text = probe.text_of(call("map_repo", {"root": str(target), "max_turns": 6}))

        assert text.startswith("# click")
        assert "`src/click/core.py:959` **Command** (class)" in text
        assert "1. argv reaches Command.main" in text
        assert stub_mapper == [(target.resolve(), 6)]

    def test_map_repo_puts_back_the_root_the_other_tools_serve(
        monkeypatch: pytest.MonkeyPatch,
        stub_mapper: list[tuple[pathlib.Path, int]],
        tmp_path: pathlib.Path,
    ) -> None:
        served = tmp_path / "served"
        other = tmp_path / "other"
        served.mkdir()
        other.mkdir()
        monkeypatch.setattr(tools, "SANDBOX", served.resolve())

        call("map_repo", {"root": str(other), "max_turns": 4})

        assert tools.SANDBOX == served.resolve()

    def test_a_provider_failure_is_readable_and_leaves_the_served_root_alone(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path, tmp_path: pathlib.Path
    ) -> None:
        def refused(*_: Any, **__: Any) -> dict[str, Any]:
            raise httpx.HTTPError("429 Too Many Requests")

        other = tmp_path / "other"
        other.mkdir()
        monkeypatch.setenv("OPENROUTER_API_KEY", "not-a-real-key")
        monkeypatch.setattr(agent, "post", refused)

        result = call("map_repo", {"root": str(other), "max_turns": 4})

        assert probe.failed(result) is True
        assert "429 Too Many Requests" in probe.text_of(result)
        assert tools.SANDBOX == repo.resolve()

    def test_a_cheap_tool_is_answered_while_a_map_is_running(
        monkeypatch: pytest.MonkeyPatch,
        stub_mapper: list[tuple[pathlib.Path, int]],
        tmp_path: pathlib.Path,
    ) -> None:
        finish = threading.Event()

        def held(root: pathlib.Path, max_turns: int = 14) -> RepoMap:
            assert finish.wait(timeout=5)
            return SAMPLE_MAP

        async def action() -> tuple[bool, str]:
            async with Client(server.mcp) as client:
                arguments = {"root": str(tmp_path), "max_turns": 1}
                mapping = asyncio.create_task(client.call_tool("map_repo", arguments))
                await asyncio.sleep(0.05)
                await client.call_tool("list_repo_files", {"pattern": "*.py"})
                still_mapping = not mapping.done()
                finish.set()
                return still_mapping, probe.text_of(await mapping)

        monkeypatch.setattr(server.mapper, "map_repo", held)

        still_mapping, text = asyncio.run(action())

        assert still_mapping
        assert text.startswith("# click")

    def test_two_maps_never_run_at_the_same_time(
        monkeypatch: pytest.MonkeyPatch,
        stub_mapper: list[tuple[pathlib.Path, int]],
        tmp_path: pathlib.Path,
    ) -> None:
        running: list[pathlib.Path] = []
        overlaps: list[int] = []

        def slow(root: pathlib.Path, max_turns: int = 14) -> RepoMap:
            running.append(root)
            time.sleep(0.05)
            overlaps.append(len(running))
            running.remove(root)
            return SAMPLE_MAP

        async def action() -> None:
            async with Client(server.mcp) as client:
                arguments = {"root": str(tmp_path), "max_turns": 1}
                await asyncio.gather(*(client.call_tool("map_repo", arguments) for _ in range(2)))

        monkeypatch.setattr(server.mapper, "map_repo", slow)

        asyncio.run(action())

        assert overlaps == [1, 1]

    def test_map_repo_clamps_a_turn_budget_it_did_not_choose(
        stub_mapper: list[tuple[pathlib.Path, int]], tmp_path: pathlib.Path
    ) -> None:
        target = tmp_path / "click"
        target.mkdir()

        call("map_repo", {"root": str(target), "max_turns": 500})

        assert stub_mapper == [(target.resolve(), server.MAX_TURNS)]

    def test_map_repo_refuses_a_root_that_is_not_a_directory(
        stub_mapper: list[tuple[pathlib.Path, int]], tmp_path: pathlib.Path
    ) -> None:
        result = call("map_repo", {"root": str(tmp_path / "absent"), "max_turns": 6})

        assert probe.failed(result) is True
        assert "not a directory" in probe.text_of(result)
        assert stub_mapper == []

    def test_map_repo_names_the_variable_when_the_server_has_no_key(
        monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
    ) -> None:
        monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

        result = call("map_repo", {"root": str(tmp_path), "max_turns": 6})

        assert probe.failed(result) is True
        assert "OPENROUTER_API_KEY" in probe.text_of(result)

    def test_the_onboarding_prompt_routes_to_the_cheap_path_first() -> None:
        text = probe.prompt_text(
            fetch_prompt("onboarding_questions", {"question": "how does argument parsing work"})
        )

        assert "how does argument parsing work" in text
        assert "cartographer://outline" in text
        assert "read_python_symbol" in text
        assert "Do not call map_repo" in text

**What each part does:**

All of these use helpers written earlier in the week: `advertised_tools()` lists tools,
`named(...)` picks one by name, `call(...)` calls a tool, and `fetch_prompt(...)` fetches a
prompt — each through a fresh in-process `Client`. `probe.text_of` and `probe.prompt_text`
pull the text out of the SDK's result objects.

- `test_the_server_advertises_four_cheap_tools_and_one_expensive_one` replaces yesterday's
  four-name assertion with five. It sorts the names because nothing in the protocol promises a
  listing order.
- `test_map_repo_warns_about_what_it_costs_and_names_the_cheap_alternative` checks that the
  docstring survived the trip as the description (`"a minute or more"`,
  `"read_python_symbol"`), and that both parameters are required in the generated schema —
  put a default on either and it turns red.
- `test_map_repo_renders_the_map_it_was_given` makes a real `click` directory under
  `tmp_path` (so the `is_dir` check passes), calls the tool with `max_turns` 6, and checks
  three lines of `mapper.render`'s markdown built from `SAMPLE_MAP`: the title, the key-symbol
  line in its exact format, and the first numbered data-flow step. The last assertion checks
  the stub was called once, with the *resolved* path and the unclamped 6.
- `test_map_repo_puts_back_the_root_the_other_tools_serve` sets the served root to `served`, maps `other` (the stub repoints the
  sandbox there, as the real mapper would), and asserts the sandbox is back on `served`
  afterwards. Delete the `finally` in `rendered_map` and every other tool on a long-lived server
  starts answering about the last repository anyone mapped, with no error anywhere.
- `test_a_provider_failure_is_readable_and_leaves_the_served_root_alone` runs the **real** mapper and
  replaces only `agent.post`, the function that talks to the provider, with one that raises an
  error. It checks that the client can read the error and that the served root is back. No request
  is sent.
- `test_a_cheap_tool_is_answered_while_a_map_is_running` uses a stand-in mapper that waits for a
  `threading.Event`, a flag one thread sets and another waits on. While it waits, the test calls
  `list_repo_files` and checks the map is still not done. Remove `to_thread` and it fails.
- `test_two_maps_never_run_at_the_same_time` starts two maps together with `asyncio.gather` and
  records how many are inside the mapper at once. Remove `with MAPPING:` and it fails.
- `test_map_repo_clamps_a_turn_budget_it_did_not_choose` asks for 500 turns and asserts that
  `server.MAX_TURNS` (20) is what reached `mapper.map_repo`. It asserts on the stub's record,
  not on the tool's return value, because that is the only place the clamp is observable — and
  500 turns is a mistake to find in a test.
- `test_map_repo_refuses_a_root_that_is_not_a_directory` points at a path that does not exist
  and checks for the error text. Its last line, `stub_mapper == []`, is the point: not that an
  error came back, but that nothing was spent getting it.
- `test_map_repo_names_the_variable_when_the_server_has_no_key` removes the key with
  `monkeypatch.delenv(..., raising=False)` (`raising=False` means "do not fail if it was
  already unset") and checks the error names `OPENROUTER_API_KEY`. It does not need
  `stub_mapper`, because the key check returns before the mapper is reached.
- `test_the_onboarding_prompt_routes_to_the_cheap_path_first` fills the prompt's one blank and
  checks the question came through, the outline resource is named, the cheap tool is named,
  and the expensive tool is forbidden.

**Check it:**

    uv run pytest -q

Everything passes: 85 in the recorded build, 31 of them in this file. The whole file is still
offline: every test replaces either the mapper or the function that talks to the provider. If the sandbox test fails, check that the `finally` in
`rendered_map` calls `tools.set_sandbox(previous)`.

## Step 11 — Confirm the pinned test repository and look at the new surface

**Where:** `~/workspace/personal/cartographer`, in a terminal.
**Why this step exists:** before any editor is involved, confirm the server advertises
exactly what you think, against a repository it has never seen.

**Run this:**

    git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD

Then the probe, to see the new surface:

    CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET" uv run python -m cartographer.probe

**What each part does:**

- There is no clone. click, the series' test repository, was cloned on day 00 and pinned to
  release `8.5.0`; `$CARTOGRAPHER_TARGET` holds its path.
- `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` prints the exact commit you have. `-C` runs git
  as if started in that directory. It must be `8b19813f2bfca99f1018a587a8cf54fc959f2e5d`: a
  measurement against a moving target is meaningless.
- `CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET" uv run python -m cartographer.probe` sets the environment
  variable for this one command only, so the server process serves click. The probe connects an
  in-process client, lists every tool, resource, template and prompt, and calls
  `list_repo_files` once.

**Check it:** the `root` line shows the full path `echo "$CARTOGRAPHER_TARGET"` prints, shown
here as `~/workspace/personal/targets/click`:

    root     ~/workspace/personal/targets/click
    tool     list_repo_files
    tool     map_repo
    tool     outline_python_file
    tool     read_python_symbol
    tool     read_repo_file
    resource cartographer://index
    resource cartographer://outline
    template repo://{path}
    prompt   explain_symbol
    prompt   onboarding_questions
    call     list_repo_files('*.py')  failed=False
    ...

Five tools, two resources, one template, two prompts. If `root` shows your project directory,
the variable did not reach the process — check there is no space around `=`.

## Step 12 — Run one real map through the protocol

**Where:** `~/workspace/personal/cartographer`, in a terminal where `OPENROUTER_API_KEY` is
exported (the same hidden `read -rs` prompt from the first day).
**Why this step exists:** this is the one end-to-end run that spends real model calls, made
through an MCP client rather than through `mapper.main`. With 10 turns it uses up to 14 requests.

**Run this:**

    CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET" uv run python -c "
    import asyncio
    from mcp import Client
    from cartographer import probe, server

    async def go() -> None:
        async with Client(server.mcp) as client:
            result = await client.call_tool('map_repo', {'root': '$CARTOGRAPHER_TARGET', 'max_turns': 10})
            print(probe.text_of(result))

    asyncio.run(go())
    "

**What each part does:**

- `uv run python -c "..."` runs the quoted Python as a one-off script inside the project's
  environment. Because the script sits in double quotes, the shell replaces
  `$CARTOGRAPHER_TARGET` with the target's path before Python sees it, so `'root'` arrives as a
  plain absolute path.
- `from mcp import Client` is the SDK's client. `Client(server.mcp)` connects to the server
  object **in this process** — no subprocess, no stdio framing — and `async with` opens and
  closes that connection.
- `await client.call_tool('map_repo', {...})` sends a `tools/call` request with the two
  required arguments: the repository and a budget of 10 turns.
- `print(probe.text_of(result))` prints the text content of the result: the markdown map.
- `asyncio.run(go())` starts an event loop, runs `go` to completion, and closes the loop.

**Check it:** this has not been run for the recorded build yet. It should print a markdown map — `# click`, then entry points,
key symbols, data flow, first change, and claims — the same shape `mapper.main` produced in
week one. If it prints a message ending `not JSON`, the map did not fit in the output cap, as on
Day 08; `CARTOGRAPHER_MAX_TOKENS` raises it. If it says `OPENROUTER_API_KEY is not set`, the key
check is working and your terminal has no key exported.

## Step 13 — Confirm the sandbox survived the map

**Where:** `~/workspace/personal/cartographer`, same terminal.
**Why this step exists:** this is the failure the tests exist for, checked once for real.

**Run this:**

    CARTOGRAPHER_ROOT="$PWD" uv run python -c "
    import asyncio
    from mcp import Client
    from cartographer import probe, server

    async def go() -> None:
        async with Client(server.mcp) as client:
            await client.call_tool('map_repo', {'root': '$CARTOGRAPHER_TARGET', 'max_turns': 1})
            print(probe.text_of(await client.read_resource('cartographer://index')).splitlines()[0])

    asyncio.run(go())
    "

**What each part does:**

- `CARTOGRAPHER_ROOT="$PWD"` makes the server serve *this* project, the cartographer
  repository you are standing in. `$PWD` is the shell's name for the current directory.
- `map_repo` is then pointed at a different repository, the target, with a one-turn budget so
  the map is as cheap as possible. Two different roots are the whole point: if the server
  served the target too, the check below would pass even with the `finally` deleted.
- `await client.read_resource('cartographer://index')` reads the index resource after the map
  has finished. Its first line is `root <the sandbox path>`.
- `.splitlines()[0]` keeps only that first line.

This spends 2 to 5 model requests. If you would rather spend none, the test
`test_a_provider_failure_is_readable_and_leaves_the_served_root_alone` runs the real mapper with
only the network call replaced by an error, and checks the same thing.

**Check it:** the line it prints must be `root` followed by your cartographer project's path —
what `echo "$PWD"` prints — not the target's. If it names the target, `rendered_map` did not
put the sandbox back.

## Step 14 — Register the server with Claude Code

**Where:** `~/workspace/personal/cartographer`, in a terminal. Skip to Step 15 if you use
Claude Desktop instead; do both if you want to see how differently they handle the
environment.
**Why this step exists:** registration tells the editor which command to launch as an MCP
server, and the launch is where the environment question gets decided.

Pass the root explicitly with `--env`, so it does not depend on what the client passes on. The key
is different: do not write it into a config file. Export it in the shell you start Claude Code from.
Claude Code's docs describe an option that strips credentials from the environment of stdio MCP
servers, which implies they are passed on by default; this has not been tested here.

This step changes a file outside the repository, so it was not run for the recorded build.

**Run this:**

    cd ~/workspace/personal/cartographer
    read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k
    claude mcp add --env CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET" --transport stdio cartographer -- /Users/you/workspace/personal/cartographer/.venv/bin/cartographer-mcp
    claude mcp list
    claude

Then inside the session:

    /mcp

**What each part does:**

- `read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k` is the zsh
  idiom from the first day: `-s` hides what you type, `-r` keeps backslashes literal, the `?`
  prefix is zsh's way of giving `read` a prompt (in bash, write `read -rsp "OpenRouter key: " k`).
  The key goes into a temporary variable `k`,
  is exported under its real name, and `k` is removed. The key never appears on screen or in
  shell history.
- `claude mcp add ... cartographer -- <path>` registers a server named `cartographer`.
  `--env CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"` stores the root with it; the shell expands the
  variable here, so a plain path is saved. `--transport stdio` says the client launches the server
  itself, and it must sit between `--env` and the name. Everything
  after `--` is the command to launch, verbatim. Replace `/Users/you` with your real home
  path.
- `claude mcp list` prints every registered server and its command.
- `claude` starts Claude Code in this environment, after the registration, so the session
  starts with the server already known.
- `/mcp`, typed inside the session, lists the MCP servers the session knows and their status.

Use the absolute path, spelled out. Read what `claude mcp list` prints and check it character
for character against what you intended — a local server is a program you are agreeing to
run. The published security guidance says a client that offers one-click setup MUST show the exact
command, without truncation.
https://modelcontextprotocol.io/specification/2026-07-28/basic/security_best_practices

**Scope matters here.** `local` is the default and writes to `~/.claude.json`. `project`
writes `.mcp.json`, which is committed and shared, and which other people have to approve.
Do not use project scope for a server that reads a path from your environment. Docs:
https://code.claude.com/docs/en/mcp

**Check it:** `claude mcp list` shows `cartographer` with your exact path, and `/mcp` inside the
session lists `cartographer` as connected. If you already had a Claude Code session open
before registering, quit it and start `claude` again from this shell.

## Step 15 — Register the server with Claude Desktop

**Where:** `~/Library/Application Support/Claude/claude_desktop_config.json` on macOS — edit
to a file outside the repo (create it if it does not exist).
**Why this change exists:** it is Claude Desktop's list of MCP servers to launch at startup.

If the file already has an `mcpServers` object, add only the `"cartographer": {...}` entry
inside it. Absolute paths are required, and a full restart is required — not closing the
window.

**Add this code:**

    {
      "mcpServers": {
        "cartographer": {
          "command": "/Users/you/workspace/personal/cartographer/.venv/bin/cartographer-mcp",
          "args": [],
          "env": {
            "CARTOGRAPHER_ROOT": "/Users/you/workspace/personal/targets/click"
          }
        }
      }
    }

**What each part does:**

- `"mcpServers"` is the object Claude Desktop reads; each key inside it is one server.
- `"cartographer"` is the name the client shows for this server.
- `"command"` is the absolute path to the executable from Step 7. Replace `/Users/you`.
- `"args": []` — no extra arguments; the entry point needs none.
- `"env": {"CARTOGRAPHER_ROOT": "..."}` sets environment variables for the launched server
  only. A stdio server gets only a limited set of variables automatically, so the root has
  to be set here.
- The value must be the target's absolute path, typed out. A JSON file is not a shell:
  `"$CARTOGRAPHER_TARGET"` in it stays those literal characters, and the server would look for a
  directory with that name. Run `echo "$CARTOGRAPHER_TARGET"` in a terminal and paste what it
  prints in place of `/Users/you/workspace/personal/targets/click`.

**Do not put `OPENROUTER_API_KEY` in that file.** It is a plain-text file on disk. The
consequence is that `map_repo` returns its "no key" message, and the four cheap tools and both
resources should still work. That split was checked by launching the command with the Python SDK's
client and no key; Claude Desktop itself was not used.

Clients differ in which protocol revision they speak. Claude Code's docs say version 2.1.323 and
later supports 2026-07-28 and falls back to the older handshake. This
series has not checked what Claude Desktop does. The SDK's server answers both.

**Check it:** quit Claude Desktop fully and reopen it. `cartographer` appears in its list of
connected servers. If it does not, the log is at `~/Library/Logs/Claude/mcp.log`; a JSON syntax
error or a wrong path will be named there.

## Step 16 — Ask it two questions, and write down what happened

**Where:** your editor, then `docs/mcp.md` — edit to an existing file.
**Why this change exists:** `docs/mcp.md` is the repo's record of how it uses MCP; today it gains
evidence of what a real client actually did with the server.

This has not been run for the recorded build yet. Two questions, in the editor, with no repository
open and nothing indexed:

1. `how does argument parsing work in this repository` — through the
   `onboarding_questions` prompt, so you can see whether the routing holds.
2. `where would I add a new parameter type` — asked plainly, so you can see whether the
   model finds the cheap tools on its own.

Then append this to the end of `docs/mcp.md`.

**Add this code:**

    ## Asked from an editor

    Client: <name and version>
    Repository: click at <sha>, served by CARTOGRAPHER_ROOT

    | question | via | tools it called, in order | right? |
    |---|---|---|---|
    |  |  |  |  |

    Notes: <did it attach cartographer://outline before reading anything? did it reach for
    map_repo when it did not need to?>

**What each part does:**

- `Client:` and `Repository:` pin the two things that make the result reproducible: which
  editor and version, and click at the commit hash from Step 11.
- The table gets one row per question. `via` is "prompt" or "plain". `right?` is your honest
  judgement after checking the answer against the code.
- `Notes:` holds the two questions worth answering about routing.

The "tools it called, in order" column is the one worth filling carefully. If the model
opened with `map_repo` for a narrow question, the fix is a sentence in a tool description,
which is a thing you now know how to do.

**Check it:** the table has two filled rows, with no `<...>` placeholders left.

## Step 19 — Lint, types, tests

**Where:** `~/workspace/personal/cartographer`, in a terminal.
**Why this step exists:** the same three gates CI runs on every push, run before you commit.

**Run this:**

    uv run ruff check . && uv run ruff format .
    uv run mypy src
    uv run pytest -q

**What each part does:**

- `uv run ruff check .` lints the project; `&& uv run ruff format .` then reformats it, but
  only if the lint passed.
- `uv run mypy src` type-checks `src/` under the strict settings in `pyproject.toml`.
- `uv run pytest -q` runs every test quietly.

**Check it:** no lint errors, `Success: no issues found` from mypy, and every test passing. If
`ruff format` changed files, look at what it changed before committing.

## Step 20 — Commit, merge and tag the day

**Where:** `~/workspace/personal/cartographer`, in a terminal.
**Why this step exists:** the day ships as one reviewed commit, merged into `main` and tagged.

Before committing, read your own diff with `git diff` and look for two things that are easy to
ship by accident: a `print` in `server.py` that does not go to stderr, and an absolute path
from your own machine committed into a config file or a test.

**Run this:**

    git add -A
    git commit -m "Day-11 | <your name> | Add. Stdio server with map_repo and an onboarding prompt"

Then bring the branch into `main` and tag it:

    git checkout main
    git merge day-11-server-worth-keeping

    git tag day-11

**What each part does:**

- `git add -A` stages every change, including new files.
- `git commit -m "..."` records them as one commit, in the series' commit format from Day 00, Step 12; `Add` because both are new.
- `git checkout main` and `git merge day-11-server-worth-keeping` move `main` forward to
  today's commit.
- `git tag day-11` names today's finished commit, so `git checkout day-11` returns to it.

**Check it:** `git log --oneline -1` on `main` shows today's commit, and `git tag -l "day-*"`
ends with `day-11`.

## Before you call it done

- `.venv/bin/cartographer-mcp` starts, prints one stderr line, and writes nothing to stdout
- `map_repo` through the in-process client returns a markdown map of the target
- After `map_repo` maps the target from a server serving this project, `cartographer://index`
  still reports `root` with this project's path
- `uv run pytest -q` green, and the whole file is still offline — every test replaces the
  mapper or the function that talks to the provider
- Your editor answered both questions in step 16 (not yet done for the recorded build), and the table in `docs/mcp.md` is filled in
  including the "right?" column, honestly
- No key value appears in any config file, test or committed line — `git grep -n
  OPENROUTER_API_KEY` shows only the variable's *name* (in `src/`, `tests/`, `docs/` and the
  README), and the only value in a test is the fixture's `not-a-real-key`
- `uv run mypy src` clean
- You can explain what happens if you call `rendered_map` directly inside the `async def`
