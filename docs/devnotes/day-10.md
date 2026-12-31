# Day 10: Anatomy of an MCP server: tools, resources, prompts

Dev notes for this day's post: [read the post](https://harshakatkam.dev/anatomy-of-an-mcp-server).
Step numbers follow the full build guide; steps only the repository owner needs, such as publishing to GitHub, are left out. New here? Start with [how to use these notes](README.md).

---

**Today's build:** tools, resources, prompts, and who controls each one

Today the server grows from one primitive to three: three more tools, two repository-wide
resources plus a URI template, and one prompt. The code is small. The decision that takes the
time is which of the three each capability belongs in, because that decision is really about
who gets to trigger it — the model, the application, or the person.

Time: about two hours.

## Where you are starting from

`~/workspace/personal/cartographer` on `main`, from yesterday:

- `src/cartographer/server.py` — `mcp = MCPServer("cartographer")`, one tool
  `list_repo_files`, `main()` printing to stderr and calling `mcp.run()`.
- `src/cartographer/probe.py` — `items`, `attribute`, `text_of`, `failed`, `describe`,
  `main`.
- `src/cartographer/tools.py` — `list_files`, `read_file`, `outline`, `read_symbol`,
  `parsed`, `resolve`, `PYTHON_SUFFIXES`, `ToolError`, and the two toolsets.
- `src/cartographer/budget.py` — `SOURCE_SUFFIXES`, `SKIP_DIRECTORIES`, `source_files`,
  `measure`, `Meter`, `METER`.
- `tests/test_server.py` — `rpc`, `advertised_tools`, `named`, `call`, a `repo` fixture, and
  five tests.
- `docs/mcp.md` with the 2026-07-28 notes and your installed SDK version.
- `pyproject.toml` with `mcp[cli]>=2.2,<3`.

One tool works over the protocol. The server cannot read a README, cannot outline a file, and
has no way to hand a client the shape of the whole repository in one attachment. And nothing
in the repo yet distinguishes "the model may reach for this" from "the application may attach
this", which is the distinction the three primitives are built around.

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
| `src/cartographer/server.py` | edited | The MCP server. Grows from one tool to four tools, two resources, one resource template and one prompt. `main()` stays as it is. |
| `src/cartographer/probe.py` | edited | Your in-process MCP client. Learns to read a prompt result and to list all three primitives, not just tools. |
| `tests/test_server.py` | edited | Offline tests for the server. Gains wrappers for resources and prompts, a richer `repo` fixture, and sixteen test cases that pin the design down. |
| `docs/mcp-primitives.md` | new | The control hierarchy, which capability went into which primitive and why, and what your installed SDK actually did. |

Nothing else changes. `tools.py`, `symbols.py` and `budget.py` are reused exactly as they are;
the server only wraps them.

## Commands and tools today

| Command | What it does |
|---|---|
| `echo "$CARTOGRAPHER_TARGET"` | Prints the path of the pinned click checkout. |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Prints the commit the target is on; it must be click `8.5.0`'s. |
| `git checkout main` | Switches to the main branch, where yesterday's work was merged. |
| `git checkout -b day-10-three-primitives` | Creates today's branch and switches to it. |
| `git branch --show-current` | Prints the branch you are on. |
| `uv run python -c "..."` | Runs a short Python check inside the project's environment, such as reading one resource through an in-memory client. |
| `uv run python -m cartographer.probe` | Runs your probe, which now lists tools, resources, templates and prompts. |
| `uv run pytest -q tests/test_server.py` | Runs only the server tests, quietly. |
| `uv run pytest -q` | Runs the whole test suite, quietly. |
| `CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET" uv run mcp dev src/cartographer/server.py` | Opens the MCP Inspector against a server that serves click. |
| `CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET" uv run python -c "..."` | Measures the outline resource for click through the in-memory client. |
| `grep -c "<" docs/mcp-primitives.md` | Counts placeholders still left in the new doc; it should reach `0`. |
| `uv run ruff check . && uv run ruff format .` | Lints the project, then reformats it if the lint passed. |
| `uv run mypy src` | Type-checks the package in strict mode. |
| `git add -A` | Stages every change, new files included. |
| `git commit -m "..."` | Records the staged changes as one commit. |
| `git merge day-10-three-primitives` | Brings today's branch into `main`. |
| `git tag day-10` | Names today's finished commit so you can return to it. |
| `git log --oneline -1` | Shows the newest commit in one line. |
| `git tag -l "day-*"` | Lists the day tags, to confirm today's is there. |

New tools today: none

## The control hierarchy, before you write anything

Three server-side primitives, and the useful way to hold them in your head is not by what
they contain but by **who initiates them**:

| primitive | controlled by | initiated when |
|---|---|---|
| Prompts | the user | a person picks it out of a menu |
| Resources | the application | the client decides this context is worth attaching |
| Tools | the model | the model decides mid-turn that it needs something |

Source: the primitives pages under https://modelcontextprotocol.io/specification/2026-07-28

Three words in that table, defined once so the rest of the day reads cleanly:

- A **tool** is a function the server offers that the model can choose to call in the middle of
  its turn, the same idea as the hand-rolled `list_files` and `read_file` from week one.
- A **resource** is a piece of read-only content the server offers under an address (a URI such
  as `cartographer://index`). The client application reads it and decides whether to attach it
  to the conversation. The model does not call it.
- A **prompt** is a ready-made message template, with blanks, that the server offers to a
  person. The client shows it in a menu; a person picks it and fills the blanks.

A server that exposes only tools leaves everything to the model: each capability is used only if
the model thinks to ask for it, including a whole-repository index the application could have
known was useful.

Two of yesterday's constraints decide the rest of today, so re-read them:

- **List results MUST NOT vary per connection.** So `resources/list` cannot depend on who is
  connected. One resource per file would be allowed here, because this process serves one
  repository to everyone, but the list would grow with the repository. A small, fixed set is
  easier on every client.
- **There is no session.** A resource read carries a URI and nothing else. Whatever the
  server needs to know has to be in the URI or already in the process.

Which gives the design: the model gets tools for everything it might need mid-turn, the
application gets two small concrete resources that are worth attaching whole, and a URI
template covers single files without putting one entry per file in a list result.

## Step 1 — Make a branch for today's work

**Where:** the repository root, `~/workspace/personal/cartographer` — commands only, no file
changes.
**Why this step exists:** every day lands as one branch, so the diff for "three primitives"
can be read on its own.

**Run this:**

    cd ~/workspace/personal/cartographer
    git checkout main
    git checkout -b day-10-three-primitives

**What each part does:**

- `cd ~/workspace/personal/cartographer` moves your shell into the project, so every later
  command runs against the right repository.
- `git checkout main` switches to the main branch, where yesterday's work was merged.
- `git checkout -b day-10-three-primitives` creates a new branch with that name and switches to
  it in one go (`-b` means "create it first").

**Check it:**

    git branch --show-current

