# stitchroute

Deterministic needle routes ("needle solutions") for cross-stitch patterns.

Milestone 1 contains the headless core (domain model, JSON format, route
invariants, deterministic tie-breaking) and a view-only PySide6 placeholder
window. The router, symmetry engine, replay and PDF export are still to come.

## Running

```bash
pip install -e '.[gui,test]'
pytest -q
stitchroute            # or: python -m stitchroute [project.json]
```

The core has no dependencies. PySide6 is only needed for the GUI, and the GUI
smoke test is skipped when PySide6 is not installed.

## Layout

```
src/stitchroute/
  core/            headless: no GUI imports (a test enforces this)
    geometry.py      Point (hole), Segment, Diagonal, step classification
    model.py         Colour, Cell, Ornament, RouteSettings, Project, StitchElement
    route.py         Route, Thread, Stitch, BacksideMove, NeedleStep (data only)
    invariants.py    validate_route / check_route
    determinism.py   pick_best / ranked: (integer cost, canonical key) choices
    serialization.py JSON save/load, format "stitchroute.project" v1
    samples.py       demo pattern
  routing/         next milestone: the router
  symmetry/        later: repeat and mirror detection
  replay/          later: needle-step cursor
  export/          later: PDF chart and route
  gui/             PySide6 only: app.py, main_window.py, chart_view.py
tests/
```

## Conventions

* Cell `(x, y)`: `x` to the right, `y` downward (row 0 is the top row). Holes
  are integer grid corners; cell `(x, y)` spans holes `(x, y)`–`(x+1, y+1)`.
* Diagonals: `slash` `/` joins bottom left to top right; `backslash` `\`
  joins top left to bottom right.
* Canonical order is row-major (by `y`, then `x`). Every domain object has a
  `.key`.
* `RouteSettings.over_diagonal` is the only place the over/under orientation
  exists. Cells have no orientation, so a mixed pattern cannot be
  represented. The under-diagonal is always worked first.
* Ornaments are exactly one orthogonal step or one cell diagonal.
* Costs are integers. A choice between candidates is decided by
  `(cost, canonical key)`, and two different candidates with the same key are
  an error. Nothing uses randomness, `hash()` or set order (tests enforce this,
  including runs under different `PYTHONHASHSEED` values).

## Route invariants (`validate_route`)

| code | meaning |
| --- | --- |
| `front-stitch-not-one-step` | a front stitch is longer than one step, or has zero length |
| `stitch-not-in-pattern` | the stitch covers a segment the pattern does not contain |
| `colour-mismatch` / `unknown-thread-colour` | thread colour is wrong or not in the palette |
| `duplicate-stitch` | a segment is worked twice |
| `over-before-under` | a cross's over-diagonal comes before its under-diagonal (across threads too) |
| `backside-same-hole` | the needle goes down and comes straight back up through the same hole |
| `missing-stitch` | with `require_complete`, a required stitch is never worked |

Backside quality (orthogonal versus diagonal moves, long jumps) is a router cost,
not an invariant.
