"""Perfect stitching: the Lemma 3 port table and construction, the Lemma 2 chains, Theorem 6."""

import itertools

import pytest

from stitchroute.core.errors import RoutingError
from stitchroute.core.geometry import Corner, Diagonal, Hole, StepKind, step_kind
from stitchroute.core.model import RouteSettings, SegmentRole
from stitchroute.core.route import Severity
from stitchroute.routing.perfect import (
    PORT_TABLE,
    Stitch,
    chain_link,
    chain_stitches,
    over_corners,
    parity,
    route_region,
    stitch_items,
    under_corners,
)
from stitchroute.routing.travel import TravelGrid

NW, NE, SW, SE = Corner.NW, Corner.NE, Corner.SW, Corner.SE
UNDER, OVER = SegmentRole.UNDER, SegmentRole.OVER
N, E, W, S = (0, -1), (1, 0), (-1, 0), (0, 1)


def polyominoes(max_size: int):
    """Every fixed polyomino of 1 to ``max_size`` cells, translated to the origin."""
    shapes = {frozenset([(0, 0)])}
    yield from shapes
    for _ in range(max_size - 1):
        grown = set()
        for shape in shapes:
            for x, y in shape:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    cell = (x + dx, y + dy)
                    if cell not in shape:
                        t = shape | {cell}
                        mx, my = min(a for a, _ in t), min(b for _, b in t)
                        grown.add(frozenset((a - mx, b - my) for a, b in t))
        shapes = grown
        yield from sorted(shapes, key=sorted)


def assert_perfect(stitches, cells):
    """Unit orthogonal moves only, each cell under then over, exactly once, and Theorem 6."""
    for a, b in zip(stitches, stitches[1:]):
        assert step_kind(a.end_hole, b.start_hole) is StepKind.ORTHOGONAL, (a, b)
    order = [(s.cell, s.role) for s in stitches]
    assert len(order) == 2 * len(cells) and set(order) == {(c, r) for c in cells for r in (UNDER, OVER)}
    for cell in cells:
        assert order.index((cell, UNDER)) < order.index((cell, OVER))
    # Theorem 6: in a perfect stitching the first and last stitch have the same parity.
    assert parity(stitches[0].cell) == parity(stitches[-1].cell)


# -- a literal transcription of the Lemma 3 pseudo-code, used as the reference --------


def _components(cells):
    cells, comps = set(cells), []
    for start in sorted(cells, key=lambda c: (c[1], c[0])):
        if any(start in c for c in comps):
            continue
        comp, stack = {start}, [start]
        while stack:
            x, y = stack.pop()
            for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if n in cells and n not in comp:
                    comp.add(n)
                    stack.append(n)
        comps.append(comp)
    return comps


def _cell_across_edge(root, u, o):
    a, b = u.hole(*root), o.hole(*root)
    if a.y == b.y:  # horizontal edge: the cells above and below it
        candidates = [(min(a.x, b.x), a.y - 1), (min(a.x, b.x), a.y)]
    else:  # vertical edge: the cells left and right of it
        candidates = [(a.x - 1, min(a.y, b.y)), (a.x, min(a.y, b.y))]
    (adj,) = [c for c in candidates if c != root]
    return adj


def _corner_of(cell, hole):
    return Corner((hole.x - cell[0]) + 2 * (hole.y - cell[1]))


def reference_route_region(cells, root, entry, exit_, over, out):
    """The user's pseudo-code, recursive, emitting segments and backside moves."""
    cells = set(cells)
    U, O = under_corners(over), over_corners(over)
    assert root in cells and entry in U and exit_ in O
    u_start = entry
    u_other = next(c for c in U if c != u_start)
    o_exit = exit_
    o_other = next(c for c in O if c != o_exit)
    out.append(("segment", root, "under", u_start.hole(*root), u_other.hole(*root)))
    comps = _components(cells - {root})
    comp_of = {cell: i for i, comp in enumerate(comps) for cell in comp}
    visited = set()
    current = u_other.hole(*root)
    o_order = sorted(O, key=lambda c: c.value)
    edges = [(u_other, o) for o in o_order] + [(u_start, o) for o in o_order]
    for u, o in edges:
        adj = _cell_across_edge(root, u, o)
        if adj not in cells:
            continue
        cid = comp_of[adj]
        if cid in visited:
            continue
        visited.add(cid)
        if current != o.hole(*root):
            out.append(("move", current, o.hole(*root)))
        reference_route_region(
            comps[cid], adj, _corner_of(adj, o.hole(*root)), _corner_of(adj, u.hole(*root)), over, out
        )
        current = u.hole(*root)
    if current != o_other.hole(*root):
        out.append(("move", current, o_other.hole(*root)))
    out.append(("segment", root, "over", o_other.hole(*root), o_exit.hole(*root)))
    return out


