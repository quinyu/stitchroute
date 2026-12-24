"""The GUI editor (SPEC 7 and 11): tools on the canvas, undo, the route panel, layers, files and PDF export.

Driven with pytest-qt on the offscreen platform; skipped when PySide6 or pytest-qt is not installed.
"""

import os
import threading
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pytestqt")

from PySide6.QtCore import QEvent, QLineF, QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QMouseEvent, QWheelEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox  # noqa: E402
from support import BLUE, RED  # noqa: E402

from stitchroute.core import serialization  # noqa: E402
from stitchroute.core.errors import RoutingError  # noqa: E402
from stitchroute.core.geometry import Diagonal, Hole, HolePair  # noqa: E402
from stitchroute.core.invariants import validate_route  # noqa: E402
from stitchroute.core.model import (  # noqa: E402
    SYMBOL_SHAPES,
    Colour,
    OpenRepeatRouting,
    OrnamentKind,
    Project,
    Stretch,
    StretchAlign,
)
from stitchroute.editing import RepeatAxis, RepeatKind, SymmetryBrush  # noqa: E402
from stitchroute.gui import route_panel  # noqa: E402
from stitchroute.gui.canvas import Tool  # noqa: E402
from stitchroute.gui.dialogs import ExportPdfDialog, KeptRepeatsDialog  # noqa: E402
from stitchroute.gui.main_window import MainWindow, file_stem, project_stem  # noqa: E402
from stitchroute.gui.symbols import colour_icon, symbol_path  # noqa: E402

LEFT, RIGHT, NONE = Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton, Qt.MouseButton.NoButton


@pytest.fixture
def window(qtbot):
    """A window on an empty 8 x 6 project in red and blue; closed without asking about unsaved changes."""
    w = MainWindow(Project(8, 6, name="Sampler", colours=[RED, BLUE]))
    w.resize(1200, 800)
    w.show()
    qtbot.waitExposed(w)
    w.canvas.set_zoom(30)
    yield w
    w.session.mark_saved()
    w.close()
    w.deleteLater()


def at(w, x: float, y: float) -> QPointF:
    """The viewport point of grid point ``(x, y)`` (a cell's centre is ``x + 0.5``)."""
    return w.canvas.to_view(x, y)


