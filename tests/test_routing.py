"""The single-colour routing engine: blocks, sequencing, threads, ornaments and the compiled route."""

import itertools

import pytest

from stitchroute.core.errors import RoutingError
from stitchroute.core.geometry import Diagonal, Hole, StepKind, step_kind
from stitchroute.core.invariants import validate_route
from stitchroute.core.model import Ornament, OrnamentKind, Project, RouteSettings, SegmentKind, SegmentRole
from stitchroute.core.route import BacksideMove, NeedleStepKind, Severity, StepFlag
from stitchroute.core.serialization import dumps_route
from stitchroute.routing import perfect, route_project
from stitchroute.routing.blocks import BlockKind, block_items, block_ports, decompose
from stitchroute.routing.compile import check_compiled
from stitchroute.routing.travel import TravelGrid
from support import BLUE, RED
from test_perfect import polyominoes

DIAG, ORTHO = OrnamentKind.DIAGONAL, OrnamentKind.ORTHOGONAL

FIXTURES = {
    "single": {(1, 1)},
    "2x2": {(1, 1), (2, 1), (1, 2), (2, 2)},
    "L": {(1, 1), (1, 2), (1, 3), (2, 3), (3, 3)},
    "U": {(1, 1), (3, 1), (1, 2), (3, 2), (1, 3), (2, 3), (3, 3)},
    "ring": {(x, y) for x in range(1, 4) for y in range(1, 4)} - {(2, 2)},
}


def project(cells, ornaments=(), *, width=12, height=12, **settings) -> Project:
    p = Project(width, height, colours=[RED], route_settings=RouteSettings(**settings))
    for x, y in cells:
        p.set_cell(x, y, "red")
    for o in ornaments:
        p.add_ornament(o)
    return p


def moves(route):
    return [i for t in route.threads for i in t.items if isinstance(i, BacksideMove)]


def segments(route):
    return [s for t in route.threads for s in t.items if not isinstance(s, BacksideMove)]


def is_unit(move: BacksideMove) -> bool:
    return move.length == 1 and step_kind(move.p1, move.p2) is StepKind.ORTHOGONAL


def assert_valid(p, route):
    assert validate_route(p, route) == ()
    assert check_compiled(route) == ()


def assert_perfect_route(p, route):
    """One thread, every backside move one orthogonal unit step, under before over, nothing reported."""
    assert_valid(p, route)
    assert len(route.threads) == 1
    assert all(is_unit(m) for m in moves(route))
    assert not any(m.diagonal for m in moves(route))
    assert route.diagnostics == ()
    crosses = [s for s in segments(route) if s.cell is not None]
    order = [(s.cell, s.role) for s in crosses]
    for cell in {s.cell for s in crosses}:
        assert order.index((cell, SegmentRole.UNDER)) < order.index((cell, SegmentRole.OVER))
    # Theorem 6: the first and last stitch of a perfect stitching have the same parity.
    assert perfect.parity(crosses[0].cell) == perfect.parity(crosses[-1].cell)


# -- 4-connected regions -------------------------------------------------------------


def test_single_cross():
    p = project({(1, 1)})
    route = route_project(p)
    assert_perfect_route(p, route)
    (t,) = route.threads
    under, move, over = t.items
    assert (under.role, under.p1, under.p2) == (SegmentRole.UNDER, Hole(2, 1), Hole(1, 2))  # NE, first in (y, x)
    assert (move.p1, move.p2, move.cost) == (Hole(1, 2), Hole(2, 2), 1)
    assert (over.role, over.p1, over.p2) == (SegmentRole.OVER, Hole(2, 2), Hole(1, 1))  # ends at NW
    assert [s.kind for s in route.steps] == [
        NeedleStepKind.THREAD_START,
        NeedleStepKind.FRONT_STITCH,
        NeedleStepKind.TRAVEL,
        NeedleStepKind.FRONT_STITCH,
        NeedleStepKind.THREAD_END,
    ]