It should print `day-10-three-primitives`. If `git checkout main` refused because of local
changes, you have uncommitted work from yesterday: commit or stash it before going on.

## Step 2 — Replace the top of `server.py` with shared imports, constants and two helpers

**Where:** `src/cartographer/server.py` — edit to an existing file.
**Why this change exists:** it is the MCP server — the one place that takes cartographer's
existing tool functions and publishes them over the protocol so any MCP client (an editor,
another agent, the inspector) can use them.

Open `src/cartographer/server.py`. Delete everything from the first line down to, but **not
including**, `def main() -> None:` — that is yesterday's imports, the `mcp = MCPServer(...)`
line and yesterday's `list_repo_files`. Put the block below in its place. Keep `def main()`
and the `if __name__ == "__main__":` lines at the bottom exactly as they are; nothing today
changes them. Steps 3 to 5 each add more code between this block and `def main()`.

**Add this code:**

    import pathlib
    import sys
    from collections.abc import Callable
    from urllib.parse import quote

    from mcp.server import MCPServer
    from mcp.server.mcpserver.exceptions import ResourceNotFoundError, ToolError

    from cartographer import tools
    from cartographer.budget import source_files

    INDEX_URI = "cartographer://index"
    OUTLINE_URI = "cartographer://outline"

    MAX_INDEXED = 500
    MAX_OUTLINED = 200

    mcp = MCPServer("cartographer")

    def attempt(
        action: Callable[..., str], *arguments: object, refusal: type[Exception] = ToolError
    ) -> str:
        try:
            return action(*arguments)
        except tools.ToolError as error:
            message = str(error).replace("with read_file", "with read_repo_file")
            raise refusal(message) from error

    def source_paths() -> list[str]:
        return sorted(
            path.relative_to(tools.SANDBOX).as_posix() for path in source_files(tools.SANDBOX)
        )

**What each part does:**

- `import pathlib` — the standard library's path type. It is used once, in the outline
  resource, to read a file's suffix (`.py`) from a path string.
- `import sys` — kept from yesterday because `main()` still prints its startup line to
  `sys.stderr`. On stdio, stdout *is* the transport, so stderr is the only safe place for
  diagnostics.
- `from collections.abc import Callable` — the type for "something you can call". It lets
  `attempt` below say that its first argument is a function returning `str`.
- `from urllib.parse import quote` — the standard library function that escapes characters with a
  special meaning in an address. Step 4 uses it.
- `from mcp.server.mcpserver.exceptions import ResourceNotFoundError, ToolError` — the SDK's own
  errors for a refusal you saw coming. Raise one and the client receives your message; raise
  anything else and the SDK treats it as a crash and hides the text.
- `from mcp.server import MCPServer` — the server class from the `mcp` 2.x SDK. It was called
  `FastMCP` before 2.0; the old import now raises a deliberate `ModuleNotFoundError`.
- `from cartographer import tools` — the module that already holds `list_files`, `read_file`,
  `outline`, `read_symbol`, `resolve`, `SANDBOX` and `ToolError`. The server adds no reading
  logic of its own; it only wraps these.
- `from cartographer.budget import source_files` — the generator from the token-counting day
  that walks the repository and yields every file whose suffix is in `SOURCE_SUFFIXES`
  (`.py`, `.md`, `.toml` and a few others), skipping `.git`, `.venv` and similar. Reusing it
  means the index counts exactly the files the cost meter counted.
- `INDEX_URI = "cartographer://index"` and `OUTLINE_URI = "cartographer://outline"` — the two
  fixed addresses of the two concrete resources. A **URI** is just an address string with a
  scheme in front (`cartographer://`); the scheme is yours to invent. They are constants so the
  decorators and the tests cannot drift apart by a typo.
- `MAX_INDEXED = 500` and `MAX_OUTLINED = 200` — hard caps on how many files the index lists
  and how many files the outline covers. Both resources grow with the repository, and the
  reader pays for every character. The caps are in the first version because a small test
  repository would never show that they were missing.
- `mcp = MCPServer("cartographer")` — creates the server object, named `cartographer`. The
  2.x constructor takes the name and nothing else you need; host and port moved to `run()`.
  Every decorator below (`@mcp.tool()`, `@mcp.resource(...)`, `@mcp.prompt()`) registers a
  function on this one object.
- `def attempt(action, *arguments, refusal=ToolError)` — the whole error policy of the server, in one
  place. It calls `action(*arguments)` (the `*` unpacks the extra arguments into the call). If
  that raises `tools.ToolError`, it raises the SDK's version instead, with the same message, so
  the client can read it. `refusal` chooses which SDK error: `ToolError` for tools, which gives a
  result flagged as an error, and `ResourceNotFoundError` for a file resource in step 5. It
  comes after `*arguments`, so it can only be passed by name. `type[Exception]` means "an
  exception class", not an instance.
- `raise ... from error` keeps the original exception attached for your own logs.
- `.replace("with read_file", "with read_repo_file")` fixes one name in those messages. The
  `ToolError` strings were written for the local agent, where the fallback tool is called
  `read_file` ("read it with read_file instead"); over MCP that tool is `read_repo_file`
  (Step 3 explains the longer names). An instruction naming a tool the client never listed is an
  instruction the model cannot follow. The match includes the word `with`, so a file path that
  happens to contain `read_file` is left alone.
- Anything that is not a `tools.ToolError`, such as a bug, is not caught here. The SDK reports it to
  the client as a crash without its text.
- `def source_paths()` — every source file under the sandbox root, as a sorted list of
  relative paths. `source_files(tools.SANDBOX)` yields absolute paths;
  `path.relative_to(tools.SANDBOX)` cuts the root off the front; `.as_posix()` turns the path
  into a string with forward slashes even on Windows, because these strings end up inside
  URIs. `sorted(...)` makes the order stable, so two reads of the same repository return the
  same text. It reads `tools.SANDBOX` at call time rather than copying it at import, so a test
  that swaps the sandbox with `monkeypatch` is honoured.

**Check it:**

    uv run python -c "from cartographer import server; print(server.source_paths()[:5])"

You should see up to five relative paths such as `'README.md'` and `'pyproject.toml'`. An
`ImportError` here means a typo in the imports or an `mcp` older than 2.2.

## Step 3 — Add the four read tools

**Where:** `src/cartographer/server.py` — edit to an existing file.
**Why this change exists:** see step 2; this step gives the model its four ways in.

Add this block directly below `source_paths`, above `def main()`. The first function,
`list_repo_files`, is yesterday's tool with one extra sentence in its docstring; the other
three are new.

