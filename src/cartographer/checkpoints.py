import contextlib
import hashlib
import pathlib
import sqlite3
from collections.abc import Iterator

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.checkpoint.sqlite import SqliteSaver

from cartographer.records import Finding, RepoMap, Symbol

DATABASE = pathlib.Path(".cartographer") / "scans.sqlite"
SAVED_TYPES = [(kind.__module__, kind.__name__) for kind in (RepoMap, Symbol, Finding)]


def thread_name(root: pathlib.Path) -> str:
    fingerprint = hashlib.sha256(str(root.resolve()).encode()).hexdigest()[:8]
    return f"{root.name}-{fingerprint}"


def run_config(thread: str, recursion_limit: int) -> RunnableConfig:
    return {"configurable": {"thread_id": thread}, "recursion_limit": recursion_limit}


@contextlib.contextmanager
def durable_saver(database: pathlib.Path) -> Iterator[SqliteSaver]:
    database.parent.mkdir(mode=0o700, exist_ok=True)
    database.parent.joinpath(".gitignore").write_text("*\n")
    with contextlib.closing(sqlite3.connect(database, check_same_thread=False)) as connection:
        connection.execute("PRAGMA secure_delete = ON")
        serde = JsonPlusSerializer(allowed_msgpack_modules=SAVED_TYPES)
        yield SqliteSaver(connection, serde=serde)
