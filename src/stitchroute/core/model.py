"""Domain model: colours, full-cross cells, ornaments, route settings, segments, the project.

Invariants enforced here (a model object that exists is always valid):

* The over/under order of the two diagonals of a full cross is one
  project-wide setting, :attr:`RouteSettings.over_diagonal`. :class:`Cell` has
  no orientation of its own, so a pattern with mixed orientations cannot be
  represented.
* An :class:`Ornament` spans exactly one step on the front, and its stated
  ``kind`` must match its endpoints.
* Ornament conflicts: no two ornaments on the same hole pair (whatever their
  colours); at most one diagonal ornament per cell; no diagonal ornament in a
  cell with a full cross. Orthogonal ornaments may border full-cross cells.
* Everything placed on the grid lies inside it and uses a colour in the palette.
* Each colour has its own chart symbol from :data:`SYMBOL_SHAPES`.
* Iteration order is canonical (row-major) and never depends on edit history.
* Regions (amendment 28) take cells inside the grid, no cell in two of them and no name twice, and a pattern has
  either regions or open repeats, not both.
"""

from __future__ import annotations

import dataclasses
import re
from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum

from .errors import ModelError
from .geometry import Diagonal, Hole, HolePair, StepKind, require_int, step_kind

MAX_GRID_SIZE = 2000
DEFAULT_FABRIC_COUNT = 14

#: Chart symbols, drawn as vector shapes. Palette size is limited to this list.
SYMBOL_SHAPES: tuple[str, ...] = (
    "circle",
    "square",
    "diamond",
    "triangle_up",
    "triangle_down",
    "triangle_left",
    "triangle_right",
    "plus",
    "cross",
    "star",
    "hexagon",
    "heart",
)

_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}")
_RGB_RE = re.compile(r"#[0-9A-Fa-f]{6}")


def _require_str(value: object, what: str) -> str:
    if not isinstance(value, str):
        raise ModelError(f"{what} must be a string, got {value!r}")
    return value


def _require_text(value: object, what: str) -> str:
    """A string that can be saved: one with a lone surrogate (``"\\ud800"`` in JSON) has no UTF-8 form."""
    _require_str(value, what)
    assert isinstance(value, str)
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise ModelError(f"{what} must be valid Unicode text, got {value!r}") from None
    return value


def _require_id(value: object, what: str) -> str:
    _require_str(value, what)
    if not _ID_RE.fullmatch(value):  # type: ignore[arg-type]
        raise ModelError(
            f"{what} {value!r} must be 1-32 characters from A-Z a-z 0-9 _ . -"
            " and start with a letter or digit"
        )
    return value  # type: ignore[return-value]


@dataclass(frozen=True, slots=True)
class Colour:
    """A thread colour in the project palette.

    ``id`` is the stable key that cells and ornaments refer to. ``rgb`` is
    ``#rrggbb`` (stored in lower case). ``symbol`` is a shape name from
    :data:`SYMBOL_SHAPES`. ``dmc_code`` and ``anchor_code`` are the thread's DMC and Anchor numbers, if known.
    """

    id: str
    name: str
    rgb: str
    symbol: str
    dmc_code: str | None = None
    anchor_code: str | None = None

    def __post_init__(self) -> None:
        _require_id(self.id, "colour id")
        _require_text(self.name, "colour name")
        _require_str(self.rgb, "colour rgb")
        if not _RGB_RE.fullmatch(self.rgb):
            raise ModelError(f"colour rgb {self.rgb!r} must look like #rrggbb")
        object.__setattr__(self, "rgb", self.rgb.lower())
        _require_str(self.symbol, "colour symbol")
        if self.symbol not in SYMBOL_SHAPES:
            raise ModelError(
                f"colour symbol {self.symbol!r} is not a chart shape; use one of: {', '.join(SYMBOL_SHAPES)}"
            )
        for field in ("dmc_code", "anchor_code"):
            code = getattr(self, field)
            if code is not None:
                _require_str(code, f"colour {field}")
                if not code or code != code.strip() or len(code) > 16:
                    raise ModelError(f"colour {field} {code!r} must be 1-16 characters without surrounding spaces")

    @property
    def rgb_tuple(self) -> tuple[int, int, int]:
        """``rgb`` as ``(r, g, b)`` integers 0-255."""
        return (int(self.rgb[1:3], 16), int(self.rgb[3:5], 16), int(self.rgb[5:7], 16))


#: The colour a new project starts with, so there is something to paint with (DMC 310, drawn a shade off black);
#: a picture's black is imported as this colour too (amendment 23).
FIRST_COLOUR = Colour("black", "Black", "#1a1a1a", "circle", "310", "403")


