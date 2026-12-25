"""Pattern editing without a GUI: undoable changes, fill shapes and the symmetry brush (SPEC 7, amendment 10).

An :class:`EditSession` owns a :class:`~stitchroute.core.model.Project` and makes every change to it. Changes are
grouped into steps (one press-drag-release of a tool, one palette edit, one settings change) that undo and redo as
a whole. A step records, for each cell, edge or diagonal it touched, what was there before and after, and the
palette and settings before and after, so undoing a large pattern costs only what the step changed.

Placing a stitch replaces what is in its way: a full cross replaces the diagonal ornaments in its cell, a diagonal
ornament replaces the cell's full cross and the other diagonal's ornament, and a stitch in another colour
recolours the one in place, keeping an ornament's id. New ornaments get the smallest free id ``o1``, ``o2``, ....
"""

from __future__ import annotations

import dataclasses
import re
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from enum import Enum

from stitchroute.core.errors import ModelError
from stitchroute.core.geometry import Hole, HolePair, StepKind
from stitchroute.core.model import (
    MAX_GRID_SIZE,
    Cell,
    Colour,
    Ornament,
    OrnamentKind,
    Project,
    Region,
    Repeat,
    RepeatAxis,
    RepeatKind,
    RouteSettings,
    Stretch,
)
from stitchroute.stretch import Stretched, stretched, unstretched

CellKey = tuple[int, int]

# -- shapes -------------------------------------------------------------------------


def rectangle_cells(a: CellKey, b: CellKey) -> list[CellKey]:
    """Every cell of the rectangle with corners ``a`` and ``b``, row by row."""
    (x0, x1), (y0, y1) = sorted((a[0], b[0])), sorted((a[1], b[1]))
    return [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)]


def line_cells(a: CellKey, b: CellKey) -> list[CellKey]:
    """The cells of the straight line from ``a`` to ``b``, both included, in order (Bresenham, integers only).

    A row, a column or a 45-degree line is exact; any other slope steps one cell at a time along its longer axis.
    The line is drawn from the end that comes first in reading order (row, then column), so both directions of a
    drag give the same cells.
    """
    if (b[1], b[0]) < (a[1], a[0]):
        return line_cells(b, a)[::-1]
    (x, y), (x1, y1) = a, b
    dx, dy = abs(x1 - x), -abs(y1 - y)
    sx, sy = (1 if x1 > x else -1), (1 if y1 > y else -1)
    error = dx + dy
    cells = [(x, y)]
    while (x, y) != (x1, y1):
        twice = 2 * error
        if twice >= dy:
            error += dy
            x += sx
        if twice <= dx:
            error += dx
            y += sy
        cells.append((x, y))
    return cells


def _content(project: Project, x: int, y: int) -> str | None:
    """A cell's full-cross colour, ``""`` for a cell with a diagonal ornament, ``None`` for an empty cell."""
    cell = project.cell_at(x, y)
    if cell is not None:
        return cell.colour_id
    return "" if project.diagonal_ornaments_in_cell(x, y) else None


def flood_cells(project: Project, start: CellKey) -> list[CellKey]:
    """The 4-connected cells around ``start`` with the same full-cross colour, or empty like it, row by row.

    Cells holding a diagonal ornament bound the region; starting on one gives no cells.
    """
    if not project.contains_cell(*start):
        return []
    target = _content(project, *start)
    if target == "":
        return []
    seen = {start}
    todo = [start]
    while todo:
        x, y = todo.pop()
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if n not in seen and project.contains_cell(*n) and _content(project, *n) == target:
                seen.add(n)
                todo.append(n)
    return sorted(seen, key=lambda c: (c[1], c[0]))


# -- cropping -----------------------------------------------------------------------


def pattern_extent(project: Project) -> tuple[int, int, int, int] | None:
    """The smallest box of cells holding every stitch, as holes ``(x0, y0, x1, y1)``: cells ``x0`` to ``x1 - 1``.

    Full crosses and ornaments count by the holes they use, so a backstitch on a box's outer edge stays inside it.
    Backstitches all on one grid line give a box one cell wide across that line: the cell after it, or before it on
    the grid's last line. ``None`` for a pattern with no stitches.
    """
    xs: list[int] = []
    ys: list[int] = []
    for cell in project.cells:
        xs += (cell.x, cell.x + 1)
        ys += (cell.y, cell.y + 1)
    for ornament in project.ornaments:
        xs += (ornament.p1.x, ornament.p2.x)
        ys += (ornament.p1.y, ornament.p2.y)
    if not xs:
        return None
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    if x0 == x1:
        x0, x1 = (x0, x1 + 1) if x1 < project.width else (x0 - 1, x1)
    if y0 == y1:
        y0, y1 = (y0, y1 + 1) if y1 < project.height else (y0 - 1, y1)
    return (x0, y0, x1, y1)


def crop_box(project: Project, top: int, bottom: int, left: int, right: int) -> tuple[int, int, int, int]:
    """The grid after cropping to the pattern with this padding (in cells): ``(x0, y0, width, height)``.

    ``(x0, y0)`` is the old cell that becomes ``(0, 0)``. Padding wider than the empty margin there grows the grid on
    that side (``x0`` or ``y0`` below 0). An open repeat's part, and the room its copies fill, is kept whole, blank
    cells in it included.
    """
    extent = pattern_extent(project)
    if extent is None:
        raise ModelError("the pattern has no stitches to crop to")
    for name, value in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise ModelError(f"{name} padding must be a whole number of cells, 0 or more, not {value!r}")
    x0, y0, x1, y1 = extent
    for stretch in project.stretches:
        low, high = stretch.room
        first, stop = low // 2, (high + 1) // 2
        if stretch.axis is RepeatAxis.ACROSS:
            x0, x1 = min(x0, first), max(x1, stop)
        else:
            y0, y1 = min(y0, first), max(y1, stop)
    width, height = x1 - x0 + left + right, y1 - y0 + top + bottom
    if width > MAX_GRID_SIZE or height > MAX_GRID_SIZE:
        raise ModelError(f"the cropped grid would be {width}x{height}; the limit is {MAX_GRID_SIZE} cells a side")
    for stretch in project.stretches:  # the rule Project.stretches keeps, checked before anything changes
        size = stretch.canvas_length(width, height) + stretch.inserted(stretch.canvas_length(project.width,
                                                                                            project.height))
        if size > MAX_GRID_SIZE:
            raise ModelError(
                f"the cropped grid with its open repeat's copies would be {size} cells long; at most {MAX_GRID_SIZE}"
            )
    return (x0 - left, y0 - top, width, height)


