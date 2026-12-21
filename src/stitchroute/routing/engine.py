"""Route a project: the single-colour routing engine (milestone 2).

1. Split the colour into blocks (:mod:`.blocks`); ornaments are separate
   blocks and never part of a full-cross region.
2. Sequence the full-cross blocks (nearest neighbour, then 2-opt), with travel
   costs counting only full crosses as occupied cells: the ornaments are not
   stitched yet, and removing them cannot change this part of the route.
3. Sequence the ornament blocks after the last full-cross block, with
   diagonal ornaments counted as occupying their cells.
4. Join blocks into threads (strict thread-break rule) and compile the steps.

Projects with more than one colour in use are refused with a
:class:`~stitchroute.core.errors.RoutingError` (``multi_colour_not_supported``):
multi-colour ordering comes in a later milestone.
"""

from __future__ import annotations

from stitchroute.core.errors import RoutingError
from stitchroute.core.model import Project
from stitchroute.core.route import Diagnostic, Route, Severity

from .blocks import assemble, block_ports, decompose, sequence, two_opt
from .compile import compile_route
from .segments import colours_in_use
from .travel import TravelGrid


def route_project(project: Project) -> Route:
    """A complete route for a project with one colour in use."""
    colours = colours_in_use(project)
    if len(colours) > 1:
        raise RoutingError(
            "multi_colour_not_supported",
            f"the project uses {len(colours)} colours ({', '.join(colours)}); this version routes projects"
            " with one colour only (multi-colour ordering is not implemented yet)",
        )
    if not colours:
        return compile_route((), (Diagnostic(Severity.INFO, "nothing_to_route", "the project has no stitches"),))
    colour_id = colours[0]
    over = project.route_settings.over_diagonal
    cross_blocks, ornament_blocks = decompose(project, colour_id)

    cross_grid = TravelGrid.for_project(project, with_ornaments=False)
    crosses = two_opt(sequence([block_ports(b, over) for b in cross_blocks], cross_grid), cross_grid)

    ornament_grid = TravelGrid.for_project(project, with_ornaments=True)
    anchor = crosses[-1].exit if crosses else None
    ornaments = sequence([block_ports(b, over) for b in ornament_blocks], ornament_grid, anchor=anchor, prefer_unit=True)
    ornaments = two_opt(ornaments, ornament_grid, anchor=anchor)

    threads, diagnostics = assemble(
        [(p, cross_grid) for p in crosses] + [(p, ornament_grid) for p in ornaments], colour_id
    )
    return compile_route(threads, diagnostics)


__all__ = ["route_project"]
