"""Generate ``tests/fixtures/red_currant.json`` from ``red_currant.txt``.

The text grid is the source of truth: 38 rows of exactly 23 characters, ``.``
for plain fabric, ``R`` for bright red (the berries), ``L`` for light moss
green (the stems and the leaf veins), ``D`` for dark dull green (the leaves)
and ``B`` for dark peat brown (one spot on each berry). Every coloured cell is
a full cross, the veins included. It was read cell by cell from a scanned
chart titled "Smorodina" (currant); the colours are the chart's measured cell
colours, and each name carries the chart's thread number, which looks like an
Anchor number rather than a DMC one, so ``dmc_code`` stays empty. The sprig
has no symmetry. The JSON is written by the repository's serializer, never by
hand.

Run from the repository root::

    python tools/make_red_currant.py          # write the JSON
    python tools/make_red_currant.py --check  # exit 1 if the JSON is stale
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from text_fixtures import Colour, TextFixture  # noqa: E402

FIXTURE = TextFixture(
    name="red_currant",
    rows=38,
    columns=23,
    # Palette order: the chart's legend order.
    palette=(
        Colour("red", "Bright red (46)", "#d2221f", "circle"),
        Colour("light_green", "Light moss green (266)", "#758248", "triangle_up"),
        Colour("dark_green", "Dark dull green (878)", "#486b5d", "diamond"),
        Colour("brown", "Dark peat brown (381)", "#510c0b", "square"),
    ),
    colour_of={"R": "red", "L": "light_green", "D": "dark_green", "B": "brown"},
)

parse_grid = FIXTURE.parse
build_project = FIXTURE.build
grid_of = FIXTURE.grid_of
generate = FIXTURE.generate

if __name__ == "__main__":
    sys.exit(FIXTURE.main(sys.argv[1:]))
