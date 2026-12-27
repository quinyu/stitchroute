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
  colours: [Colour]              # the palette, in palette order; at most 78 (one per chart symbol)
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
  anchor_code: str | None        # amendment 16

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
  # validate_route checks: path continuous, each consecutive pair one unit grid step, length = len(path) - 1 >= 1,
  # one step cost per unit step, cost = sum(step_costs); diagonal is true iff any unit step is diagonal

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
  flags: [str]                   # diagonal_backside, long_jump, thread_break, colour_change, ornament;
                                 # sorted by value, without repeats

Route
  threads: [Thread]
  steps: [NeedleStep]            # compiled from threads (routing/compile.py); never edited separately
  diagnostics: [Diagnostic]
  colour_change_cost: int = 0    # the project's colour_change_cost when the route was built
  present_colours                # derived: the threads' colours, each once, in order of first use
  colour_changes                 # derived: consecutive threads of different colours
  colour_change_cost_total       # derived: colour_changes * colour_change_cost

Diagnostic
  severity: "info" | "warning"
  code: str
  message: str
```

`Thread.items` is the ordered route representation. `NeedleStep`s are compiled from it (5.9); there is no needle-up/needle-down representation.

JSON serialization must be deterministic: stable key order, stable list order, no set iteration.

**Route JSON** (`core/serialization.py`, written by `route`, read back by `load_route`): `format: "stitchroute.route"`,
`schema_version: 3` (amendments 7 and 9), then
`summary` (threads, front_segments, backside_moves, travel_steps, steps, backside_cost, present_colours,
colour_changes, colour_change_cost, colour_change_cost_total), `symmetry` (amendment 4), `threads` (each with
`colour`, `cost_breakdown` including `total`, and `items`: `segment` items, and `backside_move` items with p1, p2,
length, diagonal, cost, path and step_costs), `steps` (kind, colour, p1, p2, the segment as `{thread, item}` or
`null`, cost, flags) and `diagnostics` (severity, code, message).

### 3.1 Project file

A project file is a JSON object with the keys `format` (`"stitchroute.project"`), `schema_version` (`5`, amendment 17), `name`, `width`, `height`, `fabric_count`, `colours`, `cells`, `ornaments`, `route_settings`, `symmetry`, `repeats` and `open_repeats`, written in that order.

- `colours`: `{id, name, rgb, symbol, dmc_code, anchor_code}` in palette order. `dmc_code` and `anchor_code` may
  be omitted when loading. Versions 2 and 3 are still read; they have no `anchor_code` (amendment 16).
- `cells`: `{x, y, colour}`, row-major.
- `ornaments`: `{id, kind, colour, p1, p2}`, holes as `[x, y]`, in canonical order.
- `route_settings`: `over_diagonal` is required; the other fields take their defaults when omitted.
- `symmetry`: reserved; always `null`.
- `repeats` (amendment 13): the repeats kept for routing, one object per line, `{axis, kind, start, end, band,
  extent}`; `[]` when there are none.
- `open_repeats` (amendment 17): at most one open repeat in each direction, across first, one object per line,
  `{axis, kind, start, end, copies}`; `[]` when there are none. Versions 2 to 4 are still read and have none.

Loading is strict. Unknown keys, duplicate keys, `NaN`, wrong types, duplicate cells and anything the model refuses are errors, and every problem is reported with its JSON path. Schema version 2 files are still read, with no repeats (they have no `repeats` key); version 1 files are not.

### 3.2 Chart symbols

`Colour.symbol` is a shape name from this fixed list of 78 (amendment 30), in this order:

```text
solid_star, square, dot, solid_square, diamond, solid_triangle_down, triangle_down, solid_diamond,
heart, star, solid_heart, backslash, corner, circle, chevron_up, disc, arch, hexagon,
solid_triangle_up, solid_triangle_left, solid_triangle_right, triangle_up, triangle_left,
triangle_right, chevron_down, slash, chevron_left, chevron_right, bowtie, square_half_left,
square_in_square, diamond_in_diamond, diamond_half_left, square_half_antidiagonal, double_slash,
arrow_left, cross, circle_half_top, square_in_circle, two_dots, triangle_half, tee, square_slash,
plus, double_circle, circle_slash, circle_dot, square_dot, arrow_down_left, diamond_dot,
triangle_dot, hourglass, square_half_top, square_half_diagonal, circle_half_left, arrow_down_right,
diamond_half_top, arrow_down, arrow_right, arrow_up, arrow_up_left, arrow_up_right, bars, asterisk,
three_dots, square_cross, circle_cross, circle_plus, square_plus, columns, hash, four_dots,
diamond_striped, circle_striped, square_lined, square_striped, triangle_striped, five_dots
```

Each colour has its own symbol. Symbols are drawn as vector shapes, in the PDF and on screen from the same geometry:
lines, outlines and filled patches. A new colour takes the first free symbol in this order: fewest pieces first, then
within the same number of pieces each the least like the symbols before it (amendment 30). The twelve shapes of the
list before amendment 30 (circle, square, diamond, the four triangles, plus, cross, star, hexagon, heart) keep their
names and their geometry. A palette larger than the list fails validation with a clear error.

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

5. **Ornament separation invariant.** Ornaments are not included in the full-cross connected-region graph. They are routed as separate one-segment blocks. An ornament may be worked anywhere along its colour's path (amendment 5): between blocks, or inside a full-cross block between two of its segments when it is reached and left by one orthogonal step each. A block's full-cross segments keep their order, and an ornament never adds a diagonal or longer move to a perfect block. An orthogonal ornament on an edge of a full cross (an outline) is worked only after at least one full cross it borders is complete (amendment 6).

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
- The algorithm must choose a unit-orthogonal connection whenever the theorem guarantees one.

The construction is Lemma 3 of the paper, exactly as follows (amendment 2). `U` are the root's under corners (the
under-diagonal's ends, where a cross is entered) and `O` its over corners (where it is left):

```text
route_region(cells, root, entry, exit):
    assert cells is 4-connected, root in cells
    U = under_corners(root); O = over_corners(root)
    assert entry in U and exit in O
    u_start = entry; u_other = other(U, u_start); o_exit = exit; o_other = other(O, o_exit)
    emit Segment(root, role="under", p1=u_start, p2=u_other)
    comps = 4_connected_components(cells - {root}); comp_of = map cell -> component id
    visited = set(); current = u_other
    o_order = sorted(O, key=port_index)
    edges = [(u_other, o) for o in o_order] + [(u_start, o) for o in o_order]
    for (u, o) in edges:
        adj = cell_across_edge(root, u, o)
        if adj not in cells: continue
        cid = comp_of[adj]
        if cid in visited: continue
        visited.add(cid)
        if current != o: emit BacksideMove(current, o)   # unit orthogonal
        sub = route_region(comps[cid], adj, entry=o, exit=u)
        emit sub
        current = u
    if current != o_other: emit BacksideMove(current, o_other)
    emit Segment(root, role="over", p1=o_other, p2=o_exit)
```

- Every move is one orthogonal step: edge-adjacent cells have opposite parity, so across the edge `u`–`o` the
  neighbour has `o` as an under corner and `u` as an over corner, and any under corner of a cell is one orthogonal
  step from any of its over corners. A single cell is the base case of the same code.
- The recursion can be as deep as the region has cells. It is implemented as an equivalent iterative depth-first
  search over a precomputed port table (for each over-diagonal and entry corner, the root's edges in the order
  above, with the neighbour's entry and exit corners); a test compares it with a literal recursive transcription.
- If the construction ever gives a move that is not one orthogonal step, that is a bug or a region that is not
  4-connected. Routing stops with the error `perfect_construction_failed`; there is no silent fallback inside a
  4-connected region. The `perfect_fallback` warning is kept only for structures the lemmas do not cover.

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

**Lemma 2 chains (amendment 2).** Cells of the same parity can be stitched perfectly, one full cross at a time, when
they can be ordered so that consecutive cells are two apart in the Manhattan metric: offsets `(±1, ±1)`, `(±2, 0)`,
`(0, ±2)`. A chain block is a maximal straight run of two or more singleton cells (cells with no 4-neighbour of their
colour) with one of the steps `(1, 1)` (down-right), `(−1, 1)` (down-left), `(2, 0)` (across a one-cell gap) or
`(0, 2)` (down a one-cell gap). Longer runs are taken first, then by `(y, x)` of the first cell, then in that
direction order. There is no Hamiltonian-path solver for scattered cells (the general problem is NP-hard).

- Each cell is entered where the link from the previous cell arrives. For diagonal neighbours two unit links exist
  and the vertical one is used; that gives exactly the port-parity patterns above. A gap-2 chain has one link.
- A diagonal-chain link runs along a cell boundary next to a full cross and pays no `empty_cell_penalty`. A gap-2
  link runs along the edge between two cells that may both be blank, so it can pay `empty_cell_penalty`; that is
  expected.
- A chain is worked from either end. It may be entered at the lemma's corner or at the first cell's other under
  corner, and left at the lemma's corner or at the last cell's other over corner; all of these keep every move one
  orthogonal step.

**Kinks and port constraints.** At a turn or a junction between a diagonal chain and another structure, a cell may need a different entry/exit port pair. Each block exposes valid `(entry_hole, exit_hole)` pairs. Joining two blocks is allowed only if `exit(A)` to `entry(B)` is exactly one orthogonal step. If no valid port pair exists, split the block or fall back to the weighted travel graph with a diagnostic warning. Never silently emit a diagonal backside move.

### 5.4 Mixed connectivity and port-constrained blocks

A **block** is any of:

- a 4-connected full-cross region;
- an 8-connected diagonal chain;
- a single full-cross cell;
- an ornament (one segment).

Each block exposes a set of valid `(entry_hole, exit_hole)` pairs. A 4-connected block (and a single cell) exposes
up to four: entry at an under corner and exit at an over corner of its **canonical root**, the first cell in
row-major order. All four are perfect by Lemma 3. For a single full cross with `over_diagonal == "backslash"`, valid port pairs include `(SW, SE)`, `(SW, NW)`, `(NE, SE)`, `(NE, NW)` — entry at an under-diagonal endpoint and exit at an over-diagonal endpoint, with a unit-orthogonal backside step between under and over.

Block joining:

- Prefer a direct one-orthogonal connection between `exit(A)` and `entry(B)`. This is possible only when the next
  block's root (or first chain cell) has the same parity as the cell where the previous block ends: an exit hole and
  an entry hole one step apart have opposite hole parity. Otherwise the connection uses weighted travel or a thread
  break; it is not a `perfect_fallback`.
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

Milestone 2 details:

- The connection cost used for ordering is the cheapest weighted travel from an exit of one block to an entry of
  the next, counted as `thread_break_cost` when a thread break replaces it. Nearest neighbour starts at the first
  block in canonical order. Ties: no break first, then the entry hole `(y, x)`, port index, block key `(y, x)` of
  the block's first cell, block kind and block ID.
- 2-opt reverses a run of blocks only when that strictly lowers the total connection cost, with every block's
  ports fixed. The scan order is deterministic, and passes stop when one improves nothing (at most 100 passes).
- A new thread starts when the cheapest travel costs strictly more than `thread_break_cost`, is longer than
  `max_travel_length`, or would have zero length. Each break is reported as an info diagnostic `thread_break`.
- After 2-opt (and ornament placement, amendment 5), whole threads are put in nearest-neighbour order, each keeping
  its blocks, ports and direction (amendment 8); then single threads move to where they fit best (amendment 9).
- One colour per thread; `Thread.items` alternate segments and backside moves.

### 5.6 Multi-colour ordering

For MVP, route one colour at a time. Do not interleave colours by default; interleaving causes colour changes and messy backs.

1. Route each colour independently.
2. Order colour blocks with brute force for ≤ 6 colours; nearest-neighbour above that.
3. Cost between colour blocks is the best port-to-port travel cost between their boundary ports plus `colour_change_cost`.
4. Emit one or more `Thread` objects. Each thread is one continuous physical thread of one colour.

Milestone 2 routed projects with one colour in use and refused others. Milestone 3 (amendment 3) routes every colour:

- Every colour in use (palette colours with no stitches do not count) is routed independently by the single-colour
  engine: its full-cross blocks and its ornaments (5.8). Each `Thread` contains exactly one colour.
- Threads of different colours cannot be joined by backside travel: every colour change ends the current thread
  and starts a new one. The only cost between colours is `colour_change_cost` per colour change, and every order of
  the colour groups has the same number of changes (colours in use − 1), so a search over colour orders (items 2
  and 3 above) has no effect in this cost model and is not implemented.
- **Palette order (`Project.colours`) is the canonical colour order**, until a spatial cross-colour cost is
  introduced. Within a colour, the thread order of the single-colour router is kept. The colour groups are
  concatenated into `Route.threads` in that order.
- The first step (`thread_start`) of a thread whose colour differs from the previous thread's has the flag
  `colour_change`; a new thread of the same colour has `thread_break`.
- The route reports `present_colours`, `colour_changes` (colour transitions between consecutive threads) and
  `colour_change_cost_total` (`colour_changes × colour_change_cost`), on `Route` and in the route JSON summary.

### 5.7 Travel cost model

All costs are integers.

For a backside travel path on the hole grid with `L` grid steps:

- Each grid step: `1`.
- If the step is diagonal: add `diagonal_penalty` (default `4`; diagonal step total `5`).
- Blank fabric: add `empty_cell_penalty` (default `1`) when the step runs over blank cells. A cell is non-blank iff it contains a full cross or a diagonal ornament. An orthogonal ornament is an edge ornament: it does not make the two cells beside it non-blank.
  - A diagonal step between `(x, y)` and `(x ± 1, y ± 1)` crosses one cell: add the penalty if that cell is blank.
  - An orthogonal step lies along the edge between two cells: add the penalty if both of them are blank. For a horizontal step these are the cells above and below the edge; for a vertical step, the cells left and right of it.
- Long jump: for each step after the first, add `long_jump_penalty` (default `1`). Equivalently, a move of length `L` costs `L + (L − 1) * long_jump_penalty` before other penalties.
- Thread break: compare the best travel cost to `thread_break_cost` (default `10`). If `travel_cost > thread_break_cost`, split the thread. If equal, prefer continuing the thread (no break).
- If `max_travel_length` is set and the best travel length exceeds it, split the thread. There is no hard maximum unless it is set; the default is `None`.
- Occupancy layer (amendment 5, replacing the two phases of amendment 3). The non-blank cells are the same for every colour and every connection: the full-cross cells of all colours plus the cells of all diagonal ornaments of all colours, that is, the finished pattern. Orthogonal ornaments occupy no cell.
  - The layer is fixed before routing begins, so the order in which colours or ornaments are routed cannot change a travel cost.
  - For a one-colour project without diagonal ornaments, the layer is that colour's full crosses.

Implement travel with Dijkstra/A* on the hole grid. The state may include whether a step has already been taken, so the long-jump penalty is applied per step after the first. Do not use floats.

The implementation adds `long_jump_penalty` to every edge weight and subtracts it once from a path's total, so a plain multi-source Dijkstra applies the penalty to every step after the first. Ties between equal paths are broken by `(y, x)`. A travel always has at least one step.

### 5.8 Ornament routing

Each ornament is a one-segment block with two possible traversal directions. Ornaments are worked along the path of their colour (amendment 5), not after its full crosses:

- A colour's ornaments are sequenced together with its full-cross blocks: nearest neighbour from the colour's first full-cross block in canonical order, then 2-opt. An ornament is worked wherever the path passes it.
- Then each ornament that lies between two blocks, in route order, is moved to its cheapest place when that strictly lowers the colour's cost:
  - between two other blocks, or before the first or after the last, in either direction, with every block's ports kept;
  - inside a full-cross block, between two of its segments, when the ornament is reached from the end of the first segment by one orthogonal step and the start of the next segment is reached from the ornament by one orthogonal step. The block's cross segments keep their order and no diagonal move is introduced.
- Blocks whose route symmetry fixed (copies and their representatives), and blocks with a `perfect_fallback`, are never changed.
- Outlines wait (amendment 6). An orthogonal ornament borders the full crosses in the two cells beside its edge. It is worked only after at least one of them is complete (its over-diagonal worked); if both are, that is also fine. A cross of a colour stitched earlier is complete already. Otherwise the ornament waits for one of its own colour's crosses beside it: nearest neighbour, 2-opt and placement never put it before them, and inside a block it goes only after such a cross. If it borders only crosses of colours stitched later, it cannot wait in palette order: it is routed freely and an `ornament_before_cross` warning names it and the colours.
- Placement and 2-opt alternate until neither lowers the cost.
- If the best connection is too costly, a new thread starts (5.7).
- The colour's cost is the effective cost of each connection between consecutive blocks (a thread break counts `thread_break_cost`) plus every backside move inside a block. Ties: the earliest place in route order, then the earlier move inside a block, then the ornament's direction in entry order.

A colour without ornaments is routed exactly as before.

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

Compilation lives in `routing/compile.py` (`compile_steps`, `compile_route`; `check_compiled` reports steps that are not exactly what the threads compile to). Per thread: `thread_start` at the first segment's `p1`, one `front_stitch` per segment, one `travel` step per unit step of each backside move carrying that step's cost, `thread_end` at the last segment's `p2`. Flags: `diagonal_backside` on a diagonal unit travel step; `long_jump` on every unit step of a move longer than one step; `ornament` on an ornament's front stitch; `thread_break` on a `thread_start` that follows a thread of the same colour, `colour_change` on one that follows a different colour. Flags are listed sorted by value, without repeats. The step count is front segments + travel unit steps + 2 × threads.

Diagnostics: `perfect_fallback` (warning: a chain move that was not one orthogonal step was replaced by weighted travel), `thread_break` (info), `nothing_to_route` (info: the project has no stitches). Routing errors (`RoutingError`, with a code): `perfect_construction_failed`, `no_travel`. (`multi_colour_not_supported` existed in milestone 2 only.)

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

1. Split the grid into horizontal bands at rows that are empty across the full width, or by clustering connected components into bands when no full empty row exists. (Amendment 9: a single band that does not repeat, though one of its strips between empty columns does, is split into those strips.)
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
  x_range: [x0, x1)                      # amendment 9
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

1. Find the minimal translation periods `(tx, ty)` by exact token match: every minimal independent translation, at most two (amendment 6).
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

Amendment 10 records how milestone 6 builds the main window and the route panel, and amendment 14 how milestone 7
builds the replay panel. Amendment 11 adds cropping the grid to the pattern, amendment 12 repeating part of it,
and amendment 13 keeps those repeats with the project for routing.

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
- front-stitch numbers every N stitches, or every stitch on enlarged pages (backside travel is not numbered;
  amendment 7);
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

`validate`: exit status 0 valid, 1 invalid, 2 unreadable file or usage error.

`route` (milestones 2 and 3): validates the project first, routes every colour (5.6), checks the route with `validate_route` and `check_compiled`, and writes the route JSON (3.1). Exit status 0 on success; 1 for an invalid project, a project that cannot be routed (a routing error) or a route that breaks an invariant (nothing is written); 2 for read or write errors and usage errors. Warnings go to stderr and do not change the exit status.

`export-pdf` (milestone 5): validates the project, reads the route file strictly, checks that the route is a valid
route of that project with `validate_route` and `check_compiled`, and writes the PDF (8). Options: `--step-table`
(the step-table appendix), `--enlarged` (12 mm route pages with every stitch numbered) and `--no-tint`. Exit status 0
written; 1 for an invalid project, an invalid route file or a route that does not fit the project (nothing is
written); 2 for read or write errors, usage errors and a missing ReportLab.

---

## 10. Architecture and package layout

```text
src/stitchroute/
  core/                 # headless, standard library only
    geometry.py         # holes, hole pairs, corners and port order, unit steps
    model.py            # Project, Colour, Cell, Ornament, RouteSettings, Segment, SymmetryInfo
    route.py            # Thread, BacksideMove, CostBreakdown, NeedleStep, Route, Diagnostic
    invariants.py       # validate_route and the route invariants
    serialization.py    # project JSON load and save, schema_version; route JSON
    determinism.py      # canonical ordering, integer costs, no RNG
    errors.py           # ModelError, ProjectFormatError, RoutingError, ...
    samples.py          # demo project
  routing/              # milestones 2 to 4
    segments.py         # atomic front segments
    perfect.py          # Lemma 3 (4-connected regions) and Lemma 2 (chains)
    travel.py           # weighted hole-grid travel (Dijkstra)
    blocks.py           # block construction and ports, sequencing, 2-opt, thread splitting
    ornaments.py        # ornaments along the path: placement between and inside blocks (amendment 5)
    compile.py          # NeedleStep compilation and check_compiled
    engine.py           # route_project: every colour in palette order; route_colour
    colours.py          # later: a spatial colour order, if a cross-colour cost is introduced
    symmetry.py         # bands, generators, orientation signs, route copying
  export/               # milestone 5: ReportLab, imported only by export-pdf
    stats.py            # stitch counts, thread lengths, move classes, symmetry report text
    layout.py           # the page plan: chart tiles, page map, route views and step labels, report pages
    symbols.py          # the chart symbols of 3.2 as vector paths
    sheet.py            # millimetre drawing helpers, colours
    chart_pdf.py        # cover and chart pages
    route_pdf.py        # route, report and step-table pages
    pdf.py              # render_pdf: the plan drawn page by page
  gui/                  # PySide6 only here; milestone 1 has a placeholder window
    app.py
    main_window.py
    chart_view.py       # read-only chart preview
    canvas.py           # the pattern canvas: tools, layers, the route and the replay drawn
    tools.py            # later
    route_panel.py      # settings, compute, the route's threads and warnings
    replay_panel.py     # milestone 7: replay controls, views and the step table
    replay_model.py     # the step table's rows, as the PDF writes them
    floss_picker.py     # amendment 15: DMC or Anchor flosses to pick from: nearest to a colour, favourites first
    settings.py         # the user's settings: the favourite flosses
  editing.py            # milestone 6: the edit session, undo, fills, crop and repeats (amendments 10 to 13)
  replay.py             # milestone 7: replay positions, the needle, jumps and step words, headless
  flosses.py            # amendment 15: thread catalogues, conversions, order, search and favourites, headless
  colour_match.py       # amendment 15: sRGB to CIELAB, CIEDE2000, colours typed by hand
  data/                 # dmc.csv and anchor.csv (number, name, rgb); dmc-anchor.csv (dmc, anchor)
  cli.py                # validate and route; export-pdf later
