"""Route data model: Thread.items, BacksideMove, and compilation to NeedleSteps."""

import pytest

from stitchroute.core.errors import ModelError
from stitchroute.core.geometry import Diagonal, HolePair
from stitchroute.core.model import Project, Segment, SegmentKind, SegmentRole
from stitchroute.core.route import (
    BacksideMove,
    CostBreakdown,
    Diagnostic,
    NeedleStepKind,
    Route,
    Severity,
    NeedleStep,
    StepFlag,
    Thread,
)
from stitchroute.core.invariants import IssueCode
from stitchroute.routing.compile import check_compiled, compile_route, compile_steps
from support import RED, H, connect, reference_route, thread, two_colour_project


def red_row() -> Project:
    project = Project(3, 1, colours=[RED])
    for x in range(3):
        project.set_cell(x, 0, "red")
    return project


def worked(project, a, b) -> Segment:
    """The pattern's segment on holes a-b, worked from a to b."""
    a, b = H(*a), H(*b)
    for segment in project.segments():
        if segment.holes == HolePair(a, b):
            return segment if segment.p1 == a else segment.reversed()
    raise KeyError((a, b))


def test_backside_move_properties():
    m = BacksideMove((H(0, 0), H(1, 1), H(2, 1)), (5, 2))
    assert (m.p1, m.p2, m.length, m.cost) == (H(0, 0), H(2, 1), 2, 7)
    assert m.diagonal is True
    assert m.unit_steps == ((H(0, 0), H(1, 1)), (H(1, 1), H(2, 1)))
    assert BacksideMove((H(0, 0), H(0, 1)), (1,)).diagonal is False
    assert BacksideMove([H(0, 0)], []).length == 0  # representable; validate_route reports it


@pytest.mark.parametrize(
    "path, costs",
    [((), ()), ((H(0, 0), (1, 1)), (1,)), ((H(0, 0), H(0, 1)), (1.0,)), ((H(0, 0), H(0, 1)), (True,))],
)
def test_backside_move_checks_types(path, costs):
    with pytest.raises(ModelError):
        BacksideMove(path, costs)


def test_thread_and_route_check_types():
    with pytest.raises(ModelError):
        Thread("red", (H(0, 0),))  # type: ignore[arg-type]
    with pytest.raises(ModelError):
        Thread("red", (), cost_breakdown=3)  # type: ignore[arg-type]
    with pytest.raises(ModelError):
        Route(("not a thread",))  # type: ignore[arg-type]
    with pytest.raises(ModelError):
        CostBreakdown(step_cost=1.5)  # type: ignore[arg-type]


def test_segment_reversed_and_key():
    segment = worked(red_row(), (1, 0), (0, 1))
    assert (segment.p1, segment.p2) == (H(1, 0), H(0, 1))
    assert segment.reversed().reversed() == segment
    assert segment.key == segment.reversed().key == segment.holes.key
    assert (segment.kind, segment.role, segment.orientation) == (
        SegmentKind.FULL_CROSS_DIAGONAL,
        SegmentRole.UNDER,
        Diagonal.SLASH,
    )


def test_thread_views():
    project = red_row()
    t = connect("red", [worked(project, (0, 1), (1, 0)), worked(project, (1, 1), (0, 0))])
    assert [type(item).__name__ for item in t.items] == ["Segment", "BacksideMove", "Segment"]
    assert len(t.segments) == 2 and len(t.backside_moves) == 1
    assert (t.start_hole, t.end_hole) == (H(0, 1), H(0, 0))
    assert t.cost_breakdown == CostBreakdown(step_cost=1)


def test_compiled_step_count_matches_spec():
    """Acceptance test 10: steps = front segments + unit travel steps + thread starts and ends."""
    for project in (red_row(), two_colour_project()):
        route = reference_route(project)
        travel_units = sum(m.length for t in route.threads for m in t.backside_moves)
        assert len(route.steps) == route.segment_count + travel_units + 2 * len(route.threads)