@pytest.mark.parametrize("name", sorted(FIXTURES))
@pytest.mark.parametrize("over", list(Diagonal))
def test_fixtures_are_perfect(name, over):
    p = project(FIXTURES[name], over_diagonal=over)
    route = route_project(p)
    assert_perfect_route(p, route)
    root = min(FIXTURES[name], key=lambda c: (c[1], c[0]))
    first, last = segments(route)[0], segments(route)[-1]
    assert first.cell == last.cell == root  # entered and left at the canonical root


@pytest.mark.parametrize("name", sorted(FIXTURES))
@pytest.mark.parametrize("over", list(Diagonal))
def test_all_four_ports_at_the_canonical_root(name, over):
    p = project(FIXTURES[name], over_diagonal=over)
    (block,), _ = decompose(p, "red")
    assert block.kind is (BlockKind.SINGLE if name == "single" else BlockKind.SOLID)
    root = block.cells[0]
    assert root == min(FIXTURES[name], key=lambda c: (c[1], c[0]))
    ports = block_ports(block, over)
    grid = TravelGrid.for_project(p)
    pairs = [(e, x) for e in ports.entries for x in e.exits]
    assert {(e.hole, x) for e, x in pairs} == {
        (u.hole(*root), o.hole(*root))
        for u, o in itertools.product(perfect.under_corners(over), perfect.over_corners(over))
    }
    for entry, exit_ in pairs:
        items, diagnostics = block_items(ports, entry, exit_, grid)
        assert diagnostics == []
        assert (items[0].cell, items[0].p1) == (root, entry.hole)
        assert (items[-1].cell, items[-1].p2) == (root, exit_)
        assert all(is_unit(m) for m in items if isinstance(m, BacksideMove))


@pytest.mark.parametrize("over", list(Diagonal))
def test_perfect_fallback_never_fires_for_4_connected_regions(over):
    for shape in polyominoes(5):
        p = project({(x + 1, y + 1) for x, y in shape}, over_diagonal=over)
        route = route_project(p)
        assert_perfect_route(p, route)
        assert "perfect_fallback" not in {d.code for d in route.diagnostics}


def test_a_broken_region_construction_is_an_error_not_a_fallback(monkeypatch):
    original = perfect.route_region

    def broken(*args, **kwargs):
        s = original(*args, **kwargs)
        return [s[0], s[-1], *s[1:-1]]  # the root's over-diagonal too early: two over corners are never one step apart

    monkeypatch.setattr(perfect, "route_region", broken)
    with pytest.raises(RoutingError) as info:
        route_project(project(FIXTURES["2x2"]))
    assert info.value.code == "perfect_construction_failed"


# -- chains --------------------------------------------------------------------


@pytest.mark.parametrize("over", list(Diagonal))
@pytest.mark.parametrize(
    "cells, kind",
    [
        ([(1 + k, 1 + k) for k in range(5)], "chain-dr-1-1"),
        ([(5 - k, 1 + k) for k in range(5)], "chain-dl-5-1"),
    ],
)
def test_diagonal_chains_of_five_go_cross_by_cross(over, cells, kind):
    p = project(cells, over_diagonal=over)
    (block,), _ = decompose(p, "red")
    assert block.id == kind
    route = route_project(p)
    assert_perfect_route(p, route)
    stitched = [s.cell for s in segments(route)]
    assert stitched[0::2] == stitched[1::2]  # X by X: each cross finished before the next starts
    assert sorted(stitched[0::2]) == sorted(cells)


