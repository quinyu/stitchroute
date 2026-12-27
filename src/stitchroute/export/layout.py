"""Page plan for the PDF: what goes on which page, and where.

Sizes are millimetres on A4 portrait. The plan is deterministic and drawing
free (text widths come from ReportLab's font metrics, which draw nothing), so
page counts, the page map and the step labels can be checked without parsing
a PDF.

* Chart pages tile the pattern at :data:`CHART_CELL` mm a cell. Neighbouring
  pages share :data:`OVERLAP` columns or rows; pages are numbered row by row.
* Each thread gets a route page showing its cells, scaled to fit (at most
  :data:`ROUTE_MAX_CELL` mm a cell). Its front stitches are numbered 1, 2, 3,
  ... in working order (backside travel is not numbered), every N stitches, N set
  by the cell size (:func:`label_interval`). A number lies along its stitch,
  beside it near the arrow head (:func:`stitch_label`). With ``enlarged``, each
  thread also gets pages at :data:`ENLARGED_CELL` mm a cell, tiled like the
  chart, with every stitch numbered.
* Report pages hold the statistics and the symmetry report; the optional step
  table lists every needle step.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from reportlab.pdfbase.pdfmetrics import stringWidth

from stitchroute.core.geometry import Hole
from stitchroute.core.model import Project, Segment
from stitchroute.core.route import NeedleStep, Route, Thread

from .stats import RouteStats, route_stats, symmetry_lines, thread_stitch_numbers

PAGE_WIDTH = 210.0
PAGE_HEIGHT = 297.0
MARGIN = 12.0
HEADER = 10.0  # the title line at the top of every page
FOOTER = 8.0  # the page number line
LABEL = 6.0  # the band for row and column numbers on each side of a chart
KEY_LINES = 3  # lines of the symbol key under a chart grid
KEY_LINE = 4.5
#: The key's band under a chart's bottom numbers: its first baseline 5 mm down, each line's boxes 0.8 mm under
#: its baseline, the last clear of the footer.
KEY_BAND = 6.0 + (KEY_LINES - 1) * KEY_LINE
CHART_CELL = 3.0
OVERLAP = 2  # cells shared by neighbouring chart pages
ROUTE_LEGEND = 30.0  # the legend strip under a route drawing
ROUTE_CAPTION = 6.0  # the line under a route drawing saying which columns and rows it shows
ROUTE_MAX_CELL = 8.0
ENLARGED_CELL = 12.0
ENLARGED_OVERLAP = 1
#: ``(smallest cell size in mm, number every N front stitches)``: denser numbers need bigger cells.
#: A cross is two numbered stitches, one in each half of its cell.
LABEL_INTERVALS = ((6.0, 1), (3.0, 5), (2.0, 10), (1.0, 25))
LABEL_ALONG = 0.64  # a stitch's number is centred this far along it, just before the arrow head
LABEL_SIDE = 0.18  # and this far (in cells) to the right of it, seen in the stitch's direction, clear of the head

TEXT_FONT, BOLD_FONT, TABLE_FONT = "Helvetica", "Helvetica-Bold", "Courier"
#: ``style: (font, size in points, line height in mm)`` for report lines.
STYLES = {
    "heading": (BOLD_FONT, 12.0, 8.0),
    "subheading": (BOLD_FONT, 9.5, 6.0),
    "text": (TEXT_FONT, 9.0, 4.4),
    "item": (TEXT_FONT, 9.0, 4.4),
    "subitem": (TEXT_FONT, 8.5, 4.2),
    "table": (TABLE_FONT, 7.5, 3.6),
    "table_head": ("Courier-Bold", 7.5, 3.8),
}
INDENT = {"item": 4.0, "subitem": 9.0}
STEP_ROWS = 64  # step-table rows per page
KEY_ROW = 6.0  # a colour's row in the colour key
COVER_KEY_ROWS = 12  # colours in the cover's key; the rest go on key pages after it (amendment 30)
KEY_PAGE_ROWS = 40  # colours on each further key page
MM = 72 / 25.4  # points per millimetre


def chart_area() -> tuple[float, float]:
    """The width and height a chart grid may take on a page, above its symbol key."""
    return PAGE_WIDTH - 2 * MARGIN - 2 * LABEL, PAGE_HEIGHT - 2 * MARGIN - HEADER - FOOTER - 2 * LABEL - KEY_BAND


def route_area() -> tuple[float, float]:
    """The width and height a route drawing may take, above its legend."""
    return PAGE_WIDTH - 2 * MARGIN, PAGE_HEIGHT - 2 * MARGIN - HEADER - FOOTER - ROUTE_LEGEND - ROUTE_CAPTION


def text_area() -> tuple[float, float]:
    return PAGE_WIDTH - 2 * MARGIN, PAGE_HEIGHT - 2 * MARGIN - HEADER - FOOTER


def capacity(cell_mm: float, area: tuple[float, float]) -> tuple[int, int]:
    """Whole cells across and down that fit ``area`` at ``cell_mm``."""
    return int(area[0] // cell_mm), int(area[1] // cell_mm)


def tile_starts(size: int, per_page: int, overlap: int) -> list[int]:
    """Where each page starts along one axis: a page shows ``per_page`` cells, the last one what is left."""
    if per_page <= overlap:
        raise ValueError("a page must hold more cells than the overlap")
    starts = [0]
    while starts[-1] + per_page < size:
        starts.append(starts[-1] + per_page - overlap)
    return starts


@dataclass(frozen=True, slots=True)
class Tile:
    """One page's part of a grid: cells ``x0 <= x < x1``, ``y0 <= y < y1``; ``column`` and ``row`` in the page map."""

    number: int  # 1-based, row by row
    column: int
    row: int
    x0: int
    x1: int
    y0: int
    y1: int


