"""The order of the chart symbols (amendment 30): simplest first (fewest pieces), and within each group of equal
simplicity, each next symbol the one least like every symbol before it.

Likeness is measured on what a stitcher sees at chart size: each symbol is rastered on its cell (the symbol 72 % of the
cell, its line a twelfth of the symbol, as the chart pages draw it), and compared by the low terms of its
two-dimensional Fourier transform, up to ``TERMS`` waves across the cell each way. Comparing those terms is comparing
the two pictures blurred to the detail one sees on a 3 mm cell.

Plain Python, no numpy, so a test can run it. Run it to print the order for ``SYMBOL_SHAPES`` in
``src/stitchroute/core/symbols.py`` after adding or changing a symbol::

    PYTHONPATH=src python tools/symbol_order.py
"""

from __future__ import annotations

import cmath
import math
from collections.abc import Mapping, Sequence

from stitchroute.core.symbols import pieces

GRID = 48  # raster pixels across a cell
CELL = 1 / 0.72  # half the cell, in the symbol's unit (the symbol is 72 % of the cell)
LINE = 0.18 / (0.72 * 3 / 2)  # the chart's 0.18 mm line on a 3 mm cell, in the symbol's unit
TERMS = 6
TURNED = 0.8  # how much a turned or mirrored copy counts as the same symbol, when ordering


def _flatten(path) -> list[list[tuple[float, float]]]:
    """The subpaths of ``path`` as point lists, curves cut into short lines; a closed one repeats its first point."""
    out: list[list[tuple[float, float]]] = []
    cur: list[tuple[float, float]] = []
    for step in path:
        op = step[0]
        if op == "M":
            if len(cur) > 1:
                out.append(cur)
            cur = [(step[1], step[2])]
        elif op == "L":
            cur.append((step[1], step[2]))
        elif op == "C":
            (x0, y0), (x1, y1, x2, y2, x3, y3) = cur[-1], step[1:]
            for i in range(1, 9):
                t = i / 8
                a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3
                cur.append((a * x0 + b * x1 + c * x2 + d * x3, a * y0 + b * y1 + c * y2 + d * y3))
        else:  # Z
            if cur:
                cur.append(cur[0])
    if len(cur) > 1:
        out.append(cur)
    return out


def raster(figures, grid: int = GRID) -> list[list[float]]:
    """The symbol on its cell as ``grid`` x ``grid`` values 0 (blank) or 1 (ink), row 0 at the top."""
    img = [[0.0] * grid for _ in range(grid)]
    px = 2 * CELL / grid  # a pixel's size in the symbol's unit

    def centre(i: int) -> float:
        return -CELL + (i + 0.5) * px

    half = LINE / 2
    for f in figures:
        polys = _flatten(f.path)
        if f.fill:  # nonzero winding at each pixel centre
            for row in range(grid):
                y = -centre(row)
                for col in range(grid):
                    x = centre(col)
                    wind = 0
                    for poly in polys:
                        for (x0, y0), (x1, y1) in zip(poly, poly[1:]):
                            if (y0 <= y < y1 or y1 <= y < y0) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
                                wind += 1 if y1 > y0 else -1
                    if wind:
                        img[row][col] = 1.0
        if f.stroke:
            for poly in polys:
                for (x0, y0), (x1, y1) in zip(poly, poly[1:]):
                    dx, dy = x1 - x0, y1 - y0
                    length2 = dx * dx + dy * dy
                    c0 = max(0, int((min(x0, x1) - half + CELL) / px))
                    c1 = min(grid - 1, int((max(x0, x1) + half + CELL) / px) + 1)
                    r0 = max(0, int((CELL - max(y0, y1) - half) / px))
                    r1 = min(grid - 1, int((CELL - min(y0, y1) + half) / px) + 1)
                    for row in range(r0, r1 + 1):
                        y = -centre(row)
                        for col in range(c0, c1 + 1):
                            x = centre(col)
                            t = 0.0 if length2 == 0 else max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / length2))
                            ex, ey = x - (x0 + t * dx), y - (y0 + t * dy)
                            if ex * ex + ey * ey <= half * half:
                                img[row][col] = 1.0
    return img


