"""Perfect stitching of full-cross regions and chains, after Biedl, Horton and López-Ortiz.

T. Biedl, J. D. Horton, A. López-Ortiz, "Cross-Stitching Using Little
Thread", CCCG 2005. A stitching is *perfect* when every backside move between
two diagonals is one orthogonal unit step. A cross is entered on its
under-diagonal (its *under corners* are the entry points) and left on its
over-diagonal (its *over corners* are the exit points). With
``over_diagonal == "backslash"`` the over corners are NW and SE and the under
corners NE and SW; with ``slash`` the reverse.

**Lemma 3** (:func:`route_region`). For a 4-connected region, a root cell, any
under corner ``entry`` and any over corner ``exit`` of the root::

    emit under(root): entry -> u_other
    components = 4-connected components of (cells - root)
    current = u_other
    for (u, o) in [(u_other, o) for o in O] + [(u_start, o) for o in O]:   # O in port order
        adj = the cell across the root's edge u-o
        if adj is a cell whose component is not yet stitched:
            backside move current -> o                 # under corner to over corner: one unit step
            route_region(component, adj, entry=o, exit=u)
            current = u
    backside move current -> o_other
    emit over(root): o_other -> exit

Across the edge ``u``-``o`` the neighbour has ``o`` as an under corner and ``u``
as an over corner (edge-adjacent cells have opposite parity), and any under
corner of a cell is one orthogonal step from any over corner, so every
backside move is a unit orthogonal step. The recursion is implemented as an
iterative depth-first search: when a neighbour is reached, every cell of its
component is still unstitched and the component is walled in by stitched
cells, so the search from it covers exactly that component. The output is the
same as the recursive form, in linear time and without recursion limits.

**Lemma 2** (:func:`chain_stitches`). Cells of the same parity whose
consecutive cells are two apart in the Manhattan metric (offsets ``(+-1,
+-1)``, ``(+-2, 0)``, ``(0, +-2)``) can be stitched perfectly one full cross at
a time: the over-diagonal of each ends one step from an under corner of the
next. For diagonal neighbours there are two such steps and the vertical one
is used, which is the port-parity lemma: with ``backslash``, a down-right
chain is entered at SW, under SW-NE, one step left NE-NW, over NW-SE, one step
down to the next SW; a down-left chain is entered at NE, under NE-SW, one step
right SW-SE, over SE-NW, one step down to the next NE. A gap-2 chain has one
possible step; it lies along an edge between two cells that may both be
blank, so it can pay ``empty_cell_penalty``.

Every backside move is checked as it is built. Inside a 4-connected region a
move that is not one orthogonal step is a bug, so it raises
:class:`~stitchroute.core.errors.RoutingError` (``perfect_construction_failed``).
Elsewhere (chains) it is replaced by weighted travel and reported as a
``perfect_fallback`` warning, never left as a silent diagonal move.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from stitchroute.core.errors import RoutingError
from stitchroute.core.geometry import Corner, Diagonal, Hole, StepKind, step_kind
from stitchroute.core.model import Segment, SegmentKind, SegmentRole
from stitchroute.core.route import BacksideMove, Diagnostic, Severity

from .travel import TravelGrid

Cell = tuple[int, int]


def under_corners(over: Diagonal) -> tuple[Corner, Corner]:
    """The under-diagonal's corners, where a cross is entered, in port order."""
    return over.other.corners


def over_corners(over: Diagonal) -> tuple[Corner, Corner]:
    """The over-diagonal's corners, where a cross is left, in port order."""
    return over.corners


def other_corner(corner: Corner) -> Corner:
    """The other end of the same diagonal."""
    return Corner(3 - corner.value)


def parity(cell: Cell) -> int:
    """Parity of a cell; cells of one parity have under-diagonals on holes of one parity."""
    return (cell[0] + cell[1]) % 2


@dataclass(frozen=True, slots=True)
class EdgePort:
    """One edge of a root cell, as Lemma 3 uses it."""

    u: Corner  # the edge's under corner of the root
    o: Corner  # the edge's over corner of the root
    offset: Cell  # where the neighbour across the edge is
    child_entry: Corner  # hole o, as a corner of the neighbour (one of its under corners)
    child_exit: Corner  # hole u, as a corner of the neighbour (one of its over corners)


