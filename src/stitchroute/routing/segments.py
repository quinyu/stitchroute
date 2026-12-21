"""Atomic front segments of one colour.

Every full-cross cell gives two segments, its under-diagonal and its
over-diagonal; which is which follows the project-wide ``over_diagonal``
(``backslash``: over is NW-SE and under NE-SW; ``slash``: over is NE-SW and
under NW-SE). Every ornament is one segment with role ``ornament``.

Segments are listed with ``p1 < p2``; a route works each in one direction.
"""

from __future__ import annotations

from stitchroute.core.geometry import Diagonal
from stitchroute.core.model import Ornament, Project, Segment, SegmentKind, SegmentRole


def colours_in_use(project: Project) -> tuple[str, ...]:
    """Palette colours that have at least one full cross or ornament, in palette order."""
    used = {cell.colour_id for cell in project.cells} | {o.colour_id for o in project.ornaments}
    return tuple(colour.id for colour in project.colours if colour.id in used)


def cross_segment(cell: tuple[int, int], colour_id: str, role: SegmentRole, diagonal: Diagonal) -> Segment:
    holes = diagonal.hole_pair(*cell)
    return Segment(SegmentKind.FULL_CROSS_DIAGONAL, cell, colour_id, role, holes.a, holes.b, diagonal)


def cross_segments(project: Project, cell: tuple[int, int]) -> tuple[Segment, Segment]:
    """The under- and over-diagonal segments of the full cross in ``cell``."""
    found = project.cell_at(*cell)
    if found is None:
        raise KeyError(f"no full cross in cell {cell}")
    settings = project.route_settings
    return (
        cross_segment(cell, found.colour_id, SegmentRole.UNDER, settings.under_diagonal),
        cross_segment(cell, found.colour_id, SegmentRole.OVER, settings.over_diagonal),
    )


def ornament_segment(ornament: Ornament) -> Segment:
    return Segment(
        SegmentKind.ORNAMENT, None, ornament.colour_id, SegmentRole.ORNAMENT, ornament.p1, ornament.p2,
        ornament.orientation,
    )


def colour_segments(project: Project, colour_id: str) -> tuple[Segment, ...]:
    """All segments of one colour: full crosses row-major (under, then over), then ornaments."""
    segments: list[Segment] = []
    for cell in project.cells:
        if cell.colour_id == colour_id:
            segments.extend(cross_segments(project, cell.position))
    segments.extend(ornament_segment(o) for o in project.ornaments if o.colour_id == colour_id)
    return tuple(segments)


__all__ = ["colour_segments", "colours_in_use", "cross_segment", "cross_segments", "ornament_segment"]
