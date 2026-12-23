"""The replay panel (SPEC 7; amendment 14): stepping, playing, jumps, views, the step table and the canvas.

Driven with pytest-qt on the offscreen platform; skipped when PySide6 or pytest-qt is not installed.
"""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pytestqt")

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QMouseEvent, QWheelEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402
from support import BLUE, RED  # noqa: E402

from stitchroute.core.model import Project, RouteSettings  # noqa: E402
from stitchroute.core.route import NeedleStepKind  # noqa: E402
from stitchroute.gui.canvas import HIGHLIGHT, MOVE_COLOURS, NEEDLE, Tool  # noqa: E402
from stitchroute.gui.main_window import MainWindow  # noqa: E402
from stitchroute.gui.replay_model import COLUMNS  # noqa: E402
from stitchroute.gui.replay_panel import ReplayView  # noqa: E402
from stitchroute.core.geometry import Hole  # noqa: E402
from stitchroute.replay import BackTurn, Side  # noqa: E402

LEFT, NONE = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton


def sampler() -> Project:
    """Red: a 2x1 block and a lone cross a long jump away; blue: a lone cross further down (a colour change)."""
    p = Project(8, 4, name="Sampler", colours=[RED, BLUE], route_settings=RouteSettings(thread_break_cost=40))
    for x, y, colour in ((0, 0, "red"), (1, 0, "red"), (5, 0, "red"), (2, 3, "blue")):
        p.set_cell(x, y, colour)
    return p


@pytest.fixture
def window(qtbot):
    """A window with a computed route and the replay panel open; closed without asking about unsaved changes."""
    w = MainWindow(sampler())
    w.resize(1300, 900)
    w.show()
    qtbot.waitExposed(w)
    w.canvas.set_zoom(40)
    w.compute_route()
    qtbot.waitUntil(lambda: w.route is not None, timeout=60000)
    w.open_replay()
    qtbot.waitUntil(lambda: w.replaying)
    yield w
    w.replay_panel.pause()
    w.session.mark_saved()
    w.close()
    w.deleteLater()


def pixel(canvas, x: float, y: float) -> QColor:
    image = canvas.viewport().grab().toImage()
    return image.pixelColor(canvas.to_view(x, y).toPoint())


def click(canvas, x: float, y: float) -> None:
    point = QPointF(canvas.to_view(x, y))
    for kind, button, buttons in ((QEvent.Type.MouseButtonPress, LEFT, LEFT),
                                  (QEvent.Type.MouseButtonRelease, LEFT, NONE)):
        event = QMouseEvent(kind, point, canvas.viewport().mapToGlobal(point), button, buttons,
                            Qt.KeyboardModifier.NoModifier)
        QApplication.sendEvent(canvas.viewport(), event)


def middle(canvas) -> QPointF:
    """The grid point in the middle of the canvas."""
    return canvas.to_grid(QPointF(canvas.viewport().width() / 2, canvas.viewport().height() / 2))


def close(a: QPointF, b: QPointF, cells: float = 0.05) -> bool:
    return abs(a.x() - b.x()) <= cells and abs(a.y() - b.y()) <= cells


def near(a: QColor, b: QColor, tolerance: int = 40) -> bool:
    return all(abs(u - v) <= tolerance for u, v in zip(a.getRgb()[:3], b.getRgb()[:3]))


def test_the_panel_opens_on_the_route_before_its_first_step(window):
    panel = window.replay_panel
    replay = panel.replay
    assert replay is not None and replay.route is window.route
    assert panel.position == 0 and panel.slider.maximum() == len(replay)
    assert panel.counter.text() == f"0 / {len(replay)}"
    assert panel.status.text().startswith("Before the first step:")
    assert panel.model.rowCount() == len(replay) and panel.model.columnCount() == len(COLUMNS) == 9
    assert window.canvas.replay is replay and not window.back_canvas.isVisible()
    assert window.replay_action.isChecked() and window.replay_action.shortcut().toString() == "Ctrl+R"


