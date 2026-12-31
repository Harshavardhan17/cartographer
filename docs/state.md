# The scan's state

`src/cartographer/state.py` holds the state schema, and with it one rule for each key: what happens when the
key is written twice.

Docs: https://docs.langchain.com/oss/python/langgraph/graph-api

## The schema

| Key | Rule | Why |
|---|---|---|
| `root`, `max_turns` | overwrite | settings, written once by `start` |
| `transcript` | append (`operator.add`) | a later pass adds messages |
| `visited` | `union` | a file read twice is still one file |
| `symbols` | `by_location` | one record for each `(file, name)`; the later description wins |
| `asked` | append (`operator.add`) | a repeated question means a pass did not answer it |
| `digest`, `questions`, `repo_map` | overwrite | worked out again from the current state |

A rule is a **reducer**: `reducer(left, right)`, where `left` is what the state holds and `right` is what the
node returned. A key with no reducer is overwritten.

`visited` lists files whose code came back from `read_file` or `read_symbol`. A refused read does not count, and
neither does an outline.

## Two reads, one key

Run on 31 December 2026 on click `8.5.0` (`8b19813f`), with `nvidia/nemotron-3.5-super-vl:free`. The overwrite was caused on
purpose: two real explorations, one after the other, each wrote the files it had read to the same two keys.

| | After the first step | The second step wrote | At the end |
|---|---|---|---|
| Key with no reducer | 5 files | 5 files | **5 files** |
| Key with `union` | 5 files | 5 files | **9 files** |

- Nine different files were read. `src/click/core.py` was read by both.
- The plain key lost `pyproject.toml`, `README.md`, `src/click/__init__.py` and `src/click/decorators.py`. Nothing
  was raised or logged, and its length was 5 before and after.
- 14 requests, 208,873 tokens in. One run.

This is not a fault in the project's graph. No key in it is written by two steps yet.

## Observed with langgraph 1.3.6

- Two nodes in a row, writing `['a']` then `['b']`: the plain key ends as `['b']`, the `operator.add` key as
  `['a', 'b']`.
- The starting value goes through the reducer too: `left = []  right = []`, before any node runs.
- Two nodes in the **same** step that write a key with no reducer raise `InvalidUpdateError`. The silent case is
  one step after another.
- A node that returns `[]` for a key with no reducer empties it.

## A real scan

`python -m cartographer.graph` on click, with `CARTOGRAPHER_MAX_TOKENS=8192`: 16 requests, 423,238 tokens in.

    state      messages   0  visited   0  symbols   0  open  0  asked  0
    state      messages  85  visited   6  symbols   0  open  0  asked  0
    state      messages  85  visited   6  symbols   0  open  0  asked  0
    state      messages  85  visited   6  symbols  35  open  0  asked  0

**`open` is 0 because the model marked all 49 of its findings `high`.** In the four maps written on Day 15 and
Day 16, 104 findings of 104 are `high`. (`questions` came from low-confidence findings then. It now lists symbols in
files that were never read; see `docs/routing.md`.) `questions` is only as good as the model's willingness to say it is
unsure, and in those four maps it never was.

## Why not MessagesState

`MessagesState` has one key, `messages`, holding LangChain message objects merged by `add_messages`. This
project's transcript is plain dictionaries, so it would mean converting every message for a rule that is not
needed.
