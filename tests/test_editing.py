"""The headless edit session: stitches, fills, the symmetry brush, palette and settings, undo and redo."""

import pytest
from support import BLUE, GOLD, RED, H, two_colour_project

from stitchroute.core import serialization
from stitchroute.core.errors import ModelError
from stitchroute.core.geometry import Diagonal, HolePair
from stitchroute.core.invariants import validate_route
from stitchroute.core.model import (
    Colour,
    GeneratorKind,
    Ornament,
    OrnamentKind,
    Project,
    Repeat,
    RouteSettings,
    Stretch,
)
from stitchroute.editing import (
    EditSession,
    RepeatAxis,
    RepeatKind,
    RepeatSides,
    RepeatSpec,
    SymmetryBrush,
    colour_id_for,
    crop_box,
    cropped,
    flood_cells,
    line_cells,
    pattern_extent,
    plan_repeat,
    rectangle_cells,
    repeated,
)
from stitchroute.routing import route_project


def session(width=6, height=5) -> EditSession:
    return EditSession(Project(width, height, colours=[RED, BLUE, GOLD]))


def snapshot(project: Project) -> dict:
    return serialization.project_to_dict(project)


def crosses(project: Project) -> dict:
    return {c.position: c.colour_id for c in project.cells}


def ornaments(project: Project) -> dict:
    return {(o.p1.x, o.p1.y, o.p2.x, o.p2.y): (o.id, o.colour_id) for o in project.ornaments}


def edge(x0, y0, x1, y1) -> HolePair:
    return HolePair(H(x0, y0), H(x1, y1))


# -- shapes -------------------------------------------------------------------------


def test_rectangle_cells_go_row_by_row_from_either_corner():
    assert rectangle_cells((2, 1), (0, 2)) == [(0, 1), (1, 1), (2, 1), (0, 2), (1, 2), (2, 2)]
    assert rectangle_cells((3, 3), (3, 3)) == [(3, 3)]


@pytest.mark.parametrize(
    "a, b, expected",
    [
        ((0, 0), (3, 0), [(0, 0), (1, 0), (2, 0), (3, 0)]),
        ((2, 3), (2, 0), [(2, 3), (2, 2), (2, 1), (2, 0)]),
        ((0, 0), (3, 3), [(0, 0), (1, 1), (2, 2), (3, 3)]),
        ((3, 0), (0, 3), [(3, 0), (2, 1), (1, 2), (0, 3)]),
        ((0, 0), (4, 2), [(0, 0), (1, 1), (2, 1), (3, 2), (4, 2)]),
        ((1, 1), (1, 1), [(1, 1)]),
    ],
)
def test_line_cells(a, b, expected):
    assert line_cells(a, b) == expected
    assert line_cells(b, a) == expected[::-1]


def test_flood_fills_a_four_connected_region_of_one_content():
    p = two_colour_project()  # red 2x2 at (1..2, 0..1), blue row y=3, a diagonal ornament in (4, 1)
    assert flood_cells(p, (1, 0)) == [(1, 0), (2, 0), (1, 1), (2, 1)]
    empty = flood_cells(p, (0, 0))
    assert (0, 0) in empty and (4, 1) not in empty and (1, 0) not in empty and (0, 3) not in empty
    assert set(empty) == {(0, 0), (0, 1), (0, 2), (1, 2), (2, 2), (3, 2), (4, 2), (3, 0), (4, 0), (3, 1)}
    assert flood_cells(p, (4, 1)) == []  # a diagonal ornament's cell
    assert flood_cells(p, (9, 9)) == []


# -- symmetry brush -----------------------------------------------------------------


def test_the_symmetry_brush_maps_cells_about_the_grid_centre():
    w, h = 6, 5
    assert SymmetryBrush.OFF.cells([(1, 0)], w, h) == [(1, 0)]
    assert SymmetryBrush.MIRROR_LEFT_RIGHT.cells([(1, 0)], w, h) == [(1, 0), (4, 0)]
    assert SymmetryBrush.MIRROR_TOP_BOTTOM.cells([(1, 0)], w, h) == [(1, 0), (1, 4)]
    assert SymmetryBrush.BOTH_MIRRORS.cells([(1, 0)], w, h) == [(1, 0), (4, 0), (1, 4), (4, 4)]
    assert SymmetryBrush.HALF_TURN.cells([(1, 0)], w, h) == [(1, 0), (4, 4)]
    assert SymmetryBrush.HALF_TURN.cells([(2, 2), (3, 2)], w, h) == [(2, 2), (3, 2)]  # the centre row maps onto itself
    assert SymmetryBrush.QUARTER_TURNS.cells([(1, 0)], 5, 5) == [(1, 0), (4, 1), (3, 4), (0, 3)]