@pytest.mark.parametrize("over", list(Diagonal))
@pytest.mark.parametrize("cells, kind", [([(1, 1), (3, 1)], "chain-h-1-1"), ([(1, 1), (1, 3)], "chain-v-1-1")])
def test_gap_2_chain_of_two_pays_the_empty_cell_penalty_on_its_link(over, cells, kind):
    p = project(cells, over_diagonal=over, empty_cell_penalty=3)
    (block,), _ = decompose(p, "red")
    assert block.id == kind
    route = route_project(p)
    assert_perfect_route(p, route)
    costs = sorted(m.cost for m in moves(route))
    assert costs == [1, 1, 1 + 3]  # the link runs along the blank cell between the two crosses
    link = next(m for m in moves(route) if m.cost == 4)
    assert link.step_costs == (4,)
    assert route.threads[0].cost_breakdown.empty_cell_penalty == 3


def test_a_broken_chain_link_falls_back_with_a_warning(monkeypatch):
    def bad_link(a, b, over):
        return perfect.over_corners(over)[0], perfect.under_corners(over)[0]  # never one step for these cells

    monkeypatch.setattr(perfect, "chain_link", bad_link)
    p = project([(1, 1), (2, 2), (3, 3)])
    route = route_project(p)
    assert_valid(p, route)
    assert [(d.severity, d.code) for d in route.diagnostics] == [(Severity.WARNING, "perfect_fallback")]
    assert "2 move(s)" in route.diagnostics[0].message
    assert sum(not is_unit(m) for m in moves(route)) == 2


# -- between blocks ------------------------------------------------------------------


def test_mixed_connectivity_uses_a_unit_port():
    """A down-right chain ends at SE (3, 3), one step from the 2x2 block's root under corner."""
    cells = [(0, 0), (1, 1), (2, 2), (3, 3), (4, 3), (3, 4), (4, 4)]
    p = project(cells)
    kinds = [b.id for b in decompose(p, "red")[0]]
    assert kinds == ["chain-dr-0-0", "solid-3-3"]
    route = route_project(p)
    assert_perfect_route(p, route)


def test_roots_of_different_parity_join_by_weighted_travel():
    """Unit moves between blocks need roots of one parity; otherwise travel, with no fallback.

    The second block is the first translated by (2, 1), so symmetry fixes both
    blocks' ports (canonical entry and exit, copied); the join is still travel.
    """
    p = project([(0, 0), (1, 0), (2, 1), (3, 1)])
    assert [b.id for b in decompose(p, "red")[0]] == ["solid-0-0", "solid-2-1"]
    route = route_project(p)
    assert_valid(p, route)
    assert len(route.threads) == 1 and [d.code for d in route.diagnostics] == ["symmetry_copied"]
    joins = [m for m in moves(route) if not is_unit(m)]
    assert [(m.p1, m.p2, m.length, m.cost) for m in joins] == [(Hole(2, 1), Hole(1, 0), 2, 3)]


def test_roots_of_different_parity_without_symmetry():
    """The same join with free ports: a third cell breaks the translation."""
    p = project([(0, 0), (1, 0), (2, 1), (3, 1), (3, 2)])
    route = route_project(p)
    assert_valid(p, route)
    assert len(route.threads) == 1 and route.diagnostics == ()
    joins = [m for m in moves(route) if not is_unit(m)]
    assert [(m.p1, m.p2, m.length, m.cost) for m in joins] == [(Hole(1, 1), Hole(3, 1), 2, 3)]


def _two_blocks(**settings):
    """A single cross and a domino: no two blocks are images of each other, so all ports stay free.

    (Two single crosses would not do: any two are related by a translation or
    a half turn, and symmetry then fixes their ports.)
    """
    return project([(1, 1), (6, 4), (7, 4)], **settings)


def test_thread_breaks_only_when_travel_costs_strictly_more():
    join = max(moves(route_project(_two_blocks(thread_break_cost=100))), key=lambda m: m.cost)
    assert (join.p1, join.p2, join.cost) == (Hole(2, 2), Hole(7, 4), 19)

    p = _two_blocks(thread_break_cost=19)
    route = route_project(p)
    assert_valid(p, route)
    assert len(route.threads) == 1 and route.diagnostics == ()  # equal cost: the thread continues

    p = _two_blocks(thread_break_cost=18)
    route = route_project(p)
    assert_valid(p, route)
    assert len(route.threads) == 2
    assert [(d.severity, d.code) for d in route.diagnostics] == [(Severity.INFO, "thread_break")]
    assert "more than thread_break_cost (18)" in route.diagnostics[0].message
    starts = [s for s in route.steps if s.kind is NeedleStepKind.THREAD_START]
    assert [s.flags for s in starts] == [(), (StepFlag.THREAD_BREAK,)]


