# TODO

The development plan for stitchroute, and what is left. We decide the next
steps as we go: when a plan changes, change this file in the same commit.

The plan was laid out with DeepSeek, and the briefs for milestones 1 to 4
followed it. DeepSeek's original plan had eight milestones numbered 0 to 7; the
scaffold took number 1, so the repository counts seven (1 to 7). Ornaments
had no milestone of their own: they came in with milestones 2 and 3, and
amendments 5 and 6 changed how they are routed.

DeepSeek's last summary was written without the later work (amendments 5
and 6, the fixtures), so this file corrects it where they differ: milestone 4
is closed, the ornament phase of milestone 3 no longer exists, and `main` is
the branch to build on (the `claude/milestone-1-scaffold` branch is gone). For
milestones 5 to 7, `SPEC.md` (sections 7 to 9) describes what they should
do; there were no briefs for them. Milestone 5 was built from section 8 alone,
its choices listed in amendment 7.

## Milestones

- [x] **1. Scaffold** (0568ad8): headless core, domain model (`Project`,
  `Colour`, `Cell`, `Ornament`, `RouteSettings`), JSON save/load, core
  invariants, `validate` CLI, PySide6 placeholder window. Aligned with
  `SPEC.md` in amendment 1.
- [x] **2. Single-colour routing** (8314877): atomic segments and blocks,
  the perfect route for 4-connected regions (Lemma 3 of Biedl, Horton and
  López-Ortiz), diagonal chains, weighted travel, block sequencing, thread
  breaks, the replay compiler (`routing/compile.py`), `route` CLI.
  Amendment 2.
- [x] **3. Multi-colour routing** (b1cf924): every colour routed in palette
  order, colour changes and their cost, occupancy rules. Amendment 3.
- [x] **4. Symmetry** (d5dc26c): bands, exact token grids, translations,
  mirrors and rotations, orientation signs, per-band and per-colour layers,
  route copying across `+1` generators, re-solving across `-1` generators.
  Amendment 4. Closed by its two rulings: at least two periods for a
  translation (8efcb8a) and every minimal independent translation reported
  (398cc83, amendment 6).
- [x] Amendment 5 (f793f0f): ornaments are worked along their colour's path,
  in one occupancy layer; the separate ornament phase of milestone 3 is gone.
- [x] Amendment 6 (3c81597, 398cc83): outline strokes wait for a full cross
  they border; every minimal independent translation is reported.
- [x] Fixture addendum, before milestone 5: see Fixtures below (one fixture
  left open).
- [x] **5. PDF export** (`SPEC.md` section 8, amendment 7): chart pages
  (cover, symbol chart, 10x10 grid, row/column numbers, centre arrows, page
  overlap, ornaments as lines, legend), route pages (front diagonals as
  arrows, backside travel dashed, step numbers, penalty legend, thread-break
  markers), report pages (stitch and thread totals, move counts, breaks,
  warnings, symmetry report), optional step table. CLI: `export-pdf`
  (section 9). Route files are read back (route schema 2).
- [x] **6. GUI editor** (`SPEC.md` section 7, amendment 10): PySide6 canvas,
  zoomable and pannable, with 10-cell bold lines, stitches or chart
  symbols; palette and thread key; tools (full cross, half stitches,
  backstitches, erase, rectangle, line and flood fill, symmetry brush) and
  layers; undo and redo; route panel (settings, "Compute needle solution"
  in the background, threads by colour, cost breakdown, warnings); PDF and
  route export with the step-table checkbox.
- [x] Amendments 11 to 13: crop to the pattern with padding (aea3918);
  repeats, clean or flipped, with a faded preview (89cd08a); repeats kept
  with the project for routing, project schema 3, and synthetic tests that
  no stitch is doubled.
- [x] **7. Replay** (`SPEC.md` section 7, replay panel; amendment 14): a
  headless replay of the compiled steps (`replay.py`), one needle step at a
  time; the step table with the PDF's columns; play/pause, previous/next
  step, thread and colour change, slider, speed; front, back and split views
  with the move colours of section 7, the back seen through or turned over
  either way; clicks on the canvas pick a step.