def tiles(x0: int, y0: int, x1: int, y1: int, per_x: int, per_y: int, overlap: int) -> tuple[Tile, ...]:
    """Tiles covering cells ``x0..x1`` by ``y0..y1``, row by row."""
    xs = [x0 + s for s in tile_starts(x1 - x0, per_x, overlap)]
    ys = [y0 + s for s in tile_starts(y1 - y0, per_y, overlap)]
    found = []
    for row, ty in enumerate(ys):
        for column, tx in enumerate(xs):
            found.append(Tile(len(found) + 1, column, row, tx, min(tx + per_x, x1), ty, min(ty + per_y, y1)))
    return tuple(found)


def chart_tiles(width: int, height: int) -> tuple[Tile, ...]:
    per_x, per_y = capacity(CHART_CELL, chart_area())
    return tiles(0, 0, width, height, per_x, per_y, OVERLAP)


def label_interval(cell_mm: float) -> int:
    for size, every in LABEL_INTERVALS:
        if cell_mm >= size:
            return every
    return 50


@dataclass(frozen=True, slots=True)
class StitchLabel:
    """A front stitch's number on a route drawing."""

    stitch: int  # the number drawn: the stitch's place in its thread, from 1 (stats.thread_stitch_numbers)
    step: int  # 1-based number of the needle step it labels
    x: float  # the number's centre, in hole coordinates (y down)
    y: float
    angle: int  # the baseline's angle on the page in degrees, counter-clockwise: -45, 0, 45 or 90


def stitch_label(step: NeedleStep, stitch: int, step_number: int) -> StitchLabel:
    """The number of a front stitch: along the stitch, beside it, near the arrow head.

    The baseline runs along the stitch, turned so that the number reads left
    to right or bottom to top: 45 or -45 degrees for a cross diagonal or a
    diagonal ornament, 0 or 90 for an orthogonal ornament.
    """
    dx, dy = step.p2.x - step.p1.x, step.p2.y - step.p1.y
    length = (dx * dx + dy * dy) ** 0.5
    ux, uy = dx / length, dy / length
    # Right of the direction of travel, with y pointing down: (-uy, ux).
    x = step.p1.x + LABEL_ALONG * dx - uy * LABEL_SIDE
    y = step.p1.y + LABEL_ALONG * dy + ux * LABEL_SIDE
    # On the page y points up, so the stitch runs at atan2(-dy, dx); keep the number upright.
    angle = round(math.degrees(math.atan2(-dy, dx)))
    if angle > 90:
        angle -= 180
    elif angle <= -90:
        angle += 180
    return StitchLabel(stitch, step_number, x, y, angle)


