"""Route data: threads of front segments and backside moves, and the compiled replay steps.

A :class:`Route` is a sequence of :class:`Thread` s worked one after another.
A thread is one continuous physical thread in one colour. Its ``items`` are
ordered and alternate ``Segment, BacksideMove, Segment, ...``, starting and
ending with a :class:`~stitchroute.core.model.Segment`. Starting a new thread
is a thread break (same colour) or a colour change.

The replay steps (:class:`NeedleStep`) are compiled from the threads; every
backside move expands into one ``travel`` step per unit grid step.

Route objects check only their types when built. Every route invariant
(alternation, continuity, non-zero travel, under before over, completeness,
...) is checked and reported by
:func:`stitchroute.core.invariants.validate_route`.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from enum import Enum

from .errors import ModelError
from .geometry import Hole, StepKind, require_int, step_kind
from .model import Segment, SegmentKind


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


RouteItem = Segment | BacksideMove


@dataclass(frozen=True, slots=True)
class Thread:
    """One continuous physical thread: ordered, alternating segments and backside moves."""

    colour_id: str
    items: tuple[RouteItem, ...]
    cost_breakdown: CostBreakdown = CostBreakdown()

    def __post_init__(self) -> None:
        if not isinstance(self.colour_id, str):
            raise ModelError(f"thread colour must be a string, got {self.colour_id!r}")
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
    """Flags on replay steps, always listed in this order."""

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


class Severity(Enum):
    INFO = "info"
    WARNING = "warning"


@dataclass(frozen=True, slots=True)
class Diagnostic:
    """A note or warning produced while building a route (for example a routing fallback)."""

    severity: Severity
    code: str
    message: str


def compile_steps(threads: Iterable[Thread]) -> tuple[NeedleStep, ...]:
    """Flatten threads into replay steps.

    Each thread gives ``thread_start``, then a ``front_stitch`` per segment and
    one ``travel`` per unit step of each backside move, then ``thread_end``.
    """
    steps: list[NeedleStep] = []
    previous: Thread | None = None
    for thread in threads:
        start_flags: tuple[StepFlag, ...] = ()
        if previous is not None:
            same = previous.colour_id == thread.colour_id
            start_flags = (StepFlag.THREAD_BREAK if same else StepFlag.COLOUR_CHANGE,)
        steps.append(
            NeedleStep(NeedleStepKind.THREAD_START, thread.colour_id, thread.start_hole, None, None, 0, start_flags)
        )
        for item in thread.items:
            if isinstance(item, Segment):
                flags = (StepFlag.ORNAMENT,) if item.kind is SegmentKind.ORNAMENT else ()
                steps.append(
                    NeedleStep(NeedleStepKind.FRONT_STITCH, item.colour_id, item.p1, item.p2, item, 0, flags)
                )
                continue
            long_jump = item.length > 1
            for i, (a, b) in enumerate(item.unit_steps):
                flags = tuple(
                    flag
                    for flag, applies in (
                        (StepFlag.DIAGONAL_BACKSIDE, step_kind(a, b) is StepKind.DIAGONAL),
                        (StepFlag.LONG_JUMP, long_jump),
                    )
                    if applies
                )
                cost = item.step_costs[i] if i < len(item.step_costs) else 0
                steps.append(NeedleStep(NeedleStepKind.TRAVEL, thread.colour_id, a, b, None, cost, flags))
        steps.append(NeedleStep(NeedleStepKind.THREAD_END, thread.colour_id, thread.end_hole, None, None, 0, ()))
        previous = thread
    return tuple(steps)


@dataclass(frozen=True, slots=True)
class Route:
    """Threads in working order, their compiled replay steps, and diagnostics."""

    threads: tuple[Thread, ...] = ()
    diagnostics: tuple[Diagnostic, ...] = ()
    steps: tuple[NeedleStep, ...] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        threads = tuple(self.threads)
        if not all(isinstance(t, Thread) for t in threads):
            raise ModelError("route threads must be Thread objects")
        diagnostics = tuple(self.diagnostics)
        if not all(isinstance(d, Diagnostic) for d in diagnostics):
            raise ModelError("route diagnostics must be Diagnostic objects")
        object.__setattr__(self, "threads", threads)
        object.__setattr__(self, "diagnostics", diagnostics)
        object.__setattr__(self, "steps", compile_steps(threads))

    @classmethod
    def of(cls, threads: Iterable[Thread], diagnostics: Iterable[Diagnostic] = ()) -> Route:
        return cls(tuple(threads), tuple(diagnostics))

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
