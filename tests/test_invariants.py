"""Route invariants (SPEC section 4), above all: under-diagonal before over-diagonal."""

import pytest

from stitchroute.core.errors import RouteInvariantError
from stitchroute.core.geometry import Diagonal, HolePair
from stitchroute.core.invariants import IssueCode, check_route, validate_route
from stitchroute.core.model import (
    Ornament,
    OrnamentKind,
    Project,
    RouteSettings,
    Segment,
    SegmentKind,
    SegmentRole,
)
from stitchroute.core.route import BacksideMove, CostBreakdown, Thread
from stitchroute.core.samples import demo_project
from stitchroute.routing.compile import compile_route
from support import BLUE, RED, H, connect, map_project, map_route, move, reference_route, thread, two_colour_project


def codes(issues):
    return [issue.code for issue in issues]


def red_row(over=Diagonal.BACKSLASH) -> Project:
    """Three red crosses in a row: cells (0, 0), (1, 0), (2, 0)."""
    project = Project(3, 1, colours=[RED, BLUE], route_settings=RouteSettings(over_diagonal=over))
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


def partial(project, route):
    return validate_route(project, route, require_complete=False)


ROW = red_row()
# The classic row method for "\" on top: all "/" legs left to right, then all
# "\" legs back. Every backside move is exactly one orthogonal step.
ROW_METHOD = compile_route(
    [
        connect(
            "red",
            [
                worked(ROW, (0, 1), (1, 0)), worked(ROW, (1, 1), (2, 0)), worked(ROW, (2, 1), (3, 0)),
                worked(ROW, (3, 1), (2, 0)), worked(ROW, (2, 1), (1, 0)), worked(ROW, (1, 1), (0, 0)),
            ],
        )
    ]
)
# Cross by cross, but cell (1, 0) is worked "\" first: a mixed-orientation order.
MIXED = compile_route(
    [
        connect(
            "red",
            [
                worked(ROW, (0, 1), (1, 0)), worked(ROW, (1, 1), (0, 0)),
                worked(ROW, (1, 0), (2, 1)), worked(ROW, (2, 0), (1, 1)),
                worked(ROW, (2, 1), (3, 0)), worked(ROW, (3, 1), (2, 0)),
            ],
        )
    ]
)


# -- valid routes -------------------------------------------------------------


def test_row_method_is_valid_with_unit_orthogonal_travel():
    assert validate_route(ROW, ROW_METHOD) == ()
    check_route(ROW, ROW_METHOD)
    moves = ROW_METHOD.threads[0].backside_moves
    assert len(moves) == 5 and all(m.length == 1 and not m.diagonal for m in moves)


@pytest.mark.parametrize("over", list(Diagonal))
@pytest.mark.parametrize("factory", [two_colour_project, demo_project])
def test_reference_route_is_valid_for_either_orientation(factory, over):
    project = factory()
    project.route_settings = project.route_settings.replace(over_diagonal=over)
    assert validate_route(project, reference_route(project)) == ()


def test_ornaments_may_be_worked_in_either_direction():
    project = Project(2, 2, colours=[RED])
    project.add_ornament(Ornament("a", OrnamentKind.ORTHOGONAL, "red", H(0, 0), H(1, 0)))
    project.add_ornament(Ornament("b", OrnamentKind.DIAGONAL, "red", H(1, 1), H(2, 2)))
    first, second = project.segments()
    for one in (first, first.reversed()):
        for two in (second, second.reversed()):
            assert validate_route(project, compile_route([connect("red", [one, two])])) == ()


# -- global overlap and precedence (invariants 1 and 2) -----------------------------


def test_switching_the_global_over_diagonal_breaks_every_cross():
    issues = validate_route(red_row(over=Diagonal.SLASH), ROW_METHOD)
    assert codes(issues).count(IssueCode.GLOBAL_OVERLAP_VIOLATION) == 6  # every role is now wrong
    over_first = [i.cell for i in issues if i.code is IssueCode.OVER_BEFORE_UNDER]
    assert sorted(over_first) == [(0, 0), (1, 0), (2, 0)]
    assert set(codes(issues)) == {IssueCode.GLOBAL_OVERLAP_VIOLATION, IssueCode.OVER_BEFORE_UNDER}


def test_mixed_orientation_order_is_caught():
    issues = validate_route(ROW, MIXED)
    assert [(i.code, i.cell, i.item_index) for i in issues] == [(IssueCode.OVER_BEFORE_UNDER, (1, 0), 4)]
    assert "would show / on top, against the project-wide \\" in issues[0].message