def as_items(stitches):
    """Stitches as the reference's segments, with the backside moves between them."""
    out = []
    for i, s in enumerate(stitches):
        if i and stitches[i - 1].end_hole != s.start_hole:
            out.append(("move", stitches[i - 1].end_hole, s.start_hole))
        out.append(("segment", s.cell, s.role.value, s.start_hole, s.end_hole))
    return out


# -- the port table -------------------------------------------------------------------


def test_port_table_edge_order():
    """Edges of u_other first, then of u_start, each with the over corners in port order."""
    b, s = PORT_TABLE[Diagonal.BACKSLASH], PORT_TABLE[Diagonal.SLASH]
    assert [(p.u, p.o, p.offset) for p in b[SW]] == [(NE, NW, N), (NE, SE, E), (SW, NW, W), (SW, SE, S)]
    assert [(p.u, p.o, p.offset) for p in b[NE]] == [(SW, NW, W), (SW, SE, S), (NE, NW, N), (NE, SE, E)]
    assert [(p.u, p.o, p.offset) for p in s[NW]] == [(SE, NE, E), (SE, SW, S), (NW, NE, N), (NW, SW, W)]
    assert [(p.u, p.o, p.offset) for p in s[SE]] == [(NW, NE, N), (NW, SW, W), (SE, NE, E), (SE, SW, S)]


@pytest.mark.parametrize("over", list(Diagonal))
def test_port_table_neighbours_are_entered_at_o_and_left_at_u(over):
    for entry in under_corners(over):
        ports = PORT_TABLE[over][entry]
        assert sorted(p.offset for p in ports) == sorted([N, E, W, S])
        for p in ports:
            assert p.u in under_corners(over) and p.o in over_corners(over)
            assert step_kind(p.u.hole(0, 0), p.o.hole(0, 0)) is StepKind.ORTHOGONAL  # an edge of the root
            assert p.child_entry in under_corners(over) and p.child_exit in over_corners(over)
            assert p.child_entry.hole(*p.offset) == p.o.hole(0, 0)
            assert p.child_exit.hole(*p.offset) == p.u.hole(0, 0)


# -- Lemma 3 ----------------------------------------------------------------------------


def test_route_region_matches_the_pseudo_code_for_every_small_region():
    """Every fixed polyomino up to 6 cells, every root, all four (entry, exit) pairs, both diagonals."""
    count = 0
    for shape in polyominoes(6):
        for over in Diagonal:
            for root in sorted(shape):
                for entry, exit_ in itertools.product(under_corners(over), over_corners(over)):
                    stitches = route_region(shape, root, entry, exit_, over)
                    assert (stitches[0].cell, stitches[0].start) == (root, entry)
                    assert (stitches[-1].cell, stitches[-1].end) == (root, exit_)
                    assert_perfect(stitches, shape)
                    assert as_items(stitches) == reference_route_region(shape, root, entry, exit_, over, [])
                    count += 1
    assert count == 8 * sum(len(s) for s in polyominoes(6))


def test_single_cell_is_the_base_case():
    for over in Diagonal:
        for entry, exit_ in itertools.product(under_corners(over), over_corners(over)):
            stitches = route_region({(3, 4)}, (3, 4), entry, exit_, over)
            assert [(s.role, s.start, s.end) for s in stitches] == [
                (UNDER, entry, Corner(3 - entry.value)),
                (OVER, Corner(3 - exit_.value), exit_),
            ]
            assert_perfect(stitches, {(3, 4)})


def test_route_region_on_a_plus_shape():
    """The paper's Figure 3: root with all four neighbours, entered at SW, left at SE: N, E, W, S."""
    plus = {(1, 0), (0, 1), (1, 1), (2, 1), (1, 2)}
    stitches = route_region(plus, (1, 1), SW, SE, Diagonal.BACKSLASH)
    assert [(s.cell, s.role.value, s.start.name, s.end.name) for s in stitches] == [
        ((1, 1), "under", "SW", "NE"),
        ((1, 0), "under", "SW", "NE"),  # N, entered at the root's NW
        ((1, 0), "over", "NW", "SE"),  # ... and left at the root's NE
        ((2, 1), "under", "SW", "NE"),  # E, entered at the root's SE
        ((2, 1), "over", "SE", "NW"),  # ... left at the root's NE
        ((0, 1), "under", "NE", "SW"),  # W, entered at the root's NW
        ((0, 1), "over", "NW", "SE"),  # ... left at the root's SW
        ((1, 2), "under", "NE", "SW"),  # S, entered at the root's SE
        ((1, 2), "over", "SE", "NW"),  # ... left at the root's SW
        ((1, 1), "over", "NW", "SE"),  # unit stitch to NW, then the over-diagonal to SE
    ]
    assert_perfect(stitches, plus)


