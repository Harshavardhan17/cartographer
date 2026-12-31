# Day 08: Your tool descriptions are the prompt. Write them like a contract

Dev notes for this day's post: [read the post](https://harshakatkam.dev/tool-descriptions-are-the-prompt).
Step numbers follow the full build guide; steps only the repository owner needs, such as publishing to GitHub, are left out. New here? Start with [how to use these notes](README.md).

---

**Today's build:** the tools were the problem

Today the agent stops reading files and starts reading definitions. A new `symbols.py` that
turns a Python file into a list of spans, two new tools — `outline` and `read_symbol` — a
rewritten set of tool descriptions, and a switch that lets you run the same task against the
old toolset and the new one so the difference is a number rather than a feeling.

No new dependencies. No new model calls in the loop. The behaviour change comes almost
entirely from what the tool descriptions say.

Time: about two hours, plus one or two mapping runs to get the measurement. A run can take up to
18 requests, so check your free daily allowance first.

## Where you are starting from

`~/workspace/personal/cartographer` on `main`, tagged `day-07`:

- `src/cartographer/tools.py` — `SANDBOX`, `set_sandbox`, `resolve`, `list_files`,
  `read_file`, `TOOL_SCHEMAS` (two schemas, written out by hand), `HANDLERS`, `dispatch`,
  `ToolError`.
- `src/cartographer/agent.py` — `Message`, `post`, `ask`, `prompt_tokens`, `turn`,
  `describe_file`, `explore(task, max_turns=12)`, `SYSTEM`, `EXPLORER`, `OUT_OF_TURNS`.
- `src/cartographer/mapper.py` — `TASK`, `evidence`, `synthesise`, `render`, `map_repo`,
  `main`.
- `src/cartographer/records.py`, `config.py`, `budget.py`, `repeat.py`.
- `tests/` — eight files, all offline.
- `docs/measurements.md`, `docs/sampling.md`, `docs/reviews/`.

Today's work is week one's first weakness: the agent reads whole slices of files when it
needs one function, so most of the tokens it spends are lines it never cites. The recorded click
run shows it: between turns 3 and 10 it read all 3,799 lines of `core.py` in thirteen slices,
and each slice was sent again with every later request, because tool results never leave the
transcript.

Two words used all day. A **tool** is a function your code runs on the model's behalf: the
model asks for it by name with arguments, your code runs it and sends back the result. A
**tool description** is the text that travels with the tool's name and parameter schema in
every request — the only part of the tool the model ever sees.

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
| `src/cartographer/symbols.py` | New | Turns Python source into a list of named spans (name, kind, first line, last line). Pure: no filesystem, no network. |
| `src/cartographer/tools.py` | Edited (rebuilt in full) | Adds the `outline` and `read_symbol` tools, rewrites every tool description, and adds two named toolsets you can switch between. |
| `src/cartographer/mapper.py` | Edited (one line) | Prints which tools a run had, so a measurement can be attributed. |
| `tests/test_symbols.py` | New | Offline tests for the span index and the two new tools, including the size claims. |
| `tests/test_tools.py` | Edited (five tests appended) | Pins the toolsets and the rule that only advertised tools can run. |
| `docs/tool-design.md` | New | The four description rules and the measured before-and-after, written down in the repo. |
| `docs/measurements.md` | Edited | Both runs added to the end-to-end runs table, so all the series' numbers live in one place. |

## Commands and tools today

| Command | What it does |
|---|---|
| `echo "$CARTOGRAPHER_TARGET"` | Prints the path of the pinned click checkout, so you know the target is set in this shell. |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Prints the commit the target is on; it must be click `8.5.0`'s commit. |
| `git checkout main` | Switches to the main branch, where yesterday's work was merged. |
| `git checkout -b day-08-tool-descriptions` | Creates today's branch and switches to it. |
| `git branch --show-current` | Prints the branch you are on. |
| `uv run python -c "..."` | Runs a one-line Python check inside the project's environment, to try one function by hand. |
| `uv run pytest tests/test_symbols.py -q` | Runs only the new test file, quietly. |
| `uv run pytest -q` | Runs the whole test suite, quietly. |
| `CARTOGRAPHER_TOOLSET=coarse uv run python -m cartographer.mapper "$CARTOGRAPHER_TARGET"` | Maps the target with yesterday's two tools; the variable applies to this one command only. |
| `CARTOGRAPHER_TOOLSET=symbol uv run python -m cartographer.mapper "$CARTOGRAPHER_TARGET"` | Maps the target again with today's four tools. |
| `cp maps/click.md maps/click-coarse.md` | Copies a map to a new name so the next run cannot overwrite it. |
| `diff maps/click-coarse.md maps/click-symbol.md` | Prints the lines that differ between the two maps. |
| `grep -c "^\| " docs/tool-design.md` | Counts the table rows in the new doc, to confirm the measurement rows are there. |
| `uv run ruff check . && uv run ruff format .` | Lints the project, then reformats it if the lint passed. |
| `uv run mypy src` | Type-checks the package in strict mode. |
| `git add -A` | Stages every change, new files included. |
| `git commit -m "..."` | Records the staged changes as one commit. |
| `git merge day-08-tool-descriptions` | Brings today's branch into `main`. |
| `git tag day-08` | Names today's finished commit so you can return to it. |
| `git log --oneline -n 1` | Shows the newest commit in one line. |
| `git tag -l "day-*"` | Lists the day tags, to confirm today's is there. |

