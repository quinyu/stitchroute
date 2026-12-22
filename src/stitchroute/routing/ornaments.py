"""Ornaments worked along the path of their colour (amendment 5).

An ornament is a one-segment block with two directions. It is sequenced
together with the full-cross blocks of its colour (nearest neighbour, then
2-opt), so it is worked wherever the path passes it, not only after the last
full cross. Then :func:`place_ornaments` takes each ornament that lies between
two blocks, one at a time in route order, and moves it to the cheapest place
for it, when that strictly lowers the colour's cost:

* between two other blocks, or before the first or after the last block, in
  either direction, with every block's ports kept;
* inside a full-cross block, between two of its segments, when the ornament
  is reached from the end of the first segment by one orthogonal step and
  the start of the second segment is reached from the ornament by one
  orthogonal step. The block's cross segments keep their order and no
  diagonal move is introduced, so a perfect block stays perfect.

Blocks whose route symmetry fixed, and blocks with a ``perfect_fallback``,
are never changed. An outline ornament only moves to a place after a full
cross it borders is complete (amendment 6, :class:`~.blocks.Precedence`). The cost is the colour's total: the effective cost of each
connection between consecutive blocks (a thread break counts
``thread_break_cost``) plus every backside move inside a block. Ties go to the
earliest place in route order, then to the earlier move inside a block, then
to the ornament's direction in entry order.
"""

from __future__ import annotations

from collections.abc import Sequence

from stitchroute.core.geometry import Hole, StepKind, step_kind
from stitchroute.core.model import Segment, SegmentRole
from stitchroute.core.route import BacksideMove

from .blocks import NO_PRECEDENCE, BlockKind, Placement, Precedence, _connection, block_items, fixed_ports
from .travel import TravelGrid

#: Limit on passes over the ornaments (each pass after the first follows a move that lowered the cost).
MAX_ORNAMENT_PASSES = 20

_ORTHOGONAL = ((0, -1), (-1, 0), (1, 0), (0, 1))


class _Costs:
    """Effective connection costs, on searches bounded by ``thread_break_cost`` (the grid keeps them)."""

    def __init__(self, grid: TravelGrid) -> None:
        self.grid = grid
        self.limit = grid.settings.thread_break_cost
        self._near: dict[Hole, tuple[Hole, ...]] = {}

    def connect(self, a: Hole | None, b: Hole | None) -> int:
        """The effective cost of travelling from ``a`` to ``b``; 0 before the first or after the last block."""
        if a is None or b is None:
            return 0
        return _connection(self.grid.search((a,), self.limit), b, self.grid)[0]

    def near(self, hole: Hole) -> tuple[Hole, ...]:
        """Every hole whose travel to or from ``hole`` costs at most ``thread_break_cost``.

        A unit step costs the same both ways, so one search from ``hole``
        finds them in either direction; exact costs come from :meth:`connect`.
        """
        near = self._near.get(hole)
        if near is None:
            near = self._near[hole] = self.grid.search((hole,), self.limit).reached()
        return near


def colour_cost(placements: Sequence[Placement], grid: TravelGrid) -> int:
    """The cost :func:`place_ornaments` lowers: connections between blocks plus the moves inside them."""
    costs = _Costs(grid)
    total = sum(costs.connect(p.exit, q.entry.hole) for p, q in zip(placements, placements[1:]))
    for p in placements:
        items, _ = block_items(p.ports, p.entry, p.exit, grid)
        total += sum(item.cost for item in items if isinstance(item, BacksideMove))
    return total


class _Order:
    """The working order with its lookup tables, rebuilt after every move."""

    def __init__(
        self,
        placements: list[Placement],
        grid: TravelGrid,
        costs: _Costs,
        frozen: frozenset[str],
        precedence: Precedence,
    ) -> None:
        self.grid = grid
        self.costs = costs
        self.frozen = frozen
        self.precedence = precedence
        self._items: dict[str, list | None] = {}
        self._over_at: dict[str, dict[tuple[int, int], int]] = {}
        self.rebuild(placements)

    def rebuild(self, placements: list[Placement]) -> None:
        self.placements = placements
        self.position = {p.block.id: j for j, p in enumerate(placements)}
        #: Positions of the blocks that end at / start at a hole.
        self.after_exit: dict[Hole, list[int]] = {}
        self.before_entry: dict[Hole, list[int]] = {}
        #: Positions ``j`` whose connection from ``j - 1`` costs ``thread_break_cost`` or more.
        self.break_gaps: list[int] = []
        limit = self.costs.limit
        for j, p in enumerate(placements):
            self.after_exit.setdefault(p.exit, []).append(j)
            self.before_entry.setdefault(p.entry.hole, []).append(j)
            if j and self.costs.connect(placements[j - 1].exit, p.entry.hole) >= limit:
                self.break_gaps.append(j)
        #: Moves inside the blocks that can take an ornament, by the hole they start at.
        self.moves_from: dict[Hole, list[tuple[str, int]]] = {}
        for p in placements:
            items = self.items(p)
            for i, item in enumerate(items or ()):
                if isinstance(item, BacksideMove):
                    self.moves_from.setdefault(item.path[0], []).append((p.block.id, i))

    def items(self, p: Placement) -> list | None:
        """The items of a full-cross block that may take an ornament, or ``None``."""
        if p.block.kind is BlockKind.ORNAMENT or p.block.id in self.frozen:
            return None
        key = p.block.id
        if key not in self._items:
            items, problems = block_items(p.ports, p.entry, p.exit, self.grid)
            self._items[key] = None if problems else items
        return self._items[key]

    def set_items(self, block_id: str, items: list) -> None:
        self._items[block_id] = items
        self._over_at.pop(block_id, None)

    def over_at(self, p: Placement) -> dict[tuple[int, int], int]:
        """Where in a full-cross block's items each cross is completed (its over diagonal)."""
        key = p.block.id
        if key not in self._over_at:
            self._over_at[key] = {
                item.cell: i
                for i, item in enumerate(self.items(p) or ())
                if isinstance(item, Segment) and item.role is SegmentRole.OVER and item.cell is not None
            }
        return self._over_at[key]