@dataclass(frozen=True, slots=True)
class Cell:
    """A full cross stitch filling cell ``(x, y)`` in one colour.

    Only cells with a full cross exist; an empty cell has no ``Cell``. A cell
    deliberately has no orientation: which diagonal lies on top is decided for
    the whole project by :attr:`RouteSettings.over_diagonal`.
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

    def diagonal(self, diagonal: Diagonal) -> HolePair:
        return diagonal.hole_pair(self.x, self.y)


class OrnamentKind(Enum):
    DIAGONAL = "diagonal"
    ORTHOGONAL = "orthogonal"


_ORNAMENT_STEP = {OrnamentKind.DIAGONAL: StepKind.DIAGONAL, OrnamentKind.ORTHOGONAL: StepKind.ORTHOGONAL}


@dataclass(frozen=True, slots=True)
class Ornament:
    """A single front stitch of exactly one step: one cell diagonal or one cell edge.

    ``kind`` is stated, not derived, and must match the endpoints. Ornaments
    are undirected (the route picks the direction); ``p1`` and ``p2`` are
    stored in canonical order.
    """

    id: str
    kind: OrnamentKind
    colour_id: str
    p1: Hole
    p2: Hole

    def __post_init__(self) -> None:
        _require_id(self.id, "ornament id")
        if not isinstance(self.kind, OrnamentKind):
            raise ModelError(f"ornament {self.id}: kind must be an OrnamentKind, got {self.kind!r}")
        _require_str(self.colour_id, "ornament colour")
        if not isinstance(self.p1, Hole) or not isinstance(self.p2, Hole):
            raise ModelError(f"ornament {self.id}: endpoints must be Holes")
        actual = step_kind(self.p1, self.p2)
        if actual not in (StepKind.ORTHOGONAL, StepKind.DIAGONAL):
            raise ModelError(
                f"ornament {self.id} from {self.p1} to {self.p2} is not a single step: an ornament"
                " must be exactly one cell diagonal or one cell edge"
            )
        if actual is not _ORNAMENT_STEP[self.kind]:
            raise ModelError(
                f"ornament {self.id} is declared {self.kind.value} but {self.p1}-{self.p2}"
                f" is a {actual.value} step"
            )
        if self.p2 < self.p1:
            p1, p2 = self.p2, self.p1
            object.__setattr__(self, "p1", p1)
            object.__setattr__(self, "p2", p2)

    @property
    def holes(self) -> HolePair:
        return HolePair(self.p1, self.p2)

    @property
    def role(self) -> SegmentRole:
        return SegmentRole.ORNAMENT

    @property
    def key(self) -> tuple[tuple[tuple[int, int], tuple[int, int]], str]:
        return (self.holes.key, self.id)

    def diagonal_cell(self) -> tuple[tuple[int, int], Diagonal] | None:
        """For a diagonal ornament, its cell and diagonal; ``None`` for an orthogonal one."""
        if self.kind is OrnamentKind.ORTHOGONAL:
            return None
        return self.holes.diagonal_cell()

    @property
    def orientation(self) -> Diagonal | None:
        located = self.diagonal_cell()
        return None if located is None else located[1]


class RoutingMode(Enum):
    PERFECT = "perfect"
    CROSS_FIRST = "cross_first"  # reserved; not implemented yet


class OpenRepeatRouting(Enum):
    """How an open repeat's copies are worked (amendments 17, 18 and 19)."""

    UNIT_BY_UNIT = "unit_by_unit"  # the same route in every unit, each unit's end joined to the next one's start
    OUT_AND_BACK = "out_and_back"  # lanes along the copies, joined at the ends
    #: A flipped repeat stencil by stencil, each the one before it mirrored and worked backwards, even where unit by
    #: unit costs less; a clean repeat unit by unit.
    STENCIL_BY_STENCIL = "stencil_by_stencil"


@dataclass(frozen=True, slots=True)
class RouteSettings:
    """Project-wide routing settings. All costs are integers.

    ``over_diagonal`` is the diagonal that lies on top in every full cross of
    the project; the other diagonal (the under-diagonal) is always worked
    first. Travel costs: each unit grid step costs 1, plus ``diagonal_penalty``
    if it is diagonal, plus ``empty_cell_penalty`` if it runs over blank
    fabric, plus ``long_jump_penalty`` for each step of a travel after its
    first.
    """

    over_diagonal: Diagonal = Diagonal.BACKSLASH
    routing_mode: RoutingMode = RoutingMode.PERFECT
    diagonal_penalty: int = 4
    long_jump_penalty: int = 1
    empty_cell_penalty: int = 1
    thread_break_cost: int = 10
    colour_change_cost: int = 2
    #: Longest travel (in unit steps) that may be carried; ``None`` for no limit.
    max_travel_length: int | None = None
    open_repeats: OpenRepeatRouting = OpenRepeatRouting.UNIT_BY_UNIT

    def __post_init__(self) -> None:
        if not isinstance(self.over_diagonal, Diagonal):
            raise ModelError(f"over_diagonal must be a Diagonal, got {self.over_diagonal!r}")
        if not isinstance(self.routing_mode, RoutingMode):
            raise ModelError(f"routing_mode must be a RoutingMode, got {self.routing_mode!r}")
        if self.routing_mode is not RoutingMode.PERFECT:
            raise ModelError(f"routing_mode {self.routing_mode.value!r} is reserved and not implemented yet")
        if not isinstance(self.open_repeats, OpenRepeatRouting):
            raise ModelError(f"open_repeats must be an OpenRepeatRouting, got {self.open_repeats!r}")
        for name in (
            "diagonal_penalty",
            "long_jump_penalty",
            "empty_cell_penalty",
            "thread_break_cost",
            "colour_change_cost",
        ):
            if require_int(getattr(self, name), name) < 0:
                raise ModelError(f"{name} must not be negative, got {getattr(self, name)}")
        if self.diagonal_penalty < 1:
            raise ModelError("diagonal_penalty must be at least 1: diagonal backside moves are penalised")
        if self.max_travel_length is not None:
            require_int(self.max_travel_length, "max_travel_length")
            if self.max_travel_length < 1:
                raise ModelError("max_travel_length must be at least 1, or None for no limit")

    @property
    def under_diagonal(self) -> Diagonal:
        return self.over_diagonal.other

    def breaks_thread(self, travel_cost: int, travel_length: int) -> bool:
        """Whether the best travel is replaced by ending the thread and starting a new one.

        A break is chosen only when the travel costs strictly more than
        ``thread_break_cost`` (equal cost continues the thread), or when the
        travel is longer than ``max_travel_length``.
        """
        require_int(travel_cost, "travel_cost")
        require_int(travel_length, "travel_length")
        if self.max_travel_length is not None and travel_length > self.max_travel_length:
            return True
        return travel_cost > self.thread_break_cost

    def replace(self, **changes: object) -> RouteSettings:
        return dataclasses.replace(self, **changes)


class SegmentKind(Enum):
    FULL_CROSS_DIAGONAL = "full_cross_diagonal"
    ORNAMENT = "ornament"


class SegmentRole(Enum):
    UNDER = "under"  # first diagonal of a full cross
    OVER = "over"  # second diagonal of a full cross, lies on top
    ORNAMENT = "ornament"