New tools today: [diff](TOOLS.md#diff)

## Step 1 — Create today's branch

**Where:** the repository root, `~/workspace/personal/cartographer`.
**Why this step exists:** one branch per day keeps each day's change reviewable as one diff.

**Run this:**

    cd ~/workspace/personal/cartographer
    git checkout main
    git checkout -b day-08-tool-descriptions

**What each part does:**

- `cd ~/workspace/personal/cartographer` moves your shell into the project, because every
  later command assumes it runs from the repository root.
- `git checkout main` switches to the main branch, where yesterday's work was merged.
- `git checkout -b day-08-tool-descriptions` creates a new branch with that name and switches
  to it in one go. `-b` is the "create" flag.

**Check it:**

    git branch --show-current

It should print `day-08-tool-descriptions`. If `git checkout main` refused because of local
changes, commit or stash yesterday's leftovers first rather than branching on top of them.

## Step 2 — Start `symbols.py` with the `Span` record and the decorator-aware span

**Where:** `src/cartographer/symbols.py` — new file
**Why this file exists:** the model needs a unit smaller than a file. This module answers one
question — "what does this source text define, and on which lines?" — and nothing else. It is
pure in the same sense `budget.py` is pure: it knows about Python syntax and arithmetic, and
nothing about the filesystem or the sandbox. The filesystem stays in `tools.py`.

Create the file and put this in it.

**Add this code:**

    import ast
    from dataclasses import dataclass

    Definition = ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef

    @dataclass(frozen=True)
    class Span:
        name: str
        kind: str
        start: int
        end: int

        @property
        def length(self) -> int:
            return self.end - self.start + 1

    def definition(node: ast.AST) -> Definition | None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return node
        return None

    def span_of(node: Definition, name: str) -> Span:
        start = min([node.lineno] + [marker.lineno for marker in node.decorator_list])
        kind = "class" if isinstance(node, ast.ClassDef) else "function"
        return Span(name=name, kind=kind, start=start, end=node.end_lineno or node.lineno)

**What each part does:**

- `import ast` brings in Python's own parser. `ast` stands for *abstract syntax tree*: the
  parser turns source text into a tree of objects — one node for each `def`, `class`,
  assignment and so on — and every node knows the line it starts on (`lineno`) and the line
  it ends on (`end_lineno`). That line information is the whole reason to use it; you never
  have to count lines or guess where a function ends.
- `from dataclasses import dataclass` gives you the decorator that writes `__init__`,
  `__eq__` and `__repr__` for a class from its annotated fields.
- `Definition = ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef` is a *type alias*: one
  short name for "a node that defines a function, an async function or a class". Those are
  the three node types that have a `name` and a body worth reading by name.
- `@dataclass(frozen=True)` over `class Span` makes a small immutable record. `frozen=True`
  means a span cannot be edited after it is built, so nothing downstream can quietly shift its
  line numbers.
- The four fields: `name` is what the model will ask for (`"helper"`, `"Reader.name"`),
  `kind` is `"function"`, `"class"` or `"constant"`, and `start` / `end` are 1-based line
  numbers, both inclusive.
- `length` is a `@property`, so you read it as `span.length` with no parentheses. It is
  `end - start + 1` because both ends are inclusive: a span from line 12 to line 13 is two
  lines, not one.
- `definition(node)` returns the node if it is one of the three definition types and `None`
  otherwise. It exists so that three-way `isinstance` check is written once, and because
  `mypy --strict` understands it: after `found = definition(node)` and a `None` check, mypy
  knows `found` has a `.name`, a `.body` and a `.decorator_list`.
- `span_of(node, name)` turns one definition node into a `Span`. The `name` is passed in
  rather than read from `node.name` so the caller can hand in a qualified name such as
  `"Reader.name"` for a method.
- `start = min([node.lineno] + [marker.lineno for marker in node.decorator_list])` is the
  line that matters most in the file. On a decorated function, `node.lineno` points at the
  `def` line, not at the `@property` above it. A naive span would hand the model a method
  with its decorator cut off, and a model that cannot see `@property` describes an attribute
  as a method call. Taking the smallest line number across the `def` and every decorator
  makes the span start at the first `@`.
- `kind = "class" if ... else "function"` labels the span. Async functions are reported as
  `"function"` too; for a newcomer reading a map, that distinction is not worth a fourth kind.
- `end=node.end_lineno or node.lineno`: `end_lineno` is typed `int | None` on every `ast`
  node, so mypy refuses to use it bare. The `or node.lineno` fallback satisfies mypy and is
  also correct — a node with no end line is a one-line node.

**Check it:**

    uv run python -c "import ast; from cartographer.symbols import span_of; tree = ast.parse('@property\ndef f():\n    return 1\n'); print(span_of(tree.body[0], 'f'))"

Expected: `Span(name='f', kind='function', start=1, end=3)`. `start=1` is the decorator line;
if you see `start=2`, the `min` over `decorator_list` is missing.

## Step 3 — Add the index: every definition and constant in a file

**Where:** `src/cartographer/symbols.py` — edit to an existing file
**Why this change exists:** this is the function that turns a whole module into the list the
`outline` tool will print.

Add this directly below `span_of`.

**Add this code:**

    def bound_names(node: ast.stmt) -> list[str]:
        if isinstance(node, ast.AnnAssign):
            return [node.target.id] if isinstance(node.target, ast.Name) else []
        if isinstance(node, ast.Assign):
            return [target.id for target in node.targets if isinstance(target, ast.Name)]
        return []

    def index(source: str) -> list[Span]:
        spans: list[Span] = []
        for node in ast.parse(source).body:
            found = definition(node)
            if found is not None:
                spans.append(span_of(found, found.name))
                if isinstance(found, ast.ClassDef):
                    for child in found.body:
                        member = definition(child)
                        if member is not None:
                            spans.append(span_of(member, f"{found.name}.{member.name}"))
                continue
            end = node.end_lineno or node.lineno
            spans += [
                Span(name=name, kind="constant", start=node.lineno, end=end)
                for name in bound_names(node)
            ]
        return sorted(spans, key=lambda span: (span.start, span.name))

**What each part does:**

- `bound_names(node)` answers "which plain names does this statement assign at module level?"
  It takes an `ast.stmt` (any statement node) and returns a list of strings.
- `if isinstance(node, ast.AnnAssign)` handles an *annotated* assignment such as
  `LIMIT: int = 3`. Its single target is `node.target`; if that target is a plain `ast.Name`
  you return its `id` (the variable name). Anything fancier, like `self.x: int = 3`, returns
  an empty list.
- `if isinstance(node, ast.Assign)` handles a plain assignment such as `TABLE = {...}`. An
  `Assign` can have several targets (`a = b = 3`), so you keep every target that is a plain
  `ast.Name`. A tuple unpacking like `a, b = 1, 2` has an `ast.Tuple` target and is skipped.
- `return []` covers every other kind of statement (imports, `if` blocks, expressions).
- `index(source)` is the main function. `spans: list[Span] = []` starts the result.
- `for node in ast.parse(source).body` parses the text and walks only the *top level* of the
  module — `body` is the list of statements written at column zero.
- `found = definition(node)` and `if found is not None` pick out functions and classes.
  `spans.append(span_of(found, found.name))` records the definition under its own name.
- `if isinstance(found, ast.ClassDef)` then goes one level deeper for classes: for each
  `child` in the class body that is itself a definition, it records a span named
  `"ClassName.member"` — the exact spelling the `read_symbol` description will tell the model
  to use. That is the only nesting the index does. A closure inside a function is not
  something a newcomer navigates by name, and every level you add makes the outline longer,
  which is the cost you are trying to cut.
- `continue` skips the constant handling below, since a definition is not an assignment.
- The last three statements of the loop handle module-level assignments. `end` is computed
  with the same `or node.lineno` fallback, and the list comprehension adds one
  `kind="constant"` span per name from `bound_names`. The span covers the whole statement, so
  a multi-line dict literal gets its full range and `read_symbol` on it returns the whole
  table. Constants are in on purpose: a repository's constants — a schema table, a registry,
  a price meter — are exactly what a newcomer needs and exactly what a "list the functions"
  index throws away.
- `return sorted(spans, key=lambda span: (span.start, span.name))` orders the result by
  first line, so the outline reads top to bottom like the file; the name is a tie-breaker so
  two names bound on the same line always come out in the same order.
- Notice what is *not* here: `ast.parse` raises `SyntaxError` on a file that does not parse,
  and this module lets it. Turning that into a message the model can read is the caller's
  job, because only the caller knows the path.

**Check it:**

    uv run python -c "from cartographer.symbols import index; print(index('X = 1\nclass A:\n    def f(self):\n        pass\n'))"

Expect three spans in this order: `X` (constant, 1-1), `A` (class, 2-4), `A.f` (function,
3-4). If `A.f` is missing, the inner `for child in found.body` loop is not running.

## Step 4 — Add the three helpers the tools print with

**Where:** `src/cartographer/symbols.py` — edit to an existing file
**Why this change exists:** the tools need to turn spans into text, look a name up, and number
source lines. Keeping those here means `tools.py` never reimplements any of them.

Add this directly below `index`. It is the end of the file.

**Add this code:**

    def render(spans: list[Span]) -> str:
        return "\n".join(
            f"lines {span.start:>5}-{span.end:<5} {span.kind:8} {span.name}" for span in spans
        )

    def matches(spans: list[Span], name: str) -> list[Span]:
        exact = [span for span in spans if span.name == name]
        return exact or [span for span in spans if span.name.endswith(f".{name}")]

    def numbered(source: str, start: int, end: int) -> str:
        window = source.splitlines()[start - 1 : end]
        return "\n".join(f"{start + offset:5}  {line}" for offset, line in enumerate(window))

**What each part does:**

- `render(spans)` turns the list into the outline text, one line per span. Inside the
  f-string, `{span.start:>5}` right-aligns the first line number in five characters,
  `{span.end:<5}` left-aligns the last one, and `{span.kind:8}` pads the kind to eight
  characters, so the names line up in a column the model (and you) can scan. A line looks
  like `lines    49-52    function Meter.record`. No source text is printed — that is the
  point of an outline.
- `matches(spans, name)` finds the span the model asked for. `exact` is every span whose
  name is exactly `name`. If there are none, `exact or [...]` falls through to a *suffix
  match*: any span whose name ends with `"." + name`. So `read_symbol(path, "record")` finds
  `Meter.record`. If a model does ask for the bare method name, one line of suffix matching
  here saves a wasted round trip. The leading dot in
  `f".{name}"` stops `"name"` from matching a method called `rename`.
- `matches` returns a list, not a single span, so the caller can tell "none" from "exactly
  one" from "ambiguous" — three different messages to the model.
- `numbered(source, start, end)` returns lines `start` to `end` with line numbers in front.
  `source.splitlines()[start - 1 : end]` converts from 1-based inclusive line numbers to a
  0-based Python slice (line 1 is index 0; the slice end is exclusive, so `end` lands on the
  right line). `enumerate(window)` counts from 0, so `start + offset` is the real line
  number, printed right-aligned in five characters followed by two spaces.
- `numbered` is lifted verbatim out of yesterday's `read_file`, format and all, so both
  tools number lines identically. Two different numbering schemes in one transcript is a good
  way to make the model cite lines that do not exist.

**Check it:**

    uv run python -c "from cartographer.symbols import index, render, matches; spans = index('class A:\n    def f(self):\n        pass\n'); print(render(spans)); print(matches(spans, 'f'))"

The outline prints two lines, and `matches(spans, 'f')` returns the one `A.f` span — the
suffix match working.

## Step 5 — Rebuild `tools.py`: the top of the file, with `read_file` borrowing `numbered`

**Where:** `src/cartographer/tools.py` — edit to an existing file (rebuilt in full over this
step and the next five)
**Why this change exists:** it is the boundary between what the model asks for and what your
code is willing to do. Yesterday it held two tools; today it holds four, plus two named
toolsets.

Open `tools.py`, select everything, and replace it with the block below. That removes
yesterday's `TOOL_SCHEMAS`, `HANDLERS` and `dispatch` for a moment — Steps 7 to 10 add them
back in their new form, so the agent will not import cleanly until Step 10 is done.

**Add this code:**

    import json
    import os
    import pathlib
    from collections.abc import Callable
    from typing import Any

    from cartographer import symbols
    from cartographer.budget import SKIP_DIRECTORIES
    from cartographer.records import json_object

    MAX_LINES = 400
    MAX_MATCHES = 200
    PYTHON_SUFFIXES = {".py", ".pyi"}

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
        source = resolve(path).read_text(errors="replace")
        total = len(source.splitlines())
        if start > total:
            raise ToolError(f"{path} has {total} lines, so start={start} is past the end")
        last = min(total if end is None else end, start + MAX_LINES - 1, total)
        header = f"{path} lines {start}-{last} of {total}"
        return f"{header}\n{symbols.numbered(source, start, last)}"

**What each part does:**

- The imports are yesterday's (`json`, `os`, `pathlib`, `Callable`, `Any`, `SKIP_DIRECTORIES`)
  plus two new ones: `from cartographer import symbols`, the module you just wrote, and
  `from cartographer.records import json_object`, the strict-schema helper from the
  structured-records day, used in Step 7.
- `MAX_LINES = 400` and `MAX_MATCHES = 200` are yesterday's caps, unchanged: no tool returns
  more than 400 lines or 200 paths.
- `PYTHON_SUFFIXES = {".py", ".pyi"}` is new: the two suffixes `outline` and `read_symbol`
  will accept. `.pyi` is a type-stub file, which is still Python syntax.
- `SANDBOX` is unchanged: the directory the tools may read, taken from `CARTOGRAPHER_ROOT` or
  the current directory, and `.resolve()`d to an absolute path with symlinks followed.
- `ToolError` is unchanged: the exception a tool raises when it wants the model to see a
  message instead of a crash.
- `set_sandbox` is unchanged: `global SANDBOX` lets the function rebind the module-level
  name, which `mapper.py` uses to point the tools at the repository being mapped.
- `resolve` is unchanged and is still the security boundary. It joins the requested path
  onto the sandbox, resolves it, and refuses anything that lands outside the sandbox (the
  `SANDBOX not in candidate.parents` check) or that is not an existing file.
- `list_files` is unchanged: a recursive glob under the sandbox, skipping vendored
  directories, capped at 200 paths with a note telling the model to narrow the pattern.
- `read_file` keeps yesterday's behaviour with a different inside. Its two refusals are
  unchanged and word for word the same: `start < 1` is refused because line numbers are
  1-based, and `end < start` is refused because a backwards range asks for nothing, and a
  model is better told so than handed an empty slice.
- `source` is now the whole text (not a list of lines), because `symbols.numbered` takes
  text. `total` is the line count.
- `last = min(total if end is None else end, start + MAX_LINES - 1, total)` folds three
  limits into one expression: the end the model asked for (or the end of the file if it gave
  none), the 400-line cap counted from `start`, and the real end of the file. Yesterday the
  cap was a slice applied after the fact; this is the same three numbers in one place.
- `header` and the final `return` produce the same text as yesterday for every valid request:
  a first line such as `src/app.py lines 2-3 of 4`, then the numbered lines from
  `symbols.numbered`.

**Check it:**

    uv run python -c "from cartographer import tools; print(tools.read_file('pyproject.toml', 1, 3))"

You should see `pyproject.toml lines 1-3 of N` followed by three numbered lines. Do not run
the test suite yet: `agent.py` still imports `TOOL_SCHEMAS`, which comes back in Step 10.

## Step 6 — Add the two new tools: `outline` and `read_symbol`

**Where:** `src/cartographer/tools.py` — edit to an existing file
**Why this change exists:** these are the tools that let the model see what a file defines,
then read exactly one definition.

Add this directly below `read_file`.

**Add this code:**

    def parsed(path: str) -> tuple[str, list[symbols.Span]]:
        resolved = resolve(path)
        if resolved.suffix not in PYTHON_SUFFIXES:
            raise ToolError(f"{path} is not Python source; read it with read_file instead")
        source = resolved.read_text(errors="replace")
        try:
            return source, symbols.index(source)
        except SyntaxError as error:
            raise ToolError(f"{path} does not parse as Python: {error}") from error

    def outline(path: str) -> str:
        source, spans = parsed(path)
        total = len(source.splitlines())
        if not spans:
            raise ToolError(f"{path} defines no symbols; read it with read_file instead")
        header = f"{path}: {len(spans)} symbols across {total} lines"
        return f"{header}\n{symbols.render(spans)}"

    def read_symbol(path: str, name: str) -> str:
        source, spans = parsed(path)
        found = symbols.matches(spans, name)
        if not found:
            available = ", ".join(span.name for span in spans[:40]) or "nothing"
            raise ToolError(f"{path} has no symbol named {name!r}. It defines: {available}")
        if len(found) > 1:
            candidates = ", ".join(span.name for span in found)
            raise ToolError(f"{name!r} is ambiguous in {path}; ask for one of: {candidates}")
        span = found[0]
        if span.length > MAX_LINES:
            raise ToolError(
                f"{path}:{span.name} is {span.length} lines, over the {MAX_LINES} line cap; "
                f"read it with read_file from line {span.start}"
            )
        header = f"{path} {span.kind} {span.name} lines {span.start}-{span.end}"
        return f"{header}\n{symbols.numbered(source, span.start, span.end)}"

**What each part does:**

- `parsed(path)` is the shared front half of both tools. It returns the source text and its
  spans as a pair (the `tuple[str, list[symbols.Span]]` annotation).
- `resolved = resolve(path)` goes through the sandbox check first, so neither new tool can
  read outside the repository.
- `if resolved.suffix not in PYTHON_SUFFIXES` refuses non-Python files with an instruction —
  "read it with read_file instead" — rather than a bare "no".
- `source = resolved.read_text(errors="replace")` reads the file; `errors="replace"` turns
  undecodable bytes into a placeholder character instead of raising.
- The `try` / `except SyntaxError` turns a parse failure into a `ToolError` that names the
  path. This is where the caller does the job `symbols.index` left to it. `from error` keeps
  the original exception attached for debugging.
- `outline(path)` gets the source and spans, counts the lines, and refuses a file with no
  symbols (an empty `__init__.py`, say) with another instruction. Otherwise it returns a
  header — `app.py: 7 symbols across 26 lines` — and the rendered outline. The header gives
  the model the size of what it is *not* reading.
- `read_symbol(path, name)` looks the name up with `symbols.matches` and handles the three
  outcomes in order:
  - **None found:** the error lists up to the first 40 names the file defines
    (`spans[:40]`), or `"nothing"`. The model's next call can pick one.
  - **More than one:** the error lists the candidates, so the model can ask again with the
    full `ClassName.method` spelling. This has a known gap: a function with `@overload` stubs is
    indexed once per definition under the same name, so the candidates are identical and the
    message gives the model nothing to choose between. Step 18 shows what that cost. It is left
    as it is here so that the code matches the measurement.
  - **Exactly one, but over 400 lines:** the error gives the line it starts on and points at
    `read_file`, which can read a long definition 400 lines at a time.
- The last two lines build a header such as `app.py function helper lines 12-13`, then the
  numbered source of that one definition. The header puts the real first line in front of the
  model, so a citation is copied rather than estimated.
- Every error above is written as an instruction, not a complaint. That is the same design as
  the `InvalidReport` messages from the structured-records day, applied to tools: the reader
  of these strings is a model deciding what to do next, and a message that only says "no"
  costs you a whole round trip.

**Check it:**

    uv run python -c "from cartographer import tools; print(tools.outline('src/cartographer/symbols.py'))"

You should see the symbols you wrote in Steps 2-4, one per line, and no source code.

## Step 7 — Add `function_tool`, the one place a schema is built

**Where:** `src/cartographer/tools.py` — edit to an existing file
**Why this change exists:** yesterday the two tool schemas were written out by hand. Today
there are six schema entries across two toolsets; one helper keeps them identical in shape.

Add this directly below `read_symbol`.

**Add this code:**

    def function_tool(name: str, description: str, parameters: dict[str, Any]) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": name,
                "description": description,
                "parameters": json_object(parameters),
            },
        }

