"""Open repeats (SPEC amendment 17): a part kept once on the canvas, stretched out to as many copies as wanted,
and routed as an endless band between its end and corner pieces: unit by unit (amendment 18), each unit's end
joined to the next one's start on no other back step, or in periodic lanes out and back.

Every route here is checked against every route invariant and for doubles (each full cross stitched exactly once,
its two diagonals each once), as in ``test_kept_repeats``.
"""

from __future__ import annotations

import dataclasses
import json
from collections import Counter
from pathlib import Path

import pytest
from support import load_fixture_tool

from stitchroute.cli import main
from stitchroute.core import serialization
from stitchroute.core.errors import ModelError
from stitchroute.core.geometry import Hole
from stitchroute.core.invariants import validate_route
from stitchroute.core.model import (
    Colour,
    OpenRepeatRouting,
    Ornament,
    OrnamentKind,
    Project,
    RepeatAxis,
    RepeatKind,
    Stretch,
)
from stitchroute.core.route import BacksideMove, Route, Segment
from stitchroute.core.serialization import dumps_route
from stitchroute.editing import EditSession, crop_box, cropped
from stitchroute.routing import route_project
from stitchroute.routing.chains import chain_options, solve_chain
from stitchroute.routing.compile import check_compiled
from stitchroute.routing.perfect import other_corner
from stitchroute.routing.periodic import BandLanes, PeriodicBand, solve_band
from stitchroute.stretch import AxisMap, stretched, unstretched

ACROSS, DOWN = RepeatAxis.ACROSS, RepeatAxis.DOWN
CLEAN, FLIPPED = RepeatKind.CLEAN, RepeatKind.FLIPPED
UNIT_BY_UNIT, OUT_AND_BACK = OpenRepeatRouting.UNIT_BY_UNIT, OpenRepeatRouting.OUT_AND_BACK
STENCIL_BY_STENCIL = OpenRepeatRouting.STENCIL_BY_STENCIL
FIXTURES = Path(__file__).resolve().parent / "fixtures"
RED = Colour("red", "Red", "#cc0000", "circle")
BLACK = Colour("black", "Black", "#1a1a1a", "square")
GREEN = Colour("green", "Green", "#2a7a2a", "triangle_up")
CHARS = {"R": "red", "K": "black", "G": "green"}


def draw(rows: list[str], *stretches: Stretch) -> Project:
    p = Project(len(rows[0]), len(rows), colours=[RED, BLACK, GREEN])
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in CHARS:
                p.set_cell(x, y, CHARS[ch])
    p.stretches = stretches
    return p


def grid(p: Project) -> list[str]:
    back = {v: k for k, v in CHARS.items()}
    return ["".join(back[c.colour_id] if (c := p.cell_at(x, y)) else "." for x in range(p.width)) for y in range(p.height)]


def assert_every_stitch_once(p: Project, route: Route) -> None:
    fronts = [item for t in route.threads for item in t.items if isinstance(item, Segment)]
    places = Counter((min(s.p1, s.p2), max(s.p1, s.p2)) for s in fronts)
    assert not [k for k, n in places.items() if n > 1], "a front stitch is made twice"
    assert len(fronts) == 2 * len(p.cells) + len(p.ornaments)


def routed(p: Project, copies: dict[RepeatAxis, int] | None = None) -> tuple[Project, Route]:
    # as the app routes it: a pattern with regions has no open repeats, and a stretched copy keeps no regions
    st = unstretched(p) if p.regions else stretched(p, copies=copies)
    route = route_project(st.project, bands=st.bands)
    assert validate_route(st.project, route) == ()
    assert check_compiled(route) == ()
    assert_every_stitch_once(st.project, route)
    return st.project, route


def worked(p: Project, way: OpenRepeatRouting) -> Project:
    """``p``, its open repeats worked ``way``."""
    p.route_settings = p.route_settings.replace(open_repeats=way)
    return p


def summary(route: Route) -> dict:
    return json.loads(dumps_route(route))["summary"]


def longest_move(route: Route) -> int:
    return max((m.length for t in route.threads for m in t.items if isinstance(m, BacksideMove)), default=0)


def threads_of(route: Route) -> Counter:
    return Counter(t.colour_id for t in route.threads)


