import json
import pathlib
import re
import threading
from collections.abc import Callable
from dataclasses import asdict
from typing import Any

import pytest

from cartographer import agent, checkpoints, graph, imports, mapper, memory, tools
from cartographer.budget import METER
from test_client import call_of
from test_graph import READ_MAP, command, map_naming

FILES = {
    "docs/guide.md": "Use greet from src/app.py\n",
    "examples/demo.py": "from app import greet\n\ngreet('x')\n",
    "tests/test_app.py": "import app\nfrom app import greet\n",
}
PARTS = 5


@pytest.fixture
def root(desk: pathlib.Path, checkout: pathlib.Path) -> pathlib.Path:
    """A repository with five top folders, counting the files that are in none."""
    for path, text in FILES.items():
        (checkout / path).parent.mkdir()
        (checkout / path).write_text(text)
    tools.set_sandbox(checkout)
    return checkout.resolve()


class Agents:
    """A scripted model for several agents: each reads its first file and reports."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, reads: str = "") -> None:
        self.tasks: list[str] = []
        self.results: list[str] = []
        self.digests: list[str] = []
        self.before: Callable[[str], None] = lambda path: None
        self.reads = reads
        self.reply = READ_MAP
        monkeypatch.setattr(agent, "post", self.post)
        monkeypatch.setattr(mapper, "post", self.post)

    def post(self, messages: list[Any], **keywords: Any) -> dict[str, Any]:
        METER.record({})
        if "response_format" in keywords:
            self.digests.append(messages[1]["content"])
            return {"choices": [{"message": {"content": json.dumps(asdict(self.reply))}}]}
        task = messages[1]["content"]
        own = re.search(r"did not see it\.\n\n(\S+)", task)
        path = self.reads or (own[1] if own else "src/app.py")
        if messages[-1]["role"] == "tool":
            self.results.append(messages[-1]["content"])
            return {"choices": [{"message": {"content": f"concluded from {path}"}}]}
        self.tasks.append(task)
        self.before(path)
        asked = json.dumps({"path": path, "start": 1, "end": 9})
        call = call_of(f"same-id-{len(path)}", "read_file", asked)
        return {"choices": [{"message": {"content": None, "tool_calls": [call]}}]}


def split_scan(root: pathlib.Path, **options: Any) -> Any:
    return graph.scan(root, 24, "one", by_folder=True, **options)


def test_an_import_is_a_pair_of_files_however_it_is_written(tmp_path: pathlib.Path) -> None:
    sources = {
        "src/pkg/__init__.py": "from .core import run\nfrom . import core\n",
        "src/pkg/core.py": "import os\nfrom .deep.low import x\n\ndef f():\n    from . import tools\n",
        "src/pkg/tools.py": "from pkg.core import run\nimport pkg.core\n",
        "src/pkg/deep/__init__.py": "",
        "src/pkg/deep/low.py": "from ..tools import t\nfrom .. import core\n",
        "tests/test_it.py": "import pkg\nfrom pkg import run\n",
        "tests/broken.py": "def (:\n",
    }
    for path, text in sources.items():
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(text)
    tools.set_sandbox(tmp_path)

    short = {
        (a.removeprefix("src/pkg/"), b.removeprefix("src/pkg/"))
        for a, b in imports.edges(tools.source_paths())
    }

    assert short == {
        ("__init__.py", "core.py"),
        ("core.py", "deep/low.py"),
        ("core.py", "tools.py"),
        ("tools.py", "core.py"),
        ("deep/low.py", "tools.py"),
        ("deep/low.py", "core.py"),
        ("tests/test_it.py", "__init__.py"),
    }


def test_every_way_to_split_keeps_every_file_once(root: pathlib.Path) -> None:
    paths = tools.source_paths()
    for parts in (imports.striped(paths, 2), imports.by_size(paths, 2), imports.by_folder(paths)):
        assert sorted(path for part in parts for path in part) == paths
        assert all(parts)
    assert len(imports.by_folder(paths)) == PARTS


def test_an_import_is_cut_when_its_files_are_in_different_parts() -> None:
    found = [("a", "b"), ("b", "c"), ("a", "c")]

    assert imports.cut(found, [["a", "b"], ["c"]]) == 2
    assert imports.cut(found, [["a", "b", "c"]]) == 0


@pytest.mark.parametrize("turns", [14, 24])
def test_all_agents_together_get_no_more_requests_than_one(turns: int, root: pathlib.Path) -> None:
    sends = graph.share(graph.start(root, turns, by_folder=True))

    assert isinstance(sends, list)
    assert len(sends) == PARTS
    assert sum(send.arg["max_turns"] + 1 for send in sends) == turns + 1
    assert graph.share(graph.start(root, turns)) == "explore"


def test_an_agent_cannot_open_a_file_of_another_with_any_tool(root: pathlib.Path) -> None:
    with tools.only(["examples/demo.py"]):
        assert "greet" in tools.read_file("examples/demo.py")
        for refused in (
            lambda: tools.read_file("src/app.py"),
            lambda: tools.outline("src/../src/app.py"),
            lambda: tools.read_symbol("src/app.py", "greet"),
        ):
            with pytest.raises(tools.ToolError, match="belongs to another agent"):
                refused()
        assert "src/app.py" not in tools.search_text("greet")
        assert tools.source_paths() == ["examples/demo.py"]
        with pytest.raises(tools.ToolError, match="outside the sandbox"):
            tools.read_file("../outside.py")

    assert "greet" in tools.read_file("src/app.py")


def test_a_file_the_reader_never_opens_stays_closed_even_in_an_agents_own_part(
    root: pathlib.Path,
) -> None:
    (root / "docs" / ".env").write_text("SECRET=1\n")

    with tools.only(["docs/.env"]), pytest.raises(tools.ToolError, match="dot-prefixed"):
        tools.read_file("docs/.env")


def test_five_at_once_keep_their_own_files_and_the_same_root(
    root: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    agents = Agents(monkeypatch)
    together = threading.Barrier(PARTS, timeout=5)
    seen: list[tuple[pathlib.Path, frozenset[str] | None]] = []

    def all_here(path: str) -> None:
        together.wait()
        seen.append((tools.SANDBOX, tools.PART.get()))
        together.wait()

    agents.before = all_here
    final = split_scan(root, at_once=PARTS)

    assert {sandbox for sandbox, _ in seen} == {root}
    assert len({part for _, part in seen}) == PARTS
    assert not any(result.startswith("error") for result in agents.results)
    assert sorted(final["visited"]) == sorted(["README.md", "src/app.py", *FILES])
    assert final["calls"] == 2 * PARTS + 1
    assert tools.PART.get() is None


def test_an_agent_that_asks_for_a_file_of_another_is_told_so(
    root: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    agents = Agents(monkeypatch, reads="src/app.py")

    final = split_scan(root, max_passes=0)

    refused = [result for result in agents.results if "belongs to another agent" in result]
    assert len(refused) == PARTS - 1
    assert final["visited"] == ["src/app.py"]


def test_the_map_writer_gets_every_conclusion_and_each_agents_text_is_fenced(
    root: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    agents = Agents(monkeypatch)

    split_scan(root)

    digest = agents.digests[0]
    for path in ("README.md", "src/app.py", *FILES):
        assert f"concluded from {path}" in digest
    markers = re.findall(r"^<<(UNTRUSTED-\w+)>>$", digest, flags=re.MULTILINE)
    assert len(markers) == len(set(markers)) == PARTS
    assert all(digest.count(f"<</{marker}>>") >= 1 for marker in markers)


def test_the_split_scan_stops_at_the_same_question_and_a_person_can_answer(
    root: pathlib.Path, desk: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    Agents(monkeypatch)

    split_scan(root)

    assert graph.waiting_map(root) is not None
    assert not (desk / "maps").exists()
    command(monkeypatch, "--approve", root)
    assert (desk / "maps" / "sample.md").read_text() == mapper.render(READ_MAP)


def test_a_second_look_is_one_agent_that_may_open_everything(
    root: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    agents = Agents(monkeypatch, reads="docs/guide.md")
    agents.reply = map_naming("src/app.py")

    def then_read_the_source(path: str) -> None:
        if len(agents.tasks) == PARTS:
            agents.reads = "src/app.py"

    agents.before = then_read_the_source
    final = split_scan(root)

    assert final["passes"] == 1
    assert len(agents.tasks) == PARTS + 1
    assert "src/app.py" in final["visited"]


def test_a_split_scan_that_died_repeats_only_the_agents_that_had_not_finished(
    root: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    agents = Agents(monkeypatch)

    def fail_on_source(path: str) -> None:
        if path == "src/app.py":
            raise ConnectionError("dropped on purpose")

    agents.before = fail_on_source
    with pytest.raises(ConnectionError):
        split_scan(root)
    done = len(agents.results)
    again = Agents(monkeypatch)

    final = split_scan(root, carry_on=True)

    assert done >= 1
    assert len(again.tasks) == PARTS - done
    assert len(final["visited"]) == PARTS


def test_every_agent_leaves_its_notes(root: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    Agents(monkeypatch)
    split_scan(root, at_once=PARTS)

    told = memory.recall(root)

    assert all(f"- {path}: lines 1-" in told for path in ("README.md", "src/app.py", *FILES))


def test_the_command_can_split_and_does_not_by_itself(
    root: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    agents = Agents(monkeypatch)
    command(monkeypatch, root)
    assert len(agents.tasks) == 1
    checkpoints.DATABASE.unlink()

    command(monkeypatch, "--by-folder", "--turns", "24", "--passes", "0", root)

    assert len(agents.tasks) == 1 + PARTS
    assert "waiting    for your answer" in capsys.readouterr().err


def test_the_count_can_be_printed_without_a_model(
    root: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("sys.argv", ["imports", str(root)])

    imports.main()

    printed = capsys.readouterr().out
    assert printed.startswith("5 files, 2 imports between them")
    assert re.search(r"by top folder +5 parts +cuts +2 \(100%\)", printed)
