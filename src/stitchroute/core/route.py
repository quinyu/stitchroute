"""Route data: threads of front segments and backside moves, and the compiled replay steps.

A :class:`Route` is a sequence of :class:`Thread` s worked one after another.
A thread is one continuous physical thread in one colour. Its ``items`` are
ordered and alternate ``Segment, BacksideMove, Segment, ...``, starting and
ending with a :class:`~stitchroute.core.model.Segment`. Starting a new thread
is a thread break (same colour) or a colour change.

The replay steps (:class:`NeedleStep`) are compiled from the threads by
:func:`stitchroute.routing.compile.compile_route`; every backside move expands
into one ``travel`` step per unit grid step. ``Route.steps`` is stored, so a
route read back or built by hand can be checked against its threads with
:func:`stitchroute.routing.compile.check_compiled`.

Route objects check only their types when built. Every route invariant
(alternation, continuity, non-zero travel, under before over, completeness,
...) is checked and reported by
:func:`stitchroute.core.invariants.validate_route`.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from enum import Enum

from .errors import ModelError
from .geometry import Hole, StepKind, require_int, step_kind
from .model import Segment, SymmetryInfo


@dataclass(frozen=True, slots=True)
class BacksideMove:
    """Thread travel on the back, from ``p1`` (where the needle went down) to ``p2``.

    ``path`` lists every hole the travel passes, from ``p1`` to ``p2``, one
    unit grid step (orthogonal or diagonal) apart; ``step_costs`` holds the
    integer cost of each of those unit steps.
    """

    path: tuple[Hole, ...]
    step_costs: tuple[int, ...]

    def __post_init__(self) -> None:
        path = tuple(self.path)
        if not path or not all(isinstance(h, Hole) for h in path):
            raise ModelError("a backside move needs a path of one or more Holes")
        costs = tuple(self.step_costs)
        for cost in costs:
            require_int(cost, "backside step cost")
        object.__setattr__(self, "path", path)
        object.__setattr__(self, "step_costs", costs)

    @property
    def p1(self) -> Hole:
        return self.path[0]

    @property
    def p2(self) -> Hole:
        return self.path[-1]

    @property
    def length(self) -> int:
        """Number of unit grid steps."""
        return len(self.path) - 1

    @property
    def unit_steps(self) -> tuple[tuple[Hole, Hole], ...]:
        return tuple(zip(self.path, self.path[1:]))

    @property
    def diagonal(self) -> bool:
        """True if any unit step of the travel is diagonal."""
        return any(step_kind(a, b) is StepKind.DIAGONAL for a, b in self.unit_steps)

    @property
    def cost(self) -> int:
        return sum(self.step_costs)


@dataclass(frozen=True, slots=True)
class CostBreakdown:
    """A thread's travel cost by component, in integer cost units."""

    step_cost: int = 0
    diagonal_penalty: int = 0
    long_jump_penalty: int = 0
    empty_cell_penalty: int = 0

    def __post_init__(self) -> None:
        for name in ("step_cost", "diagonal_penalty", "long_jump_penalty", "empty_cell_penalty"):
            require_int(getattr(self, name), name)

    @property
    def total(self) -> int:
        return self.step_cost + self.diagonal_penalty + self.long_jump_penalty + self.empty_cell_penalty

    def __add__(self, other: CostBreakdown) -> CostBreakdown:
        if not isinstance(other, CostBreakdown):
            return NotImplemented
        return CostBreakdown(
            self.step_cost + other.step_cost,
            self.diagonal_penalty + other.diagonal_penalty,
            self.long_jump_penalty + other.long_jump_penalty,
            self.empty_cell_penalty + other.empty_cell_penalty,
        )


RouteItem = Segment | BacksideMove


@dataclass(frozen=True, slots=True)
class Thread:
    """One continuous physical thread: ordered, alternating segments and backside moves.

    ``region`` names the region it stitches in a route by regions (amendment 28); ``None`` for the stitches in no
    region, and in a pattern without regions."""

    colour_id: str
    items: tuple[RouteItem, ...]
    cost_breakdown: CostBreakdown = CostBreakdown()
    region: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.colour_id, str):
            raise ModelError(f"thread colour must be a string, got {self.colour_id!r}")
        if self.region is not None and not isinstance(self.region, str):
            raise ModelError(f"thread region must be a string or None, got {self.region!r}")
        items = tuple(self.items)
        if not all(isinstance(item, (Segment, BacksideMove)) for item in items):
            raise ModelError("thread items must be Segment or BacksideMove objects")
        if not isinstance(self.cost_breakdown, CostBreakdown):
            raise ModelError("thread cost_breakdown must be a CostBreakdown")
        object.__setattr__(self, "items", items)

    @property
    def segments(self) -> tuple[Segment, ...]:
        return tuple(item for item in self.items if isinstance(item, Segment))

    @property
    def backside_moves(self) -> tuple[BacksideMove, ...]:
        return tuple(item for item in self.items if isinstance(item, BacksideMove))

    @property
    def start_hole(self) -> Hole | None:
        if not self.items:
            return None
        first = self.items[0]
        return first.p1

    @property
    def end_hole(self) -> Hole | None:
        if not self.items:
            return None
        last = self.items[-1]
        return last.p2


class NeedleStepKind(Enum):
    THREAD_START = "thread_start"
    TRAVEL = "travel"
    FRONT_STITCH = "front_stitch"
    THREAD_END = "thread_end"


