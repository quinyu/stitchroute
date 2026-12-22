"""Generate ``tests/fixtures/three_bands.json`` from ``three_bands.txt``.

The text grid is the source of truth: 76 rows of exactly 131 characters, ``.``
for plain fabric and ``R`` for a red full cross. It was read from a rendered
picture of the stitches (no chart grid): the stitch pitch and phase were
measured from the picture, and each cell was read at its stitch's centre; the
colour is the one measured there. Three vertical bands, cut off at the top and
bottom of the picture: a border of hearts with scrolls down each side, and a
wide middle band of scrolled rosettes between columns of crosses. The two
borders mirror each other; the outermost columns of the picture are empty.
The JSON is written by the repository's serializer, never by hand.

Run from the repository root::

    python tools/make_three_bands.py          # write the JSON
    python tools/make_three_bands.py --check  # exit 1 if the JSON is stale
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from text_fixtures import Colour, TextFixture  # noqa: E402

FIXTURE = TextFixture(
    name="three_bands",
    rows=76,
    columns=131,
    palette=(Colour("red", "Red", "#de1b1b", "circle"),),
    colour_of={"R": "red"},
)

parse_grid = FIXTURE.parse
build_project = FIXTURE.build
grid_of = FIXTURE.grid_of
generate = FIXTURE.generate

if __name__ == "__main__":
    sys.exit(FIXTURE.main(sys.argv[1:]))
