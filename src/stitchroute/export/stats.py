"""Route statistics for the PDF: stitch counts, thread lengths, move classes and the symmetry summary.

Headless and deterministic; nothing here draws. Lengths are geometric: a
front diagonal or a diagonal backside step is ``sqrt(2)`` cell widths, an
orthogonal one is one cell width, and a cell is ``25.4 / fabric_count`` mm.
They are kept exact as ``orthogonal + diagonal * sqrt(2)`` unit counts and
only turned into millimetres at the end. Tails for starting and ending a
thread are not included.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from stitchroute.core.geometry import StepKind, step_kind
from stitchroute.core.model import Generator, GeneratorKind, Project, Segment, SegmentKind
from stitchroute.core.route import BacksideMove, CostBreakdown, Route, RouteSymmetry, Severity, StepFlag, Thread

MM_PER_INCH = 25.4


@dataclass(frozen=True, slots=True)
class Length:
    """A path length in cell widths: ``orthogonal + diagonal * sqrt(2)``."""

    orthogonal: int = 0
    diagonal: int = 0

    def __add__(self, other: Length) -> Length:
        return Length(self.orthogonal + other.orthogonal, self.diagonal + other.diagonal)

    def mm(self, fabric_count: int) -> float:
        return (self.orthogonal + self.diagonal * math.sqrt(2)) * MM_PER_INCH / fabric_count

    def metres(self, fabric_count: int) -> float:
        return self.mm(fabric_count) / 1000


@dataclass(frozen=True, slots=True)
class MoveCounts:
    """Backside moves by class: one orthogonal step, one diagonal step, or longer (a long jump)."""

    orthogonal: int = 0
    diagonal: int = 0
    long_jump: int = 0

    def __add__(self, other: MoveCounts) -> MoveCounts:
        return MoveCounts(
            self.orthogonal + other.orthogonal, self.diagonal + other.diagonal, self.long_jump + other.long_jump
        )

    @property
    def total(self) -> int:
        return self.orthogonal + self.diagonal + self.long_jump


def move_class(move: BacksideMove) -> str:
    """``"orthogonal"``, ``"diagonal"`` or ``"long_jump"`` (any move of more than one unit step)."""
    if move.length > 1:
        return "long_jump"
    return "diagonal" if move.diagonal else "orthogonal"


def segment_length(segment: Segment) -> Length:
    return Length(0, 1) if step_kind(segment.p1, segment.p2) is StepKind.DIAGONAL else Length(1, 0)


def move_length(move: BacksideMove) -> Length:
    diagonal = sum(step_kind(a, b) is StepKind.DIAGONAL for a, b in move.unit_steps)
    return Length(move.length - diagonal, diagonal)


@dataclass(frozen=True, slots=True)
class ThreadStats:
    number: int  # 1-based, in working order
    colour_id: str
    #: How the thread starts: ``"first"``, ``"thread_break"`` (same colour as the previous) or ``"colour_change"``.
    start: str
    full_cross_segments: int
    ornaments: int
    travel_steps: int
    moves: MoveCounts
    cost: CostBreakdown
    front: Length
    back: Length
    first_step: int  # 1-based numbers of the thread's first and last needle steps
    last_step: int
    first_stitch: int  # the thread's first and last front stitches, counted over the whole route (stitch_numbers)
    last_stitch: int

    @property
    def length(self) -> Length:
        return self.front + self.back


@dataclass(frozen=True, slots=True)
class ColourStats:
    colour_id: str
    full_crosses: int
    ornaments: int
    threads: int
    length: Length


@dataclass(frozen=True, slots=True)
class RouteStats:
    colours: tuple[ColourStats, ...]  # every palette colour, in palette order
    threads: tuple[ThreadStats, ...]
    moves: MoveCounts
    #: One line per thread that starts with a thread break (flagged on its first step): the router's
    #: ``thread_break`` messages if there is one for each, else a line naming the thread.
    thread_breaks: tuple[str, ...]
    warnings: tuple[str, ...]  # "[code] message" of every warning

    @property
    def length(self) -> Length:
        return sum((c.length for c in self.colours), Length())


def thread_step_ranges(route: Route) -> list[tuple[int, int]]:
    """The 1-based numbers of each thread's first and last needle step (thread start to thread end)."""
    ranges: list[tuple[int, int]] = []
    first = None
    for number, step in enumerate(route.steps, start=1):
        if step.kind.value == "thread_start":
            first = number
        elif step.kind.value == "thread_end" and first is not None:
            ranges.append((first, number))
            first = None
    return ranges


