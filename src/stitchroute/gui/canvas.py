"""The pattern canvas (SPEC 7): a zoomable, pannable grid that draws the pattern and its route and takes the tools.

Layers, drawn bottom to top: fabric and grid (bold every 10 cells, counted from the top-left corner like the
chart), full crosses (as stitches, the under-diagonal first, or as chart symbols on a tint), ornaments, the route
overlay (front stitches as arrows, thread starts and ends) and the backside overlay (travel dashed: one orthogonal
step green, a diagonal step red, a long jump orange; thread breaks marked with a red cross, colour changes with a
blue ring). Each layer can be hidden.

Mouse: the left button uses the current tool, the right button erases with it, the middle button (or the left
button while Space is held) pans; the wheel scrolls, Ctrl+wheel zooms about the pointer. While replaying, a left
click picks the step there and a left drag pans.

While a replay follows the last stitch (amendment 24), each step brings the middle of the step just done to the
middle of the view, as near as the view's edges allow, and a zoom keeps it there; while it plays, the view stays
with the stitch and cannot be dragged or scrolled. Moved by hand when paused, the view stays where it is put until
the next step.

The selection tools (amendment 28) mark cells instead of stitching: a rectangle, a lasso (the cells whose middles
lie inside the outline drawn), a square brush, or a whole shape at a click. A press alone replaces the selection,
Shift adds to it and Alt (or the right button) takes away; the brush adds unless it takes away. Esc clears the
selection. The selection is drawn tinted with its outline dashed, and the regions are drawn as outlines with their
names, the current one bolder. A pattern with open repeats has no selection.

While a repeat is being set up (amendment 12), the canvas draws the pattern as the repeat would leave it, the copies
faded, with the two positions marked; dragging along the pattern sets the positions instead of using a tool.

A pattern with open repeats (amendment 17) is shown as it is stitched: each open repeat's copies sit between its
part and the end piece after it, diluted with white, and rows and columns are counted as stitched. The tools work
on a copy as on the part it repeats, so an edit there changes the part and every copy. While an open repeat (or a
repeat) is being set up, the canvas shows the pattern as drawn.
"""

from __future__ import annotations

import math
from enum import Enum

from PySide6.QtCore import QLineF, QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QPixmap,
    QPolygonF,
    QResizeEvent,
    QWheelEvent,
)
from PySide6.QtWidgets import QAbstractScrollArea, QApplication, QWidget

from stitchroute.core.errors import ModelError
from stitchroute.core.geometry import Diagonal, Hole, HolePair
from stitchroute.core.model import Project
from stitchroute.core.route import BacksideMove, NeedleStepKind, Route, StepFlag
from stitchroute.editing import (
    EditSession,
    RepeatAxis,
    RepeatPlan,
    SymmetryBrush,
    flood_cells,
    line_cells,
    rectangle_cells,
)
from stitchroute.export.stats import move_class
from stitchroute.replay import BackTurn, Replay, Side
from stitchroute.selection import brush as brush_cells
from stitchroute.selection import lasso, outline, rectangle, shape_at
from stitchroute.stretch import AxisMap, Stretched, unstretched

from .symbols import symbol_colour, symbol_path, tint

FABRIC = QColor("#faf7f0")
GRID = QColor("#dddddd")
GRID_BOLD = QColor("#8a8a8a")
MOVE_COLOURS = {"orthogonal": QColor("#2e7d32"), "diagonal": QColor("#c62828"), "long_jump": QColor("#ef6c00")}
START_COLOUR = QColor("#2e7d32")
BREAK_COLOUR = QColor("#c62828")
CHANGE_COLOUR = QColor("#1565c0")
HIGHLIGHT = QColor("#00b8d4")
#: Repeats kept with the project for routing.
KEPT_REPEAT = QColor(122, 79, 191, 210)
BRUSH_GUIDE = QColor(0, 150, 200, 230)  # the symmetry brush's mirror lines
COPY_WASH = QColor(255, 255, 255, 170)  # over an open repeat's copies: their stitches diluted with white
SELECTION_FILL = QColor(0, 120, 215, 55)
SELECTION_EDGE = QColor(0, 90, 180, 230)
REGION_EDGE = QColor(0, 121, 107, 200)  # the regions' outlines and names (amendment 28)
NEEDLE = QColor("#212121")

MIN_CELL_PX = 2.0
MAX_CELL_PX = 80.0
ZOOM_STEP = 1.25
MARGIN_PX = 12


def open_repeat_maps(view: Stretched) -> list[tuple[AxisMap, bool, int, int]]:
    """Each open repeat shown: its map, whether it runs across, and the rows (columns) ``[first, stop)`` it covers."""
    p = view.project
    if view.strips:
        across = view.strip_axis is RepeatAxis.ACROSS
        return [(s.map, across, s.first, s.last + 1) for s in view.strips]
    found = []
    if view.across.stretch is not None:
        found.append((view.across, True, 0, p.height))
    if view.down.stretch is not None:
        found.append((view.down, False, 0, p.width))
    return found


class Tool(Enum):
    PAINT = "paint"
    SLASH = "slash"
    BACKSLASH = "backslash"
    EDGE_HORIZONTAL = "edge_horizontal"
    EDGE_VERTICAL = "edge_vertical"
    ERASE = "erase"
    RECTANGLE = "rectangle"
    LINE = "line"
    FLOOD = "flood"
    SELECT_RECTANGLE = "select_rectangle"
    SELECT_LASSO = "select_lasso"
    SELECT_BRUSH = "select_brush"
    SELECT_SHAPE = "select_shape"

    @property
    def label(self) -> str:
        return {
            "paint": "Full cross",
            "slash": "Half stitch /",
            "backslash": "Half stitch \\",
            "edge_horizontal": "Backstitch —",
            "edge_vertical": "Backstitch |",
            "erase": "Erase",
            "rectangle": "Rectangle fill",
            "line": "Line fill",
            "flood": "Flood fill",
            "select_rectangle": "Select rectangle",
            "select_lasso": "Select lasso",
            "select_brush": "Selection brush",
            "select_shape": "Select shape",
        }[self.value]

    @property
    def is_select(self) -> bool:
        """Whether the tool marks cells (amendment 28) rather than stitching."""
        return self.value.startswith("select_")

    @property
    def is_ornament(self) -> bool:
        return self in (Tool.SLASH, Tool.BACKSLASH, Tool.EDGE_HORIZONTAL, Tool.EDGE_VERTICAL)


LAYERS = ("crosses", "ornaments", "route", "backside", "repeats", "regions")


