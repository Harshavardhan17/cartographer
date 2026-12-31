# Week three: one graph

There is one way to map a repository now. The command `cartographer` and the MCP server's `map_repo` both run
`graph.scan`, and both stop at the same question. The three nested calls from week one are gone from the package.

    START -> explore -> digest -> synthesise -> approve -> publish -> END
                          ^            |           |
                          +-- expand <-+-----------+

`expand` is reached when the map names a file nobody read, or when a person rejects the map.

## What each day added

| Day | Added | What it changes |
|---|---|---|
| 15 | the same three steps as a graph | each step has a name, and can be watched |
| 16 | a rule for each key in the state | a later step no longer wipes what an earlier one wrote |
| 17 | one branch | a decision that can be tested alone |
| 18 | a loop with two limits | files the map names get read |
| 19 | the state on disk | a killed scan can be continued |
| 20 | a question for a person | nothing is written before a yes |

It took 26 more packages (53 to 79 in the lock file). `mapper.py` and `graph.py` together are 434 lines. `mapper.py` alone was
124 on Day 14.

## The graph and the old script, measured

Every finished map of click from this week, with the model's own cost and a check against click's syntax tree. "Name in
the file" means that the symbol exists under exactly that name. "Line right" ignores a wrong `click.` prefix.

| Run on click `8.5.0` | Requests | Tokens in | Model time | Symbols | Name in the file | Line right |
|---|---|---|---|---|---|---|
| Day 15, three calls, 8 turns | 10 | 176,781 | 57 s | 27 | 27 | 26 |
| Day 15, graph without the loop | 8 | 504,681 | 117 s | 26 | 18 | 26 |
| Day 16, graph without the loop | 16 | 423,238 | 96 s | 35 | 28 | 31 |
| Day 18, graph with the loop | 20 | 402,547 | 119 s | 37 | 33 | 37 |
| Day 19, killed and continued | 16 | 520,614 | 98 s | 31 | 25 | 27 |
| Day 19, killed earlier and continued | 21 | 469,545 | 97 s | 16 | 12 | 16 |
| Day 20, graph, stopped at the question | 20 | 2,836,001 | 414 s | 15 | 0 | 15 |
| **Day 21, graph, through the MCP server** | 16 | 444,468 | 112 s | 21 | 17 | 20 |
| **Day 21, the old three calls** | 16 | 406,384 | 142 s | 26 | 20 | 20 |

The last two rows were made for this comparison: the same model, the same settings, 14 turns, one after the other, one run
each, planned first. The old script is the code as it was on Day 20.

**They came out about the same.** Nothing was open after the graph's first map, so it did not go back. In that case it
sends the same requests as the three calls, and a test checks that. The differences between the two rows are the model's.

**One difference is not chance.** The old script's map named four symbols in files it had never opened, `types.py`,
`utils.py`, `termui.py` and `testing.py`, and gave all four the line number 0. It wrote that map to disk without a word.
The graph has a check for exactly this. It would have gone back for those files, and then asked before writing.

## What this comparison cannot show

- **Whether the graph makes better maps.** One run each is not enough, and no row stands out.
- **Whether the claims are true, or what is missing.** Only names and lines were checked, by a program.
- **A trend over the week.** The rows differ in turn limits, reply limits, prompts and code.
- **Another repository.** All of this is click.
- **What a person would decide.** The scan from Day 21 stopped at the question and has not been answered.

The graph changes what happens when something goes wrong. Nothing here shows that the answers got better.

## Why the server cannot approve

`map_repo` starts a scan, stops at the question and returns the waiting map. Asked again, it returns the same map without
a request. There is no tool to approve or reject it.

The one who calls an MCP tool is usually a model. A tool called "approve" would let the model that asked for the map also
accept it. So the answer has to come from the command line. `tests/test_server_approval.py` calls every tool with
approving words in every argument, and checks that the map is still waiting.

**This is not a lock.** A model that can also run commands in your terminal can run this one too. The server does not
offer it and does not print the command, but it cannot stop it.
