# cartographer

An agent that reads a codebase you have never seen and produces an onboarding map:
the entry points, the small fraction of the code that carries the weight, how data
moves through it, and where your first change would go.

Built in the open over 30 days. Each day adds one capability and one write-up.

## Status

Day 29. It never writes into the repository it reads, unless you ask for it; see `docs/boundary.md`. Three guards stop a run, or tell the model, when something goes wrong without an error; see `docs/failures.md`. Paid models are refused unless you name one and set a limit; see `docs/cost.md`. A scan can record what each step did; see `docs/tracing.md`. A small eval scores maps against answers computed from the source; see `docs/evals.md`. A scan can be split between one agent for each top folder; see `docs/parallelism.md`. The agent can be given two search tools; see `docs/retrieval.md`. A scan can use notes from an earlier one; see `docs/memory.md`. There is one way to map a repository: a graph that stops and waits for a person before it writes. The `cartographer` command and the MCP server both use it; see `docs/week-three.md` and `docs/approval.md`. A graph scan that is killed can be continued in a new process; see `docs/durability.md`. The scan also runs as a LangGraph graph; see `docs/graph.md`. When its map names a symbol in a file it never read, it goes back to read it and writes the map again, within two limits; see `docs/routing.md` and `docs/cycles.md`. Its state now has a merge rule for each key, and records which files were read; see `docs/state.md`. An MCP server offers the agent's four reading tools and the mapping itself to any MCP client, plus an index and a symbol outline of the repository, single files, and two ready-made prompts. It has been tested with this project's own client, with one full scan; no editor has been tried. A small client of the project's own now puts a model behind the server to answer questions about a repository; the test questions, answer key and results are in `docs/week-two.md`. Before mapping, the server now asks which commit to map, and stamps the map with it. It only reads folders its launcher allowed, and refuses dot files such as `.env`. The agent maps a whole repository: it explores with four tools, `list_files`, `outline`, `read_symbol` and `read_file`, in a bounded loop, so it can read one Python definition instead of a whole file, then a separate model call turns what it read into a Markdown onboarding map with entry points, key symbols, data flow and evidence for each claim. In the one measured run the new tools cut the input tokens spent exploring, but the final map was cut off at the output cap and never written; the numbers are in `docs/tool-design.md` and the known weaknesses are listed below. This is an early version; follow along or come back at v1.0.

## Why

Every developer has been dropped into an unfamiliar repository and spent a week
finding the front door. The information needed to shortcut that is all in the repo
already; it is just not in a shape a newcomer can read.

## Quickstart

Requires Python 3.12 and an OpenRouter key.

    git clone https://github.com/Harshavardhan17/cartographer && cd cartographer
    uv venv && uv pip install -e ".[dev]"
    read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k

    git clone --branch 8.5.0 https://github.com/pallets/click ~/workspace/personal/targets/click
    export CARTOGRAPHER_TARGET="$HOME/workspace/personal/targets/click"
    uv run cartographer "$CARTOGRAPHER_TARGET"

It writes `maps/click.md` and prints it. A run costs nothing on a free model; check
which tool-calling models are free today rather than trusting a model id in a README.

## Use it from your editor

cartographer ships an MCP server, so an MCP client such as an editor can read a repository
through it. It has been tested with this project's own client. No editor has been tried.

    uv pip install -e ".[dev]"
    claude mcp add --env CARTOGRAPHER_ROOT=/path/to/the/repository \
        --env CARTOGRAPHER_STATE_IN=/a/folder/outside/it --transport stdio \
        cartographer -- "$PWD/.venv/bin/cartographer-mcp"

It exposes four cheap tools (`list_repo_files`, `outline_python_file`,
`read_python_symbol`, `read_repo_file`), one expensive one (`map_repo`), two resources
(`cartographer://index`, `cartographer://outline`), a `repo://{path}` template, and two
prompts. Only `map_repo` needs `OPENROUTER_API_KEY`; everything else reads the disk.

`map_repo` drafts a map and stops at the same question as the command. No tool can answer
it: you do that in a terminal. The server saves the waiting scan in `CARTOGRAPHER_STATE_IN`.
Without that setting it uses the folder it was started in, and refuses if that is inside the
repository.

`map_repo` may only map the served repository. To allow others, add
`--env CARTOGRAPHER_ALLOWED_ROOTS=/path/one:/path/two` when you register the server.

