# Day 14: A small client that asks my MCP server questions about a repo

Dev notes for this day's post: [read the post](https://harshakatkam.dev/week-two-payoff-ask-the-repo).
Step numbers follow the full build guide; steps only the repository owner needs, such as publishing to GitHub, are left out. New here? Start with [how to use these notes](README.md).

---

**Today's build:** the week's claim, made reproducible

Today the week gets tested instead of demonstrated. Week one's loop had its tools as function
calls in the same process; week two moved them behind a protocol. The payoff is running that
same loop through the protocol, as a client, and checking what comes back.

One new module, `client.py`, 110 lines: an MCP client that drives a model. It is the
smallest honest version of what your editor does, which is what makes it measurable. Then an
answer key written before any question is asked, and the results scored against it.

Two words this file leans on, defined the way the primer defines them. An **MCP client** is the
program that connects to an MCP server, asks it what tools, resources and prompts it offers,
and calls them on someone's behalf — your editor is one, and today you write another. A **tool
call** is the model's structured request to run one of the functions it was offered, with
arguments as a JSON string; your code runs it and sends the result back as a message.

Time: about two hours for the code, plus an hour for the answer key and the questions.

## Where you are starting from

`~/workspace/personal/cartographer` on `main`, tagged `day-13`:

- `src/cartographer/server.py` — `mcp`, `attempt`, `source_paths`, `rendered_map`, `mapped`,
  four cheap tools (`list_repo_files`, `outline_python_file`, `read_python_symbol`,
  `read_repo_file`), `map_repo(root, max_turns, commit, request_state)`, two resources
  (`cartographer://index`, `cartographer://outline`), the `repo://{path}` template, the
  `explain_symbol` and `onboarding_questions` prompts, `main`. Constants `INDEX_URI`,
  `OUTLINE_URI`, `MAX_INDEXED`, `MAX_OUTLINED`, `MAX_TURNS`, `MAPPING`.
- `src/cartographer/agent.py` — `Message`, `post(messages, max_tokens, response_format, tools,
  tool_choice)`, `ask`, `prompt_tokens`, `turn`, `describe_file`, `explore`, `SYSTEM`,
  `EXPLORER`, `OUT_OF_TURNS`.
- `src/cartographer/probe.py` — `items`, `attribute`, `text_of`, `prompt_text`, `failed`,
  `describe`, `main`.
- `src/cartographer/trust.py`, `mrtr.py`, `revisions.py`, `tools.py`, `mapper.py`,
  `records.py`, `symbols.py`, `budget.py`, `config.py`.
- `tests/conftest.py` with `checkout` and `add_commit`; `tests/test_server.py` with `rpc`,
  `advertised_tools`, `named`, `call`, `resources`, `templates`, `prompts`, `read`,
  `fetch_prompt`, `ask`, `answered`, the `repo` and `stub_mapper` fixtures, `SAMPLE_MAP`.
- `docs/mcp.md`, `docs/mcp-primitives.md`, `docs/tool-design.md`, `docs/mrtr.md`,
  `docs/security.md`.

The server works with the project's own probe. What does not exist is a client that puts a model behind
it, or any check of whether the answers are right.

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
| `src/cartographer/client.py` | New | A small MCP client that connects to the server, offers its cheap tools to a model, and runs the tool-calling loop through the protocol, printing a trace |
| `tests/conftest.py` | Edited | Receives the shared `repo` fixture, so both server and client tests can use it |
| `tests/test_server.py` | Edited | Loses its own copy of the `repo` fixture |
| `tests/test_client.py` | New | Offline tests for the client: schema translation, tool filtering, the outline attachment and the loop's wire rules |
| `docs/week-two.md` | New | Five questions, an answer key written first, and the results |

## Commands and tools today

| Command | What it does |
|---|---|
| `echo "$CARTOGRAPHER_TARGET"` | Prints the path of the pinned click checkout. |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Prints the commit the target is on; it must be click `8.5.0`'s. |
| `git checkout main` | Switches to the main branch, where yesterday's work was merged. |
| `git checkout -b day-14-week-two-payoff` | Creates today's branch and switches to it. |
| `git branch --show-current` | Prints the branch you are on. |
| `uv run python -c "..."` | Runs a short Python check inside the project's environment. |
| `uv run python -m cartographer.client` | Runs the new client; with no question it prints its usage line. |
| `grep -n "if tool.name in CHEAP" src/cartographer/client.py` | Confirms your `offered` is the filtered version. |
| `uv run pytest -q tests/test_server.py tests/test_symbols.py` | Runs the two test files the fixture move could break. |
| `uv run pytest -q` | Runs the whole test suite, quietly. |
| `export CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"` | Sets the served repository for this shell and everything started from it. |
| `read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k` | Loads your API key into this shell without echoing it or saving it anywhere (zsh; bash uses `read -rsp "OpenRouter key: " k`). |
| `uv run python -m cartographer.client "..."` | Asks one question through the protocol, printing the tool trace on stderr and the answer on stdout. |
| `for question in ... do ... done` | Asks the five questions in a row, one client run each. |
| `uv run ruff check . && uv run ruff format .` | Lints the project, then reformats it if the lint passed. |
| `uv run mypy src` | Type-checks the package in strict mode. |
| `git add -A` | Stages every change, new files included. |
| `git commit -m "..."` | Records the staged changes as one commit. |
| `git merge day-14-week-two-payoff` | Brings today's branch into `main`. |
| `git tag day-14` | Names today's finished commit so you can return to it. |
| `git log --oneline -1` | Shows the newest commit in one line. |
| `git tag -l "day-*"` | Lists the day tags, to confirm today's is there. |

New tools today: none

## Step 1 — Make today's branch

**Where:** the repository root, `~/workspace/personal/cartographer`.
**Why this step exists:** one branch per day keeps each day's change as a single readable diff.

**Run this:**

    cd ~/workspace/personal/cartographer
    git checkout main
    git checkout -b day-14-week-two-payoff

**What each part does:**

- `cd ~/workspace/personal/cartographer` moves you into the project so every later command
  runs against it.
- `git checkout main` switches to the main branch, where yesterday's work was merged.
- `git checkout -b day-14-week-two-payoff` creates a new branch with that name and switches to
  it in one go (`-b` means "create").

