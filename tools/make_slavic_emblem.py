"""Generate ``tests/fixtures/slavic_emblem.json`` from ``slavic_emblem.txt``.

The text grid is the source of truth: 55 rows of exactly 41 characters, ``.``
for plain fabric, ``B`` for a black full cross. The motif is a single-colour
interlaced knot with a loop at the top, the bottom and the four diagonals.
It was read cell by cell from a scanned chart. The chart's small white circle
in the centre (column 20, row 27) only marks the centre of symmetry: that
cell is stitched in black like the rest, so the grid has ``B`` there. The
JSON is written by the repository's serializer, never by hand.

Run from the repository root::

    python tools/make_slavic_emblem.py          # write the JSON
    python tools/make_slavic_emblem.py --check  # exit 1 if the JSON is stale
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from text_fixtures import Colour, TextFixture  # noqa: E402

FIXTURE = TextFixture(
    name="slavic_emblem",
    rows=55,
    columns=41,
    palette=(Colour("black", "Black", "#202020", "square"),),
    colour_of={"B": "black"},
)
#: The cell the chart marks as the centre of symmetry (stitched in black).
CENTRE = (20, 27)

parse_grid = FIXTURE.parse
build_project = FIXTURE.build
grid_of = FIXTURE.grid_of
generate = FIXTURE.generate

if __name__ == "__main__":
    sys.exit(FIXTURE.main(sys.argv[1:]))