**What each part does:**

- A *tool schema* is the JSON the model is sent so it knows a tool exists. This function
  builds the OpenAI-wire-format version that OpenRouter expects: an outer object with
  `"type": "function"` and a `"function"` object holding the tool's `name`, its `description`
  (the text the model reads) and its `parameters` (a JSON Schema describing the arguments).
- `"parameters": json_object(parameters)` wraps the property definitions with the helper
  from `records.py`, which adds `"type": "object"`, makes every property `required`, and sets
  `"additionalProperties": False`. Reusing it is not tidiness: the report records and the
  tools need the same two invariants, and one function is how they stay one rule instead of
  becoming two conventions.

**Check it:**

    uv run python -c "from cartographer.tools import function_tool; import json; print(json.dumps(function_tool('t', 'd', {'x': {'type': 'string'}}), indent=2))"

The printed JSON should contain `"required": ["x"]` and `"additionalProperties": false`.

## Step 8 — Add the baseline toolset, `COARSE_TOOLS`

**Where:** `src/cartographer/tools.py` — edit to an existing file
**Why this change exists:** to measure an improvement you need the old behaviour still
runnable. This is yesterday's pair of tools, word for word.

Add this directly below `function_tool`.

**Add this code:**

    COARSE_TOOLS: list[dict[str, Any]] = [
        function_tool(
            "list_files",
            "List files in the repository whose path matches a glob pattern, relative to the "
            "repository root. Call this before reading anything, to see the shape of the "
            "repository. Returns at most 200 paths.",
            {
                "pattern": {
                    "type": "string",
                    "description": "A glob such as '*.py', 'src/**/*.py' or 'README*'.",
                }
            },
        ),
        function_tool(
            "read_file",
            "Read one slice of one file, returned as numbered lines. Ask for the narrowest "
            "slice that answers your question: reading a whole large file spends context you "
            "will need later. Returns at most 400 lines.",
            {
                "path": {
                    "type": "string",
                    "description": "Path relative to the repository root.",
                },
                "start": {
                    "type": "integer",
                    "description": "First line to return, counting from 1.",
                },
                "end": {"type": "integer", "description": "Last line to return, inclusive."},
            },
        ),
    ]