def test_threads_follow_each_other_nearest_first():
    """Six dominoes too far apart to join, three down the left and three down the right (amendment 8).

    In row-major order they alternate between the columns; the threads go down
    one column and up the other instead, each starting at the domino nearest to
    where the last thread ended. Every gap is a thread break, so the order
    changes no cost.
    """
    cells = [(x + dx, y) for x in (0, 20) for y in (0, 7, 14) for dx in (0, 1)]
    p = project(cells, width=22, height=16)
    route = route_project(p)
    assert_valid(p, route)
    starts = [next(i.cell for i in t.items if not isinstance(i, BacksideMove)) for t in route.threads]
    assert [(x < 10, y) for x, y in starts] == [(True, 0), (True, 7), (True, 14), (False, 14), (False, 7), (False, 0)]
    assert len([d for d in route.diagnostics if d.code == "thread_break"]) == 5


def test_a_thread_left_over_moves_to_where_it_fits():
    """Four dominoes down the left and one top right, every gap a thread break (amendment 9).

    Nearest first goes down the column from the top-left domino and leaves the top-right one to the end, with a
    long jump back up. Moved, it comes second: out to it and back costs less than that jump.
    """
    cells = [(x + dx, y) for x, y in [(0, 0), (0, 7), (0, 14), (0, 21), (12, 0)] for dx in (0, 1)]
    p = project(cells, width=16, height=24)
    route = route_project(p)
    assert_valid(p, route)
    starts = [next(i.cell for i in t.items if not isinstance(i, BacksideMove)) for t in route.threads]
    assert starts == [(0, 0), (12, 0), (0, 7), (0, 14), (0, 21)]


def test_thread_breaks_when_travel_is_longer_than_max_travel_length():
    join = max(moves(route_project(_two_blocks(thread_break_cost=100))), key=lambda m: m.length)
    p = _two_blocks(thread_break_cost=100, max_travel_length=join.length)
    assert len(route_project(p).threads) == 1
    p = _two_blocks(thread_break_cost=100, max_travel_length=join.length - 1)
    route = route_project(p)
    assert_valid(p, route)
    assert len(route.threads) == 2
    assert "longer than max_travel_length" in route.diagnostics[0].message


# -- ornaments -------------------------------------------------------------------


def test_ornament_is_worked_from_the_end_one_orthogonal_step_away():
    p = project(FIXTURES["2x2"], [Ornament("a", ORTHO, "red", Hole(0, 0), Hole(0, 1))])
    route = route_project(p)
    assert_valid(p, route)
    (t,) = route.threads
    *_, last_cross, join, ornament = t.items
    assert last_cross.p2 == Hole(1, 1)  # the block's default exit, NW of the root
    assert (join.p1, join.p2, join.length) == (Hole(1, 1), Hole(0, 1), 1)
    assert (ornament.p1, ornament.p2) == (Hole(0, 1), Hole(0, 0))  # worked in the other direction


def test_far_ornament_starts_a_new_thread():
    p = project(FIXTURES["2x2"], [Ornament("f", ORTHO, "red", Hole(28, 0), Hole(29, 0))], width=30)
    route = route_project(p)
    assert_valid(p, route)
    assert [len(t.items) for t in route.threads][1:] == [1]
    assert [d.code for d in route.diagnostics] == ["thread_break"]