def test_the_floret_brush_lands_a_stroke_in_all_eight_eighths():
    """Amendment 22: mirrored left to right, top to bottom and across both diagonals; a cell on a mirror line is its
    own image there."""
    assert SymmetryBrush.BOTH_DIAGONALS.cells([(1, 0)], 5, 5) == [(1, 0), (0, 1), (4, 3), (3, 4)]
    eight = SymmetryBrush.FLORET.cells([(1, 0)], 5, 5)
    assert eight == [(1, 0), (3, 0), (1, 4), (3, 4), (0, 1), (4, 3), (4, 1), (0, 3)]
    assert set(SymmetryBrush.FLORET.cells(eight, 5, 5)) == set(eight)  # each image lands on the others
    assert SymmetryBrush.FLORET.cells([(0, 0)], 5, 5) == [(0, 0), (4, 0), (0, 4), (4, 4)]  # on a diagonal
    assert SymmetryBrush.FLORET.cells([(2, 0)], 5, 5) == [(2, 0), (2, 4), (0, 2), (4, 2)]  # on the middle column
    assert SymmetryBrush.FLORET.cells([(2, 2)], 5, 5) == [(2, 2)]
    assert len(SymmetryBrush.FLORET.cells([(2, 0)], 6, 6)) == 8  # an even grid has no middle column


def test_quarter_turns_and_the_diagonal_mirrors_need_a_square_grid():
    square_only = {SymmetryBrush.QUARTER_TURNS, SymmetryBrush.BOTH_DIAGONALS, SymmetryBrush.FLORET}
    assert {b for b in SymmetryBrush if b.needs_square} == square_only
    assert {b for b in SymmetryBrush if not b.available(6, 5)} == square_only
    assert all(b.available(5, 5) for b in SymmetryBrush)
    for brush in square_only:
        with pytest.raises(ModelError, match="square grid"):
            brush.cells([(0, 0)], 6, 5)


def test_the_brush_shows_its_mirror_lines():
    down, across = ((3.0, 0.0), (3.0, 5.0)), ((0.0, 2.5), (6.0, 2.5))
    assert SymmetryBrush.MIRROR_LEFT_RIGHT.mirror_lines(6, 5) == [down]
    assert SymmetryBrush.BOTH_MIRRORS.mirror_lines(6, 5) == [down, across]
    corners = [((0.0, 0.0), (5.0, 5.0)), ((5.0, 0.0), (0.0, 5.0))]
    assert SymmetryBrush.BOTH_DIAGONALS.mirror_lines(5, 5) == corners
    assert SymmetryBrush.FLORET.mirror_lines(5, 5) == [((2.5, 0.0), (2.5, 5.0)), ((0.0, 2.5), (5.0, 2.5)), *corners]
    assert all(b.mirror_lines(5, 5) == [] for b in (SymmetryBrush.OFF, SymmetryBrush.HALF_TURN, SymmetryBrush.QUARTER_TURNS))


def test_a_mirror_turns_a_diagonal_ornament_the_other_way_and_a_half_turn_keeps_it():
    w, h = 6, 5
    backslash = Diagonal.BACKSLASH.hole_pair(1, 0)
    mirrored = SymmetryBrush.MIRROR_LEFT_RIGHT.hole_pairs([backslash], w, h)
    assert mirrored == [backslash, Diagonal.SLASH.hole_pair(4, 0)]
    turned = SymmetryBrush.HALF_TURN.hole_pairs([backslash], w, h)
    assert turned == [backslash, Diagonal.BACKSLASH.hole_pair(4, 4)]
    quarter = SymmetryBrush.QUARTER_TURNS.hole_pairs([backslash], 5, 5)
    assert [p.diagonal_cell() for p in quarter] == [
        ((1, 0), Diagonal.BACKSLASH),
        ((4, 1), Diagonal.SLASH),
        ((3, 4), Diagonal.BACKSLASH),
        ((0, 3), Diagonal.SLASH),
    ]


def test_a_diagonal_mirror_keeps_a_diagonal_ornament_as_it_is():
    backslash = Diagonal.BACKSLASH.hole_pair(1, 0)
    diagonals = SymmetryBrush.BOTH_DIAGONALS.hole_pairs([backslash], 5, 5)
    assert [p.diagonal_cell() for p in diagonals] == [((x, y), Diagonal.BACKSLASH) for x, y in ((1, 0), (0, 1), (4, 3), (3, 4))]
    floret = SymmetryBrush.FLORET.hole_pairs([backslash], 5, 5)
    b, s = Diagonal.BACKSLASH, Diagonal.SLASH
    assert [p.diagonal_cell() for p in floret] == [
        ((1, 0), b), ((3, 0), s), ((1, 4), s), ((3, 4), b), ((0, 1), b), ((4, 3), b), ((4, 1), s), ((0, 3), s),
    ]
    along = SymmetryBrush.FLORET.hole_pairs([Diagonal.BACKSLASH.hole_pair(0, 0)], 5, 5)  # on the "\" mirror line
    assert [p.diagonal_cell() for p in along] == [((0, 0), b), ((4, 0), s), ((0, 4), s), ((4, 4), b)]
    top = edge(1, 0, 2, 0)
    assert SymmetryBrush.FLORET.hole_pairs([top], 5, 5) == [
        top, edge(3, 0, 4, 0), edge(1, 5, 2, 5), edge(3, 5, 4, 5), edge(0, 1, 0, 2), edge(5, 3, 5, 4), edge(5, 1, 5, 2),
        edge(0, 3, 0, 4),
    ]