**What each part does:**

- `COARSE_TOOLS` is a list of two schemas, typed `list[dict[str, Any]]` so mypy knows what
  each entry is.
- The `list_files` entry: its description says what it returns (paths matching a glob,
  relative to the root), when to call it (before reading anything), and its limit (200
  paths). Its one parameter, `pattern`, is a string with examples of valid globs in its own
  description.
- The `read_file` entry: one slice of one file as numbered lines, a nudge to keep slices
  narrow, and the 400-line limit. Its parameters are `path`, `start` and `end`, each with a
  one-line description; `json_object` makes all three required.
- The text is copied verbatim from yesterday's hand-written schemas, only re-expressed
  through `function_tool`. That is what keeps the comparison honest: if you "tidy" these
  descriptions, the baseline is no longer yesterday's agent.

**Check it:**

    uv run python -c "from cartographer.tools import COARSE_TOOLS; print([t['function']['name'] for t in COARSE_TOOLS])"

Expected: `['list_files', 'read_file']`.

## Step 9 — Add today's toolset, `SYMBOL_TOOLS`, where the descriptions do the work

**Where:** `src/cartographer/tools.py` — edit to an existing file
**Why this change exists:** this is the day's actual change. Four tool descriptions that tell
the model how to read a repository cheaply.

Add this directly below `COARSE_TOOLS`.

**Add this code:**

    SYMBOL_TOOLS: list[dict[str, Any]] = [
        function_tool(
            "list_files",
            "List repository files whose path matches a glob pattern, relative to the "
            "repository root. Start here to learn the shape of the repository. For any Python "
            "file this returns, call outline next rather than reading it. Returns at most 200 "
            "paths.",
            {
                "pattern": {
                    "type": "string",
                    "description": "A glob such as '*.py', 'src/**/*.py' or 'README*'.",
                }
            },
        ),
        function_tool(
            "outline",
            "List every symbol a Python file defines - classes, functions, methods and module "
            "constants - one per line with its line range, and nothing else. Costs a few dozen "
            "lines instead of the whole file and tells you which symbol is worth reading. Call "
            "this before read_symbol. Only works on Python; use read_file for anything else.",
            {
                "path": {
                    "type": "string",
                    "description": "Path to a .py or .pyi file, relative to the repository root.",
                }
            },
        ),
        function_tool(
            "read_symbol",
            "Read the source of one named symbol from a Python file, as numbered lines with "
            "its decorators. Spell the name exactly as outline printed it: a method is "
            "'ClassName.method'. This is the cheapest way to read code, because it returns one "
            "definition instead of one file. Refuses a symbol over 400 lines and tells you "
            "which line it starts on.",
            {
                "path": {
                    "type": "string",
                    "description": "Path to a .py or .pyi file, relative to the repository root.",
                },
                "name": {
                    "type": "string",
                    "description": "A symbol name from outline, such as 'main' or 'Meter.record'.",
                },
            },
        ),
        function_tool(
            "read_file",
            "Read a slice of any file as numbered lines. Use this only for files outline "
            "cannot handle - a README, a pyproject.toml, a data file - or when read_symbol has "
            "told you a definition is too long to return whole. For Python code, outline "
            "followed by read_symbol costs a fraction of this. Returns at most 400 lines.",
            {
                "path": {
                    "type": "string",
                    "description": "Path relative to the repository root.",
                },
                "start": {
                    "type": "integer",
                    "description": "First line to return, counting from 1.",
                },
                "end": {"type": "integer", "description": "Last line to return, inclusive."},
            },
        ),
    ]

**What each part does:**

- `list_files` keeps its job but its description now ends by naming the next tool: "For any
  Python file this returns, call outline next rather than reading it."
- `outline` says what it returns (every class, function, method and module constant, one per
  line with its line range, "and nothing else"), what it costs ("a few dozen lines instead of
  the whole file"), what to call next (`read_symbol`) and where it does not work (non-Python,
  use `read_file`). Its `path` parameter description says which suffixes it accepts.