tests/
```

`core/` stays named `core/`: the behaviour matters, not the directory name. Only `gui/` imports PySide6. Project and route JSON live in `core/serialization.py`, NeedleStep compilation in `routing/compile.py`.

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
7. **Ornament cannot break perfect route:** an ornament worked inside a block keeps every backside move of that block one orthogonal step, and a colour without ornaments routes exactly as before (amendment 5).
8. **Global overlap after reflection:** a reflected component is re-solved and still has the global over-diagonal.
9. **Symmetry translation replication:** a repeated motif produces a route identical under translation and valid at the seam.
10. **Replay step count:** compiled atomic steps equal the sum of front segments plus expanded travel units plus thread starts/ends.

### Connectivity and port-parity tests

11. **Down-right diagonal chain of 5 cells:** every backside move is one orthogonal step; every X under-before-over; global over orientation unchanged.
12. **Down-left diagonal chain of 5 cells:** same assertions.
13. **90° kink / diamond corner:** solver picks a valid port pair or emits a controlled fallback warning; never silently emits a diagonal backside move.
14. **Mixed connectivity:** a 4-connected block joined at one corner to a diagonal chain; assert the perfect route inside the block and the X-by-X chain connect through a one-orthogonal boundary port.
15. **Hollow ring motif:** backside route goes around the perimeter rather than through the hollow cell when `empty_cell_penalty > 0`.

Perfect-construction tests (amendment 2):

- Every 4-connected fixture (single cell, 2×2, L, U, ring, small generated regions): zero diagonal moves, every move one orthogonal step, under before over, and `perfect_fallback` never fires.
- All four `(entry, exit)` pairs at the canonical root give perfect routes.
- The first and last stitch have the same parity (Theorem 6).
- A straight diagonal chain of 5 is stitched X-by-X with unit orthogonal moves only.
- A horizontal gap-2 chain of 2 cells is joined by one orthogonal step that pays `empty_cell_penalty`.

Multi-colour tests (amendment 3):

- Two adjacent colours: both routed, every thread one colour, route and compiled steps valid, `colour_changes == 1`, and `colour_change` only on the first step of the second colour group.
- Three colours: `colour_changes == 2`, colour groups in palette order, identical output on repeated runs.
- A colour that needs several threads keeps its own thread order, and no other colour is stitched between them.
- A step beside or across a full cross of another colour pays no `empty_cell_penalty`.
- Orthogonal ornaments of other colours change no colour's route, and each colour works exactly its own ornaments (amendment 5).
- One occupancy layer, the full crosses and diagonal ornaments of all colours, is fixed before routing and shared by every colour; changing the colour order or the ornament order changes no colour's route.
- The CLI routes a multi-colour project deterministically; `validate_route` still enforces single-colour threads, alternation, under before over and the global over-diagonal.

Ornament tests (amendment 5):

- Ornaments between two blocks are worked between them, and can carry one thread through crosses that would otherwise need several threads.
- An ornament next to a block is worked inside it when that is cheapest, reached and left by one orthogonal step.
- Blocks fixed by symmetry never take an ornament.
- Placing ornaments lowers the colour's cost or changes nothing (property test).
- An outline waits for a cross it borders: on one cross's edge for that cross, between two crosses for one of them; beside an earlier colour's cross it need not wait; beside only later colours' crosses it is reported (`ornament_before_cross`). On every generated project, exactly the reported outlines come before all the crosses they border (property test).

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
- A cell is non-blank iff it contains a full cross or a diagonal ornament; orthogonal ornaments are edge ornaments.
- 4-connected regions follow Lemma 3 exactly; a move that is not one orthogonal step inside such a region is an error, never a fallback.
- Colours are routed independently and stitched in palette order; threads of different colours are never joined by travel.
- Occupancy: one layer, the full crosses and diagonal ornaments of all colours, fixed before routing (amendment 5).
- Ornaments are worked along their colour's path; inside a block only between two segments, reached and left by one orthogonal step.
- An outline (an orthogonal ornament on a full cross's edge) waits until at least one cross it borders is complete (amendment 6).
- Route copying is allowed only across orientation-preserving (`+1`) generators; orientation-reversing (`−1`) generators require deterministic re-solving.
- Front-back pairs: solve the pair’s members independently, then copy the solved pair across composite `+1` translations.
- Symmetry detection runs per band and per colour layer.
- Replay is compiled from atomic needle steps; multi-unit travels expand to unit steps.
- No randomness anywhere.
- `over_diagonal` is serialized as `slash` / `backslash`; `/` and `\` are display glyphs only.
- Canonical order: `(y, x)`, then port index NW, NE, SW, SE, then stable ID.
- `rgb` is stored as `#rrggbb`; chart symbols are shape names from the fixed list of 3.2 (78 since amendment 30).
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

Implementation choices made in milestone 1 that the rulings did not cover (all confirmed in amendment 2):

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
`empty_cell_penalty`? (Answered in amendment 2: no.)

### Amendment 2: milestone 2, single-colour routing

Rulings applied to this specification:

1. An orthogonal ornament is an edge ornament and does not make the two cells beside it non-blank. A cell is
   non-blank iff it contains a full cross or a diagonal ornament. A diagonal backside step pays
   `empty_cell_penalty` iff the cell it crosses is blank; an orthogonal step iff both cells beside its edge are
   blank (5.7).
2. The milestone 1 choices are confirmed: `BacksideMove` stores `path` and `step_costs` and `validate_route` checks
   them (section 3); the field names; `diagonal_penalty >= 1`; route objects check only types and
   `validate_route` reports every problem; the `colour_change` flag. Flags are kept in sorted order.
3. 4-connected regions follow Lemma 3 exactly as given in 5.2, with ports only at the canonical root (5.4). There is
   no fallback inside a 4-connected region.
4. Chains follow Lemma 2: same-parity cells at Manhattan distance 2, X-by-X, including straight horizontal and
   vertical gap-2 chains (5.3). No Hamiltonian-path solver.
5. A unit move between blocks needs roots of the same parity; otherwise weighted travel or a thread break (5.4).
6. Milestone 2 routes one colour; more colours are refused (5.6). No symmetry, multi-colour ordering, PDF, GUI
   replay or `cross_first` yet.
7. `route` CLI command and route JSON (3.1, 9).

Implementation choices made in milestone 2 that the rulings did not cover (all confirmed in amendment 3):

- Phase occupancy (5.7): while full-cross blocks are joined, only full crosses count as non-blank; ornament
  connections also count diagonal ornaments. This keeps the blank-cell rule and invariant 5 both true: a diagonal
  ornament in a gap would otherwise lower the cost of travel through that gap and could change the full-cross
  route.
- Chain blocks are straight runs only, longest first (5.3). Ornaments are always appended after the full crosses,
  never inserted between them (5.8).
- When nothing decides otherwise, a region is entered at its root's under corner that comes first in `(y, x)` and,
  when nothing follows it, left at its root's first over corner in port order.
- Zero-length travel between blocks starts a new thread (5.5). Routing errors carry a code (5.9), which the CLI
  prints.

### Amendment 3: milestone 3, multi-colour routing

Rulings applied to this specification:

1. The milestone 2 choices are confirmed: ornaments are always added after the full-cross phase; regions expose only
   the four ports at the canonical root (no Theorem 5 flexible exits); zero-length joins start a new thread; Lemma 2
   chains in the four gap directions, with `perfect_fallback` only for chains; full-cross routes do not depend on
   ornaments.
2. Occupancy (5.7): the full-cross phase counts the full crosses of all colours and ignores ornaments; the ornament
   phase also counts the diagonal ornaments of all colours; both sets are fixed before routing.
3. Every colour is routed independently and colour groups are stitched in palette order, the canonical colour
   order until a spatial cross-colour cost is introduced. No search over colour orders (5.6).
4. The route reports `present_colours`, `colour_changes` and `colour_change_cost_total` (3, 3.1, 5.6).
5. `route` accepts multi-colour projects; exit codes unchanged (9).
6. Not yet: symmetry detection, PDF export, GUI replay, `cross_first`.

Implementation choices made in milestone 3 that the rulings did not cover (all confirmed in amendment 4):

- `Route` stores the `colour_change_cost` it was built with, so `colour_change_cost_total` is derived from the route
  alone; `present_colours` is listed by colour id in the JSON summary.
- `thread_break` diagnostics number threads across the whole route and name the colour.

### Amendment 4: milestone 4, symmetry detection and safe route copying

Rulings applied to this specification:

1. The milestone 3 choices are confirmed: `Route` stores the `colour_change_cost` it was built with;
   `present_colours` is a list of colour ids in canonical palette order; `thread_break` messages number threads
   across the whole route and name the colour.
2. Data model (6.3): `SymmetryInfo{bands, global_generators}`; `BandSymmetry{band_id, y_range [y0, y1),
   primitive_generators, composite_translation, motif_repeat_type, route_copy_generators (+1), re_solve_generators
   (-1), self_symmetric_components}`; `Generator{id, kind, vector, axis, orientation_sign, preserves_all_colours,
   colour_id}`. Stable generator ids, sorted lists. `Project.symmetry` stays reserved; the route carries the
   detected `SymmetryInfo`, and routing changes neither the project nor its JSON.
3. Exact token grids (6.6): cell tokens are full crosses (colour) and diagonal ornaments (colour, orientation,
   canonical endpoints); edge tokens are orthogonal ornaments on canonical edges. A generator transforms cell and
   edge tokens and keeps their kinds. No floats.
4. Bands (6.2): a row is empty if it has no full cross and no ornament endpoint or segment; bands are the maximal
   runs of non-empty rows, top to bottom, with ids `band_0`, `band_1`, .... Clustering connected components into
   bands is a later refinement. (Amendment 9 splits a single band that does not repeat into strips of columns.)
5. Detection per band, colour layer and whole pattern: the minimal translation `(tx, ty)`, `tx, ty >= 0`, not both
   0, in the order `tx + ty`, then `ty`, then `tx`, by overlap comparison with at least one repeated token pair
   (trailing partial periods allowed), and at least two periods: every token's image or pre-image under the
   translation lies in the token box, so every part of the pattern appears at least twice; mirrors `mirror_v`, `mirror_h`, `mirror_diag_bs` (`x - y = c`),
   `mirror_diag_fs` (`x + y = c`) and rotations `rot180`, `rot90`, `rot270` about integer or half-integer centres
   by exact set equality. Signs from 6.1; `route_copy_generators` are the `+1` ones, `re_solve_generators` the
   `-1` ones. Routing never uses `motif_repeat_type`.
6. Colour permutations (6.6 step 4) are deferred.
7. Per-colour layers (6.4): a generator only a colour layer has carries `colour_id` and
   `preserves_all_colours: false`. Routing a colour uses the band's generators plus that colour layer's,
   deduplicated by kind and vector or axis (the all-colour generator kept), in deterministic order.
8. Copying (6.1, 6.3, 6.5): full-cross blocks that `+1` generators map exactly onto other blocks of the same
   colour form orbits; the representative is the orbit's first block in canonical `(y, x)` order, solved with its
   canonical port pair; its internal route (segments, backside paths, costs) is transformed to the other blocks,
   whose ports are fixed to the transformed ports. Blocks outside `+1` orbits, `-1` orbits included, are solved
   normally; a block a `-1` generator maps onto itself is solved once and listed in `self_symmetric_components`.
   Nothing is copied across a `-1` generator, and ornaments and thread-level connections are never copied. The
   perfect-region algorithm is unchanged.
9. A copy keeps roles, the global over-diagonal, move lengths and classification and integer costs, and must pass
   every route invariant; otherwise routing fails with a clear diagnostic and emits no route.
10. Seams: a translated copy's entry and exit must be valid ports of its block; a non-unit connection at a seam is
    reported; no diagonal move inside a perfect region.
11. Route JSON gains `symmetry: {bands, global_generators, copied_blocks, re_solved_blocks,
    self_symmetric_components}`; diagnostics `symmetry_copied` (info), `symmetry_resolved` (info),
    `symmetry_copy_invalid` (error), `symmetry_seam_nonunit` (warning). The CLI and its exit codes are unchanged;
    detection is automatic.
12. Not yet: PDF export, GUI replay, `cross_first`.

Implementation choices made in milestone 4 that the rulings did not cover (to confirm):

- Axes and ids: a mirror is the line `a*x + b*y = c` in hole coordinates and a rotation the centre `(a/c, b/c)`,
  integers in lowest terms (for a line the first non-zero of `a`, `b` is positive). Ids are the kind and the
  numbers, e.g. `translate_6_0`, `mirror_v_2_0_17` (`x = 8.5`), `rot180_15_2_2` (centre `(7.5, 1)`), with
  `@colour` appended for a colour-layer generator. `rot90` is a quarter turn clockwise on screen (y downward).
- Band rows: a full cross or a diagonal ornament marks its row; a vertical edge ornament marks the row it runs
  along; a horizontal edge ornament on hole row `k` marks rows `k - 1` and `k` (inside the grid). A token belongs
  to the band of its first marked row.
- Mirrors and rotations: set equality forces the token bounding box onto itself, so only the axis or centre through
  the middle of the box can work, and the diagonal mirrors and quarter turns only on a square box. One candidate
  per kind is tested, which is the same as testing every axis and centre (a test checks this).
