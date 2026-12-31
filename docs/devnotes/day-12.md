# Day 12: How an MCP server asks you a question now that it cannot call you

Dev notes for this day's post: [read the post](https://harshakatkam.dev/mrtr-when-servers-ask-questions).
Step numbers follow the full build guide; steps only the repository owner needs, such as publishing to GitHub, are left out. New here? Start with [how to use these notes](README.md).

---

**Today's build:** the server asks which revision, and cannot call you to find out

Today `map_repo` stops guessing which snapshot of a repository it is describing. It asks. Since
the 2026-07-28 revision a server cannot send a request to a client, so "asking" means
returning early with a question and a sealed blob, and being re-entered with the answer.

Two new modules, both small and both pure: one that seals and verifies cross-request state,
one that reads revisions out of a git checkout. The interesting work is the sealing, because
the spec is explicit that the blob you hand a client comes back as attacker-controlled input.

Time: about two and a half hours.

## Where you are starting from

`~/workspace/personal/cartographer` on `main`, from yesterday:

- `src/cartographer/server.py` — `mcp`, `attempt`, `source_paths`, `rendered_map`, the four
  cheap tools (`list_repo_files`, `outline_python_file`, `read_python_symbol`,
  `read_repo_file`), `map_repo(root, max_turns)`, two resources
  (`cartographer://index`, `cartographer://outline`), the `repo://{path}` template, the
  `explain_symbol` and `onboarding_questions` prompts, `main`. Constants `INDEX_URI`,
  `OUTLINE_URI`, `MAX_INDEXED`, `MAX_OUTLINED`, `MAX_TURNS`, `MAPPING`.
- `src/cartographer/mapper.py` — `TASK`, `evidence`, `synthesise`, `render`,
  `map_repo(root, max_turns=14)`, `main`.
- `src/cartographer/tools.py` — `SANDBOX`, `set_sandbox`, `resolve`, `list_files`,
  `read_file`, `outline`, `read_symbol`, `ToolError`, `PYTHON_SUFFIXES`.
- `src/cartographer/records.py`, `budget.py`, `probe.py`.
- `tests/test_server.py` — `rpc`, `advertised_tools`, `named`, `call`, `resources`,
  `templates`, `prompts`, `read`, `fetch_prompt`, the `repo` fixture, the `stub_mapper`
  fixture, `SAMPLE_MAP`, and everything week two has accumulated.
- `pyproject.toml` with a `[project.scripts]` entry for `cartographer-mcp`.
- `docs/mcp.md`, `docs/mcp-primitives.md`, `docs/tool-design.md`.

`map_repo` takes a path and maps whatever is on disk at that path. Nothing records which
commit that was, so two maps made at different times cannot be compared, and neither one says
why. Later measurements in this project depend on closing that.

The server cannot simply ask. Read the MRTR page before you start; it is short, and the
requirements list is the design:
https://modelcontextprotocol.io/specification/2026-07-28/basic/patterns/mrtr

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
| `src/cartographer/mrtr.py` | new | Seals the server's cross-request note into a signed string, and verifies it when it comes back. Also formats the question a tool returns. |
| `src/cartographer/revisions.py` | new | Talks to git: resolves a ref to a full commit sha, notices uncommitted changes, lists the revisions a person can choose from. |
| `src/cartographer/server.py` | edited | `map_repo` gains `commit` and `request_state`, asks first, verifies on the retry, and stamps the map with the commit. |
| `tests/conftest.py` | new | Shared pytest fixtures: a real throwaway git repository, and a helper that adds a commit to it. |
| `tests/test_mrtr.py` | new | Offline tests for sealing, tampering, expiry and request binding. |
| `tests/test_server.py` | edited | `map_repo` tests rewritten for the round trip, plus five tests for the refusals. |
| `tests/test_revisions.py` | new | Tests that run real git against the fixture repository. |
| `docs/mrtr.md` | new | What the spec says, what cartographer implements and at which layer, and how the state is protected. |

## Commands and tools today

| Command | What it does |
|---|---|
| `echo "$CARTOGRAPHER_TARGET"` | Prints the path of the pinned click checkout. |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Prints the commit the target is on; it must be click `8.5.0`'s. |
| `uv run python -c "..."` | Runs a short Python check inside the project's environment: the SDK version, one function from `mrtr.py` or `revisions.py`, or a round trip through an in-memory client. |
| `git checkout main` | Switches to the main branch, where yesterday's work was merged. |
| `git checkout -b day-12-server-asks` | Creates today's branch and switches to it. |
| `git branch --show-current` | Prints the branch you are on. |
| `uv run ruff check tests/test_server.py` | Lints one file, to catch a missing import before the tests run. |
| `uv run pytest -q tests/test_mrtr.py` | Runs only the sealing tests, quietly. |
| `uv run pytest -q tests/test_server.py` | Runs only the server tests, quietly. |
| `uv run pytest -q` | Runs the whole test suite, quietly. |
| `CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET" uv run mcp dev src/cartographer/server.py` | Optional. Opens the MCP Inspector against a server that serves click, so you can do the round trip by hand. |
| `uv run ruff check . && uv run ruff format .` | Lints the project, then reformats it if the lint passed. |
| `uv run mypy src` | Type-checks the package in strict mode. |
| `git add -A` | Stages every change, new files included. |
| `git commit -m "..."` | Records the staged changes as one commit. |
| `git merge day-12-server-asks` | Brings today's branch into `main`. |
| `git tag day-12` | Names today's finished commit so you can return to it. |
| `git log --oneline -1` | Shows the newest commit in one line. |
| `git tag -l "day-*"` | Lists the day tags, to confirm today's is there. |
| `git status` | Shows changed or untracked files; after the commit it should report a clean tree. |

New tools today: none

## Words you will meet today

- **Client and server.** In MCP (the Model Context Protocol), the *client* is the program the
  person talks to — an editor or a chat app — and the *server* is the program that offers
  tools, like cartographer's `server.py`. The client sends requests; the server answers them.
- **JSON-RPC.** The message format MCP uses. Every request is a small JSON object with a
  `method` (what to do), `params` (the inputs) and an `id` (a number the client picks so it
  can match the answer to the question).
- **Stateless.** Since the 2026-07-28 revision, the server is not allowed to remember anything
  about a client between requests. Each request has to carry everything the server needs.
- **MRTR (Multi Round-Trip Requests).** The pattern that replaces the server calling the
  client. The server *answers* with "I need more input", the request ends, and the client
  sends the original request again with the answers attached.
- **`requestState`.** An opaque string the server puts in that "I need more input" answer.
  The client must hand it back unchanged on the retry. It is the server's note to itself.
- **HMAC.** A keyed checksum. The server computes it from the note plus a secret key only it
  knows; if anyone changes one byte of the note, the checksum no longer matches. It proves
  the note was not edited. It does not hide what the note says.

## What the protocol says, in the order it matters

1. Server-initiated requests are gone. "Servers **MUST** send server-to-client requests
   (such as `roots/list`, `sampling/createMessage`, or `elicitation/create`) using the MRTR
   pattern. The previous pattern of server-initiated requests is no longer supported. This is
   a breaking change."
2. Instead the server returns an `InputRequiredResult` — `resultType: "input_required"` —
   carrying an optional `inputRequests` map and an optional opaque `requestState` string.
   At least one of the two **MUST** be present.
3. The client gathers the answers and **retries the original request** with `inputResponses`
   and, if it was given one, the exact `requestState`. The JSON-RPC `id` **MUST** differ
   between the initial request and the retry.
4. Only `tools/call`, `resources/read` and `prompts/get` may answer this way. Anything else
   **MUST NOT**.
5. "If a client request contains a `requestState` field, servers **MUST** treat
   `requestState` as an attacker-controlled input." If it influences authorization, resource
   access or business logic, integrity **MUST** be protected — HMAC or AEAD — and state that
   fails verification **MUST** be rejected.
