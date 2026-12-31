# Failures without an error

Seven things went wrong in real scans of this project, and nothing stopped or complained. Each was found later, by reading or by counting.

| # | Day | What happened | Why nothing said so | Guard today |
|---|---|---|---|---|
| 1 | 24 | Two replies in one scan were cut off in the middle | The field that says so was never read | **new:** the model is told |
| 2 | 24 | One reply asked for 121 places past the end of files, one after the other | Each refusal was a normal answer | **new:** after 8, the rest is not run |
| 3 | 21 | The old script put four symbols with line 0 in its map, from files it never opened | The map had the right form | yes, since Day 18: the scan goes back and reads them |
| 4 | 22 | Three notes for the next scan said `lines None-None` | It is a valid sentence | fixed, with a test |
| 5 | 23 | Two new search tools were offered in every request and never used | Not using a tool is allowed | **none** |
| 6 | 16 | It marked 104 of 104 findings with high confidence | "high" is an allowed value | **none:** nothing depends on that field |
| 7 | 27 | The meter printed `$0.0000`, and would have for any model | Zero is a number | fixed: the cost is read from the answer |

Two of the seven still have no guard.

- **Tools that are not used.** A trace or a count shows it. The agent cannot know that a tool would have helped.
- **Confidence.** The model's own opinion of its work did not tell good claims from bad ones, so nothing reads it. It is still in the map.

## One more, which was loud and said the wrong thing

On Days 8, 17 and 24, a map was longer than the reply limit and was cut off. That did raise an error: *not JSON*. So the program asked the model to repair its
JSON. The model wrote the same long map again, and it was cut off again. Three times on each day. The JSON was never the problem.

## The three guards

They are in `src/cartographer/guards.py`. None of them turns a failure into a success. Each one stops with a reason, or tells the model.

**A reply that was cut off.** The provider says why a model stopped, in `finish_reason`. If it says `length`:

- A map is refused at once. There is no repair, because the same request would be cut again. The scan is saved, and can go on with
  `--resume` after `CARTOGRAPHER_MAX_TOKENS` is raised.
- A reply with tool calls is used, because the calls that arrived are whole or give an error of their own. The model is told that it was cut off, and to ask for less.
- The last answer of an exploration is kept and marked. Whoever writes the map can see that something is missing.

**A repair that fails in the same way twice.** It stops. Errors about broken JSON are compared without their position, because the position moves a little. All other errors must be
exactly the same.

**Refused calls in a row.** After 8 refused calls in one reply, the rest of that reply is not run. Each call still gets an answer, which says so and gives the reason of
the last refusal. The next reply starts at zero.

## Where the number 8 comes from

From 29 saved explorations with 220 replies that had tool calls. In the 23 that are not one of the two cases below, there were never more than **3** refused calls in a row
in one reply. In the scan with the failure, there were **121**. The split scan of Day 24, where agents asked for files of others, had 17 or 18 in three of its five
explorations. Eight is between, and nearer to the healthy side.

Then all of them were run through the guards again, offline:

| Saved | Result |
|---|---|
| 23 explorations | nothing changes |
| the scan with 121 refusals | 113 calls are not run. All 113 had been refused |
| the five explorations of the split scan | 46 calls are not run, in three of them. All 46 had been refused |
| 9 cut answers of Days 8, 17 and 24 | they stop after the first answer, or after the second if `finish_reason` is missing |

**That scan with 121 refusals made a good map in the end:** 41 names and 41 lines were right. The guard would not have stopped it. It would have told the model earlier.

`finish_reason` was not saved with these explorations. (The request logs of Days 14 to 18 have it, and those of Day 17 say `length` three times. Corrected on Day 30.) For the older scans, a reply counts as cut off if it used the whole reply limit. The three answers of Day 8 were saved whole,
and all say `length`.

## One real scan with the guards

31 December 2026, click `8.5.0`, planned first, one run. 16 requests, 682,122 tokens in, cost 0. It stopped at the question and was not
answered. 68 tool calls, 5 refused, never two in a row. The map has 27 symbols, all names and lines right by the
rule of `docs/evals.md`, and scores 0.88.

**No guard fired.** That shows only that they did not get in the way of this one scan. All 16 answers had a `finish_reason`, so the provider does send it.

## What they do not catch

- A reply that is cut off by a provider that does not say so.
- Useless calls that succeed. In the same scan of Day 24, one reply read a file in 155 small pieces.
- A claim that is wrong.