def test_a_pattern_drawn_with_the_floret_brush_is_found_mirrored_all_eight_ways():
    s = session(9, 9)
    floret = SymmetryBrush.FLORET
    s.paint(floret.cells([(1, 0), (2, 1), (3, 3), (4, 0), (4, 2)], 9, 9), "red")
    s.paint(floret.cells([(0, 0), (3, 1)], 9, 9), "blue")
    s.place_ornaments(floret.hole_pairs([Diagonal.SLASH.hole_pair(2, 0), edge(1, 2, 2, 2)], 9, 9), "gold")
    assert len(s.project.cells) == 8 + 8 + 4 + 4 + 4 + 4 + 8 and len(s.project.ornaments) == 16
    route = route_project(s.project)
    assert validate_route(s.project, route) == ()
    assert {g.kind for g in route.symmetry.info.global_generators} == set(GeneratorKind) - {GeneratorKind.TRANSLATE}
    assert route.symmetry.copied_blocks  # across the diagonals and the half turn


def test_the_symmetry_brush_maps_edges():
    top = edge(1, 0, 2, 0)  # the top edge of cell (1, 0)
    assert SymmetryBrush.BOTH_MIRRORS.hole_pairs([top], 6, 5) == [top, edge(4, 0, 5, 0), edge(1, 5, 2, 5), edge(4, 5, 5, 5)]
    left = edge(0, 2, 0, 3)
    assert SymmetryBrush.QUARTER_TURNS.hole_pairs([left], 5, 5) == [left, edge(2, 0, 3, 0), edge(5, 2, 5, 3), edge(2, 5, 3, 5)]


# -- stitches -----------------------------------------------------------------------


def test_painting_replaces_diagonal_ornaments_and_skips_cells_outside_or_unchanged():
    s = EditSession(two_colour_project())
    assert s.paint([(4, 1), (1, 0), (9, 9)], "blue") == 2  # (9, 9) is outside; (1, 0) was red
    assert s.project.cell_at(4, 1).colour_id == "blue" and not s.project.diagonal_ornaments_in_cell(4, 1)
    assert s.paint([(4, 1)], "blue") == 0
    with pytest.raises(ModelError, match="unknown colour"):
        s.paint([(0, 0)], "green")


def test_a_diagonal_ornament_replaces_the_cross_and_the_other_diagonal():
    s = EditSession(two_colour_project())
    assert s.place_ornaments([Diagonal.SLASH.hole_pair(1, 0)], "gold") == 1
    assert s.project.cell_at(1, 0) is None
    assert ornaments(s.project)[(2, 0, 1, 1)][1] == "gold"  # p1 < p2: holes order by row, (2, 0) first
    assert s.place_ornaments([Diagonal.SLASH.hole_pair(4, 1)], "red") == 1  # (4, 1) held a "\" in gold
    assert [o.orientation for o in s.project.diagonal_ornaments_in_cell(4, 1)] == [Diagonal.SLASH]


def test_ornaments_get_the_smallest_free_id_and_a_recolour_keeps_its_id():
    s = EditSession(two_colour_project())  # o1 and o2 are taken
    s.place_ornaments([edge(0, 0, 1, 0), edge(0, 0, 0, 1)], "red")
    found = ornaments(s.project)
    assert found[(0, 0, 1, 0)] == ("o3", "red") and found[(0, 0, 0, 1)] == ("o4", "red")
    s.place_ornaments([edge(0, 0, 1, 0)], "blue")
    assert ornaments(s.project)[(0, 0, 1, 0)] == ("o3", "blue")
    s.remove_ornaments([edge(1, 2, 2, 2)])  # o1
    s.place_ornaments([edge(3, 0, 4, 0)], "red")
    assert ornaments(s.project)[(3, 0, 4, 0)] == ("o1", "red")
    assert s.project.ornament("o1").kind is OrnamentKind.ORTHOGONAL


def test_an_ornament_must_be_one_step():
    s = session()
    with pytest.raises(ModelError, match="one cell edge or one cell diagonal"):
        s.place_ornaments([edge(0, 0, 2, 0)], "red")
    assert s.place_ornaments([edge(6, 0, 7, 0)], "red") == 0  # outside the grid


def test_erase_removes_crosses_and_diagonal_ornaments_but_not_edges():
    s = EditSession(two_colour_project())
    assert s.erase([(1, 0), (4, 1), (0, 0), (1, 2)]) == 2
    assert s.project.cell_at(1, 0) is None and not s.project.diagonal_ornaments_in_cell(4, 1)
    assert s.project.ornament("o1")  # the edge below cell (1, 1) stays
    assert s.remove_ornaments([edge(1, 2, 2, 2), edge(0, 0, 1, 0)]) == 1