def cropped(project: Project, x0: int, y0: int, width: int, height: int) -> Project:
    """A copy of ``project`` on a ``width`` x ``height`` grid whose cell ``(0, 0)`` was ``(x0, y0)``.

    Every stitch must fit: cropping only ever drops empty cells. Name, fabric count, palette, settings and
    ornament ids stay as they are; kept repeats, open repeats and regions move with the stitches (see
    :func:`moved_repeat`, :func:`moved_stretch` and :func:`moved_regions`). Kept repeats that differ only outside the
    new grid become one.
    """
    new = Project(width, height, name=project.name, fabric_count=project.fabric_count, colours=project.colours,
                  route_settings=project.route_settings)
    moved = (moved_repeat(r, x0, y0, width, height) for r in project.repeats)
    new.repeats = list(dict.fromkeys(r for r in moved if r is not None))  # in order, each once
    moved = (moved_stretch(s, x0, y0, width, height, project.width, project.height) for s in project.stretches)
    new.stretches = [s for s in moved if s is not None]
    new.regions = moved_regions(project.regions, x0, y0, width, height)
    for cell in project.cells:
        new.set_cell(cell.x - x0, cell.y - y0, cell.colour_id)
    for o in project.ornaments:
        new.add_ornament(
            Ornament(o.id, o.kind, o.colour_id, Hole(o.p1.x - x0, o.p1.y - y0), Hole(o.p2.x - x0, o.p2.y - y0))
        )
    return new


def moved_repeat(repeat: Repeat, x0: int, y0: int, width: int, height: int) -> Repeat | None:
    """A kept repeat on a grid cropped so that old cell ``(x0, y0)`` is ``(0, 0)``; ``None`` if it no longer fits.

    Its extent and band are cut to the new grid; it is dropped if the part repeated or its band leaves the grid.
    """
    across = repeat.axis is RepeatAxis.ACROSS
    shift, cross = (x0, y0) if across else (y0, x0)
    length, other = (width, height) if across else (height, width)
    start, end = repeat.start - 2 * shift, repeat.end - 2 * shift
    first, last = max(repeat.band[0] - cross, 0), min(repeat.band[1] - cross, other - 1)
    if start < 0 or end > 2 * length or first > last:
        return None
    low, high = max(repeat.extent[0] - 2 * shift, 0), min(repeat.extent[1] - 2 * shift, 2 * length)
    return Repeat(repeat.axis, repeat.kind, start, end, (first, last), (low, high))


def moved_regions(regions: Iterable[Region], x0: int, y0: int, width: int, height: int) -> tuple[Region, ...]:
    """Regions on a grid cropped so that old cell ``(x0, y0)`` is ``(0, 0)``: their cells off the new grid are
    dropped, and a region left with none goes."""
    kept = []
    for region in regions:
        cells = frozenset((x - x0, y - y0) for x, y in region.cells if 0 <= x - x0 < width and 0 <= y - y0 < height)
        if cells:
            kept.append(Region(region.name, cells))
    return tuple(kept)


def moved_stretch(
    stretch: Stretch, x0: int, y0: int, width: int, height: int, old_width: int | None = None,
    old_height: int | None = None,
) -> Stretch | None:
    """An open repeat on a grid cropped so that old cell ``(x0, y0)`` is ``(0, 0)``; ``None`` if its part, the room
    its copies fill or its band no longer fits.

    Its band is cut to the new grid. A stitched length (amendment 26) changes with the grid, so that the copies
    add as many cells as before (``old_width`` and ``old_height`` are the grid's size before, needed for one)."""
    across = stretch.axis is RepeatAxis.ACROSS
    shift, cross, length, other = (x0, y0, width, height) if across else (y0, x0, height, width)
    start, end = stretch.start - 2 * shift, stretch.end - 2 * shift
    low, high = (v - 2 * shift for v in stretch.room)
    if low < 0 or high > 2 * length:
        return None
    band = None
    if stretch.band is not None:
        band = (max(stretch.band[0] - cross, 0), min(stretch.band[1] - cross, other - 1))
        if band[0] > band[1]:
            return None
    extent = None if stretch.extent is None else (low, high)
    size = None
    if stretch.length is not None:
        assert old_width is not None and old_height is not None, "a stitched length needs the grid's size before"
        size = length + stretch.inserted(stretch.canvas_length(old_width, old_height))
    return dataclasses.replace(stretch, start=start, end=end, band=band, extent=extent, length=size)


# -- repeats ------------------------------------------------------------------------


class RepeatSides(Enum):
    """Where copies go: on both sides of the part repeated, only before it (left, above) or only after it."""

    BOTH = "both"
    BEFORE = "before"
    AFTER = "after"


@dataclass(frozen=True)
class RepeatSpec:
    """Repeat the part of the pattern between two positions along an axis (SPEC amendment 12).

    ``start`` and ``end`` count half cells from the left (``ACROSS``) or top (``DOWN``) edge of the grid: an even
    number is a grid line, an odd one the middle of a cell (2 is the line after the first column, 5 the middle of
    the third). Only a flipped repeat can turn in the middle of a cell; that cell's column (row) is mirrored onto
    itself and belongs to the part repeated. ``band`` is the first and last row (``ACROSS``) or column (``DOWN``)
    the repeat covers, counted from 0, or ``None`` for all of them.
    """

    axis: RepeatAxis
    kind: RepeatKind
    start: int
    end: int
    band: tuple[int, int] | None = None
    sides: RepeatSides = RepeatSides.BOTH
    whole_copies: bool = False


