"""Periodic lanes: an open repeat's copies routed as an endless band (SPEC amendment 17).

An open repeat makes a band that repeats with a period of ``P`` cells along its axis. Its route need not depend on
how many copies there are: it is worked out once, for one period of the band as if it had no end, and laid along
the copies.

**Lanes.** Every full cross is worked whole (its under diagonal, one step, its over diagonal) before the thread
moves on, so what is left to choose is the order of the crosses and the corners each one is entered and left
at. A cross can be entered at either under corner and left at either over corner whatever its neighbours do (the
step inside it is always one orthogonal step), so going from one cross to the next costs the cheapest travel from
an over corner of the first to an under corner of the second, and depends on those two crosses alone.

The crosses of one period are the nodes. Each node's successor is a cross of the band: a node moved ``k``
periods on (``k`` may be negative or 0; a cross is never its own successor). Choosing a successor for every node,
each node used once, at the least total cost is an assignment problem, solved exactly (Hungarian method). The
successors form cycles; a cycle whose shifts add up to ``w`` lays ``|w|`` lanes along the band, each moving one
period on at every turn (backwards when ``w < 0``). A cycle with ``w = 0`` would close on itself in every copy:
it is joined into another cycle, or one of its moves is shifted by a period, whichever costs least, until every
cycle moves along the band (patching).

A move dearer than ``thread_break_cost`` (or longer than ``max_travel_length``) is a thread break, as anywhere
else; its shift is free.

**Pieces.** In a project the lanes are laid along the copies: every turn of a lane whose crosses all lie inside
the copies is kept, consecutive turns are joined, and the run is cut at thread breaks. Each run is a block routed
in advance (:data:`~.blocks.BlockKind.LANE`). The crosses left over at the two ends of the copies, and everything
outside them (the end and corner pieces), are routed by the engine as usual, which joins them to the runs.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from fractions import Fraction

from stitchroute.core.geometry import Corner, Diagonal, Hole
from stitchroute.core.model import Project, RepeatAxis, Segment, SegmentRole
from stitchroute.core.route import BacksideMove

from . import perfect
from .blocks import Block, BlockKind, BlockPorts, Entry
from .travel import TravelGrid

Cell = tuple[int, int]

#: Above this many full crosses of one colour in a period, no lanes are made (the assignment is cubic).
MAX_LANE_CROSSES = 220


@dataclass(frozen=True, slots=True)
class PeriodicBand:
    """Where an open repeat's copies lie in a project, and an endless sample of them.

    ``axis`` is the repeat's direction and ``period`` its period in cells. The copies take the cells ``[lo, hi)``
    along the axis. ``cross`` lists the ``[first, stop)`` ranges across the axis that belong to the band: all of
    them for a bar; for the sides of a frame, those outside the other direction's copies. ``window`` is the same
    pattern with more copies, in the same coordinates, so that the period solved, from ``window_start``, has
    :func:`reach` periods of copies on both sides. ``multiples`` are the multiples of the period the window is long
    enough to be solved with (see :func:`margin`).
    """

    axis: RepeatAxis
    period: int
    lo: int
    hi: int
    cross: tuple[tuple[int, int], ...]
    window: Project
    window_start: int
    multiples: tuple[int, ...] = (1,)
    #: The band is a side of a frame: a strip with an odd number of lanes should go round it clockwise (along the
    #: top to the right, down the right side, along the bottom to the left, up the left side).
    frame: bool = False
    #: A flipped repeat: where one of its mirror lines lies along the axis, in half cells (the others every
    #: ``period`` half cells from it, so two in a period); ``None`` for a clean repeat.
    mirror: int | None = None

    @property
    def step(self) -> Cell:
        return (self.period, 0) if self.axis is RepeatAxis.ACROSS else (0, self.period)

    def along(self, cell: Cell) -> int:
        return cell[0] if self.axis is RepeatAxis.ACROSS else cell[1]

    def across(self, cell: Cell) -> int:
        return cell[1] if self.axis is RepeatAxis.ACROSS else cell[0]

    def in_band(self, cell: Cell) -> bool:
        return any(a <= self.across(cell) < b for a, b in self.cross)

    def shifted(self, cell: Cell, k: int) -> Cell:
        dx, dy = self.step
        return (cell[0] + k * dx, cell[1] + k * dy)


def reach(period: int, thread_break_cost: int) -> int:
    """How many periods a move between two crosses can span: travel dearer than a thread break is not made."""
    return (thread_break_cost + 2) // period + 1


def margin(period: int, thread_break_cost: int, multiples: Sequence[int]) -> int:
    """Periods of copies a window needs on each side of the period it is solved from, for every multiple."""
    return max((reach(q * period, thread_break_cost) + 1) * q + q for q in multiples)


@dataclass(frozen=True, slots=True)
class LaneEdge:
    """The move from one node of a lane to the next."""

    exit: Corner  # the over corner the first cross is left at
    entry: Corner  # the under corner the next cross is entered at
    shift: int  # periods from the first cross's copy to the next one's
    cost: int  # the move's effective cost (``thread_break_cost`` for a break)
    brk: bool  # a thread break
    #: The travel itself, from the cross where the cycle's cells and offsets put it (moved on with the cross in
    #: every copy); ``None``: the cheapest travel, found when the lane is laid.
    path: tuple[Hole, ...] | None = None


@dataclass(frozen=True, slots=True)
class LaneCycle:
    """One cycle of successors: ``edges[j]`` leads from ``cells[j]`` to the next node (the last to the first)."""

    cells: tuple[Cell, ...]
    edges: tuple[LaneEdge, ...]

    @property
    def winding(self) -> int:
        return sum(e.shift for e in self.edges)

    @property
    def offsets(self) -> tuple[int, ...]:
        """The period each node is in, counted from the first node's, along one turn."""
        out = [0]
        for e in self.edges[:-1]:
            out.append(out[-1] + e.shift)
        return tuple(out)


