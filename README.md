# cartographer

An agent that reads a codebase you have never seen and produces an onboarding map:
the entry points, the small fraction of the code that carries the weight, how data
moves through it, and where your first change would go.

Built in the open over 30 days. Each day adds one capability and one write-up.

## Status

Day 7. The agent maps a whole repository: it explores with two tools, `list_files` and `read_file`, in a bounded loop, then a separate model call turns what it read into a Markdown onboarding map with entry points, key symbols, data flow and evidence for each claim. The first map has been reviewed against the source, and the known weaknesses are listed below. This is an early version; follow along or come back at v1.0.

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
    uv run python -m cartographer.mapper "$CARTOGRAPHER_TARGET"

It writes `maps/click.md` and prints it. A run costs nothing on a free model; check
which tool-calling models are free today rather than trusting a model id in a README.

## What it does

Explores a repository with two tools — `list_files` and `read_file` — under a turn
budget, then turns everything it read into a structured map: entry points, the symbols
that carry the weight, how data moves, where a first change goes, and a list of
claims, each with the evidence it rests on and a confidence.

## Limitations

Honest, as of v0.1. Reviews of real runs are in `docs/reviews/`.

1. It reads whole slices of files when it needs one function, so most of the tokens it
   spends are lines it never cites.
2. A run is one shot. A rate limit or a timeout partway through loses everything.
3. It only runs from a terminal. Nothing else can ask it a question.
4. Line numbers are only reliable for code it read. The schema requires one for every
   symbol, so a symbol it never opened still gets a number, which can be wrong.
5. Nothing carries between runs. Mapping the same repository twice shares no work.
6. Confidence is self-reported and unscored. There is no measurement of accuracy yet.
7. The repository it reads is untrusted input, and its contents go straight into the
   prompt.
8. Every reply is capped at 2048 output tokens unless you raise
   `CARTOGRAPHER_MAX_TOKENS`. A long exploration summary is cut off
   without warning, and a long map fails as invalid JSON.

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
