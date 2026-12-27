"""PDF export (SPEC 8 and 11): page plan, statistics, drawing and the export-pdf command."""

import dataclasses
import hashlib
import io
import math
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

pytest.importorskip("reportlab")
pypdf = pytest.importorskip("pypdf")

from reportlab.pdfbase.pdfmetrics import stringWidth  # noqa: E402

from stitchroute import cli  # noqa: E402
from stitchroute.core import serialization  # noqa: E402
from stitchroute.core.geometry import Hole  # noqa: E402
from stitchroute.core.model import SYMBOL_SHAPES, Colour, Generator, GeneratorKind, Project  # noqa: E402
from stitchroute.core.route import NeedleStep, NeedleStepKind  # noqa: E402
from stitchroute.core.samples import demo_project  # noqa: E402
from stitchroute.export import layout  # noqa: E402
from stitchroute.export.layout import (  # noqa: E402
    OVERLAP,
    capacity,
    chart_area,
    chart_tiles,
    label_interval,
    plan_document,
    safe_text,
    stitch_label,
    tile_starts,
)
from stitchroute.export.pdf import render_pdf  # noqa: E402
from stitchroute.export.stats import (  # noqa: E402
    Length,
    describe_generator,
    move_class,
    route_stats,
    stitch_numbers,
    symmetry_lines,
    thread_stitch_numbers,
)
from stitchroute.routing import route_project  # noqa: E402

FIXTURES = ["three_cherries", "slavic_emblem", "two_emblems_mirror_v", "green_apple", "red_currant"]


def fixture(name):
    project = serialization.load(f"tests/fixtures/{name}.json")
    return project, route_project(project)


@pytest.fixture(scope="module")
def demo():
    project = demo_project()
    return project, route_project(project)


def pages_of(data: bytes) -> list:
    return pypdf.PdfReader(io.BytesIO(data)).pages


def texts_on(page) -> list[str]:
    """Every text-showing operation on a page, one string each (labels are not run together)."""
    found: list[str] = []
    page.extract_text(visitor_text=lambda text, *_: found.append(text) if text.strip() else None)
    return [t.strip() for t in found]


# -- the chart tiling --------------------------------------------------------------


def test_a_chart_page_holds_58_by_76_cells_at_3_mm():
    # Room is left under the grid for three lines of symbol key, clear of the footer.
    assert capacity(layout.CHART_CELL, chart_area()) == (58, 76)


@pytest.mark.parametrize(
    "size, per, starts",
    [(10, 58, [0]), (58, 58, [0]), (59, 58, [0, 56]), (84, 58, [0, 56]), (120, 58, [0, 56, 112]), (200, 81, [0, 79, 158])],
)
def test_pages_along_an_axis_overlap_by_two_cells(size, per, starts):
    assert tile_starts(size, per, OVERLAP) == starts


@pytest.mark.parametrize("width, height, count", [(22, 23, 1), (84, 55, 2), (58, 76, 1), (59, 77, 4), (120, 200, 9)])
def test_page_count_for_known_grid_sizes(width, height, count):
    tiles = chart_tiles(width, height)
    assert len(tiles) == count
    # Every cell is on a page, pages are numbered row by row, and neighbours share exactly two cells.
    covered = {(x, y) for t in tiles for x in range(t.x0, t.x1) for y in range(t.y0, t.y1)}
    assert covered == {(x, y) for x in range(width) for y in range(height)}
    assert [t.number for t in tiles] == list(range(1, count + 1))
    assert [(t.row, t.column) for t in tiles] == sorted((t.row, t.column) for t in tiles)
    for a in tiles:
        for b in tiles:
            if a.row == b.row and b.column == a.column + 1:
                assert a.x1 - b.x0 == OVERLAP
            if a.column == b.column and b.row == a.row + 1:
                assert a.y1 - b.y0 == OVERLAP


