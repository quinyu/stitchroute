"""Chart symbols (SPEC 3.2, amendment 30) as plain geometry, which the PDF and the screen both draw.

A symbol is a tuple of :class:`Figure`: a path of straight lines and cubic curves in a unit box from -1 to 1 each way,
y up, stroked with the symbol's line, filled, or both. The twelve shapes of SPEC 3.2 keep the geometry they had; the
others come in families: solid shapes, marks inside outlines, halves, stripes, shapes inside shapes, strokes, arrows
and dots. They are plain geometric shapes of our own drawing.

:data:`SYMBOL_SHAPES` is the order new colours take them: fewest pieces first, and within the same number of pieces
each the least like the symbols before it, as ``tools/symbol_order.py`` measures it (amendment 30).

For more: ``symbol_glyphs.md`` beside this module describes, in words only, every glyph of thirteen symbol fonts the
user supplied (not in the repository), with the families they fall into and how to make more from them.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

Point = tuple[float, float]
#: A path step: ``("M", x, y)`` moves, ``("L", x, y)`` draws a line, ``("C", x1, y1, x2, y2, x, y)`` a cubic curve,
#: ``("Z",)`` closes the subpath.
Step = tuple


@dataclass(frozen=True, slots=True)
class Figure:
    """One part of a symbol: a path in the unit box (y up), stroked with the symbol's line, filled, or both."""

    path: tuple[Step, ...]
    fill: bool = False
    stroke: bool = True


def _polygon(points: list[Point], fill: bool = False) -> Figure:
    return Figure(tuple([("M", *points[0])] + [("L", *p) for p in points[1:]] + [("Z",)]), fill=fill)


def _polyline(*points: Point) -> Figure:
    return Figure(tuple([("M", *points[0])] + [("L", *p) for p in points[1:]]))


def _lines(*segments: tuple[Point, Point]) -> Figure:
    steps: list[Step] = []
    for a, b in segments:
        steps += [("M", *a), ("L", *b)]
    return Figure(tuple(steps))


def _arc(cx: float, cy: float, r: float, a0: float, a1: float) -> list[Step]:
    """Cubic curves along a circle from angle ``a0`` to ``a1`` (degrees, anticlockwise), in pieces of at most 90."""
    pieces = max(1, math.ceil(abs(a1 - a0) / 90 - 1e-9))
    span = (a1 - a0) / pieces
    out: list[Step] = []
    for i in range(pieces):
        t0, t1 = math.radians(a0 + i * span), math.radians(a0 + (i + 1) * span)
        k = 4 / 3 * math.tan((t1 - t0) / 4) * r
        x0, y0 = cx + r * math.cos(t0), cy + r * math.sin(t0)
        x3, y3 = cx + r * math.cos(t1), cy + r * math.sin(t1)
        out.append(("C", x0 - k * math.sin(t0), y0 + k * math.cos(t0), x3 + k * math.sin(t1), y3 - k * math.cos(t1),
                    x3, y3))
    return out


def _circle(cx: float, cy: float, r: float, fill: bool = False) -> Figure:
    return Figure(tuple([("M", cx + r, cy)] + _arc(cx, cy, r, 0, 360) + [("Z",)]), fill=fill)


def _half_disc(r: float, a0: float) -> Figure:
    """The filled half of a disc of radius ``r`` from angle ``a0`` round to ``a0 + 180``."""
    start = (r * math.cos(math.radians(a0)), r * math.sin(math.radians(a0)))
    return Figure(tuple([("M", *start)] + _arc(0, 0, r, a0, a0 + 180) + [("Z",)]), fill=True)


def _regular(r: float, n: int, start_deg: float, cx: float = 0.0, cy: float = 0.0) -> list[Point]:
    angles = [math.radians(start_deg + 360 * k / n) for k in range(n)]
    return [(cx + r * math.cos(a), cy + r * math.sin(a)) for a in angles]


