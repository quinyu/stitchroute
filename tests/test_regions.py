"""Regions and selections: parts of a pattern routed each on its own (SPEC amendment 28)."""

import json

import pytest
from support import BLUE, RED, H

from stitchroute import cli
from stitchroute.core import serialization
from stitchroute.core.errors import ModelError, ProjectFormatError
from stitchroute.core.invariants import validate_route
from stitchroute.core.model import Ornament, OrnamentKind, Project, Region, RepeatAxis, RepeatKind, Stretch
from stitchroute.editing import EditSession, cropped
from stitchroute.routing.compile import check_compiled
from stitchroute.routing.engine import route_project
from stitchroute.routing.regions import (
    REST,
    ornament_cells,
    region_project,
    route_cells,
    route_region,
    selection_project,
)
from stitchroute.selection import (
    brush,
    lasso,
    next_region_name,
    outline,
    rectangle,
    shape_at,
    shapes,
    split_regions,
)

COLOURS = {"r": "red", "b": "blue"}

#: Two "letters" and a dot: an A-like shape, an O with a hollow middle, and a lone blue cross under the A.
PAGE = [
    "..r.....rrrr...",
    ".r.r....r..r...",
    ".rrr....r..r...",
    ".r.r....rrrr...",
    "...............",
    "..b............",
]


def draw(rows: list[str], width: int | None = None, height: int | None = None) -> Project:
    p = Project(width or len(rows[0]), height or len(rows), colours=[RED, BLUE])
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in COLOURS:
                p.set_cell(x, y, COLOURS[ch])
    return p


def box(x0: int, y0: int, x1: int, y1: int) -> frozenset:
    """Cells x0..x1, y0..y1, both included."""
    return frozenset((x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1))


def page_with_regions() -> Project:
    p = draw(PAGE)
    p.add_ornament(Ornament("o1", OrnamentKind.ORTHOGONAL, "blue", H(8, 4), H(9, 4)))  # under the O
    p.add_ornament(Ornament("o2", OrnamentKind.ORTHOGONAL, "blue", H(9, 4), H(10, 4)))
    p.regions = [Region("A", box(0, 0, 4, 3)), Region("O", box(7, 0, 12, 4))]
    return p


def checked(project: Project, route) -> None:
    assert validate_route(project, route) == ()
    assert check_compiled(route) == ()


# -- the model -----------------------------------------------------------------------


@pytest.mark.parametrize("name", ["", " A", "A ", "x" * 33, "A\nB", "A\tB"])
def test_a_region_name_must_be_one_to_32_characters_without_spaces_at_the_ends_or_control_characters(name):
    with pytest.raises(ModelError):
        Region(name, frozenset({(0, 0)}))


def test_a_region_takes_cells_counted_from_0_and_at_least_one():
    with pytest.raises(ModelError, match="takes no cells"):
        Region("A", frozenset())
    with pytest.raises(ModelError, match="count from 0"):
        Region("A", frozenset({(-1, 0)}))
    assert Region("Ё", [[1, 2], (3, 4)]).cells == frozenset({(1, 2), (3, 4)})
    assert Region("A", box(2, 1, 3, 2) | {(5, 1)}).runs() == ((1, 2, 3), (1, 5, 5), (2, 2, 3))
    assert Region("A", box(2, 1, 3, 2)).bounds() == (2, 1, 4, 3)


def test_regions_lie_on_the_grid_apart_and_with_names_of_their_own():
    p = draw(PAGE)
    with pytest.raises(ModelError, match="outside"):
        p.regions = [Region("A", {(15, 0)})]
    with pytest.raises(ModelError, match="in both region 'A' and 'B'"):
        p.regions = [Region("A", box(0, 0, 2, 2)), Region("B", box(2, 2, 3, 3))]
    with pytest.raises(ModelError, match="two regions are named"):
        p.regions = [Region("A", {(0, 0)}), Region("A", {(1, 1)})]
    p.regions = [Region("A", {(0, 0)})]
    q = draw(PAGE)
    assert p != q
    q.regions = [Region("A", {(0, 0)})]
    assert p == q


def test_a_pattern_has_regions_or_open_repeats_not_both():
    p = draw(PAGE)
    p.regions = [Region("A", {(0, 0)})]
    with pytest.raises(ModelError, match="no open repeats"):
        p.stretches = [Stretch(RepeatAxis.ACROSS, RepeatKind.CLEAN, 0, 4)]
    p.regions = []
    p.stretches = [Stretch(RepeatAxis.ACROSS, RepeatKind.CLEAN, 0, 4)]
    with pytest.raises(ModelError, match="no regions"):
        p.regions = [Region("A", {(0, 0)})]


