"""Selections of cells, and the shapes a pattern's stitches make (SPEC amendment 28).

A selection is a set of cells, stitched or not, as the editor's selection tools make it: a rectangle, a lasso (the
cells whose middles lie inside a freehand outline), a square brush, or the wand, which takes a whole shape.

A shape is a group of stitches near enough to each other: each stitch takes the cells it goes with (a full cross or
a diagonal ornament its cell, a straight ornament the cells on both sides of it, see
:func:`stitchroute.routing.regions.ornament_cells`), and two taken cells are in one shape when no more than ``gap``
empty cells lie between them, across, down or slanting. With a gap of 1 the dots of a Ё stay with the letter. A
shape's cells are the cells its stitches take and the empty cells it closes in (the middle of an О), those another
shape takes or closes in first excepted.

:func:`split_regions` makes one region of each shape, numbered line by line: shapes whose rows overlap form a line,
lines go from the top down, and each line from left to right.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence

from stitchroute.core.model import Project, Region
from stitchroute.routing.regions import ornament_cells

CellKey = tuple[int, int]

#: The square brush sizes the editor offers, in cells a side.
BRUSH_SIZES = (1, 2, 3, 5)
#: The largest gap, in empty cells, a shape may have between its stitches.
MAX_GAP = 5


def rectangle(a: CellKey, b: CellKey, width: int, height: int) -> frozenset[CellKey]:
    """The cells of the box with corners ``a`` and ``b``, both included, that lie on the grid."""
    x0, x1 = sorted((a[0], b[0]))
    y0, y1 = sorted((a[1], b[1]))
    return frozenset(
        (x, y) for x in range(max(x0, 0), min(x1, width - 1) + 1) for y in range(max(y0, 0), min(y1, height - 1) + 1)
    )


def brush(centre: CellKey, size: int, width: int, height: int) -> frozenset[CellKey]:
    """The cells of a square brush ``size`` cells a side at ``centre`` (an even size reaches one more cell right and
    down), on the grid."""
    x, y = centre
    low = (size - 1) // 2
    return rectangle((x - low, y - low), (x - low + size - 1, y - low + size - 1), width, height)


def lasso(points: Sequence[tuple[float, float]], width: int, height: int) -> frozenset[CellKey]:
    """The cells on the grid whose middles lie inside the outline through ``points`` (in cells, ``(0, 0)`` the grid's
    top left corner), closed from the last point back to the first; even-odd, so a loop drawn twice cancels."""
    if len(points) < 3:
        return frozenset()
    ys = [p[1] for p in points]
    edges = list(zip(points, list(points[1:]) + list(points[:1])))
    found = set()
    for y in range(max(math.floor(min(ys)), 0), min(math.ceil(max(ys)), height)):
        cy = y + 0.5
        crossings = sorted(
            ax + (cy - ay) * (bx - ax) / (by - ay) for (ax, ay), (bx, by) in edges if (ay <= cy) != (by <= cy)
        )
        for left, right in zip(crossings[::2], crossings[1::2]):
            first = max(math.floor(left - 0.5) + 1, 0)  # the first cell whose middle lies right of ``left``
            last = min(math.ceil(right - 0.5) - 1, width - 1)  # the last whose middle lies left of ``right``
            found.update((x, y) for x in range(first, last + 1))
    return frozenset(found)


def taken_cells(project: Project) -> set[CellKey]:
    """The cells the stitches go with, on the grid (see the module notes)."""
    taken = {c.position for c in project.cells}
    for ornament in project.ornaments:
        taken.update(c for c in ornament_cells(ornament) if project.contains_cell(*c))
    return taken


def _groups(taken: set[CellKey], gap: int) -> list[set[CellKey]]:
    reach = gap + 1
    parent = {c: c for c in taken}

    def root(c: CellKey) -> CellKey:
        while parent[c] != c:
            parent[c] = parent[parent[c]]
            c = parent[c]
        return c

    for x, y in sorted(taken):
        for dx in range(-reach, reach + 1):
            for dy in range(-reach, reach + 1):
                other = (x + dx, y + dy)
                if other in parent:
                    a, b = root((x, y)), root(other)
                    if a != b:
                        parent[max(a, b)] = min(a, b)
    groups: dict[CellKey, set[CellKey]] = {}
    for c in taken:
        groups.setdefault(root(c), set()).add(c)
    return list(groups.values())


def _closed_in(group: set[CellKey], blocked: set[CellKey]) -> set[CellKey]:
    """The cells not in ``blocked`` inside ``group``'s box that cannot reach the box's edge without crossing it."""
    xs = [x for x, _ in group]
    ys = [y for _, y in group]
    x0, x1, y0, y1 = min(xs) - 1, max(xs) + 1, min(ys) - 1, max(ys) + 1
    outside = set()
    todo = [(x0, y) for y in range(y0, y1 + 1)] + [(x1, y) for y in range(y0, y1 + 1)]
    todo += [(x, y0) for x in range(x0, x1 + 1)] + [(x, y1) for x in range(x0, x1 + 1)]
    while todo:
        c = todo.pop()
        if c in outside or c in group or not (x0 <= c[0] <= x1 and y0 <= c[1] <= y1):
            continue
        outside.add(c)
        x, y = c
        todo += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    return {
        (x, y) for x in range(x0 + 1, x1) for y in range(y0 + 1, y1)
        if (x, y) not in outside and (x, y) not in group and (x, y) not in blocked
    }


def _line_order(groups: list[set[CellKey]]) -> list[set[CellKey]]:
    """Shapes line by line: those whose rows overlap form a line; lines from the top, each from the left."""
    spans = sorted(groups, key=lambda g: (min(y for _, y in g), min(x for x, _ in g)))
    lines: list[list[set[CellKey]]] = []
    bottom = -1
    for group in spans:
        top = min(y for _, y in group)
        if not lines or top > bottom:
            lines.append([])
            bottom = -1
        lines[-1].append(group)
        bottom = max(bottom, max(y for _, y in group))
    return [g for line in lines for g in sorted(line, key=lambda g: (min(x for x, _ in g), min(y for _, y in g)))]


def shapes(project: Project, gap: int = 1) -> list[frozenset[CellKey]]:
    """The pattern's shapes with this ``gap`` (0 to :data:`MAX_GAP` empty cells), line by line, each the cells its
    stitches take and those it closes in (see the module notes)."""
    if not 0 <= gap <= MAX_GAP:
        raise ValueError(f"a gap is 0 to {MAX_GAP} empty cells, not {gap}")
    taken = taken_cells(project)
    ordered = _line_order(_groups(taken, gap))
    blocked = set(taken)
    found = []
    for group in ordered:
        inner = _closed_in(group, blocked)
        blocked |= inner
        found.append(frozenset(group | inner))
    return found


def shape_at(project: Project, cell: CellKey, gap: int = 1) -> frozenset[CellKey]:
    """The shape that holds ``cell`` (see :func:`shapes`), or no cells."""
    for shape in shapes(project, gap):
        if cell in shape:
            return shape
    return frozenset()


def split_regions(project: Project, gap: int = 1, names: Iterable[str] | None = None) -> tuple[Region, ...]:
    """One region for each shape (see :func:`shapes`), in line order, named ``names`` in turn, then 1, 2, 3, ...
    (the numbers ``names`` uses skipped)."""
    given = list(names) if names is not None else []
    found = shapes(project, gap)
    taken = set(given)
    labels = given[: len(found)]
    number = 0
    while len(labels) < len(found):
        number += 1
        if str(number) not in taken:
            labels.append(str(number))
    return tuple(Region(name, cells) for name, cells in zip(labels, found))


def next_region_name(names: Sequence[str]) -> str:
    """A name for a new region: the letter after the last region's, where that is a single letter and the next is
    free; else the smallest number not taken."""
    taken = set(names)
    if names and len(names[-1]) == 1 and names[-1].isalpha():
        following = chr(ord(names[-1]) + 1)
        if following.isalpha() and following not in taken:
            return following
    number = 1
    while str(number) in taken:
        number += 1
    return str(number)


def outline(cells: Iterable[CellKey]) -> list[tuple[tuple[int, int], tuple[int, int]]]:
    """The unit grid edges between a cell in ``cells`` and one not in them, each as two corners ``(x, y)``: what the
    editor draws round a selection or a region."""
    inside = set(cells)
    edges = []
    for x, y in sorted(inside, key=lambda c: (c[1], c[0])):
        if (x, y - 1) not in inside:
            edges.append(((x, y), (x + 1, y)))
        if (x, y + 1) not in inside:
            edges.append(((x, y + 1), (x + 1, y + 1)))
        if (x - 1, y) not in inside:
            edges.append(((x, y), (x, y + 1)))
        if (x + 1, y) not in inside:
            edges.append(((x + 1, y), (x + 1, y + 1)))
    return edges


__all__ = [
    "BRUSH_SIZES",
    "MAX_GAP",
    "brush",
    "lasso",
    "next_region_name",
    "outline",
    "rectangle",
    "shape_at",
    "shapes",
    "split_regions",
    "taken_cells",
]