- Translation search: candidates are pruned with two anchor tokens and checked on per-class integer bitmaps; the
  result is the same as checking every `(tx, ty)` in order (a test checks this against brute force). The
  two-period rule (ruling 5) keeps a single motif from reporting a translation because its border lines up after a
  large shift (the demo's 8x8 motif reported `translate_7_0` before it), while two copies with a gap between them
  still count. Since amendment 6 (ruling 2) every minimal independent translation is reported, so a band periodic
  in two directions reports both (a band of solid two-row blocks reports `(0, 1)` and its horizontal period).
- Primitive generators: the minimal translations plus the mirrors and rotations not generated by those already
  chosen, tried in the order `rot90`, `rot270`, `mirror_v`, `mirror_h`, `mirror_diag_bs`, `mirror_diag_fs`,
  `rot180` (they all fix the box centre). The minimal translation `T` is the `composite_translation` when `T`
  after some detected involution `g` (`rot180` or a mirror) is again a symmetry of `g`'s kind: `T` is then the
  product of two point symmetries, and its fundamental domain holds a motif and its image under `g`.
  `motif_repeat_type` is `front_back` when such a `g` has sign `-1`, otherwise `front_front` (also without any
  translation). A repeated mirror-symmetric motif therefore counts as `front_back`.
- `global_generators` are detected on the whole pattern's tokens and also apply when routing. A block is listed in
  `self_symmetric_components` (of the band of its first cell, in canonical order) when a detected `-1` generator
  that applies to it maps it onto itself; a motif symmetric only under a mirror generated by `T` and a detected
  mirror is not listed.
- Orbits: breadth-first from the representative over each applicable `+1` generator and the inverse of each
  translation, in canonical generator order; each block is copied by the composed isometry of the path that first
  reaches it. The representative gets fixed ports too, with its first entry and that entry's default exit. If the
  representative needs a `perfect_fallback` (chains only), its orbit is not copied. (Amendment 8: or with the entry
  and exit it gets without symmetry, whichever gives the cheaper colour.)
- A copy maps segments through their holes and backside paths hole by hole, with step costs recomputed on the
  travel layer. It must cover its block's cells, two diagonals each, keep roles, orientation, move lengths,
  step kinds and step costs, and pass `validate_route`. A copy by a half turn or diagonal mirror can be entered
  away from its block's canonical root: these are fixed ports, not flexible exits.
- Re-solved blocks: `-1` relations between orbits are joined into classes, and every orbit after the first of its
  class (canonical order) is re-solved. `re_solved_blocks` counts their first blocks (lists them since amendment 7), each with one
  `symmetry_resolved` info; each copied orbit gets one `symmetry_copied` info that names every copy and its
  generator path.
- `symmetry_copy_invalid` is a `RoutingError` (CLI exit 1) rather than a diagnostic in an emitted route.
- `symmetry_seam_nonunit` warns when a connection or thread break between two full-cross blocks, at least one with
  fixed ports, is not one orthogonal step, although the ports the blocks have without symmetry include an exit and
  an entry one orthogonal step apart.
- When a colour has blocks with fixed ports, nearest-neighbour sequencing also starts from its last block, and that
  order is kept if its total connection cost is strictly lower: fixed ports make the direction of a repeat matter,
  and a frieze worked right to left otherwise breaks into several threads. Colours without fixed ports are
  sequenced as before.
- Route JSON: `symmetry` follows `summary`; generators are objects with `id`, `kind`, `vector`, `axis`,
  `orientation_sign`, `preserves_all_colours` and `colour_id`; `copied_blocks` and `re_solved_blocks` are counts.
  The route schema version stays 1: the addition is backward compatible, and there is no route reader yet.
  (Amendment 7 replaces the counts with block-id lists and moves the route schema to version 2.)
- Older tests whose fixtures are symmetric now see fixed ports: the parity-join test expects the copy's join and
  has a twin on a non-symmetric variant; the thread-break tests use a single cross and a domino instead of two
  single crosses (any two single crosses are related by a translation or a half turn).

### Amendment 5: ornaments along the path

Ruling applied to this specification:

1. Ornaments may be included in the solution path: they can be worked along the full crosses' path instead of
   after them. Invariant 5 no longer requires that ornaments leave the full-cross route unchanged; it replaces the
   milestone 3 choice that ornaments always follow the full crosses (amendment 3, ruling 1) and acceptance tests
   that removing ornaments leaves the full-cross route unchanged. Ornaments still never enter the full-cross region
   graph.

Implementation choices made for amendment 5 that the ruling did not cover (to confirm):

- One occupancy layer (5.7) for every connection: the full crosses and diagonal ornaments of all colours, the
  finished pattern. The full-cross phase of amendment 3 existed to keep the old invariant 5; with ornaments on the
  path it would give one connection two costs. Another colour's diagonal ornament now makes its cell non-blank for
  every connection, as another colour's full cross does; another colour's orthogonal ornaments change nothing.
- Placement (5.8): ornaments are sequenced with the full crosses, then single ornaments move between or inside
  blocks (the insertion inside a block that 5.8 already allowed), alternating with 2-opt. Blocks fixed by symmetry
  never change, so copies stay exact copies. Ornaments are still symmetry tokens and are never copied, so an
  ornament that breaks a repeat also stops its copying.
- The separate preference for a one-orthogonal-step connection to an ornament is dropped: connections are chosen by
  cost alone, and with the default costs one orthogonal step is always the cheapest connection.
- When a colour with fixed ports is also sequenced from its last block, the two orders are compared by the colour's
  cost, which now includes the moves inside blocks.
- A colour without ornaments, in a project without diagonal ornaments, routes exactly as before: the route JSON is
  byte for byte the same on the test patterns compared. The demo now takes 5 threads instead of 4, with backside
  cost 117 instead of 128 (two thread breaks at 10 against one: 137 against 138).
- Single-source travel searches are kept on the travel grid and reused; the grid never changes during routing.

Open question (answered in amendment 6): an orthogonal ornament on an edge of a full cross (an outline) can now be
worked before that cross, which then covers the ends of the outline stitch. Should such an ornament wait until the
crosses it borders are stitched, as outlines usually are?

### Amendment 6: outlines wait for a cross

Rulings applied to this specification:

1. Each outline stroke (an orthogonal ornament on an edge of a full cross) waits until at least one full cross it
   touches is already there; if both crosses beside it are there, that is also fine (5.8, invariant 5).
2. Translation detection reports all minimal independent translations, not only the first (amendment 4, ruling 5,
   and 6.6). The two-period rule (at least two periods: every token's image or pre-image lies in the token box)
   holds for each of them.

Implementation choices made for amendment 6 that the rulings did not cover (to confirm):

- "Touching" means sharing the stroke's edge: the crosses in the two cells beside it. A cross that only shares an
  end hole does not count, and diagonal ornaments (never in a full-cross cell) have no such rule.
- A cross is there once it is complete: its over-diagonal has been worked (its under-diagonal always comes first).
- Colours: a cross of a colour stitched earlier in palette order is already there. A stroke that borders only crosses
  of colours stitched later cannot wait without changing the colour order or splitting its colour group; it is
  routed freely and reported as an `ornament_before_cross` warning that suggests moving its colour after theirs in
  the palette.
- The rule holds in nearest neighbour (a stroke is a candidate only once one of its crosses' blocks is placed),
  2-opt (a reversal that would break it is skipped) and placement (a stroke moves only to places after such a
  cross; inside a block only after one of its crosses beside it, or inside a later block). The router checks the
  rule before joining threads; `validate_route` does not, because routes built by hand need not follow it.
- The demo is unchanged: none of its outlines borders a cross.
- Independent translations: the first is the minimal translation as before; the second is the first translation
  after it in the same search order (`tx + ty`, then `ty`, then `tx`, with `tx, ty >= 0`) that holds and is not
  parallel to it (non-zero cross product). In the plane there are no more. Each is a primitive generator, a `+1`
  route-copy generator and, on the whole pattern, a global generator. The pair is not checked to generate every
  translation that holds: with the overlap rule the holding translations need not form a lattice.
- `composite_translation` is the first reported translation that is the product of two point symmetries (before,
  only the minimal translation was considered), and `motif_repeat_type` comes from that translation's partners.
- Consequence for routing: blocks related by either translation can now be copied by it. Two congruent dominoes
  are always related by a translation, so the seam-warning test now uses an L-tromino and its half-turn image; a
  pattern of two 2x2 blocks and a single cross now joins the blocks in one thread.

### Amendment 7: milestone 5, PDF export

Rulings applied to this specification, after review of the first exported PDFs:

1. Backside steps are not numbered, only front stitches.
2. The numbers are written without a background, near the arrow head.
3. Each number is turned so that its baseline runs the same way as its stitch (usually a +45 or -45 degree
   rotation).
4. Each thread's drawing numbers its stitches from 1. The page title shows the route-wide numbering only in
   brackets, for example "Thread 2 of 3: Dark green, stitches 1-86 (765-850)".

Otherwise section 8 as written, with the command of section 9. Implementation choices made for milestone 5 that
the specification and the rulings did not cover (to confirm):

Route files:

- Route JSON schema version 2: `symmetry.copied_blocks` and `symmetry.re_solved_blocks` are lists of block ids
  (the blocks routed as copies, and the blocks solved on their own because only `-1` generators relate them)
  instead of counts. Version 1 files are refused with a message to route the project again: they cannot be read
  back exactly.
- `load_route` reads a route file as strictly as a project file (unknown and duplicate keys, wrong types and bad
  references are errors with their JSON path, `RouteFormatError`). The summary and every derived field (move
  lengths, diagonal flags, costs) are checked by writing the route again: the first difference is reported. Path
  continuity, coverage and the other invariants are left to `validate_route`, which `export-pdf` runs against the
  project. Writing a route that was read gives the same text.

Pages (A4 portrait, 12 mm margins, standard Helvetica and Courier fonts):

- Order: cover, chart pages, one route page per thread in working order (plus enlarged parts with `--enlarged`),
  report pages, then the step table if asked for. Every page has a title line and "page n of N"; the PDF outline
  lists every page.
- Chart pages: 3 mm cells, up to 58 x 76 cells a page (amendment 20; 58 x 81 before); neighbouring pages share 2
  columns or rows, shaded in the number margins. Pages are numbered row by row; along each axis a new page starts 2
  cells before the previous one ends, and the last page ends at the pattern's edge (84 x 55: 2 pages; 120 x 200: 9
  pages). Row and column numbers every 10 lines on all four sides, counted from 0 at the top-left corner like hole
  coordinates; centre arrows on each side where the pattern's centre line falls on the page; a key of the page's
  symbols under it, in at most three lines (amendment 20).
- Tint: a cell's background is its colour mixed with white (35 %, less for dark colours so that the luminance
  stays at least 0.72); the symbol is black. `--no-tint` draws symbols on white.
- Ornaments: a line in the ornament's colour with a black edge, from hole to hole, over the grid.
- Cover: title, fabric count and stitch size, stitch area in stitches and cm, counts, the colour key (symbol on its
  tint, a colour swatch, name and rgb, DMC and Anchor codes (amendment 16), full crosses, ornaments, threads,
  thread length in m), the contents
  and a page map (the pattern, with each chart page's part and page number). Past 12 colours the colour key goes on
  over key pages after the cover, 40 colours a page (amendment 30).
- Thread length: the stitched path, front and back, at `25.4 / fabric_count` mm a cell: a cross diagonal, a
  diagonal ornament or a diagonal backside step is `sqrt(2)` cells, an orthogonal one 1 cell. No allowance for
  tails or for starting and ending a thread.
- Move classes: a backside move of one orthogonal step, of one diagonal step, or a long jump (more than one step,
  of any kind).

Route pages:

- Each thread is drawn on the cells around it (one cell of margin, which may reach past the stitch area), scaled
  to fit, at most 8 mm a cell. Its own cells are tinted in its colour, other stitched cells light grey.
- Front stitches are arrows from where the needle comes up to where it goes down; the over-diagonal is a little
  heavier; ornaments are drawn in their colour with a black edge and an arrow head. Backside travel is dashed, by
  move class in the replay colours (7): orthogonal green, diagonal red, long jump orange.
- Markers: thread start (green circle), thread end (black square), thread break (red cross on a start that is a
  break in the same colour). The legend gives the move counts, how the thread starts (first thread, thread break or
  colour change) and its cost breakdown (step cost and the diagonal, long-jump and empty-cell penalties).
- Stitch numbers (rulings 1 to 4): each thread's front stitches are counted 1, 2, 3, ... in working order, on its
  overview and on its enlarged parts alike, and the step table's Stitch column gives the same numbers beside the
  Thread column. The route-wide count (all threads in working order) is shown only in brackets in the route page
  titles and in the report's thread table. The title of the first thread shows it too, although it is the same, so
  every title has the same form. A number is shown for every stitch whose number is a multiple of N, N set by the
  cell size:
  1 from 6 mm, 5 from 3 mm, 10 from 2 mm, 25 from 1 mm, otherwise 50. So patterns drawn at the largest overview
  size (8 mm) have every stitch numbered.
- A number's centre is 64 % along its stitch, just before the arrow head, and 0.18 of a cell to the right of the
  stitch, seen in the direction it is worked, so it stays clear of the line and the head and inside its cell; the
  two numbers of a cross fall in different halves of the cell. Font size 0.65 pt per mm of cell, from 3.5 to
  6.5 pt, dark blue, no background.
- The baseline runs along the stitch but is kept upright: +45 or -45 degrees for diagonals, 0 or 90 for orthogonal
  ornaments, never upside down. The arrow head gives the direction.
- `--enlarged` adds, for each thread, parts at 12 mm a cell, tiled like the chart with one shared column or row,
  every stitch numbered.

Report pages:

- Stitches and thread per colour (every palette colour, also unused ones), per thread (start kind, front stitches,
  travel steps, move classes, cost, length, stitch and step ranges), backside move totals, colour changes and their cost,
  thread breaks (the router's messages), warnings.
- Symmetry: for the whole pattern and for each band, periods, mirrors and rotations with axis, centre or vector in
  grid-line coordinates, generator id and orientation sign; colour-layer generators name their layer. Then the
  orientation-preserving and -reversing generator ids, the composite translation, the motif repeat type, the
  self-symmetric blocks, and how many blocks were copied or re-solved.

Step table: 64 steps a page; step number, stitch number within its thread (front stitches), thread, kind (front
stitches marked diagonal or edge), colour, holes, cost and flags. In the CLI it is the `--step-table` option; the checkbox of section 8 comes with the GUI.

Determinism: ReportLab's invariant mode (fixed dates and document id) and only the standard fonts, so the same
project and route give the same bytes, rendered twice in one process and in processes with different hash seeds (so
that no order of a set of strings reaches the file). Characters outside Windows-1252 are shown as `?`.

Dependencies: ReportLab is the optional extra `stitchroute[pdf]`, imported only by `export-pdf` and
`stitchroute.export.pdf`; the core, the router and the other commands do not load it. The tests read the pages back
with pypdf and are skipped without ReportLab or pypdf.

### Amendment 8: thread order and copied representatives

Rulings applied to this specification, after routing the `folk_panel` fixture:

1. Threads follow each other nearest first. Where the blocks of a colour are a thread break apart, the next thread
   does not jump to the far side of the pattern: each corner star of the panel is finished before the next.
2. A block copied by symmetry is worked with ports that suit its neighbours: the diagonal chains of the panel's
   small rings alternate directions, one orthogonal step apart, instead of all running one way with a long jump back
   after each.

Implementation choices made for amendment 8 that the rulings did not cover (to confirm):

- Thread order (5.5): after 2-opt and ornament placement, the colour's threads (runs of consecutive blocks that
  travel joins) are put in nearest-neighbour order, each keeping its blocks, ports and direction. The first thread
  stays first. The next is the ready thread (amendment 6: an outline waits for its cross) with the cheapest
  connection from the last block's exit to its first block's entry, then the least squared straight-line distance
  between those holes, then the earlier one. A thread break counts `thread_break_cost` wherever it falls, so the
  total connection cost never rises; threads that come to lie next to each other may be joined by travel.
- Nearest neighbour itself is unchanged: ties among thread breaks still go by the entry hole `(y, x)`. Choosing the
  nearest block there as well was tried; it changed which blocks later threads join, cost `three_cherries` 5 more
  travel and gave the panel more threads than the thread order alone.
- Representatives: amendment 4's ports (first entry, its default exit) stay the default, and only orbits whose
  default route is exact are copied. The colour is also sequenced once without symmetry; each copied orbit's
  representative may instead take the entry and exit it gets there, if that route is exact too, and its copies the
  images. The colour is sequenced with both sets of fixed ports, and the second is kept only if its colour cost
  (connections plus moves inside blocks, as for the forward and reverse starts) is strictly lower. The same blocks
  are copied either way; if a copy of the second fails its checks, the second is dropped, not reported. Free ports alone did worse where a copy's neighbours differ from the representative's:
  two congruent 2 x 2 blocks and a single cross needed three threads instead of two.
- Results: `folk_panel` 106 threads to 76, 104 thread breaks to 74, 40 `symmetry_seam_nonunit` warnings to 6 (none
  between ring chains), backside cost 6831 to 6721. `three_cherries` and `red_currant` keep the same threads in a
  different order; the other fixtures' routes are unchanged. The seam-warning test's L-tromino copy now takes 3 travel
  steps instead of 5 (a half turn cannot make it one). A colour with copies is sequenced up to three more times
  (panel: about 0.8 s to 1.5 s).

### Amendment 9: strips side by side and threads left over

Rulings applied to this specification, after routing the `three_bands` fixture:

1. Strips side by side: a pattern with no empty row, made of strips between empty columns that repeat on their own,
   is split into those strips, and each is detected on its own.
2. Threads left over: a thread that the nearest-first order of amendment 8 leaves far from the others is moved to
   where it fits.

Implementation choices made for amendment 9 that the rulings did not cover (to confirm):

- When to split (6.2): only when the rows give a single band, that band does not repeat (no translation for all
  colours together or for any colour layer), and at least one of its runs of non-empty columns does repeat. A frieze
  of separate motifs repeats as a whole and stays one band, keeping its composite translation and motif repeat type;
  a single motif that an empty column happens to cut stays whole too. Splitting at every empty column, as first
  proposed, cut every frieze of separate motifs in the tests into one band per motif. Several bands of rows are not
  split at their columns, and strips are not split again at empty rows.
- Columns are marked like rows: a full cross or a diagonal ornament marks its column, a horizontal edge ornament the
  column it runs along, a vertical edge ornament on hole column `k` the columns `k - 1` and `k` (inside the grid).
  Each token goes to the band of its first row, then of its first column. Strips are named from the left, `band_0`
  first. Every band has `x_range [x0, x1)`, the run of columns its tokens mark (for a band of rows, from its first to
  its last marked column). A block uses the generators of the band of its first cell.
- When the band of rows is split, the whole pattern's colour-layer generators that the colours together lack are
  added to `global_generators` (with `colour_id`, as for bands): the unsplit band had them, and a split must not lose
  them. Routing a colour uses those of its own colour. Without a split, `global_generators` stay all-colour only, so
  the reports of patterns that are not split do not change.
- Route JSON schema version 3: each band has `x_range` after `y_range`. Version 2 files are refused with a message to
  route the project again (they give no column ranges). The PDF report heads each band with its rows and columns.
- Moving threads (5.5): after the nearest-first thread order, each step moves one thread (never the first) to the
  place, between two others or last, that most lowers the sum of the connection costs between consecutive threads
  (each capped at `thread_break_cost`, as a break costs), then the sum of the squared straight-line distances from
  each thread's last exit to the next thread's first entry. Ties: the earlier thread, then the earlier place.
  Precedence (amendment 6) must hold. Steps stop when no move lowers the sums, or after `MAX_TWO_OPT_PASSES` times the
  number of threads. Threads keep their blocks, ports and direction. Tried and dropped: moving each thread in turn to
  its best place (a poor early move blocked a better one; in the five-domino test the second domino moved and the one
  left over stayed last); summing grid distances instead of squares (a 97-cell jump stayed in `folk_panel` and two of
  its corner stars were split); moving up to three consecutive threads at once (no better).
- Results: `three_bands` has 7 bands (the borders repeat every 19 rows, the rosettes every 28, the outer columns of
  the middle band every 14, its two lattice strips every 2), 262 blocks copied and 18 re-solved; 53 threads become 59
  and the backside cost 5194 becomes 5204, as fixed ports cost some joins. The threads go left border, middle band,
  right border; the longest jumps between threads are 41 and 33 cells, from one band to the next, and 23 within a
  band. `folk_panel` has 68 threads instead of 76 (eight joined by travel; backside cost 6721 to 6755) and its longest
  jump between threads is 49 cells instead of 143; every corner star is still stitched in one stretch of threads; seam
  warnings 6 to 7 (none between ring chains). `red_currant` keeps its threads in another order; the other fixtures'
  routes are unchanged. Routing `three_bands` takes about 2.7 s instead of 1.4 s.

### Amendment 10: milestone 6, the GUI editor

Milestone 6 builds the main window and the route panel of section 7 on a headless edit session
(`stitchroute/editing.py`); the replay panel is milestone 7. There were no rulings beyond section 7. The model
gains `Project.replace_palette`, which replaces the whole palette at once (for reordering and undo) under the same
rules as the other palette methods.

Implementation choices made for amendment 10 (to confirm):

- Undo: every change goes through an edit session. One press-drag-release of a tool is one undo step, and so is
  each palette edit, settings change, rename and fabric-count change. A step records, for each cell, edge or
  diagonal it touched, what was there before and after, so undo costs what the step changed, not the pattern's
  size. The window title shows `*` while the project differs from the saved file; undoing back to the saved state
  clears it.
- Stitches replace what is in their way: a full cross replaces the diagonal ornaments in its cell; a diagonal
  ornament replaces the cell's full cross and the other diagonal's ornament; a stitch in another colour recolours
  the one in place, and an ornament keeps its id. New ornaments get the smallest free id `o1`, `o2`, ....
- Tools: full cross; half stitch `/` and `\` (a diagonal ornament in the cell under the pointer); backstitch
  horizontal and vertical (an orthogonal ornament on the nearest cell edge); erase (the cell's full cross and
  diagonal ornaments, or the edge ornament within a fifth of a cell of the pointer); rectangle fill (the box between
  the press and release cells); line fill (the cells of the straight line between them, integer Bresenham, drawn
  from the end that comes first in reading order so both drag directions give the same cells); flood fill (the
  4-connected cells with the same full-cross colour, or empty like the start; cells holding a diagonal ornament
  bound the region, and starting on one does nothing). A paint or erase drag fills the line between successive
  pointer cells, so a fast drag leaves no gaps. The right button erases with the current tool. Fills preview the
  cells while dragging.
- The symmetry brush is a mode that applies to every tool, not a tool of its own. A stroke also lands on its
  images about the centre of the grid: off, mirror left-right, mirror top-bottom, both mirrors (four images), half
  turn, or quarter turns (four images, square grids only). A mirror turns `/` into `\`; turns keep it. Centres other
  than the grid's are not offered.
- Canvas: 2 to 80 pixels a cell; Ctrl+wheel zooms about the pointer, the middle button or Space with the left
  button pans; a grid smaller than the view is centred in it. Bold lines every 10 cells, counted from the top-left
  corner as on the chart. Full crosses are drawn as stitches (the under-diagonal darker, the over-diagonal on top)
  or, with View > Chart symbols, as the symbols of 3.2 on a tint of their colour; below 5 pixels a cell is a filled
  square. Layers: full crosses, ornaments, route overlay (front stitches as arrows, arrowheads from 14 pixels a
  cell; thread start as a green ring, thread end as a square) and backside overlay (travel dashed in the PDF's move
  colours: one orthogonal step green, a diagonal step red, a long jump orange; a thread break as a red cross, a
  colour change as a blue ring); markers are hidden below 8 pixels a cell. Selecting a thread fades the others.
  The status bar names the cell under the pointer as the chart numbers it (column and row from 1) and what is in it.
- Side panel: the palette, in stitching order, with each colour's symbol, DMC and Anchor codes, full crosses and
  ornaments
  and, while a route is current, the thread key (threads and metres of thread). The selected colour is the one the
  tools use. Add, edit, remove and move up or down. Removing a colour still in use asks, then removes its stitches
  in the same undo step. Colour ids are made from the name (`Dark red` gives `dark-red`, then `dark-red-2`). A new
  project starts with one colour, Black (`#1a1a1a`, circle, DMC 310), so there is something to paint with.
- Route panel settings: the over-diagonal and the routing mode of section 7 (`cross_first` shown but disabled), and
  every integer cost of `RouteSettings`: the three of section 7 plus the empty-cell penalty, the colour-change
  cost and the longest travel (0 for no limit). They are the project's settings, saved with it, and each change is
  an undo step (typing `12` makes two).
- Computing: the route is computed in a background thread on a copy of the project, and checked like the CLI's
  (`validate_route` and `check_compiled`). A route is shown only while the project is as it was when the route was
  computed; any edit hides it, and undoing back brings it back. A route that finishes after an edit is dropped with
  a message. A routing error is shown and nothing changes.
- Route output: a summary (threads, colour changes, front stitches, travel steps, needle steps, thread length in
  metres, backside moves by class, backside cost with its step, diagonal, long-jump and empty-cell parts, and the
  colour-change cost); the threads grouped by colour (number, how it starts, its stitch numbers, cost, metres); the
  warnings grouped as the router's warnings (perfect-routing fallbacks, outlines worked before their crosses,
  symmetry seams), thread breaks, diagonal backside moves and long jumps. Clicking a thread or a located warning
  marks the place on the canvas. The router has no warning of its own for an ornament it could not reach by one
  orthogonal step: such a move is listed under diagonal moves or long jumps.
- Files and export: New, Open, the demo pattern, Save, Save As, with a question before unsaved changes are lost.
  Export PDF (the options of section 8: the step-table checkbox, enlarged route pages, tinted symbols) and Export
  route JSON are enabled only while a route is current; the GUI loads ReportLab only to export.
- File names offered (ruling, from the user, after milestone 7): saving a project that has no file yet offers the
  name given in its properties, as `<name>.stitchroute.json`. Characters some file system refuses (`< > : " / \ |
  ? *` and control characters) become `_`, and spaces and dots at the ends go. Export PDF and Export route JSON
  offer `<name>.pdf` and `<name>.route.json` in the same way; once the project has a file, they offer its name
  beside it instead (a choice to confirm for the exports), and Save As offers the file itself.
- Not in this milestone: replay (milestone 7), resizing the grid, merging consecutive settings changes into one
  undo step, and colour permutations in the symmetry brush.
- Tests: `tests/test_editing.py` covers the edit session headless. `tests/test_gui_editor.py` drives the window
  with pytest-qt (added to the `test` extra) on the offscreen platform: the smoke test of section 11 (create a
  project, paint, compute the route, export a PDF), every tool, the symmetry brush, a stale route and its return on
  undo, a route dropped after an edit, a routing error, the settings, the palette, the layers, zoom, files.

### Amendment 11: crop to the pattern

Ruling (from the user): the editor crops the grid to the pattern's extent, with padding set for the top, bottom,
left and right; the cells outside are discarded and the grid takes the new size. If a needle solution has been
computed, the user is first warned that cropping deletes it and that it has to be computed again afterwards.
Second ruling (from the user): padding wider than the empty margin may grow the grid, as there are good reasons to
add room (an extra border later on); and the warning comes whenever a solution exists, current or not, because of
the many odd situations undo could otherwise lead to.

Implementation choices made for amendment 11 (to confirm):

- Edit > Crop to pattern…. The dialog shows the columns and rows the stitches cover (numbered from 1, as on the
  chart), a padding in cells for each side, and the size the grid will have; Crop is disabled while that is the
  grid as it is. The padding last used is offered again.
- The extent is the smallest box of cells holding the holes of every full cross and ornament, so a backstitch on
  the outer edge of the pattern stays on the grid's edge with no padding. Backstitches all along one grid line,
  and nothing else, give a box one cell wide beside that line. Cropping never drops a stitch, only empty cells. A
  pattern with no stitches has nothing to crop to: the editor says so.
- Padding wider than the empty margin on a side grows the grid on that side (second ruling). The result must stay
  within 2000 cells a side.
- Name, fabric count, palette, settings and ornament ids are kept; every stitch moves by the same offset.
- The warning comes when a solution exists or is being computed, whether or not it is current (second ruling); Cancel
  leaves everything as it was. Cropping is one undo step. Undo brings the pattern back but not the solution, which
  stays deleted; the route panel says the crop deleted it. A crop that would change nothing is no step and asks
  nothing.
- Headless: `editing.pattern_extent`, `crop_box`, `cropped` and `EditSession.crop`. The session's project becomes
  a new object on a crop and on its undo and redo; the window follows the new size (fit to view, quarter turns
  enabled only on a square grid).

### Amendment 12: repeats

Ruling (from the user): the editor repeats part of the pattern. The user sets the repeat's start and end positions
and its type: a clean repeat (every copy as drawn) or a flipped one (the copies mirrored again and again). Positions
can be on grid lines or, for a flipped repeat only, in the middle of a cell: a clean repeat cannot move by half a
cell. While the positions are being set, a preview shows the cells to the left and right (or above and below) of
them in faded shades. A cell cut by a position in its middle is not faded, as it is part of the pattern the repeat
is derived from.

Implementation choices made for amendment 12 (to confirm):

- Edit > Repeat… opens a dialog that stays open beside the window. It sets the direction (left and right, or up and
  down), the kind, the start and end (in cells from the left or top edge, in steps of half a cell for a flipped
  repeat and of a cell for a clean one, each named in words, such as "the middle of column 21"), the rows (columns)
  the repeat covers, the sides that get copies, and whether only whole copies are made. It opens with the positions
  around the stitches and every row covered. Switching to a clean repeat moves a position in a cell's middle onto a
  grid line.
- Dragging along the pattern sets the two positions, snapped to the nearest grid line (or cell middle). While the
  dialog is open the tools do not paint; zooming and panning still work.
- The part repeated is what lies between the two positions, ends included, in the rows covered: the full crosses
  and half stitches of the cells whose middles lie there (a cell cut by a position is one) and the backstitches whose
  midpoints do (a backstitch along a position is one).
- Copies: a clean repeat moves the part by its length again and again. A flipped repeat mirrors it at the position
  it touches, then moves that mirror image by twice the part's length, and so on, so copies alternate mirrored and
  as drawn; a mirror turns `/` into `\`. Copies fill the covered rows to the grid's edges, the last ones cut off
  there, or only whole copies. They replace what is beside the part in those rows, empty cells included; other rows
  stay as they are.
- Turning in a cell's middle: such a cell is its own mirror image. In the copies, the cells on turning lines belong
  to the copy nearer the part. A half stitch on a turning line is not its own mirror image, so the copies' turning
  cells show it as drawn and mirrored in turn; the dialog says so.
- The preview draws the pattern as the repeat would leave it, with a wash of the fabric colour over the copies,
  cyan lines at the two positions and, when not every row is covered, dashed lines along the covered rows; the route
  overlay is hidden meanwhile. The dialog sums it up: each copy's length, the copies on each side and how many the
  edge cuts off, and notes (no room for copies; no stitches in the part, so the copies would clear what is beside
  it; a half stitch on a turning line). A setting that cannot work (the two positions equal) is shown instead, and
  the button to repeat is disabled.
- Repeating is one undo step. Like any edit it leaves a computed route behind, and undo brings it back. New
  ornaments get the smallest free ids. If the pattern changes while the dialog is open (by undo), the preview
  follows; opening another project closes the dialog.
- The repeat is not stored with the project: routing works on the stitches as they are and finds repeats with its
  own detection (section 6), a clean repeat as a translation and a flipped one as mirrors. Amendment 13 keeps the
  repeat with the project for routing as well (ruling).
- Headless: `editing.RepeatSpec`, `plan_repeat`, `repeat_changes`, `repeated` and `EditSession.repeat`; the dialog
  is `gui/repeat_dialog.py`. Not done: a repeat in both directions at once (repeat twice), a gap between copies, a
  number of copies.

### Amendment 13: repeats kept for routing

Ruling (from the user): a repeat made in the editor is stored with the project too, as it is relevant for routing.
Synthetic patterns are to be tested to make sure no stitch is doubled on the back.

Implementation choices made for amendment 13 (to confirm):

- A kept repeat (`core.model.Repeat`) records its direction, kind, start and end (half cells, as in amendment 12),
  the rows (columns) it covers and its extent: from where its first copy starts to where its last one ends, edge
  copies included. `Project.repeats` lists them in the order made; saving writes them in schema version 3 (section
  3.1), and version 2 files load with none.
- Edit > Repeat… keeps the repeat it makes in the same undo step. It replaces any kept repeat in the same direction
  whose rows and extent it overlaps, as its copies overwrote that one's; a repeat with no room for copies is not
  kept. Edit > Kept repeats… lists them (direction, kind, period, rows, the part and the copies in chart words) and
  forgets one as an undo step of its own, leaving its stitches. A crop moves kept repeats with the stitches, cuts
  their extent and rows to the new grid, and drops one whose part or rows leave it. A new View layer, Kept repeats
  (Ctrl+5), draws solid purple lines at the ends of each part repeated and dashed ones where the other copies meet.
- Routing: each kept repeat adds generators for the full-cross blocks wholly inside it (its extent and its rows):
  a clean repeat its translation, a flipped one the translation by twice its length (`+1`) and a mirror at every
  turning line (`-1`). They are named `repeat<n>_...`, come after the detected generators, and are left out where
  a detected one has the same geometry. They are used as detected ones are (amendment 4): a route is copied only to
  a block whose cells are exactly the image of another block's, and every copy is checked; across a mirror nothing
  is copied, the block is re-solved.
- `repeat_not_followed` (warning, one per kept repeat): every cell of the part repeated, stitched or empty, must
  look the same (a full cross of the same colour, or empty) wherever the repeat puts a copy of it on the grid and
  inside the repeat. If not, for example after a copy was edited, the warning counts the cells that differ and
  names the first; routes are still copied only where blocks match exactly. Ornaments are not compared, as the
  router never copies them.
- `symmetry_copy_skipped` (info): a block whose copied route would have moves of other integer costs, because the
  stitches around it differ (a step beside a stitched cell costs less than one between empty cells), is no longer
  an error that stops routing but is solved on its own. Found by the synthetic tests: a two-row zigzag of six or
  more crosses stopped routing with `symmetry_copy_invalid` before any repeat was kept, by a detected `(1, 1)`
  translation. Any other difference in a copy is still `symmetry_copy_invalid` (amendment 4). As a skipped copy can
  differ between the two plans of amendment 8, an alternative plan that copies other blocks than the default one is
  dropped; and a representative is worked from the ports it gets without symmetry only if they are ports of its
  own (sequencing without symmetry can fold an ornament into a block's route, which made routing stop).
- Repeating (amendment 12), found by the same tests: in a clean repeat every line where copies meet is the image
  of both the part's start and its end line, so a backstitch along only one of them went to the copies on one side
  only. Such backstitches now go on both lines of the part and on every line where copies meet; the dialog says
  so. A flipped repeat turns at its ends, so each keeps its own, in turn.
- No doubles: `tests/test_kept_repeats.py` routes synthetic patterns (clean and flipped repeats on grid lines and in
  cells' middles, across and down, one across then one down, a band of rows, half stitches and backstitches on a
  turning line, a border joined to other stitches, a copy edited afterwards) and a property test of random motifs
  repeated every way. Every route passes every invariant; each full cross is stitched exactly twice and each
  ornament once, and no front stitch is made twice, with and without the kept repeat; a repeat just made never
  warns. The back of an ordinary row of crosses walks each inner vertical line twice (out and back, the neat
  vertical bars of the Danish method); that is not a doubled stitch and is unchanged.
- Not done: copying ornaments or the travel between blocks along a kept repeat; repeat generators for blocks that
  reach outside the repeat.

### Amendment 14: milestone 7, the replay panel

Ruling (from the user, after the milestone): how the back is shown is an option for the user, as some people turn
the work over every few steps.

Implementation choices made for amendment 14 (to confirm):

- Headless: `stitchroute/replay.py` (`Replay`) works out what is done, where the needle is and where to jump, with
  no Qt; the panel and the canvas only show it. Position `p`, from 0 to the number of steps, means that the first
  `p` steps of `route.steps` are done; step `p`, counted from 1 as in the step table, is the current one. Position 0
  is before the first thread starts.
- The needle is where the current step left it: up on the front at a thread's start hole, and at the back after a
  front stitch (at its `p2`), after each unit of travel and where a thread ends. The canvas draws it as a dark dot
  on the front and a hollow ring at the back.
- The panel (View > Replay, Ctrl+R) docks below the canvas and is closed at start. Its buttons go to the start, back
  to the start of this colour or the one before, back to the start of this thread or the one before, one step back,
  play or pause, one step on, on to the next thread, on to the next colour change and to the end. A slider covers
  every position, with the position shown as `p / N`. A second row holds the options: the speed, from 1 to 500
  steps a second (default 10; the replay is drawn at most 50 times a second, so faster speeds take several steps a
  frame), the view (Front, Back, or Front and back) and the back (below). A sentence says what the current step
  does, naming cells by column and row from 1, as the chart numbers them, and holes as `(x, y)`, as the route JSON
  and the PDF do. Play at the end plays again from the start.
- "Jump to colour change" goes to the start of a thread in a new colour (flag `colour_change`) or of the first
  thread. Jumps by thread were added, as a thread break starts a thread but no colour. While the panel is open,
  choosing a thread in the route panel's list jumps to its start.
- The step table has the PDF step table's columns (Step, Stitch, Thread, Kind, Colour, From, To, Cost, Flags), which
  include those section 7 names. Rows are made as they are shown, so long routes open at once. Clicking a row, or
  moving to one with the keys, jumps to that step, and the current row follows the replay. A row's tool tip is its
  sentence.
- While the panel is open and the route is current, the canvas shows the replay in place of the route layers and
  does not edit. A left click jumps to the step nearest the point, within 0.35 of a cell: a front stitch in the
  front view, a unit of travel in the back view, the earlier on a tie. Left and Right step, and Home and End go to
  the start and the end; panning and zooming work as ever. To edit, close the panel. An edit, with the panel open
  or not, makes the route stale and the panel says so. Undoing the edit brings the replay back at the step it was
  left at, as closing and opening the panel does; a new route starts at the beginning.
- Drawing, after section 7's encoding: the chart lies under a fabric wash. In the front view, completed front
  stitches are solid in their colour and completed travel is dashed and translucent in the move colours. In the
  back view, travel is solid in the move colours (unit orthogonal green, diagonal red, long jump orange) and the
  front stitches are faint. Both views put a ring at each thread start (blue where the colour changes) and a red
  cross at a thread break, and draw the current step in cyan: an arrow on a stitch or a unit of travel, a ring at a
  thread start, a square at its end. The washed chart is drawn once for a view, so a step redraws only the route.
- The back (ruling): the panel's Back option shows it seen through from the front, every hole where the chart has
  it, or turned over left to right, or turned over top to bottom, as the work is turned. The first is the default
  (to confirm). The option turns the back view and the back of the split view; the front is never turned, nor the
  canvas when the panel is closed. Clicks and the pointer's cell follow the turned grid, while the step's sentence,
  the table and the status bar still name holes and cells as the chart numbers them. Turning keeps the hole in the
  middle of the view where it is. The split view shows the front on the left and the back on the right, with zoom
  and the hole in the middle kept in step both ways (with the back turned, its scroll runs the other way); the
  back only shows.
- Tests: `tests/test_replay.py` covers the replay headless (step counts, the needle, jumps, picking, the sentences,
  the table texts, two fixtures, the turns). `tests/test_gui_replay.py` drives the panel: opening it, stepping, the
  slider and the table, jumps, the route panel's threads, playing, pixels of the front and back views, the back
  turned either way (pixels, clicks, the middle kept, the split view in step), clicks that never edit, a stale route
  and its undo, and no route.
- Not done: exporting the replay (as frames or a video).

### Amendment 15: thread catalogues, conversions, favourites and colour matching

Ruling (from the user): import the colour data, numbers, names and RGB values, of DMC and Anchor flosses, and the
conversions between them; start with DMC, from https://lordlibidan.com/dmc-color-chart/. As a stitcher seldom has
more than 20 to 30 colours, up to 32 can be favourites, shown at the top of the list whether it is sorted by name
or by number. Anchor: the "Anchor Colour Chart" PDF the user gave, and Lord Libidan's conversion charts. If the
user dials in an RGB or HSV value, CIEDE2000 finds the nearest matching threads, shown as the first four.

Implementation choices made for amendment 15 (to confirm):

- `stitchroute/flosses.py`, headless and standard library only, reads a brand's catalogue, packaged as
  `stitchroute/data/<brand>.csv` with the columns `number,name,rgb` after `#` lines saying where it came from, and
  the conversion table `stitchroute/data/dmc-anchor.csv` (`dmc,anchor`). `tools/make_flosses.py` makes `dmc.csv`
  from the chart page saved as HTML: it reads each table row's swatch colour, number and name with the standard
  library's HTML parser; nothing on the page is run.
- DMC: the 501 flosses the page lists (read on 22 December 2026), with its "commonly used (unofficial) names" and
  their "(US only)" notes; 39 of the names, and one colour, are corrected (amendment 27). A note's pointer to
  further reading is dropped (868 is "Hazel Nut Brown (disputed)"). Blanc and White are both kept, with the same
  colour, as the page has them. Numbers are written as the page writes them (`Blanc`, `Ecru`, `1` to `35`, ...) and
  found in any letter case. Screen colours are approximate.
- Anchor: the 444 flosses of xstitchify.com's chart (5 pages). The pages are pictures, so numbers and names were
  read with Tesseract OCR, each number three ways, and every cell was then checked by eye against the page; colours
  are the mean of a disc at each swatch's centre. The chart's "Seagreenmed" (187), "Tawnyu Med Dk" (1050) and "Plum
  dk" (94) are written Sea Green Med, Tawny Med Dk and Plum Dk; 969 and 970 are both "Wineberry Med" and 1017 is
  "Antique" on the chart (amendment 27 corrects these, a third name and four colours). The swatch colours come from
  another maker than DMC's, so colours of the two brands compare only roughly (Anchor 403 Black is #2c2628, DMC 310
  Black #000000).
- Conversions: the 446 pairs of Lord Libidan's DMC to Anchor chart, one Anchor number for each DMC number; Blanc and
  603 have none, and newer DMC numbers (1 to 35 and others) are not on the chart. The charts are pictures: read with
  OCR, every row checked by eye (five misreadings corrected), and the Anchor to DMC chart has the same 446 pairs.
  Four pairs have colours far apart (CIEDE2000 over 40: 3818-926, 3866-936, 3857-95, 3859-923): with two more, they
  are pairs the chart shuffled among themselves. Amendment 27 corrects them and seven more, and adds Blanc and 603:
  448 pairs.
- Order: by number, in shade-card order, codes with letters first (B5200, Blanc, Ecru, White, alphabetically) and
  then plain numbers by value; or by name, alphabetically in any case, the number breaking ties. A search finds a
  floss whose number starts with the text or whose name contains it.
- Favourites: at most 32 of both brands together, listed first in the same order as the rest, with a star and in
  bold. A click on the star column, or the button under the list, makes the current floss a favourite or no
  longer one; with 32 already the button is disabled, and a click on a star says to take one off first. They
  belong to the stitcher, not to a project: they are kept in the user's settings (an INI file in the user's
  settings folder, key `flosses/favourites`, as `DMC 310` and `Anchor 403`), not in project files.