# -- undo and redo ------------------------------------------------------------------


def test_a_step_undoes_and_redoes_as_a_whole():
    s = EditSession(two_colour_project())
    start = snapshot(s.project)
    s.begin("Paint")
    s.paint([(0, 0)], "red")
    s.paint([(0, 1), (4, 1)], "red")
    s.place_ornaments([edge(0, 2, 1, 2)], "gold")
    assert s.state == -1 and s.dirty and not s.can_undo
    change = s.end()
    assert change.label == "Paint" and set(change.cells) == {(0, 0), (0, 1), (4, 1)}
    after = snapshot(s.project)
    assert s.undo_label == "Paint" and s.undo()
    assert snapshot(s.project) == start
    assert s.redo_label == "Paint" and s.redo()
    assert snapshot(s.project) == after
    assert not s.redo()


def test_a_step_that_changes_nothing_leaves_no_history():
    s = EditSession(two_colour_project())
    with s.step("Paint"):
        s.paint([(1, 0)], "red")
    assert not s.can_undo and s.state == 0 and not s.dirty


def test_a_new_step_clears_redo():
    s = session()
    s.paint([(0, 0)], "red")
    s.paint([(1, 0)], "red")
    s.undo()
    assert s.can_redo
    s.paint([(2, 0)], "blue")
    assert not s.can_redo
    assert crosses(s.project) == {(0, 0): "red", (2, 0): "blue"}


def test_undo_restores_replaced_stitches_with_their_ids():
    s = EditSession(two_colour_project())
    start = snapshot(s.project)
    s.paint([(4, 1)], "red")  # replaces diagonal ornament o2
    s.place_ornaments([Diagonal.SLASH.hole_pair(1, 0)], "blue")  # replaces the red cross at (1, 0)
    s.place_ornaments([edge(1, 2, 2, 2)], "red")  # recolours o1
    s.undo(), s.undo(), s.undo()
    assert snapshot(s.project) == start
    s.redo(), s.redo(), s.redo()
    assert ornaments(s.project)[(1, 2, 2, 2)] == ("o1", "red")
    assert s.project.cell_at(1, 0) is None and s.project.cell_at(4, 1).colour_id == "red"


def test_dirty_follows_the_saved_state_through_undo_and_redo():
    s = session()
    assert not s.dirty
    s.paint([(0, 0)], "red")
    s.mark_saved()
    assert not s.dirty and s.state == 1
    s.paint([(1, 0)], "red")
    assert s.dirty
    s.undo()
    assert not s.dirty
    s.undo()
    assert s.dirty and s.state == 0
    s.redo()
    assert not s.dirty


def test_listeners_hear_each_change_of_an_open_step_and_each_undo():
    s = session()
    heard = []
    s.listeners.append(lambda: heard.append(s.state))
    s.begin("Paint")
    s.paint([(0, 0)], "red")
    s.paint([(0, 0)], "red")  # no change: no call
    s.paint([(1, 0)], "red")
    s.end()
    s.undo()
    assert heard == [-1, -1, 1, 0]


def test_steps_do_not_nest():
    s = session()
    s.begin("Paint")
    with pytest.raises(ModelError, match="already open"):
        s.begin("Erase")
    with s.step("inner"):  # joins the open step
        s.paint([(0, 0)], "red")
    assert s.end().label == "Paint"


# -- palette, settings, name ---------------------------------------------------------


def test_colour_ids_come_from_names():
    assert colour_id_for("Dark Red!", []) == "dark-red"
    assert colour_id_for("Red", ["red", "red-2"]) == "red-3"
    assert colour_id_for("???", []) == "colour"


def test_palette_edits_undo_and_redo():
    s = EditSession(two_colour_project())
    green = Colour("green", "Green", "#00aa00", "star")
    s.add_colour(green)
    s.update_colour(Colour("red", "Crimson", "#aa0000", "heart"))
    s.move_colour("green", -1)
    assert [c.id for c in s.project.colours] == ["red", "blue", "green", "gold"]
    assert not s.move_colour("red", -1)
    s.undo()
    assert [c.id for c in s.project.colours] == ["red", "blue", "gold", "green"]
    s.undo()
    assert s.project.colour("red") == RED
    s.undo()
    assert not s.project.has_colour("green")
    with pytest.raises(ModelError, match="already in the palette"):
        s.add_colour(RED)
    with pytest.raises(ModelError, match="symbol 'circle'"):
        s.update_colour(Colour("blue", "Blue", "#0000cc", "circle"))


def test_removing_a_colour_with_its_stitches_is_one_step():
    s = EditSession(two_colour_project())
    start = snapshot(s.project)
    with pytest.raises(ModelError, match="still used"):
        s.remove_colour("gold")
    assert snapshot(s.project) == start and not s.can_undo
    s.remove_colour("gold", with_stitches=True)
    assert not s.project.has_colour("gold") and not s.project.ornaments
    assert s.undo_label == "Remove colour"
    s.undo()
    assert snapshot(s.project) == start


