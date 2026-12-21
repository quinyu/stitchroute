# stitchroute

Deterministic needle routes ("needle solutions") for cross-stitch patterns.
`SPEC.md` is the product specification.

Milestone 1 contains the headless core: domain model, JSON project format
(schema 2), the route data model with compiled replay steps, route
invariants, deterministic tie-breaking, a `validate` command, and a view-only
PySide6 placeholder window. Routing, symmetry, PDF export and GUI replay come
in later milestones.

## Running

```bash
pip install -e '.[gui,test]'
pytest -q
python -m stitchroute.cli validate project.json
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
    route.py         Thread (ordered items), BacksideMove, CostBreakdown, NeedleStep, Route
    invariants.py    validate_route / check_route
    determinism.py   pick_best / ranked by (integer cost, canonical key); hole_key, port_key
    serialization.py JSON save/load, format "stitchroute.project", schema 2
    samples.py       demo pattern
  routing/         later: routing, travel costs, symmetry
  export/          later: PDF export
  gui/             PySide6 only: app.py, main_window.py, chart_view.py
  cli.py           python -m stitchroute.cli validate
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