def stitch_numbers(route: Route) -> dict[int, int]:
    """Step number to front-stitch number: the route's front stitches counted 1, 2, 3, ... in working order.

    Both are 1-based. Travel steps and thread starts and ends have no stitch number.
    """
    numbers: dict[int, int] = {}
    for step_number, step in enumerate(route.steps, start=1):
        if step.kind.value == "front_stitch":
            numbers[step_number] = len(numbers) + 1
    return numbers


def thread_stitch_numbers(route: Route) -> dict[int, int]:
    """Step number to the front stitch's number within its thread: each thread counts 1, 2, 3, ... again.

    These are the numbers on the route drawings and in the step table.
    """
    numbers: dict[int, int] = {}
    count = 0
    for step_number, step in enumerate(route.steps, start=1):
        if step.kind.value == "thread_start":
            count = 0
        elif step.kind.value == "front_stitch":
            count += 1
            numbers[step_number] = count
    return numbers


def _thread_start(route: Route, first_step: int) -> str:
    flags = route.steps[first_step - 1].flags
    if StepFlag.THREAD_BREAK in flags:
        return "thread_break"
    if StepFlag.COLOUR_CHANGE in flags:
        return "colour_change"
    return "first"


def thread_stats(
    route: Route, index: int, thread: Thread, steps: tuple[int, int], stitches: dict[int, int]
) -> ThreadStats:
    segments = thread.segments
    moves = thread.backside_moves
    counts = MoveCounts(
        sum(move_class(m) == "orthogonal" for m in moves),
        sum(move_class(m) == "diagonal" for m in moves),
        sum(move_class(m) == "long_jump" for m in moves),
    )
    return ThreadStats(
        number=index + 1,
        colour_id=thread.colour_id,
        start=_thread_start(route, steps[0]),
        full_cross_segments=sum(s.kind is SegmentKind.FULL_CROSS_DIAGONAL for s in segments),
        ornaments=sum(s.kind is SegmentKind.ORNAMENT for s in segments),
        travel_steps=sum(m.length for m in moves),
        moves=counts,
        cost=thread.cost_breakdown,
        front=sum((segment_length(s) for s in segments), Length()),
        back=sum((move_length(m) for m in moves), Length()),
        first_step=steps[0],
        last_step=steps[1],
        first_stitch=min(stitches[n] for n in range(steps[0], steps[1] + 1) if n in stitches),
        last_stitch=max(stitches[n] for n in range(steps[0], steps[1] + 1) if n in stitches),
    )


def route_stats(project: Project, route: Route) -> RouteStats:
    ranges = thread_step_ranges(route)
    stitches = stitch_numbers(route)
    threads = tuple(thread_stats(route, i, t, ranges[i], stitches) for i, t in enumerate(route.threads))
    colours = []
    for colour in project.colours:
        mine = [t for t in threads if t.colour_id == colour.id]
        colours.append(
            ColourStats(
                colour_id=colour.id,
                full_crosses=sum(cell.colour_id == colour.id for cell in project.cells),
                ornaments=sum(o.colour_id == colour.id for o in project.ornaments),
                threads=len(mine),
                length=sum((t.length for t in mine), Length()),
            )
        )
    breaks = [t for t in threads if t.start == "thread_break"]
    messages = [d.message for d in route.diagnostics if d.code == "thread_break"]
    if len(messages) != len(breaks):  # diagnostics are free data in a route file: count the flags
        messages = [f"thread {t.number} starts after a thread break" for t in breaks]
    return RouteStats(
        colours=tuple(colours),
        threads=threads,
        moves=sum((t.moves for t in threads), MoveCounts()),
        thread_breaks=tuple(messages),
        warnings=tuple(f"[{d.code}] {d.message}" for d in route.diagnostics if d.severity is Severity.WARNING),
    )


# -- symmetry ----------------------------------------------------------------------


def _number(value: Fraction) -> str:
    if value.denominator == 1:
        return str(value.numerator)
    return f"{float(value):g}"


def describe_generator(generator: Generator) -> str:
    """A generator in words, with its axis, centre or vector in grid-line coordinates."""
    kind = generator.kind
    if kind is GeneratorKind.TRANSLATE:
        tx, ty = generator.vector
        text = f"period ({tx}, {ty})"
    else:
        a, b, c = generator.axis
        if kind in (GeneratorKind.ROT90, GeneratorKind.ROT180, GeneratorKind.ROT270):
            angle = {GeneratorKind.ROT90: "quarter turn", GeneratorKind.ROT180: "half turn", GeneratorKind.ROT270: "three-quarter turn"}[kind]
            text = f"{angle} about ({_number(Fraction(a, c))}, {_number(Fraction(b, c))})"
        elif kind is GeneratorKind.MIRROR_V:
            text = f"mirror at x = {_number(Fraction(c, a))}"
        elif kind is GeneratorKind.MIRROR_H:
            text = f"mirror at y = {_number(Fraction(c, b))}"
        elif kind is GeneratorKind.MIRROR_DIAG_BS:
            text = f"diagonal mirror x - y = {_number(Fraction(c, a))}"
        else:
            text = f"diagonal mirror x + y = {_number(Fraction(c, a))}"
    sign = "+1, orientation-preserving" if generator.orientation_sign == 1 else "-1, orientation-reversing"
    layer = f", {generator.colour_id} layer only" if generator.colour_id is not None else ""
    return f"{text} [{generator.id}] ({sign}{layer})"


