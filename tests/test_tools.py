import pathlib

import pytest

from cartographer import tools


@pytest.fixture
def repo(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> pathlib.Path:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("one\ntwo\nthree\nfour\n")
    (tmp_path / "README.md").write_text("hello\n")
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "vendored.py").write_text("nope\n")
    monkeypatch.setattr(tools, "SANDBOX", tmp_path.resolve())
    return tmp_path


def test_list_files_skips_vendored_trees(repo: pathlib.Path) -> None:
    assert tools.list_files("*.py").splitlines() == ["src/app.py"]


def test_read_file_returns_the_requested_numbered_slice(repo: pathlib.Path) -> None:
    result = tools.read_file("src/app.py", start=2, end=3)

    assert result.splitlines()[0] == "src/app.py lines 2-3 of 4"
    assert "    2  two" in result
    assert "four" not in result


def test_read_file_refuses_to_escape_the_sandbox(repo: pathlib.Path) -> None:
    for escape in ("../../../../etc/passwd", "/etc/passwd"):
        with pytest.raises(tools.ToolError, match="outside the sandbox"):
            tools.read_file(escape)


def test_dispatch_reports_an_unknown_tool_without_raising(repo: pathlib.Path) -> None:
    result = tools.dispatch("delete_everything", "{}")

    assert result.startswith("error:")
    assert "list_files" in result


def test_dispatch_reports_malformed_arguments(repo: pathlib.Path) -> None:
    result = tools.dispatch("read_file", '{"path": "src/app.py", ')

    assert result.startswith("error:")
    assert "not valid JSON" in result


def test_dispatch_reports_an_argument_the_tool_does_not_have(repo: pathlib.Path) -> None:
    result = tools.dispatch("read_file", '{"path": "src/app.py", "lines": 10}')

    assert result.startswith("error: wrong arguments for read_file")


def test_dispatch_turns_a_raising_tool_into_a_message(repo: pathlib.Path) -> None:
    result = tools.dispatch("read_file", '{"path": "gone.py", "start": 1, "end": 5}')

    assert result.startswith("error:")
    assert "not a readable file" in result
