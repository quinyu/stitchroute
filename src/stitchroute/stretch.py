"""Open repeats stretched out (SPEC amendments 17 and 26).

A project keeps each open repeat's part once, between its end (or corner) pieces. :func:`stretched` gives the
pattern as it is stitched: the part appears ``copies`` times (a flipped repeat puts a mirrored copy between each
two), and what comes after the part moves on to make room. The copies are made the way the editor's repeats make
theirs (:func:`stitchroute.editing.repeat_changes`): every cell is taken from the cell it repeats, ornaments go
by their midpoints, and with a clean repeat a line drawn along one end of the part is drawn along the other too.

A frame has an open repeat in each direction. Each direction is stretched in turn, across first; a cell's place
along one direction never depends on the other, so the corners stay as drawn, the bars between them stretch one
way, and whatever the part's rows and columns hold in the middle stretches both ways.

Amendment 26: the copies fill a room on the canvas, the part itself or more of it (the repeat's ``extent``), the
end pieces lying outside it; the stitched length may be given in cells, the copies filling their room up to it and
cut where it falls, at the far end, the near end or both ends equally (``align``); and an open repeat may cover a
single band of rows (or strip of columns), each band its own, with its own part and period, all of one direction
stretched to one length. Each band then stretches by itself, its cells and the lines whose middles lie in it; a
row in no band keeps its cells where they are drawn and gets empty cells where the others grow.

For routing, each open repeat's copies are a :class:`~stitchroute.routing.periodic.PeriodicBand`: the same
pattern with more copies serves as its endless sample. Across, the band takes every row (or its own); down, it
takes the columns outside the copies across (or its own), so that each cell belongs to one band at most.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from stitchroute.core.errors import ModelError
from stitchroute.core.geometry import Hole, HolePair
from stitchroute.core.model import (
    MAX_GRID_SIZE,
    Ornament,
    OrnamentKind,
    Project,
    RepeatAxis,
    RepeatKind,
    Stretch,
    StretchAlign,
)
from stitchroute.routing.periodic import PeriodicBand, margin


Filled = Callable[[int, int], bool]


def _shift(stretch: Stretch, low: int, high: int, added: int, cut: Callable[[int], int] | None = None) -> int:
    """How far the copies move from the part as drawn, in half cells (a whole number of cells, less than a period),
    for copies that fill ``[low, high]``.

    Centred, the copies' borders (one each period) lie as evenly as they can about the middle: the partial copies
    at the two ends as long as each other, which for a flipped repeat puts a mirror line in the middle. Of the
    shifts that do so, the drawn phase (no shift) is kept if it is one; else the one that cuts the fewest crosses
    at the two ends (``cut``, from the pattern), then the one with the shorter piece at the start."""
    period = stretch.period
    if stretch.align is StretchAlign.START:
        return 0
    if stretch.align is StretchAlign.END:
        return added % period
    best: tuple[int, ...] | None = None
    for shift in range(0, period, 2):
        before = (stretch.start + shift - low) % period
        after = (high - low - before) % period
        key = (abs(before - after), shift != 0, 0 if cut is None else cut(shift), before, shift)
        if best is None or key < best:
            best = key
    assert best is not None
    return best[-1]


@dataclass(frozen=True, slots=True)
class AxisMap:
    """One direction of the stretched pattern and the canvas it comes from. Positions count half cells: a hole at
    ``2 * h``, the middle of cell ``i`` at ``2 * i + 1``.

    ``total`` is the stretched pattern's cells in this direction where it is not what the open repeat says (a
    band's sample, or a row in no band of a pattern whose bands stretch, which keeps its cells where they are drawn
    and gets empty cells after them); ``fixed_shift`` keeps the copies where another map has them (a band's sample).

    The copies fill ``[room[0], room[1] + added]``: copy 0 is the part, moved on by ``shift``; copy ``j`` lies
    ``j`` spans on from it (before it where ``j < 0``), mirrored where the repeat is flipped and ``j`` odd.
    """

    stretch: Stretch | None
    length: int  # the canvas's cells in this direction
    total: int | None = None
    fixed_shift: int | None = None
    size: int = field(init=False)  # the stretched pattern's cells in this direction
    added: int = field(init=False)  # half cells the copies add
    shift: int = field(init=False)  # half cells the copies move on from the part as drawn
    room: tuple[int, int] = field(init=False)  # the room the copies fill on the canvas, in half cells

    def __post_init__(self) -> None:
        s = self.stretch
        if s is None:
            size, added, shift, room = (self.length if self.total is None else self.total), 0, 0, (0, 0)
        else:
            size = s.stitched_length(self.length) if self.total is None else self.total
            added = 2 * (size - self.length)
            if added < 0:
                raise ModelError(f"a stitched length of {size} cells is shorter than the canvas's {self.length}")
            room = s.room
            if self.fixed_shift is not None:
                if self.fixed_shift % 2:
                    raise ModelError("open repeat copies move a whole number of cells")
                shift = self.fixed_shift
            else:
                shift = _shift(s, room[0], room[1] + added, added)
        object.__setattr__(self, "size", size)
        object.__setattr__(self, "added", added)
        object.__setattr__(self, "shift", shift)
        object.__setattr__(self, "room", room)

    @classmethod
    def for_pattern(
        cls, stretch: Stretch | None, length: int, filled: Filled, rows: range, total: int | None = None
    ) -> AxisMap:
        """The map of ``stretch`` on a canvas ``length`` cells long, centred copies cut where they cut the fewest
        crosses: ``filled(i, j)`` says whether canvas cell ``i`` along the axis, of row (column) ``j`` across it,
        is stitched, for the ``rows`` the open repeat covers."""
        plain = cls(stretch, length, total)
        if stretch is None or stretch.align is not StretchAlign.CENTRE:
            return plain
        low, high = plain.room[0], plain.room[1] + plain.added
        trial: dict[int, AxisMap] = {}

        def cut(shift: int) -> int:
            amap = trial.setdefault(shift, cls(stretch, length, total, shift))
            count = 0
            for inside, outside in ((low // 2, low // 2 - 1), ((high - 1) // 2, (high - 1) // 2 + 1)):
                a, b = amap._extended(inside), amap._extended(outside)
                count += sum(1 for j in rows if filled(a, j) and filled(b, j))
            return count

        return cls(stretch, length, total, _shift(stretch, low, high, plain.added, cut))

    # -- the copies ----------------------------------------------------------------

    def _extended(self, i: int) -> int:
        """The canvas cell that stretched cell ``i`` would repeat if the copies ran on past their room."""
        t = 2 * i + 1
        return (self._from_copy(self._copy(t), t) - 1) // 2

    def _copy(self, t: int) -> int:
        """The copy that holds position ``t`` of the copies' room: 0 for the part (both its ends included), or the
        copy whose far end (``j > 0``) or near end (``j < 0``) ``t`` may be."""
        s = self.stretch
        assert s is not None
        first, last = s.start + self.shift, s.end + self.shift
        if first <= t <= last:
            return 0
        if t > last:
            return -((last - t) // s.span)
        return (t - first) // s.span

    def _from_copy(self, j: int, t: int) -> int:
        """Where position ``t`` of copy ``j`` comes from on the canvas."""
        s = self.stretch
        assert s is not None
        u = t - self.shift - j * s.span
        if s.kind is RepeatKind.CLEAN or j % 2 == 0:
            return u
        return s.start + s.end - u

    def _to_copy(self, j: int, u: int) -> int:
        """Where position ``u`` of the part lands in copy ``j``."""
        s = self.stretch
        assert s is not None
        if s.kind is RepeatKind.FLIPPED and j % 2:
            u = s.start + s.end - u
        return u + self.shift + j * s.span

    def _copy_range(self) -> range:
        """Every copy that reaches into the room the copies fill."""
        s = self.stretch
        assert s is not None
        low, high = self.room[0], self.room[1] + self.added
        return range(self._copy(low) - 1, self._copy(high) + 2)

    def in_room(self, t: int) -> bool:
        """Whether position ``t`` of the stretched pattern lies where the copies are (the part included)."""
        return self.stretch is not None and self.room[0] <= t <= self.room[1] + self.added

    def part_ends(self) -> tuple[int, int]:
        """Where the part as drawn lies in the stretched pattern."""
        s = self.stretch
        assert s is not None
        return (s.start + self.shift, s.end + self.shift)

    # -- positions -------------------------------------------------------------------

    def source(self, t: int) -> int | None:
        """Where position ``t`` of the stretched pattern comes from on the canvas, or ``None`` past the canvas of a
        row in no band."""
        s = self.stretch
        if s is None:
            return t if t <= 2 * self.length else None
        if t < self.room[0]:
            return t
        if t > self.room[1] + self.added:
            return t - self.added
        return self._from_copy(self._copy(t), t)

    def placed(self, t: int) -> int:
        """Where a canvas position goes in the stretched pattern (the part moves on by the shift, as do the lines
        about it)."""
        s = self.stretch
        if s is None:
            return t
        low, high = self.room
        if t < low or (t == low and low < s.start):
            return t
        if t > high or (t == high and high > s.end):
            return t + self.added
        return t + self.shift

    def cell_source(self, i: int) -> int | None:
        """The canvas cell that stretched cell ``i`` repeats (itself, moved, outside the copies), or ``None``."""
        t = self.source(2 * i + 1)
        return None if t is None else (t - 1) // 2

    def is_copy(self, i: int) -> bool:
        """Whether stretched cell ``i`` is one the copies add, not one drawn on the canvas."""
        if not self.in_room(2 * i + 1):
            return False
        first, last = self.part_ends()
        return not first <= 2 * i + 1 <= last

    def canvas_cell(self, i: int) -> int | None:
        """The canvas cell shown at stretched cell ``i``, or ``None`` for a cell the copies add."""
        if self.is_copy(i):
            return None
        return self.cell_source(i)

    def display_cell(self, i: int) -> int | None:
        """Where canvas cell ``i`` is shown in the stretched pattern; ``None`` for one in the copies' room but not
        the part, which the copies cover."""
        s = self.stretch
        t = 2 * i + 1
        if s is None:
            return i
        low, high = self.room
        if t < low:
            return i
        if t > high:
            return i + self.added // 2
        if s.start <= t <= s.end:
            return (t + self.shift - 1) // 2
        return None

    def source_pair(self, a: int, b: int) -> tuple[int, int]:
        """Where the ends ``a`` and ``b`` of a line in the stretched pattern come from: both the way its midpoint
        does, as :func:`stretched` places ornaments by their midpoints."""
        s = self.stretch
        mid = (a + b) // 2
        if s is None or mid < self.room[0]:
            return a, b
        if mid > self.room[1] + self.added:
            return a - self.added, b - self.added
        j = self._copy(mid)
        return self._from_copy(j, a), self._from_copy(j, b)

    def shown_at(self, i: int) -> list[int]:
        """Every stretched cell that shows or repeats canvas cell ``i``, in order."""
        s = self.stretch
        t = 2 * i + 1
        if s is None or not s.start <= t <= s.end:
            shown = self.display_cell(i)
            return [] if shown is None else [shown]
        found = set()
        for j in self._copy_range():
            image = self._to_copy(j, t)
            if self.in_room(image) and self._copy(image) == j:
                found.add((image - 1) // 2)
        return sorted(found)

    def copy_ranges(self) -> list[tuple[int, int]]:
        """The stretched cells ``[first, stop)`` the copies add: before the part and after it."""
        if self.stretch is None:
            return []
        first, last = self.part_ends()
        low, high = self.room[0], self.room[1] + self.added
        ranges = [(low // 2, first // 2), ((last + 1) // 2, (high + 1) // 2)]
        return [(a, b) for a, b in ranges if a < b]

    def borders(self) -> list[int]:
        """The part's two ends and the lines where its copies meet, in half cells along the stretched pattern."""
        s = self.stretch
        if s is None:
            return []
        first = s.start + self.shift
        low, high = self.room[0], self.room[1] + self.added
        return [first + j * s.span for j in self._copy_range() if low <= first + j * s.span <= high]

    def cuts(self) -> list[int]:
        """Where the copies meet an end piece, or the pattern's edge, away from a border: where a copy is cut."""
        s = self.stretch
        if s is None:
            return []
        low, high = self.room[0], self.room[1] + self.added
        borders = set(self.borders())
        return [t for t in (low, high) if t not in borders]

    def band(self) -> tuple[int, int] | None:
        """The stretched cells ``[lo, hi)`` the copies' room takes, or ``None`` where it holds less than the part
        and one period more."""
        s = self.stretch
        if s is None:
            return None
        low, high = self.room[0], self.room[1] + self.added
        if high - low < s.span + s.period:
            return None
        return (low // 2, (high + 1) // 2)

    @property
    def period(self) -> int:
        """The copies' period in cells."""
        assert self.stretch is not None
        return self.stretch.period // 2


#: The longest id the model accepts.
MAX_ID_LENGTH = 32

_Placed = dict[HolePair, tuple[str, OrnamentKind, str, Hole, Hole, bool]]


def _place_ornaments(ornaments: Iterable[Ornament], amap: AxisMap, axis: RepeatAxis, placed: _Placed) -> None:
    """Put ``ornaments`` into ``placed`` where they go in the stretched pattern: as drawn (moved on past the copies),
    the part's lines in every copy, and none of those in the copies' room but not the part, which the copies
    cover. A line drawn there first keeps its place."""
    across = axis is RepeatAxis.ACROSS

    def pos(h: Hole) -> int:
        return 2 * (h.x if across else h.y)

    def at(h: Hole, t: int) -> Hole:
        return Hole(t // 2, h.y) if across else Hole(h.x, t // 2)

    def put(oid: str, kind: OrnamentKind, colour_id: str, p1: Hole, p2: Hole, drawn: bool = False) -> None:
        placed.setdefault(HolePair(p1, p2), (oid, kind, colour_id, p1, p2, drawn))

    ornaments = list(ornaments)
    s = amap.stretch
    if s is None or amap.added == 0 and amap.shift == 0 and s.extent is None:
        for o in ornaments:
            put(o.id, o.kind, o.colour_id, o.p1, o.p2, True)
        return
    low, high = amap.room
    sources: list[tuple[str, OrnamentKind, str, Hole, Hole]] = []
    for o in ornaments:
        mid = (pos(o.p1) + pos(o.p2)) // 2
        if mid < low or (mid == low and low < s.start):
            put(o.id, o.kind, o.colour_id, o.p1, o.p2, True)
        elif mid > high or (mid == high and high > s.end):
            put(o.id, o.kind, o.colour_id, at(o.p1, pos(o.p1) + amap.added), at(o.p2, pos(o.p2) + amap.added), True)
        elif s.start <= mid <= s.end:
            put(o.id, o.kind, o.colour_id, at(o.p1, amap._to_copy(0, pos(o.p1))),
                at(o.p2, amap._to_copy(0, pos(o.p2))), True)
            sources.append((o.id, o.kind, o.colour_id, o.p1, o.p2))
    if s.kind is RepeatKind.CLEAN:
        # A line along one end of the part is drawn along the other end too: every line where copies meet is
        # the image of both.
        for o in ornaments:
            mid = (pos(o.p1) + pos(o.p2)) // 2
            if mid not in (s.start, s.end):
                continue
            step = s.span if mid == s.start else -s.span
            p1, p2 = at(o.p1, pos(o.p1) + step), at(o.p2, pos(o.p2) + step)
            q1, q2 = at(p1, amap._to_copy(0, pos(p1))), at(p2, amap._to_copy(0, pos(p2)))
            if HolePair(q1, q2) not in placed:
                put(f"{o.id}.0", o.kind, o.colour_id, q1, q2)
                sources.append((f"{o.id}.0", o.kind, o.colour_id, p1, p2))
    copies = [j for j in amap._copy_range() if j > 0] + sorted((j for j in amap._copy_range() if j < 0), reverse=True)
    for j in copies:
        for oid, kind, colour_id, a, b in sources:
            ta, tb = amap._to_copy(j, pos(a)), amap._to_copy(j, pos(b))
            mid = (ta + tb) // 2
            if amap.in_room(mid) and amap._copy(mid) == j:
                put(f"{oid}.{j}", kind, colour_id, at(a, ta), at(b, tb))


def _named(project: Project, placed: _Placed, new: Project) -> None:
    """Add the placed ornaments to ``new``: copies are named after what they copy ("o3.2": copy 2 of o3), or "c1",
    "c2" ... where that name is too long or taken."""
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


def _blank(project: Project, width: int, height: int) -> Project:
    return Project(
        width,
        height,
        name=project.name,
        fabric_count=project.fabric_count,
        colours=project.colours,
        route_settings=project.route_settings,
    )


def _stretch_axis(project: Project, amap: AxisMap, axis: RepeatAxis) -> Project:
    """``project`` stretched in one direction."""
    across = axis is RepeatAxis.ACROSS
    new = _blank(project, amap.size if across else project.width, project.height if across else amap.size)
    if amap.stretch is None or (amap.added == 0 and amap.shift == 0 and amap.stretch.extent is None):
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
        source = amap.cell_source(i)
        for other, colour_id in rows.get(source, ()) if source is not None else ():
            if across:
                new.set_cell(i, other, colour_id)
            else:
                new.set_cell(other, i, colour_id)
    placed: _Placed = {}
    _place_ornaments(project.ornaments, amap, axis, placed)
    _named(project, placed, new)
    return new


@dataclass(frozen=True, slots=True)
class Strip:
    """A band's own open repeat (amendment 26): the rows (across) or columns (down) ``first`` to ``last`` it
    covers, and how they stretch."""

    first: int
    last: int
    map: AxisMap

    def holds_line(self, cross: int) -> bool:
        """Whether a line whose midpoint lies ``cross`` half cells across the axis belongs to the band (a line
        along the edge between two bands belongs to the first)."""
        return 2 * self.first <= cross <= 2 * self.last + 2


def _strip_maps(project: Project, axis: RepeatAxis, strips: tuple[Strip, ...], default: AxisMap) -> Project:
    """``project`` with each band stretched by itself along ``axis``, the rows (columns) in no band kept as drawn."""
    across = axis is RepeatAxis.ACROSS
    new = _blank(project, default.size if across else project.width, project.height if across else default.size)
    lines: dict[int, list[tuple[int, str]]] = {}
    for cell in project.cells:
        along, cross = (cell.x, cell.y) if across else (cell.y, cell.x)
        lines.setdefault(cross, []).append((along, cell.colour_id))
    for cross, cells in lines.items():
        amap = _strip_at(strips, cross, default)
        by_along = dict(cells)
        for i in range(amap.size):
            source = amap.cell_source(i)
            colour_id = by_along.get(source) if source is not None else None
            if colour_id is not None:
                new.set_cell(*((i, cross) if across else (cross, i)), colour_id)
    groups: dict[int, list[Ornament]] = {}
    for o in project.ornaments:
        groups.setdefault(_owner(strips, axis, o), []).append(o)
    placed: _Placed = {}
    for k in sorted(groups):
        _place_ornaments(groups[k], default if k < 0 else strips[k].map, axis, placed)
    _named(project, placed, new)
    return new


def _owner(strips: tuple[Strip, ...], axis: RepeatAxis, o: Ornament) -> int:
    """The band a line goes with, by its midpoint across the axis (the first, on the edge between two), or -1."""
    cross = (o.p1.y + o.p2.y) if axis is RepeatAxis.ACROSS else (o.p1.x + o.p2.x)
    return next((n for n, strip in enumerate(strips) if strip.holds_line(cross)), -1)


def _strip_at(strips: tuple[Strip, ...], cross: int, default: AxisMap) -> AxisMap:
    for strip in strips:
        if strip.first <= cross <= strip.last:
            return strip.map
    return default


@dataclass(frozen=True)
class Stretched:
    """A pattern with its open repeats stretched out: the stitched pattern, how each direction maps back to the
    canvas, and the copies as bands for routing.

    With open repeats of single bands (amendment 26), ``strips`` holds each band's and ``strip_axis`` their
    direction; ``across`` (or ``down``) is then the map of a row (column) in no band."""

    project: Project
    across: AxisMap
    down: AxisMap
    bands: tuple[PeriodicBand, ...]
    strips: tuple[Strip, ...] = ()
    strip_axis: RepeatAxis | None = None

    @property
    def is_stretched(self) -> bool:
        """Whether anything is stretched: the canvas and the pattern shown differ."""
        return self.across.stretch is not None or self.down.stretch is not None or bool(self.strips)

    def maps(self, x: int, y: int) -> tuple[AxisMap, AxisMap]:
        """The maps across and down for cell ``(x, y)`` (canvas and stretched alike across the bands' axis)."""
        if self.strip_axis is RepeatAxis.ACROSS:
            return _strip_at(self.strips, y, self.across), self.down
        if self.strip_axis is RepeatAxis.DOWN:
            return self.across, _strip_at(self.strips, x, self.down)
        return self.across, self.down

    def line_maps(self, pair: HolePair) -> tuple[AxisMap, AxisMap]:
        """The maps across and down for a line, by its midpoint."""
        if self.strip_axis is RepeatAxis.ACROSS:
            cross = pair.a.y + pair.b.y
            return next((s.map for s in self.strips if s.holds_line(cross)), self.across), self.down
        if self.strip_axis is RepeatAxis.DOWN:
            cross = pair.a.x + pair.b.x
            return self.across, next((s.map for s in self.strips if s.holds_line(cross)), self.down)
        return self.across, self.down

    def canvas_cell(self, x: int, y: int) -> tuple[int, int] | None:
        """The canvas cell drawn at stretched cell ``(x, y)``, or ``None`` where the copies add it."""
        across, down = self.maps(x, y)
        cx, cy = across.canvas_cell(x), down.canvas_cell(y)
        return None if cx is None or cy is None else (cx, cy)

    def source_cell(self, x: int, y: int) -> tuple[int, int] | None:
        """The canvas cell that stretched cell ``(x, y)`` shows or repeats; ``None`` past the canvas of a row (or
        column) in no band."""
        across, down = self.maps(x, y)
        cx, cy = across.cell_source(x), down.cell_source(y)
        return None if cx is None or cy is None else (cx, cy)

    def display_cell(self, x: int, y: int) -> tuple[int, int] | None:
        """Where canvas cell ``(x, y)`` is shown in the stretched pattern; ``None`` where the copies cover it."""
        across, down = self.maps(x, y)
        dx, dy = across.display_cell(x), down.display_cell(y)
        return None if dx is None or dy is None else (dx, dy)

    def is_copy(self, x: int, y: int) -> bool:
        """Whether stretched cell ``(x, y)`` is one the copies add."""
        across, down = self.maps(x, y)
        return across.is_copy(x) or down.is_copy(y)

    def shown_at(self, x: int, y: int) -> list[tuple[int, int]]:
        """Every stretched cell that shows or repeats canvas cell ``(x, y)``."""
        across, down = self.maps(x, y)
        return [(a, b) for b in down.shown_at(y) for a in across.shown_at(x)]

    def source_holes(self, pair: HolePair) -> HolePair | None:
        """The canvas line that a line of the stretched pattern shows or repeats (``None`` if it has no length)."""
        across, down = self.line_maps(pair)
        ax, bx = across.source_pair(2 * pair.a.x, 2 * pair.b.x)
        ay, by = down.source_pair(2 * pair.a.y, 2 * pair.b.y)
        a, b = Hole(ax // 2, ay // 2), Hole(bx // 2, by // 2)
        return None if a == b else HolePair(a, b)


def unstretched(project: Project) -> Stretched:
    """``project`` as it is drawn, as a :class:`Stretched` that maps every cell to itself (no copy, no band)."""
    return Stretched(project, AxisMap(None, project.width), AxisMap(None, project.height), ())


def _overridden(stretch: Stretch, copies: dict[RepeatAxis, int], lengths: dict[RepeatAxis, int]) -> Stretch:
    if stretch.axis in lengths:
        return stretch.with_length(lengths[stretch.axis])
    if stretch.axis in copies:
        return stretch.with_length(copies=copies[stretch.axis])
    return stretch


def _filled(project: Project, axis: RepeatAxis) -> Filled:
    """Whether canvas cell ``i`` along ``axis``, of row (column) ``j`` across it, holds a full cross."""
    taken = {(c.x, c.y) if axis is RepeatAxis.ACROSS else (c.y, c.x) for c in project.cells}
    return lambda i, j: (i, j) in taken


def _maps(project: Project, copies: dict[RepeatAxis, int], lengths: dict[RepeatAxis, int]) -> tuple[AxisMap, AxisMap]:
    found = {s.axis: s for s in project.stretches}
    maps = []
    for axis, length, other in ((RepeatAxis.ACROSS, project.width, project.height),
                                (RepeatAxis.DOWN, project.height, project.width)):
        stretch = found.get(axis)
        if stretch is not None:
            stretch = _overridden(stretch, copies, lengths)
        maps.append(AxisMap.for_pattern(stretch, length, _filled(project, axis), range(other)))
    return maps[0], maps[1]


def _build(project: Project, across: AxisMap, down: AxisMap) -> Project:
    return _stretch_axis(_stretch_axis(project, across, RepeatAxis.ACROSS), down, RepeatAxis.DOWN)


def _sample_maps(amap: AxisMap, tbc: int) -> tuple[AxisMap, int, tuple[int, ...]] | None:
    """A map like ``amap`` whose copies fill enough room for a band's endless sample, with the copies where
    ``amap`` has them, and the margin and multiples it is solved with; ``None`` if no such sample fits the grid."""
    s = amap.stretch
    assert s is not None
    period = amap.period
    low, high = s.room
    for multiples in ((1, 2), (1,)):
        k = margin(period, tbc, multiples)
        added = max(0, s.span + (2 * k + 2) * s.period - (high - low))
        added += added % 2
        if amap.length + added // 2 <= MAX_GRID_SIZE:
            return AxisMap(s, amap.length, amap.length + added // 2, amap.shift), k, multiples
    return None


def _band(axis: RepeatAxis, amap: AxisMap, cross: tuple[tuple[int, int], ...], window: Project, k: int,
          multiples: tuple[int, ...], frame: bool) -> PeriodicBand | None:
    span = amap.band()
    if span is None or not cross:
        return None
    assert amap.stretch is not None
    lo, hi = span
    period = amap.period
    mirror = amap.part_ends()[1] if amap.stretch.kind is RepeatKind.FLIPPED else None
    return PeriodicBand(axis, period, lo, hi, cross, window, lo + k * period, multiples, frame, mirror)


def stretched(
    project: Project,
    *,
    copies: dict[RepeatAxis, int] | None = None,
    bands: bool = True,
    lengths: dict[RepeatAxis, int] | None = None,
) -> Stretched:
    """``project`` with its open repeats stretched out, ``copies`` overriding how often a part appears, or
    ``lengths`` how many cells the stretched pattern takes along an axis.

    The stretched project keeps the project's name, fabric, palette and settings, and has no open repeats (or kept
    repeats) of its own. With ``bands``, a band is made for an open repeat whose copies fill at least the part and
    one period more, where its endless sample fits within the largest grid; to show the pattern, none is needed.
    """
    copies, lengths = copies or {}, lengths or {}
    banded = [s for s in project.stretches if s.band is not None]
    if banded:
        return _stretched_strips(project, banded, copies, lengths, bands)
    across, down = _maps(project, copies, lengths)
    result = _build(project, across, down)
    if not bands:
        return Stretched(result, across, down, ())
    found = []
    tbc = project.route_settings.thread_break_cost
    for axis, amap in ((RepeatAxis.ACROSS, across), (RepeatAxis.DOWN, down)):
        if amap.band() is None:
            continue
        sample = _sample_maps(amap, tbc)
        if sample is None:
            continue
        sample_map, k, multiples = sample
        window = _build(project, sample_map, down) if axis is RepeatAxis.ACROSS else _build(project, across, sample_map)
        if axis is RepeatAxis.ACROSS:
            cross: tuple[tuple[int, int], ...] = ((0, result.height),)
        else:
            other = across.band()
            if other is None:
                cross = ((0, result.width),)
            else:
                cross = tuple((a, b) for a, b in ((0, other[0]), (other[1], result.width)) if a < b)
        frame = across.band() is not None and down.band() is not None
        band = _band(axis, amap, cross, window, k, multiples, frame)
        if band is not None:
            found.append(band)
    return Stretched(result, across, down, tuple(found))


def _stretched_strips(
    project: Project, banded: list[Stretch], copies: dict[RepeatAxis, int], lengths: dict[RepeatAxis, int],
    bands: bool,
) -> Stretched:
    """``project`` with each band's open repeat stretched by itself (amendment 26)."""
    axis = banded[0].axis
    across = axis is RepeatAxis.ACROSS
    length = project.width if across else project.height
    if axis in copies and axis not in lengths:
        raise ModelError("open repeats of single bands take a stitched length, not a number of copies")
    stretches = [_overridden(s, {}, lengths) for s in banded]
    size = stretches[0].stitched_length(length)
    strips = []
    filled = _filled(project, axis)
    for s in stretches:
        assert s.band is not None
        rows = range(s.band[0], s.band[1] + 1)
        strips.append(Strip(s.band[0], s.band[1], AxisMap.for_pattern(s, length, filled, rows)))
    default = AxisMap(None, length, size)
    other = AxisMap(None, project.height if across else project.width)
    strip_tuple = tuple(strips)
    result = _strip_maps(project, axis, strip_tuple, default)
    maps = (default, other) if across else (other, default)
    if not bands:
        return Stretched(result, *maps, (), strip_tuple, axis)
    found = []
    tbc = project.route_settings.thread_break_cost
    for strip in strip_tuple:
        if strip.map.band() is None:
            continue
        sample = _sample_maps(strip.map, tbc)
        if sample is None:
            continue
        sample_map, k, multiples = sample
        alone = _strip_only(project, axis, strip_tuple, strip)
        window = _strip_maps(alone, axis, (dataclasses.replace(strip, map=sample_map),),
                             AxisMap(None, length, sample_map.size))
        band = _band(axis, strip.map, ((strip.first, strip.last + 1),), window, k, multiples, False)
        if band is not None:
            found.append(band)
    return Stretched(result, *maps, tuple(found), strip_tuple, axis)


def _strip_only(project: Project, axis: RepeatAxis, strips: tuple[Strip, ...], strip: Strip) -> Project:
    """``project`` with only the band's cells and lines: the sample its lanes are solved in."""
    across = axis is RepeatAxis.ACROSS
    alone = _blank(project, project.width, project.height)
    for cell in project.cells:
        if strip.first <= (cell.y if across else cell.x) <= strip.last:
            alone.set_cell(cell.x, cell.y, cell.colour_id)
    k = strips.index(strip)
    for o in project.ornaments:
        if _owner(strips, axis, o) == k:
            alone.add_ornament(o)
    return alone


__all__ = ["AxisMap", "Strip", "Stretched", "stretched", "unstretched"]