def send(w, kind, point: QPointF, button, buttons) -> None:
    event = QMouseEvent(kind, point, w.canvas.viewport().mapToGlobal(point), button, buttons, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(w.canvas.viewport(), event)


def stroke(w, points: list[QPointF], button=LEFT) -> None:
    """Press at the first point, drag through the rest, release at the last."""
    send(w, QEvent.Type.MouseButtonPress, points[0], button, button)
    for p in points[1:]:
        send(w, QEvent.Type.MouseMove, p, NONE, button)
    send(w, QEvent.Type.MouseButtonRelease, points[-1], button, NONE)


def click_cell(w, x: int, y: int, button=LEFT) -> None:
    stroke(w, [at(w, x + 0.5, y + 0.5)], button)


def crosses(w) -> dict:
    return {c.position: c.colour_id for c in w.project.cells}


def wait_for_route(qtbot, w) -> None:
    w.compute_route()
    qtbot.waitUntil(lambda: w.route is not None, timeout=60000)


# -- the smoke test of SPEC 11 --------------------------------------------------------


def test_create_paint_compute_and_export(qtbot, window, tmp_path):
    w = window
    assert w.canvas.colour_id == "red"  # the first palette colour
    stroke(w, [at(w, 1.5, 1.5), at(w, 2.5, 1.5), at(w, 3.5, 1.5)])
    assert crosses(w) == {(1, 1): "red", (2, 1): "red", (3, 1): "red"}
    assert w.windowTitle().startswith("*Sampler")
    assert w.undo_action.text() == "&Undo Full cross"
    w.undo_action.trigger()
    assert crosses(w) == {}
    w.redo_action.trigger()
    assert len(crosses(w)) == 3
    assert not w.export_pdf_action.isEnabled()

    wait_for_route(qtbot, w)
    route = w.route
    assert len(route.threads) == 1 and w.export_pdf_action.isEnabled()
    assert w.route_panel.status.text() == "The route is current."
    assert "1 thread(s), 0 colour change(s)" in w.route_panel.summary.text()
    group = w.route_panel.threads.topLevelItem(0)
    assert group.text(0) == "Red (1)" and group.child(0).text(0) == "1: first"
    assert w.palette_panel.table.item(0, 5).text() == "1"  # the thread key

    pdf = tmp_path / "sampler.pdf"
    assert w.export_pdf(pdf, step_table=True)
    from pypdf import PdfReader

    from stitchroute.export.layout import plan_document

    pages = len(plan_document(w.project, route, step_table=True).pages)
    assert pdf.read_bytes().startswith(b"%PDF") and len(PdfReader(pdf).pages) == pages
    assert any(p.kind == "steps" for p in plan_document(w.project, route, step_table=True).pages)


# -- tools ----------------------------------------------------------------------------


def test_ornament_tools(window):
    w = window
    w.set_tool(Tool.SLASH)
    click_cell(w, 2, 2)
    (half,) = w.project.diagonal_ornaments_in_cell(2, 2)
    assert half.orientation is Diagonal.SLASH and half.colour_id == "red"
    w.set_tool(Tool.BACKSLASH)
    click_cell(w, 2, 2)  # replaces the other diagonal
    assert [o.orientation for o in w.project.diagonal_ornaments_in_cell(2, 2)] == [Diagonal.BACKSLASH]
    w.set_tool(Tool.EDGE_HORIZONTAL)
    stroke(w, [at(w, 0.5, 4.1), at(w, 1.5, 3.9), at(w, 2.5, 4.2)])  # along hole row 4
    edges = sorted((o.p1.x, o.p1.y, o.p2.x, o.p2.y) for o in w.project.ornaments if o.kind is OrnamentKind.ORTHOGONAL)
    assert edges == [(0, 4, 1, 4), (1, 4, 2, 4), (2, 4, 3, 4)]
    w.set_tool(Tool.EDGE_VERTICAL)
    stroke(w, [at(w, 5.2, 1.5)])  # near the left side of cell (5, 1)
    assert w.project.ornament_at(HolePair(Hole(5, 1), Hole(5, 2))).kind is OrnamentKind.ORTHOGONAL
    stroke(w, [at(w, 1.5, 4.0)], RIGHT)  # the right button removes with the current tool
    w.set_tool(Tool.EDGE_HORIZONTAL)
    stroke(w, [at(w, 1.5, 4.0)], RIGHT)
    assert w.project.ornament_at(HolePair(Hole(1, 4), Hole(2, 4))) is None


def test_fill_tools_and_erase(window):
    w = window
    w.set_tool(Tool.RECTANGLE)
    stroke(w, [at(w, 1.5, 1.5), at(w, 2.5, 2.5), at(w, 3.5, 2.5)])
    assert set(crosses(w)) == {(x, y) for x in range(1, 4) for y in range(1, 3)}
    w.set_tool(Tool.LINE)
    w.palette_panel.select("blue")
    w.canvas.colour_id = "blue"
    stroke(w, [at(w, 0.5, 5.5), at(w, 4.5, 3.5)])
    assert [p for p, c in crosses(w).items() if c == "blue"] == [(4, 3), (2, 4), (3, 4), (0, 5), (1, 5)]
    w.set_tool(Tool.FLOOD)
    click_cell(w, 2, 1)  # the red rectangle becomes blue
    assert all(c == "blue" for c in crosses(w).values())
    w.set_tool(Tool.ERASE)
    stroke(w, [at(w, 1.5, 1.5), at(w, 3.5, 1.5)])
    assert not {(1, 1), (2, 1), (3, 1)} & set(crosses(w))
    w.set_tool(Tool.PAINT)
    click_cell(w, 0, 5, RIGHT)  # the right button erases
    assert (0, 5) not in crosses(w)
    assert w.session.undo_label == "Erase"


def test_the_symmetry_brush_paints_every_image(window):
    w = window
    w.set_brush(SymmetryBrush.BOTH_MIRRORS)
    click_cell(w, 1, 0)
    assert set(crosses(w)) == {(1, 0), (6, 0), (1, 5), (6, 5)}
    w.undo_action.trigger()
    assert crosses(w) == {}
    w.set_brush(SymmetryBrush.HALF_TURN)
    w.set_tool(Tool.BACKSLASH)
    click_cell(w, 0, 0)
    assert {o.diagonal_cell() for o in w.project.ornaments} == {((0, 0), Diagonal.BACKSLASH), ((7, 5), Diagonal.BACKSLASH)}
    quarter = w.brush_box.findData(SymmetryBrush.QUARTER_TURNS)
    assert not w.brush_box.model().item(quarter).isEnabled()  # 8 x 6 is not square
    w.set_project(Project(6, 6, colours=[RED]))
    assert w.brush_box.model().item(quarter).isEnabled()


def test_the_floret_brush_paints_all_eight_eighths_and_shows_its_mirror_lines(window):
    """Amendment 22."""
    w = window
    square_only = [w.brush_box.findData(b) for b in (SymmetryBrush.BOTH_DIAGONALS, SymmetryBrush.FLORET)]
    assert not any(w.brush_box.model().item(i).isEnabled() for i in square_only)  # 8 x 6 is not square
    assert w.brush_box.itemData(square_only[1], Qt.ItemDataRole.ToolTipRole) == "Square grids only"
    w.set_project(Project(7, 7, colours=[RED]))
    assert all(w.brush_box.model().item(i).isEnabled() for i in square_only)
    assert w.canvas.brush_guides() == []
    w.set_brush(SymmetryBrush.FLORET)
    click_cell(w, 1, 0)
    assert set(crosses(w)) == {(1, 0), (5, 0), (1, 6), (5, 6), (0, 1), (6, 5), (6, 1), (0, 5)}
    assert w.canvas.brush_guides() == [QLineF(3.5, 0, 3.5, 7), QLineF(0, 3.5, 7, 3.5), QLineF(0, 0, 7, 7), QLineF(7, 0, 0, 7)]
    w.set_tool(Tool.SLASH)
    click_cell(w, 2, 0)
    assert len(w.project.ornaments) == 8
    w.set_brush(SymmetryBrush.QUARTER_TURNS)
    assert w.canvas.brush_guides() == [QLineF(3.5, 3.5, 3.5, 3.5)]  # no mirror line: the centre it turns about
    w.set_brush(SymmetryBrush.FLORET)
    w.set_project(Project(8, 6, colours=[RED]))
    assert w.brush_box.currentData() is SymmetryBrush.OFF and w.canvas.brush is SymmetryBrush.OFF


def test_painting_without_a_colour_says_why(window, qtbot):
    w = window
    w.set_project(Project(4, 4))
    assert w.canvas.colour_id is None
    click_cell(w, 1, 1)
    assert crosses(w) == {} and "Add a colour" in w.statusBar().currentMessage()


def test_hovering_describes_the_cell(window):
    w = window
    click_cell(w, 2, 3)
    send(w, QEvent.Type.MouseMove, at(w, 2.5, 3.5), NONE, NONE)
    assert w.hover_label.text() == "column 3, row 4; full cross Red"


# -- the route ------------------------------------------------------------------------


def test_an_edit_makes_the_route_stale_and_undo_brings_it_back(qtbot, window):
    w = window
    click_cell(w, 1, 1)
    wait_for_route(qtbot, w)
    route = w.route
    click_cell(w, 5, 4)
    assert w.route is None and w.canvas.route is None and not w.export_pdf_action.isEnabled()
    assert "changed since the last route" in w.route_panel.status.text()
    w.undo_action.trigger()
    assert w.route is route and w.canvas.route is route


def test_a_route_finished_after_an_edit_is_dropped(qtbot, window, monkeypatch):
    w = window
    click_cell(w, 1, 1)
    release = threading.Event()
    real = route_panel.route_project

    def slow(project, **options):
        release.wait(10)
        return real(project, **options)

    monkeypatch.setattr(route_panel, "route_project", slow)
    w.compute_route()
    assert not w.route_panel.compute.isEnabled()
    click_cell(w, 3, 3)
    release.set()
    w.wait_for_route()
    qtbot.waitUntil(lambda: w.route_panel.compute.isEnabled(), timeout=10000)
    assert w.route is None and "changed while the route was computed" in w.statusBar().currentMessage()


def test_a_routing_error_is_reported(qtbot, window, monkeypatch):
    w = window
    click_cell(w, 1, 1)

    def fail(project, **options):
        raise RoutingError("test_failure", "the test says no")

    monkeypatch.setattr(route_panel, "route_project", fail)
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: shown.append(args[2]))
    w.compute_route()
    w.wait_for_route()
    qtbot.waitUntil(lambda: bool(shown), timeout=10000)
    assert w.route is None and "the test says no" in w.route_panel.status.text()


