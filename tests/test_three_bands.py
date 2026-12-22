"""The ``three_bands`` fixture: three vertical red bands, a border of hearts down each side and a band of rosettes.

``fixtures/three_bands.txt`` is the source of truth, read from a rendered
picture of the stitches; ``three_bands.json`` is generated from it by
``tools/make_three_bands.py`` with the serializer. The picture is cut off at
the top and bottom. Each band has its own symmetry: the borders repeat every
19 rows and the middle band every 28, each with mirrors across its rows; the
two borders mirror each other, but the middle band has no left-right mirror.
No row is empty and the whole does not repeat, so detection splits the grid
at its empty columns into seven strips (amendment 9): the two borders and the
middle band's five strips.
"""

import json
from pathlib import Path

import pytest
from support import load_fixture_tool, moves_inside_regions

from stitchroute.core import serialization
from stitchroute.core.geometry import StepKind, step_kind
from stitchroute.core.invariants import validate_route
from stitchroute.core.model import RouteSettings, Segment
from stitchroute.core.serialization import dumps_route
from stitchroute.routing import detect_symmetry, route_project
from stitchroute.routing.compile import check_compiled

FIXTURES = Path(__file__).resolve().parent / "fixtures"
TEXT = FIXTURES / "three_bands.txt"
JSON = FIXTURES / "three_bands.json"
W, H = 131, 76

tool = load_fixture_tool("three_bands")

#: Golden count, derived once from the text grid.
RED = 2225

#: The columns of each band, from the text grid (columns 0, 14-40, 91-116 and 130 are empty).
LEFT, MIDDLE, RIGHT = range(1, 14), range(41, 91), range(117, 130)


@pytest.fixture(scope="module")
def rows():
    return TEXT.read_text(encoding="utf-8").splitlines()


@pytest.fixture(scope="module")
def project():
    return serialization.load(JSON)


@pytest.fixture(scope="module")
def route(project):
    return route_project(project)


def differences(rows, columns, image):
    """The cells of ``columns`` whose image under ``image(x, y)`` is on the grid and differs from them."""
    found = set()
    for y in range(H):
        for x in columns:
            ix, iy = image(x, y)
            if 0 <= ix < W and 0 <= iy < H and rows[iy][ix] != rows[y][x]:
                found.add((x, y))
    return found


# -- the text grid and the generated JSON ------------------------------------------


def test_text_file_parses(rows):
    assert len(rows) == H
    assert all(len(row) == W for row in rows)
    assert set("".join(rows)) == {".", "R"}
    assert tool.parse_grid(TEXT.read_text(encoding="utf-8")) == rows


def test_the_generator_refuses_an_unknown_colour():
    text = TEXT.read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="row 1 has 'K'; only '.' and 'R' are allowed"):
        tool.parse_grid("K" + text[1:])


def test_json_is_generated_from_the_text_by_the_serializer():
    assert JSON.read_text(encoding="utf-8") == tool.generate()


def test_round_trip_reconstructs_the_text_exactly(rows, project):
    assert tool.grid_of(project) == rows


def test_cell_count(rows, project):
    assert sum(cell.colour_id == "red" for cell in project.cells) == RED
    assert "".join(rows).count("R") == RED


def test_palette_settings_and_empty_fields(project):
    assert [(c.id, c.name, c.rgb, c.symbol) for c in project.colours] == [("red", "Red", "#de1b1b", "circle")]
    assert project.name == "three_bands"
    assert (project.width, project.height, project.fabric_count) == (W, H, 14)
    assert project.route_settings == RouteSettings()
    assert project.ornaments == ()
    assert json.loads(JSON.read_text(encoding="utf-8"))["symmetry"] is None


def test_three_bands_of_columns_and_no_empty_row(rows):
    used = [x for x in range(W) if any(row[x] == "R" for row in rows)]
    assert set(used) <= set(LEFT) | set(MIDDLE) | set(RIGHT)
    assert used[0] == LEFT[0] and used[-1] == RIGHT[-1]
    assert {LEFT[-1], MIDDLE[0], MIDDLE[-1], RIGHT[0]} <= set(used)
    assert all("R" in row for row in rows)


def test_the_borders_repeat_every_19_rows_and_mirror_each_other(rows):
    """Each border has mirrors across rows 28 and 37.5 (so every 9.5 rows); the right border is the left one mirrored."""
    for border in (LEFT, RIGHT):
        assert differences(rows, border, lambda x, y: (x, y + 19)) == set()
        assert differences(rows, border, lambda x, y: (x, 56 - y)) == set()
        assert differences(rows, border, lambda x, y: (x, 75 - y)) == set()
        assert all(differences(rows, border, lambda x, y, t=t: (x, y + t)) for t in range(1, 19))
    assert differences(rows, LEFT, lambda x, y: (W - 1 - x, y)) == set()