#: The user's chevron: drawn 3 by 5, repeated flipped from the middle of column 1 to the middle of column 3.
CHEVRON = ["..R", ".R.", "R..", ".R.", "..R"]


def chevron(copies: int = 3) -> Project:
    return draw(CHEVRON, Stretch(ACROSS, FLIPPED, 1, 5, copies))


# -- the model ----------------------------------------------------------------------------------------------


def test_an_open_repeat_is_checked():
    with pytest.raises(ModelError, match="clean repeat starts and ends on grid lines"):
        Stretch(ACROSS, CLEAN, 1, 4)
    with pytest.raises(ModelError, match="from a start to a later end"):
        Stretch(ACROSS, FLIPPED, 4, 4)
    with pytest.raises(ModelError, match="appears 1 to 999 times"):
        Stretch(DOWN, CLEAN, 0, 2, 0)
    s = Stretch(ACROSS, FLIPPED, 1, 5)
    assert (s.copies, s.span, s.period, s.inserted(3)) == (3, 4, 8, 8)
    assert Stretch(ACROSS, CLEAN, 2, 8, 4).inserted(4) == 9


def test_a_project_keeps_one_open_repeat_each_way_and_only_ones_that_fit():
    p = draw(CHEVRON)
    with pytest.raises(ModelError, match="does not fit the 3x5 grid"):
        p.stretches = [Stretch(ACROSS, FLIPPED, 1, 7)]
    with pytest.raises(ModelError, match="at most one open repeat in each direction"):
        p.stretches = [Stretch(ACROSS, FLIPPED, 1, 5), Stretch(ACROSS, CLEAN, 0, 2)]
    with pytest.raises(ModelError, match="600 copies would make the pattern 2399 cells long"):
        p.stretches = [Stretch(ACROSS, FLIPPED, 1, 5, 600)]
    p.stretches = [Stretch(DOWN, CLEAN, 0, 2), Stretch(ACROSS, FLIPPED, 1, 5)]
    assert [s.axis for s in p.stretches] == [ACROSS, DOWN]
    assert p != draw(CHEVRON)  # open repeats are part of the project's content


# -- stretching ---------------------------------------------------------------------------------------------


def test_the_chevron_stretches_to_as_many_copies_as_wanted():
    assert grid(stretched(chevron(1)).project) == CHEVRON
    st = stretched(chevron(3))
    assert grid(st.project) == [
        "..R...R...R",
        ".R.R.R.R.R.",
        "R...R...R..",
        ".R.R.R.R.R.",
        "..R...R...R",
    ]
    assert grid(stretched(chevron(3), copies={ACROSS: 2}).project) == [g[:7] for g in grid(st.project)]
    # The canvas's own cells are shown where they were drawn; the copies add columns 3 to 10.
    assert [st.across.canvas_cell(i) for i in range(11)] == [0, 1, 2] + [None] * 8
    assert [st.across.cell_source(i) for i in range(11)] == [0, 1, 2, 1, 0, 1, 2, 1, 0, 1, 2]
    assert st.canvas_cell(5, 1) is None and st.source_cell(5, 1) == (1, 1) and st.display_cell(2, 4) == (2, 4)


def test_the_axis_map_follows_the_editors_repeats():
    clean = AxisMap(Stretch(ACROSS, CLEAN, 2, 6, 3), 5)  # part: columns 1-2; after it: columns 3-4
    assert clean.size == 9 and clean.added == 8
    assert [clean.cell_source(i) for i in range(9)] == [0, 1, 2, 1, 2, 1, 2, 3, 4]
    assert [clean.is_copy(i) for i in range(9)] == [False] * 3 + [True] * 4 + [False] * 2
    assert [clean.display_cell(i) for i in range(5)] == [0, 1, 2, 7, 8]
    assert clean.band() == (1, 7)
    flipped = AxisMap(Stretch(DOWN, FLIPPED, 2, 6, 2), 4)
    assert [flipped.cell_source(i) for i in range(8)] == [0, 1, 2, 2, 1, 1, 2, 3]
    assert flipped.band() == (1, 7) and flipped.period == 4
    assert AxisMap(None, 4).size == 4 and AxisMap(None, 4).band() is None


