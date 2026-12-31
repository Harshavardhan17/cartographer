# Routing

This page describes the graph as it was on Day 17, when it could go back once and then ended. It now loops; see
`docs/cycles.md`. The decision below is the same.

    START -> explore -> digest -> synthesise -> END            label "done"
                                            \-> expand -> END  label "expand"

Docs: https://docs.langchain.com/oss/python/langgraph/graph-api

## The decision

`route_after_synthesis` reads one key, `questions`, and returns a label. It writes nothing and calls no model.

`questions` lists the symbols the map names in files the scan never read. That is worked out by comparing two
lists, so no model has a say in it.

It used to list the findings the model marked as low confidence. In four real maps the model marked 104 findings
and none of them low, so a branch on confidence would never have run.

What this does not catch: a file counts as read even if only a part of it was read, and a wrong claim about a
file that was read is not noticed.

## What happened on real repositories

31 December 2026, `nvidia/nemotron-3.5-super-vl:free`, `CARTOGRAPHER_MAX_TOKENS=8192`. The first two runs were planned before
either was started, and neither was repeated.

| Run | Result | Branch | Requests | Tokens in |
|---|---|---|---|---|
| httpx `0.28.1`, a full scan | 25 files read, 24 symbols named, all in files it had read | `done` | 12 | 618,565 |
| click `8.5.0`, a full scan | **failed**: the map was cut off at 8,192 tokens, three times | never reached | 14 | 374,222 |
| click, **from the map saved on Day 16** | 7 of 35 symbols were in 4 files nobody had read | `expand` | 5 | 21,240 |

- **No fresh scan has taken the `expand` branch yet.** The third run is not a fresh scan. It put Day 16's saved map
  and file list into the graph right after `synthesise`, and let the router and the follow-up run for real.
- The follow-up read all four files, and `questions` went from 7 to 0.
- In the click scan, each repair attempt was cut off at the same limit. Repairing cannot shorten a map that is too
  long for the cap.

## What the follow-up found

Checked against click's source:

| The map said | The code says |
|---|---|
| `click.echo` at `utils.py:70` | `echo`, at line 252 |
| `click.get_current_context` at `globals.py:42` | `get_current_context`, at line 20 |
| `click.prompt` at `termui.py:138` | `prompt`. Line 138 is where its first overload starts |
| four exceptions in `exceptions.py` | names and lines are right |

**Corrected on Day 25:** a leading `click.` is how users write a name, so the three names are fine. Two lines are wrong, 70 and 42.

The follow-up reported all of these. It also gave 31 as the right line for `get_current_context`, which is wrong. A
second look finds mistakes and can make its own.

**None of it reaches the map.** The follow-up's answer goes into the transcript, and nothing writes the map again.

## Observed with langgraph 1.3.6

- `add_conditional_edges(source, path, path_map=None)`. Passing `then=` is a `TypeError`.
- A label that is not in `path_map` is a `KeyError` when that branch is taken.
- A node with a static edge to `right` that also returns `Command(goto="left")` runs both: `chooser`, `left`,
  `right`. A conditional edge next to a static edge does the same.
- A leftover static edge to `END` next to a conditional edge changes nothing in the run. It does put a wrong arrow
  in the drawing.
- A node that returns `Command` without the `Command[Literal[...]]` annotation still goes to the right place. Only
  the drawing is wrong: it shows an edge to `END`.

## Conditional edge or Command

Use a conditional edge when the choice can be read from the state. Use `Command` when one node has to update the
state and choose where to go in the same step. The docs say not to mix either with a static edge on one node.
