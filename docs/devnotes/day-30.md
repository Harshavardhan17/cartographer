# Day 30: 30 parts, one agent, and six things I would do differently

Dev notes for this day's post: [read the post](https://harshakatkam.dev/thirty-days-one-agent).
Step numbers follow the full build guide; steps only the repository owner needs, such as publishing to GitHub, are left out. New here? Start with [how to use these notes](README.md).

---

**Today's build:** v1.0, and a look back

No new feature today. The project gets a version that promises something, a test for the promise, and a page that adds up what the
real runs used and says what should have been done earlier.

- A **release** is a commit with a version number. From then on, people may rely on what it promises.
- A **lock file** (`uv.lock`) names the exact version of every package. A fresh install from it gets the same ones.
- A **ledger** here is a log with one line for each request to the model.

No new dependency. Time: about two hours. The last scan is optional.

## Where you are starting from

`~/workspace/personal/cartographer` on `main`, with Day 29 merged:

- `pyproject.toml`, `src/cartographer/__init__.py` and `uv.lock` say version `0.0.1`.
- `README.md` has eighteen limitations, and tells people to install without the lock file.
- `docs/measurements.md` has the full runs of Days 07 and 08. Your own logs, if you kept them, are in `maps/`.

**Check the target first.** Every day opens with the same two lines. The target is
`pallets/click`, cloned once on day 00 into `~/workspace/personal/targets/click` at tag `8.5.0`,
with its path in `CARTOGRAPHER_TARGET`:

    echo "$CARTOGRAPHER_TARGET"
    git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD

The first prints a path ending in `/workspace/personal/targets/click`; the second prints
`8b19813f2bfca99f1018a587a8cf54fc959f2e5d`. If either is wrong, go back to day 00's clone step
and fix it there; do not clone click again today.

## Files you will touch today

| File | New or edited | What it is for |
|---|---|---|
| `docs/v1.md` | new | what v1.0 promises: the options, and the keys of a map |
| `CHANGELOG.md` | new | what is in the release |
| `tests/test_release.py` | new | fails if the promise or the version is not true |
| `scripts/totals.py` | new | adds up the requests from the logs |
| `docs/retrospective.md` | new | the numbers, six things to do earlier, and what did not work |
| `pyproject.toml`, `src/cartographer/__init__.py`, `uv.lock` | edited | version `1.0.0` |
| `.github/workflows/ci.yml` | edited | installs from the lock file |
| `docs/cycles.md`, `docs/failures.md` | edited | one correction each |

Under `src/` only the version changes.

## Commands and tools today

| Command | What it does |
|---|---|
| `echo "$CARTOGRAPHER_TARGET"` | Prints the path of the click checkout the agent studies |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Prints the commit that checkout is on; it must be the pinned `8b19813f…` |
| `cd ~/workspace/personal/cartographer` | Moves into the project |
| `git checkout main` | Switches to the main branch, where Day 29 ended |
| `git checkout -b day-30-release` | Creates today's branch and switches to it |
| `uv lock` | Writes the new version of the project into the lock file |
| `uv run python scripts/totals.py maps docs/measurements.md` | Adds up your logs |
| `git clone ~/workspace/personal/cartographer /tmp/cartographer-clean` | Makes a fresh clone |
| `uv sync --locked --extra dev` | Installs exactly what the lock file names, and stops if it is out of date |
| `uv run pytest -q` | Runs the whole test suite |
| `uv run ruff check .` | Lints the code |
| `uv run ruff format .` | Rewrites files into the project's standard formatting |
| `uv run mypy src` | Type-checks the package |
| `git add -A` | Stages every change, new files included |
| `git commit -m "..."` | Records the staged changes as one commit |
| `git tag day-30` | Bookmarks today's commit locally |
| `git merge --ff-only day-30-release` | Moves `main` forward to today's branch (run after `git checkout main`) |

New tools today: none.

## Step 1 — Create today's branch

