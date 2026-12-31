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
