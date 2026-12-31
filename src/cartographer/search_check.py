import json
import pathlib
import re
import sys
from collections.abc import Callable
from typing import Any

from cartographer import index, revisions, tools

LISTED = re.compile(r"^(?P<path>\S+\.py) (?:class|function) (?P<name>\S+) lines", re.MULTILINE)
MATCHED = re.compile(r"^(?P<path>\S+\.py):(?P<line>\d+): ", re.MULTILINE)


def owner(path: str, line: int) -> str:
    """The smallest function, class or method around a line."""
    _, spans = tools.parsed(path)
    around = [span for span in spans if span.start <= line <= span.end and span.kind != "constant"]
    return min(around, key=lambda span: span.length).name if around else "(module)"


def by_text(question: dict[str, Any]) -> list[str]:
    reply = tools.search_text(question["text"], question["folder"])
    named = [
        f"{hit['path']}::{owner(hit['path'], int(hit['line']))}" for hit in MATCHED.finditer(reply)
    ]
    return list(dict.fromkeys(named))


def by_meaning(question: dict[str, Any]) -> list[str]:
    reply = index.search_code(question["question"])
    return [f"{hit['path']}::{hit['name']}" for hit in LISTED.finditer(reply)]


def score(question: dict[str, Any], named: list[str]) -> tuple[int, int, int]:
    """How many right symbols were named, how many were named at all, and where the first is."""
    right = set(question["right"])
    first = next((place for place, name in enumerate(named, 1) if name in right), 0)
    return len(right.intersection(named)), len(named), first


def report(questions: list[dict[str, Any]], search: Callable[[dict[str, Any]], list[str]]) -> str:
    lines = [f"{'right':>7} {'named':>5} {'first':>5}  question"]
    solved = 0
    for question in questions:
        found, named, first = score(question, search(question))
        needed = 1 if question["need"] == "one" else len(question["right"])
        solved += found >= needed
        lines.append(f"{found:>3}/{needed:<3} {named:>5} {first or '-':>5}  {question['question']}")
    return "\n".join([*lines, f"solved {solved} of {len(questions)}"])


def main() -> None:
    searches = {"text": by_text, "meaning": by_meaning}
    if len(sys.argv) != 4 or sys.argv[1] not in searches:
        sys.exit("usage: python -m cartographer.search_check text|meaning QUESTIONS REPO_ROOT")
    plan = json.loads(pathlib.Path(sys.argv[2]).read_text())
    root = pathlib.Path(sys.argv[3]).resolve()
    if revisions.label(root) != plan["commit"]:
        sys.exit(f"the right answers are for {plan['commit']}, and {root} is not at that commit")
    tools.set_sandbox(root)
    for kind in ("meaning", "name"):
        print(f"\n{kind}")
        print(report([q for q in plan["questions"] if q["kind"] == kind], searches[sys.argv[1]]))


if __name__ == "__main__":
    main()