def thread_holes(thread: Thread) -> list[Hole]:
    holes: list[Hole] = []
    for item in thread.items:
        if isinstance(item, Segment):
            holes.extend((item.p1, item.p2))
        else:
            holes.extend(item.path)
    return holes


def thread_box(thread: Thread) -> tuple[int, int, int, int]:
    """The holes a thread uses, one cell wider on each side: ``(x0, y0, x1, y1)``.

    The margin may reach past the stitch area (the fabric goes on), so step
    numbers at the pattern's edge are not cut off.
    """
    holes = thread_holes(thread)
    x0 = min(h.x for h in holes) - 1
    y0 = min(h.y for h in holes) - 1
    return x0, y0, max(h.x for h in holes) + 1, max(h.y for h in holes) + 1


@dataclass(frozen=True, slots=True)
class RouteView:
    """A drawing of one thread: the cells ``box`` covers at ``cell_mm``, every ``label_every``-th stitch numbered."""

    thread: int  # 0-based index in the route
    box: tuple[int, int, int, int]  # x0, y0, x1, y1 in holes
    cell_mm: float
    label_every: int
    labels: tuple[StitchLabel, ...]
    part: tuple[int, int] | None = None  # (part, parts) of an enlarged thread


def route_views(project: Project, route: Route, stats: RouteStats, enlarged: bool) -> list[RouteView]:
    views = []
    area = route_area()
    stitches = thread_stitch_numbers(route)
    for index, thread in enumerate(route.threads):
        ts = stats.threads[index]
        box = thread_box(thread)
        width, height = box[2] - box[0], box[3] - box[1]
        cell = min(ROUTE_MAX_CELL, area[0] / width, area[1] / height)
        every = label_interval(cell)
        numbered = [
            stitch_label(route.steps[n - 1], stitches[n], n)
            for n in range(ts.first_step, ts.last_step + 1)
            if n in stitches
        ]
        labels = tuple(label for label in numbered if label.stitch % every == 0)
        views.append(RouteView(index, box, cell, every, labels))
        if not enlarged:
            continue
        per_x, per_y = capacity(ENLARGED_CELL, area)
        parts = tiles(box[0], box[1], box[2], box[3], per_x, per_y, ENLARGED_OVERLAP)
        for tile in parts:
            inside = tuple(
                label for label in numbered if tile.x0 <= label.x <= tile.x1 and tile.y0 <= label.y <= tile.y1
            )
            views.append(
                RouteView(index, (tile.x0, tile.y0, tile.x1, tile.y1), ENLARGED_CELL, 1, inside, (tile.number, len(parts)))
            )
    return views


# -- text ----------------------------------------------------------------------------


def safe_text(text: str) -> str:
    """Text the standard PDF fonts can show: characters outside Windows-1252 become ``?``."""
    return text.encode("cp1252", "replace").decode("cp1252")


def fit(text: str, font: str, size: float, width_mm: float) -> str:
    """``text`` (as :func:`safe_text` gives it), cut short with an ellipsis if it is wider than ``width_mm``."""
    text = safe_text(text)
    limit = width_mm * MM
    if stringWidth(text, font, size) <= limit:
        return text
    cut = len(text)
    while cut > 0 and stringWidth(text[:cut].rstrip() + "\u2026", font, size) > limit:
        cut -= 1
    return text[:cut].rstrip() + "\u2026"


def wrap(text: str, style: str, width_mm: float) -> list[str]:
    """``text`` broken into lines that fit ``width_mm`` in ``style``; words longer than a line are split.

    Spaces at the start of the text are kept (table columns are lined up with them)."""
    font, size, _ = STYLES[style]
    limit = (width_mm - INDENT.get(style, 0.0)) * MM
    lines: list[str] = []
    current = ""
    started = False  # a word, even an empty one from a leading space, is on the current line
    for word in safe_text(text).split(" "):
        candidate = f"{current} {word}" if started else word
        started = True
        if stringWidth(candidate, font, size) <= limit:
            current = candidate
            continue
        if current:
            lines.append(current)
        while stringWidth(word, font, size) > limit:
            cut = len(word)
            while cut > 1 and stringWidth(word[:cut], font, size) > limit:
                cut -= 1
            lines.append(word[:cut])
            word = word[cut:]
        current = word
    lines.append(current)
    return lines


