"""Domain model: colours, full-cross cells, ornaments, route settings and the project.

Invariants enforced here (a model object that exists is always valid):

* The over/under order of the two diagonals of a full cross is a single
  project-wide setting, :attr:`RouteSettings.over_diagonal`. :class:`Cell` has
  no orientation of its own, so a pattern with mixed orientations cannot be
  represented.
* An :class:`Ornament` spans exactly one step on the front: one orthogonal grid
  step or one cell diagonal. Anything else is refused when it is created.
* Every front segment carries at most one stitch element: an ornament may not
  repeat a cross leg or another ornament, and two diagonal ornaments may not
  cross in one cell (that would be a cross outside the global over/under rule).
* Everything placed on the grid lies inside it and uses a colour in the palette.
* Iteration order is canonical (row-major) and never depends on edit history.
"""

from __future__ import annotations

import dataclasses
import re
from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum

from .errors import ModelError
from .geometry import Diagonal, Point, Segment, StepKind, require_int, step_kind

MAX_GRID_SIZE = 2000
_COLOUR_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}")
_RGB_RE = re.compile(r"#[0-9A-Fa-f]{6}")


def _require_str(value: object, what: str) -> str:
    if not isinstance(value, str):
        raise ModelError(f"{what} must be a string, got {value!r}")
    return value


@dataclass(frozen=True, slots=True)
class Colour:
    """A thread colour in the project palette.

    ``id`` is the stable key that cells and ornaments refer to. ``rgb`` is
    ``#rrggbb`` (stored in lower case). ``symbol`` is the one-character chart
    symbol, or empty.
    """

    id: str
    name: str
    rgb: str
    symbol: str = ""

    def __post_init__(self) -> None:
        _require_str(self.id, "colour id")
        if not _COLOUR_ID_RE.fullmatch(self.id):
            raise ModelError(
                f"colour id {self.id!r} must be 1-32 characters from A-Z a-z 0-9 _ . -"
                " and start with a letter or digit"
            )
        _require_str(self.name, "colour name")
        _require_str(self.rgb, "colour rgb")
        if not _RGB_RE.fullmatch(self.rgb):
            raise ModelError(f"colour rgb {self.rgb!r} must look like #rrggbb")
        object.__setattr__(self, "rgb", self.rgb.lower())
        _require_str(self.symbol, "colour symbol")
        if len(self.symbol) > 1 or self.symbol.isspace():
            raise ModelError(f"colour symbol {self.symbol!r} must be one visible character or empty")

    @property
    def rgb_tuple(self) -> tuple[int, int, int]:
        return (int(self.rgb[1:3], 16), int(self.rgb[3:5], 16), int(self.rgb[5:7], 16))


@dataclass(frozen=True, slots=True)
class Cell:
    """A full cross stitch filling cell ``(x, y)`` in one colour.

    A cell deliberately has no orientation: which diagonal lies on top is
    decided for the whole project by :attr:`RouteSettings.over_diagonal`.
    """

    x: int
    y: int
    colour_id: str

    def __post_init__(self) -> None:
        require_int(self.x, "cell x")
        require_int(self.y, "cell y")
        _require_str(self.colour_id, "cell colour")

    @property
    def position(self) -> tuple[int, int]:
        return (self.x, self.y)

    @property
    def key(self) -> tuple[int, int]:
        return (self.y, self.x)

    def diagonal(self, diagonal: Diagonal) -> Segment:
        return diagonal.segment(self.x, self.y)


class OrnamentKind(Enum):
    ORTHOGONAL = "orthogonal"
    DIAGONAL = "diagonal"