def _clip(points: list[Point], a: Point, d: Point) -> tuple[Point, Point] | None:
    """The part of the line ``a + t d`` inside the convex polygon ``points``, if any."""
    n = len(points)
    area = sum(points[i][0] * points[(i + 1) % n][1] - points[(i + 1) % n][0] * points[i][1] for i in range(n))
    sign = 1 if area > 0 else -1
    lo, hi = -math.inf, math.inf
    for i in range(n):
        (x0, y0), (x1, y1) = points[i], points[(i + 1) % n]
        nx, ny = sign * (y1 - y0), sign * (x0 - x1)  # the edge's outward normal
        across, room = nx * d[0] + ny * d[1], nx * (x0 - a[0]) + ny * (y0 - a[1])
        if abs(across) < 1e-12:
            if room < 0:
                return None
        elif across > 0:
            hi = min(hi, room / across)
        else:
            lo = max(lo, room / across)
    if hi - lo < 1e-9:
        return None
    return (a[0] + lo * d[0], a[1] + lo * d[1]), (a[0] + hi * d[0], a[1] + hi * d[1])


def _hatch(points: list[Point], angle: float, count: int) -> Figure:
    """``count`` evenly spaced lines at ``angle`` degrees across the convex polygon ``points``."""
    d = (math.cos(math.radians(angle)), math.sin(math.radians(angle)))
    normal = (-d[1], d[0])
    offsets = [x * normal[0] + y * normal[1] for x, y in points]
    lo, hi = min(offsets), max(offsets)
    segments = []
    for i in range(1, count + 1):
        o = lo + (hi - lo) * i / (count + 1)
        found = _clip(points, (normal[0] * o, normal[1] * o), d)
        if found:
            segments.append(found)
    return _lines(*segments)


def _hatch_circle(r: float, angle: float, count: int) -> Figure:
    d = (math.cos(math.radians(angle)), math.sin(math.radians(angle)))
    normal = (-d[1], d[0])
    segments = []
    for i in range(1, count + 1):
        o = -r + 2 * r * i / (count + 1)
        half = math.sqrt(r * r - o * o)
        cx, cy = normal[0] * o, normal[1] * o
        segments.append(((cx - d[0] * half, cy - d[1] * half), (cx + d[0] * half, cy + d[1] * half)))
    return _lines(*segments)


# -- the base outlines, with SPEC 3.2's geometry ----------------------------------------------------------------------

R_CIRCLE, S, R_HEXAGON = 0.85, 0.78, 0.9
SQUARE = [(-S, -S), (S, -S), (S, S), (-S, S)]
DIAMOND = [(0.0, 1.0), (1.0, 0.0), (0.0, -1.0), (-1.0, 0.0)]
HEXAGON = _regular(R_HEXAGON, 6, 0)


def _triangle(direction: int) -> list[Point]:
    """A triangle whose tip points at ``direction`` degrees, moved a quarter of its size from the tip so that its
    bounding box is centred (as SPEC 3.2 drew it). The tip comes first."""
    dx, dy = -math.cos(math.radians(direction)), -math.sin(math.radians(direction))
    return _regular(1.0, 3, direction, dx / 4, dy / 4)


def _star() -> list[Point]:
    outer, inner = _regular(1.0, 5, 90), _regular(0.42, 5, 90 + 36)
    return [p for pair in zip(outer, inner) for p in pair]


UP, DOWN, LEFT, RIGHT = _triangle(90), _triangle(270), _triangle(180), _triangle(0)
HEART: tuple[Step, ...] = (
    ("M", 0.0, -0.85),
    ("C", -0.2, -0.55, -1.0, -0.1, -0.95, 0.35),
    ("C", -0.9, 0.95, -0.15, 0.95, 0.0, 0.45),
    ("C", 0.15, 0.95, 0.9, 0.95, 0.95, 0.35),
    ("C", 1.0, -0.1, 0.2, -0.55, 0.0, -0.85),
    ("Z",),
)


