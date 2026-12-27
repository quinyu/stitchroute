import dataclasses
import itertools

import pytest

from stitchroute.core.errors import ModelError
from stitchroute.core.geometry import Diagonal
from stitchroute.core.model import (
    SYMBOL_SHAPES,
    Cell,
    Colour,
    OpenRepeatRouting,
    Ornament,
    OrnamentKind,
    Project,
    RouteSettings,
    RoutingMode,
    SegmentKind,
    SegmentRole,
    SymmetryInfo,
)
from support import BLUE, GOLD, RED, H, two_colour_project

DIAG, ORTHO = OrnamentKind.DIAGONAL, OrnamentKind.ORTHOGONAL

# -- colours ------------------------------------------------------------------


def test_colour_fields():
    colour = Colour("c1", "Red", "#FF8000", "circle", "321")
    assert colour.rgb == "#ff8000"
    assert colour.rgb_tuple == (255, 128, 0)
    assert colour.dmc_code == "321" and colour.anchor_code is None
    assert Colour("c2", "Blue", "#0000ff", "square").dmc_code is None
    assert Colour("c3", "Red", "#bd1136", "circle", None, "47").anchor_code == "47"


@pytest.mark.parametrize(
    "args",
    [
        ("", "x", "#000000", "circle"),
        ("has space", "x", "#000000", "circle"),
        ("-leading", "x", "#000000", "circle"),
        ("c", "x", "000000", "circle"),
        ("c", "x", "#00000", "circle"),
        ("c", "x", "#gg0000", "circle"),
        ("c", "x", "#000000", "X"),  # symbols are shape names, not characters
        ("c", "x", "#000000", "Circle"),
        ("c", "x", "#000000", "circle", ""),
        ("c", "x", "#000000", "circle", " 321"),
        ("c", "x", "#000000", "circle", 321),
        ("c", "x", "#000000", "circle", "321", ""),
        ("c", "x", "#000000", "circle", "321", "47 "),
        ("c", "x", "#000000", "circle", "321", 47),
        ("c", "x", "#000000", "circle", None, "x" * 17),
        ("c", 3, "#000000", "circle"),
    ],
)
def test_colour_rejects_bad_fields(args):
    with pytest.raises(ModelError):
        Colour(*args)


def test_symbol_list_is_fixed():
    """Amendment 30: 78 shapes, today's twelve among them (files name their symbols), simplest first."""
    assert len(SYMBOL_SHAPES) == len(set(SYMBOL_SHAPES)) == 78
    assert SYMBOL_SHAPES[:6] == ("solid_star", "square", "dot", "solid_square", "diamond", "solid_triangle_down")
    twelve = ("circle", "square", "diamond", "triangle_up", "triangle_down", "triangle_left", "triangle_right",
              "plus", "cross", "star", "hexagon", "heart")
    assert set(twelve) <= set(SYMBOL_SHAPES)


def test_palette_rules():
    project = Project(4, 4, colours=[RED, BLUE])
    with pytest.raises(ModelError, match="already in the palette"):
        project.add_colour(Colour("red", "Other red", "#ff0000", "star"))
    with pytest.raises(ModelError, match="symbol 'circle'"):
        project.add_colour(Colour("pink", "Pink", "#ff8888", "circle"))
    assert project.free_symbols()[:2] == ("solid_star", "dot")  # RED and BLUE have circle and square

    project.update_colour(Colour("blue", "Navy", "#000080", "square"))
    assert project.colour("blue").name == "Navy"
    assert [c.id for c in project.colours] == ["red", "blue"]  # position kept

    project.set_cell(0, 0, "red")
    with pytest.raises(ModelError, match="still used"):
        project.remove_colour("red")
    project.remove_colour("blue")
    with pytest.raises(ModelError, match="unknown colour"):
        project.colour("blue")


def test_palette_is_limited_to_the_symbol_list():
    project = Project(2, 2)
    for i, symbol in enumerate(SYMBOL_SHAPES):
        project.add_colour(Colour(f"c{i}", f"Colour {i}", "#101010", symbol))
    assert project.free_symbols() == ()
    with pytest.raises(ModelError, match="limited to 78 colours"):
        project.add_colour(Colour("extra", "Extra", "#202020", "circle"))