def test_settings_name_and_fabric_count_undo():
    s = session()
    s.set_route_settings(RouteSettings(over_diagonal=Diagonal.SLASH, thread_break_cost=12))
    s.set_route_settings(s.project.route_settings)  # unchanged: no step
    s.set_name("Sampler")
    s.set_fabric_count(16)
    assert (s.project.name, s.project.fabric_count) == ("Sampler", 16)
    s.undo(), s.undo()
    assert (s.project.name, s.project.fabric_count) == ("Untitled", 14)
    assert s.undo_label == "Route settings"
    s.undo()
    assert s.project.route_settings == RouteSettings() and not s.can_undo


def test_replace_palette_checks_the_model_rules():
    p = two_colour_project()
    with pytest.raises(ModelError, match="still used"):
        p.replace_palette([RED, BLUE])
    with pytest.raises(ModelError, match="colour id 'red' appears more than once"):
        p.replace_palette([RED, BLUE, GOLD, RED])
    with pytest.raises(ModelError, match="symbol 'circle' appears more than once"):
        p.replace_palette([RED, BLUE, GOLD, Colour("pink", "Pink", "#ffaaaa", "circle")])
    p.replace_palette([GOLD, BLUE, RED])
    assert [c.id for c in p.colours] == ["gold", "blue", "red"]


# -- cropping -------------------------------------------------------------------------


def padded_project() -> Project:
    """10 x 8: red crosses at (3, 2) and (5, 4), a backstitch along the bottom of (5, 4), a half stitch in (2, 5)."""
    p = Project(10, 8, name="Padded", fabric_count=16, colours=[RED, BLUE, GOLD],
                route_settings=RouteSettings(thread_break_cost=12))
    p.set_cell(3, 2, "red")
    p.set_cell(5, 4, "red")
    p.add_ornament(Ornament("o1", OrnamentKind.ORTHOGONAL, "gold", H(5, 5), H(6, 5)))
    p.add_ornament(Ornament("o7", OrnamentKind.DIAGONAL, "blue", H(2, 5), H(3, 6)))  # "\\" in cell (2, 5)
    return p


def test_the_pattern_extent_counts_crosses_and_ornaments_by_their_holes():
    assert pattern_extent(padded_project()) == (2, 2, 6, 6)  # cells 2-5 by 2-5
    assert pattern_extent(Project(4, 4)) is None
    p = Project(6, 4, colours=[RED])
    p.add_ornament(Ornament("o1", OrnamentKind.ORTHOGONAL, "red", H(2, 1), H(2, 2)))  # a lone vertical backstitch
    assert pattern_extent(p) == (2, 1, 3, 2)  # one cell wide: the cell after the line
    p.add_ornament(Ornament("o2", OrnamentKind.ORTHOGONAL, "red", H(6, 1), H(6, 2)))  # on the grid's last line
    assert pattern_extent(p) == (2, 1, 6, 2)


def test_cropping_keeps_every_stitch_in_place_relative_to_the_others():
    p = padded_project()
    assert crop_box(p, 1, 0, 2, 3) == (0, 1, 9, 5)  # top 1, bottom 0, left 2, right 3
    c = cropped(p, *crop_box(p, 0, 0, 0, 0))
    assert (c.width, c.height) == (4, 4)
    assert crosses(c) == {(1, 0): "red", (3, 2): "red"}
    assert ornaments(c) == {(3, 3, 4, 3): ("o1", "gold"), (0, 3, 1, 4): ("o7", "blue")}
    assert (c.name, c.fabric_count, c.colours, c.route_settings) == (p.name, p.fabric_count, p.colours, p.route_settings)


def test_padding_wider_than_the_margin_grows_the_grid():
    p = padded_project()
    box = crop_box(p, 4, 0, 0, 6)  # top 4: two more rows than the margin above
    assert box == (2, -2, 10, 8)
    c = cropped(p, *box)
    assert c.cell_at(1, 4).colour_id == "red" and (c.width, c.height) == (10, 8)


def test_crop_box_refuses_bad_padding_and_empty_patterns():
    with pytest.raises(ModelError, match="no stitches to crop to"):
        crop_box(Project(4, 4), 0, 0, 0, 0)
    with pytest.raises(ModelError, match="left padding must be"):
        crop_box(padded_project(), 0, 0, -1, 0)
    with pytest.raises(ModelError, match="the limit is 2000"):
        crop_box(padded_project(), 0, 0, 0, 1997)


def test_a_crop_is_one_undo_step_that_swaps_the_project():
    s = EditSession(padded_project())
    before = s.project
    start = snapshot(before)
    assert s.crop(1, 1, 1, 1)
    assert (s.project.width, s.project.height) == (6, 6) and s.undo_label == "Crop" and s.dirty
    s.paint([(0, 0)], "blue")
    after = snapshot(s.project)
    s.undo(), s.undo()
    assert s.project is before and snapshot(s.project) == start
    s.redo(), s.redo()
    assert snapshot(s.project) == after


