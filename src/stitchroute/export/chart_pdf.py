"""The cover page and the symbol chart pages (SPEC 8, chart pages)."""

from __future__ import annotations

from reportlab.pdfbase.pdfmetrics import stringWidth

from stitchroute.core.model import Project

from .layout import (
    CHART_CELL,
    COVER_KEY_ROWS,
    HEADER,
    KEY_LINE,
    KEY_LINES,
    KEY_ROW,
    LABEL,
    MARGIN,
    MM,
    OVERLAP,
    PAGE_WIDTH,
    DocumentPlan,
    Page,
    Tile,
    capacity,
    chart_area,
    fit,
    key_pages,
    safe_text,
)
from .sheet import BLACK, GRID, OVERLAP_SHADE, WHITE, Sheet, colour, tint
from .symbols import draw_symbol

TOP = MARGIN + HEADER  # where the page content starts, below the title line


def _range_text(pages: tuple[int, int] | None) -> str:
    if pages is None:
        return "none"
    first, last = pages
    return f"page {first}" if first == last else f"pages {first}-{last}"


def draw_cover(sheet: Sheet, project: Project, plan: DocumentPlan) -> None:
    cm = 2.54 / project.fabric_count
    y = TOP + 4
    lines = [
        f"Fabric: {project.fabric_count} count ({project.fabric_count} stitches per inch, {10 * cm:.2f} mm a stitch)",
        f"Stitch area: {project.width} x {project.height} stitches,"
        f" {project.width * cm:.1f} x {project.height * cm:.1f} cm",
        f"Full crosses: {len(project.cells)}; ornaments: {len(project.ornaments)};"
        f" over-diagonal: {project.route_settings.over_diagonal.value}"
        f" ({project.route_settings.over_diagonal.glyph}) everywhere",
        f"Route: {len(plan.stats.threads)} thread(s), {sum(t.travel_steps for t in plan.stats.threads)} travel steps,"
        f" {len(plan.stats.thread_breaks)} thread break(s)",
    ]
    for text in lines:
        sheet.text(MARGIN, y, text, size=9.5)
        y += 5.2

    # Colour key: symbol, colour, stitch count, approximate thread length; past COVER_KEY_ROWS colours it goes on
    # over the key pages after the cover.
    y += 4
    sheet.text(MARGIN, y, "Colour key", font="Helvetica-Bold", size=11)
    y += 6
    y = _key_table(sheet, project, plan, 0, min(len(project.colours), COVER_KEY_ROWS), y)
    keys = plan.page_range("key")
    if keys is not None:
        rest = f"Colours {COVER_KEY_ROWS + 1}-{len(project.colours)}: {_range_text(keys)}."
        sheet.text(MARGIN, y + 4, rest + " Thread lengths: the stitched path, front and back, without tails.",
                   size=7.5, fill=GRID)
    else:
        sheet.text(MARGIN, y + 4, "Thread lengths: the stitched path, front and back, without tails.", size=7.5,
                   fill=GRID)
    y += 13

    # Contents.
    sheet.text(MARGIN, y, "Contents", font="Helvetica-Bold", size=11)
    y += 5.5
    per_x, per_y = capacity(CHART_CELL, chart_area())
    contents = [
        f"Chart: {_range_text(plan.page_range('chart'))} ({len(plan.tiles)} page(s) of up to {per_x} x {per_y}"
        f" stitches; neighbouring pages share {OVERLAP} columns or rows, shaded in the number margins)",
        f"Route: {_range_text(plan.page_range('route'))} (one page per thread, in working order"
        f"{', then enlarged parts of each' if any(p.view.part is not None for p in plan.of_kind('route')) else ''})",
        f"Report: {_range_text(plan.page_range('report'))}",
    ]
    if plan.page_range("key") is not None:
        contents.insert(0, f"Colour key: page 1, then {_range_text(plan.page_range('key'))}")
    if plan.page_range("steps") is not None:
        contents.append(f"Step table: {_range_text(plan.page_range('steps'))}")
    for text in contents:
        sheet.text(MARGIN, y, text, size=8.5)
        y += 4.6

    # Page map: the pattern, with each chart page's part and number.
    y += 5
    sheet.text(MARGIN, y, "Page map", font="Helvetica-Bold", size=11)
    y += 3
    draw_page_map(sheet, project, plan, MARGIN, y, PAGE_WIDTH - 2 * MARGIN, 297 - MARGIN - 8 - y - 2)