@dataclass(frozen=True, slots=True)
class Ornament:
    """A single front stitch of exactly one step: orthogonal or one cell diagonal.

    Ornaments are undirected (the route picks the direction); the endpoints
    are stored in canonical order.
    """

    a: Point
    b: Point
    colour_id: str

    def __post_init__(self) -> None:
        if not isinstance(self.a, Point) or not isinstance(self.b, Point):
            raise ModelError("ornament endpoints must be Points")
        _require_str(self.colour_id, "ornament colour")
        kind = step_kind(self.a, self.b)
        if kind not in (StepKind.ORTHOGONAL, StepKind.DIAGONAL):
            raise ModelError(
                f"ornament {self.a}-{self.b} is not a single step: an ornament must be"
                " one orthogonal grid step or one cell diagonal"
            )
        if self.b < self.a:
            a, b = self.b, self.a
            object.__setattr__(self, "a", a)
            object.__setattr__(self, "b", b)

    @property
    def segment(self) -> Segment:
        return Segment(self.a, self.b)

    @property
    def kind(self) -> OrnamentKind:
        if step_kind(self.a, self.b) is StepKind.ORTHOGONAL:
            return OrnamentKind.ORTHOGONAL
        return OrnamentKind.DIAGONAL

    @property
    def key(self) -> tuple[tuple[int, int], tuple[int, int]]:
        return self.segment.key

    def diagonal_cell(self) -> tuple[tuple[int, int], Diagonal] | None:
        """For a diagonal ornament, its cell and diagonal; ``None`` for an orthogonal one."""
        if self.kind is OrnamentKind.ORTHOGONAL:
            return None
        return self.segment.diagonal_cell()


@dataclass(frozen=True, slots=True)
class RouteSettings:
    """Project-wide stitching settings.

    ``over_diagonal`` is the diagonal that lies on top in every full cross of
    the project; the other diagonal (the under-diagonal) is always stitched
    first. The cost fields are integers so that route costs never depend on
    the order in which they are added up. They are used by the router.
    """

    over_diagonal: Diagonal = Diagonal.BACKSLASH
    #: Cost of the preferred backside move: exactly one orthogonal grid step.
    orthogonal_step_cost: int = 1
    #: Cost of a one-cell diagonal backside move. Must exceed ``orthogonal_step_cost``.
    diagonal_step_cost: int = 3
    #: Cost per step of Chebyshev distance for a backside jump longer than one step.
    jump_cost_per_step: int = 4
    #: Cost of ending the thread and starting a new one.
    thread_break_cost: int = 24
    #: Longest backside jump (Chebyshev distance) that may be carried; longer
    #: jumps always become thread breaks.
    max_jump_steps: int = 3

    def __post_init__(self) -> None:
        if not isinstance(self.over_diagonal, Diagonal):
            raise ModelError(f"over_diagonal must be a Diagonal, got {self.over_diagonal!r}")
        for field in dataclasses.fields(self):
            if field.name == "over_diagonal":
                continue
            value = require_int(getattr(self, field.name), field.name)
            if value < 0:
                raise ModelError(f"{field.name} must not be negative, got {value}")
        if self.orthogonal_step_cost <= 0:
            raise ModelError("orthogonal_step_cost must be positive")
        if self.diagonal_step_cost <= self.orthogonal_step_cost:
            raise ModelError(
                "diagonal_step_cost must be greater than orthogonal_step_cost:"
                " diagonal backside moves are penalised"
            )
        if self.max_jump_steps < 1:
            raise ModelError("max_jump_steps must be at least 1")

    @property
    def under_diagonal(self) -> Diagonal:
        return self.over_diagonal.other

    def replace(self, **changes: object) -> RouteSettings:
        return dataclasses.replace(self, **changes)


class ElementRole(Enum):
    UNDER = "under"  # first diagonal of a full cross
    OVER = "over"  # second diagonal of a full cross, lies on top
    ORNAMENT = "ornament"


@dataclass(frozen=True, slots=True)
class StitchElement:
    """One front stitch that the pattern requires, in canonical form."""

    segment: Segment
    colour_id: str
    role: ElementRole
    #: The cross cell for UNDER and OVER elements, ``None`` for ornaments.
    cross_cell: tuple[int, int] | None

    @property
    def key(self) -> tuple[tuple[int, int], tuple[int, int]]:
        return self.segment.key