def _edge_port(u: Corner, o: Corner) -> EdgePort:
    a, b = u.hole(0, 0), o.hole(0, 0)
    if a.y == b.y:  # top or bottom edge
        offset = (0, -1) if a.y == 0 else (0, 1)
    else:  # left or right edge
        offset = (-1, 0) if a.x == 0 else (1, 0)

    def corner_in_neighbour(hole: Hole) -> Corner:
        dx, dy = hole.x - offset[0], hole.y - offset[1]
        return Corner(dx + 2 * dy)

    return EdgePort(u, o, offset, corner_in_neighbour(b), corner_in_neighbour(a))


def _build_port_table(over: Diagonal) -> dict[Corner, tuple[EdgePort, ...]]:
    table: dict[Corner, tuple[EdgePort, ...]] = {}
    o_order = sorted(over_corners(over), key=lambda c: c.value)
    for u_start in under_corners(over):
        u_other = other_corner(u_start)
        edges = [(u_other, o) for o in o_order] + [(u_start, o) for o in o_order]
        table[u_start] = tuple(_edge_port(u, o) for u, o in edges)
    return table


#: Precomputed Lemma 3 port table: for each over-diagonal and each entry corner
#: of a root (in port order NW, NE, SW, SE), the root's edges in visiting order,
#: with the neighbour across each and that neighbour's entry and exit corners.
PORT_TABLE: Mapping[Diagonal, Mapping[Corner, tuple[EdgePort, ...]]] = {
    diagonal: _build_port_table(diagonal) for diagonal in (Diagonal.SLASH, Diagonal.BACKSLASH)
}


@dataclass(frozen=True, slots=True)
class Stitch:
    """One diagonal of a full cross, worked from ``start`` to ``end``."""

    cell: Cell
    role: SegmentRole
    start: Corner
    end: Corner

    @property
    def start_hole(self) -> Hole:
        return self.start.hole(*self.cell)

    @property
    def end_hole(self) -> Hole:
        return self.end.hole(*self.cell)


def _is_4_connected(region: set[Cell]) -> bool:
    if not region:
        return False
    start = min(region, key=lambda c: (c[1], c[0]))
    seen = {start}
    stack = [start]
    while stack:
        x, y = stack.pop()
        for n in ((x, y - 1), (x - 1, y), (x + 1, y), (x, y + 1)):
            if n in region and n not in seen:
                seen.add(n)
                stack.append(n)
    return len(seen) == len(region)


# -- Lemma 3 ----------------------------------------------------------------------


def route_region(cells: Iterable[Cell], root: Cell, entry: Corner, exit_: Corner, over: Diagonal) -> list[Stitch]:
    """A perfect stitching of a 4-connected region from ``entry`` to ``exit_`` of ``root`` (Lemma 3)."""
    region = set(cells)
    if root not in region:
        raise ValueError(f"root {root} is not in the region")
    if not _is_4_connected(region):
        raise ValueError("the region is not 4-connected")
    if entry not in under_corners(over) or exit_ not in over_corners(over):
        raise ValueError(f"{entry.name} must be an under corner and {exit_.name} an over corner of the root")
    table = PORT_TABLE[over]
    stitches = [Stitch(root, SegmentRole.UNDER, entry, other_corner(entry))]
    stitched = {root}
    # Frames: [cell, entry corner, exit corner, index of the next edge to try].
    stack: list[list] = [[root, entry, exit_, 0]]
    while stack:
        frame = stack[-1]
        cell, c_entry, c_exit, index = frame
        edges = table[c_entry]
        if index < len(edges):
            frame[3] += 1
            edge = edges[index]
            neighbour = (cell[0] + edge.offset[0], cell[1] + edge.offset[1])
            if neighbour in region and neighbour not in stitched:
                stitched.add(neighbour)
                stitches.append(Stitch(neighbour, SegmentRole.UNDER, edge.child_entry, other_corner(edge.child_entry)))
                stack.append([neighbour, edge.child_entry, edge.child_exit, 0])
            continue
        stitches.append(Stitch(cell, SegmentRole.OVER, other_corner(c_exit), c_exit))
        stack.pop()
    return stitches


# -- Lemma 2: chains ------------------------------------------------------------------------

#: Offsets between consecutive cells of a chain (Manhattan distance 2).
CHAIN_STEPS: tuple[Cell, ...] = ((1, 1), (-1, 1), (2, 0), (0, 2))


