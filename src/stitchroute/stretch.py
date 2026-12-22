"""Open repeats stretched out (SPEC amendment 17).

A project keeps each open repeat's part once, between its end (or corner) pieces. :func:`stretched` gives the
pattern as it is stitched: the part appears ``copies`` times (a flipped repeat puts a mirrored copy between each
two), and what comes after the part moves on to make room. The copies are made the way the editor's repeats make
theirs (:func:`stitchroute.editing.repeat_changes`): every cell is taken from the cell it repeats, ornaments go
by their midpoints, and with a clean repeat a line drawn along one end of the part is drawn along the other too.

A frame has an open repeat in each direction. Each direction is stretched in turn, across first; a cell's place
along one direction never depends on the other, so the corners stay as drawn, the bars between them stretch one
way, and whatever the part's rows and columns hold in the middle stretches both ways.

For routing, each open repeat's copies are a :class:`~stitchroute.routing.periodic.PeriodicBand`: the same
pattern with more copies serves as its endless sample. Across, the band takes every row; down, it takes the
columns outside the copies across, so that each cell belongs to one band at most.
"""

from __future__ import annotations

from dataclasses import dataclass

from stitchroute.core.geometry import Hole, HolePair
from stitchroute.core.model import MAX_GRID_SIZE, Ornament, OrnamentKind, Project, RepeatAxis, RepeatKind, Stretch
from stitchroute.routing.periodic import PeriodicBand, margin


