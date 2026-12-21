"""Compile threads into replay steps (:class:`~stitchroute.core.route.NeedleStep`).

Each thread gives ``thread_start`` at its first segment's ``p1``, a
``front_stitch`` per segment, one ``travel`` step per unit grid step of every
backside move (carrying that step's cost), and ``thread_end`` at its last
segment's ``p2``. So a route has ``front segments + travel units + 2 x threads``
steps (acceptance test 10).

Flags, sorted by value on every step:

* ``thread_start``: ``thread_break`` if the previous thread has the same
  colour, ``colour_change`` if it has another colour; none on the first thread.
* ``front_stitch``: ``ornament`` for an ornament segment.
* ``travel``: ``diagonal_backside`` for a diagonal unit step, ``long_jump``
  for every unit step of a backside move longer than one step.
"""

from __future__ import annotations

from collections.abc import Iterable

from stitchroute.core.geometry import StepKind, step_kind
from stitchroute.core.invariants import IssueCode, RouteIssue
from stitchroute.core.model import Segment, SegmentKind
from stitchroute.core.route import Diagnostic, NeedleStep, NeedleStepKind, Route, RouteSymmetry, StepFlag, Thread


def compile_steps(threads: Iterable[Thread]) -> tuple[NeedleStep, ...]:
    """The replay steps of ``threads``, in working order."""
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
                steps.append(NeedleStep(NeedleStepKind.FRONT_STITCH, item.colour_id, item.p1, item.p2, item, 0, flags))
                continue
            long_jump = item.length > 1
            for i, (a, b) in enumerate(item.unit_steps):
                flags = []
                if step_kind(a, b) is StepKind.DIAGONAL:
                    flags.append(StepFlag.DIAGONAL_BACKSIDE)
                if long_jump:
                    flags.append(StepFlag.LONG_JUMP)
                cost = item.step_costs[i] if i < len(item.step_costs) else 0
                steps.append(NeedleStep(NeedleStepKind.TRAVEL, thread.colour_id, a, b, None, cost, tuple(flags)))
        steps.append(NeedleStep(NeedleStepKind.THREAD_END, thread.colour_id, thread.end_hole, None, None, 0, ()))
        previous = thread
    return tuple(steps)


def compile_route(
    threads: Iterable[Thread],
    diagnostics: Iterable[Diagnostic] = (),
    *,
    colour_change_cost: int = 0,
    symmetry: RouteSymmetry | None = None,
) -> Route:
    """A :class:`Route` of ``threads`` with its steps compiled."""
    threads = tuple(threads)
    return Route(threads, compile_steps(threads), tuple(diagnostics), colour_change_cost, symmetry)


def check_compiled(route: Route) -> tuple[RouteIssue, ...]:
    """An issue if ``route.steps`` is not exactly what its threads compile to."""
    expected = compile_steps(route.threads)
    if route.steps == expected:
        return ()
    for index, (have, want) in enumerate(zip(route.steps, expected)):
        if have != want:
            message = f"step {index} is {have.kind.value} {have.p1}-{have.p2}; its threads compile to {want.kind.value} {want.p1}-{want.p2}"
            break
    else:
        message = f"the route has {len(route.steps)} steps; its threads compile to {len(expected)}"
    return (RouteIssue(IssueCode.STEPS_NOT_COMPILED, message),)


__all__ = ["check_compiled", "compile_route", "compile_steps"]
