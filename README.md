# stitchroute

Deterministic needle routes ("needle solutions") for cross-stitch patterns.
`SPEC.md` is the product specification.

Milestone 1 contains the headless core: domain model, JSON project format
(schema 2), the route data model, route invariants, deterministic
tie-breaking, a `validate` command, and a view-only PySide6 placeholder
window.

Milestone 2 adds the single-colour routing engine and the `route` command.
4-connected regions are stitched perfectly by Lemma 3 of Biedl, Horton and
López-Ortiz, "Cross-Stitching Using Little Thread" (CCCG 2005): every backside
move inside a region is one orthogonal step. Straight chains of separate
cells (diagonal, or with a one-cell gap) are stitched one cross at a time by
Lemma 2. Blocks are ordered by nearest neighbour and 2-opt on integer travel
costs, and ornaments are routed after the full crosses.

Milestone 3 routes every colour: each colour independently with the
single-colour engine, the colour groups stitched in palette order, each
thread in one colour. The route reports its colours, colour changes and
their total cost. Symmetry, PDF export and GUI replay come in later
milestones.

## Running

```bash
pip install -e '.[gui,test]'
pytest -q
python -m stitchroute.cli validate project.json
python -m stitchroute.cli route project.json -o route.json
stitchroute            # or: python -m stitchroute [project.json]
```

The core has no dependencies. PySide6 is only needed for the GUI; the GUI
smoke test is skipped when PySide6 is not installed. Hypothesis runs
derandomised (`tests/conftest.py`), so the suite has no random examples.

## Layout

```
src/stitchroute/
  core/            headless: no GUI imports (a test enforces this)
    geometry.py      Hole, HolePair, Corner, Diagonal, step classification
    model.py         Colour, Cell, Ornament, RouteSettings, Segment, SymmetryInfo, Project
    route.py         Thread (ordered items), BacksideMove, CostBreakdown, NeedleStep, Route, Diagnostic
    invariants.py    validate_route / check_route
    determinism.py   pick_best / ranked by (integer cost, canonical key); hole_key, port_key
    serialization.py JSON save/load, format "stitchroute.project", schema 2;
                     route JSON, format "stitchroute.route", schema 1
    samples.py       demo pattern
  routing/         single-colour routing (milestone 2)
    segments.py      front segments of a colour
    perfect.py       Lemma 3 (regions) and Lemma 2 (chains), checked move by move
    travel.py        integer Dijkstra on the hole grid, cost breakdowns
    blocks.py        blocks and their ports, nearest neighbour, 2-opt, threads
    compile.py       NeedleStep compilation, check_compiled
    engine.py        route_project (all colours, palette order), route_colour
  export/          later: PDF export
  gui/             PySide6 only: app.py, main_window.py, chart_view.py
  cli.py           python -m stitchroute.cli validate | route
tests/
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

## Routing (milestones 2 and 3)

* A cell is non-blank iff it has a full cross or a diagonal ornament; an
  orthogonal ornament lies on an edge. While full crosses are routed, the
  non-blank cells are the full crosses of all colours and ornaments are
  ignored, so ornaments cannot change any full-cross route. Ornaments are
  routed with the full crosses and diagonal ornaments of all colours as
  non-blank. Both sets are fixed before routing starts.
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
  errors. Warnings go to stderr.