Protocol notes, including what the 2026-07-28 revision changed, are in `docs/mcp.md`.

## Ask it a question

    export CARTOGRAPHER_ROOT=/path/to/the/repository
    uv run python -m cartographer.client "where would I add a new parameter type"

It reaches the repository only through the MCP server, offers the four cheap tools, and prints
each tool call on stderr. It needs `OPENROUTER_API_KEY`. `docs/week-two.md` holds five test
questions, an answer key written before they were asked, and the results of one run: one
answer right, three partly right, one wrong.

## Approving a map

A scan stops before it writes anything, and waits for your answer:

    uv run cartographer --show /path/to/the/repository
    uv run cartographer --approve /path/to/the/repository
    uv run cartographer --reject "what is wrong" /path/to/the/repository

You can answer later, from another terminal in the same folder. Until you do, the scan stays
in `.cartographer/`, with source code in it. See `docs/approval.md`.

## Continuing a scan that died

    uv run cartographer --resume /path/to/the/repository

The unfinished scan is in `.cartographer/`, in the folder you started it from. It holds
source code and model output. It is deleted when you approve the map, or with
`rm -r .cartographer`, which deletes the memory below too. See `docs/durability.md`.

## What it remembers

    uv run cartographer --memory /path/to/the/repository    # print what the next scan is told
    uv run cartographer --forget /path/to/the/repository    # delete it

Every scan notes which files it opened. The claims of a map are kept only after you approve it.
A note is not used once its file has changed. Everything is in `.cartographer/memory.sqlite`.
See `docs/memory.md`.

## What it does

Explores a repository with four tools — `list_files`, `outline`, `read_symbol` and
`read_file` — under a turn budget, then turns everything it read into a structured map: entry points, the symbols
that carry the weight, how data moves, where a first change goes, and a list of
claims, each with the evidence it rests on and a confidence.

With `CARTOGRAPHER_TOOLSET=search` it also gets `search_text`, for exact text, and `search_code`,
for a description of what the code does. `search_code` needs an embedding model that you
download yourself. See `docs/retrieval.md`.

## Several agents

    uv run cartographer --by-folder /path/to/the/repository    # one agent for each top folder
    uv run python -m cartographer.imports /path/to/the/repository    # what a split would cut

This is not the default. In the one real scan that was split, the agents finished reading and the
map was never written. See `docs/parallelism.md`.

## Scoring a map

    uv run python -m cartographer.scoring key httpx /path/to/httpx > evals/httpx-key.json
    uv run cartographer --show --json /path/to/httpx > map.json
    uv run python -m cartographer.scoring score evals/httpx-key.json /path/to/httpx map.json

The answers are computed from the source. In a test with two normal and two deliberately weaker
scans, the score did not tell them apart. See `docs/evals.md`.

## Seeing what a scan did

    uv run cartographer --trace /path/to/the/repository
    uv run python -m cartographer.tracing

prints each step with its time and tokens, and the tool results that were sent to the model most
often. The trace holds file names and sizes, and no content. See `docs/tracing.md`.

## Cost

The default model is free. Any other model is refused, unless you name it and set
`CARTOGRAPHER_COST_LIMIT` in US dollars. The limit is checked before each request.

    uv run python -m cartographer.spending    # save the public price list, show your settings

See `docs/cost.md`.

## What it will not do

It writes documents, never code. No tool that a model can call writes anything, and no command
changes the repository that is read. If you start it inside that repository, it stops and says
what to do. `--write-inside` allows it.

This is checked by tests, and it is not a sandbox. See `docs/boundary.md`.

## Limitations

Honest, as of v0.1. Reviews of real runs are in `docs/reviews/`.

1. It is told to read Python one symbol at a time, but it still falls back to slices of a
   file. A function with `@overload` stubs is one cause: `read_symbol` calls the name
   ambiguous and offers the same name back, so the model has to use `read_file`.
2. A scan that dies can be continued with `--resume`, or by calling `map_repo` again, from the
   last finished step. The step it died in is run again from its start, and exploring is one
   step of up to 15 requests.
3. One server process serves one repository, fixed by `CARTOGRAPHER_ROOT` before it
   starts; set it, or the server serves the folder it was started in. `map_repo` can also map
   repositories under `CARTOGRAPHER_ALLOWED_ROOTS`, and sends what it reads to the model
   provider. While a map runs, the other tools answer about the mapped repository.