def test_the_page_map_of_two_emblems():
    project, route = fixture("two_emblems_mirror_v")
    plan = plan_document(project, route)
    charts = plan.of_kind("chart")
    assert [(p.number, p.tile.x0, p.tile.x1, p.tile.y0, p.tile.y1) for p in charts] == [
        (2, 0, 58, 0, 55),
        (3, 56, 84, 0, 55),
    ]
    assert [p.kind for p in plan.pages] == ["cover", "chart", "chart", "route", "route", "report"]
    assert charts[0].title == "Chart 1 of 2: columns 1-58, rows 1-55"


def test_the_pdf_has_the_planned_pages_and_the_cover_lists_them(demo):
    project, route = demo
    plan = plan_document(project, route, step_table=True)
    data = render_pdf(project, route, step_table=True)
    pages = pages_of(data)
    assert len(pages) == len(plan.pages) == 1 + 1 + len(route.threads) + len(plan.of_kind("report")) + 4
    cover = " ".join(texts_on(pages[0]))
    assert "Chart: page 2" in cover
    assert f"Route: pages 3-{2 + len(route.threads)}" in cover
    for page, planned in zip(pages[1:], plan.pages[1:]):
        assert planned.title in texts_on(page)


# -- the legend ---------------------------------------------------------------------


def all_symbols_project() -> Project:
    colours = [Colour(f"c{i}", shape.replace("_", " ").capitalize(), f"#{(i * 3):02x}4080", shape)
               for i, shape in enumerate(SYMBOL_SHAPES)]
    project = Project(len(SYMBOL_SHAPES) + 2, 3, name="Symbols", colours=colours)
    for i, colour in enumerate(colours):
        project.set_cell(1 + i, 1, colour.id)
    return project


#: DMC numbers with long catalogue names, as the floss picker sets them.
LONG_NAMED = ("321", "310", "3865", "825", "347", "435", "3893", "3047", "3770", "712", "3823")


def long_names_project(numbers: tuple[str, ...] = LONG_NAMED) -> Project:
    """Taller than a chart page, every colour on both chart pages, the names as long as the catalogue's."""
    from stitchroute.flosses import find

    colours = []
    for i, number in enumerate(numbers):
        floss = find(number)
        colours.append(Colour(f"c{i}", floss.name, floss.rgb, SYMBOL_SHAPES[i], number))
    project = Project(len(colours) + 2, 100, name="Long names", colours=colours)
    for i, colour in enumerate(colours):
        for y in (2 + i, 90 - i):
            project.set_cell(1 + i, y, colour.id)
    return project


def test_a_chart_key_too_long_for_its_lines_counts_what_it_leaves_out():
    from stitchroute.flosses import catalogue

    longest = sorted(catalogue(), key=lambda f: (-stringWidth(safe_text(f.name), "Helvetica", 7.5), f.number))
    project = long_names_project(tuple(f.number for f in longest[:12]))
    pages = pages_of(render_pdf(project, route_project(project)))
    for page in pages[1:3]:  # both chart pages, each with every colour
        texts = texts_on(page)
        shown = [c for c in project.colours if safe_text(c.name) in texts]
        notes = [t for t in texts if t.endswith(" more: see the colour key on page 1")]
        assert len(notes) == 1 and shown, texts
        assert len(shown) + int(notes[0].split()[1]) == len(project.colours)
        assert shown == list(project.colours[: len(shown)])  # in palette order


def test_every_palette_colour_is_in_the_legend_with_its_counts():
    project = all_symbols_project()
    route = route_project(project)
    plan = plan_document(project, route)
    assert [c.colour_id for c in plan.stats.colours] == [c.id for c in project.colours]
    assert all(c.full_crosses == 1 and c.threads == 1 for c in plan.stats.colours)
    pages = pages_of(render_pdf(project, route, plan=plan))
    cover = texts_on(pages[0])
    keys = [t for number in range(1, layout.key_pages(len(project.colours)) + 1) for t in texts_on(pages[number - 1])]
    for colour in project.colours:
        assert f"{colour.name} ({colour.rgb})" in keys
    assert cover.index("DMC") + 1 == cover.index("Anchor") < cover.index("Crosses")
    # Symbols are vector paths: the only fonts are the standard text fonts.
    fonts = {
        str(f["/BaseFont"]) for page in pages for f in page["/Resources"].get("/Font", {}).values()
    }
    assert fonts <= {"/Helvetica", "/Helvetica-Bold", "/Courier", "/Courier-Bold"}


