"""Routing a pattern region by region, or a selection of its cells alone (SPEC amendment 28).

A region (:class:`~stitchroute.core.model.Region`) is a set of cells, stitched or not. A full cross or a diagonal
ornament goes with the region that holds its cell; a straight ornament with the region that holds a cell on either
side of it, the first such region in ``Project.regions`` where there are two, which a ``region_border_stitch``
warning reports. Stitches in no region form one more part, routed after the regions.

Each part is routed as a pattern of its own: its stitches alone on the pattern's grid, with the kept repeats that lie
wholly inside it. The other parts count as bare fabric, so a thread never travels from one region to another and a
letter is routed as it would be by itself, its own symmetry included. The parts' routes are put one after another:
the regions in order, then the rest. Each thread names its region (``Thread.region``; ``None`` for the rest), each
diagnostic starts with the part's name, and the copied and re-solved blocks are listed with it; a route by regions
reports no band symmetry of its own, as each part's is found in that part alone.

A selection of cells is routed the same way, as a part on its own (:func:`route_cells`).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Iterable

from stitchroute.core.model import Ornament, Project, Repeat, RepeatAxis, SymmetryInfo
from stitchroute.core.route import Diagnostic, Route, RouteSymmetry, Severity, Thread

from .compile import compile_route

CellKey = tuple[int, int]

#: The name diagnostics give the stitches in no region.
REST = "outside the regions"


def ornament_cells(ornament: Ornament) -> tuple[CellKey, ...]:
    """The cells an ornament goes with: a diagonal one's cell, or the cells on both sides of a straight one, those
    outside the grid included (the caller decides what they count as)."""
    located = ornament.diagonal_cell()
    if located is not None:
        return (located[0],)
    a, b = ornament.p1, ornament.p2
    x, y = min(a.x, b.x), min(a.y, b.y)
    if a.y == b.y:  # along the edge from (x, y) to (x + 1, y)
        return ((x, y - 1), (x, y))
    return ((x - 1, y), (x, y))


def _blank(project: Project, width: int, height: int) -> Project:
    return Project(width, height, name=project.name, fabric_count=project.fabric_count, colours=project.colours,
                   route_settings=project.route_settings)


def _repeat_cells(repeat: Repeat) -> Iterable[CellKey]:
    first, last = repeat.extent[0] // 2, (repeat.extent[1] - 1) // 2
    for along in range(first, last + 1):
        for across in range(repeat.band[0], repeat.band[1] + 1):
            yield (along, across) if repeat.axis is RepeatAxis.ACROSS else (across, along)


def part_project(project: Project, inside: Callable[[int, int], bool], ornaments: Iterable[Ornament] | None = None
                 ) -> Project:
    """A copy of ``project`` on the same grid holding only the stitches of the part ``inside`` tells: the full
    crosses in its cells and ``ornaments`` (by default those with a cell of the part, see :func:`ornament_cells`),
    with the kept repeats that lie wholly inside it. It has no regions."""
    new = _blank(project, project.width, project.height)
    new.repeats = [r for r in project.repeats if all(inside(x, y) for x, y in _repeat_cells(r))]
    for cell in project.cells:
        if inside(cell.x, cell.y):
            new.set_cell(cell.x, cell.y, cell.colour_id)
    if ornaments is None:
        ornaments = [o for o in project.ornaments if any(inside(x, y) for x, y in ornament_cells(o))]
    for ornament in ornaments:
        new.add_ornament(ornament)
    return new


def selection_project(project: Project, cells: Iterable[CellKey]) -> Project:
    """The part of ``project`` in ``cells`` (see :func:`part_project`)."""
    chosen = frozenset(cells)
    return part_project(project, lambda x, y: (x, y) in chosen)


class Parts:
    """Which stitches go with which region of a project, and the straight ornaments between two regions."""

    def __init__(self, project: Project) -> None:
        self.project = project
        self.owner: dict[CellKey, int] = {}
        for index, region in enumerate(project.regions):
            for cell in region.cells:
                self.owner[cell] = index
        self.ornaments: dict[int | None, list[Ornament]] = {}
        self.border: list[tuple[Ornament, int, int]] = []
        for ornament in project.ornaments:
            found = sorted({self.owner[c] for c in ornament_cells(ornament) if c in self.owner})
            self.ornaments.setdefault(found[0] if found else None, []).append(ornament)
            if len(found) > 1:
                self.border.append((ornament, found[0], found[1]))

    def project_of(self, index: int | None) -> Project:
        """Region ``index``'s stitches (``None``: those in no region) on the project's grid."""
        def inside(x: int, y: int) -> bool:
            return self.owner.get((x, y)) == index

        return part_project(self.project, inside, self.ornaments.get(index, []))

    def border_notes(self) -> list[Diagnostic]:
        names = [r.name for r in self.project.regions]
        return [
            Diagnostic(
                Severity.WARNING,
                "region_border_stitch",
                f"ornament {o.id} {o.p1}-{o.p2} lies between regions {names[a]!r} and {names[b]!r}; it goes with"
                f" {names[a]!r}, the first of them (move a region's edge or the regions' order to change that)",
            )
            for o, a, b in self.border
        ]


class _Routed:
    def __init__(self) -> None:
        self.threads: list[Thread] = []
        self.diagnostics: list[Diagnostic] = []
        self.copied: list[str] = []
        self.re_solved: list[str] = []

    def add(self, part: Project, region: str | None, label: str) -> None:
        """Route ``part`` on its own and add its route."""
        from .engine import route_project  # the engine routes a pattern with regions by calling here

        if not part.cells and not part.ornaments:
            return
        route = route_project(part)
        self.threads += [dataclasses.replace(t, region=region) for t in route.threads]
        self.diagnostics += [Diagnostic(d.severity, d.code, f"{label}: {d.message}") for d in route.diagnostics]
        if route.symmetry is not None:
            self.copied += [f"{label}: {b}" for b in route.symmetry.copied_blocks]
            self.re_solved += [f"{label}: {b}" for b in route.symmetry.re_solved_blocks]

    def route(self, project: Project, notes: list[Diagnostic]) -> Route:
        diagnostics = notes + self.diagnostics
        if not self.threads:
            diagnostics.append(Diagnostic(Severity.INFO, "nothing_to_route", "the project has no stitches"))
        symmetry = RouteSymmetry(SymmetryInfo(), tuple(self.copied), tuple(self.re_solved))
        return compile_route(self.threads, diagnostics, colour_change_cost=project.route_settings.colour_change_cost,
                             symmetry=symmetry)


def route_by_regions(project: Project) -> Route:
    """The route of a project with regions: each region on its own, in order, then the stitches in none."""
    parts = Parts(project)
    routed = _Routed()
    for index, region in enumerate(project.regions):
        routed.add(parts.project_of(index), region.name, f"region {region.name!r}")
    routed.add(parts.project_of(None), None, REST)
    return routed.route(project, parts.border_notes())


def region_project(project: Project, name: str) -> Project:
    """Region ``name``'s stitches on the project's grid: what :func:`route_region` routes, to check its route
    against. Raises ``KeyError`` for a region the project does not have."""
    names = [r.name for r in project.regions]
    if name not in names:
        raise KeyError(name)
    return Parts(project).project_of(names.index(name))


def route_region(project: Project, name: str) -> Route:
    """The route of region ``name`` alone, as it is in the project's route by regions."""
    names = [r.name for r in project.regions]
    parts = Parts(project)
    index = names.index(name)
    routed = _Routed()
    routed.add(parts.project_of(index), name, f"region {name!r}")
    notes = [n for n, (_, a, b) in zip(parts.border_notes(), parts.border) if index in (a, b)]
    return routed.route(project, notes)


def route_cells(project: Project, cells: Iterable[CellKey]) -> tuple[Route, Project]:
    """The route of the stitches in ``cells`` alone, as a pattern of their own, and the part of ``project`` it is
    the route of (on the project's grid, for checking and showing it)."""
    part = selection_project(project, cells)
    routed = _Routed()
    routed.add(part, None, "selection")
    return routed.route(project, []), part


__all__ = [
    "REST",
    "Parts",
    "ornament_cells",
    "part_project",
    "region_project",
    "route_by_regions",
    "route_cells",
    "route_region",
    "selection_project",
]