@dataclass(frozen=True, slots=True)
class Segment:
    """One atomic front stitch: a diagonal of a full cross, or an ornament.

    In a route, the needle comes up at ``p1`` and goes down at ``p2``. The
    segments a project requires (:meth:`Project.segments`) are listed with
    ``p1 < p2``. Only types are checked here; whether a segment belongs to a
    pattern is checked by :func:`stitchroute.core.invariants.validate_route`.
    """

    kind: SegmentKind
    cell: tuple[int, int] | None
    colour_id: str
    role: SegmentRole
    p1: Hole
    p2: Hole
    orientation: Diagonal | None

    def __post_init__(self) -> None:
        if not isinstance(self.kind, SegmentKind):
            raise ModelError(f"segment kind must be a SegmentKind, got {self.kind!r}")
        if not isinstance(self.role, SegmentRole):
            raise ModelError(f"segment role must be a SegmentRole, got {self.role!r}")
        if self.cell is not None:
            if not (isinstance(self.cell, tuple) and len(self.cell) == 2):
                raise ModelError(f"segment cell must be an (x, y) tuple or None, got {self.cell!r}")
            require_int(self.cell[0], "segment cell x")
            require_int(self.cell[1], "segment cell y")
        _require_str(self.colour_id, "segment colour")
        if not isinstance(self.p1, Hole) or not isinstance(self.p2, Hole):
            raise ModelError("segment endpoints must be Holes")
        if self.orientation is not None and not isinstance(self.orientation, Diagonal):
            raise ModelError(f"segment orientation must be a Diagonal or None, got {self.orientation!r}")

    @property
    def holes(self) -> HolePair:
        """The undirected hole pair (raises ``ModelError`` if ``p1 == p2``)."""
        return HolePair(self.p1, self.p2)

    @property
    def key(self) -> tuple[tuple[int, int], tuple[int, int]]:
        return (min(self.p1, self.p2).key, max(self.p1, self.p2).key)

    def reversed(self) -> Segment:
        """The same segment worked in the other direction."""
        return dataclasses.replace(self, p1=self.p2, p2=self.p1)


class GeneratorKind(Enum):
    """A symmetry of the cell grid. Values are the JSON names; the order is canonical."""

    TRANSLATE = "translate"
    ROT180 = "rot180"
    ROT90 = "rot90"  # clockwise on screen (y downward)
    ROT270 = "rot270"
    MIRROR_V = "mirror_v"  # a vertical axis x = c
    MIRROR_H = "mirror_h"  # a horizontal axis y = c
    MIRROR_DIAG_BS = "mirror_diag_bs"  # an axis x - y = c, along "\"
    MIRROR_DIAG_FS = "mirror_diag_fs"  # an axis x + y = c, along "/"


#: Whether a generator keeps every diagonal's orientation (+1: ``\`` stays ``\``)
#: or swaps ``/`` and ``\`` (-1). Only +1 generators keep the global over-diagonal,
#: so only they may copy a route.
ORIENTATION_SIGNS: dict[GeneratorKind, int] = {
    GeneratorKind.TRANSLATE: 1,
    GeneratorKind.ROT180: 1,
    GeneratorKind.MIRROR_DIAG_BS: 1,
    GeneratorKind.MIRROR_DIAG_FS: 1,
    GeneratorKind.MIRROR_V: -1,
    GeneratorKind.MIRROR_H: -1,
    GeneratorKind.ROT90: -1,
    GeneratorKind.ROT270: -1,
}


def orientation_sign(kind: GeneratorKind) -> int:
    """+1 if ``kind`` keeps the orientation of diagonals, -1 if it swaps them."""
    return ORIENTATION_SIGNS[kind]


class MotifRepeatType(Enum):
    FRONT_FRONT = "front_front"
    FRONT_BACK = "front_back"


def _int_tuple(value: object, length: int, what: str) -> tuple[int, ...]:
    if not isinstance(value, tuple) or len(value) != length:
        raise ModelError(f"{what} must be a tuple of {length} integers, got {value!r}")
    for v in value:
        require_int(v, what)
    return value


@dataclass(frozen=True, slots=True)
class Generator:
    """One detected symmetry of a band, a colour layer or the whole pattern.

    ``vector`` is set for translations, ``axis`` for everything else: for a
    mirror the line ``a*x + b*y = c`` in hole coordinates, for a rotation the
    centre ``(a/c, b/c)``. Both are integers in lowest terms, so a half-cell
    axis or centre needs no fractions.
    """

    id: str
    kind: GeneratorKind
    vector: tuple[int, int] | None = None
    axis: tuple[int, int, int] | None = None
    orientation_sign: int = 1
    preserves_all_colours: bool = True
    #: The colour layer it was detected on, if only that layer has it.
    colour_id: str | None = None

    def __post_init__(self) -> None:
        _require_str(self.id, "generator id")
        if not isinstance(self.kind, GeneratorKind):
            raise ModelError(f"generator kind must be a GeneratorKind, got {self.kind!r}")
        if self.kind is GeneratorKind.TRANSLATE:
            if self.vector is None or self.axis is not None:
                raise ModelError("a translation has a vector and no axis")
            _int_tuple(self.vector, 2, "generator vector")
        else:
            if self.axis is None or self.vector is not None:
                raise ModelError(f"a {self.kind.value} generator has an axis and no vector")
            _int_tuple(self.axis, 3, "generator axis")
        if self.orientation_sign != orientation_sign(self.kind):
            raise ModelError(
                f"a {self.kind.value} generator has orientation sign {orientation_sign(self.kind)},"
                f" not {self.orientation_sign}"
            )
        if self.preserves_all_colours != (self.colour_id is None):
            raise ModelError("a generator found on one colour layer names that colour and preserves no other")

    @property
    def geometry(self) -> tuple[str, tuple[int, ...] | None, tuple[int, ...] | None]:
        """What the generator does, without its id or colour: ``(kind, vector, axis)``."""
        return (self.kind.value, self.vector, self.axis)