@dataclass(frozen=True, slots=True)
class AxisMap:
    """One direction of the stretched pattern and the canvas it comes from. Positions count half cells: a hole at
    ``2 * h``, the middle of cell ``i`` at ``2 * i + 1``."""

    stretch: Stretch | None
    length: int  # the canvas's cells in this direction

    @property
    def added(self) -> int:
        """Half cells the copies add."""
        return 0 if self.stretch is None else (self.stretch.copies - 1) * self.stretch.period

    @property
    def size(self) -> int:
        """The stretched pattern's cells in this direction."""
        return self.length + self.added // 2

    def copy_at(self, t: int) -> int | None:
        """The copy that fills position ``t`` of the stretched pattern (1 first), or ``None`` where the canvas is.

        Copy ``m`` fills the positions after ``end + (m - 1) * span`` up to ``end + m * span``, as in
        :class:`~stitchroute.editing.RepeatPlan`.
        """
        s = self.stretch
        if s is None or not s.end < t <= s.end + self.added:
            return None
        return -((s.end - t) // s.span)

    def source(self, t: int) -> int:
        """Where position ``t`` of the stretched pattern comes from on the canvas."""
        s = self.stretch
        if s is None or t <= s.end:
            return t
        if t > s.end + self.added:
            return t - self.added
        m = self.copy_at(t)
        assert m is not None
        if s.kind is RepeatKind.CLEAN or m % 2 == 0:
            return t - m * s.span
        return 2 * s.end + (m - 1) * s.span - t

    def image(self, m: int, t: int) -> int:
        """Where position ``t`` of the part lands in copy ``m``."""
        s = self.stretch
        assert s is not None
        if s.kind is RepeatKind.CLEAN or m % 2 == 0:
            return t + m * s.span
        return 2 * s.end + (m - 1) * s.span - t

    def placed(self, t: int) -> int:
        """Where a canvas position goes in the stretched pattern (the part stays where it is drawn)."""
        s = self.stretch
        return t if s is None or t <= s.end else t + self.added

    def cell_source(self, i: int) -> int:
        """The canvas cell that stretched cell ``i`` repeats (itself, moved, outside the copies)."""
        return (self.source(2 * i + 1) - 1) // 2

    def is_copy(self, i: int) -> bool:
        """Whether stretched cell ``i`` is one the copies add, not one drawn on the canvas."""
        return self.copy_at(2 * i + 1) is not None

    def canvas_cell(self, i: int) -> int | None:
        """The canvas cell shown at stretched cell ``i``, or ``None`` for a cell the copies add."""
        if self.is_copy(i):
            return None
        return self.cell_source(i)

    def display_cell(self, i: int) -> int:
        """Where canvas cell ``i`` is shown in the stretched pattern."""
        return (self.placed(2 * i + 1) - 1) // 2

    def source_pair(self, a: int, b: int) -> tuple[int, int]:
        """Where the ends ``a`` and ``b`` of a line in the stretched pattern come from: both the way its midpoint
        does, as :func:`stretched` places ornaments by their midpoints."""
        s = self.stretch
        mid = (a + b) // 2
        if s is None or mid <= s.end:
            return a, b
        if mid > s.end + self.added:
            return a - self.added, b - self.added
        m = self.copy_at(mid)
        assert m is not None
        if s.kind is RepeatKind.CLEAN or m % 2 == 0:
            return a - m * s.span, b - m * s.span
        return 2 * s.end + (m - 1) * s.span - a, 2 * s.end + (m - 1) * s.span - b

    def shown_at(self, i: int) -> list[int]:
        """Every stretched cell that shows or repeats canvas cell ``i``, in order."""
        found = [self.display_cell(i)]
        s = self.stretch
        t = 2 * i + 1
        if s is not None and s.start <= t <= s.end:
            for m in range(1, self.added // s.span + 1):
                image = self.image(m, t)
                if self.copy_at(image) == m:
                    found.append((image - 1) // 2)
        return sorted(found)

    def copy_cells(self) -> tuple[int, int] | None:
        """The stretched cells ``[first, stop)`` the copies add, or ``None`` where they add none."""
        s = self.stretch
        if s is None or self.added == 0:
            return None
        return ((s.end + 1) // 2, (s.end + self.added + 1) // 2)

    def borders(self) -> list[int]:
        """The part's two ends and the lines where its copies meet, in half cells along the stretched pattern."""
        s = self.stretch
        if s is None:
            return []
        return [s.start] + [s.end + m * s.span for m in range(self.added // s.span + 1)]

    def band(self) -> tuple[int, int] | None:
        """The stretched cells ``[lo, hi)`` the part and its copies take, or ``None`` with fewer than two copies."""
        s = self.stretch
        if s is None or s.copies < 2:
            return None
        return (s.start // 2, (s.end + self.added + 1) // 2)

    @property
    def period(self) -> int:
        """The copies' period in cells."""
        assert self.stretch is not None
        return self.stretch.period // 2


def _with(stretch: Stretch, copies: int) -> Stretch:
    return Stretch(stretch.axis, stretch.kind, stretch.start, stretch.end, copies)


def _stretch_axis(project: Project, amap: AxisMap, axis: RepeatAxis) -> Project:
    """``project`` stretched in one direction."""
    across = axis is RepeatAxis.ACROSS
    width = amap.size if across else project.width
    height = project.height if across else amap.size
    new = Project(
        width,
        height,
        name=project.name,
        fabric_count=project.fabric_count,
        colours=project.colours,
        route_settings=project.route_settings,
    )
    if amap.stretch is None or amap.added == 0:
        for cell in project.cells:
            new.set_cell(cell.x, cell.y, cell.colour_id)
        for o in project.ornaments:
            new.add_ornament(o)
        return new
    rows: dict[int, list[tuple[int, str]]] = {}
    for cell in project.cells:
        along, other = (cell.x, cell.y) if across else (cell.y, cell.x)
        rows.setdefault(along, []).append((other, cell.colour_id))
    for i in range(amap.size):
        for other, colour_id in rows.get(amap.cell_source(i), ()):
            if across:
                new.set_cell(i, other, colour_id)
            else:
                new.set_cell(other, i, colour_id)

    s = amap.stretch

    def pos(h: Hole) -> int:
        return 2 * (h.x if across else h.y)

    def at(h: Hole, t: int) -> Hole:
        return Hole(t // 2, h.y) if across else Hole(h.x, t // 2)

    placed: dict[HolePair, tuple[str, OrnamentKind, str, Hole, Hole, bool]] = {}

    def put(oid: str, kind: OrnamentKind, colour_id: str, p1: Hole, p2: Hole, drawn: bool = False) -> None:
        placed.setdefault(HolePair(p1, p2), (oid, kind, colour_id, p1, p2, drawn))

    sources: list[tuple[str, OrnamentKind, str, Hole, Hole]] = []
    for o in project.ornaments:
        mid = (pos(o.p1) + pos(o.p2)) // 2
        shift = 0 if mid <= s.end else amap.added
        put(o.id, o.kind, o.colour_id, at(o.p1, pos(o.p1) + shift), at(o.p2, pos(o.p2) + shift), True)
        if s.start <= mid <= s.end:
            sources.append((o.id, o.kind, o.colour_id, o.p1, o.p2))
    if s.kind is RepeatKind.CLEAN:
        # A line along one end of the part is drawn along the other end too: every line where copies meet is
        # the image of both.
        for o in project.ornaments:
            mid = (pos(o.p1) + pos(o.p2)) // 2
            if mid not in (s.start, s.end):
                continue
            shift = s.span if mid == s.start else -s.span
            p1, p2 = at(o.p1, pos(o.p1) + shift), at(o.p2, pos(o.p2) + shift)
            if HolePair(p1, p2) not in placed:
                put(f"{o.id}.0", o.kind, o.colour_id, p1, p2)
                sources.append((f"{o.id}.0", o.kind, o.colour_id, p1, p2))
    for m in range(1, amap.added // s.span + 1):
        for oid, kind, colour_id, a, b in sources:
            ta, tb = amap.image(m, pos(a)), amap.image(m, pos(b))
            if amap.copy_at((ta + tb) // 2) == m:
                put(f"{oid}.{m}", kind, colour_id, at(a, ta), at(b, tb))
    # Copies are named after what they copy ("o3.2": copy 2 of o3), or "c1", "c2" ... where that name is too long.
    taken = {o.id for o in project.ornaments}
    fresh = 0
    for pair in sorted(placed):
        oid, kind, colour_id, p1, p2, drawn = placed[pair]
        if not drawn:
            while len(oid) > MAX_ID_LENGTH or oid in taken:
                fresh += 1
                oid = f"c{fresh}"
            taken.add(oid)
        new.add_ornament(Ornament(oid, kind, colour_id, p1, p2))
    return new


#: The longest id the model accepts.
MAX_ID_LENGTH = 32


@dataclass(frozen=True)
class Stretched:
    """A pattern with its open repeats stretched out: the stitched pattern, how each direction maps back to the
    canvas, and the copies as bands for routing."""

    project: Project
    across: AxisMap
    down: AxisMap
    bands: tuple[PeriodicBand, ...]

    def canvas_cell(self, x: int, y: int) -> tuple[int, int] | None:
        """The canvas cell drawn at stretched cell ``(x, y)``, or ``None`` where the copies add it."""
        cx, cy = self.across.canvas_cell(x), self.down.canvas_cell(y)
        return None if cx is None or cy is None else (cx, cy)

    def source_cell(self, x: int, y: int) -> tuple[int, int]:
        """The canvas cell that stretched cell ``(x, y)`` shows or repeats."""
        return (self.across.cell_source(x), self.down.cell_source(y))

    def display_cell(self, x: int, y: int) -> tuple[int, int]:
        """Where canvas cell ``(x, y)`` is shown in the stretched pattern."""
        return (self.across.display_cell(x), self.down.display_cell(y))

    def is_copy(self, x: int, y: int) -> bool:
        """Whether stretched cell ``(x, y)`` is one the copies add."""
        return self.across.is_copy(x) or self.down.is_copy(y)

    def shown_at(self, x: int, y: int) -> list[tuple[int, int]]:
        """Every stretched cell that shows or repeats canvas cell ``(x, y)``."""
        return [(a, b) for b in self.down.shown_at(y) for a in self.across.shown_at(x)]

    def source_holes(self, pair: HolePair) -> HolePair | None:
        """The canvas line that a line of the stretched pattern shows or repeats (``None`` if it has no length)."""
        ax, bx = self.across.source_pair(2 * pair.a.x, 2 * pair.b.x)
        ay, by = self.down.source_pair(2 * pair.a.y, 2 * pair.b.y)
        a, b = Hole(ax // 2, ay // 2), Hole(bx // 2, by // 2)
        return None if a == b else HolePair(a, b)


def unstretched(project: Project) -> Stretched:
    """``project`` as it is drawn, as a :class:`Stretched` that maps every cell to itself (no copy, no band)."""
    return Stretched(project, AxisMap(None, project.width), AxisMap(None, project.height), ())


def _maps(project: Project, copies: dict[RepeatAxis, int]) -> tuple[AxisMap, AxisMap]:
    found = {s.axis: s for s in project.stretches}
    maps = []
    for axis, length in ((RepeatAxis.ACROSS, project.width), (RepeatAxis.DOWN, project.height)):
        stretch = found.get(axis)
        if stretch is not None and axis in copies:
            stretch = _with(stretch, copies[axis])
        maps.append(AxisMap(stretch, length))
    return maps[0], maps[1]


def _build(project: Project, across: AxisMap, down: AxisMap) -> Project:
    return _stretch_axis(_stretch_axis(project, across, RepeatAxis.ACROSS), down, RepeatAxis.DOWN)


def stretched(project: Project, *, copies: dict[RepeatAxis, int] | None = None, bands: bool = True) -> Stretched:
    """``project`` with its open repeats stretched out, ``copies`` overriding how often a part appears.

    The stretched project keeps the project's name, fabric, palette and settings, and has no open repeats (or kept
    repeats) of its own. With ``bands``, a band is made for an open repeat with at least two copies, where its
    endless sample fits within the largest grid; to show the pattern, none is needed.
    """
    across, down = _maps(project, copies or {})
    result = _build(project, across, down)
    if not bands:
        return Stretched(result, across, down, ())
    found = []
    for axis, amap in ((RepeatAxis.ACROSS, across), (RepeatAxis.DOWN, down)):
        span = amap.band()
        if span is None:
            continue
        assert amap.stretch is not None
        lo, hi = span
        period = amap.period
        tbc = project.route_settings.thread_break_cost
        for multiples in ((1, 2), (1,)):
            k = margin(period, tbc, multiples)
            sample_copies = 2 * k + 3
            if amap.length + (sample_copies - 1) * period <= MAX_GRID_SIZE:
                break
        else:
            continue
        sample = AxisMap(_with(amap.stretch, sample_copies), amap.length)
        window = _build(project, sample, down) if axis is RepeatAxis.ACROSS else _build(project, across, sample)
        if axis is RepeatAxis.ACROSS:
            cross: tuple[tuple[int, int], ...] = ((0, result.height),)
        else:
            other = across.band()
            if other is None:
                cross = ((0, result.width),)
            else:
                cross = tuple((a, b) for a, b in ((0, other[0]), (other[1], result.width)) if a < b)
        if not cross:
            continue
        frame = across.band() is not None and down.band() is not None
        mirror = amap.stretch.end if amap.stretch.kind is RepeatKind.FLIPPED else None
        found.append(PeriodicBand(axis, period, lo, hi, cross, window, lo + k * period, multiples, frame, mirror))
    return Stretched(result, across, down, tuple(found))


__all__ = ["AxisMap", "Stretched", "stretched", "unstretched"]
