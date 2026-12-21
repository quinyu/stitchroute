"""Multi-colour routing: colours routed independently in palette order, shared occupancy layers."""

import dataclasses
import itertools

from stitchroute.core.geometry import Hole
from stitchroute.core.invariants import IssueCode, validate_route
from stitchroute.core.model import Ornament, OrnamentKind, Project, RouteSettings, SegmentKind, SegmentRole
from stitchroute.core.route import BacksideMove, NeedleStepKind, StepFlag, Thread
from stitchroute.core.serialization import dumps_route, route_to_dict
from stitchroute.routing import engine, route_project
from stitchroute.routing.compile import check_compiled, compile_route
from stitchroute.routing.engine import route_colour
from stitchroute.routing.symmetry import analyse_symmetry, plan_colour
from stitchroute.routing.travel import TravelGrid
from support import BLUE, GOLD, RED, move, thread

DIAG, ORTHO = OrnamentKind.DIAGONAL, OrnamentKind.ORTHOGONAL


def project(cells, ornaments=(), *, palette=(RED, BLUE, GOLD), width=16, height=10, **settings) -> Project:
    """``cells`` maps (x, y) to a colour id."""
    p = Project(width, height, colours=list(palette), route_settings=RouteSettings(**settings))
    for (x, y), colour in cells.items():
        p.set_cell(x, y, colour)
    for o in ornaments:
        p.add_ornament(o)
    return p


def block(x, y, colour, w=2, h=2):
    return {(x + i, y + j): colour for i in range(w) for j in range(h)}


def assert_valid(p, route):
    assert validate_route(p, route) == ()
    assert check_compiled(route) == ()
    for t in route.threads:
        assert {s.colour_id for s in t.segments} == {t.colour_id}  # one colour per thread


def colour_starts(route):
    """(colour, flags) of every thread_start."""
    return [(s.colour_id, s.flags) for s in route.steps if s.kind is NeedleStepKind.THREAD_START]


def by_colour(route):
    groups = {}
    for t in route.threads:
        groups.setdefault(t.colour_id, []).append(t.items)
    return groups


def cross_part(items_by_thread):
    """A colour's items up to its last full-cross segment, with thread boundaries."""
    flat = [(i, item) for i, items in enumerate(items_by_thread) for item in items]
    crosses = [k for k, (_, x) in enumerate(flat) if not isinstance(x, BacksideMove) and x.kind is SegmentKind.FULL_CROSS_DIAGONAL]
    return flat[: crosses[-1] + 1] if crosses else []


# -- 1. two adjacent colours -----------------------------------------------------------


def test_two_adjacent_colours():
    p = project(block(1, 1, "red") | block(3, 1, "blue"))
    route = route_project(p)
    assert_valid(p, route)
    assert [t.colour_id for t in route.threads] == ["red", "blue"]
    assert route.present_colours == ("red", "blue")
    assert route.colour_changes == 1
    assert route.colour_change_cost_total == 2  # default colour_change_cost
    flagged = [k for k, s in enumerate(route.steps) if StepFlag.COLOUR_CHANGE in s.flags]
    first_blue = next(k for k, s in enumerate(route.steps) if s.colour_id == "blue")
    assert flagged == [first_blue]
    assert route.steps[first_blue].kind is NeedleStepKind.THREAD_START
    summary = route_to_dict(route)["summary"]
    assert (summary["present_colours"], summary["colour_changes"], summary["colour_change_cost_total"]) == (
        ["red", "blue"], 1, 2,
    )


# -- 2. three colours in palette order ---------------------------------------------------


def test_three_colours_follow_the_palette_order():
    cells = block(1, 1, "red") | block(5, 1, "blue") | {(x, 5): "gold" for x in range(4)}
    palette = (GOLD, RED, BLUE)
    p = project(cells, palette=palette, colour_change_cost=3)
    route = route_project(p)
    assert_valid(p, route)
    assert route.present_colours == ("gold", "red", "blue")
    assert route.colour_changes == 2 and route.colour_change_cost_total == 6
    groups = [k for k, _ in itertools.groupby(t.colour_id for t in route.threads)]
    assert groups == ["gold", "red", "blue"]  # each colour once, in palette order
    reordered = project(dict(reversed(list(cells.items()))), palette=palette, colour_change_cost=3)
    texts = {dumps_route(route_project(q)) for q in (p, p, reordered)}
    assert len(texts) == 1