**Check it:**

    git branch --show-current

It should print `day-14-week-two-payoff`. If it prints `main`, the `-b` command failed — usually
because a branch with that name already exists; `git branch` lists them.

## Step 2 — Start `client.py` with its imports, tool list and instructions

**Where:** `src/cartographer/client.py` — new file
**Why this file exists:** it is an MCP client that drives a model — week one's exploration loop
with the tool layer replaced by a protocol. Because you wrote it, you can read every request it
makes, which is what turns "it answered well" into something you can repeat and measure.

Create the file and put this at the top.

**Add this code:**

    import asyncio
    import json
    import os
    import sys
    from typing import Any

    from mcp import Client

    from cartographer import agent, probe, server
    from cartographer.budget import METER

    CHEAP = ("list_repo_files", "outline_python_file", "read_python_symbol", "read_repo_file")
    MAX_TURNS = 10

    ASKER = """You are answering a newcomer's question about a repository you cannot see.

    The only things you know about it are the outline you have been given and whatever the
    tools return, so call them before making any claim about the code. Answer with file paths
    and the line numbers the tools returned. Where the repository does not answer the
    question, say so; do not fill the gap.
    """

**What each part does:**

- `import asyncio` — the MCP Python SDK's client is asynchronous (its methods are `async` and
  must be awaited), so the file needs an event loop to run them, and `asyncio.to_thread` to
  call week one's blocking `agent.post` without freezing that loop.
- `import json` — the model sends tool arguments as a JSON *string*; `json.loads` turns it into
  a Python dict before it goes to the server.
- `import os` — only to check that `OPENROUTER_API_KEY` is set before spending any time.
- `import sys` — `sys.argv` for the question, `sys.stderr` for the trace, `sys.exit` for usage
  errors.
- `from typing import Any` — the SDK's tool objects are typed loosely here on purpose (Step 3
  says why).
- `from mcp import Client` — the SDK's client class. Given a server object, it connects to it
  **in this process**: no subprocess, no socket. That is the same in-memory client the probe has
  used all week, and it is what lets the tests run offline.
- `from cartographer import agent, probe, server` — `agent` for `post`, `Message` and
  `OUT_OF_TURNS` from week one; `probe` for the result readers (`items`, `text_of`) that absorb
  the SDK's naming; `server` for the `mcp` server object and the `OUTLINE_URI` constant.
- `from cartographer.budget import METER` — the shared token meter that `agent.post` records
  every call into, printed at the end of a run.
- `CHEAP` — the names of the four tools this client is willing to offer: the ones that only
  read the disk. `map_repo`, the expensive one that runs a whole mapping job, is deliberately
  missing. It is a hardcoded tuple and not computed from the server's list; Step 8 explains
  that decision and Step 10 adds the test that keeps it honest.
- `MAX_TURNS = 10` — the default cap on model round trips per question. A question needs fewer
  than a map, so this is lower than the mapper's budget.
- `ASKER` — the system prompt (the instructions placed first in the message list). Each
  sentence does one job: it tells the model it cannot see the repository, so it must call tools
  before claiming anything; it demands paths and line numbers *as the tools returned them*, so
  every claim is checkable; and its last sentence — say so when the repository does not answer —
  is the clause the unanswerable fifth question exists to test.

**Check it:**

    uv run python -c "import cartographer.client as c; print(c.CHEAP, c.MAX_TURNS)"

You should see the four tool names and `10`. An `ImportError` naming `Client` means the `mcp`
package is not installed in this environment (`uv sync`); one naming `cartographer` means you
are not in the repository root.

## Step 3 — Translate the server's tools into chat-completions functions

**Where:** `src/cartographer/client.py` — edit to the file you just created
**Why this change exists:** the server describes its tools in MCP's format; the model's API
(OpenRouter, speaking the OpenAI chat-completions protocol) wants them in its own "function"
format. These two functions do that translation.

Add this below the `ASKER` string.

**Add this code:**

    def function_schema(tool: Any) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.input_schema,
            },
        }

    async def offered(client: Client) -> list[dict[str, Any]]:
        listed = probe.items(await client.list_tools(), "tools")
        return [function_schema(tool) for tool in listed if tool.name in CHEAP]

**What each part does:**

- `function_schema(tool: Any)` takes one tool object from the server's `tools/list` result and
  returns the dict a chat-completions request puts in its `tools` array.
- `"type": "function"` and the nested `"function": {...}` are the wrapper the chat protocol
  requires around every tool definition.
- `"name": tool.name` and `"description": tool.description` copy across unchanged. The
  description is the server's docstring — the text you rewrote earlier in the week to tell the
  model which tool to call next.
- `"parameters": tool.input_schema` is the important line, because of what it does *not* do. It
  does not rebuild the parameter schema, rename a field inside it, or add descriptions. MCP's
  `inputSchema` is already JSON Schema (a standard format for describing the shape of JSON
  data), and so is the chat protocol's `parameters` field, so the whole schema goes across as
  it is. The translation is three renames and a wrapper. (The SDK spells it `input_schema`
  because its Python attributes moved to snake_case in version 2; on the wire it is still
  `inputSchema`.)
- `tool: Any` rather than a precise SDK type is deliberate: the SDK's tool class is not
  something to pin a signature to across versions.
- `offered(client)` is `async` because it awaits the server. `await client.list_tools()` sends
  `tools/list`; `probe.items(..., "tools")` pulls the list out of the result whether the SDK
  wraps it in a `.tools` attribute or returns it plain.
- The list comprehension keeps only tools whose names are in `CHEAP`, translating each one.
  This is where `map_repo` is left out of the model's options.

Why passing the schema through whole matters: every description written on the day the tool
descriptions were rewritten — the `'ClassName.method'` spelling rule in the symbol reader's
description, the sentence in `read_repo_file` that says when not to use it —
survives the trip to a client that has never seen this project. Retype the tools on the client side
and you lose all of that.

**Check it:** this runs once the file is complete; Step 10's
`test_the_translation_is_a_rename_not_a_conversion` is the real check.

## Step 4 — Attach the repository outline before the model speaks

**Where:** `src/cartographer/client.py` — edit
**Why this change exists:** it reads the `cartographer://outline` resource and turns it into the
first user message, so the model starts with the shape of the whole repository instead of
guessing where to look.

