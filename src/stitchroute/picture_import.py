"""A chart drawn one pixel a cross, as a project (SPEC amendment 23).

Each pixel is a cell: a pixel of the background stays empty, any other is a full cross in its colour. A pixel
whose alpha is below :data:`OPAQUE_FROM` is transparent, and always background. Besides those, the background is:

- ``auto`` (the default): nothing more if the picture has transparent pixels, else its lightest colour (by CIE
  lightness: the paper a chart is drawn on);
- a colour, ``#rrggbb`` (or any form :func:`stitchroute.colour_match.parse_colour` reads), which the picture
  must have;
- ``none``: nothing more, so every opaque pixel is a cross.

Each other colour becomes a palette colour made from the DMC thread nearest to it by CIEDE2000, as the colour
dialog makes one from a picked thread: the thread's name (and an id made from it), colour and number, the Anchor
equivalent nearest in colour, and the next free chart symbol. DMC 310 becomes the black a new project starts with
(:data:`~stitchroute.core.model.FIRST_COLOUR`). Colours are taken most crosses first (equal counts by RGB), and two
colours of the picture never share a thread: a later one takes the nearest thread still free. A palette holds at
most one colour a chart symbol, so a picture with more colours than that (a photograph, or a chart scaled with
smoothing) is refused rather than guessed at.

With ``crop``, the grid is cut down to the crosses; without, the picture's margins stay as empty cells.
"""

from __future__ import annotations

import os
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from stitchroute.colour_match import parse_colour, rgb_to_lab
from stitchroute.core.errors import ModelError
from stitchroute.core.model import DEFAULT_FABRIC_COUNT, FIRST_COLOUR, SYMBOL_SHAPES, Colour, Project
from stitchroute.editing import colour_id_for
from stitchroute.flosses import Brand, catalogue, equivalents, nearest
from stitchroute.pictures import Picture, PictureError, load_picture

#: A pixel with at least this alpha (0-255) is opaque: a cross, unless it is the background colour.
OPAQUE_FROM = 128
BACKGROUND_AUTO = "auto"
BACKGROUND_NONE = "none"


@dataclass(frozen=True)
class ColourMatch:
    """A colour of the picture, the palette colour it became, its crosses, and how far the thread is from it."""

    picture_rgb: str
    colour: Colour
    crosses: int
    difference: float


@dataclass(frozen=True)
class PictureImport:
    """The project made from a picture, and how: the background colour (``None`` when only transparent pixels
    were background), each colour's thread, and the pixel that became cell ``(0, 0)``."""

    project: Project
    background: str | None
    matches: tuple[ColourMatch, ...]
    offset: tuple[int, int] = (0, 0)

    def summary(self) -> str:
        """One line about the import, for the command line and the status bar."""
        p = self.project
        crosses = sum(m.crosses for m in self.matches)
        colours = "; ".join(
            f"{m.colour.name} (DMC {m.colour.dmc_code}) for {m.picture_rgb}, {m.crosses},"
            f" difference {m.difference:.1f}"
            for m in self.matches
        )
        background = f"background {self.background}" if self.background else "background: transparent pixels"
        plural = "" if len(self.matches) == 1 else "s"
        counted = f"{crosses} crosses in {len(self.matches)} colour{plural}"
        return f"{p.width} x {p.height} cells, {counted}: {colours}; {background}"


def _background(text: str, counts: Counter[str], transparent: int) -> str | None:
    """The background colour the option ``text`` names in a picture with these opaque colour counts."""
    if text == BACKGROUND_NONE:
        return None
    if text == BACKGROUND_AUTO:
        if transparent or not counts:
            return None
        return max(counts, key=lambda rgb: (rgb_to_lab(rgb)[0], rgb))
    rgb = parse_colour(text)
    if rgb is None:
        raise ModelError(f"background {text!r} is not a colour; give #rrggbb, {BACKGROUND_AUTO} or {BACKGROUND_NONE}")
    if rgb not in counts:
        found = ", ".join(sorted(counts, key=lambda c: (-counts[c], c))[:8])
        raise ModelError(f"the picture has no pixel of the background colour {rgb}; its colours are {found}")
    return rgb