- Colour matching (`stitchroute/colour_match.py`): sRGB to CIELAB with the D65 white of sRGB itself (grey has
  a = b = 0), and CIEDE2000 with kL = kC = kH = 1, as in Sharma, Wu and Dalal (2005); their 34 test pairs are in
  the tests. A colour is given by typing it in the search box (`#bd1136` or `#b13`; `rgb(189, 17, 54)`, `189 17 54`
  or `189,17,54`; `hsv(345, 91%, 74%)` or `hsv 345 91 74`, hue in degrees and saturation and value in percent), or
  by setting it with the Colour button (whose dialog has RGB and HSV fields). The four flosses nearest to it, of
  those the search finds in the brand shown, come first (equal differences by number), each once; then the
  favourites; then the rest. They are in italics, with the difference in a ΔE column shown only then. A typed
  colour goes before a dialled one; the dialled one stays while the dialog is open. Editing a colour whose DMC
  code is no known thread starts with that colour's own RGB as the one to match.
- The list is in the Add colour and Edit colour dialogs, above the fields, with a DMC or Anchor switch and a column
  of the other brand's equivalents (nearest in colour first). Picking a floss sets the colour, and the name unless
  the colour has a name of its own: the name changes only while it is empty, or still the name of the floss
  picked before (when editing, of the colour's own DMC code). The project kept a DMC code only (amendment 16 adds
  an Anchor code): a DMC floss gives
  its number; an Anchor floss gives its DMC equivalent nearest in colour, or none if the chart has none. Typing a
  DMC code moves the list to it and changes nothing else. Opening the dialog changes no field.