@dataclass(frozen=True)
class RepeatPlan:
    """Where a repeat puts its copies. Positions count half cells along the axis, as in :class:`RepeatSpec`.

    The part repeated runs from ``start`` to ``end`` (``start < end``) across the rows (columns) ``band``. Copy ``n``
    lies beside it, ``n`` copies on (negative: before it); positions it fills run from ``end + (n - 1) * span`` up to
    ``end + n * span`` after the part, and from ``start + n * span`` up to ``start + (n + 1) * span`` before it, each
    without the end nearer the part. ``before`` and ``after`` are the positions copies fill on each side, or
    ``None``: ``[before[0], start)`` and ``(end, after[1]]``.
    """

    axis: RepeatAxis
    kind: RepeatKind
    start: int
    end: int
    band: tuple[int, int]
    length: int  # the grid's cells along the axis
    before: tuple[int, int] | None
    after: tuple[int, int] | None
    copies_before: int
    partial_before: int
    copies_after: int
    partial_after: int
    notes: tuple[str, ...]

    @property
    def span(self) -> int:
        return self.end - self.start

    @property
    def has_copies(self) -> bool:
        return self.before is not None or self.after is not None

    def copy_at(self, t: int) -> int | None:
        """The copy that fills position ``t``, or ``None`` where no copy goes (``t`` in the part repeated too)."""
        if self.after is not None and self.end < t <= self.after[1]:
            return -((self.end - t) // self.span)
        if self.before is not None and self.before[0] <= t < self.start:
            return (t - self.start) // self.span
        return None

    def source(self, n: int, t: int) -> int:
        """Where position ``t`` of copy ``n`` comes from in the part repeated (or, the other way, where it goes)."""
        if self.kind is RepeatKind.CLEAN or n % 2 == 0:
            return t - n * self.span
        return 2 * self.end + (n - 1) * self.span - t

    def image(self, n: int, t: int) -> int:
        """Where position ``t`` of the part repeated lands in copy ``n``."""
        if self.kind is RepeatKind.CLEAN or n % 2 == 0:
            return t + n * self.span
        return 2 * self.end + (n - 1) * self.span - t

    def mirrored(self, n: int) -> bool:
        return self.kind is RepeatKind.FLIPPED and n % 2 == 1

    def target_cells(self) -> list[tuple[int, int]]:
        """The cells along the axis that copies fill, as ``[first, stop)`` ranges: the part's own cells excluded."""
        ranges = []
        if self.before is not None and self.before[0] // 2 < self.start // 2:
            ranges.append((self.before[0] // 2, self.start // 2))
        if self.after is not None and (self.end + 1) // 2 < (self.after[1] + 1) // 2:
            ranges.append(((self.end + 1) // 2, (self.after[1] + 1) // 2))
        return ranges

    def source_cells(self) -> tuple[int, int]:
        """The cells along the axis of the part repeated, ``[first, stop)``: a cell cut by a position is in it."""
        return (self.start // 2, (self.end + 1) // 2)

    def declaration(self) -> Repeat:
        """The repeat as kept with the project for routing: the part, its rows (columns), and where copies go."""
        low = self.before[0] if self.before is not None else self.start
        high = self.after[1] if self.after is not None else self.end
        return Repeat(self.axis, self.kind, self.start, self.end, self.band, (low, high))

    def in_band(self, cross: int) -> bool:
        """Whether a position across the axis (half cells: a cell's middle or an ornament's midpoint) is covered."""
        return 2 * self.band[0] <= cross <= 2 * self.band[1] + 2


def repeat_position_text(axis: RepeatAxis, t: int, length: int) -> str:
    """Position ``t`` (half cells) in words, numbering columns and rows from 1 as the chart does."""
    across = axis is RepeatAxis.ACROSS
    unit = "column" if across else "row"
    if t % 2:
        return f"the middle of {unit} {t // 2 + 1}"
    if t == 0:
        return "the left edge" if across else "the top edge"
    if t == 2 * length:
        return "the right edge" if across else "the bottom edge"
    return f"the line between {unit}s {t // 2} and {t // 2 + 1}"


def plan_repeat(project: Project, spec: RepeatSpec) -> RepeatPlan:
    """Check ``spec`` against ``project`` and work out where its copies go."""
    if not isinstance(spec.axis, RepeatAxis) or not isinstance(spec.kind, RepeatKind):
        raise ModelError("a repeat needs a RepeatAxis and a RepeatKind")
    if not isinstance(spec.sides, RepeatSides):
        raise ModelError(f"sides must be a RepeatSides, not {spec.sides!r}")
    across = spec.axis is RepeatAxis.ACROSS
    length, other = (project.width, project.height) if across else (project.height, project.width)
    for name, value in (("start", spec.start), ("end", spec.end)):
        if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 2 * length:
            raise ModelError(f"the repeat's {name} must be a position from 0 to {2 * length} half cells, not {value!r}")
    start, end = sorted((spec.start, spec.end))
    if start == end:
        raise ModelError("the repeat's start and end must differ")
    if spec.kind is RepeatKind.CLEAN and (start % 2 or end % 2):
        raise ModelError(
            "a clean repeat starts and ends on grid lines; only a flipped repeat can turn in the middle of a cell"
        )
    band = spec.band if spec.band is not None else (0, other - 1)
    cross = "rows" if across else "columns"
    if (
        not isinstance(band, tuple)
        or len(band) != 2
        or not all(isinstance(v, int) and not isinstance(v, bool) for v in band)
        or not 0 <= band[0] <= band[1] < other
    ):
        raise ModelError(f"the repeat's {cross} must run from a first to a last of the grid's {other}, not {band!r}")
    span, grid = end - start, 2 * length
    after = before = None
    if spec.sides is not RepeatSides.BEFORE:
        high = end + (grid - end) // span * span if spec.whole_copies else grid
        if high > end:
            after = (end, high)
    if spec.sides is not RepeatSides.AFTER:
        low = start - start // span * span if spec.whole_copies else 0
        if low < start:
            before = (low, start)
    plan = RepeatPlan(spec.axis, spec.kind, start, end, band, length, before, after, 0, 0, 0, 0, ())
    counts = {-1: set(), 1: set()}
    partial = {-1: set(), 1: set()}
    for first, stop in plan.target_cells():
        for i in range(first, stop):
            n = plan.copy_at(2 * i + 1)
            side = 1 if n > 0 else -1
            counts[side].add(n)
            if not (0 <= start + n * span and end + n * span <= grid):
                partial[side].add(n)
    notes = []
    if not plan.has_copies or not (counts[1] or counts[-1]):
        notes.append(
            "There is no room for whole copies beside it." if spec.whole_copies else "There is no room beside it for copies."
        )
    x0, x1 = plan.source_cells()
    b0, b1 = band
    if across:
        has = any(x0 <= c.x < x1 and b0 <= c.y <= b1 for c in project.cells)
    else:
        has = any(x0 <= c.y < x1 and b0 <= c.x <= b1 for c in project.cells)
    if not has:
        for o in project.ornaments:
            t, c = _ornament_mid(o, across)
            if start <= t <= end and plan.in_band(c):
                has = True
                break
    if not has:
        notes.append("There are no stitches in the part repeated: the copies would clear what is beside it.")
    for t in (start, end):
        if t % 2:
            i, unit = t // 2, ("column" if across else "row")
            cells_on = [(i, j) if across else (j, i) for j in range(b0, b1 + 1)]
            if any(project.diagonal_ornaments_in_cell(x, y) for x, y in cells_on):
                notes.append(
                    f"{unit.capitalize()} {i + 1} is on a turning line and holds half stitches, which are not their"
                    " own mirror image: the copies' cells on turning lines show them as drawn and mirrored in turn."
                )
    if spec.kind is RepeatKind.CLEAN and _line_twins(project, start, end, band, across):
        notes.append(
            "Backstitches along the start or the end of the part go on both, and on every line where copies"
            " meet: a clean repeat makes them one line of the pattern."
        )
    return RepeatPlan(
        spec.axis, spec.kind, start, end, band, length, before, after,
        len(counts[-1]), len(partial[-1]), len(counts[1]), len(partial[1]), tuple(notes),
    )


def _line_twins(
    project: Project, start: int, end: int, band: tuple[int, int], across: bool
) -> list[tuple[OrnamentKind, str, Hole, Hole]]:
    """For a clean repeat: each backstitch along the part's start (end) line, moved onto its end (start) line, where
    that line has nothing in its place. Every line where copies meet is the image of both lines."""
    span = end - start
    taken = {o.holes for o in project.ornaments}
    twins = []
    for o in project.ornaments:
        t, c = _ornament_mid(o, across)
        if t not in (start, end) or not 2 * band[0] <= c <= 2 * band[1] + 2:
            continue
        shift = (span if t == start else -span) // 2
        if across:
            p1, p2 = Hole(o.p1.x + shift, o.p1.y), Hole(o.p2.x + shift, o.p2.y)
        else:
            p1, p2 = Hole(o.p1.x, o.p1.y + shift), Hole(o.p2.x, o.p2.y + shift)
        if HolePair(p1, p2) not in taken:
            taken.add(HolePair(p1, p2))
            twins.append((o.kind, o.colour_id, p1, p2))
    return twins


def _ornament_mid(ornament: Ornament, across: bool) -> tuple[int, int]:
    """An ornament's midpoint in half cells: along the axis, then across it."""
    a, b = ornament.p1, ornament.p2
    return (a.x + b.x, a.y + b.y) if across else (a.y + b.y, a.x + b.x)


@dataclass
class RepeatChanges:
    """What a repeat does: the new content of each cell it fills (a colour id or ``None``), the ornaments it removes
    and the ones it adds (kind, colour id and holes; ids are given when they are placed)."""

    cells: dict[CellKey, str | None]
    removed: list[Ornament]
    added: list[tuple[OrnamentKind, str, Hole, Hole]]


def repeat_changes(project: Project, plan: RepeatPlan) -> RepeatChanges:
    across = plan.axis is RepeatAxis.ACROSS
    b0, b1 = plan.band
    cells: dict[CellKey, str | None] = {}
    for first, stop in plan.target_cells():
        for i in range(first, stop):
            t = 2 * i + 1
            src = plan.source(plan.copy_at(t), t) // 2
            for j in range(b0, b1 + 1):
                found = project.cell_at(src, j) if across else project.cell_at(j, src)
                cells[(i, j) if across else (j, i)] = None if found is None else found.colour_id
    removed, sources = [], []
    for o in project.ornaments:
        t, c = _ornament_mid(o, across)
        if not plan.in_band(c):
            continue
        if plan.start <= t <= plan.end:
            sources.append((o.kind, o.colour_id, o.p1, o.p2))
        elif plan.copy_at(t) is not None:
            removed.append(o)
    added = []
    if plan.kind is RepeatKind.CLEAN and plan.has_copies:
        twins = _line_twins(project, plan.start, plan.end, plan.band, across)
        sources += twins
        added += twins  # the part's other end line gets them too
    reach = 2 * plan.length // plan.span + 2
    for n in range(-reach, reach + 1):
        if n == 0:
            continue
        for kind, colour_id, a, b in sources:
            t = a.x + b.x if across else a.y + b.y
            if plan.copy_at(plan.image(n, t)) != n:
                continue
            if across:
                p1, p2 = (Hole(plan.image(n, 2 * h.x) // 2, h.y) for h in (a, b))
            else:
                p1, p2 = (Hole(h.x, plan.image(n, 2 * h.y) // 2) for h in (a, b))
            added.append((kind, colour_id, p1, p2))
    added.sort(key=lambda item: HolePair(item[2], item[3]))
    return RepeatChanges(cells, removed, added)


def _overlaps(old: Repeat, new: Repeat) -> bool:
    """Whether a new repeat's copies overwrote an older kept one: same axis, overlapping rows and extent."""
    return (
        old.axis is new.axis
        and old.band[0] <= new.band[1]
        and new.band[0] <= old.band[1]
        and old.extent[0] < new.extent[1]
        and new.extent[0] < old.extent[1]
    )


def _free_ids(project: Project) -> Iterator[str]:
    taken = {o.id for o in project.ornaments}
    number = 0
    while True:
        number += 1
        if f"o{number}" not in taken:
            yield f"o{number}"


def _apply_repeat(project: Project, changes: RepeatChanges) -> None:
    for o in changes.removed:
        project.remove_ornament(o.id)
    for (x, y), colour_id in changes.cells.items():
        if colour_id is None:
            project.clear_cell(x, y)
        elif project.cell_at(x, y) is None or project.cell_at(x, y).colour_id != colour_id:
            project.set_cell(x, y, colour_id)
    ids = _free_ids(project)
    for kind, colour_id, p1, p2 in changes.added:
        project.add_ornament(Ornament(next(ids), kind, colour_id, p1, p2))


def repeated(project: Project, plan: RepeatPlan) -> Project:
    """A copy of ``project`` with the repeat made: what the editor previews."""
    copy = cropped(project, 0, 0, project.width, project.height)
    _apply_repeat(copy, repeat_changes(copy, plan))
    return copy


# -- symmetry brush -----------------------------------------------------------------


class SymmetryBrush(Enum):
    """Where else a stroke lands: its images under mirrors or turns about the centre of the grid (amendments 10
    and 22). The floret lands it in all eight eighths: mirrored left to right, top to bottom and across both
    diagonals, which makes the turns too."""

    OFF = "off"
    MIRROR_LEFT_RIGHT = "mirror_left_right"
    MIRROR_TOP_BOTTOM = "mirror_top_bottom"
    BOTH_MIRRORS = "both_mirrors"
    BOTH_DIAGONALS = "both_diagonals"
    HALF_TURN = "half_turn"
    QUARTER_TURNS = "quarter_turns"
    FLORET = "floret"

    @property
    def label(self) -> str:
        return {
            "off": "Off",
            "mirror_left_right": "Mirror left-right",
            "mirror_top_bottom": "Mirror top-bottom",
            "both_mirrors": "Both mirrors",
            "both_diagonals": "Both diagonals",
            "half_turn": "Half turn",
            "quarter_turns": "Quarter turns",
            "floret": "Floret (all eight)",
        }[self.value]

    @property
    def needs_square(self) -> bool:
        """Quarter turns and the diagonal mirrors map the grid onto itself only when it is square."""
        return self in (SymmetryBrush.QUARTER_TURNS, SymmetryBrush.BOTH_DIAGONALS, SymmetryBrush.FLORET)

    def available(self, width: int, height: int) -> bool:
        return not self.needs_square or width == height

    def mirror_lines(self, width: int, height: int) -> list[tuple[tuple[float, float], tuple[float, float]]]:
        """The brush's mirror lines across the grid, each as its two ends in cells (a hole is at whole numbers): the
        middle column's and row's, and the diagonals corner to corner. Turns have none."""
        down = ((width / 2, 0.0), (width / 2, float(height)))
        across = ((0.0, height / 2), (float(width), height / 2))
        backslash = ((0.0, 0.0), (float(width), float(height)))
        slash = ((float(width), 0.0), (0.0, float(height)))
        return {
            SymmetryBrush.MIRROR_LEFT_RIGHT: [down],
            SymmetryBrush.MIRROR_TOP_BOTTOM: [across],
            SymmetryBrush.BOTH_MIRRORS: [down, across],
            SymmetryBrush.BOTH_DIAGONALS: [backslash, slash],
            SymmetryBrush.FLORET: [down, across, backslash, slash],
        }.get(self, [])

    def _maps(self, width: int, height: int) -> list[Callable[[int, int], tuple[int, int]]]:
        """The maps on doubled coordinates (a hole ``(x, y)`` is ``(2x, 2y)``, a cell's centre ``(2x+1, 2y+1)``)."""
        if not self.available(width, height):
            raise ModelError(f"the {self.label.lower()} brush needs a square grid, not {width}x{height}")
        w, h = 2 * width, 2 * height

        def identity(x: int, y: int) -> tuple[int, int]:
            return (x, y)

        def left_right(x: int, y: int) -> tuple[int, int]:
            return (w - x, y)

        def top_bottom(x: int, y: int) -> tuple[int, int]:
            return (x, h - y)

        def half(x: int, y: int) -> tuple[int, int]:
            return (w - x, h - y)

        def quarter(x: int, y: int) -> tuple[int, int]:  # clockwise on screen, y down
            return (h - y, x)

        def three_quarters(x: int, y: int) -> tuple[int, int]:
            return (y, w - x)

        def along_backslash(x: int, y: int) -> tuple[int, int]:  # the mirror corner to corner along "\"
            return (y, x)

        def along_slash(x: int, y: int) -> tuple[int, int]:  # the mirror corner to corner along "/"
            return (h - y, w - x)

        return {
            SymmetryBrush.OFF: [identity],
            SymmetryBrush.MIRROR_LEFT_RIGHT: [identity, left_right],
            SymmetryBrush.MIRROR_TOP_BOTTOM: [identity, top_bottom],
            SymmetryBrush.BOTH_MIRRORS: [identity, left_right, top_bottom, half],
            SymmetryBrush.BOTH_DIAGONALS: [identity, along_backslash, along_slash, half],
            SymmetryBrush.HALF_TURN: [identity, half],
            SymmetryBrush.QUARTER_TURNS: [identity, quarter, half, three_quarters],
            SymmetryBrush.FLORET: [
                identity, left_right, top_bottom, half, along_backslash, along_slash, quarter, three_quarters,
            ],
        }[self]

    def cells(self, cells: Iterable[CellKey], width: int, height: int) -> list[CellKey]:
        """``cells`` and their images, each once, in the order given (each cell followed by its images)."""
        maps = self._maps(width, height)
        out: dict[CellKey, None] = {}
        for x, y in cells:
            for m in maps:
                cx, cy = m(2 * x + 1, 2 * y + 1)
                out[((cx - 1) // 2, (cy - 1) // 2)] = None
        return list(out)

    def hole_pairs(self, pairs: Iterable[HolePair], width: int, height: int) -> list[HolePair]:
        """``pairs`` (one-step edges or diagonals) and their images, each once. A straight mirror or a quarter turn
        turns ``/`` into ``\\``; a diagonal mirror or the half turn keeps it."""
        maps = self._maps(width, height)
        out: dict[HolePair, None] = {}
        for pair in pairs:
            for m in maps:
                a, b = (m(2 * hole.x, 2 * hole.y) for hole in (pair.a, pair.b))
                out[HolePair(Hole(a[0] // 2, a[1] // 2), Hole(b[0] // 2, b[1] // 2))] = None
        return list(out)


# -- changes ------------------------------------------------------------------------


@dataclass
class Change:
    """One undo step: what each touched cell, ornament place, the palette and the settings held before and after."""

    label: str
    cells: dict[CellKey, list[Cell | None]] = field(default_factory=dict)
    ornaments: dict[HolePair, list[Ornament | None]] = field(default_factory=dict)
    palette: list[tuple[Colour, ...]] | None = None
    settings: list[RouteSettings] | None = None
    name: list[str] | None = None
    fabric_count: list[int] | None = None
    #: A step that swaps the whole project (cropping changes the grid's size): the project objects before and after.
    project: list[Project] | None = None
    repeats: list[tuple[Repeat, ...]] | None = None
    stretches: list[tuple[Stretch, ...]] | None = None
    regions: list[tuple[Region, ...]] | None = None
    number: int = 0

    def prune(self) -> bool:
        """Drop what ended as it began; true if anything is left."""
        self.cells = {k: v for k, v in self.cells.items() if v[0] != v[1]}
        self.ornaments = {k: v for k, v in self.ornaments.items() if v[0] != v[1]}
        for name in ("palette", "settings", "name", "fabric_count", "repeats", "stretches", "regions"):
            pair = getattr(self, name)
            if pair is not None and pair[0] == pair[1]:
                setattr(self, name, None)
        return bool(
            self.cells
            or self.ornaments
            or self.palette
            or self.settings
            or self.name
            or self.fabric_count
            or self.project
            or self.repeats
            or self.stretches
            or self.regions
        )

    def apply(self, project: Project, side: int) -> None:
        """Bring ``project`` to this change's state before (``side`` 0) or after (``side`` 1) it."""
        for (x, y), pair in self.cells.items():
            current = project.cell_at(x, y)
            if current is not None and current != pair[side]:
                project.clear_cell(x, y)
        for holes, pair in self.ornaments.items():
            current = project.ornament_at(holes)
            if current is not None and current != pair[side]:
                project.remove_ornament(current.id)
        if self.palette is not None:
            project.replace_palette(self.palette[side])
        for (x, y), pair in self.cells.items():
            target = pair[side]
            if target is not None and project.cell_at(x, y) != target:
                project.set_cell(x, y, target.colour_id)
        for holes, pair in self.ornaments.items():
            target = pair[side]
            if target is not None and project.ornament_at(holes) != target:
                project.add_ornament(target)
        if self.settings is not None:
            project.route_settings = self.settings[side]
        if self.name is not None:
            project.name = self.name[side]
        if self.fabric_count is not None:
            project.fabric_count = self.fabric_count[side]
        if self.repeats is not None:
            project.repeats = self.repeats[side]
        if self.regions is not None and not self.regions[side]:
            project.regions = ()  # before open repeats come back: a pattern has one or the other
        if self.stretches is not None:
            project.stretches = self.stretches[side]
        if self.regions is not None and self.regions[side]:
            project.regions = self.regions[side]


def colour_id_for(name: str, taken: Iterable[str]) -> str:
    """A colour id made from ``name`` (lower case, other characters as ``-``) that is not in ``taken``."""
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:28] or "colour"
    taken = set(taken)
    if base not in taken:
        return base
    number = 2
    while f"{base}-{number}" in taken:
        number += 1
    return f"{base}-{number}"


class EditSession:
    """Every change to one project, with undo and redo.

    Changes made between :meth:`begin` and :meth:`end` (or inside :meth:`step`) form one undo step; a change made
    outside them is a step of its own. ``state`` names the project's content: equal states mean equal content,
    so a route is current while the state it was computed at is the state now.
    """

    def __init__(self, project: Project) -> None:
        self.project = project
        self._undo: list[Change] = []
        self._redo: list[Change] = []
        self._open: Change | None = None
        self._count = 0
        self._saved_state = 0
        self._revision = 0
        self._stitched: tuple[Project, int, Stretched] | None = None
        self.listeners: list[Callable[[], None]] = []

    # -- steps ------------------------------------------------------------------

    def begin(self, label: str) -> None:
        if self._open is not None:
            raise ModelError(f"an edit step ({self._open.label}) is already open")
        self._open = Change(label)

    def end(self) -> Change | None:
        """Close the open step; it joins the undo history if it changed anything."""
        change, self._open = self._open, None
        if change is None or not change.prune():
            return None
        self._count += 1
        change.number = self._count
        self._undo.append(change)
        self._redo.clear()
        self._notify()
        return change

    @property
    def in_step(self) -> bool:
        return self._open is not None

    @contextmanager
    def step(self, label: str) -> Iterator[None]:
        """Make the changes inside one undo step; it is closed even if a change fails."""
        own = self._open is None
        if own:
            self.begin(label)
        try:
            yield
        finally:
            if own:
                self.end()

    def _change(self, label: str) -> Change:
        if self._open is None:
            raise ModelError("no edit step is open")
        return self._open

    def _notify(self) -> None:
        self._revision += 1
        for listener in list(self.listeners):
            listener()

    @property
    def revision(self) -> int:
        """Counts the changes listeners heard of: the project's content is unchanged while this is."""
        return self._revision

    def stitched(self) -> Stretched:
        """The pattern as it is stitched: its open repeats stretched out (amendment 17), or the project itself,
        mapped to itself, when it has none. Made again only after a change."""
        cached = self._stitched
        if cached is not None and cached[0] is self.project and cached[1] == self._revision:
            return cached[2]
        p = self.project
        view = stretched(p, bands=False) if p.stretches else unstretched(p)
        self._stitched = (p, self._revision, view)
        return view

    @property
    def state(self) -> int:
        """The undo step the project is at (0 before any); -1 while an open step has changed something."""
        if self._open is not None and any(
            getattr(self._open, name)
            for name in ("cells", "ornaments", "palette", "settings", "name", "fabric_count", "project", "repeats",
                         "stretches")
        ):
            return -1
        return self._undo[-1].number if self._undo else 0

    @property
    def dirty(self) -> bool:
        return self.state != self._saved_state

    def mark_saved(self) -> None:
        self._saved_state = self.state

    # -- undo and redo -----------------------------------------------------------

    @property
    def can_undo(self) -> bool:
        return bool(self._undo) and self._open is None

    @property
    def can_redo(self) -> bool:
        return bool(self._redo) and self._open is None

    @property
    def undo_label(self) -> str | None:
        return self._undo[-1].label if self._undo else None

    @property
    def redo_label(self) -> str | None:
        return self._redo[-1].label if self._redo else None

    def undo(self) -> bool:
        if not self.can_undo:
            return False
        change = self._undo.pop()
        if change.project is not None:
            self.project = change.project[0]
        else:
            change.apply(self.project, 0)
        self._redo.append(change)
        self._notify()
        return True

    def redo(self) -> bool:
        if not self.can_redo:
            return False
        change = self._redo.pop()
        if change.project is not None:
            self.project = change.project[1]
        else:
            change.apply(self.project, 1)
        self._undo.append(change)
        self._notify()
        return True

    # -- recording ---------------------------------------------------------------

    def _touch_cell(self, change: Change, key: CellKey) -> None:
        if key not in change.cells:
            before = self.project.cell_at(*key)
            change.cells[key] = [before, before]

    def _touch_ornament(self, change: Change, holes: HolePair) -> None:
        if holes not in change.ornaments:
            before = self.project.ornament_at(holes)
            change.ornaments[holes] = [before, before]

    def _record(self, change: Change, cells: Iterable[CellKey] = (), ornaments: Iterable[HolePair] = ()) -> None:
        for key in cells:
            change.cells[key][1] = self.project.cell_at(*key)
        for holes in ornaments:
            change.ornaments[holes][1] = self.project.ornament_at(holes)

    def _remove_diagonals(self, change: Change, x: int, y: int) -> list[HolePair]:
        removed = []
        for ornament in self.project.diagonal_ornaments_in_cell(x, y):
            holes = ornament.holes
            self._touch_ornament(change, holes)
            self.project.remove_ornament(ornament.id)
            removed.append(holes)
        return removed

    # -- stitches ----------------------------------------------------------------

    def paint(self, cells: Iterable[CellKey], colour_id: str, label: str = "Paint") -> int:
        """Full crosses in ``colour_id`` on ``cells`` inside the grid; returns how many cells changed."""
        self.project.colour(colour_id)
        changed = 0
        with self.step(label):
            change = self._change(label)
            for x, y in cells:
                current = self.project.cell_at(x, y)
                if not self.project.contains_cell(x, y) or (current is not None and current.colour_id == colour_id):
                    continue
                self._touch_cell(change, (x, y))
                removed = self._remove_diagonals(change, x, y)
                self.project.set_cell(x, y, colour_id)
                self._record(change, [(x, y)], removed)
                changed += 1
        self._notify_if_open(changed)
        return changed

    def erase(self, cells: Iterable[CellKey], label: str = "Erase") -> int:
        """Remove the full crosses and diagonal ornaments of ``cells``; returns how many cells changed."""
        changed = 0
        with self.step(label):
            change = self._change(label)
            for x, y in cells:
                if not self.project.contains_cell(x, y):
                    continue
                had_cross = self.project.cell_at(x, y) is not None
                if had_cross:
                    self._touch_cell(change, (x, y))
                    self.project.clear_cell(x, y)
                    self._record(change, [(x, y)])
                removed = self._remove_diagonals(change, x, y)
                self._record(change, (), removed)
                changed += bool(had_cross or removed)
        self._notify_if_open(changed)
        return changed

    def _next_ornament_id(self) -> str:
        taken = {o.id for o in self.project.ornaments}
        number = 1
        while f"o{number}" in taken:
            number += 1
        return f"o{number}"

    def place_ornaments(self, pairs: Iterable[HolePair], colour_id: str, label: str = "Ornament") -> int:
        """Ornaments in ``colour_id`` on one-step ``pairs`` inside the grid; returns how many places changed."""
        self.project.colour(colour_id)
        changed = 0
        with self.step(label):
            change = self._change(label)
            for holes in pairs:
                kind = {StepKind.ORTHOGONAL: OrnamentKind.ORTHOGONAL, StepKind.DIAGONAL: OrnamentKind.DIAGONAL}.get(
                    holes.kind
                )
                if kind is None:
                    raise ModelError(f"an ornament is one cell edge or one cell diagonal, not {holes}")
                if not (self.project.contains_hole(holes.a) and self.project.contains_hole(holes.b)):
                    continue
                current = self.project.ornament_at(holes)
                if current is not None and current.colour_id == colour_id:
                    continue
                touched_cells: list[CellKey] = []
                touched: list[HolePair] = [holes]
                self._touch_ornament(change, holes)
                if current is not None:
                    self.project.remove_ornament(current.id)
                if kind is OrnamentKind.DIAGONAL:
                    (x, y), _ = holes.diagonal_cell()
                    if self.project.cell_at(x, y) is not None:
                        self._touch_cell(change, (x, y))
                        self.project.clear_cell(x, y)
                        touched_cells.append((x, y))
                    touched += self._remove_diagonals(change, x, y)
                ornament_id = current.id if current is not None else self._next_ornament_id()
                self.project.add_ornament(Ornament(ornament_id, kind, colour_id, holes.a, holes.b))
                self._record(change, touched_cells, touched)
                changed += 1
        self._notify_if_open(changed)
        return changed

    def remove_ornaments(self, pairs: Iterable[HolePair], label: str = "Erase ornament") -> int:
        changed = 0
        with self.step(label):
            change = self._change(label)
            for holes in pairs:
                current = self.project.ornament_at(holes)
                if current is None:
                    continue
                self._touch_ornament(change, holes)
                self.project.remove_ornament(current.id)
                self._record(change, (), [holes])
                changed += 1
        self._notify_if_open(changed)
        return changed

    def _notify_if_open(self, changed: int) -> None:
        """Inside an open step, listeners hear of each change at once (a stroke repaints as it goes)."""
        if changed and self._open is not None:
            self._notify()

    # -- palette, settings, name -------------------------------------------------

    def _set_palette(self, label: str, colours: Iterable[Colour]) -> None:
        with self.step(label):
            change = self._change(label)
            before = self.project.colours
            self.project.replace_palette(colours)
            if change.palette is None:
                change.palette = [before, self.project.colours]
            else:
                change.palette[1] = self.project.colours

    def add_colour(self, colour: Colour) -> None:
        if self.project.has_colour(colour.id):
            raise ModelError(f"colour id {colour.id!r} is already in the palette")
        self._set_palette("Add colour", self.project.colours + (colour,))

    def update_colour(self, colour: Colour) -> None:
        self.project.colour(colour.id)
        self._set_palette("Edit colour", [colour if c.id == colour.id else c for c in self.project.colours])

    def remove_colour(self, colour_id: str, *, with_stitches: bool = False) -> None:
        """Remove a colour; with ``with_stitches`` its crosses and ornaments go too, in the same undo step."""
        self.project.colour(colour_id)
        with self.step("Remove colour"):
            if with_stitches:
                self.erase([c.position for c in self.project.cells if c.colour_id == colour_id])
                self.remove_ornaments([o.holes for o in self.project.ornaments if o.colour_id == colour_id])
            self._set_palette("Remove colour", [c for c in self.project.colours if c.id != colour_id])

    def move_colour(self, colour_id: str, offset: int) -> bool:
        """Move a colour up (``-1``) or down (``+1``) the palette, which is the order colours are stitched in."""
        colours = list(self.project.colours)
        index = [c.id for c in colours].index(self.project.colour(colour_id).id)
        target = index + offset
        if not 0 <= target < len(colours):
            return False
        colours.insert(target, colours.pop(index))
        self._set_palette("Move colour", colours)
        return True

    def set_route_settings(self, settings: RouteSettings) -> None:
        if settings == self.project.route_settings:
            return
        with self.step("Route settings"):
            change = self._change("Route settings")
            before = self.project.route_settings
            self.project.route_settings = settings
            change.settings = [before if change.settings is None else change.settings[0], settings]

    def set_name(self, name: str) -> None:
        with self.step("Rename"):
            change = self._change("Rename")
            before = self.project.name
            self.project.name = name
            change.name = [before if change.name is None else change.name[0], self.project.name]

    def crop(self, top: int, bottom: int, left: int, right: int) -> bool:
        """Crop the grid to the pattern with this padding (cells): one undo step; false if the size would not change.

        The session's ``project`` becomes a new project object; undo puts the old one back.
        """
        if self._open is not None:
            raise ModelError(f"an edit step ({self._open.label}) is open; finish it before cropping")
        box = crop_box(self.project, top, bottom, left, right)
        if box == (0, 0, self.project.width, self.project.height):
            return False
        before, after = self.project, cropped(self.project, *box)
        self.begin("Crop")
        self._open.project = [before, after]
        self.project = after
        self.end()
        return True

    def repeat(self, spec: RepeatSpec) -> int:
        """Make a repeat (see :func:`plan_repeat`) as one undo step, and keep it with the project for routing.

        The repeat kept replaces those along the same axis whose rows (columns) and extent it overlaps, as its
        copies overwrote them. Returns how many cells and ornament places changed.
        """
        if self._open is not None:
            raise ModelError(f"an edit step ({self._open.label}) is open; finish it before repeating")
        plan = plan_repeat(self.project, spec)
        changes = repeat_changes(self.project, plan)
        kept = plan.declaration() if plan.has_copies else None
        self.begin("Repeat")
        try:
            change = self._open
            places = [o.holes for o in changes.removed] + [HolePair(a, b) for _, _, a, b in changes.added]
            for key in changes.cells:
                self._touch_cell(change, key)
            for holes in places:
                self._touch_ornament(change, holes)
            _apply_repeat(self.project, changes)
            self._record(change, changes.cells, places)
            if kept is not None:
                before = self.project.repeats
                after = tuple(r for r in before if not _overlaps(r, kept)) + (kept,)
                change.repeats = [before, after]
                self.project.repeats = after
        finally:
            done = self.end()
        return 0 if done is None else len(done.cells) + len(done.ornaments)

    def remove_repeat(self, index: int) -> None:
        """Stop keeping repeat ``index`` (of ``project.repeats``) for routing; the stitches stay. One undo step."""
        before = self.project.repeats
        if not 0 <= index < len(before):
            raise ModelError(f"there is no kept repeat {index + 1}")
        with self.step("Forget repeat"):
            change = self._change("Forget repeat")
            after = before[:index] + before[index + 1:]
            change.repeats = [before, after] if change.repeats is None else [change.repeats[0], after]
            self.project.repeats = after

    def set_stretch(self, axis: RepeatAxis, stretch: Stretch | None) -> None:
        """Keep ``stretch`` as the open repeat along ``axis`` (amendment 17), or none: one undo step."""
        if stretch is not None and stretch.axis is not axis:
            raise ModelError(f"an open repeat {stretch.axis.value} cannot be kept {axis.value}")
        before = self.project.stretches
        after = tuple(s for s in before if s.axis is not axis) + (() if stretch is None else (stretch,))
        self.set_stretches(after, "Open repeat" if stretch is not None else "Forget open repeat")

    def set_stretches(self, stretches: Iterable[Stretch], label: str = "Open repeats") -> None:
        """Keep ``stretches`` as the project's open repeats, in place of all it had (amendment 26: one for each of
        several bands): one undo step."""
        before = self.project.stretches
        after = tuple(stretches)
        with self.step(label):
            change = self._change(label)
            self.project.stretches = after
            change.stretches = [before if change.stretches is None else change.stretches[0], self.project.stretches]

    # -- regions (amendment 28) ------------------------------------------------------

    def set_regions(self, regions: Iterable[Region], label: str = "Regions") -> None:
        """Keep ``regions`` as the project's regions, in place of all it had: one undo step."""
        before = self.project.regions
        with self.step(label):
            change = self._change(label)
            self.project.regions = tuple(regions)
            change.regions = [before if change.regions is None else change.regions[0], self.project.regions]

    def _regions_given(self, cells: Iterable[CellKey], index: int | None, label: str, name: str | None = None
                       ) -> list[str]:
        """``cells`` (those on the grid) taken out of every region and given to region ``index``, or to a new region
        ``name`` put last, or to none; a region left with no cells goes. Returns the names of those that went."""
        chosen = frozenset(c for c in cells if self.project.contains_cell(*c))
        if not chosen:
            raise ModelError("no cells are selected")
        regions = list(self.project.regions)
        if name is not None:
            regions.append(Region(name, chosen))
            index = len(regions) - 1
        kept, gone = [], []
        for i, region in enumerate(regions):
            left = region.cells | chosen if i == index else region.cells - chosen
            if left:
                kept.append(Region(region.name, left))
            else:
                gone.append(region.name)
        self.set_regions(kept, label)
        return gone

    def make_region(self, cells: Iterable[CellKey], name: str) -> list[str]:
        """A new region of ``cells``, put last; they leave the regions they were in, and a region left with no cells
        goes, whose names are returned. One undo step."""
        name = name.strip()
        if any(r.name == name for r in self.project.regions):
            raise ModelError(f"there is a region named {name!r} already")
        return self._regions_given(cells, None, "New region", name)

    def add_to_region(self, index: int, cells: Iterable[CellKey]) -> list[str]:
        """``cells`` join region ``index``, leaving the others (see :meth:`make_region`)."""
        if not 0 <= index < len(self.project.regions):
            raise ModelError(f"there is no region {index + 1}")
        return self._regions_given(cells, index, "Add to region")

    def remove_from_regions(self, cells: Iterable[CellKey]) -> list[str]:
        """``cells`` leave every region (see :meth:`make_region`)."""
        return self._regions_given(cells, None, "Remove from regions")

    def rename_region(self, index: int, name: str) -> None:
        regions = list(self.project.regions)
        if not 0 <= index < len(regions):
            raise ModelError(f"there is no region {index + 1}")
        name = name.strip()
        if any(r.name == name for i, r in enumerate(regions) if i != index):
            raise ModelError(f"there is a region named {name!r} already")
        regions[index] = Region(name, regions[index].cells)
        self.set_regions(regions, "Rename region")

    def move_region(self, index: int, offset: int) -> bool:
        """Move region ``index`` up (``-1``) or down (``+1``) the order regions are routed in."""
        regions = list(self.project.regions)
        target = index + offset
        if not (0 <= index < len(regions) and 0 <= target < len(regions)):
            return False
        regions.insert(target, regions.pop(index))
        self.set_regions(regions, "Move region")
        return True

    def delete_region(self, index: int) -> None:
        """Forget region ``index``; its stitches stay, in no region."""
        regions = list(self.project.regions)
        if not 0 <= index < len(regions):
            raise ModelError(f"there is no region {index + 1}")
        del regions[index]
        self.set_regions(regions, "Delete region")

    def set_fabric_count(self, count: int) -> None:
        with self.step("Fabric count"):
            change = self._change("Fabric count")
            before = self.project.fabric_count
            self.project.fabric_count = count
            change.fabric_count = [before if change.fabric_count is None else change.fabric_count[0], count]


__all__ = [
    "Change",
    "EditSession",
    "RepeatAxis",
    "RepeatChanges",
    "RepeatKind",
    "RepeatPlan",
    "RepeatSides",
    "RepeatSpec",
    "SymmetryBrush",
    "colour_id_for",
    "crop_box",
    "cropped",
    "flood_cells",
    "line_cells",
    "moved_regions",
    "moved_repeat",
    "pattern_extent",
    "plan_repeat",
    "rectangle_cells",
    "repeat_changes",
    "repeat_position_text",
    "repeated",
]