def test_ornaments_only():
    p = project((), [Ornament("a", ORTHO, "red", Hole(1, 1), Hole(2, 1)), Ornament("b", DIAG, "red", Hole(2, 2), Hole(3, 3))])
    route = route_project(p)
    assert_valid(p, route)
    assert len(route.threads) == 1 and len(moves(route)) == 1


# -- the compiled route ------------------------------------------------------------------


def test_compile_flags():
    cells = [(1, 1), (2, 1), (1, 2), (2, 2), (8, 6)]
    p = project(cells, [Ornament("a", ORTHO, "red", Hole(0, 0), Hole(0, 1))], thread_break_cost=40)
    route = route_project(p)
    assert_valid(p, route)
    for step in route.steps:
        if step.kind is NeedleStepKind.TRAVEL:
            assert (StepFlag.DIAGONAL_BACKSIDE in step.flags) == (step_kind(step.p1, step.p2) is StepKind.DIAGONAL)
        if step.kind is NeedleStepKind.FRONT_STITCH:
            assert step.flags == ((StepFlag.ORNAMENT,) if step.segment_ref.kind is SegmentKind.ORNAMENT else ())
        assert list(step.flags) == sorted(set(step.flags), key=lambda f: f.value)
    long_moves = [m for m in moves(route) if m.length > 1]
    assert long_moves
    long_steps = [s for s in route.steps if StepFlag.LONG_JUMP in s.flags]
    assert len(long_steps) == sum(m.length for m in long_moves)


def test_step_count_is_segments_plus_travel_units_plus_starts_and_ends():
    """Acceptance test 10."""
    cells = [(1, 1), (2, 1), (1, 2), (2, 2), (5, 2), (0, 9), (2, 9)]
    ornaments = [Ornament("a", ORTHO, "red", Hole(0, 0), Hole(0, 1)), Ornament("f", DIAG, "red", Hole(11, 0), Hole(12, 1))]
    p = project(cells, ornaments, thread_break_cost=20)
    route = route_project(p)
    assert_valid(p, route)
    assert len(route.threads) > 1 and any(m.length > 1 for m in moves(route))
    expected = len(segments(route)) + sum(m.length for m in moves(route)) + 2 * len(route.threads)
    assert len(route.steps) == expected
    assert sum(s.cost for s in route.steps) == sum(t.cost_breakdown.total for t in route.threads)


def test_unused_palette_colours_do_not_count():
    p = Project(6, 6, colours=[RED, BLUE])
    p.set_cell(0, 0, "blue")
    assert len(route_project(p).threads) == 1


def test_empty_project():
    route = route_project(project(()))
    assert route.threads == () and route.steps == ()
    assert [(d.severity, d.code) for d in route.diagnostics] == [(Severity.INFO, "nothing_to_route")]


def test_decomposition():
    cells = [(0, 0), (1, 0), (4, 0), (5, 1), (6, 2), (10, 0), (9, 1), (0, 4), (2, 4), (11, 6), (11, 8), (7, 7)]
    p = project(cells, [Ornament("x", ORTHO, "red", Hole(3, 3), Hole(3, 4))])
    blocks, ornaments = decompose(p, "red")
    assert [b.id for b in blocks] == [
        "solid-0-0",
        "chain-dr-4-0",
        "chain-dl-10-0",
        "chain-h-0-4",
        "chain-v-11-6",
        "single-7-7",
    ]
    assert [b.id for b in ornaments] == ["ornament-x"]


def test_route_is_independent_of_input_order():
    cells = [(0, 0), (1, 0), (4, 0), (5, 1), (6, 2), (10, 0), (9, 1), (0, 4), (2, 4), (7, 7)]
    ornaments = [Ornament("x", ORTHO, "red", Hole(3, 3), Hole(3, 4)), Ornament("y", DIAG, "red", Hole(8, 8), Hole(9, 9))]
    a = project(cells, ornaments)
    b = project(reversed(cells), reversed(ornaments))
    assert dumps_route(route_project(a)) == dumps_route(route_project(b))