def test_the_users_band_stretches_into_the_picture():
    canvas = serialization.load(FIXTURES / "red_black_band.json")
    assert canvas.stretches == (Stretch(ACROSS, FLIPPED, 11, 27, 3),)
    rows = grid(stretched(canvas).project)
    assert len(rows[0]) == 49
    drawn = (FIXTURES / "red_black_band.txt").read_text(encoding="utf-8").split()
    # Every column repeats the one 16 columns before it; the canvas is one period and its first column again.
    assert all(row[x] == row[x % 16] for row in rows for x in range(49))
    assert [row[:17] for row in rows] == drawn
    # Mirrored about the middle of every eighth column, from column 6 (counted from 1).
    assert all(row[5 - d] == row[5 + d] and row[13 - d] == row[13 + d] for row in rows for d in range(6))


def test_ornaments_go_with_their_copies_and_lines_where_copies_meet():
    p = draw(["RRRRR", "R...R"], Stretch(ACROSS, CLEAN, 2, 6, 3))
    p.add_ornament(Ornament("o1", OrnamentKind.ORTHOGONAL, "black", Hole(1, 1), Hole(1, 2)))  # the part's start line
    p.add_ornament(Ornament("o2", OrnamentKind.DIAGONAL, "black", Hole(2, 1), Hole(3, 2)))  # inside the part
    p.add_ornament(Ornament("o3", OrnamentKind.DIAGONAL, "black", Hole(3, 1), Hole(4, 2)))  # after the part
    s = stretched(p).project
    found = {o.id: (o.p1.x, o.p2.x) for o in s.ornaments}
    assert found == {
        "o1": (1, 1), "o1.0": (3, 3), "o1.0.1": (5, 5), "o1.0.2": (7, 7),  # every line where copies meet
        "o2": (2, 3), "o2.1": (4, 5), "o2.2": (6, 7),
        "o3": (7, 8),  # moved on with the end piece
    }
    assert [s.cell_at(x, 1) is not None for x in range(9)] == [True] + [False] * 7 + [True]


def test_a_frame_keeps_its_corners_and_stretches_its_sides():
    rows = [
        "GGGGG",
        "GR.RG",
        "G...G",
        "GR.RG",
        "GGGGG",
    ]
    p = draw(rows, Stretch(ACROSS, CLEAN, 2, 6, 4), Stretch(DOWN, CLEAN, 2, 6, 3))
    st = stretched(p)
    assert (st.project.width, st.project.height) == (11, 9)
    out = grid(st.project)
    assert out[0] == "G" * 11 and out[-1] == "G" * 11
    assert all(row[0] == "G" and row[-1] == "G" for row in out)
    assert out[1] == "GR.R.R.R.RG" and out[2] == "G.........G"
    assert [(b.axis, b.lo, b.hi, b.period, b.cross, b.frame) for b in st.bands] == [
        (ACROSS, 1, 9, 2, ((0, 9),), True),
        (DOWN, 1, 7, 2, ((0, 1), (9, 11)), True),
    ]


def test_cropping_moves_an_open_repeat_and_keeps_its_part_whole():
    p = Project(10, 6, colours=[RED])
    for x in (3, 5, 7):
        p.set_cell(x, 2, "red")
    p.stretches = [Stretch(ACROSS, CLEAN, 6, 10, 4)]  # part: columns 3 and 4, the second blank
    p.stretches = [Stretch(ACROSS, CLEAN, 6, 10, 4)]
    assert crop_box(p, 0, 0, 0, 0) == (3, 2, 5, 1)
    q = cropped(p, *crop_box(p, 0, 0, 0, 0))
    assert q.stretches == (Stretch(ACROSS, CLEAN, 0, 4, 4),)
    p.stretches = [Stretch(ACROSS, CLEAN, 14, 18, 4)]  # part: columns 7 and 8, past the last stitch
    assert crop_box(p, 0, 0, 0, 0) == (3, 2, 6, 1)
    session = EditSession(p)
    assert session.crop(0, 0, 0, 0)
    assert session.project.stretches == (Stretch(ACROSS, CLEAN, 8, 12, 4),)
    session.undo()
    assert session.project.stretches == p.stretches