def _arrow(angle: float) -> tuple[Figure, ...]:
    """A shaft with an open head, pointing at ``angle`` degrees."""
    d = (math.cos(math.radians(angle)), math.sin(math.radians(angle)))
    n = (-d[1], d[0])
    tip, tail = (0.85 * d[0], 0.85 * d[1]), (-0.85 * d[0], -0.85 * d[1])
    back = (0.3 * d[0], 0.3 * d[1])
    return (_lines((tail, tip)),
            _polyline((back[0] + 0.5 * n[0], back[1] + 0.5 * n[1]), tip, (back[0] - 0.5 * n[0], back[1] - 0.5 * n[1])))


def _chevron(angle: float) -> Figure:
    """An open V whose point is at ``angle`` degrees."""
    d = (math.cos(math.radians(angle)), math.sin(math.radians(angle)))
    n = (-d[1], d[0])
    tip, base = (0.55 * d[0], 0.55 * d[1]), (-0.55 * d[0], -0.55 * d[1])
    return _polyline((base[0] + 0.85 * n[0], base[1] + 0.85 * n[1]), tip,
                     (base[0] - 0.85 * n[0], base[1] - 0.85 * n[1]))


def _dots(*centres: Point) -> tuple[Figure, ...]:
    return tuple(_circle(x, y, 0.17, fill=True) for x, y in centres)


def _square_of(half: float, fill: bool = False) -> Figure:
    return _polygon([(-half, -half), (half, -half), (half, half), (-half, half)], fill=fill)


