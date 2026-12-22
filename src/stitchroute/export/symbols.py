"""Chart symbols as vector shapes (SPEC 3.2), drawn with ReportLab paths, never font glyphs."""

from __future__ import annotations

import math
from collections.abc import Callable

from reportlab.pdfgen.canvas import Canvas

from stitchroute.core.model import SYMBOL_SHAPES

Drawer = Callable[[Canvas, float, float, float], None]  # canvas, centre x, centre y, half size (points)


def _polygon(c: Canvas, points: list[tuple[float, float]], fill: bool = False) -> None:
    path = c.beginPath()
    path.moveTo(*points[0])
    for p in points[1:]:
        path.lineTo(*p)
    path.close()
    c.drawPath(path, stroke=1, fill=1 if fill else 0)


def _regular(cx: float, cy: float, r: float, n: int, start_deg: float) -> list[tuple[float, float]]:
    return [
        (cx + r * math.cos(math.radians(start_deg + 360 * k / n)), cy + r * math.sin(math.radians(start_deg + 360 * k / n)))
        for k in range(n)
    ]


def _circle(c: Canvas, x: float, y: float, h: float) -> None:
    c.circle(x, y, h * 0.85, stroke=1, fill=0)


def _square(c: Canvas, x: float, y: float, h: float) -> None:
    s = h * 0.78
    c.rect(x - s, y - s, 2 * s, 2 * s, stroke=1, fill=0)


def _diamond(c: Canvas, x: float, y: float, h: float) -> None:
    _polygon(c, [(x, y + h), (x + h, y), (x, y - h), (x - h, y)])


def _triangle(direction: int) -> Drawer:
    """A triangle whose tip points at ``direction`` degrees (90 up, 270 down, 180 left, 0 right; PDF y is up).

    Its centroid is moved a quarter of the size away from the tip, so the
    triangle's bounding box is centred on the cell.
    """
    dx, dy = -math.cos(math.radians(direction)), -math.sin(math.radians(direction))

    def draw(c: Canvas, x: float, y: float, h: float) -> None:
        _polygon(c, _regular(x + dx * h / 4, y + dy * h / 4, h, 3, direction))

    return draw


def _plus(c: Canvas, x: float, y: float, h: float) -> None:
    c.line(x - h, y, x + h, y)
    c.line(x, y - h, x, y + h)


def _cross(c: Canvas, x: float, y: float, h: float) -> None:
    s = h * 0.8
    c.line(x - s, y - s, x + s, y + s)
    c.line(x - s, y + s, x + s, y - s)


def _star(c: Canvas, x: float, y: float, h: float) -> None:
    outer = _regular(x, y, h, 5, 90)
    inner = _regular(x, y, h * 0.42, 5, 90 + 36)
    _polygon(c, [p for pair in zip(outer, inner) for p in pair])


def _hexagon(c: Canvas, x: float, y: float, h: float) -> None:
    _polygon(c, _regular(x, y, h * 0.9, 6, 0))


def _heart(c: Canvas, x: float, y: float, h: float) -> None:
    path = c.beginPath()
    path.moveTo(x, y - h * 0.85)
    path.curveTo(x - h * 0.2, y - h * 0.55, x - h, y - h * 0.1, x - h * 0.95, y + h * 0.35)
    path.curveTo(x - h * 0.9, y + h * 0.95, x - h * 0.15, y + h * 0.95, x, y + h * 0.45)
    path.curveTo(x + h * 0.15, y + h * 0.95, x + h * 0.9, y + h * 0.95, x + h * 0.95, y + h * 0.35)
    path.curveTo(x + h, y - h * 0.1, x + h * 0.2, y - h * 0.55, x, y - h * 0.85)
    path.close()
    c.drawPath(path, stroke=1, fill=0)


DRAWERS: dict[str, Drawer] = {
    "circle": _circle,
    "square": _square,
    "diamond": _diamond,
    "triangle_up": _triangle(90),
    "triangle_down": _triangle(270),
    "triangle_left": _triangle(180),
    "triangle_right": _triangle(0),
    "plus": _plus,
    "cross": _cross,
    "star": _star,
    "hexagon": _hexagon,
    "heart": _heart,
}
assert tuple(DRAWERS) == SYMBOL_SHAPES, "every chart symbol needs a drawer, in SYMBOL_SHAPES order"


def draw_symbol(c: Canvas, shape: str, x: float, y: float, size: float, *, line_width: float) -> None:
    """Draw ``shape`` centred on ``(x, y)``, ``size`` points across, in the current stroke colour."""
    c.saveState()
    c.setLineWidth(line_width)
    c.setLineJoin(1)
    c.setLineCap(1)
    DRAWERS[shape](c, x, y, size / 2)
    c.restoreState()


__all__ = ["DRAWERS", "draw_symbol"]
