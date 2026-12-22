"""Generate ``tests/fixtures/three_cherries.json`` from ``three_cherries.txt``.

The text grid is the source of truth: 23 rows of exactly 22 characters, ``.``
for plain fabric, ``B`` for a black full cross, ``R`` for a red one. The motif
is three red cherries (top left, top right and one below) on black stems,
under a black leaf. The JSON is written by the repository's serializer, never
by hand.

Run from the repository root::

    python tools/make_three_cherries.py          # write the JSON
    python tools/make_three_cherries.py --check  # exit 1 if the JSON is stale
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from stitchroute.core.model import Colour, Project, RouteSettings  # noqa: E402
from stitchroute.core.serialization import dumps  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"
TEXT_PATH = FIXTURES / "three_cherries.txt"
JSON_PATH = FIXTURES / "three_cherries.json"

NAME = "three_cherries"
ROWS, COLUMNS = 23, 22
FABRIC_COUNT = 14
#: Palette order: red first, then black.
PALETTE = (
    Colour("red", "Red", "#d01828", "diamond"),
    Colour("black", "Black", "#202020", "square"),
)
COLOUR_OF = {"R": "red", "B": "black"}
CHAR_OF = {colour: char for char, colour in COLOUR_OF.items()}
ALPHABET = frozenset(".") | frozenset(COLOUR_OF)


def parse_grid(text: str) -> list[str]:
    """The rows of the grid, checked: 23 rows of 22 characters from ``.BR`` (one final newline allowed)."""
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    if len(lines) != ROWS:
        raise ValueError(f"{NAME}: {len(lines)} rows, expected {ROWS}")
    for y, line in enumerate(lines, start=1):
        if len(line) != COLUMNS:
            raise ValueError(f"{NAME}: row {y} has {len(line)} characters, expected {COLUMNS}")
        unknown = sorted(set(line) - ALPHABET)
        if unknown:
            raise ValueError(f"{NAME}: row {y} has {', '.join(map(repr, unknown))}; only '.', 'B' and 'R' are allowed")
    return lines


def build_project(rows: list[str]) -> Project:
    """The project for the rows: default route settings, no ornaments."""
    project = Project(
        COLUMNS, ROWS, name=NAME, fabric_count=FABRIC_COUNT, colours=PALETTE, route_settings=RouteSettings()
    )
    for y, row in enumerate(rows):
        for x, char in enumerate(row):
            if char in COLOUR_OF:
                project.set_cell(x, y, COLOUR_OF[char])
    return project


def grid_of(project: Project) -> list[str]:
    """The rows a project's full crosses make, the inverse of :func:`build_project`."""
    rows = [["."] * project.width for _ in range(project.height)]
    for cell in project.cells:
        rows[cell.y][cell.x] = CHAR_OF[cell.colour_id]
    return ["".join(row) for row in rows]


def generate() -> str:
    """The JSON text for the fixture, from the text grid."""
    return dumps(build_project(parse_grid(TEXT_PATH.read_text(encoding="utf-8"))))


def main(argv: list[str]) -> int:
    text = generate()
    if "--check" in argv:
        current = JSON_PATH.read_text(encoding="utf-8") if JSON_PATH.exists() else None
        if current != text:
            print(f"{JSON_PATH.relative_to(ROOT)} is stale: run python tools/make_three_cherries.py", file=sys.stderr)
            return 1
        return 0
    JSON_PATH.write_text(text, encoding="utf-8")
    print(f"wrote {JSON_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