@dataclass(frozen=True, slots=True)
class BandSymmetry:
    """The symmetry of one band: rows ``y_range[0] <= y < y_range[1]``, columns ``x_range[0] <= x < x_range[1]``."""

    band_id: str
    y_range: tuple[int, int]
    x_range: tuple[int, int]
    primitive_generators: tuple[Generator, ...] = ()
    composite_translation: Generator | None = None
    motif_repeat_type: MotifRepeatType = MotifRepeatType.FRONT_FRONT
    #: Detected generators with orientation sign +1 (the band's, then colour-layer ones).
    route_copy_generators: tuple[Generator, ...] = ()
    #: Detected generators with orientation sign -1.
    re_solve_generators: tuple[Generator, ...] = ()
    #: Full-cross blocks that a -1 generator maps onto themselves.
    self_symmetric_components: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _require_str(self.band_id, "band id")
        _int_tuple(self.y_range, 2, "band y_range")
        _int_tuple(self.x_range, 2, "band x_range")
        for name in ("primitive_generators", "route_copy_generators", "re_solve_generators", "self_symmetric_components"):
            object.__setattr__(self, name, tuple(getattr(self, name)))
        if any(g.orientation_sign != 1 for g in self.route_copy_generators):
            raise ModelError("route-copy generators must have orientation sign +1")
        if any(g.orientation_sign != -1 for g in self.re_solve_generators):
            raise ModelError("re-solve generators must have orientation sign -1")
        if not isinstance(self.motif_repeat_type, MotifRepeatType):
            raise ModelError(f"motif_repeat_type must be a MotifRepeatType, got {self.motif_repeat_type!r}")


@dataclass(frozen=True, slots=True)
class SymmetryInfo:
    """Detected symmetry: per band, and of the whole pattern.

    Symmetry is derived from the pattern. The router detects it and reports
    it with the route; ``Project.symmetry`` stays reserved, is cleared
    whenever the pattern changes and is not stored in project files.
    """

    bands: tuple[BandSymmetry, ...] = ()
    global_generators: tuple[Generator, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "bands", tuple(self.bands))
        object.__setattr__(self, "global_generators", tuple(self.global_generators))


class RepeatAxis(Enum):
    """Which way a repeat's copies go: ``ACROSS`` to the left and right, ``DOWN`` up and down."""

    ACROSS = "across"
    DOWN = "down"


class RepeatKind(Enum):
    """``CLEAN``: every copy as drawn. ``FLIPPED``: every copy mirrored where it meets its neighbour."""

    CLEAN = "clean"
    FLIPPED = "flipped"


@dataclass(frozen=True, slots=True)
class Repeat:
    """A repeat made in the editor, kept with the project so routing can use it (SPEC amendment 13).

    Positions count half cells along the axis from the left (``ACROSS``) or top (``DOWN``) edge: even on a grid
    line, odd in the middle of a cell. ``start`` and ``end`` bound the part repeated; ``extent`` bounds the part
    and its copies. ``band`` is the first and last row (``ACROSS``) or column (``DOWN``) it covers, from 0. A clean
    repeat moves the part by its length; a flipped one mirrors it at ``start``, ``end`` and every position a
    length further on, so it also moves by twice the length.
    """

    axis: RepeatAxis
    kind: RepeatKind
    start: int
    end: int
    band: tuple[int, int]
    extent: tuple[int, int]

    def __post_init__(self) -> None:
        if not isinstance(self.axis, RepeatAxis):
            raise ModelError(f"repeat axis must be a RepeatAxis, got {self.axis!r}")
        if not isinstance(self.kind, RepeatKind):
            raise ModelError(f"repeat kind must be a RepeatKind, got {self.kind!r}")
        require_int(self.start, "repeat start")
        require_int(self.end, "repeat end")
        band = _int_tuple(self.band, 2, "repeat band")
        extent = _int_tuple(self.extent, 2, "repeat extent")
        if not 0 <= extent[0] <= self.start < self.end <= extent[1]:
            raise ModelError(
                f"a repeat's part ({self.start} to {self.end} half cells) must lie inside its extent"
                f" ({extent[0]} to {extent[1]}), from 0"
            )
        if self.kind is RepeatKind.CLEAN and (self.start % 2 or self.end % 2):
            raise ModelError("a clean repeat starts and ends on grid lines (even half-cell positions)")
        if not 0 <= band[0] <= band[1]:
            raise ModelError(f"a repeat's band must run from a first to a last row or column, from 0, not {band!r}")

    @property
    def span(self) -> int:
        """The part's length in half cells."""
        return self.end - self.start

    def borders(self) -> tuple[int, ...]:
        """Where one copy meets the next inside the extent, the part's start and end included, in half cells."""
        first = self.start - (self.start - self.extent[0]) // self.span * self.span
        return tuple(range(first, self.extent[1] + 1, self.span))

    def turning_lines(self) -> tuple[int, ...]:
        """A flipped repeat's mirror positions inside its extent, in half cells (none for a clean repeat)."""
        return () if self.kind is RepeatKind.CLEAN else self.borders()

    def fits(self, width: int, height: int) -> bool:
        length, other = (width, height) if self.axis is RepeatAxis.ACROSS else (height, width)
        return self.extent[1] <= 2 * length and self.band[1] < other


#: Most times an open repeat's part may appear (the stretched pattern must also fit :data:`MAX_GRID_SIZE`).
MAX_STRETCH_COPIES = 999


class StretchAlign(Enum):
    """Where an open repeat's copies are cut when they do not fill their room whole (SPEC amendment 26).

    ``START``: the copies run on from the part as drawn, the last one cut. ``END``: they keep their place at the far
    end, the first one cut. ``CENTRE``: whole periods in the middle, the partial copies at the two ends as equal as
    the grid allows, so that a band mirrored about its middle stays so."""

    START = "start"
    CENTRE = "centre"
    END = "end"