def test_compiled_steps_in_order_with_costs_and_flags():
    project = two_colour_project()
    red = [s for s in project.segments() if s.colour_id == "red"][:2]
    gold = [s for s in project.segments() if s.colour_id == "gold"]
    assert (red[0].p2, red[1].reversed().p1) == (H(1, 1), H(2, 1))
    long_move = BacksideMove((H(1, 1), H(2, 2), H(2, 1)), (6, 2))  # diagonal, then orthogonal
    threads = [
        thread("red", [red[0], long_move, red[1].reversed()]),
        thread("red", [red[1]]),  # a thread break: same colour again
        thread("gold", [gold[0]]),  # a colour change
    ]
    route = compile_route(threads, [Diagnostic(Severity.WARNING, "fallback", "example")])
    kinds = [s.kind for s in route.steps]
    assert kinds == [
        NeedleStepKind.THREAD_START,
        NeedleStepKind.FRONT_STITCH,
        NeedleStepKind.TRAVEL,
        NeedleStepKind.TRAVEL,
        NeedleStepKind.FRONT_STITCH,
        NeedleStepKind.THREAD_END,
        NeedleStepKind.THREAD_START,
        NeedleStepKind.FRONT_STITCH,
        NeedleStepKind.THREAD_END,
        NeedleStepKind.THREAD_START,
        NeedleStepKind.FRONT_STITCH,
        NeedleStepKind.THREAD_END,
    ]
    start, first, t1, t2 = route.steps[:4]
    assert (start.colour_id, start.p1, start.p2, start.flags) == ("red", red[0].p1, None, ())
    assert first.segment_ref is red[0] and (first.p1, first.p2) == (red[0].p1, red[0].p2)
    assert [(t.p1, t.p2, t.cost) for t in (t1, t2)] == [(H(1, 1), H(2, 2), 6), (H(2, 2), H(2, 1), 2)]
    assert t1.flags == (StepFlag.DIAGONAL_BACKSIDE, StepFlag.LONG_JUMP)
    assert t2.flags == (StepFlag.LONG_JUMP,)
    assert route.steps[5].p1 == red[1].reversed().p2  # thread_end at the last hole
    assert route.steps[6].flags == (StepFlag.THREAD_BREAK,)
    assert route.steps[9].flags == (StepFlag.COLOUR_CHANGE,)
    assert route.steps[10].flags == (StepFlag.ORNAMENT,)
    assert sum(s.cost for s in route.steps) == sum(m.cost for t in threads for m in t.backside_moves)
    assert route.diagnostics[0].code == "fallback"


def test_diagonal_travel_is_flagged():
    steps = compile_steps([Thread("red", (BacksideMove((H(0, 0), H(1, 1)), (5,)),))])
    assert steps[1].flags == (StepFlag.DIAGONAL_BACKSIDE,)


def test_steps_are_compiled_from_threads_and_checked():
    route = reference_route(red_row())
    assert route.steps == compile_steps(route.threads)
    assert compile_route(route.threads) == route
    assert check_compiled(route) == ()
    stale = Route(route.threads, route.steps[:-1], route.diagnostics)
    assert [i.code for i in check_compiled(stale)] == [IssueCode.STEPS_NOT_COMPILED]
    edited = Route(route.threads, (route.steps[1],) + route.steps[1:], route.diagnostics)
    assert "step 0 is front_stitch" in check_compiled(edited)[0].message


def test_flags_are_sorted_and_unique():
    flags = (StepFlag.LONG_JUMP, StepFlag.DIAGONAL_BACKSIDE, StepFlag.LONG_JUMP)
    step = NeedleStep(NeedleStepKind.TRAVEL, "red", H(0, 0), H(1, 1), None, 5, flags)
    assert step.flags == (StepFlag.DIAGONAL_BACKSIDE, StepFlag.LONG_JUMP)
    assert [f.value for f in sorted(StepFlag, key=lambda f: f.value)] == [
        "colour_change", "diagonal_backside", "long_jump", "ornament", "thread_break"
    ]
    with pytest.raises(ModelError):
        NeedleStep(NeedleStepKind.TRAVEL, "red", H(0, 0), H(1, 1), None, 1.5)  # type: ignore[arg-type]
    with pytest.raises(ModelError):
        NeedleStep("travel", "red", None, None, None)  # type: ignore[arg-type]


def test_cost_breakdowns_add_up():
    a, b = CostBreakdown(3, 4, 1, 2), CostBreakdown(1, 0, 2, 0)
    assert a + b == CostBreakdown(4, 4, 3, 2) and (a + b).total == a.total + b.total