def _palette(colours: list[tuple[str, int]]) -> list[ColourMatch]:
    """Each picture colour (with its crosses, most first) as a palette colour of the nearest DMC thread still free."""
    flosses = catalogue(Brand.DMC)
    taken: set[str] = set()
    ids: list[str] = []
    matches = []
    for index, (rgb, crosses) in enumerate(colours):
        floss, difference = next(
            (f, d) for f, d in nearest(flosses, rgb, count=len(flosses)) if f.number not in taken
        )
        taken.add(floss.number)
        if floss.number == FIRST_COLOUR.dmc_code:
            name, thread_rgb, anchor = FIRST_COLOUR.name, FIRST_COLOUR.rgb, FIRST_COLOUR.anchor_code
        else:
            found = equivalents(floss)
            name, thread_rgb, anchor = floss.name, floss.rgb, (found[0].number if found else None)
        colour_id = colour_id_for(name, ids)
        ids.append(colour_id)
        colour = Colour(colour_id, name, thread_rgb, SYMBOL_SHAPES[index], floss.number, anchor)
        matches.append(ColourMatch(rgb, colour, crosses, difference))
    return matches


def import_picture(
    picture: Picture,
    name: str,
    *,
    background: str = BACKGROUND_AUTO,
    fabric_count: int = DEFAULT_FABRIC_COUNT,
    crop: bool = False,
) -> PictureImport:
    """The project of ``picture``, one pixel a cross (see the module notes); raises :class:`ModelError` if the
    picture cannot be one: an unknown background, nothing but background, or too many colours."""
    rgba = picture.rgba
    width = picture.width
    pixels: list[str | None] = []
    for i in range(0, len(rgba), 4):
        pixels.append("#" + rgba[i : i + 3].hex() if rgba[i + 3] >= OPAQUE_FROM else None)
    counts = Counter(p for p in pixels if p is not None)
    transparent = len(pixels) - sum(counts.values())
    back = _background(background, counts, transparent)
    counts.pop(back, None)
    if not counts:
        what = f"its background colour {back}" if back else "transparent pixels"
        raise ModelError(f"the picture has nothing but {what}: no crosses to make")
    if len(counts) > len(SYMBOL_SHAPES):
        raise ModelError(
            f"the picture has {len(counts)} colours besides the background, more than the {len(SYMBOL_SHAPES)} a"
            " project can hold: is it drawn one pixel a cross, without shading or smoothing?"
        )
    matches = _palette(sorted(counts.items(), key=lambda item: (-item[1], item[0])))
    colour_of = {m.picture_rgb: m.colour.id for m in matches}
    crosses = [(i % width, i // width, colour_of[p]) for i, p in enumerate(pixels) if p is not None and p != back]
    x0 = y0 = 0
    w, h = picture.width, picture.height
    if crop:
        xs = [x for x, _, _ in crosses]
        ys = [y for _, y, _ in crosses]
        x0, y0 = min(xs), min(ys)
        w, h = max(xs) - x0 + 1, max(ys) - y0 + 1
    project = Project(w, h, name=name, fabric_count=fabric_count, colours=[m.colour for m in matches])
    for x, y, colour_id in crosses:
        project.set_cell(x - x0, y - y0, colour_id)
    return PictureImport(project, back, tuple(matches), (x0, y0))


def import_picture_file(
    path: str | os.PathLike[str],
    *,
    name: str | None = None,
    background: str = BACKGROUND_AUTO,
    fabric_count: int = DEFAULT_FABRIC_COUNT,
    crop: bool = False,
) -> PictureImport:
    """:func:`import_picture` of the picture file at ``path``, named after the file unless ``name`` is given.

    Raises :class:`OSError` if the file cannot be read, :class:`~stitchroute.pictures.PictureError` if it is not a
    picture this can read, and :class:`ModelError` as :func:`import_picture` does."""
    picture = load_picture(path)
    return import_picture(
        picture,
        Path(path).stem if name is None else name,
        background=background,
        fabric_count=fabric_count,
        crop=crop,
    )


__all__ = [
    "BACKGROUND_AUTO",
    "BACKGROUND_NONE",
    "OPAQUE_FROM",
    "ColourMatch",
    "PictureError",
    "PictureImport",
    "import_picture",
    "import_picture_file",
]
