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
