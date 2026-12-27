"""Ornaments worked along the path of their colour (amendment 5), outlines after a cross they border (amendment 6)."""

from hypothesis import example, given

from stitchroute.core.geometry import Hole, HolePair, StepKind, cells_beside_step, step_kind
from stitchroute.core.invariants import validate_route
from stitchroute.core.model import Ornament, OrnamentKind, Project, RouteSettings, Segment, SegmentKind, SegmentRole
from stitchroute.routing import blocks, engine, route_project
from stitchroute.routing.blocks import BlockKind, block_ports, decompose, sequence, two_opt
from stitchroute.routing.compile import check_compiled
from stitchroute.routing.engine import outline_precedence
from stitchroute.routing.ornaments import colour_cost, place_ornaments
from stitchroute.routing.segments import colours_in_use
from stitchroute.routing.travel import TravelGrid
from support import BLUE, RED
from test_properties import add_ornaments, cell_lists, ornament_specs, project_with

DIAG, ORTHO = OrnamentKind.DIAGONAL, OrnamentKind.ORTHOGONAL
ROW = [(1, 1), (2, 1), (3, 1)]


def project(cells, ornaments=(), *, width=20, height=12, palette=(RED,), **settings) -> Project:
    """``cells`` are positions (red) or a mapping of positions to colours."""
    p = Project(width, height, colours=list(palette), route_settings=RouteSettings(**settings))
    colours = cells if isinstance(cells, dict) else {c: "red" for c in cells}
    for (x, y), colour in colours.items():
        p.set_cell(x, y, colour)
    for o in ornaments:
        p.add_ornament(o)
    return p


def outlines_out_of_order(p, route) -> set[str]:
    """Orthogonal ornaments on a cross's edge worked before every cross beside them is complete."""
    order = [i for t in route.threads for i in t.items if isinstance(i, Segment)]
    complete_at = {i.cell: k for k, i in enumerate(order) if i.role is SegmentRole.OVER}
    worked_at = {HolePair(i.p1, i.p2): k for k, i in enumerate(order) if i.kind is SegmentKind.ORNAMENT}
    late = set()
    for o in p.ornaments:
        beside = [c for c in cells_beside_step(o.p1, o.p2) if c in complete_at] if o.kind is ORTHO else []
        if beside and all(complete_at[c] > worked_at[o.holes] for c in beside):
            late.add(o.id)
    return late


def warned(route) -> set[str]:
    return {d.message.split()[1] for d in route.diagnostics if d.code == "ornament_before_cross"}


def assert_valid(p, route):
    assert validate_route(p, route) == ()
    assert check_compiled(route) == ()


def kinds(thread):
    return ["o" if item.kind is SegmentKind.ORNAMENT else "x" for item in thread.items if isinstance(item, Segment)]


def test_ornaments_are_worked_along_the_path(monkeypatch):
    """Ornaments between blocks are worked between them; here they carry one thread through every cross.

    The two blocks are mirror images: worked so (amendment 25), the thread costs the same but starts with an
    ornament, so mirror copies are left out here."""
    cells = [(0, 0), (1, 0), (0, 1), (1, 1), (4, 0), (5, 0), (4, 1), (5, 1), (2, 4)]
    ornaments = [
        Ornament("d", DIAG, "red", Hole(2, 1), Hole(3, 2)),  # in the blank gap between the two blocks
        Ornament("e", DIAG, "red", Hole(3, 0), Hole(2, 1)),
        Ornament("b", ORTHO, "red", Hole(2, 2), Hole(3, 2)),
        Ornament("f", ORTHO, "red", Hole(10, 10), Hole(11, 10)),
    ]
    plain, decorated = project(cells), project(cells, ornaments)
    mirrored = route_project(decorated)
    assert any(d.code == "symmetry_mirror_copied" for d in mirrored.diagnostics)
    monkeypatch.setattr(engine, "mirror_plans", lambda *args, **kwargs: [])
    plain_route, route = route_project(plain), route_project(decorated)
    assert [t.cost_breakdown.total for t in mirrored.threads] == [t.cost_breakdown.total for t in route.threads]
    assert_valid(plain, plain_route)
    assert_valid(decorated, route)
    assert len(plain_route.threads) == 2  # without ornaments, the single cross (2, 4) needs its own thread
    first, far = route.threads
    assert kinds(first) == ["x"] * 8 + ["o"] + ["x"] * 8 + ["o", "o"] + ["x"] * 2
    assert kinds(far) == ["o"]