# -- 3. several threads in one colour -------------------------------------------------------


def test_threads_of_one_colour_stay_together_in_their_own_order():
    """Red needs two threads; blue lies between them on the fabric but is not stitched between them."""
    cells = block(0, 0, "red") | block(13, 0, "red") | block(6, 0, "blue")
    p = project(cells)
    route = route_project(p)
    assert_valid(p, route)
    assert [t.colour_id for t in route.threads] == ["red", "red", "blue"]
    assert colour_starts(route) == [
        ("red", ()),
        ("red", (StepFlag.THREAD_BREAK,)),
        ("blue", (StepFlag.COLOUR_CHANGE,)),
    ]
    assert route.colour_changes == 1
    cross_grid = TravelGrid.for_project(p, with_ornaments=False)
    ornament_grid = TravelGrid.for_project(p, with_ornaments=True)
    plan = plan_colour(p, "red", analyse_symmetry(p), cross_grid)
    red_threads, _ = route_colour(p, "red", cross_grid, ornament_grid, plan=plan)
    assert list(route.threads[:2]) == red_threads  # the single-colour order, unchanged
    assert [d.code for d in route.diagnostics] == ["symmetry_copied", "thread_break"]
    assert route.diagnostics[1].message.startswith("thread 1 (red) starts at")


# -- 4. a full cross of another colour is not blank ---------------------------------------------


def test_another_colours_full_cross_is_not_blank():
    blank = project({(1, 1): "red"}, empty_cell_penalty=3)
    other = project({(1, 1): "red", (5, 5): "blue"}, empty_cell_penalty=3)
    for p, empty in ((blank, 3), (other, 0)):
        for grid in (TravelGrid.for_project(p, with_ornaments=False), TravelGrid.for_project(p)):
            assert grid.step_cost(Hole(5, 5), Hole(6, 6)).total == 1 + 4 + empty  # diagonal across cell (5, 5)
            assert grid.step_cost(Hole(5, 6), Hole(6, 6)).total == 1 + empty  # edge between (5, 5) and (5, 6)


def test_a_gap_link_beside_another_colour_pays_no_empty_cell_penalty():
    """Red (1, 1) and (3, 1) form a gap-2 chain; its link runs along an edge of cell (2, 1)."""
    alone = project({(1, 1): "red", (3, 1): "red"}, empty_cell_penalty=3)
    beside_blue = project({(1, 1): "red", (3, 1): "red", (2, 1): "blue"}, empty_cell_penalty=3)

    def red_link(p):
        route = route_project(p)
        assert_valid(p, route)
        (red,) = [t for t in route.threads if t.colour_id == "red"]
        link = red.items[3]  # under, move, over of the first cross, then the link to the second
        assert isinstance(link, BacksideMove) and link.length == 1
        assert {link.p1.x, link.p2.x} == {2, 3} and link.p1.y == link.p2.y  # along the top or bottom of (2, 1)
        return link.cost

    assert red_link(alone) == 1 + 3
    assert red_link(beside_blue) == 1


# -- 5. ornaments are ignored while full crosses are routed -------------------------------------------


ORNAMENTS = [
    Ornament("rd", DIAG, "red", Hole(3, 1), Hole(4, 2)),  # in the gap between red and blue
    Ornament("bd", DIAG, "blue", Hole(4, 3), Hole(3, 4)),
    Ornament("ro", ORTHO, "red", Hole(3, 2), Hole(4, 2)),
    Ornament("bo", ORTHO, "blue", Hole(4, 4), Hole(4, 5)),
    Ornament("gd", DIAG, "gold", Hole(9, 1), Hole(10, 2)),
]
CELLS = block(1, 1, "red") | block(5, 1, "blue") | block(1, 4, "blue") | block(5, 4, "red") | {(8, 1): "gold"}