_KIND_ORDER = {kind: i for i, kind in enumerate(GeneratorKind)}
_GROUPS = (
    ("Periods", (GeneratorKind.TRANSLATE,)),
    ("Mirrors", (GeneratorKind.MIRROR_V, GeneratorKind.MIRROR_H, GeneratorKind.MIRROR_DIAG_BS, GeneratorKind.MIRROR_DIAG_FS)),
    ("Rotations", (GeneratorKind.ROT180, GeneratorKind.ROT90, GeneratorKind.ROT270)),
)


def _group(generators: list[Generator]) -> list[tuple[str, list[Generator]]]:
    return [(name, [g for g in generators if g.kind in kinds]) for name, kinds in _GROUPS]


def _unique(generators) -> list[Generator]:
    """Each generator once, in canonical kind order, then by id (the layer ones after the band's)."""
    seen: dict[str, Generator] = {}
    for g in generators:
        seen.setdefault(g.id, g)
    return sorted(seen.values(), key=lambda g: (g.colour_id is not None, _KIND_ORDER[g.kind], g.id))


def symmetry_lines(symmetry: RouteSymmetry | None) -> list[tuple[str, str]]:
    """The symmetry report as ``(style, text)`` lines: ``"heading"``, ``"text"`` or ``"item"``.

    Per band and for the whole pattern: periods, mirrors and rotations, each
    with its orientation sign; colour-layer generators name their layer.
    Coordinates are grid lines counted from the top-left corner, as numbered
    on the chart pages.
    """
    lines: list[tuple[str, str]] = [("heading", "Symmetry")]
    if symmetry is None:
        return lines + [("text", "Not detected for this route.")]
    lines.append(("text", "Coordinates are grid lines counted from the top-left corner, as numbered on the chart."))

    def block(generators: list[Generator]) -> None:
        if not generators:
            lines.append(("item", "No symmetry."))
            return
        for name, members in _group(generators):
            if members:
                lines.append(("item", f"{name}:"))
                lines.extend(("subitem", describe_generator(g)) for g in members)
        preserving = [g.id for g in generators if g.orientation_sign == 1]
        reversing = [g.id for g in generators if g.orientation_sign == -1]
        lines.append(("item", f"Orientation-preserving (+1): {', '.join(preserving) or 'none'}"))
        lines.append(("item", f"Orientation-reversing (-1): {', '.join(reversing) or 'none'}"))

    lines.append(("subheading", "Whole pattern"))
    block(_unique(symmetry.info.global_generators))
    for band in symmetry.info.bands:
        (y0, y1), (x0, x1) = band.y_range, band.x_range
        lines.append(("subheading", f"Band {band.band_id}: rows {y0 + 1} to {y1}, columns {x0 + 1} to {x1}"))
        found = [*band.primitive_generators, *band.route_copy_generators, *band.re_solve_generators]
        if band.composite_translation is not None:
            found.append(band.composite_translation)
        block(_unique(found))
        if band.composite_translation is not None:
            lines.append(("item", f"Composite translation: {band.composite_translation.id}"))
        lines.append(("item", f"Motif repeat: {band.motif_repeat_type.value.replace('_', '-')}"))
        if band.self_symmetric_components:
            lines.append(("item", f"Self-symmetric blocks: {', '.join(band.self_symmetric_components)}"))
    lines.append(
        (
            "text",
            f"Blocks routed as copies (+1 generators, or a mirror image worked backwards):"
            f" {len(symmetry.copied_blocks)};"
            f" re-solved on their own (-1 generators): {len(symmetry.re_solved_blocks)}.",
        )
    )
    return lines


__all__ = [
    "ColourStats",
    "Length",
    "MoveCounts",
    "RouteStats",
    "ThreadStats",
    "describe_generator",
    "move_class",
    "route_stats",
    "stitch_numbers",
    "thread_stitch_numbers",
    "symmetry_lines",
    "thread_step_ranges",
]