def _metres(value: float) -> str:
    return f"{value:.2f}"


def report_lines(project: Project, route: Route, stats: RouteStats) -> list[tuple[str, str]]:
    """The report as ``(style, text)`` lines, before wrapping."""
    count = project.fabric_count
    names = {c.id: c.name for c in project.colours}
    lines: list[tuple[str, str]] = [("heading", "Stitches and thread")]
    head = f"{'Colour':<22}{'Crosses':>8}{'Ornaments':>10}{'Threads':>8}{'Thread m':>10}"
    lines.append(("table_head", head))
    for c in stats.colours:
        lines.append(
            ("table", f"{names[c.colour_id][:21]:<22}{c.full_crosses:>8}{c.ornaments:>10}{c.threads:>8}{_metres(c.length.metres(count)):>10}")
        )
    total = (
        f"{'Total':<22}{sum(c.full_crosses for c in stats.colours):>8}{sum(c.ornaments for c in stats.colours):>10}"
        f"{len(stats.threads):>8}{_metres(stats.length.metres(count)):>10}"
    )
    lines.append(("table_head", total))
    lines.append(
        (
            "text",
            f"Thread lengths are the stitched path, front and back, at {count} stitches per inch"
            f" ({25.4 / count:.3f} mm a cell), without tails for starting and ending a thread.",
        )
    )
    lines.append(("heading", "Threads"))
    lines.append(
        ("table_head", f"{'#':>3} {'Colour':<14}{'Start':<8}{'Front':>6}{'Travel':>7}{'Orth':>5}{'Diag':>5}{'Long':>5}{'Cost':>6}{'m':>7}  {'Stitches':<11} Steps")
    )
    starts = {"first": "first", "thread_break": "break", "colour_change": "colour"}
    for t in stats.threads:
        lines.append(
            (
                "table",
                f"{t.number:>3} {names[t.colour_id][:13]:<14}{starts[t.start]:<8}{t.full_cross_segments + t.ornaments:>6}"
                f"{t.travel_steps:>7}{t.moves.orthogonal:>5}{t.moves.diagonal:>5}{t.moves.long_jump:>5}{t.cost.total:>6}"
                f"{_metres(t.length.metres(count)):>7}  {f'{t.first_stitch}-{t.last_stitch}':<11} {t.first_step}-{t.last_step}",
            )
        )
    lines.append(
        (
            "text",
            "Start: first thread, a thread break (same colour) or a colour change. Front: front stitches."
            " Travel: backside unit steps. Orth, Diag, Long: backside moves of one orthogonal step, one diagonal"
            " step, or more than one step (long jumps). Cost: integer backside cost. Stitches: the thread's front"
            " stitches counted over the whole route, as in brackets in the route page titles (the drawings count"
            " each thread's stitches from 1). Steps: the needle steps of the step table.",
        )
    )
    moves = stats.moves
    lines.append(("heading", "Backside moves"))
    lines.append(("item", f"One orthogonal step: {moves.orthogonal}"))
    lines.append(("item", f"One diagonal step: {moves.diagonal}"))
    lines.append(("item", f"Long jumps: {moves.long_jump}"))
    lines.append(
        (
            "item",
            f"Travel steps: {sum(t.travel_steps for t in stats.threads)}; backside cost:"
            f" {sum(t.cost.total for t in stats.threads)}; colour changes: {route.colour_changes}"
            f" costing {route.colour_change_cost_total}",
        )
    )
    lines.append(("heading", "Thread breaks"))
    lines.extend(("item", m) for m in stats.thread_breaks) if stats.thread_breaks else lines.append(("item", "None."))
    lines.append(("heading", "Warnings"))
    lines.extend(("item", w) for w in stats.warnings) if stats.warnings else lines.append(("item", "None."))
    lines.extend(symmetry_lines(route.symmetry))
    return lines


