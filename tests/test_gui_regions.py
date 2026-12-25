"""The selection and the regions in the GUI (SPEC amendment 28): the selection tools, the regions panel, "Route
selection" and a route by regions in the route panel.

Driven with pytest-qt on the offscreen platform; skipped when PySide6 or pytest-qt is not installed.
"""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pytestqt")

from PySide6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QKeyEvent, QMouseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox  # noqa: E402
from support import BLUE, RED, H  # noqa: E402

from stitchroute.core.invariants import validate_route  # noqa: E402
from stitchroute.core.model import (  # noqa: E402
    Ornament,
    OrnamentKind,
    Project,
    Region,
    RepeatAxis,
    RepeatKind,
    Stretch,
)
from stitchroute.gui.canvas import LAYERS, Tool  # noqa: E402
from stitchroute.gui.main_window import MainWindow  # noqa: E402
from stitchroute.routing.regions import selection_project  # noqa: E402

LEFT, RIGHT, NONE = Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton, Qt.MouseButton.NoButton
SHIFT, ALT, PLAIN = Qt.KeyboardModifier.ShiftModifier, Qt.KeyboardModifier.AltModifier, Qt.KeyboardModifier.NoModifier

#: An A-like shape, an O with a hollow middle, and a lone blue cross two rows under the A.
PAGE = [
    "..r.....rrrr...",
    ".r.r....r..r...",
    ".rrr....r..r...",
    ".r.r....rrrr...",
    "...............",
    "..b............",
]
A_CELLS = {(2, 0), (1, 1), (3, 1), (1, 2), (2, 2), (3, 2), (1, 3), (3, 3)}
A_SHAPE = A_CELLS | {(2, 1)}  # with the cell it closes in


def page() -> Project:
    p = Project(len(PAGE[0]), len(PAGE), name="Letters", colours=[RED, BLUE])
    for y, row in enumerate(PAGE):
        for x, ch in enumerate(row):
            if ch != ".":
                p.set_cell(x, y, "red" if ch == "r" else "blue")
    p.add_ornament(Ornament("o1", OrnamentKind.ORTHOGONAL, "blue", H(8, 4), H(9, 4)))
    return p


def box(x0: int, y0: int, x1: int, y1: int) -> frozenset:
    return frozenset((x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1))


@pytest.fixture
def window(qtbot):
    w = MainWindow(page())
    w.resize(1300, 800)
    w.show()
    qtbot.waitExposed(w)
    w.canvas.set_zoom(30)
    yield w
    w.session.mark_saved()
    w.close()
    w.deleteLater()


def at(w, x: float, y: float) -> QPointF:
    return w.canvas.to_view(x, y)


def send(w, kind, point: QPointF, button, buttons, modifiers=PLAIN) -> None:
    event = QMouseEvent(kind, point, w.canvas.viewport().mapToGlobal(point), button, buttons, modifiers)
    QApplication.sendEvent(w.canvas.viewport(), event)


def drag(w, cells: list[tuple[float, float]], button=LEFT, modifiers=PLAIN) -> None:
    """Press in the middle of the first cell, move through the others' middles, release at the last."""
    points = [at(w, x + 0.5, y + 0.5) for x, y in cells]
    send(w, QEvent.Type.MouseButtonPress, points[0], button, button, modifiers)
    for p in points[1:]:
        send(w, QEvent.Type.MouseMove, p, NONE, button, modifiers)
    send(w, QEvent.Type.MouseButtonRelease, points[-1], button, NONE, modifiers)


def key(w, which) -> None:
    for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        QApplication.sendEvent(w.canvas, QKeyEvent(kind, which, PLAIN))


# -- the selection tools --------------------------------------------------------------


