import array
import ast
import math
import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass

from cartographer import checkpoints, embedding, symbols, tools, trust

DATABASE = checkpoints.DATABASE.with_name("index.sqlite")
SHOWN = 8
SCHEMA = """
CREATE TABLE IF NOT EXISTS files (
    root TEXT, path TEXT, print TEXT, model TEXT, PRIMARY KEY (root, path)
);
CREATE TABLE IF NOT EXISTS chunks (
    root TEXT, path TEXT, name TEXT, kind TEXT, start INTEGER, end INTEGER, vector BLOB
);
"""


@dataclass(frozen=True)
class Chunk:
    span: symbols.Span
    text: str


def chunks(path: str) -> list[Chunk]:
    """One per function, class and method. The last definition of a name wins."""
    source, _ = tools.parsed(path)
    lines = source.splitlines()
    found: dict[str, Chunk] = {}
    for node, name in symbols.definitions(ast.parse(source)):
        end = max(node.lineno, node.body[0].lineno - 1)
        signature = " ".join(" ".join(lines[node.lineno - 1 : end]).split())
        described = ast.get_docstring(node) or ""
        text = "\n".join(part for part in (path, name, signature, described) if part)
        found[name] = Chunk(symbols.span_of(node, name), text)
    return list(found.values())


def pack(vector: list[float]) -> bytes:
    length = math.sqrt(sum(value * value for value in vector)) or 1.0
    return array.array("f", [value / length for value in vector]).tobytes()


def closeness(left: bytes, right: bytes) -> float:
    return sum(a * b for a, b in zip(memoryview(left).cast("f"), memoryview(right).cast("f")))


def python_files() -> Iterator[tuple[str, str]]:
    for path in tools.source_paths():
        if path.endswith(tuple(tools.PYTHON_SUFFIXES)) and (print_ := tools.fingerprint(path)):
            yield path, print_


def refresh(connection: sqlite3.Connection) -> None:
    """Embed what is new or changed, and drop everything that is not on disk as it was."""
    root = str(tools.SANDBOX)
    now = dict(python_files())
    known = connection.execute("SELECT path, print, model FROM files WHERE root = ?", (root,))
    current = {
        path for path, print_, model in known if (now.get(path), embedding.NAME) == (print_, model)
    }
    for table in ("files", "chunks"):
        listed = connection.execute(f"SELECT DISTINCT path FROM {table} WHERE root = ?", (root,))
        gone = [(root, path) for (path,) in listed.fetchall() if path not in current]
        connection.executemany(f"DELETE FROM {table} WHERE root = ? AND path = ?", gone)
    fresh: list[tuple[str, Chunk]] = []
    for path in now.keys() - current:
        try:
            fresh += [(path, chunk) for chunk in chunks(path)]
        except tools.ToolError:
            continue
    vectors = embedding.embed([chunk.text for _, chunk in fresh]) if fresh else []
    connection.executemany(
        "INSERT INTO chunks VALUES (?, ?, ?, ?, ?, ?, ?)",
        [
            (
                root,
                path,
                chunk.span.name,
                chunk.span.kind,
                chunk.span.start,
                chunk.span.end,
                pack(vector),
            )
            for (path, chunk), vector in zip(fresh, vectors, strict=True)
        ],
    )
    connection.executemany(
        "INSERT INTO files VALUES (?, ?, ?, ?)",
        [(root, path, now[path], embedding.NAME) for path in now.keys() - current],
    )


def nearest(query: str) -> list[tuple[str, symbols.Span]]:
    with checkpoints.private_tables(DATABASE, SCHEMA) as connection:
        refresh(connection)
        rows = connection.execute(
            "SELECT path, name, kind, start, end, vector FROM chunks WHERE root = ?",
            (str(tools.SANDBOX),),
        ).fetchall()
    if not rows:
        return []
    wanted = pack(embedding.embed([query])[0])
    ranked = sorted(rows, key=lambda row: (-closeness(wanted, row[5]), row[0], row[3]))
    return [(row[0], symbols.Span(*row[1:5])) for row in ranked[:SHOWN]]


def search_code(query: str) -> str:
    if not query.strip():
        raise tools.ToolError("query is empty; describe what the code does in a few words")
    found = nearest(query)
    if not found:
        return "no Python symbols to search in this repository"
    listed = "\n".join(
        f"{path} {span.kind} {span.name} lines {span.start}-{span.end}" for path, span in found
    )
    return (
        f"The {len(found)} symbols whose name and description are closest. There is always a "
        f"closest one, so none of them may be right: read one before you use it.\n"
        f"{trust.quoted(listed)}"
    )