SYMBOLS: dict[str, tuple[Figure, ...]] = {
    # SPEC 3.2's twelve: outlines and strokes.
    "circle": (_circle(0, 0, R_CIRCLE),),
    "square": (_polygon(SQUARE),),
    "diamond": (_polygon(DIAMOND),),
    "triangle_up": (_polygon(UP),),
    "triangle_down": (_polygon(DOWN),),
    "triangle_left": (_polygon(LEFT),),
    "triangle_right": (_polygon(RIGHT),),
    "plus": (_lines(((-1, 0), (1, 0)), ((0, -1), (0, 1))),),
    "cross": (_lines(((-0.8, -0.8), (0.8, 0.8)), ((-0.8, 0.8), (0.8, -0.8))),),
    "star": (_polygon(_star()),),
    "hexagon": (_polygon(HEXAGON),),
    "heart": (Figure(HEART),),
    # Solid shapes.
    "disc": (_circle(0, 0, R_CIRCLE, fill=True),),
    "solid_square": (_polygon(SQUARE, fill=True),),
    "solid_diamond": (_polygon(DIAMOND, fill=True),),
    "solid_triangle_up": (_polygon(UP, fill=True),),
    "solid_triangle_down": (_polygon(DOWN, fill=True),),
    "solid_triangle_left": (_polygon(LEFT, fill=True),),
    "solid_triangle_right": (_polygon(RIGHT, fill=True),),
    "solid_star": (_polygon(_star(), fill=True),),
    "solid_heart": (Figure(HEART, fill=True),),
    "dot": (_circle(0, 0, 0.3, fill=True),),
    # Marks inside outlines.
    "circle_dot": (_circle(0, 0, R_CIRCLE), _circle(0, 0, 0.22, fill=True)),
    "square_dot": (_polygon(SQUARE), _circle(0, 0, 0.22, fill=True)),
    "diamond_dot": (_polygon(DIAMOND), _circle(0, 0, 0.2, fill=True)),
    "triangle_dot": (_polygon(UP), _circle(0, -0.25, 0.18, fill=True)),
    "circle_plus": (_circle(0, 0, R_CIRCLE), _lines(((-R_CIRCLE, 0), (R_CIRCLE, 0)), ((0, -R_CIRCLE), (0, R_CIRCLE)))),
    "circle_cross": (_circle(0, 0, R_CIRCLE), _lines(((-0.6, -0.6), (0.6, 0.6)), ((-0.6, 0.6), (0.6, -0.6)))),
    "square_plus": (_polygon(SQUARE), _lines(((-S, 0), (S, 0)), ((0, -S), (0, S)))),
    "square_cross": (_polygon(SQUARE), _lines(((-S, -S), (S, S)), ((-S, S), (S, -S)))),
    "circle_slash": (_circle(0, 0, R_CIRCLE), _lines(((-0.6, -0.6), (0.6, 0.6)))),
    "square_slash": (_polygon(SQUARE), _lines(((-S, -S), (S, S)))),
    # Halves: one half filled.
    "square_half_left": (_polygon(SQUARE), _polygon([(-S, -S), (0, -S), (0, S), (-S, S)], fill=True)),
    "square_half_top": (_polygon(SQUARE), _polygon([(-S, 0), (S, 0), (S, S), (-S, S)], fill=True)),
    "square_half_diagonal": (_polygon(SQUARE), _polygon([(-S, -S), (S, -S), (-S, S)], fill=True)),
    "square_half_antidiagonal": (_polygon(SQUARE), _polygon([(-S, -S), (S, -S), (S, S)], fill=True)),
    "circle_half_left": (_circle(0, 0, R_CIRCLE), _half_disc(R_CIRCLE, 90)),
    "circle_half_top": (_circle(0, 0, R_CIRCLE), _half_disc(R_CIRCLE, 0)),
    "diamond_half_left": (_polygon(DIAMOND), _polygon([(0, 1), (-1, 0), (0, -1)], fill=True)),
    "diamond_half_top": (_polygon(DIAMOND), _polygon([(-1, 0), (0, 1), (1, 0)], fill=True)),
    "triangle_half": (_polygon(UP), _polygon([UP[0], UP[1], (UP[0][0], UP[1][1])], fill=True)),
    # Stripes.
    "square_striped": (_polygon(SQUARE), _hatch(SQUARE, 45, 3)),
    "square_lined": (_polygon(SQUARE), _hatch(SQUARE, 0, 3)),
    "circle_striped": (_circle(0, 0, R_CIRCLE), _hatch_circle(R_CIRCLE, 45, 3)),
    "triangle_striped": (_polygon(UP), _hatch(UP, 0, 3)),
    "diamond_striped": (_polygon(DIAMOND), _hatch(DIAMOND, 90, 3)),
    # Shapes inside shapes.
    "double_circle": (_circle(0, 0, R_CIRCLE), _circle(0, 0, 0.42)),
    "square_in_square": (_polygon(SQUARE), _square_of(0.38, fill=True)),
    "diamond_in_diamond": (_polygon(DIAMOND), _polygon([(0, 0.48), (0.48, 0), (0, -0.48), (-0.48, 0)], fill=True)),
    "square_in_circle": (_circle(0, 0, R_CIRCLE), _square_of(0.4, fill=True)),
    # Strokes.
    "slash": (_lines(((-0.75, -0.9), (0.75, 0.9))),),
    "backslash": (_lines(((-0.75, 0.9), (0.75, -0.9))),),
    "double_slash": (_lines(((-0.85, -0.8), (0.25, 0.8)), ((-0.25, -0.8), (0.85, 0.8))),),
    "bars": (_lines(((-0.85, 0.55), (0.85, 0.55)), ((-0.85, 0), (0.85, 0)), ((-0.85, -0.55), (0.85, -0.55))),),
    "columns": (_lines(((-0.55, 0.85), (-0.55, -0.85)), ((0, 0.85), (0, -0.85)), ((0.55, 0.85), (0.55, -0.85))),),
    "hash": (_lines(((-0.85, 0.35), (0.85, 0.35)), ((-0.85, -0.35), (0.85, -0.35)), ((-0.35, 0.85), (-0.35, -0.85)),
                    ((0.35, 0.85), (0.35, -0.85))),),
    "asterisk": (_lines(((0, 0.95), (0, -0.95)), ((-0.82, 0.48), (0.82, -0.48)), ((-0.82, -0.48), (0.82, 0.48))),),
    "hourglass": (_polygon([(-0.75, 0.9), (0.75, 0.9), (0, 0)], fill=True),
                  _polygon([(-0.75, -0.9), (0.75, -0.9), (0, 0)], fill=True)),
    "bowtie": (_polygon([(-0.9, 0.75), (-0.9, -0.75), (0, 0)], fill=True),
               _polygon([(0.9, 0.75), (0.9, -0.75), (0, 0)], fill=True)),
    "chevron_up": (_chevron(90),),
    "chevron_down": (_chevron(270),),
    "chevron_left": (_chevron(180),),
    "chevron_right": (_chevron(0),),
    "corner": (_polyline((-0.7, 0.85), (-0.7, -0.7), (0.85, -0.7)),),
    "tee": (_lines(((-0.85, 0.7), (0.85, 0.7)), ((0, 0.7), (0, -0.9))),),
    "arch": (_polyline((-0.7, -0.85), (-0.7, 0.7), (0.7, 0.7), (0.7, -0.85)),),
    # Arrows.
    "arrow_up": _arrow(90),
    "arrow_down": _arrow(270),
    "arrow_left": _arrow(180),
    "arrow_right": _arrow(0),
    "arrow_up_right": _arrow(45),
    "arrow_down_right": _arrow(315),
    "arrow_down_left": _arrow(225),
    "arrow_up_left": _arrow(135),
    # Dots.
    "two_dots": _dots((-0.45, 0.45), (0.45, -0.45)),
    "three_dots": _dots((0, 0.5), (-0.5, -0.38), (0.5, -0.38)),
    "four_dots": _dots((-0.45, 0.45), (0.45, 0.45), (-0.45, -0.45), (0.45, -0.45)),
    "five_dots": _dots((-0.5, 0.5), (0.5, 0.5), (0, 0), (-0.5, -0.5), (0.5, -0.5)),
}

