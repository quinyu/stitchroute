"""A route replayed one atomic needle step at a time (SPEC 7, replay panel; amendment 14).

Headless: the GUI's replay panel and canvas show what this works out, and the tests drive it without Qt.

A replay *position* runs from 0 to the number of steps: position ``p`` means the first ``p`` steps of
``route.steps`` are done and step ``p`` (counted from 1, as in the step table) is the current one. Position 0 is
before the first thread starts.

The needle is where the current step left it: up on the front at a thread's start hole, down at the back after a
front stitch (at its ``p2``) and after each unit of travel, and at the back where a thread ends. Holes are written
``(x, y)`` as in the route JSON and the PDF step table; cells are named as the chart numbers them, column and row
from 1.
"""

from __future__ import annotations

import math
from bisect import bisect_left, bisect_right
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum

from stitchroute.core.geometry import Hole, StepKind, step_kind
from stitchroute.core.model import SegmentKind, SegmentRole
from stitchroute.core.route import NeedleStep, NeedleStepKind, Route, StepFlag


class Side(Enum):
    """Which side of the fabric the needle is on."""

    FRONT = "front"
    BACK = "back"


class BackTurn(Enum):
    """How the back is shown: as if seen through the fabric from the front, or turned over as the work is turned."""

    THROUGH = "through"
    SIDEWAYS = "sideways"
    UPSIDE_DOWN = "upside_down"

    @property
    def label(self) -> str:
        return {
            "through": "Seen through from the front",
            "sideways": "Turned over left to right",
            "upside_down": "Turned over top to bottom",
        }[self.value]

    @property
    def mirrors(self) -> tuple[bool, bool]:
        """Whether the columns, and whether the rows, run the other way."""
        return (self is BackTurn.SIDEWAYS, self is BackTurn.UPSIDE_DOWN)


#: Travel classes, as the backside overlay and the PDF colour them.
TRAVEL_CLASSES = ("orthogonal", "diagonal", "long_jump")


def travel_class(step: NeedleStep) -> str:
    """``"long_jump"`` for a unit of a move longer than one step, else ``"diagonal"`` or ``"orthogonal"``."""
    if StepFlag.LONG_JUMP in step.flags:
        return "long_jump"
    return "diagonal" if StepFlag.DIAGONAL_BACKSIDE in step.flags else "orthogonal"


def hole_text(hole: Hole | None) -> str:
    return "" if hole is None else f"({hole.x}, {hole.y})"


KIND_TEXT = {
    NeedleStepKind.THREAD_START: "thread start",
    NeedleStepKind.TRAVEL: "travel",
    NeedleStepKind.FRONT_STITCH: "front stitch",
    NeedleStepKind.THREAD_END: "thread end",
}


def step_kind_text(step: NeedleStep) -> str:
    """The step's kind as the PDF step table writes it: a front stitch says whether it is a diagonal or an edge."""
    text = KIND_TEXT[step.kind]
    if step.kind is NeedleStepKind.FRONT_STITCH and step.p1 is not None and step.p2 is not None:
        text += " (diagonal)" if step_kind(step.p1, step.p2) is StepKind.DIAGONAL else " (edge)"
    return text


def flags_text(step: NeedleStep) -> str:
    return ", ".join(f.value.replace("_", " ") for f in step.flags)


@dataclass(frozen=True, slots=True)
class Lines:
    """Steps of one kind and style, in step order: their 0-based indices and their holes."""

    indices: tuple[int, ...]
    lines: tuple[tuple[Hole, Hole], ...]

    def done(self, position: int) -> int:
        """How many of them the first ``position`` steps include."""
        return bisect_left(self.indices, position)