def test_a_crop_that_changes_nothing_is_no_step():
    s = EditSession(padded_project())
    assert not s.crop(2, 2, 2, 4)  # the margins as they are
    assert not s.can_undo and s.project.width == 10
    s.begin("Paint")
    with pytest.raises(ModelError, match="finish it before cropping"):
        s.crop(0, 0, 0, 0)


# -- repeats --------------------------------------------------------------------------


def picture(p: Project) -> list[str]:
    """One string a row: a full cross by its colour's first letter, a half stitch as / or \\, an empty cell as ."""
    rows = []
    for y in range(p.height):
        row = ""
        for x in range(p.width):
            cell, halves = p.cell_at(x, y), p.diagonal_ornaments_in_cell(x, y)
            if cell is not None:
                row += cell.colour_id[0]
            elif halves:
                row += "/" if halves[0].diagonal_cell()[1] is Diagonal.SLASH else "\\"
            else:
                row += "."
        rows.append(row)
    return rows


def motif() -> Project:
    """14 x 3: a three-cell motif in columns 5-7 (from 1), with a half stitch "/" and a backstitch."""
    p = Project(14, 3, colours=[RED, BLUE, GOLD])
    p.set_cell(4, 0, "red")
    p.set_cell(5, 0, "blue")
    p.set_cell(6, 0, "blue")
    p.set_cell(5, 1, "red")
    p.add_ornament(Ornament("o1", OrnamentKind.DIAGONAL, "blue", H(4, 2), H(5, 1)))  # "/" in (4, 1)
    p.add_ornament(Ornament("o2", OrnamentKind.ORTHOGONAL, "gold", H(4, 3), H(5, 3)))  # under (4, 2)
    return p


def repeat(p: Project, kind: RepeatKind, start: int, end: int, **kwargs) -> Project:
    return repeated(p, plan_repeat(p, RepeatSpec(RepeatAxis.ACROSS, kind, start, end, **kwargs)))


def test_a_clean_repeat_copies_the_part_as_drawn_to_the_grid_edges():
    p = motif()
    plan = plan_repeat(p, RepeatSpec(RepeatAxis.ACROSS, RepeatKind.CLEAN, 14, 8))  # reversed: still columns 5-7
    assert (plan.start, plan.end, plan.source_cells(), plan.target_cells()) == (8, 14, (4, 7), [(0, 4), (7, 14)])
    assert (plan.copies_before, plan.partial_before, plan.copies_after, plan.partial_after) == (2, 1, 3, 1)
    r = repeated(p, plan)
    assert picture(r) == ["brbbrbbrbbrbbr", "./r./r./r./r./", ".............."]
    gold = sorted((o.p1.x, o.p2.x) for o in r.ornaments if o.colour_id == "gold")
    assert gold == [(1, 2), (4, 5), (7, 8), (10, 11), (13, 14)]
    assert {o.id for o in r.ornaments} == {f"o{n}" for n in range(1, 11)}  # new ids are the smallest free ones


def test_a_flipped_repeat_mirrors_every_other_copy():
    r = repeat(motif(), RepeatKind.FLIPPED, 8, 14)
    assert picture(r)[:2] == ["bbbrrbbbbrrbbb", "..r\\/r..r\\/r.."]  # a mirror turns / into \


def test_a_flipped_repeat_can_turn_in_the_middle_of_a_cell_which_stays_in_the_part():
    p = motif()
    plan = plan_repeat(p, RepeatSpec(RepeatAxis.ACROSS, RepeatKind.FLIPPED, 8, 13))  # to the middle of column 7
    assert plan.source_cells() == (4, 7) and plan.target_cells() == [(0, 4), (7, 14)]
    assert picture(repeated(p, plan))[0] == "bbbrrbbbrrbbbr"  # column 7 is its own mirror image: rbb|br|rbb|br
    assert plan.partial_after == 0  # 2.5 cells a copy fit 7 cells beside it exactly
    turning = plan_repeat(p, RepeatSpec(RepeatAxis.ACROSS, RepeatKind.FLIPPED, 9, 13))
    assert any("Column 5 is on a turning line and holds half stitches" in note for note in turning.notes)


def test_only_a_flipped_repeat_turns_in_the_middle_of_a_cell():
    with pytest.raises(ModelError, match="a clean repeat starts and ends on grid lines"):
        plan_repeat(motif(), RepeatSpec(RepeatAxis.ACROSS, RepeatKind.CLEAN, 8, 13))
    with pytest.raises(ModelError, match="start and end must differ"):
        plan_repeat(motif(), RepeatSpec(RepeatAxis.ACROSS, RepeatKind.CLEAN, 8, 8))
    with pytest.raises(ModelError, match="from 0 to 28 half cells"):
        plan_repeat(motif(), RepeatSpec(RepeatAxis.ACROSS, RepeatKind.CLEAN, 8, 30))
    with pytest.raises(ModelError, match="rows must run from a first to a last"):
        plan_repeat(motif(), RepeatSpec(RepeatAxis.ACROSS, RepeatKind.CLEAN, 8, 14, band=(2, 3)))