- [x] Amendment 15: the DMC catalogue (501 flosses) in the colour dialogs,
  searchable, by number or name, with up to 32 favourites first.
- [x] Amendment 15: the Anchor catalogue (444 flosses), the DMC and Anchor
  conversions (446 pairs), and the four nearest threads to a typed or
  dialled colour by CIEDE2000.
- [x] Amendment 16: an Anchor code kept with each colour (project schema 4),
  in the dialog, the side panel and the PDF key. DMC and Anchor only: no
  Kreinik.
- [x] Amendment 17: open repeats (project schema 5): a band's or frame's part
  kept once between its end or corner pieces, stretched out to any number of
  copies, and routed as an endless band of periodic lanes; on the command
  line with `--copies-across` and `--copies-down`.
- [x] Amendment 17, the editor: the copies shown diluted with white between
  the part and the end piece, rows and columns counted as stitched; the tools
  work on a copy as on the part; Edit > Open repeat sets the part and its
  number of copies; the route, replay and PDF are of the stitched pattern.
- [x] Amendment 18: open repeats worked unit by unit, each unit's end joined
  to the next one's start on no other back step, preferably one row off;
  out and back kept as a route setting.
- [x] Amendment 19: flipped open repeats worked stencil by stencil, half a
  unit from mirror line to mirror line, each stencil the one before it
  mirrored and worked backwards, turning on a cross on the mirror line where
  that costs least, no turn on another back step; "stencil by stencil" as a
  route setting.
- [x] Amendment 20: an audit by three independent reviews (routing, the
  core and its files with the PDF, the editor), with each fault found put
  right and tested (1107d62 and after), and faster routing with every route
  the same (601e8d9): chart pages hold 58 x 76 cells to keep the symbol key
  off the footer. Open repeats: a crash on a stencil of one cross on a
  mirror line (dd6e62c); joins one row off, both joins priced; ways combined
  round frames from uniform starts.
- [ ] Amendment 20, not yet: with `thread_break_cost` near 0 every cross is
  a thread, and ordering hundreds of threads is slow (minutes at 0).
- [x] Amendment 21: mirror lanes, for a band that is the same upside down
  (mirror, glide or half turn): one half's lanes worked out, by pieces, and
  the other half laid as their image, worked backwards under a reflection;
  offered unit by unit and out and back where they cost less every period.
  The user's twelve runners (in compact form) and twenty-one motifs, the
  twelve signs of the zodiac and six florets among them, kept as test fixtures in
  `tests/fixtures/levels`, with four Gyergyói patterns imported from
  pictures (amendment 23), one hundred and sixteen Ukrainian ones read
  off redrawn charts of eleven pages of a book of 1930 (Narodni
  vyshyvky), thirty-five of them letters, and one from a book titled
  Russian Rushnik, read off a chart.
- [ ] Amendment 21, not yet: small closed pieces beside the strands are
  lanes of their own with a thread break every period; joining them to the
  strands might cost less, with fewer lane ends at the end pieces.
- [ ] Amendments 18 and 19, back steps: other back steps of a unit or a
  stencil's period may still lie on each other, and those of different
  colours or of the end pieces on a chain's; they are counted, not avoided.
- [x] Floret symmetry (amendment 22): the symmetry brush's both diagonals
  and floret, all eight eighths, on square grids, with the brush's mirror
  lines drawn on the canvas. The router already finds all eight symmetries
  of a square (amendment 4).
- [ ] Amendment 22: keeping a floret with the project, so that one eighth
  alone is drawn and the other seven are shown diluted, as an open repeat's
  copies are.
- [x] Amendment 24: the replay can keep the last stitch in the middle of
  the view, at any zoom, as near as the edges allow; while playing the view
  stays with it, and paused it can be dragged, also with a plain left drag.
- [x] Amendment 23: charts from pictures, one pixel a cross: GIF, PNG and
  BMP read with the standard library; the background left empty, each
  colour the nearest DMC thread; `import-picture` and File > Import picture.
- [ ] Amendment 23, not yet: run-length compressed BMP, JPEG, pictures drawn
  several pixels a cross or with grid lines.