def test_the_cover_key_shows_dmc_and_anchor_codes():
    project = all_symbols_project()
    first, second = project.colours[:2]
    project.update_colour(dataclasses.replace(first, dmc_code="321", anchor_code="47"))
    project.update_colour(dataclasses.replace(second, dmc_code="B5200", anchor_code=None))
    cover = texts_on(pages_of(render_pdf(project, route_project(project)))[0])
    row = cover.index(f"{first.name} ({first.rgb})")
    assert cover[row + 1:row + 3] == ["321", "47"]
    row = cover.index(f"{second.name} ({second.rgb})")
    assert cover[row + 1:row + 3] == ["B5200", "-"]


def test_a_palette_past_the_covers_twelve_rows_goes_on_over_key_pages():
    """Amendment 30: the cover keeps twelve rows of the colour key, the rest follow on key pages, 40 rows each, before
    the chart; the chart pages' keys send the reader to all of them."""
    project = all_symbols_project()
    route = route_project(project)
    plan = plan_document(project, route)
    assert [p.kind for p in plan.pages[:4]] == ["cover", "key", "key", "chart"]
    assert [p.colours for p in plan.of_kind("key")] == [(12, 52), (52, 78)]
    assert plan.of_kind("key")[0].title == "Colour key: colours 13-52 of 78"
    assert layout.key_pages(12) == 1 and layout.key_pages(13) == 2 and layout.key_pages(52) == 2
    pages = pages_of(render_pdf(project, route, plan=plan))
    cover = texts_on(pages[0])
    assert "Colour key: page 1, then pages 2-3" in cover
    assert any(t.startswith("Colours 13-78: pages 2-3.") for t in cover)
    rows = [[c.id for c in project.colours if f"{c.name} ({c.rgb})" in texts_on(page)] for page in pages[:3]]
    assert rows == [[c.id for c in project.colours[a:b]] for a, b in ((0, 12), (12, 52), (52, 78))]
    chart, tile = texts_on(pages[3]), plan.pages[3].tile
    on_page = {cell.colour_id for cell in project.cells if tile.x0 <= cell.x < tile.x1 and tile.y0 <= cell.y < tile.y1}
    notes = [t for t in chart if t.endswith(" more: see the colour key on pages 1-3")]
    shown = [c for c in project.colours if c.name in chart]
    assert len(notes) == 1 and shown and len(shown) + int(notes[0].split()[1]) == len(on_page)


def test_a_colour_without_stitches_still_has_a_legend_row():
    project = demo_project()
    project.add_colour(Colour("spare", "Spare blue", "#1565c0", project.free_symbols()[0]))
    route = route_project(project)
    stats = route_stats(project, route)
    spare = stats.colours[-1]
    assert (spare.colour_id, spare.full_crosses, spare.ornaments, spare.threads, spare.length) == ("spare", 0, 0, 0, Length())
    assert "Spare blue (#1565c0)" in texts_on(pages_of(render_pdf(project, route))[0])


# -- route pages -----------------------------------------------------------------------


@pytest.mark.parametrize(
    "cell, every", [(12.0, 1), (8.0, 1), (6.0, 1), (5.9, 5), (3.0, 5), (2.5, 10), (1.0, 25), (0.5, 50)]
)
def test_label_interval_follows_the_cell_size(cell, every):
    assert label_interval(cell) == every