def test_the_settings_panel_edits_the_project_settings(window):
    w = window
    panel = w.route_panel
    panel.spins["thread_break_cost"].setValue(15)
    panel.over.setCurrentIndex(panel.over.findData(Diagonal.SLASH))
    panel.max_travel.setValue(6)
    settings = w.project.route_settings
    assert (settings.thread_break_cost, settings.over_diagonal, settings.max_travel_length) == (15, Diagonal.SLASH, 6)
    w.undo_action.trigger()
    w.undo_action.trigger()
    assert w.project.route_settings.over_diagonal is Diagonal.BACKSLASH
    assert panel.over.currentData() is Diagonal.BACKSLASH and panel.spins["thread_break_cost"].value() == 15
    assert panel.open_repeats.currentData() is OpenRepeatRouting.UNIT_BY_UNIT
    panel.open_repeats.setCurrentIndex(panel.open_repeats.findData(OpenRepeatRouting.OUT_AND_BACK))
    assert w.project.route_settings.open_repeats is OpenRepeatRouting.OUT_AND_BACK
    w.undo_action.trigger()
    assert panel.open_repeats.currentData() is OpenRepeatRouting.UNIT_BY_UNIT
    panel.open_repeats.setCurrentIndex(panel.open_repeats.findData(OpenRepeatRouting.STENCIL_BY_STENCIL))
    assert w.project.route_settings.open_repeats is OpenRepeatRouting.STENCIL_BY_STENCIL
    assert [panel.open_repeats.itemText(i) for i in range(panel.open_repeats.count())] == [
        "unit by unit",
        "out and back",
        "stencil by stencil",
    ]
    w.undo_action.trigger()
    assert not panel.mode.model().item(1).isEnabled()  # cross_first is reserved


def test_selecting_a_thread_or_a_warning_shows_it(qtbot, window):
    w = window
    for x, y in ((0, 0), (7, 0), (0, 5)):  # far enough apart for thread breaks
        click_cell(w, x, y)
    wait_for_route(qtbot, w)
    assert len(w.route.threads) == 3
    tree = w.route_panel.threads
    second = tree.topLevelItem(0).child(1)
    tree.setCurrentItem(second)
    assert w.canvas.selected_thread == 1
    assert w.canvas.highlight == w.route.threads[1].start_hole
    groups = [w.route_panel.warnings.topLevelItem(i) for i in range(w.route_panel.warnings.topLevelItemCount())]
    (breaks,) = [g for g in groups if g.text(0) == "Thread breaks (2)"]
    w.route_panel.warnings.itemClicked.emit(breaks.child(0), 0)
    assert w.canvas.highlight == w.route.threads[1].start_hole


# -- palette ------------------------------------------------------------------------


def test_palette_buttons(window, monkeypatch):
    w = window
    panel = w.palette_panel
    assert [panel.table.item(r, 0).text() for r in range(panel.table.rowCount())] == ["Red", "Blue"]
    w.session.add_colour(Colour("green", "Green", "#00aa00", "star", "702", "226"))
    assert panel.table.rowCount() == 3
    headers = [panel.table.horizontalHeaderItem(c).text() for c in range(panel.table.columnCount())]
    assert headers[:3] == ["Colour", "DMC", "Anchor"]
    assert [panel.table.item(2, c).text() for c in range(3)] == ["Green", "702", "226"]
    panel.select("green")
    panel.up_button.click()
    assert [c.id for c in w.project.colours] == ["red", "green", "blue"]
    click_cell(w, 1, 1)
    assert crosses(w) == {(1, 1): "green"}
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)
    panel.remove_button.click()
    assert not w.project.has_colour("green") and crosses(w) == {}
    assert w.canvas.colour_id == "red"
    w.undo_action.trigger()
    assert crosses(w) == {(1, 1): "green"}


# -- view ---------------------------------------------------------------------------


def pixel(w, x: float, y: float) -> QColor:
    return w.canvas.viewport().grab().toImage().pixelColor(at(w, x, y).toPoint())


def test_layers_and_symbols(window):
    w = window
    click_cell(w, 2, 2)
    assert pixel(w, 2.5, 2.5) == QColor(RED.rgb)
    w.layer_actions["crosses"].trigger()
    assert pixel(w, 2.5, 2.5) != QColor(RED.rgb)
    w.layer_actions["crosses"].trigger()
    w.symbols_action.trigger()
    corner = pixel(w, 2.1, 2.9)  # the tint behind the symbol, away from it
    assert corner.red() > corner.green() and corner.red() > 200


