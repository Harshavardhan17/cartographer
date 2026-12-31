import pathlib

from cartographer import budget


def test_calibration_cancels_the_fixed_request_overhead() -> None:
    def counter(text: str) -> int:
        return 11 + len(text) // 4

    assert budget.chars_per_token(counter, "a" * 40, "a" * 4000) == 4.0


def test_measure_skips_vendored_and_generated_trees(tmp_path: pathlib.Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("x = 1\n")
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "vendored.py").write_text("y = 2\n")

    files, characters = budget.measure(tmp_path)

    assert files == 1
    assert characters == 6


def test_the_meter_adds_up_what_the_answers_say_for_each_model() -> None:
    meter = budget.Meter()
    meter.record({"prompt_tokens": 10, "completion_tokens": 1, "cost": 0.5}, "a")
    meter.record({"prompt_tokens": 20, "completion_tokens": 2, "cost": 0}, "b")
    meter.record({"prompt_tokens": 30, "completion_tokens": None, "cost": 0.25}, "a")

    assert (meter.calls, meter.input_tokens, meter.output_tokens, meter.cost) == (3, 60, 3, 0.75)
    assert meter.by_model["a"] == budget.Spend(2, 40, 1, 0.75)
    assert "1 calls  in 20  out 2  $0.0000  b" in str(meter)
