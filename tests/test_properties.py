"""Property-based tests. Hypothesis runs derandomised (see conftest.py): the examples are fixed."""

import itertools

from hypothesis import example, given
from hypothesis import strategies as st

from stitchroute.core import serialization
from stitchroute.core.determinism import pick_best, port_key
from stitchroute.core.errors import ModelError
from stitchroute.core.geometry import Corner, Diagonal, Hole, HolePair, StepKind, step_kind
from stitchroute.core.invariants import IssueCode, validate_route
from stitchroute.core.model import Ornament, OrnamentKind, Project, RouteSettings, SegmentRole
from stitchroute.routing import route_project
from stitchroute.routing.compile import check_compiled, compile_route
from support import BLUE, GOLD, RED, connect, move, thread

DIAG, ORTHO = OrnamentKind.DIAGONAL, OrnamentKind.ORTHOGONAL
WIDTH, HEIGHT = 5, 4
MAX_CELLS = 10

holes = st.builds(Hole, st.integers(-6, 6), st.integers(-6, 6))
offsets = st.tuples(st.integers(-3, 3), st.integers(-3, 3))
cell_lists = st.lists(
    st.tuples(st.integers(0, WIDTH - 1), st.integers(0, HEIGHT - 1), st.integers(0, 2)),
    min_size=1,
    max_size=MAX_CELLS,
    unique_by=lambda c: (c[0], c[1]),
)
priorities = st.lists(st.integers(0, 50), min_size=2 * MAX_CELLS, max_size=2 * MAX_CELLS)


def project_with(cells, over=Diagonal.BACKSLASH) -> Project:
    project = Project(WIDTH, HEIGHT, colours=[RED, BLUE, GOLD], route_settings=RouteSettings(over_diagonal=over))
    for x, y, c in cells:
        project.set_cell(x, y, project.colours[c].id)
    return project


# -- geometry ------------------------------------------------------------------


@given(a=holes, b=holes)
@example(a=Hole(0, 0), b=Hole(1, 1))
@example(a=Hole(1, 0), b=Hole(0, 1))
@example(a=Hole(3, 2), b=Hole(3, 2))
def test_hole_pairs_are_undirected_and_canonical(a, b):
    if a == b:
        return
    pair = HolePair(a, b)
    assert pair == HolePair(b, a)
    assert pair.a < pair.b
    assert {pair.a, pair.b} == {a, b}


@given(x=st.integers(-20, 20), y=st.integers(-20, 20), diagonal=st.sampled_from(Diagonal))
@example(x=0, y=0, diagonal=Diagonal.SLASH)
@example(x=0, y=0, diagonal=Diagonal.BACKSLASH)
def test_cell_diagonals_round_trip(x, y, diagonal):
    pair = diagonal.hole_pair(x, y)
    assert pair.diagonal_cell() == ((x, y), diagonal)
    assert {pair.a, pair.b} == {corner.hole(x, y) for corner in diagonal.corners}
    assert diagonal.other.hole_pair(x, y) != pair


# -- ornaments --------------------------------------------------------------------


@given(origin=holes, offset=offsets, kind=st.sampled_from(OrnamentKind))
@example(origin=Hole(0, 0), offset=(1, 1), kind=DIAG)
@example(origin=Hole(0, 0), offset=(-1, 1), kind=DIAG)
@example(origin=Hole(0, 0), offset=(1, 0), kind=ORTHO)
@example(origin=Hole(0, 0), offset=(0, -1), kind=ORTHO)
@example(origin=Hole(0, 0), offset=(2, 2), kind=DIAG)  # two-cell diagonal
@example(origin=Hole(0, 0), offset=(2, 0), kind=ORTHO)  # two-cell orthogonal
@example(origin=Hole(0, 0), offset=(0, 0), kind=ORTHO)
@example(origin=Hole(0, 0), offset=(1, 0), kind=DIAG)  # stated kind does not match
def test_ornament_accepted_iff_one_step_of_its_stated_kind(origin, offset, kind):
    dx, dy = offset
    one_step = {ORTHO: abs(dx) + abs(dy) == 1, DIAG: abs(dx) == abs(dy) == 1}[kind]
    try:
        Ornament("o", kind, "red", origin, origin.offset(dx, dy))
    except ModelError:
        accepted = False
    else:
        accepted = True
    assert accepted == one_step