def test_ornaments_do_not_change_any_full_cross_route():
    plain, decorated = project(CELLS), project(CELLS, ORNAMENTS)
    plain_route, decorated_route = route_project(plain), route_project(decorated)
    assert_valid(plain, plain_route)
    assert_valid(decorated, decorated_route)
    plain_groups, decorated_groups = by_colour(plain_route), by_colour(decorated_route)
    assert list(plain_groups) == list(decorated_groups) == ["red", "blue", "gold"]
    for colour in plain_groups:
        assert cross_part(decorated_groups[colour]) == cross_part(plain_groups[colour])
    for p in (project(CELLS, [o for o in ORNAMENTS if o.kind is DIAG]), project(CELLS, [o for o in ORNAMENTS if o.kind is ORTHO])):
        groups = by_colour(route_project(p))
        assert all(cross_part(groups[c]) == cross_part(plain_groups[c]) for c in plain_groups)


# -- 6. the ornament layer is fixed before ornaments are routed -------------------------------------------


def test_ornament_layer_is_fixed_and_shared(monkeypatch):
    p = project(CELLS, ORNAMENTS)
    expected_ornament_layer = frozenset(CELLS) | {(3, 1), (3, 3), (9, 1)}  # the three diagonal ornaments' cells
    assert TravelGrid.for_project(p).occupied == expected_ornament_layer
    assert TravelGrid.for_project(p, with_ornaments=False).occupied == frozenset(CELLS)

    seen = []
    original = engine.assemble

    def spy(placements, colour_id, **kwargs):
        seen.append((colour_id, [(pl.block.kind.value, grid) for pl, grid in placements]))
        return original(placements, colour_id, **kwargs)

    monkeypatch.setattr(engine, "assemble", spy)
    route_project(p)
    assert [c for c, _ in seen] == ["red", "blue", "gold"]
    ornament_grids = {grid for _, used in seen for kind, grid in used if kind == "ornament"}
    cross_grids = {grid for _, used in seen for kind, grid in used if kind != "ornament"}
    assert len(ornament_grids) == 1 and len(cross_grids) == 1  # one layer each, built before routing
    assert next(iter(ornament_grids)).occupied == expected_ornament_layer
    assert next(iter(cross_grids)).occupied == frozenset(CELLS)


def test_routing_order_does_not_change_any_colours_route():
    """Each colour's threads are the same whatever order the colours or the ornaments come in."""
    reference = by_colour(route_project(project(CELLS, ORNAMENTS)))
    for palette in itertools.permutations((RED, BLUE, GOLD)):
        for ornaments in (ORNAMENTS, list(reversed(ORNAMENTS))):
            route = route_project(project(CELLS, ornaments, palette=palette))
            assert route.present_colours == tuple(c.id for c in palette)
            assert by_colour(route) == reference


# -- 8. validate_route on multi-colour routes -----------------------------------------------------


def test_validate_route_still_enforces_every_invariant_on_multi_colour_routes():
    p = project(block(1, 1, "red") | block(3, 1, "blue") | {(7, 1): "gold"})
    route = route_project(p)
    assert_valid(p, route)
    red, blue, gold = route.threads

    def issues(threads):
        return {i.code for i in validate_route(p, compile_route(threads))}

    joined = thread("red", red.items + (move(red.end_hole, blue.start_hole),) + blue.items)
    assert IssueCode.THREAD_COLOUR_MIXED in issues([joined, gold])

    no_move = thread("blue", blue.items[:1] + blue.items[2:])
    assert IssueCode.ITEMS_NOT_ALTERNATING in issues([red, no_move, gold])

    under, step, over = gold.items
    backwards = thread("gold", [over, move(over.p2, under.p1), under])
    assert IssueCode.OVER_BEFORE_UNDER in issues([red, blue, backwards])

    flipped = dataclasses.replace(under, role=SegmentRole.OVER)
    wrong_over = Thread("gold", (flipped, step, over), gold.cost_breakdown)
    assert IssueCode.GLOBAL_OVERLAP_VIOLATION in issues([red, blue, wrong_over])

    assert issues([red, blue]) == {IssueCode.MISSING_SEGMENT}
