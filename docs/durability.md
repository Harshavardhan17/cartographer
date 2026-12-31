# Surviving a killed run

`cartographer` saves its state to disk after every step. If the process dies, the scan can continue in
a new one:

    uv run cartographer /path/to/the/repository
    uv run cartographer --resume /path/to/the/repository

The MCP server saves its scans in the same way. If one stops, for example at a rate limit, calling `map_repo` again carries
it on, as long as the repository is still at the same commit.

`CARTOGRAPHER_STATE_IN` names another folder for `.cartographer/`. Use the same one for the server and the terminal.

Docs: https://docs.langchain.com/oss/python/langgraph/checkpointers

## What is on disk, and how to delete it

The file is `.cartographer/scans.sqlite`, in the folder where the command was started. **While a scan is unfinished, it
holds source code from the scanned repository and everything the model wrote.** It is not encrypted.

- The folder is readable only by you, and git ignores it.
- The agent's file tools do not list it and refuse to open it.
- A finished scan also waits here for a person's answer; see `docs/approval.md`. When the map has been approved and
  written, the saved scan is deleted and its space in the file is overwritten.
- To delete everything yourself, the memory in `docs/memory.md` too: `rm -r .cartographer`. Do it if you will not continue an unfinished scan. There may be
  `-wal` and `-shm` files next to the database after a kill, and they hold data too.

## Killed for real

31 December 2026, click `8.5.0` (`8b19813f`), `nvidia/nemotron-3.5-super-vl:free`, `CARTOGRAPHER_MAX_TOKENS=8192`. Two runs, planned
first, neither repeated. Each scan ran in its own process and was killed with `SIGKILL`, which a program cannot catch.
Each was continued in a new process.

| | Killed while waiting for the map | Killed in the middle of exploring |
|---|---|---|
| Requests sent before the kill | 16, the last one unanswered | 5 |
| What was saved | 15 requests' worth: 83 messages, 29 files read | the starting state only |
| Continued at | `synthesise` | `explore` |
| Requests after the kill | **1** | **16**, all five again and the rest |
| Finished | yes | yes |

**A kill costs the step it lands in.** The state is saved between steps, and `explore` is one step with up to 15
requests in it. A saver on disk does not change that. Smaller steps would.

The request limit does not see what a kill lost. In the second run the state counted 16 requests at the end, and 21 had
been sent.

## In memory is not on disk

On Day 15 a failed step was continued with `InMemorySaver`, inside the same running program. That saver keeps its
checkpoints in a dictionary. `tests/test_durability.py` kills a process that uses it, with a scripted model, and the
next process finds nothing to resume. The same test with the file on disk needs only the one missing request.

`MemorySaver` is the same class under an older name.

## Observed with langgraph 1.3.6 and langgraph-checkpoint-sqlite 3.2.0

- `RepoMap`, `Symbol` and `Finding` come back from SQLite as the same records. With the default settings each type
  also logs a warning: "Deserializing unregistered type ... This will be blocked in a future version."
  `checkpoints.py` names the three types, and the warning is gone.
- `durability` is `sync`, `async` or `exit`, and the default is `async`. With `sync` a step's state is written before
  the next step starts. With `exit` it is written when the run ends, so a killed run has nothing.
- `SqliteSaver.from_conn_string()` returns a context manager. Passing it to `compile` without `with` is a `TypeError`.
- SQLite does not overwrite deleted rows unless `secure_delete` is on. Without it, source code was still in the file
  after the scan was deleted.

## Things to know

- A scan is found by the full path of the repository. If the code changes between the kill and `--resume`, the map is
  written from what was read before the change.
- An unfinished scan is not overwritten. Starting the same repository again stops with a message.
- Two scans of the same repository at the same time are not supported.