- [x] Amendment 25: mirror copies, about the upright or level line that at
  least three quarters of a colour's crosses are mirrored across: a block
  whose image is a whole block worked as its partner's route mirrored and
  worked backwards, kept where the colour costs no more.
- [x] Amendment 26: open repeats of single bands (project schema 6, written
  only where used): bands of rows or strips of columns side by side, each
  with its own part and period, all stretched to one length in cells or
  centimetres; the copies fill the part or the whole band and are cut at the
  far end, the near end or centred, a flipped band then mirrored about the
  middle. Each band is its own periodic band for routing. Russian Rushnik 1
  at 31, 61 and 91 columns and Narodni vyshyvky 55 down its columns are
  stretched so in the tests.
- [ ] Amendment 26, not yet: a frame with bands each way; a room for the
  copies other than the part or the whole width in the editor; a centred
  placing that stays put as crosses are drawn at its ends (its tie is broken
  by the crosses it cuts).
- [x] Amendment 27: the floss data checked against other published lists:
  39 DMC names and 3766's colour, 13 conversion pairs (six of them shuffled
  on the chart) and two pairs added (Blanc, 603), for 448, and three Anchor
  names and four swatch colours corrected.
- [x] Amendment 28: regions and the selection, each routed on its own:
  regions kept with the project (schema 7), routed one by one and the rest
  after them; the selection tools (rectangle, lasso, brush, shape), the
  Regions panel and Route selection in the editor; `route --region`,
  `export-pdf --region` and `split-regions` on the command line.
- [ ] Amendment 28, not yet: regions together with open repeats; a choice
  kept for a back stitch between two regions (it goes with the first).
- [x] Amendment 29: faster routing on big charts, every route the same:
  the sorted crosses kept, more translations ruled out before the full
  check, the block order's cost tables filled from the holes a search
  reaches; a picture chart of 97,677 crosses routes in about 26-29 s,
  from 69 s.
- [ ] Amendment 29, not yet: incremental block and thread orders and
  ornament placement, or 2-opt from near neighbours (routes may change).
- [x] Amendment 30: 78 chart symbols, one geometry for the PDF and the
  screen, simplest first and each least like those before it; the palette
  holds 78 colours, the colour key goes on over key pages after the cover.
- [ ] Amendment 30, not yet: symbols drawn white on a dark colour's tile.
- [ ] Amendment 25, not yet: laying every cross that matches its image
  (splitting blocks at the crosses that differ) cost the Gyergyói patterns
  2 to 7% more thread, as each part of a split block is entered at its own
  root; it could be offered as a choice for those who want both halves
  worked alike. A floret's straight mirrors could copy whole orbits of its
  turns, which are re-solved now.
- [ ] Amendment 17, the solver: on the user's red and black band the lanes'
  back costs about 4% more than routing without them (counting each thread
  at `thread_break_cost`), though the assignment's bound is below it; better
  joining of the closed loops would close the gap.
- [x] Amendment 15, checked (amendment 27): the four chart pairs whose
  colours are far apart (DMC 3818-926, 3866-936, 3857-95, 3859-923) are four
  of six that the chart shuffled among themselves.

## Fixtures

Text grid in `tests/fixtures/<name>.txt` as the source of truth, JSON
generated by `tools/make_<name>.py` with the serializer.

- [x] `three_cherries` (798b6c6): 22 x 23, red and black.
- [x] `red_black_band`: the user's band, 17 x 7, red and black, one period of
  16 columns and its first column again, with a flipped open repeat from the
  middle of column 6 to the middle of column 14 (amendment 17).
- [x] `slavic_emblem` (cf9a085): 41 x 55 single-colour knot, read from a
  scanned chart (DeepSeek's summary calls it a synthetic D2 emblem; this
  knot is D2 too: both mirrors and the half turn). The chart's centre circle
  is a symmetry marker, stitched in black.
- [x] `two_emblems_mirror_v`: two emblems side by side, two columns apart,
  the second the mirror image of the first. The grid is composed from
  `slavic_emblem.txt`. As the knot is its own mirror image, the copies are
  identical: the detector also reports the translation between them, and
  the second knot's route is copied by that translation.
