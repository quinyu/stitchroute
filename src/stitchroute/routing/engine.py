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
from stitchroute.core.route import Diagnostic, Route, Severity, Thread

from .blocks import assemble, block_ports, decompose, sequence, two_opt
from .compile import compile_route
from .segments import colours_in_use
from .travel import TravelGrid


def route_colour(
    project: Project, colour_id: str, cross_grid: TravelGrid, ornament_grid: TravelGrid, *, first_thread: int = 0
) -> tuple[list[Thread], list[Diagnostic]]:
    """The threads of one colour, on the given full-cross and ornament layers."""
    over = project.route_settings.over_diagonal
    cross_blocks, ornament_blocks = decompose(project, colour_id)

    crosses = two_opt(sequence([block_ports(b, over) for b in cross_blocks], cross_grid), cross_grid)

    anchor = crosses[-1].exit if crosses else None
    ornaments = sequence([block_ports(b, over) for b in ornament_blocks], ornament_grid, anchor=anchor, prefer_unit=True)
    ornaments = two_opt(ornaments, ornament_grid, anchor=anchor)

    return assemble(
        [(p, cross_grid) for p in crosses] + [(p, ornament_grid) for p in ornaments], colour_id,
        first_thread=first_thread,
    )


def route_project(project: Project) -> Route:
    """A complete route: the colours in palette order, each colour's threads in the order it was routed."""
    settings = project.route_settings
    colours = colours_in_use(project)
    if not colours:
        nothing = Diagnostic(Severity.INFO, "nothing_to_route", "the project has no stitches")
        return compile_route((), (nothing,), colour_change_cost=settings.colour_change_cost)
    cross_grid = TravelGrid.for_project(project, with_ornaments=False)
    ornament_grid = TravelGrid.for_project(project, with_ornaments=True)
    threads: list[Thread] = []
    diagnostics: list[Diagnostic] = []
    for colour_id in colours:
        colour_threads, colour_diagnostics = route_colour(
            project, colour_id, cross_grid, ornament_grid, first_thread=len(threads)
        )
        threads.extend(colour_threads)
        diagnostics.extend(colour_diagnostics)
    return compile_route(threads, diagnostics, colour_change_cost=settings.colour_change_cost)


__all__ = ["route_colour", "route_project"]