# -- project ----------------------------------------------------------------


def test_fabric_count():
    project = Project(3, 3)
    assert project.fabric_count == 14
    project.fabric_count = 18
    assert project.fabric_count == 18
    for bad in (0, -1, 14.0, True):
        with pytest.raises(ModelError):
            project.fabric_count = bad
        with pytest.raises(ModelError):
            Project(3, 3, fabric_count=bad)


@pytest.mark.parametrize("size", [(0, 5), (5, 0), (2001, 1), (True, 3)])
def test_project_size_limits(size):
    with pytest.raises(ModelError):
        Project(*size)


def test_symmetry_is_reserved_and_cleared_by_pattern_edits():
    project = Project(4, 4, colours=[RED, GOLD])
    assert project.symmetry is None
    edits = [
        lambda: project.set_cell(0, 0, "red"),
        lambda: project.clear_cell(0, 0),
        lambda: project.add_ornament(Ornament("o1", ORTHO, "gold", H(0, 0), H(1, 0))),
        lambda: project.remove_ornament("o1"),
    ]
    for edit in edits:
        project.symmetry = SymmetryInfo()
        edit()
        assert project.symmetry is None
    with pytest.raises(ModelError):
        project.symmetry = "mirror"  # type: ignore[assignment]


# -- cells and the global over-diagonal ----------------------------------------


def test_cell_has_no_orientation_of_its_own():
    """The over/under orientation exists only once, in RouteSettings."""
    assert [f.name for f in dataclasses.fields(Cell)] == ["x", "y", "colour_id"]
    with pytest.raises(TypeError):
        Cell(0, 0, "red", over_diagonal=Diagonal.SLASH)  # type: ignore[call-arg]


@pytest.mark.parametrize("over", list(Diagonal))
def test_every_cross_uses_the_project_over_diagonal(over):
    project = two_colour_project()
    project.route_settings = project.route_settings.replace(over_diagonal=over)
    crosses = [s for s in project.segments() if s.kind is SegmentKind.FULL_CROSS_DIAGONAL]
    assert len(crosses) == 2 * len(project.cells)
    for segment in crosses:
        expected = over if segment.role is SegmentRole.OVER else over.other
        assert segment.orientation is expected
        assert segment.holes == expected.hole_pair(*segment.cell)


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


def test_the_cells_are_kept_in_order_until_a_cross_is_placed_or_removed():
    """Amendment 29: :attr:`Project.cells` is sorted once, and again only after a cross changes."""
    project = Project(4, 3, colours=[RED, BLUE])
    project.set_cell(2, 1, "red")
    project.set_cell(0, 2, "red")
    first = project.cells
    assert project.cells is first
    project.set_cell(1, 0, "blue")
    assert project.cells == (Cell(1, 0, "blue"), Cell(2, 1, "red"), Cell(0, 2, "red"))
    project.set_cell(1, 0, "red")  # a repaint
    assert project.cells[0] == Cell(1, 0, "red")
    kept = project.cells
    assert project.clear_cell(3, 2) is None and project.cells is kept  # nothing there: nothing changes
    assert project.clear_cell(2, 1) == Cell(2, 1, "red")
    assert project.cells == (Cell(1, 0, "red"), Cell(0, 2, "red"))


# -- ornaments: length and stated kind ------------------------------------------

ONE_STEP_OFFSETS = [(dx, dy) for dx, dy in itertools.product((-1, 0, 1), repeat=2) if (dx, dy) != (0, 0)]


@pytest.mark.parametrize("offset", ONE_STEP_OFFSETS)
def test_every_one_step_ornament_is_accepted_with_its_kind(offset):
    kind = DIAG if 0 not in offset else ORTHO
    ornament = Ornament("o", kind, "red", H(2, 2), H(2, 2).offset(*offset))
    assert ornament.kind is kind
    with pytest.raises(ModelError, match="declared"):
        Ornament("o", ORTHO if kind is DIAG else DIAG, "red", H(2, 2), H(2, 2).offset(*offset))