def test_step_buttons_slider_and_table_move_together(window, qtbot):
    panel = window.replay_panel
    qtbot.mouseClick(panel.next_button, LEFT)
    qtbot.mouseClick(panel.next_button, LEFT)
    assert panel.position == 2 and panel.slider.value() == 2 and window.canvas.replay_position == 2
    assert panel.table.currentIndex().row() == 1
    assert panel.status.text().startswith("Step 2 of ") and "stitch 1 of 6" in panel.status.text()
    qtbot.mouseClick(panel.previous_button, LEFT)
    assert panel.position == 1
    panel.slider.setValue(7)
    assert panel.position == 7 and panel.table.currentIndex().row() == 6
    panel.table.setCurrentIndex(panel.model.index(3, 2))  # a click on a row jumps to its step
    assert panel.position == 4 and panel.slider.value() == 4
    qtbot.mouseClick(panel.last_button, LEFT)
    assert panel.position == len(panel.replay)
    qtbot.mouseClick(panel.next_button, LEFT)
    assert panel.position == len(panel.replay)  # no further
    qtbot.mouseClick(panel.first_button, LEFT)
    assert panel.position == 0 and not panel.table.selectionModel().hasSelection()


def test_the_table_writes_steps_as_the_pdf_does(window):
    model = window.replay_panel.model
    replay = window.replay_panel.replay
    header = [model.headerData(c, Qt.Orientation.Horizontal) for c in range(model.columnCount())]
    assert header == ["Step", "Stitch", "Thread", "Kind", "Colour", "From", "To", "Cost", "Flags"]
    assert [model.text(0, c) for c in range(9)] == ["1", "", "1", "thread start", "Red", "(1, 0)", "", "", ""]
    assert [model.text(1, c) for c in range(9)] == [
        "2", "1", "1", "front stitch (diagonal)", "Red", "(1, 0)", "(0, 1)", "", "",
    ]
    jump = next(i for i, s in enumerate(replay.steps) if s.cost > 1)
    assert model.text(jump, 8) == "long jump" and model.text(jump, 7) == str(replay.steps[jump].cost)
    blue = replay.colour_starts[1]
    assert model.text(blue, 4) == "Blue" and model.text(blue, 8) == "colour change"
    assert model.data(model.index(1, 0), Qt.ItemDataRole.ToolTipRole) == replay.describe(2, {"red": "Red", "blue": "Blue"})


def test_jumps_by_thread_and_colour(window, qtbot):
    panel = window.replay_panel
    replay = panel.replay
    assert len(replay.colour_starts) == 2
    qtbot.mouseClick(panel.next_colour_button, LEFT)
    assert panel.position == 1
    qtbot.mouseClick(panel.next_colour_button, LEFT)
    blue = replay.colour_starts[1] + 1
    assert panel.position == blue and replay.current(blue).kind is NeedleStepKind.THREAD_START
    assert "in a new colour" in panel.status.text()
    qtbot.mouseClick(panel.next_colour_button, LEFT)
    assert panel.position == len(replay)  # past the last colour: the end
    qtbot.mouseClick(panel.previous_colour_button, LEFT)
    assert panel.position == blue
    qtbot.mouseClick(panel.previous_thread_button, LEFT)
    assert panel.position == 1
    qtbot.mouseClick(panel.next_thread_button, LEFT)
    assert panel.position == blue
    window.route_panel.threadSelected.emit(0)  # a thread chosen in the route panel: its start
    assert panel.position == 1


def test_play_runs_to_the_end_and_again_from_the_start(window, qtbot):
    panel = window.replay_panel
    panel.set_speed(500)
    panel.play()
    assert panel.playing
    qtbot.waitUntil(lambda: not panel.playing, timeout=10000)
    assert panel.position == len(panel.replay)
    panel.set_speed(2)
    panel.toggle_play()  # at the end, play starts again
    assert panel.playing and panel.position == 0
    qtbot.waitUntil(lambda: panel.position >= 1, timeout=5000)
    panel.toggle_play()
    assert not panel.playing
    stopped = panel.position
    qtbot.wait(700)
    assert panel.position == stopped