- [x] `green_apple`: 23 x 27, green apple, dark green leaf, brown stem, read
  from a scanned chart with its measured colours. No exact symmetry: rows
  8 to 26 are mirror-symmetric, the leaf and stem above are not, and the
  detector reports nothing.
- [x] `red_currant`: 23 x 38, a sprig of ten red currants with brown spots,
  dark green leaves, light green stems and leaf veins, read from a scanned
  chart with its measured colours. The veins are full crosses (they look
  dotted in the scan only through compression). No symmetry; the separate
  berries, veins and spots give 23 threads.
- [x] `folk_panel`: 135 x 75, red and black, three outlined lobes between
  four eight-pointed stars, read from a rendered picture of the stitches
  (pitch and phase measured, no chart grid). A half turn holds for the
  whole pattern; the middle lobe's chiral motif breaks both mirrors, which
  hold for the black layer alone.
- [x] `three_bands`: 131 x 76, red, read from a rendered picture of the
  stitches like `folk_panel`. Three vertical bands, cut off at the top and
  bottom: a border of hearts down each side (repeat 19 rows) and a band of
  rosettes (repeat 28 rows), each with mirrors across its rows; the borders
  mirror each other, the middle band has no left-right mirror. No row is
  empty and the whole does not repeat, so detection splits it into seven
  strips at its empty columns (amendment 9), each with its own repeat.
- [ ] `two_emblems_rot180`: open. Turning the second knot by a half turn
  gives the same grid as mirroring it, so with this knot the fixture would
  repeat `two_emblems_mirror_v`. It needs a motif without the half-turn
  symmetry, or it is dropped.

## Open choices to confirm

Each amendment in `SPEC.md` section 13 lists the implementation choices its
rulings did not cover; those of amendments 4 to 15 are still marked "to
confirm".

## Later

Deferred in `SPEC.md` or the briefs, with no milestone yet:

- `cross_first` routing mode (reserved in `RouteSettings`).
- Colour permutations in symmetry detection (section 6.6, step 4).
- Clustering connected components into bands, beyond splitting at empty rows
  and, for a single band that does not repeat, at empty columns (amendment 9).
- A spatial colour order (`routing/colours.py`), if a cross-colour cost is
  introduced.
- Backside show-through modelling.
- From milestone 6 (amendment 10): resizing the grid other than by cropping
  to the pattern (amendment 11); one undo step for consecutive settings
  changes; a symmetry brush about another centre.
- Repeats (amendment 12): a gap between copies; a number of copies.
- Kept repeats (amendment 13): copying ornaments and the travel between
  blocks along a kept repeat; repeat generators for blocks that reach outside
  the repeat.
- Replay (amendment 14): exporting the replay as frames or a video.
- Open repeats of single bands (amendment 26) kept with the patterns whose
  strips repeat with periods of their own, so that each can be stitched to
  any length: Narodni vyshyvky 10 (clover leaves every 33 rows, a butterfly
  every 52; the user: "We will look at strip repeats later"), 16 (tulips
  every 12, diamonds every 10), 25, 34, 38, 42, 44, 47, 49, 55, 56, 62, 63,
  64, 65, 66, 104, 106 and 107 (their periods are in the fixtures README),
  and Russian Rushnik 1 (crowns every 4 columns over a field every 30; the
  user: "That pesky little top row would make this a large length"), whose
  photograph shows it stitched across a towel ("it has the pattern at both
  ends of it"), so its length is the towel's width. The fixtures keep the
  charts as drawn.
- Half-drop repeats: a field that repeats along two slanting shifts at
  once, as Narodni vyshyvky 2, 12, 17, 54 and 66 do (54's every 25 rows down
  and 25 columns across, so every 50 rows straight down, in 56 rows).
  Detection takes one shift at a time and asks it to repeat every cross
  (the two-period rule), which neither slanting shift does on its own, and
  their straight repeat is drawn less than twice, so the router copies
  none of it; nor would it with the few cells that break each shift.
- Replay (amendment 24): keeping the replay's options (speed, view, back,
  the last stitch in the middle) between sessions, as the favourites are.

## Housekeeping

- `tests/test_model.py` imports `Hole` without using it (pyflakes).
