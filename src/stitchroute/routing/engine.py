"""Route a project: every colour with the single-colour engine, in palette order.

For each colour in use, in palette order (``Project.colours``):

1. Split the colour into blocks (:mod:`.blocks`); ornaments are separate
   blocks and never part of a full-cross region.
2. Sequence its full-cross blocks (nearest neighbour, then 2-opt) on the
   *full-cross layer*: the non-blank cells are the full crosses of every
   colour, and ornaments are ignored, so removing ornaments cannot change any
   full-cross route.
3. Sequence its ornament blocks after its last full-cross block, on the
   *ornament layer*: the full crosses of every colour plus the diagonal
   ornaments of every colour (orthogonal ornaments occupy no cell).
4. Join its blocks into threads (strict thread-break rule).

Both layers are fixed before any routing starts, so the order in which
colours or ornaments are routed cannot change a travel cost. Threads of
different colours are never joined by backside travel: each colour change
ends a thread and starts a new one, which costs ``colour_change_cost`` and
nothing else. Every colour order has the same number of colour changes, so
palette order is the canonical colour order (until a spatial cross-colour
cost is introduced). Within a colour, the single-colour thread order is kept.
"""

from __future__ import annotations

from stitchroute.core.model import Project
from stitchroute.core.route import Diagnostic, Route, RouteSymmetry, Severity, Thread

from .blocks import assemble, block_ports, connection_cost, decompose, sequence, two_opt
from .compile import compile_route
from .segments import colours_in_use
from .symmetry import ColourPlan, analyse_symmetry, plan_colour
from .travel import TravelGrid


def route_colour(
    project: Project,
    colour_id: str,
    cross_grid: TravelGrid,
    ornament_grid: TravelGrid,
    *,
    first_thread: int = 0,
    plan: ColourPlan | None = None,
) -> tuple[list[Thread], list[Diagnostic]]:
    """The threads of one colour, on the given full-cross and ornament layers.

    ``plan`` fixes the ports and routes of the blocks symmetry copies; without
    it every block is solved on its own.
    """
    over = project.route_settings.over_diagonal
    cross_blocks, ornament_blocks = decompose(project, colour_id)
    fixed = plan.ports if plan is not None else {}

    ports = [fixed.get(b.id) or block_ports(b, over) for b in cross_blocks]
    crosses = two_opt(sequence(ports, cross_grid), cross_grid)
    if fixed and len(ports) > 1:
        # Fixed ports make the direction of a repeat matter: also start from the last block.
        reverse = two_opt(sequence(ports, cross_grid, start=cross_blocks[-1].id), cross_grid)
        if connection_cost(reverse, cross_grid) < connection_cost(crosses, cross_grid):
            crosses = reverse

    anchor = crosses[-1].exit if crosses else None
    ornaments = sequence([block_ports(b, over) for b in ornament_blocks], ornament_grid, anchor=anchor, prefer_unit=True)
    ornaments = two_opt(ornaments, ornament_grid, anchor=anchor)

    threads, diagnostics = assemble(
        [(p, cross_grid) for p in crosses] + [(p, ornament_grid) for p in ornaments], colour_id,
        first_thread=first_thread, fixed_blocks=frozenset(fixed),
    )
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
    cross_grid = TravelGrid.for_project(project, with_ornaments=False)
    ornament_grid = TravelGrid.for_project(project, with_ornaments=True)
    threads: list[Thread] = []
    diagnostics: list[Diagnostic] = []
    copied: list[str] = []
    re_solved: list[str] = []
    for colour_id in colours:
        plan = plan_colour(project, colour_id, analysis, cross_grid)
        colour_threads, colour_diagnostics = route_colour(
            project, colour_id, cross_grid, ornament_grid, first_thread=len(threads), plan=plan
        )
        threads.extend(colour_threads)
        diagnostics.extend(colour_diagnostics)
        copied.extend(plan.copied)
        re_solved.extend(plan.re_solved)
    symmetry = RouteSymmetry(analysis.info, tuple(copied), tuple(re_solved))
    return compile_route(threads, diagnostics, colour_change_cost=settings.colour_change_cost, symmetry=symmetry)


__all__ = ["route_colour", "route_project"]
