import contextlib
import hashlib
import os
import pathlib
import sqlite3
from collections.abc import Iterator

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.checkpoint.sqlite import SqliteSaver

from cartographer import boundary
from cartographer.records import Finding, RepoMap, Symbol

STATE_VARIABLE = "CARTOGRAPHER_STATE_IN"
DATABASE = (
    pathlib.Path(os.environ.get(STATE_VARIABLE, "").strip() or ".")
    / ".cartographer"
    / "scans.sqlite"
)
SAVED_TYPES = [(kind.__module__, kind.__name__) for kind in (RepoMap, Symbol, Finding)]


class CheckpointError(Exception):
    pass


def thread_name(root: pathlib.Path) -> str:
    fingerprint = hashlib.sha256(str(root.resolve()).encode()).hexdigest()[:8]
    return f"{root.name}-{fingerprint}"


def run_config(thread: str, recursion_limit: int, at_once: int = 1) -> RunnableConfig:
    return {
        "configurable": {"thread_id": thread},
        "recursion_limit": recursion_limit,
        "max_concurrency": at_once,
    }


def keep_state_out(root: pathlib.Path) -> None:
    """The saved scan holds source code. It goes into the repository only if somebody chose that."""
    if not os.environ.get(STATE_VARIABLE, "").strip():
        boundary.keep_out(
            root,
            [DATABASE.parent],
            f"Start from another folder, or set {STATE_VARIABLE} to the folder that should hold it.",
        )


def private_folder(folder: pathlib.Path) -> None:
    folder.mkdir(mode=0o700, exist_ok=True)
    folder.joinpath(".gitignore").write_text("*\n")


@contextlib.contextmanager
def private_database(database: pathlib.Path) -> Iterator[sqlite3.Connection]:
    try:
        private_folder(database.parent)
        opened = sqlite3.connect(database, check_same_thread=False)
    except (OSError, sqlite3.Error) as error:
        raise CheckpointError(
            f"nothing can be saved in {database.parent.absolute()} ({error}). "
            f"Set {STATE_VARIABLE} to a folder you can write to"
        ) from error
    with contextlib.closing(opened) as connection:
        connection.execute("PRAGMA secure_delete = ON")
        yield connection


@contextlib.contextmanager
def private_tables(database: pathlib.Path, schema: str) -> Iterator[sqlite3.Connection]:
    """One transaction on tables that can be built again."""
    with private_database(database) as connection:
        try:
            connection.executescript(schema)
            with connection:
                yield connection
        except sqlite3.Error as error:
            raise CheckpointError(
                f"{database.absolute()} cannot be used ({error}). It is safe to delete that file"
            ) from error


@contextlib.contextmanager
def durable_saver(database: pathlib.Path) -> Iterator[SqliteSaver]:
    with private_database(database) as connection:
        serde = JsonPlusSerializer(allowed_msgpack_modules=SAVED_TYPES)
        yield SqliteSaver(connection, serde=serde)