def test_the_canvas_draws_the_steps_done_and_the_needle(window, qtbot):
    canvas, panel = window.canvas, window.replay_panel
    replay = panel.replay
    under = replay.steps[1]  # the first front stitch: the under diagonal of the cross at (0, 0)
    mid = (0.65, 0.35)  # on the under diagonal "/", off the over one
    panel.set_position(1)
    before = pixel(canvas, *mid)
    panel.set_position(2)
    qtbot.wait(10)
    assert near(pixel(canvas, (under.p1.x * 3 + under.p2.x) / 4, (under.p1.y * 3 + under.p2.y) / 4), HIGHLIGHT)
    hole, side = replay.needle(2)
    assert side is Side.BACK and pixel(canvas, hole.x, hole.y) == QColor("#ffffff")  # hollow: at the back
    panel.set_position(3)  # the stitch done is drawn in red now, darker than the faded chart under it
    done = pixel(canvas, *mid)
    assert done.red() > done.green() + 60 and done.lightness() < before.lightness()
    panel.set_position(1)
    hole, side = replay.needle(1)
    assert side is Side.FRONT and near(pixel(canvas, hole.x, hole.y), NEEDLE)  # filled: on the front


def test_the_back_view_shows_travel_solid(window, qtbot):
    canvas, panel = window.canvas, window.replay_panel
    replay = panel.replay
    jump = next(i for i, s in enumerate(replay.steps) if s.cost > 1)  # a unit of the long jump
    step = replay.steps[jump]
    middle = ((step.p1.x + step.p2.x) / 2, (step.p1.y + step.p2.y) / 2)
    panel.set_position(jump + 3)
    panel.set_view(ReplayView.BACK)
    assert canvas.replay_side is Side.BACK
    assert near(pixel(canvas, *middle), QColor(MOVE_COLOURS["long_jump"]), 50)