**Where:** the repository root.
**Why this step exists:** one branch per day.

**Run this:**

    git checkout main
    git checkout -b day-30-release

**What each part does:** it starts today's branch from the end of Day 29.

**Check it:** `git branch --show-current` prints the new name.

## Step 2 — Say what v1.0 promises

**Where:** `docs/v1.md` — new file.
**Why this file exists:** a version number means nothing until somebody writes down what it means.

**Add this code:**

    # What v1.0 means

    It means three things, and a test checks the first two.

    1. **The command and the file format will not change without a new major version.**
    2. **The tests pass in a fresh clone,** installed from the lock file.
    3. **The limitations in the README are complete,** as far as they are known.

    It does not mean that the maps are right. The eval of this project did not notice when the agent was made weaker; see `docs/evals.md`.
    It does not mean that it is ready for a team or for a server. It is one program, for one person, on one computer.

    ## The command

        cartographer REPO_ROOT [options]

    | Option | What it does |
    |---|---|
    | `--by-folder` | one agent for each top folder |
    | `--at-once` | how many of them run together |
    | `--turns` | exploring turns, for all together |
    | `--passes` | second looks, 0 to 2 |
    | `--trace` | record steps, time and tokens; see `docs/tracing.md` |
    | `--write-inside` | allow the files in the repository itself; see `docs/boundary.md` |
    | `--show` | print the map that is waiting |
    | `--json` | with `--show`: as JSON |
    | `--approve` | write that map |
    | `--reject` | send it back once, with a reason |
    | `--resume` | continue a scan that died |
    | `--memory` | print what the next scan is told |
    | `--forget` | delete that memory |

    The commands that start with `python -m cartographer.` are tools for developers. They may change.

    ## The map

    `maps/NAME.json` has these keys, in this order. `maps/NAME.md` is the same map, for reading.

    | Key | What is in it |
    |---|---|
    | `repository` | the name of the folder |
    | `entry_points` | a list of texts |
    | `key_symbols` | a list, each with `name`, `kind`, `file`, `line` and `role` |
    | `data_flow` | a list of texts |
    | `first_change` | a text |
    | `findings` | a list, each with `claim`, `evidence` and `confidence` |

    `confidence` has never been anything but `high` in the maps where it was counted. Do not rely on it.

    ## The MCP server

    Its five tools and their arguments are listed in `tests/test_boundary.py`, and a change fails that test.

**What each part does:** it promises the options and the format. It also says what is not promised: that a map is right.

**Check it:** you would be ready to keep each line of it.

## Step 3 — Set the version, in three places

**Where:** `pyproject.toml` and `src/cartographer/__init__.py` — edits.
**Why this change exists:** the two must agree, and so must the lock file.

Change `0.0.1` to `1.0.0` in both.

**Run this:**

    uv lock

**What each part does:** it writes the new version of the project into `uv.lock`. No package changes.

**Check it:** `git diff uv.lock` shows one changed line.

## Step 4 — Write the changelog

**Where:** `CHANGELOG.md` — new file.
**Why this file exists:** someone who asks "what is in this version?" should not have to read commits.

**Add this code:**

    # Changelog

    ## v1.0.0

    The first release with a promise: the command and the map format stay as they are until a new major version. See `docs/v1.md`.

    - One command and one MCP server map a repository, and stop for a yes before a map is written.
    - A scan that died can be continued. The next scan can use notes from an earlier one.
    - Nothing is written into the repository that is read, unless you ask for it.
    - Paid models are refused unless you name one and set a limit.
    - Installing from the lock file is now the way that the README and CI use.

    What it cannot do is in the README, under "Limitations". There are nineteen entries.

    ## v0.3, v0.2 and v0.1

    The ends of weeks three, two and one: the graph, the MCP server, and the first map. The tags are in the repository.

**What each part does:** a few lines about what the program does now, and where to find what it cannot do.

**Check it:** nothing in it says how good the maps are.