class Replay:
    """The steps of a route, with what is done, where the needle is, and where to jump, at each position."""

    def __init__(self, route: Route) -> None:
        self.route = route
        self.steps: tuple[NeedleStep, ...] = route.steps
        thread_of: list[int] = []
        stitch_of: dict[int, int] = {}
        thread_starts: list[int] = []
        colour_starts: list[int] = []
        thread = -1
        stitch = 0
        for i, step in enumerate(self.steps):
            if step.kind is NeedleStepKind.THREAD_START:
                thread += 1
                stitch = 0
                thread_starts.append(i)
                if not colour_starts or StepFlag.COLOUR_CHANGE in step.flags:
                    colour_starts.append(i)
            elif step.kind is NeedleStepKind.FRONT_STITCH:
                stitch += 1
                stitch_of[i] = stitch
            thread_of.append(thread)
        #: Per step, its thread's index (0-based).
        self.thread_of = tuple(thread_of)
        #: Per front-stitch step, its number within its thread (from 1), as on the route drawings.
        self.stitch_of: Mapping[int, int] = stitch_of
        #: The indices of the thread starts, and of those that begin a colour (the first one included).
        self.thread_starts = tuple(thread_starts)
        self.colour_starts = tuple(colour_starts)
        self.stitches_in_thread = tuple(len(t.segments) for t in route.threads)

        fronts: dict[str, tuple[list[int], list[tuple[Hole, Hole]]]] = {}
        travels: dict[str, tuple[list[int], list[tuple[Hole, Hole]]]] = {c: ([], []) for c in TRAVEL_CLASSES}
        runs: list[tuple[int, int]] = []  # per step: (unit number, units) within a run of travel steps
        run_start = None
        for i, step in enumerate(self.steps):
            if step.kind is NeedleStepKind.FRONT_STITCH:
                indices, lines = fronts.setdefault(step.colour_id or "", ([], []))
                indices.append(i)
                lines.append((step.p1, step.p2))
            elif step.kind is NeedleStepKind.TRAVEL:
                indices, lines = travels[travel_class(step)]
                indices.append(i)
                lines.append((step.p1, step.p2))
            if step.kind is NeedleStepKind.TRAVEL:
                if run_start is None:
                    run_start = i
            elif run_start is not None:
                runs.append((run_start, i))
                run_start = None
        if run_start is not None:
            runs.append((run_start, len(self.steps)))
        #: Completed front stitches by colour id, and travel units by class, for drawing.
        self.fronts = {c: Lines(tuple(i), tuple(l)) for c, (i, l) in fronts.items()}
        self.travels = {c: Lines(tuple(i), tuple(l)) for c, (i, l) in travels.items()}
        unit: dict[int, tuple[int, int]] = {}
        for a, b in runs:
            for i in range(a, b):
                unit[i] = (i - a + 1, b - a)
        #: Per travel step: its unit number in its backside move (from 1) and the move's units.
        self.travel_unit: Mapping[int, tuple[int, int]] = unit

    # -- positions ----------------------------------------------------------------

    def __len__(self) -> int:
        return len(self.steps)

    def clamp(self, position: int) -> int:
        return min(max(position, 0), len(self.steps))

    def current(self, position: int) -> NeedleStep | None:
        """The step the position has just done, or ``None`` before the first."""
        return self.steps[position - 1] if 0 < position <= len(self.steps) else None

    def needle(self, position: int) -> tuple[Hole, Side] | None:
        """Where the needle is after the current step, and on which side of the fabric."""
        step = self.current(position)
        if step is None:
            return None
        if step.kind is NeedleStepKind.THREAD_START:
            return step.p1, Side.FRONT
        if step.kind is NeedleStepKind.THREAD_END:
            return step.p1, Side.BACK
        return step.p2, Side.BACK

    def thread_index(self, position: int) -> int | None:
        """The index of the current step's thread."""
        return self.thread_of[position - 1] if 0 < position <= len(self.steps) else None

    def stitches_done(self, position: int) -> int:
        return sum(lines.done(position) for lines in self.fronts.values())

    def travel_done(self, position: int) -> int:
        return sum(lines.done(position) for lines in self.travels.values())

    # -- jumps --------------------------------------------------------------------

    @staticmethod
    def _next(starts: tuple[int, ...], position: int) -> int | None:
        # Starts are 0-based step indices; their positions are index + 1. The next one after the current step.
        i = bisect_right(starts, position - 1)
        return starts[i] + 1 if i < len(starts) else None

    @staticmethod
    def _previous(starts: tuple[int, ...], position: int) -> int:
        # The last start before the current step; before the first, position 0.
        i = bisect_left(starts, position - 1)
        return starts[i - 1] + 1 if i > 0 else 0

    def next_colour(self, position: int) -> int | None:
        """The position of the next thread start that begins a colour, or ``None`` after the last."""
        return self._next(self.colour_starts, position)

    def previous_colour(self, position: int) -> int:
        """The position of the last colour's start before the current step (0 before the first)."""
        return self._previous(self.colour_starts, position)

    def next_thread(self, position: int) -> int | None:
        return self._next(self.thread_starts, position)

    def previous_thread(self, position: int) -> int:
        return self._previous(self.thread_starts, position)

    def thread_position(self, thread: int) -> int:
        """The position of thread ``thread``'s start step (0-based thread index)."""
        return self.thread_starts[thread] + 1

    def nearest(self, x: float, y: float, side: Side, reach: float = 0.35) -> int | None:
        """The position of the step nearest grid point ``(x, y)`` within ``reach`` cells: a front stitch on the
        front, a unit of travel on the back; the earlier one on a tie."""
        best: tuple[float, int] | None = None
        groups = self.fronts.values() if side is Side.FRONT else self.travels.values()
        for group in groups:
            for index, (a, b) in zip(group.indices, group.lines):
                d = _distance(x, y, a, b)
                if d <= reach and (best is None or (d, index) < best):
                    best = (d, index)
        return None if best is None else best[1] + 1

    # -- words --------------------------------------------------------------------

    def describe(self, position: int, colour_names: Mapping[str, str]) -> str:
        """What the current step does, for the replay panel."""
        total = len(self.steps)
        step = self.current(position)
        if step is None:
            return f"Before the first step: {total} steps in {len(self.route.threads)} thread(s)."
        name = colour_names.get(step.colour_id or "", step.colour_id or "")
        thread = self.thread_of[position - 1]
        head = f"Step {position} of {total}, thread {thread + 1} of {len(self.route.threads)} ({name}): "
        index = position - 1
        if step.kind is NeedleStepKind.THREAD_START:
            why = ""
            if StepFlag.COLOUR_CHANGE in step.flags:
                why = " in a new colour"
            elif StepFlag.THREAD_BREAK in step.flags:
                why = " after a thread break"
            return f"{head}the thread starts{why}; the needle comes up at {hole_text(step.p1)}."
        if step.kind is NeedleStepKind.FRONT_STITCH:
            number = self.stitch_of[index]
            what = _segment_text(step)
            return (
                f"{head}stitch {number} of {self.stitches_in_thread[thread]}, {what}, up at {hole_text(step.p1)}"
                f" and down at {hole_text(step.p2)}; the needle is at the back."
            )
        if step.kind is NeedleStepKind.TRAVEL:
            unit, units = self.travel_unit[index]
            kind = {"orthogonal": "an orthogonal step", "diagonal": "a diagonal step",
                    "long_jump": f"step {unit} of a long jump of {units}"}[travel_class(step)]
            if travel_class(step) == "long_jump" and StepFlag.DIAGONAL_BACKSIDE in step.flags:
                kind += ", diagonal"
            return f"{head}travel at the back from {hole_text(step.p1)} to {hole_text(step.p2)}, {kind}, cost {step.cost}."
        return f"{head}the thread ends at {hole_text(step.p1)}, fastened at the back."


