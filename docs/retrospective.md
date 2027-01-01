# Looking back

This project was built in 30 parts, called days. They were not one a day. This page says what was measured, what should have been done
earlier, and what did not work. Each point has the day whose result it comes from.

## The numbers

    python scripts/totals.py maps docs/measurements.md

| | Requests | Tokens in | Tokens out |
|---|---|---|---|
| click, table | 15 | 686,761 | 5,326 |
| httpx, table | 9 | 211,807 | 6,745 |
| click, table | 18 | 503,755 | 10,611 |
| day-14 | 24 | 845,382 | 6,378 |
| day-15 | 37 | 998,296 | 27,129 |
| day-16 | 30 | 632,111 | 15,008 |
| day-17 | 31 | 1,014,027 | 37,628 |
| day-18 | 27 | 522,672 | 20,081 |
| day-19 | 38 | 990,159 | 16,321 |
| day-20 | 20 | 2,836,001 | 35,257 |
| day-21 | 32 | 850,852 | 16,757 |
| day-22 | 38 | 1,497,047 | 23,792 |
| day-23 | 11 | 133,493 | 7,266 |
| day-24 | 48 | 3,553,681 | 87,905 |
| day-25 | 56 | 1,063,658 | 31,535 |
| day-26 | 20 | 579,569 | 14,285 |
| day-27 | 17 | 595,344 | 7,706 |
| day-28 | 16 | 682,122 | 8,795 |
| day-30 | 13 | 215,141 | 9,595 |
| sum | 500 | 18,411,878 | 388,120 |

**At least 500 requests and 18,411,878 tokens in.** A request counts when it was sent. One was in flight when its program was killed, and one was refused.

- **Missing:** Days 01 to 06, and Days 09 to 13. There is no log of them. The posts of Days 10 and 12 say that no model was used.
- **The first three rows** are the full runs of Days 07 and 08. They come from the table in `docs/measurements.md`.
- **The logs** are in `maps/`, which git ignores. So only somebody who has them can run the script on them. On your own logs it works the same.
- All of these requests went to free models. That is not a saving, because nothing was replaced.

## One last scan

1 January 2027, click `8.5.0`, planned first, one run, not repeated. The code ran in a fresh clone that was installed from the lock file.
It was the code of v1.0 without one change that came after it: the package that writes traces. This scan made no trace. The traced scan of Day 26
ran later on the same day.

- 13 requests, 215,141 tokens in, 9,595 out. It went back once, and stopped at the question. It was not answered.
- The map has 11 symbols. All names and lines are right. The eval gives it 0.90. One map is not an average.
- click's folder was the same before and after: 232 files and folders, with `.git`.
- **It ran into limitation 1 again.** Three times it asked for a function with `@overload` stubs, and was offered the same name back. This is known since Day 08.

## Six things to do earlier

| | What | The result that says so |
|---|---|---|
| 1 | Check a claim before it is written down | The first post says that no context window is large enough for a real repository. Day 03 measured click at about 481,000 tokens. The model used since Day 07 takes 1,000,000 |
| 2 | Read why a reply stopped | On Days 8, 17 and 24 a map was cut off. Each time the program asked for a repair twice, and got another cut reply. The log of Day 17 says `length` three times. The program reads that field since Day 28 |
| 3 | Keep a log of requests from the first one | The first log is from Day 14. That is why the table above has gaps |
| 4 | Fix the right answers early | The answer key came on Day 25. It could score thirteen older maps with no new request. Its rule also showed that the three names which Day 17 had counted as wrong were fine |
| 5 | Count before building on something | Day 17 planned to go by the model's confidence. All 104 findings were `high`. On Day 23 two search tools were built, and the agent used neither |
| 6 | Compare the repository before and after | The scan asks git for changes since Day 12. On Day 29 a comparison showed that this can write to `.git/index` |

## What did not work

- **The graph did not clearly make better maps** than three function calls (Day 21): fewer wrong lines, and a lower score. It made it possible to continue, to go back and to ask.
- **Notes from an earlier scan did not save anything** (Day 22): fewer requests, 80% more tokens, and a map that was longer but scored lower, one run each.
- **Five agents wrote no map** (Day 24). They read more files for fewer tokens, and then the map was cut off.
- **The eval did not notice a weaker agent** (Day 25). So nothing here says that one version is better than another.

What is still wrong is in the README, under "Limitations".