def paginate(lines: list[tuple[str, str]]) -> list[tuple[tuple[str, str], ...]]:
    """Wrapped lines, page by page. A heading never ends a page."""
    width, height = text_area()
    wrapped = [(style, part) for style, text in lines for part in wrap(text, style, width)]
    pages: list[list[tuple[str, str]]] = [[]]
    used = 0.0
    for i, (style, text) in enumerate(wrapped):
        need = STYLES[style][2]
        if style in ("heading", "subheading") and i + 1 < len(wrapped):
            need += STYLES[wrapped[i + 1][0]][2]  # keep a heading with the line after it
        if used + need > height and pages[-1]:
            pages.append([])
            used = 0.0
        pages[-1].append((style, text))
        used += STYLES[style][2]
    return [tuple(p) for p in pages]


# -- the document --------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Page:
    number: int  # 1-based page number in the PDF
    kind: str  # "cover", "key", "chart", "route", "report" or "steps"
    title: str
    tile: Tile | None = None
    view: RouteView | None = None
    lines: tuple[tuple[str, str], ...] = ()
    steps: tuple[int, int] | None = None  # first and last step number on a step-table page
    colours: tuple[int, int] | None = None  # the palette positions on a key page, from the first to before the last


@dataclass(frozen=True, slots=True)
class DocumentPlan:
    pages: tuple[Page, ...]
    tiles: tuple[Tile, ...]
    stats: RouteStats

    def of_kind(self, kind: str) -> tuple[Page, ...]:
        return tuple(p for p in self.pages if p.kind == kind)

    def page_range(self, kind: str) -> tuple[int, int] | None:
        found = self.of_kind(kind)
        return (found[0].number, found[-1].number) if found else None


def key_pages(colour_count: int) -> int:
    """How many pages the colour key takes: the cover, and a key page for every :data:`KEY_PAGE_ROWS` colours past
    the cover's :data:`COVER_KEY_ROWS`."""
    return 1 + max(0, math.ceil((colour_count - COVER_KEY_ROWS) / KEY_PAGE_ROWS))


def plan_document(project: Project, route: Route, *, step_table: bool = False, enlarged: bool = False) -> DocumentPlan:
    stats = route_stats(project, route)
    chart = chart_tiles(project.width, project.height)
    names = {c.id: c.name for c in project.colours}
    pages: list[Page] = [Page(1, "cover", safe_text(project.name or "Untitled"))]
    total = len(project.colours)
    for first in range(COVER_KEY_ROWS, total, KEY_PAGE_ROWS):
        last = min(total, first + KEY_PAGE_ROWS)
        pages.append(Page(len(pages) + 1, "key", f"Colour key: colours {first + 1}-{last} of {total}",
                          colours=(first, last)))
    for tile in chart:
        title = (
            f"Chart {tile.number} of {len(chart)}: columns {tile.x0 + 1}-{tile.x1}, rows {tile.y0 + 1}-{tile.y1}"
        )
        pages.append(Page(len(pages) + 1, "chart", title, tile=tile))
    for view in route_views(project, route, stats, enlarged):
        t = stats.threads[view.thread]
        region = route.threads[view.thread].region
        title = (
            f"Thread {t.number} of {len(stats.threads)}: "
            + (f"region {region}, " if region is not None else "")
            + f"{names[t.colour_id]},"
            f" stitches 1-{t.last_stitch - t.first_stitch + 1} ({t.first_stitch}-{t.last_stitch})"
        )
        if view.part is not None:
            title += f", enlarged part {view.part[0]} of {view.part[1]}"
        pages.append(Page(len(pages) + 1, "route", safe_text(title), view=view))
    for part in paginate(report_lines(project, route, stats)):
        pages.append(Page(len(pages) + 1, "report", "Report", lines=part))
    if step_table:
        total = len(route.steps)
        for first in range(1, total + 1, STEP_ROWS):
            last = min(total, first + STEP_ROWS - 1)
            pages.append(Page(len(pages) + 1, "steps", f"Step table: steps {first}-{last} of {total}", steps=(first, last)))
    return DocumentPlan(tuple(pages), chart, stats)


__all__ = [
    "CHART_CELL",
    "DocumentPlan",
    "OVERLAP",
    "Page",
    "RouteView",
    "Tile",
    "capacity",
    "chart_area",
    "chart_tiles",
    "key_pages",
    "fit",
    "StitchLabel",
    "label_interval",
    "stitch_label",
    "plan_document",
    "report_lines",
    "route_area",
    "tile_starts",
    "tiles",
]
