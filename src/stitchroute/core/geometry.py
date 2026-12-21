"""Grid geometry shared by every part of stitchroute.

Conventions (used everywhere):

* A *cell* ``(x, y)`` is one square of the chart. ``x`` grows to the right and
  ``y`` grows downward, so row 0 is the top row of the chart.
* A *hole* is a grid corner where the needle passes through the fabric, given
  as a :class:`Point`. Cell ``(x, y)`` has the corners ``(x, y)`` (top left),
  ``(x + 1, y)`` (top right), ``(x, y + 1)`` (bottom left) and
  ``(x + 1, y + 1)`` (bottom right).
* The two diagonals of a cell are :attr:`Diagonal.SLASH` (``/``, bottom left to
  top right) and :attr:`Diagonal.BACKSLASH` (``\\``, top left to bottom right).
* The canonical order of holes is row-major: by ``y``, then by ``x``. Every
  domain object has a ``key`` property that gives its canonical sort key.
"""

from __future__ import annotations

import functools
from dataclasses import dataclass
from enum import Enum

from .errors import ModelError


def require_int(value: object, what: str) -> int:
    """Return ``value`` if it is a true ``int`` (not a bool), else raise ``ModelError``."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ModelError(f"{what} must be an integer, got {value!r}")
    return value


@functools.total_ordering
@dataclass(frozen=True, slots=True)
class Point:
    """A hole in the fabric: an integer grid corner."""

    x: int
    y: int

    def __post_init__(self) -> None:
        require_int(self.x, "x")
        require_int(self.y, "y")

    @property
    def key(self) -> tuple[int, int]:
        """Canonical sort key (row-major)."""
        return (self.y, self.x)

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, Point):
            return NotImplemented
        return self.key < other.key

    def offset(self, dx: int, dy: int) -> Point:
        return Point(self.x + dx, self.y + dy)

    def __str__(self) -> str:
        return f"({self.x}, {self.y})"


class StepKind(Enum):
    """The shape of a move between two holes."""

    SAME = "same"  # both holes are the same hole
    ORTHOGONAL = "orthogonal"  # one grid step left, right, up or down
    DIAGONAL = "diagonal"  # one cell step diagonally
    LONG = "long"  # anything longer than one step


def step_kind(a: Point, b: Point) -> StepKind:
    dx, dy = abs(b.x - a.x), abs(b.y - a.y)
    if dx == 0 and dy == 0:
        return StepKind.SAME
    if dx + dy == 1:
        return StepKind.ORTHOGONAL
    if dx == 1 and dy == 1:
        return StepKind.DIAGONAL
    return StepKind.LONG


def chebyshev(a: Point, b: Point) -> int:
    """Number of king moves from ``a`` to ``b``; one-step moves have distance 1."""
    return max(abs(b.x - a.x), abs(b.y - a.y))


def manhattan(a: Point, b: Point) -> int:
    return abs(b.x - a.x) + abs(b.y - a.y)


class Diagonal(Enum):
    """One of the two diagonals of a cell."""

    SLASH = "slash"  # "/": bottom left to top right
    BACKSLASH = "backslash"  # "\": top left to bottom right

    @property
    def other(self) -> Diagonal:
        return Diagonal.BACKSLASH if self is Diagonal.SLASH else Diagonal.SLASH

    @property
    def glyph(self) -> str:
        return "/" if self is Diagonal.SLASH else "\\"

    def segment(self, x: int, y: int) -> Segment:
        """The segment this diagonal covers in cell ``(x, y)``."""
        if self is Diagonal.SLASH:
            return Segment(Point(x, y + 1), Point(x + 1, y))
        return Segment(Point(x, y), Point(x + 1, y + 1))


@functools.total_ordering
@dataclass(frozen=True, slots=True)
class Segment:
    """An undirected connection between two different holes.

    The endpoints are stored in canonical order (``a < b``), so
    ``Segment(p, q) == Segment(q, p)``.
    """

    a: Point
    b: Point

    def __post_init__(self) -> None:
        if not isinstance(self.a, Point) or not isinstance(self.b, Point):
            raise ModelError("segment endpoints must be Points")
        if self.a == self.b:
            raise ModelError(f"segment endpoints must differ, got {self.a} twice")
        if self.b < self.a:
            a, b = self.b, self.a
            object.__setattr__(self, "a", a)
            object.__setattr__(self, "b", b)

    @property
    def key(self) -> tuple[tuple[int, int], tuple[int, int]]:
        return (self.a.key, self.b.key)

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, Segment):
            return NotImplemented
        return self.key < other.key

    @property
    def kind(self) -> StepKind:
        return step_kind(self.a, self.b)

    def diagonal_cell(self) -> tuple[tuple[int, int], Diagonal]:
        """For a one-cell diagonal segment, its cell ``(x, y)`` and which diagonal it is."""
        if self.kind is not StepKind.DIAGONAL:
            raise ModelError(f"segment {self} is not a one-cell diagonal")
        # Canonical order puts the upper endpoint first, so a.y is the cell's row.
        diagonal = Diagonal.BACKSLASH if self.a.x < self.b.x else Diagonal.SLASH
        return (min(self.a.x, self.b.x), self.a.y), diagonal

    def __str__(self) -> str:
        return f"{self.a}-{self.b}"
