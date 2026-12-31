# The loop, and what stops it

    START -> explore -> digest -> synthesise -> END      label "done" or "exhausted"
                          ^            |
                          +-- expand <-+                 label "expand"

After the follow-up reads the files the map named, the digest is built again from everything read so far, and the
map is written again.

Docs: https://docs.langchain.com/oss/python/langgraph/errors/GRAPH_RECURSION_LIMIT

## What is checked after each map

| Check | Who controls it | Result |
|---|---|---|
| `questions` is empty | the map, which the model writes | `done` |
| `passes >= max_passes` (2) | the graph counts | `exhausted` |
| `calls >= max_calls` (24) | the graph counts | `exhausted` |
| `recursion_limit` | LangGraph counts steps | an error, and no map from `invoke` |

- The first check comes first, so a scan that settles its last question on its last pass is `done`.
- The call limit is checked before a pass starts. A pass that has started is finished, so a scan can go over 24 by
  up to one pass.
- `calls` is the sum of what each node spent, so a second scan in the same process starts from zero.
- `backstop` sets the recursion limit to 16 for two passes. The longest allowed scan takes 9 steps. If this limit
  is ever hit, one of the other two is broken.

## A loop that never ends, caused on purpose

`tests/test_cycles.py` scripts a model whose follow-up always opens the wrong file, so the same question comes back
every time. With both limits set far out of reach, only LangGraph stops it, and `invoke` raises
`GraphRecursionError` instead of returning a map. With the normal limits the same script stops after two passes and
keeps the map.

On `langgraph` 1.3.6 the built-in limit is 10,007 steps. A pass here is three steps, so that would be more than 3,300
passes. This is arithmetic. Nobody ran it.

No real run has needed the limits yet. Both runs below stopped as `done` after one pass.

## Long maps

One scan of click on Day 17 failed because its map did not fit in 8,192 tokens. The first idea was to limit the number
of symbols. The saved reply showed something else: 24 symbols took about 4,100 characters, and 124 findings took
more than 22,000 before the text was cut off.

So the map may now list at most 20 findings. The limit is in the instruction and in the response schema
(`maxItems`). It is a request to the model and the provider. A longer list is still accepted, because rejecting it
would only cost another long reply.

The same notes were sent again with the new limit: 27 symbols, 20 findings, 3,276 tokens, finished in one request.

## Real runs

31 December 2026, click `8.5.0`, `nvidia/nemotron-3.5-super-vl:free`, `CARTOGRAPHER_MAX_TOKENS=8192`. The three runs were planned
first, and none was repeated. Names and lines were compared with click's syntax tree.

| | Requests | Tokens in | Stopped |
|---|---|---|---|
| The map request that failed on Day 17 | 1 | 45,269 | finished |
| The loop, from the map saved on Day 16 | 6 | 74,856 | `done` after 1 pass |
| A fresh scan | 20 | 402,547 | `done` after 1 pass |

### Did going back correct the map?

Day 17's follow-up found three names in the Day 16 map with a `click.` prefix that the files do not have, and two of
them with a wrong line. In the map written again:

| | Day 16 map | Written again |
|---|---|---|
| `echo` | `click.echo`, line 70 | `click.echo`, line **252**, correct |
| `get_current_context` | `click.get_current_context`, line 42 | `click.get_current_context`, line **20**, correct |
| `prompt` | `click.prompt`, line 138 | `click.prompt`, line 168, correct |
| Symbols with a wrong line | 4 of 35 | 1 of 30 |
| Names with the prefix | 7 of 35 | **30 of 30** |

The lines were corrected. The names were not: the prefix spread to every symbol. `click.echo` is how a user of the
library writes it, but `read_python_symbol` cannot find that name in the file.

**Corrected on Day 25:** a leading `click.` is not a wrong name. It is how a user of the library writes it, and the eval allows it.
By that rule all names in both maps exist in the file they name, and what going back changed is the lines. One of the 30 names,
`click.Exit`, is in the file but is not offered to users under that name.

### The fresh scan

The first map named 34 symbols, 12 of them in three files that had not been read. All 34 names and lines were already
right. The second map named 37 symbols, all in files that had been read, and put the prefix on 4 of them.

So the loop did its job, which is to read every file the map names. By this check it did not make that map more
accurate. The way back cost 4 of the 20 requests.

## What a pass costs

Each map request carries everything read so far. In the fresh scan the first one was 39,277 tokens and the second
45,545.

As arithmetic: if every pass read as much as the first exploration, the map requests would cost 1, then 2, then 3
units, which is `N(N+1)/2` units for N maps. In these runs a follow-up read far less than that, so the growth was
small.

## Known gap

`symbols` in the state keeps every symbol from every map, so names from an earlier map stay in it. The saved map is
`repo_map`, which holds only the last one.