def test_every_cell_and_line_shown_maps_back_to_what_it_repeats():
    p = draw(["RRRRR", "R...R"], Stretch(ACROSS, CLEAN, 2, 6, 3))
    p.add_ornament(Ornament("o1", OrnamentKind.ORTHOGONAL, "black", Hole(1, 1), Hole(1, 2)))
    p.add_ornament(Ornament("o2", OrnamentKind.DIAGONAL, "black", Hole(2, 1), Hole(3, 2)))
    p.add_ornament(Ornament("o3", OrnamentKind.DIAGONAL, "black", Hole(3, 1), Hole(4, 2)))
    st = stretched(p, bands=False)
    assert st.bands == () and st.across.copy_ranges() == [(3, 7)] and st.down.copy_ranges() == []
    assert st.across.borders() == [2, 6, 10, 14]  # the part's two ends, then where its copies meet
    for y in range(st.project.height):
        for x in range(st.project.width):
            sx, sy = st.source_cell(x, y)
            assert (x, y) in st.shown_at(sx, sy)
            assert st.is_copy(x, y) == (st.canvas_cell(x, y) is None) == (3 <= x < 7)
            shown, drawn = st.project.cell_at(x, y), p.cell_at(sx, sy)
            assert (shown and shown.colour_id) == (drawn and drawn.colour_id)
    for x in range(p.width):
        assert all(st.source_cell(*cell) == (x, 0) for cell in st.shown_at(x, 0))
    back = {o.id: st.source_holes(o.holes) for o in st.project.ornaments}
    assert back["o2.1"] == back["o2.2"] == back["o2"] == p.ornament("o2").holes
    assert back["o3"] == p.ornament("o3").holes  # moved on with the end piece, and back
    end_line = back["o1.0"]  # the start line's twin, along the part's end
    assert (end_line.a, end_line.b) == (Hole(3, 1), Hole(3, 2)) and back["o1.0.1"] == back["o1.0.2"] == end_line


def test_a_line_in_a_mirrored_copy_maps_to_its_mirror_image_in_the_part():
    p = chevron()
    p.add_ornament(Ornament("d", OrnamentKind.DIAGONAL, "black", Hole(0, 1), Hole(1, 2)))  # \ in column 1
    st = stretched(p, bands=False)
    mirrored = next(o for o in st.project.ornaments if o.id == "d.1")
    assert {mirrored.p1, mirrored.p2} == {Hole(4, 2), Hole(5, 1)}  # / in column 5
    assert st.source_holes(mirrored.holes) == p.ornament("d").holes


def test_an_open_repeat_is_one_undo_step_and_the_stitched_view_follows():
    session = EditSession(draw(CHEVRON))
    plain = session.stitched()
    assert plain.project is session.project and session.stitched() is plain  # made again only after a change
    session.set_stretch(ACROSS, Stretch(ACROSS, FLIPPED, 1, 5, 3))
    assert session.undo_label == "Open repeat" and session.stitched().project.width == 11
    session.set_stretch(ACROSS, Stretch(ACROSS, FLIPPED, 1, 5, 5))
    assert session.stitched().project.width == 19
    session.paint([(1, 0)], "red")
    assert grid(session.stitched().project)[0] == ".RRR" * 4 + ".RR"  # columns 1 2 3 2 1 2 3 ...
    session.set_stretch(ACROSS, None)
    assert session.undo_label == "Forget open repeat" and session.stitched().project is session.project
    with pytest.raises(ModelError, match="cannot be kept down"):
        session.set_stretch(DOWN, Stretch(ACROSS, FLIPPED, 1, 5, 3))
    session.undo()
    session.undo()
    assert session.stitched().project.width == 19 and grid(session.stitched().project)[0] == "..R." * 4 + "..R"
    session.undo()
    assert session.project.stretches == (Stretch(ACROSS, FLIPPED, 1, 5, 3),)
    session.undo()
    assert session.project.stretches == () and not session.can_undo


# -- the endless band ---------------------------------------------------------------------------------------


def band_of(rows: list[str], period: int, multiples: tuple[int, ...] = (1,)) -> PeriodicBand:
    """An endless band of ``rows`` repeated every ``period`` columns, solved from the middle of a long window."""
    width = period * 60
    window = Project(width, len(rows), colours=[RED, BLACK, GREEN])
    for y, row in enumerate(rows):
        for x in range(width):
            if row[x % period] in CHARS:
                window.set_cell(x, y, CHARS[row[x % period]])
    return PeriodicBand(ACROSS, period, 0, width, ((0, len(rows)),), window, 30 * period, multiples)