# -- the file format -----------------------------------------------------------------


def test_regions_are_saved_as_runs_in_schema_version_7_and_read_back():
    p = page_with_regions()
    text = serialization.dumps(p)
    data = json.loads(text)
    assert data["schema_version"] == 7
    assert data["regions"][0] == {"name": "A", "rows": [[0, 0, 4], [1, 0, 4], [2, 0, 4], [3, 0, 4]]}
    back = serialization.loads(text)
    assert back == p and serialization.dumps(back) == text


def test_a_project_without_regions_is_written_as_before():
    data = json.loads(serialization.dumps(draw(PAGE)))
    assert data["schema_version"] == 5 and "regions" not in data


@pytest.mark.parametrize(
    "rows, problem",
    [
        ([[1, 0, 2], [0, 0, 2]], "row by row"),
        ([[0, 0, 2], [0, 3, 4]], "as long as it goes"),
        ([[0, 3, 1]], "no smaller"),
        ([[0, 0]], "expected [y, first x, last x]"),
        ([[0, 0, 99]], "outside"),
    ],
)
def test_badly_written_regions_are_refused(rows, problem):
    data = json.loads(serialization.dumps(page_with_regions()))
    data["regions"][0]["rows"] = rows
    with pytest.raises(ProjectFormatError) as info:
        serialization.project_from_dict(data)
    assert any(problem in p for p in info.value.problems), info.value.problems


def test_regions_need_schema_version_7_and_are_left_out_when_there_are_none():
    data = json.loads(serialization.dumps(page_with_regions()))
    data["schema_version"] = 6
    with pytest.raises(ProjectFormatError, match="schema version 6 has no regions"):
        serialization.project_from_dict(data)
    data["schema_version"] = 7
    data["regions"] = []
    with pytest.raises(ProjectFormatError, match="leave it out"):
        serialization.project_from_dict(data)


def test_cropping_moves_regions_and_drops_one_left_with_no_cells():
    p = page_with_regions()
    p.regions = [*p.regions, Region("far", {(14, 5)})]
    q = cropped(p, 1, 0, 13, 6)
    assert [r.name for r in q.regions] == ["A", "O"]
    assert q.regions[0].cells == box(0, 0, 3, 3)
    assert q.regions[1].cells == box(6, 0, 11, 4)


# -- editing ---------------------------------------------------------------------------


def test_making_a_region_takes_its_cells_from_the_others_and_undoes_as_one_step():
    session = EditSession(page_with_regions())
    gone = session.make_region(box(7, 0, 12, 4), "Big O")
    assert gone == ["O"]
    assert [r.name for r in session.project.regions] == ["A", "Big O"]
    session.add_to_region(1, box(0, 3, 4, 3))
    assert session.project.regions[0].cells == box(0, 0, 4, 2)
    session.remove_from_regions(box(0, 0, 4, 2))
    assert [r.name for r in session.project.regions] == ["Big O"]
    session.undo()
    session.undo()
    session.undo()
    assert session.project.regions == page_with_regions().regions


def test_regions_are_renamed_moved_and_deleted_with_undo():
    session = EditSession(page_with_regions())
    with pytest.raises(ModelError, match="already"):
        session.rename_region(0, "O")
    with pytest.raises(ModelError, match="already"):
        session.make_region({(14, 5)}, "A")
    session.rename_region(0, " Ä ")
    assert session.project.regions[0].name == "Ä"
    assert session.move_region(1, -1) and [r.name for r in session.project.regions] == ["O", "Ä"]
    assert not session.move_region(0, -1)
    session.delete_region(0)
    assert [r.name for r in session.project.regions] == ["Ä"]
    while session.can_undo:
        session.undo()
    assert session.project.regions == page_with_regions().regions
    session.redo()
    assert session.project.regions[0].name == "Ä"


# -- routing ---------------------------------------------------------------------------


def test_ornament_cells_are_a_diagonal_ones_cell_or_both_sides_of_a_straight_one():
    assert ornament_cells(Ornament("a", OrnamentKind.DIAGONAL, "red", H(2, 3), H(3, 4))) == ((2, 3),)
    assert ornament_cells(Ornament("b", OrnamentKind.ORTHOGONAL, "red", H(2, 3), H(3, 3))) == ((2, 2), (2, 3))
    assert ornament_cells(Ornament("c", OrnamentKind.ORTHOGONAL, "red", H(2, 3), H(2, 4))) == ((1, 3), (2, 3))


