"""Weighted backside travel on the hole grid (integer Dijkstra).

Travel runs between holes ``(0, 0)`` and ``(width, height)`` in unit grid
steps: orthogonal (to one of 4 neighbours) or diagonal (to one of 4). The
cost of a travel of ``L >= 1`` steps is the sum of its unit steps plus
``(L - 1) * long_jump_penalty``, where a unit step costs

* 1, plus ``diagonal_penalty`` if it is diagonal,
* plus ``empty_cell_penalty`` if it runs over blank fabric: a diagonal step
  if the cell it crosses is blank; an orthogonal step if both cells beside
  its edge are blank. A cell is non-blank iff it holds a full cross or a
  diagonal ornament; an orthogonal ornament occupies no cell, and cells
  outside the fabric are blank.

Each unit step after the first carries the long-jump penalty in its own step
cost, so a :class:`BacksideMove`'s ``step_costs`` add up to the travel cost.
In the search every edge weighs its step cost plus ``long_jump_penalty``, and
the penalty is subtracted once from the final cost; no floats are used.

Ties are broken canonically: the queue pops by ``(cost, y, x)``, neighbours
are relaxed in ``(y, x)`` order, and a hole keeps the first predecessor that
reaches it at its least cost.

A search may be bounded by a cost limit (the thread-break cost: a dearer
travel is replaced by a thread break anyway), which keeps it local.
"""

from __future__ import annotations

import heapq
from collections.abc import Iterable, Set as AbstractSet
from dataclasses import dataclass

from stitchroute.core.errors import ModelError
from stitchroute.core.geometry import Hole, HolePair, StepKind, cells_beside_step, step_kind
from stitchroute.core.model import OrnamentKind, Project, RouteSettings
from stitchroute.core.route import BacksideMove, CostBreakdown

#: Neighbour offsets in canonical (y, x) order.
_NEIGHBOURS = ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1))


def occupied_cells(project: Project, *, with_ornaments: bool = True) -> frozenset[tuple[int, int]]:
    """Non-blank cells: every full cross, plus (if asked) every diagonal ornament's cell."""
    cells = {cell.position for cell in project.cells}
    if with_ornaments:
        for ornament in project.ornaments:
            if ornament.kind is OrnamentKind.DIAGONAL:
                cells.add(ornament.holes.diagonal_cell()[0])
    return frozenset(cells)


@dataclass(frozen=True, slots=True)
class StepCost:
    """The cost of one unit travel step, by component (long-jump penalty excluded)."""

    base: int
    diagonal: int
    empty: int

    @property
    def total(self) -> int:
        return self.base + self.diagonal + self.empty


class TravelGrid:
    """The hole grid of a project with its travel cost model."""

    def __init__(self, width: int, height: int, settings: RouteSettings, occupied: Iterable[tuple[int, int]]) -> None:
        self.width = width
        self.height = height
        self.settings = settings
        self.occupied = frozenset(occupied)
        #: Finished single-source searches by (source, limit); the grid never changes, so neither do they.
        self._searches: dict[tuple[Hole, int | None], TravelSearch] = {}

    @classmethod
    def for_project(cls, project: Project, *, with_ornaments: bool = True) -> TravelGrid:
        return cls(
            project.width,
            project.height,
            project.route_settings,
            occupied_cells(project, with_ornaments=with_ornaments),
        )

    def contains(self, hole: Hole) -> bool:
        return 0 <= hole.x <= self.width and 0 <= hole.y <= self.height

    def step_cost(self, a: Hole, b: Hole) -> StepCost:
        """The cost of the unit step ``a``-``b``, without the long-jump penalty."""
        kind = step_kind(a, b)
        if kind not in (StepKind.ORTHOGONAL, StepKind.DIAGONAL):
            raise ModelError(f"{a} to {b} is not a unit step")
        blank = not any(cell in self.occupied for cell in cells_beside_step(a, b))
        empty = self.settings.empty_cell_penalty if blank else 0
        diagonal = self.settings.diagonal_penalty if kind is StepKind.DIAGONAL else 0
        return StepCost(1, diagonal, empty)

    def breakdown(self, path: tuple[Hole, ...]) -> CostBreakdown:
        """The cost of travelling along ``path``, by component."""
        costs = [self.step_cost(a, b) for a, b in zip(path, path[1:])]
        return CostBreakdown(
            step_cost=sum(c.base for c in costs),
            diagonal_penalty=sum(c.diagonal for c in costs),
            long_jump_penalty=max(len(costs) - 1, 0) * self.settings.long_jump_penalty,
            empty_cell_penalty=sum(c.empty for c in costs),
        )

    def move(self, path: Iterable[Hole]) -> BacksideMove:
        """A backside move along ``path`` with its step costs (long-jump penalty on steps after the first)."""
        path = tuple(path)
        jump = self.settings.long_jump_penalty
        costs = tuple(
            self.step_cost(a, b).total + (jump if i else 0) for i, (a, b) in enumerate(zip(path, path[1:]))
        )
        return BacksideMove(path, costs)

    def search(self, sources: Iterable[Hole], limit: int | None) -> TravelSearch:
        """Cheapest travel from any of ``sources`` to every hole within ``limit`` (``None``: no limit).

        Searches from a single source are kept and reused.
        """
        sources = tuple(sources)
        if len(sources) != 1:
            return TravelSearch(self, sources, limit)
        key = (sources[0], limit)
        search = self._searches.get(key)
        if search is None:
            search = self._searches[key] = TravelSearch(self, sources, limit)
        return search

    def best_travel(self, a: Hole, b: Hole, limit: int | None) -> tuple[Hole, ...] | None:
        """The cheapest path from ``a`` to ``b`` costing at most ``limit``, or ``None``."""
        return self.search((a,), limit).path(b)

    def travel_avoiding(
        self, a: Hole, b: Hole, limit: int | None, avoid: AbstractSet[HolePair]
    ) -> tuple[Hole, ...] | None:
        """The cheapest path from ``a`` to ``b`` costing at most ``limit`` that takes none of the unit steps in
        ``avoid``, or ``None``; ties go as in :meth:`best_travel` (not cached)."""
        if a == b:
            return None
        return TravelSearch(self, (a,), limit, avoid).path(b)


