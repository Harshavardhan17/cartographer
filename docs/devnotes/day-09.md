# Day 09: MCP went stateless. Check the date on any tutorial you follow

Dev notes for this day's post: [read the post](https://harshakatkam.dev/mcp-went-stateless).
Step numbers follow the full build guide; steps only the repository owner needs, such as publishing to GitHub, are left out. New here? Start with [how to use these notes](README.md).

---

**Today's build:** a protocol, and the handshake that no longer exists

Today the tools stop being private to one Python script. One MCP server, one tool on it, and
a first client connection made from inside your own test suite. Plus the part that takes
longer than the code: writing down what the 2026-07-28 revision actually changed, so you are
not building against a mental model the spec dropped.

Two words you will see all day. **MCP**, the Model Context Protocol, is an open standard that
lets any program (a *client*: an editor, a chat app, another agent) discover the tools a
*server* offers and call them, without either side knowing what language the other is
written in. **JSON-RPC** is the message format underneath it: each request is a small JSON
object with a `method` name, some `params` and an `id`, and each reply carries the same `id`
so the caller can match them up.

Time: about two hours, including reading the changelog properly.

## Where you are starting from

`~/workspace/personal/cartographer` on `main`, from yesterday:

- `src/cartographer/tools.py` — `SANDBOX`, `set_sandbox`, `resolve`, `list_files`,
  `read_file`, `parsed`, `outline`, `read_symbol`, `function_tool`, `COARSE_TOOLS`,
  `SYMBOL_TOOLS`, `TOOLSETS`, `toolset`, `TOOL_SCHEMAS`, `HANDLERS`, `advertised`,
  `dispatch`, `ToolError`.
- `src/cartographer/symbols.py` — `Span`, `definition`, `span_of`, `bound_names`, `index`,
  `render`, `matches`, `numbered`.
- `src/cartographer/agent.py`, `mapper.py`, `records.py`, `config.py`, `budget.py`,
  `repeat.py`.
- `tests/` — nine files, all offline.
- `docs/tool-design.md` with the two-toolset measurement in it.

Four good tools, and the only thing in the world that can call them is this project's own
code, run from a terminal. Today puts the first of them, `list_files`, behind a protocol; the
other three follow once this one works. Your editor cannot. Another agent cannot. A second process
on the same machine cannot. That is the gap a protocol closes, and it is worth being precise
about what the alternative was: shipping `tools.py` as a library and asking every consumer to
import it, in the same language, in the same process.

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
| `pyproject.toml` | edited | adds the `mcp` SDK as a second runtime dependency, pinned to the 2.x line |
| `uv.lock` | edited by uv | the exact versions of `mcp` and everything it brings; you never edit it by hand |
| `src/cartographer/tools.py` | edited | `list_files` refuses a pattern that would leave the repository |
| `tests/test_tools.py` | edited | four test cases for that refusal, and for a normal nested pattern |
| `src/cartographer/server.py` | new | the MCP server: wraps the existing `list_files` function as a tool any MCP client can call |
| `src/cartographer/probe.py` | new | a tiny MCP client you run by hand; it lists the server's tools and calls one |
| `tests/test_server.py` | new | offline tests that connect a real client to the server and check the description, the schema, the result and a refusal |
| `docs/mcp.md` | new | your written record of what the 2026-07-28 revision changed and what that means for this repo |

`src/cartographer/tools.py` changes in one function only. The tool schemas and descriptions the
model sees stay exactly as they were.

## Commands and tools today

| Command | What it does |
|---|---|
| `echo "$CARTOGRAPHER_TARGET"` | Prints the path of the pinned click checkout. |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Prints the commit the target is on; it must be click `8.5.0`'s. |
| `git checkout main` | Switches to the main branch, where yesterday's work was merged. |
| `git checkout -b day-09-mcp-server` | Creates today's branch and switches to it. |
| `git branch --show-current` | Prints the branch you are on. |
| `uv pip install -e ".[dev]"` | Reinstalls the project with its dev tools, so the new `mcp` dependency lands in `.venv`. |
| `uv run python -c "..."` | Runs a short Python check inside the project's environment: the installed `mcp` version, the server object, the SDK's result shapes. |
| `uv run python -m cartographer.probe` | Runs your probe: a client that lists the server's tools and calls one, in the same process. |
| `uv run pytest tests/test_tools.py -q` | Runs only the tool tests, quietly. |
| `uv run pytest -q` | Runs the whole test suite, quietly. |
| `CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET" uv run python -m cartographer.probe` | Runs the probe with the server pointed at click, for this one command only. |
| `uv run mcp dev src/cartographer/server.py` | Optional. Starts the MCP Inspector in your browser and launches the server for it over stdio. Needs Node.js and downloads the Inspector the first time. |
| `grep -n "<version>" docs/mcp.md` | Prints any placeholder you have not filled in yet. |
| `uv run ruff check . && uv run ruff format .` | Lints the project, then reformats it if the lint passed. |
| `uv run mypy src` | Type-checks the package in strict mode. |
| `git add -A` | Stages every change, new files included. |
| `git commit -m "..."` | Records the staged changes as one commit. |
| `git merge day-09-mcp-server` | Brings today's branch into `main`. |
| `git tag day-09` | Names today's finished commit so you can return to it. |
| `git log --oneline -n 1` | Shows the newest commit in one line. |
| `git tag -l "day-*"` | Lists the day tags, to confirm today's is there. |