@dataclass(frozen=True, slots=True)
class Stretch:
    """An open repeat (SPEC amendment 17): a part of the pattern that repeats as often as the stitcher likes.

    ``start`` and ``end`` bound the part along ``axis`` in half cells, as for :class:`Repeat`: a clean repeat starts
    and ends on grid lines, a flipped one may also turn in the middle of a cell. The canvas holds the part once;
    ``copies`` is how many times it appears as drawn when the pattern is stretched, a flipped repeat putting a
    mirrored copy between each two. What is drawn before and after the part are its end (or corner) pieces, which
    move apart to make room for the copies. Without a ``band`` the part takes every row (column) of the grid, so a
    frame stretches both ways with one open repeat in each direction.

    Amendment 26: ``band`` is the first and last row (``ACROSS``) or column (``DOWN``) an open repeat covers, from 0,
    so that bands side by side can each repeat with their own period; ``extent`` bounds, in half cells around the
    part, the room its copies fill on the canvas (the part itself if ``None``), its end pieces lying outside it;
    ``length``, given in place of ``copies``, is how many cells the stitched pattern takes along the axis, the
    copies filling their room up to it and cut where it falls, as ``align`` says.
    """

    axis: RepeatAxis
    kind: RepeatKind
    start: int
    end: int
    copies: int | None = 3
    band: tuple[int, int] | None = None
    extent: tuple[int, int] | None = None
    align: StretchAlign = StretchAlign.START
    length: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.axis, RepeatAxis):
            raise ModelError(f"open repeat axis must be a RepeatAxis, got {self.axis!r}")
        if not isinstance(self.kind, RepeatKind):
            raise ModelError(f"open repeat kind must be a RepeatKind, got {self.kind!r}")
        if not isinstance(self.align, StretchAlign):
            raise ModelError(f"open repeat alignment must be a StretchAlign, got {self.align!r}")
        require_int(self.start, "open repeat start")
        require_int(self.end, "open repeat end")
        if not 0 <= self.start < self.end:
            raise ModelError(
                f"an open repeat's part must run from a start to a later end, from 0, not {self.start} to {self.end}"
            )
        if self.kind is RepeatKind.CLEAN and (self.start % 2 or self.end % 2):
            raise ModelError("a clean repeat starts and ends on grid lines (even half-cell positions)")
        if (self.copies is None) == (self.length is None):
            raise ModelError("an open repeat gives either how often its part appears or the stitched length, not both")
        if self.copies is not None:
            require_int(self.copies, "open repeat copies")
            if not 1 <= self.copies <= MAX_STRETCH_COPIES:
                raise ModelError(f"an open repeat's part appears 1 to {MAX_STRETCH_COPIES} times, not {self.copies}")
        if self.length is not None:
            require_int(self.length, "open repeat length")
            if not 1 <= self.length <= MAX_GRID_SIZE:
                raise ModelError(f"a stitched length is 1 to {MAX_GRID_SIZE} cells, not {self.length}")
        if self.band is not None:
            band = _int_tuple(tuple(self.band) if isinstance(self.band, list) else self.band, 2, "open repeat band")
            if not 0 <= band[0] <= band[1]:
                raise ModelError(
                    f"an open repeat's band must run from a first to a last row or column, from 0, not {band!r}"
                )
        if self.extent is not None:
            extent = _int_tuple(tuple(self.extent) if isinstance(self.extent, list) else self.extent, 2,
                                "open repeat extent")
            if not 0 <= extent[0] <= self.start < self.end <= extent[1]:
                raise ModelError(
                    f"an open repeat's part ({self.start} to {self.end} half cells) must lie inside the room its"
                    f" copies fill ({extent[0]} to {extent[1]}), from 0"
                )
            if self.kind is RepeatKind.CLEAN and (extent[0] % 2 or extent[1] % 2):
                raise ModelError("a clean repeat's copies fill room from grid line to grid line")
            object.__setattr__(self, "extent", extent)
        if self.band is not None:
            object.__setattr__(self, "band", tuple(self.band))

    @property
    def span(self) -> int:
        """The part's length in half cells."""
        return self.end - self.start

    @property
    def period(self) -> int:
        """Half cells from one appearance of the part as drawn to the next."""
        return self.span if self.kind is RepeatKind.CLEAN else 2 * self.span

    @property
    def room(self) -> tuple[int, int]:
        """The room the copies fill on the canvas, in half cells: the extent, or the part itself."""
        return self.extent if self.extent is not None else (self.start, self.end)

    def canvas_length(self, width: int, height: int) -> int:
        """The canvas's cells along the axis."""
        return width if self.axis is RepeatAxis.ACROSS else height

    def stitched_length(self, canvas_length: int) -> int:
        """The stitched pattern's cells along the axis, on a canvas ``canvas_length`` cells long."""
        if self.length is not None:
            return self.length
        assert self.copies is not None
        return canvas_length + (self.copies - 1) * self.period // 2

    def inserted(self, canvas_length: int) -> int:
        """Cells the copies add along the axis, on a canvas ``canvas_length`` cells long."""
        return self.stitched_length(canvas_length) - canvas_length

    def fits(self, width: int, height: int) -> bool:
        length = self.canvas_length(width, height)
        other = height if self.axis is RepeatAxis.ACROSS else width
        return self.room[1] <= 2 * length and (self.band is None or self.band[1] < other)

    def with_length(self, length: int | None = None, copies: int | None = None) -> Stretch:
        """The same open repeat with another stitched length, or (with ``copies``) as often as that says."""
        return dataclasses.replace(self, copies=copies, length=None if copies is not None else length)


#: Most characters in a region's name.
MAX_REGION_NAME = 32


