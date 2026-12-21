"""Route a project: every colour with the single-colour engine, in palette order.

For each colour in use, in palette order (``Project.colours``):

1. Split the colour into blocks (:mod:`.blocks`); ornaments are separate
   one-segment blocks and never part of a full-cross region.
2. Fix the ports of the blocks symmetry copies (:mod:`.symmetry`).
3. Sequence all its blocks, full crosses and ornaments together (nearest
   neighbour from its first full-cross block, then 2-opt), so ornaments are
   worked along the path (amendment 5).
4. Move each ornament to its cheapest place, between blocks or inside a
   full-cross block (:mod:`.ornaments`), and repeat 2-opt, until neither
   lowers the colour's cost.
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

from stitchroute.core.model import Project
from stitchroute.core.route import Diagnostic, Route, RouteSymmetry, Severity, Thread

from .blocks import Placement, assemble, block_ports, decompose, sequence, two_opt
from .compile import compile_route
from .ornaments import colour_cost, place_ornaments
from .segments import colours_in_use
from .symmetry import ColourPlan, analyse_symmetry, plan_colour
from .travel import TravelGrid

#: Limit on rounds of ornament placement and 2-opt (each round must lower the cost).
MAX_IMPROVEMENT_ROUNDS = 10


def _improve(placements: list[Placement], grid: TravelGrid, frozen: frozenset[str]) -> list[Placement]:
    """2-opt, then ornament placement and 2-opt again while ornaments move."""
    placements = two_opt(placements, grid)
    for _ in range(MAX_IMPROVEMENT_ROUNDS):
        placements, moved = place_ornaments(placements, grid, frozen=frozen)
        if not moved:
            break
        placements = two_opt(placements, grid)
    return placements


def route_colour(
    project: Project,
    colour_id: str,
    grid: TravelGrid,
    *,
    first_thread: int = 0,
    plan: ColourPlan | None = None,
) -> tuple[list[Thread], list[Diagnostic]]:
    """The threads of one colour, travelling on ``grid``.

    ``plan`` fixes the ports and routes of the blocks symmetry copies; without
    it every block is solved on its own.
    """
    over = project.route_settings.over_diagonal
    cross_blocks, ornament_blocks = decompose(project, colour_id)
    fixed = plan.ports if plan is not None else {}
    frozen = frozenset(fixed)

    ports = [fixed.get(b.id) or block_ports(b, over) for b in cross_blocks]
    ports += [block_ports(b, over) for b in ornament_blocks]
    first = min(cross_blocks, key=lambda b: b.key).id if cross_blocks else None
    placements = _improve(sequence(ports, grid, start=first), grid, frozen)
    if fixed and len(cross_blocks) > 1:
        # Fixed ports make the direction of a repeat matter: also start from the last block.
        reverse = _improve(sequence(ports, grid, start=cross_blocks[-1].id), grid, frozen)
        if colour_cost(reverse, grid) < colour_cost(placements, grid):
            placements = reverse

    threads, diagnostics = assemble(placements, grid, colour_id, first_thread=first_thread, fixed_blocks=frozen)
    return threads, (list(plan.diagnostics) if plan is not None else []) + diagnostics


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
    diagnostics: list[Diagnostic] = []
    copied: list[str] = []
    re_solved: list[str] = []
    for colour_id in colours:
        plan = plan_colour(project, colour_id, analysis, grid)
        colour_threads, colour_diagnostics = route_colour(
            project, colour_id, grid, first_thread=len(threads), plan=plan
        )
        threads.extend(colour_threads)
        diagnostics.extend(colour_diagnostics)
        copied.extend(plan.copied)
        re_solved.extend(plan.re_solved)
    symmetry = RouteSymmetry(analysis.info, tuple(copied), tuple(re_solved))
    return compile_route(threads, diagnostics, colour_change_cost=settings.colour_change_cost, symmetry=symmetry)


__all__ = ["MAX_IMPROVEMENT_ROUNDS", "route_colour", "route_project"]