def test_sides_whole_copies_and_band_limit_where_copies_go():
    p = motif()
    assert picture(repeat(p, RepeatKind.CLEAN, 8, 14, sides=RepeatSides.AFTER))[0] == "....rbbrbbrbbr"
    assert picture(repeat(p, RepeatKind.CLEAN, 8, 14, sides=RepeatSides.BEFORE))[0] == "brbbrbb......."
    whole = plan_repeat(p, RepeatSpec(RepeatAxis.ACROSS, RepeatKind.CLEAN, 8, 14, whole_copies=True))
    assert (whole.copies_before, whole.partial_before, whole.copies_after, whole.partial_after) == (1, 0, 2, 0)
    assert picture(repeated(p, whole))[0] == ".rbbrbbrbbrbb."
    band = repeat(p, RepeatKind.CLEAN, 8, 14, band=(0, 0))
    assert picture(band) == ["brbbrbbrbbrbbr", "..../r........", ".............."]
    assert len([o for o in band.ornaments if o.colour_id == "gold"]) == 1  # the backstitch is outside rows 1-1


def test_a_repeat_overwrites_what_is_beside_the_part_and_says_when_there_is_nothing_to_copy():
    p = motif()
    p.set_cell(12, 2, "gold")
    assert picture(repeat(p, RepeatKind.CLEAN, 8, 14))[2] == ".............."
    empty = plan_repeat(p, RepeatSpec(RepeatAxis.ACROSS, RepeatKind.CLEAN, 16, 20))
    assert any("no stitches in the part repeated" in note for note in empty.notes)
    edge = plan_repeat(p, RepeatSpec(RepeatAxis.ACROSS, RepeatKind.CLEAN, 0, 28))
    assert not edge.has_copies and any("no room" in note for note in edge.notes)


def test_a_repeat_down_the_grid_mirrors_top_to_bottom():
    p = Project(3, 9, colours=[RED, BLUE])
    p.set_cell(0, 3, "red")
    p.set_cell(1, 4, "blue")
    p.add_ornament(Ornament("o1", OrnamentKind.DIAGONAL, "red", H(2, 4), H(3, 5)))  # "\" in (2, 4)
    p.add_ornament(Ornament("o2", OrnamentKind.ORTHOGONAL, "blue", H(0, 5), H(1, 5)))  # on the turning line
    r = repeated(p, plan_repeat(p, RepeatSpec(RepeatAxis.DOWN, RepeatKind.FLIPPED, 6, 10)))  # rows 4-5
    assert picture(r) == [".b\\", ".b/", "r..", "r..", ".b\\", ".b/", "r..", "r..", ".b\\"]
    turning = sorted((o.p1.y, o.p2.y) for o in r.ornaments if o.kind is OrnamentKind.ORTHOGONAL)
    assert turning == [(1, 1), (5, 5), (9, 9)]  # the backstitch on the turning line stays, one copy per turn


def test_a_repeat_is_one_undo_step():
    s = EditSession(motif())
    start = snapshot(s.project)
    changed = s.repeat(RepeatSpec(RepeatAxis.ACROSS, RepeatKind.FLIPPED, 8, 14))
    assert changed > 0 and s.undo_label == "Repeat" and s.dirty
    after = snapshot(s.project)
    s.undo()
    assert snapshot(s.project) == start
    s.redo()
    assert snapshot(s.project) == after
    assert s.repeat(RepeatSpec(RepeatAxis.ACROSS, RepeatKind.FLIPPED, 8, 14)) == 0  # already repeated
    assert s.undo_label == "Repeat" and s.state == 1


def test_a_repeat_is_kept_for_routing_and_undone_with_the_stitches():
    s = EditSession(motif())
    s.repeat(RepeatSpec(RepeatAxis.ACROSS, RepeatKind.FLIPPED, 8, 13, band=(0, 1)))
    (kept,) = s.project.repeats
    assert kept == Repeat(RepeatAxis.ACROSS, RepeatKind.FLIPPED, 8, 13, (0, 1), (0, 28))
    assert kept.turning_lines() == (3, 8, 13, 18, 23, 28)
    s.undo()
    assert s.project.repeats == ()
    s.redo()
    assert s.project.repeats == (kept,)
    whole = Repeat(RepeatAxis.ACROSS, RepeatKind.CLEAN, 8, 14, (0, 2), (2, 26))
    s.repeat(RepeatSpec(RepeatAxis.ACROSS, RepeatKind.CLEAN, 8, 14, whole_copies=True))
    assert s.project.repeats == (whole,)  # its copies overwrote the flipped one's
    s.repeat(RepeatSpec(RepeatAxis.DOWN, RepeatKind.CLEAN, 0, 2, band=(0, 13)))
    down = Repeat(RepeatAxis.DOWN, RepeatKind.CLEAN, 0, 2, (0, 13), (0, 6))
    assert s.project.repeats == (whole, down)  # another axis: both kept
    s.remove_repeat(0)
    assert s.project.repeats == (down,) and s.undo_label == "Forget repeat"
    s.undo()
    assert s.project.repeats == (whole, down)
    with pytest.raises(ModelError, match="there is no kept repeat 3"):
        s.remove_repeat(2)