## Step 5 — Test the promise

**Where:** `tests/test_release.py` — new file.
**Why this file exists:** a promise in a document is forgotten in the next change.

**Add this code:**

    import json
    import pathlib
    import re
    import tomllib
    from dataclasses import asdict

    import pytest

    import cartographer
    from cartographer import graph
    from test_mapper import SAMPLE

    ROOT = pathlib.Path(__file__).parent.parent
    PROMISED = (ROOT / "docs" / "v1.md").read_text()

    def first_column(heading: str) -> list[str]:
        section = PROMISED.partition(f"\n## {heading}\n")[2].partition("\n## ")[0]
        return re.findall(r"^\| `([^`]+)` \|", section, re.MULTILINE)

    def test_the_version_is_the_same_everywhere() -> None:
        package = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
        locked = tomllib.loads((ROOT / "uv.lock").read_text())["package"]

        assert package["version"] == cartographer.__version__
        assert [one["version"] for one in locked if one["name"] == package["name"]] == [
            cartographer.__version__
        ]
        assert f"\n## v{cartographer.__version__}\n" in (ROOT / "CHANGELOG.md").read_text()

    def test_the_command_has_the_options_that_v1_promises(
        monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        monkeypatch.setattr("sys.argv", ["cartographer", "--help"])
        with pytest.raises(SystemExit):
            graph.main()

        offered = set(re.findall(r"^  (--[a-z-]+)", capsys.readouterr().out, re.MULTILINE))
        assert offered == set(first_column("The command"))

    def test_a_map_has_the_keys_that_v1_promises() -> None:
        saved = json.loads(json.dumps(asdict(SAMPLE)))

        assert list(saved) == first_column("The map")
        assert list(saved["key_symbols"][0]) == ["name", "kind", "file", "line", "role"]
        assert list(saved["findings"][0]) == ["claim", "evidence", "confidence"]

    def test_the_number_of_limitations_in_the_changelog_is_right() -> None:
        section = (ROOT / "README.md").read_text().partition("\n## Limitations\n")[2]
        numbers = [int(one) for one in re.findall(r"^(\d+)\. ", section.partition("\n## ")[0], re.M)]

        assert numbers == list(range(1, 20))
        assert "There are nineteen entries." in (ROOT / "CHANGELOG.md").read_text()

**What each part does:**

- `first_column` reads the tables in `docs/v1.md`.
- The tests compare them with what `--help` prints, and with the keys of a real map record.
- The version must be the same in four places.
- The last test counts the limitations, because the changelog says how many there are. It fails until step 8 is done.

**Check it:** three pass. Take one option out of `docs/v1.md`, and see one more fail.

## Step 6 — Add up what the runs used

**Where:** `scripts/totals.py` — new file.
**Why this file exists:** a total that nobody can compute again is a claim.

**Add this code:**

    """Add up the requests of the series, from the logs that the real runs left.

    usage: python scripts/totals.py MAPS_FOLDER MEASUREMENTS_FILE

    It sends nothing. The logs are in maps/, which git ignores, so they are not in the repository.
    """

    import json
    import pathlib
    import sys
    from typing import Any

    Row = tuple[str, int, int, int]

    def lines(path: pathlib.Path) -> list[dict[str, Any]]:
        text = path.read_text()
        if path.suffix == ".jsonl":
            return [json.loads(line) for line in text.splitlines()]
        saved = json.loads(text)
        entries: list[dict[str, Any]] = saved if isinstance(saved, list) else saved["requests"]
        return entries

    def added(name: str, entries: list[dict[str, Any]]) -> Row:
        """A request counts when it was sent. Not every one got an answer."""
        sent = [entry for entry in entries if entry.get("event") == "sent"]
        tokens_in = sum(entry.get("tokens_in") or 0 for entry in entries)
        tokens_out = sum(entry.get("tokens_out") or 0 for entry in entries)
        return name, len(sent) or len(entries), tokens_in, tokens_out

    def from_logs(maps: pathlib.Path) -> list[Row]:
        rows = []
        for folder in sorted(maps.glob("day-[0-9][0-9]")):
            logs = [*folder.glob("runs/requests.json*"), *folder.glob("client-run/*.json")]
            if logs:
                rows.append(added(folder.name, [entry for log in logs for entry in lines(log)]))
        return rows

    def from_table(measurements: pathlib.Path) -> list[Row]:
        """The full runs of Days 07 and 08 have no log, only a row in a table."""
        rows = []
        for line in measurements.read_text().splitlines():
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if len(cells) == 8 and cells[4].isdigit():
                rows.append((f"{cells[0]}, table", int(cells[4]), int(cells[5]), int(cells[6])))
        return rows

    def main() -> None:
        maps, measurements = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
        rows = [*from_table(measurements), *from_logs(maps)]
        rows.append(("sum", *(sum(row[place] for row in rows) for place in (1, 2, 3))))
        for name, requests, tokens_in, tokens_out in rows:
            print(f"{name:14}{requests:>6}{tokens_in:>14,}{tokens_out:>12,}")

    if __name__ == "__main__":
        main()

**What each part does:**

- `added` counts what was sent. A request can be sent and never answered, for example when you kill the program.
- `from_logs` reads the logs of each day. `from_table` takes the full runs of Days 07 and 08, which have no log.

**Run this:**

    uv run python scripts/totals.py maps docs/measurements.md

**Check it:** your numbers are different from the ones in this project, because your runs were. If you kept no logs, you see only the table.

## Step 7 — Look back

**Where:** `docs/retrospective.md` — new file.
**Why this file exists:** the next project should start with this page.

**Add this code:**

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

**What each part does:** each point has a day, and a result that was saved on that day. If you cannot name the result, leave the point out.

Two older pages were wrong, and are corrected today. `docs/cycles.md` counted a leading `click.` as a wrong name. `docs/failures.md` said that nobody had
saved why a reply stopped. The logs of Days 14 to 18 have it.

**Check it:** put your own numbers in. Do not copy these.

## Step 9 — Lint, types, tests

**Where:** the repository root.
**Why this step exists:** the same gates that CI runs.

**Run this:**

    uv run ruff check . && uv run ruff format .
    uv run mypy src
    uv run pytest -q

**What each part does:** lint and format, type-check `src`, run every test.

**Check it:** all three are clean. In the recorded build 492 tests passed, and one was skipped, because it needs the model from Day 23 on your disk.

## Step 10 — Commit, tag the day, merge

**Where:** the repository root, on `day-30-release`.
**Why this step exists:** one branch per day, and the fresh clone in the next step needs a commit to clone.

**Run this:**

    git add -A
    git commit -m "Day-30 | <your name> | Add. Release v1.0, with a test for what it promises and a look back"
    git tag day-30
    git checkout main
    git merge --ff-only day-30-release

**What each part does:** as on every day. `git diff day-01 day-30` now shows the whole series.

**Check it:** `git status --short` prints nothing.

## Step 11 — Install it like a stranger

**Where:** a temporary folder.
**Why this step exists:** your own folder has files that a clone does not have.

**Run this:**

    git clone ~/workspace/personal/cartographer /tmp/cartographer-clean
    cd /tmp/cartographer-clean
    uv sync --locked --extra dev
    uv run pytest -q

**What each part does:** `--locked` stops if the lock file does not fit `pyproject.toml`. The tests use no network and no key.

**Check it:** the same number of tests pass as in your own folder.

If you want one last real scan, start it from this clone, and write down before it what it can show. The recorded one is in `docs/retrospective.md`.

## Before you call it done

- `uv run pytest -q` green in your folder and in a fresh clone
- `docs/v1.md` says what is not promised
- Each point in `docs/retrospective.md` has a day and a saved result
- The missing days are named next to the total
- You looked for a number in your own first page, and compared it with what you know now
