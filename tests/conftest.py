import pathlib
import subprocess
from collections.abc import Callable, Iterator

import pytest

from cartographer import memory, tools

APP = 'VALUE = 1\n\n\ndef greet(name: str) -> str:\n    return f"hello {name}"\n'


def git(root: pathlib.Path, *arguments: str) -> None:
    subprocess.run(("git", "-C", str(root), *arguments), check=True, capture_output=True)


@pytest.fixture(autouse=True)
def nothing_left_behind() -> Iterator[None]:
    """A test that remembers must run in a folder of its own."""
    left = pathlib.Path.cwd() / memory.DATABASE
    before = left.exists()
    yield
    assert left.exists() == before


@pytest.fixture
def checkout(tmp_path: pathlib.Path) -> pathlib.Path:
    root = tmp_path / "sample"
    (root / "src").mkdir(parents=True)
    (root / "src" / "app.py").write_text(APP)
    (root / "README.md").write_text("# hello\n")
    git(root, "init", "-q")
    git(root, "config", "user.email", "tests@example.invalid")
    git(root, "config", "user.name", "cartographer tests")
    git(root, "config", "commit.gpgsign", "false")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "first commit")
    return root


@pytest.fixture
def add_commit(checkout: pathlib.Path) -> Callable[[str], None]:
    def make(name: str) -> None:
        (checkout / name).write_text("EXTRA = 2\n")
        git(checkout, "add", "-A")
        git(checkout, "commit", "-qm", f"add {name}")

    return make


@pytest.fixture
def repo(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> pathlib.Path:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text(APP)
    (tmp_path / "README.md").write_text("# hello\n")
    monkeypatch.setattr(tools, "SANDBOX", tmp_path.resolve())
    return tmp_path


@pytest.fixture
def desk(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    """The folder the command runs in, which is not the repository it scans."""
    folder = tmp_path_factory.mktemp("desk")
    monkeypatch.chdir(folder)
    return folder
