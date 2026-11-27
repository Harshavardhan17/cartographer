from cartographer import repeat
from cartographer.records import FileReport, Symbol


def symbol(name: str) -> Symbol:
    return Symbol(name=name, kind="function", file="app.py", line=1, role="does a thing")


def test_agreement_splits_names_by_whether_every_run_found_them() -> None:
    stable, variable = repeat.agreement([{"parse", "main"}, {"parse", "render"}, {"parse", "main"}])

    assert stable == ["parse"]
    assert variable == ["main", "render"]


def test_identical_runs_leave_nothing_variable() -> None:
    stable, variable = repeat.agreement([{"a", "b"}, {"a", "b"}])

    assert stable == ["a", "b"]
    assert variable == []


def test_symbol_names_collapses_repeated_definitions() -> None:
    report = FileReport(symbols=[symbol("main"), symbol("main"), symbol("run")], findings=[])

    assert repeat.symbol_names(report) == {"main", "run"}
