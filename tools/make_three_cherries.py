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

sys.path.insert(0, str(Path(__file__).resolve().parent))

from text_fixtures import Colour, TextFixture  # noqa: E402

FIXTURE = TextFixture(
    name="three_cherries",
    rows=23,
    columns=22,
    # Palette order: red first, then black.
    palette=(
        Colour("red", "Red", "#d01828", "diamond"),
        Colour("black", "Black", "#202020", "square"),
    ),
    colour_of={"R": "red", "B": "black"},
)

parse_grid = FIXTURE.parse
build_project = FIXTURE.build
grid_of = FIXTURE.grid_of
generate = FIXTURE.generate

if __name__ == "__main__":
    sys.exit(FIXTURE.main(sys.argv[1:]))
