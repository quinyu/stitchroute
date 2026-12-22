"""Route pages, one or more per thread (SPEC 8, route pages), plus the report and step-table pages."""

from __future__ import annotations

import math

from stitchroute.core.geometry import StepKind, step_kind
from stitchroute.core.model import Project, Segment, SegmentKind
from stitchroute.core.route import BacksideMove, Route, StepFlag

from .layout import (
    HEADER,
    INDENT,
    MARGIN,
    MM,
    PAGE_HEIGHT,
    PAGE_WIDTH,
    ROUTE_LEGEND,
    FOOTER,
    STYLES,
    Page,
    fit,
    route_area,
)
from .sheet import (
    BLACK,
    BREAK_COLOUR,
    CHANGE_COLOUR,
    FAINT,
    FRONT,
    GRID,
    LABEL_COLOUR,
    MOVE_COLOURS,
    START_COLOUR,
    Sheet,
    colour,
    tint,
)
from .stats import move_class, thread_stitch_numbers

TOP = MARGIN + HEADER


def label_size(cell_mm: float) -> float:
    """The font size, in points, of the stitch numbers on a drawing at ``cell_mm``."""
    return max(3.5, min(6.5, cell_mm * 0.65))


class _View:
    """Hole coordinates to page millimetres for one route drawing, centred in the route area."""

    def __init__(self, box: tuple[int, int, int, int], cell: float) -> None:
        self.box = box
        self.cell = cell
        width, height = route_area()
        self.left = MARGIN + (width - (box[2] - box[0]) * cell) / 2
        self.top = TOP

    def x(self, hx: float) -> float:
        return self.left + (hx - self.box[0]) * self.cell

    def y(self, hy: float) -> float:
        return self.top + (hy - self.box[1]) * self.cell

    def inside(self, hx: float, hy: float) -> bool:
        x0, y0, x1, y1 = self.box
        return x0 <= hx <= x1 and y0 <= hy <= y1


def _arrow_head(sheet: Sheet, x1: float, y1: float, x2: float, y2: float, size: float, fill) -> None:
    length = math.hypot(x2 - x1, y2 - y1)
    if length == 0:
        return
    ux, uy = (x2 - x1) / length, (y2 - y1) / length
    base_x, base_y = x2 - ux * size, y2 - uy * size
    w = size * 0.45
    sheet.polygon([(x2, y2), (base_x - uy * w, base_y + ux * w), (base_x + uy * w, base_y - ux * w)], fill=fill)