def test_mislabelled_roles_break_the_global_overlap_invariant():
    under, over = worked(ROW, (0, 1), (1, 0)), worked(ROW, (1, 1), (0, 0))
    swapped = [
        Segment(s.kind, s.cell, s.colour_id, role, s.p1, s.p2, s.orientation)
        for s, role in ((under, SegmentRole.OVER), (over, SegmentRole.UNDER))
    ]
    issues = partial(ROW, compile_route([connect("red", swapped)]))
    assert codes(issues) == [IssueCode.GLOBAL_OVERLAP_VIOLATION] * 2


def test_partial_routes_obey_precedence_too():
    under, over = worked(ROW, (0, 1), (1, 0)), worked(ROW, (0, 0), (1, 1))
    assert partial(ROW, compile_route([thread("red", [under])])) == ()
    assert codes(partial(ROW, compile_route([thread("red", [over])]))) == [IssueCode.OVER_BEFORE_UNDER]


def test_precedence_is_global_across_thread_breaks():
    under, over = worked(ROW, (0, 1), (1, 0)), worked(ROW, (0, 0), (1, 1))
    good = compile_route([thread("red", [under]), thread("red", [over])])
    bad = compile_route([thread("red", [over]), thread("red", [under])])
    assert partial(ROW, good) == ()
    assert codes(partial(ROW, bad)) == [IssueCode.OVER_BEFORE_UNDER]


def test_blindly_mirrored_route_breaks_every_cross():
    """A mirror swaps / and \\, so a route copied across it puts every over-diagonal first."""
    project = demo_project()
    w = project.width
    cell_map, hole_map = (lambda x, y: (w - 1 - x, y)), (lambda h: H(w - h.x, h.y))
    mirrored = map_project(project, w, project.height, cell_map, hole_map)
    # The demo pattern is mirror-symmetric (ornament ids aside, which the mirror permutes).
    assert mirrored.cells == project.cells
    assert {(o.holes, o.kind, o.colour_id) for o in mirrored.ornaments} == {
        (o.holes, o.kind, o.colour_id) for o in project.ornaments
    }
    issues = validate_route(project, map_route(reference_route(project), hole_map, cell_map))
    over_first = sorted(i.cell for i in issues if i.code is IssueCode.OVER_BEFORE_UNDER)
    assert over_first == sorted(c.position for c in project.cells)
    assert IssueCode.GLOBAL_OVERLAP_VIOLATION in codes(issues)


def test_translated_route_stays_valid():
    """A translation keeps / and \\, so a route copied across it stays valid."""
    project = two_colour_project()
    dx, dy = 7, 5
    cell_map, hole_map = (lambda x, y: (x + dx, y + dy)), (lambda h: h.offset(dx, dy))
    moved = map_project(project, 12, 9, cell_map, hole_map)
    assert validate_route(moved, map_route(reference_route(project), hole_map, cell_map)) == ()


# -- thread structure and backside moves (invariant 3) ------------------------------

U0 = worked(ROW, (0, 1), (1, 0))  # under-diagonal of cell (0, 0), ends at (1, 0)
O0 = worked(ROW, (1, 1), (0, 0))  # over-diagonal of cell (0, 0), starts at (1, 1)
U1 = worked(ROW, (1, 0), (2, 1))  # "\" of cell (1, 0) worked from (1, 0): would start where U0 ended


@pytest.mark.parametrize(
    "items, expected",
    [
        ([], [IssueCode.EMPTY_THREAD]),
        ([U0, O0], [IssueCode.ITEMS_NOT_ALTERNATING]),
        ([U0, move(H(1, 0), H(2, 0)), move(H(2, 0), H(1, 1)), O0], [IssueCode.ITEMS_NOT_ALTERNATING]),
        ([move(H(0, 0), H(0, 1)), U0], [IssueCode.THREAD_ENDPOINT_NOT_SEGMENT]),
        ([U0, move(H(1, 0), H(1, 1))], [IssueCode.THREAD_ENDPOINT_NOT_SEGMENT]),
        ([U0, move(H(2, 0), H(1, 1)), O0], [IssueCode.BACKSIDE_DISCONTINUOUS]),
        ([U0, move(H(1, 0), H(2, 1)), O0], [IssueCode.BACKSIDE_DISCONTINUOUS]),
        ([U0, BacksideMove((H(1, 0),), ()), U1], [IssueCode.BACKSIDE_ZERO_LENGTH, IssueCode.OVER_BEFORE_UNDER]),
        ([U0, move(H(1, 0), H(1, 1), H(1, 0)), U1], [IssueCode.BACKSIDE_SAME_HOLE, IssueCode.OVER_BEFORE_UNDER]),
        ([U0, move(H(1, 0), H(1, 2), H(1, 1)), O0], [IssueCode.BACKSIDE_NOT_UNIT_STEPS]),
        ([U0, BacksideMove((H(1, 0), H(1, 1)), (1, 1)), O0], [IssueCode.BAD_STEP_COSTS]),
        ([U0, BacksideMove((H(1, 0), H(1, 1)), (-1,)), O0], [IssueCode.BAD_STEP_COSTS]),
    ],
)
def test_thread_structure(items, expected):
    issues = partial(ROW, compile_route([thread("red", items)]))
    assert codes(issues) == expected, issues