class PatternCanvas(QAbstractScrollArea):
    """Draws an :class:`EditSession`'s project and its route; edits go through the session."""

    hovered = Signal(str)  # what is under the pointer, for the status bar
    message = Signal(str)  # an edit that could not be made, and why
    zoomChanged = Signal(float)
    repeatPicked = Signal(int, int)  # repeat positions dragged out on the canvas, in half cells
    replayPicked = Signal(int)  # the replay position of the step clicked on
    replayKey = Signal(str)  # "previous", "next", "first" or "last", pressed while replaying
    selectionChanged = Signal()  # the selection of cells changed (amendment 28)

    def __init__(self, session: EditSession, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.session = session
        self.cell_px = 20.0
        self.tool = Tool.PAINT
        self.colour_id: str | None = None
        self.brush = SymmetryBrush.OFF
        self.layers = {name: True for name in LAYERS}
        self.show_symbols = False
        self.route: Route | None = None
        self.selected_thread: int | None = None
        self.highlight: Hole | None = None
        self._stroke: tuple[Qt.MouseButton, QPointF] | None = None  # button and press point (content pixels)
        self._last_cell: tuple[int, int] | None = None
        self._preview: list[tuple[int, int]] = []
        self._pan: QPoint | None = None
        self._space = False
        #: A left press while replaying, as a viewport point and a grid point: a click picks a step, a drag pans.
        self._press: tuple[QPointF, QPointF] | None = None
        #: Whether a replay keeps the step just done in the middle of the view (amendment 24).
        self.follow_step = False
        #: Whether the view stays on that step, not to be dragged or scrolled by hand: while a replay plays.
        self.view_locked = False
        self._on_step = False  # put on the step, and not moved by hand since
        #: The repeat being set up and the pattern as it would leave it; drawn in place of the pattern.
        self.repeat_preview: tuple[RepeatPlan, Project] | None = None
        #: While set, a left-button drag sets repeat positions along this axis, snapped to this many half cells.
        self.repeat_pick: tuple[RepeatAxis, int] | None = None
        self._pick_anchor: int | None = None
        #: While set, an open repeat's part is being set up along this axis, between these positions (half cells).
        #: An open repeat's part being set up: its axis, two ends in half cells, and its band (first and last row or
        #: column) if it has one.
        self.part_marks: tuple | None = None
        self._size: tuple[int, int] | None = None  # the shown pattern's size the scroll bars are set for
        #: While set, the canvas shows this replay at ``replay_position`` from ``replay_side`` and does not edit.
        self.replay: Replay | None = None
        self.replay_position = 0
        self.replay_side = Side.FRONT
        #: How the back of a replay is shown; the front, and the canvas when not replaying, are never turned.
        self.back_turn = BackTurn.THROUGH
        self._replay_lines: tuple[Replay, dict[str, list[QLineF]]] | None = None
        self._backdrop: tuple[Replay, Project, tuple, QPixmap] | None = None  # the faded chart under a replay
        #: A canvas that only shows (the back in the split replay view): the tools never edit through it.
        self.read_only = False
        #: The cells selected (amendment 28), and how the selection tools work.
        self.selection: frozenset[tuple[int, int]] = frozenset()
        self.brush_size = 1
        self.shape_gap = 1
        #: The region chosen in the regions panel, drawn bolder.
        self.current_region: int | None = None
        #: A selection drag under way: its button, how it combines, where it began, the lasso's points, the selection
        #: it began with and the last cell the brush was at.
        self._select: dict | None = None
        self._select_preview: frozenset[tuple[int, int]] = frozenset()
        self._outlines: dict[object, list] = {}
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        for bar in (self.horizontalScrollBar(), self.verticalScrollBar()):
            bar.actionTriggered.connect(self._moved_by_hand)
        self._update_scrollbars()

    # -- project and view ---------------------------------------------------------

    @property
    def project(self) -> Project:
        return self.session.project

    @property
    def _drawn(self) -> Project:
        """The project drawn: the pattern, or the pattern as a repeat being set up would leave it."""
        return self.repeat_preview[1] if self.repeat_preview is not None else self.session.project

    @property
    def display(self) -> Stretched:
        """The pattern shown and how it maps to the pattern drawn: stretched out with its open repeats' copies, or
        as drawn while a repeat or an open repeat is being set up."""
        if self.repeat_preview is not None or self.repeat_pick is not None or self.part_marks is not None:
            return unstretched(self._drawn)
        return self.session.stitched()

    @property
    def shown(self) -> Project:
        """The pattern shown, whose rows and columns the view counts (the stitched pattern, see :attr:`display`)."""
        return self.display.project

    def refresh(self) -> None:
        """Follow the pattern shown after a change: its size may change with an open repeat or its copies."""
        p = self.shown
        if self._size != (p.width, p.height):
            self._update_scrollbars()
        self.viewport().update()

    def set_repeat_preview(self, plan: RepeatPlan | None, project: Project | None = None) -> None:
        self.repeat_preview = None if plan is None else (plan, project)
        self.refresh()

    def set_repeat_pick(self, pick: tuple[RepeatAxis, int] | None) -> None:
        """Let a left-button drag set repeat positions along an axis, snapped to a number of half cells (or not); a
        drag under way goes on while the pick stays the same."""
        if pick != self.repeat_pick:
            self._pick_anchor = None
        self.repeat_pick = pick
        self.refresh()

    def set_part_marks(self, marks: tuple | None) -> None:
        """Mark an open repeat's part being set up (the canvas then shows the pattern as drawn), or stop."""
        self.part_marks = marks
        self.refresh()

    def pick_position(self, point: QPointF) -> int:
        """The repeat position nearest ``point`` along the picking axis, in half cells."""
        axis, step = self.repeat_pick
        g = self.to_grid(point)
        p = self.shown
        value, length = (g.x(), p.width) if axis is RepeatAxis.ACROSS else (g.y(), p.height)
        return min(max(round(value * 2 / step) * step, 0), 2 * length // step * step)

    def set_session(self, session: EditSession) -> None:
        self.session = session
        self.route = None
        self.selected_thread = None
        self.highlight = None
        self.current_region = None
        self.set_selection(frozenset())
        if not self.brush.available(self.project.width, self.project.height):
            self.brush = SymmetryBrush.OFF
        self._update_scrollbars()
        self.viewport().update()

    def set_route(self, route: Route | None) -> None:
        self.route = route
        if route is None or (self.selected_thread is not None and self.selected_thread >= len(route.threads)):
            self.selected_thread = None
        self.viewport().update()

    def set_replay(
        self, replay: Replay | None, position: int = 0, side: Side | None = None, turn: BackTurn | None = None
    ) -> None:
        """Show ``replay`` at ``position`` (``None``: the pattern and its route as usual), from ``side``; the back
        turned as ``turn`` says. A view turned over keeps the hole in its middle where it was."""
        if replay is None:
            self._backdrop = None  # let the pixmap go
        before, middle = self.mirrors, self.to_grid(self._middle())
        self.replay = replay
        self.replay_position = 0 if replay is None else replay.clamp(position)
        if side is not None:
            self.replay_side = side
        if turn is not None:
            self.back_turn = turn
        if self.mirrors != before:
            self.scroll_to(middle)
        self._enable_scrolling()
        if self.follow_step:
            self.centre_on_step()
        self.viewport().update()

    # -- following the last stitch (amendment 24) ------------------------------------

    def set_follow(self, follow: bool, locked: bool = False) -> None:
        """Keep the step just done in the middle of the view while replaying, or not; ``locked`` (while playing)
        keeps the view there, so that it cannot be dragged or scrolled. Turning it on, or locking, puts the view
        on the step at once."""
        changed = (follow, follow and locked) != (self.follow_step, self.view_locked)
        self.follow_step, self.view_locked = follow, follow and locked
        self._enable_scrolling()
        if not follow:
            self._on_step = False
        elif changed:
            self.centre_on_step()

    @property
    def locked(self) -> bool:
        """Whether the view stays on the step and cannot be moved by hand: following a replay that plays."""
        return self.view_locked and self.replay is not None

    def _enable_scrolling(self) -> None:
        for bar in (self.horizontalScrollBar(), self.verticalScrollBar()):
            bar.setEnabled(not self.locked)

    def _moved_by_hand(self, *_args) -> None:
        self._on_step = False

    def step_point(self) -> QPointF | None:
        """The middle of the replay's step just done, in grid units: a stitch on the front, a unit of travel at the
        back, or the hole where a thread starts or ends; ``None`` before the first step or when not replaying."""
        step = None if self.replay is None else self.replay.current(self.replay_position)
        if step is None or step.p1 is None:
            return None
        end = step.p2 if step.p2 is not None else step.p1
        return QPointF((step.p1.x + end.x) / 2, (step.p1.y + end.y) / 2)

    def centre_on_step(self) -> bool:
        """Scroll the step just done to the middle of the view, as near as the view's edges allow, if the replay is
        followed and has a step done; whether it did."""
        point = self.step_point() if self.follow_step else None
        if point is None:
            return False
        self.scroll_to(point)
        self._on_step = True
        return True

    @property
    def mirrors(self) -> tuple[bool, bool]:
        """Whether the columns, and whether the rows, are drawn the other way: only on a replay's back, turned."""
        if self.replay is None or self.replay_side is not Side.BACK:
            return (False, False)
        return self.back_turn.mirrors

    # -- the selection (amendment 28) ------------------------------------------------

    def set_selection(self, cells) -> None:
        """Select ``cells`` (those on the grid), in place of the selection."""
        p = self.project
        cells = frozenset(c for c in cells if p.contains_cell(*c))
        if cells != self.selection:
            self.selection = cells
            self.viewport().update()
            self.selectionChanged.emit()

    def select_all(self) -> None:
        p = self.project
        self.set_selection((x, y) for x in range(p.width) for y in range(p.height))

    def _outline(self, key: object, cells) -> list:
        """The outline edges of ``cells``, made once for ``key`` (the selection or the regions it belongs to)."""
        found = self._outlines.get(key)
        if found is None:
            if len(self._outlines) > 64:
                self._outlines.clear()
            found = self._outlines[key] = outline(cells)
        return found

    def set_layer(self, name: str, visible: bool) -> None:
        self.layers[name] = visible
        self.viewport().update()

    def content_size(self) -> tuple[int, int]:
        p = self.shown
        return (math.ceil(p.width * self.cell_px) + 2 * MARGIN_PX, math.ceil(p.height * self.cell_px) + 2 * MARGIN_PX)

    def _update_scrollbars(self) -> None:
        p = self.shown
        self._size = (p.width, p.height)
        width, height = self.content_size()
        view = self.viewport().size()
        for bar, total, page in ((self.horizontalScrollBar(), width, view.width()),
                                 (self.verticalScrollBar(), height, view.height())):
            bar.setRange(0, max(0, total - page))
            bar.setPageStep(max(1, page))
            bar.setSingleStep(max(1, round(self.cell_px)))

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._update_scrollbars()
        if self._on_step:
            self.centre_on_step()

    def _offset(self) -> QPointF:
        """Content pixels at the viewport's top-left corner; a grid smaller than the view is centred in it."""
        width, height = self.content_size()
        view = self.viewport().size()
        return QPointF(
            self.horizontalScrollBar().value() - max(0, (view.width() - width) // 2),
            self.verticalScrollBar().value() - max(0, (view.height() - height) // 2),
        )

    def _content(self, x: float, y: float) -> QPointF:
        """A grid point in content pixels, the view turned over as :attr:`mirrors` says."""
        p, (across, down) = self.shown, self.mirrors
        return QPointF(MARGIN_PX + (p.width - x if across else x) * self.cell_px,
                       MARGIN_PX + (p.height - y if down else y) * self.cell_px)

    def _middle(self) -> QPointF:
        return QPointF(self.viewport().width() / 2, self.viewport().height() / 2)

    def to_grid(self, point: QPointF) -> QPointF:
        """A viewport point in grid units (holes are whole numbers)."""
        content = point + self._offset()
        x, y = (content.x() - MARGIN_PX) / self.cell_px, (content.y() - MARGIN_PX) / self.cell_px
        p, (across, down) = self.shown, self.mirrors
        return QPointF(p.width - x if across else x, p.height - y if down else y)

    def to_view(self, x: float, y: float) -> QPointF:
        """A grid point (in grid units) in viewport pixels."""
        return self._content(x, y) - self._offset()

    def grid_rect(self, x0: float, y0: float, x1: float, y1: float) -> QRectF:
        """The viewport rectangle of grid points ``(x0, y0)`` to ``(x1, y1)``, the right way round when turned."""
        return QRectF(self.to_view(x0, y0), self.to_view(x1, y1)).normalized()

    def scroll_to(self, point: QPointF, anchor: QPointF | None = None) -> None:
        """Scroll grid point ``point`` to viewport point ``anchor`` (default: the middle), as far as the view goes."""
        target = self._content(point.x(), point.y()) - (self._middle() if anchor is None else anchor)
        self.horizontalScrollBar().setValue(round(target.x()))
        self.verticalScrollBar().setValue(round(target.y()))

    def cell_at(self, point: QPointF) -> tuple[int, int] | None:
        """The cell shown under ``point`` (counted as shown: see :attr:`display`), if any."""
        g = self.to_grid(point)
        x, y = math.floor(g.x()), math.floor(g.y())
        return (x, y) if self.shown.contains_cell(x, y) else None

    def edge_at(self, point: QPointF, horizontal: bool) -> HolePair | None:
        """The nearest horizontal (or vertical) cell edge to ``point``, if it is on the grid."""
        g = self.to_grid(point)
        if horizontal:
            x, y = math.floor(g.x()), round(g.y())
            pair = HolePair(Hole(x, y), Hole(x + 1, y))
        else:
            x, y = round(g.x()), math.floor(g.y())
            pair = HolePair(Hole(x, y), Hole(x, y + 1))
        p = self.shown
        return pair if p.contains_hole(pair.a) and p.contains_hole(pair.b) else None

    def near_edge(self, point: QPointF) -> HolePair | None:
        """The cell edge within a fifth of a cell of ``point``, if any (the nearer one at a corner)."""
        g = self.to_grid(point)
        fx, fy = g.x() - math.floor(g.x()), g.y() - math.floor(g.y())
        dx, dy = min(fx, 1 - fx), min(fy, 1 - fy)
        if min(dx, dy) > 0.2:
            return None
        return self.edge_at(point, horizontal=dy <= dx)

    def set_zoom(self, cell_px: float, anchor: QPointF | None = None) -> None:
        """Zoom to ``cell_px`` pixels a cell, keeping the grid point under ``anchor`` (default: the centre) still."""
        cell_px = min(MAX_CELL_PX, max(MIN_CELL_PX, cell_px))
        if anchor is None:
            anchor = QPointF(self.viewport().width() / 2, self.viewport().height() / 2)
        fixed = self.to_grid(anchor)
        self.cell_px = cell_px
        self._update_scrollbars()
        self.scroll_to(fixed, anchor)
        if self._on_step:  # following the last stitch: it stays in the middle at any zoom
            self.centre_on_step()
        self.viewport().update()
        self.zoomChanged.emit(cell_px)

    def follow(self, other: PatternCanvas) -> None:
        """Take ``other``'s zoom and the hole in its middle: the two sides of the split replay view stay in step,
        even with the back turned over."""
        middle = other.to_grid(other._middle())
        if self.cell_px != other.cell_px:
            self.cell_px = other.cell_px
            self._update_scrollbars()
            self.zoomChanged.emit(self.cell_px)
        # Following the last stitch, each side puts it in its own middle, as near as its edges allow (a back turned
        # over meets its edges elsewhere); moved by hand, the other side takes the hole in this side's middle.
        self._on_step = other._on_step
        if not (self._on_step and self.centre_on_step()):
            self.scroll_to(middle)
        self.viewport().update()

    def zoom_in(self) -> None:
        self.set_zoom(self.cell_px * ZOOM_STEP)

    def zoom_out(self) -> None:
        self.set_zoom(self.cell_px / ZOOM_STEP)

    def zoom_to_fit(self) -> None:
        p, view = self.shown, self.viewport().size()
        fit = min((view.width() - 2 * MARGIN_PX - 2) / p.width, (view.height() - 2 * MARGIN_PX - 2) / p.height)
        self.set_zoom(max(MIN_CELL_PX, fit))

    def show_location(self, hole: Hole | None) -> None:
        """Mark ``hole`` and scroll it to the middle of the view."""
        self.highlight = hole
        if hole is not None:
            self.scroll_to(QPointF(hole.x, hole.y))
        self.viewport().update()

    # -- input --------------------------------------------------------------------

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        keys = {Qt.Key.Key_Left: "previous", Qt.Key.Key_Right: "next", Qt.Key.Key_Home: "first", Qt.Key.Key_End: "last"}
        if self.replay is not None and event.key() in keys:
            self.replayKey.emit(keys[event.key()])
            event.accept()
            return
        if event.key() == Qt.Key.Key_Escape and self.selection and self.replay is None:
            self.set_selection(frozenset())
            event.accept()
            return
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self._space = True
            self.viewport().setCursor(Qt.CursorShape.OpenHandCursor)
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self._space = False
            self.viewport().unsetCursor()
            return
        super().keyReleaseEvent(event)

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            steps = event.angleDelta().y() / 120
            if steps:
                self.set_zoom(self.cell_px * ZOOM_STEP**steps, event.position())
            event.accept()
            return
        if self.locked:  # the view stays with the stitch while the replay plays
            event.accept()
            return
        self._on_step = False
        super().wheelEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        button = event.button()
        if button == Qt.MouseButton.MiddleButton or (button == Qt.MouseButton.LeftButton and self._space):
            if not self.locked:
                self._pan = event.position().toPoint()
                self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)
            return
        if self.repeat_pick is not None:
            if button == Qt.MouseButton.LeftButton:
                self._pick_anchor = self.pick_position(event.position())
            return
        if self.replay is not None or self.read_only:
            if self.replay is not None and button == Qt.MouseButton.LeftButton:
                # A click picks the step there when the button comes up; a drag pans instead.
                self._press = (event.position(), self.to_grid(event.position()))
            return
        if button not in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton) or self._stroke is not None:
            return
        if self.tool.is_select:
            if self._select is None:
                self._start_select(event)
            return
        erase = button == Qt.MouseButton.RightButton or self.tool is Tool.ERASE
        if not erase and self.colour_id is None:
            self.message.emit("Add a colour to the palette first.")
            return
        self._stroke = (button, event.position())
        self._last_cell = None
        self.session.begin(self.tool.label if not erase else "Erase")
        if self.tool in (Tool.RECTANGLE, Tool.LINE):
            self._update_preview(event.position())
        else:
            self._apply_at(event.position(), erase)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._press is not None:
            if (event.position() - self._press[0]).manhattanLength() >= QApplication.startDragDistance():
                if not self.locked:  # a drag, not a click: pan from where the button went down
                    self._pan = self._press[0].toPoint()
                    self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)
                self._press = None
        if self._pan is not None:
            delta = event.position().toPoint() - self._pan
            self._pan = event.position().toPoint()
            self._on_step = False
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - delta.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - delta.y())
            return
        self.hovered.emit(self.describe(event.position()))
        if self._pick_anchor is not None:
            self._emit_pick(event.position())
            return
        if self._select is not None:
            self._continue_select(event.position())
            return
        if self._stroke is None:
            return
        button, _ = self._stroke
        if self.tool in (Tool.RECTANGLE, Tool.LINE):
            self._update_preview(event.position())
        elif self.tool is not Tool.FLOOD:
            self._apply_at(event.position(), button == Qt.MouseButton.RightButton or self.tool is Tool.ERASE)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._pan is not None and event.button() in (Qt.MouseButton.MiddleButton, Qt.MouseButton.LeftButton):
            self._pan = None
            if self._space:
                self.viewport().setCursor(Qt.CursorShape.OpenHandCursor)
            else:
                self.viewport().unsetCursor()
            return
        if self._press is not None:
            if event.button() == Qt.MouseButton.LeftButton:
                g = self._press[1]
                self._press = None
                position = None if self.replay is None else self.replay.nearest(g.x(), g.y(), self.replay_side)
                if position is not None:
                    self.replayPicked.emit(position)
            return
        if self._pick_anchor is not None:
            if event.button() == Qt.MouseButton.LeftButton:
                self._emit_pick(event.position())
                self._pick_anchor = None
            return
        if self._select is not None:
            if event.button() == self._select["button"]:
                self._finish_select(event.position())
            return
        if self._stroke is None or event.button() != self._stroke[0]:
            return
        button, _ = self._stroke
        erase = button == Qt.MouseButton.RightButton or self.tool is Tool.ERASE
        try:
            if self.tool in (Tool.RECTANGLE, Tool.LINE):
                self._update_preview(event.position())
                self._fill(self._preview, erase)
        finally:
            self._stroke = None
            self._preview = []
            self.session.end()
            self.viewport().update()

    def _start_select(self, event: QMouseEvent) -> None:
        """A press with a selection tool: a shape is taken at once; the others go on as the pointer moves."""
        if self.project.stretches:
            self.message.emit("Selections and regions are for patterns without open repeats.")
            return
        modifiers = event.modifiers()
        if event.button() == Qt.MouseButton.RightButton or modifiers & Qt.KeyboardModifier.AltModifier:
            mode = "remove"
        elif modifiers & Qt.KeyboardModifier.ShiftModifier or self.tool is Tool.SELECT_BRUSH:
            mode = "add"
        else:
            mode = "replace"
        point = event.position()
        if self.tool is Tool.SELECT_SHAPE:
            cell = self.cell_at(point)
            found = shape_at(self.project, cell, self.shape_gap) if cell is not None else frozenset()
            if cell is not None and not found:
                self.message.emit("No stitches there: the shape tool takes the stitches near each other at a click.")
            self.set_selection(self._combined(self.selection, found, mode))
            return
        g = self.to_grid(point)
        self._select = {"button": event.button(), "mode": mode, "start": self._clamped_cell(point),
                        "points": [(g.x(), g.y())], "base": self.selection, "last": None}
        self._continue_select(point)

    def _combined(self, base: frozenset, cells: frozenset, mode: str) -> frozenset:
        if mode == "remove":
            return base - cells
        return base | cells if mode == "add" else cells

    def _continue_select(self, point: QPointF) -> None:
        drag, p = self._select, self.project
        cell = self._clamped_cell(point)
        if self.tool is Tool.SELECT_BRUSH:
            path = line_cells(drag["last"], cell) if drag["last"] is not None else [cell]
            drag["last"] = cell
            touched = frozenset().union(*(brush_cells(c, self.brush_size, p.width, p.height) for c in path))
            self.set_selection(self._combined(self.selection, touched, drag["mode"]))
            return
        if self.tool is Tool.SELECT_LASSO:
            g = self.to_grid(point)
            drag["points"].append((g.x(), g.y()))
            self._select_preview = frozenset()
        else:
            self._select_preview = rectangle(drag["start"], cell, p.width, p.height)
        self.viewport().update()

    def _finish_select(self, point: QPointF) -> None:
        drag, p = self._select, self.project
        self._continue_select(point)
        self._select = None
        if self.tool is Tool.SELECT_LASSO:
            cells = lasso(drag["points"], p.width, p.height)
        elif self.tool is Tool.SELECT_RECTANGLE:
            cells = self._select_preview
        else:
            cells = None
        self._select_preview = frozenset()
        if cells is not None:
            self.set_selection(self._combined(drag["base"], cells, drag["mode"]))
        self.viewport().update()

    def _emit_pick(self, point: QPointF) -> None:
        if self.repeat_pick is None:
            self._pick_anchor = None
            return
        end = self.pick_position(point)
        if end != self._pick_anchor:
            self.repeatPicked.emit(min(self._pick_anchor, end), max(self._pick_anchor, end))

    def _cells(self, cells: list[tuple[int, int]]) -> list[tuple[int, int]]:
        """The cells of the pattern drawn that an edit of these cells shown changes: those they show or repeat,
        and their images under the symmetry brush."""
        view, p = self.display, self.project
        drawn = [c for c in dict.fromkeys(view.source_cell(x, y) for x, y in cells) if c is not None]
        return self.brush.cells(drawn, p.width, p.height)

    def _drawn_pair(self, pair: HolePair | None) -> HolePair | None:
        """The line of the pattern drawn that a line shown shows or repeats, if it is on the grid."""
        if pair is None:
            return None
        drawn = self.display.source_holes(pair)
        p = self.project
        if drawn is None or not (p.contains_hole(drawn.a) and p.contains_hole(drawn.b)):
            return None
        return drawn

    def _fill(self, cells: list[tuple[int, int]], erase: bool) -> None:
        cells = self._cells(cells)
        try:
            if erase:
                self.session.erase(cells)
            else:
                self.session.paint(cells, self.colour_id)
        except ModelError as exc:
            self.message.emit(str(exc))

    def _apply_at(self, point: QPointF, erase: bool) -> None:
        """One press or drag position of a stroke with the current tool."""
        p = self.project
        tool = self.tool
        try:
            if tool.is_ornament:
                if tool in (Tool.SLASH, Tool.BACKSLASH):
                    cell = self.cell_at(point)
                    if cell is None:
                        return
                    diagonal = Diagonal.SLASH if tool is Tool.SLASH else Diagonal.BACKSLASH
                    pair = self._drawn_pair(diagonal.hole_pair(*cell))
                else:
                    pair = self._drawn_pair(self.edge_at(point, horizontal=tool is Tool.EDGE_HORIZONTAL))
                if pair is None:
                    return
                pairs = self.brush.hole_pairs([pair], p.width, p.height)
                if erase:
                    self.session.remove_ornaments(pairs)
                else:
                    self.session.place_ornaments(pairs, self.colour_id)
                return
            cell = self.cell_at(point)
            if tool is Tool.ERASE or (erase and tool is Tool.PAINT):
                edge = self._drawn_pair(self.near_edge(point))
                if edge is not None and p.ornament_at(edge) is not None:
                    self.session.remove_ornaments(self.brush.hole_pairs([edge], p.width, p.height))
                    return
            if cell is None:
                return
            if tool is Tool.FLOOD:
                start = self.display.source_cell(*cell)
                if start is None:
                    return
                region = flood_cells(p, start)
                shown = (self.display.display_cell(x, y) for x, y in region)
                self._fill([c for c in shown if c is not None], erase)
                return
            cells = line_cells(self._last_cell, cell) if self._last_cell is not None else [cell]
            self._last_cell = cell
            self._fill(cells, erase or tool is Tool.ERASE)
        except ModelError as exc:
            self.message.emit(str(exc))

    def _update_preview(self, point: QPointF) -> None:
        assert self._stroke is not None
        start = self.cell_at(self._stroke[1]) or self._clamped_cell(self._stroke[1])
        end = self.cell_at(point) or self._clamped_cell(point)
        shape = rectangle_cells if self.tool is Tool.RECTANGLE else line_cells
        self._preview = shape(start, end)
        self.viewport().update()

    def _clamped_cell(self, point: QPointF) -> tuple[int, int]:
        g = self.to_grid(point)
        p = self.shown
        return (min(p.width - 1, max(0, math.floor(g.x()))), min(p.height - 1, max(0, math.floor(g.y()))))

    def describe(self, point: QPointF) -> str:
        """The status-bar text for the pointer at ``point``: the cell (counted from 1, as on the chart) and what is in it."""
        cell = self.cell_at(point)
        if cell is None:
            return ""
        x, y = cell
        view = self.display
        p = view.project
        parts = [f"column {x + 1}, row {y + 1}"]
        source = view.source_cell(x, y)
        if view.is_copy(x, y) and source is not None:
            drawn = view.display_cell(*source)
            if drawn is not None:
                parts[0] += f" (a copy of column {drawn[0] + 1}, row {drawn[1] + 1})"
        for region in p.regions:
            if (x, y) in region.cells:
                parts.append(f"region {region.name}")
        cross = p.cell_at(x, y)
        if cross is not None:
            parts.append(f"full cross {p.colour(cross.colour_id).name}")
        for ornament in p.diagonal_ornaments_in_cell(x, y):
            parts.append(f"half stitch {ornament.orientation.glyph} {p.colour(ornament.colour_id).name} ({ornament.id})")
        edge = self.near_edge(point)
        if edge is not None:
            ornament = p.ornament_at(edge)
            if ornament is not None:
                parts.append(f"backstitch {edge} {p.colour(ornament.colour_id).name} ({ornament.id})")
        return "; ".join(parts)

    # -- drawing ------------------------------------------------------------------

    def _visible_cells(self) -> tuple[int, int, int, int]:
        p = self.shown
        a = self.to_grid(QPointF(0, 0))
        b = self.to_grid(QPointF(self.viewport().width(), self.viewport().height()))
        return (
            max(0, math.floor(min(a.x(), b.x()))),
            max(0, math.floor(min(a.y(), b.y()))),
            min(p.width, math.ceil(max(a.x(), b.x()))),
            min(p.height, math.ceil(max(a.y(), b.y()))),
        )

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        shown = self.shown
        if self._size != (shown.width, shown.height):
            self._update_scrollbars()
        painter = QPainter(self.viewport())
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.replay is not None:
            painter.drawPixmap(0, 0, self._replay_backdrop())
            self._draw_replay(painter)
        else:
            self._draw_chart(painter)
            if self.repeat_preview is not None:
                self._draw_repeat(painter)
            else:
                if self.layers["repeats"]:
                    self._draw_kept_repeats(painter)
                    self._draw_open_repeats(painter)
                if self.part_marks is not None:
                    self._draw_part_marks(painter)
                self._draw_brush_guides(painter)
                if self.layers["regions"]:
                    self._draw_regions(painter)
                self._draw_selection(painter)
                if self.route is not None and self.layers["backside"]:
                    self._draw_backside(painter)
                if self.route is not None and self.layers["route"]:
                    self._draw_front(painter)
        self._draw_preview(painter)
        size = self.cell_px
        if self.highlight is not None:
            painter.setPen(QPen(HIGHLIGHT, max(2.0, size * 0.12)))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(self.to_view(self.highlight.x, self.highlight.y), max(6.0, size * 0.6), max(6.0, size * 0.6))
        painter.end()

    def _draw_chart(self, painter: QPainter, wash: bool = True) -> None:
        """The fabric, the grid, the crosses and the ornaments, as the layers show them; with ``wash``, an open
        repeat's copies diluted with white."""
        p = self.shown
        painter.fillRect(self.viewport().rect(), QColor("#ffffff"))
        painter.fillRect(self.grid_rect(0, 0, p.width, p.height), FABRIC)
        x0, y0, x1, y1 = self._visible_cells()
        cells = self._cells_in(x0, y0, x1, y1)
        if self.layers["crosses"] and self.show_symbols:
            for cell in cells:
                painter.fillRect(self.grid_rect(cell.x, cell.y, cell.x + 1, cell.y + 1), tint(p.colour(cell.colour_id)))
        self._draw_grid(painter, x0, y0, x1, y1)
        if self.layers["crosses"]:
            if self.show_symbols:
                self._draw_symbols(painter, cells)
            else:
                self._draw_stitches(painter, cells)
        if self.layers["ornaments"]:
            self._draw_ornaments(painter, x0, y0, x1, y1)
        if wash:
            self._wash_copies(painter)

    def _wash_copies(self, painter: QPainter) -> None:
        """Dilute the cells an open repeat's copies add with white, each cell once where two open repeats cross."""
        view = self.display
        path = QPainterPath()
        path.setFillRule(Qt.FillRule.WindingFill)
        for amap, across, first, stop in open_repeat_maps(view):
            for a, b in amap.copy_ranges():
                path.addRect(self.grid_rect(a, first, b, stop) if across else self.grid_rect(first, a, stop, b))
        if not path.isEmpty():
            painter.fillPath(path.simplified(), COPY_WASH)

    def _replay_backdrop(self) -> QPixmap:
        """The chart under a fabric wash, drawn once for a replay and a view: stepping redraws only the route.

        While a replay shows, the route is current, so the pattern is the one it was computed for: the replay, the
        project drawn, the zoom, the scroll, the size and the layers say what the backdrop shows.
        """
        ratio = self.devicePixelRatioF()
        view = self.viewport().size()
        key = (self.cell_px, self.horizontalScrollBar().value(), self.verticalScrollBar().value(), view.width(),
               view.height(), ratio, self.mirrors, self.show_symbols, self.layers["crosses"], self.layers["ornaments"])
        cached = self._backdrop
        if cached is not None and cached[0] is self.replay and cached[1] is self.shown and cached[2] == key:
            return cached[3]
        pixmap = QPixmap(round(view.width() * ratio), round(view.height() * ratio))
        pixmap.setDevicePixelRatio(ratio)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._draw_chart(painter, wash=False)
        p = self.shown
        wash = QColor(FABRIC)
        wash.setAlpha(205)
        painter.fillRect(self.grid_rect(0, 0, p.width, p.height), wash)
        painter.end()
        self._backdrop = (self.replay, p, key, pixmap)
        return pixmap

    def _cells_in(self, x0: int, y0: int, x1: int, y1: int):
        """The full crosses in the visible cells: looked up one by one when little of the grid shows."""
        p = self.shown
        if 4 * (x1 - x0) * (y1 - y0) < p.width * p.height:
            return [c for y in range(y0, y1) for x in range(x0, x1) if (c := p.cell_at(x, y)) is not None]
        return [c for c in p.cells if x0 <= c.x < x1 and y0 <= c.y < y1]

    def _draw_grid(self, painter: QPainter, x0: int, y0: int, x1: int, y1: int) -> None:
        p = self.shown
        top, bottom = self.to_view(0, 0).y(), self.to_view(0, p.height).y()
        left, right = self.to_view(0, 0).x(), self.to_view(p.width, 0).x()
        thin = self.cell_px >= 5
        for x in range(x0, x1 + 1):
            if x % 10 == 0 or x == p.width or thin:
                bold = x % 10 == 0 or x == p.width
                painter.setPen(QPen(GRID_BOLD if bold else GRID, 1.4 if bold else 1))
                vx = self.to_view(x, 0).x()
                painter.drawLine(QLineF(vx, top, vx, bottom))
        for y in range(y0, y1 + 1):
            if y % 10 == 0 or y == p.height or thin:
                bold = y % 10 == 0 or y == p.height
                painter.setPen(QPen(GRID_BOLD if bold else GRID, 1.4 if bold else 1))
                vy = self.to_view(0, y).y()
                painter.drawLine(QLineF(left, vy, right, vy))

    def _diagonal_line(self, x: int, y: int, diagonal: Diagonal, inset: float) -> QLineF:
        pair = diagonal.hole_pair(x, y)
        a, b = self.to_view(pair.a.x, pair.a.y), self.to_view(pair.b.x, pair.b.y)
        line = QLineF(a, b)
        shrink = inset * self.cell_px * math.sqrt(2)
        if line.length() > 2 * shrink:
            unit = line.unitVector()
            d = QPointF(unit.dx() * shrink, unit.dy() * shrink)
            line = QLineF(a + d, b - d)
        return line

    def _draw_stitches(self, painter: QPainter, cells) -> None:
        p = self.shown
        size = self.cell_px
        settings = p.route_settings
        if size < 5:
            for cell in cells:
                rect = self.grid_rect(cell.x, cell.y, cell.x + 1, cell.y + 1)
                painter.fillRect(rect, QColor(p.colour(cell.colour_id).rgb))
            return
        width = max(1.5, size * 0.2)
        for cell in cells:
            colour = QColor(p.colour(cell.colour_id).rgb)
            painter.setPen(QPen(colour.darker(135), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(self._diagonal_line(cell.x, cell.y, settings.under_diagonal, 0.12))
            painter.setPen(QPen(colour, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(self._diagonal_line(cell.x, cell.y, settings.over_diagonal, 0.12))

    def _draw_symbols(self, painter: QPainter, cells) -> None:
        p = self.shown
        size = self.cell_px
        if size < 6:
            return
        painter.setBrush(Qt.BrushStyle.NoBrush)
        pens = {}
        for colour in p.colours:
            pens[colour.id] = QPen(symbol_colour(colour), max(1.0, size / 14), Qt.PenStyle.SolidLine,
                                   Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        for cell in cells:
            c = self.to_view(cell.x + 0.5, cell.y + 0.5)
            painter.setPen(pens[cell.colour_id])
            painter.drawPath(symbol_path(p.colour(cell.colour_id).symbol, c.x(), c.y(), size * 0.66))

    def _draw_ornaments(self, painter: QPainter, x0: int, y0: int, x1: int, y1: int) -> None:
        p = self.shown
        width = max(1.5, self.cell_px * 0.16)
        for ornament in p.ornaments:
            a, b = ornament.p1, ornament.p2
            if max(a.x, b.x) < x0 or min(a.x, b.x) > x1 or max(a.y, b.y) < y0 or min(a.y, b.y) > y1:
                continue
            colour = QColor(p.colour(ornament.colour_id).rgb)
            if self.show_symbols:
                colour = colour.darker(140)
            painter.setPen(QPen(colour, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            if ornament.orientation is not None:
                (x, y), diagonal = ornament.diagonal_cell()
                painter.drawLine(self._diagonal_line(x, y, diagonal, 0.1))
            else:
                painter.drawLine(QLineF(self.to_view(a.x, a.y), self.to_view(b.x, b.y)))

    def _draw_repeat(self, painter: QPainter) -> None:
        """Fade the copies a repeat being set up would make, and mark its two positions and its rows (columns)."""
        plan, _ = self.repeat_preview
        across = plan.axis is RepeatAxis.ACROSS
        b0, b1 = plan.band[0], plan.band[1] + 1
        wash = QColor(FABRIC)
        wash.setAlpha(175)

        def rect(a0: float, a1: float, c0: float, c1: float) -> QRectF:
            x0, x1, y0, y1 = (a0, a1, c0, c1) if across else (c0, c1, a0, a1)
            top_left, bottom_right = self.to_view(x0, y0), self.to_view(x1, y1)
            return QRectF(top_left, bottom_right)

        for first, stop in plan.target_cells():
            painter.fillRect(rect(first, stop, b0, b1), wash)
        width = max(2.0, self.cell_px * 0.1)
        painter.setPen(QPen(HIGHLIGHT, width))
        reach = 0.4
        for t in (plan.start, plan.end):
            line = rect(t / 2, t / 2, b0 - reach, b1 + reach)
            painter.drawLine(QLineF(line.topLeft(), line.bottomRight()))
        other = self.project.height if across else self.project.width
        if (b0, b1) != (0, other):
            painter.setPen(QPen(HIGHLIGHT, max(1.0, width / 2), Qt.PenStyle.DashLine))
            for c in (b0, b1):
                line = rect(0, plan.length, c, c)
                painter.drawLine(QLineF(line.topLeft(), line.bottomRight()))

    def _draw_kept_repeats(self, painter: QPainter) -> None:
        """Mark each repeat kept for routing: solid lines at the part repeated, dashed where other copies meet."""
        view = self.display
        width = max(1.5, self.cell_px * 0.07)
        for repeat in self.project.repeats:
            across = repeat.axis is RepeatAxis.ACROSS
            maps = view.maps(repeat.band[0], repeat.band[0])  # the band's own map where open repeats of bands differ
            along, other = maps if across else (maps[1], maps[0])
            c0, c1 = other.placed(2 * repeat.band[0]) / 2, other.placed(2 * repeat.band[1] + 2) / 2
            for t in repeat.borders():
                a = along.placed(t) / 2
                x0, y0, x1, y1 = (a, c0, a, c1) if across else (c0, a, c1, a)
                part = t in (repeat.start, repeat.end)
                painter.setPen(QPen(KEPT_REPEAT, width if part else width * 0.7,
                                    Qt.PenStyle.SolidLine if part else Qt.PenStyle.DashLine))
                painter.drawLine(QLineF(self.to_view(x0, y0), self.to_view(x1, y1)))

    def _draw_open_repeats(self, painter: QPainter) -> None:
        """Mark each open repeat: solid lines at its part's two ends, dashed where its copies meet, dotted where a
        copy is cut (amendment 26), each across its own band."""
        view = self.display
        width = max(1.5, self.cell_px * 0.07)
        for amap, across, first, stop in open_repeat_maps(view):
            ends = amap.part_ends()
            styles = [(t, Qt.PenStyle.SolidLine if t in ends else Qt.PenStyle.DashLine) for t in amap.borders()]
            styles += [(t, Qt.PenStyle.DotLine) for t in amap.cuts()]
            for t, style in styles:
                a = t / 2
                x0, y0, x1, y1 = (a, first, a, stop) if across else (first, a, stop, a)
                painter.setPen(QPen(KEPT_REPEAT, width if style is Qt.PenStyle.SolidLine else width * 0.7, style))
                painter.drawLine(QLineF(self.to_view(x0, y0), self.to_view(x1, y1)))

    def brush_guides(self) -> list[QLineF]:
        """The symmetry brush's mirror lines in cells (amendment 22), or for a brush that only turns, a point at the
        centre; none while the pattern is shown with an open repeat's copies, as the brush works on the grid drawn
        and the grid shown is another."""
        view = self.display
        if self.brush is SymmetryBrush.OFF or view.is_stretched:
            return []
        p = self.project
        lines = [QLineF(x0, y0, x1, y1) for (x0, y0), (x1, y1) in self.brush.mirror_lines(p.width, p.height)]
        return lines or [QLineF(p.width / 2, p.height / 2, p.width / 2, p.height / 2)]

    def _draw_brush_guides(self, painter: QPainter) -> None:
        """Dashed lines along the symmetry brush's mirrors, which part the grid into the pieces a stroke lands in
        (eighths for the floret), or a ring about the centre the brush turns strokes about."""
        width = max(1.5, self.cell_px * 0.1)
        for line in self.brush_guides():
            a, b = self.to_view(line.x1(), line.y1()), self.to_view(line.x2(), line.y2())
            if line.isNull():
                painter.setPen(QPen(BRUSH_GUIDE, width))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                radius = max(4.0, self.cell_px * 0.35)
                painter.drawEllipse(a, radius, radius)
            else:
                pen = QPen(BRUSH_GUIDE, width, Qt.PenStyle.CustomDashLine)
                pen.setDashPattern([6.0, 3.0])  # in pen widths
                painter.setPen(pen)
                painter.drawLine(QLineF(a, b))

    def _draw_edges(self, painter: QPainter, edges: list, x0: int, y0: int, x1: int, y1: int) -> None:
        lines = [
            QLineF(self.to_view(a[0], a[1]), self.to_view(b[0], b[1])) for a, b in edges
            if x0 <= max(a[0], b[0]) and min(a[0], b[0]) <= x1 and y0 <= max(a[1], b[1]) and min(a[1], b[1]) <= y1
        ]
        if lines:
            painter.drawLines(lines)

    def _draw_regions(self, painter: QPainter) -> None:
        """Each region's outline, and its name at its top left corner; the current one bolder."""
        p = self.project
        if not p.regions or self.display.is_stretched:
            return
        x0, y0, x1, y1 = self._visible_cells()
        width = max(1.5, self.cell_px * 0.08)
        font = painter.font()
        font.setPixelSize(max(9, min(16, round(self.cell_px * 0.7))))
        painter.setFont(font)
        for index, region in enumerate(p.regions):
            current = index == self.current_region
            pen = QPen(REGION_EDGE, width * (2 if current else 1))
            pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            painter.setPen(pen)
            self._draw_edges(painter, self._outline(region, region.cells), x0, y0, x1, y1)
            bx, by, _, _ = region.bounds()
            corner = self.to_view(bx, by)
            painter.drawText(QPointF(corner.x() + 2, corner.y() - 3), region.name)

    def _draw_selection(self, painter: QPainter) -> None:
        """The selected cells tinted with their outline dashed, and a selection being dragged out."""
        if self.display.is_stretched:
            return
        x0, y0, x1, y1 = self._visible_cells()
        if self.selection:
            path = QPainterPath()
            visible = (x1 - x0) * (y1 - y0)
            if visible < len(self.selection):
                cells = [(x, y) for y in range(y0, y1) for x in range(x0, x1) if (x, y) in self.selection]
            else:
                cells = [(x, y) for x, y in self.selection if x0 <= x < x1 and y0 <= y < y1]
            for x, y in cells:
                path.addRect(self.grid_rect(x, y, x + 1, y + 1))
            painter.fillPath(path, SELECTION_FILL)
            pen = QPen(SELECTION_EDGE, max(1.5, self.cell_px * 0.08), Qt.PenStyle.DashLine)
            painter.setPen(pen)
            self._draw_edges(painter, self._outline(self.selection, self.selection), x0, y0, x1, y1)
        if self._select is None:
            return
        pen = QPen(SELECTION_EDGE, max(1.5, self.cell_px * 0.06), Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if self.tool is Tool.SELECT_LASSO and len(self._select["points"]) > 1:
            painter.drawPolygon(QPolygonF([self.to_view(x, y) for x, y in self._select["points"]]))
        elif self._select_preview:
            painter.fillPath(self._cells_path(self._select_preview), SELECTION_FILL)
            self._draw_edges(painter, outline(self._select_preview), x0, y0, x1, y1)

    def _cells_path(self, cells) -> QPainterPath:
        path = QPainterPath()
        xs = [x for x, _ in cells]
        ys = [y for _, y in cells]
        path.addRect(self.grid_rect(min(xs), min(ys), max(xs) + 1, max(ys) + 1))
        return path

    def _draw_part_marks(self, painter: QPainter) -> None:
        """Mark the two ends of the part of an open repeat being set up, across its band of rows (columns) if it
        has one, whose edges are dashed."""
        axis, start, end, *rest = self.part_marks
        p = self.shown
        across = axis is RepeatAxis.ACROSS
        length, other = (p.width, p.height) if across else (p.height, p.width)
        first, stop = (rest[0][0], rest[0][1] + 1) if rest else (0, other)
        width = max(2.0, self.cell_px * 0.1)
        painter.setPen(QPen(HIGHLIGHT, width))
        reach = 0.4
        for t in (start, end):
            a = t / 2
            x0, y0, x1, y1 = (a, first - reach, a, stop + reach) if across else (first - reach, a, stop + reach, a)
            painter.drawLine(QLineF(self.to_view(x0, y0), self.to_view(x1, y1)))
        if (first, stop) != (0, other):
            painter.setPen(QPen(HIGHLIGHT, max(1.0, width / 2), Qt.PenStyle.DashLine))
            for c in (first, stop):
                x0, y0, x1, y1 = (0, c, length, c) if across else (c, 0, c, length)
                painter.drawLine(QLineF(self.to_view(x0, y0), self.to_view(x1, y1)))

    def _lines(self) -> dict[str, list[QLineF]]:
        """The replay's lines in grid units, by colour id (front stitches) and travel class, made once per replay."""
        if self._replay_lines is None or self._replay_lines[0] is not self.replay:
            lines = {}
            for key, group in (*self.replay.fronts.items(), *self.replay.travels.items()):
                lines[key] = [QLineF(a.x, a.y, b.x, b.y) for a, b in group.lines]
            self._replay_lines = (self.replay, lines)
        return self._replay_lines[1]

    def _draw_replay(self, painter: QPainter) -> None:
        """The replay: the chart faded, the steps done, the current step highlighted and the needle.

        From the front, front stitches are solid in their colour and travel is dashed and faint, as if seen through
        the fabric; from the back, travel is solid in the move colours and the front stitches are faint.
        """
        replay, position, project = self.replay, self.replay_position, self.shown
        size = self.cell_px
        corner = self.to_view(0, 0)
        front = self.replay_side is Side.FRONT
        lines = self._lines()
        across, down = self.mirrors
        painter.save()
        painter.translate(corner)
        painter.scale(-size if across else size, -size if down else size)

        def pen(colour: QColor, width: float, style=Qt.PenStyle.SolidLine) -> QPen:
            result = QPen(colour, width, style, Qt.PenCapStyle.RoundCap if style == Qt.PenStyle.SolidLine
                          else Qt.PenCapStyle.FlatCap)
            result.setCosmetic(True)
            return result

        def draw_travel() -> None:
            for key, group in replay.travels.items():
                count = group.done(position)
                if not count:
                    continue
                colour = QColor(MOVE_COLOURS[key])
                colour.setAlpha(120 if front else 235)
                painter.setPen(pen(colour, max(1.0, size * 0.06), Qt.PenStyle.DashLine) if front
                               else pen(colour, max(1.5, size * 0.1)))
                painter.drawLines(lines[key][:count])

        def draw_fronts() -> None:
            for key, group in replay.fronts.items():
                count = group.done(position)
                if not count:
                    continue
                colour = QColor(project.colour(key).rgb).darker(115) if project.has_colour(key) else QColor("#000")
                colour.setAlpha(255 if front else 60)
                painter.setPen(pen(colour, max(1.5, size * 0.13) if front else max(1.0, size * 0.06)))
                painter.drawLines(lines[key][:count])

        if front:
            draw_travel()
            draw_fronts()
        else:
            draw_fronts()
            draw_travel()
        painter.restore()

        if size >= 8:
            r = max(3.0, size * 0.22)
            for index in replay.thread_starts:
                if index >= position:
                    break
                step = replay.steps[index]
                c = self.to_view(step.p1.x, step.p1.y)
                if StepFlag.THREAD_BREAK in step.flags:
                    painter.setPen(QPen(BREAK_COLOUR, max(1.5, size * 0.08)))
                    painter.drawLine(QLineF(c.x() - r, c.y() - r, c.x() + r, c.y() + r))
                    painter.drawLine(QLineF(c.x() - r, c.y() + r, c.x() + r, c.y() - r))
                else:
                    ring = CHANGE_COLOUR if StepFlag.COLOUR_CHANGE in step.flags else START_COLOUR
                    painter.setPen(QPen(ring, max(1.5, size * 0.08)))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawEllipse(c, r, r)

        step = replay.current(position)
        if step is not None:
            painter.setPen(QPen(HIGHLIGHT, max(2.5, size * 0.18), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.setBrush(HIGHLIGHT)
            if step.p2 is not None:
                line = QLineF(self.to_view(step.p1.x, step.p1.y), self.to_view(step.p2.x, step.p2.y))
                painter.drawLine(line)
                self._arrow_head(painter, line, max(6.0, size * 0.3))
            else:
                c = self.to_view(step.p1.x, step.p1.y)
                r = max(5.0, size * 0.3)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                if step.kind is NeedleStepKind.THREAD_START:
                    painter.drawEllipse(c, r, r)
                else:
                    painter.drawRect(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r))
        needle = replay.needle(position)
        if needle is not None:
            hole, side = needle
            c = self.to_view(hole.x, hole.y)
            r = max(3.5, size * 0.17)
            if side is Side.FRONT:
                painter.setPen(QPen(QColor("#ffffff"), max(1.0, size * 0.05)))
                painter.setBrush(NEEDLE)
            else:
                painter.setPen(QPen(NEEDLE, max(1.5, size * 0.08)))
                painter.setBrush(QColor("#ffffff"))
            painter.drawEllipse(c, r, r)

    def _thread_alpha(self, index: int) -> int:
        return 255 if self.selected_thread is None or self.selected_thread == index else 45

    def _draw_front(self, painter: QPainter) -> None:
        assert self.route is not None
        p = self.shown
        size = self.cell_px
        width = max(1.0, size * 0.07)
        arrows = size >= 14
        for index, thread in enumerate(self.route.threads):
            colour = QColor(p.colour(thread.colour_id).rgb).darker(190) if p.has_colour(thread.colour_id) else QColor("#000")
            colour.setAlpha(self._thread_alpha(index))
            pen = QPen(colour, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.setBrush(colour)
            for segment in thread.segments:
                a, b = self.to_view(segment.p1.x, segment.p1.y), self.to_view(segment.p2.x, segment.p2.y)
                line = QLineF(a, b)
                painter.drawLine(line)
                if arrows:
                    self._arrow_head(painter, line, size * 0.22)
            start, end = thread.start_hole, thread.end_hole
            if start is not None and end is not None and size >= 8:
                marker = max(3.0, size * 0.16)
                ring = QColor(START_COLOUR)
                ring.setAlpha(self._thread_alpha(index))
                painter.setPen(QPen(ring, max(1.2, size * 0.06)))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(self.to_view(start.x, start.y), marker, marker)
                painter.setPen(QPen(colour, max(1.2, size * 0.06)))
                e = self.to_view(end.x, end.y)
                painter.drawRect(QRectF(e.x() - marker, e.y() - marker, 2 * marker, 2 * marker))

    @staticmethod
    def _arrow_head(painter: QPainter, line: QLineF, length: float) -> None:
        if line.length() < 1e-6:
            return
        unit = line.unitVector()
        ux, uy = unit.dx(), unit.dy()
        tip = line.p2() - QPointF(ux, uy) * (line.length() * 0.15)
        base = tip - QPointF(ux, uy) * length
        normal = QPointF(-uy, ux) * (length * 0.45)
        painter.drawPolygon(QPolygonF([tip, base + normal, base - normal]))

    def _draw_backside(self, painter: QPainter) -> None:
        assert self.route is not None
        size = self.cell_px
        width = max(1.0, size * 0.07)
        previous_colour = None
        for index, thread in enumerate(self.route.threads):
            alpha = self._thread_alpha(index)
            for item in thread.items:
                if not isinstance(item, BacksideMove):
                    continue
                colour = QColor(MOVE_COLOURS[move_class(item)])
                colour.setAlpha(alpha)
                pen = QPen(colour, width, Qt.PenStyle.DashLine, Qt.PenCapStyle.FlatCap)
                painter.setPen(pen)
                points = [self.to_view(h.x, h.y) for h in item.path]
                for a, b in zip(points, points[1:]):
                    painter.drawLine(QLineF(a, b))
            start = thread.start_hole
            if start is not None and index > 0 and size >= 8:
                c = self.to_view(start.x, start.y)
                r = max(3.0, size * 0.22)
                if thread.colour_id == previous_colour:
                    mark = QColor(BREAK_COLOUR)
                    mark.setAlpha(alpha)
                    painter.setPen(QPen(mark, max(1.5, size * 0.08)))
                    painter.drawLine(QLineF(c.x() - r, c.y() - r, c.x() + r, c.y() + r))
                    painter.drawLine(QLineF(c.x() - r, c.y() + r, c.x() + r, c.y() - r))
                else:
                    mark = QColor(CHANGE_COLOUR)
                    mark.setAlpha(alpha)
                    painter.setPen(QPen(mark, max(1.5, size * 0.08)))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawEllipse(c, r, r)
            previous_colour = thread.colour_id

    def _draw_preview(self, painter: QPainter) -> None:
        if not self._preview or self._stroke is None:
            return
        p = self.project
        erase = self._stroke[0] == Qt.MouseButton.RightButton or self.tool is Tool.ERASE
        colour = QColor("#000000") if erase or self.colour_id is None else QColor(p.colour(self.colour_id).rgb)
        colour.setAlpha(90)
        size = self.cell_px
        view = self.display
        shown = dict.fromkeys(c for cell in self._cells(self._preview) for c in view.shown_at(*cell))
        for x, y in shown:
            c = self.to_view(x, y)
            painter.fillRect(QRectF(c.x(), c.y(), size, size), colour)


__all__ = ["LAYERS", "PatternCanvas", "Tool"]
