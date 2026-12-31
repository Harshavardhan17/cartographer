# Dev notes

These are the build notes for the cartographer series: one file per day, with every file you
create, every line you type, and every command you run, each one explained. If you are here to
build the agent yourself rather than read about it, this folder is where you work from.

## How the notes relate to the posts

Each day of the series is a blog post and a dev-notes file, and they do different jobs.

- **The post** explains one idea: why it matters, the version that fails, and the fix. It shows
  the key code, but not all of it, so it stays a five-minute read.
- **The dev notes** are the complete build. Where a file goes, what to type into it, what each
  line does, the command that checks it, and what you should see when it works.

Read the post first for the why. Then open the day's notes and build.

## How to use them, day by day

1. **Read the post.** Each day's notes link back to it at the top.
2. **Open the day's notes.** Start at the top; every day assumes the previous day's code.
3. **Run the readiness check.** Every day opens with the same two lines:

       echo "$CARTOGRAPHER_TARGET"
       git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD

   The first must print the path of your clone of click; the second must print
   `8b19813f2bfca99f1018a587a8cf54fc959f2e5d`. If either is wrong, fix it before anything else
   (Day 00, Step 14 sets it up). Every number in the series is about that exact code.
4. **Follow the steps in order.** Each step says where you are working, why the file or change
   exists, the code to add, what every part of it does, and how to check it.
5. **Use the "Commands and tools today" table.** Near the top of each day, it lists every command
   you will run that day with one line on what it does. A tool you are meeting for the first time
   links to [TOOLS.md](TOOLS.md), which explains it and its flags.
6. **Check your work.** Each step ends with **Check it**: run the command and compare what you
   see with what the notes describe, including what a likely failure looks like and what causes
   it. Lint, types and tests should all pass before you commit.
7. **Commit and tag.** The last step of each day commits to that day's branch, in the format
   Day 00 explains (`Day-NN | <your name> | <Action>. <message>`), and tags it `day-NN`, so you
   can always get back to a known-good point.

You need an OpenRouter API key from Day 01 on. The free models are enough for the whole series.
The key is loaded into your terminal each session and never written to any file; the notes show
how.

## Stuck? Use the day tags

The reference repository carries a tag for every day: `day-00`, `day-01`, and so on up to
`day-30`. Each tag is the exact code that day's notes describe. Clone it into a separate folder,
so it never mixes with your own work:

    git clone https://github.com/Harshavardhan17/cartographer ~/cartographer-reference
    cd ~/cartographer-reference

Then:

- `git checkout day-07` puts the exact code Day 07 describes in that folder. Open the file you are
  stuck on and compare it with yours.
- `git diff day-06 day-07` shows exactly what one day changed, file by file. This is often the
  fastest way to find the one line you missed.
- `git diff day-06 day-07 -- src/cartographer/agent.py` narrows that to one file.
- `git checkout main` takes you back to the latest code.

Comparing is better than copying. If you paste the whole file, you skip the part where you learn
why your version did not work.

## What is left out, and why

The notes are generated from the author's full build guide, and a few steps in that guide are
only for the person who owns the public repository: writing the front-page README and licence,
creating that GitHub repository, pushing to it, opening and merging pull requests, and tagging
releases. None of that changes how the agent works, so it is not here.

Step numbers follow the full guide, so you will sometimes see a gap, for example Step 6 followed
by Step 8. Nothing is missing that you need: every step that builds, runs or tests the agent is
included. That includes the CI workflow, `.github/workflows/ci.yml`: you write it on Day 00 like
any other file. It runs only once your copy is on GitHub, so Day 00's optional Step 12a shows
how to push your copy to your own account and watch it run in the **Actions** tab. Nothing else
in the series depends on that push; locally, the same lint, type and test commands are what CI
runs.

## Every day

| Day | Notes | Title |
|---|---|---|
| Day 00 | [day-00.md](day-00.md) | Learn AI agents by building one, in 30 days |
| Primer | [day-00a.md](day-00a.md) | Six ideas that explain every AI agent, before any code |
| Day 01 | [day-01.md](day-01.md) | Why your first agent should be 40 lines, not a framework |
| Day 02 | [day-02.md](day-02.md) | An LLM is a stateless function. Everything else is you |
| Day 03 | [day-03.md](day-03.md) | Your repo does not fit in the context window. Now what? |
| Day 04 | [day-04.md](day-04.md) | Stop parsing prose. Make the model return a struct |
| Day 05 | [day-05.md](day-05.md) | Temperature, top-p, and the myth of creative settings |
| Day 06 | [day-06.md](day-06.md) | Tool calling, hand-rolled: what the API actually sends |
| Day 07 | [day-07.md](day-07.md) | I gave it a repo it had never seen. It found the front door |
| Day 08 | [day-08.md](day-08.md) | Your tool descriptions are the prompt. Write them like a contract |
| Day 09 | [day-09.md](day-09.md) | MCP went stateless. Check the date on any tutorial you follow |
| Day 10 | [day-10.md](day-10.md) | Anatomy of an MCP server: tools, resources, prompts |
| Day 11 | [day-11.md](day-11.md) | Build an MCP server you will actually keep using |
| Day 12 | [day-12.md](day-12.md) | How an MCP server asks you a question now that it cannot call you |
| Day 13 | [day-13.md](day-13.md) | The confused deputy living inside your agent |
| Day 14 | [day-14.md](day-14.md) | A small client that asks my MCP server questions about a repo |
| Day 15 | [day-15.md](day-15.md) | Chains break. Why LangGraph exists |
| Day 16 | [day-16.md](day-16.md) | By default, LangGraph keeps only the last write |
| Day 17 | [day-17.md](day-17.md) | The conditional edge that replaces your if |
| Day 18 | [day-18.md](day-18.md) | The loop needs a limit the model does not control |
| Day 19 | [day-19.md](day-19.md) | How an agent survives being killed halfway |
| Day 20 | [day-20.md](day-20.md) | Interrupt, inspect, resume: keeping a human in the loop |
| Day 21 | [day-21.md](day-21.md) | The whole explorer, rebuilt as a graph with an approval gate |
| Day 22 | [day-22.md](day-22.md) | Memory is three different problems. Stop calling it one |
| Day 23 | [day-23.md](day-23.md) | Retrieval should be a tool, not a stage |
| Day 24 | [day-24.md](day-24.md) | I split one repository between five agents. Count the edges first |
| Day 25 | [day-25.md](day-25.md) | Evals: how do you know your agent got worse? |
| Day 26 | [day-26.md](day-26.md) | Observability: tracing a run you can actually debug |
| Day 27 | [day-27.md](day-27.md) | My agent is free. I built a spending limit anyway |
| Day 28 | [day-28.md](day-28.md) | Seven ways my agent failed without an error |
| Day 29 | [day-29.md](day-29.md) | The line I refuse to cross: it writes docs, never code |
| Day 30 | [day-30.md](day-30.md) | 30 parts, one agent, and six things I would do differently |

## Tools

[TOOLS.md](TOOLS.md) explains every tool and command family the series uses: uv, python, pytest,
ruff, mypy, git, the shell, the MCP inspector, the claude command line, and the libraries the
project depends on, with what each flag does and the day it first appears.