class TravelSearch:
    """A finished multi-source Dijkstra search. Sources are reached at cost 0 and length 0."""

    def __init__(
        self, grid: TravelGrid, sources: tuple[Hole, ...], limit: int | None, avoid: AbstractSet[HolePair] = frozenset()
    ) -> None:
        self.grid = grid
        self.limit = limit
        jump = grid.settings.long_jump_penalty
        bound = None if limit is None else limit + jump
        dist: dict[tuple[int, int], int] = {}
        pred: dict[tuple[int, int], tuple[int, int] | None] = {}
        length: dict[tuple[int, int], int] = {}
        done: set[tuple[int, int]] = set()
        queue: list[tuple[int, int, int]] = []
        for hole in sorted(set(sources)):
            if not grid.contains(hole):
                raise ModelError(f"travel source {hole} is outside the fabric")
            dist[(hole.x, hole.y)] = 0
            pred[(hole.x, hole.y)] = None
            length[(hole.x, hole.y)] = 0
            heapq.heappush(queue, (0, hole.y, hole.x))
        while queue:
            d, y, x = heapq.heappop(queue)
            if (x, y) in done or d > dist[(x, y)]:
                continue
            done.add((x, y))
            here = Hole(x, y)
            for dx, dy in _NEIGHBOURS:
                nx, ny = x + dx, y + dy
                if not (0 <= nx <= grid.width and 0 <= ny <= grid.height) or (nx, ny) in done:
                    continue
                if avoid and HolePair(here, Hole(nx, ny)) in avoid:
                    continue
                nd = d + grid.step_cost(here, Hole(nx, ny)).total + jump
                if bound is not None and nd > bound:
                    continue
                if (nx, ny) not in dist or nd < dist[(nx, ny)]:
                    dist[(nx, ny)] = nd
                    pred[(nx, ny)] = (x, y)
                    length[(nx, ny)] = length[(x, y)] + 1
                    heapq.heappush(queue, (nd, ny, nx))
        self._dist = dist
        self._pred = pred
        self._length = length
        self._jump = jump

    def cost(self, hole: Hole) -> int | None:
        """Travel cost to ``hole``; ``None`` if beyond the limit or if ``hole`` is a source (zero length)."""
        key = (hole.x, hole.y)
        if key not in self._dist or self._length[key] == 0:
            return None
        return self._dist[key] - self._jump

    def length(self, hole: Hole) -> int | None:
        key = (hole.x, hole.y)
        if self.cost(hole) is None:
            return None
        return self._length[key]

    def path(self, hole: Hole) -> tuple[Hole, ...] | None:
        """The cheapest path from a source to ``hole``, or ``None`` (see :meth:`cost`)."""
        if self.cost(hole) is None:
            return None
        key: tuple[int, int] | None = (hole.x, hole.y)
        reverse: list[Hole] = []
        while key is not None:
            reverse.append(Hole(*key))
            key = self._pred[key]
        return tuple(reversed(reverse))

    def source(self, hole: Hole) -> Hole | None:
        """The source the cheapest path to ``hole`` starts from."""
        path = self.path(hole)
        return None if path is None else path[0]

    def reached(self) -> tuple[Hole, ...]:
        """Every hole with a valid (non-zero) travel, in canonical order."""
        return tuple(sorted(Hole(x, y) for (x, y), n in self._length.items() if n > 0))


__all__ = ["StepCost", "TravelGrid", "TravelSearch", "occupied_cells"]
