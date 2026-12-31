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