def spectrum(img: Sequence[Sequence[float]], terms: int = TERMS) -> list[complex]:
    """The 2-D Fourier terms of ``img`` up to ``terms`` waves each way (half of them: the rest are conjugates)."""
    n = len(img)
    freqs = range(-terms, terms + 1)
    rows = [[sum(v * cmath.exp(-2j * math.pi * u * x / n) for x, v in enumerate(line) if v) for u in freqs]
            for line in img]
    out = []
    for vi, v in enumerate(freqs):
        if v < 0:
            continue
        for ui, u in enumerate(freqs):
            if v == 0 and u < 0:
                continue
            weight = 1 if (u == 0 and v == 0) else 2  # a term and its conjugate
            total = sum(rows[y][ui] * cmath.exp(-2j * math.pi * v * y / n) for y in range(n))
            out.append(total * math.sqrt(weight) / (n * n))
    return out


def distance(a: Sequence[complex], b: Sequence[complex]) -> float:
    return math.sqrt(sum(abs(x - y) ** 2 for x, y in zip(a, b)))


def _turns(img: list[list[float]]) -> list[list[list[float]]]:
    """``img`` turned by 0, 90, 180 and 270 degrees, each also mirrored."""
    n = len(img)
    out, m = [], img
    for _ in range(4):
        out += [m, [row[::-1] for row in m]]
        m = [[m[n - 1 - c][r] for c in range(n)] for r in range(n)]
    return out


def order(symbols: Mapping[str, object]) -> list[str]:
    """Simplest first; within a group, each next symbol the farthest from its nearest among those already placed.

    For the ordering, a symbol and a turned or mirrored copy of another count as alike by :data:`TURNED`: the distance
    is ``(1 - TURNED)`` times the plain one plus ``TURNED`` times the least over the eight turns and mirrors.
    """
    rasters = {name: raster(figs) for name, figs in symbols.items()}
    plain = {name: spectrum(img) for name, img in rasters.items()}
    turned = {name: [spectrum(t) for t in _turns(img)] for name, img in rasters.items()}
    apart = {}
    for a in symbols:
        for b in symbols:
            if a != b:
                least = min(distance(plain[a], t) for t in turned[b])
                apart[a, b] = (1 - TURNED) * distance(plain[a], plain[b]) + TURNED * least
    groups: dict[int, list[str]] = {}
    for name, figs in symbols.items():
        groups.setdefault(pieces(name), []).append(name)
    placed: list[str] = []
    nearest: dict[str, float] = {}  # each name's distance to its nearest placed symbol
    for size in sorted(groups):
        left = sorted(groups[size])
        while left:
            if placed:
                scores = {n: nearest[n] for n in left}
            else:  # the first: the one whose nearest neighbour in the whole set is farthest
                scores = {n: min(apart[n, m] for m in symbols if m != n) for n in left}
            best = min(left, key=lambda n: (-round(scores[n], 9), n))
            left.remove(best)
            placed.append(best)
            for n in symbols:
                if n != best:
                    nearest[n] = min(nearest.get(n, math.inf), apart[n, best])
    return placed


def closest_pairs(symbols: Mapping[str, object], count: int = 10) -> list[tuple[float, str, str]]:
    spectra = {name: spectrum(raster(figs)) for name, figs in symbols.items()}
    names = list(symbols)
    pairs = [(distance(spectra[a], spectra[b]), a, b) for i, a in enumerate(names) for b in names[i + 1:]]
    return sorted(pairs)[:count]


def main() -> None:
    from stitchroute.core.symbols import SYMBOLS

    names = order(SYMBOLS)
    line, out = "   ", []
    for name in names:
        piece = f' "{name}",'
        if len(line) + len(piece) > 118:
            out.append(line)
            line = "   "
        line += piece
    out.append(line)
    print("SYMBOL_SHAPES: tuple[str, ...] = (")
    print("\n".join(out))
    print(")")
    print("# closest pairs:", "; ".join(f"{a} / {b} {d:.3f}" for d, a, b in closest_pairs(SYMBOLS, 5)))


if __name__ == "__main__":
    main()
