"""Route invariants, above all: the under-diagonal of every full cross precedes its over-diagonal."""

import pytest

from stitchroute.core.errors import RouteInvariantError
from stitchroute.core.geometry import Diagonal, Point
from stitchroute.core.invariants import IssueCode, check_route, validate_route
from stitchroute.core.model import Ornament, Project, RouteSettings
from stitchroute.core.route import NeedleDirection, Route, Stitch, Thread
from stitchroute.core.samples import demo_project
from support import BLUE, RED, map_project, map_route, reference_route, two_colour_project


def P(x, y):
    return Point(x, y)


def S(a, b):
    return Stitch(P(*a), P(*b))


def codes(issues):
    return [issue.code for issue in issues]


def red_row(over=Diagonal.BACKSLASH) -> Project:
    """Three red crosses in a row: cells (0, 0), (1, 0), (2, 0)."""
    project = Project(3, 1, colours=[RED, BLUE], route_settings=RouteSettings(over_diagonal=over))
    for x in range(3):
        project.set_cell(x, 0, "red")
    return project


# The classic row method for "\" on top: all "/" legs left to right, then all
# "\" legs back. Every backside move is exactly one orthogonal step.
ROW_METHOD = Route.of(
    [
        Thread(
            "red",
            (
                S((0, 1), (1, 0)), S((1, 1), (2, 0)), S((2, 1), (3, 0)),  # under legs "/"
                S((3, 1), (2, 0)), S((2, 1), (1, 0)), S((1, 1), (0, 0)),  # over legs "\"
            ),
        )
    ]
)

# Cross by cross, but cell (1, 0) is worked "\" first: a mixed-orientation route.
MIXED = Route.of(
    [
        Thread(
            "red",
            (
                S((0, 1), (1, 0)), S((1, 1), (0, 0)),  # cell 0: "/" then "\"
                S((1, 0), (2, 1)), S((2, 0), (1, 1)),  # cell 1: "\" then "/"
                S((2, 1), (3, 0)), S((3, 1), (2, 0)),  # cell 2: "/" then "\"
            ),
        )
    ]
)


# -- valid routes -------------------------------------------------------------


def test_row_method_is_valid():
    assert validate_route(red_row(), ROW_METHOD) == ()
    check_route(red_row(), ROW_METHOD)
    assert all(m.start != m.end for m in ROW_METHOD.backside_moves())


@pytest.mark.parametrize("over", list(Diagonal))
@pytest.mark.parametrize("factory", [two_colour_project, demo_project])
def test_reference_route_is_valid_for_either_orientation(factory, over):
    project = factory()
    project.route_settings = project.route_settings.replace(over_diagonal=over)
    assert validate_route(project, reference_route(project)) == ()


def test_ornaments_may_be_worked_in_either_direction():
    project = Project(2, 2, colours=[RED])
    project.add_ornament(Ornament(P(0, 0), P(1, 0), "red"))
    project.add_ornament(Ornament(P(1, 1), P(2, 2), "red"))
    for first in (S((0, 0), (1, 0)), S((1, 0), (0, 0))):
        for second in (S((1, 1), (2, 2)), S((2, 2), (1, 1))):
            route = Route.of([Thread("red", (first, second))])
            assert validate_route(project, route) == ()


# -- under before over, and the global orientation ----------------------------------


def test_switching_the_global_over_diagonal_flips_every_cross():
    issues = validate_route(red_row(over=Diagonal.SLASH), ROW_METHOD)
    assert codes(issues) == [IssueCode.OVER_BEFORE_UNDER] * 3
    assert sorted(issue.cross_cell for issue in issues) == [(0, 0), (1, 0), (2, 0)]


def test_mixed_orientation_route_is_caught_whichever_orientation_is_set():
    issues = validate_route(red_row(over=Diagonal.BACKSLASH), MIXED)
    assert [(i.code, i.cross_cell, i.stitch_index) for i in issues] == [
        (IssueCode.OVER_BEFORE_UNDER, (1, 0), 2)
    ]
    issues = validate_route(red_row(over=Diagonal.SLASH), MIXED)
    assert [(i.code, i.cross_cell, i.stitch_index) for i in issues] == [
        (IssueCode.OVER_BEFORE_UNDER, (0, 0), 0),
        (IssueCode.OVER_BEFORE_UNDER, (2, 0), 4),
    ]
    assert "would show \\ on top, against the project-wide /" in issues[0].message


def test_partial_routes_obey_the_order_too():
    project = red_row()
    under_only = Route.of([Thread("red", (S((0, 1), (1, 0)),))])
    over_only = Route.of([Thread("red", (S((0, 0), (1, 1)),))])
    assert validate_route(project, under_only, require_complete=False) == ()
    assert codes(validate_route(project, over_only, require_complete=False)) == [IssueCode.OVER_BEFORE_UNDER]


def test_order_is_global_across_thread_breaks():
    project = red_row()
    under, over = S((0, 1), (1, 0)), S((0, 0), (1, 1))
    good = Route.of([Thread("red", (under,)), Thread("red", (over,))])
    bad = Route.of([Thread("red", (over,)), Thread("red", (under,))])
    assert validate_route(project, good, require_complete=False) == ()
    assert codes(validate_route(project, bad, require_complete=False)) == [IssueCode.OVER_BEFORE_UNDER]