@pytest.mark.parametrize("name", FIXTURES)
def test_route_pages_number_the_front_stitches_of_the_compiled_route(name):
    project, route = fixture(name)
    plan = plan_document(project, route)
    stitches = stitch_numbers(route)
    fronts = [n for n, step in enumerate(route.steps, start=1) if step.kind is NeedleStepKind.FRONT_STITCH]
    assert list(stitches) == fronts and list(stitches.values()) == list(range(1, route.segment_count + 1))
    ranges = [(t.first_step, t.last_step) for t in plan.stats.threads]
    assert ranges[0][0] == 1 and ranges[-1][1] == len(route.steps)
    assert all(b[0] == a[1] + 1 for a, b in zip(ranges, ranges[1:]))
    stitch_ranges = [(t.first_stitch, t.last_stitch) for t in plan.stats.threads]
    assert stitch_ranges[0][0] == 1 and stitch_ranges[-1][1] == route.segment_count
    assert all(b[0] == a[1] + 1 for a, b in zip(stitch_ranges, stitch_ranges[1:]))
    in_thread = thread_stitch_numbers(route)
    assert list(in_thread) == fronts
    for page in plan.of_kind("route"):
        view = page.view
        t = plan.stats.threads[view.thread]
        first, last = ranges[view.thread]
        # Each drawing counts its own thread's stitches from 1; the route-wide numbers are in the title.
        assert [in_thread[n] for n in range(first, last + 1) if n in in_thread] == list(range(1, t.last_stitch - t.first_stitch + 2))
        expected = [in_thread[n] for n in range(first, last + 1) if n in in_thread and in_thread[n] % view.label_every == 0]
        assert [label.stitch for label in view.labels] == expected
        for label in view.labels:
            step = route.steps[label.step - 1]
            assert step.kind is NeedleStepKind.FRONT_STITCH  # backside travel is never numbered
            assert stitches[label.step] - t.first_stitch + 1 == label.stitch
            assert label == stitch_label(step, label.stitch, label.step)
    # The numbers drawn on each route page are exactly the planned labels.
    pages = pages_of(render_pdf(project, route, plan=plan))
    for page in plan.of_kind("route"):
        drawn = sorted(int(t) for t in texts_on(pages[page.number - 1]) if t.isdigit())
        assert drawn == sorted(label.stitch for label in page.view.labels)


def test_the_overview_numbers_every_stitch_of_a_small_pattern():
    project, route = fixture("three_cherries")
    plan = plan_document(project, route)
    for page in plan.of_kind("route"):
        t = plan.stats.threads[page.view.thread]
        assert page.view.cell_mm == layout.ROUTE_MAX_CELL and page.view.label_every == 1
        count = t.last_stitch - t.first_stitch + 1
        assert [label.stitch for label in page.view.labels] == list(range(1, count + 1))
        assert page.title.endswith(f"stitches 1-{count} ({t.first_stitch}-{t.last_stitch})")
    titles = [p.title for p in plan.of_kind("route")]
    assert titles[1] == "Thread 2 of 5: Red, stitches 1-66 (135-200)"


def test_enlarged_pages_number_every_stitch(demo):
    project, route = demo
    plan = plan_document(project, route, enlarged=True)
    for index, t in enumerate(plan.stats.threads):
        parts = [p.view for p in plan.of_kind("route") if p.view.thread == index and p.view.part is not None]
        assert parts and all(v.cell_mm == layout.ENLARGED_CELL and v.label_every == 1 for v in parts)
        assert {label.stitch for v in parts for label in v.labels} == set(range(1, t.last_stitch - t.first_stitch + 2))


def front(p1, p2):
    return NeedleStep(NeedleStepKind.FRONT_STITCH, "red", Hole(*p1), Hole(*p2), None)


