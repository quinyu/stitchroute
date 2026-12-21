"""Test helpers: small fixed patterns and a simple valid route builder.

These are test oracles, not the router.
"""

from __future__ import annotations

from stitchroute.core.geometry import Point, Segment
from stitchroute.core.model import Colour, Ornament, Project
from stitchroute.core.route import Route, Stitch, Thread

RED = Colour("red", "Red", "#cc0000", "X")
BLUE = Colour("blue", "Blue", "#0000cc", "O")
GOLD = Colour("gold", "Gold", "#ddaa00", "*")


def two_colour_project() -> Project:
    """5x4: a red 2x2 block, a blue row, a gold backstitch and a gold half stitch."""
    project = Project(5, 4, name="Two colours", colours=[RED, BLUE, GOLD])
    for x, y in ((1, 0), (2, 0), (1, 1), (2, 1)):
        project.set_cell(x, y, "red")
    for x in range(5):
        project.set_cell(x, 3, "blue")
    project.add_ornament(Ornament(Point(1, 2), Point(2, 2), "gold"))  # orthogonal backstitch
    project.add_ornament(Ornament(Point(4, 1), Point(5, 2), "gold"))  # "\" in empty cell (4,1)
    return project


def reference_route(project: Project) -> Route:
    """A valid, deliberately naive route.

    One thread per colour in palette order; crosses row-major, under-diagonal
    then over-diagonal; then ornaments. Each stitch is reversed if needed so
    the needle never comes straight back up the hole it just went down.
    """
    settings = project.route_settings
    threads = []
    for colour in project.colours:
        segments: list[Segment] = []
        for cell in project.cells:
            if cell.colour_id == colour.id:
                segments.append(cell.diagonal(settings.under_diagonal))
                segments.append(cell.diagonal(settings.over_diagonal))
        segments.extend(o.segment for o in project.ornaments if o.colour_id == colour.id)
        if not segments:
            continue
        stitches: list[Stitch] = []
        previous_end: Point | None = None
        for segment in segments:
            start, end = segment.a, segment.b
            if start == previous_end:
                start, end = end, start
            stitches.append(Stitch(start, end))
            previous_end = end
        threads.append(Thread(colour.id, tuple(stitches)))
    return Route.of(threads)


def map_project(project: Project, width: int, height: int, cell_map, point_map) -> Project:
    """A copy of ``project`` with every cell and hole moved by the given maps."""
    result = Project(width, height, name=project.name, colours=project.colours, route_settings=project.route_settings)
    for cell in project.cells:
        x, y = cell_map(cell.x, cell.y)
        result.set_cell(x, y, cell.colour_id)
    for ornament in project.ornaments:
        result.add_ornament(Ornament(point_map(ornament.a), point_map(ornament.b), ornament.colour_id))
    return result


def map_route(route: Route, point_map) -> Route:
    return Route.of(
        Thread(t.colour_id, tuple(Stitch(point_map(s.start), point_map(s.end)) for s in t.stitches))
        for t in route.threads
    )
