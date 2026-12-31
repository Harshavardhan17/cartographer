# Day 25: Evals: how do you know your agent got worse?

Dev notes for this day's post: [read the post](https://harshakatkam.dev/how-do-you-know-it-got-worse).
Step numbers follow the full build guide; steps only the repository owner needs, such as publishing to GitHub, are left out. New here? Start with [how to use these notes](README.md).

---

**Today's build:** an eval, and a test of the eval

Today you write a program that scores a map against fixed answers. The answers are computed from the source, so nobody has to choose
them. Then you test the eval itself: you make the agent weaker on purpose, and see if the score notices.

- An **eval** is a fixed set of answers and a program that compares the agent's work with them.
- The **key** is the file with the answers. It belongs to one commit.
- An **axis** is one question that gets a score from 0 to 1.

Time: about two hours, and the time for four scans.

## Files you will touch today

| File | New or edited | What it is for |
|---|---|---|
| `src/cartographer/scoring.py` | new | makes a key from the source, scores maps, and compares two groups |
| `src/cartographer/graph.py` | edited | `--show --json` prints a waiting map, so that it can be scored |
| `evals/httpx-key.json`, `evals/click-key.json` | new (generated) | the ten most used names of each package, and their files |
| `evals/httpx-judgement.json` | new | an opinion, labelled as one. It does not count |
| `tests/test_scoring.py` | new | the key, each axis, and the rule |
| `docs/evals.md` | new | the axes, where the answers come from, and what four scans showed |

## Commands and tools today

| Command | What it does |
|---|---|
| `echo "$CARTOGRAPHER_TARGET"` | Prints the path of the click checkout the agent studies |
| `git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD` | Prints the commit that checkout is on; it must be the pinned `8b19813f…` |
| `cd ~/workspace/personal/cartographer` | Moves into the project |
| `git checkout main` | Switches to the main branch, where Day 24 ended |
| `git checkout -b day-25-eval-set` | Creates today's branch and switches to it |
| `git branch --show-current` | Prints the name of the branch you are on |
| `git status --short` | Lists changed and new files, to confirm the clones stay out of git |
| `read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k` | Asks for the API key without showing it or saving it in history, and hands it to the programs you run (zsh syntax) |
| `git commit -m "..."` | Records the staged changes as one commit |
| `uv run ruff check .` | Lints the code |
| `uv run ruff format .` | Rewrites files into the project's standard formatting |
| `uv run mypy src` | Type-checks the package |
| `uv run pytest -q` | Runs the whole test suite |
| `git add -A` | Stages every change, new files included |
| `git tag day-25` | Bookmarks today's commit locally |
| `git diff main day-25-eval-set` | Shows everything today changed, for a self-review before merging |
| `git merge --ff-only day-25-eval-set` | Moves `main` forward to today's branch (run after `git checkout main`) |
| `git log --oneline -1` | Shows the latest commit in one line |
| `git clone --branch 0.28.1 https://github.com/encode/httpx ~/targets/httpx` | Gets httpx, if you do not have it yet |
| `uv run python -m cartographer.scoring key httpx ~/targets/httpx` | Prints the computed answers for httpx |
| `shasum -a 256 FILE` | Prints a hash, to show later that the file was not changed |
| `uv run cartographer --turns 3 ~/targets/httpx` | A scan with only 3 exploring turns |
| `uv run cartographer --show --json ~/targets/httpx` | Prints the waiting map as JSON |
| `uv run python -m cartographer.scoring compare KEY REPO NORMAL... -- WEAKER...` | Scores two groups of maps and says if they are told apart |
| `uv run pytest -q tests/test_scoring.py` | Runs today's test file |
| `export CARTOGRAPHER_MAX_TOKENS=8192` | Raises the reply cap for this shell |

New tools today: none.

## Where you are starting from

`~/workspace/personal/cartographer` on `main`, with Day 24 merged:

