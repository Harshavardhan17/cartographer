# The scan as a graph

*From Day 15, when both versions existed. `mapper.map_repo` was removed on Day 21; `docs/week-three.md` describes the
graph as it is now.*

`src/cartographer/graph.py` runs the same three steps as `mapper.map_repo`, declared as a LangGraph
graph. It adds no prompt, no HTTP call and no parsing.

Docs: https://docs.langchain.com/oss/python/langgraph/overview

## The graph

| Node | Reads | Writes |
|---|---|---|
| `explore` | `root`, `max_turns` | `transcript` |
| `digest` | `transcript` | `digest` |
| `synthesise` | `root`, `digest` | `repo_map` |

`START -> explore -> digest -> synthesise -> END`, when this was written. There is now one branch after `synthesise`;
see `docs/routing.md`.

## Installed when this was written

- `langgraph` 1.3.6, `langgraph-checkpoint` 4.4.2, `langchain-core` 1.9.8. Adding `langgraph` took the lock
  file from 53 packages to 76.
- One of those is `langsmith`, a tracing client. No `LANGSMITH_` or `LANGCHAIN_` variable was set for the
  runs below.
- `sorted(langgraph.graph.__all__)`: `END`, `MessageGraph`, `MessagesState`, `START`, `StateGraph`,
  `add_messages`.
- One raw `stream_mode="updates"` item: `{'double': {'n': 6}}`.

## What happens when a step fails

Each run mapped click `8.5.0` (`8b19813f`) on 31 December 2026 with `nvidia/nemotron-3.5-super-vl:free`, at most 8
exploring turns and `CARTOGRAPHER_MAX_TOKENS=8192`. The failure was caused on purpose: an exception raised
just before the request that writes the map. Nothing real went wrong.

| | Before the failure | To get a map afterwards |
|---|---|---|
| `mapper.map_repo` | 9 requests, 148,452 tokens in | run again: 10 requests, 176,781 tokens in, 57 s of model time |
| The graph with a saver | 9 requests, 137,511 tokens in | resume: 1 request, 30,871 tokens in, 25 s of model time |

- **The graph failed too**, at the same place. What differed is that the transcript and the digest were
  still there, and the saver knew that `synthesise` was next.
- **The project's graph has no saver yet.** `SCAN` is compiled without one, and then a failure loses
  everything, as it does for the function. The run above compiled the same `BUILDER` with
  `InMemorySaver()`.
- **`InMemorySaver` lives in the process.** This was a failed step in a live program. It would not survive
  the program being killed.
- One run each. The two explorations were not identical, so compare the requests, not the exact tokens.

`tests/test_graph.py` pins both cases with a scripted model: without a saver all three requests are sent
again, and with one only the failed request is.

`python -m cartographer.graph` was also run once with its normal 14 turns: 8 requests, 504,681 tokens in, and
a finished map. The three maps that finished used 2,785, 3,704 and 2,838 output tokens. All are over the
default cap of 2,048, so at the default they would have been cut off.

## The same scan, and how that is checked

With the model scripted and the random fence marker fixed, the graph and the function send the same three
requests, byte for byte, and build the same map. That holds when the scan does not go back for more. Comparing maps alone would prove little, because a scripted
model returns the same map whatever it is asked.

The server still calls `mapper.map_repo`, inside its lock, and puts the read root back afterwards. The graph
does neither, so it is used only from the command line.

## Things to know

- A `TypedDict` is a plain dict at runtime. A missing key is a `KeyError` from the first node that reads it,
  so `start()` is the one place that builds the first state.
- `compile()` runs at import. An edge to a node that does not exist is a `ValueError` when the module loads.
- `StreamMode` has eight values in this version. `updates` and `values` are the two useful here.
  `checkpoints` yields nothing without a saver.
- `mapper.py` binds `post` by name, so a test must replace both `agent.post` and `mapper.post`.
