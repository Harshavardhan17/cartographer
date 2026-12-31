import pathlib
import sys
import threading
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

SOURCE_SUFFIXES = {".py", ".pyi", ".md", ".rst", ".toml", ".cfg", ".ini", ".yaml", ".yml"}
SKIP_DIRECTORIES = {
    ".cartographer",
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
}

COUNTING = threading.Lock()
SMALL = "def add(a: int, b: int) -> int:\n    return a + b\n"
LARGE = SMALL * 80


def source_files(root: pathlib.Path) -> Iterator[pathlib.Path]:
    for path in root.rglob("*"):
        if path.suffix not in SOURCE_SUFFIXES or not path.is_file():
            continue
        if SKIP_DIRECTORIES.intersection(path.relative_to(root).parts):
            continue
        yield path


def measure(root: pathlib.Path) -> tuple[int, int]:
    paths = list(source_files(root))
    return len(paths), sum(len(path.read_text(errors="ignore")) for path in paths)


def chars_per_token(count: Callable[[str], int], small: str, large: str) -> float:
    return (len(large) - len(small)) / (count(large) - count(small))


@dataclass
class Spend:
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost: float = 0.0

    def __str__(self) -> str:
        return (
            f"{self.calls} calls  in {self.input_tokens}  "
            f"out {self.output_tokens}  ${self.cost:.4f}"
        )


@dataclass
class Meter(Spend):
    """What the answers reported, in all and for each model that answered."""

    by_model: dict[str, Spend] = field(default_factory=dict)

    def record(self, usage: dict[str, Any], model: str = "unknown") -> None:
        with COUNTING:
            for spend in (self, self.by_model.setdefault(model, Spend())):
                spend.calls += 1
                spend.input_tokens += usage.get("prompt_tokens") or 0
                spend.output_tokens += usage.get("completion_tokens") or 0
                spend.cost += usage.get("cost") or 0.0

    def __str__(self) -> str:
        models = [f"{spend}  {model}" for model, spend in sorted(self.by_model.items())]
        return "\n        ".join([super().__str__(), *(models if len(models) > 1 else [])])


METER = Meter()


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("usage: python -m cartographer.budget REPO_ROOT")
    from cartographer import agent, budget

    ratio = chars_per_token(agent.prompt_tokens, SMALL, LARGE)
    files, characters = measure(pathlib.Path(sys.argv[1]))
    print(f"files       {files}")
    print(f"characters  {characters}")
    print(f"ratio       {ratio:.2f} characters per token")
    print(f"tokens      {int(characters / ratio)}")
    print(f"calibration {budget.METER}")


if __name__ == "__main__":
    main()