**Add this code:**

    @mcp.tool()
    def list_repo_files(pattern: str) -> str:
        """List files in the repository this server was started against, whose path matches
        a glob pattern such as '*.py' or 'src/**/*.py'. Paths come back relative to the
        repository root. Start here: it is the cheapest way to learn the shape of a
        repository you have not seen. For any Python file this returns, call
        outline_python_file next rather than reading it. Returns at most 200 paths, so
        narrow the pattern if you hit the cap.
        """
        return attempt(tools.list_files, pattern)

    @mcp.tool()
    def outline_python_file(path: str) -> str:
        """List every symbol a Python file defines - classes, functions, methods and module
        constants - one per line with its line range, and no source code at all. Costs a few
        dozen lines instead of the whole file and tells you which symbol is worth reading.
        Call this before read_python_symbol. Only works on Python; use read_repo_file for
        anything else.
        """
        return attempt(tools.outline, path)

    @mcp.tool()
    def read_python_symbol(path: str, name: str) -> str:
        """Read the source of one named symbol from a Python file, as numbered lines,
        including its decorators. Spell the name exactly as outline_python_file printed it: a
        method is 'ClassName.method'. This is the cheapest way to read code, because it
        returns one definition instead of one file. Refuses a symbol over 400 lines and tells
        you which line it starts on.
        """
        return attempt(tools.read_symbol, path, name)

    @mcp.tool()
    def read_repo_file(path: str, start: int, end: int) -> str:
        """Read a slice of any file in the repository, as numbered lines, from start to end
        inclusive and counting from 1. Use this only for files outline_python_file cannot
        handle - a README, a pyproject.toml, a data file - or when read_python_symbol has
        told you a definition is too long to return whole. Returns at most 400 lines.
        """
        return attempt(tools.read_file, path, start, end)

**What each part does:**

- `@mcp.tool()` — registers the function below it as an MCP **tool** on `mcp`. From now on a
  client's `tools/list` request returns it, and a `tools/call` request runs it. The function's
  name becomes the tool's name on the wire.
- The **docstring** of each function is the tool's description on the wire, word for word.
  It is not a comment; it is the text the model reads when deciding which tool to call. That
  is why these are long. The four docstrings are the `SYMBOL_TOOLS` descriptions from
  `docs/tool-design.md`, edited for the new tool names and nothing else, so the four
  description rules still hold: each names the next tool to call, the last resort is described
  by when not to use it, every limit is stated in the caller's units (200 paths, 400 lines),
  and the format of a parameter (`'ClassName.method'`) sits next to it.
- The **type hints** on the parameters (`pattern: str`, `start: int`) are turned by the SDK
  into the tool's JSON Schema — the machine-readable description of its arguments. None of
  the parameters has a default value, so every one is marked required in that schema. A
  parameter with a default becomes optional, and an optional field is one the model can
  silently leave out.
- `list_repo_files(pattern)` returns `attempt(tools.list_files, pattern)`. Yesterday it had its own
  `try` / `except`; the shared helper replaces that, and yesterday's refusal test still passes. A
  pattern that matches nothing is not a refusal: it comes back as the ordinary answer `no files
  match '*.rs'`. The only change to the description is the sentence "For any Python file this returns, call outline_python_file next rather than
  reading it." — the workflow pointer.
- `outline_python_file(path)` returns `attempt(tools.outline, path)`: the one-line-per-symbol
  outline from the tool-design day, or a refusal if the path is outside the sandbox, not Python,
  or does not parse.
- `read_python_symbol(path, name)` returns `attempt(tools.read_symbol, path, name)`: one
  definition as numbered lines, or a refusal that lists the names that do exist.
- `read_repo_file(path, start, end)` returns `attempt(tools.read_file, path, start, end)`:
  the escape hatch for READMEs, config files and over-long definitions.
- **The names got longer on purpose.** A client merges the tools from every server it is
  connected to into one list. `outline` on its own is a verb; `outline_python_file` says what
  it outlines, and it will not collide with a tool called `outline` on some other server.

**Check it:**

    uv run python -m cartographer.probe

The probe is still yesterday's version at this point, so it prints every tool with its
description. You should see four `tool` lines — `list_repo_files`, `outline_python_file`,
`read_python_symbol`, `read_repo_file` — each followed by its docstring. Fewer than four means
a missing `@mcp.tool()` line; a traceback at import usually means a typo in a type hint.

## Step 4 — Add the two repository-wide resources

**Where:** `src/cartographer/server.py` — edit to an existing file.
**Why this change exists:** see step 2; this step gives the *application* something it can
attach before the model says a word.

Add this block directly below `read_repo_file`, above `def main()`.

**Add this code:**

    @mcp.resource(INDEX_URI)
    def index() -> str:
        """The repository this server is serving: its root, how many source files are under
        it, and a repo:// URI for each one.
        """
        paths = source_paths()
        shown = paths[:MAX_INDEXED]
        omitted = len(paths) - len(shown)
        tail = "" if omitted == 0 else f"\n... and {omitted} more source files"
        listed = "\n".join(f"repo://{quote(path, safe='')}" for path in shown)
        return f"root {tools.SANDBOX}\nsource files {len(paths)}\n\n{listed}{tail}"

    @mcp.resource(OUTLINE_URI)
    def repository_outline() -> str:
        """Every symbol defined by every Python file under the repository root, file by file,
        with line ranges and no source code. The shape of the whole repository in one
        attachment.
        """
        sections: list[str] = []
        for path in source_paths():
            if pathlib.Path(path).suffix not in tools.PYTHON_SUFFIXES:
                continue
            if len(sections) >= MAX_OUTLINED:
                sections.append(f"... more Python files, over the {MAX_OUTLINED} file cap")
                break
            section = outline_section(path)
            if section:
                sections.append(section)
        return "\n\n".join(sections) or "no Python files under this root"

    def outline_section(path: str) -> str:
        try:
            return tools.outline(path) if tools.parsed(path)[1] else ""
        except tools.ToolError as error:
            return f"error: {error}"

**What each part does:**

- `@mcp.resource(INDEX_URI)` — registers `index` as a **resource** at the fixed address
  `cartographer://index`. A client sees it in `resources/list` and fetches it with
  `resources/read`. Because the URI has no `{placeholder}` in it, this is a *concrete*
  resource: one address, one piece of content.
- The docstring becomes the resource's description, which a client shows next to it.
- In `index`: `paths = source_paths()` gets every source file; `shown = paths[:MAX_INDEXED]`
  keeps at most 500; `omitted` is how many were cut. `tail` is an empty string when nothing
  was cut, otherwise a line saying how many more exist — so a truncated list says it is
  truncated rather than pretending to be complete. `listed` turns each path into a
  `repo://` URI, one per line, that a client can read through the template in step 5.
  `quote(path, safe='')` writes each slash as `%2F`, because a plain `{path}` in a URI template
  does not match a raw slash. Without it, `src/app.py` would be listed at an address that does
  not open. The return value is the root, the total count, a blank line, then the list.