- `src/cartographer/graph.py` — `cartographer`, with `--turns`, `--show` and the question at the end.
- `src/cartographer/symbols.py` — `definitions`, which finds every class, function and method of a file.
- `src/cartographer/tools.py` — `resolve` and `source_paths`, which decide what may be read.
- `src/cartographer/revisions.py` — `label`, the commit of a repository, with a note if it has changes.
- `src/cartographer/records.py` — `RepoMap` and `parse_map`.

A map has fields, so a program can compare it. A map in prose could only be read.

**Check the target first.** Every day opens with the same two lines. The target is
`pallets/click`, cloned once on day 00 into `~/workspace/personal/targets/click` at tag `8.5.0`,
with its path in `CARTOGRAPHER_TARGET`:

    echo "$CARTOGRAPHER_TARGET"
    git -C "$CARTOGRAPHER_TARGET" rev-parse HEAD

The first prints a path ending in `/workspace/personal/targets/click`; the second prints
`8b19813f2bfca99f1018a587a8cf54fc959f2e5d`. If either is wrong, go back to day 00's clone step
and fix it there; do not clone click again today.

## Four things to fix before the first run

1. **The code.** One commit, and no changes in the folder.
2. **The answers.** If they are written after you saw a map, they will look like that map.
3. **The score.** Which questions, and how they are added up.
4. **The rule.** What must happen for you to say "it got worse".

Write down who or what made the answers. If a model wrote them, say so.

## Step 1 — Create today's branch

**Where:** the repository root.
**Why this step exists:** one branch per day.

**Run this:**

    git checkout main
    git checkout -b day-25-eval-set

**What each part does:** it starts today's branch from the end of Day 24.

**Check it:** `git branch --show-current` prints the new name.

## Step 2 — The scoring program

**Where:** `src/cartographer/scoring.py` — new file.
**Why this file exists:** it makes the answers, and it compares. No model is called here.