def test_zoom(window):
    w = window
    w.set_project(Project(100, 100, colours=[RED]))  # larger than the view: a smaller grid stays centred
    c = w.canvas
    c.set_zoom(20)
    before = c.to_grid(QPointF(200, 150))
    wheel = QWheelEvent(
        QPointF(200, 150), c.viewport().mapToGlobal(QPointF(200, 150)), QPoint(0, 0), QPoint(0, 120),
        NONE, Qt.KeyboardModifier.ControlModifier, Qt.ScrollPhase.NoScrollPhase, False,
    )
    QApplication.sendEvent(c.viewport(), wheel)
    assert c.cell_px == pytest.approx(25)
    after = c.to_grid(QPointF(200, 150))
    assert abs(after.x() - before.x()) < 0.1 and abs(after.y() - before.y()) < 0.1
    c.set_zoom(1000)
    assert c.cell_px == 80
    c.zoom_to_fit()
    assert c.cell_px * 100 <= min(c.viewport().width(), c.viewport().height())
    assert "px a cell" in w.zoom_label.text()


def test_every_chart_symbol_has_a_screen_shape(qtbot):
    for shape in SYMBOL_SHAPES:
        assert not symbol_path(shape, 10, 10, 16).isEmpty(), shape
    assert not colour_icon(RED).isNull()
    with pytest.raises(ValueError, match="unknown chart symbol"):
        symbol_path("moon", 0, 0, 10)


# -- files ----------------------------------------------------------------------------


def test_save_open_and_unsaved_changes(window, tmp_path, monkeypatch):
    w = window
    click_cell(w, 1, 1)
    path = tmp_path / "sampler.stitchroute.json"
    assert w.save_to(path)
    assert not w.windowTitle().startswith("*") and path.name in w.windowTitle()
    assert serialization.load(path) == w.project
    click_cell(w, 2, 2)
    answers = [QMessageBox.StandardButton.Cancel]
    monkeypatch.setattr(QMessageBox, "question", lambda *args: answers.pop(0))
    assert not w.confirm_discard()
    answers.append(QMessageBox.StandardButton.Discard)
    assert w.confirm_discard()
    assert w.open_path(path)
    assert crosses(w) == {(1, 1): "red"} and not w.session.can_undo


def test_save_offers_the_project_name_until_the_project_has_a_file(window, qtbot, tmp_path, monkeypatch):
    w = window
    offered = []

    def dialog(parent, caption, suggested, filter):
        offered.append(suggested)
        return "", ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", dialog)
    w.session.set_name("Spring sampler")
    assert not w.save()  # never saved: Save asks where, with the name in properties as the file's
    assert offered == ["Spring sampler.stitchroute.json"]
    w.save_as_dialog()
    assert offered[-1] == "Spring sampler.stitchroute.json"
    click_cell(w, 1, 1)
    wait_for_route(qtbot, w)
    monkeypatch.setattr(ExportPdfDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
    w.export_pdf_dialog()
    w.export_route_dialog()
    assert offered[-2:] == ["Spring sampler.pdf", "Spring sampler.route.json"]
    path = tmp_path / "sampler.v2.stitchroute.json"
    assert w.save_to(path)  # once it has a file, the file's name is offered
    w.export_pdf_dialog()
    w.export_route_dialog()
    assert offered[-2:] == [str(tmp_path / "sampler.v2.pdf"), str(tmp_path / "sampler.v2.route.json")]
    w.session.set_name("Renamed")
    w.save_as_dialog()
    assert offered[-1] == str(path)


def test_file_names_from_project_names():
    assert file_stem("Spring sampler") == "Spring sampler"
    assert file_stem('Roses: red/white?') == "Roses_ red_white_"
    assert file_stem("  Folk panel. ") == "Folk panel" and file_stem(" ... ") == "Untitled"
    assert file_stem("tab\there") == "tab_here" and file_stem("back\\slash") == "back_slash"
    assert project_stem(Path("a/b/Cherries.stitchroute.json")) == "Cherries"
    assert project_stem(Path("Cherries.JSON")) == "Cherries" and project_stem(Path("Cherries.txt")) == "Cherries"
    assert project_stem(Path("my.project.json")) == "my.project"


def test_opening_a_broken_file_is_refused(window, tmp_path, monkeypatch):
    shown = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: shown.append(args[2]))
    path = tmp_path / "broken.json"
    path.write_text("{}")
    assert not window.open_path(path)
    assert shown and window.project.name == "Sampler"


def test_importing_a_picture_starts_a_new_project_named_after_it(window, tmp_path, monkeypatch):
    from test_pictures import TABLE, gif

    path = tmp_path / "gyergyoi 8.gif"
    path.write_bytes(gif((3, 2), (0, 0, 3, 2), TABLE, [1, 0, 1, 2, 1, 1]))  # white, black, red
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(path), ""))
    window.import_picture_dialog()
    p = window.project
    assert (p.name, p.width, p.height) == ("gyergyoi 8", 3, 2)
    assert crosses(window) == {(1, 0): "black", (0, 1): "red"}
    assert window.suggested_path(".stitchroute.json") == Path("gyergyoi 8.stitchroute.json")
    assert not window.session.dirty and not window.session.can_undo
    assert window.statusBar().currentMessage().startswith("Imported gyergyoi 8.gif: 3 x 2 cells, 2 crosses")
    shown = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: shown.append(args[2]))
    path.write_text("nonsense")
    assert not window.import_picture_path(path)
    assert shown == ["gyergyoi 8.gif: not a GIF, PNG or BMP picture (the file does not start like one)"]
    assert window.project is p


# -- cropping -------------------------------------------------------------------------


