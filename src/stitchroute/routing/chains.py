"""Unit chains: an open repeat's copies stitched unit by unit (SPEC amendment 18).

A unit is one period of the band (or two, see below). For each colour, the crosses of one unit are worked as one
path, from a start to an end, and every unit is worked the same way, moved on by a period: each unit's end is joined
to the next unit's start, so the band can be stitched for as long as wanted, one unit after another. A part of the
band whose crosses moves cannot join (the top and the bottom of a frame, say) is a strip with a chain of its own.

**The ring.** As in :mod:`.periodic`, every full cross is worked whole, so a move from one cross to the next costs
the cheapest travel from an over corner of the first to an under corner of the second (a move dearer than a thread
break is a thread break). A unit's path and the join after it make a ring of moves, one turn of which reaches the
same cross a period on: its cost is the moves' cost. Rings are found by local search (a nearest-neighbour path from
the crosses first along the band, improved by moving runs of up to three crosses either way round, by reversing
parts of it, and by closing it where the join is cheapest), for several boundaries between units (where the strip
is thinnest) and for a bar both ways along it; round a frame a strip goes clockwise. Where the lanes of
:mod:`.periodic` lay a strip as one lane going a way it may go, that lane is a ring too.

**The join.** Every move of a ring comes round once a unit, so any of them can be the one between units. The join
taken is a move none of whose back steps lies on any other back step of the band (in that unit, the units before and
after it, or further), the step inside a cross included; of those, preferably one step across the band (the next unit
starting one row off the end of the last), then the cheapest. Where no move is such, the move whose travel can be
found again keeping off every other back step, with the corners at its ends chosen anew, at the least extra cost is
the join; only if none can be is the join the move doubling the fewest back steps, and counted.

**Two periods.** The band is solved with each of its ``multiples`` of the period. Which unit lays the stitched
copies best also depends on how many whole units fit into them, so :func:`chain_options` gives both and the engine
routes the colour with each, keeping the cheaper.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from fractions import Fraction

from stitchroute.core.geometry import Corner, Hole, HolePair

from . import perfect
from .periodic import BandLanes, LaneCycle, LaneEdge, PeriodicBand, _Moves, band_nodes, clockwise, reach
from .periodic import _solve as solve_lanes
from .travel import TravelGrid

Cell = tuple[int, int]

#: Boundaries between units tried for each strip and direction (those where the strip is thinnest).
MAX_CUTS = 4
#: Nearest-neighbour paths started from this many of the crosses first along the band.
MAX_STARTS = 4
#: Of every boundary, direction and start, this many of the cheapest first paths are improved.
MAX_IMPROVED = 3
#: Longest run of crosses moved elsewhere in the path at once.
MAX_SEGMENT = 3
#: Longest part of the path reversed at once.
MAX_REVERSAL = 24
#: Limit on rounds of improvement (each must improve).
MAX_ROUNDS = 40


@dataclass(frozen=True, slots=True)
class _Plan:
    """A unit's path: nodes (indices into the band's nodes) in order, each moved on ``rep`` periods so that the
    unit lies between two boundaries; the join leads ``d`` periods on."""

    order: tuple[int, ...]
    rep: dict[int, int]
    d: int
    cost: int
    cut: int


def solve_chain(band: PeriodicBand, colour_id: str) -> BandLanes | None:
    """The unit chains of ``colour_id``'s full crosses in the endless band, one for each strip, or ``None`` if it
    has none in the band (or too many in a period).

    A unit is the period, or one of the band's ``multiples`` of it where that costs less for each period (a unit of
    two periods may join more cheaply); then come the fewest joins that double a back step, the shorter unit, and
    the fewest doubled back steps.
    """
    found = chain_options(band, colour_id)
    return found[0] if found else None


def chain_options(band: PeriodicBand, colour_id: str) -> list[BandLanes]:
    """The unit chains with each unit length the band allows (see :func:`solve_chain`), best first; none if the
    colour has no full crosses in the band. Which lays a stretched pattern best also depends on how many whole
    units fit into its copies, and on where its units join, so the engine routes the colour with each: for each
    unit length, the chain joined one row off where it can be, then, if it differs, the chain joined at its
    cheapest move (amendment 20)."""
    found = []
    for q in band.multiples:
        solved = _solve(band if q == 1 else dataclasses.replace(band, period=q * band.period, multiples=(1,)), colour_id)
        if solved is None:
            if q == 1:
                return []
            continue
        for join, chain in enumerate(solved):
            key = (Fraction(chain.period_cost, q), chain.joins_doubled, q, Fraction(chain.doubled, q), join)
            found.append((key, chain))
    return [solved for _, solved in sorted(found, key=lambda f: f[0])]


def _solve(band: PeriodicBand, colour_id: str) -> tuple[BandLanes, ...] | None:
    """The unit chains with each unit's join one row off where it can be, then with the join at its cheapest move;
    the second only if it differs."""
    nodes = band_nodes(band, colour_id)
    if nodes is None:
        return None
    settings = band.window.route_settings
    limit = settings.thread_break_cost
    corners = perfect.over_corners(settings.over_diagonal), perfect.under_corners(settings.over_diagonal)
    moves = _Moves(band, nodes)
    grid = TravelGrid.for_project(band.window)
    lanes = solve_lanes(band, colour_id)
    found: list[BandLanes] = []
    strips = []
    for strip in _strips(moves, len(nodes)):
        turn = clockwise(band, [nodes[i] for i in strip])
        directions = (turn,) if turn else (1, -1)
        candidates = _plans(band, moves, nodes, strip, directions, limit)
        candidates.extend(_lane_rings(lanes, nodes, strip, directions))
        strips.append(candidates)
    for row_off in (True, False):
        cycles: list[LaneCycle] = []
        total = len(nodes)
        doubled = joins_doubled = 0
        for candidates in strips:
            best = None
            for rank, plan in enumerate(candidates):
                laid = _lay(band, moves, grid, nodes, plan, limit, corners, row_off)
                key = (laid.cost, laid.join_doubles, laid.doubled, rank)
                if best is None or key < best[0]:
                    best = (key, laid)
            assert best is not None
            laid = best[1]
            cycles.append(laid.cycle)
            total += laid.cost
            doubled += laid.doubled
            joins_doubled += laid.join_doubles
        cycles.sort(key=lambda c: (c.cells[0][1], c.cells[0][0]))
        chain = BandLanes(
            colour_id, tuple(cycles), total, len(nodes), band.period, 0,
            chained=True, doubled=doubled, joins_doubled=joins_doubled,
        )
        if chain not in found:
            found.append(chain)
    return tuple(found)


def _lane_rings(lanes: BandLanes | None, nodes: list[Cell], strip: list[int], directions: Sequence[int]) -> list[_Plan]:
    """The strip's lane, if the lanes (:mod:`.periodic`) lay it as one lane going a way the strip may go: one turn
    of it is a unit."""
    if lanes is None:
        return []
    members = set(strip)
    index = {c: i for i, c in enumerate(nodes)}
    found = [c for c in lanes.cycles if index[c.cells[0]] in members]
    if len(found) != 1 or any(e.brk for e in found[0].edges) or found[0].winding not in directions:
        return []
    cycle = found[0]
    order = tuple(index[c] for c in cycle.cells)
    if set(order) != members:
        return []
    return [_Plan(order, dict(zip(order, cycle.offsets)), cycle.winding, 0, -1)]


def _strips(moves: _Moves, n: int) -> list[list[int]]:
    """The nodes in groups that moves (any number of periods apart) join, each in node order."""
    parent = list(range(n))

    def root(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, j in moves.options:
        parent[root(i)] = root(j)
    groups: dict[int, list[int]] = {}
    for i in range(n):
        groups.setdefault(root(i), []).append(i)
    return sorted(groups.values(), key=lambda g: g[0])


def _cuts(band: PeriodicBand, nodes: list[Cell], strip: list[int]) -> list[int]:
    """Where a unit may start, counted from the period solved: the boundaries with the fewest of the strip's
    crosses beside them."""
    period, start = band.period, band.window_start
    count = [0] * period
    for i in strip:
        count[(band.along(nodes[i]) - start) % period] += 1
    beside = [(count[o] + count[(o - 1) % period], o) for o in range(period)]
    return [o for _, o in sorted(beside)[:MAX_CUTS]]


def _plans(
    band: PeriodicBand, moves: _Moves, nodes: list[Cell], strip: list[int], directions: Sequence[int], limit: int
) -> list[_Plan]:
    """The cheapest unit paths found over the boundaries, directions and starts tried, cheapest first."""
    start = band.window_start
    first = []
    for d in directions:
        for cut in _cuts(band, nodes, strip):
            rep = {i: 1 if band.along(nodes[i]) < start + cut else 0 for i in strip}
            a, j = _costs(moves, strip, rep, d, limit)
            sweep = [(d * (band.along(nodes[i]) + rep[i] * band.period), band.across(nodes[i])) for i in strip]
            for s in sorted(range(len(strip)), key=lambda q: sweep[q])[:MAX_STARTS]:
                order = _greedy(a, sweep, s, limit)
                first.append(((_total(a, j, order), d != 1, cut, s), order, a, j, rep, d))
    first.sort(key=lambda t: t[0])
    plans: list[_Plan] = []
    seen = set()
    for key, order, a, j, rep, d in first:
        if len(plans) == MAX_IMPROVED:
            break
        order, cost = _improve(a, j, order, limit)
        plan = _Plan(tuple(strip[q] for q in order), rep, d, cost, key[2])
        if (plan.order, plan.d, plan.cut) in seen:
            continue
        seen.add((plan.order, plan.d, plan.cut))
        plans.append(plan)
    plans.sort(key=lambda p: (p.cost, p.d != 1, p.cut))
    return plans


def _costs(
    moves: _Moves, strip: list[int], rep: dict[int, int], d: int, limit: int
) -> tuple[list[list[int]], list[list[int]]]:
    """Move costs between the strip's crosses within a unit, and from one unit into the next (``limit``: a
    thread break)."""
    index = {i: q for q, i in enumerate(strip)}
    m = len(strip)
    within = [[limit] * m for _ in range(m)]
    join = [[limit] * m for _ in range(m)]
    for (i, j), by_shift in moves.options.items():
        qi, qj = index.get(i), index.get(j)
        if qi is None or qj is None:
            continue
        k = rep[j] - rep[i]
        if qi != qj and k in by_shift:
            within[qi][qj] = by_shift[k][0]
        if k + d in by_shift:
            join[qi][qj] = by_shift[k + d][0]
    return within, join


def _total(a: list[list[int]], j: list[list[int]], order: Sequence[int]) -> int:
    return sum(a[x][y] for x, y in zip(order, order[1:])) + j[order[-1]][order[0]]


def _greedy(a: list[list[int]], sweep: list[tuple[int, int]], start: int, limit: int) -> list[int]:
    """A nearest-neighbour path from ``start``; when no move is cheaper than a break, on to the cross first along
    the band of those left."""
    m = len(a)
    left = set(range(m)) - {start}
    order = [start]
    while left:
        here = order[-1]
        near = [q for q in left if a[here][q] < limit]
        if near:
            nxt = min(near, key=lambda q: (a[here][q], sweep[q]))
        else:
            nxt = min(left, key=lambda q: sweep[q])
        order.append(nxt)
        left.discard(nxt)
    return order


def _improve(a: list[list[int]], j: list[list[int]], order: list[int], limit: int) -> tuple[list[int], int]:
    """Local search on a unit path: runs moved, parts reversed, the join cut where it is cheapest."""
    m = len(order)
    order = list(order)
    if m == 1:
        return order, j[order[0]][order[0]]
    near_out = [[y for y in range(m) if y != x and a[x][y] < limit] for x in range(m)]
    near_in = [[x for x in range(m) if x != y and a[x][y] < limit] for y in range(m)]
    cost = _total(a, j, order)
    for _ in range(MAX_ROUNDS):
        better = False
        for step in (_or_opt, _reverse, _recut):
            found = step(a, j, order, near_out, near_in)
            if found is not None and found[1] < cost:
                order, cost = found
                better = True
        if not better:
            break
    assert cost == _total(a, j, order)
    return order, cost


def _or_opt(a, j, order, near_out, near_in) -> tuple[list[int], int] | None:
    """The best move of a run of up to :data:`MAX_SEGMENT` crosses, either way round, to another place."""
    m = len(order)
    pos = {x: t for t, x in enumerate(order)}
    base = _total(a, j, order)
    best: tuple[int, int, int, bool, int] | None = None
    for length in range(1, min(MAX_SEGMENT, m - 1) + 1):
        for first in range(0, m - length + 1):
            last = first + length - 1
            seg = order[first:last + 1]
            inside = set(seg)
            prev = order[first - 1] if first > 0 else None
            nxt = order[last + 1] if last < m - 1 else None
            r = m - length
            rest = order[:first] + order[last + 1:]  # the order without the run

            def rest_pos(x: int) -> int:
                t = pos[x]
                return t if t < first else t - length

            old = (a[prev][seg[0]] if prev is not None else 0) + (a[seg[-1]][nxt] if nxt is not None else 0)
            old += sum(a[x][y] for x, y in zip(seg, seg[1:])) + j[order[-1]][order[0]]
            created = a[prev][nxt] if prev is not None and nxt is not None else 0
            for flipped in (False, True):
                piece = seg[::-1] if flipped else seg
                inner = sum(a[x][y] for x, y in zip(piece, piece[1:]))
                gaps = {0, r}
                gaps.update(rest_pos(u) + 1 for u in near_in[piece[0]] if u not in inside)
                gaps.update(rest_pos(v) for v in near_out[piece[-1]] if v not in inside)
                for g in gaps:
                    if not flipped and g == first:
                        continue
                    broken = a[rest[g - 1]][rest[g]] if 0 < g < r else 0
                    added = inner + (a[rest[g - 1]][piece[0]] if g > 0 else 0) + (a[piece[-1]][rest[g]] if g < r else 0)
                    head = piece[0] if g == 0 else rest[0]
                    tail = piece[-1] if g == r else rest[r - 1]
                    delta = created - broken + added + j[tail][head] - old
                    if delta < 0 and (best is None or delta < best[0]):
                        best = (delta, first, length, flipped, g)
    if best is None:
        return None
    delta, first, length, flipped, g = best
    seg = order[first:first + length]
    rest_list = order[:first] + order[first + length:]
    piece = seg[::-1] if flipped else seg
    new = rest_list[:g] + piece + rest_list[g:]
    return new, base + delta


def _reverse(a, j, order, near_out, near_in) -> tuple[list[int], int] | None:
    """The best reversal of a part of the path up to :data:`MAX_REVERSAL` crosses long."""
    m = len(order)
    forward = [0] * m
    backward = [0] * m
    for t in range(m - 1):
        forward[t + 1] = forward[t] + a[order[t]][order[t + 1]]
        backward[t + 1] = backward[t] + a[order[t + 1]][order[t]]
    base = _total(a, j, order)
    best: tuple[int, int, int] | None = None
    for first in range(m - 1):
        for last in range(first + 1, min(m, first + MAX_REVERSAL + 1)):
            old = forward[last] - forward[first] + j[order[-1]][order[0]]
            new = backward[last] - backward[first]
            if first > 0:
                old += a[order[first - 1]][order[first]]
                new += a[order[first - 1]][order[last]]
            if last < m - 1:
                old += a[order[last]][order[last + 1]]
                new += a[order[first]][order[last + 1]]
            head = order[last] if first == 0 else order[0]
            tail = order[first] if last == m - 1 else order[-1]
            delta = new + j[tail][head] - old
            if delta < 0 and (best is None or delta < best[0]):
                best = (delta, first, last)
    if best is None:
        return None
    delta, first, last = best
    new_order = order[:first] + order[first:last + 1][::-1] + order[last + 1:]
    return new_order, base + delta


def _recut(a, j, order, near_out, near_in) -> tuple[list[int], int] | None:
    """The same cycle of crosses cut where the join costs least for what the move it replaces saves."""
    m = len(order)
    ring = [a[order[t]][order[(t + 1) % m]] for t in range(m)]
    around = sum(ring)
    best = (around - ring[m - 1] + j[order[m - 1]][order[0]], m - 1)
    for t in range(m - 1):
        cost = around - ring[t] + j[order[t]][order[t + 1]]
        if cost < best[0]:
            best = (cost, t)
    cost, t = best
    if t == m - 1:
        return None
    return order[t + 1:] + order[:t + 1], cost


# -- corners, travel and the join --------------------------------------------------------------------------------------


def _moved(steps: Iterable[HolePair], dx: int, dy: int) -> list[HolePair]:
    return [HolePair(Hole(s.a.x + dx, s.a.y + dy), Hole(s.b.x + dx, s.b.y + dy)) for s in steps]


def _path_steps(path: Sequence[Hole]) -> list[HolePair]:
    return [HolePair(p, q) for p, q in zip(path, path[1:])]


@dataclass(frozen=True, slots=True)
class _Laid:
    cycle: LaneCycle
    cost: int  # the moves and the join (a break counts thread_break_cost)
    doubled: int  # back steps of the unit, its join included, on another back step of the band
    join_doubles: int  # 1 if the join lies on another back step of the band


def _lay(
    band: PeriodicBand,
    moves: _Moves,
    grid: TravelGrid,
    nodes: list[Cell],
    plan: _Plan,
    limit: int,
    corners: tuple[tuple[Corner, Corner], tuple[Corner, Corner]],
    row_off: bool = True,
) -> _Laid:
    """The plan's ring of moves as a unit and its join, with corners and travel.

    Every move of the ring comes round once a unit, so any of them can be the join: the one taken is a move none of
    whose back steps lies on another back step of the band, preferably (with ``row_off``; else the cheapest) one
    step across the band. If there is none,
    the move whose travel can be found again, keeping off every other back step, at the least extra cost is the
    join; and if there is none of those either, the move doubling the fewest back steps.
    """
    over_c, under_c = corners
    order, rep, d = plan.order, plan.rep, plan.d
    m = len(order)
    dx, dy = band.step
    cell = [band.shifted(nodes[i], rep[i]) for i in order]
    edges: list[LaneEdge] = []
    for t in range(m):
        i, k = order[t], order[(t + 1) % m]
        last = t == m - 1
        found = moves.options.get((i, k), {}).get(rep[k] - rep[i] + (d if last else 0))
        if found is None:
            edges.append(LaneEdge(over_c[0], under_c[0], 0, limit, True))
            continue
        cost, exit_, entry = found
        target = band.shifted(cell[(t + 1) % m], d if last else 0)
        path = grid.best_travel(exit_.hole(*cell[t]), entry.hole(*target), limit)
        assert path is not None
        edges.append(LaneEdge(exit_, entry, 0, cost, False, path))
    span = reach(band.period, limit) + 1
    shifts = [s for s in range(-span, span + 1) if s]
    # One step across the band: one row off, in a band along the rows (a unit's step is a whole period along it).
    ux, uy = (dx > 0) - (dx < 0), (dy > 0) - (dy < 0)
    across = {(uy, ux), (-uy, -ux)}

    def copies(steps: Iterable[HolePair]) -> list[HolePair]:
        """The same steps in the other units near this one."""
        steps = list(steps)
        return [moved for s in shifts for moved in _moved(steps, s * dx, s * dy)]

    def inside(t: int, entry: Corner, exit_: Corner) -> HolePair:
        return HolePair(perfect.other_corner(entry).hole(*cell[t]), perfect.other_corner(exit_).hole(*cell[t]))

    def steps_of(ring: Sequence[LaneEdge]) -> tuple[list[HolePair], list[list[HolePair]]]:
        """The steps inside every cross, and each move's steps."""
        within = [inside(t, ring[t - 1].entry, ring[t].exit) for t in range(m)]
        return within, [_path_steps(e.path) if e.path is not None else [] for e in ring]

    def tally(within: list[HolePair], travel: list[list[HolePair]]) -> dict[HolePair, int]:
        own = within + [s for path in travel for s in path]
        counted: dict[HolePair, int] = {}
        for s in own + copies(own):
            counted[s] = counted.get(s, 0) + 1
        return counted

    def one_row_off(path: Sequence[Hole]) -> bool:
        return row_off and len(path) == 2 and (path[1].x - path[0].x, path[1].y - path[0].y) in across

    within, travel = steps_of(edges)
    counted = tally(within, travel)
    safe = [
        ((not one_row_off(e.path), e.cost, t), t)
        for t, e in enumerate(edges)
        if e.path is not None and all(counted[s] == 1 for s in travel[t])
    ]
    if safe:
        join = min(safe)[1]
    else:
        rerouted = []
        for t, e in enumerate(edges):
            if e.brk:
                continue
            following = (t + 1) % m
            for exit_ in over_c:
                for entry in under_c:
                    ring = list(edges)
                    ring[t] = LaneEdge(exit_, entry, 0, e.cost, False, None)
                    w, tr = steps_of(ring)
                    tr[t] = []
                    others = w + [s for path in tr for s in path]
                    target = band.shifted(cell[following], d if t == m - 1 else 0)
                    path = grid.travel_avoiding(
                        exit_.hole(*cell[t]), entry.hole(*target), limit, set(others) | set(copies(others))
                    )
                    if path is None:
                        continue
                    steps = _path_steps(path)
                    if set(steps) & set(copies(steps)) or len(set(others)) + len(steps) != len(set(others) | set(steps)):
                        continue
                    cost = grid.breakdown(path).total
                    if grid.settings.breaks_thread(cost, len(steps)):
                        continue
                    key = (cost - e.cost, not one_row_off(path), t, exit_.value, entry.value)
                    rerouted.append((key, t, LaneEdge(exit_, entry, 0, cost, False, path)))
        if rerouted:
            _, join, edge = min(rerouted, key=lambda r: r[0])
            edges[join] = edge
        else:
            unsafe = [(sum(counted[s] > 1 for s in travel[t]), e.cost, t) for t, e in enumerate(edges) if not e.brk]
            join = min(unsafe)[2] if unsafe else m - 1
        within, travel = steps_of(edges)
        counted = tally(within, travel)
    own = within + [s for path in travel for s in path]
    doubled = sum(1 for s in own if counted[s] > 1)
    join_doubles = int(any(counted[s] > 1 for s in travel[join]))
    cost = sum(e.cost for e in edges)
    # The unit starts after the join: the crosses up to it belong to the next copy.
    on = list(range(join + 1, m)) + list(range(join + 1))
    moved_cells, moved_edges = [], []
    for t in on:
        k = d if t <= join else 0
        moved_cells.append(band.shifted(cell[t], k))
        e = edges[t]
        path = None if e.path is None else tuple(Hole(h.x + k * dx, h.y + k * dy) for h in e.path)
        moved_edges.append(dataclasses.replace(e, shift=d if t == join else 0, path=path))
    return _Laid(LaneCycle(tuple(moved_cells), tuple(moved_edges)), cost, doubled, join_doubles)


__all__ = [
    "MAX_CUTS",
    "MAX_IMPROVED",
    "MAX_REVERSAL",
    "MAX_ROUNDS",
    "MAX_SEGMENT",
    "MAX_STARTS",
    "chain_options",
    "solve_chain",
]