6. To bound replay, servers **SHOULD** put the authenticated principal, a short expiry, and
   an identifier for the originating request ("the method name and a digest of its salient
   parameters") *inside* the integrity-protected payload, and verify each on receipt.
7. Servers **MUST NOT** assume a client will fulfil the requests or retry at all.

Point 7 is the one that decides the code. A question is not a suspended operation. It is a
result, the request that produced it is over, and the next request may never come.

## The layer this server implements it at, and why to check yours

There are two ways to build this, and today builds the second.

**The protocol's own.** The tool returns an `InputRequiredResult`, the client shows a form, and
the client retries. SDK 2.4.1 supports it: a small test tool returned one, and with a scripted
answer the round trip completed in process and over stdio. A server **MUST NOT** send a question
type the client has not declared support for, so this version still needs a fallback for clients
without forms.

**A handle in the tool's arguments.** `map_repo` returns the question as ordinary text, with a
sealed string, and takes the answer and that string back as arguments. The specification
describes this in its non-normative guidance on stateful tools: "from the wire's
perspective a handle is an ordinary string in a tool result and an ordinary argument to
subsequent tool calls." It works with any client, and you see every part of the sealing. Its cost
is that a text result can only ask the *model* to ask the person.
https://modelcontextprotocol.io/specification/2026-07-28/server/tools

Here is the whole round trip you are about to build, in plain steps:

1. The model calls `map_repo` with `commit=""` and `request_state=""`.
2. The server lists the revisions it could map, seals "HEAD was X when I listed these" into a
   signed string, and returns both as the tool result. That request is now over.
3. The model asks the person, then calls `map_repo` again with the same `root` and
   `max_turns`, `commit` set to the answer, and `request_state` set to the sealed string.
4. The server checks the seal, checks HEAD has not moved, maps the repository, and writes the
   commit sha at the bottom of the map.

## Step 1 — Find out what your installed SDK can return

**Where:** the repository root, `~/workspace/personal/cartographer` — a command only. It
only reads, so it is safe to run before you branch. You will paste its output into
`docs/mrtr.md` in Step 23.
**Why this step exists:** the wire behaviour described above was seen on one version of the `mcp`
package. Recording yours makes the notes in `docs/mrtr.md` checkable.

**Run this:**

    uv run python -c "
    from importlib.metadata import version
    print('mcp', version('mcp'))
    import mcp
    print(sorted(name for name in dir(mcp) if 'Input' in name or 'Elicit' in name))
    "

**What each part does:**

- `uv run python -c "..."` runs the quoted Python inside the project's virtual environment, so
  it sees the same `mcp` package the server uses. `-c` means "run this string as a program".
- `from importlib.metadata import version` imports the standard-library function that reads an
  installed package's version number.
- `print('mcp', version('mcp'))` prints the version, `mcp 2.4.1` in the recorded build.
- `import mcp` loads the package itself.
- The last line lists every public name the package exports (`dir(mcp)`), keeps only those
  containing `Input` or `Elicit` — the words in the spec's names for this feature — and sorts
  them so the output is stable.

**Check it:** the recorded build printed `mcp 2.4.1` and
`['InputRequiredRoundsExceededError', 'UrlElicitationRequiredError']`. The result type itself,
`InputRequiredResult`, lives in the separate `mcp_types` package that `mcp` installs. Today's code
does not import any of them.

## Step 2 — Make a branch for today

**Where:** the repository root, `~/workspace/personal/cartographer` — commands only.
**Why this step exists:** every day's work goes on its own branch and is merged the same day,
so the history has one readable diff per day.

**Run this:**

    cd ~/workspace/personal/cartographer
    git checkout main
    git checkout -b day-12-server-asks

**What each part does:**

- `cd ~/workspace/personal/cartographer` moves your shell into the project.
- `git checkout main` switches to the main branch, where yesterday's work was merged.
- `git checkout -b day-12-server-asks` creates a new branch with that name and switches to it.
  `-b` is the "create" flag.

**Check it:**

    git branch --show-current

It should print `day-12-server-asks`. If `git checkout main` refused because of local changes,
commit or stash yesterday's leftovers first; do not start today on top of uncommitted work.

## Step 3 — Start `mrtr.py`: imports, constants and where the key comes from

**Where:** `src/cartographer/mrtr.py` — new file.
**Why this file exists:** it holds everything about the sealed state and nothing else. Nothing
in it imports anything else from the project, which is why it is the easiest module in the
repo to test.

Create the file and put this at the top.

**Add this code:**

    import base64
    import hashlib
    import hmac
    import json
    import os
    import secrets
    import time

    SECRET_VARIABLE = "CARTOGRAPHER_STATE_SECRET"
    TTL_SECONDS = 300
    SIGNATURE_BYTES = 32

    PROCESS_SECRET = secrets.token_bytes(32)

    class StateError(Exception):
        pass

    def secret() -> bytes:
        shared = os.environ.get(SECRET_VARIABLE)
        return shared.encode() if shared else PROCESS_SECRET

**What each part does:**

- The seven imports are all standard library. `base64` turns bytes into text that is safe to
  paste; `hashlib` provides SHA-256; `hmac` computes the keyed checksum; `json` serialises the
  note; `os` reads environment variables; `secrets` makes cryptographically strong random
  bytes; `time` reads the clock for expiry.
- `SECRET_VARIABLE` is the *name* of an environment variable, kept in one constant so the code
  and the tests spell it the same way.
- `TTL_SECONDS = 300` is the time-to-live: a sealed string is valid for five minutes. That is
  long enough for a person to decide, and short enough that a leaked string goes stale fast.
- `SIGNATURE_BYTES = 32` is the length of a SHA-256 HMAC. `unseal` uses it to split the
  checksum off the front of the decoded string.
- `PROCESS_SECRET = secrets.token_bytes(32)` makes a random 32-byte key once, when the module
  is first imported, and keeps it only in memory. On stdio — where the editor launches one
  server process and talks to it over standard input and output — that is the right default
  and there is nothing to configure: one process is the whole server, and state issued by a
  previous process *should* be rejected, because the five-minute window it was issued under
  is long gone.
- `class StateError(Exception): pass` is a dedicated error type, so `server.py` can catch
  "the state was bad" without also catching unrelated bugs.
- `secret()` returns the key to sign with. If `CARTOGRAPHER_STATE_SECRET` is set, its text
  (encoded to bytes) is the key; otherwise the per-process key is. The variable exists for the
  day this runs as more than one copy (a *replica*) behind Streamable HTTP, MCP's network
  transport, where state minted by one copy has to verify on another. That is the entire
  reason the spec keeps state on the wire instead of in the server. It is a function rather
  than a constant so a test can set the variable after import and have it take effect.

**Check it:**

    uv run python -c "from cartographer import mrtr; print(len(mrtr.secret()))"

It prints `32`. An `ImportError` means the file is not at `src/cartographer/mrtr.py`.

## Step 4 — Add `request_digest`, the identity of a call

**Where:** `src/cartographer/mrtr.py` — edit. Add this below the `secret` function.
**Why this change exists:** it is point 6's "the method name and a digest of its salient
parameters". The sealed state carries this digest, so state minted for one call cannot be
presented on a different one.

**Add this code:**

    def request_digest(method: str, arguments: dict[str, object]) -> str:
        canonical = json.dumps([method, arguments], sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode()).hexdigest()

**What each part does:**

- The signature takes the tool name and the arguments that define "the same request", and
  returns a string.
- `json.dumps([method, arguments], ...)` turns them into one canonical JSON string.
  `sort_keys=True` is load-bearing: without it the digest depends on the order a dictionary
  happened to be built in, and a retry that is identical in every way that matters fails
  verification. `separators=(",", ":")` drops the spaces JSON normally adds, so formatting can
  never vary either.
- `hashlib.sha256(canonical.encode()).hexdigest()` hashes those bytes and returns 64 hex
  characters. A digest is a fingerprint: the same input always gives the same output, and any
  change gives a completely different one.

**Check it:**

    uv run python -c "from cartographer import mrtr; print(mrtr.request_digest('m', {'b': 1, 'a': 2}) == mrtr.request_digest('m', {'a': 2, 'b': 1}))"

It prints `True`: argument order does not matter.

## Step 5 — Add `seal`, which signs the note

**Where:** `src/cartographer/mrtr.py` — edit. Add this below `request_digest`.
**Why this change exists:** it produces the `requestState` string — the server's note to
itself, with the expiry and the request identity inside the signed part.

**Add this code:**

    def seal(payload: dict[str, object], *, request: str, now: float | None = None) -> str:
        issued = time.time() if now is None else now
        body = json.dumps(
            {"payload": payload, "request": request, "expires": issued + TTL_SECONDS},
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
        signature = hmac.new(secret(), body, hashlib.sha256).digest()
        return base64.urlsafe_b64encode(signature + body).decode()

**What each part does:**

- `payload` is whatever the server wants back later — today, `{"head": <sha>}`. The `*` makes
  `request` and `now` keyword-only, so a call site always reads `request=...` and cannot mix
  up the two strings by position.
- `issued = time.time() if now is None else now` uses the real clock unless a test passes a
  time in. `now` is a parameter rather than a call to `time.time()` inside the body, so expiry
  is testable without sleeping or patching the clock.
- `body = json.dumps({...}).encode()` builds the envelope: the payload, the request digest
  from Step 4, and an absolute expiry time. These are *inside* what gets signed, not beside
  it — which is the shape the spec asks for. An expiry sitting outside the signature is one
  the client could rewrite. The same `sort_keys` and `separators` make the bytes
  deterministic; `.encode()` turns the text into bytes for hashing.
- `hmac.new(secret(), body, hashlib.sha256).digest()` computes the 32-byte HMAC of the body
  with the server's key.
- `base64.urlsafe_b64encode(signature + body).decode()` glues checksum and body together and
  turns the bytes into plain text. The URL-safe alphabet uses `-` and `_` instead of `+` and
  `/`, so the string survives being pasted into JSON, a URL or a chat.

**Check it:**

    uv run python -c "from cartographer import mrtr; print(mrtr.seal({'head': 'abc'}, request='r')[:40])"

You see 40 characters of base64 text. Run it twice and the output differs, because the expiry
time changed.

## Step 6 — Add `unseal`, which refuses anything it did not make

**Where:** `src/cartographer/mrtr.py` — edit. Add this below `seal`.
**Why this change exists:** the spec requires `requestState` to be treated as
attacker-controlled. This is the function that turns an untrusted string back into a payload,
or refuses.

**Add this code:**

    def unseal(state: str, *, request: str, now: float | None = None) -> dict[str, object]:
        if not state:
            raise StateError(
                "this call answered the question without echoing request_state, so the "
                "answer cannot be trusted; call again with an empty request_state to start over"
            )
        try:
            raw = base64.urlsafe_b64decode(state)
        except ValueError:
            raise StateError("request state is not decodable and was rejected") from None
        signature, body = raw[:SIGNATURE_BYTES], raw[SIGNATURE_BYTES:]
        expected = hmac.new(secret(), body, hashlib.sha256).digest()
        if not hmac.compare_digest(signature, expected):
            raise StateError("request state failed its signature check and was rejected")
        envelope = json.loads(body)
        if envelope["request"] != request:
            raise StateError(
                "request state was issued for a different request; call again with an "
                "empty request_state to start over"
            )
        if (time.time() if now is None else now) > envelope["expires"]:
            raise StateError("request state expired; call again with an empty request_state")
        payload: dict[str, object] = envelope["payload"]
        return payload

**What each part does:**

- `if not state:` — an empty string means the caller sent an answer but no state. That answer
  cannot be tied to any question the server asked, so it is refused first.
- The `try` block decodes the base64. Malformed input raises `ValueError` (the decoder's
  `binascii.Error` is a subclass of it), which becomes a `StateError`. `from None` hides the
  low-level traceback, because the caller only needs to know the state was rejected.
- `signature, body = raw[:SIGNATURE_BYTES], raw[SIGNATURE_BYTES:]` splits the first 32 bytes
  (the checksum) from the rest (the JSON envelope) — the reverse of `signature + body` in
  `seal`.
- `expected = hmac.new(...)` recomputes what the checksum *should* be for that body.
- `hmac.compare_digest(signature, expected)` compares them in constant time. Plain `==` stops
  at the first differing byte, and how long it takes can leak how many bytes were right; a
  signature check is the one comparison where that timing side channel matters.
- The signature is checked **before** anything reads the body, so `json.loads` never sees bytes
  the server did not produce. Only then does `envelope = json.loads(body)` parse it.
- `envelope["request"] != request` — the state was minted for a call with different arguments.
  This is the spec's request binding.
- The expiry check compares the current time (or the test's `now`) against the signed
  `expires`.
- `payload: dict[str, object] = envelope["payload"]` gives `mypy` a declared type for a value
  that `json.loads` returns as `Any`, then returns it.

Four rejections, and the order they are in is the order that keeps them meaningful. Most
messages tell the caller how to start over, because the caller is a model.

**Check it:**

    uv run python -c "from cartographer import mrtr; s = mrtr.seal({'head': 'abc'}, request='r'); print(mrtr.unseal(s, request='r'))"

It prints `{'head': 'abc'}`. Change the last `request='r'` to `request='x'` and it raises
`StateError: request state was issued for a different request...`.

## Step 7 — Add `input_required`, the question the tool returns

**Where:** `src/cartographer/mrtr.py` — edit. Add this below `unseal`, at the end of the file.
**Why this change exists:** at the tool layer, the question is a text result. This function
formats it so the model knows exactly what to send back, with the sealed state on the last
line where a program can find it.

**Add this code:**

    def input_required(question: str, options: list[str], state: str) -> str:
        listed = "\n".join(f"  {option}" for option in options)
        return (
            f"input required: {question}\n\n{listed}\n\n"
            f"Ask the person which one, then call this tool again with the same arguments, "
            f"commit set to their answer, and request_state set to exactly this string:\n"
            f"{state}"
        )

**What each part does:**

- `listed` indents each option by two spaces, one per line.
- The returned text starts with the fixed marker `input required:` (tests and models can
  recognise it), then the question, the options, an instruction naming both arguments, and
  finally the state string on a line of its own. Putting the state last means "the last line"
  is always the state — the tests rely on that.
- The adjacent `f"..."` strings inside the parentheses are joined by Python into one string.

"Ask the person" is the honest limit of doing this at the tool layer. A tool result can only
*ask the model to ask*; the model may paraphrase the options, pick one itself, or forget. An
`inputRequests` map carrying an `elicitation/create` request is how a server asks the client itself
to put a form in front of the person. That limitation goes into `docs/mrtr.md` rather than being
glossed over — and so does the rule that form-mode elicitation **MUST NOT** be used to request
passwords, API keys, tokens or payment credentials, which is why nothing on this server will
ever ask for a key that way.
https://modelcontextprotocol.io/specification/2026-07-28/client/elicitation

**Check it:**

    uv run python -c "from cartographer import mrtr; print(mrtr.input_required('which one', ['a', 'b'], 'STATE'))"

You see `input required: which one`, the two indented options, the instruction, and `STATE`
alone on the final line.

## Step 8 — Create `revisions.py`, which asks git

**Where:** `src/cartographer/revisions.py` — new file.
**Why this file exists:** the question is "which revision?", so something has to know what
revisions exist and turn a person's answer into one exact commit. Keeping every `git` call here
means `server.py` never builds a git command itself.

Create the file with this full content.

**Add this code:**

    import pathlib
    import subprocess

    class RevisionError(Exception):
        pass

    def git(root: pathlib.Path, *arguments: str) -> str:
        finished = subprocess.run(
            ("git", "-c", "core.fsmonitor=false", "-C", str(root), *arguments),
            capture_output=True,
            text=True,
            check=False,
        )
        if finished.returncode != 0:
            detail = finished.stderr.strip() or f"git {arguments[0]} failed in {root}"
            raise RevisionError(detail.splitlines()[-1])
        return finished.stdout.strip()

    def commit_for(root: pathlib.Path, ref: str) -> str:
        if not ref or ref.startswith("-"):
            raise RevisionError(f"{ref!r} is not a revision name")
        resolved = git(root, "rev-parse", "--verify", f"{ref}^{{commit}}")
        if len(resolved) not in (40, 64):
            raise RevisionError(f"{ref} did not resolve to a single commit")
        return resolved

    def dirty(root: pathlib.Path) -> bool:
        return bool(git(root, "status", "--porcelain"))

    def candidates(root: pathlib.Path, head: str) -> list[str]:
        warning = "  (uncommitted changes on disk, so a checkout would not match this)"
        listed = [f"HEAD {head[:12]}{warning if dirty(root) else ''}"]
        refs = git(
            root,
            "for-each-ref",
            "--count=5",
            "--sort=-creatordate",
            "--format=%(refname:short) %(if)%(*objectname)%(then)%(*objectname:short=12)"
            "%(else)%(objectname:short=12)%(end)",
            "refs/tags",
            "refs/heads",
        )
        listed.extend(refs.splitlines())
        return listed

**What each part does:**

- `RevisionError` is this module's own error type, so the server can turn any git failure into
  a readable refusal.
- `git(root, *arguments)` runs one git command and returns its output.
  - The command is a tuple, not a single string, so no shell is involved and nothing in an
    argument is interpreted as shell syntax. `-C root` tells git to act as if it had been started
    in that directory.
  - `-c core.fsmonitor=false` turns off one git setting for this command. A repository's own
    `.git/config` can name a program for `git status` to run. You are about to point this at code
    you did not write, so do not let it.
  - `capture_output=True` collects stdout and stderr instead of printing them — essential on a
    stdio server, where anything printed to stdout corrupts the protocol stream.
    `text=True` returns them as strings. `check=False` means a failing command does not raise
    `CalledProcessError`; the next lines handle failure themselves.
  - On a non-zero exit code it takes git's error text (or a fallback if git printed nothing)
    and raises `RevisionError` with only the **last** line, which is where git puts the
    useful part (`fatal: ...`).
  - On success it returns stdout with the trailing newline stripped.
- `commit_for(root, ref)` turns any ref — `HEAD`, a branch, a tag, a short sha — into one full
  commit sha.
  - `if not ref or ref.startswith("-")` refuses an empty answer and anything that starts with
    a dash before git ever sees it. The ref comes from a model, and git reads an argument
    starting with `-` as an option, not a name: `--output=...` is a flag to git, not a
    revision. Refusing it here is cheaper than reasoning about which options each git
    command accepts.
  - `rev-parse --verify` prints the object a name refers to, and fails if there is not exactly
    one. `f"{ref}^{{commit}}"` produces, for example, `HEAD^{commit}`: the doubled braces are
    how an f-string writes a literal `{` and `}`. The `^{commit}` suffix tells git "and it must
    be, or peel down to, a commit": an annotated tag is followed through to the commit it
    points at, and a name that resolves to a tree or a file is refused. A bare `rev-parse`
    would hand back whatever kind of object it found.
  - `len(resolved) not in (40, 64)` is a second check that the answer is one full commit id:
    40 hex characters for the usual SHA-1 repository, 64 for a repository created with
    git's SHA-256 object format. It is the belt to those braces.
- `dirty(root)` runs `git status --porcelain`, which prints one line per changed or untracked
  file in a stable, script-friendly format, and nothing when the tree is clean. `bool(...)` of
  a non-empty string is `True`.
- `candidates(root, head)` builds the list of options shown to the person.
  - The first line is always `HEAD` plus the first 12 characters of its sha, with a warning
    appended if the working tree is dirty.
  - `for-each-ref` lists refs. `--count=5` keeps five; `--sort=-creatordate` puts the newest first
    (the `-` means descending); `refs/tags refs/heads` limits it to tags and local branches.
    `creatordate` matters: an annotated tag, one with its own message, has no `committerdate`, so
    sorting by that pushes recent releases to the end. On click it offered `8.0.0a1` and hid
    `8.5.0`.
  - `--format=...` prints each as its short name and a 12-character sha. `%(*objectname)` is the
    commit an annotated tag points at, and is empty for anything else, so the `%(if)` prints the
    commit in both cases and never the id of the tag object.
  - `listed.extend(refs.splitlines())` adds one option per line.

`dirty` is the reason this question is worth asking at all. A map of `HEAD` when the working
tree has uncommitted changes is not a map of `HEAD` and is not a map of anything anybody can
check out later. Surfacing that in the candidate list means the person answering can see it
before they answer, which is the whole point of asking a person.

**Check it:**

    uv run python -c "import pathlib; from cartographer import revisions; r = pathlib.Path('.'); h = revisions.commit_for(r, 'HEAD'); print(h); print(revisions.candidates(r, h))"

Run from the project root, it prints your own repository's 40-character HEAD sha and a list
starting `HEAD <12 chars>` followed by your branches and tags. Because you have just created
two new files, the HEAD line carries the uncommitted-changes warning — that is correct.

## Step 9 — Import the two new modules in `server.py`

**Where:** `src/cartographer/server.py` — edit to an existing file.
**Why this change exists:** `map_repo` is about to call `mrtr` and `revisions`.

Open `server.py`.  Put the first line below in place of
the one that starts `from cartographer import`. Leave the `cartographer.budget` and
`cartographer.records` imports alone. Put `REFUSALS` directly below the `MAPPING = ...` line. Then
find `attempt` and change its `except` line to `except REFUSALS as error:`.

**Add this code:**

    from cartographer import mapper, mrtr, revisions, tools

    REFUSALS = (
        tools.ToolError,
        mrtr.StateError,
        revisions.RevisionError,
        InvalidReport,
        httpx.HTTPError,
    )

**What each part does:** the first line imports four project modules as module objects, in
alphabetical order. Importing the module (`mapper`) rather than a function from it (`map_repo`) is still
what lets the tests replace `mapper.map_repo` with a stub.

`REFUSALS` is the list of errors whose message is meant for the client: yesterday's three, plus
today's `StateError` and `RevisionError`. `attempt` catches exactly these, so a new kind of
refusal is one line here and not another `try` in a tool.

**Check it:**

    uv run python -c "from cartographer import server"

No output means it imported. An `ImportError` naming `mrtr` or `revisions` means one of the
two new files is misnamed.

## Step 10 — Give `rendered_map` a commit to record

**Where:** `src/cartographer/server.py` — edit. Find the function `rendered_map` and replace
the whole function with the version below.
**Why this change exists:** the map has to say which commit it describes, or two maps cannot be
compared.

**Add this code:**

    def rendered_map(root: pathlib.Path, max_turns: int, commit: str) -> str:
        with MAPPING:
            previous = tools.SANDBOX
            try:
                body = mapper.render(mapper.map_repo(root, max_turns=max_turns))
            finally:
                tools.set_sandbox(previous)
        return f"{body.rstrip()}\n\nMapped from {root} at {commit}\n"

**What each part does:**

- The new third parameter, `commit`, is the label the map is stamped with: the full sha, plus a
  note when the working tree had uncommitted changes (Step 11 builds it).
- `with MAPPING:` is unchanged from yesterday: the worker thread holds the lock for the whole
  map, so only one map repoints the sandbox at a time.
- `previous = tools.SANDBOX` remembers which directory the other tools are serving, because
  `mapper.map_repo` repoints it.
- Inside `try`, the mapper explores and `mapper.render` turns the result into markdown, now
  stored in `body` instead of returned immediately.
- `finally: tools.set_sandbox(previous)` puts the sandbox back whether the mapping succeeded or
  raised — unchanged from yesterday.
- The `return` strips trailing whitespace from the map and appends one provenance line:
  `Mapped from <path> at <sha>`. It goes at the end rather than the top so the map still
  starts with its own heading. Every eval this project runs later needs that line, and adding
  it after the fact means re-running everything.

**Check it:** nothing calls the new signature yet; Step 12 does. `uv run python -c "from
cartographer import server"` should still import cleanly.

## Step 11 — Add `mapped`, both halves of the round trip

**Where:** `src/cartographer/server.py` — edit. Add this new function directly below
`rendered_map`.
**Why this change exists:** it holds the decision "ask, or verify and map", separate from the
argument checking in the tool itself.

**Add this code:**

    def mapped(target: pathlib.Path, budget: int, request: str, commit: str, request_state: str) -> str:
        if not (target / ".git").exists():
            raise revisions.RevisionError(
                f"{target} is not a git checkout. cartographer pins every map to a commit, "
                f"so it maps git repositories only."
            )
        head = revisions.commit_for(target, "HEAD")
        if not commit:
            return mrtr.input_required(
                f"which revision of {target.name} should be mapped",
                revisions.candidates(target, head),
                mrtr.seal({"head": head}, request=request),
            )
        if mrtr.unseal(request_state, request=request)["head"] != head:
            raise mrtr.StateError(
                f"HEAD is now {head[:12]}, which is not what those revisions were listed "
                f"from; call again with an empty request_state"
            )
        sha = revisions.commit_for(target, commit)
        if sha != head:
            raise revisions.RevisionError(
                f"{commit} is {sha[:12]}, but the files on disk are HEAD {head[:12]}; "
                f"check that revision out first, or answer HEAD"
            )
        label = f"{sha} plus uncommitted changes" if revisions.dirty(target) else sha
        return rendered_map(target, budget, label)

**What each part does:**

- It is a plain `def`, because it runs git and then the mapper, and both block. `map_repo` runs it on
  a worker thread. Its parameters are the resolved directory, the clamped turn budget, the
  request digest, and the two strings the caller sent.
- `(target / ".git").exists()` checks this is a git checkout. `exists()`, not `is_dir()`,
  because in a git worktree or a submodule `.git` is a file. It is checked before `git` is
  ever run, so the refusal explains cartographer's rule rather than relaying git's
  `fatal: not a git repository`.
- `head = revisions.commit_for(target, "HEAD")` reads the current commit. It is computed on
  both the first call and the retry.
- `if not commit:` — the first call. It returns the question: the candidates, and a seal over
  `{"head": head}` bound to this request's digest. Returning is the whole point: the request
  ends here and nothing waits in memory.
- On the retry, `mrtr.unseal(...)` verifies the state (raising `StateError` if it is missing,
  edited, expired or for another request), and `["head"] != head` compares the HEAD the list
  was computed from with HEAD now.
- `raise mrtr.StateError(...)` if HEAD moved: the options the person chose from were a
  snapshot, and if the snapshot moved while they were choosing, their answer refers to a list
  that no longer exists. The failure it catches would otherwise produce a map of something
  the person did not choose. This is what the state is *for*.
- `sha = revisions.commit_for(target, commit)` turns the person's answer into a full sha (or
  raises `RevisionError` for an unknown ref).
- `if sha != head:` refuses an answer that names a revision the disk is not on. The mapper
  reads files from the working tree; it does not check anything out. A map of the files on
  disk stamped with some other commit would be a map labelled with the wrong snapshot, which
  is exactly the failure this whole day exists to prevent. The message says what to do:
  check that revision out, or answer `HEAD`.
- `label = ... if revisions.dirty(target) else sha` handles the other way a stamp can lie. If
  the working tree has uncommitted changes, the map describes HEAD *plus* those changes, so
  the stamp says so: `<sha> plus uncommitted changes`. The candidate list warned the person
  before they answered; the stamp keeps the warning on the map itself.
- `rendered_map(...)` runs the slow mapper. It takes yesterday's `MAPPING` lock itself, so only one
  map runs at a time.
- One small gap: the label is worked out before the map starts. A commit made while the map is
  running is not noticed.

**Check it:** exercised end to end by the tests in Steps 16-17. On its own, `uv run python -c
"from cartographer import server"` should still import.

## Step 12 — Replace the `map_repo` tool

**Where:** `src/cartographer/server.py` — edit. Find the function decorated with `@mcp.tool()`
named `map_repo` and replace the decorator, the function and its docstring with the version
below.
**Why this change exists:** the tool now takes the two new arguments, and its description —
which is all the model ever sees of it — has to explain the two-call dance.

**Add this code:**

    @mcp.tool()
    async def map_repo(root: str, max_turns: int, commit: str, request_state: str) -> str:
        """Explore a repository from scratch and return a full onboarding map: entry points,
        the symbols that carry the weight, how data moves, where a first change would go, and
        the evidence behind each claim. Takes an absolute path to a git checkout on this
        machine and a turn budget between 1 and 20 - higher values are clamped. Pass commit
        and request_state as empty strings on the first call: the server replies with the
        revisions it can map and a request_state string, and you call it again with the
        person's answer in commit and that string copied verbatim into request_state. commit
        takes one ref or sha, not the whole line the server printed. This is the expensive
        tool: it makes many model calls and takes a minute or more. For a question about one
        file or one symbol, use outline_python_file and read_python_symbol instead.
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
        request = mrtr.request_digest("map_repo", {"root": str(target), "max_turns": budget})
        return await asyncio.to_thread(attempt, mapped, target, budget, request, commit, request_state)

**What each part does:**

- `@mcp.tool()` registers the function as an MCP tool. The SDK builds the tool's input schema
  from the type hints (four parameters, all required because none has a default) and sends the
  docstring as the tool's description.
- The docstring is written for the model: what the tool returns, what `root` must be, the
  turn-budget range, then exact instructions for the two calls — empty strings first, then the
  answer in `commit` and the state "copied verbatim". "commit takes one ref or sha, not the
  whole line" heads off the most likely mistake, pasting `main abc123def456` as the answer.
  The last two sentences, kept from yesterday, steer narrow questions to the cheap tools.
- The `OPENROUTER_API_KEY` check is unchanged: a server launched by an editor may not
  receive your shell's variables, and an empty value counts as missing.
- `target = pathlib.Path(root).expanduser().resolve()` turns `~` into your home directory and
  makes the path absolute and canonical, so the same repository always produces the same
  string for the digest.
- `budget = min(max(max_turns, 1), MAX_TURNS)` clamps the model-supplied budget to 1-20.
- `request = mrtr.request_digest(...)` fingerprints this call by tool name, resolved root and
  **clamped** budget.
- `asyncio.to_thread(attempt, mapped, ...)` runs both halves on a worker thread, through the shared
  `attempt` helper. Any refusal listed in `REFUSALS` comes back as a result with the error flag set
  and a message to act on.

Three things in there are decisions, not plumbing.

**Both new parameters are required, with an empty string as the sentinel.** A *sentinel* is a
special value that means "nothing here". The invariant from the primitives day still holds —
every tool parameter is required, and there is a test asserting `required == list(properties)`
— and here it earns its keep. A defaulted `request_state` is one a model can silently omit, and
a silently omitted `request_state` on a retry means the server asks the same question forever
while the model gets more insistent. An empty string is a caller saying "I do not have one"; a
missing field is a caller saying nothing at all.

**The digest binds the clamped budget, not the requested one.** `budget` is computed before
`request_digest`, so a first call asking for 500 turns and a retry asking for 20 produce the
same digest and the state verifies. Digest the raw number instead and clamping silently
becomes a reason for state to fail.

**Refusals go through one place.** `mapped` raises, and `attempt` turns it into something the client
can read, exactly as for the other four tools.

**Check it:**

    uv run python -c "from cartographer import server; print('ok')"

It prints `ok`. The behaviour is checked by the tests in the next steps.

## Step 13 — Create `tests/conftest.py` with a real git repository

**Where:** `tests/conftest.py` — new file.
**Why this file exists:** pytest automatically loads `conftest.py` and makes its fixtures
available to every test file in the folder, with no import. Both `test_server.py` and
`test_revisions.py` need a git checkout, so the fixture lives here. The checkout is real,
because the point of `revisions.py` is that it talks to git and a stub would only assert that
the stub works.

**Add this code:**

    import pathlib
    import subprocess
    from collections.abc import Callable

    import pytest

    APP = 'VALUE = 1\n\n\ndef greet(name: str) -> str:\n    return f"hello {name}"\n'

    def git(root: pathlib.Path, *arguments: str) -> None:
        subprocess.run(("git", "-C", str(root), *arguments), check=True, capture_output=True)

    @pytest.fixture
    def checkout(tmp_path: pathlib.Path) -> pathlib.Path:
        root = tmp_path / "sample"
        (root / "src").mkdir(parents=True)
        (root / "src" / "app.py").write_text(APP)
        (root / "README.md").write_text("# hello\n")
        git(root, "init", "-q")
        git(root, "config", "user.email", "tests@example.invalid")
        git(root, "config", "user.name", "cartographer tests")
        git(root, "config", "commit.gpgsign", "false")
        git(root, "add", "-A")
        git(root, "commit", "-qm", "first commit")
        return root

    @pytest.fixture
    def add_commit(checkout: pathlib.Path) -> Callable[[str], None]:
        def make(name: str) -> None:
            (checkout / name).write_text("EXTRA = 2\n")
            git(checkout, "add", "-A")
            git(checkout, "commit", "-qm", f"add {name}")

        return make

**What each part does:**

- `APP` is the source of a tiny Python file: a constant and one function. Written as one string
  with `\n` escapes so the file content is exact.
- This `git` helper is a test-only cousin of the one in `revisions.py`. `check=True` makes a
  failing command raise immediately, which is what you want in setup code: a broken fixture
  should stop the test loudly. `capture_output=True` keeps git's chatter out of the test
  output.
- `checkout(tmp_path)` is a fixture. `tmp_path` is a fresh empty directory pytest creates for
  each test and deletes later.
  - It creates `sample/src/app.py` and `sample/README.md`. `mkdir(parents=True)` creates
    `sample` and `src` in one call.
  - `git init -q` makes it a repository (`-q` is quiet).
  - The three `git config` calls are per-repository and set explicitly so the suite does not
    depend on the machine it runs on. `example.invalid` is a domain reserved never to exist.
    `commit.gpgsign false` is the one people forget: a developer with global commit signing
    turned on gets a suite that hangs on a passphrase prompt, and a CI runner does not.
  - `git add -A` stages everything; `git commit -qm "first commit"` commits quietly with that
    message. The fixture returns the repository path.
- `add_commit` depends on `checkout` (pytest passes the same repository in) and returns a
  function. Calling `add_commit("extra.py")` inside a test writes a file and commits it — the
  way a test moves HEAD in the middle of a scenario.

**Check it:** fixtures do nothing until a test uses them. `uv run pytest -q` should still pass
everything that passed yesterday except the `map_repo` tests, which now fail for missing
arguments — Steps 15-17 fix those.

## Step 14 — Create `tests/test_mrtr.py`

**Where:** `tests/test_mrtr.py` — new file.
**Why this file exists:** it proves each of the spec's protections actually refuses what it
should. Every one of these runs in microseconds and none of them touches a disk.

**Add this code:**

    import secrets

    import pytest

    from cartographer import mrtr

    HEAD = "a" * 40
    REQUEST = mrtr.request_digest("map_repo", {"max_turns": 6, "root": "/tmp/click"})
    OTHER = mrtr.request_digest("map_repo", {"max_turns": 9, "root": "/tmp/click"})

    @pytest.fixture(autouse=True)
    def no_shared_secret(monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv(mrtr.SECRET_VARIABLE, raising=False)

    def test_the_digest_does_not_depend_on_argument_order() -> None:
        assert mrtr.request_digest("map_repo", {"root": "/tmp/click", "max_turns": 6}) == REQUEST

    def test_a_sealed_payload_comes_back_unchanged() -> None:
        state = mrtr.seal({"head": HEAD}, request=REQUEST)

        assert mrtr.unseal(state, request=REQUEST) == {"head": HEAD}

    def test_an_edited_state_string_is_rejected() -> None:
        state = mrtr.seal({"head": HEAD}, request=REQUEST)
        edited = ("B" if state[0] == "A" else "A") + state[1:]

        with pytest.raises(mrtr.StateError, match="signature"):
            mrtr.unseal(edited, request=REQUEST)

    def test_state_minted_by_another_process_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
        state = mrtr.seal({"head": HEAD}, request=REQUEST)
        monkeypatch.setattr(mrtr, "PROCESS_SECRET", secrets.token_bytes(32))

        with pytest.raises(mrtr.StateError, match="signature"):
            mrtr.unseal(state, request=REQUEST)

    def test_a_shared_secret_makes_state_portable(monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv(mrtr.SECRET_VARIABLE, "shared-between-replicas")
        state = mrtr.seal({"head": HEAD}, request=REQUEST)
        monkeypatch.setattr(mrtr, "PROCESS_SECRET", secrets.token_bytes(32))

        assert mrtr.unseal(state, request=REQUEST) == {"head": HEAD}

    def test_state_issued_for_a_different_request_is_rejected() -> None:
        state = mrtr.seal({"head": HEAD}, request=REQUEST)

        with pytest.raises(mrtr.StateError, match="different request"):
            mrtr.unseal(state, request=OTHER)

    def test_state_outside_its_window_is_rejected() -> None:
        state = mrtr.seal({"head": HEAD}, request=REQUEST, now=1000.0)

        with pytest.raises(mrtr.StateError, match="expired"):
            mrtr.unseal(state, request=REQUEST, now=1000.0 + mrtr.TTL_SECONDS + 1)

    def test_state_inside_its_window_is_accepted() -> None:
        state = mrtr.seal({"head": HEAD}, request=REQUEST, now=1000.0)

        assert mrtr.unseal(state, request=REQUEST, now=1000.0 + 1) == {"head": HEAD}

    def test_an_answer_carrying_no_state_at_all_is_rejected() -> None:
        with pytest.raises(mrtr.StateError, match="without echoing request_state"):
            mrtr.unseal("", request=REQUEST)

    def test_the_question_tells_the_caller_exactly_what_to_send_back() -> None:
        text = mrtr.input_required("which revision", ["HEAD abc123def456"], "SEALED")

        assert text.startswith("input required: which revision")
        assert "  HEAD abc123def456" in text
        assert text.endswith("SEALED")

**What each part does:**

- `HEAD = "a" * 40` is a fake 40-character sha; nothing here touches git.
- `REQUEST` and `OTHER` are two digests that differ only in `max_turns`. Note `REQUEST` is
  built with the keys in `max_turns, root` order — the first test rebuilds it in the opposite
  order.
- `no_shared_secret` is `autouse=True`, so it runs before every test in the file without being
  named. `monkeypatch.delenv(..., raising=False)` removes `CARTOGRAPHER_STATE_SECRET` if your
  shell happens to set it (and does nothing if not), so every test starts on the per-process
  key. `monkeypatch` undoes all its changes after each test.
- `test_the_digest_does_not_depend_on_argument_order` — the `sort_keys=True` guarantee.
- `test_a_sealed_payload_comes_back_unchanged` — the happy path: seal, unseal, same payload.
- `test_an_edited_state_string_is_rejected` swaps the first character between `A` and `B`. That
  is still valid base64 but changes the signature bytes, so the signature check fails.
  `pytest.raises(..., match="signature")` asserts both the error type and that its message
  contains "signature".
- `test_state_minted_by_another_process_is_rejected` seals, then replaces `PROCESS_SECRET` with
  a new random key — exactly what a server restart does — and expects rejection. It is what
  makes the process-key default honest.
- `test_a_shared_secret_makes_state_portable` is the same scenario with the environment variable
  set, and it verifies. It is the only thing in the repo that demonstrates why the variable
  exists; without it, someone deletes the two lines in `secret()` as dead code.
- `test_state_issued_for_a_different_request_is_rejected` — point 6 of the spec list. It stops
  a client presenting state minted for one call on a different one.
- The two window tests pass a fixed `now`: one second past the 300-second TTL is refused, one
  second after issue is accepted. No sleeping, no clock patching.
- `test_an_answer_carrying_no_state_at_all_is_rejected` — the empty-string case.
- `test_the_question_tells_the_caller_exactly_what_to_send_back` checks the prefix, an indented
  option, and that the state is the very end of the text.

**Check it:**

    uv run pytest -q tests/test_mrtr.py

Ten passed. A failure in `test_an_edited_state_string_is_rejected` with "not decodable" instead
of "signature" means the edit produced invalid base64 — check `seal` uses `urlsafe_b64encode`.

## Step 15 — Add two imports and two helpers to `tests/test_server.py`

**Where:** `tests/test_server.py` — edit to an existing file.
**Why this change exists:** every `map_repo` call in the file now needs four arguments, and the
retry needs the state pulled out of the question.

Put the `Callable` import among the standard-library imports, the `conftest` one below `import
pytest`, and use the `cartographer` line in place of the existing `from cartographer import agent,
probe, server, tools`. Then add the two helper
functions below `fetch_prompt` (the last of the existing helpers).

**Add this code:**

    from collections.abc import Callable

    from conftest import APP

    from cartographer import agent, probe, revisions, server, tools

    def ask(root: pathlib.Path, max_turns: int = 6) -> dict[str, Any]:
        return {"root": str(root), "max_turns": max_turns, "commit": "", "request_state": ""}

    def answered(root: pathlib.Path, max_turns: int = 6, commit: str = "HEAD") -> dict[str, Any]:
        question = probe.text_of(call("map_repo", ask(root, max_turns)))
        return ask(root, max_turns) | {"commit": commit, "request_state": question.splitlines()[-1]}

**What each part does:**

- `Callable` is the type hint for the `add_commit` fixture, which is a function.
- `revisions` is imported so tests can compute the real HEAD sha and compare.
- `from conftest import APP` reuses the sample file's text from Step 13. Delete the `APP = ...` line
  in this file, so the text exists once.
- `ask(root, max_turns=6)` builds the arguments for a first call: both new strings empty.
- `answered(root, ...)` makes the first call, takes the sealed state off the last line of the
  question, and returns the arguments for the retry. The `|` operator merges two dictionaries, the
  right side winning. The answer is scripted: a test stands where the person would be.

**Check it:** run `uv run ruff check tests/test_server.py`. It should report no undefined names. It
will report unused imports until Step 17 is done.

## Step 16 — Rewrite yesterday's `map_repo` tests for the round trip

**Where:** `tests/test_server.py` — edit. Delete everything from
`test_map_repo_warns_about_what_it_costs_and_names_the_cheap_alternative` down to, but not
including, `test_the_onboarding_prompt_routes_to_the_cheap_path_first`: nine tests. Put the eleven
below in their place.
**Why this change exists:** the old tests call `map_repo` with two arguments and expect a map
straight away; both are no longer true.

**Add this code:**

    def test_map_repo_warns_about_what_it_costs_and_names_what_it_needs_back() -> None:
        expensive = named("map_repo")

        assert "a minute or more" in expensive.description
        assert "read_python_symbol" in expensive.description
        assert "empty strings on the first call" in expensive.description
        assert sorted(expensive.input_schema["required"]) == [
            "commit",
            "max_turns",
            "request_state",
            "root",
        ]

    def test_the_first_call_asks_which_revision_and_spends_nothing(
        stub_mapper: list[tuple[pathlib.Path, int]], checkout: pathlib.Path
    ) -> None:
        result = call("map_repo", ask(checkout))
        text = probe.text_of(result)

        assert probe.failed(result) is False
        assert text.startswith("input required: which revision of sample should be mapped")
        assert f"HEAD {revisions.commit_for(checkout, 'HEAD')[:12]}" in text
        assert stub_mapper == []

    def test_the_answer_plus_the_state_completes_the_map(
        stub_mapper: list[tuple[pathlib.Path, int]], checkout: pathlib.Path
    ) -> None:
        text = probe.text_of(call("map_repo", answered(checkout)))

        assert text.startswith("# click")
        assert "`src/click/core.py:959` **Command** (class)" in text
        assert "1. argv reaches Command.main" in text
        head = revisions.commit_for(checkout, "HEAD")
        assert text.endswith(f"Mapped from {checkout.resolve()} at {head}")
        assert stub_mapper == [(checkout.resolve(), 6)]

    def test_a_map_of_uncommitted_changes_says_so(
        stub_mapper: list[tuple[pathlib.Path, int]], checkout: pathlib.Path
    ) -> None:
        (checkout / "src" / "app.py").write_text("VALUE = 2\n")

        text = probe.text_of(call("map_repo", answered(checkout)))

        assert text.endswith("plus uncommitted changes")

    def test_map_repo_puts_back_the_root_the_other_tools_serve(
        monkeypatch: pytest.MonkeyPatch,
        stub_mapper: list[tuple[pathlib.Path, int]],
        checkout: pathlib.Path,
    ) -> None:
        served = checkout.parent / "served"
        served.mkdir()
        monkeypatch.setattr(tools, "SANDBOX", served.resolve())

        call("map_repo", answered(checkout))

        assert stub_mapper == [(checkout.resolve(), 6)]
        assert tools.SANDBOX == served.resolve()

    def test_a_provider_failure_is_readable_and_leaves_the_served_root_alone(
        monkeypatch: pytest.MonkeyPatch, repo: pathlib.Path, checkout: pathlib.Path
    ) -> None:
        def refused(*_: Any, **__: Any) -> dict[str, Any]:
            raise httpx.HTTPError("429 Too Many Requests")

        monkeypatch.setenv("OPENROUTER_API_KEY", "not-a-real-key")
        monkeypatch.setattr(agent, "post", refused)

        result = call("map_repo", answered(checkout))

        assert probe.failed(result) is True
        assert "429 Too Many Requests" in probe.text_of(result)
        assert tools.SANDBOX == repo.resolve()

    def test_a_cheap_tool_is_answered_while_a_map_is_running(
        monkeypatch: pytest.MonkeyPatch,
        stub_mapper: list[tuple[pathlib.Path, int]],
        checkout: pathlib.Path,
    ) -> None:
        finish = threading.Event()

        def held(root: pathlib.Path, max_turns: int = 14) -> RepoMap:
            assert finish.wait(timeout=5)
            return SAMPLE_MAP

        arguments = answered(checkout)

        async def action() -> tuple[bool, str]:
            async with Client(server.mcp) as client:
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
        checkout: pathlib.Path,
    ) -> None:
        running: list[pathlib.Path] = []
        overlaps: list[int] = []

        def slow(root: pathlib.Path, max_turns: int = 14) -> RepoMap:
            running.append(root)
            time.sleep(0.05)
            overlaps.append(len(running))
            running.remove(root)
            return SAMPLE_MAP

        arguments = answered(checkout)

        async def action() -> None:
            async with Client(server.mcp) as client:
                await asyncio.gather(*(client.call_tool("map_repo", arguments) for _ in range(2)))

        monkeypatch.setattr(server.mapper, "map_repo", slow)

        asyncio.run(action())

        assert overlaps == [1, 1]

    def test_a_clamped_budget_still_matches_the_state_it_was_issued_with(
        stub_mapper: list[tuple[pathlib.Path, int]], checkout: pathlib.Path
    ) -> None:
        call("map_repo", answered(checkout, max_turns=500) | {"max_turns": 20})

        assert stub_mapper == [(checkout.resolve(), server.MAX_TURNS)]

    def test_map_repo_refuses_a_root_that_is_not_a_directory(
        stub_mapper: list[tuple[pathlib.Path, int]], tmp_path: pathlib.Path
    ) -> None:
        result = call("map_repo", ask(tmp_path / "absent"))

        assert probe.failed(result) is True
        assert "not a directory" in probe.text_of(result)
        assert stub_mapper == []

    def test_map_repo_names_the_variable_when_the_server_has_no_key(
        monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
    ) -> None:
        monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

        result = call("map_repo", ask(tmp_path))

        assert probe.failed(result) is True
        assert "OPENROUTER_API_KEY" in probe.text_of(result)

**What each part does:**

- `test_map_repo_warns_about_what_it_costs_and_names_what_it_needs_back` reads the tool as a
  client sees it (`named` lists tools through the in-process client). It checks the
  description still warns about cost, still names the cheap alternative, now explains the
  first call, and that all four parameters are required.
- `test_the_first_call_asks_which_revision_and_spends_nothing` uses two fixtures: `stub_mapper`
  (from yesterday — it sets a fake key and replaces the real mapper with a recorder) and
  `checkout` (from `conftest.py`). It checks the result is a question naming the repository
  directory (`sample`), that the HEAD line shows the real 12-character sha, and that
  `stub_mapper == []` — no map was attempted, so nothing was spent.
- `test_the_answer_plus_the_state_completes_the_map` does the full round trip. The map starts
  `# click` because the stub returns `SAMPLE_MAP`, whose repository is named `click`. It checks the
  map's lines, that the last line names the full sha, and that the mapper was called exactly once
  with the resolved path and budget 6.
- `test_a_map_of_uncommitted_changes_says_so` edits a file without committing, and checks the stamp
  carries the warning.
- `test_map_repo_puts_back_the_root_the_other_tools_serve`,
  `test_a_provider_failure_is_readable_and_leaves_the_served_root_alone`,
  `test_a_cheap_tool_is_answered_while_a_map_is_running` and
  `test_two_maps_never_run_at_the_same_time` are yesterday's four, with the arguments now coming
  from `answered(checkout)`. They keep the restore, the readable errors, the thread and the lock.
- `test_a_clamped_budget_still_matches_the_state_it_was_issued_with` asks with 500 turns and
  retries with 20. Both clamp to 20, so the digests match, the state verifies, and the mapper
  receives `server.MAX_TURNS`.
- `test_map_repo_refuses_a_root_that_is_not_a_directory` and
  `test_map_repo_names_the_variable_when_the_server_has_no_key` are yesterday's two refusals,
  now sending four arguments via `ask`.

**Check it:** run after Step 17 — the next step adds five more tests to the same file.

## Step 17 — Add five tests for the refusals

**Where:** `tests/test_server.py` — edit. Add these directly below the seven from Step 16.
**Why this change exists:** each new refusal in `mapped` and `unseal` gets a test that proves
it fires through the real protocol path, and that nothing was spent.

**Add this code:**

    def test_a_state_string_issued_for_a_different_budget_is_refused(
        stub_mapper: list[tuple[pathlib.Path, int]], checkout: pathlib.Path
    ) -> None:
        result = call("map_repo", answered(checkout, max_turns=6) | {"max_turns": 9})

        assert probe.failed(result) is True
        assert "different request" in probe.text_of(result)
        assert stub_mapper == []

    def test_an_answer_with_no_state_is_refused(
        stub_mapper: list[tuple[pathlib.Path, int]], checkout: pathlib.Path
    ) -> None:
        result = call("map_repo", ask(checkout) | {"commit": "HEAD"})

        assert probe.failed(result) is True
        assert "without echoing request_state" in probe.text_of(result)
        assert stub_mapper == []

    def test_head_moving_invalidates_the_revisions_that_were_offered(
        stub_mapper: list[tuple[pathlib.Path, int]],
        checkout: pathlib.Path,
        add_commit: Callable[[str], None],
    ) -> None:
        retry = answered(checkout)
        add_commit("extra.py")

        result = call("map_repo", retry)

        assert probe.failed(result) is True
        assert "not what those revisions were listed from" in probe.text_of(result)
        assert stub_mapper == []

    def test_a_directory_without_git_is_refused_before_the_question(
        stub_mapper: list[tuple[pathlib.Path, int]], tmp_path: pathlib.Path
    ) -> None:
        result = call("map_repo", ask(tmp_path))

        assert probe.failed(result) is True
        assert "is not a git checkout" in probe.text_of(result)
        assert stub_mapper == []

    def test_a_revision_that_is_not_checked_out_is_refused(
        stub_mapper: list[tuple[pathlib.Path, int]],
        checkout: pathlib.Path,
        add_commit: Callable[[str], None],
    ) -> None:
        add_commit("extra.py")

        result = call("map_repo", answered(checkout, commit="HEAD~1"))

        assert probe.failed(result) is True
        assert "check that revision out first" in probe.text_of(result)
        assert stub_mapper == []

**What each part does:**

- `test_a_state_string_issued_for_a_different_budget_is_refused` asks with 6 turns and retries
  with 9. Both are under the cap, so the digests genuinely differ, and the state is refused as
  issued for a different request.
- `test_an_answer_with_no_state_is_refused` sends an answer with `request_state` left empty.
  This is the empty-string sentinel doing its job. The caller has to send the field, so leaving it empty is a choice you can see.
- `test_head_moving_invalidates_the_revisions_that_were_offered` is the one to read twice. It
  asks the question, commits (`add_commit` moves HEAD), and then answers — the exact sequence
  that happens when someone is asked which revision to map and commits while thinking about it. The assertion that matters is the last one: nothing was spent producing a map of
  the wrong snapshot.
- `test_a_directory_without_git_is_refused_before_the_question` uses a plain directory and
  checks the refusal names cartographer's rule.
- `test_a_revision_that_is_not_checked_out_is_refused` adds a second commit, asks, and answers
  `HEAD~1` — git's spelling for "the commit before HEAD", a real revision that is not what is
  on disk. It must be refused before anything is spent, because a map of the working tree
  stamped `HEAD~1` would be a lie.

**Check it:**

    uv run pytest -q tests/test_server.py

All green. If `test_the_first_call_asks...` fails with "is not a git checkout", the `checkout`
fixture is not being picked up — confirm the file is named exactly `tests/conftest.py`.

## Step 18 — Create `tests/test_revisions.py`

**Where:** `tests/test_revisions.py` — new file.
**Why this file exists:** it tests `revisions.py` against real git, using the `checkout`
fixture from `conftest.py`.

**Add this code:**

    import pathlib

    import pytest

    from cartographer import revisions

    def test_head_resolves_to_a_full_forty_character_sha(checkout: pathlib.Path) -> None:
        sha = revisions.commit_for(checkout, "HEAD")

        assert len(sha) == 40
        assert revisions.commit_for(checkout, sha[:12]) == sha

    def test_an_unknown_ref_is_reported_rather_than_guessed(checkout: pathlib.Path) -> None:
        with pytest.raises(revisions.RevisionError):
            revisions.commit_for(checkout, "no-such-branch")

    def test_a_directory_that_is_not_a_repository_is_reported(tmp_path: pathlib.Path) -> None:
        with pytest.raises(revisions.RevisionError):
            revisions.commit_for(tmp_path, "HEAD")

    def test_the_candidate_list_names_head_and_the_branch(checkout: pathlib.Path) -> None:
        head = revisions.commit_for(checkout, "HEAD")

        listed = revisions.candidates(checkout, head)

        assert listed[0].startswith(f"HEAD {head[:12]}")
        assert any(head[:12] in line for line in listed[1:])

    def test_a_recent_annotated_tag_is_offered_with_its_commit(checkout: pathlib.Path) -> None:
        for name in ("one", "two", "three", "four"):
            revisions.git(checkout, "tag", name)
        revisions.git(checkout, "tag", "-a", "annotated", "-m", "release")
        head = revisions.commit_for(checkout, "HEAD")

        assert f"annotated {head[:12]}" in revisions.candidates(checkout, head)

    def test_the_candidate_list_flags_an_uncommitted_working_tree(checkout: pathlib.Path) -> None:
        head = revisions.commit_for(checkout, "HEAD")
        clean = revisions.candidates(checkout, head)
        (checkout / "src" / "app.py").write_text("VALUE = 2\n")

        assert "uncommitted" not in clean[0]
        assert "uncommitted" in revisions.candidates(checkout, head)[0]

    def test_a_name_git_would_read_as_an_option_is_refused(checkout: pathlib.Path) -> None:
        with pytest.raises(revisions.RevisionError, match="not a revision name"):
            revisions.commit_for(checkout, "--output=stolen")

    def test_looking_at_a_checkout_does_not_run_the_command_in_its_config(
        checkout: pathlib.Path, tmp_path: pathlib.Path
    ) -> None:
        marker = tmp_path / "ran"
        with (checkout / ".git" / "config").open("a") as config:
            config.write(f'[core]\n\tfsmonitor = "touch {marker}; false"\n')

        revisions.dirty(checkout)

        assert not marker.exists()

**What each part does:**

- `test_head_resolves_to_a_full_forty_character_sha` checks HEAD becomes 40 characters, and
  that a 12-character prefix of it resolves back to the same full sha — the form a person will
  usually type.
- `test_an_unknown_ref_is_reported_rather_than_guessed` — a branch that does not exist raises
  `RevisionError` instead of returning something plausible.
- `test_a_directory_that_is_not_a_repository_is_reported` runs against an empty `tmp_path`;
  git fails, and that failure surfaces as `RevisionError`.
- `test_the_candidate_list_names_head_and_the_branch` checks the first line is HEAD and that a
  later line (the default branch, whatever your git calls it) points at the same sha. Not
  hard-coding `main` or `master` keeps it machine-independent.
- `test_a_recent_annotated_tag_is_offered_with_its_commit` makes four plain tags and one annotated
  tag, which with the branch is one more ref than the list holds. The annotated tag must still be
  there, with the commit's id. Sort by `committerdate` and it drops off.
- `test_the_candidate_list_flags_an_uncommitted_working_tree` takes the list while clean, edits
  a tracked file, takes it again, and checks only the second carries the warning.
- `test_a_name_git_would_read_as_an_option_is_refused` sends a name starting with a dash.
- `test_looking_at_a_checkout_does_not_run_the_command_in_its_config` puts a command in the
  repository's own `.git/config` and checks that asking about the checkout does not run it.

**Check it:**

    uv run pytest -q

The whole suite passes, still entirely offline. If the revisions tests fail with
`git: command not found`, install git; if they hang, a global git setting is prompting — the
fixture's `commit.gpgsign false` handles the usual one.

## Step 19 — Run the round trip against a real repository

**Where:** the repository root — commands only.
**Why this step exists:** to see the question, the sealed state and the stamp on real git data. No
model is needed for that: a script gives the answer a person would give, and a stand-in replaces the
mapper. Say so whenever you show this output to anyone.

**Run this:**

    git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD

    env -u OPENROUTER_API_KEY uv run python -c "
    import asyncio, os
    from mcp import Client
    from cartographer import probe, server
    from cartographer.records import RepoMap

    os.environ['OPENROUTER_API_KEY'] = 'placeholder'
    server.mapper.map_repo = lambda root, max_turns: RepoMap(
        root.name, [], [], [], 'stand-in map, no model was called', []
    )

    async def go() -> None:
        async with Client(server.mcp) as client:
            first = {'root': '$CARTOGRAPHER_TARGET', 'max_turns': 4, 'commit': '', 'request_state': ''}
            question = probe.text_of(await client.call_tool('map_repo', first))
            print(question)
            retry = first | {'commit': 'HEAD', 'request_state': question.splitlines()[-1]}
            print(probe.text_of(await client.call_tool('map_repo', retry)))

    asyncio.run(go())
    "

**What each part does:**

- `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` prints the target's sha,
  `8b19813f2bfca99f1018a587a8cf54fc959f2e5d`; the map should end with it.
- `env -u OPENROUTER_API_KEY` runs the command without your real key, so nothing here can spend
  anything. The placeholder set inside the script only gets past the tool's key check.
- `server.mapper.map_repo = lambda ...` replaces the mapper with a function that returns an empty
  map. The question, the sealing, the checks and the stamp are all the real code.
- The Python sits in double quotes, so the shell replaces `$CARTOGRAPHER_TARGET` with the
  target's path before Python runs.
- `first` is the first call's arguments, both strings empty. `retry` merges in `commit='HEAD'` and
  the last line of the question, the sealed state. The second `call_tool` sends a **new**,
  independent request.

**Check it:** the recorded run printed this question, then the state on the last line:

    input required: which revision of click should be mapped

      HEAD 8b19813f2bfc
      8.5.0 8b19813f2bfc
      8.4.2 b2e30a175449
      8.4.1 6eeb50e948ea
      8.4.0 41f410fb7528
      8.3.3 c06d2d0a6aee

The second result ends `Mapped from <path> at 8b19813f2bfca99f1018a587a8cf54fc959f2e5d`. Answering
`8.5.0` gives the same stamp, because the pinned target sits on that tag's commit. The other tags are
refused with a message telling you to check them out first: the mapper reads the files on disk and
checks nothing out. The same round trip was run with the server as a separate process over stdio,
with the same results.

**Optional, spends model requests:** to do it with the real mapper, remove the `env -u` part, the
placeholder line and the `server.mapper.map_repo` line. With `max_turns` 4 that is up to 8 requests.
This has not been run for the recorded build.

## Step 20 — Break it on purpose, three times

**Where:** the repository root — a command only.
**Why this step exists:** a security control you have not watched refuse something is a control
you are guessing about.

The key check runs first, so the script sets a placeholder. The state is refused before the mapper
is reached, and `env -u` keeps your real key out of it.

**Run this:**

    env -u OPENROUTER_API_KEY uv run python -c "
    import asyncio, os
    from mcp import Client
    from cartographer import probe, server

    os.environ['OPENROUTER_API_KEY'] = 'placeholder'

    def flip(state: str) -> str:
        return ('y' if state[0] == 'x' else 'x') + state[1:]

    async def go() -> None:
        async with Client(server.mcp) as client:
            first = {'root': '$CARTOGRAPHER_TARGET', 'max_turns': 4, 'commit': '', 'request_state': ''}
            state = probe.text_of(await client.call_tool('map_repo', first)).splitlines()[-1]
            for label, retry in [
                ('edited state', first | {'commit': 'HEAD', 'request_state': flip(state)}),
                ('no state', first | {'commit': 'HEAD'}),
                ('other budget', first | {'max_turns': 9, 'commit': 'HEAD', 'request_state': state}),
            ]:
                print(label, '->', probe.text_of(await client.call_tool('map_repo', retry)))

    asyncio.run(go())
    "

**What each part does:**

- `'$CARTOGRAPHER_TARGET'` is filled in by the shell, as in Step 19.
- `flip` changes the first character of the state to `x` or `y` — a one-character tamper that
  stays valid base64.
- The first call gets a genuine question and keeps its last line as `state`.
- The loop sends three bad retries: the edited state (fails the signature check), an answer with
  `request_state` still empty (fails the "without echoing" check), and the genuine state on a
  call with a different `max_turns` (fails the request binding).
- Each result is printed after its label.

**Check it:** all three print `Error executing tool map_repo:` and a reason, and none of them spends a
token. The recorded run printed `request state failed its signature check and was rejected`,
`this call answered the question without echoing request_state...` and `request state was issued
for a different request...`. If any
of them returns a map, stop and find out why before going further.

## Step 21 — Do the round trip by hand in the inspector (optional)

**Where:** the repository root — a command only.
**Why this step exists:** two calls you make yourself, the second carrying everything the first one
learned. The Inspector needs Node.js and asks before downloading the first time. The second call uses
the real mapper and spends model requests. This step was not run for the recorded build.

**Run this:**

    CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET" uv run mcp dev src/cartographer/server.py

**What each part does:**

- `CARTOGRAPHER_ROOT="$CARTOGRAPHER_TARGET"` sets that variable to the pinned click's path for
  this one command, so the cheap tools serve click.
- `uv run mcp dev <file>` starts the MCP inspector, a browser UI that launches your server and
  lets you call its tools by hand. It comes with the `mcp[cli]` extra installed earlier in the
  week.

**Check it:** call `map_repo` with `root` set to the absolute path `echo "$CARTOGRAPHER_TARGET"`
prints — the inspector's form is not a shell and will not expand the variable — `max_turns=4`,
and both strings empty.
Copy the state out of the result, call it again with `commit=HEAD` and the state pasted in. Two
calls, two independent requests, and the second one carries everything the first one learned.
The specification requires the JSON-RPC `id` to differ between an initial request and its retry
for exactly this reason: they are not one operation resumed, they are two operations that share
a handle. The inspector inherits your shell, so the key must be exported before you start it.

## Step 22 — Confirm the state is signed, not secret

**Where:** the repository root — a command only.
**Why this step exists:** to see that the sealed string is readable, so you
never mistake it for encryption.

**Run this:**

    uv run python -c "
    import base64
    from cartographer import mrtr

    state = mrtr.seal({'head': 'a' * 40}, request='not-a-real-digest')
    print(len(state), 'characters')
    print(base64.urlsafe_b64decode(state)[mrtr.SIGNATURE_BYTES:].decode())
    "

**What each part does:**

- It seals a fake payload under a fake request digest, prints the string's length, then decodes
  the base64, skips the first 32 bytes (the signature), and prints the rest as text.

**Check it:** you see a length (204 in the recorded run), then the JSON envelope in plain text — `expires`, `payload`
with the 40 `a`s, and `request`. The payload is readable. That is expected and it is worth
seeing: the spec requires integrity, not confidentiality, and clients are forbidden from
inspecting the blob rather than prevented from it. If you ever put something in there a client
must not read, that is when you reach for AEAD (authenticated encryption, which both hides and
protects) instead of an HMAC — and the spec names both.

## Step 23 — Write `docs/mrtr.md`

**Where:** `docs/mrtr.md` — new file.
**Why this file exists:** it records the spec's wire shape, the layer cartographer actually
implements, your SDK's real capabilities from Step 1, and how the state is protected — so a
reader of the repo can check every claim.

**Add this code:**

    # Asking a question without being able to call the client

    Spec: https://modelcontextprotocol.io/specification/2026-07-28/basic/patterns/mrtr

    Server-initiated requests were removed in 2026-07-28. A server that needs more
    information returns an `InputRequiredResult` and the client retries the original
    request with the answers. Only `tools/call`, `resources/read` and `prompts/get` may
    answer this way.

    ## The wire shape, from the spec

    Interim result:

        {
          "jsonrpc": "2.0",
          "id": 2,
          "result": {
            "resultType": "input_required",
            "inputRequests": {
              "github_login": {
                "method": "elicitation/create",
                "params": {
                  "mode": "form",
                  "message": "Please provide your GitHub username",
                  "requestedSchema": {
                    "type": "object",
                    "properties": { "name": { "type": "string" } },
                    "required": ["name"]
                  }
                }
              }
            },
            "requestState": "eyJsb2NhdGlvbiI6Ik5ldyBZb3JrIn0..."
          }
        }

    Retry, with a different JSON-RPC id:

        {
          "jsonrpc": "2.0",
          "id": 3,
          "method": "tools/call",
          "params": {
            "name": "get_weather",
            "arguments": { "location": "New York" },
            "inputResponses": {
              "github_login": { "action": "accept", "content": { "name": "octocat" } }
            },
            "requestState": "eyJsb2NhdGlvbiI6Ik5ldyBZb3JrIn0..."
          }
        }

    `action` is one of `accept`, `decline`, `cancel`. Form-mode elicitation MUST NOT be
    used for passwords, API keys, tokens or payment credentials; those go through URL mode.

    ## What cartographer implements, and at which layer

    | spec concept | here |
    |---|---|
    | `inputRequests` | a `tool` result starting `input required:` |
    | `inputResponses` | the `commit` argument on the retry |
    | `requestState` | the `request_state` argument, sealed by `mrtr.seal` |
    | a different JSON-RPC id | two independent `tools/call` requests |

    The argument-level version is what the spec describes for stateful tools: a handle is
    "an ordinary string in a tool result and an ordinary argument to subsequent tool
    calls". Its honest limitation: a tool result can only ask the model to ask the person.
    An `elicitation/create` inside `inputRequests` is what makes a client render a form.

    Installed SDK, and whether it can return an InputRequiredResult from a tool:

    - `mcp` version: <fill in>
    - Input/Elicit names exported from `mcp`: <fill in>
    - A tool can return an `InputRequiredResult`: <yes/no, and how you checked>

    ## How the state is protected

    Required by the spec: treat `requestState` as attacker-controlled, protect its
    integrity, reject what fails verification. Recommended: principal, expiry, and an
    identifier for the originating request, all inside the protected payload.

    | control | here |
    |---|---|
    | integrity | HMAC-SHA256 over the JSON body, prefixed to it |
    | key | a per-process random key; `CARTOGRAPHER_STATE_SECRET` overrides it |
    | expiry | `expires`, 300s, inside the signed body |
    | originating request | `request`, a SHA-256 of the method plus sorted arguments |
    | principal | not applicable: stdio, one local user, no authorization |
    | replay | bounded by the TTL and the request digest, not prevented |

    Single-use is not enforced. The spec is explicit that these measures bound the replay
    window rather than guaranteeing at-most-once, and that a server needing at-most-once
    must enforce it server-side. Mapping the same commit twice is idempotent and costs
    money, not correctness, so cartographer does not.

**What each part does:**

- The opening paragraph states the rule in three sentences, with the spec link.
- **The wire shape** copies the spec's own example — taken from the spec. The first JSON is the interim
  result: `resultType: "input_required"`, one `inputRequests` entry keyed `github_login`
  asking the client to show a form (`elicitation/create`, `mode: "form"`) whose fields are
  described by a JSON schema, and the opaque `requestState`. The second is the retry: a new
  `id` (3, not 2), the same method, name and arguments, the answer under the same key in
  `inputResponses`, and the state echoed back. The nested indentation is deliberate — it makes
  them code blocks inside the markdown file.
- **What cartographer implements** maps each spec concept onto today's tool-argument version,
  and states the limitation plainly.
- The three `<fill in>` lines are for your Step 1 output and for anything you checked yourself.
  Fill them honestly, including "no" or "did not check".
- **How the state is protected** lists each control from the spec next to how this code does
  it, including the two it does not do (principal, single-use) and why.

**Check it:** open the file in your editor's markdown preview. The two JSON blocks render as
code and both tables render as tables. No `<fill in>` remains.

## Step 25 — Lint, types, tests

**Where:** the repository root — commands only.
**Why this step exists:** the same three gates CI runs; run them before you commit so the day
ends green.

**Run this:**

    uv run ruff check . && uv run ruff format .
    uv run mypy src
    uv run pytest -q

**What each part does:**

- `ruff check .` lints every file; `&& ruff format .` then reformats them if the lint passed.
- `mypy src` type-checks the package. The likeliest complaint is in `mrtr.py` around values
  from `json.loads`; the explicit `payload: dict[str, object]` annotation is what keeps it
  quiet.
- `pytest -q` runs the whole suite quietly.

**Check it:** no lint errors, `Success: no issues found` from mypy, and every test passing.

## Step 26 — Commit, merge and tag the day

**Where:** the repository root — commands only.
**Why this step exists:** one branch and one commit per day, merged into `main` and tagged.

Before committing, read your own diff with `git diff` for two things: a real 40-character sha
committed into a test or a doc where a placeholder belongs, and any `print` of a state string
outside the one-off probes above. A sealed blob in a log is a sealed blob in a log.

**Run this:**

    git add -A
    git commit -m "Day-12 | <your name> | Add. Revision question with a sealed-state check on retry"

Then bring the branch into `main` and tag it:

    git checkout main
    git merge day-12-server-asks

    git tag day-12

**What each part does:**

- `git add -A` stages every new, changed and deleted file.
- `git commit -m "..."` records them as one commit, in the series' commit format from Day 00, Step 12; `Add` because the question and the check are new.
- `git checkout main` and `git merge day-12-server-asks` move `main` forward to today's
  commit.
- `git tag day-12` names today's finished commit, so `git checkout day-12` returns to it.

**Check it:** `git log --oneline -1` on `main` shows today's commit, `git status` is clean, and
`git tag -l "day-*"` ends with `day-12`.

## Before you call it done

- The first `map_repo` call returns a question, the candidate list, and one line of state
- The retry returns a map, or the stand-in's, whose last line names the resolved 40-character commit
- An answer naming a revision the target is not checked out at is refused, and spends nothing
- All three deliberate failures are refused with a reason and spend nothing
- `uv run pytest -q` green, all offline, and the suite creates its own git checkout
- `git grep -n "OPENROUTER_API_KEY"` still shows only the variable's name, never a value
- `docs/mrtr.md` has your SDK version and the three `<fill in>` lines filled in honestly
- `uv run mypy src` clean, `uv run ruff check .` clean
- You can explain why `request_state` is a required parameter with an empty-string sentinel
  rather than an optional one
- You can say what the sealed payload is for without using the word "session"