New tools today: [mcp-sdk](TOOLS.md#mcp-sdk), [mcp-inspector](TOOLS.md#mcp-inspector)

## Read this before you write any code

The 2026-07-28 changelog, https://modelcontextprotocol.io/specification/2026-07-28/changelog.
Not optional today. The one-sentence version is that **MCP became stateless in the 2026-07-28 revision**, so
anything written for an earlier revision may teach an architecture that is no longer in the
spec. Check which revision a tutorial was written for before you follow it. The Python SDK
also renamed `FastMCP` to `MCPServer` with no working compatibility shim, so on 2.x the old
`from mcp.server.fastmcp import FastMCP` line raises `ModuleNotFoundError`. That failure is
a deliberate one: `mcp/server/fastmcp.py` still exists purely to raise an error that
names the new class, links the migration guide and gives you the pin for staying on v1.

"Stateless" means the server remembers nothing between requests. Older MCP had a
*handshake* (an `initialize` message the client sent once, before anything else, to agree a
protocol version) and a *session* (a connection the server could hang memory on, so a later
request could rely on an earlier one). Both were removed from the spec. The SDK still answers an
old-style `initialize`, so that older clients keep working; do not take that as a sign that the
current protocol has a handshake.

Two consequences land in today's code, so know them before step 3:

1. **There is no `initialize` handshake and there are no sessions.** List results MUST NOT
   vary per connection (they may vary by the authorization sent with the request). So there is no such thing as "this client is looking at repository
   X" — the repository root is a property of the server *process*, fixed when it starts.
2. **On stdio, stdout is the transport.** The spec says a server must not write
   anything there that is not a valid MCP message, so every diagnostic in this server goes to
   stderr. Protocol-level logging is deprecated: `logging/setLevel` was removed, a client can
   only ask for a log level on each request, and the spec names stderr as the replacement.

*stdio* is the simplest way an MCP client talks to a server: the client starts the server as
a child process and writes requests into its standard input, one JSON object per line, and
reads replies from its standard output. Standard error is the one stream left over for
humans.

## Step 1 — Make a branch for today's work

**Where:** the repository root, `~/workspace/personal/cartographer`.
**Why this step exists:** one branch per day keeps each day's change reviewable as one diff.

**Run this:**

    cd ~/workspace/personal/cartographer
    git checkout main
    git checkout -b day-09-mcp-server

**What each part does:**

- `cd ~/workspace/personal/cartographer` moves into the project, so every later command runs
  against it.
- `git checkout main` switches to the main branch, where yesterday's work was merged.
- `git checkout -b day-09-mcp-server` creates a new branch with that name (`-b` means
  "create") and switches to it. Everything you do today lands here, not on `main`.

**Check it:**

    git branch --show-current

It should print `day-09-mcp-server`. If it prints `main`, the last command failed — usually
because a branch with that name already exists; `git checkout day-09-mcp-server` switches to
it instead.

## Step 2 — Add the MCP SDK as a dependency

**Where:** `pyproject.toml` — edit to an existing file.
**Why this change exists:** it is the project's manifest: name, Python version, and the list of
packages the code needs. Until today that list held only `httpx`.

Open `pyproject.toml`, find the `dependencies` list in the `[project]` table, and add the line
below directly under `"httpx>=0.28",`, with the same indentation. Leave the
`[project.optional-dependencies]` `dev` list alone.

**Add this code:**

    "mcp[cli]>=2.2,<3",

**What each part does:**

- `"httpx>=0.28"`, the line above it, is unchanged: the HTTP client every model call has used
  since the first day.
- `"mcp"` is the official Python SDK for the Model Context Protocol. It gives you a server
  class that turns ordinary Python functions into tools, and a client class that can call
  them.
- `[cli]` is an *extra*: an optional bundle of additional packages the `mcp` project
  publishes. This one installs the `mcp` command-line program, which you need for
  `mcp dev` (the inspector) in step 9.
- `>=2.2` keeps you on the 2.x line, where the server class is called `MCPServer`; on 1.x it is
  `FastMCP` and today's files will not import. 2.2 also has the helpful error for the old import,
  which 2.0.0 did not.
- `<3` is the upper bound because 2.0 renamed much of the Python surface with no working shim,
  and a future major may not fail as helpfully. A breaking release is not something to find
  out about from a CI failure. If you need to stay on the old line for some other reason, the
  pin is `mcp>=1.28,<2` and you are reading a different set of docs.

`mcp` brings its own dependency tree — that is the cost of the day, and it is worth stating
plainly. Up to now the whole project ran on `httpx`. In the recorded install, `mcp` 2.4.1 arrived with 30
other packages, among them `httpx2`, a separate package from the `httpx` you already use.

Then reinstall, so the new package is actually in your environment:

    uv pip install -e ".[dev]"

- `uv pip install` installs packages into the project's `.venv`.
- `-e` is an *editable* install: Python imports `cartographer` straight from your `src/`
  folder, so edits take effect without reinstalling.
- `".[dev]"` means "this directory's project, plus its `dev` extra" (pytest, ruff, mypy). The
  quotes stop your shell treating the square brackets as a filename pattern.

**Check it:** print the version you actually got, because it is the version everything below
depends on.

    uv run python -c "import importlib.metadata as m; print(m.version('mcp'))"

- `uv run` runs the command inside the project's environment.
- `python -c "..."` runs the quoted Python one-liner.
- `importlib.metadata` is the standard-library module that reads installed package metadata;
  `m.version('mcp')` returns the installed version string.

You should see a version starting with `2.` and at least `2.2` (the recorded build got `2.4.1`). Write
it down; it goes into `docs/mcp.md` in step 10. If you see `1.x`, the edit to
`pyproject.toml` did not save or the install did not run; if you see an error saying no
package is named `mcp`, the install failed — read its output.

## Step 2a — Keep `list_files` inside the repository

**Where:** `src/cartographer/tools.py` — edit to an existing file.
**Why this change exists:** testing today's server showed that the pattern `../*` listed file
names above the repository root. The bug dates from the day `list_files` was written. Until now
only your own agent could send a pattern; from today any MCP client can. `resolve` already guards
the tools that read files, but `list_files` takes a pattern, not a path, so it never went through
`resolve`.

Find the function `list_files` and add this directly under its `def` line, above `matches = [`.

**Add this code:**

        requested = pathlib.PurePath(pattern)
        if requested.is_absolute() or ".." in requested.parts:
            raise ToolError(
                f"{pattern} can leave the sandbox root; use a pattern relative to the "
                "repository root, without '..', such as 'src/**/*.py'"
            )

**What each part does:**

- `pathlib.PurePath(pattern)` splits the pattern into its parts without touching the disk.
- `requested.is_absolute()` catches a pattern such as `/etc/*`. Before this change, Python raised
  `NotImplementedError` for it, which said nothing useful to a model.
- `".." in requested.parts` catches a parent step anywhere, so `src/../../*` is refused as well as
  `../*`. It compares whole parts, so a file called `notes..md` is still allowed.
- `raise ToolError(...)` uses the error class the other tools use. The message says what to send
  instead, as every error in this file should.

**Check it:**

    uv run python -c "from cartographer.tools import dispatch; print(dispatch('list_files', '{\"pattern\": \"../*\"}'))"

It prints one line starting `error: ../* can leave the sandbox root`. If it prints file names, the
new lines are missing or sit below `matches`.

## Step 2b — Test the refusal

**Where:** `tests/test_tools.py` — edit to an existing file.
**Why this change exists:** a boundary nobody tests is a boundary somebody removes.

Add this directly below `test_list_files_skips_vendored_trees`.

**Add this code:**

    def test_list_files_accepts_a_nested_pattern_inside_the_root(repo: pathlib.Path) -> None:
        assert tools.list_files("src/**/*.py") == "src/app.py"

    @pytest.mark.parametrize("pattern", ["../*", "src/../../*", "/etc/*"])
    def test_list_files_refuses_a_pattern_that_leaves_the_root(
        repo: pathlib.Path, pattern: str
    ) -> None:
        with pytest.raises(tools.ToolError, match="relative to the repository root"):
            tools.list_files(pattern)

**What each part does:**

- `test_list_files_accepts_a_nested_pattern_inside_the_root` checks that an ordinary nested
  pattern still works, so the guard is not refusing too much.
- `@pytest.mark.parametrize("pattern", [...])` runs the test below it once per value: a parent
  step, a parent step hidden inside a longer pattern, and an absolute pattern.
- `pytest.raises(tools.ToolError, match=...)` passes only if that error is raised and its message
  tells the caller what a valid pattern is relative to.

**Check it:**

    uv run pytest tests/test_tools.py -q

All of them pass. Without Step 2a, the three refusal cases fail.

## Step 3 — Write the MCP server

**Where:** `src/cartographer/server.py` — new file.
**Why this file exists:** it is the protocol boundary around code you already have. It is
deliberately the thinnest file in the repo: everything it exposes is already tested
somewhere else, and its only job is to make that code callable by any MCP client.

Create the file with exactly this content.

**Add this code:**

    import sys

    from mcp.server import MCPServer
    from mcp.server.mcpserver.exceptions import ToolError

    from cartographer import tools

    mcp = MCPServer("cartographer")

    @mcp.tool()
    def list_repo_files(pattern: str) -> str:
        """List files in the repository this server was started against, whose path matches
        a glob pattern such as '*.py' or 'src/**/*.py'. Paths come back relative to the
        repository root. Start here: it is the cheapest way to learn the shape of a
        repository you have not seen. Returns at most 200 paths, so narrow the pattern if
        you hit the cap.
        """
        try:
            return tools.list_files(pattern)
        except tools.ToolError as error:
            raise ToolError(str(error)) from error

    def main() -> None:
        print(f"[cartographer] serving {tools.SANDBOX}", file=sys.stderr)
        mcp.run()

    if __name__ == "__main__":
        main()

**What each part does:**

- `import sys` gives access to `sys.stderr`, the standard error stream, which is the only
  output stream this server may write diagnostics to.
- `from mcp.server import MCPServer` imports the SDK's server class. This is the 2.x name.
  Code written for 1.x says `from mcp.server.fastmcp import FastMCP`; on the version
  you installed that line raises a deliberate `ModuleNotFoundError` naming `MCPServer`. Both
  `mcp.server` and `mcp.server.mcpserver` export the class (checked against `mcp` 2.4.1);
  this series uses the shorter one.
- `from cartographer import tools` imports your existing tools module, so the server can
  reuse `list_files` and `SANDBOX` instead of reimplementing them.
- `mcp = MCPServer("cartographer")` creates the server object. The string is the server's
  name, which clients show to people. The name is all this server needs; `host` and `port`,
  which 1.x took here, moved to `run()`. Resist adding constructor keywords you have not checked against
  your installed version; that is the fastest way to a `TypeError` at import. The variable
  is called `mcp` because later files (the probe, the tests, the inspector) look it up by
  that name: `server.mcp`.
- `@mcp.tool()` is a *decorator*: a line starting with `@` that wraps the function under it.
  This one registers the function as an MCP tool. The SDK reads the function's name, its
  parameters and their types, and its docstring, and turns them into the tool's name, its
  input schema and its description. You never write the schema by hand.
- `def list_repo_files(pattern: str) -> str:` defines the tool. Its name is what a model
  will see and call. `pattern: str` becomes one required string field in the generated
  JSON Schema (a *JSON Schema* is a machine-readable description of what arguments a tool
  accepts). `-> str` says the tool returns text.
- **The docstring is the tool description on the wire.** This is the one place in the repo
  where a long docstring is required rather than tolerated: it is not a comment, it is API
  surface, and it plays the role that yesterday's `function_tool(...)` description string
  played. The four rules from `docs/tool-design.md` apply to it unchanged — it names the
  workflow ("Start here"), states the limit in the caller's units ("at most 200 paths"),
  and puts the format next to the parameter ("such as '*.py' or 'src/**/*.py'").
- **`pattern` has no default.** A parameter with a Python default becomes an optional field
  in the generated schema, and an optional field is one the model can silently omit.
  `tools.list_files` has `pattern: str = "*.py"` because it is also called from Python; the
  tool function requires it.
- `from mcp.server.mcpserver.exceptions import ToolError` imports the SDK's own error class for a
  failure you saw coming. It is a different class from `tools.ToolError`.
- `return tools.list_files(pattern)` hands the work to the function you already wrote and
  tested, and returns its text unchanged. Note it calls `list_files` directly, not
  `dispatch`, so the toolset switch from yesterday does not apply to the server.
- **The tool takes no path to a repository.** It could, because an argument is where per-request
  state belongs. But the root is also the sandbox, the folder the tools may read,
  and the caller should not choose it. So the root is `tools.SANDBOX`, which comes from the `CARTOGRAPHER_ROOT`
  environment variable when `tools` is first imported. One server process serves one
  repository. What the server must not do is remember which repository a connection
  asked for last time. Write that down now, because later in the week a tool *does* need to name
  a repository, and it will have to travel as an argument.
- The `try` / `except` turns a refusal from Step 2a into the SDK's `ToolError`. The SDK treats any
  other exception as a crash and sends the client only `Error executing tool list_repo_files`,
  hiding the text. With this, the client gets the failure flag and the reason.
- `def main() -> None:` is the entry point when you run the file as a program.
- `print(f"[cartographer] serving {tools.SANDBOX}", file=sys.stderr)` announces which
  repository root this process is serving. `file=sys.stderr` is the important part: under
  stdio the client owns your stdout, so a plain `print()` here would put a line that is not
  JSON-RPC into the message stream. (SDK 2.4.1 diverts some stray prints to stderr once `run()`
  has started, but this line runs before that, when nothing protects you.) This line is how you will confirm which root an
  editor-launched server picked up.
- `mcp.run()` starts serving. With no arguments it uses the stdio transport: read requests
  from stdin, write replies to stdout, until the client closes the pipe.
- `if __name__ == "__main__": main()` runs `main` only when the file is executed directly
  (for example `python -m cartographer.server`), not when another module imports it — which
  is exactly what the probe and the tests do.

**Check it:**

    uv run python -c "from cartographer import server; print(server.mcp)"

It should print a representation of an `MCPServer` object and exit. An `ImportError` or
`ModuleNotFoundError` mentioning `fastmcp` or `MCPServer` means the installed `mcp` is not
2.2 or later — go back to step 2. Do not run `python -m cartographer.server` by itself yet:
it will sit silently waiting for JSON on stdin, which is correct behaviour for a stdio server
and looks like a hang. Press Ctrl-C if you did.

## Step 4 — Write a first client, the probe

**Where:** `src/cartographer/probe.py` — new file.
**Why this file exists:** it is the first MCP client, and the one place where the SDK's
result objects get read. It is a module rather than a test helper because it doubles as a
command you will run by hand every day this week.

Create the file with exactly this content.

**Add this code:**

    import asyncio
    from typing import Any

    from mcp import Client

    from cartographer import server, tools

    def items(result: Any, *fields: str) -> list[Any]:
        for field in fields:
            listed = getattr(result, field, None)
            if listed is not None:
                return list(listed)
        return list(result)

    def attribute(value: Any, *names: str) -> str:
        for name in names:
            found = getattr(value, name, None)
            if found is not None:
                return str(found)
        return ""

    def text_of(result: Any) -> str:
        blocks = items(result, "content", "contents")
        return "\n".join(attribute(block, "text") for block in blocks).strip()

    def failed(result: Any) -> bool:
        return bool(getattr(result, "is_error", False) or getattr(result, "isError", False))

    async def describe() -> str:
        lines = [f"root     {tools.SANDBOX}"]
        async with Client(server.mcp) as client:
            for tool in items(await client.list_tools(), "tools"):
                lines.append(f"tool     {tool.name}")
                lines.append(f"         {tool.description}")
            result = await client.call_tool("list_repo_files", {"pattern": "*.py"})
            lines.append(f"call     list_repo_files('*.py')  failed={failed(result)}")
            lines.append(text_of(result))
        return "\n".join(lines)

    def main() -> None:
        print(asyncio.run(describe()))

    if __name__ == "__main__":
        main()

**What each part does:**

- `import asyncio` brings in Python's standard library for asynchronous code. The SDK's
  client is *async*: its methods are coroutines you must `await`, so something has to run an
  event loop. `asyncio.run` is that something.
- `from typing import Any` imports the "could be anything" type. It is used on purpose for
  SDK result objects, whose exact Python class you are not going to depend on (see below).
- `from mcp import Client` imports the SDK's client class.
- `from cartographer import server, tools` imports the server module (for its `mcp` object)
  and `tools` (for `SANDBOX`, to print which root is in play).

The next four small functions look like a hack and are not. The spec pins the *wire*
format — the JSON on the pipe. The SDK's Python names are a separate thing: they were renamed
wholesale in 2.0 (`isError` to `is_error`, `inputSchema` to `input_schema`, wire types moved
to a separate `mcp-types` package). So this repo reads results
through four functions in one module instead of spreading attribute access across a test
suite. When the SDK moves, one file changes.

- `items(result, *fields)` turns a list-style result into a plain Python list. `*fields`
  collects any number of candidate attribute names. The loop tries each with
  `getattr(result, field, None)` — "give me this attribute, or `None` if it does not exist" —
  and returns the first one that exists, converted with `list(...)`. It takes several names
  because a list call may hand you a wrapper object with a `.tools` attribute, and a tool
  call a wrapper with `.content`. If none of the names exist it falls through to
  `list(result)`, which works if `result` is already a list and raises `TypeError` if it is
  neither. There is no silent default, and that is the failure you want.
- `attribute(value, *names)` does the same for a single attribute and returns it as a
  string, or `""` if none of the names exist. Here it reads a content block's `text`.
- `text_of(result)` gets the text out of a tool result. A tool result is a list of *content
  blocks* (a block can be text, an image and so on); `items(result, "content", "contents")`
  gets that list, `attribute(block, "text")` pulls the text from each block,
  `"\n".join(...)` puts them on separate lines, and `.strip()` removes leading and trailing
  whitespace.
- `failed(result)` answers "did the tool report an error?". MCP results carry an error flag;
  the 2.x Python name is `is_error`, the old one was `isError`. It checks both, defaulting
  each to `False`, and `bool(...)` makes the answer a real `True`/`False`.
- `async def describe() -> str:` is the probe's main routine. `async def` makes it a
  coroutine, so it can `await` the client.
- `lines = [f"root     {tools.SANDBOX}"]` starts the output with the repository root this
  process will serve.
- `async with Client(server.mcp) as client:` opens a client connected to the server object
  **in this process** — no subprocess, no socket, no stdio framing. `async with` guarantees
  the connection is closed when the block ends, even on an error. This in-memory connection
  is what makes the probe usable from a test, and it is the reason today ends with a real
  client connection rather than a screenshot of an inspector.
- `for tool in items(await client.list_tools(), "tools"):` asks the server which tools it
  offers (this is the `tools/list` method on the wire) and loops over them.
- The two `lines.append(...)` calls inside the loop record each tool's `name` and
  `description` — the description is the docstring from step 3, as the client received it.
- `result = await client.call_tool("list_repo_files", {"pattern": "*.py"})` actually calls
  the tool (`tools/call` on the wire), passing arguments as a dictionary that matches the
  schema.
- The next `lines.append` records whether the call failed, and `lines.append(text_of(result))`
  records what it returned.
- `return "\n".join(lines)` hands back the whole report as one string.
- `main()` runs the coroutine with `asyncio.run(describe())` and prints the result. A
  regular `print` is fine here: the probe is the *client*, and its stdout is your terminal,
  not a protocol stream.
- `if __name__ == "__main__": main()` makes `python -m cartographer.probe` work.

That is the justification for the tolerant helpers. The honest caveat is that tolerance
hides things. Step 8 has you print a real result object so you can see which spelling your
installed version actually uses; once you know, `failed` can drop the spelling your version
does not use. Leave `items` as it is: later steps call it with two candidate names at once.

**Check it:**

    uv run python -m cartographer.probe

You should see a `root` line, a `tool     list_repo_files` line followed by its description,
a `call ... failed=False` line, and then a list of `.py` paths. Step 6 shows the full
expected output and what to do with it. A `TypeError` mentioning `list` means `items` found
none of the attribute names it tried on your SDK version — step 8 shows how to see the real
names.

## Step 5 — Test the server through a real client

**Where:** `tests/test_server.py` — new file.
**Why this file exists:** it proves, offline, that what a client receives over the protocol
is what you meant: the right tools, the right description, the right schema, and the same
answer the local function gives. The in-memory client makes no network call and starts no
subprocess.

Create the file with exactly this content.

**Add this code:**

    import asyncio
    import pathlib
    from typing import Any

    import pytest
    from mcp import Client

    from cartographer import probe, server, tools

    def rpc(method: str, *arguments: Any) -> Any:
        async def action() -> Any:
            async with Client(server.mcp) as client:
                return await getattr(client, method)(*arguments)

        return asyncio.run(action())

    def advertised_tools() -> list[Any]:
        return probe.items(rpc("list_tools"), "tools")

    def named(name: str) -> Any:
        return next(tool for tool in advertised_tools() if tool.name == name)

    def call(name: str, arguments: dict[str, Any]) -> Any:
        return rpc("call_tool", name, arguments)

    @pytest.fixture
    def repo(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> pathlib.Path:
        (tmp_path / "src").mkdir()
        (tmp_path / "src" / "app.py").write_text("VALUE = 1\n")
        (tmp_path / "README.md").write_text("# hello\n")
        monkeypatch.setattr(tools, "SANDBOX", tmp_path.resolve())
        return tmp_path

    def test_the_server_advertises_exactly_the_tools_it_registered() -> None:
        assert sorted(tool.name for tool in advertised_tools()) == ["list_repo_files"]

    def test_the_docstring_is_what_reaches_the_client_as_the_description() -> None:
        description = named("list_repo_files").description

        assert "glob" in description
        assert "at most 200 paths" in description
        assert len(description) > 120

    def test_the_input_schema_is_generated_from_the_python_signature() -> None:
        schema = named("list_repo_files").input_schema

        assert schema["type"] == "object"
        assert list(schema["properties"]) == ["pattern"]
        assert schema["required"] == ["pattern"]

    def test_calling_the_tool_returns_what_the_local_function_returns(repo: pathlib.Path) -> None:
        result = call("list_repo_files", {"pattern": "*.py"})

        assert probe.failed(result) is False
        assert probe.text_of(result) == tools.list_files("*.py")
        assert probe.text_of(result) == "src/app.py"

    def test_a_pattern_that_matches_nothing_is_an_answer_not_a_failure(repo: pathlib.Path) -> None:
        result = call("list_repo_files", {"pattern": "*.rs"})

        assert probe.failed(result) is False
        assert probe.text_of(result) == "no files match '*.rs'"

    def test_a_refused_pattern_reaches_the_client_as_a_readable_error(repo: pathlib.Path) -> None:
        result = call("list_repo_files", {"pattern": "../*"})

        assert probe.failed(result) is True
        assert "relative to the repository root" in probe.text_of(result)

**What each part does:**

- The imports: `asyncio` to run the async client, `pathlib` for the temporary-directory
  type, `Any` for SDK objects, `pytest` for the fixture machinery, `Client` from the SDK,
  and three of your modules — `probe` for the result-reading helpers, `server` for the
  server object, `tools` for `SANDBOX` and `list_files`.
- `rpc(method, *arguments)` is the one place in the file where async meets sync. It defines
  a small coroutine `action` that opens a client on `server.mcp`, looks up the client method
  by name with `getattr(client, method)` (so `rpc("list_tools")` calls
  `client.list_tools()`), calls it with the given arguments, and awaits the answer.
  `asyncio.run(action())` runs that coroutine to completion and returns its result to an
  ordinary synchronous test.
  - Why `asyncio.run` instead of the `pytest-asyncio` plugin: the dev dependency list stays
    at three entries, there is no `asyncio_mode` setting to get wrong, and the async
    boundary lives in exactly one place.
  - Why a new connection per call: it is cheap in memory, and it means no test can quietly
    depend on something an earlier request did, which is what the spec's statelessness rule asks
    of the server.
- `advertised_tools()` asks the server for its tool list and turns it into a plain list via
  `probe.items` — the same helper the probe uses, so SDK naming is handled in one place.
- `named(name)` picks one tool out of that list by name. `next(...)` returns the first match
  from the generator expression. It selects by name rather than by position because the list
  is going to grow and nothing in the protocol promises an order.
- `call(name, arguments)` calls a tool by name with a dictionary of arguments.
- The `repo` fixture builds a throwaway repository for the tests that need one. A *fixture*
  is a pytest function whose return value is handed to any test that names it as a
  parameter. `tmp_path` is a fresh empty directory pytest creates per test; the fixture
  writes `src/app.py` and `README.md` into it. `monkeypatch.setattr(tools, "SANDBOX", ...)`
  temporarily points the sandbox root at that directory, and pytest restores the real value
  after the test. Because the server's tool reads `tools.SANDBOX` at call time, the server
  now serves the fake repository.
- `test_the_server_advertises_exactly_the_tools_it_registered` checks the tool list is
  exactly `["list_repo_files"]`. `sorted` makes the comparison independent of order.
- `test_the_docstring_is_what_reaches_the_client_as_the_description` asserts that the
  *description* survives the trip: it mentions `glob`, it states `at most 200 paths`, and
  it is longer than 120 characters. Delete the docstring and the tool still works, still
  passes a naive smoke test, and reaches every client with an empty description. This test is what catches that.
- `test_the_input_schema_is_generated_from_the_python_signature` reads the generated JSON
  Schema (`input_schema`, the 2.x snake_case name) and checks it is an object with one
  property, `pattern`, which is required. Put a default back on `pattern` and this turns red
  instead of the field silently becoming optional.
- `test_calling_the_tool_returns_what_the_local_function_returns` calls the tool over the
  protocol against the fake repository and checks three things: it did not fail, its text
  equals what `tools.list_files("*.py")` returns locally, and that text is exactly
  `src/app.py` (the README does not match `*.py`).
- `test_a_pattern_that_matches_nothing_is_an_answer_not_a_failure` checks that "no matches"
  comes back as a normal answer, not an error. A model that is told "no files match" can try
  another pattern; a model that sees a failure flag may give up.
- `test_a_refused_pattern_reaches_the_client_as_a_readable_error` checks the refusal from Step 2a
  over the protocol: the failure flag is set and the reason is in the text. Remove the `try` in
  `server.py` and it fails, because the client then sees only
  `Error executing tool list_repo_files`.

**Check it:**

    uv run pytest -q

`-q` is quiet mode: one dot per passing test and a summary line. All tests should pass,
yesterday's included: 60 in the recorded build. If the schema test fails on `required`, check that `pattern` in
`server.py` has no default. If every test in this file fails with an `AttributeError` on
`input_schema` or `description`, your SDK uses different Python names — step 8 shows how
to see them.

## Step 6 — Make the first connection, from your own client

**Where:** the repository root. Commands only; no files change in this step or the next three.
**Why this step exists:** tests prove the pieces; Steps 6 to 9 let you see the protocol work
with your own eyes: against your own repo, against one it has never seen, and, if you want it, in
the official inspector.

**Run this:**

    uv run python -m cartographer.probe

**What each part does:**

- `python -m cartographer.probe` runs the probe module as a program, which executes its
  `main()`.

**Check it:** expected shape:

    root     /Users/you/workspace/personal/cartographer
    tool     list_repo_files
             List files in the repository this server was started against, whose path matches
             a glob pattern such as '*.py' or 'src/**/*.py'. ...
    call     list_repo_files('*.py')  failed=False
    src/cartographer/__init__.py
    src/cartographer/agent.py
    src/cartographer/budget.py
    src/cartographer/config.py
    src/cartographer/mapper.py
    src/cartographer/probe.py
    src/cartographer/records.py
    src/cartographer/repeat.py
    src/cartographer/server.py
    src/cartographer/symbols.py
    src/cartographer/tools.py
    tests/test_agent.py
    tests/test_budget.py
    tests/test_config.py
    tests/test_mapper.py
    tests/test_package.py
    tests/test_records.py
    tests/test_repeat.py
    tests/test_server.py
    tests/test_symbols.py
    tests/test_tools.py

That is the shape for the files this series has built so far: `src/cartographer/tools.py` sits
between `symbols.py` and the tests. If your `tests/` folder holds anything else ending in `.py`,
it is listed too. It is well under the 200 cap, so nothing is truncated. The tests are in the list because the root is the whole repository and
the pattern was `*.py` — `list_files` behaving exactly as described, and the first hint that
a client-facing view of a repository wants an index rather than a glob. The root defaults to
the current directory when `CARTOGRAPHER_ROOT` is not set, which is why you see your own
repo.

## Step 7 — Point the server at a repository it has never seen

**Where:** the repository root.
**Why this step exists:** the root is set on the *process*, before it starts, which is the
whole point: one server process serves one repository, with no session to carry it.

**Run this:**

    CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET" uv run python -m cartographer.probe

**What each part does:**

- There is no clone here: the repository is the pinned click `8.5.0` you cloned on day 00, and
  `$CARTOGRAPHER_TARGET` holds its path.
- `CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"` before the command sets `CARTOGRAPHER_ROOT` to that
  path for this one command only. The quotes keep the path in one piece if it ever contains a
  space. `tools.py` reads the variable at import and makes it the sandbox root.

**Check it:** the `root` line should print the same path as `echo "$CARTOGRAPHER_TARGET"`, and the file list should be click's
files (for example `src/click/core.py`). The recorded run listed 79 `.py`
files. If you still see cartographer's own files, the
variable did not reach the process — check there is no space around the `=`.

## Step 8 — Find out what your SDK version actually returns

**Where:** the repository root.
**Why this step exists:** so you know which spellings your SDK version really uses, before
you decide what `failed` can drop.

**Run this:**

    uv run python -c "
    import asyncio
    from mcp import Client
    from cartographer import server

    async def go() -> None:
        async with Client(server.mcp) as client:
            listed = await client.list_tools()
            print('list_tools ->', type(listed).__name__)
            result = await client.call_tool('list_repo_files', {'pattern': '*.py'})
            print('call_tool  ->', type(result).__name__)
            print('attributes ->', sorted(a for a in dir(result) if not a.startswith('_')))

    asyncio.run(go())
    "

**What each part does:**

- The whole multi-line string after `python -c` is one small throwaway program.
- `go()` opens the same in-memory client the probe uses.
- `type(listed).__name__` prints the class name of what `list_tools` returned — a wrapper
  class or a plain `list`.
- `type(result).__name__` does the same for the tool-call result.
- `dir(result)` lists every attribute the result object has; the generator keeps only the
  public ones (names not starting with `_`), and `sorted` puts them in alphabetical order.

**Check it:** the recorded run, on `mcp` 2.4.1, printed `list_tools -> ListToolsResult` and
`call_tool  -> CallToolResult`, and its attribute list had `content`, `is_error`, `meta`,
`result_type` and `structured_content` among many Pydantic helper methods. There was no
`isError`. Now read your own attribute list. If it contains `is_error` and not `isError`, you may
delete the `isError` branch from `failed`. Leave `items` alone whatever `list_tools`
returned: tomorrow's probe passes it two spellings of one attribute name, and that only works
while it keeps its loop. Write down what you saw in `docs/mcp.md`, with the version number
next to it.

## Step 9 — Open the official inspector (optional)

**Where:** the repository root.
**Why this step exists:** the MCP Inspector is a browser-based client for trying a server by
hand, and it shows the raw JSON on the wire rather than the SDK's Python objects.

**Run this:**

    uv run mcp dev src/cartographer/server.py

**What each part does:**

- `mcp` is the command-line program the `[cli]` extra installed.
- `dev` starts the MCP Inspector and launches your server file as a stdio subprocess for it to
  talk to. It runs the Inspector through `npx`, which comes with Node.js and asks before
  downloading the package the first time.
- The Inspector launches the server with `mcp run`, which uses the `mcp` object and skips your
  `main()`, so the `serving` line on stderr does not appear.
- `src/cartographer/server.py` is the file to launch; the inspector finds the `mcp` object
  in it.

**Check it:** this step was not run for the recorded build, because the Inspector was not already
downloaded; the command it uses to launch the server, `mcp run`, was run and answered correctly.
It should open a browser UI. Two things to do in it: read the tool list and confirm
the description is the docstring (the SDK strips the indentation), then call `list_repo_files` with `src/**/*.py` and
read the raw JSON of the response. That JSON is the thing you are actually building; the
Python objects are a convenience over it. If the command fails before a browser opens, read
its error output — the inspector UI is a separate program the command fetches and starts,
and the error will name what it could not find.

## Step 10 — Write down what the revision changed

**Where:** `docs/mcp.md` — new file.
**Why this file exists:** it is the revision notes, with URLs, and the consequences for this
repo. It is the reference you will check every day this week, and it is the part of the repo
that shows you read a spec rather than a blog post.

Create the file with this content, then replace `<version>` with the version you printed in
step 2.

**Add this code:**

    # MCP, as this repo uses it

    Spec revision in play: **2026-07-28**. Revisions are dated and only bump on a
    backwards-incompatible change.
    https://modelcontextprotocol.io/specification/versioning

    Installed SDK: `mcp <version>`, recorded here because the Python surface changed
    wholesale at 2.0.

    ## What 2026-07-28 changed

    The protocol became stateless, so writing for an earlier revision may teach an architecture
    that is no longer in the spec.

    - The `initialize` / `notifications/initialized` handshake is **removed**. Every request
      carries the protocol version and the client's capabilities in `_meta`, under the keys
      `io.modelcontextprotocol/protocolVersion` and
      `io.modelcontextprotocol/clientCapabilities`. Servers identify themselves per result
      via `_meta["io.modelcontextprotocol/serverInfo"]`.
    - **Sessions are removed.** `Mcp-Session-Id` is gone from Streamable HTTP, and list
      results MUST NOT vary per connection (they MAY vary by the request's authorization). Cross-call state is a server-minted handle the
      client passes back as an ordinary tool argument.
    - **`server/discover`** returns supported versions, capabilities and identity. Every
      server MUST implement it; a client MAY call it first, but does not have to.
    - Every result carries a required `resultType`, either `"complete"` or
      `"input_required"`.
    - Server-initiated requests are gone. A server needing input returns an
      `InputRequiredResult` and the client retries the original request, with a different
      JSON-RPC id.
    - `subscriptions/listen` replaces the HTTP GET stream and `resources/subscribe`.
    - Removed: `ping`, `logging/setLevel`, `notifications/roots/list_changed`. Deprecated:
      roots and sampling (client side), logging (server side). Until logging goes, a client asks
      for a level per request with `io.modelcontextprotocol/logLevel` in `_meta`.
    - SSE resumability is gone: no `Last-Event-ID`, no event ids. A broken stream loses the
      request and the client re-issues it with a new id.

    https://modelcontextprotocol.io/specification/2026-07-28/changelog

    Take wire-format examples from the spec pages, not from the SDK's Python objects.

    ## Transports

    | transport | status | notes |
    |---|---|---|
    | stdio | active | client launches the server as a subprocess; **stdout is the transport** |
    | Streamable HTTP | active | the standard HTTP transport; POST only, the GET stream endpoint is removed |
    | HTTP+SSE (2024-11-05) | deprecated | can be removed in the first revision released on or after 2026-09-03 |

    Security normatives for the HTTP binding: servers MUST validate `Origin` and return 403
    on an invalid one, SHOULD bind only to `127.0.0.1` when local, and SHOULD authenticate
    all connections.
    https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http

    ## The Python SDK trap

    `FastMCP` no longer exists. 2.0 renamed it to `MCPServer`, moved
    `mcp.server.fastmcp.*` to `mcp.server.mcpserver.*`, renamed `FastMCPError` to
    `MCPServerError`, removed `get_context()`, and moved the protocol types' Python
    attributes from camelCase to snake_case (`result.is_error`, `tool.input_schema`). There is no working
    compatibility shim: the old import cannot be made to work. It does fail deliberately —
    `mcp/server/fastmcp.py` exists only to raise a `ModuleNotFoundError` naming `MCPServer`,
    linking the migration guide and giving the `mcp<2` pin. `MCPServer(...)` no longer takes
    `host`/`port`; they moved to `run()`.

    Since `pip install mcp` resolves to 2.x, staying on the old line needs `mcp>=1.28,<2`.

    ## What statelessness means for cartographer

    1. **One server process serves one repository.** The server must not remember which
       repository a connection asked about, and the root is also the sandbox, so the caller does
       not choose it. It comes from `CARTOGRAPHER_ROOT` before the process starts.
    2. **Anything per-caller travels as a tool argument.** That is the only remaining
       channel for it.
    3. **Diagnostics go to stderr.** stdout is the stdio transport, and protocol logging is
       deprecated with stderr named as its replacement.
    4. **A long call has no resumability.** If the stream breaks, the work is lost and the
       client must re-issue. Bound anything expensive.

    ## The root is enforced for listings too

    Testing this server showed that `../*` listed file names above the root. The bug dated from the
    day `list_files` was written. `tools.list_files` now refuses a pattern that is absolute or has a
    `..` part. The server passes the reason on as the SDK's own `ToolError`, because the SDK hides the
    text of any other exception: the client gets `isError: true` and a message saying what to send.

**What each part does:**

- **The header block** records the spec revision you built against, with the versioning
  page that explains why revisions are dates, and the SDK version you installed. Both rot,
  so both are written down next to each other.
- **"What 2026-07-28 changed"** is the changelog in your own list. Each bullet is one removal
  or replacement, in the words you will need when a tutorial contradicts you:
  - `_meta` is a reserved field inside a request's `params`; the protocol version and client
    capabilities now ride in it on every request instead of being agreed once.
  - A *handle* is an opaque string the server makes up and the client passes back later;
    it replaces session memory.
  - `server/discover` is how a client asks a server what it supports without a handshake.
    Servers must implement it; clients may skip it and simply send requests.
  - `resultType` is how a client tells a finished answer from "I need more input first".
  - `InputRequiredResult` is the replacement for a server asking the client a question;
    you will build one later in the week.
  - *SSE* (server-sent events) is the streaming format the HTTP transport uses; it can no
    longer be resumed after a break.
  - The line about wire-format examples is a rule for you: the Python names differ from the JSON
    names, so an example copied from a Python object is not what travels on the wire.
- **The transports table** lists the two active ways to carry MCP messages (stdio and
  Streamable HTTP) and the deprecated one, with the security rules for the HTTP binding.
  `Origin` is the HTTP header a browser sends naming the site a request came from; checking
  it stops a web page from quietly talking to a server on your machine.
- **"The Python SDK trap"** records the 2.0 rename so that the next time an old snippet fails
  to import, the answer is in your repo.
- **"What statelessness means for cartographer"** is the part only you can write: the four
  concrete consequences for this project. Item 1 is why the tool in step 3 takes no
  repository path.

The file has one `<version>` placeholder. Under the `Installed SDK` line, also add a sentence
recording the attribute spelling you observed in step 8 (for example `is_error`, and whether
`list_tools` returned a wrapper or a plain list).

**Check it:**

    grep -n "<version>" docs/mcp.md

It should print nothing. If it prints a line, you have not yet filled in the version.

## Step 11 — Lint, type-check, test

**Where:** the repository root. Commands, plus one optional edit to `pyproject.toml`.
**Why this step exists:** these are the same three checks CI runs; running them before you
commit means today ends green.

**Run this:**

    uv run ruff check . && uv run ruff format .
    uv run mypy src
    uv run pytest -q

- `ruff check .` lints every Python file under the current directory for likely bugs and
  style problems. `&&` runs the next command only if this one passes.
- `ruff format .` rewrites files into the project's standard formatting.
- `mypy src` type-checks everything under `src/`. The project runs it in strict mode (set in
  `pyproject.toml` on the first day), so missing or inconsistent type hints are errors.
- `pytest -q` runs the whole test suite quietly.

`mypy --strict` will accept `probe.py` because every `getattr` result is bound to a name
annotated `Any` and the return types are concrete. If it complains about the `mcp` package
having no type information, add a targeted override to the end of `pyproject.toml` rather
than turning strictness off:

**Add this code (only if mypy asks for it):**

    [[tool.mypy.overrides]]
    module = ["mcp.*"]
    ignore_missing_imports = true

**What each part does:**

- `[[tool.mypy.overrides]]` starts one override section for mypy. The double brackets mean
  "one entry in a list of these", so you can add more later.
- `module = ["mcp.*"]` limits the override to the `mcp` package and everything inside it.
- `ignore_missing_imports = true` tells mypy not to fail when it cannot find type
  information for those modules. Your own code stays fully strict.

Check first — `mcp` 2.4.1 ships a `py.typed` marker (a file that tells mypy the
package includes type hints), in which case you do not need this and should not add it.

**Check it:** all three commands finish without errors. `ruff format` may report files it
reformatted; that is fine — run `ruff check` once more afterwards.

## Step 12 — Commit, merge and tag the day

**Where:** the repository root.
**Why this step exists:** the day's work becomes one reviewable commit on its own branch,
then lands on `main` with a name you can return to.

**Run this:**

    git add -A
    git commit -m "Day-09 | <your name> | Add. MCP server for the repository tools, with a first client"

Then bring the branch into `main` and tag it:

    git checkout main
    git merge day-09-mcp-server

    git tag day-09

**What each part does:**

- `git add -A` stages every change: new files, edits and deletions.
- `git commit -m "..."` records them as one commit, in the series' commit format from Day 00, Step 12; `Add` because the server is new.
- `git checkout main` switches back to the main branch, and `git merge day-09-mcp-server`
  brings today's commit into it. `main` has not moved since you branched, so this is a
  fast-forward: `main` simply moves up to your commit.
- `git tag day-09` names today's finished commit, so `git checkout day-09` or
  `git diff day-08 day-09` works later.

**Check it:**

    git log --oneline -n 1

It should show your `Day-09 | <your name> | Add. MCP server for the repository tools...` commit (or the merge) at
the top of `main`, and `git tag -l "day-*"` should end with `day-09`.

## Before you call it done

- `uv run python -m cartographer.probe` prints the tool, its description, and a file list
- `CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET" uv run python -m cartographer.probe` lists click's files
- Optional: `uv run mcp dev src/cartographer/server.py` opens, and the description in the UI is
  the docstring
- `uv run pytest -q` green, and the whole test file is offline — no subprocess, no socket
- `docs/mcp.md` has the installed `mcp` version in it and the real attribute spelling you
  observed in step 8
- `git grep -n "print(" src/cartographer/server.py` shows exactly one, and it writes to stderr
- `uv run mypy src` clean
- You can state, without looking, why the tool takes no repository path