ornament_specs = st.lists(
    st.tuples(st.integers(0, WIDTH), st.integers(0, HEIGHT), st.integers(-1, 1), st.integers(-1, 1), st.integers(0, 2)),
    max_size=8,
)


def add_ornaments(project: Project, specs) -> None:
    """Add every ornament the model accepts; conflicting ones are refused and skipped."""
    for i, (x, y, dx, dy, c) in enumerate(specs):
        if (dx, dy) == (0, 0):
            continue
        kind = DIAG if dx and dy else ORTHO
        try:
            project.add_ornament(Ornament(f"o{i}", kind, project.colours[c].id, Hole(x, y), Hole(x + dx, y + dy)))
        except ModelError:
            pass


@given(cells=cell_lists, specs=ornament_specs)
@example(cells=[(1, 1, 0)], specs=[(1, 1, 1, 1, 1)])  # diagonal ornament on a cross cell
@example(cells=[(0, 0, 0)], specs=[(3, 3, 1, 1, 1), (4, 3, -1, 1, 2)])  # two diagonals in one cell
@example(cells=[(0, 0, 0)], specs=[(1, 0, 1, 0, 1), (2, 0, -1, 0, 2)])  # same holes, other colour
def test_ornament_conflict_rules_hold(cells, specs):
    project = project_with(cells)
    add_ornaments(project, specs)
    diagonal_cells = [o.diagonal_cell()[0] for o in project.ornaments if o.kind is DIAG]
    assert len(diagonal_cells) == len(set(diagonal_cells))  # at most one diagonal ornament per cell
    assert not set(diagonal_cells) & {c.position for c in project.cells}
    assert len({o.holes for o in project.ornaments}) == len(project.ornaments)
    assert all(project.contains_hole(o.p1) and project.contains_hole(o.p2) for o in project.ornaments)


# -- serialization -----------------------------------------------------------------


@given(cells=cell_lists, specs=ornament_specs, fabric=st.integers(1, 40), over=st.sampled_from(Diagonal))
@example(cells=[(0, 0, 0)], specs=[], fabric=14, over=Diagonal.BACKSLASH)
def test_serialization_round_trip(cells, specs, fabric, over):
    project = project_with(cells, over)
    project.fabric_count = fabric
    add_ornaments(project, specs)
    text = serialization.dumps(project)
    loaded = serialization.loads(text)
    assert loaded == project
    assert serialization.dumps(loaded) == text


# -- under before over, in any route order ---------------------------------------------


@given(cells=cell_lists, order=priorities, over=st.sampled_from(Diagonal))
@example(cells=[(0, 0, 0)], order=[0, 1] + [0] * 18, over=Diagonal.BACKSLASH)  # under first: valid
@example(cells=[(0, 0, 0)], order=[1, 0] + [0] * 18, over=Diagonal.BACKSLASH)  # over first
@example(cells=[(0, 0, 0)], order=[1, 0] + [0] * 18, over=Diagonal.SLASH)
@example(cells=[(0, 0, 0), (1, 0, 0), (0, 1, 1)], order=[5, 4, 0, 1, 3, 2] + [0] * 14, over=Diagonal.BACKSLASH)
def test_over_before_under_is_reported_exactly_where_it_happens(cells, order, over):
    project = project_with(cells, over)
    segments = project.segments()
    ranked_segments = [s for _, s in sorted(zip(order, range(len(segments))), key=lambda e: e)]
    ordered = [segments[i] for i in ranked_segments]
    threads = []
    for colour in project.colours:
        mine = [s for s in ordered if s.colour_id == colour.id]
        if mine:
            threads.append(connect(colour.id, mine))
    route = compile_route(threads)

    position = {s.holes: i for i, s in enumerate(s for t in threads for s in t.segments)}
    expected = sorted(
        cell.position
        for cell in project.cells
        if position[cell.diagonal(over)] < position[cell.diagonal(over.other)]
    )
    issues = validate_route(project, route)
    assert {i.code for i in issues} <= {IssueCode.OVER_BEFORE_UNDER}
    assert sorted(i.cell for i in issues) == expected
    roles = [s.role for t in route.threads for s in t.segments]
    assert roles.count(SegmentRole.UNDER) == roles.count(SegmentRole.OVER) == len(project.cells)