@pytest.mark.parametrize(
    "p1, p2, angle",
    [
        ((0, 0), (1, 1), -45),  # NW to SE: "\"
        ((1, 1), (0, 0), -45),  # SE to NW: the same line, still read left to right
        ((0, 1), (1, 0), 45),  # SW to NE: "/"
        ((1, 0), (0, 1), 45),
        ((0, 0), (1, 0), 0),  # orthogonal ornaments
        ((1, 0), (0, 0), 0),
        ((0, 0), (0, 1), 90),
        ((0, 1), (0, 0), 90),
    ],
)
def test_a_number_runs_along_its_stitch_and_stays_upright(p1, p2, angle):
    assert stitch_label(front(p1, p2), 7, 12).angle == angle


@pytest.mark.parametrize("p1, p2", [((0, 0), (1, 1)), ((1, 1), (0, 0)), ((0, 1), (1, 0)), ((1, 0), (0, 1))])
def test_a_number_sits_beside_its_stitch_near_the_arrow_head(p1, p2):
    label = stitch_label(front(p1, p2), 7, 12)
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    # Back from the arrow head along the stitch, and to its right, seen in the stitch's direction.
    along = ((label.x - p1[0]) * dx + (label.y - p1[1]) * dy) / 2
    side = ((label.x - p1[0]) * -dy + (label.y - p1[1]) * dx) / math.sqrt(2)
    assert along == pytest.approx(layout.LABEL_ALONG)
    assert side == pytest.approx(layout.LABEL_SIDE)
    assert 0 < label.x < 1 and 0 < label.y < 1  # inside the stitch's own cell
    assert (label.stitch, label.step) == (7, 12)


def test_the_two_numbers_of_a_cross_are_in_different_halves_of_its_cell(demo):
    _, route = demo
    plan = plan_document(*demo)
    labels = {label.step: label for p in plan.of_kind("route") for label in p.view.labels}
    by_cell: dict = {}
    for n, step in enumerate(route.steps, start=1):
        if step.segment_ref is not None and step.segment_ref.cell is not None and n in labels:
            by_cell.setdefault(step.segment_ref.cell, []).append(labels[n])
    for (cx, cy), (a, b) in by_cell.items():
        assert math.hypot(a.x - b.x, a.y - b.y) > 0.35, (cx, cy)


def test_step_table_pages_list_every_step_once(demo):
    project, route = demo
    plan = plan_document(project, route, step_table=True)
    numbers = [n for p in plan.of_kind("steps") for n in range(p.steps[0], p.steps[1] + 1)]
    assert numbers == list(range(1, len(route.steps) + 1))
    pages = pages_of(render_pdf(project, route, plan=plan))
    first = plan.of_kind("steps")[0]
    texts = texts_on(pages[first.number - 1])
    assert {str(n) for n in range(first.steps[0], first.steps[1] + 1)} <= set(texts)
    assert first.steps == (1, layout.STEP_ROWS)
    assert {"Step", "Stitch", "Thread"} <= set(texts)  # the stitch column matches the route pages' numbers


# -- statistics ------------------------------------------------------------------------


def test_thread_length_of_one_cross():
    project = Project(3, 3, colours=[Colour("red", "Red", "#ff0000", "circle")], fabric_count=14)
    project.set_cell(1, 1, "red")
    route = route_project(project)
    stats = route_stats(project, route)
    (thread,) = stats.threads
    # Two diagonals on the front, one orthogonal step on the back.
    assert (thread.front, thread.back, thread.length) == (Length(0, 2), Length(1, 0), Length(1, 2))
    assert thread.length.mm(14) == pytest.approx((1 + 2 * math.sqrt(2)) * 25.4 / 14)
    assert stats.colours[0].length.metres(14) == pytest.approx((1 + 2 * math.sqrt(2)) * 0.0254 / 14)