def test_the_selection_tools_mark_cells_without_editing(window):
    w = window
    state = w.session.state
    w.set_tool(Tool.SELECT_RECTANGLE)
    drag(w, [(0, 0), (2, 1), (4, 3)])
    assert w.canvas.selection == box(0, 0, 4, 3)
    drag(w, [(7, 0), (12, 4)], modifiers=SHIFT)  # Shift adds
    assert w.canvas.selection == box(0, 0, 4, 3) | box(7, 0, 12, 4)
    drag(w, [(0, 0), (4, 0)], modifiers=ALT)  # Alt takes away
    assert w.canvas.selection == box(0, 1, 4, 3) | box(7, 0, 12, 4)
    drag(w, [(7, 0), (12, 4)], button=RIGHT)  # so does the right button
    assert w.canvas.selection == box(0, 1, 4, 3)
    drag(w, [(10, 5), (11, 5)])  # a press alone replaces
    assert w.canvas.selection == box(10, 5, 11, 5)

    w.set_tool(Tool.SELECT_LASSO)
    drag(w, [(-0.4, -0.4), (4.4, -0.4), (4.4, 3.4), (-0.4, 3.4)])  # around the A's box, cell middles inside
    assert w.canvas.selection == box(0, 0, 4, 3)

    w.set_tool(Tool.SELECT_BRUSH)
    w.brush_size_box.setCurrentIndex(w.brush_size_box.findData(2))
    w.canvas.set_selection(frozenset())
    drag(w, [(8, 1), (10, 1)])  # a 2 x 2 brush reaches a cell right and down, and adds without Shift
    assert w.canvas.selection == box(8, 1, 11, 2)
    drag(w, [(8, 1)], button=RIGHT)
    assert w.canvas.selection == box(10, 1, 11, 2)

    w.set_tool(Tool.SELECT_SHAPE)
    w.gap_box.setValue(0)
    drag(w, [(2, 2)])
    assert w.canvas.selection == frozenset(A_SHAPE)
    w.gap_box.setValue(1)  # the dot two rows down joins the A
    drag(w, [(1, 1)])
    assert w.canvas.selection == frozenset(A_SHAPE | {(2, 5)})
    drag(w, [(9, 1)], modifiers=SHIFT)  # the O with its hollow middle, added
    assert box(8, 0, 11, 3) <= w.canvas.selection

    key(w, Qt.Key.Key_Escape)
    assert w.canvas.selection == frozenset()
    w.select_all_action.trigger()
    assert len(w.canvas.selection) == 15 * 6 and w.route_panel.compute_selection.isEnabled()
    assert w.route_panel.compute_selection.text() == "Route selection (90 cells)"
    w.select_none_action.trigger()
    assert not w.canvas.selection and not w.route_panel.compute_selection.isEnabled()
    assert w.session.state == state and not w.session.dirty  # selecting is no edit


def test_the_canvas_draws_the_selection_and_the_regions(window):
    w = window
    w.project.regions = [Region("A", box(0, 0, 4, 3))]
    w.session.listeners[0]()
    w.canvas.set_selection(box(7, 0, 12, 4))
    w.set_tool(Tool.SELECT_LASSO)
    send(w, QEvent.Type.MouseButtonPress, at(w, 1, 1), LEFT, LEFT)
    send(w, QEvent.Type.MouseMove, at(w, 3, 1), NONE, LEFT)
    send(w, QEvent.Type.MouseMove, at(w, 3, 3), NONE, LEFT)
    assert not w.canvas.grab().isNull()  # draws the lasso being dragged, the selection and the region
    send(w, QEvent.Type.MouseButtonRelease, at(w, 3, 3), LEFT, NONE)
    assert "regions" in LAYERS and w.layer_actions["regions"].isChecked()
    w.layer_actions["regions"].trigger()
    assert not w.canvas.layers["regions"]
    w.canvas.hovered.emit("")
    assert "region A" in w.canvas.describe(QPointF(at(w, 2.5, 2.5)))


# -- the regions panel ------------------------------------------------------------------


def test_regions_are_made_named_and_undone(window, monkeypatch):
    w = window
    panel = w.region_panel
    assert not panel.new_button.isEnabled()
    w.canvas.set_selection(box(0, 0, 4, 3))
    assert panel.new_button.isEnabled() and "20 cell(s) selected" in panel.selection_note.text()
    asked, answers, warnings = [], ["A", "B"], []

    def get_text(parent, title, label, text=""):
        asked.append(text)
        return answers.pop(0), True

    monkeypatch.setattr(QInputDialog, "getText", get_text)
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args[2]))
    panel.new_button.click()
    assert asked == ["1"]  # the name offered for the first region
    assert w.project.regions == (Region("A", box(0, 0, 4, 3)),)
    assert panel.list.item(0).text() == "A: 8 crosses" and panel.current == 0
    assert w.undo_action.text() == "&Undo New region"
    assert w.canvas.current_region == 0

    w.canvas.set_selection(box(7, 0, 12, 4))
    panel.new_button.click()
    assert asked[-1] == "B"  # the letter after the last one
    assert panel.list.item(1).text() == "B: 12 crosses, 1 ornament(s)"
    assert panel.list.item(1).toolTip().startswith("Routed 2nd; 30 cells")
    assert "1 stitch(es) are in no region" in panel.note.text()  # the dot
    w.canvas.set_selection({(2, 5)})
    assert w.add_to_region(0)
    assert w.project.regions[0].cells == box(0, 0, 4, 3) | {(2, 5)}
    w.canvas.set_selection(box(7, 0, 12, 4))
    assert w.remove_from_regions()
    assert [r.name for r in w.project.regions] == ["A"]
    assert "gone: region(s) B" in w.statusBar().currentMessage()
    w.undo_action.trigger()
    assert [r.name for r in w.project.regions] == ["A", "B"]

    assert w.rename_region(1, "Б")
    assert not w.new_region("Б") and len(w.project.regions) == 2
    assert warnings == ["there is a region named 'Б' already"]
    assert w.move_region(1, -1) and [r.name for r in w.project.regions] == ["Б", "A"]
    assert panel.current == 0 and not panel.up_button.isEnabled() and panel.down_button.isEnabled()
    assert not w.move_region(0, -1)
    w.select_region(1)
    assert w.canvas.selection == box(0, 0, 4, 3) | {(2, 5)}
    assert w.delete_region(0) and [r.name for r in w.project.regions] == ["A"]
    for _ in range(4):
        w.undo_action.trigger()
    assert [r.name for r in w.project.regions] == ["A", "B"]


