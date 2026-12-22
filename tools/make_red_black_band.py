"""Generate ``tests/fixtures/red_black_band.json`` from ``red_black_band.txt``.

The text grid is the source of truth: 7 rows of exactly 17 characters, ``.``
for plain fabric, ``R`` for a red full cross, ``K`` for a black one. It is a
band the user drew, mirrored left to right about the middle of every eighth
column: columns 6 and 14 (counted from 1), then 22, 30 and so on. The grid holds
one period of 16 columns and the first column again, and the project keeps a
flipped open repeat from the middle of column 6 to the middle of column 14,
appearing 3 times (amendment 17): stretched out, that is the 48 columns of the
user's picture and the first column once more. The JSON is written by the
repository's serializer, never by hand.

Run from the repository root::

    python tools/make_red_black_band.py          # write the JSON
    python tools/make_red_black_band.py --check  # exit 1 if the JSON is stale
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from text_fixtures import Colour, RepeatAxis, RepeatKind, Stretch, TextFixture  # noqa: E402

FIXTURE = TextFixture(
    name="red_black_band",
    rows=7,
    columns=17,
    # Palette order: red first, then black.
    palette=(
        Colour("red", "Red", "#c8102e", "diamond"),
        Colour("black", "Black", "#1a1a1a", "square"),
    ),
    colour_of={"R": "red", "K": "black"},
    stretches=(Stretch(RepeatAxis.ACROSS, RepeatKind.FLIPPED, 11, 27, 3),),
)

parse_grid = FIXTURE.parse
build_project = FIXTURE.build
grid_of = FIXTURE.grid_of
generate = FIXTURE.generate

if __name__ == "__main__":
    sys.exit(FIXTURE.main(sys.argv[1:]))
