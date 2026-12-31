# Tracing a scan

    uv run cartographer --trace REPO_ROOT
    uv run python -m cartographer.tracing

The first records what each step did. The second reads the newest trace and prints it. Without `--trace` nothing is recorded.

<!-- PENDING-RUN: needs opentelemetry-sdk 1.46.2. Until it is installed, `--trace` stops with an import error. -->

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

<!-- PENDING-RUN: one scan, planned in maps/day-26/run.py. Put in: the table of the steps, the first rows of the third table, and the two answers.
Also: do the requests and tokens in the trace equal the separate count at the network call? If not, say so first.
Also: how many private lines were tried and how many were found in the trace. It must be 0. If it is not, that is the result of the day. -->
