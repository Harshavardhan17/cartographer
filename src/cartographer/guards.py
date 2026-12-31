import re
import sys
from collections.abc import Mapping
from typing import Any

REFUSED_IN_A_ROW = 8

CUT_REPLY = """Your last reply was cut off at the reply limit, so you may not have asked for everything
you wanted, and the last call may be incomplete. The calls that arrived were run. Ask for less
at once."""

CUT_ANSWER = "[This answer was cut off at the reply limit. What it did not get to is not known.]"

NOT_RUN = (
    "error: not run. The {count} calls before this one in the same reply were all refused, the last "
    "with: {reason} Read the reason, then ask again for what you still need."
)


class GuardError(Exception):
    """The run stops here, and says why."""


class CutOffError(GuardError):
    pass


class SameFailureError(GuardError):
    pass


def was_cut(body: Mapping[str, Any]) -> bool:
    """The provider says that the model stopped because of the limit, and not because it was done."""
    return bool(body["choices"][0].get("finish_reason") == "length")


def whole(body: Mapping[str, Any]) -> Mapping[str, Any]:
    """For a reply that is worth nothing if a part is missing."""
    if was_cut(body):
        length = len(str(body["choices"][0]["message"].get("content") or ""))
        raise CutOffError(
            f"the reply was cut off at the reply limit, after {length} characters. The same request "
            f"would be cut off again, so it is not repeated. Raise CARTOGRAPHER_MAX_TOKENS"
        )
    return body


class Repairs:
    """Lets a model try again as long as the failure changes."""

    def __init__(self) -> None:
        self.last = ""

    def failed(self, error: Exception) -> None:
        said = str(error)
        kind = re.sub(r"\d+", "N", said) if said.startswith("not JSON") else said
        if kind == self.last:
            raise SameFailureError(f"the repair failed in the same way again: {said}") from error
        self.last = kind


class Refusals:
    """Counts refused calls in a row, inside one reply of the model."""

    def __init__(self) -> None:
        self.row = 0
        self.reason = ""
        self.skipped = 0

    def instead(self) -> str | None:
        """What to answer in place of running the next call, if it should not be run."""
        if self.row < REFUSED_IN_A_ROW:
            return None
        self.skipped += 1
        return NOT_RUN.format(count=self.row, reason=self.reason)

    def saw(self, result: str) -> None:
        refused = result.startswith("error:")
        self.row = self.row + 1 if refused else 0
        self.reason = result.splitlines()[0][:200] if refused else ""


def report(text: str) -> None:
    print(f"[guard] {text}", file=sys.stderr)
