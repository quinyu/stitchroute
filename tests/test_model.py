import dataclasses
import itertools

import pytest

from stitchroute.core.errors import ModelError
from stitchroute.core.geometry import Diagonal, Point, Segment
from stitchroute.core.model import (
    Cell,
    Colour,
    ElementRole,
    Ornament,
    OrnamentKind,
    Project,
    RouteSettings,
)
from support import BLUE, GOLD, RED, two_colour_project

# -- colours ------------------------------------------------------------------


def test_colour_normalises_rgb():
    assert Colour("c1", "Red", "#FF00aa").rgb == "#ff00aa"
    assert Colour("c1", "Red", "#ff8000").rgb_tuple == (255, 128, 0)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"id": "", "name": "x", "rgb": "#000000"},
        {"id": "has space", "name": "x", "rgb": "#000000"},
        {"id": "-leading", "name": "x", "rgb": "#000000"},
        {"id": "c", "name": "x", "rgb": "000000"},
        {"id": "c", "name": "x", "rgb": "#00000"},
        {"id": "c", "name": "x", "rgb": "#gg0000"},
        {"id": "c", "name": "x", "rgb": "#000000", "symbol": "XY"},
        {"id": "c", "name": "x", "rgb": "#000000", "symbol": " "},
        {"id": "c", "name": 3, "rgb": "#000000"},
    ],
)
def test_colour_rejects_bad_fields(kwargs):
    with pytest.raises(ModelError):
        Colour(**kwargs)


def test_palette_rules():
    project = Project(4, 4, colours=[RED, BLUE])
    with pytest.raises(ModelError, match="already in the palette"):
        project.add_colour(Colour("red", "Other red", "#ff0000"))
    with pytest.raises(ModelError, match="symbol 'X'"):
        project.add_colour(Colour("pink", "Pink", "#ff8888", "X"))
    project.add_colour(Colour("plain", "No symbol", "#888888"))
    project.add_colour(Colour("plain2", "No symbol either", "#999999"))  # empty symbols may repeat
    assert [c.id for c in project.colours] == ["red", "blue", "plain", "plain2"]

    project.update_colour(Colour("blue", "Navy", "#000080", "O"))
    assert project.colour("blue").name == "Navy"
    assert [c.id for c in project.colours] == ["red", "blue", "plain", "plain2"]  # position kept

    project.set_cell(0, 0, "red")
    with pytest.raises(ModelError, match="still used"):
        project.remove_colour("red")
    project.remove_colour("plain")
    with pytest.raises(ModelError, match="unknown colour"):
        project.colour("plain")


# -- cells and the global over-diagonal ----------------------------------------


def test_cell_has_no_orientation_of_its_own():
    """The over/under orientation exists only once, in RouteSettings."""
    assert [f.name for f in dataclasses.fields(Cell)] == ["x", "y", "colour_id"]
    with pytest.raises(TypeError):
        Cell(0, 0, "red", over_diagonal=Diagonal.SLASH)  # type: ignore[call-arg]


def test_every_cross_uses_the_project_over_diagonal():
    project = two_colour_project()
    for over in Diagonal:
        project.route_settings = project.route_settings.replace(over_diagonal=over)
        crosses = [e for e in project.stitch_elements() if e.cross_cell is not None]
        assert len(crosses) == 2 * len(project.cells)
        for element in crosses:
            x, y = element.cross_cell
            expected = over if element.role is ElementRole.OVER else over.other
            assert element.segment == expected.segment(x, y)


def test_set_cell_checks_bounds_and_colour():
    project = Project(3, 2, colours=[RED])
    for x, y in ((-1, 0), (3, 0), (0, 2), (0, -1)):
        with pytest.raises(ModelError, match="outside"):
            project.set_cell(x, y, "red")
    with pytest.raises(ModelError, match="unknown colour"):
        project.set_cell(0, 0, "green")
    with pytest.raises(ModelError):
        project.set_cell(0.0, 0, "red")  # type: ignore[arg-type]
    assert project.cells == ()


def test_set_cell_repaints_and_clear_cell_removes():
    project = Project(3, 2, colours=[RED, BLUE])
    project.set_cell(1, 1, "red")
    project.set_cell(1, 1, "blue")
    assert project.cell_at(1, 1) == Cell(1, 1, "blue")
    assert project.clear_cell(1, 1) == Cell(1, 1, "blue")
    assert project.clear_cell(1, 1) is None


@pytest.mark.parametrize("size", [(0, 5), (5, 0), (2001, 1), (True, 3)])
def test_project_size_limits(size):
    with pytest.raises(ModelError):
        Project(*size)


# -- ornaments are limited to one step ----------------------------------------

ONE_STEP_OFFSETS = [(dx, dy) for dx, dy in itertools.product((-1, 0, 1), repeat=2) if (dx, dy) != (0, 0)]


@pytest.mark.parametrize("offset", ONE_STEP_OFFSETS)
def test_every_one_step_ornament_is_accepted(offset):
    ornament = Ornament(Point(2, 2), Point(2, 2).offset(*offset), "red")
    expected = OrnamentKind.DIAGONAL if 0 not in offset else OrnamentKind.ORTHOGONAL
    assert ornament.kind is expected