@dataclass(frozen=True, slots=True)
class Region:
    """A part of the pattern routed on its own (SPEC amendment 28): a name and the cells it takes, stitched or not.

    A full cross or a diagonal ornament goes with the region that holds its cell, a straight ornament with the region
    that holds a cell on either side of it: the first such region in :attr:`Project.regions` where there are two.
    ``cells`` is kept as a frozenset of ``(x, y)``; the name is shown and saved as given, so it must be 1 to
    :data:`MAX_REGION_NAME` characters with no space at either end and no control characters.
    """

    name: str
    cells: frozenset[tuple[int, int]]

    def __post_init__(self) -> None:
        _require_text(self.name, "region name")
        if not self.name or self.name != self.name.strip() or len(self.name) > MAX_REGION_NAME:
            raise ModelError(
                f"a region's name is 1 to {MAX_REGION_NAME} characters with no space at either end, not {self.name!r}"
            )
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in self.name):
            raise ModelError(f"a region's name has no control characters, not {self.name!r}")
        if isinstance(self.cells, (str, bytes)) or not hasattr(self.cells, "__iter__"):
            raise ModelError(f"a region's cells must be (x, y) pairs, got {self.cells!r}")
        cells = []
        for cell in self.cells:
            x, y = _int_tuple(tuple(cell) if isinstance(cell, list) else cell, 2, "region cell")
            if x < 0 or y < 0:
                raise ModelError(f"region {self.name!r} has cell ({x}, {y}); cells count from 0")
            cells.append((x, y))
        if not cells:
            raise ModelError(f"region {self.name!r} takes no cells")
        object.__setattr__(self, "cells", frozenset(cells))

    def bounds(self) -> tuple[int, int, int, int]:
        """The smallest box of cells holding the region, as holes ``(x0, y0, x1, y1)``: cells ``x0`` to ``x1 - 1``."""
        xs = [x for x, _ in self.cells]
        ys = [y for _, y in self.cells]
        return (min(xs), min(ys), max(xs) + 1, max(ys) + 1)

    def runs(self) -> tuple[tuple[int, int, int], ...]:
        """The cells as runs along rows, ``(y, first x, last x)``, row by row and left to right, each as long as it
        goes: how a project file lists them."""
        found: list[tuple[int, int, int]] = []
        for x, y in sorted(self.cells, key=lambda c: (c[1], c[0])):
            if found and found[-1][0] == y and found[-1][2] == x - 1:
                found[-1] = (y, found[-1][1], x)
            else:
                found.append((y, x, x))
        return tuple(found)