def test_cropping_without_a_solution_asks_nothing(window, monkeypatch):
    w = window
    click_cell(w, 2, 1)
    click_cell(w, 4, 3)
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: pytest.fail("no warning without a solution"))
    assert w.crop(1, 1, 1, 1)
    assert (w.project.width, w.project.height) == (5, 5) and crosses(w) == {(1, 1): "red", (3, 3): "red"}
    assert w.undo_action.text() == "&Undo Crop" and "Cropped to 5 x 5 cells" in w.statusBar().currentMessage()
    quarter = w.brush_box.findData(SymmetryBrush.QUARTER_TURNS)
    assert w.brush_box.model().item(quarter).isEnabled()  # 5 x 5 is square
    click_cell(w, 0, 0)  # the canvas draws and takes the new grid
    assert crosses(w)[(0, 0)] == "red"
    w.undo_action.trigger()
    w.undo_action.trigger()
    assert (w.project.width, w.project.height) == (8, 6) and crosses(w) == {(2, 1): "red", (4, 3): "red"}
    assert not w.brush_box.model().item(quarter).isEnabled()
    assert not w.crop(1, 2, 2, 3)  # the margins as they are
    assert "nothing to crop" in w.statusBar().currentMessage()


def test_cropping_warns_that_it_deletes_the_solution(qtbot, window, monkeypatch):
    w = window
    click_cell(w, 2, 1)
    wait_for_route(qtbot, w)
    asked = []

    def answer(button):
        def warning(parent, title, text, *rest):
            asked.append(text)
            return button

        return warning

    monkeypatch.setattr(QMessageBox, "warning", answer(QMessageBox.StandardButton.Cancel))
    assert not w.crop(0, 0, 0, 0)
    assert "deletes the needle solution" in asked[0] and w.route is not None and w.project.width == 8
    monkeypatch.setattr(QMessageBox, "warning", answer(QMessageBox.StandardButton.Yes))
    assert w.crop(0, 0, 0, 0)
    assert (w.project.width, w.project.height) == (1, 1) and w.route is None
    assert w.route_panel.status.text() == "The crop deleted the needle solution: compute it again."
    assert not w.export_pdf_action.isEnabled()
    w.undo_action.trigger()
    assert w.project.width == 8 and w.route is None  # undo brings back the pattern, not the solution
    wait_for_route(qtbot, w)
    assert w.route_panel.status.text() == "The route is current."


def test_the_crop_dialog_shows_the_extent_and_the_new_size(window, monkeypatch):
    from stitchroute.gui.dialogs import CropDialog

    w = window
    click_cell(w, 2, 1)
    click_cell(w, 4, 3)
    dialog = CropDialog(w.project, (0, 0, 0, 0), w)
    texts = [label.text() for label in dialog.findChildren(type(w.hover_label))]
    assert any("columns 3 to 5 and rows 2 to 4: 3 x 3 cells" in t for t in texts)
    assert dialog.result_label.text().startswith("New size: 3 x 3 cells (now 8 x 6).")
    dialog.spins["Right"].setValue(3)
    dialog.spins["Bottom"].setValue(2)
    dialog.spins["Top"].setValue(1)
    dialog.spins["Left"].setValue(2)
    assert dialog.padding() == (1, 2, 2, 3)
    assert "That is the grid as it is" in dialog.result_label.text() and not dialog.ok.isEnabled()
    dialog.deleteLater()
    w.set_project(Project(4, 4, colours=[RED]))
    shown = []
    monkeypatch.setattr(QMessageBox, "information", lambda *args: shown.append(args[2]))
    w.crop_dialog()
    assert shown == ["The pattern has no stitches to crop to."]


# -- repeats --------------------------------------------------------------------------


def motif(w) -> None:
    """Red, blue, blue in columns 3-5 of row 2 (from 1), red under the first blue."""
    for x, y, colour in ((2, 1, "red"), (3, 1, "blue"), (4, 1, "blue"), (3, 2, "red")):
        w.session.paint([(x, y)], colour)


def faded(colour: QColor) -> bool:
    """A stitch colour seen through the repeat preview's wash: light, but still the colour."""
    return colour.lightness() > 150 and colour != QColor("#faf7f0")


def test_the_repeat_dialog_previews_the_copies_faded(window):
    w = window
    motif(w)
    d = w.show_repeat_dialog()
    assert w.repeat_action.text() == "R&epeat…"
    assert (d.spec().start, d.spec().end) == (4, 10)  # around the stitches: columns 3-5
    plan, preview = w.canvas.repeat_preview
    assert plan.target_cells() == [(0, 2), (5, 8)]
    assert {c.position: c.colour_id for c in preview.cells if c.y == 1} == {
        (0, 1): "blue", (1, 1): "blue", (2, 1): "red", (3, 1): "blue", (4, 1): "blue",
        (5, 1): "red", (6, 1): "blue", (7, 1): "blue",
    }
    assert len(crosses(w)) == 4  # only a preview
    assert d.summary.text().startswith("Each copy is 3 cells long, as drawn.\nCopies: 1 to the left (1 cut off")
    assert d.start_text.text() == "the line between columns 2 and 3" and d.end_text.text() == "the line between columns 5 and 6"
    assert pixel(w, 3.5, 1.5) == QColor("#0000cc")  # the part repeated, at full strength
    copy = pixel(w, 6.5, 1.5)
    assert faded(copy) and copy.blue() > copy.red()  # a faded blue copy

    d.kind_box.setCurrentIndex(d.kind_box.findData(RepeatKind.FLIPPED))
    d.set_positions(4, 9)  # to the middle of column 5
    assert d.end_text.text() == "the middle of column 5"
    assert w.canvas.repeat_preview[0].target_cells() == [(0, 2), (5, 8)]
    # beside the turning line, on the cross's top stitch (\\): cut by the line, so part of what is repeated, not faded
    assert pixel(w, 4.3, 1.3) == QColor("#0000cc")
    assert faded(pixel(w, 5.3, 1.3))  # the mirror of column 4: blue, faded
    assert "every other one mirrored" in d.summary.text()

    w.undo_action.trigger()  # the red cross in row 3 goes; the preview follows
    assert (3, 2) not in {c.position for c in w.canvas.repeat_preview[1].cells}
    d.reject()
    assert w.repeat_dialog is None and w.canvas.repeat_preview is None and w.canvas.repeat_pick is None