@pytest.mark.parametrize("offset", [(0, 0), (2, 0), (0, -2), (2, 1), (1, 2), (2, 2), (-3, 0)])
def test_longer_or_empty_ornaments_are_refused(offset):
    with pytest.raises(ModelError, match="single step|not a single step"):
        Ornament(Point(3, 3), Point(3, 3).offset(*offset), "red")


def test_ornament_is_undirected():
    assert Ornament(Point(2, 1), Point(1, 2), "red") == Ornament(Point(1, 2), Point(2, 1), "red")
    ornament = Ornament(Point(2, 2), Point(1, 1), "red")
    assert (ornament.a, ornament.b) == (Point(1, 1), Point(2, 2))
    assert ornament.diagonal_cell() == ((1, 1), Diagonal.BACKSLASH)
    assert Ornament(Point(0, 0), Point(0, 1), "red").diagonal_cell() is None


def test_ornament_placement_rules():
    project = Project(4, 4, colours=[RED, GOLD])
    project.set_cell(1, 1, "red")

    # Orthogonal ornaments may run along the edges of full crosses.
    project.add_ornament(Ornament(Point(1, 1), Point(2, 1), "gold"))
    with pytest.raises(ModelError, match="already covers"):
        project.add_ornament(Ornament(Point(2, 1), Point(1, 1), "red"))

    # A diagonal ornament may not repeat a cross leg.
    for diagonal in Diagonal:
        seg = diagonal.segment(1, 1)
        with pytest.raises(ModelError, match="full cross"):
            project.add_ornament(Ornament(seg.a, seg.b, "gold"))

    # Two diagonal ornaments may not cross in one cell.
    seg = Diagonal.SLASH.segment(3, 3)
    project.add_ornament(Ornament(seg.a, seg.b, "gold"))
    other = Diagonal.BACKSLASH.segment(3, 3)
    with pytest.raises(ModelError, match="cross another diagonal ornament"):
        project.add_ornament(Ornament(other.a, other.b, "gold"))

    # A full cross may not be placed over a diagonal ornament.
    with pytest.raises(ModelError, match="diagonal ornament"):
        project.set_cell(3, 3, "red")

    # Bounds and colour.
    with pytest.raises(ModelError, match="outside"):
        project.add_ornament(Ornament(Point(4, 4), Point(5, 4), "gold"))
    with pytest.raises(ModelError, match="outside"):
        project.add_ornament(Ornament(Point(0, 0), Point(-1, 0), "gold"))
    with pytest.raises(ModelError, match="unknown colour"):
        project.add_ornament(Ornament(Point(0, 0), Point(0, 1), "green"))

    # Holes on the far border are inside the grid.
    project.add_ornament(Ornament(Point(4, 3), Point(4, 4), "gold"))
    assert project.remove_ornament(Segment(Point(4, 4), Point(4, 3))) is not None
    assert project.remove_ornament(Segment(Point(4, 4), Point(4, 3))) is None


# -- route settings ---------------------------------------------------------


def test_route_settings_defaults_and_under_diagonal():
    settings = RouteSettings()
    assert settings.over_diagonal is Diagonal.BACKSLASH
    assert settings.under_diagonal is Diagonal.SLASH
    assert settings.replace(over_diagonal=Diagonal.SLASH).under_diagonal is Diagonal.BACKSLASH


@pytest.mark.parametrize(
    "changes",
    [
        {"over_diagonal": "backslash"},
        {"orthogonal_step_cost": 0},
        {"diagonal_step_cost": 1},  # not more than the orthogonal cost
        {"jump_cost_per_step": -1},
        {"thread_break_cost": 2.5},
        {"max_jump_steps": 0},
        {"max_jump_steps": True},
    ],
)
def test_route_settings_reject_bad_values(changes):
    with pytest.raises(ModelError):
        RouteSettings().replace(**changes)


# -- derived views and equality -------------------------------------------------


def test_stitch_elements_canonical_listing():
    project = two_colour_project()
    elements = project.stitch_elements()
    assert len(elements) == 2 * len(project.cells) + len(project.ornaments)
    assert len({e.segment for e in elements}) == len(elements)  # one element per segment
    crosses = elements[: 2 * len(project.cells)]
    assert [e.role for e in crosses] == [ElementRole.UNDER, ElementRole.OVER] * len(project.cells)
    assert [e.cross_cell for e in crosses[::2]] == [c.position for c in project.cells]
    assert all(e.role is ElementRole.ORNAMENT for e in elements[2 * len(project.cells) :])


def test_project_equality_ignores_edit_order_but_not_palette_order():
    a = Project(3, 3, colours=[RED, BLUE])
    b = Project(3, 3, colours=[RED, BLUE])
    a.set_cell(0, 0, "red")
    a.set_cell(2, 2, "blue")
    b.set_cell(2, 2, "blue")
    b.set_cell(0, 0, "red")
    assert a == b
    assert Project(3, 3, colours=[BLUE, RED]) != Project(3, 3, colours=[RED, BLUE])