def _key_table(sheet: Sheet, project: Project, plan: DocumentPlan, first: int, last: int, y: float) -> float:
    """The colour key's column heads at ``y`` and the rows of palette positions ``first`` to before ``last`` under
    them; returns the y below the last row."""
    columns = tuple(MARGIN + x for x in (0, 9, 17, 70, 84, 100, 122, 146, 168))
    heads = ("Symbol", "", "Colour", "DMC", "Anchor", "Crosses", "Ornaments", "Threads", "Thread m")
    for x, head in zip(columns, heads):
        sheet.text(x, y, head, font="Helvetica-Bold", size=8)
    y += 2
    row = KEY_ROW
    for c, stats in zip(project.colours[first:last], plan.stats.colours[first:last]):
        top = y
        sheet.rect(columns[0] + 1, top + 0.5, row - 1, row - 1, fill=tint(c.rgb), stroke=GRID, width=0.15)
        draw_symbol(sheet.c, c.symbol, sheet.x(columns[0] + 1 + (row - 1) / 2), sheet.y(top + 0.5 + (row - 1) / 2),
                    (row - 2) * MM, line_width=0.25 * MM)
        sheet.rect(columns[1], top + 0.5, row - 1, row - 1, fill=colour(c.rgb), stroke=GRID, width=0.15)
        base = top + row - 1.6
        rgb = f" ({c.rgb})"
        room = columns[3] - columns[2] - 2 - _width(rgb, 8.5)
        sheet.text(columns[2], base, fit(c.name, "Helvetica", 8.5, room) + rgb, size=8.5)
        sheet.text(columns[3], base, c.dmc_code or "-", size=8.5)
        sheet.text(columns[4], base, c.anchor_code or "-", size=8.5)
        for x, value in zip(columns[5:], (stats.full_crosses, stats.ornaments, stats.threads)):
            sheet.text(x + 12, base, str(value), size=8.5, align="right")
        sheet.text(columns[8] + 14, base, f"{stats.length.metres(project.fabric_count):.2f}", size=8.5, align="right")
        y += row
    return y


def draw_key_page(sheet: Sheet, project: Project, page: Page, plan: DocumentPlan) -> None:
    """A page of the colour key past the cover's (amendment 30)."""
    assert page.colours is not None
    first, last = page.colours
    y = _key_table(sheet, project, plan, first, last, TOP + 4)
    sheet.text(MARGIN, y + 4, "Thread lengths: the stitched path, front and back, without tails.", size=7.5,
               fill=GRID)


def draw_page_map(sheet: Sheet, project: Project, plan: DocumentPlan, left: float, top: float, width: float,
                  height: float) -> None:
    scale = min(width / project.width, height / project.height)
    ox = left + (width - project.width * scale) / 2
    rgb = {c.id: c.rgb for c in project.colours}
    # The pattern, one rectangle per run of equal cells in a row.
    rows: dict[int, list[tuple[int, str]]] = {}
    for cell in project.cells:
        rows.setdefault(cell.y, []).append((cell.x, cell.colour_id))
    for y, cells in rows.items():
        start, run_colour, last = cells[0][0], cells[0][1], cells[0][0]
        for x, colour_id in [*cells[1:], (None, None)]:
            if x is not None and x == last + 1 and colour_id == run_colour:
                last = x
                continue
            sheet.rect(ox + start * scale, top + y * scale, (last - start + 1) * scale, scale, fill=tint(rgb[run_colour], 0.6))
            if x is not None:
                start, run_colour, last = x, colour_id, x
    sheet.rect(ox, top, project.width * scale, project.height * scale, stroke=BLACK, width=0.3)
    chart_pages = plan.of_kind("chart")
    for page in chart_pages:
        t = page.tile
        sheet.rect(ox + t.x0 * scale, top + t.y0 * scale, (t.x1 - t.x0) * scale, (t.y1 - t.y0) * scale,
                   stroke=BLACK, width=0.3)
        size = max(6.0, min(16.0, (t.x1 - t.x0) * scale * 0.5))
        label = size / MM  # the number's height in mm, about
        sheet.rect(ox + (t.x0 + t.x1) / 2 * scale - label * 0.45 * len(str(page.number)) - 0.8,
                   top + (t.y0 + t.y1) / 2 * scale - label * 0.6, label * 0.9 * len(str(page.number)) + 1.6,
                   label * 0.95, fill=WHITE)
        sheet.text(ox + (t.x0 + t.x1) / 2 * scale, top + (t.y0 + t.y1) / 2 * scale + size * 0.12,
                   str(page.number), font="Helvetica-Bold", size=size, align="centre")