@dataclass(frozen=True, slots=True)
class BandLanes:
    """The lanes of one colour in an endless band, and their cost per period."""

    colour_id: str
    cycles: tuple[LaneCycle, ...]
    #: Per period: one step inside every cross plus every move between crosses (a break counts thread_break_cost).
    period_cost: int
    crosses: int
    #: The period solved, in cells: the band's, or a multiple of it (see :func:`solve_band`).
    period: int
    #: Lanes that cannot be joined out and back, over every strip of the band (see :meth:`_State.imbalance`).
    imbalance: int = 0
    #: Unit chains (:mod:`.chains`): each cycle is one unit's path, its last move the join to the next unit.
    chained: bool = False
    #: In unit chains: back steps of one unit (its join included) that lie on another back step of the band.
    doubled: int = 0
    #: In unit chains: joins that lie on another back step (none, wherever a join could be found that does not).
    joins_doubled: int = 0
    #: Mirror lanes (:mod:`.mirror`): how the lower half's lanes are the upper half's image ("mirror", "glide" or
    #: "half turn"); empty for lanes worked out for the whole band.
    mirrored: str = ""

    @property
    def lanes(self) -> int:
        return sum(abs(c.winding) for c in self.cycles)

    @property
    def breaks(self) -> int:
        return sum(e.brk for c in self.cycles for e in c.edges)



# -- the assignment ------------------------------------------------------------------------------------------------


