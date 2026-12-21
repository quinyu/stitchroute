"""Route invariants: what every route for a project must satisfy, whoever produced it.

:func:`validate_route` checks a route against a project and reports every
issue it finds, in route order:

* every front stitch spans exactly one step (front stitches never exceed one
  cell step: crosses are one cell, ornaments one step);
* every front stitch is a stitch the pattern requires, in the right colour,
  and no stitch is worked twice;
* in every full cross the under-diagonal precedes the over-diagonal. With
  :attr:`RouteSettings.over_diagonal` fixed for the whole project, this is
  what keeps the visible top leg the same in every cross;
* the needle never comes straight back up through the hole it just went down;
* with ``require_complete``, every required stitch is worked.

Backside quality (orthogonal versus diagonal moves, long jumps) is a cost for
the router, not an invariant, so it is not reported here.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .errors import RouteInvariantError
from .geometry import Segment, StepKind
from .model import ElementRole, Project, StitchElement
from .route import Route


class IssueCode(Enum):
    UNKNOWN_THREAD_COLOUR = "unknown-thread-colour"
    FRONT_STITCH_NOT_ONE_STEP = "front-stitch-not-one-step"
    STITCH_NOT_IN_PATTERN = "stitch-not-in-pattern"
    COLOUR_MISMATCH = "colour-mismatch"
    DUPLICATE_STITCH = "duplicate-stitch"
    OVER_BEFORE_UNDER = "over-before-under"
    BACKSIDE_SAME_HOLE = "backside-same-hole"
    MISSING_STITCH = "missing-stitch"


@dataclass(frozen=True, slots=True)
class RouteIssue:
    code: IssueCode
    message: str
    #: Index of the offending stitch in the route, or ``None`` for a missing stitch.
    stitch_index: int | None = None
    #: The full-cross cell concerned, if any.
    cross_cell: tuple[int, int] | None = None


def validate_route(
    project: Project, route: Route, *, require_complete: bool = True
) -> tuple[RouteIssue, ...]:
    """Every invariant the route breaks for ``project``; empty if it is valid.

    With ``require_complete=False`` a partial route (for example a prefix
    during replay) is accepted, but every stitch it does contain must still
    obey the rules: an over-diagonal whose under-diagonal has not been worked
    yet is reported whether or not the under-diagonal comes later.
    """
    settings = project.route_settings
    elements: dict[Segment, StitchElement] = {e.segment: e for e in project.stitch_elements()}
    worked: dict[Segment, int] = {}  # segment -> index of the stitch that worked it
    issues: list[RouteIssue] = []
    reported_threads: set[int] = set()

    for rs in route.stitches():
        stitch = rs.stitch
        if not project.has_colour(rs.colour_id) and rs.thread_index not in reported_threads:
            reported_threads.add(rs.thread_index)
            issues.append(
                RouteIssue(
                    IssueCode.UNKNOWN_THREAD_COLOUR,
                    f"thread {rs.thread_index} uses colour {rs.colour_id!r}, which is not in the palette",
                    rs.index,
                )
            )
        kind = stitch.kind
        if kind not in (StepKind.ORTHOGONAL, StepKind.DIAGONAL):
            issues.append(
                RouteIssue(
                    IssueCode.FRONT_STITCH_NOT_ONE_STEP,
                    f"stitch {rs.index} from {stitch.start} to {stitch.end} is {kind.value};"
                    " front stitches must span exactly one step",
                    rs.index,
                )
            )
            continue
        segment = Segment(stitch.start, stitch.end)
        element = elements.get(segment)
        if element is None:
            issues.append(
                RouteIssue(
                    IssueCode.STITCH_NOT_IN_PATTERN,
                    f"stitch {rs.index} covers {segment}, which the pattern does not contain",
                    rs.index,
                )
            )
            continue
        if element.colour_id != rs.colour_id:
            issues.append(
                RouteIssue(
                    IssueCode.COLOUR_MISMATCH,
                    f"stitch {rs.index} works {segment} in {rs.colour_id!r};"
                    f" the pattern has {element.colour_id!r}",
                    rs.index,
                    element.cross_cell,
                )
            )
        if segment in worked:
            issues.append(
                RouteIssue(
                    IssueCode.DUPLICATE_STITCH,
                    f"stitch {rs.index} works {segment} again (first worked by stitch {worked[segment]})",
                    rs.index,
                    element.cross_cell,
                )
            )
            continue
        worked[segment] = rs.index
        if element.role is ElementRole.OVER:
            x, y = element.cross_cell  # type: ignore[misc]  # OVER elements always have a cell
            under = settings.under_diagonal.segment(x, y)
            if under not in worked:
                over_glyph, under_glyph = settings.over_diagonal.glyph, settings.under_diagonal.glyph
                issues.append(
                    RouteIssue(
                        IssueCode.OVER_BEFORE_UNDER,
                        f"stitch {rs.index} works the over-diagonal {over_glyph} of cell ({x}, {y})"
                        f" before its under-diagonal {under_glyph}; that cross would show"
                        f" {under_glyph} on top, against the project-wide {over_glyph}",
                        rs.index,
                        (x, y),
                    )
                )

    for move in route.backside_moves():
        if move.kind is StepKind.SAME:
            issues.append(
                RouteIssue(
                    IssueCode.BACKSIDE_SAME_HOLE,
                    f"after stitch {move.after_index} the needle goes down and comes straight"
                    f" back up at {move.start}",
                    move.after_index + 1,
                )
            )

    if require_complete:
        for element in elements.values():
            if element.segment not in worked:
                what = (
                    f"{element.role.value}-diagonal of cell {element.cross_cell}"
                    if element.cross_cell is not None
                    else "ornament"
                )
                issues.append(
                    RouteIssue(
                        IssueCode.MISSING_STITCH,
                        f"the route never works {element.segment} ({what})",
                        None,
                        element.cross_cell,
                    )
                )

    issues.sort(key=_issue_order)
    return tuple(issues)


_CODE_ORDER = {code: i for i, code in enumerate(IssueCode)}


def _issue_order(issue: RouteIssue) -> tuple[int, int, int]:
    # Issues on stitches in route order, then missing stitches (already canonical).
    if issue.stitch_index is None:
        return (1, 0, 0)
    return (0, issue.stitch_index, _CODE_ORDER[issue.code])


def check_route(project: Project, route: Route, *, require_complete: bool = True) -> None:
    """Raise :class:`RouteInvariantError` if the route breaks any invariant."""
    issues = validate_route(project, route, require_complete=require_complete)
    if issues:
        raise RouteInvariantError(issues)
