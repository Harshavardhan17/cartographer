import pathlib
import textwrap

import pytest

from cartographer import symbols, tools

SAMPLE = textwrap.dedent(
    '''\
    """Module docstring."""

    import os

    LIMIT = 3
    TABLE = {
        "a": 1,
        "b": 2,
    }


    def helper(value: int) -> int:
        return value + LIMIT


    class Reader:
        """Reads things."""

        def __init__(self, path: str) -> None:
            self.path = path

        @property
        def name(self) -> str:
            return self.path


    async def fetch(url: str) -> str:
        return url
    '''
)

BULK = "\n\n\n".join(
    "\n".join(
        [f"def function_{number}(value: int) -> int:"]
        + [f"    value += {step}" for step in range(12)]
        + ["    return value"]
    )
    for number in range(25)
)

HUGE = (
    "def enormous() -> int:\n"
    + "".join(f"    x = {step}\n" for step in range(500))
    + "    return x\n"
)


def line_of(needle: str) -> int:
    return next(
        number for number, line in enumerate(SAMPLE.splitlines(), start=1) if needle in line
    )


@pytest.fixture
def repo(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> pathlib.Path:
    (tmp_path / "app.py").write_text(SAMPLE)
    (tmp_path / "bulk.py").write_text(BULK + "\n")
    (tmp_path / "huge.py").write_text(HUGE)
    (tmp_path / "broken.py").write_text("def oops(:\n")
    (tmp_path / "README.md").write_text("# hello\nsecond line\n")
    monkeypatch.setattr(tools, "SANDBOX", tmp_path.resolve())
    monkeypatch.setattr(tools, "TOOL_SCHEMAS", tools.toolset("symbol"))
    return tmp_path


def test_index_finds_constants_functions_classes_and_methods() -> None:
    spans = {span.name: span for span in symbols.index(SAMPLE)}

    assert list(spans) == [
        "LIMIT",
        "TABLE",
        "helper",
        "Reader",
        "Reader.__init__",
        "Reader.name",
        "fetch",
    ]
    assert [span.kind for span in spans.values()] == [
        "constant",
        "constant",
        "function",
        "class",
        "function",
        "function",
        "function",
    ]


def test_a_multi_line_constant_gets_its_whole_span() -> None:
    table = {span.name: span for span in symbols.index(SAMPLE)}["TABLE"]

    assert table.start == line_of("TABLE = {")
    assert table.end == line_of("}")
    assert table.length == 4


def test_a_decorator_belongs_to_the_symbol_it_decorates() -> None:
    spans = {span.name: span for span in symbols.index(SAMPLE)}

    assert spans["Reader.name"].start == line_of("@property")
    assert spans["Reader"].end == spans["Reader.name"].end
    assert "@property" in symbols.numbered(
        SAMPLE, spans["Reader.name"].start, spans["Reader.name"].end
    )


def test_matches_resolves_a_bare_method_name_to_its_class() -> None:
    spans = symbols.index(SAMPLE)

    assert [span.name for span in symbols.matches(spans, "name")] == ["Reader.name"]
    assert [span.name for span in symbols.matches(spans, "Reader.name")] == ["Reader.name"]
    assert symbols.matches(spans, "missing") == []


def test_read_symbol_returns_one_definition_not_the_whole_file(repo: pathlib.Path) -> None:
    result = tools.read_symbol("app.py", "helper")

    assert result.splitlines()[0] == "app.py function helper lines 12-13"
    assert "   12  def helper(value: int) -> int:" in result
    assert "class Reader" not in result
    assert "async def fetch" not in result


def test_read_symbol_accepts_the_bare_method_name_too(repo: pathlib.Path) -> None:
    assert tools.read_symbol("app.py", "name") == tools.read_symbol("app.py", "Reader.name")


def test_an_outline_is_a_fraction_of_the_file_it_describes(repo: pathlib.Path) -> None:
    whole = tools.read_file("bulk.py", start=1, end=400)
    sketch = tools.outline("bulk.py")

    assert whole.splitlines()[0] == "bulk.py lines 1-398 of 398"
    assert sketch.splitlines()[0] == "bulk.py: 25 symbols across 398 lines"
    assert len(sketch) < len(whole) // 4
    assert "function_24" in sketch
    assert "value +=" not in sketch


def test_reading_one_symbol_costs_a_tenth_of_reading_its_file(repo: pathlib.Path) -> None:
    whole = tools.read_file("bulk.py", start=1, end=400)
    one = tools.read_symbol("bulk.py", "function_7")

    assert one.splitlines()[0] == "bulk.py function function_7 lines 113-126"
    assert len(one) * 10 < len(whole)
    assert "def function_7" in one
    assert "def function_8" not in one


def test_a_wrong_name_comes_back_with_the_list_of_right_ones(repo: pathlib.Path) -> None:
    result = tools.dispatch("read_symbol", '{"path": "app.py", "name": "nope"}')

    assert result.startswith("error: app.py has no symbol named 'nope'")
    assert "Reader.name" in result


def test_a_symbol_over_the_cap_says_where_to_start_reading(repo: pathlib.Path) -> None:
    result = tools.dispatch("read_symbol", '{"path": "huge.py", "name": "enormous"}')

    assert result.startswith("error:")
    assert "over the 400 line cap" in result
    assert "from line 1" in result


def test_outline_sends_a_non_python_file_to_read_file(repo: pathlib.Path) -> None:
    result = tools.dispatch("outline", '{"path": "README.md"}')

    assert result.startswith("error:")
    assert "read_file" in result


def test_outline_reports_a_syntax_error_instead_of_raising(repo: pathlib.Path) -> None:
    result = tools.dispatch("outline", '{"path": "broken.py"}')

    assert result.startswith("error:")
    assert "does not parse as Python" in result
