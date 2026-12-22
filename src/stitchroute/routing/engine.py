"""Route a project: every colour with the single-colour engine, in palette order.

For each colour in use, in palette order (``Project.colours``):

1. Split the colour into blocks (:mod:`.blocks`); ornaments are separate
   one-segment blocks and never part of a full-cross region.
2. Fix the ports of the blocks symmetry copies (:mod:`.symmetry`). Each
   copied orbit's representative is worked from its first entry, or from the
   entry and exit it gets when the colour is sequenced without symmetry; the
   colour is sequenced with both and the cheaper kept (amendment 8).
3. Sequence all its blocks, full crosses and ornaments together (nearest
   neighbour from its first full-cross block, then 2-opt), so ornaments are
   worked along the path (amendment 5).
4. Move each ornament to its cheapest place, between blocks or inside a
   full-cross block (:mod:`.ornaments`), and repeat 2-opt, until neither
   lowers the colour's cost. Then put whole threads in nearest-neighbour
   order (amendment 8).

An outline ornament (an orthogonal ornament on an edge of a full cross)
waits until a cross it borders is complete (amendment 6). A cross of an
earlier colour is complete already; if it borders only crosses of later
colours it cannot wait, and an ``ornament_before_cross`` warning says so.
5. Join its blocks into threads (strict thread-break rule).

All travel uses one occupancy layer, fixed before any routing starts: the
full crosses of every colour plus the diagonal ornaments of every colour
(orthogonal ornaments occupy no cell). So the order in which colours or
ornaments are routed cannot change a travel cost. Threads of different
colours are never joined by backside travel: each colour change ends a
thread and starts a new one, which costs ``colour_change_cost`` and nothing
else. Every colour order has the same number of colour changes, so palette
order is the canonical colour order (until a spatial cross-colour cost is
introduced). Within a colour, the single-colour thread order is kept.
"""

from __future__ import annotations

from stitchroute.core.errors import RoutingError
from stitchroute.core.geometry import cells_beside_step
from stitchroute.core.model import OrnamentKind, Project
from stitchroute.core.route import Diagnostic, Route, RouteSymmetry, Severity, Thread

from .blocks import Block, Placement, Precedence, assemble, block_ports, decompose, order_threads, sequence, two_opt
from .compile import compile_route
from .ornaments import colour_cost, place_ornaments
from .segments import colours_in_use
from .symmetry import ColourPlan, PreferredPorts, analyse_symmetry, plan_colour, repeat_diagnostics
from .travel import TravelGrid

#: Limit on rounds of ornament placement and 2-opt (each round must lower the cost).
MAX_IMPROVEMENT_ROUNDS = 10


def _improve(
    placements: list[Placement], grid: TravelGrid, frozen: frozenset[str], precedence: Precedence
) -> list[Placement]:
    """2-opt, then ornament placement and 2-opt again while ornaments move; then whole threads in nearest order."""
    placements = two_opt(placements, grid, precedence=precedence)
    for _ in range(MAX_IMPROVEMENT_ROUNDS):
        placements, moved = place_ornaments(placements, grid, frozen=frozen, precedence=precedence)
        if not moved:
            break
        placements = two_opt(placements, grid, precedence=precedence)
    return order_threads(placements, grid, precedence=precedence)


def outline_precedence(
    project: Project, colour_id: str, cross_blocks: tuple[Block, ...], ornament_blocks: tuple[Block, ...]
) -> tuple[Precedence, list[Diagnostic]]:
    """Which ornaments of ``colour_id`` wait for a full cross they border, and which cannot.

    An orthogonal ornament borders the full crosses in the two cells beside
    its edge. If one of them is of a colour stitched earlier (palette order),
    it is already there. Otherwise the ornament waits for one of its own
    colour's; if all of them are of later colours, a warning is reported and
    the ornament does not wait.
    """
    used = colours_in_use(project)
    earlier = frozenset(used[: used.index(colour_id)])
    crosses = {cell.position: cell.colour_id for cell in project.cells}
    block_of = {cell: block.id for block in cross_blocks for cell in block.cells}
    support = {}
    diagnostics: list[Diagnostic] = []
    for block in ornament_blocks:
        o = block.ornament
        assert o is not None
        if o.kind is not OrnamentKind.ORTHOGONAL:
            continue
        beside = [c for c in cells_beside_step(o.p1, o.p2) if c in crosses]
        if not beside or any(crosses[c] in earlier for c in beside):
            continue
        own = frozenset(c for c in beside if crosses[c] == colour_id)
        if own:
            support[o.holes] = own
            continue
        later = sorted({crosses[c] for c in beside}, key=used.index)
        diagnostics.append(
            Diagnostic(
                Severity.WARNING,
                "ornament_before_cross",
                f"ornament {o.id} ({colour_id}) borders only full crosses of colours stitched later"
                f" ({', '.join(later)}), so it is worked before them; put {colour_id} after"
                f" {' and '.join(later)} in the palette to stitch it last",
            )
        )
    return Precedence(support, block_of), diagnostics


