"""The headless edit session: stitches, fills, the symmetry brush, palette and settings, undo and redo."""

import pytest
from support import BLUE, GOLD, RED, H, two_colour_project

from stitchroute.core import serialization
from stitchroute.core.errors import ModelError
from stitchroute.core.geometry import Diagonal, HolePair
from stitchroute.core.model import Colour, OrnamentKind, Project, RouteSettings
from stitchroute.editing import (
    EditSession,
    SymmetryBrush,
    colour_id_for,
    flood_cells,
    line_cells,
    rectangle_cells,
)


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


def test_quarter_turns_need_a_square_grid():
    assert not SymmetryBrush.QUARTER_TURNS.available(6, 5)
    assert all(b.available(6, 5) for b in SymmetryBrush if b is not SymmetryBrush.QUARTER_TURNS)
    with pytest.raises(ModelError, match="square grid"):
        SymmetryBrush.QUARTER_TURNS.cells([(0, 0)], 6, 5)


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