@pytest.mark.parametrize("name", ["2x2", "L", "U", "ring"])
@pytest.mark.parametrize("over", list(Diagonal))
def test_fixtures_at_the_canonical_root_with_all_four_ports(name, over):
    shapes = {
        "2x2": {(0, 0), (1, 0), (0, 1), (1, 1)},
        "L": {(0, 0), (0, 1), (0, 2), (1, 2), (2, 2)},
        "U": {(0, 0), (2, 0), (0, 1), (2, 1), (0, 2), (1, 2), (2, 2)},
        "ring": {(x, y) for x in range(3) for y in range(3)} - {(1, 1)},
    }
    shape = shapes[name]
    root = min(shape, key=lambda c: (c[1], c[0]))
    for entry, exit_ in itertools.product(under_corners(over), over_corners(over)):
        assert_perfect(route_region(shape, root, entry, exit_, over), shape)


def test_large_and_deep_regions_without_recursion():
    region = {(x, y) for x in range(60) for y in range(60)}
    stitches = route_region(region, (0, 0), NE, NW, Diagonal.BACKSLASH)
    assert len(stitches) == 7200
    assert_perfect(stitches, region)
    # A serpentine path: the depth-first search goes as deep as there are cells.
    snake = {(x, y) for y in range(0, 80, 2) for x in range(50)}
    snake |= {(49 if (y // 2) % 2 == 0 else 0, y) for y in range(1, 79, 2)}
    stitches = route_region(snake, (0, 0), NE, NW, Diagonal.BACKSLASH)
    assert_perfect(stitches, snake)


def test_route_region_rejects_bad_input():
    with pytest.raises(ValueError, match="not 4-connected"):
        route_region({(0, 0), (1, 1)}, (0, 0), NE, NW, Diagonal.BACKSLASH)
    with pytest.raises(ValueError, match="under corner"):
        route_region({(0, 0)}, (0, 0), NW, SE, Diagonal.BACKSLASH)
    with pytest.raises(ValueError, match="under corner"):
        route_region({(0, 0)}, (0, 0), NE, SW, Diagonal.BACKSLASH)
    with pytest.raises(ValueError, match="not in the region"):
        route_region({(0, 0)}, (1, 0), NE, NW, Diagonal.BACKSLASH)


# -- Lemma 2 ------------------------------------------------------------------------------


def test_chain_links_cells_two_apart():
    for over in Diagonal:
        for offset in ((2, 0), (0, 2), (-2, 0), (0, -2), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            b = (5 + offset[0], 5 + offset[1])
            o, u = chain_link((5, 5), b, over)
            assert o in over_corners(over) and u in under_corners(over)
            assert step_kind(o.hole(5, 5), u.hole(*b)) is StepKind.ORTHOGONAL
        assert chain_link((0, 0), (1, 0), over) is None  # neighbours: parity differs
        assert chain_link((0, 0), (3, 0), over) is None  # too far
    # Diagonal neighbours have two unit links; the vertical one is used.
    assert chain_link((0, 0), (1, 1), Diagonal.BACKSLASH) == (SE, SW)  # (1, 1) down to (1, 2), not right to (2, 1)
    assert chain_link((0, 0), (2, 0), Diagonal.BACKSLASH) == (SE, SW)
    assert chain_link((2, 0), (0, 0), Diagonal.BACKSLASH) == (NW, NE)
    assert chain_link((0, 0), (0, 2), Diagonal.BACKSLASH) == (SE, NE)


def _deltas(stitches):
    return [(b.start_hole.x - a.end_hole.x, b.start_hole.y - a.end_hole.y) for a, b in zip(stitches, stitches[1:])]


def _first_two(stitches):
    return [(s.role.value, s.start.name, s.end.name) for s in stitches[:2]]


def test_chain_lemma_backslash_down_right():
    """Enter at SW; under SW-NE; one step left NE-NW; over NW-SE; one step down to the next SW."""
    cells = [(k, k) for k in range(5)]
    stitches = chain_stitches(cells, Diagonal.BACKSLASH)
    assert _first_two(stitches) == [("under", "SW", "NE"), ("over", "NW", "SE")]
    assert _deltas(stitches) == [(-1, 0), (0, 1)] * 4 + [(-1, 0)]
    assert_perfect(stitches, cells)


def test_chain_lemma_backslash_down_left():
    """Enter at NE; under NE-SW; one step right SW-SE; over SE-NW; one step down to the next NE."""
    cells = [(4 - k, k) for k in range(5)]
    stitches = chain_stitches(cells, Diagonal.BACKSLASH)
    assert _first_two(stitches) == [("under", "NE", "SW"), ("over", "SE", "NW")]
    assert _deltas(stitches) == [(1, 0), (0, 1)] * 4 + [(1, 0)]
    assert_perfect(stitches, cells)


def test_slash_chains_are_mirrored():
    down_right = chain_stitches([(k, k) for k in range(5)], Diagonal.SLASH)  # mirror of backslash down-left
    assert _first_two(down_right) == [("under", "NW", "SE"), ("over", "SW", "NE")]
    assert _deltas(down_right) == [(-1, 0), (0, 1)] * 4 + [(-1, 0)]
    down_left = chain_stitches([(4 - k, k) for k in range(5)], Diagonal.SLASH)  # mirror of down-right
    assert _first_two(down_left) == [("under", "SE", "NW"), ("over", "NE", "SW")]
    assert _deltas(down_left) == [(1, 0), (0, 1)] * 4 + [(1, 0)]


@pytest.mark.parametrize("over", list(Diagonal))
@pytest.mark.parametrize("step", [(1, 1), (-1, 1), (1, -1), (-1, -1), (2, 0), (-2, 0), (0, 2), (0, -2)])
@pytest.mark.parametrize("alt_first, alt_last", list(itertools.product([False, True], repeat=2)))
def test_chains_in_every_direction_and_variant(over, step, alt_first, alt_last):
    cells = [(10 + k * step[0], 10 + k * step[1]) for k in range(5)]
    stitches = chain_stitches(cells, over, alt_first=alt_first, alt_last=alt_last)
    assert_perfect(stitches, cells)
    assert [s.cell for s in stitches] == [c for c in cells for _ in range(2)]  # X by X


def test_horizontal_gap_2_chain_of_two():
    stitches = chain_stitches([(1, 1), (3, 1)], Diagonal.BACKSLASH)
    assert [(s.cell, s.start_hole, s.end_hole) for s in stitches] == [
        ((1, 1), Hole(1, 2), Hole(2, 1)),
        ((1, 1), Hole(1, 1), Hole(2, 2)),
        ((3, 1), Hole(3, 2), Hole(4, 1)),  # one step right, along the bottom of the blank cell (2, 1)
        ((3, 1), Hole(3, 1), Hole(4, 2)),
    ]


def test_chain_rejects_bad_input():
    with pytest.raises(ValueError, match="at least two"):
        chain_stitches([(0, 0)], Diagonal.BACKSLASH)
    with pytest.raises(ValueError, match="cannot be linked"):
        chain_stitches([(0, 0), (1, 0)], Diagonal.BACKSLASH)


# -- stitches to thread items ---------------------------------------------------------------


def test_strict_construction_failure_is_an_error_and_chains_fall_back_with_a_warning():
    grid = TravelGrid(10, 10, RouteSettings(), set())
    far = [Stitch((0, 0), UNDER, NE, SW), Stitch((0, 0), OVER, NW, SE), Stitch((4, 4), UNDER, NE, SW)]
    with pytest.raises(RoutingError) as info:
        stitch_items(far, "red", Diagonal.BACKSLASH, grid, "block x", strict=True)
    assert info.value.code == "perfect_construction_failed"
    items, diagnostics = stitch_items(far, "red", Diagonal.BACKSLASH, grid, "block x", strict=False)
    assert [d.code for d in diagnostics] == ["perfect_fallback"]
    assert diagnostics[0].severity is Severity.WARNING
    assert items[3].p1 == Hole(1, 1) and items[3].p2 == Hole(5, 4)
    near = far[:2] + [Stitch((1, 0), UNDER, SW, NE)]  # SE (1, 1) to SW of (1, 0) is (1, 1): zero length
    with pytest.raises(RoutingError) as info:
        stitch_items(near, "red", Diagonal.BACKSLASH, grid, "block y", strict=True)
    assert info.value.code == "perfect_construction_failed"