def chain_link(a: Cell, b: Cell, over: Diagonal) -> tuple[Corner, Corner] | None:
    """Over corner of ``a`` and under corner of ``b`` one orthogonal step apart.

    The vertical step is preferred (the port-parity lemma for diagonal
    neighbours), then port order. ``None`` if the cells cannot be linked.
    """
    candidates = []
    for o in over_corners(over):
        for u in under_corners(over):
            ha, hb = o.hole(*a), u.hole(*b)
            if step_kind(ha, hb) is StepKind.ORTHOGONAL:
                candidates.append((0 if ha.x == hb.x else 1, o.value, u.value, o, u))
    if not candidates:
        return None
    best = min(candidates)
    return best[3], best[4]


def chain_stitches(cells: Sequence[Cell], over: Diagonal, *, alt_first: bool = False, alt_last: bool = False) -> list[Stitch]:
    """A straight chain worked one full cross at a time, in the order given (Lemma 2).

    Every cell after the first is entered where the link from the previous
    one arrives; the first cell is entered at the same corner as the second
    (or, with ``alt_first``, at its other under corner). Every cell before the
    last is left where the link to the next one starts; the last is left at
    the same corner as the one before it (or, with ``alt_last``, at its other
    over corner).
    """
    if len(cells) < 2:
        raise ValueError("a chain has at least two cells")
    links = []
    for a, b in zip(cells, cells[1:]):
        link = chain_link(a, b, over)
        if link is None:
            raise ValueError(f"cells {a} and {b} cannot be linked one cross at a time")
        links.append(link)
    entries = [links[0][1]] + [u for _, u in links]
    exits = [o for o, _ in links] + [links[-1][0]]
    if alt_first:
        entries[0] = other_corner(entries[0])
    if alt_last:
        exits[-1] = other_corner(exits[-1])
    stitches: list[Stitch] = []
    for cell, entry, exit_ in zip(cells, entries, exits):
        stitches.append(Stitch(cell, SegmentRole.UNDER, entry, other_corner(entry)))
        stitches.append(Stitch(cell, SegmentRole.OVER, other_corner(exit_), exit_))
    return stitches


# -- stitches to thread items ------------------------------------------------------------------


def stitch_segment(stitch: Stitch, colour_id: str, over: Diagonal) -> Segment:
    diagonal = over if stitch.role is SegmentRole.OVER else over.other
    return Segment(
        SegmentKind.FULL_CROSS_DIAGONAL, stitch.cell, colour_id, stitch.role, stitch.start_hole, stitch.end_hole,
        diagonal,
    )


def stitch_items(
    stitches: Sequence[Stitch], colour_id: str, over: Diagonal, grid: TravelGrid, what: str, *, strict: bool
) -> tuple[list[Segment | BacksideMove], list[Diagnostic]]:
    """Segments joined by unit orthogonal backside moves, checking every move.

    With ``strict`` (4-connected regions) a move that is not one orthogonal
    step raises :class:`RoutingError`. Otherwise it is replaced by the
    cheapest weighted travel and reported as a ``perfect_fallback`` warning.
    """
    items: list[Segment | BacksideMove] = []
    fallbacks: list[str] = []
    previous: Stitch | None = None
    for stitch in stitches:
        if previous is not None:
            a, b = previous.end_hole, stitch.start_hole
            if step_kind(a, b) is StepKind.ORTHOGONAL:
                items.append(grid.move((a, b)))
            elif strict:
                raise RoutingError(
                    "perfect_construction_failed",
                    f"{what}: the perfect construction gave a backside move {a} to {b} that is not one"
                    " orthogonal step; this is a bug",
                )
            else:
                path = grid.best_travel(a, b, None) if a != b else None
                if path is None:
                    raise RoutingError("no_travel", f"{what}: no backside travel from {a} to {b}")
                items.append(grid.move(path))
                fallbacks.append(f"{a} to {b}")
        items.append(stitch_segment(stitch, colour_id, over))
        previous = stitch
    diagnostics = []
    if fallbacks:
        diagnostics.append(
            Diagnostic(
                Severity.WARNING,
                "perfect_fallback",
                f"{what}: no unit orthogonal connection for {len(fallbacks)} move(s) ({', '.join(fallbacks)});"
                " weighted travel used instead",
            )
        )
    return items, diagnostics


__all__ = [
    "CHAIN_STEPS",
    "PORT_TABLE",
    "EdgePort",
    "Stitch",
    "chain_link",
    "chain_stitches",
    "other_corner",
    "over_corners",
    "parity",
    "route_region",
    "stitch_items",
    "stitch_segment",
    "under_corners",
]
