"""Chart symbols as vector shapes (SPEC 3.2, amendment 30), drawn with ReportLab paths, never font glyphs.

The geometry is :data:`stitchroute.core.symbols.SYMBOLS`, which the screen draws too.
"""

from __future__ import annotations

from reportlab.lib.colors import Color
from reportlab.pdfgen.canvas import Canvas

from stitchroute.core.symbols import SYMBOLS

from .sheet import BLACK


def draw_symbol(c: Canvas, shape: str, x: float, y: float, size: float, *, line_width: float,
                colour: Color = BLACK) -> None:
    """Draw ``shape`` centred on ``(x, y)``, ``size`` points across, in ``colour``: its lines stroked, its patches
    filled."""
    h = size / 2
    c.saveState()
    c.setLineWidth(line_width)
    c.setLineJoin(1)
    c.setLineCap(1)
    c.setStrokeColor(colour)
    c.setFillColor(colour)
    for figure in SYMBOLS[shape]:
        path = c.beginPath()
        for step in figure.path:
            op = step[0]
            if op == "M":
                path.moveTo(x + step[1] * h, y + step[2] * h)
            elif op == "L":
                path.lineTo(x + step[1] * h, y + step[2] * h)
            elif op == "C":
                x1, y1, x2, y2, x3, y3 = step[1:]
                path.curveTo(x + x1 * h, y + y1 * h, x + x2 * h, y + y2 * h, x + x3 * h, y + y3 * h)
            else:
                path.close()
        c.drawPath(path, stroke=1 if figure.stroke else 0, fill=1 if figure.fill else 0)
    c.restoreState()


__all__ = ["draw_symbol"]