def free_ports(project: Project, colour_id: str, grid: TravelGrid) -> PreferredPorts:
    """The entry and exit of each block when the colour is sequenced without symmetry (amendment 8)."""
    over = project.route_settings.over_diagonal
    cross_blocks, ornament_blocks = decompose(project, colour_id)
    precedence, _ = outline_precedence(project, colour_id, cross_blocks, ornament_blocks)
    ports = [block_ports(b, over) for b in (*cross_blocks, *ornament_blocks)]
    first = min(cross_blocks, key=lambda b: b.key).id if cross_blocks else None
    placements = _improve(sequence(ports, grid, start=first, precedence=precedence), grid, frozenset(), precedence)
    return {p.block.id: (p.entry, p.exit) for p in placements}


def _sequence_colour(
    project: Project, colour_id: str, grid: TravelGrid, plan: ColourPlan | None
) -> tuple[list[Placement], frozenset[str], list[Diagnostic]]:
    """Steps 1 to 4 for one colour: its placed blocks, the ids of those with fixed ports, and warnings."""
    over = project.route_settings.over_diagonal
    cross_blocks, ornament_blocks = decompose(project, colour_id)
    fixed = plan.ports if plan is not None else {}
    frozen = frozenset(fixed)

    precedence, warnings = outline_precedence(project, colour_id, cross_blocks, ornament_blocks)

    ports = [fixed.get(b.id) or block_ports(b, over) for b in cross_blocks]
    ports += [block_ports(b, over) for b in ornament_blocks]
    first = min(cross_blocks, key=lambda b: b.key).id if cross_blocks else None
    placements = _improve(sequence(ports, grid, start=first, precedence=precedence), grid, frozen, precedence)
    if fixed and len(cross_blocks) > 1:
        # Fixed ports make the direction of a repeat matter: also start from the last block.
        reverse = sequence(ports, grid, start=cross_blocks[-1].id, precedence=precedence)
        reverse = _improve(reverse, grid, frozen, precedence)
        if colour_cost(reverse, grid) < colour_cost(placements, grid):
            placements = reverse
    assert precedence.holds([p.ports for p in placements])
    return placements, frozen, warnings


def route_colour(
    project: Project,
    colour_id: str,
    grid: TravelGrid,
    *,
    first_thread: int = 0,
    plan: ColourPlan | None = None,
    alternative: ColourPlan | None = None,
) -> tuple[list[Thread], list[Diagnostic]]:
    """The threads of one colour, travelling on ``grid``.

    ``plan`` fixes the ports and routes of the blocks symmetry copies; without
    it every block is solved on its own. ``alternative`` copies the same
    blocks with other representative ports (amendment 8): the colour is
    sequenced with both, and the alternative is kept only if it is strictly
    cheaper.
    """
    placements, frozen, warnings = _sequence_colour(project, colour_id, grid, plan)
    if alternative is not None:
        assert plan is not None and frozenset(alternative.ports) == frozen
        other, _, _ = _sequence_colour(project, colour_id, grid, alternative)
        if colour_cost(other, grid) < colour_cost(placements, grid):
            placements = other
    threads, diagnostics = assemble(placements, grid, colour_id, first_thread=first_thread, fixed_blocks=frozen)
    return threads, (list(plan.diagnostics) if plan is not None else []) + warnings + diagnostics


def route_project(project: Project) -> Route:
    """A complete route: the colours in palette order, each colour's threads in the order it was routed."""
    settings = project.route_settings
    colours = colours_in_use(project)
    if not colours:
        nothing = Diagnostic(Severity.INFO, "nothing_to_route", "the project has no stitches")
        return compile_route(
            (), (nothing,), colour_change_cost=settings.colour_change_cost, symmetry=RouteSymmetry()
        )
    analysis = analyse_symmetry(project)
    grid = TravelGrid.for_project(project)
    threads: list[Thread] = []
    diagnostics: list[Diagnostic] = repeat_diagnostics(project, analysis)
    copied: list[str] = []
    re_solved: list[str] = []
    for colour_id in colours:
        plan = plan_colour(project, colour_id, analysis, grid)
        alternative = None
        if plan.ports:
            try:
                alternative = plan_colour(
                    project, colour_id, analysis, grid, preferred=lambda c=colour_id: free_ports(project, c, grid)
                )
            except RoutingError:
                pass  # an alternative whose copies fail a check is only dropped: the default plan stands
            if alternative is not None and (
                alternative.ports == plan.ports or frozenset(alternative.ports) != frozenset(plan.ports)
            ):
                alternative = None  # the same, or it copies other blocks (a copy skipped in one plan only)
        colour_threads, colour_diagnostics = route_colour(
            project, colour_id, grid, first_thread=len(threads), plan=plan, alternative=alternative
        )
        threads.extend(colour_threads)
        diagnostics.extend(colour_diagnostics)
        copied.extend(plan.copied)
        re_solved.extend(plan.re_solved)
    symmetry = RouteSymmetry(analysis.info, tuple(copied), tuple(re_solved))
    return compile_route(threads, diagnostics, colour_change_cost=settings.colour_change_cost, symmetry=symmetry)


__all__ = ["MAX_IMPROVEMENT_ROUNDS", "free_ports", "outline_precedence", "route_colour", "route_project"]