def test_the_middle_band_repeats_every_28_rows_and_has_no_left_right_mirror(rows):
    """Mirrors across rows 27 and 41 (so every 14 rows); the scrolls turn one way, so no column is a mirror axis."""
    assert differences(rows, MIDDLE, lambda x, y: (x, y + 28)) == set()
    assert differences(rows, MIDDLE, lambda x, y: (x, 54 - y)) == set()
    assert differences(rows, MIDDLE, lambda x, y: (x, 82 - y)) == set()
    assert all(differences(rows, MIDDLE, lambda x, y, t=t: (x, y + t)) for t in range(1, 28))
    for twice_axis in range(2 * MIDDLE[0], 2 * MIDDLE[-1] + 1):
        assert len(differences(rows, MIDDLE, lambda x, y, s=twice_axis: (s - x, y))) >= 850


# -- symmetry and routing -------------------------------------------------------------


def test_detection_splits_the_grid_into_strips_each_with_its_own_repeat(project, route):
    info = detect_symmetry(project)
    assert info == route.symmetry.info
    assert info.global_generators == ()
    found = [
        (b.band_id, b.y_range, b.x_range, [g.id for g in b.route_copy_generators], [g.id for g in b.re_solve_generators])
        for b in info.bands
    ]
    assert found == [
        ("band_0", (0, 76), (1, 14), ["translate_0_19"], ["mirror_h_0_1_38"]),  # left border
        ("band_1", (0, 76), (41, 45), ["translate_0_14"], []),
        ("band_2", (0, 76), (46, 49), ["translate_0_2"], ["mirror_v_2_0_95"]),
        ("band_3", (0, 76), (50, 82), ["translate_0_28"], []),  # the rosettes
        ("band_4", (0, 76), (83, 86), ["translate_0_2"], ["mirror_v_2_0_169"]),
        ("band_5", (0, 76), (87, 91), ["translate_0_14"], []),
        ("band_6", (0, 76), (117, 130), ["translate_0_19"], ["mirror_h_0_1_38"]),  # right border
    ]
    # The borders' mirrors across rows 28 and 37.5 give a composite translation by 19 rows: front, then back.
    assert [b.motif_repeat_type.value for b in info.bands] == ["front_back"] + ["front_front"] * 5 + ["front_back"]
    assert (len(route.symmetry.copied_blocks), len(route.symmetry.re_solved_blocks)) == (262, 18)


def test_every_strip_but_the_lattices_has_copied_blocks(route):
    """A block id ends in its first cell's ``x-y``. The two lattice strips are three chains of crosses one cell
    apart, each running the whole height: no translation maps a chain onto another block, and their mirror is -1."""
    columns = [int(block_id.split("-")[-2]) for block_id in route.symmetry.copied_blocks]
    copied = {
        band.band_id: sum(band.x_range[0] <= x < band.x_range[1] for x in columns) for band in route.symmetry.info.bands
    }
    assert copied == {"band_0": 50, "band_1": 17, "band_2": 0, "band_3": 128, "band_4": 0, "band_5": 17, "band_6": 50}


# -- routing -------------------------------------------------------------------------


def test_route_is_valid_and_perfect_inside_every_block(project, route):
    assert validate_route(project, route) == ()
    assert check_compiled(route) == ()
    assert route.present_colours == ("red",)
    inside = [m for moves in moves_inside_regions(project, route).values() for m in moves]
    assert inside and all(m.length == 1 and step_kind(m.p1, m.p2) is StepKind.ORTHOGONAL for m in inside)


def test_no_thread_crosses_from_one_band_to_another(route):
    """The bands are 26 or more empty columns apart: travel between them always costs more than a thread break."""
    for thread in route.threads:
        xs = {s.cell[0] for s in thread.items if isinstance(s, Segment)}
        assert any(xs <= set(band) for band in (LEFT, MIDDLE, RIGHT))


def test_the_bands_are_stitched_one_after_another_without_long_jumps(route):
    """Left border, middle band, right border; within a band no thread starts more than 23 cells from the last end."""
    bands = []
    for thread in route.threads:
        x = next(s.cell[0] for s in thread.items if isinstance(s, Segment))
        bands.append(next(name for name, band in (("left", LEFT), ("middle", MIDDLE), ("right", RIGHT)) if x in band))
    assert bands == ["left"] * 9 + ["middle"] * 42 + ["right"] * 8
    jumps = []
    for a, b in zip(route.threads, route.threads[1:]):
        end = [s for s in a.items if isinstance(s, Segment)][-1].p2
        start = next(s for s in b.items if isinstance(s, Segment)).p1
        jumps.append(abs(start.x - end.x) + abs(start.y - end.y))
    assert [jumps[8], jumps[50]] == [41, 33]  # from one band to the next
    assert max(jumps[:8] + jumps[9:50] + jumps[51:]) == 23


def test_routing_is_deterministic():
    first = route_project(serialization.load(JSON))
    second = route_project(serialization.load(JSON))
    assert dumps_route(first) == dumps_route(second)
