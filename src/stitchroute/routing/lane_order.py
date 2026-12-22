"""A colour's blocks ordered lanes first (SPEC amendment 17).

Lanes are long and run one way, so the order they are joined in decides how many threads a band or frame takes:
a frame whose every side has a lane out and a lane back is one thread, once round clockwise and back the other
way, but nearest-neighbour order finishes a side out and back before going on and is left far from the rest.

So the lanes are ordered first, alone: the order of least total joining cost (a join dearer than a thread break
counting ``thread_break_cost``; a join may go by way of one of the colour's other full-cross blocks), exactly for up to :data:`MAX_EXACT_LANES` lanes (Held and Karp's dynamic
programme over subsets), otherwise from each lane in turn by nearest neighbour. Each lane is entered at the under
corner and left at the over corner nearest its neighbours. Then the colour's other blocks (the ends and corners,
crosses left over at the ends of the copies, then ornaments) go in one at a time, each where it adds least,
biggest first, never before what it needs (:class:`~.blocks.Precedence`).
"""

from __future__ import annotations

from collections.abc import Sequence

from stitchroute.core.geometry import Hole

from .blocks import NO_PRECEDENCE, BlockPorts, Entry, Placement, Precedence, _connection
from .travel import TravelGrid

#: Up to this many lanes of one colour, the lanes' order is exact.
MAX_EXACT_LANES = 12


class _Joins:
    """Joining costs between holes, searched once from each hole."""

    def __init__(self, grid: TravelGrid) -> None:
        self.grid = grid
        self.limit = grid.settings.thread_break_cost
        self._searches: dict[Hole, object] = {}

    def cost(self, a: Hole, b: Hole) -> int:
        search = self._searches.get(a)
        if search is None:
            search = self.grid.search((a,), self.limit)
            self._searches[a] = search
        return _connection(search, b, self.grid)[0]  # type: ignore[arg-type]


def _exits(ports: BlockPorts) -> tuple[Hole, ...]:
    return ports.all_exits


def _lane_join(joins: _Joins, a: BlockPorts, b: BlockPorts) -> int:
    return min(joins.cost(x, e.hole) for x in _exits(a) for e in b.entries)


def _exact(cost: list[list[int]]) -> list[int]:
    """The open path through every node of least total cost (Held-Karp); ties go to the smaller node sequence."""
    n = len(cost)
    full = (1 << n) - 1
    best: dict[tuple[int, int], tuple[int, tuple[int, ...]]] = {(1 << i, i): (0, (i,)) for i in range(n)}
    for mask in range(1, full + 1):
        for last in range(n):
            here = best.get((mask, last))
            if here is None:
                continue
            for nxt in range(n):
                if mask & (1 << nxt):
                    continue
                key = (mask | (1 << nxt), nxt)
                candidate = (here[0] + cost[last][nxt], here[1] + (nxt,))
                old = best.get(key)
                if old is None or candidate < old:
                    best[key] = candidate
    return list(min(best[(full, last)] for last in range(n))[1])


def _greedy(cost: list[list[int]]) -> list[int]:
    n = len(cost)
    found: tuple[int, list[int]] | None = None
    for start in range(n):
        path, left, total = [start], set(range(n)) - {start}, 0
        while left:
            nxt = min(left, key=lambda j: (cost[path[-1]][j], j))
            total += cost[path[-1]][nxt]
            path.append(nxt)
            left.discard(nxt)
        if found is None or (total, path) < found:
            found = (total, path)
    assert found is not None
    return found[1]


def _fit_lanes(order: list[Placement], joins: _Joins, lane_ids: frozenset[str]) -> list[Placement]:
    """Each lane entered and left at the corners that join best to its neighbours in ``order``."""
    out = list(order)
    for m, p in enumerate(out):
        if p.block.id not in lane_ids:
            continue
        before = out[m - 1].exit if m > 0 else None
        after = out[m + 1].entry.hole if m + 1 < len(out) else None
        entry = min(
            p.ports.entries,
            key=lambda e: (0 if before is None else joins.cost(before, e.hole), e.hole != p.ports.first_entry.hole),
        )
        exit_ = min(
            entry.exits,
            key=lambda x: (0 if after is None else joins.cost(x, after), x != entry.default_exit),
        )
        out[m] = Placement(p.ports, entry, exit_)
    return out


def lane_order(
    lanes: Sequence[BlockPorts],
    others: Sequence[BlockPorts],
    grid: TravelGrid,
    *,
    precedence: Precedence = NO_PRECEDENCE,
) -> list[Placement]:
    """The blocks of one colour in an order built from its lanes (see the module docstring)."""
    joins = _Joins(grid)
    lanes = sorted(lanes, key=lambda p: p.block.key)
    lane_ids = frozenset(p.block.id for p in lanes)
    # A join may go by one of the other full-cross blocks (an end or corner piece), which then goes between them.
    bridges = [p for p in others if p.block.ornament is None]
    into = [[_lane_join(joins, a, c) for a in lanes] for c in bridges]
    out_of = [[_lane_join(joins, c, b) for b in lanes] for c in bridges]
    cost = [
        [
            0
            if i == j
            else min([_lane_join(joins, a, b)] + [into[m][i] + out_of[m][j] for m in range(len(bridges))])
            for j, b in enumerate(lanes)
        ]
        for i, a in enumerate(lanes)
    ]
    path = _exact(cost) if len(lanes) <= MAX_EXACT_LANES else _greedy(cost)
    order = _fit_lanes([Placement(lanes[i], lanes[i].first_entry, lanes[i].first_entry.default_exit) for i in path],
                       joins, lane_ids)

    def size(p: BlockPorts) -> int:
        return len(p.block.cells) if p.block.cells else 1

    for ports in sorted(others, key=lambda p: (p.block.ornament is not None, -size(p), p.block.key)):
        best: tuple[tuple, int, Entry, Hole] | None = None
        for at in range(len(order) + 1):
            before = order[at - 1].exit if at > 0 else None
            after = order[at].entry.hole if at < len(order) else None
            old = joins.cost(before, after) if before is not None and after is not None else 0
            for entry in ports.entries:
                for exit_ in entry.exits:
                    added = (joins.cost(before, entry.hole) if before is not None else 0) + (
                        joins.cost(exit_, after) if after is not None else 0
                    ) - old
                    key = (added, at, entry.key, exit_)
                    if best is not None and key >= best[0]:
                        continue
                    trial = [p.ports for p in order[:at]] + [ports] + [p.ports for p in order[at:]]
                    if precedence.holds(trial):
                        best = (key, at, entry, exit_)
        if best is None:  # nothing it needs is placed yet anywhere before: it goes last
            entry = ports.first_entry
            order.append(Placement(ports, entry, entry.default_exit))
        else:
            _, at, entry, exit_ = best
            order.insert(at, Placement(ports, entry, exit_))
        order = _fit_lanes(order, joins, lane_ids)
    return order


__all__ = ["MAX_EXACT_LANES", "lane_order"]
