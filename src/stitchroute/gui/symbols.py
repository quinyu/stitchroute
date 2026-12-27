"""Chart symbols (SPEC 3.2, amendment 30) as Qt painter paths, from the same geometry the PDF draws, for the screen
(y down)."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

from stitchroute.core.model import SYMBOL_SHAPES, Colour
from stitchroute.core.symbols import SYMBOLS, Figure


def _figure_path(figure: Figure, x: float, y: float, h: float) -> QPainterPath:
    path = QPainterPath()
    for step in figure.path:
        op = step[0]
        if op == "M":
            path.moveTo(QPointF(x + step[1] * h, y - step[2] * h))
        elif op == "L":
            path.lineTo(QPointF(x + step[1] * h, y - step[2] * h))
        elif op == "C":
            x1, y1, x2, y2, x3, y3 = step[1:]
            path.cubicTo(QPointF(x + x1 * h, y - y1 * h), QPointF(x + x2 * h, y - y2 * h),
                         QPointF(x + x3 * h, y - y3 * h))
        else:
            path.closeSubpath()
    return path


def _figures(shape: str) -> tuple[Figure, ...]:
    try:
        return SYMBOLS[shape]
    except KeyError:
        raise ValueError(f"unknown chart symbol {shape!r}; the shapes begin {', '.join(SYMBOL_SHAPES[:6])}") from None


def symbol_path(shape: str, x: float, y: float, size: float) -> QPainterPath:
    """``shape`` centred on ``(x, y)``, ``size`` pixels across, all its parts in one path (for its outline)."""
    path = QPainterPath()
    for figure in _figures(shape):
        path.addPath(_figure_path(figure, x, y, size / 2))
    return path


def paint_symbol(painter: QPainter, shape: str, x: float, y: float, size: float, pen: QPen) -> None:
    """Draw ``shape`` centred on ``(x, y)``, ``size`` pixels across: its lines with ``pen``, its patches filled in the
    pen's colour."""
    brush = QBrush(pen.color())
    for figure in _figures(shape):
        path = _figure_path(figure, x, y, size / 2)
        if figure.fill:
            painter.fillPath(path, brush)
        if figure.stroke:
            painter.strokePath(path, pen)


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
    pen = QPen(symbol_colour(colour), max(1.2, size / 12), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
               Qt.PenJoinStyle.RoundJoin)
    paint_symbol(painter, colour.symbol, size / 2, size / 2, size * 0.7, pen)
    painter.end()
    return QIcon(pixmap)


def symbol_icon(shape: str, size: int = 20) -> QIcon:
    """``shape`` in black on white, for choosing a symbol."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.white)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor("#000000"), max(1.2, size / 12), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
               Qt.PenJoinStyle.RoundJoin)
    paint_symbol(painter, shape, size / 2, size / 2, size * 0.7, pen)
    painter.end()
    return QIcon(pixmap)


__all__ = ["colour_icon", "paint_symbol", "symbol_colour", "symbol_icon", "symbol_path", "tint"]