def draw_chart_page(sheet: Sheet, project: Project, page: Page, *, use_tint: bool) -> None:
    tile: Tile = page.tile
    cell = CHART_CELL
    gx, gy = MARGIN + LABEL, TOP + LABEL  # the grid's top-left corner

    def px(x: float) -> float:
        return gx + (x - tile.x0) * cell

    def py(y: float) -> float:
        return gy + (y - tile.y0) * cell

    # Overlap with neighbouring pages, shaded in the number margins.
    shades = []
    if tile.x0 > 0:
        shades.append(("x", tile.x0, tile.x0 + OVERLAP))
    if tile.x1 < project.width:
        shades.append(("x", tile.x1 - OVERLAP, tile.x1))
    if tile.y0 > 0:
        shades.append(("y", tile.y0, tile.y0 + OVERLAP))
    if tile.y1 < project.height:
        shades.append(("y", tile.y1 - OVERLAP, tile.y1))
    for axis, a, b in shades:
        if axis == "x":
            sheet.rect(px(a), gy - LABEL, (b - a) * cell, LABEL, fill=OVERLAP_SHADE)
            sheet.rect(px(a), py(tile.y1), (b - a) * cell, LABEL, fill=OVERLAP_SHADE)
        else:
            sheet.rect(gx - LABEL, py(a), LABEL, (b - a) * cell, fill=OVERLAP_SHADE)
            sheet.rect(px(tile.x1), py(a), LABEL, (b - a) * cell, fill=OVERLAP_SHADE)

    # Cells: a tint of the colour and its symbol.
    colours = {c.id: c for c in project.colours}
    c = sheet.c
    c.setStrokeColor(BLACK)
    for y in range(tile.y0, tile.y1):
        for x in range(tile.x0, tile.x1):
            found = project.cell_at(x, y)
            if found is None:
                continue
            col = colours[found.colour_id]
            if use_tint:
                sheet.rect(px(x), py(y), cell, cell, fill=tint(col.rgb))
            c.setStrokeColor(BLACK)
            draw_symbol(c, col.symbol, sheet.x(px(x + 0.5)), sheet.y(py(y + 0.5)), cell * 0.72 * MM,
                        line_width=0.18 * MM)

    # The grid: thin lines, bold every ten, and a bold border.
    for x in range(tile.x0, tile.x1 + 1):
        bold = x % 10 == 0 or x in (tile.x0, tile.x1)
        sheet.line(px(x), py(tile.y0), px(x), py(tile.y1), stroke=BLACK if bold else GRID, width=0.4 if bold else 0.1)
    for y in range(tile.y0, tile.y1 + 1):
        bold = y % 10 == 0 or y in (tile.y0, tile.y1)
        sheet.line(px(tile.x0), py(y), px(tile.x1), py(y), stroke=BLACK if bold else GRID, width=0.4 if bold else 0.1)

    # Ornaments: a coloured line with a dark edge, on top of the grid.
    for o in project.ornaments:
        if not (tile.x0 <= min(o.p1.x, o.p2.x) and max(o.p1.x, o.p2.x) <= tile.x1):
            continue
        if not (tile.y0 <= min(o.p1.y, o.p2.y) and max(o.p1.y, o.p2.y) <= tile.y1):
            continue
        ends = (px(o.p1.x), py(o.p1.y), px(o.p2.x), py(o.p2.y))
        sheet.line(*ends, stroke=BLACK, width=1.0, cap=1)
        sheet.line(*ends, stroke=colour(colours[o.colour_id].rgb), width=0.65, cap=1)

    # Row and column numbers every ten lines, on all four sides.
    for x in range(tile.x0, tile.x1 + 1):
        if x % 10 == 0 and x > 0:
            sheet.text(px(x), gy - 1.6, str(x), size=6, align="centre")
            sheet.text(px(x), py(tile.y1) + 3.6, str(x), size=6, align="centre")
    for y in range(tile.y0, tile.y1 + 1):
        if y % 10 == 0 and y > 0:
            sheet.text(gx - 1.0, py(y) + 0.8, str(y), size=6, align="right")
            sheet.text(px(tile.x1) + 1.0, py(y) + 0.8, str(y), size=6)

    # Centre arrows, pointing at the pattern's centre line, where it is on this page.
    mid_x, mid_y = project.width / 2, project.height / 2
    a = 1.4  # half the arrow's width
    if tile.x0 <= mid_x <= tile.x1:
        x = px(mid_x)
        sheet.polygon([(x - a, gy - LABEL + 0.3), (x + a, gy - LABEL + 0.3), (x, gy - LABEL + 2.6)], fill=BLACK)
        bottom = py(tile.y1) + LABEL
        sheet.polygon([(x - a, bottom - 0.3), (x + a, bottom - 0.3), (x, bottom - 2.6)], fill=BLACK)
    if tile.y0 <= mid_y <= tile.y1:
        y = py(mid_y)
        sheet.polygon([(gx - LABEL + 0.3, y - a), (gx - LABEL + 0.3, y + a), (gx - LABEL + 2.6, y)], fill=BLACK)
        right = px(tile.x1) + LABEL
        sheet.polygon([(right - 0.3, y - a), (right - 0.3, y + a), (right - 2.6, y)], fill=BLACK)

    # A key of the symbols on this page, under the grid.
    used = []
    for y in range(tile.y0, tile.y1):
        for x in range(tile.x0, tile.x1):
            found = project.cell_at(x, y)
            if found is not None and found.colour_id not in used:
                used.append(found.colour_id)
    # At most KEY_LINES lines, each name cut to fit a line. When the rest does not fit, the last line ends with
    # a count of what is left out, which the cover's colour key lists.
    key_y = py(tile.y1) + LABEL + 5
    left, right = gx - LABEL, PAGE_WIDTH - MARGIN
    entries = [colours[c.id] for c in project.colours if c.id in used]
    palette = len(project.colours)
    line, x = 0, left
    for i, col in enumerate(entries):
        name = fit(col.name, "Helvetica", 7.5, right - left - 5.5)
        need = 5.5 + _width(name, 7.5)
        rest = len(entries) - i - 1  # entries after this one
        if x > left and x + need > right:
            if line == KEY_LINES - 1:
                sheet.text(x, key_y, _more(rest + 1, palette), size=7.5)  # the entry before left room for this
                break
            line, x, key_y = line + 1, left, key_y + KEY_LINE
        if line == KEY_LINES - 1 and rest and x + need + 5.5 + _width(_more(rest, palette), 7.5) > right:
            sheet.text(x, key_y, _more(rest + 1, palette), size=7.5)
            break
        sheet.rect(x, key_y - 3.2, 4, 4, fill=tint(col.rgb) if use_tint else WHITE, stroke=GRID, width=0.1)
        c.setStrokeColor(BLACK)
        draw_symbol(c, col.symbol, sheet.x(x + 2), sheet.y(key_y - 1.2), 2.9 * MM, line_width=0.18 * MM)
        sheet.text(x + 5.5, key_y, name, size=7.5)
        x += need + 5.5


def _more(count: int, colour_count: int) -> str:
    pages = key_pages(colour_count)
    return f"and {count} more: see the colour key on {'page 1' if pages == 1 else f'pages 1-{pages}'}"


def _width(text: str, size: float, font: str = "Helvetica") -> float:
    """The width of ``text`` in mm."""
    return stringWidth(safe_text(text), font, size) / MM


__all__ = ["draw_chart_page", "draw_cover", "draw_key_page", "draw_page_map"]
