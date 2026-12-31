# One agent, or one for each folder

    uv run cartographer --by-folder REPO_ROOT

gives each top folder of the repository to an agent of its own. It is not the default.

| Option | Meaning |
|---|---|
| `--by-folder` | one agent for each top folder; files that are in no folder are one part too |
| `--turns N` | exploring turns, for all agents together (14) |
| `--passes N` | how many second looks are allowed, 0 to 2 (2) |
| `--at-once N` | how many agents run at the same time (1) |

## How it works

    START -> explore_part (one for each folder) -> digest -> synthesise -> approve -> publish -> END

Everything after exploring is the same graph: the same limits, the same question for a person, the same saved scan. The
turns are divided, so that all agents together get no more requests than one agent would. A second look is one agent, and it
may open everything. If the scan dies, only the agents that had not finished run again.

## What keeps the agents apart

- **Files.** Each agent can open only its own files. The check is in `tools.resolve`, after all the old ones, so every tool that
  opens a file inherits it. `list_files` still shows every name.
- **The setting belongs to the thread.** It is a `ContextVar`, not a global. A test runs five agents that wait for each other, and
  each still sees only its own files.
- **The root is shared, and is the same for all.** `tools.SANDBOX` is one global for the whole process. All agents of a scan set it to
  the same folder, and the test checks it while all five are running. Two scans of different repositories must not run in one
  process. The command runs one, and the MCP server holds its lock for a whole scan.
- **Text from outside.** What each agent read is fenced with its own marker before the map is written.

## Count the imports first

    uv run python -m cartographer.imports REPO_ROOT

counts pairs of files where one imports the other, and how many of those pairs a split would separate. It needs no model.
click `8.5.0`, 130 files:

| Split | Parts | Imports cut, of 153 |
|---|---|---|
| Files in turn | 2 | 78 (51%) |
| Files in turn | 5 | 129 (84%) |
| Files in turn | 10 | 145 (95%) |
| Neighbours, same size | 2 | 93 (61%) |
| Neighbours, same size | 5 | 122 (80%) |
| Neighbours, same size | 10 | 132 (86%) |
| **By top folder** | 5 | **92 (60%)** |

Splitting by folder cuts the fewest here. All 61 imports inside `src` stay together, because one agent gets all of `src`. The 92
that are cut go from the tests (79) and the examples (13) into the library.

**How it counts.** It reads the syntax tree of each Python file, also imports inside functions and under `TYPE_CHECKING`, and
resolves relative ones. A pair counts once, however often it is imported.

**What it misses:**

- `import click` counts as a link to `click/__init__.py`. That is 52 of the 92. Which file the code really needs is not known.
- Calls, inheritance and shared data are not counted.
- Imports made from a string are not seen.
- Links that are not imports. A page of documentation about `Command` depends on `core.py`, and the count says it depends on
  nothing.

## One real scan of each

31 December 2026, click `8.5.0`, free model, planned before the first request, one run each. 48 requests in all, no rate limit.

The same for both: commit, model, settings, reply cap of 8,192 tokens, the four default tools, empty memory, no second look, and
at most 25 exploring requests.

| | One agent | Five agents |
|---|---|---|
| Exploring requests, of 25 | 19 | 25 |
| Tokens in, exploring | 1,527,663 | 578,116 |
| Files opened, of 130 | 115 | 126 |
| Calls refused, "belongs to another agent" | 0 | 89 |
| Tokens into the map writer, first try | 401,529 | 340,535 |
| Replies from the map writer | 1 | 3, all cut off at 8,192 tokens |
| Map | 41 symbols | **none** |
| Names and lines right, by the rule of `docs/evals.md` | 41 and 41 | |

**The five agents produced no map.** They finished exploring. Then the map writer's reply was cut off at the reply cap, three
times at the same character. The scan is saved at that step. It was not run again.

This does not show that splitting caused it. One agent failed in the same way on Day 17. The
map writer had fewer tokens to read here than with one agent.

**The five read more for less.** They opened 126 files with 578,116 tokens. The single agent opened 115 with 1,527,663. (It also opened `LICENSE.txt`, which is not among the 130.) Five short
conversations are sent again less often than one long one.

**89 calls asked for a file of another agent.** 34 came from the agent with `README.md`, 37 from the one with `docs`, and 18 from
the one with `tests`. The first two have no Python imports into `src` at all, so the count did not predict 71 of the 89.

## What was not the same

- The five were told about each other and got a list of their files.
- One agent cannot use the turns another left over. The single agent stopped by itself after 19 requests.
- The map writer got five conclusions, not one.
- The agents ran **one after the other**, and requests started at least four seconds apart, in both runs. The free model
  allows 20 requests a minute. So time was not compared, and whether five at once would be faster was not tested.

One run each, one repository, one model. The single agent's map was checked for names and lines, not for whether its claims
are true.
