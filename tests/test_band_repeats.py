"""Open repeats of single bands (SPEC amendment 26): bands of rows (or strips of columns) side by side, each with its
own part and period, all stretched to one length given in cells, the copies filling the part or the whole band and
cut at the far end, the near end or both ends equally.

Every route here is checked against every route invariant and for doubles (each full cross stitched exactly once),
as in ``test_open_repeats``, and routed twice to the same result.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest

from stitchroute.cli import main
from stitchroute.core import serialization
from stitchroute.core.errors import ModelError, ProjectFormatError
from stitchroute.core.geometry import Hole, HolePair
from stitchroute.core.invariants import validate_route
from stitchroute.core.model import (
    MAX_GRID_SIZE,
    Colour,
    OpenRepeatRouting,
    Ornament,
    OrnamentKind,
    Project,
    RepeatAxis,
    RepeatKind,
    Stretch,
    StretchAlign,
)
from stitchroute.core.route import Route, Segment
from stitchroute.core.serialization import dumps_route
from stitchroute.editing import EditSession, crop_box, cropped
from stitchroute.routing import route_project
from stitchroute.routing.compile import check_compiled
from stitchroute.stretch import AxisMap, stretched

ACROSS, DOWN = RepeatAxis.ACROSS, RepeatAxis.DOWN
CLEAN, FLIPPED = RepeatKind.CLEAN, RepeatKind.FLIPPED
START, CENTRE, END = StretchAlign.START, StretchAlign.CENTRE, StretchAlign.END
LEVELS = Path(__file__).resolve().parent / "fixtures" / "levels"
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
    return ["".join(back[c.colour_id] if (c := p.cell_at(x, y)) else "." for x in range(p.width))
            for y in range(p.height)]


def band(axis: RepeatAxis, kind: RepeatKind, start: int, end: int, rows: tuple[int, int] | None, length: int,
         align: StretchAlign = START, whole: int | None = None) -> Stretch:
    """An open repeat stretched to ``length`` cells, its copies filling the whole ``whole`` cells if given."""
    return Stretch(axis, kind, start, end, None, rows, None if whole is None else (0, 2 * whole), align, length)


def assert_every_stitch_once(p: Project, route: Route) -> None:
    fronts = [item for t in route.threads for item in t.items if isinstance(item, Segment)]
    places = Counter((min(s.p1, s.p2), max(s.p1, s.p2)) for s in fronts)
    assert not [k for k, n in places.items() if n > 1], "a front stitch is made twice"
    assert len(fronts) == 2 * len(p.cells) + len(p.ornaments)
    per_cell = Counter(s.cell for s in fronts if s.kind.value != "ornament")
    assert all(per_cell[c.position] == 2 for c in p.cells)


def routed(p: Project, lengths: dict[RepeatAxis, int] | None = None, twice: bool = True) -> tuple[Project, Route]:
    st = stretched(p, lengths=lengths)
    route = route_project(st.project, bands=st.bands)
    assert validate_route(st.project, route) == ()
    assert check_compiled(route) == ()
    assert_every_stitch_once(st.project, route)
    if twice:
        again = stretched(p, lengths=lengths)
        assert dumps_route(route_project(again.project, bands=again.bands)) == dumps_route(route)
    return st.project, route


# -- the model ----------------------------------------------------------------------------------------------------


def test_an_open_repeat_gives_its_copies_or_its_length_and_its_band_and_room_are_checked():
    with pytest.raises(ModelError, match="either how often its part appears or the stitched length, not both"):
        Stretch(ACROSS, CLEAN, 0, 2, 3, length=10)
    with pytest.raises(ModelError, match="either how often"):
        Stretch(ACROSS, CLEAN, 0, 2, None)
    with pytest.raises(ModelError, match="a stitched length is 1 to 2000 cells, not 0"):
        Stretch(ACROSS, CLEAN, 0, 2, None, length=0)
    with pytest.raises(ModelError, match="band must run from a first to a last row or column"):
        Stretch(ACROSS, CLEAN, 0, 2, band=(3, 2))
    with pytest.raises(ModelError, match=r"part \(2 to 6 half cells\) must lie inside the room its copies fill"):
        Stretch(ACROSS, CLEAN, 2, 6, extent=(4, 10))
    with pytest.raises(ModelError, match="fill room from grid line to grid line"):
        Stretch(ACROSS, CLEAN, 2, 6, extent=(1, 10))
    with pytest.raises(ModelError, match="alignment must be a StretchAlign"):
        Stretch(ACROSS, CLEAN, 2, 6, align="centre")
    s = Stretch(DOWN, FLIPPED, 3, 7, None, [1, 4], [1, 9], CENTRE, 20)
    assert (s.band, s.extent, s.room) == ((1, 4), (1, 9), (1, 9))  # lists become tuples
    assert (s.stitched_length(12), s.inserted(12)) == (20, 8)
    assert Stretch(ACROSS, FLIPPED, 1, 5, 3).stitched_length(3) == 11  # as many as the copies say
    assert s.with_length(copies=2) == Stretch(DOWN, FLIPPED, 3, 7, 2, (1, 4), (1, 9), CENTRE)
    assert not Stretch(ACROSS, CLEAN, 0, 2, band=(0, 5)).fits(4, 5)  # a band of rows 0 to 5 on a grid 5 high
    assert Stretch(ACROSS, CLEAN, 0, 2, band=(0, 4)).fits(4, 5)


def test_a_project_keeps_bands_one_way_side_by_side_at_one_length():
    p = draw(["RKRK"] * 6)
    a = band(ACROSS, CLEAN, 0, 4, (0, 2), 10)
    b = band(ACROSS, CLEAN, 0, 2, (3, 5), 10)
    p.stretches = [b, a]
    assert p.stretches == (a, b)  # in order of their bands
    with pytest.raises(ModelError, match="two open repeats cover the same row or column"):
        p.stretches = [a, band(ACROSS, CLEAN, 0, 2, (2, 5), 10)]
    with pytest.raises(ModelError, match=r"one length, not \[10, 12\] cells"):
        p.stretches = [a, band(ACROSS, CLEAN, 0, 2, (3, 5), 12)]
    with pytest.raises(ModelError, match="one way only, with no open repeat the other way"):
        p.stretches = [a, Stretch(DOWN, CLEAN, 0, 2)]
    with pytest.raises(ModelError, match="shares its direction with none of every row or column"):
        p.stretches = [a, Stretch(ACROSS, CLEAN, 0, 2)]
    with pytest.raises(ModelError, match="shorter than the 4 cells the pattern is drawn on"):
        p.stretches = [band(ACROSS, CLEAN, 0, 4, (0, 2), 3)]
    with pytest.raises(ModelError, match="999 copies would make the pattern 3996 cells long; at most 2000"):
        p.stretches = [Stretch(ACROSS, CLEAN, 0, 8, 999, (0, 2))]
    with pytest.raises(ModelError, match=f"a stitched length is 1 to {MAX_GRID_SIZE} cells, not 2001"):
        band(ACROSS, CLEAN, 0, 4, (0, 2), MAX_GRID_SIZE + 1)
    with pytest.raises(ModelError, match="does not fit the 4x6 grid"):
        p.stretches = [band(ACROSS, CLEAN, 0, 4, (0, 6), 10)]
    # Copies and lengths may mix, as long as they come to one length.
    p.stretches = [a, Stretch(ACROSS, CLEAN, 0, 2, 7, (3, 5))]
    assert p.checked_stretches([b]) == (b,) and p.stretches == (a, Stretch(ACROSS, CLEAN, 0, 2, 7, (3, 5)))
    p.stretches = [Stretch(ACROSS, CLEAN, 0, 4, None, length=9)]  # a length for every row is fine too


# -- the file ---------------------------------------------------------------------------------------------------


def test_bands_are_saved_as_schema_6_and_plain_open_repeats_still_as_5(tmp_path):
    p = draw(["RKRK"] * 4, Stretch(ACROSS, FLIPPED, 1, 5, 3))
    assert json.loads(serialization.dumps(p))["schema_version"] == 5
    p.stretches = [band(ACROSS, CLEAN, 0, 4, (0, 1), 10, CENTRE, whole=4), Stretch(ACROSS, CLEAN, 0, 2, 7, (2, 3))]
    doc = json.loads(serialization.dumps(p))
    assert doc["schema_version"] == 6
    assert doc["open_repeats"] == [
        {"axis": "across", "kind": "clean", "start": 0, "end": 4, "band": [0, 1], "extent": [0, 8], "align": "centre",
         "length": 10},
        {"axis": "across", "kind": "clean", "start": 0, "end": 2, "copies": 7, "band": [2, 3]},
    ]
    path = tmp_path / "bands.json"
    serialization.save(p, path)
    assert serialization.load(path).stretches == p.stretches


def test_schema_6_open_repeats_are_read_strictly():
    p = draw(["RKRK"] * 4, band(ACROSS, CLEAN, 0, 4, (0, 1), 10))
    doc = json.loads(serialization.dumps(p))
    doc["open_repeats"][0]["copies"] = 2
    with pytest.raises(ProjectFormatError) as info:
        serialization.project_from_dict(doc)
    assert info.value.problems == ("$.open_repeats[0]: expected one of 'copies' and 'length'",)
    del doc["open_repeats"][0]["copies"], doc["open_repeats"][0]["length"]
    with pytest.raises(ProjectFormatError):
        serialization.project_from_dict(doc)
    doc["open_repeats"][0].update(length=10, align="middle", band=[0])
    with pytest.raises(ProjectFormatError) as info:
        serialization.project_from_dict(doc)
    assert info.value.problems[0].startswith("$.open_repeats[0].band: expected [first, last], got an array")
    assert info.value.problems[1].startswith("$.open_repeats[0].align: expected 'start' or 'centre' or 'end'")


# -- the copies ---------------------------------------------------------------------------------------------------

#: A part of 4 cells, R K G and an empty cell, between two green end pieces.
PIECES = ["GRKG.G"]


def test_a_length_cuts_the_copies_where_it_falls_at_the_far_end_the_near_end_or_both():
    def at(align: StretchAlign, length: int) -> str:
        return grid(stretched(draw(PIECES, band(ACROSS, CLEAN, 2, 10, None, length, align))).project)[0]

    assert at(START, 6) == at(END, 6) == at(CENTRE, 6) == "GRKG.G"  # as drawn
    assert at(START, 12) == "G" + "RKG.RKG.RK" + "G"  # cut at the far end, before its end piece
    assert at(END, 12) == "G" + "G.RKG.RKG." + "G"  # cut at the near end
    assert at(CENTRE, 12) == "G" + ".RKG.RKG.R" + "G"  # as much off each end
    assert at(START, 10) == at(END, 10) == at(CENTRE, 10) == "G" + "RKG.RKG." + "G"  # whole copies: as drawn


def test_centred_flipped_copies_have_a_mirror_line_in_the_middle():
    p = draw(["RK.G", "KK.R"], band(ACROSS, FLIPPED, 1, 7, None, 4, CENTRE, whole=4))
    for length in range(4, 30):
        rows = grid(stretched(p, lengths={ACROSS: length}).project)
        if length % 2:
            assert all(row == row[::-1] for row in rows), (length, rows)
    assert grid(stretched(p, lengths={ACROSS: 13}).project) == ["RK.G.KRK.G.KR", "KK.R.KKK.R.KK"]


def test_the_axis_map_maps_both_ways_with_copies_before_and_after_the_part():
    amap = AxisMap(band(ACROSS, CLEAN, 4, 10, None, 11, CENTRE, whole=6), 6)  # part: columns 2-4 of 0-5
    assert (amap.size, amap.added, amap.room, amap.shift) == (11, 10, (0, 12), 4)  # moved on 2 cells, to centre
    assert [amap.cell_source(i) for i in range(11)] == [4, 2, 3, 4, 2, 3, 4, 2, 3, 4, 2]  # 1 cell off each end
    assert [amap.is_copy(i) for i in range(11)] == [True] * 4 + [False] * 3 + [True] * 4
    assert [amap.display_cell(i) for i in range(6)] == [None, None, 4, 5, 6, None]  # the room around the part: unused
    assert amap.shown_at(2) == [1, 4, 7, 10] and amap.shown_at(0) == []
    assert amap.copy_ranges() == [(0, 4), (7, 11)] and amap.borders() == [2, 8, 14, 20] and amap.cuts() == [0, 22]
    assert amap.band() == (0, 11) and amap.period == 3
    assert AxisMap(band(ACROSS, CLEAN, 4, 10, None, 11, START, whole=6), 6).shift == 0


def test_bands_side_by_side_stretch_each_by_itself_and_the_rows_between_stay_as_drawn():
    rows = ["RKRKRK", "KRKRKR", "RK.RK.", "G....K", "GKRGKR"]
    a = band(ACROSS, CLEAN, 0, 4, (0, 1), 13, whole=6)
    b = band(ACROSS, CLEAN, 0, 6, (2, 2), 13, END, whole=6)
    c = band(ACROSS, FLIPPED, 1, 7, (4, 4), 13, CENTRE, whole=6)
    p = draw(rows, a, b, c)
    p.add_ornament(Ornament("e1", OrnamentKind.ORTHOGONAL, "black", Hole(0, 2), Hole(1, 2)))  # on band a's edge
    p.add_ornament(Ornament("e2", OrnamentKind.ORTHOGONAL, "black", Hole(1, 3), Hole(1, 4)))  # row 3: in no band
    p.add_ornament(Ornament("d1", OrnamentKind.DIAGONAL, "black", Hole(2, 2), Hole(3, 3)))  # band b's empty cell
    st = stretched(p)
    assert grid(st.project) == [
        "RKRKRKRKRKRKR",  # as drawn, cut at the far end
        "KRKRKRKRKRKRK",
        ".RK.RK.RK.RK.",  # cut at the near end: the far end as drawn
        "G....K.......",  # in no band: as drawn
        "GKRGRKGKRGRKG",  # centred about a mirror line
    ]
    lines = {(o.p1, o.p2) for o in st.project.ornaments}
    assert {(Hole(x, 2), Hole(x + 1, 2)) for x in (0, 2, 4, 6, 8, 10)} <= lines  # copied with band a's period
    assert (Hole(1, 3), Hole(1, 4)) in lines  # as drawn
    assert sum(1 for o in st.project.ornaments if o.kind is OrnamentKind.DIAGONAL) == 5  # in every copy's empty cell
    for y in range(st.project.height):
        for x in range(st.project.width):
            source = st.source_cell(x, y)
            shown = st.project.cell_at(x, y)
            if source is None:
                assert y == 3 and x >= 6 and shown is None
                continue
            drawn = p.cell_at(*source)
            assert (shown is None) == (drawn is None) and (shown is None or shown.colour_id == drawn.colour_id)
    for o in st.project.ornaments:
        back = st.source_holes(HolePair(o.p1, o.p2))
        assert back is not None and p.ornament_at(back) is not None
    assert len(st.bands) == 3 and [b.cross for b in st.bands] == [((0, 2),), ((2, 3),), ((4, 5),)]


# -- routing --------------------------------------------------------------------------------------------------------

#: Two bands of rows: a clean one every 3 columns and a flipped one every 4, with a row of red between.
TWO_BANDS = [
    "R.KR.KR.KR.K",
    "RRKRRKRRKRRK",
    "RRRRRRRRRRRR",
    ".KRK.KRK.KRK",
    "KRRRKRRRKRRR",
]


@pytest.mark.parametrize(
    "way", [OpenRepeatRouting.UNIT_BY_UNIT, OpenRepeatRouting.OUT_AND_BACK, OpenRepeatRouting.STENCIL_BY_STENCIL]
)
@pytest.mark.parametrize("length", [12, 31, 40])
def test_bands_of_their_own_periods_route_with_every_stitch_once(way, length):
    p = draw(
        TWO_BANDS,
        band(ACROSS, CLEAN, 0, 6, (0, 1), length, CENTRE, whole=12),
        band(ACROSS, FLIPPED, 1, 5, (3, 4), length, CENTRE, whole=12),
    )
    p.add_ornament(Ornament("o1", OrnamentKind.ORTHOGONAL, "black", Hole(1, 0), Hole(1, 1)))
    p.route_settings = p.route_settings.replace(open_repeats=way)
    st = stretched(p)
    assert st.project.width == length
    if length == 40:
        assert len(st.bands) == 2
        for b in st.bands:  # each band's sample holds its own rows only
            assert {c.y for c in b.window.cells} == set(range(*b.cross[0]))
    routed(p)


def test_strips_of_columns_route_down_as_bands_of_rows_route_across():
    columns = ["".join(row[y] for row in TWO_BANDS) for y in range(len(TWO_BANDS[0]))]
    p = draw(
        columns,
        band(DOWN, CLEAN, 0, 6, (0, 1), 40, END, whole=12),
        band(DOWN, FLIPPED, 1, 5, (3, 4), 40, CENTRE, whole=12),
    )
    q, _ = routed(p)
    across = draw(TWO_BANDS, band(ACROSS, CLEAN, 0, 6, (0, 1), 40, END, whole=12),
                  band(ACROSS, FLIPPED, 1, 5, (3, 4), 40, CENTRE, whole=12))
    assert grid(q) == ["".join(row[y] for row in grid(stretched(across).project)) for y in range(40)]


def test_russian_rushnik_1_stretched_centred_to_a_towels_width():
    p = serialization.load(LEVELS / "Russian_Rushnik_1.stitchroute.json")
    p.stretches = [
        band(ACROSS, FLIPPED, 3, 7, (0, 7), 61, CENTRE, whole=30),  # the crowns: every 4 columns
        band(ACROSS, FLIPPED, 1, 31, (8, 74), 61, CENTRE, whole=30),  # the field and diamonds: every 30
    ]
    for length, ends in ((31, "BBB."), (61, ".BBB"), (91, "BBB.")):
        st = stretched(p, lengths={ACROSS: length})
        rows = grid_of(st.project)
        assert all(row == row[::-1] for row in rows), length  # every row mirrored about the middle
        assert rows[1][:4] == ends  # the crowns end whole: at the very edge, or a gap from it
        assert rows[9] == "R" * length  # the red line
    assert [s.map.shift for s in stretched(p).strips] == [2, 0]  # the field kept as drawn
    q, route = routed(p)
    assert (q.width, len(stretched(p).bands)) == (61, 2)


def grid_of(p: Project) -> list[str]:
    letters = {c.id: c.id[0].upper() for c in p.colours}
    return ["".join(letters[c.colour_id] if (c := p.cell_at(x, y)) else "." for x in range(p.width))
            for y in range(p.height)]


def test_narodni_vyshyvky_55s_field_and_strip_each_repeat_down_their_own_columns():
    p = serialization.load(LEVELS / "Narodni_vyshyvky_55.stitchroute.json")
    drawn = grid_of(p)
    p.stretches = [
        band(DOWN, FLIPPED, 1, 15, (0, 30), 70, whole=56),  # the stars: every 14 rows
        band(DOWN, FLIPPED, 5, 13, (32, 38), 70, whole=56),  # the rings: every 8 rows
    ]
    st = stretched(p)
    rows = grid_of(st.project)
    assert rows[:56] == drawn  # both repeat exactly in what is drawn: kept as drawn
    assert all(rows[y][:31] == rows[y - 14][:31] and rows[y][32:] == rows[y - 8][32:] for y in range(56, 70))
    assert [b.period for b in st.bands] == [14, 8] and [b.cross for b in st.bands] == [((0, 31),), ((32, 39),)]
    routed(p, twice=False)  # a large band: about 17 seconds


# -- editing ----------------------------------------------------------------------------------------------------


def test_a_crop_keeps_each_band_its_room_and_the_cells_its_copies_add():
    p = Project(10, 8, colours=[RED, BLACK])
    for x in range(2, 8):
        for y in (2, 3, 5):
            p.set_cell(x, y, "red" if x % 2 else "black")
    p.stretches = [
        Stretch(ACROSS, CLEAN, 4, 8, None, (2, 3), (4, 16), CENTRE, 20),
        Stretch(ACROSS, CLEAN, 4, 8, None, (5, 7), None, START, 20),
    ]
    box = crop_box(p, 1, 0, 1, 1)
    assert box == (1, 1, 8, 5)  # the first band's room is kept whole
    q = cropped(p, *box)
    assert q.stretches == (
        Stretch(ACROSS, CLEAN, 2, 6, None, (1, 2), (2, 14), CENTRE, 18),
        Stretch(ACROSS, CLEAN, 2, 6, None, (4, 4), None, START, 18),  # cut to the rows left
    )
    assert stretched(q).project.width - q.width == stretched(p).project.width - p.width == 10


def test_the_session_keeps_all_open_repeats_in_one_step():
    p = draw(["RKRK"] * 4)
    s = EditSession(p)
    two = (band(ACROSS, CLEAN, 0, 4, (0, 1), 10), band(ACROSS, CLEAN, 0, 2, (2, 3), 10))
    s.set_stretches(two)
    assert s.project.stretches == two and s.stitched().project.width == 10
    s.set_stretch(ACROSS, None)
    assert s.project.stretches == ()
    s.undo()
    assert s.project.stretches == two
    s.undo()
    assert s.project.stretches == () and s.stitched().project.width == 4


# -- the command line ---------------------------------------------------------------------------------------------


def test_the_route_command_takes_a_stitched_length(tmp_path, capsys):
    p = draw(TWO_BANDS, band(ACROSS, CLEAN, 0, 6, (0, 1), 20, CENTRE, whole=12),
             band(ACROSS, FLIPPED, 1, 5, (3, 4), 20, CENTRE, whole=12))
    path, out = tmp_path / "bands.json", tmp_path / "route.json"
    serialization.save(p, path)
    assert main(["validate", str(path)]) == 0
    assert ("open repeat across rows 0-1 (clean, centre, 20 cells long, filling half cells 0 to 24)"
            in capsys.readouterr().out)
    assert main(["route", str(path), "-o", str(out), "--length-across", "25"]) == 0
    assert "open repeats stretched out to 25x5 cells" in capsys.readouterr().out
    assert validate_route(stretched(p, lengths={ACROSS: 25}).project, serialization.load_route(out)) == ()
    assert main(["route", str(path), "-o", str(out), "--copies-across", "3"]) == 1
    assert "take --length-across, not --copies-across" in capsys.readouterr().err
    assert main(["route", str(path), "-o", str(out), "--length-across", "11"]) == 1
    assert "a stitched length across is 12 to 2000 cells on this canvas, not 11" in capsys.readouterr().err
    assert main(["route", str(path), "-o", str(out), "--length-down", "11"]) == 1
    assert "has no open repeat down; --length-down does not apply" in capsys.readouterr().err