def test_dragging_on_the_canvas_sets_the_positions_and_paints_nothing(window):
    w = window
    motif(w)
    d = w.show_repeat_dialog()
    stroke(w, [at(w, 1.1, 3.5), at(w, 4.0, 3.5), at(w, 6.4, 3.5)])
    assert (d.spec().start, d.spec().end) == (2, 12)  # clean: grid lines only
    assert len(crosses(w)) == 4 and w.undo_action.text() == "&Undo Paint"  # nothing painted
    d.kind_box.setCurrentIndex(d.kind_box.findData(RepeatKind.FLIPPED))
    stroke(w, [at(w, 6.4, 3.5), at(w, 1.1, 3.5)])
    assert (d.spec().start, d.spec().end) == (2, 13)  # flipped: the middle of a cell too
    assert d.start_spin.value() == 1.0 and d.end_spin.value() == 6.5
    d.kind_box.setCurrentIndex(d.kind_box.findData(RepeatKind.CLEAN))
    assert d.spec().end % 2 == 0  # a clean repeat moves the end onto a grid line
    d.set_positions(6, 6)
    assert d.summary.text() == "The repeat's start and end must differ."
    assert not d.apply_button.isEnabled() and w.canvas.repeat_preview is None
    click_cell(w, 6, 4)  # one click without a drag sets nothing
    assert d.spec().start == d.spec().end == 6
    d.reject()
    click_cell(w, 6, 4)
    assert crosses(w)[(6, 4)] == "red"  # the tools work again


def test_a_repeat_is_one_undo_step_and_leaves_the_route_behind(qtbot, window):
    w = window
    motif(w)
    wait_for_route(qtbot, w)
    d = w.show_repeat_dialog()
    d.band_last.setValue(2)  # rows 1-2 only: the red cross in row 3 is not copied
    d.apply_button.click()
    assert w.repeat_dialog is None and w.canvas.repeat_preview is None
    row2 = {x: c for (x, y), c in crosses(w).items() if y == 1}
    assert row2 == {0: "blue", 1: "blue", 2: "red", 3: "blue", 4: "blue", 5: "red", 6: "blue", 7: "blue"}
    assert crosses(w)[(3, 2)] == "red" and len(crosses(w)) == 9
    assert w.undo_action.text() == "&Undo Repeat" and w.route is None
    assert "Repeated: 5 cells" in w.statusBar().currentMessage()
    w.undo_action.trigger()
    assert len(crosses(w)) == 4 and w.route is not None  # undo brings the route back


def test_a_new_project_closes_the_repeat_dialog(window):
    w = window
    motif(w)
    w.show_repeat_dialog()
    w.session.mark_saved()
    w.set_project(Project(5, 5, colours=[RED]))
    assert w.repeat_dialog is None and w.canvas.repeat_preview is None and w.canvas.repeat_pick is None


def purple(colour: QColor) -> bool:
    return colour.blue() > colour.green() + 40 and colour.red() > colour.green() + 15


def test_a_kept_repeat_is_drawn_listed_and_forgotten(window):
    w = window
    motif(w)
    d = w.show_repeat_dialog()
    d.band_last.setValue(2)
    d.apply_button.click()
    (kept,) = w.project.repeats
    assert (kept.start, kept.end, kept.band, kept.extent) == (4, 10, (0, 1), (0, 16))
    assert kept.borders() == (4, 10, 16)  # the part's two ends, then where the last copy meets the edge
    assert purple(pixel(w, 2.0, 0.5)) and purple(pixel(w, 5.0, 1.5))  # solid at the part repeated
    assert not purple(pixel(w, 2.0, 2.5))  # only in its rows
    w.layer_actions["repeats"].trigger()
    assert not purple(pixel(w, 2.0, 0.5))
    w.layer_actions["repeats"].trigger()

    dialog = KeptRepeatsDialog(w)
    assert dialog.list.count() == 1 and dialog.forget.isEnabled()
    assert dialog.list.item(0).text() == (
        "1. Clean across, every 3 columns, in rows 1 to 2\n"
        "The part repeated: from the line between columns 2 and 3 to the line between columns 5 and 6\n"
        "Copies: from the left edge to the right edge"
    )
    dialog.forget.click()
    assert w.project.repeats == () and len(crosses(w)) == 9  # the stitches stay
    assert w.undo_action.text() == "&Undo Forget repeat"
    assert dialog.list.item(0).text().startswith("No repeats are kept") and not dialog.forget.isEnabled()
    assert not purple(pixel(w, 2.0, 0.5))
    w.undo_action.trigger()
    assert w.project.repeats == (kept,)
    w.undo_action.trigger()  # the repeat itself: stitches and kept repeat go together
    assert w.project.repeats == () and len(crosses(w)) == 4
    dialog.deleteLater()


def test_kept_repeats_are_saved_with_the_project(window, tmp_path):
    w = window
    motif(w)
    d = w.show_repeat_dialog()
    d.apply_button.click()
    path = tmp_path / "kept.stitchroute.json"
    assert w.save_to(path)
    again = serialization.load(path)
    assert again.repeats == w.project.repeats and len(again.repeats) == 1


# -- open repeats (amendment 17) ------------------------------------------------------


