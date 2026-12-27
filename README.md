# stitchroute

Deterministic needle routes ("needle solutions") for cross-stitch patterns.
`SPEC.md` is the product specification; `TODO.md` is the development plan
and what is left.

Milestone 1 contains the headless core: domain model, JSON project format
(schema 2), the route data model, route invariants, deterministic
tie-breaking, a `validate` command, and a view-only PySide6 placeholder
window.

Milestone 2 adds the single-colour routing engine and the `route` command.
4-connected regions are stitched perfectly by Lemma 3 of Biedl, Horton and
López-Ortiz, "Cross-Stitching Using Little Thread" (CCCG 2005): every
backside move inside a region is one orthogonal step. Straight chains of
separate cells (diagonal, or with a one-cell gap) are stitched one cross at
a time by Lemma 2. Blocks are ordered by nearest neighbour and 2-opt on
integer travel costs, then whole threads by nearest neighbour, so threads
follow each other across the pattern without jumping (amendment 8); a thread
left over far away moves to where it fits (amendment 9). Ornaments are
worked along the path of their colour (amendment 5): between blocks, or
inside a block when one orthogonal step leads to the ornament and one leads
on to the next cross.

Milestone 3 routes every colour: each colour independently with the
single-colour engine, the colour groups stitched in palette order, each
thread in one colour. The route reports its colours, colour changes and
their total cost.

