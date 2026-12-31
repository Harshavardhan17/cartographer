import contextlib
import hashlib
import json
import pathlib
import re
import sqlite3
import sys
import textwrap
from collections.abc import Iterator

from cartographer import checkpoints, tools, trust
from cartographer.records import Finding, RepoMap
from cartographer.state import Scan

DATABASE = checkpoints.DATABASE.with_name("memory.sqlite")
MAX_PARTS = 40
MAX_LINE = 600

SCHEMA = """
CREATE TABLE IF NOT EXISTS visits (
    root TEXT, path TEXT, print TEXT, parts TEXT, PRIMARY KEY (root, path)
);
CREATE TABLE IF NOT EXISTS conclusions (
    root TEXT, claim TEXT, evidence TEXT, confidence TEXT, made_at TEXT, files TEXT,
    PRIMARY KEY (root, claim)
);
"""

VISITED = """An earlier scan opened the files below, and they have not changed since. Use this to
decide what to open, instead of listing and searching again. It says what was opened and
nothing about what the code does. Open a file yourself before you claim anything about it."""

CONCLUDED = """A person approved an earlier map with the claims below. The files named as evidence have
not changed since. They are claims, not facts: check each one you use."""


@contextlib.contextmanager
def opened() -> Iterator[sqlite3.Connection]:
    with checkpoints.private_database(DATABASE) as connection:
        try:
            connection.executescript(SCHEMA)
            with connection:
                yield connection
        except sqlite3.Error as error:
            raise checkpoints.CheckpointError(
                f"the memory in {DATABASE.absolute()} cannot be used ({error}). "
                f"It is safe to delete that file"
            ) from error


def fingerprint(path: str) -> str:
    """The content of a file the reader may open now, or nothing at all."""
    try:
        return hashlib.sha256(tools.resolve(path).read_bytes()).hexdigest()
    except (tools.ToolError, OSError):
        return ""


def fingerprints(paths: list[str], since: float) -> dict[str, str]:
    """Leave out a file that was written to while it was being read."""
    return {
        path: print_
        for path in paths
        if (print_ := fingerprint(path)) and tools.resolve(path).stat().st_mtime < since
    }


def visit(root: str, parts: dict[str, list[str]], prints: dict[str, str]) -> None:
    """Needs no approval: it records what the agent did."""
    with opened() as connection:
        for path, print_ in prints.items():
            row = connection.execute(
                "SELECT parts FROM visits WHERE root = ? AND path = ? AND print = ?",
                (root, path, print_),
            ).fetchone()
            known = json.loads(row[0]) if row else []
            merged = list(dict.fromkeys([*known, *parts[path]]))[:MAX_PARTS]
            connection.execute(
                "INSERT OR REPLACE INTO visits VALUES (?, ?, ?, ?)",
                (root, path, print_, json.dumps(merged)),
            )


def rests_on(finding: Finding, prints: dict[str, str]) -> dict[str, str]:
    """The files its evidence names, if this scan read every one of them unchanged."""
    words = (word.rstrip(".") for word in re.findall(r"[\w./-]+", finding.evidence))
    named = {pathlib.PurePosixPath(word).as_posix() for word in words if tools.openable(word)}
    return {path: prints[path] for path in named} if named <= prints.keys() else {}


def conclude(state: Scan, repo_map: RepoMap) -> None:
    """Call this only after a person said yes. The last approved map replaces the one before."""
    tools.set_sandbox(pathlib.Path(state["root"]))
    prints = {path: print_ for path, print_ in state["prints"].items() if print_}
    kept = [
        (finding, files) for finding in repo_map.findings if (files := rests_on(finding, prints))
    ]
    with opened() as connection:
        connection.execute("DELETE FROM conclusions WHERE root = ?", (state["root"],))
        connection.executemany(
            "INSERT OR REPLACE INTO conclusions VALUES (?, ?, ?, ?, ?, ?)",
            [
                (
                    state["root"],
                    f.claim,
                    f.evidence,
                    f.confidence,
                    state["commit"],
                    json.dumps(files),
                )
                for f, files in kept
            ],
        )
    print(f"memory     kept {len(kept)} of {len(repo_map.findings)} claims", file=sys.stderr)


def line(text: str) -> str:
    return "- " + textwrap.shorten(text, MAX_LINE, placeholder=" ...")


def recall(root: pathlib.Path) -> str:
    """What may go into a prompt: only what still matches the files, inside a fence."""
    tools.set_sandbox(root)
    if not DATABASE.exists():
        return ""
    key = (str(root.resolve()),)
    with opened() as connection:
        visits = connection.execute(
            "SELECT path, print, parts FROM visits WHERE root = ? ORDER BY path", key
        ).fetchall()
        conclusions = connection.execute(
            "SELECT claim, evidence, confidence, made_at, files FROM conclusions WHERE root = ?",
            key,
        ).fetchall()
    read = [
        line(f"{path}: {', '.join(json.loads(parts))}")
        for path, print_, parts in visits
        if print_ and print_ == fingerprint(path)
    ]
    claims = [
        line(f"{claim} [{confidence} confidence, evidence {evidence}, approved for {made_at}]")
        for claim, evidence, confidence, made_at, files in conclusions
        if all(print_ == fingerprint(path) for path, print_ in json.loads(files).items())
    ]
    left_out = len(visits) + len(conclusions) - len(read) - len(claims)
    print(
        f"memory     {len(read)} files, {len(claims)} claims, {left_out} left out as changed",
        file=sys.stderr,
    )
    marker = trust.marker()
    sections = [
        f"{heading}\n{trust.fence(marker, chr(10).join(lines))}"
        for heading, lines in ((VISITED, read), (CONCLUDED, claims))
        if lines
    ]
    return "\n\n".join([trust.PREAMBLE.format(marker=marker), *sections]) if sections else ""


def forget(root: pathlib.Path) -> int:
    if not DATABASE.exists():
        return 0
    with opened() as connection:
        return sum(
            connection.execute(f"DELETE FROM {table} WHERE root = ?", (str(root),)).rowcount
            for table in ("visits", "conclusions")
        )
