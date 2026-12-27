"""A chart drawn one pixel a cross, as a project (amendment 23): the background, the threads, cropping, the
command line."""

import dataclasses

import pytest

from stitchroute import cli
from stitchroute.core import serialization
from stitchroute.core.errors import ModelError
from stitchroute.core.invariants import validate_route
from stitchroute.core.model import FIRST_COLOUR, SYMBOL_SHAPES
from stitchroute.flosses import catalogue
from stitchroute.picture_import import import_picture, import_picture_file
from stitchroute.pictures import Picture
from stitchroute.routing import route_project

KEY = {
    ".": (255, 255, 255, 255),
    "#": (0, 0, 0, 255),
    "r": (189, 17, 54, 255),  # DMC 321 exactly
    "R": (190, 17, 54, 255),  # a shade off it
    "y": (255, 227, 0, 255),
    "g": (220, 220, 220, 255),
    " ": (0, 0, 0, 0),
}


def picture(*rows: str) -> Picture:
    return Picture(len(rows[0]), len(rows), bytes(v for row in rows for ch in row for v in KEY[ch]))


def cells(project) -> dict[tuple[int, int], str]:
    return {(c.x, c.y): c.colour_id for c in project.cells}


def test_black_on_white_is_the_black_a_new_project_starts_with_on_an_empty_ground():
    result = import_picture(picture("....", ".##.", "..#."), "Chart")
    p = result.project
    assert (p.name, p.width, p.height, p.fabric_count) == ("Chart", 4, 3, 14)
    assert p.colours == (FIRST_COLOUR,)
    assert cells(p) == {(1, 1): "black", (2, 1): "black", (2, 2): "black"}
    assert result.background == "#ffffff" and result.offset == (0, 0)
    assert result.summary() == (
        "4 x 3 cells, 3 crosses in 1 colour: Black (DMC 310) for #000000, 3, difference 0.0; background #ffffff"
    )


def test_colours_take_the_nearest_thread_most_crosses_first_with_symbols_in_order():
    result = import_picture(picture("rrr#", "ry#."), "Chart")
    first, second, third = result.project.colours
    assert (first.name, first.id, first.rgb) == ("Red", "red", "#bd1136")
    assert (first.dmc_code, first.anchor_code) == ("321", "47")
    assert second == dataclasses.replace(FIRST_COLOUR, symbol=SYMBOL_SHAPES[1])  # the app's black, second symbol
    assert (first.symbol, third.symbol) == (SYMBOL_SHAPES[0], SYMBOL_SHAPES[2])
    assert [m.crosses for m in result.matches] == [4, 2, 1] and third.dmc_code in {f.number for f in catalogue()}
    assert result.matches[0].difference == 0


def test_two_colours_nearest_the_same_thread_still_get_threads_of_their_own():
    result = import_picture(picture("rrR", "r.R"), "Chart")
    red, other = result.project.colours
    assert red.dmc_code == "321" and other.dmc_code != "321"
    assert result.matches[1].picture_rgb == "#be1136" and result.matches[1].difference > 0


def test_the_background_is_the_lightest_colour_unless_the_picture_has_transparent_pixels():
    assert import_picture(picture("grg", "g#g"), "Chart").background == "#dcdcdc"  # grey paper (L* 87.8)
    assert import_picture(picture("gyg", "g#g"), "Chart").background == "#ffe300"  # yellow is lighter (L* 90.0)
    with_holes = import_picture(picture(" . ", ".#."), "Chart")
    assert with_holes.background is None  # white is stitched: the transparent pixels are the ground
    white, black = with_holes.project.colours
    assert (white.name, white.dmc_code, white.id, black.id) == ("Snow White", "B5200", "snow-white", "black")
    assert cells(with_holes.project) == {(1, 0): "snow-white", (0, 1): "snow-white", (2, 1): "snow-white",
                                         (1, 1): "black"}


