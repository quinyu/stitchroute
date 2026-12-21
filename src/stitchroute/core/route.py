"""Route data: what the needle does, in order.

A :class:`Route` is a sequence of :class:`Thread` s worked one after another.
A thread is one length of thread in one colour: a sequence of front stitches.
Between two consecutive stitches of a thread the thread travels on the back
of the fabric (a :class:`BacksideMove`). Starting a new thread is a thread
break.

A route is plain data. Whether it is a correct route for a project is
checked by :func:`stitchroute.core.invariants.validate_route`.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from enum import Enum

from .errors import ModelError
from .geometry import Point, StepKind, step_kind


class NeedleDirection(Enum):
    UP = "up"  # the needle comes up from the back to the front
    DOWN = "down"  # the needle goes down from the front to the back


@dataclass(frozen=True, slots=True)
class Stitch:
    """One front stitch: the needle comes up at ``start`` and goes down at ``end``."""

    start: Point
    end: Point

    def __post_init__(self) -> None:
        if not isinstance(self.start, Point) or not isinstance(self.end, Point):
            raise ModelError("stitch endpoints must be Points")

    @property
    def kind(self) -> StepKind:
        return step_kind(self.start, self.end)


@dataclass(frozen=True, slots=True)
class Thread:
    """One length of thread: front stitches in one colour, worked in order."""

    colour_id: str
    stitches: tuple[Stitch, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.colour_id, str):
            raise ModelError(f"thread colour must be a string, got {self.colour_id!r}")
        stitches = tuple(self.stitches)
        if not stitches:
            raise ModelError("a thread needs at least one stitch")
        if not all(isinstance(s, Stitch) for s in stitches):
            raise ModelError("thread stitches must be Stitch objects")
        object.__setattr__(self, "stitches", stitches)


@dataclass(frozen=True, slots=True)
class RouteStitch:
    """A stitch with its position in the route. ``index`` counts across all threads."""

    index: int
    thread_index: int
    colour_id: str
    stitch: Stitch


@dataclass(frozen=True, slots=True)
class BacksideMove:
    """Thread travel on the back: down at ``start`` (end of stitch ``after_index``), up at ``end``."""

    thread_index: int
    after_index: int
    start: Point
    end: Point

    @property
    def kind(self) -> StepKind:
        return step_kind(self.start, self.end)


@dataclass(frozen=True, slots=True)
class NeedleStep:
    """One pass of the needle through the fabric: the unit of replay."""

    index: int
    thread_index: int
    stitch_index: int
    direction: NeedleDirection
    hole: Point


@dataclass(frozen=True, slots=True)
class Route:
    threads: tuple[Thread, ...] = ()

    def __post_init__(self) -> None:
        threads = tuple(self.threads)
        if not all(isinstance(t, Thread) for t in threads):
            raise ModelError("route threads must be Thread objects")
        object.__setattr__(self, "threads", threads)

    @classmethod
    def of(cls, threads: Iterable[Thread]) -> Route:
        return cls(tuple(threads))

    @property
    def stitch_count(self) -> int:
        return sum(len(t.stitches) for t in self.threads)

    def stitches(self) -> Iterator[RouteStitch]:
        index = 0
        for thread_index, thread in enumerate(self.threads):
            for stitch in thread.stitches:
                yield RouteStitch(index, thread_index, thread.colour_id, stitch)
                index += 1

    def backside_moves(self) -> Iterator[BacksideMove]:
        """Travel between consecutive stitches of the same thread (not across thread breaks)."""
        index = 0
        for thread_index, thread in enumerate(self.threads):
            for previous, current in zip(thread.stitches, thread.stitches[1:]):
                yield BacksideMove(thread_index, index, previous.end, current.start)
                index += 1
            index += 1

    def needle_steps(self) -> Iterator[NeedleStep]:
        """Every needle pass in order: up at a stitch's start, then down at its end."""
        step = 0
        for rs in self.stitches():
            yield NeedleStep(step, rs.thread_index, rs.index, NeedleDirection.UP, rs.stitch.start)
            yield NeedleStep(step + 1, rs.thread_index, rs.index, NeedleDirection.DOWN, rs.stitch.end)
            step += 2