def test_cost_breakdown_must_total_the_travel_costs():
    route = compile_route([Thread("red", (U0, move(H(1, 0), H(1, 1)), O0), CostBreakdown())])
    assert codes(partial(ROW, route)) == [IssueCode.COST_BREAKDOWN_MISMATCH]


def test_alternating_thread_is_accepted():
    assert partial(ROW, compile_route([thread("red", [U0, move(H(1, 0), H(1, 1)), O0])])) == ()


# -- segments against the pattern (invariants 4, 7, 8) ----------------------------


def ornament_segment(p1, p2, orientation=None, colour="red"):
    return Segment(SegmentKind.ORNAMENT, None, colour, SegmentRole.ORNAMENT, H(*p1), H(*p2), orientation)


@pytest.mark.parametrize("p2", [(2, 0), (0, 0), (2, 1)])
def test_front_segments_must_span_one_step(p2):
    issues = partial(ROW, compile_route([thread("red", [ornament_segment((0, 0), p2)])]))
    assert codes(issues) == [IssueCode.FRONT_SEGMENT_NOT_ONE_STEP]


def test_segment_outside_the_pattern():
    issues = partial(ROW, compile_route([thread("red", [ornament_segment((0, 0), (1, 0))])]))
    assert codes(issues) == [IssueCode.SEGMENT_NOT_IN_PATTERN]


def test_segment_fields_must_match_the_pattern():
    project = Project(2, 2, colours=[RED])
    project.add_ornament(Ornament("a", OrnamentKind.DIAGONAL, "red", H(0, 0), H(1, 1)))
    wrong = ornament_segment((0, 0), (1, 1), Diagonal.SLASH)  # the ornament is "\"
    issues = partial(project, compile_route([thread("red", [wrong])]))
    assert codes(issues) == [IssueCode.SEGMENT_MISMATCH]
    assert "orientation" in issues[0].message
    misplaced = Segment(U0.kind, (2, 0), U0.colour_id, U0.role, U0.p1, U0.p2, U0.orientation)
    assert codes(partial(ROW, compile_route([thread("red", [misplaced])]))) == [IssueCode.SEGMENT_MISMATCH]


def test_thread_colour_rules():
    # A thread holds segments of its own colour only.
    assert codes(partial(ROW, compile_route([thread("blue", [U0])]))) == [IssueCode.THREAD_COLOUR_MIXED]
    blue_label = Segment(U0.kind, U0.cell, "blue", U0.role, U0.p1, U0.p2, U0.orientation)
    assert codes(partial(ROW, compile_route([thread("blue", [blue_label])]))) == [IssueCode.COLOUR_MISMATCH]
    green = Segment(U0.kind, U0.cell, "green", U0.role, U0.p1, U0.p2, U0.orientation)
    assert codes(partial(ROW, compile_route([thread("green", [green])]))) == [
        IssueCode.UNKNOWN_THREAD_COLOUR,
        IssueCode.COLOUR_MISMATCH,
    ]


def test_duplicate_segment():
    route = compile_route([connect("red", [U0, O0, U0.reversed()])])
    issues = partial(ROW, route)
    assert [(i.code, i.item_index) for i in issues] == [(IssueCode.DUPLICATE_SEGMENT, 4)]


def test_missing_segments_are_listed_in_canonical_order():
    first_four = compile_route([connect("red", [s for s in ROW_METHOD.threads[0].segments[:4]])])
    issues = validate_route(ROW, first_four)
    assert codes(issues) == [IssueCode.MISSING_SEGMENT, IssueCode.MISSING_SEGMENT]
    assert [i.cell for i in issues] == [(0, 0), (1, 0)]
    assert all(i.thread_index is None for i in issues)


def test_issues_are_reported_in_route_order_and_reproducibly():
    project = two_colour_project()
    route = reference_route(project)
    broken = compile_route(
        [connect(t.colour_id, reversed(t.segments)) for t in route.threads]
        + [thread("red", [ornament_segment((0, 0), (3, 0))])]
    )
    first = validate_route(project, broken)
    assert first == validate_route(project, broken)
    located = [(i.thread_index, i.item_index) for i in first if i.thread_index is not None]
    assert located == sorted(located, key=lambda ti: (ti[0], -1 if ti[1] is None else ti[1]))
    assert {IssueCode.OVER_BEFORE_UNDER, IssueCode.FRONT_SEGMENT_NOT_ONE_STEP} <= set(codes(first))
    with pytest.raises(RouteInvariantError) as info:
        check_route(project, broken)
    assert info.value.issues == first