- `@mcp.resource(OUTLINE_URI)` — the second concrete resource, at `cartographer://outline`.
- In `repository_outline`: `sections` collects one outline per Python file. The loop walks
  the same sorted `source_paths()`. `pathlib.Path(path).suffix` reads the extension, and any
  file that is not in `tools.PYTHON_SUFFIXES` (`.py`, `.pyi`) is skipped with `continue`,
  because an outline only exists for Python. When `sections` already holds `MAX_OUTLINED`
  entries, one final line saying the cap was hit is appended and the loop stops with `break`.
  Otherwise `outline_section(path)` supplies that file's outline, and an empty section is left
  out.
- `if section:` skips a Python file that defines nothing, such as an empty
  `__init__.py` or one that only re-imports names. Without it, every such file would add an
  `error: ... defines no symbols` line to the outline: true for a tool call, noise in a
  whole-repository view. click `8.5.0` has four such files.
- `outline_section(path)` asks `tools.parsed`, the same reader `outline` uses, whether the file has any
  spans, and returns `""` if it has none. A file that cannot be read or parsed raises
  `ToolError`; that becomes one `error:` line in the outline, because a broken file is worth
  knowing about and should not fail the whole read. This is the one place that turns a refusal
  into text, because here it is one line among many and not the answer.
- `"\n\n".join(sections)` separates files with a blank line, and the `or` supplies a readable
  answer for a repository with no Python at all (an empty string is falsy in Python).
- **Why these two are resources and not tools.** An editor about to answer a question about
  an unfamiliar repository should be able to attach the repository's shape *before* the model
  has said anything. That is an application decision, made once. As a tool,
  the same outline would be read only if the model thought to ask for it.
- Both are computed from disk and the syntax tree: no model call, no network, so a read is
  cheap and repeatable. The spec has a place to say so: list and read results carry `ttlMs`
  (how long a client may reuse the answer) and `cacheScope`. `mcp` 2.4.1 fills in the cautious
  defaults, `0` and `private`.

**Check it:** read the index through a real in-memory client:

    uv run python -c "
    import asyncio
    from mcp import Client
    from cartographer import probe, server

    async def go() -> None:
        async with Client(server.mcp) as client:
            text = probe.text_of(await client.read_resource('cartographer://index'))
            print(text[:300])

    asyncio.run(go())
    "

`Client(server.mcp)` connects to the server object in this process; `read_resource` sends a
`resources/read` request for the URI; `probe.text_of` pulls the text out of the result's
`contents`. You should see `root /Users/you/workspace/personal/cartographer`, a `source files` count, a
blank line and the first few `repo://` URIs. If the count is 0, `CARTOGRAPHER_ROOT` is set in
your shell to somewhere else — `echo $CARTOGRAPHER_ROOT` to find out.

## Step 5 — Add the file template and the prompt

**Where:** `src/cartographer/server.py` — edit to an existing file.
**Why this change exists:** see step 2; this step covers the unbounded set of single files, and
gives the *person* a primitive of their own.

Add this block directly below `outline_section`, above `def main()`. After this step the
file is, top to bottom: the step 2 block, the four tools, the two resources, this block, then
yesterday's unchanged `main()` and `if __name__ == "__main__":` lines.

**Add this code:**

    @mcp.resource("repo://{path}")
    def repo_file(path: str) -> str:
        """One file from the repository, verbatim, with no line numbers. Fill this template
        from a repo:// URI listed by cartographer://index.
        """
        return attempt(file_text, path, refusal=ResourceNotFoundError)

    def file_text(path: str) -> str:
        return tools.resolve(path).read_text(errors="replace")

    @mcp.prompt()
    def explain_symbol(path: str, name: str) -> str:
        """Explain one symbol in the repository, grounded in what the tools return."""
        return (
            f"Explain {name} in {path}.\n\n"
            f"Call outline_python_file on {path} first if you need the exact spelling of the "
            f"name, then read_python_symbol to get the definition. Say what it does, what "
            f"depends on it, and what would break if it were deleted. Cite the line numbers "
            f"the tool returned. Where the code does not tell you, say so rather than "
            f"guessing."
        )

**What each part does:**

- `@mcp.resource("repo://{path}")` — the curly braces make this a **resource template**: an
  RFC 6570 URI template, meaning an address pattern with a blank in it. It is advertised
  through `resources/templates/list`, not `resources/list`. A client that wants
  `repo://README.md` sends that URI, the SDK matches it against the pattern, and passes
  `README.md` to the function as `path`. That is how one registration covers every file
  without listing one resource per file.
- `file_text(path)` does the reading. `tools.resolve(path)` is the same sandbox check the
  file-reading tools use: it joins the path onto the root, resolves `..` and symlinks, and raises
  `ToolError` if the result is outside the root or is not a file. `.read_text(errors="replace")`
  reads the file as text, swapping undecodable bytes for a placeholder character instead of
  crashing on a binary file.
- `attempt(file_text, path, refusal=ResourceNotFoundError)` uses the shared helper. The spec says a
  resource that does not exist must come back as the protocol error `-32602`, and
  `ResourceNotFoundError` is how the SDK sends that. Returning `error: ...` as text would hand the
  application an error message dressed up as the file.
- **The template returns the file verbatim; `read_repo_file` returns the same file with line
  numbers and a header.** That is not duplication. This resource is the bytes, for an application
  that will paste them into context. A tool is a view of the bytes, shaped for a model that
  has to cite line numbers.
- `@mcp.prompt()` — registers `explain_symbol` as a **prompt**. Its two parameters, `path` and
  `name`, become the prompt's arguments, which a client can ask a person to fill in.
  The docstring becomes the prompt's description.
- The return value is the message text the client will send once the blanks are filled. The
  parenthesised f-strings are joined into one string by Python (adjacent string literals
  concatenate). Every sentence is routing: outline first, then read the definition, say what
  it does and what depends on it, cite the returned line numbers, admit ignorance rather than
  guess. It names the tools by their MCP names, because those are the names the model will
  see.
- Nothing calls a model here. A prompt is a template the server hands back and the client
  sends. It is a prompt rather than a longer tool description because a prompt is the
  primitive meant for a person to invoke deliberately, and "explain this symbol properly" is something
  a person asks for on purpose.

**Check it:** read one file through the template, the same way as in step 4:

    uv run python -c "
    import asyncio
    from mcp import Client
    from cartographer import probe, server

    async def go() -> None:
        async with Client(server.mcp) as client:
            text = probe.text_of(await client.read_resource('repo://pyproject.toml'))
            print(text[:200])

    asyncio.run(go())
    "

You should see the top of your `pyproject.toml` with no line numbers and no header — the
bytes, not a view. Then try a nested file: replace the URI with
`repo://src%2Fcartographer%2Ftools.py` and it opens, but with raw slashes it comes back
`Unknown resource`. The prompt is checked by the tests in step 10.

## Step 6 — Teach the probe to read a prompt result

**Where:** `src/cartographer/probe.py` — edit to an existing file.
**Why this change exists:** `probe.py` is your own MCP client. It connects to the server object
in-process and prints what it advertises, and its small adapter functions are the one place
the repo reads the SDK's result objects.

Add this function directly below `failed`, next to the other adapters.

