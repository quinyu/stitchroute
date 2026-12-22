"""Drawing helpers shared by the PDF pages: millimetre coordinates from the top-left corner, colours, frames."""

from __future__ import annotations

from reportlab.lib.colors import Color, HexColor
from reportlab.pdfgen.canvas import Canvas

from .layout import FOOTER, HEADER, MARGIN, MM, PAGE_HEIGHT, PAGE_WIDTH, fit, safe_text

BLACK = Color(0, 0, 0)
WHITE = Color(1, 1, 1)
GRID = Color(0.62, 0.62, 0.62)
FAINT = Color(0.93, 0.93, 0.93)
OVERLAP_SHADE = Color(0.82, 0.82, 0.82)
#: Backside move classes, as in the replay colours (SPEC 7).
MOVE_COLOURS = {
    "orthogonal": HexColor("#2e7d32"),  # one orthogonal step: green
    "diagonal": HexColor("#c62828"),  # a diagonal step: red
    "long_jump": HexColor("#ef6c00"),  # a long jump: orange
}
FRONT = Color(0.13, 0.13, 0.13)
LABEL_COLOUR = HexColor("#1a237e")
START_COLOUR = HexColor("#2e7d32")
BREAK_COLOUR = HexColor("#c62828")
CHANGE_COLOUR = HexColor("#1565c0")
TINT = 0.35  # how much of a colour shows in a chart cell's background


def colour(rgb: str) -> Color:
    return HexColor(rgb)


def tint(rgb: str, amount: float = TINT, *, lightest: float = 0.72) -> Color:
    """``rgb`` mixed with white: ``amount`` of the colour, less for a dark colour.

    The mix keeps a luminance of at least ``lightest``, so black symbols and
    arrows stay readable on it.
    """
    c = HexColor(rgb)
    luminance = 0.299 * c.red + 0.587 * c.green + 0.114 * c.blue
    if luminance < 1:
        amount = min(amount, (1 - lightest) / (1 - luminance))
    return Color(1 - amount * (1 - c.red), 1 - amount * (1 - c.green), 1 - amount * (1 - c.blue))


class Sheet:
    """A canvas addressed in millimetres from the page's top-left corner."""

    def __init__(self, canvas: Canvas) -> None:
        self.c = canvas

    @staticmethod
    def x(mm: float) -> float:
        return mm * MM

    @staticmethod
    def y(mm: float) -> float:
        return (PAGE_HEIGHT - mm) * MM

    def text(
        self, x: float, y: float, text: str, *, font: str = "Helvetica", size: float = 9.0, align: str = "left",
        fill: Color = BLACK,
    ) -> None:
        """Text with its baseline at ``y`` mm from the top."""
        c = self.c
        c.setFillColor(fill)
        c.setFont(font, size)
        text = safe_text(text)
        if align == "centre":
            c.drawCentredString(self.x(x), self.y(y), text)
        elif align == "right":
            c.drawRightString(self.x(x), self.y(y), text)
        else:
            c.drawString(self.x(x), self.y(y), text)

    def rect(self, x: float, y: float, w: float, h: float, *, fill: Color | None = None, stroke: Color | None = None,
             width: float = 0.2) -> None:
        """A rectangle with its top-left corner at ``(x, y)`` mm."""
        c = self.c
        if fill is not None:
            c.setFillColor(fill)
        if stroke is not None:
            c.setStrokeColor(stroke)
            c.setLineWidth(width * MM)
        c.rect(self.x(x), self.y(y + h), w * MM, h * MM, stroke=1 if stroke is not None else 0, fill=1 if fill is not None else 0)

    def line(self, x1: float, y1: float, x2: float, y2: float, *, stroke: Color = BLACK, width: float = 0.2,
             dash: tuple[float, float] | None = None, cap: int = 0) -> None:
        c = self.c
        c.setStrokeColor(stroke)
        c.setLineWidth(width * MM)
        c.setLineCap(cap)
        c.setDash([dash[0] * MM, dash[1] * MM] if dash else [])
        c.line(self.x(x1), self.y(y1), self.x(x2), self.y(y2))
        c.setDash([])
        c.setLineCap(0)

    def polygon(self, points: list[tuple[float, float]], *, fill: Color | None = None, stroke: Color | None = None,
                width: float = 0.2) -> None:
        c = self.c
        path = c.beginPath()
        path.moveTo(self.x(points[0][0]), self.y(points[0][1]))
        for px, py in points[1:]:
            path.lineTo(self.x(px), self.y(py))
        path.close()
        if fill is not None:
            c.setFillColor(fill)
        if stroke is not None:
            c.setStrokeColor(stroke)
            c.setLineWidth(width * MM)
        c.drawPath(path, stroke=1 if stroke is not None else 0, fill=1 if fill is not None else 0)

    def frame(self, title: str, page: int, pages: int, project_name: str) -> None:
        """The title line at the top and the page line at the bottom."""
        width = PAGE_WIDTH - 2 * MARGIN
        self.text(MARGIN, MARGIN + HEADER - 3.5, fit(title, "Helvetica-Bold", 11, width), font="Helvetica-Bold", size=11)
        self.line(MARGIN, MARGIN + HEADER - 1.5, PAGE_WIDTH - MARGIN, MARGIN + HEADER - 1.5, stroke=GRID, width=0.2)
        foot = PAGE_HEIGHT - MARGIN - FOOTER + 5.5
        self.text(MARGIN, foot, fit(f"{project_name} - stitchroute", "Helvetica", 7.5, width - 30), size=7.5, fill=GRID)
        self.text(PAGE_WIDTH - MARGIN, foot, f"page {page} of {pages}", size=7.5, align="right", fill=GRID)


__all__ = ["BLACK", "MOVE_COLOURS", "Sheet", "colour", "tint"]