@pytest.mark.parametrize(
    "rows, period, cost, lanes",
    [
        (["..R.", ".R.R", "R...", ".R.R", "..R."], 4, 14, 2),  # diamonds: two zigzags, out and back
        (["RR", "RR"], 2, 8, None),  # a two-row bar
        (["R...", ".R.R", "..R."], 4, 8, 1),  # a zigzag
    ],
)
def test_bands_are_laid_at_the_floor(rows, period, cost, lanes):
    solved = solve_band(band_of(rows, period), "red")
    assert solved is not None and solved.period_cost == cost == 2 * solved.crosses
    assert solved.breaks == 0 and solved.imbalance == 0
    if lanes is not None:
        assert solved.lanes == lanes


def test_a_row_goes_out_on_every_other_cross_and_back_on_the_rest():
    solved = solve_band(band_of(["R"], 1, multiples=(1, 2)), "red")
    assert solved is not None and solved.period == 2 and solved.period_cost == 4
    assert sorted(c.winding for c in solved.cycles) == [-1, 1]
    assert solve_band(band_of(["R"], 1), "red").imbalance == 1  # one period: both lanes the same way


def test_a_colour_without_crosses_in_the_band_has_no_lanes():
    assert solve_band(band_of(["R."], 2), "black") is None


# -- unit by unit ---------------------------------------------------------------------------------------------


def chain_steps(band: PeriodicBand, lanes: BandLanes, turns: range = range(-5, 6)) -> tuple[Counter, list[list]]:
    """Every back step of the endless chains, worked out afresh from their crosses, corners and moves over
    ``turns`` units; and each chain's join in unit 0, as its steps."""
    steps: Counter = Counter()
    joins = []
    for cycle in lanes.cycles:
        m = len(cycle.cells)
        assert [e.shift for e in cycle.edges[:-1]] == [0] * (m - 1) and abs(cycle.edges[-1].shift) == 1
        for k in turns:
            for t, cell in enumerate(cycle.cells):
                x, y = band.shifted(cell, k)
                entry, exit_ = cycle.edges[t - 1].entry, cycle.edges[t].exit
                steps[frozenset((other_corner(entry).hole(x, y), other_corner(exit_).hole(x, y)))] += 1
                edge = cycle.edges[t]
                assert edge.path is not None
                dx, dy = band.shifted((0, 0), k)
                path = [Hole(h.x + dx, h.y + dy) for h in edge.path]
                moved = [frozenset(pair) for pair in zip(path, path[1:])]
                steps.update(moved)
                if t == m - 1 and k == 0:
                    joins.append(moved)
    return steps, joins


SMALL_BANDS = [
    (["..R.", ".R.R", "R...", ".R.R", "..R."], 4),  # diamonds
    (["RR", "RR"], 2),
    (["R...", ".R.R", "..R."], 4),  # a zigzag
    (["R"], 1),
    (["RR"], 2),
    (["R.", ".R"], 2),  # a diagonal
    (["RRR", "R.R", "RRR"], 3),
    (["R", "R"], 1),
]


@pytest.mark.parametrize("rows, period", SMALL_BANDS)
@pytest.mark.parametrize("multiples", [(1,), (1, 2)])
def test_a_units_end_joins_the_next_units_start_on_no_other_back_step(rows, period, multiples):
    band = band_of(rows, period, multiples)
    for lanes in chain_options(band, "red"):
        steps, joins = chain_steps(dataclasses.replace(band, period=lanes.period), lanes)
        assert lanes.chained and lanes.joins_doubled == 0 and lanes.breaks == 0
        for join in joins:
            assert all(steps[s] == 1 for s in join), (rows, join)


def test_the_users_band_joins_on_no_other_back_step():
    canvas = serialization.load(FIXTURES / "red_black_band.json")
    for band in stretched(canvas, copies={ACROSS: 6}).bands:
        for colour in ("red", "black"):
            for lanes in chain_options(band, colour):
                steps, joins = chain_steps(dataclasses.replace(band, period=lanes.period, multiples=(1,)), lanes)
                assert lanes.joins_doubled == 0
                assert all(steps[s] == 1 for join in joins for s in join)