**Add this code:**

    def prompt_text(result: Any) -> str:
        rendered: list[str] = []
        for message in items(result, "messages"):
            content = getattr(message, "content", message)
            rendered.append(attribute(content, "text") or str(content))
        return "\n".join(rendered).strip()

**What each part does:**

- `def prompt_text(result: Any) -> str` — turns the result of a `prompts/get` request into
  plain text. `Any` is already imported at the top of `probe.py`.
- `rendered` collects one string per message.
- `items(result, "messages")` reuses yesterday's adapter: it reads the `.messages` attribute
  if the result has one, otherwise treats the result as a list. A prompt result is a list of
  messages, because a prompt may expand into several turns.
- `getattr(message, "content", message)` takes the message's `content` if it has one, and
  falls back to the message itself.
- `attribute(content, "text") or str(content)` reads the text of a text block; if there is no
  `text` attribute, `attribute` returns `""` and the `or` falls back to the block's string form,
  so you see *something* rather than a silent blank.
- `"\n".join(rendered).strip()` joins the messages with newlines and trims surrounding
  whitespace.

**Check it:**

    uv run python -c "from cartographer import probe; print(probe.prompt_text)"

It should print `<function prompt_text at 0x...>`. The real check is the prompt test in step 10.

## Step 7 — Make the probe report all three primitives

**Where:** `src/cartographer/probe.py` — edit to an existing file.
**Why this change exists:** see step 6.

Find `async def describe() -> str:` and replace the whole function with the version below.
`main` does not change.

**Add this code:**

    async def describe() -> str:
        lines = [f"root     {tools.SANDBOX}"]
        async with Client(server.mcp) as client:
            for tool in items(await client.list_tools(), "tools"):
                lines.append(f"tool     {tool.name}")
            for resource in items(await client.list_resources(), "resources"):
                lines.append(f"resource {attribute(resource, 'uri')}")
            templates = await client.list_resource_templates()
            for template in items(templates, "resource_templates", "resourceTemplates"):
                lines.append(f"template {attribute(template, 'uri_template', 'uriTemplate')}")
            for prompt in items(await client.list_prompts(), "prompts"):
                lines.append(f"prompt   {prompt.name}")
            result = await client.call_tool("list_repo_files", {"pattern": "*.py"})
            lines.append(f"call     list_repo_files('*.py')  failed={failed(result)}")
            lines.append(text_of(result))
        return "\n".join(lines)

**What each part does:**

- `lines = [f"root     {tools.SANDBOX}"]` — first line of the report: which repository this
  server process is serving. The padding lines the columns up.
- `async with Client(server.mcp) as client:` — opens an in-memory connection to the server
  object in this same process: no subprocess, no socket. `async with` closes it when the
  block ends.
- The `list_tools()` loop prints one `tool` line per tool. Yesterday's version also printed
  each description; that line is gone because four descriptions of 300-plus characters each
  made the output unreadable, and `mcp dev` shows them better.
- `list_resources()` returns the concrete resources; `attribute(resource, 'uri')` reads each
  one's address as a string.
- `list_resource_templates()` returns the templates. `items(templates, "resource_templates",
  "resourceTemplates")` tries the 2.x snake_case attribute name first and the wire's camelCase
  name second, because the SDK renamed attributes wholesale at 2.0. Likewise
  `attribute(template, 'uri_template', 'uriTemplate')`.
- `list_prompts()` returns the prompts; one `prompt` line each.
- The last three lines are yesterday's: call `list_repo_files` with `*.py`, report whether
  the result was flagged as an error, then print its text. `text_of` already reads both
  `content` (a tool result) and `contents` (a resource read), so no second reader is needed.
- `return "\n".join(lines)` — the whole report as one string, which `main` prints.

**Check it:** run the probe in step 11. If you get `AttributeError: ... has no attribute
'list_resource_templates'`, your installed SDK spells that method differently; step 12 shows
how to find the real name.

## Step 8 — Add test helpers for resources and prompts

**Where:** `tests/test_server.py` — edit to an existing file.
**Why this change exists:** it is the offline test suite for the server. Every test talks to the
server through the real in-memory client, so it tests the protocol surface, not just the
Python functions.

In the import at the top of the file, change `from mcp import Client` to
`from mcp import Client, MCPError`. Then add these six functions directly below yesterday's `call` function.

**Add this code:**

    def resources() -> list[Any]:
        return probe.items(rpc("list_resources"), "resources")

    def templates() -> list[Any]:
        listed = rpc("list_resource_templates")
        return probe.items(listed, "resource_templates", "resourceTemplates")

    def prompts() -> list[Any]:
        return probe.items(rpc("list_prompts"), "prompts")

    def read(uri: str) -> Any:
        return rpc("read_resource", uri)

    def read_error(uri: str) -> MCPError:
        async def action() -> MCPError:
            async with Client(server.mcp) as client:
                with pytest.raises(MCPError) as caught:
                    await client.read_resource(uri)
            return caught.value

        return asyncio.run(action())

    def fetch_prompt(name: str, arguments: dict[str, Any]) -> Any:
        return rpc("get_prompt", name, arguments)

**What each part does:**

- Each function is a one-line wrapper over yesterday's `rpc(method, *arguments)`, which opens
  a fresh in-memory connection, calls the named client method and returns the result. A fresh
  connection per call is right here: the protocol is stateless, so nothing should depend on
  reusing one.
- `resources()` lists the concrete resources and unwraps them with `probe.items`.
- `templates()` lists the resource templates, trying both attribute spellings, as the probe
  does.
- `prompts()` lists the prompts.
- `read(uri)` reads one resource by address and returns the raw result.
- `read_error(uri)` reads an address that should be refused and returns the error. `MCPError` is
  what the SDK's client raises for a protocol error. It is caught inside the `async with`,
  because an exception that leaves that block arrives wrapped in an `ExceptionGroup`.
- `fetch_prompt(name, arguments)` asks the server to fill a prompt's blanks and returns the
  raw result.
- They are named for what the test means, not for the SDK method, so the tests read as
  sentences and an SDK rename changes one line here.

**Check it:**

    uv run pytest -q tests/test_server.py

Five of yesterday's six tests pass. `test_the_server_advertises_exactly_the_tools_it_registered`
now fails, because it expects one tool and the server has four; step 10 replaces it. Nothing
calls the new helpers yet.

## Step 9 — Give the `repo` fixture something worth outlining

**Where:** `tests/test_server.py` — edit to an existing file.
**Why this change exists:** see step 8.

Find yesterday's `repo` fixture (the function decorated with `@pytest.fixture`) and replace it,
decorator included, with the block below. Put the `APP = ...` line directly above it.

