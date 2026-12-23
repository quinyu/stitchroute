"""Mirror lanes: a band that is the same upside down, worked out along one half and back along the other, the second
half laid as the first one's image (SPEC amendment 21).

Most bars are the same turned upside down: mirrored across the line along their middle, mirrored and moved half a
period along (a glide), or turned half round about a point on that line. One colour's crosses are split into two
halves by pieces (crosses that touch): of a piece and its image, the upper one is in the upper half, and a piece that
is its own image is cut along the middle line. Each half's lanes are worked out by themselves
(:func:`.periodic.solve_band`), and the cheaper half is laid with its image:

- a reflection (mirror or glide) lays the other diagonal on top, so its image is worked backwards, which lays the
  under diagonal first again, as with stencils (amendment 19); a half turn keeps the diagonals and is worked as it
  is. Either way the image goes the other way along the band, so a lane out along the top comes back along the
  bottom, and every move costs what the move it is the image of costs;
- a cross on the middle line that is its own image (every one under a mirror; the centres of a half turn) is worked
  by the half that is solved, and its image skipped: the image lane goes straight on from the cross before it to
  the one after it. Under a glide, or off the centres of a half turn, the middle line's crosses come in pairs, one
  cross of each pair in each half.

The lanes of both halves are laid like any other (:func:`.periodic.lane_pieces`); the engine offers them where they
cost less every period than each other way found for the band, and keeps them where the colour's route costs less.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from dataclasses import dataclass

from stitchroute.core.model import RepeatAxis

from . import perfect
from .periodic import BandLanes, LaneCycle, LaneEdge, PeriodicBand, _Moves, _rotate, band_nodes, solve_band

Cell = tuple[int, int]


@dataclass(frozen=True, slots=True)
class Flip:
    """How a band maps onto itself upside down, in cells along and across it: across the line ``across = turn / 2``;
    a ``mirror`` stays in place, a ``glide`` moves ``shift`` cells along (half the period), and a ``half turn`` turns
    about ``along = centre / 2`` on that line."""

    kind: str
    turn: int
    shift: int = 0
    centre: int = 0

    def image(self, along: int, across: int) -> tuple[int, int]:
        if self.kind == "half turn":
            return self.centre - along, self.turn - across
        return along + self.shift, self.turn - across

    @property
    def reverses(self) -> bool:
        """A reflection lays the other diagonal on top, so its image is worked backwards; a half turn does not."""
        return self.kind != "half turn"


@dataclass(frozen=True, slots=True)
class _Half(PeriodicBand):
    """A band of which only the crosses ``keep`` takes are solved (the upper half)."""

    keep: Callable[[Cell], bool] | None = None

    def in_band(self, cell: Cell) -> bool:
        return PeriodicBand.in_band(self, cell) and (self.keep is None or self.keep(cell))


def _cell(band: PeriodicBand, along: int, across: int) -> Cell:
    return (along, across) if band.axis is RepeatAxis.ACROSS else (across, along)


def find_flip(band: PeriodicBand, colour_id: str) -> Flip | None:
    """How ``colour_id``'s crosses in the endless band map onto themselves upside down, or ``None`` if they do not
    (or the band is a side of a frame, or every cross lies on the middle line). A mirror is preferred, then a
    glide, then a half turn."""
    if band.frame:
        return None
    nodes = band_nodes(band, colour_id)
    if nodes is None:
        return None
    period, start = band.period, band.window_start
    held = {(band.along(c), band.across(c)) for c in nodes}
    across = [v for _, v in held]
    turn = min(across) + max(across)
    if min(across) * 2 == turn:
        return None  # one row: nothing to mirror

    def fits(flip: Flip) -> bool:
        for u, v in held:
            iu, iv = flip.image(u, v)
            if (start + (iu - start) % period, iv) not in held:
                return False
        return True

    candidates = [Flip("mirror", turn)]
    if period % 2 == 0:
        candidates.append(Flip("glide", turn, shift=period // 2))
    candidates += [Flip("half turn", turn, centre=c) for c in range(2 * start, 2 * start + period)]
    return next((flip for flip in candidates if fits(flip)), None)


def _pieces(band: PeriodicBand, colour_id: str, flip: Flip) -> dict[tuple[int, int], bool | None]:
    """For each of the colour's crosses in one period (by along and across): ``True`` where its piece (the crosses
    that touch, corners included) is the upper one of a piece and its image, ``False`` for the lower one, and
    ``None`` where the piece is its own image (it is split along the middle line)."""
    period, start = band.period, band.window_start
    nodes = band_nodes(band, colour_id) or []
    held = [(band.along(c), band.across(c)) for c in nodes]
    index = {h: i for i, h in enumerate(held)}
    parent = list(range(len(held)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def at(u: int, v: int) -> int | None:
        return index.get((start + (u - start) % period, v))

    for i, (u, v) in enumerate(held):
        for du in (-1, 0, 1):
            for dv in (-1, 0, 1):
                j = at(u + du, v + dv)
                if j is not None:
                    parent[find(i)] = find(j)
    members: dict[int, list[int]] = {}
    for i in range(len(held)):
        members.setdefault(find(i), []).append(i)
    result: dict[tuple[int, int], bool | None] = {}
    for root, group in members.items():
        image = at(*flip.image(*held[group[0]]))
        assert image is not None, "the flip maps the colour's crosses onto themselves"
        other = find(image)
        if other == root:
            upper = None
        else:
            mine = (sum(2 * held[i][1] for i in group), min(held[i] for i in group))
            theirs = (sum(2 * held[i][1] for i in members[other]), min(held[i] for i in members[other]))
            upper = mine < theirs
        for i in group:
            result[held[i]] = upper
    return result


def solve_mirror(band: PeriodicBand, colour_id: str) -> BandLanes | None:
    """Mirror lanes for ``colour_id`` in the endless band, or ``None`` where the colour's crosses are not the same
    upside down (see :func:`find_flip`) or each of its pieces is its own image.

    The halves are made of pieces (crosses that touch, corners included): of each piece and its image, the upper
    one is in the upper half; a piece that is its own image is cut along the middle line. Each half's lanes are
    worked out by themselves, and the cheaper half is laid with its image (the lane solver need not find equally
    good lanes for two halves that cost the same)."""
    flip = find_flip(band, colour_id)
    if flip is None:
        return None
    period, start = band.period, band.window_start

    pieces = _pieces(band, colour_id, flip)
    if all(piece is None for piece in pieces.values()):
        return None  # every piece is its own image: the halves could only be cut apart along the middle line

    def side(cell: Cell, upper: bool) -> bool:
        """Whether ``cell`` is in the upper half (or the lower); a cross that is its own image is in both."""
        u, v = band.along(cell), band.across(cell)
        piece = pieces[(start + (u - start) % period, v)]
        if piece is not None:
            return piece == upper
        if 2 * v != flip.turn:
            return (2 * v < flip.turn) == upper
        if flip.kind == "mirror":
            return True
        if flip.kind == "glide":
            return ((u - start) % period < period // 2) == upper  # one cross of each pair
        r = (2 * u - flip.centre) % (2 * period)  # a pair's two crosses lie either side of a centre
        return r % period == 0 or (r < period) == upper

    fields = {f.name: getattr(band, f.name) for f in dataclasses.fields(PeriodicBand)}
    found = []
    for upper in (True, False):
        keep = (lambda c, upper=upper: side(c, upper))
        solved = solve_band(_Half(**fields, keep=keep), colour_id)
        if solved is not None:
            whole = _whole(band, flip, solved, keep, colour_id)
            if whole is not None:
                found.append(whole)
    return min(found, key=lambda lanes: (lanes.period_cost * band.period / lanes.period, lanes.lanes), default=None)


def _whole(
    band: PeriodicBand, flip: Flip, solved: BandLanes, done: Callable[[Cell], bool], colour_id: str
) -> BandLanes | None:
    """A half's lanes and their image."""
    start, width = band.window_start, solved.period
    whole = dataclasses.replace(band, period=width, multiples=(1,))
    nodes = band_nodes(whole, colour_id)
    if nodes is None:
        return None
    index = {c: i for i, c in enumerate(nodes)}
    settings = band.window.route_settings
    limit = settings.thread_break_cost
    over_c, under_c = perfect.over_corners(settings.over_diagonal), perfect.under_corners(settings.over_diagonal)
    moves = _Moves(whole, nodes)

    def node(along: int, across: int) -> tuple[int, int]:
        """The node a cell of the endless band is, and the period it is in."""
        k = (along - start) // width
        return index[_cell(band, along - k * width, across)], k

    images: list[LaneCycle] = []
    for cycle in solved.cycles:
        w = cycle.winding
        places = [(band.along(c) + s * width, band.across(c)) for c, s in zip(cycle.cells, cycle.offsets)]
        closing = (places[0][0] + w * width, places[0][1])
        if flip.reverses:
            seen = [flip.image(*p) for p in [closing, *places[:0:-1]]]
            following = flip.image(*places[0])
        else:
            seen = [flip.image(*p) for p in places]
            following = flip.image(*closing)
        turns = (following[0] - seen[0][0]) // width  # the image's next turn starts this many periods on
        kept = [n for n in (node(*p) for p in seen) if not done(nodes[n[0]])]
        if not kept:
            continue
        edges = []
        for t, (i, k) in enumerate(kept):
            j, k2 = kept[t + 1] if t + 1 < len(kept) else (kept[0][0], kept[0][1] + turns)
            shift = k2 - k
            option = moves.options.get((i, j), {}).get(shift)
            if option is None:
                edges.append(LaneEdge(over_c[0], under_c[0], shift, limit, True))
            else:
                edges.append(LaneEdge(option[1], option[2], shift, option[0], False))
        images.append(_rotate(whole, [nodes[i] for i, _ in kept], edges))
    cycles = sorted([*solved.cycles, *images], key=lambda c: (c.cells[0][1], c.cells[0][0]))
    cost = len(nodes) + sum(e.cost for c in cycles for e in c.edges)
    return BandLanes(colour_id, tuple(cycles), cost, len(nodes), width, solved.imbalance, mirrored=flip.kind)


__all__ = ["Flip", "find_flip", "solve_mirror"]