Milestone 4 detects symmetry exactly on integer token grids, per horizontal
band (or per strip of columns, amendment 9), per colour layer and for the
whole pattern, and copies the route of a solved block to its images under
orientation-preserving generators (translations, half turns, diagonal
mirrors). Nothing is copied across a mirror in a vertical or horizontal axis
or a quarter turn: those swap `/` and `\` and would break the global
over-diagonal, so such blocks are solved on their own.

Amendment 5 lets ornaments join the full crosses' path instead of always
following them: they are sequenced with the cross blocks of their colour,
then each one moves to its cheapest place, between blocks or inside a block,
whenever that lowers the colour's cost. A pattern without ornaments routes
exactly as before.

Milestone 5 exports a project and its route to PDF (`export-pdf`): a cover
with the colour key and page map, symbol chart pages with page overlap,
one route page per thread with arrows, dashed travel and stitch numbers,
report pages with stitch counts, thread lengths, move classes and the
symmetry report, and an optional step table. Route files are read back
strictly (route schema 3). The output is byte for byte reproducible.

Milestone 6 is the editor (`stitchroute`, or `python -m stitchroute`): a
zoomable, pannable canvas with bold lines every 10 cells, drawn as stitches
or as chart symbols; tools for full crosses, half stitches, backstitches,
erasing, rectangle, line and flood fills, and a symmetry brush (mirrors,
diagonal mirrors, turns and the floret, all eight eighths, about the grid
centre, with its mirror lines drawn) that works with every tool; layers for
crosses, ornaments, the route and the backside; undo and redo; the palette
with the thread key; and the route panel: the settings, "Compute needle
solution" (in the background), the threads grouped by colour, the cost
breakdown and the warnings. A route is shown only while the pattern is as it
was routed.
PDF and route JSON export are in the File menu; the first Save, and the
exports, offer the project's name (Edit > Project properties) as the file
name. File > Import picture (and `import-picture` on the command line)
makes a project of a chart drawn one pixel a cross, as a GIF, PNG or BMP:
the background stays empty and each colour becomes the nearest DMC thread
(amendment 23). Amendment 10 lists the choices. Edit > Crop to pattern crops the grid to the stitches, with padding
on each side, and deletes a computed solution after a warning (amendment
11). Edit > Repeat copies part of the pattern to its sides, as drawn or
mirrored again and again, with a faded preview while the positions are set
(amendment 12). The repeat is kept with the project (schema version 3) and
the router copies needle routes along it where the stitches still follow it;
Edit > Kept repeats lists and forgets them, and the View menu's Kept repeats
layer marks them (amendment 13).

An open repeat (amendment 17, project schema 5) keeps a band's or frame's
repeating part once, between its end or corner pieces, and says how many
times it appears. The pattern is stretched out for routing
(`stitchroute.stretch`), and each colour's crosses along the copies are
worked unit by unit (amendment 18): the same route in every unit, each unit's
end joined to the next unit's start, preferably one row off and never on
another back step, so the band can go on for as long as wanted. A flipped
repeat can also be worked stencil by stencil (amendment 19): half a unit,
from one mirror line to the next, each stencil the one before it mirrored and
worked backwards, turning on a cross on the mirror line where that costs
least; unit by unit takes whichever costs less. The route panel's Open
repeats setting can always work a flipped repeat stencil by stencil, or lay
the copies out and back, in lanes worked out once for an endless band, often
cheaper with the length decided first. Where a colour along a band is the
same upside down (mirrored, glided half a period, or turned half round),
mirror lanes (amendment 21) work out one half and lay the other as its image,
out along the top and back along the bottom; unit by unit and out and back
take them where they cost less. On the command line, `route` and `export-pdf`
stretch such a project, with `--copies-across` and `--copies-down` to change
the number of copies, or `--length-across` and `--length-down` to set the
stitched length in cells. In the editor, Edit > Open repeat sets the part and
how often it appears, or the stitched length in cells or centimetres; the
canvas shows the pattern as stitched, the copies diluted with white, and the
tools work on a copy as on the part it repeats. Open repeats of single bands
(amendment 26, project schema 6) give bands of rows, or strips of columns,
side by side each their own part and period, all stretched to one length and
cut where it falls: at the far end, at the near end or as much at both, so
that a towel's border, say, ends alike at both sides.

Milestone 7 replays the route one atomic needle step at a time (View >
Replay, Ctrl+R): play and pause at 1 to 500 steps a second, the previous or
next step, thread or colour change, a slider over every step, and the step
table with the PDF's columns, where a click jumps to that step. The canvas
shows the chart faded, with the stitches done solid on the front, the
travel at the back in the move colours (orthogonal green, diagonal red,
long jump orange), the current step in cyan and the needle; the view is
the front, the back, or both side by side in step, and the back is shown
seen through from the front or turned over, left to right or top to
bottom, as you turn the work. While replaying, a click
on the canvas jumps to the nearest step instead of editing, a drag pans,
and Left and Right step. Amendment 14 lists the choices. With "Last stitch
in the middle" the view keeps the stitch just done in its middle, at any
zoom and as near as the edges allow; while playing it stays there, and
paused it can be dragged until the next step (amendment 24).

The Add colour and Edit colour dialogs list the 501 DMC flosses (numbers,
names and screen colours from Lord Libidan's DMC colour chart) or the 444
Anchor flosses (from xstitchify.com's Anchor colour chart), to search by
number or name and sort by either, with each floss's equivalents in the
other brand (Lord Libidan's conversion chart). Names, colours and pairs
that did not fit were corrected against other published lists
(amendment 27). Picking one sets the colour,
the name, and the DMC and Anchor codes (its own number, and the nearest
equivalent in the other brand); both codes are kept with the project and
shown in the PDF key (amendment 16, project schema 4). Type a colour in the search box (#bd1136,
189 17 54, or hsv 345 91 74), or set one with the Colour button, and the
four threads nearest to it by CIEDE2000 come first, with their difference.
Up to 32 flosses, the threads you keep at hand, can be starred as
favourites: they come next in either order and are kept in your settings,
not in the project (amendment 15).

Regions (amendment 28, project schema 7) keep the route to single letters,
say, of an alphabet: each region is routed on its own, as if it were the
only thing on the cloth, in the order the regions are listed, and the
stitches in no region after them. The selection tools (Select rectangle,
lasso, Selection brush and Select shape, which takes a letter at a click,
its loose dots included) mark cells: Shift adds, Alt or the right button
takes away, Esc clears. The Regions panel makes a region from the
selection, adds cells to one or takes them out, renames and reorders them,
or splits the whole pattern into one region a shape, numbered line by line.
Route selection in the route panel routes only the selected cells, to try
a letter out. On the command line, `route --region NAME` routes one region
and `split-regions` splits a project.

A palette holds up to 78 colours, one chart symbol each (amendment 30): the
twelve shapes from before, solid shapes, marks and stripes inside outlines,
halves, shapes inside shapes, strokes, arrows and dots, all plain geometry
drawn alike in the PDF and on screen. New colours take them simplest first
(fewest pieces), and within the same number of pieces each the least like
those before it, by the first Fourier terms of the symbols at chart size,
with turned and mirrored copies counted as partly alike.

## Running

```bash
pip install -e '.[gui,pdf,test]'
pytest -q
python -m stitchroute.cli validate project.json
python -m stitchroute.cli route project.json -o route.json [--region NAME]
python -m stitchroute.cli split-regions project.json -o split.json [--gap 1] [--names A,B,C]
python -m stitchroute.cli export-pdf project.json route.json -o out.pdf [--step-table] [--enlarged] [--no-tint] [--region NAME]
python -m stitchroute.cli import-picture chart.gif -o chart.stitchroute.json [--name NAME] [--background auto|none|#rrggbb] [--crop]
stitchroute            # or: python -m stitchroute [project.json]
```

The core has no dependencies. PySide6 is only needed for the GUI and
ReportLab only for PDF export; the GUI and PDF tests are skipped without
them (the PDF tests also need pypdf, the editor tests pytest-qt). The GUI
tests run on Qt's offscreen platform. Hypothesis runs
derandomised (`tests/conftest.py`), so the suite has no random examples.

## Layout

```
src/stitchroute/
  core/            headless: no GUI imports (a test enforces this)
    geometry.py      Hole, HolePair, Corner, Diagonal, step classification
    model.py         Colour, Cell, Ornament, RouteSettings, Segment, Project;
                     SymmetryInfo, BandSymmetry, Generator and the orientation sign table
    symbols.py       the 78 chart symbols' geometry and the order new colours take them
    symbol_glyphs.md 2,173 glyphs of thirteen symbol fonts described in words: ideas for more symbols
    route.py         Thread (ordered items), BacksideMove, CostBreakdown, NeedleStep, Route, Diagnostic
    invariants.py    validate_route / check_route
    determinism.py   pick_best / ranked by (integer cost, canonical key); hole_key, port_key
    serialization.py JSON save/load, format "stitchroute.project", schema 6 (reads 2 to 5);
                     route JSON, format "stitchroute.route", schema 3 (with a symmetry report), read back strictly
    samples.py       demo pattern
  routing/         routing engine
    segments.py      front segments of a colour
    perfect.py       Lemma 3 (regions) and Lemma 2 (chains), checked move by move
    travel.py        integer Dijkstra on the hole grid, cost breakdowns
    blocks.py        blocks and their ports, nearest neighbour, 2-opt, or-opt, threads
    periodic.py      open repeats: lanes of an endless band (assignment, patching, local search), their runs
    chains.py        open repeats unit by unit: a ring of moves a unit, joined on no other back step
    stencils.py      flipped open repeats stencil by stencil: mirrored and worked backwards, turning on a pivot
    mirror.py        open repeats the same upside down: one half's lanes, and the other half laid as their image
    lane_order.py    a colour with lanes ordered lanes first
    ornaments.py     ornaments along the path: placement between and inside blocks
    symmetry.py      token grids, bands, generator detection, route copying
    compile.py       NeedleStep compilation, check_compiled
    engine.py        route_project (all colours, palette order), route_colour
    regions.py       a pattern routed region by region, or a selection of cells alone
  export/          PDF export (ReportLab, loaded only by export-pdf)
    stats.py         stitch counts, thread lengths, move classes, symmetry report text
    layout.py        page plan: chart tiles, page map, route views and step labels, report pages
    symbols.py       chart symbols as ReportLab paths, stroked and filled
    sheet.py         millimetre drawing helpers
    chart_pdf.py     cover and chart pages
    route_pdf.py     route, report and step-table pages
    pdf.py           render_pdf
  pictures.py      GIF, PNG and BMP read into RGBA pixels, standard library only
  picture_import.py a chart drawn one pixel a cross as a project: background, nearest DMC threads
  editing.py       headless edit session: undo steps, fill shapes, symmetry brush,
                   cropping, repeats, regions
  stretch.py       open repeats stretched out, band by band: the stitched pattern, axis maps, bands for routing
  selection.py     selection shapes: rectangle, brush, lasso; shapes of stitches, split into regions, outlines
  replay.py        headless replay: positions, the needle, jumps, nearest step, step words
  flosses.py       thread catalogues and conversions: order, search, favourites (at most 32), nearest
  colour_match.py  sRGB to CIELAB, CIEDE2000, colours typed as #rrggbb, RGB or HSV
  data/            dmc.csv and anchor.csv (number, name, rgb), dmc-anchor.csv (dmc, anchor)
  gui/             PySide6 only
    app.py           entry point
    main_window.py   menus, tools, docks, files, background routing, export
    canvas.py        zoom, pan, layers, route and backside overlays, tool strokes, the selection, the replay
    palette_panel.py palette and thread key
    region_panel.py  the selection brush and shape gap, the regions and what to do with them
    route_panel.py   settings, compute, summary, threads, warnings; the routing job
    dialogs.py       new project, colour, properties, crop, PDF options
    repeat_dialog.py repeats, previewed on the canvas
    open_repeat_dialog.py an open repeat's part, band, copies or stitched length
    replay_panel.py  replay controls, views and the step table
    replay_model.py  the step table's rows
    floss_picker.py  DMC or Anchor flosses to pick from: nearest to a colour, then favourites
    settings.py      the user's settings: the favourite flosses
    symbols.py       chart symbols as Qt paths, stroked and filled, and their icons
  cli.py           python -m stitchroute.cli validate | route | export-pdf | import-picture | split-regions
tests/
  fixtures/        text-grid fixtures and the project JSON generated from them
    levels/        the user's own levels: twelve runners as open repeats, twenty-one motifs, four Gyergyói, one hundred and sixteen Ukrainian, five from Russian Rushnik, the Jabberwock, fifty-four from Risunki and fifteen pages of alphabets from Shaposhnikov, a region for each letter, with three patterns of the frames its letters stand in, six of the borders and corners of its sixteenth page, five patterns of its seventeenth, five of its eighteenth, five of its nineteenth, six of its twentieth, four of its twenty-first and five of its twenty-second, a motto among each page's (see its README)
tools/
  text_fixtures.py        text grid -> project JSON (checks size and alphabet, uses the serializer)
  make_three_cherries.py  regenerates tests/fixtures/three_cherries.json
  make_slavic_emblem.py   regenerates tests/fixtures/slavic_emblem.json
  make_two_emblems_mirror_v.py  composes two_emblems_mirror_v.txt from the emblem, then its JSON
  make_green_apple.py     regenerates tests/fixtures/green_apple.json
  make_red_currant.py     regenerates tests/fixtures/red_currant.json
  make_folk_panel.py      regenerates tests/fixtures/folk_panel.json
  make_three_bands.py     regenerates tests/fixtures/three_bands.json
  make_flosses.py         the DMC colour chart page (saved as HTML) -> src/stitchroute/data/dmc.csv
  symbol_order.py         prints the chart symbols' order: fewest pieces first, then each least like those before
```

## Conventions

* Cell `(x, y)`: `x` to the right, `y` downward. Holes are integer grid
  corners; cell `(x, y)` has corners NW `(x, y)`, NE `(x+1, y)`, SW `(x, y+1)`
  and SE `(x+1, y+1)`.
* Diagonals are named `slash` (`/`, NE–SW) and `backslash` (`\`, NW–SE) in
  code and JSON; the glyphs are for display only.
* `RouteSettings.over_diagonal` is the only place the over/under orientation
  exists. Cells have no orientation, so a mixed pattern cannot be represented.
* Canonical order: `(y, x)`, then port index NW, NE, SW, SE, then stable ID.
* Costs are integers. Choices are decided by `(cost, canonical key)`; two
  different candidates with the same key are an error. Nothing uses
  randomness, `hash()` or set order.
* `fabric_count` is stitches per inch (default 14); physical sizes are
  reported in cm, thread lengths in m.

## Route invariants (`validate_route`)

| code | meaning |
| --- | --- |
| `empty-thread`, `thread-endpoint-not-segment`, `items-not-alternating` | `Thread.items` must be `Segment, BacksideMove, …, Segment` |
| `backside-discontinuous` | a backside move does not start where the needle went down, or end where the next segment starts |
| `backside-zero-length`, `backside-same-hole`, `backside-not-unit-steps` | travel has length ≥ 1, never comes back up the hole it went down, and moves in unit steps |
| `bad-step-costs`, `cost-breakdown-mismatch` | one integer cost ≥ 0 per unit step; the breakdown totals the travel costs |
| `unknown-thread-colour`, `thread-colour-mixed` | a thread uses one palette colour for all its segments |
| `front-segment-not-one-step` | a front segment is longer than one step, or has zero length |
| `segment-not-in-pattern`, `colour-mismatch`, `segment-mismatch` | a segment must match one the pattern requires |
| `global-overlap-violation` | a cross diagonal's under/over role disagrees with the global `over_diagonal` |
| `over-before-under` | a cross's over-diagonal comes before its under-diagonal (across threads too) |
| `duplicate-segment`, `missing-segment` | every required segment is worked exactly once |
| `steps-not-compiled` | `Route.steps` is not exactly what the threads compile to (`routing.compile.check_compiled`) |

## Routing (milestones 2 to 4)

* A cell is non-blank iff it has a full cross or a diagonal ornament; an
  orthogonal ornament lies on an edge. Every travel uses one layer, fixed
  before routing starts: the full crosses and diagonal ornaments of all
  colours (the finished pattern).
* A colour's ornaments are sequenced with its full-cross blocks. Then each
  ornament between two blocks moves, if that strictly lowers the colour's
  cost, to another place between blocks or inside a full-cross block between
  two of its segments, reached and left by one orthogonal step, so a perfect
  block stays perfect. Blocks fixed by symmetry are never changed. The cost
  is the connections between blocks (a thread break counts
  `thread_break_cost`) plus the moves inside them.
* An outline (an orthogonal ornament on an edge of a full cross) waits until
  a cross it borders is complete. A cross of an earlier colour already is; an
  outline beside only later colours' crosses cannot wait and is reported
  (`ornament_before_cross` warning).
* Colours are routed independently and stitched in palette order. A colour
  change always ends a thread, so it costs `colour_change_cost` and no
  travel; every colour order has the same number of changes.
* A 4-connected block is entered at an under corner and left at an over
  corner of its first cell in row-major order (four port pairs). A move that
  is not one orthogonal step inside such a block is a bug and stops routing
  (`perfect_construction_failed`); it never falls back silently.
* A chain move that is not one orthogonal step (only possible if something
  is wrong) is replaced by weighted travel and reported as a
  `perfect_fallback` warning.
* A new thread starts when the cheapest travel costs strictly more than
  `thread_break_cost`, is longer than `max_travel_length`, or would have zero
  length (`thread_break` info diagnostic).
* `route` exits 0 on success, 1 for an invalid project, a project it cannot
  route or a route that breaks an invariant, and 2 for read, write and usage
  errors, a `--region` the project does not have among them. Warnings go to
  stderr.
* A project with regions (amendment 28) is routed region by region, in
  order, then the stitches in none, each part alone on the project's grid;
  each thread names its region. A back stitch between two regions goes with
  the first of them, with a `region_border_stitch` warning. `split-regions`
  exits 0 when written, 1 for a project it cannot split (names that clash
  or break the naming rules, open repeats) and 2 for read, write and usage
  errors. Names given run out into numbers: 1, 2, 3 and on.

## Symmetry (milestone 4)

* Tokens: full crosses `(x, y, colour)`, diagonal ornaments (cell, colour,
  orientation) and orthogonal ornaments on their canonical edge. Generators
  map tokens through their holes; everything is integer, axes and rotation
  centres are written in lowest terms (`a*x + b*y = c`, or the centre
  `(a/c, b/c)`).
* Bands are maximal runs of non-empty rows. A single band that does not
  repeat, though a strip of it between empty columns does, is split into
  those strips (amendment 9). Each band, each colour layer of a band and the
  whole pattern are searched for every minimal independent translation, at
  most two (overlap comparison, `tx + ty`, then `ty`, then `tx`; every token
  must reappear one period away, so at least two periods), and for mirrors
  and rotations (exact set equality).
* Full-cross blocks of one colour that `+1` generators map exactly onto each
  other form an orbit. Its first block in canonical order is solved with its
  canonical ports; the route is copied to the rest and their ports fixed.
  Every copy is checked against all route invariants: a bad copy stops
  routing (`symmetry_copy_invalid`). A copy whose moves would cost
  differently, because the stitches around it differ, is skipped and the
  block solved on its own (`symmetry_copy_skipped`, amendment 13). Repeats
  kept with the project add their generators for the blocks inside them, and
  `repeat_not_followed` warns when the stitches no longer follow one.
  Blocks related only by `-1` generators
  are re-solved (`symmetry_resolved`). Ornaments and the connections between
  blocks are never copied.
* Mirror copies (amendment 25): for each colour, the upright and the level
  line across which most of its crosses are mirrored, if at least three
  quarters of them are. A block whose mirror image across it is a whole
  block, its route not fixed by symmetry already, is paired with it: one is
  worked as the colour sequenced without symmetry works it, the other as
  that route's mirror image, worked backwards, so the under diagonal is
  still first. Blocks on the line and blocks that differ from their image
  are solved as usual. Each line offers three ways (worked on one side, on
  the other, or only the pairs whose ports already mirror each other); of
  those that cost no more than without them, the one copying the most
  crosses is kept (`symmetry_mirror_copied`), and its pairs are no longer
  re-solved. On the user's patterns this works about a fifth of gyergyoi
  02, 03 and 04 in mirrored pairs, and the mirrored zodiac signs, at no
  more cost.
* `symmetry_seam_nonunit` warns when fixed ports make a connection longer
  than one orthogonal step where the free ports would have allowed one.

## PDF export (milestone 5)

* A4 portrait. Chart pages at 3 mm a cell, up to 58 x 76 cells a page, with
  three lines under the grid for a key of the page's symbols (what does not
  fit is counted there, and the colour key lists every colour: on the cover,
  and past twelve colours on key pages after it); neighbouring pages
  share two columns or rows. Symbols are vector shapes on a light tint of
  their colour (`--no-tint`: on white); ornaments are lines. Names too long
  for their column are cut short with an ellipsis.
* Route pages show each thread at up to 8 mm a cell. Only front stitches
  are numbered, each thread from 1 in working order (travel is not); the
  title gives the route-wide numbers in brackets. A number is shown every N
  stitches by cell size, every stitch from 6 mm. Each number runs along its
  stitch, kept upright, beside it near the arrow head, without a background.
  `--enlarged` adds 12 mm pages with every stitch numbered.
* Thread lengths are the stitched path, front and back, without tails.
* `export-pdf` exits 0 when written, 1 for an invalid project or route file
  or a route that is not a valid route of the project, and 2 for read, write
  and usage errors or a missing ReportLab.