class Project:
    """A cross-stitch pattern: grid size, fabric, palette, full crosses, ornaments, settings.

    Every mutator checks the model invariants and raises :class:`ModelError`
    instead of making a change that would break one.
    """

    def __init__(
        self,
        width: int,
        height: int,
        *,
        name: str = "Untitled",
        fabric_count: int = DEFAULT_FABRIC_COUNT,
        colours: Iterable[Colour] = (),
        route_settings: RouteSettings | None = None,
    ) -> None:
        for what, value in (("width", width), ("height", height)):
            require_int(value, f"project {what}")
            if not 1 <= value <= MAX_GRID_SIZE:
                raise ModelError(f"project {what} must be between 1 and {MAX_GRID_SIZE} cells, got {value}")
        self._width = width
        self._height = height
        self._name = _require_text(name, "project name")
        self._colours: dict[str, Colour] = {}  # insertion order is palette order
        self._cells: dict[tuple[int, int], Cell] = {}
        self._sorted_cells: tuple[Cell, ...] | None = None  # :attr:`cells`, until a cross is placed or removed
        self._ornaments: dict[HolePair, Ornament] = {}
        self._ornament_ids: dict[str, HolePair] = {}
        self._symmetry: SymmetryInfo | None = None
        self._repeats: tuple[Repeat, ...] = ()
        self._stretches: tuple[Stretch, ...] = ()
        self._regions: tuple[Region, ...] = ()
        self.fabric_count = fabric_count
        self.route_settings = route_settings if route_settings is not None else RouteSettings()
        for colour in colours:
            self.add_colour(colour)

    # -- basic properties -------------------------------------------------

    @property
    def width(self) -> int:
        """Width in cells."""
        return self._width

    @property
    def height(self) -> int:
        """Height in cells."""
        return self._height

    @property
    def name(self) -> str:
        return self._name

    @name.setter
    def name(self, value: str) -> None:
        self._name = _require_text(value, "project name")

    @property
    def fabric_count(self) -> int:
        """Fabric count in stitches per inch."""
        return self._fabric_count

    @fabric_count.setter
    def fabric_count(self, value: int) -> None:
        require_int(value, "fabric_count")
        if value < 1:
            raise ModelError(f"fabric_count must be positive, got {value}")
        self._fabric_count = value

    @property
    def route_settings(self) -> RouteSettings:
        return self._route_settings

    @route_settings.setter
    def route_settings(self, value: RouteSettings) -> None:
        if not isinstance(value, RouteSettings):
            raise ModelError(f"route_settings must be RouteSettings, got {value!r}")
        self._route_settings = value

    @property
    def symmetry(self) -> SymmetryInfo | None:
        """Reserved and always ``None`` unless set by a caller: the router reports detected
        symmetry with the route (``Route.symmetry``) and never sets this, so routing does not
        change the project or its JSON."""
        return self._symmetry

    @symmetry.setter
    def symmetry(self, value: SymmetryInfo | None) -> None:
        if value is not None and not isinstance(value, SymmetryInfo):
            raise ModelError(f"symmetry must be SymmetryInfo or None, got {value!r}")
        self._symmetry = value

    @property
    def repeats(self) -> tuple[Repeat, ...]:
        """Repeats made in the editor, kept for routing (amendment 13). Editing the pattern keeps them: routing
        uses a repeat only where the stitches still follow it."""
        return self._repeats

    @repeats.setter
    def repeats(self, value: Iterable[Repeat]) -> None:
        value = tuple(value)
        for repeat in value:
            if not isinstance(repeat, Repeat):
                raise ModelError(f"repeats must be Repeat objects, got {repeat!r}")
            if not repeat.fits(self._width, self._height):
                raise ModelError(f"repeat {repeat} does not fit the {self._width}x{self._height} grid")
        if len(set(value)) != len(value):
            raise ModelError("the same repeat is kept twice")
        self._repeats = value

    @property
    def stretches(self) -> tuple[Stretch, ...]:
        """Open repeats (amendment 17): at most one in each direction, across first; or one for each of several
        bands, one way only (amendment 26), in order."""
        return self._stretches

    @stretches.setter
    def stretches(self, value: Iterable[Stretch]) -> None:
        self._stretches = self.checked_stretches(value)

    def checked_stretches(self, value: Iterable[Stretch]) -> tuple[Stretch, ...]:
        """``value`` in the order :attr:`stretches` keeps it, or the :class:`ModelError` it would refuse it with;
        the project is not changed."""
        value = tuple(value)
        if value and self._regions:
            raise ModelError("a pattern with regions has no open repeats (amendment 28)")
        for stretch in value:
            if not isinstance(stretch, Stretch):
                raise ModelError(f"open repeats must be Stretch objects, got {stretch!r}")
            if not stretch.fits(self._width, self._height):
                raise ModelError(f"open repeat {stretch} does not fit the {self._width}x{self._height} grid")
            length = stretch.canvas_length(self._width, self._height)
            size = stretch.stitched_length(length)
            if size > MAX_GRID_SIZE:
                what = f"{stretch.copies} copies" if stretch.copies is not None else "the open repeat"
                raise ModelError(f"{what} would make the pattern {size} cells long; at most {MAX_GRID_SIZE}")
            if size < length:
                raise ModelError(
                    f"a stitched length of {size} cells is shorter than the {length} cells the pattern is drawn on"
                )
        for axis in RepeatAxis:
            along = [s for s in value if s.axis is axis]
            banded = [s for s in along if s.band is not None]
            if len(along) > 1 and not banded:
                raise ModelError("at most one open repeat in each direction")
            if len(banded) < len(along) and banded:
                raise ModelError("an open repeat of single bands shares its direction with none of every row or column")
            if not banded:
                continue
            if any(s.axis is not axis for s in value):
                raise ModelError(
                    "open repeats of single bands go one way only, with no open repeat the other way (amendment 26)"
                )
            spans = sorted(s.band for s in banded)
            for (_, last), (first, _) in zip(spans, spans[1:]):
                if first <= last:
                    raise ModelError("two open repeats cover the same row or column")
            length = banded[0].canvas_length(self._width, self._height)
            sizes = {s.stitched_length(length) for s in banded}
            if len(sizes) > 1:
                raise ModelError(
                    f"open repeats the same way must stretch the pattern to one length, not {sorted(sizes)} cells"
                )
        def order(s: Stretch) -> tuple[bool, int]:
            return (s.axis is not RepeatAxis.ACROSS, -1 if s.band is None else s.band[0])

        return tuple(sorted(value, key=order))

    @property
    def regions(self) -> tuple[Region, ...]:
        """Parts of the pattern routed each on its own, in the order they are routed (amendment 28); none in a
        pattern with open repeats. No cell is in two regions, and no two regions share a name."""
        return self._regions

    @regions.setter
    def regions(self, value: Iterable[Region]) -> None:
        value = tuple(value)
        if value and self._stretches:
            raise ModelError("a pattern with open repeats has no regions (amendment 28)")
        names: set[str] = set()
        taken: dict[tuple[int, int], str] = {}
        for region in value:
            if not isinstance(region, Region):
                raise ModelError(f"regions must be Region objects, got {region!r}")
            if region.name in names:
                raise ModelError(f"two regions are named {region.name!r}")
            names.add(region.name)
            for x, y in sorted(region.cells, key=lambda c: (c[1], c[0])):
                if not self.contains_cell(x, y):
                    raise ModelError(
                        f"region {region.name!r} has cell ({x}, {y}), outside the {self._width}x{self._height} grid"
                    )
                if (x, y) in taken:
                    raise ModelError(f"cell ({x}, {y}) is in both region {taken[(x, y)]!r} and {region.name!r}")
                taken[(x, y)] = region.name
        self._regions = value

    def _pattern_changed(self) -> None:
        self._symmetry = None

    def contains_cell(self, x: int, y: int) -> bool:
        return 0 <= x < self._width and 0 <= y < self._height

    def contains_hole(self, hole: Hole) -> bool:
        return 0 <= hole.x <= self._width and 0 <= hole.y <= self._height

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

    def free_symbols(self) -> tuple[str, ...]:
        """Chart symbols not yet used by the palette, in :data:`SYMBOL_SHAPES` order."""
        used = {c.symbol for c in self._colours.values()}
        return tuple(s for s in SYMBOL_SHAPES if s not in used)

    def add_colour(self, colour: Colour) -> None:
        if not isinstance(colour, Colour):
            raise ModelError(f"expected a Colour, got {colour!r}")
        if colour.id in self._colours:
            raise ModelError(f"colour id {colour.id!r} is already in the palette")
        if len(self._colours) >= len(SYMBOL_SHAPES):
            raise ModelError(
                f"the palette is limited to {len(SYMBOL_SHAPES)} colours, one per chart symbol"
            )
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
            raise ModelError(f"colour {colour_id!r} is still used by {used} stitch(es)")
        del self._colours[colour_id]

    def replace_palette(self, colours: Iterable[Colour]) -> None:
        """Replace the whole palette at once, in the given order (for reordering and undo).

        Every colour a cross or an ornament uses must stay in the palette; ids and symbols must be unique.
        """
        new = tuple(colours)
        if not all(isinstance(c, Colour) for c in new):
            raise ModelError("a palette holds Colour objects only")
        if len(new) > len(SYMBOL_SHAPES):
            raise ModelError(f"the palette is limited to {len(SYMBOL_SHAPES)} colours, one per chart symbol")
        ids, symbols = [c.id for c in new], [c.symbol for c in new]
        for what, values in (("colour id", ids), ("symbol", symbols)):
            repeated = sorted({v for v in values if values.count(v) > 1})
            if repeated:
                raise ModelError(f"{what} {repeated[0]!r} appears more than once in the palette")
        used = sorted({c.colour_id for c in self._cells.values()} | {o.colour_id for o in self._ornaments.values()})
        missing = [colour_id for colour_id in used if colour_id not in ids]
        if missing:
            raise ModelError(f"colour {missing[0]!r} is still used by {self.colour_usage(missing[0])} stitch(es)")
        self._colours = {c.id: c for c in new}

    def colour_usage(self, colour_id: str) -> int:
        """Number of cells and ornaments that use ``colour_id``."""
        return sum(c.colour_id == colour_id for c in self._cells.values()) + sum(
            o.colour_id == colour_id for o in self._ornaments.values()
        )

    def _check_symbol_free(self, colour: Colour) -> None:
        for other in self._colours.values():
            if other.id != colour.id and other.symbol == colour.symbol:
                raise ModelError(f"symbol {colour.symbol!r} is already used by colour {other.id!r}")

    # -- full crosses -----------------------------------------------------

    @property
    def cells(self) -> tuple[Cell, ...]:
        """All full crosses in canonical (row-major) order."""
        if self._sorted_cells is None:
            self._sorted_cells = tuple(sorted(self._cells.values(), key=lambda c: c.key))
        return self._sorted_cells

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
            names = ", ".join(o.id for o in clashes)
            raise ModelError(
                f"cell ({x}, {y}) holds diagonal ornament {names}; remove it before placing a full cross there"
            )
        self._cells[(x, y)] = cell
        self._sorted_cells = None
        self._pattern_changed()
        return cell

    def clear_cell(self, x: int, y: int) -> Cell | None:
        """Remove the full cross at ``(x, y)``, returning it (or ``None``)."""
        removed = self._cells.pop((x, y), None)
        if removed is not None:
            self._sorted_cells = None
            self._pattern_changed()
        return removed

    # -- ornaments --------------------------------------------------------

    @property
    def ornaments(self) -> tuple[Ornament, ...]:
        """All ornaments in canonical order."""
        return tuple(sorted(self._ornaments.values(), key=lambda o: o.key))

    def ornament(self, ornament_id: str) -> Ornament:
        try:
            return self._ornaments[self._ornament_ids[ornament_id]]
        except KeyError:
            raise ModelError(f"unknown ornament id {ornament_id!r}") from None

    def ornament_at(self, holes: HolePair) -> Ornament | None:
        return self._ornaments.get(holes)

    def diagonal_ornaments_in_cell(self, x: int, y: int) -> tuple[Ornament, ...]:
        found = []
        for diagonal in (Diagonal.SLASH, Diagonal.BACKSLASH):
            ornament = self._ornaments.get(diagonal.hole_pair(x, y))
            if ornament is not None:
                found.append(ornament)
        return tuple(found)

    def add_ornament(self, ornament: Ornament) -> None:
        if not isinstance(ornament, Ornament):
            raise ModelError(f"expected an Ornament, got {ornament!r}")
        holes = ornament.holes
        if ornament.id in self._ornament_ids:
            raise ModelError(f"ornament id {ornament.id!r} is already used")
        if not (self.contains_hole(holes.a) and self.contains_hole(holes.b)):
            raise ModelError(
                f"ornament {ornament.id} {holes} is outside the {self._width}x{self._height} grid"
            )
        self.colour(ornament.colour_id)
        existing = self._ornaments.get(holes)
        if existing is not None:
            raise ModelError(f"ornament {ornament.id} {holes} repeats ornament {existing.id}")
        located = ornament.diagonal_cell()
        if located is not None:
            (x, y), _diagonal = located
            if (x, y) in self._cells:
                raise ModelError(
                    f"diagonal ornament {ornament.id} is in cell ({x}, {y}), which has a full cross"
                )
            others = self.diagonal_ornaments_in_cell(x, y)
            if others:
                raise ModelError(
                    f"diagonal ornament {ornament.id} is in cell ({x}, {y}), which already holds"
                    f" diagonal ornament {others[0].id}"
                )
        self._ornaments[holes] = ornament
        self._ornament_ids[ornament.id] = holes
        self._pattern_changed()

    def remove_ornament(self, ornament_id: str) -> Ornament:
        """Remove and return the ornament with this id."""
        ornament = self.ornament(ornament_id)
        del self._ornaments[self._ornament_ids.pop(ornament_id)]
        self._pattern_changed()
        return ornament

    # -- derived views ----------------------------------------------------

    def segments(self) -> tuple[Segment, ...]:
        """Every front segment the pattern requires, in canonical order, with ``p1 < p2``.

        Full crosses come first, row-major, each as its under-diagonal then its
        over-diagonal (as set by :attr:`route_settings`); then ornaments in
        canonical order. This is a canonical listing, not a route.
        """
        under, over = self._route_settings.under_diagonal, self._route_settings.over_diagonal
        segments: list[Segment] = []
        for cell in self.cells:
            for role, diagonal in ((SegmentRole.UNDER, under), (SegmentRole.OVER, over)):
                holes = cell.diagonal(diagonal)
                segments.append(
                    Segment(
                        SegmentKind.FULL_CROSS_DIAGONAL, cell.position, cell.colour_id, role, holes.a, holes.b, diagonal
                    )
                )
        for ornament in self.ornaments:
            segments.append(
                Segment(
                    SegmentKind.ORNAMENT,
                    None,
                    ornament.colour_id,
                    SegmentRole.ORNAMENT,
                    ornament.p1,
                    ornament.p2,
                    ornament.orientation,
                )
            )
        return tuple(segments)

    # -- comparison -------------------------------------------------------

    def __eq__(self, other: object) -> bool:
        """Equal pattern content. ``symmetry`` is derived data and is not compared."""
        if not isinstance(other, Project):
            return NotImplemented
        return (
            self._name == other._name
            and self._width == other._width
            and self._height == other._height
            and self._fabric_count == other._fabric_count
            and self.colours == other.colours  # palette order matters
            and self._cells == other._cells
            and self._ornaments == other._ornaments
            and self._route_settings == other._route_settings
            and self._repeats == other._repeats
            and self._stretches == other._stretches
            and self._regions == other._regions
        )

    __hash__ = None  # type: ignore[assignment]  # mutable

    def __repr__(self) -> str:
        return (
            f"Project(name={self._name!r}, size={self._width}x{self._height},"
            f" colours={len(self._colours)}, cells={len(self._cells)}, ornaments={len(self._ornaments)})"
        )