**Add this code:**

    import ast
    import json
    import pathlib
    import re
    import sys
    from collections import Counter
    from collections.abc import Iterator
    from dataclasses import asdict, dataclass

    from cartographer import revisions, symbols, tools
    from cartographer.records import Finding, RepoMap, parse_map

    MOST_USED = 10
    AXES = ("real_names", "right_lines", "used_names", "used_files", "real_evidence")

    class KeyMismatch(Exception):
        pass

    @dataclass(frozen=True)
    class Key:
        """Answers that a program took from the source. No person and no model chose them."""

        package: str
        commit: str
        used_names: dict[str, str]

    def trees(prefix: str = "") -> Iterator[tuple[str, ast.Module]]:
        for path in tools.source_paths():
            if path.startswith(prefix) and path.endswith(".py"):
                try:
                    yield path, ast.parse(tools.resolve(path).read_text(errors="replace"))
                except SyntaxError:
                    continue

    def lines_of(path: str) -> dict[str, set[int]]:
        """Each name a Python file defines, with every line that may be called its line."""
        source, spans = tools.parsed(path)
        found: dict[str, set[int]] = {}
        for span in spans:
            found.setdefault(span.name, set()).add(span.start)
        for node, name in symbols.definitions(ast.parse(source)):
            found[name].add(node.lineno)
        return found

    def used_from(package: str, tree: ast.Module) -> set[str]:
        """The names one file takes from the package: package.name, or from package import name."""
        names: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                names |= {node.attr} if node.value.id == package else set()
            elif isinstance(node, ast.ImportFrom) and node.module == package and not node.level:
                names |= {alias.name for alias in node.names}
        return names

    def make_key(package: str) -> Key:
        """The names of a package that the most files outside it use, and where they are defined."""
        home = next(p for p in ("", "src/") if tools.openable(f"{p}{package}/__init__.py")) + package
        defined: dict[str, str] = {}
        for path, _ in trees(f"{home}/"):
            for name in lines_of(path):
                if not name.startswith("_"):
                    defined.setdefault(name, path)
        outside = [tree for path, tree in trees() if not path.startswith(f"{home}/")]
        counts = Counter(
            name for tree in outside for name in used_from(package, tree) if name in defined
        )
        ranked = sorted(counts, key=lambda name: (-counts[name], name))[:MOST_USED]
        return Key(package, revisions.label(tools.SANDBOX), {name: defined[name] for name in ranked})

    def plain(name: str, package: str) -> str:
        return name.removeprefix(f"{package}.")

    FILE = re.compile(r"[\w./-]+\.(?:pyi?|md|rst|toml|cfg|ini|ya?ml)\b")
    LINES = re.compile(r"(?:\blines?\s+|:)(\d+)(?:\s*[-\u2013]\s*(\d+))?")

    def real_evidence(finding: Finding) -> bool:
        """It names a file that exists, no file that does not, and no line after the longest one ends."""
        files = FILE.findall(finding.evidence)
        if not files or not all(tools.openable(file) for file in files):
            return False
        longest = max(
            len(tools.resolve(file).read_text(errors="replace").splitlines()) for file in files
        )
        numbers = [int(number) for pair in LINES.findall(finding.evidence) for number in pair if number]
        return all(number <= longest for number in numbers)

    def score(repo_map: RepoMap, key: Key) -> dict[str, float]:
        if revisions.label(tools.SANDBOX) != key.commit:
            raise KeyMismatch(f"the key is for {key.commit}, and {tools.SANDBOX} is not at that commit")
        named = [
            (found.file, plain(found.name, key.package), found.line) for found in repo_map.key_symbols
        ]
        known = {
            file: lines_of(file)
            for file, _, _ in named
            if file.endswith(".py") and tools.openable(file)
        }
        real = [(file, name, line) for file, name, line in named if name in known.get(file, {})]
        right = [found for found in real if found[2] in known[found[0]][found[1]]]
        there = {(file, name) for file, name, _ in real}
        wanted = {(file, name) for name, file in key.used_names.items()}
        files = set(key.used_names.values())
        good = [finding for finding in repo_map.findings if real_evidence(finding)]
        return {
            "real_names": len(real) / max(len(named), 1),
            "right_lines": len(right) / max(len(named), 1),
            "used_names": len(wanted & there) / len(wanted),
            "used_files": len(files & {file for file, _, _ in real}) / len(files),
            "real_evidence": len(good) / max(len(repo_map.findings), 1),
        }

    def overall(scores: dict[str, float]) -> float:
        return sum(scores[axis] for axis in AXES) / len(AXES)

    def separated(normal: list[float], weaker: list[float]) -> bool:
        """Every weaker run scored below every normal one."""
        return max(weaker) < min(normal)

    def row(path: str, key: Key) -> list[float]:
        scores = score(parse_map(pathlib.Path(path).read_text()), key)
        return [*(scores[axis] for axis in AXES), overall(scores)]

    def table(paths: list[str], key: Key) -> list[list[float]]:
        print("  ".join(f"{axis:>13}" for axis in (*AXES, "overall")))
        rows = [row(path, key) for path in paths]
        for path, cells in zip(paths, rows, strict=True):
            print("  ".join(f"{cell:13.2f}" for cell in cells), f" {path}")
        return rows

    def main() -> None:
        usage = "usage: python -m cartographer.scoring key PACKAGE REPO | score KEY REPO MAP.json ..."
        usage += " | compare KEY REPO NORMAL.json ... -- WEAKER.json ..."
        match sys.argv[1:]:
            case ["key", package, root]:
                tools.set_sandbox(pathlib.Path(root))
                print(json.dumps(asdict(make_key(package)), indent=2))
            case ["score", answers, root, *maps] if maps:
                tools.set_sandbox(pathlib.Path(root))
                table(maps, Key(**json.loads(pathlib.Path(answers).read_text())))
            case ["compare", answers, root, *maps] if "--" in maps[1:-1]:
                tools.set_sandbox(pathlib.Path(root))
                middle = maps.index("--")
                both = maps[:middle] + maps[middle + 1 :]
                rows = table(both, Key(**json.loads(pathlib.Path(answers).read_text())))
                columns = zip(*rows, strict=True)
                told = [separated(list(cells[:middle]), list(cells[middle:])) for cells in columns]
                print("  ".join(f"{'yes' if apart else 'no':>13}" for apart in told), " told apart")
            case _:
                sys.exit(usage)

    if __name__ == "__main__":
        main()