- Tests: `tests/test_colour_match.py` (Sharma's pairs, CIELAB, typed colours), `tests/test_flosses.py` (order,
  search, errors, favourites, nearest, the packaged catalogues and conversions) and `tests/test_gui_flosses.py`
  (the list, stars, the limit, brands, typed and dialled colours, the dialogs). The conftest keeps GUI settings in
  a temporary folder.
- An Anchor code kept in the project, and shown in the PDF key, followed in amendment 16.

### Amendment 16: Anchor codes in the project

Ruling (from the user): a project keeps each colour's Anchor code beside its DMC code, and the PDF key shows both.
The catalogues stay DMC and Anchor only: Kreinik codes are not added, as Kreinik is far less known in the hobby
and makes only metallic threads, with no solid colours.

Implementation choices made for amendment 16 (to confirm):

- `Colour.anchor_code: str | None`, after `dmc_code`, with the same rule (1 to 16 characters, no surrounding
  spaces). Neither code is checked against the catalogues, so a thread newer than they are can still be kept.
- Project files: schema version 4 writes `anchor_code` after `dmc_code` in each colour (`null` when there is none);
  it may be omitted when loading. Versions 2 and 3 are still read and have no `anchor_code`: a version 3 colour
  with one is refused as an unknown key. Saving writes version 4. The seven fixtures were written again by their
  tools; only the version and `"anchor_code": null` changed in them.
- Colour dialog: an Anchor code field under the DMC code. Picking a floss sets its own brand's code to its number,
  and the other brand's code to its equivalent nearest in colour, or clears it if the conversion chart has none.
  Typing an Anchor code moves the list to that Anchor floss and changes nothing else, as typing a DMC code does.
  Editing a colour starts the list at its DMC thread, else at its Anchor thread, else with its own colour to match.
  A new project's first colour, Black, is DMC 310 and Anchor 403.
- Side panel: an Anchor column after DMC. PDF cover key: an Anchor column after DMC (`-` when there is none); the
  number columns move 4 to 8 mm to the right and the key still ends inside the margins.
- Tests: the model's checks, the schema 4 golden file and versions 2 and 3 read, the codes in the PDF key, the
  dialog's Anchor field and the panel column.

### Amendment 17: open repeats, routed as endless bands

Ruling (from the user): a pattern that repeats along a band, such as the chevron `..R / .R. / R.. / .R. / ..R`
repeated flipped from the middle of column 1 to the middle of column 3, is drawn no larger than its part. The
copies need no oversize canvas, which is a bother to read: they are shown in greyed fields, and the route is
optimised across the repeating idea, so that it can be continued for as long as wanted, with no overlaps and no
large jumps on the back. Such patterns are often frames or decorative bars, so they have end or corner pieces
that join seamlessly with the repeat between them.

Implementation choices made for amendment 17 (to confirm):

- Model: `Stretch(axis, kind, start, end, copies)`, an "open repeat", kept as `Project.stretches`. `start` and
  `end` bound the part in half cells as for a kept repeat (amendment 12): clean on grid lines, flipped also in the
  middle of a cell. `copies` (1 to 999, default 3) is how many times the part appears as drawn; a flipped repeat
  puts a mirrored copy between each two, so the part as drawn always comes last and the end piece after it joins
  as drawn. The part takes every row (column) of the grid. At most one open repeat in each direction: a frame
  has one each way. The stretched pattern must fit 2000 cells a side.
- Stretching (`stitchroute.stretch`): the canvas holds the part once; what comes after it moves on by the copies'
  length. Copies are made as the editor's repeats make theirs: each cell from the cell it repeats, ornaments by
  their midpoints, and with a clean repeat a line along one end of the part drawn along the other end too, where
  copies meet. Copied ornaments are named after what they copy (`o3.2`: copy 2 of `o3`). Across is stretched
  first, then down; a cell's place in one direction never depends on the other, so corners stay as drawn, bars
  stretch one way and whatever the part's rows and columns hold in the middle stretches both ways.
- Routing: each open repeat with two copies or more is a periodic band: across, every row; down, the columns
  outside the copies across, so each cell is in one band at most. Each colour's full crosses in a band are laid
  in lanes worked out once for one period of an endless band (`routing.periodic`), from a sample of the pattern
  with enough copies:
  - Every full cross is worked whole (under diagonal, one step, over diagonal) before the thread moves on, so a
    lane is an order of crosses with the corners they are entered and left at. The successors of one period's
    crosses are chosen by an exact assignment (Hungarian method); cycles that close on themselves within a copy
    are joined into the others (patching), then improved by local search (exchanges, three-node rotations, whole
    lanes worked the other way).
  - The cheapest lanes per cell of band are kept; then the best balanced: within each strip (a part of the band
    whose crosses can be joined), one lane more one way than the other at most, as lanes are joined out and back;
    round a frame, a strip with an odd number of lanes goes clockwise. A band is also solved over two periods, so
    a single row can go out on every other cross and back on the rest.
  - Each run of a lane inside the copies becomes a block routed in advance; its first cross may be entered at
    either under corner and its last left at either over corner. The end and corner pieces and the crosses left
    over at the ends of the copies are routed by the engine as usual, which joins them to the runs. A colour with
    lanes is also ordered lanes first (the lanes' joining order exact for up to 12 lanes, a join allowed by way of
    one end or corner piece), and its blocks may be moved in runs of up to 12; the cheapest order is kept.
  - A colour with lanes does not use symmetry copies (amendment 9), and lanes are used even where routing without
    them would cost a little less by the route settings. On the user's red and black band at 12 copies: 6 threads
    for any length and longest moves of 4 cells, against 37 threads without lanes; the back costs 2790 against
    2379, about 4% more with each new thread counted at `thread_break_cost`. The assignment's lower bound per
    period is below the cost without lanes, so a better solver would close the gap.
  - An info diagnostic `open_repeat_lanes` gives each colour's lanes, cost per period and crosses laid.
- Command line: `route` and `export-pdf` stretch a project with open repeats, as often as saved or as
  `--copies-across` and `--copies-down` say (the same for both commands, or the route does not fit). `validate`
  lists the open repeats.
- Cropping keeps an open repeat's part whole, blank cells in it included, and moves the open repeat with it.
- Fixture: `red_black_band`, the user's band: 7 rows, one period of 16 columns and its first column again, a
  flipped open repeat from the middle of column 6 to the middle of column 14, 3 copies (the picture's 48 columns
  and one more).
- Editor (from the user: the copies greyed, or diluted with white, so that it is plain they are repetitions of
  the one kind or the other and the rest of the strip needs no copies drawn): the canvas shows the pattern as it
  is stitched, with each open repeat's copies, as many as it keeps, diluted with white (a wash of white at 2/3)
  between the part and the end piece after it; solid lines mark the part's two ends and dashed lines where its
  copies meet (the Kept repeats layer). Rows and columns are counted as stitched; the status bar names the
  column and row a copy repeats.
  - The tools work on a copy as on the part it repeats, as a symmetry brush does: a cross, a fill or an ornament
    there changes the part and so every copy; an ornament in a mirrored copy lands mirrored in the part; the
    symmetry brush then works on the pattern as drawn. A rectangle or line being dragged previews every cell it
    will change.
  - Edit > Open repeat: which way, clean or flipped, the part's two ends (dragged along the pattern or typed, in
    half cells for a flipped part), and how often the part appears (1 to 999), with the stitched length. It opens
    on the open repeat kept that way; Keep and Forget are each one undo step. While it is open the canvas shows
    the pattern as drawn, with the part's ends marked. It and Edit > Repeat close each other.
  - The side panel's counts, the route, its warnings, the replay and the PDF and route exports are of the
    stitched pattern: routing in the background stretches a copy of the project with its bands.