def _segment_text(step: NeedleStep) -> str:
    segment = step.segment_ref
    if segment is None:
        return "a stitch"
    if segment.kind is SegmentKind.FULL_CROSS_DIAGONAL and segment.cell is not None:
        x, y = segment.cell
        role = "under" if segment.role is SegmentRole.UNDER else "over"
        return f"the {role} diagonal of the cross in column {x + 1}, row {y + 1}"
    if segment.orientation is not None:  # a diagonal ornament: in the cell its two holes bound
        x, y = min(segment.p1.x, segment.p2.x), min(segment.p1.y, segment.p2.y)
        return f"a half stitch ({segment.orientation.glyph}) in column {x + 1}, row {y + 1}"
    return "a backstitch"


def _distance(x: float, y: float, a: Hole, b: Hole) -> float:
    """From point ``(x, y)`` to the segment from ``a`` to ``b``."""
    dx, dy = b.x - a.x, b.y - a.y
    t = ((x - a.x) * dx + (y - a.y) * dy) / (dx * dx + dy * dy)
    t = min(max(t, 0.0), 1.0)
    return math.hypot(x - (a.x + t * dx), y - (a.y + t * dy))


__all__ = [
    "KIND_TEXT",
    "TRAVEL_CLASSES",
    "BackTurn",
    "Lines",
    "Replay",
    "Side",
    "flags_text",
    "hole_text",
    "step_kind_text",
    "travel_class",
]