def test_blindly_mirrored_route_breaks_every_cross():
    """A mirror swaps / and \\, so a route copied across it puts every over-diagonal first."""
    project = demo_project()
    w = project.width
    mirrored = map_project(project, w, project.height, lambda x, y: (w - 1 - x, y), lambda p: P(w - p.x, p.y))
    assert mirrored == project  # the demo pattern is mirror-symmetric
    route = reference_route(project)
    copied = map_route(route, lambda p: P(w - p.x, p.y))
    issues = validate_route(mirrored, copied)
    assert set(codes(issues)) == {IssueCode.OVER_BEFORE_UNDER}
    assert sorted(i.cross_cell for i in issues) == sorted(c.position for c in project.cells)


def test_translated_route_stays_valid():
    """A translation keeps / and \\, so a route copied across it stays valid."""
    project = two_colour_project()
    dx, dy = 7, 5
    moved = map_project(project, 12, 9, lambda x, y: (x + dx, y + dy), lambda p: p.offset(dx, dy))
    copied = map_route(reference_route(project), lambda p: p.offset(dx, dy))
    assert validate_route(moved, copied) == ()


# -- other route invariants ---------------------------------------------------------


@pytest.mark.parametrize("stitch", [S((0, 0), (2, 0)), S((0, 0), (0, 0)), S((0, 1), (2, 0))])
def test_front_stitches_must_span_one_step(stitch):
    issues = validate_route(red_row(), Route.of([Thread("red", (stitch,))]), require_complete=False)
    assert codes(issues) == [IssueCode.FRONT_STITCH_NOT_ONE_STEP]


def test_stitch_outside_the_pattern():
    issues = validate_route(red_row(), Route.of([Thread("red", (S((0, 0), (1, 0)),))]), require_complete=False)
    assert codes(issues) == [IssueCode.STITCH_NOT_IN_PATTERN]


def test_colour_mismatch_and_unknown_colour():
    project = red_row()
    issues = validate_route(project, Route.of([Thread("blue", (S((0, 1), (1, 0)),))]), require_complete=False)
    assert codes(issues) == [IssueCode.COLOUR_MISMATCH]
    route = Route.of([Thread("green", (S((0, 1), (1, 0)), S((1, 1), (0, 0))))])
    issues = validate_route(project, route, require_complete=False)
    assert codes(issues) == [
        IssueCode.UNKNOWN_THREAD_COLOUR,  # reported once per thread
        IssueCode.COLOUR_MISMATCH,
        IssueCode.COLOUR_MISMATCH,
    ]


def test_duplicate_stitch():
    route = Route.of([Thread("red", (S((0, 1), (1, 0)), S((1, 1), (0, 0)), S((1, 0), (0, 1))))])
    issues = validate_route(red_row(), route, require_complete=False)
    assert [(i.code, i.stitch_index) for i in issues] == [(IssueCode.DUPLICATE_STITCH, 2)]


def test_missing_stitches_are_listed_in_canonical_order():
    route = Route.of([ROW_METHOD.threads[0].__class__("red", ROW_METHOD.threads[0].stitches[:4])])
    issues = validate_route(red_row(), route)
    assert codes(issues) == [IssueCode.MISSING_STITCH, IssueCode.MISSING_STITCH]
    assert [i.cross_cell for i in issues] == [(0, 0), (1, 0)]
    assert all(i.stitch_index is None for i in issues)


def test_needle_may_not_come_straight_back_up_the_same_hole():
    project = Project(1, 1, colours=[RED])
    project.set_cell(0, 0, "red")
    project.add_ornament(Ornament(P(1, 0), P(1, 1), "red"))
    route = Route.of([Thread("red", (S((0, 1), (1, 0)), S((1, 0), (1, 1))))])
    issues = validate_route(project, route, require_complete=False)
    assert [(i.code, i.stitch_index) for i in issues] == [(IssueCode.BACKSIDE_SAME_HOLE, 1)]
    # Across a thread break the next thread may start anywhere.
    split = Route.of([Thread("red", (S((0, 1), (1, 0)),)), Thread("red", (S((1, 0), (1, 1)),))])
    assert validate_route(project, split, require_complete=False) == ()


def test_issues_are_reported_in_route_order_and_reproducibly():
    project = two_colour_project()
    route = reference_route(project)
    broken = Route.of(
        [Thread(t.colour_id, tuple(reversed(t.stitches))) for t in route.threads] + [Thread("red", (S((0, 0), (3, 0)),))]
    )
    first = validate_route(project, broken)
    assert first == validate_route(project, broken)
    indexed = [i.stitch_index for i in first if i.stitch_index is not None]
    assert indexed == sorted(indexed)
    assert {IssueCode.OVER_BEFORE_UNDER, IssueCode.FRONT_STITCH_NOT_ONE_STEP} <= set(codes(first))
    with pytest.raises(RouteInvariantError) as info:
        check_route(project, broken)
    assert info.value.issues == first


# -- route data ----------------------------------------------------------------------


def test_needle_steps_and_backside_moves():
    steps = list(ROW_METHOD.needle_steps())
    assert len(steps) == 2 * ROW_METHOD.stitch_count == 12
    assert [s.direction for s in steps[:4]] == [NeedleDirection.UP, NeedleDirection.DOWN] * 2
    assert [s.hole for s in steps[:4]] == [P(0, 1), P(1, 0), P(1, 1), P(2, 0)]
    moves = list(ROW_METHOD.backside_moves())
    assert len(moves) == 5
    assert all(m.kind.value == "orthogonal" for m in moves)

    two_threads = Route.of([Thread("red", (S((0, 1), (1, 0)), S((1, 1), (0, 0)))), Thread("red", (S((1, 1), (2, 0)),))])
    assert [(m.thread_index, m.after_index) for m in two_threads.backside_moves()] == [(0, 0)]


def test_thread_needs_a_stitch():
    from stitchroute.core.errors import ModelError

    with pytest.raises(ModelError):
        Thread("red", ())