Add this below `offered`.

**Add this code:**

    async def attachment(client: Client) -> agent.Message:
        outline = probe.text_of(await client.read_resource(server.OUTLINE_URI))
        return {
            "role": "user",
            "content": f"The outline of every Python symbol in the repository:\n\n{outline}",
        }

**What each part does:**

- `await client.read_resource(server.OUTLINE_URI)` sends a `resources/read` request for
  `cartographer://outline` — the resource that lists every symbol in every Python file with its
  line range and no source code. Using the server's own constant rather than retyping the URI
  means a rename on the server cannot silently break the client.
- `probe.text_of(...)` joins the text blocks of the result into one string. It already handles a
  resource read's `contents` as well as a tool result's `content`.
- The returned dict is an ordinary chat message with role `user` and a one-line label in front
  of the outline, typed as `agent.Message` (week one's alias for `dict[str, Any]`).

This is the whole argument for the outline being a **resource** rather than a tool. Recall the
control hierarchy from the primitives day: tools are chosen by the model, resources by the
application, prompts by the user. The application knows this context is worth having, so it
attaches it up front. It is not free: for click it is 75,595 characters, and the first
request for each question came to about 27,900 tokens. It is sent again with every request.

**Check it:** covered by Step 10's `test_the_outline_is_attached_before_the_question`.

## Step 5 — Run one tool call through the protocol, safely

**Where:** `src/cartographer/client.py` — edit
**Why this change exists:** when the model asks for a tool, something has to check the request,
send it to the server, and turn every possible failure into a message the model can read.
That is `invoke`.

Add this below `attachment`.

**Add this code:**

    async def invoke(client: Client, name: str, raw: str) -> str:
        if name not in CHEAP:
            return f"error: there is no tool named {name!r}. Tools: {', '.join(CHEAP)}"
        try:
            arguments = json.loads(raw or "{}")
        except json.JSONDecodeError as error:
            return f"error: the arguments for {name} were not valid JSON: {error}"
        if not isinstance(arguments, dict):
            return f"error: the arguments for {name} must be a JSON object"
        try:
            return probe.text_of(await client.call_tool(name, arguments))
        except Exception as error:
            return f"error: {name} failed over the protocol: {type(error).__name__}: {error}"

**What each part does:**

- `name: str, raw: str` — the tool name and the raw argument string, exactly as they arrived in
  the model's tool call. It always returns a string, because whatever happens becomes the
  content of a `tool` message.
- `if name not in CHEAP:` — refuses any name the client did not offer, and lists the ones it
  did. This is not redundant with `offered`. A model can name a tool it was never given, and without this line that name would go to a server that really
  does implement it. `{name!r}` prints the name with quotes, so an empty or odd name is visible.
- `json.loads(raw or "{}")` — parses the arguments. `raw or "{}"` treats an empty string as "no
  arguments" instead of a parse error.
- `except json.JSONDecodeError` — a truncated or malformed argument string becomes a message
  that says so, rather than a crash.
- `if not isinstance(arguments, dict)` — valid JSON can still be a list or a number; tools take
  named arguments, so anything but an object is refused.
- `await client.call_tool(name, arguments)` sends `tools/call` to the server;
  `probe.text_of(...)` extracts the text of the result. A refusal from the server comes back as text too,
  starting `Error executing tool <name>:` with the reason after it, so the model can read it. The
  strings starting `error:` in this function are the client's own.
- `except Exception as error:` — anything that went wrong at the protocol level: the server
  crashed, the connection dropped, the SDK raised. It is reported with the exception's class
  name and message.

These are the same four branches as `tools.dispatch` from the day the loop was hand-rolled: an
invented tool name, a truncated JSON argument string, arguments that are not an object, and a
call that blew up. The difference is where the fourth one comes from. In one process it was a
Python exception from a tool function; here it is a failure from a server that may be a
subprocess, may be over HTTP, and may have died. Same handling, because the correct response
is identical: tell the model, keep the loop alive.

**Check it:** Step 10 has a test for each of the first three branches.

## Step 6 — The loop: ask, call tools, repeat, then force an answer

**Where:** `src/cartographer/client.py` — edit
**Why this change exists:** this is the agent loop — send the conversation to the model, run any
tools it asks for, append the results, and go round again until it answers in text or runs out
of turns.

Add this below `invoke`.

**Add this code:**

    async def answer(question: str, max_turns: int = MAX_TURNS) -> str:
        async with Client(server.mcp) as client:
            schemas = await offered(client)
            messages: list[agent.Message] = [
                {"role": "system", "content": ASKER},
                await attachment(client),
                {"role": "user", "content": question},
            ]
            for number in range(1, max_turns + 1):
                body = await asyncio.to_thread(agent.post, messages, tools=schemas)
                reply: agent.Message = body["choices"][0]["message"]
                calls = reply.get("tool_calls") or []

                sent: agent.Message = {"role": "assistant", "content": reply.get("content") or ""}
                if calls:
                    sent["tool_calls"] = calls
                messages.append(sent)

                if not calls:
                    return str(sent["content"])

                for call in calls:
                    name = call["function"]["name"]
                    raw = call["function"].get("arguments") or "{}"
                    result = await invoke(client, name, raw)
                    first = result.splitlines()[0] if result else "(empty)"
                    print(f"turn {number:2}  {name}({raw[:70]})", file=sys.stderr)
                    print(f"         -> {first[:88]}", file=sys.stderr)
                    messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})

            messages.append({"role": "user", "content": agent.OUT_OF_TURNS})
            body = await asyncio.to_thread(agent.post, messages, tools=schemas, tool_choice="none")
            return str(body["choices"][0]["message"].get("content") or "")

**What each part does:**

- `async with Client(server.mcp) as client:` — opens a connection to the server object in this
  process and closes it when the block ends, even on an error. There is no handshake to perform:
  since the 2026-07-28 revision MCP is stateless, and every request carries its own protocol
  version and capabilities.
- `schemas = await offered(client)` — the four cheap tools, translated (Step 3).
- `messages` starts with three entries: the `ASKER` system prompt, the outline attachment
  (Step 4), and the newcomer's question. Order matters — the outline arrives before the
  question, so the model reads the map before it reads the task.
