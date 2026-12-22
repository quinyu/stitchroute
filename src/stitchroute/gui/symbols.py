"""Chart symbols (SPEC 3.2) as Qt painter paths, the same twelve shapes the PDF draws, for the screen (y down)."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

from stitchroute.core.model import SYMBOL_SHAPES, Colour


def _regular(cx: float, cy: float, r: float, n: int, start_deg: float) -> list[QPointF]:
    """``n`` points on a circle, the first at ``start_deg`` (90 is up on screen)."""
    return [
        QPointF(cx + r * math.cos(math.radians(start_deg + 360 * k / n)), cy - r * math.sin(math.radians(start_deg + 360 * k / n)))
        for k in range(n)
    ]


def _polygon(points: list[QPointF]) -> QPainterPath:
    path = QPainterPath()
    path.addPolygon(QPolygonF(points + points[:1]))
    path.closeSubpath()
    return path


def symbol_path(shape: str, x: float, y: float, size: float) -> QPainterPath:
    """``shape`` centred on ``(x, y)``, ``size`` pixels across, as an outline to stroke."""
    h = size / 2
    path = QPainterPath()
    if shape == "circle":
        path.addEllipse(QPointF(x, y), h * 0.85, h * 0.85)
    elif shape == "square":
        s = h * 0.78
        path.addRect(QRectF(x - s, y - s, 2 * s, 2 * s))
    elif shape == "diamond":
        path = _polygon([QPointF(x, y - h), QPointF(x + h, y), QPointF(x, y + h), QPointF(x - h, y)])
    elif shape.startswith("triangle_"):
        direction = {"triangle_up": 90, "triangle_down": 270, "triangle_left": 180, "triangle_right": 0}[shape]
        dx, dy = -math.cos(math.radians(direction)), math.sin(math.radians(direction))
        path = _polygon(_regular(x + dx * h / 4, y + dy * h / 4, h, 3, direction))
    elif shape == "plus":
        path.moveTo(x - h, y)
        path.lineTo(x + h, y)
        path.moveTo(x, y - h)
        path.lineTo(x, y + h)
    elif shape == "cross":
        s = h * 0.8
        path.moveTo(x - s, y - s)
        path.lineTo(x + s, y + s)
        path.moveTo(x - s, y + s)
        path.lineTo(x + s, y - s)
    elif shape == "star":
        outer = _regular(x, y, h, 5, 90)
        inner = _regular(x, y, h * 0.42, 5, 90 + 36)
        path = _polygon([p for pair in zip(outer, inner) for p in pair])
    elif shape == "hexagon":
        path = _polygon(_regular(x, y, h * 0.9, 6, 0))
    elif shape == "heart":  # the PDF's heart, turned to y down
        path.moveTo(x, y + h * 0.85)
        path.cubicTo(x - h * 0.2, y + h * 0.55, x - h, y + h * 0.1, x - h * 0.95, y - h * 0.35)
        path.cubicTo(x - h * 0.9, y - h * 0.95, x - h * 0.15, y - h * 0.95, x, y - h * 0.45)
        path.cubicTo(x + h * 0.15, y - h * 0.95, x + h * 0.9, y - h * 0.95, x + h * 0.95, y - h * 0.35)
        path.cubicTo(x + h, y + h * 0.1, x + h * 0.2, y + h * 0.55, x, y + h * 0.85)
        path.closeSubpath()
    else:
        raise ValueError(f"unknown chart symbol {shape!r}; the shapes are {', '.join(SYMBOL_SHAPES)}")
    return path


def symbol_colour(colour: Colour) -> QColor:
    """The colour a symbol is drawn in: the thread colour, darkened if it is too light to read on its tint."""
    c = QColor(colour.rgb)
    return c.darker(170) if c.lightnessF() > 0.7 else c.darker(115)


def tint(colour: Colour, amount: float = 0.35) -> QColor:
    """A light tint of the thread colour, for the cell behind a symbol."""
    r, g, b = colour.rgb_tuple
    return QColor(*(round(255 - (255 - v) * amount) for v in (r, g, b)))


def colour_icon(colour: Colour, size: int = 20) -> QIcon:
    """A swatch of the colour with its symbol, for lists and menus."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor("#808080"), 1))
    painter.setBrush(tint(colour))
    painter.drawRect(QRectF(0.5, 0.5, size - 1, size - 1))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(symbol_colour(colour), max(1.2, size / 12), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                        Qt.PenJoinStyle.RoundJoin))
    painter.drawPath(symbol_path(colour.symbol, size / 2, size / 2, size * 0.7))
    painter.end()
    return QIcon(pixmap)


__all__ = ["colour_icon", "symbol_colour", "symbol_path", "tint"]
