# What it writes, and where

cartographer reads a repository and writes a document about it. It never changes the repository.

| It writes | Where | When |
|---|---|---|
| `NAME.md` and `NAME.json`, the map | `maps/`, in the folder where you started it | after a person said yes |
| saved scans, notes, the search index, traces, the price list | `.cartographer/`, a private folder | while it works |
| `transcript.json` | the folder where you started it | only `python -m cartographer.agent`, a command for developers |

A map is a new file each time. An older one is never replaced.

## Not inside the repository

If one of these folders would be inside the repository that is being read, the command stops **before the first request**, and nothing is written:

    .../click/maps would be inside .../click, the repository that is being read. Nothing was written.
    Start from another folder, or add --write-inside if you want the map there.

**This is new since Day 29.** Before, `cd click && cartographer .` put `maps/` and `.cartographer/` into click. Git ignored only the second one.

- **The map** goes into the repository only with `--write-inside`. The scan and the approval each need it.
- **The private folder** holds source code. It goes there with `--write-inside`, or if you name a folder yourself in `CARTOGRAPHER_STATE_IN`.
- **The MCP server** has no such option. If an editor starts it inside the repository, add `--env CARTOGRAPHER_STATE_IN=/a/folder`.
- **A scan that is already saved inside** can still be shown, continued, rejected or deleted. Approving it needs the option.

Links are followed first. A `maps` folder that is a link into the repository counts as inside.

## What proves it

`tests/test_boundary.py`, with a scripted model and no network:

1. **A list of every place in the package that can write.** There are ten. The test reads the syntax tree of the package and fails if there is an eleventh, or one less.
2. **A list of every argument that a model can fill in,** for the tools of the agent and of the MCP server. None of them is something to be written. A new tool or argument fails
   the test until someone has looked at it.
3. **Before and after.** A repository is scanned, approved, and used through the server. Then the content, the permissions and the time of every file are compared, `.git` included,
   and what git says about it.
4. **Python as a witness.** During a whole scan, Python reports every file that is opened for writing, also by libraries. None is inside the repository.

The same comparison was made on copies of click `8.5.0`, 225 files and folders, with a scripted model. The code from Day 28 changed one of them. The code from Day 29 changed none.

**It found something.** cartographer asks git if there are uncommitted changes. `git status` writes to `.git/index` when the times of files have changed. So a scan could change a file
in the repository, although only one that git keeps for itself. Now git is started with `--no-optional-locks`, which switches that off.

## What it is not

- **Not a sandbox.** The process runs with your rights. If its code tried to write somewhere, nothing would stop it.
- **Not a protection against someone who changes the code.** They can change the list too. The test makes that visible in a diff. It does not prevent it.
- **Not complete.** The list knows the usual ways to write in Python. The witness knows what happened in one scripted scan, and not what could happen.
- **Two commands for developers do not check the folder:** the one that saves the public price list, and the one that compares two ways to search. Start them somewhere else.
- **Another program runs.** `git` is started for three questions: which commit, which changes, which branches and tags.
- **Not a promise about the text.** A map can be wrong, and a person can copy a wrong sentence into code.

## Why the line is there

This is an opinion. A wrong sentence in a map is read by someone who has the code next to it, and can check it. A wrong line in the code runs, and others build on it. An agent that does not
know when it is wrong should do the first and not the second. Other projects draw this line elsewhere, with good reasons.