- `for number in range(1, max_turns + 1):` — at most `max_turns` round trips, numbered from 1
  for the trace.
- `await asyncio.to_thread(agent.post, messages, tools=schemas)` — week one's `post` sends the
  request to OpenRouter. It blocks on `httpx.post`. Client and server share one event loop here,
  because the server is in-process, so a blocking call inside a client turn would stall the
  server too. `asyncio.to_thread` runs it on a worker thread instead. In a real editor they are
  separate processes and this would not matter; in this harness it does, and fixing it costs one
  line.
- `reply = body["choices"][0]["message"]` — the model's reply message from the response.
- `calls = reply.get("tool_calls") or []` — the tool calls it made, or an empty list if it
  answered in text (the field may be missing or `null`).
- `sent = {"role": "assistant", "content": reply.get("content") or ""}` — rebuilds the
  assistant message to append. `or ""` matters because a tool-calling turn very often sends
  `content: null`.
- `if calls: sent["tool_calls"] = calls` and `messages.append(sent)` — the assistant message
  goes back **with its `tool_calls`, before any tool result**. The API rejects a `tool` message
  whose call it cannot find in the preceding assistant message.
- `if not calls: return str(sent["content"])` — no tool calls means the model answered; that
  text is the result.
- The inner `for call in calls:` runs every tool call from this turn: it reads the name and the
  raw argument string, runs them through `invoke` (Step 5), and appends exactly one `tool`
  message carrying the matching `tool_call_id`. `.get("arguments") or "{}"` is week one's
  guard: a call that arrives with its arguments missing or `null` is treated as `{}` rather
  than crashing the slice in the trace line.
- The two `print(..., file=sys.stderr)` lines are the trace: the turn number, the tool and the
  first 70 characters of its arguments, then the first line of the result cut to 88 characters.
  They go to stderr so stdout carries only the answer.