def test_split_into_regions_numbers_the_shapes(window, monkeypatch):
    w = window
    monkeypatch.setattr(QInputDialog, "getInt", lambda *args, **kwargs: (0, True))
    w.region_panel.split_button.click()
    assert [r.name for r in w.project.regions] == ["1", "2", "3"]  # the A, the O with its back stitch, the dot
    questions = []

    def no(*args, **kwargs):
        questions.append(args[2])
        return QMessageBox.StandardButton.No

    monkeypatch.setattr(QMessageBox, "question", no)
    w.region_panel.split_button.click()
    assert "has 3 region(s)" in questions[0]
    assert w.split_into_regions(1)
    assert [r.name for r in w.project.regions] == ["1", "2"]  # the dot stays with the A
    assert "Split into 2 regions" in w.statusBar().currentMessage()


# -- routing ----------------------------------------------------------------------------


def test_route_selection_routes_only_the_selected_stitches(qtbot, window, tmp_path):
    w = window
    w.canvas.set_selection(box(7, 0, 12, 4))
    assert w.compute_selection_route()
    qtbot.waitUntil(lambda: w.route is not None, timeout=60000)
    part = selection_project(w.project, box(7, 0, 12, 4))
    assert w.routed == part and validate_route(part, w.route) == ()
    assert {t.colour_id for t in w.route.threads} == {"red", "blue"}
    assert sum(len(t.segments) for t in w.route.threads) == 12 * 2 + 1
    assert "route of the selection is current" in w.route_panel.status.text()
    assert w.export_pdf(tmp_path / "o.pdf")
    w.open_replay()
    assert w.replay_panel.replay is not None and w.replay_panel.replay.route is w.route

    w.canvas.set_selection(box(13, 0, 14, 5))  # empty cells
    assert not w.compute_selection_route()
    assert "holds no stitches" in w.statusBar().currentMessage()
    w.compute_route()
    qtbot.waitUntil(lambda: w.route is not None and w.routed is w.stitched, timeout=60000)
    assert w.route_panel.status.text() == "The route is current."


def test_a_route_by_regions_lists_threads_region_by_region(qtbot, window):
    w = window
    w.session.set_regions([Region("O", box(7, 0, 12, 4)), Region("A", box(0, 0, 4, 3))])
    w.compute_route()
    qtbot.waitUntil(lambda: w.route is not None, timeout=60000)
    tree = w.route_panel.threads
    tops = [tree.topLevelItem(i).text(0) for i in range(tree.topLevelItemCount())]
    assert tops == ["Region O (2)", "Region A (1)", "Outside the regions (1)"]
    o = tree.topLevelItem(0)
    assert [o.child(i).text(0) for i in range(o.childCount())] == ["Red (1)", "Blue (1)"]
    assert o.child(0).child(0).text(0) == "1: first"
    assert [t.region for t in w.route.threads] == ["O", "O", "A", None]


def test_a_pattern_with_open_repeats_has_no_selection(window):
    w = window
    w.canvas.set_selection(box(0, 0, 2, 2))
    w.session.set_stretch(RepeatAxis.ACROSS, Stretch(RepeatAxis.ACROSS, RepeatKind.CLEAN, 0, 8, 3))
    assert w.canvas.selection == frozenset()
    messages = []
    w.canvas.message.connect(messages.append)
    w.set_tool(Tool.SELECT_RECTANGLE)
    drag(w, [(0, 0), (2, 2)])
    assert w.canvas.selection == frozenset() and "without open repeats" in messages[-1]
    assert not w.region_panel.split_button.isEnabled()
    assert "open repeats has no regions" in w.region_panel.selection_note.text()