def draw_route_page(sheet: Sheet, project: Project, route: Route, page: Page, stats) -> None:
    view_plan = page.view
    thread = route.threads[view_plan.thread]
    ts = stats.threads[view_plan.thread]
    v = _View(view_plan.box, view_plan.cell_mm)
    cell = v.cell
    x0, y0, x1, y1 = v.box
    c = sheet.c
    thread_rgb = project.colour(thread.colour_id).rgb

    c.saveState()
    clip = c.beginPath()
    clip.rect(sheet.x(v.x(x0)), sheet.y(v.y(y1)), (x1 - x0) * cell * MM, (y1 - y0) * cell * MM)
    c.clipPath(clip, stroke=0, fill=0)

    # Context: this thread's cells tinted in its colour, every other stitched cell faint grey.
    mine = {s.cell for s in thread.segments if s.cell is not None}
    for found in project.cells:
        if x0 <= found.x < x1 and y0 <= found.y < y1:
            fill = tint(thread_rgb, 0.3, lightest=0.8) if (found.x, found.y) in mine else FAINT
            sheet.rect(v.x(found.x), v.y(found.y), cell, cell, fill=fill)
    grid_width = 0.08 if cell < 3 else 0.12
    for gx in range(x0, x1 + 1):
        bold = gx % 10 == 0
        sheet.line(v.x(gx), v.y(y0), v.x(gx), v.y(y1), stroke=GRID, width=grid_width * (3 if bold else 1))
    for gy in range(y0, y1 + 1):
        bold = gy % 10 == 0
        sheet.line(v.x(x0), v.y(gy), v.x(x1), v.y(gy), stroke=GRID, width=grid_width * (3 if bold else 1))
    # The edge of the stitch area, where the drawing shows past it.
    sheet.rect(v.x(0), v.y(0), project.width * cell, project.height * cell, stroke=GRID, width=0.35)

    # Backside travel: dashed, coloured by move class.
    dash = (max(0.35, cell * 0.12), max(0.3, cell * 0.1))
    travel_width = max(0.15, min(0.5, cell * 0.06))
    for item in thread.items:
        if isinstance(item, BacksideMove):
            stroke = MOVE_COLOURS[move_class(item)]
            for a, b in item.unit_steps:
                sheet.line(v.x(a.x), v.y(a.y), v.x(b.x), v.y(b.y), stroke=stroke, width=travel_width, dash=dash, cap=1)

    # Front stitches: crosses as dark arrows from p1 to p2; ornaments in the thread colour, drawn thicker.
    front_width = max(0.2, min(0.7, cell * 0.08))
    head = max(0.6, min(2.2, cell * 0.28))
    for item in thread.items:
        if not isinstance(item, Segment):
            continue
        ax, ay, bx, by = v.x(item.p1.x), v.y(item.p1.y), v.x(item.p2.x), v.y(item.p2.y)
        # Shorten each stitch a little so arrows that meet at a hole stay apart.
        k = 0.12
        sx, sy = ax + (bx - ax) * k, ay + (by - ay) * k
        ex, ey = bx - (bx - ax) * k, by - (by - ay) * k
        if item.kind is SegmentKind.ORNAMENT:
            sheet.line(sx, sy, ex, ey, stroke=BLACK, width=front_width * 2.2, cap=1)
            sheet.line(sx, sy, ex, ey, stroke=colour(thread_rgb), width=front_width * 1.5, cap=1)
            _arrow_head(sheet, sx, sy, ex, ey, head, BLACK)
        else:
            sheet.line(sx, sy, ex, ey, stroke=FRONT, width=front_width * (1.3 if item.role.value == "over" else 1.0))
            _arrow_head(sheet, sx, sy, ex, ey, head, FRONT)

    # Start, end and thread-break markers.
    marker = max(0.9, min(2.6, cell * 0.33))
    start, end = thread.start_hole, thread.end_hole
    first = route.steps[ts.first_step - 1]
    if v.inside(start.x, start.y):
        sx, sy = v.x(start.x), v.y(start.y)
        if StepFlag.THREAD_BREAK in first.flags:
            sheet.line(sx - marker, sy - marker, sx + marker, sy + marker, stroke=BREAK_COLOUR, width=0.5)
            sheet.line(sx - marker, sy + marker, sx + marker, sy - marker, stroke=BREAK_COLOUR, width=0.5)
        c.setStrokeColor(START_COLOUR)
        c.setLineWidth(0.45 * MM)
        c.circle(sheet.x(sx), sheet.y(sy), marker * 0.75 * MM, stroke=1, fill=0)
    if v.inside(end.x, end.y):
        ex, ey = v.x(end.x), v.y(end.y)
        sheet.rect(ex - marker * 0.7, ey - marker * 0.7, marker * 1.4, marker * 1.4, stroke=BLACK, width=0.45)

    # Front-stitch numbers: no ground behind them, turned to run along their stitch.
    size = label_size(cell)
    for label in view_plan.labels:
        c.saveState()
        c.translate(sheet.x(v.x(label.x)), sheet.y(v.y(label.y)))
        c.rotate(label.angle)
        c.setFillColor(LABEL_COLOUR)
        c.setFont("Helvetica", size)
        c.drawCentredString(0, -0.36 * size, str(label.stitch))  # centred on the point: half the cap height
        c.restoreState()
    c.restoreState()
    sheet.rect(v.x(x0), v.y(y0), (x1 - x0) * cell, (y1 - y0) * cell, stroke=BLACK, width=0.3)

    # Where on the pattern this drawing is, in the chart's column and row numbers.
    cols = f"{max(1, x0 + 1)}-{min(project.width, x1)}"
    rows = f"{max(1, y0 + 1)}-{min(project.height, y1)}"
    caption = f"columns {cols}, rows {rows}; {cell:.1f} mm a cell"
    if page.view.part is not None and page.view.part[1] > 1:
        caption += "; neighbouring parts share one column or row"
    sheet.text(v.x(x0), v.y(y1) + 3.5, caption, size=7, fill=GRID)
    draw_route_legend(sheet, project, route, page, stats)