@pytest.mark.parametrize("offset", [(0, 0), (2, 0), (0, -2), (2, 1), (1, 2), (2, 2), (-3, 0)])
@pytest.mark.parametrize("kind", [DIAG, ORTHO])
def test_longer_or_empty_ornaments_are_refused(offset, kind):
    with pytest.raises(ModelError, match="not a single step"):
        Ornament("o", kind, "red", H(3, 3), H(3, 3).offset(*offset))


def test_ornament_fields():
    ornament = Ornament("o7", DIAG, "red", H(2, 2), H(1, 1))
    assert (ornament.p1, ornament.p2) == (H(1, 1), H(2, 2))  # canonical order
    assert ornament == Ornament("o7", DIAG, "red", H(1, 1), H(2, 2))
    assert ornament.diagonal_cell() == ((1, 1), Diagonal.BACKSLASH)
    assert ornament.orientation is Diagonal.BACKSLASH
    assert ornament.role is SegmentRole.ORNAMENT
    assert Ornament("o8", ORTHO, "red", H(0, 0), H(0, 1)).orientation is None
    with pytest.raises(ModelError):
        Ornament("bad id", ORTHO, "red", H(0, 0), H(0, 1))
    with pytest.raises(ModelError):
        Ornament("o9", "orthogonal", "red", H(0, 0), H(0, 1))  # type: ignore[arg-type]


# -- ornaments: placement and conflicts --------------------------------------------


def test_ornament_placement_rules():
    project = Project(4, 4, colours=[RED, GOLD])
    project.set_cell(1, 1, "red")

    # Orthogonal ornaments may border full crosses, and may share holes with each other.
    project.add_ornament(Ornament("top", ORTHO, "gold", H(1, 1), H(2, 1)))
    project.add_ornament(Ornament("side", ORTHO, "gold", H(2, 1), H(2, 2)))

    # No two ornaments on the same hole pair, even in another colour.
    with pytest.raises(ModelError, match="repeats ornament top"):
        project.add_ornament(Ornament("again", ORTHO, "red", H(2, 1), H(1, 1)))
    # Ornament ids are unique.
    with pytest.raises(ModelError, match="already used"):
        project.add_ornament(Ornament("top", ORTHO, "gold", H(0, 0), H(0, 1)))

    # A diagonal ornament may not sit in a full-cross cell.
    for diagonal in Diagonal:
        pair = diagonal.hole_pair(1, 1)
        with pytest.raises(ModelError, match="has a full cross"):
            project.add_ornament(Ornament("d", DIAG, "gold", pair.a, pair.b))

    # At most one diagonal ornament per cell.
    pair = Diagonal.SLASH.hole_pair(3, 3)
    project.add_ornament(Ornament("d1", DIAG, "gold", pair.a, pair.b))
    other = Diagonal.BACKSLASH.hole_pair(3, 3)
    with pytest.raises(ModelError, match="already holds diagonal ornament d1"):
        project.add_ornament(Ornament("d2", DIAG, "gold", other.a, other.b))
    with pytest.raises(ModelError, match="repeats ornament d1"):
        project.add_ornament(Ornament("d3", DIAG, "red", pair.b, pair.a))

    # A full cross may not be placed over a diagonal ornament.
    with pytest.raises(ModelError, match="diagonal ornament d1"):
        project.set_cell(3, 3, "red")

    # Bounds and colour.
    with pytest.raises(ModelError, match="outside"):
        project.add_ornament(Ornament("out", ORTHO, "gold", H(4, 4), H(5, 4)))
    with pytest.raises(ModelError, match="outside"):
        project.add_ornament(Ornament("out", ORTHO, "gold", H(0, 0), H(-1, 0)))
    with pytest.raises(ModelError, match="unknown colour"):
        project.add_ornament(Ornament("c", ORTHO, "green", H(0, 0), H(0, 1)))

    # Holes on the far border are inside the grid; removal is by id.
    project.add_ornament(Ornament("edge", ORTHO, "gold", H(4, 3), H(4, 4)))
    assert project.ornament("edge").p2 == H(4, 4)
    assert project.remove_ornament("edge").id == "edge"
    with pytest.raises(ModelError, match="unknown ornament"):
        project.remove_ornament("edge")
    assert [o.id for o in project.ornaments] == ["top", "side", "d1"]  # canonical order


