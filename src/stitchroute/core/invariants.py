"""Route invariants: what every route for a project must satisfy, whoever produced it.

:func:`validate_route` checks a route against a project and reports every
issue it finds, in route order. Numbers refer to the invariants in SPEC.md
section 4.

* Thread structure: a thread is non-empty and its items alternate
  ``Segment, BacksideMove, ..., Segment``; each backside move starts where the
  previous segment ended and ends where the next one starts.
* (3) Every backside move has length >= 1, every travel step is one unit
  grid step, and the next segment never starts at the hole where the
  previous one ended.
* Costs: one integer cost >= 0 per unit travel step; a thread's cost
  breakdown totals its travel costs.
* (8) A thread uses one colour from the palette for all its segments.
* (4) Every front segment spans exactly one step.
* (1) Every segment matches a segment the pattern requires: colour, kind,
  cell, orientation, and for full crosses the under/over role given by the
  global ``over_diagonal``.
* (2) In every full cross the under-diagonal precedes the over-diagonal,
  across thread breaks too.
* (7) No segment is worked twice; with ``require_complete``, every required
  segment is worked.

Backside quality (diagonal moves, long jumps, thread breaks) is a routing
cost, not an invariant, so it is not reported here.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .errors import RouteInvariantError
from .geometry import HolePair, StepKind, is_unit_step, step_kind
from .model import Project, Segment, SegmentKind, SegmentRole
from .route import BacksideMove, Route


class IssueCode(Enum):
    EMPTY_THREAD = "empty-thread"
    THREAD_ENDPOINT_NOT_SEGMENT = "thread-endpoint-not-segment"
    ITEMS_NOT_ALTERNATING = "items-not-alternating"
    BACKSIDE_DISCONTINUOUS = "backside-discontinuous"
    BACKSIDE_ZERO_LENGTH = "backside-zero-length"
    BACKSIDE_NOT_UNIT_STEPS = "backside-not-unit-steps"
    BACKSIDE_SAME_HOLE = "backside-same-hole"
    BAD_STEP_COSTS = "bad-step-costs"
    COST_BREAKDOWN_MISMATCH = "cost-breakdown-mismatch"
    UNKNOWN_THREAD_COLOUR = "unknown-thread-colour"
    THREAD_COLOUR_MIXED = "thread-colour-mixed"
    FRONT_SEGMENT_NOT_ONE_STEP = "front-segment-not-one-step"
    SEGMENT_NOT_IN_PATTERN = "segment-not-in-pattern"
    COLOUR_MISMATCH = "colour-mismatch"
    GLOBAL_OVERLAP_VIOLATION = "global-overlap-violation"
    SEGMENT_MISMATCH = "segment-mismatch"
    DUPLICATE_SEGMENT = "duplicate-segment"
    OVER_BEFORE_UNDER = "over-before-under"
    MISSING_SEGMENT = "missing-segment"
    #: Reported by :func:`stitchroute.routing.compile.check_compiled`.
    STEPS_NOT_COMPILED = "steps-not-compiled"


@dataclass(frozen=True, slots=True)
class RouteIssue:
    code: IssueCode
    message: str
    #: Thread and item position of the problem; ``None`` for a missing segment.
    thread_index: int | None = None
    item_index: int | None = None
    #: The full-cross cell concerned, if any.
    cell: tuple[int, int] | None = None


_CODE_ORDER = {code: i for i, code in enumerate(IssueCode)}


def validate_route(
    project: Project, route: Route, *, require_complete: bool = True
) -> tuple[RouteIssue, ...]:
    """Every invariant the route breaks for ``project``; empty if it is valid.

    With ``require_complete=False`` a partial route (for example a prefix
    during replay) is accepted, but every segment it contains must still obey
    the rules: an over-diagonal whose under-diagonal has not been worked yet
    is reported whether or not the under-diagonal comes later.
    """
    issues: list[RouteIssue] = []
    for thread_index, thread in enumerate(route.threads):
        issues.extend(_thread_structure_issues(project, thread_index, thread))
    issues.extend(_segment_issues(project, route, require_complete))
    issues.sort(key=_issue_order)
    return tuple(issues)


def check_route(project: Project, route: Route, *, require_complete: bool = True) -> None:
    """Raise :class:`RouteInvariantError` if the route breaks any invariant."""
    issues = validate_route(project, route, require_complete=require_complete)
    if issues:
        raise RouteInvariantError(issues)


def _issue_order(issue: RouteIssue) -> tuple[int, int, int, int]:
    # Issues located in the route come first, in route order; then missing
    # segments, which are produced in canonical order (the sort is stable).
    if issue.thread_index is None:
        return (1, 0, 0, 0)
    item = -1 if issue.item_index is None else issue.item_index
    return (0, issue.thread_index, item, _CODE_ORDER[issue.code])


def _thread_structure_issues(project: Project, t: int, thread) -> list[RouteIssue]:
    issues: list[RouteIssue] = []

    def add(code: IssueCode, message: str, item: int | None = None, cell=None) -> None:
        issues.append(RouteIssue(code, f"thread {t}: {message}", t, item, cell))

    if not project.has_colour(thread.colour_id):
        add(IssueCode.UNKNOWN_THREAD_COLOUR, f"colour {thread.colour_id!r} is not in the palette")
    items = thread.items
    if not items:
        add(IssueCode.EMPTY_THREAD, "has no items")
        return issues
    if not isinstance(items[0], Segment):
        add(IssueCode.THREAD_ENDPOINT_NOT_SEGMENT, "starts with a backside move instead of a segment", 0)
    if len(items) > 1 and not isinstance(items[-1], Segment):
        add(IssueCode.THREAD_ENDPOINT_NOT_SEGMENT, "ends with a backside move instead of a segment", len(items) - 1)

    for i, (previous, current) in enumerate(zip(items, items[1:]), start=1):
        if isinstance(previous, Segment) == isinstance(current, Segment):
            what = "segments" if isinstance(current, Segment) else "backside moves"
            add(IssueCode.ITEMS_NOT_ALTERNATING, f"items {i - 1} and {i} are adjacent {what}", i)

    travel_total = 0
    for i, item in enumerate(items):
        if isinstance(item, Segment):
            if item.colour_id != thread.colour_id:
                add(
                    IssueCode.THREAD_COLOUR_MIXED,
                    f"item {i} is in {item.colour_id!r}, but the thread is {thread.colour_id!r}",
                    i,
                    item.cell,
                )
            continue
        travel_total += item.cost
        issues.extend(_move_issues(t, i, item, items))
    if thread.cost_breakdown.total != travel_total:
        add(
            IssueCode.COST_BREAKDOWN_MISMATCH,
            f"cost breakdown totals {thread.cost_breakdown.total}, but its travel costs sum to {travel_total}",
        )
    return issues


def _move_issues(t: int, i: int, move: BacksideMove, items) -> list[RouteIssue]:
    issues: list[RouteIssue] = []

    def add(code: IssueCode, message: str) -> None:
        issues.append(RouteIssue(code, f"thread {t}: item {i}: {message}", t, i))

    previous = items[i - 1] if i > 0 else None
    following = items[i + 1] if i + 1 < len(items) else None
    if isinstance(previous, Segment) and previous.p2 != move.p1:
        add(IssueCode.BACKSIDE_DISCONTINUOUS, f"starts at {move.p1}, but the needle went down at {previous.p2}")
    if isinstance(following, Segment) and following.p1 != move.p2:
        add(IssueCode.BACKSIDE_DISCONTINUOUS, f"ends at {move.p2}, but the next segment starts at {following.p1}")
    if move.length == 0:
        add(IssueCode.BACKSIDE_ZERO_LENGTH, f"travel from {move.p1} has zero length")
    else:
        bad = [f"{a}-{b}" for a, b in move.unit_steps if not is_unit_step(a, b)]
        if bad:
            add(IssueCode.BACKSIDE_NOT_UNIT_STEPS, f"travel steps {', '.join(bad)} are not unit grid steps")
        if move.p1 == move.p2:
            add(IssueCode.BACKSIDE_SAME_HOLE, f"the needle comes back up at {move.p2}, where it went down")
    if len(move.step_costs) != move.length or any(c < 0 for c in move.step_costs):
        add(
            IssueCode.BAD_STEP_COSTS,
            f"needs one non-negative cost per unit step ({move.length}), got {list(move.step_costs)}",
        )
    return issues


def _describe(segment: Segment) -> str:
    if segment.kind is SegmentKind.FULL_CROSS_DIAGONAL:
        return f"{segment.role.value}-diagonal of cell {segment.cell}"
    return "ornament"


def _segment_issues(project: Project, route: Route, require_complete: bool) -> list[RouteIssue]:
    settings = project.route_settings
    required: dict[HolePair, Segment] = {s.holes: s for s in project.segments()}
    worked: dict[HolePair, tuple[int, int]] = {}  # hole pair -> (thread, item) that worked it
    issues: list[RouteIssue] = []

    for t, thread in enumerate(route.threads):
        for i, segment in enumerate(thread.items):
            if not isinstance(segment, Segment):
                continue

            def add(code: IssueCode, message: str, cell=None, _t=t, _i=i) -> None:
                issues.append(RouteIssue(code, f"thread {_t}: item {_i}: {message}", _t, _i, cell))

            kind = step_kind(segment.p1, segment.p2)
            if kind not in (StepKind.ORTHOGONAL, StepKind.DIAGONAL):
                add(
                    IssueCode.FRONT_SEGMENT_NOT_ONE_STEP,
                    f"front segment {segment.p1} to {segment.p2} is {kind.value};"
                    " front segments must span exactly one step",
                )
                continue
            holes = segment.holes
            expected = required.get(holes)
            if expected is None:
                add(IssueCode.SEGMENT_NOT_IN_PATTERN, f"{holes} is not a segment of the pattern")
                continue
            if segment.colour_id != expected.colour_id:
                add(
                    IssueCode.COLOUR_MISMATCH,
                    f"{holes} is worked in {segment.colour_id!r}; the pattern has {expected.colour_id!r}",
                    expected.cell,
                )
            if expected.kind is SegmentKind.FULL_CROSS_DIAGONAL and segment.role != expected.role:
                add(
                    IssueCode.GLOBAL_OVERLAP_VIOLATION,
                    f"{holes} is the {expected.role.value}-diagonal ({expected.orientation.glyph}) of cell"
                    f" {expected.cell} under the project-wide over-diagonal {settings.over_diagonal.glyph},"
                    f" but the route marks it {segment.role.value}",
                    expected.cell,
                )
            wrong = [
                name
                for name in ("kind", "cell", "orientation")
                if getattr(segment, name) != getattr(expected, name)
            ]
            if expected.kind is SegmentKind.ORNAMENT and segment.role is not SegmentRole.ORNAMENT:
                wrong.append("role")
            if wrong:
                add(
                    IssueCode.SEGMENT_MISMATCH,
                    f"{holes} differs from the pattern's {_describe(expected)} in {', '.join(wrong)}",
                    expected.cell,
                )
            if holes in worked:
                ft, fi = worked[holes]
                add(
                    IssueCode.DUPLICATE_SEGMENT,
                    f"{holes} is worked again (first in thread {ft}, item {fi})",
                    expected.cell,
                )
                continue
            worked[holes] = (t, i)
            if expected.role is SegmentRole.OVER:
                x, y = expected.cell  # type: ignore[misc]  # over-diagonals always have a cell
                under = settings.under_diagonal.hole_pair(x, y)
                if under not in worked:
                    over_glyph, under_glyph = settings.over_diagonal.glyph, settings.under_diagonal.glyph
                    add(
                        IssueCode.OVER_BEFORE_UNDER,
                        f"the over-diagonal {over_glyph} of cell ({x}, {y}) comes before its"
                        f" under-diagonal {under_glyph}; that cross would show {under_glyph} on top,"
                        f" against the project-wide {over_glyph}",
                        (x, y),
                    )

    if require_complete:
        for holes, segment in required.items():
            if holes not in worked:
                issues.append(
                    RouteIssue(
                        IssueCode.MISSING_SEGMENT,
                        f"the route never works {holes} ({_describe(segment)})",
                        None,
                        None,
                        segment.cell,
                    )
                )
    return issues


__all__ = ["IssueCode", "RouteIssue", "check_route", "validate_route"]