def test_a_repeat_with_no_room_for_copies_is_not_kept():
    s = EditSession(motif())
    s.repeat(RepeatSpec(RepeatAxis.ACROSS, RepeatKind.CLEAN, 0, 28))
    assert s.project.repeats == ()


def test_cropping_moves_kept_repeats_with_the_stitches():
    p = Project(20, 6, colours=[RED])
    p.set_cell(5, 2, "red")
    p.set_cell(15, 3, "red")
    p.repeats = [
        Repeat(RepeatAxis.ACROSS, RepeatKind.FLIPPED, 11, 15, (1, 4), (2, 40)),
        Repeat(RepeatAxis.DOWN, RepeatKind.CLEAN, 4, 6, (0, 19), (0, 12)),
        Repeat(RepeatAxis.ACROSS, RepeatKind.CLEAN, 0, 4, (0, 5), (0, 12)),  # its part is cropped away
    ]
    s = EditSession(p)
    s.crop(0, 0, 0, 0)  # columns 6-16 and rows 3-4 (from 1) stay
    assert s.project.repeats == (
        Repeat(RepeatAxis.ACROSS, RepeatKind.FLIPPED, 1, 5, (0, 1), (0, 22)),
        Repeat(RepeatAxis.DOWN, RepeatKind.CLEAN, 0, 2, (0, 10), (0, 4)),
    )
    s.undo()
    assert len(s.project.repeats) == 3


def test_kept_repeats_that_a_crop_makes_the_same_become_one():
    p = Project(10, 8, colours=[RED])
    for x in range(10):
        p.set_cell(x, 0, "red")
        p.set_cell(x, 3, "red")
    # Two kept repeats that differ only in rows the crop takes away.
    p.repeats = [
        Repeat(RepeatAxis.ACROSS, RepeatKind.CLEAN, 0, 4, (0, 3), (0, 20)),
        Repeat(RepeatAxis.ACROSS, RepeatKind.CLEAN, 0, 4, (0, 6), (0, 20)),
    ]
    s = EditSession(p)
    s.crop(0, 0, 0, 0)
    assert (s.project.width, s.project.height) == (10, 4)
    assert s.project.repeats == (Repeat(RepeatAxis.ACROSS, RepeatKind.CLEAN, 0, 4, (0, 3), (0, 20)),)


def test_crop_box_refuses_a_crop_whose_open_repeat_would_grow_too_long():
    p = Project(100, 10, colours=[RED])
    p.set_cell(0, 0, "red")
    p.set_cell(99, 0, "red")
    p.stretches = [Stretch(RepeatAxis.ACROSS, RepeatKind.CLEAN, 20, 40, 191)]  # 100 + 1900 = 2000 cells, the limit
    assert crop_box(p, 0, 0, 0, 0) == (0, 0, 100, 1)
    with pytest.raises(ModelError, match="would be 2003 cells long; at most 2000"):
        crop_box(p, 0, 0, 3, 0)  # padding would make it longer than the limit: refused before anything changes
    s = EditSession(p)
    with pytest.raises(ModelError):
        s.crop(0, 0, 3, 0)
    assert s.project.width == 100 and not s.can_undo


def test_a_clean_repeat_puts_backstitches_along_its_ends_on_every_line_where_copies_meet():
    p = Project(20, 3, colours=[RED])
    p.set_cell(8, 1, "red")
    p.add_ornament(Ornament("o1", OrnamentKind.ORTHOGONAL, "red", H(10, 1), H(10, 2)))  # along the end line only
    spec = RepeatSpec(RepeatAxis.ACROSS, RepeatKind.CLEAN, 16, 20)
    assert plan_repeat(p, spec).notes == (
        "Backstitches along the start or the end of the part go on both, and on every line where copies meet: a"
        " clean repeat makes them one line of the pattern.",
    )
    s = EditSession(p)
    s.repeat(spec)
    assert sorted(o.p1.x for o in s.project.ornaments) == list(range(0, 21, 2))  # the part's start line too
    assert sorted(c.x for c in s.project.cells) == list(range(0, 20, 2))
    s.undo()
    assert len(s.project.ornaments) == 1
    # A flipped repeat turns at its ends, so each end line keeps its own backstitches, in turn.
    s.repeat(RepeatSpec(RepeatAxis.ACROSS, RepeatKind.FLIPPED, 16, 20))
    assert sorted(o.p1.x for o in s.project.ornaments) == [2, 6, 10, 14, 18]