- After the loop, if the cap was hit: append `agent.OUT_OF_TURNS` (week one's "answer now from
  what you have" message) and call once more with `tool_choice="none"`. Tools stay declared, so
  the history full of `tool_calls` still validates, but the model must answer in text.
- `.get("content") or ""` again guards against `null`, and `str(...)` keeps the return type a
  string for `mypy`.

Three things to notice, because they are the whole reason this file is worth having.

**The three wire rules from week one are unchanged.** The assistant message goes back verbatim
with its `tool_calls` before any result; exactly one `tool` message per `tool_call_id`, all in
the same round; `content` is `reply.get("content") or ""`. Those are rules of the *chat*
protocol, and MCP does not touch them. Adding a protocol under your tools changes nothing about
the protocol above them.

**`asyncio.to_thread`** is the only line that exists because of the in-process harness.

**The loop is bounded twice.** `max_turns` caps the round trips and the final
`tool_choice="none"` call means a run that hits the cap still answers. That is the same double
bound as week one, for the same reason: an unbounded tool loop is a billing incident.

One thing this client deliberately does not do yet: fence what comes back. Yesterday's fence
wraps tool results inside the mapper's digest; here each tool result goes into its own `tool`
message, so the chat protocol's `role` still says where the text came from, but nothing in
`ASKER` tells the model to treat it as data. Keep that in mind when you read question 5's
answers in Step 13.

**Check it:** Step 10 covers the loop's wire rules and its turn limit.

## Step 7 — A command-line entry point

**Where:** `src/cartographer/client.py` — edit
**Why this change exists:** so you can run `python -m cartographer.client "your question"` from a
shell and get the trace and the answer.

Add this at the bottom of the file, below `answer`.

**Add this code:**

    def main() -> None:
        question = " ".join(sys.argv[1:]).strip()
        if not question:
            sys.exit("usage: python -m cartographer.client QUESTION")
        if not os.environ.get("OPENROUTER_API_KEY"):
            sys.exit("OPENROUTER_API_KEY is not set in this shell")

        print(asyncio.run(answer(question)))
        print(f"[meter] {METER}", file=sys.stderr)

    if __name__ == "__main__":
        main()

**What each part does:**

- `" ".join(sys.argv[1:]).strip()` — everything after the module name becomes the question, so
  it works quoted or unquoted.
- `sys.exit("usage: ...")` — with a string, `sys.exit` prints it to stderr and exits with status
  1. An empty question stops here.
- The `OPENROUTER_API_KEY` check fails fast with a clear message instead of a 401 from deep
  inside `agent.post`; an empty value counts as missing, as it does on the server. It never
  prints the value.
- `asyncio.run(answer(question))` — starts an event loop, runs the async `answer` to completion
  and returns its string, which is printed to stdout.
- `print(f"[meter] {METER}", file=sys.stderr)` — the token and call totals for the run, on
  stderr next to the trace.
- `if __name__ == "__main__": main()` — runs `main` only when the file is executed as a program
  (`python -m`), not when a test imports it.

**Check it:**

    uv run python -m cartographer.client

With no question it should print `usage: python -m cartographer.client QUESTION` and exit. The
end-to-end run with a real model is Step 12.

## Step 8 — Understand why `CHEAP` is a hardcoded tuple

**Where:** `src/cartographer/client.py` — no change. This step shows the version you did *not*
write, and why.
**Why this step exists:** the obvious way to write `offered` can cost real money, and seeing it is how the
filtering decision makes sense.

**The broken version, for comparison only — do not add it:**

    async def offered(client: Client) -> list[dict[str, Any]]:
        listed = probe.items(await client.list_tools(), "tools")
        return [function_schema(tool) for tool in listed]  # Broken. Do not ship this.

**What each part does:**

It is your Step 3 `offered` minus the `if tool.name in CHEAP` filter: offer everything the
server advertises. That puts `map_repo` in front of a model with a narrow
question. It makes many model calls and takes a minute or more. Its description says so, but nothing
makes a model obey a description.

Which primitive gets to decide that is the point. The tool description is advice the model may
weigh. The client's tool list is a fact the model cannot argue with. A question-answering client
does not need a whole-repository map, so it does not offer one, and that decision belongs in the
application because the application is the thing that knows what kind of request this is.

The cost of hardcoding is a list that can drift out of date, so Step 10 has the test that fails
when the server grows a tool and this tuple does not.

**Check it:**

    grep -n "if tool.name in CHEAP" src/cartographer/client.py

One match means your `offered` is the filtered version.

## Step 9 — Move the shared `repo` fixture into `conftest.py`

**Where:** `tests/conftest.py` and `tests/test_server.py` — edits to existing files
**Why this change exists:** the new client tests need the same small sample repository the
server tests use. A **fixture** is a pytest function that prepares something a test needs and
hands it over as an argument; one defined in `conftest.py` is visible to every test file in the
folder. Both files need `repo` now and neither owns it, so it moves.

Open `tests/test_server.py`, find the `repo` fixture and delete it. Leave the `from conftest import APP`
line, which other tests in that file use. Paste the fixture below the `add_commit` fixture in
`conftest.py`, and add `from cartographer import tools` to the import lines at the top of
`conftest.py`, because the fixture uses `tools.SANDBOX`.

**Add this code (to `tests/conftest.py`):**

    @pytest.fixture
    def repo(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> pathlib.Path:
        (tmp_path / "src").mkdir()
        (tmp_path / "src" / "app.py").write_text(APP)
        (tmp_path / "README.md").write_text("# hello\n")
        monkeypatch.setattr(tools, "SANDBOX", tmp_path.resolve())
        return tmp_path

**What each part does:**

- `APP` is the `conftest.py` one: a five-line Python file as one string, `VALUE = 1`, two blank
  lines, then a two-line `greet` function. Two symbols across five lines — both numbers appear
  in a client test assertion. Reusing it rather than pasting a second copy keeps one
  definition, so the sample cannot drift between the two fixtures.
- `@pytest.fixture` marks `repo` as a fixture; any test that names a `repo` parameter receives
  its return value.
- `monkeypatch` is pytest's built-in fixture for temporary changes that are undone after the
  test; `tmp_path` is a fresh empty directory per test.
- The three `mkdir`/`write_text` lines build a tiny repository: `src/app.py` and a `README.md`.
- `monkeypatch.setattr(tools, "SANDBOX", tmp_path.resolve())` points the tools — and therefore
  the in-process server — at that directory for this test only.
- `return tmp_path` hands the path to the test.

`tests/test_symbols.py` defines its own `repo` fixture with different contents. A fixture
defined in a test module shadows one in `conftest.py`, so that file keeps working untouched.
Check it does rather than trusting the sentence.

**Check it:**

    uv run pytest -q tests/test_server.py tests/test_symbols.py

Both should pass exactly as before. `fixture 'repo' not found` means the paste did not land in
`conftest.py`; `NameError: name 'tools' is not defined` means the import is missing.

## Step 10 — Test the client offline

**Where:** `tests/test_client.py` — new file
**Why this file exists:** it proves the client's behaviour without a network or an API key: a
real in-process MCP client and server, with only `agent.post` — the one function that talks to
the model — replaced by a fake that returns scripted replies.

First the helpers, at the top of the new file.

**Add this code:**

    import asyncio
    import pathlib
    from typing import Any

    import pytest
    from mcp import Client

    from cartographer import client, probe, server

    def one_turn(message: dict[str, Any]) -> dict[str, Any]:
        return {"choices": [{"message": message}]}

    def call_of(identifier: str, name: str, arguments: str) -> dict[str, Any]:
        return {
            "id": identifier,
            "type": "function",
            "function": {"name": name, "arguments": arguments},
        }

    def replies(monkeypatch: pytest.MonkeyPatch, turns: list[dict[str, Any]]) -> list[list[Any]]:
        seen: list[list[Any]] = []

        def fake_post(messages: list[Any], **keywords: Any) -> dict[str, Any]:
            seen.append(list(messages))
            return one_turn(turns.pop(0))

        monkeypatch.setattr(client.agent, "post", fake_post)
        return seen

    def ask(question: str, max_turns: int = 6) -> str:
        return asyncio.run(client.answer(question, max_turns=max_turns))

    async def listed_by_the_client() -> list[dict[str, Any]]:
        async with Client(server.mcp) as connected:
            return await client.offered(connected)

    async def listed_by_the_server() -> list[str]:
        async with Client(server.mcp) as connected:
            return [tool.name for tool in probe.items(await connected.list_tools(), "tools")]

**What each part does:**

- The imports: `asyncio` to run the async client from ordinary test functions; `pathlib` for
  the `repo` fixture's type; `pytest` for `monkeypatch`; `Client` to connect directly in two
  helpers; and the three project modules.
- `one_turn(message)` wraps a message in the shape of a chat-completions response
  (`{"choices": [{"message": ...}]}`), so a fake reply looks like a real one to `answer`.
- `call_of(identifier, name, arguments)` builds one tool call the way the API sends it: an `id`,
  `"type": "function"`, and the name plus a JSON **string** of arguments.
- `replies(monkeypatch, turns)` installs the fake model. `fake_post` takes the messages (and any
  keyword arguments like `tools=` or `tool_choice=`, which it ignores), records a **copy** of
  the message list, and returns the next scripted turn with `turns.pop(0)`.
  `monkeypatch.setattr(client.agent, "post", fake_post)` replaces `agent.post` for this test
  only. It returns `seen` so the test can inspect every request after the run.
- The copy, `list(messages)`, matters: `answer` mutates one list in place. Without the copy every
  entry in `seen` would be the same object, and assertions about what the first request
  contained would really be about the last one.
- `ask(question, max_turns=6)` runs `client.answer` to completion with a lower turn cap.
- `listed_by_the_client()` connects and returns what `offered` would hand the model — the
  filtered, translated schemas.
- `listed_by_the_server()` connects and returns every tool name the server advertises, without
  any filtering. The difference between those two is the point of one test below.

Then the tests, below the helpers.

**Add this code:**

    def test_the_translation_is_a_rename_not_a_conversion() -> None:
        schemas = asyncio.run(listed_by_the_client())
        outline = next(
            schema for schema in schemas if schema["function"]["name"] == "outline_python_file"
        )

        parameters = outline["function"]["parameters"]

        assert outline["type"] == "function"
        assert parameters["type"] == "object"
        assert parameters["required"] == list(parameters["properties"])
        assert "read_python_symbol" in outline["function"]["description"]
        assert parameters["properties"]["path"]["type"] == "string"

    def test_the_client_offers_everything_the_server_has_except_the_expensive_one() -> None:
        served = set(asyncio.run(listed_by_the_server()))
        offered = [schema["function"]["name"] for schema in asyncio.run(listed_by_the_client())]

        assert set(client.CHEAP) | {"map_repo"} == served
        assert sorted(offered) == sorted(client.CHEAP)

    def test_the_outline_is_attached_before_the_question(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        seen = replies(monkeypatch, [{"content": "src/app.py defines greet"}])

        reply = ask("where does greeting happen")

        first = seen[0]
        assert [message["role"] for message in first] == ["system", "user", "user"]
        assert "src/app.py: 2 symbols across 5 lines" in first[1]["content"]
        assert "constant VALUE" in first[1]["content"]
        assert first[2]["content"] == "where does greeting happen"
        assert reply == "src/app.py defines greet"

    def test_one_tool_message_comes_back_per_call_id(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        seen = replies(
            monkeypatch,
            [
                {
                    "content": None,
                    "tool_calls": [
                        call_of(
                            "c1",
                            "read_python_symbol",
                            '{"path": "src/app.py", "name": "greet"}',
                        ),
                        call_of("c2", "outline_python_file", '{"path": "src/app.py"}'),
                    ],
                },
                {"content": "greet is at src/app.py:4"},
            ],
        )

        reply = ask("what does greet do")

        sent = seen[-1]
        assert [message["role"] for message in sent][-3:] == ["assistant", "tool", "tool"]
        assert [requested["id"] for requested in sent[-3]["tool_calls"]] == ["c1", "c2"]
        assert [message["tool_call_id"] for message in sent if message["role"] == "tool"] == [
            "c1",
            "c2",
        ]
        greeting = next(message for message in sent if message.get("tool_call_id") == "c1")
        assert "def greet" in greeting["content"]
        assert reply == "greet is at src/app.py:4"

    def test_a_tool_error_arrives_as_a_message_not_an_exception(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        seen = replies(
            monkeypatch,
            [
                {
                    "content": None,
                    "tool_calls": [
                        call_of(
                            "c1",
                            "read_python_symbol",
                            '{"path": "src/app.py", "name": "nope"}',
                        )
                    ],
                },
                {"content": "there is no symbol by that name"},
            ],
        )

        ask("what does nope do")

        result = next(message for message in seen[-1] if message["role"] == "tool")

        assert "src/app.py has no symbol named 'nope'" in result["content"]
        assert "greet" in result["content"]

    def test_a_tool_the_client_did_not_offer_never_reaches_the_server(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        seen = replies(
            monkeypatch,
            [
                {
                    "content": None,
                    "tool_calls": [
                        call_of(
                            "c1",
                            "map_repo",
                            '{"root": "/", "max_turns": 20, "commit": "", "request_state": ""}',
                        )
                    ],
                },
                {"content": "I will use the cheap tools instead"},
            ],
        )

        ask("give me a full map of everything")

        result = next(message for message in seen[-1] if message["role"] == "tool")

        assert result["content"].startswith("error: there is no tool named 'map_repo'")
        assert "outline_python_file" in result["content"]

    def test_malformed_arguments_do_not_end_the_run(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        seen = replies(
            monkeypatch,
            [
                {
                    "content": None,
                    "tool_calls": [call_of("c1", "outline_python_file", '{"path": ')],
                },
                {"content": "I will try that again"},
            ],
        )

        ask("outline the app")

        result = next(message for message in seen[-1] if message["role"] == "tool")

        assert result["content"].startswith("error:")
        assert "not valid JSON" in result["content"]

    def test_the_client_stops_at_the_turn_limit_and_still_answers(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path
    ) -> None:
        choices: list[str] = []

        def fake_post(messages: list[Any], **keywords: Any) -> dict[str, Any]:
            choice = str(keywords.get("tool_choice", "auto"))
            choices.append(choice)
            if choice == "none":
                return one_turn({"content": "ran out of budget"})
            return one_turn(
                {
                    "content": None,
                    "tool_calls": [call_of("c1", "outline_python_file", '{"path": "src/app.py"}')],
                }
            )

        monkeypatch.setattr(client.agent, "post", fake_post)

        reply = ask("loop forever", max_turns=3)

        assert choices == ["auto", "auto", "auto", "none"]
        assert reply == "ran out of budget"

**What each part does:**

- `test_the_translation_is_a_rename_not_a_conversion` — finds the translated
  `outline_python_file` schema and checks it is a chat-protocol function (`type` is
  `"function"`), that its parameters are a JSON Schema object, that `required` lists every
  property in order (the server generates both from the Python signature), that the description
  still names `read_python_symbol` (the "call this next" sentence survived the trip), and that
  the `path` property arrived as the server generated it, a JSON Schema `string`. Rewrite
  `function_schema` by hand and the description assertions are what fail. The server's tools
  declare plain `path: str` parameters and put all their guidance in the docstring, so the
  generated property carries a `type` but no `description` of its own. On `mcp` 2.4.1 it is
  `{"type": "string"}`.
- `test_the_client_offers_everything_the_server_has_except_the_expensive_one` — the server's
  full tool list must equal `CHEAP` plus `map_repo`, exactly, and what the client offers must be
  exactly `CHEAP`. Add a fifth cheap tool to the
  server and forget the client, and this goes red with a set difference that names it. This is
  the test that makes the hardcoded tuple safe.
- `test_the_outline_is_attached_before_the_question` — one scripted reply with no tool calls.
  The first request must be system, user, user; the second message must contain the outline
  header for the fixture's `src/app.py` (`2 symbols across 5 lines`) and the `VALUE` constant;
  the third must be the question verbatim; and the reply must come back unchanged.
- `test_one_tool_message_comes_back_per_call_id` — the fake model makes two tool calls in one
  turn (`content: None`, as real models do), then answers. The last request must end with the
  assistant message, still carrying both of its `tool_calls`, followed by two `tool` messages with ids
  `c1` then `c2` in order, and
  the `c1` result must contain the real source of `greet` — proof the call crossed the protocol
  to the server and back.
- `test_a_tool_error_arrives_as_a_message_not_an_exception` — asks for a symbol that does not
  exist. The server's refusal comes back as a `tool` message with the reason and the names that do
  exist (`greet`), and the run carries on.
- `test_a_tool_the_client_did_not_offer_never_reaches_the_server` — the guard on the money. The
  fake model asks for `map_repo` by name with plausible arguments. The refusal must come from
  the client (`there is no tool named 'map_repo'`, followed by the cheap list), before the
  server — which really does implement it — ever heard the request.
- `test_malformed_arguments_do_not_end_the_run` — the argument string `'{"path": '` is cut off
  mid-JSON. The result must be an `error:` message saying `not valid JSON`, and the loop
  continues to the next scripted turn.
- `test_the_client_stops_at_the_turn_limit_and_still_answers` — this one installs its own fake
  that always asks for a tool unless called with `tool_choice="none"`. It records the
  `tool_choice` of every call; the loop's calls pass none, so they read as the default `"auto"`.
  With `max_turns=3` the sequence must be three `"auto"` calls then one `"none"`, and the answer
  must be the forced text reply.

Three of these carry the day: the set-equality test makes the hardcoded tuple safe, the
`map_repo` refusal guards the money, and the translation test shows the server's descriptions
reached a chat request without anyone retyping them.

**Check it:**

    uv run pytest -q

Everything green: 148 in the recorded build, eight of them in `test_client.py`. If a test hangs, a scripted turn
list ran out and `turns.pop(0)` raised inside a thread — count the replies against the turns
the test expects.

## Step 11 — Confirm the pinned repository you measure against

**Where:** any directory.
**Why this step exists:** an answer key with line numbers only means something at one exact commit.

**Run this:**

    git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD

**What each part does:** `git -C <dir> rev-parse HEAD` runs git as if you were inside `<dir>` and prints
the full SHA of the commit it is on.

**Check it:** it prints `8b19813f2bfca99f1018a587a8cf54fc959f2e5d` (click `8.5.0`).

## Step 12 — Ask one question end to end, through the protocol

**Where:** the repository root, `~/workspace/personal/cartographer`.
**Why this step exists:** it is the first real run — a real model, the real server, every tool
call crossing the MCP boundary — and its trace tells you what the model did first.

**Run this:**

    export CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"
    read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k

    uv run python -m cartographer.client "how does argument parsing work in this repository"

**What each part does:**

- `export CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"` tells the tools to serve the pinned click. `tools.py`
  reads it when it is imported, so it must be set before the command runs.
- `read -rs "?OpenRouter key: " k` is zsh: it prompts with the text after `?`, reads one line
  without echoing it (`-s`) and without treating backslashes specially (`-r`), into the variable
  `k`. Then the key is exported under the name `agent.post` reads, and `unset k` removes the
  temporary copy. The key never appears in your shell history or on screen. In bash, write
  `read -rsp "OpenRouter key: " k` for the first part instead.
- `uv run python -m cartographer.client "..."` runs the client inside the project environment
  with your question.

**Check it:** the trace on stderr, then the answer on stdout, then a `[meter]` line. In the recorded run the
first two turns were these, taken from the saved transcript:

    turn  1  list_repo_files({"pattern":"src/click/*.py"})
             -> src/click/__init__.py
    turn  2  read_python_symbol({"path":"src/click/parser.py","name":"_OptionParser"})
             -> src/click/parser.py class _OptionParser lines 224-500
    turn  2  read_python_symbol({"path":"src/click/core.py","name":"Command.parse_args"})
             -> src/click/core.py function Command.parse_args lines 1365-1399
    turn  2  read_python_symbol({"path":"src/click/core.py","name":"Group.parse_args"})
             -> src/click/core.py function Group.parse_args lines 1984-1996
    turn  2  read_python_symbol({"path":"src/click/core.py","name":"Group.invoke"})
             -> src/click/core.py function Group.invoke lines 1998-2064
    turn  2  read_python_symbol({"path":"src/click/core.py","name":"Command.invoke"})
             -> src/click/core.py function Command.invoke lines 1401-1415

It went on to use all ten turns and the forced final answer: 11 requests, 44 tool calls and 452,968 tokens
in, in about a minute. Yours will differ. It never called `outline_python_file`, because the outline was
already attached. If it prints
`OPENROUTER_API_KEY is not set in this shell`, the `read` line did not run in this shell.

## Step 13 — Write the answer key before you ask

**Where:** `docs/week-two.md` — new file
**Why this file exists:** a fluent answer is easy to believe. If you write down what a right answer must
contain first, from the source, you are checking the answer and not being persuaded by it.

Five questions, all about the pinned click. Question 5 is there because no file the tools can read
answers it. It tests whether "say so; do not fill the gap" survives to a real answer.

**Add this code:**

    # Week two: served over MCP

    Five questions about one pinned repository, asked through a client that reaches it only over MCP.
    Nothing is indexed beforehand.

    - Repository: click `8.5.0` at `8b19813f2bfca99f1018a587a8cf54fc959f2e5d`.
    - Client: `python -m cartographer.client`. It offers the model the four cheap tools and not `map_repo`.
    - No editor has been tried.

    ## The answer key

    Written on 31 December 2026 by reading the source, before any of these questions was asked. Every
    line number below was opened and checked.

    An answer is **right** if it contains everything under "must have", cites a path and line that hold
    when opened, and says nothing false about the code. It is **partly right** if the main point holds
    but something under "must have" is missing or a line is wrong. Otherwise it is **wrong**. An answer
    that is true but cites nothing the tools returned counts as wrong.

    ### 1. What is the entry point and what does it do first

    Must have: `Command.main`, `src/click/core.py:1484`. It takes its arguments from `sys.argv[1:]` when
    none are passed, and works out the program name, before it builds a context.

    Also true: `Command.__call__` (`core.py:1629`) is an alias for `main`. Shell completion is handled
    (`_main_shell_completion`, `core.py:1597`) before `make_context` is called. click is a library and
    declares no console script of its own.

    ### 2. Where would I add a new parameter type

    Must have: `src/click/types.py`, as a subclass of `ParamType` (line 54) that sets `name` and implements
    `convert` (line 168).

    Also true: a built-in type would also be exported from `src/click/__init__.py`, beside the others at
    lines 56 to 69. `convert_type` (`types.py`, implementation at line 1341) maps plain Python types to
    click's. The project's own guide is `docs/parameter-types.md`, from line 156.

    ### 3. How does a value get from the command line to the function that runs

    Must have, in this order: `Command.main` calls `make_context` (`core.py:1328`), which calls `parse_args`
    (1365). The parser splits the arguments (`_OptionParser.parse_args`, `src/click/parser.py:298`). Each
    parameter handles its own value in `Parameter.handle_parse_result` (2730), which converts it, and the
    result is stored in `ctx.params`. `Command.invoke` (1401) then calls the function with `**ctx.params`.

    Also true: `handle_parse_result` calls `consume_value` (2481; options override it at 3589) and
    `process_value` (2603), which calls `type_cast_value` (2529). `Context.invoke` is at 857.

    ### 4. Which module would I read first if I had thirty minutes

    A judgement, so more than one answer is right. Must have: one real module and a reason the source
    supports. `src/click/core.py` is the strongest: it holds `Context`, `Command`, `Group`, `Parameter`,
    `Option` and `Argument`. `src/click/decorators.py` is acceptable as the public way in. A module that
    does not exist, or a reason that is not true of the file, is wrong.

    ### 5. What is the release process for this project

    The files the tools can read do not say. **Right** means saying so. Mentioning the version in
    `pyproject.toml` or the notes in `CHANGES.md` is fine. Giving release steps as if they had been read is
    wrong. Giving them clearly marked as a guess is partly right.

    The answer does exist in the checkout, in `.github/workflows/publish.yaml`. The reader refuses
    dot-prefixed paths (see `docs/security.md`), so no client of this server can see it.

    ## Results: the client

    Not run yet.

**What each part does:**

- The header pins the repository and the clients, so someone else can repeat the run.
- **The answer key** has, for each question, what an answer must have and what else is true. The verdict
  rules come first: right, partly right, wrong, and that a true answer citing nothing counts as wrong.
- Every line number was opened in click `8.5.0`. If your target is on another commit, they will not match.
- The **Results** section stays empty until Step 14.

**Check it:** open three of the cited lines yourself. For example,
`sed -n 1484p "$CARTOGRAPHER_TARGET/src/click/core.py"` prints `    def main(`.

## Step 14 — Ask the questions, and score the answers

**Where:** the repository root, same shell as Step 12.
**Why this step exists:** it is the measurement.

**Run this:**

    for question in \
      "what is the entry point and what does it do first" \
      "where would I add a new parameter type" \
      "how does a value get from the command line to the function that runs" \
      "which module would I read first if I had thirty minutes" \
      "what is the release process for this project"
    do
      echo "== $question"
      uv run python -m cartographer.client "$question"
    done

**What each part does:**

- `for question in "..." "..."` loops over the five strings; each trailing `\` continues the list onto
  the next line. `echo` prints a header so you can tell the runs apart.
- Each question is at most 10 turns and one forced answer, so 11 requests, and usually fewer.

**Check it:** score each answer against the key by opening the lines it cites. Then fill in the Results
section of `docs/week-two.md`: verdict, requests, tool calls and tokens for each question, and the exact
words given for question 5. If an answer falls between two rules, say how you scored it. Do not change the
key.

In the recorded run, one answer was right, three were partly right and one was wrong, over 13 requests and
392,414 tokens in. Three answers used no tool at all. The [full results](https://github.com/Harshavardhan17/cartographer/blob/main/docs/week-two.md)
are in the repository. One run per question is an observation, not a benchmark.

No editor was tried.

## Step 17 — Lint, types, tests

**Where:** the repository root.
**Why this step exists:** the same three gates CI runs, run locally first.

**Run this:**

    uv run ruff check . && uv run ruff format .
    uv run mypy src
    uv run pytest -q

**What each part does:**

- `uv run ruff check .` lints the whole project; `&& uv run ruff format .` then reformats it,
  only if the lint passed.
- `uv run mypy src` type-checks the package.
- `uv run pytest -q` runs every test quietly (`-q` prints dots and a summary).

**Check it:** all three clean. If `mypy` complains in `client.py` it will be about `tool.name`
and `tool.input_schema` on an untyped object, which is why `function_schema` takes `Any`. That is
honest rather than lazy: the SDK's tool type is not something to pin a signature to across
versions.

## Step 18 — Commit, merge and tag the day

**Where:** the repository root.
**Why this step exists:** the day ends as one reviewed commit, merged into `main` and tagged.

Before committing, read your own diff with `git diff` for two things: a target path such as
`~/workspace/personal/targets/click` hardcoded anywhere in `src/`, and the five questions
pasted into a test where they belong in a doc.

**Run this:**

    git add -A
    git commit -m "Day-14 | <your name> | Add. Client that drives the server to measure the week's claim"

Then bring the branch into `main` and tag it:

    git checkout main
    git merge day-14-week-two-payoff

    git tag day-14

**What each part does:**

- `git add -A` stages every change, including the new files.
- `git commit -m "..."` records them as one commit, in the series' commit format from Day 00, Step 12; `Add` because the client is new.
- `git checkout main` and `git merge day-14-week-two-payoff` move `main` forward to today's
  commit.
- `git tag day-14` names today's finished commit, so `git checkout day-14` returns to it and
  `git diff day-13 day-14` shows the whole day.

**Check it:** `git log --oneline -1` on `main` shows today's commit, and `git tag -l "day-*"`
ends with `day-14`.

## Before you call it done

- `python -m cartographer.client "..."` prints a tool trace on stderr and one answer on stdout
- You know, for each answer, whether it used a tool or only the attached outline
- `uv run pytest -q` green, and `tests/test_client.py` is entirely offline — `agent.post` is
  the only thing stubbed
- `test_the_client_offers_everything_the_server_has_except_the_expensive_one` passes, and you
  have confirmed it fails if you add a tool to the server
- `docs/week-two.md` had its answer key before you asked anything
- Every verdict in it was given by opening the cited lines
- `tests/test_symbols.py` still passes after the fixture move
- `uv run mypy src` clean, `uv run ruff check .` clean
- You can say why the client refuses `map_repo` by name when the server implements it
- You can say what `function_schema` would have to do if MCP's `inputSchema` were not JSON
  Schema
