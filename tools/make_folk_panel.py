"""Generate ``tests/fixtures/folk_panel.json`` from ``folk_panel.txt``.

The text grid is the source of truth: 75 rows of exactly 135 characters, ``.``
for plain fabric, ``R`` for a red full cross and ``K`` for a black one. It was
read from a rendered picture of the stitches (no chart grid): the stitch pitch
and phase were measured from the picture, and each cell was read at its
stitch's centre; the colours are those measured there. A band of three lobes
outlined in black, with red motifs inside, sits between four eight-pointed
corner stars. The whole pattern has a half turn about its centre; the two
outer lobes and the stars also have mirrors, but the chiral motif of the
middle lobe has only the half turn, so no mirror holds for the whole pattern.
The JSON is written by the repository's serializer, never by hand.

Run from the repository root::

    python tools/make_folk_panel.py          # write the JSON
    python tools/make_folk_panel.py --check  # exit 1 if the JSON is stale
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from text_fixtures import Colour, TextFixture  # noqa: E402

FIXTURE = TextFixture(
    name="folk_panel",
    rows=75,
    columns=135,
    # Palette order: the red motifs, then the black outlines.
    palette=(
        Colour("red", "Red", "#d1454c", "circle"),
        Colour("black", "Black", "#353434", "square"),
    ),
    colour_of={"R": "red", "K": "black"},
)

parse_grid = FIXTURE.parse
build_project = FIXTURE.build
grid_of = FIXTURE.grid_of
generate = FIXTURE.generate

if __name__ == "__main__":
    sys.exit(FIXTURE.main(sys.argv[1:]))
