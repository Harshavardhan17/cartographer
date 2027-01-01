# Tracing a scan

    uv run cartographer --trace REPO_ROOT
    uv run python -m cartographer.tracing

The first records what each step did. The second reads the newest trace and prints it. Without `--trace` nothing is recorded.

The spans are written by `opentelemetry-sdk` 1.46.2. It is pinned to the version of the API that the MCP library brings.

## What is recorded

A trace is a tree of spans. A span has a name, a start, an end, a parent and some attributes.

| Span | Made for | Attributes |
|---|---|---|
| `scan` | the whole command | |
| `step NAME` | each step of the graph | which pass |
| `decide route_after_synthesis` | the choice after a map was written | what was chosen, open questions, requests so far, pass |
| `chat MODEL` | each request to the model | model asked for, model that answered, tokens in and out, number of messages |
| `execute_tool NAME` | each tool call | the tool, the file if it may be opened, the size of the result, if it was refused |

The names that start with `gen_ai.` follow the OpenTelemetry conventions for generative AI. They are still marked as in development, so
all of them are in one file, `src/cartographer/tracing.py`. Names of our own start with `cartographer.`.

## What never gets in

**No prompt, no file content, no tool result, no map and no key.** There is no switch to turn that on.

- Only the attributes in the list `ALLOWED` are kept, only with the expected type, and only as one short line. The list is applied when a span is
  filled, and again when it is written to the file.
- A path is recorded only if the reader may open that file. What a tool was asked for is not recorded otherwise. A search text or a wrong path
  could be anything.
- **An error leaves its type and not its message.** OpenTelemetry records the message and the stack by default. Here that would have been a leak:
  the question for a person stops the graph with an exception, and that exception contains the whole map.

File names of the repository are in the trace. If those are secret, do not share it.

So `step approve` shows `GraphInterrupt`. That is the normal end of a scan that waits for an answer.

## Where it is

`.cartographer/traces/`, in the same private folder as the saved scans, one file for each scan, ignored by git. `rm -r .cartographer/traces` deletes
them. They are not deleted when a map is approved. Nothing is sent anywhere.

The tracer is our own, and the global one of OpenTelemetry is not touched. The MCP library in this project also makes spans, with the global one. If
we set it, its spans would land in this file, and the list above would be the only thing between them and the disk.

## What the reader prints

1. The tree, with time and tokens.
2. A table of the steps: requests, tokens in, share, seconds.
3. The tool results that cost the most. A model has no memory between requests, so every request sends the whole conversation again. A result of
   10,000 characters that is followed by 9 requests is sent 9 times. The table counts that. It counts characters, because the provider reports tokens
   only for a whole request.

## One real scan

The question was fixed before the scan: *which single tool result put the most text into the requests, counted once for each request it was sent
in, and which step used the most input tokens?*

1 January 2027, click `8.5.0`, free model, planned first, one run. 20 requests, 579,569 tokens in, 14,285 out. It went back once for six symbols
in files it had not read, and stopped at the question. It was not answered.

| Step | Pass | Requests | Tokens in | Share |
|---|---|---|---|---|
| explore | 0 | 15 | 424,765 | 73% |
| write the map | 0 | 1 | 58,986 | 10% |
| second look | 0 | 3 | 25,440 | 4% |
| write the map | 1 | 1 | 70,378 | 12% |

| Tool result | Characters | Times sent | Total | Share |
|---|---|---|---|---|
| `outline` of `core.py` | 7,465 | 15 | 111,975 | 7% |
| `read_file`, `pyproject.toml` | 6,970 | 15 | 104,550 | 6% |
| `read_symbol` in `core.py` | 8,361 | 12 | 100,332 | 6% |
| `read_file`, part of `core.py` | 8,159 | 12 | 97,908 | 6% |
| `read_file`, `__init__.py` | 6,193 | 14 | 86,702 | 5% |
| ... | | | | |
| `read_symbol` in `parser.py` | 13,028 | 3 | 39,084 | 2% |

There were 126 tool results. The table shows the first five and number ten.

- **Which tool result?** The outline of `src/click/core.py`. It came early, so it was sent 15 times. It is 7% of all tool text that was sent.
- **Which step?** Exploring, with 73% of the input tokens.
- **The largest result is only number ten.** It has 13,028 characters, but it came in the second look and was sent three times.

**Found afterwards, and not part of the question:** no single result explains the run. But 102 of the 126 results are from `core.py`, and together
they are 70% of the tool text that was sent.

**The second count agrees.** Requests and tokens were also counted at the network call: 20 and 579,569, the same as in the trace.

**Nothing private was found.** 3,031 different lines of 30 or more characters, from the conversation, the prompt and the map, were looked for in the
trace file. None was in it. The file has 156 spans and 54,983 bytes.

The map has 15 symbols. All names and lines are right by the rule of `docs/evals.md`, and it scores 0.89.

What this does not show: why the scan of Day 20 was so large. That one was not traced. The seconds in this trace are not the speed of the
agent either, because the runner kept at least four seconds between two requests.
