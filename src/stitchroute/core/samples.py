"""Built-in sample projects (used by the GUI placeholder and by tests)."""

from __future__ import annotations

from .geometry import Diagonal, Point
from .model import Colour, Ornament, Project


def demo_project() -> Project:
    """An 8x8, three-colour motif with mirror symmetry.

    A rose diamond inside a leaf-green border, a gold backstitch square around
    the centre and gold half-stitch ornaments in the four inner corners.
    """
    project = Project(
        8,
        8,
        name="Demo diamond",
        colours=[
            Colour("rose", "Rose", "#c2185b", "X"),
            Colour("leaf", "Leaf green", "#2e7d32", "O"),
            Colour("gold", "Gold", "#f9a825", "*"),
        ],
    )
    for y in range(8):
        for x in range(8):
            if x in (0, 7) or y in (0, 7):
                project.set_cell(x, y, "leaf")
            elif abs(2 * x - 7) + abs(2 * y - 7) <= 6:
                project.set_cell(x, y, "rose")
    square = [Point(3, 3), Point(4, 3), Point(5, 3), Point(5, 4), Point(5, 5), Point(4, 5), Point(3, 5), Point(3, 4)]
    for a, b in zip(square, square[1:] + square[:1]):
        project.add_ornament(Ornament(a, b, "gold"))
    for (x, y), diagonal in (
        ((1, 1), Diagonal.BACKSLASH),
        ((6, 1), Diagonal.SLASH),
        ((1, 6), Diagonal.SLASH),
        ((6, 6), Diagonal.BACKSLASH),
    ):
        segment = diagonal.segment(x, y)
        project.add_ornament(Ornament(segment.a, segment.b, "gold"))
    return project