class StepFlag(Enum):
    """Flags on replay steps. A step lists its flags sorted by value, without repeats."""

    DIAGONAL_BACKSIDE = "diagonal_backside"  # a diagonal unit travel step
    LONG_JUMP = "long_jump"  # a unit step of a travel longer than one step
    THREAD_BREAK = "thread_break"  # a new thread in the same colour as the previous one
    COLOUR_CHANGE = "colour_change"  # a new thread in a different colour
    ORNAMENT = "ornament"  # a front stitch that is an ornament


@dataclass(frozen=True, slots=True)
class NeedleStep:
    """One atomic replay step."""

    kind: NeedleStepKind
    colour_id: str | None
    p1: Hole | None
    p2: Hole | None
    segment_ref: Segment | None
    cost: int = 0
    flags: tuple[StepFlag, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.kind, NeedleStepKind):
            raise ModelError(f"needle step kind must be a NeedleStepKind, got {self.kind!r}")
        for name in ("p1", "p2"):
            if getattr(self, name) is not None and not isinstance(getattr(self, name), Hole):
                raise ModelError(f"needle step {name} must be a Hole or None")
        if self.segment_ref is not None and not isinstance(self.segment_ref, Segment):
            raise ModelError("needle step segment_ref must be a Segment or None")
        require_int(self.cost, "needle step cost")
        flags = tuple(self.flags)
        if not all(isinstance(f, StepFlag) for f in flags):
            raise ModelError("needle step flags must be StepFlag values")
        object.__setattr__(self, "flags", tuple(sorted(set(flags), key=lambda f: f.value)))


class Severity(Enum):
    INFO = "info"
    WARNING = "warning"


@dataclass(frozen=True, slots=True)
class Diagnostic:
    """A note or warning produced while building a route (for example a routing fallback)."""

    severity: Severity
    code: str
    message: str


@dataclass(frozen=True, slots=True)
class RouteSymmetry:
    """The symmetry the router detected, and which blocks it copied or solved again."""

    info: SymmetryInfo = SymmetryInfo()
    #: Full-cross blocks whose route is a copy of another block's (orientation sign +1), or its mirror image worked
    #: backwards (amendment 25).
    copied_blocks: tuple[str, ...] = ()
    #: Blocks that are the image of another block only under -1 generators, so solved on their own (unless worked as
    #: their mirror image, amendment 25).
    re_solved_blocks: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.info, SymmetryInfo):
            raise ModelError("route symmetry info must be SymmetryInfo")
        object.__setattr__(self, "copied_blocks", tuple(self.copied_blocks))
        object.__setattr__(self, "re_solved_blocks", tuple(self.re_solved_blocks))

    @property
    def self_symmetric_components(self) -> tuple[str, ...]:
        return tuple(block for band in self.info.bands for block in band.self_symmetric_components)


@dataclass(frozen=True, slots=True)
class Route:
    """Threads in working order, their compiled replay steps, and diagnostics.

    Build routes with :func:`stitchroute.routing.compile.compile_route`, which
    compiles ``steps`` from ``threads``. Every colour change ends one thread and
    starts another, so it costs ``colour_change_cost`` (the project setting the
    route was built with) and no travel.
    """

    threads: tuple[Thread, ...] = ()
    steps: tuple[NeedleStep, ...] = ()
    diagnostics: tuple[Diagnostic, ...] = ()
    colour_change_cost: int = 0
    symmetry: RouteSymmetry | None = None

    def __post_init__(self) -> None:
        threads = tuple(self.threads)
        if not all(isinstance(t, Thread) for t in threads):
            raise ModelError("route threads must be Thread objects")
        steps = tuple(self.steps)
        if not all(isinstance(s, NeedleStep) for s in steps):
            raise ModelError("route steps must be NeedleStep objects")
        diagnostics = tuple(self.diagnostics)
        if not all(isinstance(d, Diagnostic) for d in diagnostics):
            raise ModelError("route diagnostics must be Diagnostic objects")
        object.__setattr__(self, "threads", threads)
        object.__setattr__(self, "steps", steps)
        object.__setattr__(self, "diagnostics", diagnostics)
        if require_int(self.colour_change_cost, "colour_change_cost") < 0:
            raise ModelError(f"colour_change_cost must not be negative, got {self.colour_change_cost}")
        if self.symmetry is not None and not isinstance(self.symmetry, RouteSymmetry):
            raise ModelError("route symmetry must be RouteSymmetry or None")

    @property
    def present_colours(self) -> tuple[str, ...]:
        """The threads' colours, each once, in order of first use."""
        colours: list[str] = []
        for thread in self.threads:
            if thread.colour_id not in colours:
                colours.append(thread.colour_id)
        return tuple(colours)

    @property
    def colour_changes(self) -> int:
        """How many consecutive threads differ in colour."""
        return sum(a.colour_id != b.colour_id for a, b in zip(self.threads, self.threads[1:]))

    @property
    def colour_change_cost_total(self) -> int:
        return self.colour_changes * self.colour_change_cost

    def segments(self) -> Iterator[tuple[int, int, Segment]]:
        """``(route_index, thread_index, segment)`` for every segment, in route order."""
        index = 0
        for thread_index, thread in enumerate(self.threads):
            for segment in thread.segments:
                yield index, thread_index, segment
                index += 1

    @property
    def segment_count(self) -> int:
        return sum(len(t.segments) for t in self.threads)
