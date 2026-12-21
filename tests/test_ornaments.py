"""Ornaments worked along the path of their colour (amendment 5)."""

from hypothesis import example, given

from stitchroute.core.geometry import Hole, HolePair, StepKind, step_kind
from stitchroute.core.invariants import validate_route
from stitchroute.core.model import Ornament, OrnamentKind, Project, RouteSettings, Segment, SegmentKind
from stitchroute.routing import route_project
from stitchroute.routing.blocks import BlockKind, block_ports, decompose, sequence, two_opt
from stitchroute.routing.compile import check_compiled
from stitchroute.routing.ornaments import colour_cost, place_ornaments
from stitchroute.routing.segments import colours_in_use
from stitchroute.routing.travel import TravelGrid
from support import RED
from test_properties import add_ornaments, cell_lists, ornament_specs, project_with

DIAG, ORTHO = OrnamentKind.DIAGONAL, OrnamentKind.ORTHOGONAL
ROW = [(1, 1), (2, 1), (3, 1)]


def project(cells, ornaments=(), *, width=20, height=12, **settings) -> Project:
    p = Project(width, height, colours=[RED], route_settings=RouteSettings(**settings))
    for x, y in cells:
        p.set_cell(x, y, "red")
    for o in ornaments:
        p.add_ornament(o)
    return p


def assert_valid(p, route):
    assert validate_route(p, route) == ()
    assert check_compiled(route) == ()


def kinds(thread):
    return ["o" if item.kind is SegmentKind.ORNAMENT else "x" for item in thread.items if isinstance(item, Segment)]


def test_ornaments_are_worked_along_the_path():
    """Ornaments between blocks are worked between them; here they carry one thread through every cross."""
    cells = [(0, 0), (1, 0), (0, 1), (1, 1), (4, 0), (5, 0), (4, 1), (5, 1), (2, 4)]
    ornaments = [
        Ornament("d", DIAG, "red", Hole(2, 1), Hole(3, 2)),  # in the blank gap between the two blocks
        Ornament("e", DIAG, "red", Hole(3, 0), Hole(2, 1)),
        Ornament("b", ORTHO, "red", Hole(2, 2), Hole(3, 2)),
        Ornament("f", ORTHO, "red", Hole(10, 10), Hole(11, 10)),
    ]
    plain, decorated = project(cells), project(cells, ornaments)
    plain_route, route = route_project(plain), route_project(decorated)
    assert_valid(plain, plain_route)
    assert_valid(decorated, route)
    assert len(plain_route.threads) == 3  # without ornaments, each block and the single cross need a thread
    first, far = route.threads
    assert kinds(first) == ["x"] * 8 + ["o"] + ["x"] * 8 + ["o", "o"] + ["x"] * 2
    assert kinds(far) == ["o"]


def test_an_ornament_can_be_worked_inside_a_block():
    """Between two segments of a block, reached and left by one orthogonal step: the block stays perfect."""
    p = project(ROW, [Ornament("o", ORTHO, "red", Hole(4, 1), Hole(4, 2))])
    route = route_project(p)
    assert_valid(p, route)
    (t,) = route.threads
    assert kinds(t) == ["x", "x", "o", "x", "x", "x", "x"]
    assert all(m.length == 1 and step_kind(m.p1, m.p2) is StepKind.ORTHOGONAL for m in t.backside_moves)
    assert t.cost_breakdown.total == 6  # stitched after the row, it would need a travel costing 5 more


def test_an_ornament_far_from_every_block_stays_on_its_own_thread():
    p = project(ROW, [Ornament("o", ORTHO, "red", Hole(15, 10), Hole(16, 10))])
    route = route_project(p)
    assert_valid(p, route)
    assert [kinds(t) for t in route.threads] == [["x"] * 6, ["o"]]
    assert [d.code for d in route.diagnostics] == ["thread_break"]


def test_blocks_fixed_by_symmetry_never_take_an_ornament():
    """Two copies of the row with its edge ornament: the copied blocks keep their copied routes."""
    shift = 8
    cells = ROW + [(x + shift, y) for x, y in ROW]
    ornaments = [
        Ornament("o1", ORTHO, "red", Hole(4, 1), Hole(4, 2)),
        Ornament("o2", ORTHO, "red", Hole(4 + shift, 1), Hole(4 + shift, 2)),
    ]
    p = project(cells, ornaments)
    route = route_project(p)
    assert_valid(p, route)
    assert route.symmetry.copied_blocks  # the second row is a copy of the first
    for row in (ROW, [(x + shift, y) for x, y in ROW]):
        cells_in_order = [i.cell for t in route.threads for i in t.items if isinstance(i, Segment)]
        positions = [k for k, c in enumerate(cells_in_order) if c in row]
        assert positions == list(range(positions[0], positions[0] + 6))  # no ornament inside the block


def test_routes_without_ornaments_are_unchanged_by_amendment_5():
    """A colour with no ornaments is sequenced exactly as before: crosses only, then 2-opt."""
    p = project([(1, 1), (2, 1), (5, 5), (9, 2), (9, 3)])
    grid = TravelGrid.for_project(p)
    over = p.route_settings.over_diagonal
    crosses, ornaments = decompose(p, "red")
    assert ornaments == ()
    before = two_opt(sequence([block_ports(b, over) for b in crosses], grid), grid)
    after, moved = place_ornaments(before, grid)
    assert after == before and not moved


@given(cells=cell_lists, specs=ornament_specs)
@example(cells=[(1, 1, 0), (2, 1, 0), (3, 1, 0)], specs=[(4, 1, 0, 1, 0)])  # worked inside the row
@example(cells=[(0, 0, 0), (4, 0, 0)], specs=[(1, 1, 1, 0, 0), (2, 1, 1, 0, 0), (3, 1, 1, 0, 0)])  # a bridge
def test_placing_ornaments_lowers_the_cost_or_changes_nothing(cells, specs):
    p = project_with(cells)
    add_ornaments(p, specs)
    grid = TravelGrid.for_project(p)
    over = p.route_settings.over_diagonal
    for colour_id in colours_in_use(p):
        crosses, ornaments = decompose(p, colour_id)
        start = min(crosses, key=lambda b: b.key).id if crosses else None
        before = two_opt(sequence([block_ports(b, over) for b in crosses + ornaments], grid, start=start), grid)
        after, moved = place_ornaments(before, grid)
        if moved:
            assert colour_cost(after, grid) < colour_cost(before, grid)
        else:
            assert after == before
        assert sorted(q.block.id for q in after if q.block.kind is not BlockKind.ORNAMENT) == sorted(b.id for b in crosses)
        between = {q.block.id for q in after if q.block.kind is BlockKind.ORNAMENT}
        inside = [
            HolePair(i.p1, i.p2)
            for q in after
            if q.block.kind is not BlockKind.ORNAMENT and q.ports.fixed_items is not None
            for i in q.ports.fixed_items
            if isinstance(i, Segment) and i.kind is SegmentKind.ORNAMENT
        ]
        for b in ornaments:
            assert (b.id in between) + inside.count(b.ornament.holes) == 1
    route = route_project(p)
    assert validate_route(p, route) == () and check_compiled(route) == ()