def test_a_pattern_with_regions_is_routed_region_by_region_then_the_rest():
    p = page_with_regions()
    route = route_project(p)
    checked(p, route)
    regions = [t.region for t in route.threads]
    assert regions == sorted(regions, key=lambda r: ["A", "O", None].index(r))
    assert set(regions) == {"A", "O", None}
    # each thread stitches only its region's stitches, and none travels out of its part
    owner = {c: r.name for r in p.regions for c in r.cells}
    for thread in route.threads:
        for segment in thread.segments:
            cells = [segment.cell] if segment.cell is not None else [
                c for c in ornament_cells(Ornament("x", OrnamentKind.ORTHOGONAL, "blue", segment.p1, segment.p2))
                if p.contains_cell(*c)
            ]
            assert any(owner.get(c) == thread.region for c in cells)
    assert [d for d in route.diagnostics if d.code == "region_border_stitch"] == []


def test_each_region_is_routed_as_its_stitches_would_be_alone():
    p = page_with_regions()
    route = route_project(p)
    for name in ("A", "O"):
        alone = route_project(region_project(p, name))
        mine = [t for t in route.threads if t.region == name]
        assert [(t.colour_id, t.items) for t in mine] == [(t.colour_id, t.items) for t in alone.threads]
        assert route_region(p, name).threads == tuple(mine)
    rest = [t for t in route.threads if t.region is None]
    p_rest = draw(["." * 15] * 5 + ["..b" + "." * 12])
    assert [t.items for t in rest] == [t.items for t in route_project(p_rest).threads]


def test_diagnostics_and_copied_blocks_name_their_part():
    p = page_with_regions()
    route = route_project(p)
    assert all(d.message.startswith(("region 'A': ", "region 'O': ", f"{REST}: ")) for d in route.diagnostics)
    assert route.symmetry is not None and route.symmetry.info.bands == ()
    assert all(b.startswith(("region 'A': ", "region 'O': ", f"{REST}: ")) for b in route.symmetry.copied_blocks)


def test_a_straight_ornament_between_two_regions_goes_with_the_first_and_is_reported():
    p = draw(["rb"])
    p.add_ornament(Ornament("o1", OrnamentKind.ORTHOGONAL, "red", H(1, 0), H(1, 1)))
    p.regions = [Region("right", {(1, 0)}), Region("left", {(0, 0)})]
    route = route_project(p)
    checked(p, route)
    (note,) = [d for d in route.diagnostics if d.code == "region_border_stitch"]
    assert "goes with 'right'" in note.message
    holder = [t for t in route.threads if any(s.cell is None for s in t.segments)]
    assert [t.region for t in holder] == ["right"]


def test_a_route_by_regions_is_written_as_route_version_4_and_read_back():
    route = route_project(page_with_regions())
    text = serialization.dumps_route(route)
    assert json.loads(text)["schema_version"] == 4
    assert '"region": "A"' in text
    back = serialization.loads_route(text)
    assert back == route and serialization.dumps_route(back) == text
    plain = serialization.dumps_route(route_project(draw(PAGE)))
    assert json.loads(plain)["schema_version"] == 3 and '"region"' not in plain


def test_a_selection_is_routed_alone_like_a_region():
    p = page_with_regions()
    route, part = route_cells(p, box(0, 0, 4, 3))
    checked(part, route)
    assert [t.items for t in route.threads] == [t.items for t in route_region(p, "A").threads]
    assert all(t.region is None for t in route.threads)
    assert part.regions == () and len(part.cells) == 8


def test_a_selection_takes_crosses_in_it_and_ornaments_through_or_along_its_cells():
    p = draw(PAGE)
    p.add_ornament(Ornament("o1", OrnamentKind.ORTHOGONAL, "blue", H(8, 4), H(9, 4)))
    p.add_ornament(Ornament("o2", OrnamentKind.DIAGONAL, "red", H(5, 5), H(6, 6)))
    part = selection_project(p, box(8, 4, 8, 4))
    assert part.cells == () and [o.id for o in part.ornaments] == ["o1"]
    part = selection_project(p, {(5, 5), (2, 5)})
    assert [c.position for c in part.cells] == [(2, 5)] and [o.id for o in part.ornaments] == ["o2"]


def test_kept_repeats_go_with_a_part_only_when_wholly_inside_it():
    from stitchroute.core.model import Repeat

    p = draw(["rr.rr.rr"])
    p.repeats = [Repeat(RepeatAxis.ACROSS, RepeatKind.CLEAN, 0, 6, (0, 0), (0, 16))]
    assert selection_project(p, box(0, 0, 7, 0)).repeats == p.repeats
    assert selection_project(p, box(0, 0, 5, 0)).repeats == ()


# -- selections and shapes -----------------------------------------------------------


