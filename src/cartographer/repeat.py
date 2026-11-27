import collections
import pathlib
import sys

from cartographer.agent import describe_file
from cartographer.budget import METER
from cartographer.config import SAMPLING
from cartographer.records import FileReport


def symbol_names(report: FileReport) -> set[str]:
    return {found.name for found in report.symbols}


def agreement(runs: list[set[str]]) -> tuple[list[str], list[str]]:
    counts: collections.Counter[str] = collections.Counter()
    for names in runs:
        counts.update(names)
    stable = sorted(name for name, seen in counts.items() if seen == len(runs))
    variable = sorted(name for name, seen in counts.items() if seen < len(runs))
    return stable, variable


def main() -> None:
    if len(sys.argv) not in (2, 3):
        sys.exit("usage: python -m cartographer.repeat FILE [RUNS]")
    path = pathlib.Path(sys.argv[1])
    run_count = int(sys.argv[2]) if len(sys.argv) == 3 else 3

    observed = [symbol_names(describe_file(path)) for _ in range(run_count)]
    stable, variable = agreement(observed)
    total = len(stable) + len(variable)

    print(f"file      {path}")
    print(f"config    {SAMPLING}")
    for index, names in enumerate(observed, start=1):
        print(f"run {index}     {len(names):3} symbols  {', '.join(sorted(names))}")
    print(f"stable    {len(stable):3}  {', '.join(stable)}")
    print(f"variable  {len(variable):3}  {', '.join(variable)}")
    if total:
        print(f"agreement {100 * len(stable) // total}% of distinct names seen in every run")
    print(f"[meter] {METER}", file=sys.stderr)


if __name__ == "__main__":
    main()