def test_a_join_is_one_row_off_where_it_can_be():
    lanes = solve_chain(band_of(["R.", ".R"], 2), "red")
    assert lanes is not None and lanes.period_cost == 4  # at the floor
    (cycle,) = lanes.cycles
    a, b = cycle.edges[-1].path
    assert a.x == b.x and abs(a.y - b.y) == 1  # one step down or up: the next unit starts one row off
    canvas = serialization.load(FIXTURES / "red_black_band.json")
    (band,) = stretched(canvas, copies={ACROSS: 6}).bands
    for colour in ("black", "red"):  # a unit is 16 cells long: one row off is one step, not one unit (amendment 20)
        (cycle,) = solve_chain(band, colour).cycles
        a, b = cycle.edges[-1].path
        assert a.x == b.x and abs(a.y - b.y) == 1, colour


def test_both_joins_are_offered_and_the_route_keeps_the_cheaper():
    canvas = serialization.load(FIXTURES / "red_black_band.json")
    (band,) = stretched(canvas, copies={ACROSS: 6}).bands
    options = chain_options(band, "red")
    joins = [o.cycles[0].edges[-1].path for o in options if o.period == band.period]
    assert len(joins) == 2 and abs(joins[0][0].y - joins[0][1].y) == 1 and joins[1][0].y == joins[1][1].y
    assert options[0].period_cost == options[1].period_cost  # where a unit joins costs nothing more in the band
    # Routed, the join along the row lays two whole units of red at 3 copies, the join one row off one: the colour
    # keeps the cheaper.
    _, route = routed(canvas, {ACROSS: 3})
    assert summary(route)["backside_cost"] == 716 and len(route.threads) == 2


def test_a_flipped_frame_tries_unit_chains_on_every_side():
    p = worked(draw(["RKKR", "K..K", "K..K", "RKKR"], Stretch(ACROSS, FLIPPED, 3, 5, 3), Stretch(DOWN, FLIPPED, 3, 5, 3)),
               UNIT_BY_UNIT)
    _, route = routed(p)
    black = [t for t in route.threads if t.colour_id == "black"]
    # Stencils on two sides and unit chains on the others cost 81; unit chains on every side 68.
    assert sum(m.cost for t in black for m in t.items if isinstance(m, BacksideMove)) <= 68


def test_a_join_keeps_off_a_back_step_even_when_that_costs_more():
    # One cross a unit: every move is a join. Two steps along the top (cost 3) would lie on the next unit's.
    lanes = solve_chain(band_of(["R"], 1), "red")
    assert lanes is not None and lanes.joins_doubled == 0
    (cycle,) = lanes.cycles
    assert len(cycle.edges[-1].path) == 2 and lanes.period_cost == 6  # one diagonal step instead


def test_chains_go_round_a_frame_clockwise():
    rows = ["GGGGGGG", "G.....G", "G.....G", "G.....G", "G.....G", "G.....G", "GGGGGGG"]
    p = draw(rows, Stretch(ACROSS, CLEAN, 4, 8, 5), Stretch(DOWN, CLEAN, 4, 8, 4))
    across, down = stretched(p).bands
    for band in (across, down):
        lanes = solve_chain(band, "green")
        assert lanes is not None and len(lanes.cycles) == 2  # a strip on either side
        for cycle in lanes.cycles:
            side = band.across(cycle.cells[0])
            # Along the top to the right and the bottom to the left; down the right side and up the left one.
            first_half = side < (band.window.height if band.axis is ACROSS else band.window.width) / 2
            expected = (1 if first_half else -1) if band.axis is ACROSS else (-1 if first_half else 1)
            assert cycle.winding == expected


def test_out_and_back_is_a_route_setting_kept_in_the_project(tmp_path):
    p = worked(chevron(), OUT_AND_BACK)
    path = tmp_path / "chevron.json"
    serialization.save(p, path)
    assert serialization.load(path).route_settings.open_repeats is OUT_AND_BACK
    assert json.loads(path.read_text(encoding="utf-8"))["route_settings"]["open_repeats"] == "out_and_back"


# -- routing ------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("copies", [3, 12])
def test_the_chevron_routes_out_and_back_at_the_floor_with_single_steps(copies):
    p, route = routed(worked(chevron(copies), OUT_AND_BACK))
    s = summary(route)
    assert s["threads"] == 1 and s["backside_cost"] == 2 * len(p.cells) - 1
    assert longest_move(route) == 1
    if copies == 12:
        (note,) = [d.message for d in route.diagnostics if d.code == "open_repeat_lanes"]
        assert note.startswith("red: 2 lane(s) across the open repeat's copies, cost 14 every 4 cell(s)")


