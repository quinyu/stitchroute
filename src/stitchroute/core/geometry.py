"""Grid geometry shared by every part of stitchroute.

Conventions (used everywhere):

* A *cell* ``(x, y)`` is one square of the chart. ``x`` grows to the right and
  ``y`` grows downward, so row 0 is the top row of the chart.
* A *hole* is a grid corner where the needle passes through the fabric
  (:class:`Hole`). Cell ``(x, y)`` has the corners NW ``(x, y)``,
  NE ``(x + 1, y)``, SW ``(x, y + 1)`` and SE ``(x + 1, y + 1)``.
* The two diagonals of a cell are :attr:`Diagonal.SLASH` (``/``, NE to SW) and
  :attr:`Diagonal.BACKSLASH` (``\\``, NW to SE).
* Canonical order is row-major: by ``y``, then by ``x``; corners of one cell in
  the fixed port order NW, NE, SW, SE; then stable ID. Every domain object has
  a ``key`` property that gives its canonical sort key.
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
class Hole:
    """A hole in the fabric: an integer grid corner."""

    x: int
    y: int

    def __post_init__(self) -> None:
        if type(self.x) is not int or type(self.y) is not int:  # the common case first, then the full check
            require_int(self.x, "x")
            require_int(self.y, "y")

    @property
    def key(self) -> tuple[int, int]:
        """Canonical sort key (row-major)."""
        return (self.y, self.x)

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, Hole):
            return NotImplemented
        return self.key < other.key

    def offset(self, dx: int, dy: int) -> Hole:
        return Hole(self.x + dx, self.y + dy)

    def __str__(self) -> str:
        return f"({self.x}, {self.y})"


class Corner(Enum):
    """A corner of a cell. The value is the port index used in canonical ordering."""

    NW = 0
    NE = 1
    SW = 2
    SE = 3

    def hole(self, x: int, y: int) -> Hole:
        """This corner of cell ``(x, y)``."""
        v = self._value_  # the plain attribute: reading .value goes through a descriptor
        return Hole(x + (v & 1), y + (v >> 1))


class StepKind(Enum):
    """The shape of a move between two holes."""

    SAME = "same"  # both holes are the same hole
    ORTHOGONAL = "orthogonal"  # one grid step left, right, up or down
    DIAGONAL = "diagonal"  # one cell step diagonally
    LONG = "long"  # anything longer than one step


def step_kind(a: Hole, b: Hole) -> StepKind:
    dx, dy = abs(b.x - a.x), abs(b.y - a.y)
    if dx == 0 and dy == 0:
        return StepKind.SAME
    if dx + dy == 1:
        return StepKind.ORTHOGONAL
    if dx == 1 and dy == 1:
        return StepKind.DIAGONAL
    return StepKind.LONG


def is_unit_step(a: Hole, b: Hole) -> bool:
    """True if ``a`` to ``b`` is one orthogonal grid step or one cell diagonal."""
    return step_kind(a, b) in (StepKind.ORTHOGONAL, StepKind.DIAGONAL)


def chebyshev(a: Hole, b: Hole) -> int:
    """Number of king moves from ``a`` to ``b``; unit steps have distance 1."""
    return max(abs(b.x - a.x), abs(b.y - a.y))


def manhattan(a: Hole, b: Hole) -> int:
    return abs(b.x - a.x) + abs(b.y - a.y)


class Diagonal(Enum):
    """One of the two diagonals of a cell. Displayed as ``/`` and ``\\``."""

    SLASH = "slash"  # "/": NE to SW
    BACKSLASH = "backslash"  # "\": NW to SE

    @property
    def other(self) -> Diagonal:
        return Diagonal.BACKSLASH if self is Diagonal.SLASH else Diagonal.SLASH

    @property
    def glyph(self) -> str:
        return "/" if self is Diagonal.SLASH else "\\"

    @property
    def corners(self) -> tuple[Corner, Corner]:
        """The two corners this diagonal joins, in port order."""
        if self is Diagonal.SLASH:
            return (Corner.NE, Corner.SW)
        return (Corner.NW, Corner.SE)

    def hole_pair(self, x: int, y: int) -> HolePair:
        """The hole pair this diagonal covers in cell ``(x, y)``."""
        first, second = self.corners
        return HolePair(first.hole(x, y), second.hole(x, y))


@functools.total_ordering
@dataclass(frozen=True, slots=True)
class HolePair:
    """An undirected pair of two different holes, stored in canonical order (``a < b``).

    ``HolePair(p, q) == HolePair(q, p)``. A hole pair is pure geometry; the
    front-stitch domain object is :class:`stitchroute.core.model.Segment`.
    """

    a: Hole
    b: Hole

    def __post_init__(self) -> None:
        if not isinstance(self.a, Hole) or not isinstance(self.b, Hole):
            raise ModelError("hole pair endpoints must be Holes")
        if self.a == self.b:
            raise ModelError(f"hole pair endpoints must differ, got {self.a} twice")
        if self.b < self.a:
            a, b = self.b, self.a
            object.__setattr__(self, "a", a)
            object.__setattr__(self, "b", b)

    @property
    def key(self) -> tuple[tuple[int, int], tuple[int, int]]:
        return (self.a.key, self.b.key)

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, HolePair):
            return NotImplemented
        return self.key < other.key

    @property
    def kind(self) -> StepKind:
        return step_kind(self.a, self.b)

    def diagonal_cell(self) -> tuple[tuple[int, int], Diagonal]:
        """For a one-cell diagonal, its cell ``(x, y)`` and which diagonal it is."""
        if self.kind is not StepKind.DIAGONAL:
            raise ModelError(f"hole pair {self} is not a one-cell diagonal")
        # Canonical order puts the upper endpoint first, so a.y is the cell's row.
        diagonal = Diagonal.BACKSLASH if self.a.x < self.b.x else Diagonal.SLASH
        return (min(self.a.x, self.b.x), self.a.y), diagonal

    def __str__(self) -> str:
        return f"{self.a}-{self.b}"


def cells_beside_step(a: Hole, b: Hole) -> tuple[tuple[int, int], ...]:
    """The cells a unit backside step relates to, for the empty-cell rule.

    A diagonal step crosses one cell. An orthogonal step lies along the edge
    between two cells: above and below it for a horizontal step, left and
    right of it for a vertical step. Cells outside the grid are included; the
    caller decides what they count as. Order is canonical.
    """
    kind = step_kind(a, b)
    x, y = min(a.x, b.x), min(a.y, b.y)
    if kind is StepKind.DIAGONAL:
        return ((x, y),)
    if kind is StepKind.ORTHOGONAL:
        if a.y == b.y:  # horizontal edge from (x, y) to (x + 1, y)
            return ((x, y - 1), (x, y))
        return ((x - 1, y), (x, y))  # vertical edge from (x, y) to (x, y + 1)
    raise ModelError(f"{a} to {b} is not a unit step")