def assignment(cost: Sequence[Sequence[int]]) -> list[int]:
    """A least-cost perfect assignment of rows to columns of a square matrix (Hungarian method, O(n^3)).

    Deterministic: the same matrix always gives the same answer.
    """
    n = len(cost)
    if n == 0:
        return []
    big = sum(max(row) for row in cost) + 1
    u = [0] * (n + 1)
    v = [0] * (n + 1)
    p = [0] * (n + 1)
    way = [0] * (n + 1)
    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv = [big] * (n + 1)
        used = [False] * (n + 1)
        while True:
            used[j0] = True
            i0 = p[j0]
            row = cost[i0 - 1]
            ui0 = u[i0]
            delta = big
            j1 = 0
            for j in range(1, n + 1):
                if not used[j]:
                    cur = row[j - 1] - ui0 - v[j]
                    if cur < minv[j]:
                        minv[j] = cur
                        way[j] = j0
                    if minv[j] < delta:
                        delta = minv[j]
                        j1 = j
            for j in range(n + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break
    answer = [0] * n
    for j in range(1, n + 1):
        answer[p[j] - 1] = j - 1
    return answer


# -- solving one band --------------------------------------------------------------------------------------------


class _Moves:
    """Every move between two nodes that is not a thread break, by node pair and shift: (cost, exit, entry)."""

    def __init__(self, band: PeriodicBand, nodes: list[Cell]) -> None:
        window = band.window
        settings = window.route_settings
        over = settings.over_diagonal
        limit = settings.thread_break_cost
        k_max = reach(band.period, limit)
        entries: dict[Hole, list[tuple[int, int, Corner]]] = {}
        for j, d in enumerate(nodes):
            for k in range(-k_max, k_max + 1):
                cell = band.shifted(d, k)
                for corner in perfect.under_corners(over):
                    entries.setdefault(corner.hole(*cell), []).append((j, k, corner))
        grid = TravelGrid.for_project(window)
        self.options: dict[tuple[int, int], dict[int, tuple[int, Corner, Corner]]] = {}
        for i, c in enumerate(nodes):
            for corner in perfect.over_corners(over):
                search = grid.search((corner.hole(*c),), limit)
                for hole in search.reached():
                    for j, k, entry in entries.get(hole, ()):
                        if j == i and k == 0:
                            continue  # a cross is not its own successor
                        cost, length = search.cost(hole), search.length(hole)
                        assert cost is not None and length is not None
                        if settings.breaks_thread(cost, length):
                            continue
                        by_shift = self.options.setdefault((i, j), {})
                        candidate = (cost, corner, entry)
                        old = by_shift.get(k)
                        if old is None or (cost, corner.value, entry.value) < (old[0], old[1].value, old[2].value):
                            by_shift[k] = candidate
        self.limit = limit
        self.band = band
        self.nodes = nodes
        self._shifts: dict[tuple[int, int], list[tuple[int, int]]] = {}

    def shifts(self, i: int, j: int) -> list[tuple[int, int]]:
        """(cost, shift) of the moves from node ``i`` to node ``j``, cheapest first, then the smallest shift."""
        found = self._shifts.get((i, j))
        if found is None:
            found = sorted(
                ((c, k) for k, (c, _, _) in self.options.get((i, j), {}).items()),
                key=lambda t: (t[0], abs(t[1]), -t[1]),
            )
            self._shifts[(i, j)] = found
        return found

    def edge(self, i: int, j: int, shift: int | None, over: tuple[Corner, Corner], under: tuple[Corner, Corner]) -> LaneEdge:
        """The edge ``i`` to ``j`` with the given shift, or a thread break (``shift`` ``None``: set later)."""
        if shift is None:
            return LaneEdge(over[0], under[0], 0, self.limit, True)
        cost, exit_, entry = self.options[(i, j)][shift]
        return LaneEdge(exit_, entry, shift, cost, False)


def _cycles(successor: list[int]) -> list[list[int]]:
    seen = [False] * len(successor)
    cycles = []
    for start in range(len(successor)):
        if seen[start]:
            continue
        cycle = []
        i = start
        while not seen[i]:
            seen[i] = True
            cycle.append(i)
            i = successor[i]
        cycles.append(cycle)
    return cycles


def solve_band(band: PeriodicBand, colour_id: str) -> BandLanes | None:
    """The lanes of ``colour_id``'s full crosses in the endless band, or ``None`` if it has none in the band.

    The band is solved with each of its ``multiples`` of the period; the cheapest lanes per cell of band are kept,
    then the best balanced (a row of crosses needs two periods to have a lane out and a lane back), then those of
    the shortest period (whose turns fit more often into few copies), then those with the fewest lanes.
    """
    best: tuple | None = None
    for q in band.multiples:
        solved = _solve(band if q == 1 else dataclasses.replace(band, period=q * band.period, multiples=(1,)), colour_id)
        if solved is None:
            if q == 1:
                return None
            continue
        key = (Fraction(solved.period_cost, q), solved.imbalance, q, solved.lanes)
        if best is None or key < best[0]:
            best = (key, solved)
    return None if best is None else best[1]


def band_nodes(band: PeriodicBand, colour_id: str) -> list[Cell] | None:
    """The full crosses of ``colour_id`` in the period solved, row by row, or ``None`` if there are none (or more
    than :data:`MAX_LANE_CROSSES`)."""
    window = band.window
    start = band.window_start
    nodes = sorted(
        (
            c.position
            for c in window.cells
            if c.colour_id == colour_id
            and start <= band.along(c.position) < start + band.period
            and band.in_band(c.position)
        ),
        key=lambda c: (c[1], c[0]),
    )
    if not nodes or len(nodes) > MAX_LANE_CROSSES:
        return None
    k_max = reach(band.period, window.route_settings.thread_break_cost)
    for c in nodes:
        for k in (-k_max - 1, k_max + 1):
            other = window.cell_at(*band.shifted(c, k))
            if other is None or other.colour_id != colour_id:
                raise ValueError(f"the band's window is not periodic around {c} (period {band.period}): a bug")
    return nodes


def clockwise(band: PeriodicBand, members: Sequence[Cell]) -> int:
    """Which way along the band a strip of these crosses goes round a frame clockwise (``+1`` or ``-1``: along
    the top to the right, down the right side, along the bottom to the left, up the left side); ``0`` for a bar."""
    if not band.frame:
        return 0
    middle = sum(band.across(c) for c in members) / len(members)
    if band.axis is RepeatAxis.ACROSS:
        return 1 if middle < band.window.height / 2 else -1
    return 1 if middle >= band.window.width / 2 else -1


def _solve(band: PeriodicBand, colour_id: str) -> BandLanes | None:
    window = band.window
    settings = window.route_settings
    over = settings.over_diagonal
    over_c, under_c = perfect.over_corners(over), perfect.under_corners(over)
    nodes = band_nodes(band, colour_id)
    if nodes is None:
        return None
    moves = _Moves(band, nodes)
    limit = settings.thread_break_cost
    n = len(nodes)

    # Exact assignment on doubled costs, a thread break one dearer than a move of the same cost.
    matrix = []
    for i in range(n):
        row = []
        for j in range(n):
            shifts = moves.shifts(i, j)
            row.append(2 * shifts[0][0] if shifts else 2 * limit + 1)
        matrix.append(row)
    successor = assignment(matrix)
    edges: dict[int, LaneEdge] = {}
    for i, j in enumerate(successor):
        shifts = moves.shifts(i, j)
        edges[i] = moves.edge(i, j, shifts[0][1] if shifts else None, over_c, under_c)

    state = _State(successor, edges, moves, limit, over_c, under_c)
    state.patch()
    state.improve()
    imbalance = state.imbalance()

    cycles_out = []
    for cycle in _cycles(successor):
        cycle_edges = [edges[i] for i in cycle]
        if any(e.brk for e in cycle_edges):
            # A thread break's shift is free: the cycle moves one period on at its first break.
            rest = sum(e.shift for e in cycle_edges if not e.brk)
            first_break = next(m for m, e in enumerate(cycle_edges) if e.brk)
            cycle_edges[first_break] = LaneEdge(
                cycle_edges[first_break].exit, cycle_edges[first_break].entry, 1 - rest, limit, True
            )
        cycles_out.append(_rotate(band, [nodes[i] for i in cycle], cycle_edges))
    cycles_out.sort(key=lambda c: (c.cells[0][1], c.cells[0][0]))
    cost = n + sum(e.cost for c in cycles_out for e in c.edges)
    return BandLanes(colour_id, tuple(cycles_out), cost, n, band.period, imbalance)


#: Limit on passes of local improvement after patching (each pass must improve).
MAX_IMPROVEMENT_PASSES = 50
#: Up to this many nodes, patching also tries rotations and local search exchanges with every node.
WIDE_SEARCH_NODES = 80

Change = tuple[int, int, "int | None"]  # (node, its new successor, the move's shift or None for a thread break)


class _State:
    """The successors and their moves, changed in place by patching and local search.

    A change gives some nodes new successors, keeping a permutation: a node's move to the same successor with
    another shift; two nodes exchanging successors; three nodes rotating them (``a`` takes ``b``'s, ``b`` takes
    ``c``'s, ``c`` takes ``a``'s), which also moves one node to between two others.
    """

    def __init__(
        self,
        successor: list[int],
        edges: dict[int, LaneEdge],
        moves: _Moves,
        limit: int,
        over_c: tuple[Corner, Corner],
        under_c: tuple[Corner, Corner],
    ) -> None:
        self.successor = successor
        self.edges = edges
        self.moves = moves
        self.limit = limit
        self.over_c, self.under_c = over_c, under_c
        n = len(successor)
        #: :meth:`options` as found, without thread breaks and with them.
        self._options: tuple[list[list[tuple[tuple[int, int | None], ...] | None]], ...] = (
            [[None] * n for _ in range(n)],
            [[None] * n for _ in range(n)],
        )
        #: Few nodes: patching also tries three-node rotations, and local search exchanges with every node, not
        #: only with those a cheap move reaches.
        self.wide = n <= WIDE_SEARCH_NODES
        self.near: list[list[int]] = [[] for _ in range(n)]
        for i, j in sorted(moves.options):
            self.near[i].append(j)
        parent = list(range(n))

        def root(i: int) -> int:
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        for i, j in moves.options:
            parent[root(i)] = root(j)
        #: The strip each node is in (a root node's index), and for each strip the direction clockwise goes along
        #: the band: 0 where that does not matter.
        self.strip = [root(i) for i in range(n)]
        self.clockwise: dict[int, int] = {}
        for i in range(n):
            strip = self.strip[i]
            if strip not in self.clockwise:
                self.clockwise[strip] = clockwise(moves.band, [moves.nodes[k] for k in range(n) if self.strip[k] == strip])

    # -- evaluation

    def windings(self) -> list[int | None]:
        """Each cycle's winding (``None`` if a thread break makes it free)."""
        out = []
        for cycle in _cycles(self.successor):
            if any(self.edges[i].brk for i in cycle):
                out.append(None)
            else:
                out.append(sum(self.edges[i].shift for i in cycle))
        return out

    def zero_cycles(self) -> list[list[int]]:
        return [
            c for c in _cycles(self.successor)
            if not any(self.edges[i].brk for i in c) and sum(self.edges[i].shift for i in c) == 0
        ]

    def lanes(self) -> int | None:
        """How many lanes the successors lay, or ``None`` if a cycle closes on itself."""
        total = 0
        for w in self.windings():
            if w == 0:
                return None
            total += 1 if w is None else abs(w)
        return total

    def imbalance(self) -> int:
        """Lanes that cannot be joined end to end, out and back, within the strip they lie in.

        A strip is a part of the band whose crosses moves can join (the top and the bottom of a frame are two).
        Lanes are joined at the strip's ends, so one more lane one way than the other is as good as it gets; each
        lane beyond that needs a thread of its own, or a long way back. In a frame, a strip with an odd number of
        lanes should go round clockwise; one going the other way counts 2.
        """
        net: dict[int, int] = {}
        lanes: dict[int, int] = {}
        for cycle in _cycles(self.successor):
            if any(self.edges[i].brk for i in cycle):
                continue
            w = sum(self.edges[i].shift for i in cycle)
            strip = self.strip[cycle[0]]
            net[strip] = net.get(strip, 0) + w
            lanes[strip] = lanes.get(strip, 0) + abs(w)
        total = 0
        for strip, w in net.items():
            if lanes[strip] % 2 == 1 and self.clockwise[strip]:
                total += abs(w - self.clockwise[strip])
            else:
                total += max(0, abs(w) - 1)
        return total

    def shape(self) -> tuple[int, int] | None:
        """(imbalance, lanes), or ``None`` if a cycle closes on itself."""
        lanes = self.lanes()
        if lanes is None:
            return None
        return (self.imbalance(), lanes)

    def options(self, i: int, j: int, breaks: bool) -> tuple[tuple[int, int | None], ...]:
        """(cost, shift) of the two cheapest moves from ``i`` to ``j``, and with ``breaks`` (or if there is none) a
        thread break (shift ``None``)."""
        row = self._options[breaks][i]
        found = row[j]
        if found is None:
            moves: list[tuple[int, int | None]] = list(self.moves.shifts(i, j)[:2])
            found = row[j] = tuple(moves + [(self.limit, None)] if breaks or not moves else moves)
        return found

    def delta(self, changes: list[Change]) -> int:
        return sum(
            (self.limit if k is None else self.moves.options[(i, j)][k][0]) - self.edges[i].cost for i, j, k in changes
        )

    def apply(self, changes: list[Change]) -> list[tuple[int, int, LaneEdge]]:
        saved = [(i, self.successor[i], self.edges[i]) for i, _, _ in changes]
        for i, j, k in changes:
            self.successor[i] = j
            self.edges[i] = self.moves.edge(i, j, k, self.over_c, self.under_c)
        return saved

    def revert(self, saved: list[tuple[int, int, LaneEdge]]) -> None:
        for i, j, e in saved:
            self.successor[i] = j
            self.edges[i] = e

    # -- candidate changes

    def predecessors(self) -> list[int]:
        pred = [0] * len(self.successor)
        for i, j in enumerate(self.successor):
            pred[j] = i
        return pred

    def candidates(
        self,
        a: int,
        everyone: bool,
        rotations: bool = True,
        pred: list[int] | None = None,
        ceiling: list[int | None] | None = None,
    ) -> Iterator[tuple[int, list[Change]]]:
        """Changes that give node ``a`` another move, each with its change in cost (see :meth:`delta`): with
        ``everyone``, exchanges with every node, not only near; with ``rotations``, three-node rotations too.
        ``pred``: each node's predecessor, if known. ``ceiling``: changes dearer than ``ceiling[0]`` are left out
        (read as each change is made, so it may come down meanwhile; ``None``: none left out)."""
        n = len(self.successor)
        s = self.successor
        edges = self.edges
        options = self.options
        if pred is None:
            pred = self.predecessors()
        top = ceiling if ceiling is not None else [None]
        edge_a = edges[a]
        cost_a = edge_a.cost
        for c, k in options(a, s[a], True):
            if k is None and edge_a.brk:
                continue
            if k is not None and not edge_a.brk and k == edge_a.shift:
                continue
            if top[0] is None or c - cost_a <= top[0]:
                yield c - cost_a, [(a, s[a], k)]
        partners = range(n) if everyone else [pred[j] for j in self.near[a]]
        for b in partners:
            if b == a:
                continue
            first, second = options(a, s[b], everyone), options(b, s[a], True)
            base = -cost_a - edges[b].cost
            if top[0] is not None and first[0][0] + second[0][0] + base > top[0]:
                continue  # the cheapest options first: none of these changes is cheap enough
            for c1, k1 in first:
                for c2, k2 in second:
                    delta = c1 + c2 + base
                    if top[0] is None or delta <= top[0]:
                        yield delta, [(a, s[b], k1), (b, s[a], k2)]
        if not rotations:
            return
        for j1 in self.near[a]:
            b = pred[j1]
            if b == a:
                continue
            cost_b = edges[b].cost
            for j2 in self.near[b]:
                c = pred[j2]
                if c in (a, b):
                    continue
                base = -cost_a - cost_b - edges[c].cost
                for c1, k1 in options(a, j1, False):
                    for c2, k2 in options(b, j2, False):
                        for c3, k3 in options(c, s[a], True):
                            delta = c1 + c2 + c3 + base
                            if top[0] is None or delta <= top[0]:
                                yield delta, [(a, j1, k1), (b, j2, k2), (c, s[a], k3)]

    def reversals(self) -> list[list[Change]]:
        """For each cycle without a thread break, the change that works it the other way: each node's successor
        becomes its predecessor, a move back by as many periods, wherever such a move exists."""
        out: list[list[Change]] = []
        for cycle in _cycles(self.successor):
            if len(cycle) < 1 or any(self.edges[i].brk for i in cycle):
                continue
            changes: list[Change] = []
            for q, i in enumerate(cycle):
                before = cycle[q - 1]
                k = -self.edges[before].shift
                if k not in self.moves.options.get((i, before), {}):
                    break
                changes.append((i, before, k))
            else:
                out.append(changes)
        return out

    # -- patching and improving

    def patch(self) -> None:
        """Until no cycle closes on itself: the cheapest change that leaves fewer such cycles."""
        successor, edges = self.successor, self.edges
        while True:
            cycles = _cycles(successor)
            closed = [not any(edges[i].brk for i in c) and sum(edges[i].shift for i in c) == 0 for c in cycles]
            zero = [c for c, z in zip(cycles, closed) if z]
            if not zero:
                return
            cycle_of = [0] * len(successor)
            for number, c in enumerate(cycles):
                for i in c:
                    cycle_of[i] = number

            def left_after() -> int:
                """Cycles closing on themselves once ``changes`` are applied: only those through the nodes changed,
                or the nodes they now lead to, are new."""
                touched = {cycle_of[i] for i, _, _ in changes} | {cycle_of[j] for _, j, _ in changes}
                count = len(zero) - sum(closed[number] for number in touched)
                seen: set[int] = set()
                for number in touched:
                    for start in cycles[number]:
                        if start in seen:
                            continue
                        i, brk, winding = start, False, 0
                        while i not in seen:
                            seen.add(i)
                            brk = brk or edges[i].brk
                            winding += edges[i].shift
                            i = successor[i]
                        count += not brk and winding == 0
                return count

            pred = self.predecessors()
            best: tuple | None = None
            ceiling: list[int | None] = [None]
            for cycle in zero:
                for a in cycle:
                    for delta, changes in self.candidates(a, True, self.wide, pred, ceiling):
                        saved = self.apply(changes)
                        left = left_after()
                        self.revert(saved)
                        if left < len(zero):
                            key = (delta, left, len(changes), [(i, j, 10**9 if k is None else k) for i, j, k in changes])
                            if best is None or key < best[0]:
                                best = (key, changes)
                                ceiling[0] = delta
            assert best is not None  # a thread break in place of any move always works
            self.apply(best[1])

    def improve(self) -> None:
        """Local search: any change that lowers the cost per period, or keeps it and balances the lanes better or
        lays fewer of them."""
        shape = self.shape()
        assert shape is not None
        for _ in range(MAX_IMPROVEMENT_PASSES):
            improved = False
            for a in range(-1, len(self.successor)):
                if a < 0:
                    found: Iterable[tuple[int, list[Change]]] = [(self.delta(c), c) for c in self.reversals()]
                else:
                    found = self.candidates(a, self.wide, ceiling=[0])
                for delta, changes in found:
                    if delta > 0:
                        continue
                    saved = self.apply(changes)
                    new_shape = self.shape()
                    if new_shape is not None and (delta < 0 or new_shape < shape):
                        shape = new_shape
                        improved = True
                        break
                    self.revert(saved)
            if not improved:
                return


def _rotate(band: PeriodicBand, cells: list[Cell], edges: list[LaneEdge]) -> LaneCycle:
    """The cycle started where one turn is shortest along the band (after a thread break, if it has one)."""
    m = len(cells)
    best = None
    for r in range(m):
        if edges[(r - 1) % m].brk is False and any(e.brk for e in edges):
            continue
        order = list(range(r, m)) + list(range(r))
        pos, offset = [], 0
        for q, j in enumerate(order):
            pos.append(band.along(cells[j]) + offset * band.period)
            offset += edges[j].shift
        key = (max(pos) - min(pos), band.along(cells[order[0]]), band.across(cells[order[0]]))
        if best is None or key < best[0]:
            best = (key, order)
    assert best is not None
    order = best[1]
    return LaneCycle(tuple(cells[j] for j in order), tuple(edges[j] for j in order))


# -- laying the lanes along a project's copies ------------------------------------------------------------------------


def lane_pieces(
    band: PeriodicBand, lanes: BandLanes, project: Project, grid: TravelGrid
) -> tuple[list[BlockPorts], frozenset[Cell]]:
    """The runs of the lanes inside the project's copies, as blocks routed in advance, and the cells they cover."""
    over = project.route_settings.over_diagonal
    limit = project.route_settings.thread_break_cost
    period = lanes.period
    band = dataclasses.replace(band, period=period)
    pieces: list[BlockPorts] = []
    covered: set[Cell] = set()
    for cycle in lanes.cycles:
        m = len(cycle.cells)
        offsets = cycle.offsets
        w = cycle.winding
        if w == 0:
            continue
        lows = [band.along(c) + s * period for c, s in zip(cycle.cells, offsets)]
        first = max(-((lo - band.lo) // period) for lo in lows)  # ceil((band.lo - lo) / period)
        last = min((band.hi - 1 - lo) // period for lo in lows)
        if first > last:
            continue
        for residue in range(abs(w)):
            turns = [i for i in range(first, last + 1) if (i - first - residue) % abs(w) == 0]
            if w < 0:
                turns.reverse()
            nodes = [(j, i) for i in turns for j in range(m)]
            run: list[tuple[int, int]] = []
            for q, (j, i) in enumerate(nodes):
                run.append((j, i))
                last_node = q == len(nodes) - 1
                if last_node or cycle.edges[j].brk:
                    cells = [band.shifted(cycle.cells[j2], offsets[j2] + i2) for j2, i2 in run]
                    found = [project.cell_at(*c) for c in cells]
                    if any(f is None or f.colour_id != lanes.colour_id for f in found):
                        raise ValueError(f"the copies of the band do not match its window near {cells[0]}: a bug")
                    pieces.append(_piece(band, cycle, run, offsets, lanes.colour_id, grid, over, limit))
                    covered.update(cells)
                    run = []
    return pieces, frozenset(covered)


def _piece(
    band: PeriodicBand,
    cycle: LaneCycle,
    run: list[tuple[int, int]],
    offsets: tuple[int, ...],
    colour_id: str,
    grid: TravelGrid,
    over: Diagonal,
    limit: int,
) -> BlockPorts:
    """One run of a lane as a block (see :func:`run_block`)."""
    m = len(cycle.cells)
    dx, dy = band.step
    cells = [band.shifted(cycle.cells[j], offsets[j] + i) for j, i in run]
    entries = [cycle.edges[(j - 1) % m].entry for j, _ in run]
    exits = [cycle.edges[j].exit for j, _ in run]
    paths: list[tuple[Hole, ...] | None] = []
    for j, i in run[:-1]:
        kept = cycle.edges[j].path
        turns = offsets[j] + i
        paths.append(None if kept is None else tuple(Hole(h.x + turns * dx, h.y + turns * dy) for h in kept))
    after_break = cycle.edges[(run[0][0] - 1) % m].brk
    before_break = cycle.edges[run[-1][0]].brk
    return run_block(cells, entries, exits, paths, colour_id, grid, over, limit, not after_break, not before_break)


def run_block(
    cells: Sequence[Cell],
    entries: Sequence[Corner],
    exits: Sequence[Corner],
    paths: Sequence[tuple[Hole, ...] | None],
    colour_id: str,
    grid: TravelGrid,
    over: Diagonal,
    limit: int,
    keep_entry: bool,
    keep_exit: bool,
) -> BlockPorts:
    """A run of full crosses, each worked whole, as a block routed in advance: ``cells[q]`` entered at
    ``entries[q]`` and left at ``exits[q]``, ``paths[q]`` the travel to the next one (``None``: the cheapest).

    The first cross may be entered at either under corner and the last left at either over corner, as nothing in
    the run decides them; the run's own corners are preferred where ``keep_entry`` and ``keep_exit`` say so (where
    the run goes on from or to another run of the same kind)."""

    def worked(first: Corner, last: Corner) -> tuple[Segment | BacksideMove, ...]:
        items: list[Segment | BacksideMove] = []
        previous_exit: Hole | None = None
        for q, cell in enumerate(cells):
            entry = first if q == 0 else entries[q]
            exit_ = last if q == len(cells) - 1 else exits[q]
            under = perfect.Stitch(cell, SegmentRole.UNDER, entry, perfect.other_corner(entry))
            over_stitch = perfect.Stitch(cell, SegmentRole.OVER, perfect.other_corner(exit_), exit_)
            if previous_exit is not None:
                path = paths[q - 1]
                if path is not None:
                    assert path[0] == previous_exit and path[-1] == under.start_hole
                else:
                    path = grid.best_travel(previous_exit, under.start_hole, limit) or grid.best_travel(
                        previous_exit, under.start_hole, None
                    )
                assert path is not None
                items.append(grid.move(path))
            items.append(perfect.stitch_segment(under, colour_id, over))
            items.append(grid.move((under.end_hole, over_stitch.start_hole)))
            items.append(perfect.stitch_segment(over_stitch, colour_id, over))
            previous_exit = over_stitch.end_hole
        return tuple(items)

    block = Block(f"lane-{cells[0][0]}-{cells[0][1]}", BlockKind.LANE, colour_id, tuple(cells))
    head, tail = cells[0], cells[-1]
    exit_holes = tuple(sorted(c.hole(*tail) for c in perfect.over_corners(over)))
    preferred_exit = exits[-1].hole(*tail) if keep_exit else exit_holes[0]
    ways: dict[tuple[Hole, Hole], tuple[Segment | BacksideMove, ...]] = {}
    found: list[Entry] = []
    for first in perfect.under_corners(over):
        hole = first.hole(*head)
        found.append(Entry(hole, first.value, (first.value,), exit_holes, preferred_exit))
        for last in perfect.over_corners(over):
            ways[(hole, last.hole(*tail))] = worked(first, last)
    ordered = tuple(sorted(found, key=lambda e: e.key))
    lane_entry = entries[0].hole(*head) if keep_entry else ordered[0].hole
    preferred = next(e for e in ordered if e.hole == lane_entry)
    return BlockPorts(block, over, ordered, {h: preferred for h in exit_holes}, preferred=preferred, worked=ways)


__all__ = [
    "MAX_IMPROVEMENT_PASSES",
    "MAX_LANE_CROSSES",
    "BandLanes",
    "LaneCycle",
    "LaneEdge",
    "PeriodicBand",
    "assignment",
    "lane_pieces",
    "margin",
    "reach",
    "run_block",
    "solve_band",
]