def test_the_background_can_be_given_or_switched_off():
    chart = picture("g#", "rg")
    assert cells(import_picture(chart, "C", background="#dcdcdc").project) == {(1, 0): "black", (0, 1): "red"}
    assert len(import_picture(chart, "C", background="none").project.cells) == 4
    with pytest.raises(ModelError, match="no pixel of the background colour #00ff00; its colours are #dcdcdc"):
        import_picture(chart, "C", background="#0f0")
    with pytest.raises(ModelError, match="is not a colour"):
        import_picture(chart, "C", background="paper")


def test_pictures_that_cannot_be_charts_are_refused():
    with pytest.raises(ModelError, match="nothing but its background colour #ffffff"):
        import_picture(picture("...", "..."), "Chart")
    with pytest.raises(ModelError, match="nothing but transparent pixels"):
        import_picture(picture("  "), "Chart")
    n = len(SYMBOL_SHAPES) + 1
    many = Picture(n, 1, bytes(v for i in range(n) for v in (3 * i, 0, 255 - 3 * i, 255)))
    with pytest.raises(ModelError, match=f"{n} colours besides the background, more than the {len(SYMBOL_SHAPES)}"):
        import_picture(many, "Chart", background="none")


def test_cropping_drops_the_margins_and_says_where_the_grid_began():
    result = import_picture(picture(".....", "..#..", "...#.", "....."), "Chart", crop=True)
    p = result.project
    assert (p.width, p.height, result.offset) == (2, 2, (2, 1))
    assert cells(p) == {(0, 0): "black", (1, 1): "black"}


def test_a_picture_file_becomes_a_project_named_after_it_that_saves_and_routes(tmp_path):
    from test_pictures import TABLE, gif

    path = tmp_path / "rose 3.gif"
    path.write_bytes(gif((4, 2), (0, 0, 4, 2), TABLE, [1, 0, 0, 1, 2, 2, 0, 1]))
    result = import_picture_file(path, fabric_count=16)
    p = result.project
    assert (p.name, p.fabric_count, len(p.cells)) == ("rose 3", 16, 5)
    saved = tmp_path / "rose 3.stitchroute.json"
    serialization.save(p, saved)
    again = serialization.load(saved)
    assert cells(again) == cells(p) and again.colours == p.colours
    assert not validate_route(again, route_project(again))
    assert import_picture_file(path, name="Rose").project.name == "Rose"


def test_the_command_line_writes_the_project_and_says_what_it_made(tmp_path, capsys):
    from test_pictures import TABLE, gif

    path = tmp_path / "8.gif"
    path.write_bytes(gif((3, 3), (0, 0, 3, 3), TABLE, [1, 1, 1, 1, 0, 1, 1, 2, 1]))
    out = tmp_path / "gyergyoi 08.stitchroute.json"
    assert cli.main(["import-picture", str(path), "-o", str(out), "--name", "gyergyoi 08", "--crop"]) == 0
    printed, err = capsys.readouterr()
    assert printed.startswith(f"{out}: 1 x 2 cells, 2 crosses in 2 colours: Black (DMC 310) for #000000, 1,")
    assert err == ""
    project = serialization.load(out)
    assert (project.name, project.width, project.height) == ("gyergyoi 08", 1, 2)
    assert cli.main(["validate", str(out)]) == 0


def test_the_command_line_reports_pictures_it_cannot_use(tmp_path, capsys):
    out = tmp_path / "out.json"
    text = tmp_path / "notes.gif"
    text.write_text("not a picture")
    assert cli.main(["import-picture", str(text), "-o", str(out)]) == 1
    assert "cannot make a project of it: not a GIF, PNG or BMP picture" in capsys.readouterr().err
    assert cli.main(["import-picture", str(tmp_path / "missing.png"), "-o", str(out)]) == 2
    assert "cannot read" in capsys.readouterr().err
    assert cli.main(["import-picture", str(text), "-o", str(out), "--fabric-count", "0"]) == 2
    assert not out.exists()