def bar(w, *stretches: Stretch) -> None:
    """A 6 x 3 bar: a blue end piece in column 1, the part in columns 2-4, a blue end piece in column 5."""
    p = Project(6, 3, name="Bar", colours=[RED, BLUE])
    for y, row in enumerate(("BRRRB.", "BR..B.", "BRRRB.")):
        for x, ch in enumerate(row):
            if ch != ".":
                p.set_cell(x, y, "red" if ch == "R" else "blue")
    p.stretches = stretches
    w.set_project(p)
    w.canvas.set_zoom(30)


PART = Stretch(RepeatAxis.ACROSS, RepeatKind.CLEAN, 2, 8, 3)  # columns 2-4, three times


def diluted(colour: QColor, like: QColor) -> bool:
    """A stitch colour under the copies' white wash: lighter than the colour, still nearest it in hue."""
    return colour.lightness() > like.lightness() + 40 and colour.hue() == pytest.approx(like.hue(), abs=12)


def test_an_open_repeats_copies_are_shown_diluted_between_the_part_and_the_end(window):
    w = window
    bar(w, PART)
    assert (w.canvas.shown.width, w.canvas.shown.height) == (12, 3) and (w.project.width, w.project.height) == (6, 3)
    assert pixel(w, 1.5, 0.5) == QColor(RED.rgb)  # the part as drawn
    assert diluted(pixel(w, 4.5, 0.5), QColor(RED.rgb))  # its first copy
    assert diluted(pixel(w, 7.5, 0.5), QColor(RED.rgb))
    assert pixel(w, 10.5, 0.5) == QColor(BLUE.rgb)  # the end piece, moved on, at full strength
    assert w.canvas.describe(at(w, 5.5, 1.5)) == "column 6, row 2 (a copy of column 3, row 2)"
    assert w.canvas.describe(at(w, 10.5, 1.5)) == "column 11, row 2; full cross Blue"
    assert w.palette_panel.table.item(0, 3).text() == "21"  # red crosses as stitched: 7 in the part and each copy


def test_the_brush_shows_no_mirror_lines_over_an_open_repeats_copies(window):
    w = window
    w.set_brush(SymmetryBrush.MIRROR_LEFT_RIGHT)
    assert w.canvas.brush_guides() == [QLineF(4, 0, 4, 6)]
    bar(w, PART)
    assert w.canvas.brush_guides() == []  # the brush works on the grid drawn, 6 columns, shown as 12


def test_the_tools_work_on_a_copy_as_on_the_part_it_repeats(window):
    w = window
    bar(w, PART)
    click_cell(w, 5, 1)  # a copy of column 3
    assert crosses(w)[(2, 1)] == "red" and w.canvas.shown.cell_at(8, 1).colour_id == "red"
    assert len(crosses(w)) == 14  # one cross drawn, shown three times
    click_cell(w, 10, 0, RIGHT)  # the end piece after the copies: column 5 as drawn
    assert (4, 0) not in crosses(w)
    w.undo_action.trigger()
    w.undo_action.trigger()
    assert (2, 1) not in crosses(w) and crosses(w)[(4, 0)] == "blue"
    w.set_tool(Tool.FLOOD)
    click_cell(w, 6, 1)  # the hole in the second copy floods the hole in the part
    assert crosses(w)[(2, 1)] == crosses(w)[(3, 1)] == "red"
    w.undo_action.trigger()
    w.set_project(Project(3, 5, colours=[RED, BLUE]))
    w.set_open_repeat(RepeatAxis.ACROSS, Stretch(RepeatAxis.ACROSS, RepeatKind.FLIPPED, 1, 5, 3))
    w.canvas.set_zoom(30)
    w.set_tool(Tool.SLASH)
    click_cell(w, 4, 1)  # / on the mirrored copy of column 1 is \\ in column 1 as drawn
    assert w.project.ornament_at(HolePair(Hole(0, 1), Hole(1, 2))) is not None
    assert len(w.project.ornaments) == 1


def test_the_open_repeat_dialog_marks_the_part_and_keeps_it(window):
    w = window
    bar(w)
    d = w.show_open_repeat_dialog()
    assert w.open_repeat_action.text() == "&Open repeat…" and not d.forget_button.isEnabled()
    assert w.canvas.part_marks == (RepeatAxis.ACROSS, 0, 10)  # around the stitches
    stroke(w, [at(w, 1.1, 1.5), at(w, 2.5, 1.5), at(w, 3.9, 1.5)])
    assert d.stretch == PART and len(crosses(w)) == 13  # nothing painted
    assert w.canvas.part_marks == (RepeatAxis.ACROSS, 2, 8)
    assert d.summary.text() == "The part is 3 cells long. It appears 3 times; the pattern is 12 cells wide as stitched."
    d.keep_button.click()
    assert w.open_repeat_dialog is None and w.project.stretches == (PART,)
    assert w.canvas.part_marks is None and w.canvas.repeat_pick is None and w.canvas.shown.width == 12
    assert w.undo_action.text() == "&Undo Open repeat"

    d = w.show_open_repeat_dialog()  # opens on the open repeat kept
    assert d.stretch == PART and not d.keep_button.isEnabled() and d.forget_button.isEnabled()
    assert w.canvas.shown is w.project  # the pattern as drawn while the part is set
    d.copies_spin.setValue(5)
    assert d.summary.text().endswith("the pattern is 18 cells wide as stitched.")
    d.copies_spin.setValue(999)
    assert d.summary.text() == "The pattern would be 3000 cells long; at most 2000." and not d.keep_button.isEnabled()
    d.kind_box.setCurrentIndex(d.kind_box.findData(RepeatKind.FLIPPED))
    d.copies_spin.setValue(2)
    d.set_positions(3, 7)
    assert d.summary.text() == (
        "The part is 2 cells long. It appears 2 times as drawn, with 1 mirrored copy between; the pattern is 10"
        " cells wide as stitched."
    )
    d.keep_button.click()
    assert w.project.stretches == (Stretch(RepeatAxis.ACROSS, RepeatKind.FLIPPED, 3, 7, 2),)
    d = w.show_open_repeat_dialog()
    d.forget_button.click()
    assert w.project.stretches == () and w.canvas.shown.width == 6
    assert w.undo_action.text() == "&Undo Forget open repeat"
    w.undo_action.trigger()
    w.undo_action.trigger()
    assert w.project.stretches == (PART,) and w.canvas.shown.width == 12


