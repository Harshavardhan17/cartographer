"""Add up the requests of the series, from the logs that the real runs left.

usage: python scripts/totals.py MAPS_FOLDER MEASUREMENTS_FILE

It sends nothing. The logs are in maps/, which git ignores, so they are not in the repository.
"""

import json
import pathlib
import sys
from typing import Any

Row = tuple[str, int, int, int]


def lines(path: pathlib.Path) -> list[dict[str, Any]]:
    text = path.read_text()
    if path.suffix == ".jsonl":
        return [json.loads(line) for line in text.splitlines()]
    saved = json.loads(text)
    entries: list[dict[str, Any]] = saved if isinstance(saved, list) else saved["requests"]
    return entries


def added(name: str, entries: list[dict[str, Any]]) -> Row:
    """A request counts when it was sent. Not every one got an answer."""
    sent = [entry for entry in entries if entry.get("event") == "sent"]
    tokens_in = sum(entry.get("tokens_in") or 0 for entry in entries)
    tokens_out = sum(entry.get("tokens_out") or 0 for entry in entries)
    return name, len(sent) or len(entries), tokens_in, tokens_out


def from_logs(maps: pathlib.Path) -> list[Row]:
    rows = []
    for folder in sorted(maps.glob("day-[0-9][0-9]")):
        logs = [*folder.glob("runs/requests.json*"), *folder.glob("client-run/*.json")]
        if logs:
            rows.append(added(folder.name, [entry for log in logs for entry in lines(log)]))
    return rows


def from_table(measurements: pathlib.Path) -> list[Row]:
    """The full runs of Days 07 and 08 have no log, only a row in a table."""
    rows = []
    for line in measurements.read_text().splitlines():
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) == 8 and cells[4].isdigit():
            rows.append((f"{cells[0]}, table", int(cells[4]), int(cells[5]), int(cells[6])))
    return rows


def main() -> None:
    maps, measurements = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    rows = [*from_table(measurements), *from_logs(maps)]
    rows.append(("sum", *(sum(row[place] for row in rows) for place in (1, 2, 3))))
    for name, requests, tokens_in, tokens_out in rows:
        print(f"{name:14}{requests:>6}{tokens_in:>14,}{tokens_out:>12,}")


if __name__ == "__main__":
    main()
