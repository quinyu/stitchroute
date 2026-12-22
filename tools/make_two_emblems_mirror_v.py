"""Generate ``tests/fixtures/two_emblems_mirror_v.txt`` and ``.json`` from the slavic_emblem grid.

Two emblems side by side with a gap of two fabric columns; the second is the
mirror image of the first (each row reversed). The slavic_emblem knot is its
own mirror image, so the two copies are identical. The text grid is composed
mechanically from ``slavic_emblem.txt`` and committed; the JSON is generated
from it by the repository's serializer, never by hand.

Run from the repository root::

    python tools/make_two_emblems_mirror_v.py          # write the text grid and the JSON
    python tools/make_two_emblems_mirror_v.py --check  # exit 1 if either is stale
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from make_slavic_emblem import FIXTURE as EMBLEM  # noqa: E402
from text_fixtures import FABRIC, ROOT, TextFixture  # noqa: E402

#: Fabric columns between the two emblems.
GAP = 2

FIXTURE = TextFixture(
    name="two_emblems_mirror_v",
    rows=EMBLEM.rows,
    columns=2 * EMBLEM.columns + GAP,
    palette=EMBLEM.palette,
    colour_of=EMBLEM.colour_of,
)


def compose() -> str:
    """The text grid: each emblem row, the gap, then the row reversed."""
    rows = EMBLEM.parse(EMBLEM.text_path.read_text(encoding="utf-8"))
    return "".join(row + FABRIC * GAP + row[::-1] + "\n" for row in rows)


parse_grid = FIXTURE.parse
grid_of = FIXTURE.grid_of
generate = FIXTURE.generate


def main(argv: list[str]) -> int:
    text = compose()
    if "--check" in argv:
        current = FIXTURE.text_path.read_text(encoding="utf-8") if FIXTURE.text_path.exists() else None
        if current != text:
            print(f"{FIXTURE.text_path.relative_to(ROOT)} is stale: run python {Path(__file__).name}", file=sys.stderr)
            return 1
    else:
        FIXTURE.text_path.write_text(text, encoding="utf-8")
        print(f"wrote {FIXTURE.text_path.relative_to(ROOT)}")
    return FIXTURE.main(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
