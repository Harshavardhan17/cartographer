# Memory

A scan can use what an earlier scan of the same repository left behind. There are three kinds of memory here, and they
follow different rules.

| | The transcript | What was opened | What was concluded |
|---|---|---|---|
| Holds | every message of this scan | files, with the symbols or lines that were read | the claims of the last approved map |
| Where | the saved scan, `scans.sqlite` | `memory.sqlite`, table `visits` | `memory.sqlite`, table `conclusions` |
| Saved | after every step | right after exploring, no approval needed | only after a person said yes |
| Why | needed to continue | it records what the agent did | it is a model's opinion about code |
| Stops being used | when the scan is answered | when the file changes | when a file it rests on changes |

## What the next scan is told

    cartographer --memory REPO_ROOT

prints it. If something is remembered, it is added to the first message of the scan. It says that a remembered file must be
opened again before anything is claimed about it. A remembered file does not count as read: if the map names it and this
scan did not open it, the scan goes back, as before. Second looks are not given any memory.

## When a note is not used

- **The file changed.** Every note has a hash of the file's content. If the content is different now, the note is left out,
  committed or not. A file that was written to while it was being read is not noted at all.
- **The reader may not open the file.** Notes go through the same check as every read: inside the repository, no
  dot-prefixed path, a known file type, not too big.
- **It is about another repository.** Notes are kept per folder.
- **A claim does not name its files**, or names one that the scan did not read. It is not saved.

The hash is of the file and not of the commit. In a throwaway copy of click, with notes on five files from 8.5.0:

| Commits back | Notes still used | Files in `src` that are the same |
|---|---|---|
| 0 | 5 | 17 of 17 |
| 1 | 4 | 17 of 17 |
| 5 | 4 | 15 of 17 |
| 20 | 2 | 8 of 17 |
| 100 | 1 | 1 of 17 |

With the commit as the key, every row after the first would be zero. And a commit does not notice an edit that was never
committed.

## Hostile text

Memory lets text from a repository come back in a later scan. File names, symbol names and claims are all text from
outside. So they come back inside the same fence as file contents, with a new marker each time, one line per note, cut at
600 characters. That is mitigation. A model can still follow what it reads. Claims have one more barrier: a person has
seen the map they come from.

A true hash does not make a claim true. It says that the file is the same as when the claim was made.

## Where it is, and how to delete it

`.cartographer/memory.sqlite`, next to the saved scans, in the folder you ran the command in. The folder can only be opened
by you, and git ignores it. It holds paths, symbol names, line ranges and the claims of an approved map. It holds no
source code, but a claim can quote some.

    cartographer --forget REPO_ROOT         what is remembered about one repository
    rm .cartographer/memory.sqlite          all memory, not the saved scans
    rm -r .cartographer                     everything

## One scan without memory, one with it

31 December 2026, click `8.5.0`, the same free model and settings, planned first, one run each. The second scan had the
notes of the first. It had no claims, because nobody approved a map. Both stopped at the question and were not answered.

| | No memory | With the notes |
|---|---|---|
| Requests | 22 | 16 |
| Tokens in | 533,882 | 963,165 |
| Model time | 132 s | 122 s |
| Files opened | 12 | 19 |
| Went back for unread files | once | no |
| Symbols in the map | 16 | 35 |
| Name exists in that file | 16 | 35 |
| Line number right | 15 | 35 |

**The second scan was not cheaper.** It made fewer requests and sent 80% more tokens. It was asked not to list and
search again. It still made the same five `list_files` calls, and asked for the outline of nine files. It opened all 12
files from the notes again, and seven more. `read_file` was used 48 times, against 12. Every request sends the whole
transcript again, so long reads early are paid for many times.

**Its map was longer, and not clearly better.** All names are right in both maps. The first has one wrong line, `click.Group`, and the second has
none. On the score of Day 25 the first map is ahead, 0.95 against 0.88: it has 8 of the 10 most used names, and the second has 4.

A leading `click.` is allowed in a name, as in `docs/evals.md`. All 16 names of the first map have it, and none of the second. One of the 16,
`click.CliRunner`, is in the file, but users cannot use it under that name.

One run each does not show that the notes caused either of these.

**The notes had a fault in this run.** For three of the 12 files the model had not asked for a line range, and the note
said `lines None-None`. It is fixed, and a test covers it. The scan was not run again.