@pytest.mark.parametrize("copies, threads", [(3, 1), (12, 2)])
def test_the_chevron_routes_unit_by_unit_with_few_threads_and_short_moves(copies, threads):
    p, route = routed(chevron(copies))
    # Twelve copies: units of two periods and a second thread cost less than units of one period and one thread.
    assert summary(route)["threads"] == threads
    assert longest_move(route) <= 3
    # A flipped repeat: whichever costs less of unit chains and stencil chains (amendment 19).
    (note,) = [d for d in route.diagnostics if d.code in ("open_repeat_chains", "open_repeat_stencils")]
    if note.code == "open_repeat_chains":
        assert note.message.startswith("red: 1 unit chain(s) across the open repeat's copies, a unit every")
        assert "1 of 1 join(s) on no other back step" in note.message
    else:
        assert note.message.startswith("red: 1 stencil chain(s) across the open repeat's copies")
        assert "2 of 2 on no other back step" in note.message


def test_lanes_route_the_chevron_cheaper_than_without():
    st = stretched(worked(chevron(12), OUT_AND_BACK))
    with_lanes = summary(route_project(st.project, bands=st.bands))
    without = summary(route_project(st.project))
    assert with_lanes["backside_cost"] < without["backside_cost"]


@pytest.mark.parametrize("way, green", [(UNIT_BY_UNIT, 3), (OUT_AND_BACK, 2)])
def test_a_frame_border_takes_few_threads_and_short_moves(way, green):
    rows = [
        "GGGGGGG",
        "G.....G",
        "G.R.R.G",
        "G.....G",
        "G.R.R.G",
        "G.....G",
        "GGGGGGG",
    ]
    p = worked(draw(rows, Stretch(ACROSS, CLEAN, 4, 8, 5), Stretch(DOWN, CLEAN, 4, 8, 4)), way)
    stitched, route = routed(p)
    assert (stitched.width, stitched.height) == (15, 13)
    # Out and back: once round and back would be one thread, but going back round the corners costs as much as a
    # new thread. Unit by unit: a chain along each side.
    assert threads_of(route)["green"] <= green
    assert longest_move(route) <= 4


@pytest.mark.parametrize("way, threads, longest, codes", [
    # Unit by unit: black stencil by stencil, in one thread; red in unit chains, which cost less.
    (UNIT_BY_UNIT, 3, 5, {"red": "open_repeat_chains", "black": "open_repeat_stencils"}),
    (OUT_AND_BACK, 6, 4, {"red": "open_repeat_lanes", "black": "open_repeat_lanes"}),
    (STENCIL_BY_STENCIL, 3, 4, {"red": "open_repeat_stencils", "black": "open_repeat_stencils"}),
])
def test_the_users_band_routes_with_few_threads(way, threads, longest, codes):
    canvas = worked(serialization.load(FIXTURES / "red_black_band.json"), way)
    p, route = routed(canvas, {ACROSS: 6})
    assert p.width == 97
    assert sum(threads_of(route).values()) <= threads  # with neither: 19
    assert longest_move(route) <= longest  # in the end pieces
    notes = {d.message.split(":")[0]: d.code for d in route.diagnostics if d.code.startswith("open_repeat_")}
    assert notes == codes


def test_the_fixture_is_generated_from_its_text():
    tool = load_fixture_tool("red_black_band")
    assert (FIXTURES / "red_black_band.json").read_text(encoding="utf-8") == tool.generate()


# -- the command line ---------------------------------------------------------------------------------------


def test_the_route_command_routes_the_stretched_pattern(tmp_path, capsys):
    project = tmp_path / "chevron.json"
    serialization.save(chevron(3), project)
    out = tmp_path / "route.json"
    assert main(["route", str(project), "-o", str(out), "--copies-across", "5"]) == 0
    printed = capsys.readouterr().out
    assert "open repeats stretched out to 19x5 cells" in printed
    route = serialization.load_route(out)
    assert validate_route(stretched(chevron(5)).project, route) == ()
    assert main(["route", str(project), "-o", str(out), "--copies-down", "2"]) == 1
    assert "has no open repeat down" in capsys.readouterr().err
    assert main(["validate", str(project)]) == 0
    assert "open repeat across (flipped, 3 times)" in capsys.readouterr().out