#: Chart symbols, in the order new colours take them; the palette is limited to this list. Fewest pieces first, then
#: within the same number of pieces each the least like the symbols before it (``tools/symbol_order.py``).
SYMBOL_SHAPES: tuple[str, ...] = (
    "solid_star", "square", "dot", "solid_square", "diamond", "solid_triangle_down", "triangle_down", "solid_diamond",
    "heart", "star", "solid_heart", "backslash", "corner", "circle", "chevron_up", "disc", "arch", "hexagon",
    "solid_triangle_up", "solid_triangle_left", "solid_triangle_right", "triangle_up", "triangle_left",
    "triangle_right", "chevron_down", "slash", "chevron_left", "chevron_right", "bowtie", "square_half_left",
    "square_in_square", "diamond_in_diamond", "diamond_half_left", "square_half_antidiagonal", "double_slash",
    "arrow_left", "cross", "circle_half_top", "square_in_circle", "two_dots", "triangle_half", "tee", "square_slash",
    "plus", "double_circle", "circle_slash", "circle_dot", "square_dot", "arrow_down_left", "diamond_dot",
    "triangle_dot", "hourglass", "square_half_top", "square_half_diagonal", "circle_half_left", "arrow_down_right",
    "diamond_half_top", "arrow_down", "arrow_right", "arrow_up", "arrow_up_left", "arrow_up_right", "bars",
    "asterisk", "three_dots", "square_cross", "circle_cross", "circle_plus", "square_plus", "columns", "hash",
    "four_dots", "diamond_striped", "circle_striped", "square_lined", "square_striped", "triangle_striped",
    "five_dots",
)
assert sorted(SYMBOL_SHAPES) == sorted(SYMBOLS), "every symbol is drawn, and comes once in the order"


def pieces(shape: str) -> int:
    """How many separate pieces ``shape`` is drawn with: strokes, outlines and patches, each counted once."""
    return sum(1 for figure in SYMBOLS[shape] for step in figure.path if step[0] == "M")


__all__ = ["Figure", "SYMBOLS", "SYMBOL_SHAPES", "Step", "pieces"]