def test_split_view_shows_the_back_beside_the_front_in_step(window, qtbot):
    panel = window.replay_panel
    panel.set_view(ReplayView.SPLIT)
    back = window.back_canvas
    assert back.isVisible() and back.replay is panel.replay and back.replay_side is Side.BACK
    assert window.canvas.replay_side is Side.FRONT and back.read_only
    panel.set_position(5)
    assert back.replay_position == 5
    window.canvas.set_zoom(25)
    assert back.cell_px == 25
    window.canvas.set_zoom(80)
    window.canvas.horizontalScrollBar().setValue(window.canvas.horizontalScrollBar().maximum() // 2)
    assert back.cell_px == 80 and close(middle(back), middle(window.canvas))
    back.set_zoom(33)
    assert window.canvas.cell_px == 33
    panel.set_view(ReplayView.FRONT)
    assert not back.isVisible()


def test_the_back_turned_over_left_to_right(window, qtbot):
    canvas, panel = window.canvas, window.replay_panel
    replay = panel.replay
    width = window.project.width
    jump = next(i for i, s in enumerate(replay.steps) if s.cost > 1)
    step = replay.steps[jump]
    mid = ((step.p1.x + step.p2.x) / 2, (step.p1.y + step.p2.y) / 2)
    panel.set_position(jump + 3)
    panel.set_view(ReplayView.BACK)
    canvas.set_zoom(80)
    canvas.scroll_to(QPointF(3, 2))
    before = middle(canvas)
    panel.set_back_turn(BackTurn.SIDEWAYS)
    assert canvas.mirrors == (True, False) and close(middle(canvas), before)  # the hole in the middle stays
    assert canvas.to_view(0, 0).x() > canvas.to_view(width, 0).x()
    assert near(pixel(canvas, *mid), QColor(MOVE_COLOURS["long_jump"]), 50)  # drawn where the turned grid has it
    view = canvas.to_view(*mid)
    assert close(canvas.to_grid(view), QPointF(*mid), 0.001)
    click(canvas, *mid)  # a click on the turned back picks the travel there
    assert panel.position == replay.nearest(*mid, Side.BACK) and replay.current(panel.position).cost > 1
    assert canvas.describe(canvas.to_view(5.5, 0.5)).startswith("column 6, row 1; full cross Red")
    assert canvas.cell_at(canvas.to_view(0.5, 0.5)) == (0, 0)
    panel.set_view(ReplayView.FRONT)
    assert canvas.mirrors == (False, False)  # the front is never turned
    panel.set_view(ReplayView.BACK)
    window.replay_dock.hide()
    assert canvas.mirrors == (False, False) and close(middle(canvas), before)  # editing: the chart as drawn
    canvas.tool = Tool.PAINT
    canvas.colour_id = "blue"
    click(canvas, 3.5, 2.5)
    assert window.project.cell_at(3, 2).colour_id == "blue"


def test_the_back_turned_over_top_to_bottom_beside_the_front(window, qtbot):
    panel, back = window.replay_panel, window.back_canvas
    panel.set_back_turn(BackTurn.UPSIDE_DOWN)
    panel.set_view(ReplayView.SPLIT)
    assert back.mirrors == (False, True) and window.canvas.mirrors == (False, False)
    assert back.to_view(0, 0).y() > back.to_view(0, window.project.height).y()
    window.resizeDocks([window.replay_dock], [560], Qt.Orientation.Vertical)  # leave the grid too tall to fit
    window.canvas.set_zoom(80)
    qtbot.waitUntil(lambda: back.verticalScrollBar().maximum() > 0)
    window.canvas.show_location(Hole(5, 1))
    assert close(middle(back), middle(window.canvas))  # both sides on the same hole, the back turned
    back.verticalScrollBar().setValue(0)  # the bottom of the turned back: the front scrolls to its bottom too
    assert close(middle(back), middle(window.canvas))
    assert window.canvas.verticalScrollBar().value() == window.canvas.verticalScrollBar().maximum()


def test_clicks_pick_a_step_and_never_edit_while_replaying(window, qtbot):
    canvas, panel = window.canvas, window.replay_panel
    canvas.tool = Tool.PAINT
    cells = set(window.project.cells)
    click(canvas, 0.5, 0.5)  # the centre of the first red cross: on both diagonals, the earlier one
    assert set(window.project.cells) == cells and window.route is not None
    assert panel.position == 2
    click(canvas, 4.5, 2.5)  # nothing there
    assert panel.position == 2 and set(window.project.cells) == cells
    canvas.setFocus()
    qtbot.keyClick(canvas, Qt.Key.Key_Right)
    assert panel.position == 3
    qtbot.keyClick(canvas, Qt.Key.Key_End)
    assert panel.position == len(panel.replay)
    window.replay_panel.set_view(ReplayView.SPLIT)
    click(window.back_canvas, 0.5, 2.5)  # the back canvas only shows: still no edit
    assert set(window.project.cells) == cells


def test_an_edit_stops_the_replay_and_undo_brings_it_back(window, qtbot):
    panel = window.replay_panel
    replay = panel.replay
    panel.set_position(6)
    panel.play()
    window.replay_dock.hide()
    assert not window.replaying and window.canvas.replay is None and not panel.playing
    window.session.paint([(7, 3)], "blue")  # with the panel closed, the canvas edits again
    window.open_replay()
    assert window.route is None and panel.replay is None and window.canvas.replay is None
    assert not panel.next_button.isEnabled() and "changed since the last route" in panel.status.text()
    window.undo()
    assert window.route is replay.route and panel.replay is replay and panel.position == 6
    assert window.canvas.replay is replay and window.canvas.replay_position == 6
    window.compute_route()
    qtbot.waitUntil(lambda: window.route is not None and window.route is not replay.route, timeout=60000)
    window.session.paint([(7, 3)], "blue")
    window.compute_route()
    qtbot.waitUntil(lambda: window.route is not None, timeout=60000)
    assert panel.replay is not replay and panel.position == 0  # a new route starts at the beginning


def test_without_a_route_the_panel_says_so(qtbot):
    w = MainWindow(sampler())
    w.show()
    qtbot.waitExposed(w)
    panel = w.open_replay()
    assert panel.replay is None and w.canvas.replay is None and not panel.play_button.isEnabled()
    assert "No route yet" in panel.status.text()
    w.close()
    w.deleteLater()


# -- the last stitch in the middle (amendment 24) ---------------------------------------


@pytest.fixture
def wide(qtbot):
    """A grid too large for the view at 60 px a cell: red crosses at the top-left corner and in the middle, blue at
    the bottom-right corner; the replay panel open, the last stitch not yet followed."""
    p = Project(30, 20, name="Wide", colours=[RED, BLUE], route_settings=RouteSettings(thread_break_cost=40))
    for x, y, colour in ((0, 0, "red"), (1, 0, "red"), (14, 9, "red"), (15, 9, "red"), (15, 10, "red"),
                         (29, 19, "blue")):
        p.set_cell(x, y, colour)
    w = MainWindow(p)
    w.resize(1300, 900)
    w.show()
    qtbot.waitExposed(w)
    w.compute_route()
    qtbot.waitUntil(lambda: w.route is not None, timeout=60000)
    w.open_replay()
    qtbot.waitUntil(lambda: w.replaying)
    w.canvas.set_zoom(60)
    yield w
    w.replay_panel.pause()
    w.session.mark_saved()
    w.close()
    w.deleteLater()


def step_middle(replay, position: int) -> QPointF:
    step = replay.current(position)
    end = step.p2 or step.p1
    return QPointF((step.p1.x + end.x) / 2, (step.p1.y + end.y) / 2)


def position_where(replay, test) -> int:
    return next(p for p in range(1, len(replay) + 1) if test(step_middle(replay, p)))


def in_the_middle(point: QPointF) -> bool:
    return 12 <= point.x() <= 18 and 7 <= point.y() <= 13


def drag(canvas, start: QPointF, offset: QPointF, button=LEFT) -> None:
    """Press at viewport point ``start``, move by ``offset`` in four moves and let go."""
    def send(kind, point, which, buttons):
        event = QMouseEvent(kind, point, canvas.viewport().mapToGlobal(point), which, buttons,
                            Qt.KeyboardModifier.NoModifier)
        QApplication.sendEvent(canvas.viewport(), event)

    send(QEvent.Type.MouseButtonPress, start, button, button)
    for i in range(1, 5):
        send(QEvent.Type.MouseMove, start + offset * (i / 4), NONE, button)
    send(QEvent.Type.MouseButtonRelease, start + offset, button, NONE)


def wheel(canvas, steps: int, modifiers=Qt.KeyboardModifier.NoModifier) -> None:
    point = QPointF(20, 20)
    event = QWheelEvent(point, canvas.viewport().mapToGlobal(point), QPoint(), QPoint(0, 120 * steps), NONE,
                        modifiers, Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(canvas.viewport(), event)


def scroll(canvas) -> tuple[int, int]:
    return canvas.horizontalScrollBar().value(), canvas.verticalScrollBar().value()


def test_the_last_stitch_stays_in_the_middle_at_any_zoom(wide, qtbot):
    canvas, panel = wide.canvas, wide.replay_panel
    replay = panel.replay
    middle_step = position_where(replay, in_the_middle)
    canvas.scroll_to(QPointF(0, 0))
    before = scroll(canvas)
    panel.set_position(middle_step)
    assert scroll(canvas) == before  # not followed: the view stays put
    panel.set_follow(True)
    assert close(middle(canvas), step_middle(replay, middle_step))
    panel.next()
    assert close(middle(canvas), step_middle(replay, middle_step + 1))
    canvas.set_zoom(45, QPointF(0, 0))  # zoomed about a corner, the stitch still stays in the middle
    assert close(middle(canvas), step_middle(replay, middle_step + 1))
    wheel(canvas, 1, Qt.KeyboardModifier.ControlModifier)
    assert canvas.cell_px > 45 and close(middle(canvas), step_middle(replay, middle_step + 1))
    canvas.zoom_in()
    assert close(middle(canvas), step_middle(replay, middle_step + 1))
    # At the top-left corner the view goes as far as it can: the stitch is as near the middle as the edges allow.
    corner = position_where(replay, lambda m: m.x() < 2 and m.y() < 1)
    panel.set_position(corner)
    assert scroll(canvas) == (0, 0)
    view = canvas.to_view(step_middle(replay, corner).x(), step_middle(replay, corner).y())
    assert view.x() < canvas.viewport().width() / 2 and view.y() < canvas.viewport().height() / 2
    far = position_where(replay, lambda m: m.x() > 28)
    panel.set_position(far)
    assert scroll(canvas) == (canvas.horizontalScrollBar().maximum(), canvas.verticalScrollBar().maximum())
    panel.set_follow(False)
    panel.set_position(middle_step)
    assert scroll(canvas) == (canvas.horizontalScrollBar().maximum(), canvas.verticalScrollBar().maximum())


def test_paused_the_view_drags_and_the_next_step_brings_the_stitch_back(wide, qtbot):
    canvas, panel = wide.canvas, wide.replay_panel
    replay = panel.replay
    middle_step = position_where(replay, in_the_middle)
    panel.set_follow(True)
    panel.set_position(middle_step)
    before = scroll(canvas)
    drag(canvas, QPointF(300, 200), QPointF(-120, -80))  # a plain left drag pans; it picks no step
    assert scroll(canvas) == (before[0] + 120, before[1] + 80) and panel.position == middle_step
    moved = middle(canvas)
    canvas.set_zoom(canvas.cell_px)  # moved by hand, a zoom keeps the view where it was put
    assert close(middle(canvas), moved)
    panel.next()
    assert close(middle(canvas), step_middle(replay, middle_step + 1))
    wheel(canvas, -2)  # so does a scroll of the wheel, until the next step
    assert not close(middle(canvas), step_middle(replay, middle_step + 1))
    panel.previous()
    assert close(middle(canvas), step_middle(replay, middle_step))
    click(canvas, 0.5, 0.5)  # a click still picks the step there, and the view goes to it
    assert panel.position == replay.nearest(0.5, 0.5, Side.FRONT) and scroll(canvas) == (0, 0)


def test_while_playing_the_view_stays_with_the_stitch(wide, qtbot):
    canvas, panel = wide.canvas, wide.replay_panel
    replay = panel.replay
    start = position_where(replay, in_the_middle)
    panel.set_follow(True)
    panel.set_position(start)
    panel.set_speed(5)
    panel.play()
    assert canvas.locked and not canvas.horizontalScrollBar().isEnabled()
    drag(canvas, QPointF(300, 200), QPointF(-120, -80))
    drag(canvas, QPointF(300, 200), QPointF(-120, -80), Qt.MouseButton.MiddleButton)
    wheel(canvas, -2)
    assert close(middle(canvas), step_middle(replay, panel.position))  # nothing moves the view by hand
    canvas.set_zoom(40, QPointF(0, 0))
    assert close(middle(canvas), step_middle(replay, panel.position))
    qtbot.waitUntil(lambda: panel.position >= start + 2, timeout=5000)
    assert close(middle(canvas), step_middle(replay, panel.position))
    panel.pause()
    assert not canvas.locked and canvas.horizontalScrollBar().isEnabled()
    before = scroll(canvas)
    drag(canvas, QPointF(300, 200), QPointF(-60, -40))
    assert scroll(canvas) == (before[0] + 60, before[1] + 40)
    panel.set_follow(False)
    panel.play()
    assert not canvas.locked  # not followed, playing leaves the view free
    panel.pause()
    wide.replay_dock.hide()
    assert not canvas.locked and canvas.horizontalScrollBar().isEnabled()


def test_both_sides_follow_the_stitch_with_the_back_turned_over(wide, qtbot):
    canvas, panel, back = wide.canvas, wide.replay_panel, wide.back_canvas
    replay = panel.replay
    panel.set_back_turn(BackTurn.SIDEWAYS)
    panel.set_view(ReplayView.SPLIT)
    total = sum(wide.views.sizes())
    wide.views.setSizes([total - total // 4, total // 4])  # sides of different widths meet their edges elsewhere
    qtbot.waitUntil(lambda: canvas.viewport().width() > 2 * back.viewport().width())
    panel.set_follow(True)
    middle_step = position_where(replay, in_the_middle)
    panel.set_position(middle_step)
    assert close(middle(canvas), step_middle(replay, middle_step))
    assert close(middle(back), step_middle(replay, middle_step))
    # Near the left edge, on the first row: the wide front goes as far as its left edge allows; the narrow back,
    # turned over, still has room to put the stitch in the middle of its width. Both are at the top. A zoom on one
    # side keeps each side on the stitch as well as it can, not on the hole in the other side's middle.
    corner = position_where(replay, lambda m: m.x() < 2 and m.y() < 1)
    stitch = step_middle(replay, corner)
    for zoom in (None, 75, 70):
        if zoom is not None:
            canvas.set_zoom(zoom)
            assert back.cell_px == zoom
        else:
            panel.set_position(corner)
        assert canvas.horizontalScrollBar().value() == 0
        assert abs(middle(back).x() - stitch.x()) <= 0.05
        assert canvas.verticalScrollBar().value() == back.verticalScrollBar().value() == 0
    back.set_zoom(60)
    assert canvas.cell_px == 60 and canvas.horizontalScrollBar().value() == 0
    assert abs(middle(back).x() - stitch.x()) <= 0.05
    panel.set_position(middle_step)
    drag(canvas, QPointF(200, 200), QPointF(-90, 0))  # paused: moved by hand, the back takes the front's middle
    assert close(middle(back), middle(canvas))