@pytest.mark.parametrize("name", FIXTURES)
def test_move_classes_add_up(name):
    project, route = fixture(name)
    stats = route_stats(project, route)
    moves = [m for t in route.threads for m in t.backside_moves]
    assert stats.moves.total == len(moves)
    assert stats.moves.long_jump == sum(m.length > 1 for m in moves)
    for move in moves:
        assert move_class(move) == ("long_jump" if move.length > 1 else "diagonal" if move.diagonal else "orthogonal")
    assert sum(t.travel_steps for t in stats.threads) == sum(m.length for m in moves)
    assert sum(c.full_crosses for c in stats.colours) == len(project.cells)
    back = sum((t.back for t in stats.threads), Length())
    assert back.orthogonal + back.diagonal == sum(m.length for m in moves)


def test_thread_starts_are_classified(demo):
    project, route = demo
    stats = route_stats(project, route)
    assert [t.start for t in stats.threads] == ["first", "colour_change", "colour_change", "thread_break", "thread_break"]
    assert len(stats.thread_breaks) == 2


def test_generators_are_described_with_sign_and_layer():
    mirror = Generator("mirror_v_2_0_41", GeneratorKind.MIRROR_V, axis=(2, 0, 41), orientation_sign=-1)
    turn = Generator("rot180_41_55_2", GeneratorKind.ROT180, axis=(41, 55, 2), orientation_sign=1)
    shift = Generator("translate_43_0", GeneratorKind.TRANSLATE, vector=(43, 0), orientation_sign=1, colour_id="black",
                      preserves_all_colours=False)
    assert describe_generator(mirror) == "mirror at x = 20.5 [mirror_v_2_0_41] (-1, orientation-reversing)"
    assert describe_generator(turn) == "half turn about (20.5, 27.5) [rot180_41_55_2] (+1, orientation-preserving)"
    assert describe_generator(shift) == "period (43, 0) [translate_43_0] (+1, orientation-preserving, black layer only)"


def test_the_symmetry_report_has_the_whole_pattern_and_each_band():
    project, route = fixture("two_emblems_mirror_v")
    lines = symmetry_lines(route.symmetry)
    text = [t for _, t in lines]
    assert ("subheading", "Whole pattern") in lines
    assert any(t.startswith("period (43, 0) [translate_43_0]") for t in text)
    assert any("[mirror_v_1_0_42]" in t for t in text)
    assert "Band band_0: rows 1 to 55, columns 1 to 84" in text
    assert any(t.startswith("Composite translation: translate_43_0") for t in text)
    assert (
        "Blocks routed as copies (+1 generators, or a mirror image worked backwards): 1; re-solved on their own (-1"
        " generators): 0." in text
    )
    assert symmetry_lines(None) == [("heading", "Symmetry"), ("text", "Not detected for this route.")]


def test_wrapping_keeps_the_spaces_that_line_up_a_table():
    assert layout.wrap("  1 Red", "table", 186) == ["  1 Red"]
    assert layout.wrap(" 10 Red  break", "table", 186) == [" 10 Red  break"]


def test_a_long_name_is_cut_to_fit_with_an_ellipsis():
    name = "Beige Brown \u2013 Ultra Very Light (US only)"
    cut = layout.fit(name, "Helvetica", 8.5, 30)
    assert cut.endswith("\u2026") and name.startswith(cut[:-1]) and stringWidth(cut, "Helvetica", 8.5) <= 30 * layout.MM
    assert layout.fit("Red", "Helvetica", 8.5, 30) == "Red"


def test_thread_breaks_are_counted_from_the_route_not_its_diagnostics():
    project = serialization.load("tests/fixtures/three_cherries.json")
    route = route_project(project)
    breaks = route_stats(project, route).thread_breaks
    flagged = [t for t in route_stats(project, route).threads if t.start == "thread_break"]
    assert breaks and len(breaks) == len(flagged)
    bare = route_stats(project, dataclasses.replace(route, diagnostics=()))  # diagnostics are free data in a file
    assert bare.thread_breaks == tuple(f"thread {t.number} starts after a thread break" for t in flagged)


def test_text_outside_the_standard_fonts_is_replaced():
    assert safe_text("Rosé – Ψ") == "Rosé – ?"