**What each part does:**

- `make_key` looks at every Python file outside the package and counts in how many of them each name is used. The first ten, with the
  files that define them, are the key.
- `used_from` counts only `package.name` and `from package import name`. A method that has the same name by chance does not count.
- `score` gives five numbers. It refuses to work on another commit than the one in the key.
- `real_evidence` accepts a claim only if every file it names exists, and no line is after the end.
- `separated` is the rule: every weaker run below every normal one.

**Check it:** `uv run mypy src` is clean.

## Step 3 — Print a waiting map as JSON

**Where:** `src/cartographer/graph.py` — edit to an existing file.
**Why this change exists:** you want to score a map without approving it.

Import `json`. Add the option in `arguments`:

        parser.add_argument("--json", action="store_true", help="with --show: as JSON, to score it")

In `answer`, at the start of the branch for `--show`:

            if chosen.json:
                print(json.dumps(asdict(finished(waiting)), indent=2))
                return

**What each part does:** it prints the map and stops. The question stays unanswered.

## Step 4 — Test the scorer

**Where:** `tests/test_scoring.py` — new file.
**Why this file exists:** a mistake here would look like a mistake of the agent.

**Add this code:**

    import json
    import pathlib
    from collections.abc import Callable
    from dataclasses import asdict

    import pytest

    from cartographer import scoring, tools
    from cartographer.records import Finding, RepoMap, Symbol
    from test_graph import command, install

    FILES = {
        "src/pkg/__init__.py": "from .core import Box, load\n",
        "src/pkg/core.py": "import os\n\n\n@mark\nclass Box:\n    def open(self):\n        pass\n\n\ndef load():\n    pass\n",
        "src/pkg/extra.py": "LIMIT = 3\n\n\ndef _hidden():\n    pass\n",
        "tests/test_a.py": "import pkg\n\npkg.Box()\npkg.Box()\npkg.load()\n",
        "tests/test_b.py": "from pkg import load, LIMIT\nother.load()\n",
        "tests/test_c.py": "from pkg import load\nother.LIMIT()\n",
        "src/pkg/one.py": "from pkg import LIMIT\n",
        "src/pkg/two.py": "from pkg import LIMIT\n",
        "docs/a.md": "pkg.LIMIT pkg.LIMIT\n",
    }

    @pytest.fixture
    def root(checkout: pathlib.Path, add_commit: Callable[[str], None]) -> pathlib.Path:
        for path, text in FILES.items():
            (checkout / path).parent.mkdir(parents=True, exist_ok=True)
            (checkout / path).write_text(text)
        add_commit("extra.py")
        tools.set_sandbox(checkout)
        return checkout

    def symbol(name: str, file: str = "src/pkg/core.py", line: int = 5) -> Symbol:
        return Symbol(name=name, kind="class", file=file, line=line, role="does something")

    def mapped(symbols: list[Symbol], *evidence: str) -> RepoMap:
        findings = [Finding(claim="x", evidence=text, confidence="high") for text in evidence]
        return RepoMap("pkg", ["src/pkg/__init__.py"], symbols, ["a step"], "somewhere", findings)

    def test_the_key_is_the_names_that_most_files_outside_the_package_use(root: pathlib.Path) -> None:
        key = scoring.make_key("pkg")

        assert list(key.used_names) == ["load", "Box", "LIMIT"]
        assert key.used_names["Box"] == "src/pkg/core.py"
        assert len(key.commit) == 40

    def test_making_the_key_twice_gives_the_same_key(root: pathlib.Path) -> None:
        assert scoring.make_key("pkg") == scoring.make_key("pkg")

    def test_a_perfect_map_scores_one_on_every_axis(root: pathlib.Path) -> None:
        perfect = mapped(
            [symbol("Box"), symbol("load", line=10), symbol("LIMIT", "src/pkg/extra.py", 1)],
            "src/pkg/core.py:5",
            "src/pkg/core.py lines 5-7",
        )

        scores = scoring.score(perfect, scoring.make_key("pkg"))

        assert scores == dict.fromkeys(scoring.AXES, 1.0)
        assert scoring.overall(scores) == 1.0

    @pytest.mark.parametrize(
        ("found", "real", "right"),
        [
            (symbol("Box", line=4), 1, 1),
            (symbol("pkg.Box"), 1, 1),
            (symbol("Box.open", line=6), 1, 1),
            (symbol("Box", line=6), 1, 0),
            (symbol("open", line=6), 0, 0),
            (symbol("Box", "src/pkg/extra.py"), 0, 0),
            (symbol("Box", "src/pkg/gone.py"), 0, 0),
            (symbol("Box", "../outside.py"), 0, 0),
            (symbol("Box", "docs/a.md"), 0, 0),
        ],
    )
    def test_a_name_must_be_in_the_file_and_its_line_must_be_right(
        found: Symbol, real: int, right: int, root: pathlib.Path
    ) -> None:
        scores = scoring.score(mapped([found]), scoring.make_key("pkg"))

        assert (scores["real_names"], scores["right_lines"]) == (real, right)

    def test_an_invented_name_brings_no_credit_for_its_file(root: pathlib.Path) -> None:
        scores = scoring.score(mapped([symbol("Bax")]), scoring.make_key("pkg"))

        assert scores["used_names"] == scores["used_files"] == 0

    @pytest.mark.parametrize(
        ("evidence", "good"),
        [
            ("src/pkg/core.py:5", True),
            ("src/pkg/core.py lines 5-7 return 404", True),
            ("src/pkg/core.py:5-700", False),
            ("src/pkg/core.py line 99", False),
            ("src/pkg/core.py and src/pkg/gone.py", False),
            ("it is clear from the code", False),
            ("../../etc/hosts.md", False),
        ],
    )
    def test_evidence_must_name_files_and_lines_that_exist(
        evidence: str, good: bool, root: pathlib.Path
    ) -> None:
        assert scoring.real_evidence(Finding("x", evidence, "high")) is good

    def test_an_empty_map_scores_zero_and_does_not_fail(root: pathlib.Path) -> None:
        assert scoring.overall(scoring.score(mapped([]), scoring.make_key("pkg"))) == 0

    def test_other_code_is_not_scored_with_this_key(root: pathlib.Path) -> None:
        key = scoring.make_key("pkg")
        (root / "src" / "pkg" / "core.py").write_text("changed = 1\n")

        with pytest.raises(scoring.KeyMismatch):
            scoring.score(mapped([symbol("Box")]), key)

    def test_two_groups_are_told_apart_only_if_they_do_not_touch() -> None:
        assert scoring.separated([0.8, 0.9], [0.7, 0.1])
        assert not scoring.separated([0.8, 0.9], [0.8, 0.1])
        assert not scoring.separated([0.8, 0.5], [0.7, 0.1])

    def test_the_command_compares_saved_maps(
        root: pathlib.Path,
        desk: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        good, bad = mapped([symbol("Box")], "src/pkg/core.py:5"), mapped([symbol("Bax")])
        (desk / "good.json").write_text(json.dumps(asdict(good)))
        (desk / "bad.json").write_text(json.dumps(asdict(bad)))
        (desk / "key.json").write_text(json.dumps(asdict(scoring.make_key("pkg"))))
        arguments = ["compare", "key.json", str(root), "good.json", "--", "bad.json"]
        monkeypatch.setattr("sys.argv", ["scoring", *arguments])

        scoring.main()

        told = capsys.readouterr().out.splitlines()[-1]
        assert told.split() == ["yes"] * 6 + ["told", "apart"]

    def test_a_waiting_map_can_be_scored_without_an_answer(
        desk: pathlib.Path,
        checkout: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        install(monkeypatch)
        command(monkeypatch, checkout)
        capsys.readouterr()

        command(monkeypatch, "--show", "--json", checkout)

        shown = json.loads(capsys.readouterr().out)
        assert shown["key_symbols"][0]["file"] == "src/app.py"
        assert not (desk / "maps").exists()

    def test_the_judgement_file_says_who_wrote_it_and_that_it_does_not_count() -> None:
        evals = pathlib.Path(__file__).parent.parent / "evals"
        judged = json.loads((evals / "httpx-judgement.json").read_text())

        assert "AI model" in judged["written_by"]
        assert judged["reviewed_by_a_person"] is False
        assert judged["counts_in_the_score"] is False
        assert "judgement" not in pathlib.Path(scoring.__file__).read_text()

**What each part does:**

- The first tests make a key from a small package, twice, and check the order.
- **`..._its_line_must_be_right`** has nine symbols, from right to outside the repository.
- **`..._only_if_they_do_not_touch`** checks the rule. If the best weak run equals the worst normal one, the answer is no.
- The last ones score a waiting map, and check that the opinion file says who wrote it.

**Check it:**

    uv run pytest -q

Everything passes: 317 in the recorded build, and one test is skipped until the model from Day 23 is on your disk.

## Step 5 — Make the keys

**Where:** the repository root.
**Why this step exists:** the answers must be there before the first run.

**Run this:**

    git clone --branch 0.28.1 https://github.com/encode/httpx ~/targets/httpx
    uv run python -m cartographer.scoring key httpx ~/targets/httpx > evals/httpx-key.json
    uv run python -m cartographer.scoring key click "$CARTOGRAPHER_TARGET" > evals/click-key.json

**What each part does:** the recorded build used a copy of httpx that was already there. The key for httpx is this:

**Add this code** as `evals/httpx-key.json`, or better, let the command write it:

    {
      "package": "httpx",
      "commit": "26d48e0634e6ee9cdc0533996db289ce4b430177",
      "used_names": {
        "Request": "httpx/_models.py",
        "Response": "httpx/_models.py",
        "Client": "httpx/_client.py",
        "MockTransport": "httpx/_transports/mock.py",
        "URL": "httpx/_urls.py",
        "AsyncClient": "httpx/_client.py",
        "HTTPStatusError": "httpx/_exceptions.py",
        "QueryParams": "httpx/_urls.py",
        "StreamConsumed": "httpx/_exceptions.py",
        "Timeout": "httpx/_config.py"
      }
    }

**Check it:** run a key command again and compare. The file must be the same.

## Step 6 — Keep opinions apart

**Where:** `evals/httpx-judgement.json` — new file.
**Why this file exists:** "which files should a newcomer read first" is a useful question, and it has no computed answer.

If you write this file yourself, say so in it. In the recorded build an AI model wrote it from the source, before the runs, and no person
reviewed it:

**Add this code:**

    {
      "repository": "encode/httpx",
      "commit": "26d48e0634e6ee9cdc0533996db289ce4b430177",
      "written_by": "An AI model (Claude), from the source at this commit, before the runs of Day 25",
      "reviewed_by_a_person": false,
      "counts_in_the_score": false,
      "files_to_read_first": {
        "httpx/_client.py": "Client and AsyncClient. Every request goes through send here.",
        "httpx/_models.py": "Request, Response, Headers and Cookies, which everything else passes around.",
        "httpx/_transports/default.py": "The only place that talks to httpcore, and so to the network.",
        "httpx/_api.py": "httpx.get and the others. Short, and where most users start.",
        "httpx/_config.py": "Timeout, Limits, Proxy and the TLS settings."
      },
      "path_of_a_request": [
        "_api.py request",
        "Client.request",
        "BaseClient.build_request",
        "Client.send",
        "Client._send_handling_auth",
        "Client._send_handling_redirects",
        "Client._send_single_request",
        "HTTPTransport.handle_request"
      ],
      "open_to_argument": [
        "_config.py is here and _urls.py is not. Both are used everywhere, and one could swap them.",
        "_auth.py is left out, although each request passes through an auth flow.",
        "The path is the one of the normal Client. AsyncClient has the same steps with other names."
      ]
    }

**What each part does:** three fields say who wrote it, that nobody reviewed it, and that it does not count. The scorer never reads it.

## Step 7 — Test the eval with a weaker agent

**Where:** the repository root, or a folder for each scan.
**Why this step exists:** a good score says nothing if a bad agent would get it too.

Write down the plan first: how many runs, in which order, the most requests, and the rule. Save the hashes of the scorer and the keys.

**Run this**, for each of the four scans, in a folder of its own:

    shasum -a 256 src/cartographer/scoring.py evals/httpx-key.json

    export CARTOGRAPHER_ROOT=~/targets/httpx
    export CARTOGRAPHER_MAX_TOKENS=8192
    read -rs "?OpenRouter key: " k && export OPENROUTER_API_KEY="$k" && unset k

    C=~/workspace/personal/cartographer/.venv/bin/cartographer
    mkdir -p ~/scans/normal-1 && cd ~/scans/normal-1
    $C --turns 14 ~/targets/httpx
    $C --show --json ~/targets/httpx > ../normal-1.json

**What each part does:** the weaker scans use `--turns 3`, and nothing else changes. A scan of its own folder has no notes from the others.
The recorded build took 56 requests for all four.

Then compare, from the repository root:

    uv run python -m cartographer.scoring compare evals/httpx-key.json ~/targets/httpx \
        ~/scans/normal-1.json ~/scans/normal-2.json -- ~/scans/weaker-1.json ~/scans/weaker-2.json

**Check it:** the last line says `yes` or `no` for each axis and for the mean. In the recorded build the mean said `no`. If yours says the same, do
not look for an axis that says `yes` and call that the result.

## Step 8 — Write `docs/evals.md`

**Where:** `docs/evals.md` — new file.
**Why this file exists:** a score is worth nothing without the rules, and without what it failed to see.

This is the recorded build's version. Use your own runs.

**Add this code:**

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

**What each part does:** it says where the answers come from, shows all four scans, and gives both ways to read them.

**Check it:** every number in the file comes from one of your own runs.

## Step 10 — Lint, types, tests

**Where:** the repository root — commands only
**Why this step exists:** the same three gates CI runs on every push.

**Run this:**

    uv run ruff check . && uv run ruff format .
    uv run mypy src
    uv run pytest -q

**What each part does:** `ruff check .` lints every file and `ruff format .` reformats them to the
project's style; `mypy src` type-checks the source; `pytest -q` runs the whole offline suite
quietly.

**Check it:** ruff reports no errors, mypy says `Success`, and pytest is green.

## Step 11 — Commit, tag the day, merge

**Where:** the repository root — commands only
**Why this step exists:** one branch per day, merged the same day, so the day is one diff and one
tag.

**Run this:**

    git add -A
    git commit -m "Day-25 | <your name> | Add. An eval with computed answers, tested with a weaker agent"
    git tag day-25
    git checkout main
    git merge --ff-only day-25-eval-set

**What each part does:** `git add -A` stages every change, including new and deleted files.
`git commit -m` records them as one commit; `Add` again, because the eval is new. `git tag day-25` bookmarks today's commit
locally, so `git diff day-24 day-25` shows the whole day. `git checkout main` then
`git merge --ff-only day-25-eval-set` moves `main` forward to today's branch, refusing rather than
inventing a merge commit if `main` moved.

Before you merge, read `git diff main day-25-eval-set`. Look for a number that did not come from a run.

**Check it:** `git log --oneline -1` on `main` shows today's commit, and `git status` is clean.

## Before you call it done

- `uv run pytest -q` green with no `OPENROUTER_API_KEY` set
- Making a key twice gives the same file
- The scorer refuses a repository at another commit
- The plan and the rule were written before the first request, and the hashes still fit
- `docs/evals.md` has all four scans, whatever they show
- The opinion file says who wrote it, and does not count
- You can say what your eval cannot see
