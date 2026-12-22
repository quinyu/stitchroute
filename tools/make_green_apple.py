"""Generate ``tests/fixtures/green_apple.json`` from ``green_apple.txt``.

The text grid is the source of truth: 27 rows of exactly 23 characters, ``.``
for plain fabric, ``G`` for a green full cross (the apple), ``D`` for dark
green (the leaf) and ``B`` for brown (the stem). It was read cell by cell from
a scanned chart; the colours are the chart's measured cell colours. The motif
has no exact symmetry: the stem and the leaf sit to one side, and the dip
beside the stem is not mirrored. The JSON is written by the repository's
serializer, never by hand.

Run from the repository root::

    python tools/make_green_apple.py          # write the JSON
    python tools/make_green_apple.py --check  # exit 1 if the JSON is stale
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from text_fixtures import Colour, TextFixture  # noqa: E402

FIXTURE = TextFixture(
    name="green_apple",
    rows=27,
    columns=23,
    # Palette order: the apple, then the leaf, then the stem.
    palette=(
        Colour("green", "Green", "#469408", "circle"),
        Colour("dark_green", "Dark green", "#1b430a", "diamond"),
        Colour("brown", "Brown", "#6e2f0c", "square"),
    ),
    colour_of={"G": "green", "D": "dark_green", "B": "brown"},
)

parse_grid = FIXTURE.parse
build_project = FIXTURE.build
grid_of = FIXTURE.grid_of
generate = FIXTURE.generate

if __name__ == "__main__":
    sys.exit(FIXTURE.main(sys.argv[1:]))
