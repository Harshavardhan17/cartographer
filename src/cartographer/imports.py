import ast
import pathlib
import sys

from cartographer import tools

Edge = tuple[str, str]


def module(path: str) -> str:
    parts = list(pathlib.PurePosixPath(path).with_suffix("").parts)
    parts = parts[1:] if parts[0] == "src" else parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def imported(path: str, node: ast.AST) -> list[str]:
    """The dotted names one import statement may refer to, the longest first."""
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    if not isinstance(node, ast.ImportFrom):
        return []
    base = [node.module] if node.module else []
    if node.level:
        inside = pathlib.PurePosixPath(path).name == "__init__.py"
        package = module(path).split(".")[: None if inside else -1]
        base = package[: len(package) - node.level + 1] + base
    return [".".join([*base, alias.name]) for alias in node.names]


def edges(paths: list[str]) -> list[Edge]:
    """Pairs of files where the first imports the second. Counts each pair once."""
    owner = {module(path): path for path in paths if path.endswith(".py")}
    found: set[Edge] = set()
    for path in owner.values():
        try:
            tree = ast.parse(tools.resolve(path).read_text(errors="replace"))
        except SyntaxError:
            continue
        names = [name for node in ast.walk(tree) for name in imported(path, node)]
        targets = {owner.get(name) or owner.get(name.rpartition(".")[0]) for name in names}
        found |= {(path, target) for target in targets if target and target != path}
    return sorted(found)


def striped(paths: list[str], count: int) -> list[list[str]]:
    """One file to each part in turn."""
    return [paths[start::count] for start in range(count) if paths[start::count]]


def by_size(paths: list[str], count: int) -> list[list[str]]:
    """Neighbours stay together, and each part has about the same number of characters."""
    sizes = {path: tools.resolve(path).stat().st_size for path in paths}
    share = sum(sizes.values()) / count
    parts: list[list[str]] = [[] for _ in range(count)]
    seen = 0.0
    for path in paths:
        parts[min(int((seen + sizes[path] / 2) / share), count - 1)].append(path)
        seen += sizes[path]
    return [part for part in parts if part]


def by_folder(paths: list[str]) -> list[list[str]]:
    """One part for each top folder, however many there are."""
    folders: dict[str, list[str]] = {}
    for path in paths:
        folders.setdefault(path.partition("/")[0] if "/" in path else ".", []).append(path)
    return list(folders.values())


def cut(found: list[Edge], parts: list[list[str]]) -> int:
    owner = {path: number for number, part in enumerate(parts) for path in part}
    return sum(owner[left] != owner[right] for left, right in found)


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("usage: python -m cartographer.imports REPO_ROOT")
    tools.set_sandbox(pathlib.Path(sys.argv[1]))
    paths = tools.source_paths()
    found = edges(paths)
    ways = {f"{count} parts, in turn": striped(paths, count) for count in (2, 5, 10)}
    ways |= {f"{count} parts, by size": by_size(paths, count) for count in (2, 5, 10)}
    ways |= {"by top folder": by_folder(paths)}
    print(f"{len(paths)} files, {len(found)} imports between them")
    for name, parts in ways.items():
        lost = cut(found, parts)
        print(f"{name:20} {len(parts):3} parts  cuts {lost:4} ({lost / max(len(found), 1):.0%})")


if __name__ == "__main__":
    main()