class Project:
    """A cross-stitch pattern: grid size, palette, full crosses, ornaments, settings.

    Every mutator checks the model invariants and raises :class:`ModelError`
    instead of making a change that would break one.
    """

    def __init__(
        self,
        width: int,
        height: int,
        *,
        name: str = "Untitled",
        colours: Iterable[Colour] = (),
        route_settings: RouteSettings | None = None,
    ) -> None:
        for what, value in (("width", width), ("height", height)):
            require_int(value, f"project {what}")
            if not 1 <= value <= MAX_GRID_SIZE:
                raise ModelError(f"project {what} must be between 1 and {MAX_GRID_SIZE}, got {value}")
        self._width = width
        self._height = height
        self._name = _require_str(name, "project name")
        self._colours: dict[str, Colour] = {}  # insertion order is palette order
        self._cells: dict[tuple[int, int], Cell] = {}
        self._ornaments: dict[Segment, Ornament] = {}
        self.route_settings = route_settings if route_settings is not None else RouteSettings()
        for colour in colours:
            self.add_colour(colour)

    # -- basic properties -------------------------------------------------

    @property
    def width(self) -> int:
        return self._width

    @property
    def height(self) -> int:
        return self._height

    @property
    def name(self) -> str:
        return self._name

    @name.setter
    def name(self, value: str) -> None:
        self._name = _require_str(value, "project name")

    @property
    def route_settings(self) -> RouteSettings:
        return self._route_settings

    @route_settings.setter
    def route_settings(self, value: RouteSettings) -> None:
        if not isinstance(value, RouteSettings):
            raise ModelError(f"route_settings must be RouteSettings, got {value!r}")
        self._route_settings = value

    def contains_cell(self, x: int, y: int) -> bool:
        return 0 <= x < self._width and 0 <= y < self._height

    def contains_hole(self, point: Point) -> bool:
        return 0 <= point.x <= self._width and 0 <= point.y <= self._height

    # -- palette ----------------------------------------------------------

    @property
    def colours(self) -> tuple[Colour, ...]:
        """The palette, in the user's palette order."""
        return tuple(self._colours.values())

    def colour(self, colour_id: str) -> Colour:
        try:
            return self._colours[colour_id]
        except KeyError:
            raise ModelError(f"unknown colour id {colour_id!r}") from None

    def has_colour(self, colour_id: str) -> bool:
        return colour_id in self._colours

    def add_colour(self, colour: Colour) -> None:
        if not isinstance(colour, Colour):
            raise ModelError(f"expected a Colour, got {colour!r}")
        if colour.id in self._colours:
            raise ModelError(f"colour id {colour.id!r} is already in the palette")
        self._check_symbol_free(colour)
        self._colours[colour.id] = colour

    def update_colour(self, colour: Colour) -> None:
        """Replace the palette entry with the same id, keeping its palette position."""
        if not isinstance(colour, Colour):
            raise ModelError(f"expected a Colour, got {colour!r}")
        self.colour(colour.id)
        self._check_symbol_free(colour)
        self._colours[colour.id] = colour

    def remove_colour(self, colour_id: str) -> None:
        self.colour(colour_id)
        used = self.colour_usage(colour_id)
        if used:
            raise ModelError(f"colour {colour_id!r} is still used by {used} stitch element(s)")
        del self._colours[colour_id]

    def colour_usage(self, colour_id: str) -> int:
        """Number of cells and ornaments that use ``colour_id``."""
        return sum(c.colour_id == colour_id for c in self._cells.values()) + sum(
            o.colour_id == colour_id for o in self._ornaments.values()
        )

    def _check_symbol_free(self, colour: Colour) -> None:
        if not colour.symbol:
            return
        for other in self._colours.values():
            if other.id != colour.id and other.symbol == colour.symbol:
                raise ModelError(
                    f"symbol {colour.symbol!r} is already used by colour {other.id!r}"
                )

    # -- full crosses -----------------------------------------------------

    @property
    def cells(self) -> tuple[Cell, ...]:
        """All full crosses in canonical (row-major) order."""
        return tuple(sorted(self._cells.values(), key=lambda c: c.key))

    def cell_at(self, x: int, y: int) -> Cell | None:
        return self._cells.get((x, y))

    def set_cell(self, x: int, y: int, colour_id: str) -> Cell:
        """Place (or repaint) a full cross at ``(x, y)``."""
        cell = Cell(x, y, colour_id)
        if not self.contains_cell(x, y):
            raise ModelError(f"cell ({x}, {y}) is outside the {self._width}x{self._height} grid")
        self.colour(colour_id)
        clashes = self.diagonal_ornaments_in_cell(x, y)
        if clashes:
            raise ModelError(
                f"cell ({x}, {y}) holds {len(clashes)} diagonal ornament(s);"
                " remove them before placing a full cross there"
            )
        self._cells[(x, y)] = cell
        return cell

    def clear_cell(self, x: int, y: int) -> Cell | None:
        """Remove the full cross at ``(x, y)``, returning it (or ``None``)."""
        return self._cells.pop((x, y), None)

    # -- ornaments --------------------------------------------------------

    @property
    def ornaments(self) -> tuple[Ornament, ...]:
        """All ornaments in canonical order."""
        return tuple(sorted(self._ornaments.values(), key=lambda o: o.key))

    def ornament_at(self, segment: Segment) -> Ornament | None:
        return self._ornaments.get(segment)

    def diagonal_ornaments_in_cell(self, x: int, y: int) -> tuple[Ornament, ...]:
        found = []
        for diagonal in (Diagonal.SLASH, Diagonal.BACKSLASH):
            ornament = self._ornaments.get(diagonal.segment(x, y))
            if ornament is not None:
                found.append(ornament)
        return tuple(found)

    def add_ornament(self, ornament: Ornament) -> None:
        if not isinstance(ornament, Ornament):
            raise ModelError(f"expected an Ornament, got {ornament!r}")
        segment = ornament.segment
        if not (self.contains_hole(segment.a) and self.contains_hole(segment.b)):
            raise ModelError(f"ornament {segment} is outside the {self._width}x{self._height} grid")
        self.colour(ornament.colour_id)
        if segment in self._ornaments:
            raise ModelError(f"an ornament already covers {segment}")
        located = ornament.diagonal_cell()
        if located is not None:
            (x, y), diagonal = located
            if (x, y) in self._cells:
                raise ModelError(
                    f"diagonal ornament {segment} would repeat a leg of the full cross in cell ({x}, {y})"
                )
            if diagonal.other.segment(x, y) in self._ornaments:
                raise ModelError(
                    f"diagonal ornament {segment} would cross another diagonal ornament in"
                    f" cell ({x}, {y}); use a full cross so the global over/under rule applies"
                )
        self._ornaments[segment] = ornament

    def remove_ornament(self, segment: Segment) -> Ornament | None:
        """Remove the ornament covering ``segment``, returning it (or ``None``)."""
        return self._ornaments.pop(segment, None)

    # -- derived views ----------------------------------------------------

    def stitch_elements(self) -> tuple[StitchElement, ...]:
        """Every front stitch the pattern requires, in canonical order.

        Full crosses come first, row-major, each as its under-diagonal then its
        over-diagonal (as set by :attr:`route_settings`); then ornaments in
        canonical order. This order is only a canonical listing, not a route.
        """
        under, over = self._route_settings.under_diagonal, self._route_settings.over_diagonal
        elements: list[StitchElement] = []
        for cell in self.cells:
            elements.append(StitchElement(cell.diagonal(under), cell.colour_id, ElementRole.UNDER, cell.position))
            elements.append(StitchElement(cell.diagonal(over), cell.colour_id, ElementRole.OVER, cell.position))
        for ornament in self.ornaments:
            elements.append(StitchElement(ornament.segment, ornament.colour_id, ElementRole.ORNAMENT, None))
        return tuple(elements)

    # -- comparison -------------------------------------------------------

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Project):
            return NotImplemented
        return (
            self._name == other._name
            and self._width == other._width
            and self._height == other._height
            and self.colours == other.colours  # palette order matters
            and self._cells == other._cells
            and self._ornaments == other._ornaments
            and self._route_settings == other._route_settings
        )

    __hash__ = None  # type: ignore[assignment]  # mutable

    def __repr__(self) -> str:
        return (
            f"Project(name={self._name!r}, size={self._width}x{self._height},"
            f" colours={len(self._colours)}, cells={len(self._cells)}, ornaments={len(self._ornaments)})"
        )