def test_the_open_repeat_dialog_keeps_bands_of_rows_at_one_length(window):
    w = window
    p = Project(6, 4, name="Bands", colours=[RED, BLUE])
    for y, row in enumerate(("RBRBRB", "RBRBRB", "RRBRRB", "RRBRRB")):
        for x, ch in enumerate(row):
            p.set_cell(x, y, "red" if ch == "R" else "blue")
    w.set_project(p)
    w.canvas.set_zoom(30)
    d = w.show_open_repeat_dialog()
    d.cover_box.setCurrentIndex(1)
    d.first_spin.setValue(1)
    d.last_spin.setValue(2)
    d.set_positions(0, 4)
    d.fill_box.setCurrentIndex(1)
    d.align_box.setCurrentIndex(d.align_box.findData(StretchAlign.CENTRE))
    d.size_box.setCurrentIndex(d.size_box.findData("cells"))
    d.length_spin.setValue(11)
    assert w.canvas.part_marks == (RepeatAxis.ACROSS, 0, 4, (0, 1))
    assert d.summary.text() == (
        "The part (rows 1 to 2) is 2 cells long. Repeated, it takes 11 cells: 5 periods of 2 cells and 1 more; the"
        " pattern is 11 cells wide as stitched."
    )
    assert d.size_text.text() == "= 2.0 cm on 14-count fabric"
    d.keep_button.click()
    first = Stretch(RepeatAxis.ACROSS, RepeatKind.CLEAN, 0, 4, None, (0, 1), (0, 12), StretchAlign.CENTRE, 11)
    assert w.project.stretches == (first,) and w.canvas.shown.width == 11
    assert w.statusBar().currentMessage().startswith("Open repeat left and right, rows 1 to 2: cut where the length")

    d = w.show_open_repeat_dialog()  # opens on the first band
    assert d.band == (0, 1) and d.kept() == first and d.forget_button.isEnabled() and not d.keep_button.isEnabled()
    d.first_spin.setValue(3)
    d.last_spin.setValue(4)
    assert d.kept() is None and not d.forget_button.isEnabled()
    d.set_positions(0, 6)
    d.size_box.setCurrentIndex(d.size_box.findData("cm"))
    d.cm_spin.setValue(2.5)
    assert d.length_spin.value() == 14 and d.size_text.text() == "= 14 cells on 14-count fabric"
    assert d.summary.text().endswith("The other bands across are stretched to 14 cells too.")
    d.keep_button.click()
    second = Stretch(RepeatAxis.ACROSS, RepeatKind.CLEAN, 0, 6, None, (2, 3), (0, 12), StretchAlign.CENTRE, 14)
    assert w.project.stretches == (first.with_length(14), second) and w.canvas.shown.width == 14
    assert crosses(w)[(1, 0)] == "blue"
    click_cell(w, 13, 0)  # a copy of column 2 in the first band
    assert crosses(w)[(1, 0)] == "red"
    w.undo_action.trigger()

    d = w.show_open_repeat_dialog()
    d.cover_box.setCurrentIndex(0)  # every row: would replace both bands
    assert d.kept() is None
    d.cover_box.setCurrentIndex(1)
    d.first_spin.setValue(3)
    d.last_spin.setValue(4)
    d.forget_button.click()
    assert w.project.stretches == (first.with_length(14),)
    assert w.statusBar().currentMessage() == "The open repeat of rows 3 to 4 is forgotten; the part stays as drawn."
    w.undo_action.trigger()
    assert w.project.stretches == (first.with_length(14), second)


def test_the_route_the_replay_and_the_pdf_follow_the_stitched_pattern(qtbot, window, tmp_path):
    w = window
    w.set_project(Project(3, 5, name="Chevron", colours=[RED, BLUE]))
    for x, y in ((2, 0), (1, 1), (0, 2), (1, 3), (2, 4)):
        w.session.paint([(x, y)], "red")
    w.set_open_repeat(RepeatAxis.ACROSS, Stretch(RepeatAxis.ACROSS, RepeatKind.FLIPPED, 1, 5, 3))
    wait_for_route(qtbot, w)
    assert not validate_route(w.stitched, w.route) and len(w.route.threads) == 1
    assert len(w.route.threads[0].segments) == 2 * len(w.stitched.cells) == 2 * 19
    assert w.palette_panel.table.item(0, 5).text() == "1"  # one red thread
    w.open_replay()
    assert w.replaying and w.canvas.replay is not None
    w.replay_dock.hide()
    path = tmp_path / "chevron.pdf"
    assert w.export_pdf(path) and path.read_bytes().startswith(b"%PDF")
    w.set_open_repeat(RepeatAxis.ACROSS, Stretch(RepeatAxis.ACROSS, RepeatKind.FLIPPED, 1, 5, 4))
    assert w.route is None and w.canvas.shown.width == 15  # more copies: route it again


def test_a_new_project_or_the_repeat_dialog_closes_the_open_repeat_dialog(window):
    w = window
    w.show_open_repeat_dialog()
    w.show_repeat_dialog()
    assert w.open_repeat_dialog is None and w.repeat_dialog is not None and w.canvas.part_marks is None
    w.show_open_repeat_dialog()
    assert w.repeat_dialog is None and w.open_repeat_dialog is not None
    w.set_project(Project(4, 4, colours=[RED]))
    assert w.open_repeat_dialog is None and w.canvas.part_marks is None and w.canvas.repeat_pick is None