# -- alternating Thread.items ---------------------------------------------------------


@given(shape=st.lists(st.booleans(), min_size=1, max_size=12))
@example(shape=[True])
@example(shape=[True, False, True])
@example(shape=[True, True])
@example(shape=[False, False])
@example(shape=[False, True, False])
def test_alternation_issues_match_the_item_shape(shape):
    project = Project(12, 1, colours=[RED])
    for x in range(12):
        project.add_ornament(Ornament(f"o{x}", ORTHO, "red", Hole(x, 0), Hole(x + 1, 0)))
    segments = iter(project.segments())
    items = [next(segments) if is_segment else move(Hole(0, 1), Hole(1, 1)) for is_segment in shape]
    issues = validate_route(project, compile_route([thread("red", items)]), require_complete=False)
    found = [i.code for i in issues]
    adjacent_same = sum(a == b for a, b in itertools.pairwise(shape))
    assert found.count(IssueCode.ITEMS_NOT_ALTERNATING) == adjacent_same
    bad_ends = (not shape[0]) + (len(shape) > 1 and not shape[-1])
    assert found.count(IssueCode.THREAD_ENDPOINT_NOT_SEGMENT) == bad_ends


# -- tie-breaking ----------------------------------------------------------------------

PORTS = [((x, y), corner) for y in range(2) for x in range(2) for corner in Corner]


@given(order=st.permutations(PORTS))
@example(order=PORTS)
@example(order=list(reversed(PORTS)))
def test_tie_break_ignores_input_order(order):
    best = pick_best(order, cost=lambda p: abs(p[0][0] - 1) + p[0][1], key=lambda p: port_key(*p))
    assert best == ((1, 0), Corner.NW)


# -- routing ---------------------------------------------------------------------------

GROW = st.lists(st.tuples(st.integers(0, 63), st.integers(0, 3)), max_size=24)
RING = [(0, 0), (1, 0), (2, 1), (3, 1), (4, 2), (5, 2), (6, 3)]  # grows the 3x3 ring from (1, 1)


def grow_region(steps, size=8):
    """A 4-connected region: each step adds a 4-neighbour of an existing cell, clamped to the grid."""
    cells = [(1, 1)]
    for index, direction in steps:
        x, y = cells[index % len(cells)]
        dx, dy = ((1, 0), (0, 1), (-1, 0), (0, -1))[direction]
        cell = (min(max(x + dx, 0), size - 1), min(max(y + dy, 0), size - 1))
        if cell not in cells:
            cells.append(cell)
    return cells


@given(steps=GROW, over=st.sampled_from(list(Diagonal)))
@example(steps=[], over=Diagonal.BACKSLASH)
@example(steps=RING, over=Diagonal.BACKSLASH)
@example(steps=RING, over=Diagonal.SLASH)
def test_every_4_connected_region_routes_perfectly(steps, over):
    cells = grow_region(steps)
    project = Project(8, 8, colours=[RED], route_settings=RouteSettings(over_diagonal=over))
    for x, y in cells:
        project.set_cell(x, y, "red")
    route = route_project(project)
    assert validate_route(project, route) == () and check_compiled(route) == ()
    assert len(route.threads) == 1 and route.diagnostics == ()  # never a perfect_fallback
    moves = route.threads[0].backside_moves
    assert all(m.length == 1 and step_kind(m.p1, m.p2) is StepKind.ORTHOGONAL for m in moves)
    first, last = route.threads[0].items[0], route.threads[0].items[-1]
    assert (first.cell[0] + first.cell[1]) % 2 == (last.cell[0] + last.cell[1]) % 2  # Theorem 6