**Add this code:**

    APP = 'VALUE = 1\n\n\ndef greet(name: str) -> str:\n    return f"hello {name}"\n'

    @pytest.fixture
    def repo(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> pathlib.Path:
        (tmp_path / "src").mkdir()
        (tmp_path / "src" / "app.py").write_text(APP)
        (tmp_path / "README.md").write_text("# hello\n")
        monkeypatch.setattr(tools, "SANDBOX", tmp_path.resolve())
        return tmp_path

**What each part does:**

- `APP` is the source of a tiny Python file: `VALUE = 1`, two blank lines, then a two-line
  `greet` function. That is five lines and two symbols, and both numbers appear in the
  assertions in step 10. Keeping it as one constant means the tests and the file cannot
  disagree.
- `@pytest.fixture` marks `repo` as a **fixture**: pytest runs it before any test that names
  `repo` as a parameter, and passes its return value in.
- `monkeypatch` and `tmp_path` are fixtures pytest provides: `tmp_path` is a fresh empty
  directory per test, and `monkeypatch` changes an attribute for the duration of one test and
  restores it afterwards.
- The three `mkdir` / `write_text` lines build a two-file repository: `src/app.py` holding
  `APP`, and a one-line `README.md`.
- `monkeypatch.setattr(tools, "SANDBOX", tmp_path.resolve())` points the server at that
  directory for this test only. It works because every tool, resource and `source_paths` read
  `tools.SANDBOX` at call time.
- `return tmp_path` hands the directory to the test, so it can build expected paths from it.

**Check it:**

    uv run pytest -q tests/test_server.py

Still five passing and the same one failing. `test_calling_the_tool_returns_what_the_local_function_returns` still
expects exactly `src/app.py`, which the new fixture still produces.

## Step 10 — Replace one test and add the rest

**Where:** `tests/test_server.py` — edit to an existing file.
**Why this change exists:** see step 8.

Only one of yesterday's tests is now wrong: delete
`test_the_server_advertises_exactly_the_tools_it_registered`, which asserted a single tool.
The description, schema and call tests select by name through `named`, so they keep passing
unchanged. Then add the block below at the end of the file. Its first test replaces the one
you deleted; the others are new.

**Add this code:**

    def test_the_server_advertises_the_four_read_tools() -> None:
        assert sorted(tool.name for tool in advertised_tools()) == [
            "list_repo_files",
            "outline_python_file",
            "read_python_symbol",
            "read_repo_file",
        ]

    def test_every_tool_carries_a_description_and_describes_its_parameters() -> None:
        for tool in advertised_tools():
            assert len(tool.description) > 120, tool.name
            assert tool.input_schema["type"] == "object"
            assert tool.input_schema["required"] == list(tool.input_schema["properties"])

    def test_only_the_two_repository_wide_views_are_concrete_resources() -> None:
        listed = sorted(probe.attribute(resource, "uri") for resource in resources())

        assert listed == ["cartographer://index", "cartographer://outline"]

    def test_a_single_file_is_a_template_not_a_listed_resource() -> None:
        advertised = [probe.attribute(t, "uri_template", "uriTemplate") for t in templates()]

        assert advertised == ["repo://{path}"]

    def test_the_index_names_the_root_and_a_uri_for_every_source_file(repo: pathlib.Path) -> None:
        text = probe.text_of(read("cartographer://index"))

        assert f"root {repo.resolve()}" in text
        assert "source files 2" in text
        assert "repo://src%2Fapp.py" in text
        assert "repo://README.md" in text

    def test_every_file_uri_in_the_index_can_be_read(repo: pathlib.Path) -> None:
        index = probe.text_of(read("cartographer://index")).splitlines()
        uris = [line for line in index if line.startswith("repo://")]

        assert [probe.text_of(read(uri)) for uri in uris] == ["# hello", APP.strip()]

    @pytest.mark.parametrize("uri", ["repo://gone.py", "repo://..%2Fsecret", "repo://%2Fetc%2Fpasswd"])
    def test_a_file_the_server_will_not_serve_is_an_error_not_text(
        repo: pathlib.Path, uri: str
    ) -> None:
        assert read_error(uri).error.code == -32602

    def test_one_broken_file_does_not_fail_the_repository_outline(repo: pathlib.Path) -> None:
        (repo / "src" / "broken.py").write_text("def oops(:\n")
        (repo / "src" / "__init__.py").write_text("")

        text = probe.text_of(read("cartographer://outline"))

        assert "error: src/broken.py does not parse as Python" in text
        assert "function greet" in text
        assert "__init__" not in text

    def test_the_repository_wide_views_say_when_they_were_cut(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        (repo / "src" / "zebra.py").write_text(APP)
        monkeypatch.setattr(server, "MAX_INDEXED", 1)
        monkeypatch.setattr(server, "MAX_OUTLINED", 1)

        assert "and 2 more source files" in probe.text_of(read("cartographer://index"))
        outlined = probe.text_of(read("cartographer://outline"))
        assert "over the 1 file cap" in outlined
        assert "zebra.py" not in outlined

    def test_the_repository_outline_carries_symbols_and_no_source(repo: pathlib.Path) -> None:
        text = probe.text_of(read("cartographer://outline"))

        assert "src/app.py: 2 symbols across 5 lines" in text
        assert "constant VALUE" in text
        assert "function greet" in text
        assert "hello {name}" not in text
        assert "README" not in text

    def test_a_tool_error_arrives_as_a_message_the_model_can_act_on(repo: pathlib.Path) -> None:
        unknown = call("read_python_symbol", {"path": "src/app.py", "name": "nope"})
        not_python = call("outline_python_file", {"path": "README.md"})

        assert probe.failed(unknown) is True
        assert "src/app.py has no symbol named 'nope'" in probe.text_of(unknown)
        assert "greet" in probe.text_of(unknown)
        assert "read it with read_repo_file" in probe.text_of(not_python)

    def test_a_path_outside_the_root_never_returns_a_file(repo: pathlib.Path) -> None:
        result = call("read_repo_file", {"path": "/etc/passwd", "start": 1, "end": 5})
        text = probe.text_of(result)

        assert probe.failed(result) is True
        assert "outside the sandbox" in text
        assert "root:" not in text

    def test_the_prompt_dictates_the_workflow_and_names_the_tools() -> None:
        text = probe.prompt_text(fetch_prompt("explain_symbol", {"path": "a.py", "name": "run"}))

        assert "Explain run in a.py" in text
        assert "outline_python_file" in text
        assert "read_python_symbol" in text
        assert "say so rather than guessing" in text

    def test_the_prompt_is_advertised_with_both_of_its_arguments() -> None:
        prompt = next(found for found in prompts() if found.name == "explain_symbol")

        assert sorted(probe.attribute(argument, "name") for argument in prompt.arguments) == [
            "name",
            "path",
        ]

**What each part does:**

- `test_the_server_advertises_the_four_read_tools` — lists the tools, sorts their names and
  compares to the exact four. Sorting is needed because the protocol promises no order.
- `test_every_tool_carries_a_description_and_describes_its_parameters` — for every tool, the
  description is over 120 characters (a docstring was not lost), the input schema is a JSON
  `object`, and `required == list(properties)`: every parameter is required, the same
  invariant `json_object` enforces on the local toolset. Put a default back on any tool
  parameter and this turns red, which is what you want.
- `test_only_the_two_repository_wide_views_are_concrete_resources` — the design decision as a
  test. It reads each listed resource's URI, sorts, and expects exactly
  the index and the outline. Someone
  who later registers a resource per file makes this test fail.
- `test_a_single_file_is_a_template_not_a_listed_resource` — the only template is
  `repo://{path}`. `t` is a short loop name inside a one-line comprehension.
- `test_the_index_names_the_root_and_a_uri_for_every_source_file` — reads
  `cartographer://index` against the fixture repository and checks the root line, a count of
  2 (the `.py` and the `.md`, both in `SOURCE_SUFFIXES`), and one `repo://` URI per file, with the
  slash escaped.
- `test_every_file_uri_in_the_index_can_be_read` — reads the index, then opens every address in it
  and compares the text with the files. Remove `quote` from `index` and this turns red.
- `test_a_file_the_server_will_not_serve_is_an_error_not_text` — a missing file, a path that climbs
  out, and an absolute path must each come back as the protocol error `-32602`, which the spec
  requires for a resource that does not exist.
- `test_one_broken_file_does_not_fail_the_repository_outline` — adds a file that does not parse and
  an empty `__init__.py`. The first becomes one `error:` line, the second is left out, and the
  good file is still outlined.
- `test_the_repository_wide_views_say_when_they_were_cut` — lowers both caps to 1 and checks that
  each view says it was cut.
- `test_the_repository_outline_carries_symbols_and_no_source` — reads `cartographer://outline`
  and checks the header `src/app.py: 2 symbols across 5 lines`, both symbol lines, that the
  function body (`hello {name}`) is absent, and that the README is absent because it is not
  Python.
- `test_a_tool_error_arrives_as_a_message_the_model_can_act_on` — calls `read_python_symbol`
  with a wrong name over the protocol and checks the failure flag is set and the text lists
  `greet`, the name that does exist. Then it asks `outline_python_file` for the README and
  checks the refusal names `read_repo_file`, the tool this client can actually call. That is
  `attempt` doing both of its jobs end to end.
- `test_a_path_outside_the_root_never_returns_a_file` — asks `read_repo_file` for
  `/etc/passwd`. It checks the error *and* the absence of `root:`, the first characters of a
  real passwd file, because a message followed by the file's contents would otherwise pass.
- `test_the_prompt_dictates_the_workflow_and_names_the_tools` — fills `explain_symbol` with
  `a.py` and `run`, reads the text with `probe.prompt_text`, and checks the filled-in first
  line, both tool names and the "say so rather than guessing" instruction. It needs no
  fixture: a prompt does not touch the repository.
- `test_the_prompt_is_advertised_with_both_of_its_arguments` — finds `explain_symbol` in the
  prompt list with `next(...)` and checks its argument names are `name` and `path`, i.e. that
  the SDK turned the Python parameters into prompt arguments.

**Check it:**

    uv run pytest -q

Every test should pass: 75 in the recorded build, 21 of them in this file.

## Step 11 — Run the probe and see all three primitives

**Where:** the repository root, `~/workspace/personal/cartographer` — commands only, here and
in the next three steps.
**Why this step exists:** the tests prove the protocol surface; Steps 11 to 14 show you what a
real client sees, ending against a repository the server has never met.

**Run this:**

    uv run python -m cartographer.probe

**What each part does:**

`python -m cartographer.probe` runs `probe.py` as a script, which calls `main()`, which prints
`describe()`.

**Check it:** expected shape:

    root     /Users/you/workspace/personal/cartographer
    tool     list_repo_files
    tool     outline_python_file
    tool     read_python_symbol
    tool     read_repo_file
    resource cartographer://index
    resource cartographer://outline
    template repo://{path}
    prompt   explain_symbol
    call     list_repo_files('*.py')  failed=False
    src/cartographer/__init__.py
    ...

Four `tool` lines, two `resource` lines, one `template`, one `prompt`, then the file list.

## Step 12 — If a client method is spelled differently, find the real name

**Where:** the repository root.
**Why this step exists:** only needed if Step 11 failed with an `AttributeError`; it finds out
what your SDK calls its methods rather than guessing.

**Run this:**

    uv run python -c "
    import asyncio
    from mcp import Client
    from cartographer import server

    async def go() -> None:
        async with Client(server.mcp) as client:
            print([a for a in dir(client) if a.startswith(('list', 'read', 'get', 'call'))])

    asyncio.run(go())
    "

**What each part does:**

That opens a client and prints every method whose name starts with `list`, `read`, `get` or
`call`. `asyncio.run(go())` runs the async function from ordinary code.

**Check it:** a list of method names. Use the names it prints wherever `probe.py` or the tests
call a client method that does not exist in your version.

## Step 13 — Open the inspector against a real repository (optional)

**Where:** the repository root.
**Why this step exists:** the inspector shows each primitive the way a real client presents it,
and pointing it at click proves the root is a property of the process.

**Run this:**

    CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET" uv run mcp dev src/cartographer/server.py

**What each part does:**

There is no clone: the repository is the pinned click `8.5.0` from day 00, whose path is in
`$CARTOGRAPHER_TARGET`. `CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"` sets an environment variable
for that one command only, so the server process starts with click as its sandbox — the root is
a property of the process, set before it starts. `uv run mcp dev src/cartographer/server.py`
launches the official MCP Inspector, a browser UI that connects to your server. It needs Node.js
and asks before downloading the Inspector the first time.

This step was not run for the recorded build. The same reads were made with the project's own
client, over stdio and in memory, and the results below come from those.

**Check it:** four things to do in the inspector, in order:

1. **Read `cartographer://index`.** Confirm the root is the path `echo "$CARTOGRAPHER_TARGET"` prints and the file
   count matches what `python -m cartographer.budget "$CARTOGRAPHER_TARGET"` reported in week one.
2. **Read `cartographer://outline`.** Scroll it and ask yourself
   whether you could find your way around click from this alone. Note how many characters it
   is; compare that to the character count of the repository from `docs/measurements.md`.
3. **Read a file through the template.** Try `repo://README.md`, `repo://src/click/core.py` and
   `repo://src%2Fclick%2Fcore.py`. On `mcp` 2.4.1 the first and third open and the second comes back
   `Unknown resource`: a plain `{path}` does not match a raw slash, so a slash in the value is
   written `%2F`. The index already lists the third form. Write what you see in
   `docs/mcp-primitives.md`. `read_repo_file` takes a plain string
   argument, so it has no such rule.
4. **Run the `explain_symbol` prompt** with `path=src/click/core.py` and `name=Context`.
   Read the text it produces. Nothing calls a model here — a prompt is a template the client
   fills and then sends, and seeing that in the inspector is what makes the primitive click.

## Step 14 — Confirm the outline resource is bounded

**Where:** the repository root.
**Why this step exists:** a resource with no size limit would hand a client an unbounded
document; this measures the real one against click.

**Run this:**

    CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET" uv run python -c "
    import asyncio
    from mcp import Client
    from cartographer import probe, server

    async def go() -> None:
        async with Client(server.mcp) as client:
            text = probe.text_of(await client.read_resource('cartographer://outline'))
            print(len(text.splitlines()), 'lines', len(text), 'characters')
            print(text.splitlines()[-1])

    asyncio.run(go())
    "

**What each part does:**

This reads `cartographer://outline` against click through the in-memory client, prints its
size in lines and characters, then prints its last line.

**Check it:** if the last line mentions the file
cap, the bound is doing its job; if click has fewer than 200 Python files, the last line is
simply the last file's outline. The recorded run printed `1595 lines 75595 characters`: 75 files,
about 6% of click's 1,239,879 characters of source. That is small beside the code and still a lot
to attach, and it is paid for again on every request that carries it. Note both numbers in `docs/mcp-primitives.md`.

## Step 15 — Write down the design in `docs/mcp-primitives.md`

**Where:** `docs/mcp-primitives.md` — new file.
**Why this file exists:** the code says *what* is in each primitive; this file says *why*, and
records what your installed SDK actually did, so a reader of the repo (or you in a month) does
not have to reverse-engineer the decision.

Create the file with this content, then fill in the last section with what you observed in
steps 13 and 14 and rewrite the "why" column in your own words.

**Add this code:**

    # Primitives, and who controls them

    | primitive | controlled by | initiated when |
    |---|---|---|
    | Prompts | the user | a person picks it out of a menu |
    | Resources | the application | the client decides this context is worth attaching |
    | Tools | the model | the model decides mid-turn that it needs something |

    A server that offers only tools leaves everything to the model: it has to think of asking.

    ## What cartographer exposes, and why each one is where it is

    | capability | primitive | why |
    |---|---|---|
    | `list_repo_files` | tool | the model narrows a glob mid-turn |
    | `outline_python_file` | tool | chosen per file, after a listing |
    | `read_python_symbol` | tool | chosen per symbol, after an outline |
    | `read_repo_file` | tool | the escape hatch for anything an AST cannot read |
    | `cartographer://index` | resource | the client should attach this before the model speaks |
    | `cartographer://outline` | resource | the whole repository's shape; an application decision, not a guess |
    | `repo://{path}` | template | one file, verbatim; one address pattern rather than a list entry per file |
    | `explain_symbol` | prompt | a person asks for this on purpose |

    The file resource returns the bytes. The file tool returns a view of them, shaped for a model
    that has to cite line numbers. `repo://{path}` and `read_repo_file` read the same file
    and that is the difference between them.

    ## Constraints that shaped this

    - List results MUST NOT vary per connection. A resource per file would still be allowed, because
      this process serves one repository, but the list would grow with it. Single files are a
      template; the listed resources are two fixed views.
    - Every refusal goes through `attempt`. A tool refusal is a result with `isError: true` and a
      message to act on. A resource that does not exist is the protocol error `-32602`.
    - There is no session, so a resource read carries a URI and nothing else. The
      repository root is process state, set before startup.
    - `cartographer://index` and `cartographer://outline` are both bounded, at
      `MAX_INDEXED` and `MAX_OUTLINED`, because the reader pays for all of it.
      `repo://{path}` has no size cap yet.

    ## Observed with the installed SDK

    Record what you actually saw, with the SDK version:

    - `list_resource_templates` returned: <type>, items under: <field>
    - `repo://README.md` resolved: <yes/no>
    - `repo://src/click/core.py` resolved: <yes/no>
    - `repo://src%2Fclick%2Fcore.py` resolved: <yes/no>
    - `cartographer://outline` for click at <sha>: <n> lines, <n> characters

**What each part does:**

- The first table is the control hierarchy: who initiates each primitive.
- The second table is one row per capability the server exposes, with the primitive it went
  into and the reason. It is the document's real content: if you cannot fill a "why" cell
  without the word "convenient", the capability is probably in the wrong primitive.
- The bytes-versus-view paragraph records why `repo://{path}` and `read_repo_file` both exist.
- "Constraints that shaped this" lists the three protocol facts that forced the design: no
  per-connection list results, no session, and bounded reads.
- "Observed with the installed SDK" is a fill-in checklist. Replace each `<...>` with what you
  saw, and put the SDK version next to it, because these behaviours can
  change between releases.

**Check it:**

    grep -c "<" docs/mcp-primitives.md

Before you commit this should print `0` — every placeholder filled.

## Step 16 — Lint, types, tests

**Where:** the repository root — commands only.
**Why this step exists:** the same three gates CI runs on every push.

**Run this:**

    uv run ruff check . && uv run ruff format .
    uv run mypy src
    uv run pytest -q

**What each part does:**

- `uv run ruff check .` lints the whole project; `&& uv run ruff format .` then reformats it,
  but only if the lint passed.
- `uv run mypy src` type-checks the package in strict mode.
- `uv run pytest -q` runs every test quietly (`-q` prints one character per test).

**Check it:** all three exit cleanly. If `ruff format` changed files, look at the diff before
committing — it should only be whitespace.

## Step 17 — Commit, merge and tag the day

**Where:** the repository root — commands only.
**Why this step exists:** one branch and one commit per day, merged into `main` and tagged.

**Run this:**

    git add -A
    git commit -m "Day-10 | <your name> | Add. Repository resources and prompts alongside the tools"

Then bring the branch into `main` and tag it:

    git checkout main
    git merge day-10-three-primitives

    git tag day-10

**What each part does:**

- `git add -A` stages every change, including the new `docs/mcp-primitives.md`.
- `git commit -m "..."` records it as one commit, in the series' commit format from Day 00, Step 12; `Add` because the server gains new capabilities.
- `git checkout main` and `git merge day-10-three-primitives` move `main` forward to today's
  commit, so tomorrow branches from it.
- `git tag day-10` names today's finished commit, so `git checkout day-10` returns to it.

**Check it:**

    git log --oneline -1

It should show today's commit (or the merge) at the top of `main`, and `git tag -l "day-*"`
ends with `day-10`.

## Before you call it done

- `uv run python -m cartographer.probe` lists four tools, two resources, one template, one prompt
- You read `cartographer://outline` for `"$CARTOGRAPHER_TARGET"` and wrote down its size
- You tried `repo://README.md`, `repo://src/click/core.py` and `repo://src%2Fclick%2Fcore.py` and
  wrote down which resolved
- `uv run pytest -q` green, including the resource-list test
- `docs/mcp-primitives.md` has the per-capability table filled in with your reasons, not the
  ones in this document
- `git grep -n "print(" src/cartographer/server.py` still shows exactly one, to stderr
- `uv run mypy src` clean
- You can say why `cartographer://outline` is a resource and not a tool without using the
  word "convenient"