def draw_route_legend(sheet: Sheet, project: Project, route: Route, page: Page, stats) -> None:
    ts = stats.threads[page.view.thread]
    top = PAGE_HEIGHT - MARGIN - FOOTER - ROUTE_LEGEND + 4
    left = MARGIN
    # Line styles.
    entries = [
        ("front", "front stitch, arrow points where the needle goes down"),
        ("ornament", "ornament (front stitch)"),
        ("orthogonal", f"back: one orthogonal step ({ts.moves.orthogonal})"),
        ("diagonal", f"back: one diagonal step ({ts.moves.diagonal})"),
        ("long_jump", f"back: long jump, more than one step ({ts.moves.long_jump})"),
    ]
    y = top
    for kind, text in entries:
        if kind == "front":
            sheet.line(left, y - 1, left + 8, y - 1, stroke=FRONT, width=0.4)
            _arrow_head(sheet, left, y - 1, left + 8, y - 1, 1.6, FRONT)
        elif kind == "ornament":
            sheet.line(left, y - 1, left + 8, y - 1, stroke=BLACK, width=1.0, cap=1)
            sheet.line(left, y - 1, left + 8, y - 1, stroke=colour(project.colour(ts.colour_id).rgb), width=0.65, cap=1)
        else:
            sheet.line(left, y - 1, left + 8, y - 1, stroke=MOVE_COLOURS[kind], width=0.4, dash=(0.8, 0.6), cap=1)
        sheet.text(left + 10, y, text, size=7.5)
        y += 4.2
    # How the stitches are numbered, under the line styles.
    every = "every stitch" if page.view.label_every == 1 else f"every {page.view.label_every}th stitch"
    y += 1.0
    sheet.text(left, y, f"Numbers: this thread's front stitches, from 1 in working order, {every},", size=7.5)
    y += 4.2
    sheet.text(left + 3, y, "beside the stitch near its arrow head; travel is not numbered.", size=7.5)
    # Markers and the thread's costs, in a second column.
    col = left + 96
    y = top
    c = sheet.c
    c.setStrokeColor(START_COLOUR)
    c.setLineWidth(0.45 * MM)
    c.circle(sheet.x(col + 1.5), sheet.y(y - 1), 1.3 * MM, stroke=1, fill=0)
    sheet.text(col + 5, y, "thread start", size=7.5)
    y += 4.2
    sheet.rect(col + 0.4, y - 2.1, 2.2, 2.2, stroke=BLACK, width=0.45)
    sheet.text(col + 5, y, "thread end", size=7.5)
    y += 4.2
    sheet.line(col, y - 2.5, col + 3, y + 0.5, stroke=BREAK_COLOUR, width=0.5)
    sheet.line(col, y + 0.5, col + 3, y - 2.5, stroke=BREAK_COLOUR, width=0.5)
    start_text = {"first": "first thread", "thread_break": "thread break: a new thread in the same colour",
                  "colour_change": "colour change: a new thread"}[ts.start]
    sheet.text(col + 5, y, "thread break marker", size=7.5)
    y += 4.2
    sheet.text(col, y, f"This thread starts as: {start_text}.", size=7.5,
               fill=BREAK_COLOUR if ts.start == "thread_break" else CHANGE_COLOUR if ts.start == "colour_change" else BLACK)
    y += 4.2
    cost = ts.cost
    sheet.text(col, y, f"Backside cost {cost.total} (penalties):", size=7.5)
    y += 4.2
    sheet.text(
        col + 3, y,
        f"steps {cost.step_cost}, diagonal {cost.diagonal_penalty}, long jump {cost.long_jump_penalty},"
        f" empty cells {cost.empty_cell_penalty}",
        size=7.5,
    )


def draw_report_page(sheet: Sheet, page: Page) -> None:
    y = TOP
    for style, text in page.lines:
        font, size, height = STYLES[style]
        y += height
        if style == "heading":
            sheet.text(MARGIN, y - 1.5, text, font=font, size=size)
        else:
            sheet.text(MARGIN + INDENT.get(style, 0.0), y - 1.2, text, font=font, size=size)


#: ``(x in mm from the margin, heading, alignment)``: right-aligned columns are anchored at their right edge.
STEP_COLUMNS = ((10, "Step", "right"), (23, "Stitch", "right"), (35, "Thread", "right"), (39, "Kind", "left"),
                (74, "Colour", "left"), (106, "From", "left"), (123, "To", "left"), (148, "Cost", "right"),
                (152, "Flags", "left"))


def draw_steps_page(sheet: Sheet, project: Project, route: Route, page: Page, stats) -> None:
    first, last = page.steps
    names = {c.id: c.name for c in project.colours}
    stitches = thread_stitch_numbers(route)
    thread_of = {}
    for t in stats.threads:
        for n in range(t.first_step, t.last_step + 1):
            thread_of[n] = t.number
    y = TOP + 5
    for x, head, align in STEP_COLUMNS:
        sheet.text(MARGIN + x, y, head, font="Helvetica-Bold", size=7.5, align=align)
    y += 1.5
    sheet.line(MARGIN, y, PAGE_WIDTH - MARGIN, y, stroke=GRID, width=0.2)
    for n in range(first, last + 1):
        step = route.steps[n - 1]
        y += 3.55
        kind = step.kind.value.replace("_", " ")
        if step.kind.value == "front_stitch" and step.p1 is not None:
            kind += " (diagonal)" if step_kind(step.p1, step.p2) is StepKind.DIAGONAL else " (edge)"
        values = (
            str(n),
            str(stitches.get(n, "")),
            str(thread_of.get(n, "")),
            kind,
            names.get(step.colour_id, "") if step.colour_id else "",
            f"({step.p1.x}, {step.p1.y})" if step.p1 else "",
            f"({step.p2.x}, {step.p2.y})" if step.p2 else "",
            str(step.cost) if step.cost else "",
            ", ".join(f.value.replace("_", " ") for f in step.flags),
        )
        for k, ((x, _, align), value) in enumerate(zip(STEP_COLUMNS, values)):
            if align == "left":  # cut to end 2 mm before the next column, or at the margin
                end = STEP_COLUMNS[k + 1][0] - 2 if k + 1 < len(STEP_COLUMNS) else PAGE_WIDTH - 2 * MARGIN
                value = fit(value, "Helvetica", 7, end - x)
            sheet.text(MARGIN + x, y, value, size=7, align=align)


__all__ = ["draw_report_page", "draw_route_page", "draw_steps_page"]
