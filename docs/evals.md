# The eval

An eval is a fixed set of answers and a program that compares the agent's work with them. This one is small. It scores a map by
five things that a program can check.

| Axis | What it asks |
|---|---|
| `real_names` | what share of the symbols in the map exists in the file it names |
| `right_lines` | what share of them has the right line |
| `used_names` | how many of the 10 names that are used most does the map have |
| `used_files` | how many of the files that define those names does it have |
| `real_evidence` | what share of the claims names a file that exists, and no line after its end |

The score is the plain mean. No model grades anything.

## Where the answers come from

    uv run python -m cartographer.scoring key httpx ~/targets/httpx > evals/httpx-key.json

The key is computed. The program reads every Python file outside the package, and counts in how many files each name of the package
is used, as `httpx.Client` or `from httpx import Client`. The first ten are the key. Ties go by the alphabet. No person and no model
chose the names, and running it again gives the same file. The rule for choosing them is a decision, and so are the five axes.

The key belongs to one commit. If the repository is at another one, or has changes, nothing is scored.

It is not perfect. "Used most" here means used in the most test files, so `MockTransport` is in the key of httpx, and `get` is not.

**A leading `httpx.` is allowed** in a name. The same goes for `click.`. The tables in `docs/week-three.md`, `docs/memory.md` and
`docs/retrieval.md` use this rule too, so they can be compared. The check on Days 17 and 18 still counted it as wrong; see `docs/cycles.md`.

## What is a matter of opinion

`evals/httpx-judgement.json` lists the files to read first and the path of a request. **An AI model (Claude) wrote it from the source,
before the runs. No person has reviewed it.** It is not part of the score, and the scoring program does not read it.

## Does it notice a weaker agent?

31 December 2026, httpx `0.28.1`, free model. The keys, the scoring program and the rule were fixed before the first request. Two normal scans with
14 turns, and two with 3 turns. Nothing else was different. One after the other, 56 requests, none repeated.

The rule: the eval noticed it if both weaker scans have a lower mean than both normal ones.

| | Normal 1 | Normal 2 | Weaker 1 | Weaker 2 |
|---|---|---|---|---|
| Exploring turns allowed | 14 | 14 | 3 | 3 |
| Requests | 19 | 18 | 9 | 10 |
| Tokens in | 450,108 | 407,054 | 110,736 | 95,760 |
| Names that exist | 1.00 | 1.00 | 1.00 | 1.00 |
| Lines that are right | 1.00 | 1.00 | 1.00 | 1.00 |
| Most used names found | 0.50 | 0.50 | 0.40 | 0.40 |
| Their files found | 0.67 | 0.50 | 0.50 | 0.33 |
| Evidence that points at something | 0.95 | 0.89 | 1.00 | 1.00 |
| **Mean** | **0.823** | **0.778** | **0.780** | **0.747** |

**It did not notice.** Weaker 1 has 0.780, and Normal 2 has 0.778. The normal scans used about four times the tokens.

    uv run python -m cartographer.scoring compare evals/httpx-key.json ~/targets/httpx \
        normal-1.json normal-2.json -- weaker-1.json weaker-2.json

There are two ways to read this, and four scans cannot decide between them:

- 3 turns are enough for this library, and the agent did not get worse.
- It got worse in a way that these five axes do not see.

What was visible after the fact, and does not change the result:

- `used_names` alone would have told them apart, by one name of ten: `Timeout`. With five axes, one may differ by chance.
- `real_evidence` worked against the normal scans. Each had one claim that rests on a list of files and not on a file.
- `real_names` and `right_lines` were perfect in all four. They cannot show a difference here.
- In the judgement file, which does not count, the normal maps have 5 and 5 of its 5 files, and the weaker ones 4 and 3.

**What four scans can and cannot show.** If both setups were really the same, the rule would still say "worse" in one of six cases.
So even a yes would have been weak. To see a small drop, many more scans are needed, on more than one repository.

## The saved maps of click

Thirteen finished maps from Days 15 to 24, scored with `evals/click-key.json`. It took no requests. The mean goes from 0.74 to 0.96.

       real_names    right_lines     used_names     used_files  real_evidence        overall
             1.00           1.00           0.80           1.00           1.00           0.96  15-graph.json
             1.00           0.96           0.70           0.50           0.89           0.81  15-three-calls.json
             1.00           0.89           0.80           0.75           0.45           0.78  16-graph.json
             1.00           1.00           0.70           0.50           0.92           0.82  18-loop.json
             1.00           0.87           0.80           1.00           1.00           0.93  19-between-steps.json
             1.00           1.00           0.40           0.50           0.78           0.74  19-inside-a-step.json
             1.00           1.00           0.80           0.75           1.00           0.91  20-gate.json
             1.00           0.77           0.80           1.00           1.00           0.91  21-old-script.json
             1.00           0.95           0.70           0.50           1.00           0.83  21-server.json
             1.00           1.00           0.40           1.00           1.00           0.88  22-memory.json
             1.00           0.94           0.80           1.00           1.00           0.95  22-no-memory.json
             0.75           0.75           0.80           0.75           1.00           0.81  23-search.json
             1.00           1.00           0.60           1.00           1.00           0.92  24-one-24-turns.json

These maps were made with different code, prompts and limits, so this is not a trend, and not the noise of one setup. The author of
the axes, an AI model, had seen these maps before. The key itself is computed.

## To score your own scan

    uv run cartographer --show --json REPO_ROOT > map.json

prints the waiting map as JSON. It does not answer the question.