def text_boxes(page) -> list[tuple[str, float, float, float, float]]:
    """``(text, left, bottom, right, top)`` in points of every horizontal text on a page (rotated numbers left out)."""
    boxes = []

    def visit(text, cm, tm, font, size):
        text = text.strip()
        if not text or not font or cm[1] or cm[2] or tm[1] or tm[2]:
            return
        x = tm[4] * cm[0] + cm[4]
        y = tm[5] * cm[3] + cm[5]
        width = stringWidth(text, str(font["/BaseFont"]).lstrip("/"), size)
        boxes.append((text, x, y - 0.21 * size, x + width, y + 0.72 * size))

    page.extract_text(visitor_text=visit)
    return boxes


@pytest.mark.parametrize("name", ["three_cherries", "green_apple", "red_currant", "demo", "symbols", "long_names"])
def test_no_two_texts_on_a_page_overlap(name):
    if name == "demo":
        project = demo_project()
    elif name == "symbols":
        project = all_symbols_project()
    elif name == "long_names":
        project = long_names_project()
    else:
        project = serialization.load(f"tests/fixtures/{name}.json")
    route = route_project(project)
    pages = pages_of(render_pdf(project, route, step_table=True, enlarged=True))
    footer_top = ((layout.MARGIN + layout.FOOTER - 5.5) * layout.MM) + 0.72 * 7.5  # the footer's cap height, in points
    for number, page in enumerate(pages, start=1):
        boxes = sorted(text_boxes(page), key=lambda b: b[2])
        # Only the footer's two texts may reach down into the footer band.
        in_footer = sorted(b[0] for b in boxes if b[2] < footer_top + 1.0)
        assert in_footer == sorted([f"{project.name} - stitchroute", f"page {number} of {len(pages)}"]), (number, in_footer)
        # Everything stays inside the side margins.
        for text, left, _, right, _ in boxes:
            assert layout.MARGIN * layout.MM - 0.5 <= left and right <= (layout.PAGE_WIDTH - layout.MARGIN) * layout.MM + 0.5, (
                number, text, left / layout.MM, right / layout.MM)
        for i, a in enumerate(boxes):
            for b in boxes[i + 1:]:
                if b[2] >= a[4] - 0.3:
                    break
                if b[1] < a[3] - 0.3 and a[1] < b[3] - 0.3:
                    pytest.fail(f"page {number}: {a[0]!r} overlaps {b[0]!r}")


# -- determinism -----------------------------------------------------------------------


@pytest.mark.parametrize("name", ["three_cherries", "green_apple"])
def test_the_pdf_is_byte_for_byte_reproducible(name):
    project, route = fixture(name)
    first = render_pdf(project, route, step_table=True, enlarged=True)
    second = render_pdf(project, route, step_table=True, enlarged=True)
    assert first == second
    assert first.startswith(b"%PDF-")


TESTS = Path(__file__).resolve().parent

#: Routes a project and prints the SHA-256 of its PDF, every option on.
PDF_DIGEST = textwrap.dedent(
    """
    import hashlib, sys
    from stitchroute.core import serialization
    from stitchroute.export.pdf import render_pdf
    from stitchroute.routing import route_project
    project = serialization.load(sys.argv[1])
    print(hashlib.sha256(render_pdf(project, route_project(project), step_table=True, enlarged=True)).hexdigest())
    """
)


def test_the_pdf_is_the_same_whatever_the_hash_seed():
    """Python hashes strings with a seed of its own in each process, so a set of strings iterated anywhere between
    the project and the PDF would pass the test above, both renders in one process, and still change the file from
    one run to the next. Three processes, each with another seed, and this one, make the same PDF."""
    path = TESTS / "fixtures" / "green_apple.json"
    digests = set()
    for seed in ("0", "1", "12345"):
        env = dict(os.environ, PYTHONHASHSEED=seed, PYTHONPATH=str(TESTS.parent / "src"))
        run = subprocess.run([sys.executable, "-c", PDF_DIGEST, str(path)], env=env, capture_output=True, text=True,
                             check=True)
        digests.add(run.stdout.strip())
    project, route = fixture("green_apple")
    digests.add(hashlib.sha256(render_pdf(project, route, step_table=True, enlarged=True)).hexdigest())
    assert len(digests) == 1 and len(digests.pop()) == 64


