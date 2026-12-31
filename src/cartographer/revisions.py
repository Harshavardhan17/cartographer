import pathlib
import subprocess


class RevisionError(Exception):
    pass


def git(root: pathlib.Path, *arguments: str) -> str:
    finished = subprocess.run(
        ("git", "--no-optional-locks", "-c", "core.fsmonitor=false", "-C", str(root), *arguments),
        capture_output=True,
        text=True,
        check=False,
    )
    if finished.returncode != 0:
        detail = finished.stderr.strip() or f"git {arguments[0]} failed in {root}"
        raise RevisionError(detail.splitlines()[-1])
    return finished.stdout.strip()


def commit_for(root: pathlib.Path, ref: str) -> str:
    if not ref or ref.startswith("-"):
        raise RevisionError(f"{ref!r} is not a revision name")
    resolved = git(root, "rev-parse", "--verify", f"{ref}^{{commit}}")
    if len(resolved) not in (40, 64):
        raise RevisionError(f"{ref} did not resolve to a single commit")
    return resolved


def dirty(root: pathlib.Path) -> bool:
    return bool(git(root, "status", "--porcelain"))


def candidates(root: pathlib.Path, head: str) -> list[str]:
    warning = "  (uncommitted changes on disk, so a checkout would not match this)"
    listed = [f"HEAD {head[:12]}{warning if dirty(root) else ''}"]
    refs = git(
        root,
        "for-each-ref",
        "--count=5",
        "--sort=-creatordate",
        "--format=%(refname:short) %(if)%(*objectname)%(then)%(*objectname:short=12)"
        "%(else)%(objectname:short=12)%(end)",
        "refs/tags",
        "refs/heads",
    )
    listed.extend(refs.splitlines())
    return listed


def label(root: pathlib.Path) -> str:
    if not (root / ".git").exists():
        return "no recorded commit"
    head = commit_for(root, "HEAD")
    return f"{head} plus uncommitted changes" if dirty(root) else head
