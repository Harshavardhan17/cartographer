# A person approves the map

`cartographer` does not write a map until a person says yes. It stops, saves the question, and exits. The
answer can come later, from another terminal.

    cartographer --show REPO_ROOT                  print the map that is waiting
    cartographer --approve REPO_ROOT               write it to maps/
    cartographer --reject "what is wrong" REPO_ROOT   send it back once

Run them in the folder where the scan was started. Docs: https://docs.langchain.com/oss/python/langgraph/interrupts

## What each answer does

| Answer | Requests to the model | Then |
|---|---|---|
| approve | 0 | this exact map is written to `maps/`, its claims are remembered (`docs/memory.md`), and the saved scan is deleted |
| reject, with a reason | at most 18 | one more look at the code, one new map, and the same question again |
| none | 0 | it waits, for as long as the file is there |

- A rejection writes nothing to `maps/`.
- The reason goes to the model twice: as the task for the second look, and next to the notes the new map is written
  from. The new map is written from scratch. It does not see the old one, so the reason has to make sense on its own.
- A map is never written over an older one. If `maps/click.md` exists, the new one is `maps/click-2.md`.

**While nobody answers, the checkpoint file stays on disk.** It holds source code from the repository and everything the
model wrote. For the scan below it is 19 MB. See `docs/durability.md` for where it is and how to delete it.

## Who is asked

Everything that maps a repository stops at this question, the MCP server too. The server can show a waiting map and cannot
answer the question; see `docs/week-three.md`. A program that calls `graph.SCAN` directly gets a map without a question, and
writes nothing.

## A real scan that is waiting

31 December 2026, click `8.5.0` (`8b19813f`), `nvidia/nemotron-3.5-super-vl:free`, `CARTOGRAPHER_MAX_TOKENS=8192`. One scan, 20
requests, 2,836,001 tokens in. It went back once for three unread files, wrote its map again, and stopped at the
question. Nothing was written to `maps/`, and the process ended.

What a check of that map against click's source found, before anyone answered:

- All 15 symbols are in the file the map names. Fourteen line numbers are right. `click.group` points at line 262,
  where its first overload starts; the function itself is at 293.
- All 15 names have a `click.` prefix that is not in the files. `click.CliRunner` does not exist for users either: it is
  `click.testing.CliRunner`.
- `src/click/types.py`, 1,422 lines of parameter types, is not in the map's files or symbols.
- The data flow says that `main` calls `parse_args`. `make_context` does.
- Two claims cite files the scan never opened, `_utils.py` and `shell_completion.py`. It only saw their outlines.
- All 14 claims are marked high confidence. None was found to be false.

### The answer

Approved. The author was shown the map and the list above, and said yes, without a reason. No request was made, and
`maps/click.md` was written exactly as shown, wrong names included. The gate asks for a reason only when the answer is no.

## Observed with langgraph 1.3.6

- `interrupt(value)` inside a node stops the run. `get_state(config).interrupts` holds the value, in any process that opens
  the same checkpoint file. `Command(resume=answer)` runs the node again from its first line, and this time `interrupt`
  returns the answer. So nothing before it should have an effect.
- Without a saver it does not raise. `invoke` returns with the question in `__interrupt__`, and there is nothing to
  resume.
- `interrupt_before=["approve"]` also stops the run, but `.interrupts` is empty: no question, no value. The docs
  recommend it for debugging and not for approvals.
- Continuing a waiting run with `None` stops at the same question again.