def test_rectangles_and_brushes_stay_on_the_grid():
    assert rectangle((3, 2), (1, 0), 10, 10) == box(1, 0, 3, 2)
    assert rectangle((-2, -2), (1, 1), 10, 10) == box(0, 0, 1, 1)
    assert brush((5, 5), 1, 10, 10) == {(5, 5)}
    assert brush((5, 5), 2, 10, 10) == box(5, 5, 6, 6)
    assert brush((5, 5), 3, 10, 10) == box(4, 4, 6, 6)
    assert brush((0, 9), 5, 10, 10) == box(0, 7, 2, 9)


def test_a_lasso_takes_the_cells_whose_middles_lie_inside_it():
    assert lasso([(0, 0), (4, 0), (4, 3), (0, 3)], 10, 10) == box(0, 0, 3, 2)
    assert lasso([(0.2, 0.2), (3.9, 0.2), (0.2, 2.9)], 10, 10) == {(0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (0, 2)}
    assert lasso([(1, 1), (2, 2)], 10, 10) == frozenset()
    assert lasso([(-5, -5), (50, -5), (50, 50), (-5, 50)], 3, 2) == box(0, 0, 2, 1)


def test_shapes_join_stitches_with_up_to_gap_empty_cells_between_and_take_what_they_close_in():
    p = draw(PAGE)
    tight = shapes(p, 0)
    assert len(tight) == 3
    a, o, dot = tight
    assert o == box(8, 0, 11, 3)  # the hollow middle closed in
    assert (2, 5) in dot and len(dot) == 1
    loose = shapes(p, 1)
    assert len(loose) == 2 and (2, 5) in loose[0] and (2, 0) in loose[0]
    assert shape_at(p, (9, 1), 0) == o
    assert shape_at(p, (14, 5), 0) == frozenset()
    with pytest.raises(ValueError):
        shapes(p, 6)


def test_shapes_are_numbered_line_by_line():
    p = draw([
        "....r..",
        "r...r..",
        "r......",
        ".......",
        "..r...r",
    ])
    assert [min(s)[0] for s in shapes(p, 0)] == [0, 4, 2, 6]
    regions = split_regions(p, 0, ["a", "3"])
    assert [r.name for r in regions] == ["a", "3", "1", "2"]


def test_a_new_region_is_named_by_the_letter_after_the_last_or_the_first_free_number():
    assert next_region_name([]) == "1"
    assert next_region_name(["А"]) == "Б"
    assert next_region_name(["Б", "В", "A"]) == "B"
    assert next_region_name(["1", "Z", "["]) == "2"
    assert next_region_name(["z", "{"]) == "1"


def test_an_outline_is_the_edges_between_cells_in_and_out():
    assert sorted(outline({(0, 0)})) == sorted([((0, 0), (1, 0)), ((0, 1), (1, 1)), ((0, 0), (0, 1)), ((1, 0), (1, 1))])
    assert len(outline(box(0, 0, 2, 1))) == 10


# -- the command line ----------------------------------------------------------------


def test_split_regions_route_one_region_and_chart_it(tmp_path):
    source = tmp_path / "page.json"
    serialization.save(draw(PAGE), source)
    split = tmp_path / "split.json"
    assert cli.main(["split-regions", str(source), "-o", str(split), "--gap", "1", "--names", "A,O"]) == 0
    assert [r.name for r in serialization.load(split).regions] == ["A", "O"]
    whole, one = tmp_path / "whole.route.json", tmp_path / "o.route.json"
    assert cli.main(["route", str(split), "-o", str(whole)]) == 0
    assert {t.region for t in serialization.load_route(whole).threads} == {"A", "O"}
    assert cli.main(["route", str(split), "--region", "O", "-o", str(one)]) == 0
    assert {t.region for t in serialization.load_route(one).threads} == {"O"}
    assert cli.main(["route", str(split), "--region", "Q", "-o", str(one)]) == 2
    assert cli.main(["split-regions", str(source), "-o", str(split), "--gap", "9"]) == 2
    pytest.importorskip("reportlab")
    assert cli.main(["export-pdf", str(split), str(one), "--region", "O", "-o", str(tmp_path / "o.pdf")]) == 0
    assert cli.main(["export-pdf", str(split), str(one), "-o", str(tmp_path / "x.pdf")]) == 1


def test_the_route_command_keeps_kept_repeats_of_a_project_without_open_repeats(tmp_path):
    from stitchroute.core.model import Repeat

    p = draw(["rr.rr.rr.rr"])
    p.repeats = [Repeat(RepeatAxis.ACROSS, RepeatKind.CLEAN, 0, 6, (0, 0), (0, 22))]
    source, out = tmp_path / "p.json", tmp_path / "r.json"
    serialization.save(p, source)
    assert cli.main(["route", str(source), "-o", str(out)]) == 0
    assert serialization.load_route(out) == route_project(p)