# -- route settings ---------------------------------------------------------


def test_route_settings_defaults_match_the_spec():
    settings = RouteSettings()
    assert dataclasses.asdict(settings) == {
        "over_diagonal": Diagonal.BACKSLASH,
        "routing_mode": RoutingMode.PERFECT,
        "diagonal_penalty": 4,
        "long_jump_penalty": 1,
        "empty_cell_penalty": 1,
        "thread_break_cost": 10,
        "colour_change_cost": 2,
        "max_travel_length": None,
        "open_repeats": OpenRepeatRouting.UNIT_BY_UNIT,
    }
    assert settings.under_diagonal is Diagonal.SLASH
    assert settings.replace(over_diagonal=Diagonal.SLASH).under_diagonal is Diagonal.BACKSLASH


def test_thread_break_only_when_travel_costs_strictly_more():
    settings = RouteSettings()
    assert settings.breaks_thread(travel_cost=10, travel_length=9) is False  # equal: continue
    assert settings.breaks_thread(travel_cost=11, travel_length=1) is True
    assert settings.breaks_thread(travel_cost=1000, travel_length=1000) is True
    assert settings.breaks_thread(travel_cost=9, travel_length=1000) is False  # no hard maximum by default
    limited = settings.replace(max_travel_length=3)
    assert limited.breaks_thread(travel_cost=4, travel_length=3) is False
    assert limited.breaks_thread(travel_cost=4, travel_length=4) is True
    with pytest.raises(ModelError):
        settings.breaks_thread(travel_cost=1.5, travel_length=1)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "changes",
    [
        {"over_diagonal": "backslash"},
        {"routing_mode": RoutingMode.CROSS_FIRST},
        {"routing_mode": "perfect"},
        {"diagonal_penalty": 0},
        {"long_jump_penalty": -1},
        {"empty_cell_penalty": 1.0},
        {"thread_break_cost": True},
        {"colour_change_cost": -2},
        {"max_travel_length": 0},
        {"max_travel_length": 2.5},
        {"open_repeats": "out_and_back"},
    ],
)
def test_route_settings_reject_bad_values(changes):
    with pytest.raises(ModelError):
        RouteSettings().replace(**changes)


def test_cross_first_is_reserved():
    with pytest.raises(ModelError, match="reserved and not implemented"):
        RouteSettings(routing_mode=RoutingMode.CROSS_FIRST)


# -- derived views and equality -------------------------------------------------


def test_segments_canonical_listing():
    project = two_colour_project()
    segments = project.segments()
    n = 2 * len(project.cells)
    assert len(segments) == n + len(project.ornaments)
    assert len({s.holes for s in segments}) == len(segments)  # one segment per hole pair
    assert all(s.p1 < s.p2 for s in segments)
    assert [s.role for s in segments[:n]] == [SegmentRole.UNDER, SegmentRole.OVER] * len(project.cells)
    assert [s.cell for s in segments[:n:2]] == [c.position for c in project.cells]
    ornaments = segments[n:]
    assert [(s.kind, s.role, s.cell) for s in ornaments] == [(SegmentKind.ORNAMENT, SegmentRole.ORNAMENT, None)] * 2
    assert [s.orientation for s in ornaments] == [Diagonal.BACKSLASH, None]  # row 1 before row 2


def test_project_equality_ignores_edit_order_and_symmetry_but_not_palette_order():
    a = Project(3, 3, colours=[RED, BLUE])
    b = Project(3, 3, colours=[RED, BLUE])
    a.set_cell(0, 0, "red")
    a.set_cell(2, 2, "blue")
    b.set_cell(2, 2, "blue")
    b.set_cell(0, 0, "red")
    a.symmetry = SymmetryInfo()
    assert a == b
    assert Project(3, 3, colours=[BLUE, RED]) != Project(3, 3, colours=[RED, BLUE])
    assert Project(3, 3, fabric_count=16) != Project(3, 3)
