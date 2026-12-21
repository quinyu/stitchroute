# SPEC.md — stitchroute

## 1. Purpose and scope

`stitchroute` is a deterministic needle-solution planner for cross-stitch patterns. It accepts a grid pattern containing full cross stitches, optional single-step ornaments, and multiple colours; produces a needle route with a neat backside; detects and exploits pattern symmetries; and exports charts, route diagrams, and a step-by-step replay.

The core must be headless and testable from the CLI. The GUI is a PySide6 front end over the same core.

### MVP scope

- Grid-based pattern editor and JSON project format.
- Full cross stitches, 2–4 colours initially.
- Single diagonal ornaments and single orthogonal ornaments, explicitly marked as ornaments.
- Global X-overlap orientation, fixed for the whole pattern.
- Deterministic needle solution with orthogonal backside movement preferred; diagonal and long backside moves penalized; thread breaks when cheaper than an ugly travel.
- Symmetry detection for translation, 180° rotation, reflection, and optional colour permutation; per-band and per-colour-layer handling.
- PDF export: chart pages, colour key, route report.
- GUI replay, one atomic needle step at a time, with front and back views.

### Non-goals for now

- Gobelins (single diagonals as bulk fills).
- Multi-diagonal fills, blended colours.
- French knots, beads, specialty stitches.
- Machine-embroidery formats.
- Perspective or non-rectangular grids.
- Fully optimal routing for arbitrary disconnected patterns; connected regions are solved exactly, disconnected regions use deterministic heuristics.
- Backside show-through modelling; later.
- `cross_first` routing mode; later.

---

## 2. Terminology

- **Hole**: integer grid point `(x, y)`.
- **HolePair**: an undirected pair of two holes. Pure geometry; not a front segment.
- **Cell**: square between four holes.
- **Full cross**: two diagonals in one cell.
- **Under-diagonal / over-diagonal**: the two diagonals of a full cross. Their global orientation is fixed by `RouteSettings.over_diagonal`.
- **Front segment**: one atomic front stitch. Either one diagonal of a full cross, or one ornament.
- **Backside move / travel**: needle movement on the back between front segments.
- **Thread**: one continuous physical thread path: ordered `items` alternating front segments and backside moves. One thread is one colour.
- **Route**: collection of threads plus compiled replay steps and diagnostics.
- **Ornament**: optional single diagonal or single orthogonal front stitch. Ornamental only. Must be exactly one cell step, and its stated `kind` must match its endpoints.
- **Front-front repeat**: a repeat whose dominant generator is orientation-preserving (`+1`).
- **Front-back repeat**: a repeat whose primitive generator is orientation-reversing (`−1`). Routes must not be copied across that generator.

---

## 3. Geometry and domain model

Coordinates: `x` increases right, `y` increases down.

For cell `(x, y)`:

- `NW = (x, y)`
- `NE = (x + 1, y)`
- `SW = (x, y + 1)`
- `SE = (x + 1, y + 1)`

Diagonals:

- `backslash` (displayed `\`) = NW–SE
- `slash` (displayed `/`) = NE–SW

Code and JSON use the names `slash` and `backslash`. The glyphs `/` and `\` are for documentation and display only.

Port order of a cell's corners is fixed: NW, NE, SW, SE (port index 0, 1, 2, 3).

### Core data types

```text
Project
  width, height                  # in cells
  fabric_count: int = 14         # stitches per inch; positive
  colours: [Colour]              # the palette, in palette order; at most 12 (one per chart symbol)
  cells: dict[(x, y)] -> Cell    # only cells with a full cross
  ornaments: [Ornament]
  route_settings: RouteSettings
  symmetry: SymmetryInfo | None  # reserved; derived data, cleared on every pattern edit, not stored

Colour
  id: str
  name: str
  rgb: "#rrggbb"                 # stored lower case; helper rgb_tuple -> (r, g, b)
  symbol: str                    # a chart shape name, see 3.2
  dmc_code: str | None

Cell
  x, y
  colour_id: str                 # the full cross colour

Ornament
  id: str                        # stable, serialized
  kind: "diagonal" | "orthogonal"   # stated, not derived; must match p1-p2
  colour_id: str
  p1: Hole
  p2: Hole                       # stored in canonical order, p1 < p2
  role: "ornament"               # constant

RouteSettings
  over_diagonal: "slash" | "backslash"   # global, immutable for a route
  routing_mode: "perfect"                # "cross_first" reserved; not implemented yet
  diagonal_penalty: int = 4              # at least 1
  long_jump_penalty: int = 1
  empty_cell_penalty: int = 1
  thread_break_cost: int = 10
  colour_change_cost: int = 2
  max_travel_length: int | None = None   # no hard maximum unless set

Segment
  kind: "full_cross_diagonal" | "ornament"
  cell: (x, y) | None
  colour_id: str
  role: "under" | "over" | "ornament"
  p1: Hole                       # in a route the needle comes up at p1 and goes down at p2
  p2: Hole
  orientation: "slash" | "backslash" | None

Thread
  colour_id: str
  items: [Segment | BacksideMove]   # ordered, alternating, starting and ending with a Segment
  cost_breakdown: CostBreakdown

BacksideMove
  path: [Hole]                   # every hole passed, p1 ... p2, one unit grid step apart
  step_costs: [int]              # the integer cost of each unit step
  p1, p2, length, diagonal, cost # derived: path[0], path[-1], unit steps, any diagonal step, sum(step_costs)

CostBreakdown
  step_cost, diagonal_penalty, long_jump_penalty, empty_cell_penalty: int
  total                          # their sum; equals the sum of the thread's backside move costs

NeedleStep
  kind: "thread_start" | "travel" | "front_stitch" | "thread_end"
  colour_id: str | None
  p1: Hole | None
  p2: Hole | None
  segment_ref: Segment | None
  cost: int = 0
  flags: [str]                   # diagonal_backside, long_jump, thread_break, colour_change, ornament

Route
  threads: [Thread]
  steps: [NeedleStep]            # compiled from threads; never edited separately
  diagnostics: [Diagnostic]

Diagnostic
  severity: "info" | "warning"
  code: str
  message: str
```

`Thread.items` is the ordered route representation. `NeedleStep`s are compiled from it (5.9); there is no needle-up/needle-down representation.

JSON serialization must be deterministic: stable key order, stable list order, no set iteration.

### 3.1 Project file

A project file is a JSON object with the keys `format` (`"stitchroute.project"`), `schema_version` (`2`), `name`, `width`, `height`, `fabric_count`, `colours`, `cells`, `ornaments`, `route_settings` and `symmetry`, written in that order.

- `colours`: `{id, name, rgb, symbol, dmc_code}` in palette order. `dmc_code` may be omitted when loading.
- `cells`: `{x, y, colour}`, row-major.
- `ornaments`: `{id, kind, colour, p1, p2}`, holes as `[x, y]`, in canonical order.
- `route_settings`: `over_diagonal` is required; the other fields take their defaults when omitted.
- `symmetry`: reserved; always `null`.

Loading is strict. Unknown keys, duplicate keys, `NaN`, wrong types, duplicate cells and anything the model refuses are errors, and every problem is reported with its JSON path. Schema version 2 has no backward compatibility with version 1.

### 3.2 Chart symbols

`Colour.symbol` is a shape name from this fixed list, in this order:

```text
circle, square, diamond, triangle_up, triangle_down,
triangle_left, triangle_right, plus, cross, star,
hexagon, heart
```

Each colour has its own symbol. Symbols are drawn as vector shapes in the PDF. A palette larger than the list fails validation with a clear error.

### 3.3 Ornament rules

The model enforces these on every edit and on load:

- An ornament is exactly one step (see invariant 4), and its stated `kind` matches its endpoints.
- Two diagonal ornaments may not occupy the same cell.
- A diagonal ornament may not occupy a cell that has a full cross, and a full cross may not be placed in a cell that holds a diagonal ornament.
- No two ornaments may have the same undirected endpoints, even if their colours differ.
- Orthogonal ornaments may border full-cross cells; ornaments do not conflict merely by sharing a hole.
- Ornament endpoints lie within the fabric grid: `0 <= x <= width`, `0 <= y <= height`.
- Ornament ids are unique within a project.

### 3.4 Units

- `fabric_count` is stitches per inch. One cell is `2.54 / fabric_count` cm.
- Physical dimensions are reported in cm; thread lengths in m.
- Route costs stay integer grid units. Physical length conversion is for PDF and report output only and may use floats; floats are never used in cost comparisons or tie-breaking.

---

## 4. Invariants

These are non-negotiable. Route invariants are checked and reported by `validate_route` (`core/invariants.py`), which reports every issue it finds, in route order. Project invariants (4, 9) are enforced by the model on every edit and on load.

1. **Global overlap invariant.** Every full cross uses the same geometric over-diagonal orientation given by `RouteSettings.over_diagonal`. If `over_diagonal == "backslash"`, every full cross has its `\` diagonal over and its `/` diagonal under. If `over_diagonal == "slash"`, the reverse. No exceptions. Ornaments are single segments and are exempt from the under/over pair rule, but they must still respect their declared orientation.

2. **Precedence invariant.** For every full cross, its under-diagonal segment appears before its over-diagonal segment in route order. They need not be adjacent. The route may interleave diagonals from different crosses.

3. **Non-zero connection invariant.** `Thread.items` alternate `Segment, BacksideMove, Segment, ...`, starting and ending with a `Segment`: no adjacent segments, no adjacent backside moves. Each backside move starts where the previous segment ended and ends where the next one starts, moves in unit grid steps, and has length ≥ 1. Do not start the next front stitch at the exact hole where the previous one ended. A backside move must never have zero length.

4. **Ornament length invariant.** A single diagonal ornament is exactly one cell diagonal: endpoints differ by `(±1, ±1)`. A single orthogonal ornament is exactly one cell edge: endpoints differ by `(±1, 0)` or `(0, ±1)`. Reject any ornament longer than that, and any ornament whose stated `kind` does not match its endpoints.

5. **Ornament separation invariant.** Ornaments are not included in the full-cross connected-region graph. They must not change the perfect route of the full-cross bulk. They are routed as separate one-segment blocks.

6. **Determinism invariant.** No RNG anywhere. No floating-point cost comparisons. Tie-breaking is canonical and row-major: sort by `(y, x)`, then `port_index` in the fixed order NW, NE, SW, SE, then stable ID. No `(x, y)` ordering anywhere. All costs are integers.

7. **Completeness invariant.** Every cell with a full cross has exactly two segments in the route (under and over). Every ornament has exactly one segment. No front segment is duplicated.

8. **Thread colour invariant.** A `Thread` contains front segments of exactly one colour. A colour change ends the current thread and starts a new thread. (Colour-change cost is still accounted for when ordering colour blocks.)

9. **Ornament conflict invariant.** The ornament rules of 3.3 hold for every project.

---

## 5. Routing engine

### 5.1 Atomic front segments

Route at **diagonal granularity**, not whole-X granularity.

- One full cross at `(x, y)` becomes:
  - under-diagonal segment;
  - over-diagonal segment;
  - precedence constraint: under before over.
- One ornament becomes one segment.
- The engine may complete a full cross immediately or interleave its under and over segments with other crosses. Both are valid as long as precedence holds.

### 5.2 4-connected full-cross regions: perfect stitching

A **4-connected region** is a maximal set of same-colour cells connected orthogonally (edge-adjacent).

For each connected region, implement the constructive perfect-stitching algorithm (Biedl–Horton–López-Ortiz) at diagonal granularity:

- There exists a route through the region in which every inter-diagonal backside connection is exactly one orthogonal grid step.
- The construction is recursive insertion of cells/subregions at the diagonal level.
- Precompute a **port table** for adjacent cells: which exit corners of one cell are unit-orthogonally adjacent to which entry corners of the other.
- The algorithm must choose a unit-orthogonal connection whenever the theorem guarantees one. If the implementation cannot find one, it must fall back to the weighted travel graph and emit a controlled diagnostic warning, not silently emit a diagonal backside move.

Acceptance for a connected region:

- Every inter-diagonal travel inside the region is exactly one orthogonal step.
- Zero diagonal backside moves inside the region.
- Every full cross under precedes over.
- Every full cross visited exactly once.
- Global `over_diagonal` unchanged.

### 5.3 8-connected diagonal chains: port-parity lemma

A **diagonal chain** is a sequence of same-colour cells connected only by corner adjacency (8-connectivity), not 4-connectivity.

Such chains can be routed X-by-X with exactly one orthogonal backside step between consecutive cells, while preserving the global over-diagonal orientation. Therefore they do not require the interleaved perfect-stitching treatment, and they should not be fragmented into isolated single stitches.

Assume `over_diagonal == "backslash"`. Then under is `/`, over is `\`.

- **Down-right chain**: cells `(x+k, y+k)`.
  - Enter each cell at `SW`.
  - Under `/`: `SW → NE`.
  - Backside: one orthogonal step left `NE → NW`.
  - Over `\`: `NW → SE`, exit at `SE`.
  - Next cell's `SW` is one orthogonal step down from `SE`.

- **Down-left chain**: cells `(x−k, y+k)`.
  - Enter each cell at `NE`.
  - Under `/`: `NE → SW`.
  - Backside: one orthogonal step right `SW → SE`.
  - Over `\`: `SE → NW`, exit at `NW`.
  - Next cell's `NE` is one orthogonal step down from `NW`.

If `over_diagonal == "slash"`, swap the roles of the diagonals and use the analogous corner pairs.

**Kinks and port constraints.** At a turn or a junction between a diagonal chain and another structure, a cell may need a different entry/exit port pair. Each block exposes valid `(entry_hole, exit_hole)` pairs. Joining two blocks is allowed only if `exit(A)` to `entry(B)` is exactly one orthogonal step. If no valid port pair exists, split the block or fall back to the weighted travel graph with a diagnostic warning. Never silently emit a diagonal backside move.

### 5.4 Mixed connectivity and port-constrained blocks

A **block** is any of:

- a 4-connected full-cross region;
- an 8-connected diagonal chain;
- a single full-cross cell;
- an ornament (one segment).

Each block exposes a set of valid `(entry_hole, exit_hole)` pairs. For a single full cross with `over_diagonal == "backslash"`, valid port pairs include `(SW, SE)`, `(SW, NW)`, `(NE, SE)`, `(NE, NW)` — entry at an under-diagonal endpoint and exit at an over-diagonal endpoint, with a unit-orthogonal backside step between under and over.

Block joining:

- Prefer a direct one-orthogonal connection between `exit(A)` and `entry(B)`.
- Otherwise use the weighted travel graph and pay the travel cost.
- If the best travel cost exceeds `thread_break_cost`, end the thread and start a new one.

Ornaments are separate blocks and never enter the full-cross region graph.

### 5.5 Disconnected blocks and sequencing

For each colour:

1. Build blocks.
2. Choose candidate start/end ports for each block.
3. Sequence blocks with nearest-neighbour using weighted port-to-port travel cost.
4. Improve block order with deterministic 2-opt over the block order only. Do not alter internal block routes. Tie-break by block ID and port coordinates.
5. Connect blocks in order. If the connection cost exceeds `thread_break_cost`, split the thread path.

### 5.6 Multi-colour ordering

For MVP, route one colour at a time. Do not interleave colours by default; interleaving causes colour changes and messy backs.

1. Route each colour independently.
2. Order colour blocks with brute force for ≤ 6 colours; nearest-neighbour above that.
3. Cost between colour blocks is the best port-to-port travel cost between their boundary ports plus `colour_change_cost`.
4. Emit one or more `Thread` objects. Each thread is one continuous physical thread of one colour.

### 5.7 Travel cost model

All costs are integers.

For a backside travel path on the hole grid with `L` grid steps:

- Each grid step: `1`.
- If the step is diagonal: add `diagonal_penalty` (default `4`; diagonal step total `5`).
- Blank fabric: add `empty_cell_penalty` (default `1`) when the step runs over blank cells. A blank cell has neither a full cross nor an ornament.
  - A diagonal step between `(x, y)` and `(x ± 1, y ± 1)` crosses one cell: add the penalty if that cell is blank.
  - An orthogonal step lies along the edge between two cells: add the penalty if both of them are blank. For a horizontal step these are the cells above and below the edge; for a vertical step, the cells left and right of it.
- Long jump: for each step after the first, add `long_jump_penalty` (default `1`). Equivalently, a move of length `L` costs `L + (L − 1) * long_jump_penalty` before other penalties.
- Thread break: compare the best travel cost to `thread_break_cost` (default `10`). If `travel_cost > thread_break_cost`, split the thread. If equal, prefer continuing the thread (no break).
- If `max_travel_length` is set and the best travel length exceeds it, split the thread. There is no hard maximum unless it is set; the default is `None`.

Implement travel with Dijkstra/A* on the hole grid. The state may include whether a step has already been taken, so the long-jump penalty is applied per step after the first. Do not use floats.

### 5.8 Ornament routing

Each ornament is a one-segment block with two possible traversal directions.

- Route ornaments after all full-cross blocks of the same colour.
- Prefer connecting an ornament to the previous block with one orthogonal step.
- Otherwise use the weighted travel graph.
- If the best connection is too costly, start a new thread.
- Ornaments may be inserted between full-cross segments only if both connections are one orthogonal step and no diagonal move is introduced. Otherwise append them.

### 5.9 Compilation to replay steps

Compile a `Route` into a flat list of `NeedleStep`s:

- `thread_start`
- `travel` — exactly one grid unit per step
- `front_stitch` — one front segment
- `thread_end`

Expand every multi-unit backside travel into unit steps, one `travel` step per unit step of `BacksideMove.path`, each carrying that step's cost. The replay must be able to advance by every single needle move.

Each step should carry:

- colour ID;
- operation kind;
- from-hole and to-hole;
- cost;
- flags such as `diagonal_backside`, `long_jump`, `thread_break`, `colour_change`, `ornament`.

---

## 6. Symmetry

### 6.1 Orientation sign table

| Generator | Effect on global `over_diagonal` | Sign | Route-copyable? |
|---|---|---:|---|
| Translation | preserves | `+1` | yes |
| 180° rotation | preserves | `+1` | yes |
| Reflection in `\` or `/` diagonal | preserves | `+1` | yes |
| Vertical-axis reflection | swaps `\` ↔ `/` | `−1` | no, re-solve |
| Horizontal-axis reflection | swaps `\` ↔ `/` | `−1` | no, re-solve |
| 90° / 270° rotation | swaps `\` ↔ `/` | `−1` | no, re-solve |

Route copying is allowed only across `+1` generators. Across `−1` generators, re-solve the component deterministically with the global `over_diagonal` fixed. The re-solved route is not expected to be the mirror image of the original route.

### 6.2 Band decomposition

Patterns may be composite friezes with different symmetry in different horizontal bands. Do not treat the whole pattern as one symmetry group.

1. Split the grid into horizontal bands at rows that are empty across the full width, or by clustering connected components into bands when no full empty row exists.
2. For each band, detect its own symmetry generators.
3. Also run symmetry detection per colour layer, because a colour layer may have symmetry that the global grid does not, and vice versa.

### 6.3 Primitive vs composite generators

Report both primitive generators and composite periods:

```text
SymmetryInfo
  global_generators: [Generator]
  bands: [BandSymmetry]

BandSymmetry
  band_id
  y_range: [y0, y1)
  primitive_generators: [Generator]
  composite_translation: Generator | None
  motif_repeat_type: "front_front" | "front_back"
  route_copy_generators: [Generator]     # sign +1
  re_solve_generators: [Generator]       # sign -1
  self_symmetric_components: [component_id]

Generator
  kind: "translate" | "rot180" | "rot90" | "rot270"
      | "mirror_v" | "mirror_h" | "mirror_diag_bs" | "mirror_diag_fs"
  axis_or_vector: ...
  orientation_sign: +1 | -1
```

`motif_repeat_type` is for reporting and GUI:

- `front_front` if the dominant primitive repeat generator has sign `+1`;
- `front_back` if the dominant primitive repeat generator has sign `−1`.

Routing decisions must use `route_copy_generators` and `re_solve_generators`, not the label alone.

Important composite case: a front-back pair may have a primitive `mirror_v` with sign `−1` and a composite translation period with sign `+1` whose fundamental domain contains the whole pair. Solve the representative and its mirrored partner independently; then copy the solved pair across the composite translation. Do not copy across the mirror itself.

### 6.4 Per-colour layer symmetry

Run symmetry detection on:

1. the global token grid;
2. each per-colour layer separately.

Only `+1` generators allow route copying. For each colour layer, the engine may have a different period or additional safe symmetries. Use the per-colour result when routing that colour.

### 6.5 Self-symmetric components

If a component is self-symmetric under an orientation-reversing generator, treat it as one region and solve it once. Do not mirror-copy it onto itself.

### 6.6 Detection algorithm

Use exact token-grid comparisons. No randomness, no floating-point tie-breaking.

For each band:

1. Find the minimal translation period `(tx, ty)` by exact token match.
2. Test vertical mirror axes, horizontal mirror axes, and diagonal mirrors.
3. Test 90°/180°/270° rotations about candidate centres.
4. Optionally test colour permutations for palettes of size ≤ 4; enumerate permutations in canonical sorted order and pick the first match.
5. Assign orientation signs from the table.
6. Determine `motif_repeat_type` and the route-copy/re-solve lists.

### 6.7 Reference symmetry cases

- **Rooster frieze**: primitive `mirror_v` with sign `−1`; motif repeat type `front_back`. The paired roosters must not copy routes across the mirror. The composite pair translation has sign `+1` and may copy the solved pair.
- **Interlaced red/blue frieze with chiral Y-branches**: pure translation with sign `+1`; motif repeat type `front_front`. Chiral motifs mean vertical mirrors are not valid symmetries.
- **Red zigzag / blue L-block frieze**: primitive `mirror_v` with sign `−1`; composite translation with sign `+1`. Blue L blocks are 4-connected perfect-route regions; red zigzag chains are 8-connected diagonal chains with port constraints.

---

## 7. GUI

Use PySide6. Keep routing headless and callable from the GUI.

### Main window

- Large zoomable/pannable canvas.
- Grid with 10-cell bold lines.
- Side panel: colours, symbols, thread key.
- Tools:
  - full cross paint;
  - single diagonal `/` or `\`;
  - single orthogonal horizontal or vertical;
  - erase;
  - rectangle fill;
  - line/row fill;
  - flood fill;
  - symmetry brush.
- Layers:
  - full crosses;
  - ornaments;
  - route overlay;
  - backside overlay.

### Route panel

Controls:

- global over orientation: `\` or `/`;
- routing mode: `perfect` default;
- diagonal penalty;
- long-jump penalty;
- thread-break cost;
- “Compute needle solution”.

Output:

- thread path list, grouped by colour;
- step count, thread length, penalty breakdown;
- warnings: diagonal backside moves, long jumps, thread breaks, ornaments that could not connect orthogonally, fallback warnings from perfect routing.

### Replay panel

- play/pause;
- previous/next step;
- step slider;
- speed;
- jump to colour change;
- front view / back view / split view.

Visual encoding:

- completed front stitches solid;
- completed backside travels dashed or translucent;
- current step highlighted;
- unit orthogonal backside move: green;
- diagonal backside move: red;
- long jump: orange;
- thread break: marker;
- needle position at the current hole.

Clicking a row in the step table jumps to that step. The table shows step index, colour, operation, from-hole, to-hole, travel cost, and penalty flags.

---

## 8. PDF export

Use ReportLab and draw symbols as vector shapes, not font glyphs.

### Chart pages

- cover page: title, fabric count, stitch dimensions, colour key, page map;
- symbol chart pages;
- 10×10 bold grid;
- row/column numbers;
- centre arrows;
- overlap between pages;
- symbols: the shapes of 3.2, with optional colour tint;
- ornaments drawn as actual line segments with a distinct line style;
- legend mapping symbol → colour → stitch count → approximate thread length.

### Route pages

For each thread path:

- route overview on a grid;
- arrows for front diagonals;
- dashed lines for backside travel;
- step numbers every N steps, or every step on enlarged pages;
- penalty legend;
- thread-break markers.

### Report pages

- total stitches per colour;
- thread length per colour and per thread path;
- orthogonal-unit / diagonal / long-jump counts;
- thread breaks;
- warnings;
- symmetry report: detected periods, mirrors, orientation-preserving vs orientation-reversing generators, per band and per colour layer.

Optional: full step-table appendix, controlled by a checkbox.

---

## 9. CLI

Required commands:

```text
python -m stitchroute.cli route project.json -o route.json
python -m stitchroute.cli validate project.json
python -m stitchroute.cli export-pdf project.json route.json -o out.pdf
```

All commands must be deterministic.

Milestone 1 implements `validate` (exit status 0 valid, 1 invalid, 2 unreadable file or usage error). `route` and `export-pdf` come in later milestones.

---

## 10. Architecture and package layout

```text
src/stitchroute/
  core/                 # headless, standard library only
    geometry.py         # holes, hole pairs, corners and port order, unit steps
    model.py            # Project, Colour, Cell, Ornament, RouteSettings, Segment, SymmetryInfo
    route.py            # Thread, BacksideMove, CostBreakdown, NeedleStep, Route; compile to NeedleSteps
    invariants.py       # validate_route and the route invariants
    serialization.py    # project JSON load and save, schema_version
    determinism.py      # canonical ordering, integer costs, no RNG
    errors.py           # ModelError, ProjectFormatError, ...
    samples.py          # demo project
  routing/              # later
    segments.py         # atomic front segments and block construction
    perfect.py          # 4-connected perfect route and diagonal-chain lemma
    travel.py           # weighted hole-grid travel (Dijkstra/A*)
    blocks.py           # block sequencing, 2-opt, thread splitting
    colours.py          # colour ordering and thread paths
    symmetry.py         # band decomposition, generators, orientation signs
  export/               # later
    chart_pdf.py
    route_pdf.py
  gui/                  # PySide6 only here; milestone 1 has a placeholder window
    app.py
    main_window.py
    chart_view.py       # read-only chart preview
    canvas.py           # later
    tools.py            # later
    route_panel.py      # later
    replay_panel.py     # later
    replay_model.py     # later
  cli.py                # validate now; route and export-pdf later
tests/
```

`core/` stays named `core/`: the behaviour matters, not the directory name. Only `gui/` imports PySide6. Project JSON lives in `core/serialization.py` and NeedleStep compilation in `core/route.py`.

Dependencies:

```text
PySide6
reportlab
Pillow
numpy
pytest
hypothesis
```

---

## 11. Acceptance tests

### Core route tests

1. **Single full cross:** under then over; one unit orthogonal backside connection; global over orientation correct.
2. **2×2 solid region:** every backside connection is exactly one orthogonal step; zero diagonal moves.
3. **L-shape, U-shape, ring:** perfect route still has zero diagonal backside moves.
4. **Disconnected two-block pattern:** block ordering deterministic; no diagonal moves when an orthogonal-only connection exists.
5. **Adjacent colours:** each colour routed independently; colour order deterministic.
6. **Ornament length validation:** a two-cell diagonal or two-cell orthogonal ornament is rejected.
7. **Ornament cannot break perfect route:** removing ornaments does not change the full-cross route.
8. **Global overlap after reflection:** a reflected component is re-solved and still has the global over-diagonal.
9. **Symmetry translation replication:** a repeated motif produces a route identical under translation and valid at the seam.
10. **Replay step count:** compiled atomic steps equal the sum of front segments plus expanded travel units plus thread starts/ends.

### Connectivity and port-parity tests

11. **Down-right diagonal chain of 5 cells:** every backside move is one orthogonal step; every X under-before-over; global over orientation unchanged.
12. **Down-left diagonal chain of 5 cells:** same assertions.
13. **90° kink / diamond corner:** solver picks a valid port pair or emits a controlled fallback warning; never silently emits a diagonal backside move.
14. **Mixed connectivity:** a 4-connected block joined at one corner to a diagonal chain; assert the perfect route inside the block and the X-by-X chain connect through a one-orthogonal boundary port.
15. **Hollow ring motif:** backside route goes around the perimeter rather than through the hollow cell when `empty_cell_penalty > 0`.

### Symmetry tests

16. **Front-front chiral repeat:** 2-colour fixture with oriented Y-branch, hollow ring, and blue lattice; horizontal translation detected with sign `+1`; route copied across periods; zero seam violations.
17. **Front-back pair fixture:** red zigzag and blue L-block, mirrored vertically, translated across two periods; `mirror_v` sign `−1`; composite translation sign `+1`; route not copied across mirror; solved pair route copied across periods; period seam has no diagonal backside moves.
18. **Per-colour vs global symmetry:** global grid has only translation, red layer has additional `rot180` with sign `+1`; route copying uses red-layer symmetry independently.
19. **Self-symmetric component on mirror axis:** solved once, not duplicated.
20. **Banded detection:** two bands with different symmetry groups; global mirror is not reported if the bands do not share it.

### Property-based tests

Hypothesis runs derandomised globally: `settings(derandomize=True, database=None)`, with `deadline=None` so that no result depends on machine speed. No random examples in the test suite. Key geometry and invariant cases are also given as explicit `@example`s.

- Generated connected cell sets produce perfect routes with zero diagonal moves.
- Every full cross under precedes over in every generated route.
- Symmetric patterns detect exact repeats and reject deliberately broken repeats.
- No ornament longer than one step is accepted.

### PDF and GUI tests

- Page count and page map correct for a known grid size.
- All colour symbols appear in the legend.
- Route page step numbers match the compiled route.
- `pytest-qt` smoke tests: create project, paint cell, compute route, export PDF, replay steps.

---

## 12. Locked decisions

- Route at **diagonal granularity**, not whole-X granularity.
- Default routing mode is `perfect`; `cross_first` later.
- Global over-diagonal orientation is immutable for a route.
- Backside cost model is integer-only.
- Default costs: `diagonal_penalty = 4`, `long_jump_penalty = 1`, `empty_cell_penalty = 1`, `thread_break_cost = 10`, `colour_change_cost = 2`.
- Thread break is chosen only when travel cost is strictly greater than break cost; if equal, prefer continuing the thread.
- Ornaments are one cell step, separate blocks, not part of the full-cross region graph.
- Route copying is allowed only across orientation-preserving (`+1`) generators; orientation-reversing (`−1`) generators require deterministic re-solving.
- Front-back pairs: solve the pair’s members independently, then copy the solved pair across composite `+1` translations.
- Symmetry detection runs per band and per colour layer.
- Replay is compiled from atomic needle steps; multi-unit travels expand to unit steps.
- No randomness anywhere.
- `over_diagonal` is serialized as `slash` / `backslash`; `/` and `\` are display glyphs only.
- Canonical order: `(y, x)`, then port index NW, NE, SW, SE, then stable ID.
- `rgb` is stored as `#rrggbb`; chart symbols are shape names from a fixed list of 12.
- `Thread.items` (alternating `Segment` and `BacksideMove`) is the route representation; `NeedleStep`s are compiled from it.
- `fabric_count` is stitches per inch; physical sizes in cm, thread lengths in m; costs stay integer grid units.

---

## 13. Amendment record

### Amendment 1: milestone 1 alignment

Rulings applied to this specification:

1. `over_diagonal` is serialized as `slash` / `backslash` (display `/` and `\`).
2. Canonical tie-break: `(y, x)`, then port order NW, NE, SW, SE, then stable ID.
3. `rgb` is stored as `#rrggbb`, with a helper for `(r, g, b)`.
4. Added `fabric_count` (default 14), `dmc_code`, ornament `id` and stated `kind`, and `schema_version` (now 2).
5. The `src/stitchroute/core/` layout is kept.
6. `Thread.items` is the ordered route representation; `NeedleStep` is compiled.
7. The precise `empty_cell_penalty` rule (5.7).
8. The ornament conflict rules (3.3).
9. Units: stitches per inch, cm, m (3.4).
10. Hypothesis runs derandomised.

Also from the rulings: `RouteSettings` exactly as in section 3 (thread break only when travel costs strictly more than
`thread_break_cost`; no hard maximum unless `max_travel_length` is set); `routing_mode` exists with only `perfect`
valid; geometry's hole pair is `HolePair`, and `Segment` names the front-stitch object; `Project.symmetry` is
reserved; chart symbols are shape names; `validate` is the only CLI command in milestone 1.

Implementation choices made in milestone 1 that the rulings did not cover (to confirm):

- `BacksideMove` stores `path` and `step_costs`; `p1`, `p2`, `length`, `diagonal` and `cost` are derived from them.
  Without the path, a multi-step travel cannot be expanded into unit `travel` steps, nor given a cost per step.
- The spec's field names follow the code: `width` and `height` (in cells), `colours` (the palette),
  `route_settings`, and `Cell.colour_id`. Only cells with a full cross exist.
- `diagonal_penalty` must be at least 1, so diagonal backside moves are always penalised. The other costs must be
  at least 0.
- Route objects check only their types when built; `validate_route` reports every route invariant, including
  `Thread.items` structure, so a bad route gets a complete list of issues rather than failing at its first problem.
- `Project.symmetry` is derived data: it is cleared on every pattern edit and is written as `null`.

Open question for the routing milestone: does an orthogonal ornament make the two cells beside its edge non-blank for
`empty_cell_penalty`?
