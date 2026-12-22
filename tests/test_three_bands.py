"""The ``three_bands`` fixture: three vertical red bands, a border of hearts down each side and a band of rosettes.

``fixtures/three_bands.txt`` is the source of truth, read from a rendered
picture of the stitches; ``three_bands.json`` is generated from it by
``tools/make_three_bands.py`` with the serializer. The picture is cut off at
the top and bottom. Each band has its own symmetry: the borders repeat every
19 rows and the middle band every 28, each with mirrors across its rows; the
two borders mirror each other, but the middle band has no left-right mirror.
No row is empty, so the grid is one band of rows (SPEC 6.2).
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
from stitchroute.routing import route_project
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


def test_routing_is_deterministic():
    first = route_project(serialization.load(JSON))
    second = route_project(serialization.load(JSON))
    assert dumps_route(first) == dumps_route(second)