def place_ornaments(
    placements: Sequence[Placement],
    grid: TravelGrid,
    *,
    frozen: frozenset[str] = frozenset(),
    precedence: Precedence = NO_PRECEDENCE,
) -> tuple[list[Placement], bool]:
    """Move ornaments to cheaper places along the path; ``frozen`` blocks are never changed.

    ``placements`` must keep ``precedence``; so does every move. Returns the
    new order and whether anything moved.
    """
    costs = _Costs(grid)
    order = _Order(list(placements), grid, costs, frozen, precedence)
    ornaments = [p.block.id for p in placements if p.block.kind is BlockKind.ORNAMENT]
    changed = False
    for _ in range(MAX_ORNAMENT_PASSES):
        moved = False
        for ornament_id in ornaments:
            k = order.position.get(ornament_id)
            if k is not None and _move_one(order, k):
                moved = changed = True
        if not moved:
            break
    return order.placements, changed


def _move_one(order: _Order, k: int) -> bool:
    """Move the ornament at position ``k`` if a cheaper place exists.

    Places are counted in the order without the ornament (``rest``): gap ``g``
    lies between ``rest[g - 1]`` and ``rest[g]``, and the ornament's own place
    is gap ``k``.
    """
    placements, costs, grid = order.placements, order.costs, order.grid
    o = placements[k]
    rest = placements[:k] + placements[k + 1 :]
    m = len(rest)

    def ends(g: int) -> tuple[Hole | None, Hole | None]:
        return (rest[g - 1].exit if g else None, rest[g].entry.hole if g < m else None)

    def rest_index(j: int) -> int:
        return j if j < k else j - 1

    here = ends(k)
    saving = costs.connect(here[0], o.entry.hole) + costs.connect(o.exit, here[1]) - costs.connect(*here)

    # An outline ornament may only follow a complete cross it borders: after
    # the first block holding one, or inside such a block after that cross.
    assert o.block.ornament is not None
    support = order.precedence.support.get(o.block.ornament.holes, frozenset())
    support_blocks = order.precedence.blocks(support) if support else frozenset()
    first_support = min((rest_index(order.position[b]) for b in support_blocks), default=-1)

    def inside_after_support(r: int, i: int) -> bool:
        if r != first_support:  # the host is after (or before) the first block holding a cross it borders
            return r > first_support
        over_at = order.over_at(rest[r])
        return any(over_at.get(c, i) < i for c in support)

    # Gaps worth trying: next to a hole the ornament is cheaply reached from or
    # leaves cheaply to, at a thread break, at either end, and its own place.
    # Any other gap costs more than the end of the route.
    gaps = {0, m, k}
    gaps.update(rest_index(j) for j in order.break_gaps if j not in (k, k + 1))
    for e in o.ports.entries:
        for hole in costs.near(e.hole):
            gaps.update(rest_index(j) + 1 for j in order.after_exit.get(hole, ()) if j != k)
        for hole in costs.near(e.default_exit):
            gaps.update(rest_index(j) for j in order.before_entry.get(hole, ()) if j != k)

    best: tuple | None = None
    for g in sorted(gaps):
        if g <= first_support:
            continue
        a, b = ends(g)
        base = costs.connect(a, b)
        for e in o.ports.entries:
            delta = costs.connect(a, e.hole) + costs.connect(e.default_exit, b) - base
            candidate = (delta, 2 * g, 0, e.key)
            if best is None or candidate < best[0]:
                best = (candidate, ("gap", g, e))

    for e in o.ports.entries:
        for dx, dy in _ORTHOGONAL:
            a = Hole(e.hole.x + dx, e.hole.y + dy)
            for block_id, i in order.moves_from.get(a, ()):
                r = rest_index(order.position[block_id])
                items = order.items(rest[r])
                assert items is not None
                move = items[i]
                b = move.path[-1]
                if step_kind(e.default_exit, b) is not StepKind.ORTHOGONAL or not inside_after_support(r, i):
                    continue
                delta = grid.step_cost(a, e.hole).total + grid.step_cost(e.default_exit, b).total - move.cost
                candidate = (delta, 2 * r + 1, i, e.key)
                if best is None or candidate < best[0]:
                    best = (candidate, ("inside", r, i, e))

    assert best is not None
    if best[0][0] >= saving:
        return False
    action = best[1]
    if action[0] == "gap":
        _, g, e = action
        rest.insert(g, Placement(o.ports, e, e.default_exit))
    else:
        _, r, i, e = action
        target = rest[r]
        items = order.items(target)
        assert items is not None
        move = items[i]
        segment = block_items(o.ports, e, e.default_exit, grid)[0][0]
        new_items = (
            items[:i]
            + [grid.move((move.path[0], e.hole)), segment, grid.move((e.default_exit, move.path[-1]))]
            + items[i + 1 :]
        )
        ports = fixed_ports(target.block, target.ports.over, new_items)
        rest[r] = Placement(ports, ports.entries[0], target.exit)
        order.set_items(target.block.id, new_items)
    order.rebuild(rest)
    return True


__all__ = ["MAX_ORNAMENT_PASSES", "colour_cost", "place_ornaments"]
