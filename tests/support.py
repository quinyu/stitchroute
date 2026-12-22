"""Test helpers: small fixed patterns and a simple valid route builder.

These are test oracles, not the router: travel paths are plain king-move
paths and every unit step costs 1.
"""

from __future__ import annotations

import importlib.util
from collections.abc import Callable, Iterable
from pathlib import Path
from types import ModuleType

from stitchroute.core.geometry import Hole
from stitchroute.core.model import Colour, Ornament, OrnamentKind, Project, Segment
from stitchroute.core.route import BacksideMove, CostBreakdown, Route, Thread
from stitchroute.routing.blocks import BlockKind, decompose
from stitchroute.routing.compile import compile_route
from stitchroute.routing.segments import colours_in_use

ROOT = Path(__file__).resolve().parent.parent

RED = Colour("red", "Red", "#cc0000", "circle", "321")
BLUE = Colour("blue", "Blue", "#0000cc", "square")
GOLD = Colour("gold", "Gold", "#ddaa00", "diamond")


def H(x: int, y: int) -> Hole:
    return Hole(x, y)


def two_colour_project() -> Project:
    """5x4: a red 2x2 block, a blue row, a gold backstitch and a gold half stitch."""
    project = Project(5, 4, name="Two colours", colours=[RED, BLUE, GOLD])
    for x, y in ((1, 0), (2, 0), (1, 1), (2, 1)):
        project.set_cell(x, y, "red")
    for x in range(5):
        project.set_cell(x, 3, "blue")
    project.add_ornament(Ornament("o1", OrnamentKind.ORTHOGONAL, "gold", H(1, 2), H(2, 2)))
    project.add_ornament(Ornament("o2", OrnamentKind.DIAGONAL, "gold", H(4, 1), H(5, 2)))  # "\" in cell (4, 1)
    return project


def king_path(a: Hole, b: Hole) -> tuple[Hole, ...]:
    """Diagonal unit steps while both coordinates differ, then orthogonal ones."""
    path = [a]
    x, y = a.x, a.y
    while (x, y) != (b.x, b.y):
        x += (b.x > x) - (b.x < x)
        y += (b.y > y) - (b.y < y)
        path.append(Hole(x, y))
    return tuple(path)


def move(*holes: Hole) -> BacksideMove:
    """A backside move along the given holes (or a king path if two are given), cost 1 per step."""
    path = king_path(*holes) if len(holes) == 2 else tuple(holes)
    return BacksideMove(path, (1,) * (len(path) - 1))


def thread(colour_id: str, items: Iterable[Segment | BacksideMove]) -> Thread:
    """A thread with a cost breakdown that totals its moves' costs."""
    items = tuple(items)
    total = sum(item.cost for item in items if isinstance(item, BacksideMove))
    return Thread(colour_id, items, CostBreakdown(step_cost=total))


def connect(colour_id: str, segments: Iterable[Segment]) -> Thread:
    """Thread the segments in order, reversing any that would start where the previous one ended."""
    items: list[Segment | BacksideMove] = []
    previous: Segment | None = None
    for segment in segments:
        if previous is not None:
            if segment.p1 == previous.p2:
                segment = segment.reversed()
            items.append(move(previous.p2, segment.p1))
        items.append(segment)
        previous = segment
    return thread(colour_id, items)


def reference_route(project: Project) -> Route:
    """A valid, deliberately naive route: one thread per colour, segments in canonical order."""
    threads = []
    for colour in project.colours:
        segments = [s for s in project.segments() if s.colour_id == colour.id]
        if segments:
            threads.append(connect(colour.id, segments))
    return compile_route(threads)


def map_project(
    project: Project,
    width: int,
    height: int,
    cell_map: Callable[[int, int], tuple[int, int]],
    hole_map: Callable[[Hole], Hole],
) -> Project:
    """A copy of ``project`` with every cell and hole moved by the given maps."""
    result = Project(
        width, height, name=project.name, fabric_count=project.fabric_count,
        colours=project.colours, route_settings=project.route_settings,
    )
    for cell in project.cells:
        result.set_cell(*cell_map(cell.x, cell.y), cell.colour_id)
    for o in project.ornaments:
        result.add_ornament(Ornament(o.id, o.kind, o.colour_id, hole_map(o.p1), hole_map(o.p2)))
    return result


def map_route(route: Route, hole_map: Callable[[Hole], Hole], cell_map) -> Route:
    """Move every hole of the route; segments keep their stated role and orientation (a blind copy)."""
    threads = []
    for t in route.threads:
        items: list[Segment | BacksideMove] = []
        for item in t.items:
            if isinstance(item, Segment):
                cell = None if item.cell is None else cell_map(*item.cell)
                items.append(
                    Segment(item.kind, cell, item.colour_id, item.role, hole_map(item.p1), hole_map(item.p2), item.orientation)
                )
            else:
                items.append(BacksideMove(tuple(hole_map(h) for h in item.path), item.step_costs))
        threads.append(Thread(t.colour_id, tuple(items), t.cost_breakdown))
    return compile_route(threads)


def load_fixture_tool(name: str) -> ModuleType:
    """The generator script ``tools/make_<name>.py`` of a text-grid fixture, loaded as a module."""
    spec = importlib.util.spec_from_file_location(f"make_{name}", ROOT / "tools" / f"make_{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def moves_inside_regions(project: Project, route: Route) -> dict[str, list[BacksideMove]]:
    """The backside moves between the first and last stitch of each solid block or single cross, by block id.

    Every such 4-connected region must be stitched in one run of one thread.
    """
    found: dict[str, list[BacksideMove]] = {}
    for colour_id in colours_in_use(project):
        for block in decompose(project, colour_id)[0]:
            if block.kind not in (BlockKind.SOLID, BlockKind.SINGLE):
                continue
            cells = set(block.cells)
            thread = next(t for t in route.threads if any(isinstance(i, Segment) and i.cell in cells for i in t.items))
            positions = [k for k, i in enumerate(thread.items) if isinstance(i, Segment) and i.cell in cells]
            run = thread.items[positions[0] : positions[-1] + 1]
            assert sum(isinstance(i, Segment) for i in run) == 2 * len(cells), f"{block.id} is not one run"
            found[block.id] = [i for i in run if isinstance(i, BacksideMove)]
    return found