4. `map_repo` maps git checkouts only, and asks which revision before it starts.
   The answer comes back with a sealed `request_state` string it minted, valid for
   five minutes and only for that exact call. The question goes to the model as text, so
   the model could answer it without asking you.
5. Line numbers for Python symbols come from the file's syntax tree. Other line numbers can
   still be wrong, and a right line number does not mean the code there was read: an outline
   supplies one for symbols the run never opened.
6. The next scan is told which files were opened and what an approved map claimed, as long as
   those files have not changed. It is not shown to save anything: in one pair of scans the
   second made fewer requests and sent 80% more tokens. Text from a repository can come back
   this way, inside the fence. See `docs/memory.md`.
7. Confidence is self-reported and unscored. In four
   recent maps the model marked all 104 of its findings `high`, so nothing in the scan
   depends on it.
8. The repository it reads is untrusted input. It may only read under the root it was
   launched against plus anything in `CARTOGRAPHER_ALLOWED_ROOTS`, it will not open
   dot-prefixed paths or unrecognised suffixes, and repository text is fenced with a
   per-run marker before it enters a prompt. That is mitigation, not isolation: the
   process still runs with your privileges, and a secret in an ordinary `.json` or `.yaml`
   file is still readable. See `docs/security.md`.
9. Every reply is capped at 2048 output tokens unless you raise `CARTOGRAPHER_MAX_TOKENS`. A
   map that is cut off stops the scan, and `--resume` goes on after you raised the cap. A cut
   exploration summary is marked and used. This needs a provider that says why a reply ended.
   The map is asked for at most 20 findings, because one map of click did not fit in 8192.
10. The scan goes back at most twice, to read files the map names but nobody opened, and
    writes the map again each time. It does not check claims about files it did read. A
    second map is not always better: in one real scan it gave 4 of 37 names a wrong prefix
    that the first map did not have.
11. An approval says that a person said yes. It does not check that the map is right. The MCP
    server has no tool to approve a map, but an agent that can run commands in your terminal
    could run that one too.
12. The eval scores names, lines and files. It does not check if a claim is true. It did not
    notice when the agent got 3 exploring turns and not 14, in two scans of each. See
    `docs/evals.md`.
13. `search_code` compares descriptions. A function without a docstring is found only by its
    name and signature, and there is always a closest answer, right or not. `search_text`
    finds text, not calls: comments and longer names match too. Of twelve fixed questions
    text search solved five and the search by meaning two, and in the one real scan that had both tools the
    agent used neither. They are off by default.
14. With `--by-folder`, no agent can open the files of another, and nobody follows a link between
    folders unless a second look does. Whether several agents at once are faster is not tested.
15. A trace shows sizes and not content, so it can say which file was expensive and not what was
    wrong with an answer. A scan through the MCP server is not traced.
16. The cost limit is for one process, and it trusts the saved price list. Set a limit on the key
    itself too. No paid model has been used in this project, so the limit is tested offline only.
17. The guards find a cut reply, a repair that fails twice in the same way, and refused calls in
    a row. They do not find useless calls that succeed, or a claim that is wrong. The limit of 8
    refusals comes from 29 saved explorations of this project. See `docs/failures.md`.
18. The process runs with your rights. The rule that it does not write into the repository is in
    its code and tests, and not enforced by the system. See `docs/boundary.md`.

## Dev notes

`docs/devnotes/` holds one file per day of the build, for anyone who wants to build
cartographer themselves rather than only read about it. Each day's file lists the files
you will touch, a table of every command you run and what it does, then numbered steps:
the code to type, an explanation of every line, and a check that tells you it worked.

How to use them:

1. Start at `docs/devnotes/day-00.md` and go in order, because each day starts from the
   previous day's code. `docs/devnotes/day-00a.md` is a short no-code primer on how
   agents work; read it whenever you like.
2. Run every command from the repository root unless a step says otherwise.
3. Finish each day with its tests, lint and type checks passing, and a local `day-NN`
   tag, so you can always return to or diff against a finished day.
4. `docs/devnotes/TOOLS.md` explains each tool the notes use, from git to pytest.
5. Step numbers sometimes skip. The missing steps only maintain this public repository;
   nothing you need to build or run the agent is left out.

## Licence

MIT