- `read_symbol` says what it returns (one named symbol, numbered, with its decorators), the
  exact spelling of the name (`'ClassName.method'`), why to prefer it ("the cheapest way to
  read code"), and its limit (refuses over 400 lines and says where to start). The `name`
  parameter description gives two real examples, `'main'` and `'Meter.record'`.
- `read_file` is still there — a README and a `pyproject.toml` are things a newcomer must
  read and an AST cannot help with — but its description now opens by narrowing itself:
  "Use this only for files outline cannot handle", and it points back at `outline` followed
  by `read_symbol` as the cheaper path for Python.
- The order of the list matters too: `list_files`, `outline`, `read_symbol`, `read_file` is
  the order you want the model to reach for them.

Four rules are doing the work in those descriptions, and none of them is a Python change:

1. **Each description names the next tool to call.** The model is not asked to infer a
   workflow from four independent signatures; it is handed one.
2. **`read_file` is described by when *not* to use it.**
3. **Every description states its limit in the units the caller cares about** — 200 paths,
   400 lines, one definition. A model that knows the ceiling asks a narrower question.
4. **The parameter descriptions carry the format**, not just the type. `'ClassName.method'`
   in the `name` description is attached to the exact field it governs.

**Check it:**

    uv run python -c "from cartographer.tools import SYMBOL_TOOLS; print([t['function']['name'] for t in SYMBOL_TOOLS])"

Expected: `['list_files', 'outline', 'read_symbol', 'read_file']`.

## Step 10 — Add the toolset switch and the dispatcher

**Where:** `src/cartographer/tools.py` — edit to an existing file
**Why this change exists:** the run needs to pick one toolset, and the dispatcher must refuse
any tool the chosen toolset did not advertise.

Add this directly below `SYMBOL_TOOLS`. It is the end of the file.

**Add this code:**

    TOOLSETS: dict[str, list[dict[str, Any]]] = {"coarse": COARSE_TOOLS, "symbol": SYMBOL_TOOLS}

    def toolset(name: str) -> list[dict[str, Any]]:
        if name not in TOOLSETS:
            raise ToolError(f"unknown toolset {name!r}; pick one of {', '.join(sorted(TOOLSETS))}")
        return list(TOOLSETS[name])

    TOOL_SCHEMAS: list[dict[str, Any]] = toolset(os.environ.get("CARTOGRAPHER_TOOLSET", "symbol"))

    HANDLERS: dict[str, Callable[..., str]] = {
        "list_files": list_files,
        "outline": outline,
        "read_symbol": read_symbol,
        "read_file": read_file,
    }

    def advertised() -> list[str]:
        return sorted(str(schema["function"]["name"]) for schema in TOOL_SCHEMAS)

    def dispatch(name: str, arguments: str) -> str:
        handler = HANDLERS.get(name)
        if handler is None or name not in advertised():
            return f"error: there is no tool named {name!r}. Tools: {', '.join(advertised())}"
        try:
            parsed_arguments = json.loads(arguments or "{}")
        except json.JSONDecodeError as error:
            return f"error: the arguments for {name} were not valid JSON: {error}"
        if not isinstance(parsed_arguments, dict):
            return f"error: the arguments for {name} must be a JSON object"
        try:
            return handler(**parsed_arguments)
        except TypeError as error:
            return f"error: wrong arguments for {name}: {error}"
        except ToolError as error:
            return f"error: {error}"
        except Exception as error:
            return f"error: {name} raised {type(error).__name__}: {error}"

**What each part does:**

- `TOOLSETS` maps a short name to each list: `"coarse"` for the baseline, `"symbol"` for
  today's.
- `toolset(name)` returns the list for a name, or raises `ToolError` listing the valid names.
  `', '.join(sorted(TOOLSETS))` iterates the dict's keys, so the message reads
  `pick one of coarse, symbol`.
- `return list(TOOLSETS[name])` hands back a *copy*. Whoever receives it can add to it — a
  later tool is registered by appending to `TOOL_SCHEMAS` — without quietly growing
  `SYMBOL_TOOLS` itself, which the tests below pin at exactly four names.
- `TOOL_SCHEMAS = toolset(os.environ.get("CARTOGRAPHER_TOOLSET", "symbol"))` keeps the name
  `agent.py` already imports, so the agent loop needs no change. It is chosen once, when the
  module is first imported, from the `CARTOGRAPHER_TOOLSET` environment variable, defaulting
  to `"symbol"`. A bad value raises at import. That is deliberate: a typo that silently fell
  back to the default would produce a "measurement" of the same toolset twice.
- `HANDLERS` maps every tool name to the Python function that runs it — all four, whichever
  toolset is selected. It is the *executor*.
- `advertised()` returns the sorted names of the tools in `TOOL_SCHEMAS` — the *contract*,
  what the model was actually told exists. `str(...)` keeps mypy happy, since the schema is
  typed `dict[str, Any]`. It reads `TOOL_SCHEMAS` each time it is called rather than once,
  so a test can swap what `dispatch` allows with `monkeypatch`. That swap does not reach the
  schemas the agent sends the model: `agent.py` imported `TOOL_SCHEMAS` by name on the
  hand-rolled day, so it keeps the list chosen at import. A real run picks its toolset with
  the environment variable before anything is imported, so it is unaffected.
- `dispatch(name, arguments)` is yesterday's dispatcher with one new clause.
  `handler = HANDLERS.get(name)` looks the function up. `if handler is None or name not in
  advertised()` is the new part: a tool must be advertised, not merely implemented. Without
  it, a coarse run can still call `read_symbol` if the model guesses the name, and the
  measurement stops meaning anything. The error lists the tools that are available.
- `json.loads(arguments or "{}")` parses the model's argument string; `or "{}"` treats an
  empty string as "no arguments". Invalid JSON comes back as an error message.
- `if not isinstance(parsed_arguments, dict)` refuses valid JSON that is not an object (a
  list, a number), because `**` needs a mapping. The local is called `parsed_arguments`
  rather than yesterday's `parsed`, because `parsed` is now the name of a function in this
  module.
- `return handler(**parsed_arguments)` calls the tool with the arguments as keyword
  arguments.
- The three `except` clauses turn every failure into a string for the model: `TypeError` for
  a missing or unknown argument, `ToolError` for a tool's own instruction, and a final
  `Exception` for anything else a tool raises. `dispatch` never raises, so one bad guess
  never ends the run.

**Check it:**

    uv run pytest -q

Yesterday's tests should all pass again now that `TOOL_SCHEMAS`, `HANDLERS` and `dispatch`
are back. A failure in `tests/test_tools.py` means `read_file` or `resolve` changed
behaviour; compare them with Step 5.

## Step 11 — Record the toolset in every mapper run

**Where:** `src/cartographer/mapper.py` — edit to an existing file
**Why this change exists:** the run has to record which toolset produced the map, or the
numbers you write in `docs/` cannot be attributed to anything.

Open `mapper.py`, find the function `main`, and find the line that prints the sampling
config: `print(f"config     {SAMPLING}", file=sys.stderr)`. Add this line directly under it.
`mapper.py` already imports `tools`, so nothing else changes.

**Add this code:**

    print(f"toolset    {', '.join(tools.advertised())}", file=sys.stderr)

**What each part does:**

- `tools.advertised()` is the sorted list of tool names the model was given in this run, and
  `', '.join(...)` turns it into one readable string.
- The label `toolset` is followed by four spaces so its value lines up with the
  `config     ` line above it — both labels pad to the same width.
- `file=sys.stderr` sends it to standard error, like the other progress lines, so it never
  ends up inside the map that goes to standard output.

**Check it:** you will see this line in the mapper output in Step 18.

## What deliberately does not change

`EXPLORER` in `agent.py` is untouched. So is `TASK` in `mapper.py`. If you find yourself
adding "call outline first" to the system prompt, stop — the whole claim of today is that
the tool descriptions are the right place for that instruction, and leaving the prompts
alone is what makes the measurement in Step 18 evidence for it rather than a confound.

There is also a practical reason. Both texts are resent with every request, so neither is read
more often. The difference is what they are attached to: a description travels with its tool, so
changing the toolset changes the advice with it, and a parameter description names the exact
field it governs. A system prompt has to be kept in step by hand.

`EXPLORER` shows the problem: it still says that the only things the model knows are what
`list_files` and `read_file` return. Leave it. In the recorded run the model used `outline` on
its second turn anyway.

## Step 12 — Start `tests/test_symbols.py` with its sample files and fixture

**Where:** `tests/test_symbols.py` — new file
**Why this file exists:** it proves the index and the two tools behave as described, offline,
with every line number in an assertion derived from the source rather than counted by hand.

**Add this code:**

    import pathlib
    import textwrap

    import pytest

    from cartographer import symbols, tools

    SAMPLE = textwrap.dedent(
        '''\
        """Module docstring."""

        import os

        LIMIT = 3
        TABLE = {
            "a": 1,
            "b": 2,
        }

        def helper(value: int) -> int:
            return value + LIMIT

        class Reader:
            """Reads things."""

            def __init__(self, path: str) -> None:
                self.path = path

            @property
            def name(self) -> str:
                return self.path

        async def fetch(url: str) -> str:
            return url
        '''
    )

    BULK = "\n\n\n".join(
        "\n".join(
            [f"def function_{number}(value: int) -> int:"]
            + [f"    value += {step}" for step in range(12)]
            + ["    return value"]
        )
        for number in range(25)
    )

    HUGE = (
        "def enormous() -> int:\n"
        + "".join(f"    x = {step}\n" for step in range(500))
        + "    return x\n"
    )

    def line_of(needle: str) -> int:
        return next(
            number for number, line in enumerate(SAMPLE.splitlines(), start=1) if needle in line
        )

    @pytest.fixture
    def repo(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> pathlib.Path:
        (tmp_path / "app.py").write_text(SAMPLE)
        (tmp_path / "bulk.py").write_text(BULK + "\n")
        (tmp_path / "huge.py").write_text(HUGE)
        (tmp_path / "broken.py").write_text("def oops(:\n")
        (tmp_path / "README.md").write_text("# hello\nsecond line\n")
        monkeypatch.setattr(tools, "SANDBOX", tmp_path.resolve())
        monkeypatch.setattr(tools, "TOOL_SCHEMAS", tools.toolset("symbol"))
        return tmp_path

**What each part does:**

- `import pathlib` and `import textwrap` are standard library; `pytest` is the test runner;
  `from cartographer import symbols, tools` imports the two modules under test.
- `SAMPLE` is a small Python module written as a string. `textwrap.dedent` strips the common
  leading indentation so the string can be indented nicely in the test file and still parse
  as top-level code. The `'''\` with a backslash stops the string from starting with a blank
  line, so the docstring is line 1.
- The sample is chosen to hit every case: a module docstring and an `import` (neither should
  appear in the index), a one-line constant `LIMIT`, a four-line constant `TABLE`, a plain
  function, a class with a method and a `@property`-decorated method, and an `async` function.
- `BULK` builds a synthetic file of 25 functions, each 14 lines long (a `def`, twelve
  `value += step` lines, a `return`), joined with `"\n\n\n"` so there are two blank lines
  between them. That is 25 × 14 + 24 × 2 = 398 lines — deliberately under `read_file`'s
  400-line cap. The size tests compare an outline against the *whole* file, and a truncated
  `read_file` would flatter the outline for the wrong reason.
- `HUGE` is one function of 502 lines (a `def`, 500 assignments, a `return`), built to trip
  `read_symbol`'s 400-line cap.
- `line_of(needle)` returns the 1-based line number of the first line of `SAMPLE` containing
  `needle`. `enumerate(..., start=1)` counts from 1 to match file line numbers, and `next(...)`
  takes the first match. Tests use it instead of hard-coding line numbers, so editing
  `SAMPLE` cannot leave a stale number behind.
- The `repo` fixture builds a throwaway repository in pytest's `tmp_path` (a fresh temporary
  directory per test): the sample, the bulk file (with a final newline added), the huge file,
  a file that does not parse (`def oops(:`), and a README. `monkeypatch.setattr(tools,
  "SANDBOX", ...)` points the tools at that directory for the duration of the test only;
  pytest undoes it afterwards.
- `monkeypatch.setattr(tools, "TOOL_SCHEMAS", tools.toolset("symbol"))` pins the symbol
  toolset for each test. The toolset is chosen at import from `CARTOGRAPHER_TOOLSET`, and
  `dispatch` refuses any tool the chosen set does not advertise, so without this line the
  `dispatch` tests below would fail whenever `CARTOGRAPHER_TOOLSET=coarse` happened to be
  exported in your shell.

**Check it:**

    uv run pytest tests/test_symbols.py -q

pytest should report `no tests ran` — the file only has setup so far — and no import error.

## Step 13 — Add the tests for the index itself

**Where:** `tests/test_symbols.py` — edit to an existing file
**Why this change exists:** these four tests pin how `symbols.py` slices a module, with no
filesystem involved.

Add this below the `repo` fixture.

**Add this code:**

    def test_index_finds_constants_functions_classes_and_methods() -> None:
        spans = {span.name: span for span in symbols.index(SAMPLE)}

        assert list(spans) == [
            "LIMIT",
            "TABLE",
            "helper",
            "Reader",
            "Reader.__init__",
            "Reader.name",
            "fetch",
        ]
        assert [span.kind for span in spans.values()] == [
            "constant",
            "constant",
            "function",
            "class",
            "function",
            "function",
            "function",
        ]

    def test_a_multi_line_constant_gets_its_whole_span() -> None:
        table = {span.name: span for span in symbols.index(SAMPLE)}["TABLE"]

        assert table.start == line_of("TABLE = {")
        assert table.end == line_of("}")
        assert table.length == 4

    def test_a_decorator_belongs_to_the_symbol_it_decorates() -> None:
        spans = {span.name: span for span in symbols.index(SAMPLE)}

        assert spans["Reader.name"].start == line_of("@property")
        assert spans["Reader"].end == spans["Reader.name"].end
        assert "@property" in symbols.numbered(
            SAMPLE, spans["Reader.name"].start, spans["Reader.name"].end
        )

    def test_matches_resolves_a_bare_method_name_to_its_class() -> None:
        spans = symbols.index(SAMPLE)

        assert [span.name for span in symbols.matches(spans, "name")] == ["Reader.name"]
        assert [span.name for span in symbols.matches(spans, "Reader.name")] == ["Reader.name"]
        assert symbols.matches(spans, "missing") == []

**What each part does:**

- `test_index_finds_constants_functions_classes_and_methods` builds a dict from name to span
  (dicts keep insertion order, so `list(spans)` is the index order) and asserts the exact
  list of names and kinds. It proves three things at once: the docstring and `import os` are
  not indexed, the method gets its `Reader.` prefix, and the result is sorted by line.
- `test_a_multi_line_constant_gets_its_whole_span` checks that `TABLE` starts on the
  `TABLE = {` line and ends on the closing `}`, four lines in all — so `read_symbol("TABLE")`
  returns the whole dict, not its first line.
- `test_a_decorator_belongs_to_the_symbol_it_decorates` checks that `Reader.name` starts on
  the `@property` line, that the class ends where its last method ends, and that printing the
  span actually includes the `@property` text. This is the test for the `min` in `span_of`.
- `test_matches_resolves_a_bare_method_name_to_its_class` checks the suffix fallback
  (`"name"` finds `Reader.name`), the exact match (`"Reader.name"` finds the same span), and
  that an unknown name returns an empty list rather than raising.

**Check it:**

    uv run pytest tests/test_symbols.py -q

Four passed. If the decorator test fails, look at `span_of` before anything else.

## Step 14 — Add the tests for the tools and their size claims

**Where:** `tests/test_symbols.py` — edit to an existing file
**Why this change exists:** these tests pin what the model receives — the headers, the sizes and
the error messages.

Add this below `test_matches_resolves_a_bare_method_name_to_its_class`.

**Add this code:**

    def test_read_symbol_returns_one_definition_not_the_whole_file(repo: pathlib.Path) -> None:
        result = tools.read_symbol("app.py", "helper")

        assert result.splitlines()[0] == "app.py function helper lines 12-13"
        assert "   12  def helper(value: int) -> int:" in result
        assert "class Reader" not in result
        assert "async def fetch" not in result

    def test_read_symbol_accepts_the_bare_method_name_too(repo: pathlib.Path) -> None:
        assert tools.read_symbol("app.py", "name") == tools.read_symbol("app.py", "Reader.name")

    def test_an_outline_is_a_fraction_of_the_file_it_describes(repo: pathlib.Path) -> None:
        whole = tools.read_file("bulk.py", start=1, end=400)
        sketch = tools.outline("bulk.py")

        assert whole.splitlines()[0] == "bulk.py lines 1-398 of 398"
        assert sketch.splitlines()[0] == "bulk.py: 25 symbols across 398 lines"
        assert len(sketch) < len(whole) // 4
        assert "function_24" in sketch
        assert "value +=" not in sketch

    def test_reading_one_symbol_costs_a_tenth_of_reading_its_file(repo: pathlib.Path) -> None:
        whole = tools.read_file("bulk.py", start=1, end=400)
        one = tools.read_symbol("bulk.py", "function_7")

        assert one.splitlines()[0] == "bulk.py function function_7 lines 113-126"
        assert len(one) * 10 < len(whole)
        assert "def function_7" in one
        assert "def function_8" not in one

**What each part does:**

- `test_read_symbol_returns_one_definition_not_the_whole_file` reads `helper` and checks the
  header line exactly (`lines 12-13`), that the numbered `def` line is present in the
  five-wide format, and that the class and the async function are absent.
- `test_read_symbol_accepts_the_bare_method_name_too` checks the two spellings return
  byte-identical output, so the suffix match is invisible to the model.
- `test_an_outline_is_a_fraction_of_the_file_it_describes` reads all of `bulk.py` (asking for
  400 lines to prove the file is not truncated — the header says `1-398 of 398`), takes its
  outline, and asserts the outline is under a quarter of the size, still names the last
  function, and contains no source text.
- `test_reading_one_symbol_costs_a_tenth_of_reading_its_file` checks `function_7` sits at
  lines 113-126 (each function occupies 16 lines, so function *n* starts at 1 + 16*n*), that
  it is under a tenth the size of the whole file, and that it stops before `function_8`.

The two size tests are the day's claim as an assertion. They are not a benchmark — they run
on a synthetic file and never touch the network — but they fail if someone later "improves"
the outline into something that repeats source text, which is exactly how this optimisation
gets undone.

**Check it:**

    uv run pytest tests/test_symbols.py -q

Eight passed.

## Step 15 — Add the tests for the error paths

**Where:** `tests/test_symbols.py` — edit to an existing file
**Why this change exists:** an error string is prompt text; these tests pin that each one tells
the model what to do next.

Add this below `test_reading_one_symbol_costs_a_tenth_of_reading_its_file`. It is the end of
the file.

**Add this code:**

    def test_a_wrong_name_comes_back_with_the_list_of_right_ones(repo: pathlib.Path) -> None:
        result = tools.dispatch("read_symbol", '{"path": "app.py", "name": "nope"}')

        assert result.startswith("error: app.py has no symbol named 'nope'")
        assert "Reader.name" in result

    def test_a_symbol_over_the_cap_says_where_to_start_reading(repo: pathlib.Path) -> None:
        result = tools.dispatch("read_symbol", '{"path": "huge.py", "name": "enormous"}')

        assert result.startswith("error:")
        assert "over the 400 line cap" in result
        assert "from line 1" in result

    def test_outline_sends_a_non_python_file_to_read_file(repo: pathlib.Path) -> None:
        result = tools.dispatch("outline", '{"path": "README.md"}')

        assert result.startswith("error:")
        assert "read_file" in result

    def test_outline_reports_a_syntax_error_instead_of_raising(repo: pathlib.Path) -> None:
        result = tools.dispatch("outline", '{"path": "broken.py"}')

        assert result.startswith("error:")
        assert "does not parse as Python" in result

**What each part does:**

- All four go through `tools.dispatch`, the same path a real model call takes, so they test
  the string the model would actually receive — including the `error: ` prefix `dispatch`
  adds.
- `test_a_wrong_name_comes_back_with_the_list_of_right_ones` asks for `"nope"` and checks the
  error lists real names, such as `Reader.name`.
- `test_a_symbol_over_the_cap_says_where_to_start_reading` asks for the 502-line `enormous`
  and checks the message mentions the cap and the line to start from.
- `test_outline_sends_a_non_python_file_to_read_file` checks the README is refused with a
  pointer to `read_file`.
- `test_outline_reports_a_syntax_error_instead_of_raising` checks the broken file comes back
  as a message instead of an exception escaping the tool.

**Check it:**

    uv run pytest tests/test_symbols.py -q

Twelve passed. These four use `dispatch`, which refuses any tool not in `TOOL_SCHEMAS`; the
`repo` fixture pins the symbol toolset, so they pass whatever `CARTOGRAPHER_TOOLSET` your shell
exports.

## Step 16 — Append five tests to `tests/test_tools.py`

**Where:** `tests/test_tools.py` — edit to an existing file
**Why this change exists:** it already tests the tool layer. Yesterday's seven tests stay
exactly as they are and must still pass — that is how you know `read_file` and `resolve` did
not change behaviour. These five pin the toolsets.

Add these at the end of the file. `pytest` and `tools` are already imported there.

**Add this code:**

    def test_the_symbol_toolset_puts_outline_in_front_of_read_file() -> None:
        names = [schema["function"]["name"] for schema in tools.SYMBOL_TOOLS]

        assert names == ["list_files", "outline", "read_symbol", "read_file"]
        assert names.index("outline") < names.index("read_file")

    def test_the_coarse_toolset_is_still_exactly_the_two_tools_it_replaced() -> None:
        assert [schema["function"]["name"] for schema in tools.COARSE_TOOLS] == [
            "list_files",
            "read_file",
        ]

    def test_every_tool_describes_itself_and_all_of_its_parameters() -> None:
        for schema in tools.SYMBOL_TOOLS:
            function = schema["function"]
            assert len(function["description"]) > 120, function["name"]
            assert function["parameters"]["additionalProperties"] is False
            for field, spec in function["parameters"]["properties"].items():
                assert spec["description"], f"{function['name']}.{field} has no description"

    def test_dispatch_refuses_a_tool_the_current_toolset_does_not_advertise(
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(tools, "TOOL_SCHEMAS", tools.toolset("coarse"))

        result = tools.dispatch("read_symbol", '{"path": "app.py", "name": "helper"}')

        assert result.startswith("error: there is no tool named 'read_symbol'")
        assert "read_file" in result

    def test_an_unknown_toolset_name_fails_loudly() -> None:
        with pytest.raises(tools.ToolError, match="unknown toolset"):
            tools.toolset("symbolic")

**What each part does:**

- `test_the_symbol_toolset_puts_outline_in_front_of_read_file` pins the order of
  `SYMBOL_TOOLS`, so the cheap tools stay ahead of the expensive one.
- `test_the_coarse_toolset_is_still_exactly_the_two_tools_it_replaced` pins the baseline: if
  someone adds a tool to `COARSE_TOOLS`, the comparison stops being against yesterday.
- `test_every_tool_describes_itself_and_all_of_its_parameters` loops over every symbol-tool
  schema and asserts a real description (over 120 characters), a closed parameter object
  (`additionalProperties` is `False`), and a non-empty description on every parameter. The
  `, function["name"]` after the first assert is the message pytest prints on failure, so you
  see which tool fell short.
- `test_dispatch_refuses_a_tool_the_current_toolset_does_not_advertise` swaps
  `tools.TOOL_SCHEMAS` to the coarse list for this test only, then asks for `read_symbol` and
  checks it is refused with the list of tools that *are* available. This is the test that
  protects the experiment: remove the `advertised()` clause from `dispatch` and it turns red.
  It needs no `repo` fixture, because the refusal happens before any file is touched.
- `test_an_unknown_toolset_name_fails_loudly` checks a misspelt toolset raises instead of
  falling back. `pytest.raises(..., match=...)` passes only if the message contains
  `unknown toolset`.

**Check it:**

    uv run pytest -q

Everything green: yesterday's tests, the twelve in `test_symbols.py`, and these five.

## Step 17 — Try the new tools by hand on a file you know

**Where:** the repository root.
**Why this step exists:** before trusting a model run, see exactly what the model will see.
Point the tools at the project itself, because you know the answers.

**Run this:**

    uv run python -c "from cartographer.tools import dispatch; print(dispatch('outline', '{\"path\": \"src/cartographer/budget.py\"}'))"

**What each part does:**

- `uv run python -c "..."` runs a one-line Python program inside the project's environment.
- `from cartographer.tools import dispatch` imports the dispatcher, and `dispatch('outline',
  '...')` calls the tool exactly as the agent loop would: a tool name and a JSON string of
  arguments. The `\"` are escaped double quotes, because the JSON sits inside a shell string.
- `SANDBOX` defaults to the current directory, so `src/cartographer/budget.py` resolves
  inside this repository.

**Check it:** the numbers below are for `budget.py` exactly as the token-budget day wrote
it; if you have edited that file since, your line numbers will differ.

    src/cartographer/budget.py: 13 symbols across 90 lines
    lines     7-7     constant SOURCE_SUFFIXES
    lines     8-17    constant SKIP_DIRECTORIES
    lines    19-19    constant SMALL
    lines    20-20    constant LARGE
    lines    23-29    function source_files
    lines    32-34    function measure
    lines    37-38    function chars_per_token
    lines    41-66    class    Meter
    lines    49-52    function Meter.record
    lines    54-60    function Meter.dollars
    lines    62-66    function Meter.__str__
    lines    69-72    constant METER
    lines    75-86    function main

`Meter` starts on its `@dataclass` line and `Meter.dollars` on its `@property` line, which
is the decorator rule doing its job. The dataclass fields are not listed: they are
annotated assignments inside a class body, and one level of nesting is where the index
stops. If you see source code in this output, `render` is printing more than names.

Then read one symbol out of it, using the bare method name:

    uv run python -c "from cartographer.tools import dispatch; print(dispatch('read_symbol', '{\"path\": \"src/cartographer/budget.py\", \"name\": \"record\"}'))"

Expected:

    src/cartographer/budget.py function Meter.record lines 49-52
       49      def record(self, usage: dict[str, int]) -> None:
       50          self.calls += 1
       51          self.input_tokens += usage.get("prompt_tokens", 0)
       52          self.output_tokens += usage.get("completion_tokens", 0)

It resolved `record` to `Meter.record` on its own. That is the suffix match.

## Step 18 — Measure: the same task with the old toolset and the new one

**Where:** the repository root.
**Why this step exists:** the hope of the day is "fewer tokens for the same answer", and only a
run can say whether it holds. Same repository, same commit, same sampling config, one variable — the toolset.

**Run this:**

    git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD

    CARTOGRAPHER_TOOLSET=coarse uv run python -m cartographer.mapper "$CARTOGRAPHER_TARGET"
    cp maps/click.md maps/click-coarse.md

    CARTOGRAPHER_TOOLSET=symbol uv run python -m cartographer.mapper "$CARTOGRAPHER_TARGET"
    cp maps/click.md maps/click-symbol.md

**What each part does:**

- There is no clone here. The target was cloned on day 00, pinned to click `8.5.0`.
- If you kept yesterday's click map and its numbers, you can skip the `coarse` run: its two
  schemas are identical to yesterday's. Copy `maps/click.md` to `maps/click-coarse.md` before
  the new run overwrites it. That is what the recorded comparison below did.
- `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` prints the commit the target is on. `-C` runs
  git as if you were in that directory. It must print `8b19813f2bfca99f1018a587a8cf54fc959f2e5d`:
  a measurement against a moving target means nothing, and the pin is what keeps it still.
- `CARTOGRAPHER_TOOLSET=coarse uv run python -m cartographer.mapper "$CARTOGRAPHER_TARGET"` sets the
  environment variable for this one command only (that is what `NAME=value command` does in
  a shell), so `tools.py` selects the baseline toolset, then runs the mapper on the target.
- `cp maps/click.md maps/click-coarse.md` saves the map under a new name, because the next
  run writes `maps/click.md` again.
- The last pair repeats the run with `CARTOGRAPHER_TOOLSET=symbol` and saves that map too.

**Check it:** the `toolset` and `[meter]` lines on standard error are the result. These are the
recorded runs on click, one of each, both on 31 December 2026. The first is the previous day's
run; it predates the `toolset` line. Yours will differ, and the ones you record must be your own.

| | `coarse` | `symbol` |
|---|---|---|
| Calls | 15 | 18 |
| Tokens in, whole run | 686,761 | 503,755 |
| Tokens in, exploring only | 604,406 | 371,635 |
| Tokens in, first synthesis request | 82,355 | 41,930 |
| Tokens out, whole run | 5,326 | 10,611 |
| Turns used | 13 of 14 | 14 of 14, then a forced answer |
| Files opened or outlined | 19 | 6 |
| Key symbols on the cited line | 11 of 13 | 16 of 16, in a cut-off reply |
| Map written | yes | no |

The `symbol` run ended like this, shortened:

    [repair 1/3] not JSON: Unterminated string starting at: line 1 column 7282 (char 7281)
    [repair 2/3] not JSON: Unterminated string starting at: line 1 column 7282 (char 7281)
    [repair 3/3] not JSON: Unterminated string starting at: line 1 column 7282 (char 7281)
    cartographer.records.InvalidReport: not JSON: Unterminated string starting at: ...

The map did not fit in 2048 output tokens. At temperature 0 both repair requests returned the
same text, cut at the same place. A run that ends like this writes no map and never prints
`[meter]`; the token counts above were summed from the `usage` field of each response. If it
happens to you, the setting to raise is `CARTOGRAPHER_MAX_TOKENS`, and then both runs need the
same value or the comparison is no longer fair. Raising it has not been tried in the recorded
runs. If a run failed, skip its `cp`: `maps/click.md` is still the older map.

Three things to look for beyond the total:

- **What the model did with the first Python file.** In the recorded run it called `outline` on
  four files on turn 2, `core.py` among them, before reading any of `core.py`. If yours opens
  with `read_file` on a `.py` file, your `list_files` description is not pointing hard enough at
  `outline`. That is a text edit, not a code change.
- **Failed calls.** Eight of the 50 `read_symbol` calls returned an error, and seven of those
  were the overload gap from Step 6: `'Command.main' is ambiguous in src/click/core.py; ask for
  one of: Command.main, Command.main, Command.main`. The model repeated two of those calls,
  then took the line range from the outline and used `read_file`.
- **What it skipped.** Reading narrowly also meant reading fewer files: `parser.py` and
  `types.py` were never opened.

If both runs print the same `toolset` line, the environment variable did not reach the
process; check for a typo, since an unknown name would have raised instead.

If both runs wrote a map, compare them:

    diff maps/click-coarse.md maps/click-symbol.md

`diff` prints the lines that differ between the two files. Then check every key symbol's line
against the source. `outline` and `read_symbol` print the definition's real first line, so the
model can copy a number instead of estimating one. Check the claims too: a right line number does
not make a claim right. The recorded run cited the correct lines for `CliRunner.invoke`, which it
had only seen in an outline, and said it passes `standalone_mode=False`. It does not.

Finally, confirm the escape hatch still works, since a repository is not only Python:

    uv run python -c "from cartographer.tools import dispatch; print(dispatch('read_file', '{\"path\": \"pyproject.toml\", \"start\": 1, \"end\": 8}'))"

You should see the first eight numbered lines of `pyproject.toml`.

## Step 19 — Write the rules and the numbers down in `docs/tool-design.md`

**Where:** `docs/tool-design.md` — new file
**Why this file exists:** the four rules and the measurement, written where a reader of the
repo will find them. A design decision that lives only in a blog post is lost to the repo.

**Add this code:**

    # Tool design

    The model never sees the code behind a tool. It sees the name, the description and the
    parameter schema, on every turn. Those three strings are the interface.

    ## Rules the toolset follows

    1. Every description names the next tool to call. `list_files` points at `outline`,
       `outline` points at `read_symbol`. The workflow is stated, not inferred.
    2. A tool that is a last resort is described by when not to use it. `read_file` spends
       its first sentence narrowing itself to files an AST cannot help with.
    3. Every description states its limit in the caller's units: 200 paths, 400 lines, one
       definition.
    4. Parameter descriptions carry the format, not just the type. `'ClassName.method'` sits
       next to the field it governs.

    Error strings follow the same rule: they say what to do next. A wrong symbol name comes
    back with the list of names in the file, an oversized symbol comes back with the line to
    start reading from.

    ## Toolsets

    `CARTOGRAPHER_TOOLSET` selects one. `dispatch` refuses to execute a tool the selected
    toolset does not advertise, so a comparison run cannot leak.

    | name | tools | why it exists |
    |---|---|---|
    | `coarse` | `list_files`, `read_file` | the baseline: whole slices of whole files |
    | `symbol` | `list_files`, `outline`, `read_symbol`, `read_file` | the default |

    ## Measured

    Same repository, same commit, same sampling config, toolset as the only variable.

    | repo | commit | toolset | calls | tokens in | tokens out | map written |
    |---|---|---|---|---|---|---|
    |  |  |  |  |  |  |  |

    Read the last column first: a cheaper run that wrote no map is not a better run. After that,
    the input-token column matters most. Tool results stay in the transcript for the rest of the
    run, so a file read on turn two is paid for again on every turn after it.

**What each part does:**

- The opening paragraph states the premise: the model sees a tool's name, description and
  schema on every turn, never its code.
- **Rules the toolset follows** lists the four description rules from Step 9, plus the
  paragraph on error strings from Step 6, so the next person to add a tool follows the same
  contract.
- **Toolsets** documents `CARTOGRAPHER_TOOLSET`, the leak guard in `dispatch`, and a table of
  the two toolsets and why each exists.
- **Measured** is an empty table with one row per run: repository, commit SHA, toolset,
  calls, tokens in, tokens out, and whether a map was written. The closing paragraph explains how
  to read the columns. Under it, write down what went wrong as well as what improved.

Fill in one row per run from Step 18, with your own numbers. Then add both runs to the
`## End-to-end runs` table at the bottom of `docs/measurements.md`, so the series' numbers all
live in one place. That table has more columns and no toolset column: take `characters` from
the run's `size` line, count its `turn` lines for `turns used`, and write the toolset after the
model id, as in `<model> (coarse)`.

**Check it:**

    grep -c "^| " docs/tool-design.md

A non-zero count, and when you open the file the Measured table has your two rows filled in
rather than the empty placeholder row.

## Step 21 — Lint, types, tests

**Where:** the repository root.
**Why this step exists:** the same gate CI runs on every push; run it before you commit.

**Run this:**

    uv run ruff check . && uv run ruff format .
    uv run mypy src
    uv run pytest -q

**What each part does:**

- `uv run ruff check .` lints the whole project; `&& uv run ruff format .` then reformats it
  if the lint passed.
- `uv run mypy src` type-checks the package in strict mode.
- `uv run pytest -q` runs every test quietly.

**Check it:** all three finish clean. If `mypy` complains in `symbols.py`, it will be about
`end_lineno`, which is `int | None` on every `ast` node; the `or node.lineno` fallback in
`span_of` and `index` is what satisfies it.

## Step 22 — Commit, merge and tag the day

**Where:** the repository root.
**Why this step exists:** the day ends merged into `main` and tagged, so tomorrow starts from
it and you can always get back to today's state.

**Run this:**

    git add -A
    git commit -m "Day-08 | <your name> | Add. Symbol-level reads and tool descriptions that say so"

Then bring the branch into `main` and tag it:

    git checkout main
    git merge day-08-tool-descriptions

    git tag day-08

**What each part does:**

- `git add -A` stages every change, including the new files.
- `git commit -m "..."` records them as one commit, in the series' commit format from Day 00, Step 12; `Add` because symbol-level reading is a new capability.
- `git checkout main` switches back to the main branch.
- `git merge day-08-tool-descriptions` brings today's commit into `main`. Because `main` has
  not moved since you branched, git simply moves `main` forward to it (a *fast-forward*).
- `git tag day-08` gives today's finished commit a name. `git checkout day-08` returns to it
  later, and `git diff day-07 day-08` shows exactly what today changed.

**Check it:**

    git log --oneline -n 1
    git tag -l "day-*"

The top commit on `main` is today's, and the tag list ends with `day-08`.

## Before you call it done

- `dispatch('outline', ...)` on a real file prints one line per symbol and no source
- `dispatch('read_symbol', ...)` with a bare method name resolves it to `Class.method`
- `uv run pytest -q` green, including yesterday's seven `test_tools.py` tests untouched
- Two runs recorded in `docs/tool-design.md`, differing only in `CARTOGRAPHER_TOOLSET`
- You know whether the symbol run's input-token count is lower, and whether it wrote a map. If
  either answer is no, write that down and go read the trace
- `git grep -n "outline" src/cartographer/agent.py` matches nothing; the prompts are untouched
- `uv run mypy src` clean
- You can say, from the trace, which tool the model used on the first Python file it touched