- Every copy is shown, each diluted with white the same way (confirmed by the user: "Show all copies, but in the
  same way, diluted by white").
- Not yet: editing an open repeat's part by dragging its ends on the stitched view.
- Tests: the model's checks and schema 5 (versions 2 to 4 read), the stretched chevron, band, frame and their
  ornaments, the axis maps, cropping, bands solved at their floor (diamonds 14 a period, bars, zigzags, a row out
  and back), routes checked against every invariant and for doubles (the chevron at its floor with single steps,
  a frame border, the user's band), the fixture and the command line.

### Amendment 18: open repeats worked unit by unit

Ruling (from the user): the start and end points of the repeat's route, preferably one row apart, must be able to
join without overlapping a vertical stitch that is there either before or after the join.

Implementation choices made for amendment 18 (to confirm):

- Reading: a unit of the band, one period (or two, below), is worked the same way every time, from a start to an
  end, and each unit's end is joined to the next unit's start, so the band can go on unit by unit for as long as
  wanted. No back step of the join lies on another back step of the band: of the unit it ends, of the unit it
  starts, or of any other, the step inside a cross included. This is the default way to work an open repeat
  (confirmed by the user, knowing it costs more than out and back on two strands: "Keep unit by unit"): the route
  setting `open_repeats` is `unit_by_unit`, or `out_and_back` for amendment 17's lanes. It is stored in schema 5
  project files (`unit_by_unit` if omitted) and shown in the route panel as "Open repeats".
- Chains (`routing.chains`): for each colour and strip of a band (a part whose crosses moves can join), a ring of
  moves through one unit's crosses, each cross worked whole as with lanes, one turn of which reaches the same cross
  a unit on. Rings come from local search (a nearest-neighbour path improved by moving runs of up to three crosses
  either way round, reversing parts of it, and closing it where the join is cheapest), over several boundaries
  between units and, for a bar, both ways along it; round a frame a strip goes clockwise. Where amendment 17's
  lanes lay a strip as one lane going a way it may go, that lane is a ring too.
- The join: every move of a ring comes round once a unit, so any of them can be the one between units. The join
  taken is a move none of whose back steps lies on another back step of the band; of those, preferably one step
  across the band (one row off in a band along the rows), then the cheapest. Where there is none, the move whose
  travel can be found again keeping off every other back step, the corners at its ends chosen anew, at the least
  extra cost; only if none can be, the move doubling the fewest back steps, which the diagnostic counts. One cross
  a unit (a single row of period 1) makes every move a join, so two steps along the top, which would lie on the
  next unit's, give way to one diagonal step.
- Two periods: a band is also solved with units of two periods. Which lays the stitched copies best depends on how
  many whole units fit into them, so the colour is routed with each and the cheaper kept by the route settings
  (each thread break at `thread_break_cost`). The runs of whole units become blocks as lanes do (amendment 17);
  the end and corner pieces and the crosses left over at the ends of the copies are routed as usual.
- An info diagnostic `open_repeat_chains` gives each colour's chains, unit length, cost per unit, how many joins lie
  on no other back step, the back steps doubled in a unit and the crosses laid.
- Cost: two strands, like the chevron's upper and lower halves, are cheapest worked out along one and back along
  the other, which a unit cannot do: each unit takes both. Back cost unit by unit against out and back:
  - the user's band, 3 copies: 4 threads and 724 against 8 threads and 648;
  - 6 copies: 5 threads and 1385 against 6 and 1374;
  - 12 copies: 5 threads and 2801 against 6 and 2790;
  - the chevron, 3 copies: 1 thread and 50 against 1 and 37, the floor;
  - 12 copies: 2 threads and 195 against 1 and 163;
  - a frame border: 4 threads and 227 against 5 and 214.
  On the user's band black joins one step down, one row off. So can red: a fault (amendment 20) missed its join
  one row off, and with 3 and 6 copies the route keeps red's join along the row, which lays more whole units.
  Longest moves: 5 cells, in the end pieces, against 4.
- Not yet: other back steps of a unit may still lie on each other (the step inside a cross on a move to the next
  cross, say; 49 of a red unit's on the user's band), and back steps of different colours, or of the end pieces,
  on a chain's; they are counted, not avoided.
- Tests: joins on no other back step, worked out afresh from each chain's crosses, corners and moves over eleven
  units, on eight small bands with units of one and two periods and on the user's band; one row off where it can
  be; a join that gives way at a cost; chains clockwise round a frame; the setting kept in the project, read and
  checked; routes unit by unit and out and back for the chevron, a frame border and the user's band.

### Amendment 19: flipped open repeats worked stencil by stencil

Ruling (from the user): a flipped repeat such as the diamond band turns round, left and right, at the red cross in
the middle of a diamond, so its repeat stencil needs only half a unit: 5 cells wide, from half cell to half cell.
Route that stencil, and work each next one with the same route mirrored and worked backwards; the "pivot point"
cross on the mirror line gives an obvious start and end point, where other joins would be too far.

Implementation choices made for amendment 19 (to confirm):

- Reading: a stencil is the part of a flipped repeat between two neighbouring mirror lines, half a unit. For each
  colour and strip, a route goes through one stencil from one mirror line to the next, and the next stencil is
  worked with the same route mirrored and backwards. Mirroring swaps a cross's diagonals and working backwards swaps
  them back, so the under diagonal is still worked first, and every move costs what its mirror image does. The band
  turns round at every mirror line, and the stencil's route comes back every half unit (`routing.stencils`).
- Pivots: a cross on a mirror line is its own mirror image. The stencil's route may end on it and the turned one
  start from it, so it is stitched once, entered from one side and left to the other: that cross is the turn. Up to
  three crosses of the strip on each line are tried, those nearest the middle of the band first, and no pivot, the
  turn then being a move from the stencil's last cross to its mirror image across the line. Crosses on a line that
  are not pivots are stitched by the stencil as drawn and skipped by the one turned round, put where they cost
  least. The cheapest chain per unit is kept, one with a turn on another back step only if there is no other; on a
  tie, more pivots.
- Search: for each pair of pivots and, along a bar, each way, a nearest-neighbour path improved by the local search
  of unit chains, each move counting twice (once in each stencil) and each turn once. Of these chains, the six
  cheapest have any turn that lies on another back step found again keeping off every back step of the band, the
  corners of the crosses it goes through chosen anew (as a unit chain's join, amendment 18). Back steps are counted
  along the whole endless band, not only over the next few units.
- Setting (confirmed by the user: "Keep unit by unit the default, but keep stencil as a selectable option"): unit
  by unit, the default, also routes the colour with stencil chains for a flipped repeat and keeps the cheapest, as
  with units of one and two periods. A third value of `open_repeats`, `stencil_by_stencil` ("stencil by stencil" in
  the route panel), works a flipped repeat stencil by stencil wherever it can be, even where unit chains cost less,
  and a clean repeat unit by unit. It is stored as the other two are, with no new schema.
- An info diagnostic `open_repeat_stencils` gives each colour's chains, cost per unit, how many turns are on a cross
  on the mirror line, how many lie on no other back step, the back steps doubled and the crosses laid.
- The user's diamond band (9 rows; 6 columns drawn, from the middle of column 0 to the middle of column 5): red turns
  on the cross in the middle of the diamond, row 4 of 9, as the user expected. At the other mirror line red has
  three crosses, on rows 1, 4 and 7; turning on row 4 costs 88 every 10 cells against 80 on row 1, so it turns on
  row 1. Black has no cross in the middle row on either line, red having those: it turns on row 5 at the diamond's
  centre and with a move across the other line. Every 10 cells: red 80 against 84 for its cheapest unit chain, black
  122 against 117 (116 before its turns were found again to keep off other back steps).
- The height: a mirror line of a repeat across is a column, and any cross of the colour on it can be a pivot, on an
  odd height or an even one. On a band mirrored top to bottom too, an odd height puts the centre of both mirrors on
  the middle row; that cross is tried first. A turn without a pivot need not be far either: from a cross next to the
  mirror column, it is a move of two cells.
- Back cost and threads. The diamond band unit by unit (stencils and unit chains) against unit chains only, and
  stencil by stencil:
  - 2 copies: 322 and 2 threads against 292 and 4; stencil by stencil 322 and 2;
  - 3 copies: 481 and 5 against 491 and 5; 524 and 2;
  - 6 copies: 1046 and 6 against 1055 and 7; 1130 and 2;
  - 12 copies: 2171 and 9 against 2192 and 10; 2342 and 2. Longest moves: 3 cells stencil by stencil, against 5.
  The user's earlier band unit by unit now works black stencil by stencil, in one thread: 3 copies 716 and 2
  threads, against 724 and 4; 6 copies 1403 and 3, against 1385 and 5; 12 copies 2819 and 3, against 2801 and 5.
  Stencil by stencil: 765, 1521 and 3033, 3 threads each, longest moves 4 against 5. The chevron, 3 copies: 49,
  against 50.
- Not yet: other back steps of a period may lie on each other (45 of black's on the diamond band), and those of
  different colours or of the end pieces on a chain's; they are counted, not avoided. A thread is as long as the
  route makes it: there is no limit on a thread's length.
- Tests: on six flipped bands (the diamond band; the chevron; mirror lines on grid lines, with no cross on them; an
  even height; two colours, each with crosses on a mirror line; every cross on a mirror line), every cross of a unit
  laid once, the turned stencil the stencil mirrored and reversed, and no turn on another back step, worked out
  afresh from each chain's crosses, corners and moves over seventeen units, with the back steps doubled counted the
  same way; red turning on the middle of the diamond; the diamond band routed stencil by stencil with 2, 3 and 6
  copies, one thread of each colour; unit by unit taking stencils where they cost less; a clean repeat unit by unit
  when stencils are asked for; the setting kept in the project and in the route panel.

### Amendment 20: an audit, and faster routing

Ruling (from the user): "audit and optimise the code in the meantime". Three independent reviews read and fuzzed
the routing, the core and its files, the PDF and the editor; what they found that was wrong is put right here, each
with a test. Routing itself is faster, with every route the same as before.

Implementation choices made for amendment 20 (to confirm):

- Speed: the travel search works out each hole's step weights once a grid; the lane solver counts only the cycles
  a change touches, prices each change as it makes it and drops those dearer than the best so far; unit chains and
  the block order do less work a step. The routes of the eight fixtures and of 21 open-repeat cases, in all three
  ways, are byte for byte the same. CPU time on the user's earlier band and the diamond band: lanes 4.5 s to 1.3 s,
  unit chains 8.6 s to 2.0 s, stencils 1.4 s to 0.7 s; the folk panel 2.3 s to 1.3 s, the three bands 3.1 s to
  1.6 s. The test suite: 84 s to 64 s.
- Chart pages: the symbol key under the grid ran into the footer on a full page, and long names past the page's
  edge. A page now holds 58 x 76 cells, leaving three lines for the key; a name too long for a line is cut short
  with an ellipsis, and when the key does not fit, its last line counts what it leaves out ("and 3 more: see the
  colour key on page 1"), in palette order. The cover's colour key, the step table, page titles and the footer cut
  long names the same way. Wrapped report lines keep their leading spaces, so the threads table lines up past
  thread 9. The cover says when enlarged parts follow the route pages.
- Thread breaks in the PDF and the route panel are counted from the route's flags: a route file may leave its
  diagnostics out. With one `thread_break` diagnostic for each flagged thread, their messages are shown; otherwise
  "thread N starts after a thread break".
- Loading: `route_settings.open_repeats` is an unknown key before schema version 5 (amendment 18 says so);
  every key out of place for the file's version is reported at once, not only the first; nesting too deep for the
  JSON reader is a format error, not a crash; a project or colour name with a lone surrogate (`"\ud800"`), which
  cannot be saved as UTF-8, is refused; size and fabric count problems are reported at `$.width`, `$.height` and
  `$.fabric_count`, and a route setting the model objects to at its own key. A save, route or PDF that cannot be
  written leaves no temporary file behind.
- Colours typed by hand: `rgb` with percent or degrees (`rgb 255 100% 100%`) is not a colour, where it was read
  as 0-255.
- Crop: one that would make an open repeat's grid longer than 2000 cells with its copies is refused before
  anything changes (it was refused only after the dialog had deleted the solution); kept repeats that differ only
  outside the new grid become one, where the crop failed.
- Open repeats, a crash: a stencil whose only cross lies on a mirror line starts and ends on that cross, a pivot at
  both ends; the two were mixed up, and the stencil came out empty. Unit by unit tries stencils too, so the default
  setting crashed (on as little as one cross on a mirror line); now it routes.
- Open repeats, the join one row off (amendment 18): a unit's step is a whole period along the band, and the join
  was compared with one period across it, so only a period of 1 cell ever joined one row off. Where a unit joins
  costs the same in the band, but not in the route: it decides how many whole units fit into the copies and where
  the end pieces meet the chain. So each unit length now comes in two chains, joined one row off where that can be
  and joined at the cheapest move, and the colour is routed with both and keeps the cheaper, one row off on a tie.
  On the user's band at 3 copies, red joined one row off lays one whole unit, against two, and comes to 700 and 4
  threads against 716 and 2: the route keeps 716 and 2, as before.
- Open repeats, ways combined: a colour was routed with the first 4 combinations of each band's ways, so round a
  flipped frame (three ways a side) unit chains on every side were never tried, and a frame could cost more than
  amendment 18 made it. Now the combinations that lay every band the same kind of way come first (stencils on
  every band, every band's best unit chain, its next, and so on), and from the cheapest of them one band at a time
  takes each of its other ways while that lowers the cost; at most 16 combinations are routed. A green border of
  7 x 7 cells with red dots inside, flipped both ways (4 and 3 copies), unit by unit: 227 against 255, 3 threads
  each; a frame of red corners and black sides: black 58 against 81.
- Stencils: when the six cheapest chains, their turns found again, all still turn on another back step, the first
  chain further on that does not is kept (amendment 19 says a turn on another back step only if there is no
  other). Pivots are tried nearest the middle of the band, as amendment 19 says, not of the strip.
- Not yet: with `thread_break_cost` near 0 every cross is a thread of its own, and putting hundreds of threads in
  order is slow (a dense flipped frame: 1.3 s at the default 10, 28 s at 1, minutes at 0).
- Found sound, among others: CIEDE2000 against Sharma, Wu and Dalal's 34 pairs; route files read back byte for
  byte, with 14 kinds of damage refused; routes valid on about 5,000 generated projects (symmetric, noisy, with
  ornaments, with kept repeats, with extreme settings), the same across hash seeds and when shifted on the canvas;
  undo and redo over 600 random editing sessions; open repeats routed validly on about 1,000 random patterns in all
  three ways (bars and frames, both axes, mirror lines on and between grid lines, extreme settings), with every
  cross of a period laid once and the counts of doubled steps and turns worked out afresh.
- Tests: a stencil of one cross on a mirror line, in five patterns and three ways; red's join one row off on the
  user's band, both joins offered and the cheaper kept; unit chains tried round a flipped frame; a dearer chain
  kept to keep a turn off another back step.

### Amendment 21: mirror lanes

Ruling (from the user): "Yes, build mirror lanes", after an analysis of the user's runners found that ten of twelve
are the same upside down and that no way to route an open repeat used it: solve the top half of a colour as lanes,
then lay the bottom half as its mirror image worked backwards, the stencil trick turned 90 degrees; start with the
runners whose black forms two strands, one along the top and one along the bottom.

An open repeat's band whose colour is the same upside down (mirrored across the band's middle line, mirrored and
moved half a period along, a glide, or turned half round about a point on that line) can be worked in mirror lanes:
lanes worked out for one half, and the other half's lanes laid as their image. A reflection lays the other
diagonal on top, so its image is worked backwards, which lays the under diagonal first again, as stencils do
(amendment 19); a half turn keeps the diagonals and its image is worked as it is. Either way the image runs the
other way along the band: a lane out along the top comes back along the bottom, and each of its moves costs what
the move it is the image of costs.

Implementation choices made for amendment 21 (to confirm):

- Halves by pieces: a colour's crosses are split into pieces (crosses that touch, corners included). Of a piece and
  its image, the upper one (by its rows, then the first along) is in the upper half. A piece that is its own image
  is cut along the middle line: a cross on the line that is its own image is worked by the half that is solved and
  skipped by the image, which goes straight from the cross before it to the one after; under a glide, or off the
  centres of a half turn, the line's crosses come in pairs, one of each pair in each half. Cutting every colour
  along the middle line instead cut the small diamonds that sit across it on two of the user's runners in two, and
  cost more than the ways there were.
- Both halves solved: each half's lanes are worked out by themselves, and the cheaper half is laid with its image.
  The lane solver need not find equally good lanes for two halves that cost the same: on one runner it found 78 a
  period for the upper strand and 62 for the lower, and the lower laid twice makes 124, the floor.
- Where offered: unit by unit and out and back, as one more way a band can take, priced in the route with the
  others (amendment 20); not stencil by stencil where stencils are found. They are worked out only where some
  piece's image is another piece (a colour in one piece that is its own image can only be cut along its middle),
  and offered only where they cost less every period than each other way found for the band. Every route they made
  cheaper on the user's runners met both; without the second, routing a runner whose red never takes them took up
  to three times as long.
- Flips looked for: a mirror first, then a glide (an even period), then a half turn about each point along the
  middle line in a period; a side of a frame is not looked at.
- On the user's runners at 12 copies (moves, and 10 a thread), the colours that changed: black on one runner 1595
  to 1472 unit by unit and 1648 to 1472 out and back (124 every period, the floor, against 135); black on another
  2645 to 2637 and 2776 to 2637; red 1524 to 1412 unit by unit, and black on the same runner 1822 to 1784 out and
  back; black 1608 to 1594 and 1637 to 1594; black 1326 to 1321 unit by unit. Nothing else changed, and nothing
  became dearer. The user's diamond band unit by unit: black in two mirror lanes, 2 threads in all against 5 (3
  copies, 528 against 531) and 6 (6 copies, 1104 against 1106). The fixtures and the user's earlier band route as
  before.
- The user's runners in compact form: one runner's period of 16 is two halves
  mirrored, so it is drawn flipped from the middle of one column to the middle of the eighth after it (9 columns;
  it was 48, three periods with a kept repeat); another, turned half round but not mirrored, is a clean repeat of
  its 14 columns (it was 42); a third is drawn in its 6 columns flipped (it held three periods and stretched to 50
  columns at 3 copies). Each stretches into what was saved. One runner saved clean stays clean: its crosses are
  mirrored about the middle of two columns, but its zigzag lines about cell edges, and a diagonal on a mirror line
  through the middle of a column cannot be its own image.
- The user's levels as test fixtures (the user: "for later use, additional testing and reference, so, sure"): the
  twelve runners in compact form and twenty-one motifs, the twelve signs of the zodiac, three others and six
  florets, in `tests/fixtures/levels` with a table of what each is. Each routes validly, every stitch once, at no
  more than each colour cost when it was added (moves, and the break cost a thread); each runner is its part alone,
  with no shorter period and, if clean, no mirror line across the band (cells and lines together); the motifs
  mirrored left to right (three signs), top to bottom (one other) or all eight ways (the florets) are found so by
  the router, which solves again each block that a straight mirror or a quarter turn pairs and copies each that the
  half turn or a diagonal mirror pairs; black on runner 15 is laid at two a cross in mirror lanes.
- An info diagnostic `open_repeat_mirror_lanes` gives each colour's lanes, how one half is the other's image
  (mirror, glide or half turn), the cost every period against the least it could be, and the crosses laid.
- Not yet: where a colour has small closed pieces beside its strands, each is a lane of its own with a thread break
  every period (on one runner, six lanes in all, whose twelve ends at the end pieces eat most of what mirror lanes
  save every period); joining them to the strands might cost less.
- Tests: how a band is the same upside down (mirror, glide, half turn; neither; a side of a frame); two strands,
  mirrored and glided, laid at 2 a cross, every move one step, with each lane's image going back the other way;
  every cross laid once on 16 random bands of the three kinds, crosses on the middle line included; a colour in one
  piece given none; the route keeping mirror lanes where they cost less, unit by unit and out and back.

### Amendment 22: the floret brush

Ruling (from the user): floret symmetry, "eight eighths, with diagonal as well as vertical and horizontal mirror
image symmetries joined all together", to come after the signs of the zodiac; then, with the first floret among the
user's levels, "Build the floret brush".

- The symmetry brush (amendment 10) gains two choices, for square grids only as quarter turns are. Both diagonals:
  a stroke also lands mirrored across the two diagonals, corner to corner, and so turned half round (four images).
  Floret (all eight): mirrored left to right, top to bottom and across both diagonals, which makes the half and the
  quarter turns too, so that a stroke lands in each of the eight eighths. A cell on a mirror line is its own image
  across it: four images on a diagonal or the middle column or row, one at the centre.
- A diagonal mirror keeps `/` and `\` as they are, as the half turn does; the straight mirrors and the quarter turns
  turn one into the other. (Amendment 10 says that turns keep them; a quarter turn never has.)
- The canvas draws the brush's mirror lines, dashed, over the stitches and under the route: the middle column, the
  middle row and the diagonals, as the brush has them, so that a floret's eight eighths show. A brush that only
  turns shows a ring at the centre it turns about. None are drawn while an open repeat's copies are shown, as the
  brush works on the grid drawn and the grid shown is another; the brush still works there.
- The choices for square grids only are greyed out on any other grid, with the tooltip "Square grids only", and a
  grid that stops being square (a crop, its undo, another project) sets the brush back to off.
- The router needs nothing new: it finds all eight symmetries of a square (amendment 4), copies the blocks that the
  half turn and the diagonal mirrors pair, and solves again those that a straight mirror or a quarter turn pairs.
- Not yet: keeping a floret with the project, so that one eighth alone is drawn and the other seven shown diluted,
  as an open repeat's copies are (amendment 17); a brush about another centre.
- Tests: the eight images of a cell, a half stitch and a backstitch, and the four or one on the mirror lines; the
  brushes that need a square grid; the mirror lines; a pattern drawn with the floret brush routed validly and found
  mirrored all eight ways, with blocks copied; in the editor, the floret brush painting crosses and half stitches in
  all eight eighths, greyed out and set back to off on a grid that is not square, its mirror lines, the ring for
  quarter turns, and no lines over an open repeat's copies.

### Amendment 23: charts from pictures

Ruling (from the user): the next patterns, Hungarian ones called Gyergyói (after Gyergyószentmiklós, now Gheorgheni,
in Harghita County, Romania), come as pictures "at the rate of 1 pixel per 1 cross"; "add a GIF, BMP or PNG importer
to the code, if you do not wish to do it one by one".

- `stitchroute/pictures.py` reads GIF, PNG and BMP with the standard library alone, so the core still needs nothing
  installed. PNG: every colour type and bit depth, Adam7 interlacing, `tRNS` transparency; check sums are checked
  and the image data inflated no further than the picture needs; 16-bit samples keep their high byte. GIF: the first
  picture, with its local or the global colour table, interlacing and the transparent colour of a graphic control
  extension; the logical screen outside it is transparent. BMP: uncompressed, 1 to 32 bits, bit fields included,
  bottom up or top down; 32 bits are opaque without an alpha mask, or when alpha is 0 everywhere. A picture larger
  than 2000 pixels on a side is refused, as no grid is larger; anything else unreadable raises a `PictureError`
  saying what is wrong.
- `stitchroute/picture_import.py` makes the project. Each pixel is a cell. A pixel with alpha below 128 is
  transparent and stays empty. Besides those, the background is, by default (`auto`), nothing more if the picture
  has transparent pixels, else its lightest colour by CIE lightness (the paper); or a colour given, which the
  picture must have; or `none`. Every other pixel is a full cross.
- Each colour becomes a palette colour of the DMC thread nearest to it by CIEDE2000, made as the colour dialog makes
  one from a picked thread: the thread's name and an id from it, its colour and number, the Anchor equivalent
  nearest in colour, and the next free chart symbol. DMC 310 becomes the black a new project starts with
  (`FIRST_COLOUR`, moved from the dialogs to the core model). Colours go most crosses first (equal counts by RGB),
  and no two share a thread: a later one takes the nearest thread still free. A picture with more colours than there
  are chart symbols (12), such as a photograph or a chart scaled with smoothing, is refused rather than guessed at.
- The project is named after the picture's file unless a name is given, at 14 stitches per inch unless another count
  is given, with the default route settings. With `crop` the grid is cut down to the crosses; without, the picture's
  margins stay as empty cells.
- Command line: `import-picture PICTURE -o OUT [--name NAME] [--background auto|none|COLOUR] [--fabric-count N]
  [--crop]`; exit status 0 written, 1 a picture that cannot be read or made a project, 2 a file that cannot be read
  or written or a wrong command line. It prints the grid, the crosses and each colour's thread with its CIEDE2000
  difference from the picture's colour.
- Editor: File > Import picture… (Ctrl+I) starts a new, unsaved project from a picture, named after the file, as
  File > New does; the status bar says what was made, and Edit > Crop to pattern drops the margins.
- The user's first four Gyergyói pictures, imported with `--crop` as "gyergyoi 01" (160 x 41, 2506 black crosses),
  "gyergyoi 02" (142 x 82, 4856 crosses), "gyergyoi 03" (101 x 69, 2244 crosses) and "gyergyoi 04" (142 x 91, 4910
  black crosses), none with a symmetry the router finds (03 is mirrored but for the lattice in its two peacocks'
  tails, 04 nearly so), are kept among the user's levels (amendment 21), at the user's word, and held to the cost
  each had when it was added; the pictures themselves are not kept in the repository. Gyergyoi 02's one colour,
  #ff0063, more vivid than any thread, was given Anchor 28 at the user's word ("Anchor 28, instead, please"), the
  nearest Anchor thread, in place of the nearest DMC thread, 603; as the colour dialog does, its DMC equivalent,
  3832, is its DMC code. Gyergyoi 03's blue is the thread the importer chose, DMC 30, the nearest of either brand by
  far.
- One hundred and sixteen Ukrainian patterns from the book "Narodni vyshyvky" (Rusalka, Lviv, 1930), "Narodni
  vyshyvky 1" to "116", are kept among the user's levels too, at the user's word ("Now let's do the seven patterns
  from the chart"; "These are Ukrainian patterns, from this book"; "add all eight"; "Next page"): 1 to 7, 8 to 15,
  16 to 23, 24 to 33, 34 to 41, 42 to 51, 52 to 59, 60 to 68, the letters 69 to 92, the letters 93 to 103 with 104
  to 108, and 109 to 116 from eleven pages. The user's pictures were redrawn charts, about 9.5 pixels a cell over a
  grid, which the importer does not read, with the book's original scans for colours in doubt: each cell was read as
  black, red or empty (the thin lines across some empty cells are layout lines, "not black back stitches"; on the
  second to eighth charts, whose red is dark, red and black were told apart by hue), and each pattern written as a
  picture at one pixel a cross and imported with `--crop`. Black is DMC 310 and red DMC 321 ("The black is the usual
  310, so is the 321 Red"). Where the book and the redrawn chart differ in a cell, the user decides: a black centre
  in one of 25's hollow red squares is left blank ("I think that black center is a mistake, so go with PM's
  choice"). The patterns are numbered in each chart's order, top row first; the sixth page "isn't in a grid-like
  layout", so its patterns were framed and numbered on a drawing of the page, by where each starts, top edge first,
  and the user agreed ("The numbering is fine"); so too the eighth ("Again, first present a numbered ID for each of
  the patterns"; "Numbering is fine"), where "the original's red print is quite badly shifted". The ninth page is
  "(part of) a fancy alphabet", red only, drawn sideways: its letters are turned upright ("Rotate it 90 degrees
  clockwise, then show identification of the individual letters"), А to Ч, and numbered 69 to 92 in the page's order
  ("Letters are right"). The tenth holds "The rest of the alphabet", with "an extra letter", and five other
  patterns; it is turned the same way, whole ("Do the rotation as earlier"), its letters numbered 93 to 103 and the
  rest 104 to 108 by where each starts; one letter, 97, is not identified ("as of 97, I'm as clueless as you are").
  There the original, in register, was compared with the redrawn chart cell by cell, and where the two differ the
  user decided, at times by the repeat ("I think the redraw has one extra black cross inserted"; "106, all four are
  red"; "Because of repetition, (50,20) should be white. (54,7) should be red."). On the eleventh the user asked
  first that every odd place, "either in original or in transcript", be called out, and decided each: 116's redrawn
  lower rows are set as the book has them ("The transcribed 116 is faulty"), and most cells where the book and the
  redrawn chart break a repeat or a mirror are set as the repeat or the mirror has them ("bottom half star misses
  two black crosses at corners"; "3 mirrored to 11"; "B and as suggested"). Many patterns have strips beside their
  fields, some repeating with the field and some not: 10's clover leaves and butterfly "belong to the same pattern -
  even if the two have different periods", 33 and 52 rows ("The repeat is indeed 52 on the butterfly one"); 16 "has
  two non-aligned strips", tulips every 12 rows and diamonds every 10; of 25 and 30 "one has compatible periods, the
  other does not"; on the fifth page "pattern 1's two border strips, as well as pattern 5's square strip, have
  different periods than the main"; on the sixth, "some strips in synch with the main, others, not"; and on the
  seventh, "two of them with strips out of step", 55's and 56's. All are kept as drawn, since an open repeat takes
  every column, and open repeats for single strips are for later ("We will look at strip repeats later"). The tool
  that read the charts is not kept.
- One pattern from a book titled "Russian Rushnik", "Russian Rushnik 1", is kept among the user's levels too, at the
  user's word, named after the book (its patterns get names that "base file names on that"; "Red, add it"). The
  user's picture was a chart drawn 5 pixels a cell over a grid, with no scan of the book's page: each cell was read
  as black, red or empty, and the pattern written as a picture at one pixel a cross and imported with `--crop`,
  black DMC 310 and red DMC 321, as for Narodni vyshyvky. Its one odd place, an empty cell at (29, 12) whose mirror
  image and whose place in the lower half of its field are red, was called out first and is red, at the user's word.
  Its bands of rows repeat across at different lengths, a top band every 4 columns, its field and a band of diamonds
  every 30, so all of them every 60 ("That pesky little top row would make this a large length"); it is kept as
  drawn, since an open repeat takes every row, and open repeats for single bands are for later.
- Not yet: run-length compressed BMP; JPEG, whose smoothing makes many colours; pictures drawn several pixels a
  cross or with grid lines; half stitches and backstitches, which a picture of cells does not have.
- Tests: PNG of every filter, at 16 and 2 bits, in palette colours and grey with alpha, interlaced, and damaged; GIF
  with a transparent colour on a larger screen, interlaced, and damaged; BMP of every depth, both row orders, the
  old header, 16 and 32 bits with and without bit fields, and refused; when Pillow is installed, every mode it
  writes read as it reads them. The import: the app's black on an empty ground, threads most crosses first with
  symbols in order, two colours near one thread, the background rules, refusals, cropping, a picture file saved,
  loaded and routed, the command line, and File > Import picture in the editor.

### Amendment 24: the last stitch in the middle

Ruling (from the user): an option for the replay "to have the last stitch, regardless of the zoom, at the center of
the screen (or as near to it as possible, if near the borders), as the steps go. If not playing out a solution,
make/keep it draggable."

- The replay panel's options gain "Last stitch in the middle", off at first. While it is on, each change of position
  (playing, a step button, a jump, the slider, the step table, a click on the canvas) scrolls the canvas so that the
  middle of the step just done is in the middle of the view: a stitch on the front, a unit of travel at the back, or
  the hole where a thread starts or ends. Near the pattern's edges the view goes as far as it can, so the stitch is
  as near the middle as the edges allow. Before the first step nothing is followed. Turning it on, or pressing play,
  puts the view on the step at once; so does changing the view or the back's turn.
- A zoom (Ctrl+wheel, the zoom buttons, fit) keeps the stitch in the middle, and so does a change in the view's
  size; the wheel zooms about the stitch, not the pointer.
- While the replay plays, the view stays with the stitch: dragging, the wheel and the scroll bars (greyed out) do
  not move it; zooming still works. Paused, the view can be moved by hand as ever, and stays where it is put,
  through zooms and resizes, until the next change of position brings the stitch back to the middle.
- While replaying, with the option on or off, a plain left drag on the canvas pans, as the middle button and Space
  with the left button do; a left click without a drag still picks the step there, now when the button comes up (a
  press that moves less than the system's drag distance is a click). Neither moves the view while it stays with the
  stitch.
- In the side-by-side view each side puts the stitch in its own middle, as near as its own edges allow: a back
  turned over, or a side of another width, meets its edges at other holes. A zoom on either side takes the other
  along at that zoom, on the stitch. Moved by hand, the other side takes the hole in this side's middle, as before.
- The option is not kept between sessions, as the speed, the view and the back are not.
- Tests: on a grid larger than the view, the view not following when off; following each step, at a zoom about a
  corner, Ctrl+wheel and the zoom buttons; the top-left and bottom-right corners as far as the view goes; paused, a
  left drag that pans and picks no step, zoom and wheel moves kept until the next step, and a click that picks a
  step and goes to it; playing, scroll bars greyed out and no drag, middle drag or wheel moving the view, zooms and
  steps on the stitch, and the view free again when paused, when not followed and with the panel closed; the
  side-by-side view of sides of different widths with the back turned over, each side on the stitch as near as its
  edges allow, through zooms on either side, and a drag by hand followed by the other side.

### Amendment 25: mirror copies, near mirrors included

Ruling (from the user): "Do the near-mirror routing first", on the proposal to route the part of a nearly mirrored
pattern that matches once, use its mirror image on the other side and route only the crosses that differ on their
own, so that both halves are worked the same way, mirrored; whether that costs more or less thread was to be found
by trying.

- For each colour not laid by an open repeat, the upright line and the level line across which most of its crosses
  have their mirror image, in the same colour, are found (each cross of a pair counts, and a cross on the line, its
  own image; on a tie the line nearer the left or the top). A line is used if at least three quarters of the
  colour's crosses are mirrored across it.
- A full-cross block (a solid region, a chain or a single cross, 5.2 and 5.3) whose mirror image across the line is
  a whole block of the colour is paired with it, unless symmetry has fixed either block's route already (section 6,
  amendments 4 and 13). One block of the pair is worked as the colour sequenced without symmetry works it (amendment
  8); the other is worked as that route's mirror image, worked backwards: a mirror lays the other diagonal on top,
  and working backwards puts the under diagonal first again, as stencils and mirror lanes do (amendments 19 and 21).
  Each move of the copy is the image of a move of the original and must cost what it costs, or the pair is solved as
  usual; every copy is checked against all route invariants. A block on the line, its own image, and a block whose
  image is not a whole block (it differs by a cross or more) are solved as usual.
- The crosses that differ are not split off from the crosses around them: each part of a split block is entered and
  left at its own root, and laying every cross that matches its image so (tried) cost the user's Gyergyói patterns 2
  to 7% more thread than routing them without mirror copies.
- For each line there are three ways: every pair worked on the left (or top) and copied to the right (or bottom);
  the other way round; and only the pairs whose entry and exit without symmetry are already each other's mirror
  images. The colour is sequenced with each. Of the ways with which it costs no more than without mirror copies, the
  one that copies the most crosses is kept, the cheapest of those, then the first; if there is none, the route is as
  before.
- Where a way is kept, it replaces the rule of 6.1 that a component related only by a -1 generator is re-solved: the
  blocks it pairs are left out of `re_solved_blocks` and their `symmetry_resolved` notes go; the copies are listed
  in `copied_blocks`, and a `symmetry_mirror_copied` note for the colour names the line, how many crosses are
  mirrored across it, and each copy with the block it is copied from. Every copy keeps the global over-diagonal
  (acceptance test 8). A floret's straight mirrors pair blocks whose routes its turns have fixed already, and those
  are re-solved as before.
- On the user's patterns, gyergyoi 02 (70 blocks copied, 515 crosses), 03 (12, 225) and 04 (73, 574) are worked with
  mirror copies, each at no more cost than before (02 and 04 a little less), and so are the mirrored zodiac signs
  Gemini, Cancer and Libra, "Igy himezzunk 2", and Scorpio, mirrored but for its tail. Gyergyoi 01 is not: each of
  its ways cost 10 to 26 more. Routing the larger patterns takes about three times as long (gyergyoi 04 about 3 s).
- Tests: the line and the share it needs; the copy, hole by hole, its roles, the under diagonal first and its move
  costs; the three ways and the blocks each pairs; a near mirror routed with mirror copies, each copy the mirror
  image of its original worked backwards, at no more cost; each colour's own line; a dearer way not kept, an equal
  one kept, of those no dearer the one copying the most kept; blocks a translation copies not mirrored; the same
  route whatever the hash seed.

### Amendment 26: open repeats of single bands, cut where the length falls

Ruling (from the user): "the great change about multiple repeat lengths in the same pattern, composed of distinct
strips", asked for three takes at the code and the GUI; on Russian Rushnik 1, whose crowns repeat every 4 columns
over a field that repeats every 30, "That pesky little top row would make this a large length" (one open repeat
would need a period of 60); and of the photo of the towel: "it has the pattern at both ends of it". Of the takes,
the user chose the first ("Start per-band repeats"): each band its own part and period, all stretched to one length
and cut where that falls; where to cut (at either end, or centred, as the towel needs) was proposed with it.

Implementation choices made for amendment 26 (to confirm):

- Model: `Stretch` gains `band` (the first and last row, for an open repeat across, or column, down; `None`: every
  one, as before), `extent` (the room its copies fill, in half cells around the part; `None`: the part itself, its
  end pieces outside it, as before), `align` (`StretchAlign`: `start`, the default, as before; `centre`; `end`) and
  `length` (the stitched cells along the axis), given in place of `copies`, one of the two. `copies` still gives the
  length as before. A project may keep several open repeats of single bands one way; their bands do not overlap, all
  of them have a band, there is then no open repeat the other way (frames of bands are for later), and all stretch
  the pattern to one length, no shorter than the canvas and at most 2000 cells. `Project.checked_stretches` checks a
  set without keeping it.
- Stretching: the copies fill the room from its start to its end moved on by the cells added: the part's periodic
  extension (clean: every span; flipped: mirrored at each end), cut at the room's two ends. `start` keeps the part
  where it is drawn (the earlier behaviour, exactly, when the room is the part); `end` keeps the copies where they
  are drawn at the far end; `centre` places the copies' borders, one each period, as evenly as they go about the
  middle, so that the pieces cut off at the two ends are as long as each other, and a flipped repeat has a mirror
  line in the middle. Of the placings that do so, the drawn one is kept if it is one; else the one that cuts the
  fewest crosses at the two ends (a cross inside an end whose neighbour past it, in the copies carried on, is a
  cross too); then the one with the shorter piece at the start. The part shows where it lands; the canvas cells in
  the room but outside the part are not used. Ornaments go by their midpoints: those in the part to every copy,
  those in the room outside the part nowhere, those outside the room with their end piece.
- Each band stretches by itself, its cells and the lines whose midpoints lie in it (a line along the edge between
  two bands goes with the first); a row (column) in no band keeps its cells where they are drawn, the cells added
  after them empty.
- Routing: each band whose copies fill the part and one period more is a periodic band of its own rows (columns),
  solved, as in amendment 17, in a sample of that band alone stretched further with the copies where the pattern has
  them, so that each sample is exactly periodic. Travel in a sample counts the other bands' cells as empty; the
  lanes are laid in the whole pattern, and the rest is routed by the engine as usual.
- On Russian Rushnik 1, with the crowns (rows 1 to 8, flipped from the middle of column 2 to the middle of column 4)
  and the field (rows 9 to 75, flipped from the middle of column 1 to the middle of column 16) both filling the
  whole width, centred: at 31, 61 and 91 columns every row is mirrored about the middle and the crowns end whole, at
  the very edge (31, 91) or a gap from it (61), as the drawings the user saw. At 61 columns, 50 threads and a back
  cost of 4472, against 68 and 4484 without lanes; at 91, 70 and 6666 against 108 and 6545. Narodni vyshyvky 55
  repeated down, the stars in columns 1 to 31 every 14 rows and the rings beside them every 8: at 70 rows, 23
  threads against 49 without lanes, in about 17 s.
- File: schema version 6 adds the four keys, each written only where it is not the default, and `copies` or
  `length`; a project that uses none is written as version 5, so every file saved before stays byte for byte the
  same and earlier builds read it. Versions 2 to 6 are read; the new keys are refused in versions before 6.
- Command line: `route` and `export-pdf` take `--length-across` and `--length-down` (cells), the only way to resize
  open repeats of single bands (`--copies-*` is refused for them); `validate` lists each open repeat's band,
  alignment, length and room.
- Editor: Edit > Open repeat chooses which rows (columns) it covers (every one, or a band from one to another), what
  the copies fill (only the part, between its end pieces, or the whole width or height, end to end), where copies
  are cut (at the far end, centred, at the near end) and the size: times the part appears, or the stitched length in
  cells or in centimetres (on the project's fabric count, shown in the other unit too). It opens on the first open
  repeat that way and shows the one kept for the rows chosen; keeping a band replaces those it overlaps and
  stretches the other bands that way to its length, which it says; Forget forgets the one for those rows. While it
  is open, the part's ends are marked across its band, whose edges are dashed. The canvas washes each band's copies
  and marks its part (solid), the borders of its copies (dashed) and where a copy is cut (dotted); the tools work on
  a copy as on the part it repeats, band by band, and the symmetry brush's guides are hidden while anything is
  stretched.
- Cropping keeps a band's part and room whole and the cells its copies add, cuts its band to the rows (columns)
  left, and forgets an open repeat whose band is cropped away.
- Not yet: a frame with bands each way, a room other than the part or the whole width in the editor, and a centred
  placing that does not move as crosses are drawn at its ends (the tie it breaks is by the pattern).
- Tests: the model's checks and project rules; schema 6 and 5; the copies cut at either end or centred, and flipped
  copies centred about a mirror line at every odd length; the axis map both ways; bands side by side, a row in none,
  their lines; synthetic bands across and down routed in all three ways with every stitch once, the same route
  twice; Russian Rushnik 1 at three widths; Narodni vyshyvky 55; cropping; the session; the command line; the
  dialog.

### Amendment 27: the floss data checked against other lists

Ruling (from the user): "_really_ review these floss tint discrepancies, either where the name does not fit the
colour, or the conversion table messes it up"; of the fixes proposed after the review, "Apply all proposed".

Implementation choices made for amendment 27 (to confirm):

- Sources: four other published DMC lists (Beth-Allan/cross-stitch-tracker, Cross-Canvas-Art-Studio's
  floss_dmc.json, yomimono/stitchcraft and x4nemi/thread-index, the last with DMC's own names); two other DMC to
  Anchor charts (studio-koekoek.com's and casacenina.com's, as Lynal1000/Cross-stitch-picture-to-stitch has them,
  and the thread maker Circulo's, as talitahalboth/bordados-codados has it); two other Anchor lists
  (embroidery-space/embroiderly's palette and crosti.ru's table, as DimaopLinkin/beading-app has it). Each was read
  as data, nothing in it run. A list with the same values as ours (Sinewavesounds/claude-stitch) counts as ours, not
  as another.
- DMC names: 39 of the page's names differ in meaning from DMC's own, as at least three of the four lists give them
  (777: two), and many do not fit the colour (150 "Red – Bright" is Dusty Rose – Ultra Very Dark, 152 "Tawny – Dark"
  the light pink Shell Pink – Medium Light, 154 "Red – Very Dark" Grape – Very Dark, 644 "Beige Gray – Very Light"
  Beige Gray – Medium). They take DMC's names, written `Family – Shade` as the page writes the rest. Word order
  alone ("Bright Turquoise – Dark") and the page's notes ("(US only)", "(disputed)", Ecru's "/off-white") are kept.
- DMC colours: ours run darker than the other lists by a median of 4.6 in L*, a difference between sets of screen
  colours, which is kept. 3766 Peacock Blue – Light, as dark as 807 Peacock Blue on the page (L* 54 and 55), is
  #99cfd9 (L* 80), as three of the lists give it.
- `tools/make_flosses.py` applies these as `CORRECTIONS` after reading the page and notes them in the file's header,
  so the page read again gives the same file. A correction to a number not on the page, or one the page no longer
  needs, is an error.
- Conversions: six of Lord Libidan's pairs are shuffled among themselves (153-98, 829-914, 3818-926, 3857-95,
  3859-923 and 3866-936, colours 29 to 54 apart by CIEDE2000; sorted by Anchor number, the DMC column has slipped
  one row). They become 153-95, 829-906, 3818-923, 3857-936, 3859-914 and 3866-926, as the other charts give them (2
  to 11 apart). Six more take the Anchor number both other charts agree on, where ours is 10 or more apart and
  theirs at least 4 nearer, by the median over all three Anchor colour sets: 168-398, 318-399, 371-854, 372-853,
  436-1045 and 581-280. 3766 takes Circulo's 167, its colour corrected (the chart's 1074 is then 32 apart). Blanc-2
  (Circulo) and 603-62 (both) are added: 448 pairs. Of these, 389 are what one of the other charts gives too; the
  other 59 differ from both, ours the nearer in about half of them and theirs at most 5 nearer in the rest, and Lord
  Libidan's are kept.
- Anchor: both other lists give 970, "Wineberry Med" on the chart as 969 is, as Wineberry Med Dk; 1017, "Antique",
  as Antique Mauve Med; and 904, "Mocha Brown Dk" (a DMC name) between 903 Tawny Med and 905 Tawny Dk, as Tawny. The
  swatches of 1060 Teal Ul Lt and of 1070, 1072 and 1076, the jade family, print bluer than both lists (12 to 25
  apart) and take the mean of the two lists' colours; their DMC pairs come out 4 to 12 apart instead of 14 to 27.
  Most of the pairs still over 15 apart are teal, jade and turquoise, where the lists differ among themselves; they
  are kept. Names the chart writes otherwise than the lists, but in step with its own families (410 Ice Blue Dk and
  433 Ice Blue, Electric Blue in the lists; the Bisque family, Flesh in the lists), are kept: the chart is the newer
  source.
- Tests: the corrected names, colours and pairs; every `CORRECTIONS` entry in the packaged catalogue, and its two
  errors; 448 pairs, Blanc and 603 among them; no pair 28 or more apart.

### Amendment 28: regions and the selection, each routed on its own

Ruling (from the user), for an alphabet book: "the optimization/search needs to restrict itself to single letters.
Can we have something like that in the code and the GUI? Mark a (not necessarily rectangular) area - that works,
but I imagine a "selection brush" could also come handy in cases, and the solve command would restrict itself only
to that selection?" Of the design proposed (a selection, and regions kept with the project), "Build as proposed".

Implementation choices made for amendment 28 (to confirm):

- Model: a `Region` is a name (1 to 32 characters, no spaces at its ends, no control characters) and a set of cells,
  stitched or not. `Project.regions` keeps them in order; their names differ, every cell is on the grid and in one
  region at most. A project has regions or open repeats, not both, for now.
- Which stitches go with a region: a full cross or a half stitch with the region that holds its cell; a back stitch
  with a region that holds a cell on either side of it (cells off the grid count as in none). A back stitch between
  two regions goes with the first of them in order, and a `region_border_stitch` warning names both: moving a
  region's edge, or the regions' order, moves it. No choice is kept for a single stitch. Stitches in no region are
  "outside the regions".
- Routing: `route_project` routes a project with regions part by part: each region, in order, then the stitches in
  none, each as a pattern of its own on the project's grid (its stitches alone, with the kept repeats wholly inside
  it), so a thread never travels from one letter to another and each letter's own symmetry is found in it alone.
  The threads follow in that order and each names its region (`Thread.region`, `None` for the rest); diagnostics
  and the copied and re-solved blocks start with the part ("region 'A': ..."); a route by regions reports no band
  symmetry of its own. A project without regions routes as before, so no fixture's route changed. Routing each part
  on the whole grid, rather than cropped to its box, was tried against cropping with uneven empty margins: the same
  routes for 31 fixtures of 31 in the same time, and every place in a message is the project's own.
- A selection is routed the same way, as one part (`route_cells`): the crosses in its cells and the ornaments with a
  cell in it, its threads in no region.
- Splitting (`selection.split_regions`): one region for each shape, numbered line by line. Stitches no more than the
  gap apart (0 to 5 empty cells, counted as a king moves, so diagonal neighbours touch at 0) are one shape, and its
  region holds the cells they stitch and the empty cells they close in (an О's middle). A line is the shapes whose
  rows overlap one another; lines go top to bottom and the shapes in a line left to right. They are named 1, 2, 3
  and on, or with the names given. With a gap of 1, the dots of Ё and Й stay with their letters.
- File: project schema version 7 adds `regions`, each `{"name": ..., "rows": [[y, first x, last x], ...]}`, the
  cells as runs along rows, row by row, each as long as it goes; it is written only for a project with regions, so
  every other file is saved as before. Versions 2 to 7 are read. Route schema version 4 adds a thread's `region`,
  written only where one has it; versions 3 and 4 are read.
- Command line: `route` routes by regions; `route --region NAME` routes that region alone and checks the route
  against its stitches; `export-pdf --region NAME` charts the whole grid with only that region's stitches, for such
  a route; `split-regions project -o out [--gap N] [--names A,B,...]` writes the project split; `validate` lists the
  regions. An unknown region or a gap out of range exits 2. Found on the way: `route` routed a project without open
  repeats through a stretched copy, which dropped its kept repeats; it now routes the project as loaded.
- Editing: making a region of cells, adding cells to one, taking cells out of all, renaming, moving up or down, and
  deleting are each one undo step. Cells given to a region leave any other; a region left with no cells goes, which
  the status bar says. Cropping moves the regions with the grid and drops the cells cropped away and the regions
  left with none.
- Editor: four selection tools, Select rectangle (M), Select lasso (Q: the cells whose middles lie inside the outline
  drawn), Selection brush (B: a square of 1, 2, 3 or 5 cells, an even size reaching a cell further right and down)
  and Select shape (W: the shape at a click, by the shape gap). A press replaces the selection, Shift adds to it,
  Alt or the right button takes away; the brush adds unless it takes away. Esc clears it; Edit > Select all (Ctrl+A)
  and Select none (Ctrl+Shift+A). Selecting is no edit: no undo step, nothing saved, and the selection is cleared
  when the grid changes size or an open repeat is kept. It is drawn tinted blue with a dashed outline. The Regions
  layer (View, Ctrl+6) draws each region's outline and its name at its top left corner, the region chosen in the
  panel bolder, and the status bar names the region under the pointer.
- The Regions panel, under Colours, sets the selection brush's size and the shape gap, and lists the regions in the
  order they are routed, with their crosses and ornaments: New from selection (it offers the letter after the last
  one-letter name, else the smallest number not taken), Add selection, Take selection out, Split into regions (it
  asks the gap, and asks before replacing regions), Select its cells, Rename (or a double-click), Up, Down and
  Delete.
- The route panel's Route selection routes the selected cells alone. Its route is the current route like any other,
  replayed and exported to PDF (with only those stitches) and to JSON, and the status says it is the selection's;
  Compute needle solution routes the whole pattern again. A route by regions lists its threads by region, then by
  colour; a route page of the PDF names the thread's region ("Thread 1 of 14: region A, Baby Blue – Medium").
- Risunki 47 split with a gap of 1 (10 regions) routes in 14 threads with a back cost of 754, against 14 and 766
  routed whole; with a gap of 2 (7 regions), in 14 threads with a back cost of 762.
- Not yet: regions together with open repeats; a choice kept for a back stitch between two regions.
- Tests: the model's checks; schema 7 and the runs, and files without regions saved as before; cropping; the
  session's region steps with undo; each region routed as it is alone, the rest after them, a border stitch with
  its warning, the route file's version 4, a selection's route; the selection shapes (rectangle, brush, lasso, shape
  with its gap and closed-in cells, the line order, names); the command line; the selection tools, the regions
  panel, Route selection and the thread list by region in the editor.

### Amendment 29: faster routing on big charts

Ruling (from the user), after a picture chart of 131 x 87 cells in 69 colours was tried: "use that to look into the
possible optimisations, and how much rewriting it would need to actually execute that last pic", then, of the four
changes found that leave every route as it was, "Commit the speed-ups".

Implementation choices made for amendment 29 (to confirm):

- `Project.cells` keeps its sorted crosses until one is placed, repainted or removed; they were sorted afresh on
  every call, about a sixth of the routing time on a big chart.
- The translation search rules more out before it checks one in full: eight more anchor tokens each way, and the
  two-period rule on the eight tokens nearest the middle of the box, which also bounds the shifts no anchor
  constrains to about half the box. Each is a condition `TokenSet.translation_holds` checks anyway, so what is found
  is the same. On the picture chart tiled 3 x 3, the search checked 756,234 shifts in full; it now checks none.
- The block order's cost tables (2-opt, or-opt, moving threads) are filled from the holes each bounded search
  reaches; every other entry is a thread break, as it was priced before.
- `outline_precedence` returns at once for a colour with no straight ornament: nothing waits.
- Routes: all 267 fixture patterns, stretched as the tests stretch them, route byte for byte as before. Times, on a
  machine whose runs vary by about 15%: the picture chart's full crosses (with the palette limit lifted for the
  trial) 4.1 s to 2.1-2.4 s; tiled 2 x 2, 17.7 s to 10.1-11.0 s; tiled 3 x 3 (97,677 crosses), 68.8 s to
  25.9-29.1 s. The fixtures together, 210 s to 163-189 s; Russian Rushnik 3, 35.2 s to 24.2-28.7 s; Shaposhnikov 4,
  17.0 s to 9.2-10.9 s. The test suite's time did not change measurably (5 min 57 s before; 6 min 9 s and 6 min
  53 s after): its patterns are mostly small.
- Not yet: the block and thread orders are O(n^2) a step, and the ornament placer rebuilds its tables after each
  move; making those incremental, or 2-opt work from near neighbours only, could change routes.
- Tests: the kept crosses after placing, repainting and removing; a cost row priced entry by entry as before, some
  entries sharing a hole; a colour with no straight ornament waiting for nothing; the translation search against
  brute force on motifs laid on a lattice of two periods, cut to a window, with strays; a field with nothing
  repeated leaving no translation to check.

### Amendment 30: 78 chart symbols, simplest first

Rulings (from the user), after a chart with 25 symbols and a set of symbol fonts were studied for a palette past
twelve colours: "Route 1 sounds much better. You cannot copyright a, say, striped triangle or diagonally split
black-white square, that is too generic." (route 1: draw our own vector shapes, the fonts only a catalogue of ideas),
then, of the order: "make the ordering first in the order of how complex a sign is (from simpler to more complex,)
then within the group of the same simplicity, make their ordering so that the most visually distinct ones come after
each other. So that way, you make sure that the symbols are maximally distinct, and easy to look up (to a limit.) I
think visual distinctness can be measured with a vertical and horizontal Fourier transform, to a few terms. Or just do
your own approach."

Implementation choices made for amendment 30 (to confirm):

- 78 symbols (3.2), plain geometric shapes of our own drawing: the twelve, unchanged; solid shapes (disc, square,
  diamond, the four triangles, star, heart, a small dot); a dot, plus, cross or slash inside a circle, square,
  diamond or triangle; halves filled (left, top, either diagonal); three stripes across a square, circle, triangle or
  diamond; a shape inside a shape; strokes (slashes, bars, columns, hash, asterisk, chevrons, corner, tee, arch,
  hourglass, bow tie); eight arrows; two to five dots. No font is in the repository and no outline is copied from one.
- One geometry, `core/symbols.py`, drawn by the PDF (ReportLab paths) and the screen (Qt paths): each symbol a few
  figures, paths of lines and cubic curves in a box from -1 to 1, stroked with the symbol's line, filled, or both.
  The canvas, the palette's icons and the colour dialog now fill what is filled.
- Complexity is the number of pieces: separate strokes, outlines and patches (subpaths). 28 symbols have one piece,
  36 two, 8 three, 5 four, 1 five; fewer never come after more.
- Distinctness: each symbol drawn as the chart draws it (72 % of a 3 mm cell, a 0.18 mm line), 48 pixels a cell; its
  two-dimensional Fourier terms up to 6 each way (vertical and horizontal), so fine detail is blurred as the eye
  blurs it at chart size; the distance is that of the terms. A turned or mirrored copy counts as partly alike: the
  distance used is a fifth of the plain one plus four fifths of the least over the eight turns and mirrors, so the
  four solid triangles do not come one after another.
- The order: the first symbol is the one whose nearest neighbour is farthest; then, group by group, each next the one
  farthest from its nearest among all those placed. Ties go by name. `tools/symbol_order.py` computes it (plain
  Python, about 3 s) and prints the tuple; a test checks that the list is what it computes.
- Three drafted shapes were left out as too like others at chart size: a solid hexagon (like the disc), a circle in a
  square (like a square in a square) and a diamond with a bar (like the diamond). The nearest pair left is circle and
  hexagon (0.105), both of the twelve; the next, square with a dot and square with a plus (0.142).
- Files name their symbols, so every saved project loads as before; only the order in which new colours take symbols
  changed. A new project's first colour (black) takes the first symbol, the solid star; a picture is imported with up
  to 78 colours, in the new order.
- The palette limit is the list's length everywhere: the model, loading, picture import, the palette panel. The
  colour dialog shows each free symbol's shape beside its name.
- PDF: the cover keeps twelve rows of the colour key; the rest go on key pages straight after it, 40 colours a page,
  titled "Colour key: colours 13-52 of 78", and the cover says where ("Colours 13-78: pages 2-3", and in the
  contents). A chart page's key, when it runs out of lines, sends the reader to all of them ("see the colour key on
  pages 1-3"). With twelve colours or fewer the PDF is laid out as before.
- `core/symbol_glyphs.md`, at the user's word ("make yourself a descriptive memo of all the glyphs in the front
  provided (e.g. 'three vertical lines crossed by a horizontal one') so that in case of need, we can generate
  more. Save it whichever way in the src dir."): every glyph of the thirteen fonts, by glyph order, drawn alike
  counted once (2,173 of 2,722), described in words with its category and where it is (file and character code),
  under a summary of the families and how to make more. Words only: no outline is copied.
- Not yet: symbols drawn white on a dark colour's tile, as the studied chart does; symbols stay black on the tint.
- Tests: the list's length and the twelve kept; every symbol in its box and drawn; pieces never fewer later; the order
  as the tool computes it; the nearest pairs; the triangles apart; the screen filling a solid shape and not an
  outline; key pages in the plan and the PDF, every colour in the key once, the chart key's note; a picture with one
  colour more than the list refused.