def test_an_ornament_can_be_worked_inside_a_block():
    """Between two segments of a block, reached and left by one orthogonal step: the block stays perfect."""
    p = project(ROW, [Ornament("o", ORTHO, "red", Hole(4, 1), Hole(4, 2))])
    route = route_project(p)
    assert_valid(p, route)
    (t,) = route.threads
    # The ornament is on the right edge of (3, 1), so it waits for that cross (amendment 6).
    assert kinds(t) == ["x", "x", "x", "x", "o", "x", "x"]
    segments = [i for i in t.items if isinstance(i, Segment)]
    assert (segments[3].cell, segments[3].role) == ((3, 1), SegmentRole.OVER)
    assert all(m.length == 1 and step_kind(m.p1, m.p2) is StepKind.ORTHOGONAL for m in t.backside_moves)
    assert t.cost_breakdown.total == 6  # stitched after the row, it would need a travel costing 5 more


def test_an_outline_waits_for_a_cross_it_borders():
    """On the edge of one cross it waits for that cross; between two crosses, one of them complete is enough."""
    p = project(ROW, [Ornament("o", ORTHO, "red", Hole(2, 1), Hole(3, 1))])  # top edge of (2, 1)
    q = project(ROW, [Ornament("o", ORTHO, "red", Hole(3, 1), Hole(3, 2))])  # between (2, 1) and (3, 1)
    for pattern in (p, q):
        route = route_project(pattern)
        assert_valid(pattern, route)
        assert outlines_out_of_order(pattern, route) == set() and warned(route) == set()


def test_an_outline_beside_an_earlier_colour_need_not_wait():
    """Blue is stitched first, so a red outline on a blue cross's edge is free to go anywhere on red's path."""
    cells = {(5, 1): "blue", (1, 1): "red", (2, 1): "red"}
    p = project(cells, [Ornament("o", ORTHO, "red", Hole(5, 1), Hole(5, 2))], palette=(BLUE, RED))
    route = route_project(p)
    assert_valid(p, route)
    assert outlines_out_of_order(p, route) == set() and warned(route) == set()
    assert outline_precedence(p, "red", *decompose(p, "red"))[0].support == {}


def test_an_outline_beside_only_later_colours_is_reported():
    """Red is stitched first, so a red outline on a blue cross's edge cannot wait for it: a warning says so."""
    cells = {(5, 1): "blue", (1, 1): "red", (2, 1): "red"}
    p = project(cells, [Ornament("o", ORTHO, "red", Hole(5, 1), Hole(5, 2))], palette=(RED, BLUE))
    route = route_project(p)
    assert_valid(p, route)
    assert outlines_out_of_order(p, route) == warned(route) == {"o"}
    (warning,) = [d for d in route.diagnostics if d.code == "ornament_before_cross"]
    assert warning.severity.value == "warning"
    assert "put red after blue in the palette" in warning.message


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


def test_a_colour_without_straight_ornaments_waits_for_nothing():
    """Amendment 29: with no straight ornament there is nothing to wait for, and the blocks are still indexed."""
    p = project([(1, 1), (2, 1), (5, 5)])
    p.add_ornament(Ornament("d", OrnamentKind.DIAGONAL, "red", Hole(7, 7), Hole(8, 8)))
    crosses, ornaments = decompose(p, "red")
    precedence, warnings = outline_precedence(p, "red", crosses, ornaments)
    assert precedence.support == {} and warnings == []
    assert set(precedence.block_of) == {(1, 1), (2, 1), (5, 5)}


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


@given(cells=cell_lists)
@example(cells=[(0, 0, 0)])
def test_a_cost_row_from_the_holes_a_search_reaches_prices_every_entry_as_before(cells):
    """Amendment 29: the block order's cost tables are filled from the holes each bounded search reaches; every
    entry is priced as :func:`_connection` prices it, a thread break beyond the search, some entries sharing a hole."""
    p = project_with(cells)
    grid = TravelGrid.for_project(p)
    limit = grid.settings.thread_break_cost
    holes = [Hole(x, y) for y in range(p.height + 1) for x in range(p.width + 1)]
    entries = holes + holes[::4]
    index = blocks._entry_index(entries)
    for i, source in enumerate(holes):
        search = grid.search((source,), limit)
        row = blocks._connection_row(search, index, len(entries) + 1, grid, (i, len(entries)))
        expected = [blocks._connection(search, hole, grid)[0] for hole in entries] + [0]
        expected[i] = 0
        assert row == expected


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
        precedence, _ = outline_precedence(p, colour_id, crosses, ornaments)
        start = min(crosses, key=lambda b: b.key).id if crosses else None
        ports = [block_ports(b, over) for b in crosses + ornaments]
        before = two_opt(sequence(ports, grid, start=start, precedence=precedence), grid, precedence=precedence)
        assert precedence.holds([q.ports for q in before])
        after, moved = place_ornaments(before, grid, precedence=precedence)
        assert precedence.holds([q.ports for q in after])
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
    assert outlines_out_of_order(p, route) == warned(route)