def test_the_pdf_from_a_route_file_matches_the_pdf_from_the_route(demo, tmp_path):
    project, route = demo
    path = tmp_path / "route.json"
    serialization.save_route(route, path)
    assert render_pdf(project, serialization.load_route(path)) == render_pdf(project, route)


# -- the command -----------------------------------------------------------------------


@pytest.fixture
def routed(tmp_path):
    project = tmp_path / "demo.json"
    serialization.save(demo_project(), project)
    route = tmp_path / "route.json"
    assert cli.main(["route", str(project), "-o", str(route)]) == 0
    return project, route


def test_export_pdf_writes_the_planned_pages(routed, tmp_path, capsys):
    project, route = routed
    out = tmp_path / "out.pdf"
    capsys.readouterr()
    assert cli.main(["export-pdf", str(project), str(route), "-o", str(out), "--step-table"]) == 0
    pages = pages_of(out.read_bytes())
    plan = plan_document(serialization.load(project), serialization.load_route(route), step_table=True)
    assert len(pages) == len(plan.pages)
    assert capsys.readouterr().out.startswith(f"{out}: {len(pages)} pages: cover, 1 chart, 5 route, ")
    assert not (tmp_path / "out.pdf.tmp").exists()
    plain = tmp_path / "plain.pdf"
    assert cli.main(["export-pdf", str(project), str(route), "-o", str(plain), "--no-tint"]) == 0
    assert len(pages_of(plain.read_bytes())) == len(plan.pages) - len(plan.of_kind("steps"))


def test_export_pdf_refuses_a_broken_route_file(routed, tmp_path, capsys):
    project, route = routed
    text = route.read_text()
    assert '"schema_version": 3' in text
    route.write_text(text.replace('"schema_version": 3', '"schema_version": 2'))
    out = tmp_path / "out.pdf"
    assert cli.main(["export-pdf", str(project), str(route), "-o", str(out)]) == 1
    err = capsys.readouterr().err
    assert "invalid route file" in err and "schema version 2 gives no band column ranges" in err
    assert not out.exists()


def test_export_pdf_refuses_a_route_of_another_project(routed, tmp_path, capsys):
    _, route = routed
    other = tmp_path / "other.json"
    serialization.save(all_symbols_project(), other)
    out = tmp_path / "out.pdf"
    assert cli.main(["export-pdf", str(other), str(route), "-o", str(out)]) == 1
    err = capsys.readouterr().err
    assert "not a valid route of" in err and "nothing written" in err
    assert len(err.splitlines()) <= cli.MAX_LISTED + 2
    assert not out.exists()


def test_export_pdf_exit_status_2_for_files_it_cannot_read_or_write(routed, tmp_path, capsys):
    project, route = routed
    assert cli.main(["export-pdf", str(project), str(tmp_path / "missing.json"), "-o", str(tmp_path / "a.pdf")]) == 2
    assert "cannot read" in capsys.readouterr().err
    assert cli.main(["export-pdf", str(project), str(route), "-o", str(tmp_path / "no" / "dir" / "a.pdf")]) == 2
    assert "cannot write" in capsys.readouterr().err
    assert cli.main(["export-pdf", str(project), str(route)]) == 2  # -o is required


def test_export_pdf_explains_missing_reportlab(routed, tmp_path, monkeypatch, capsys):
    project, route = routed
    monkeypatch.setitem(sys.modules, "stitchroute.export.pdf", None)
    assert cli.main(["export-pdf", str(project), str(route), "-o", str(tmp_path / "a.pdf")]) == 2
    assert "pip install 'stitchroute[pdf]'" in capsys.readouterr().err
