import pathlib
from collections.abc import Sequence

ASK = "--write-inside"


class BoundaryError(Exception):
    pass


def inside(place: pathlib.Path, root: pathlib.Path) -> bool:
    """Also through links: both are followed first."""
    place, root = place.resolve(), root.resolve()
    return place == root or root in place.parents


def keep_out(root: pathlib.Path, places: Sequence[pathlib.Path], instead: str) -> None:
    """Refuse before anything is written, if it would land in the repository that is read."""
    wrong = [str(place.absolute()) for place in places if inside(place, root)]
    if wrong:
        raise BoundaryError(
            f"{' and '.join(wrong)} would be inside {root}, the repository that is being read. "
            f"Nothing was written. {instead}"
        )


def write_new(path: pathlib.Path, text: str) -> None:
    """Create a file. Never replace one, and never follow a link that is already there."""
    with path.open("x") as out:
        out.write(text)
