"""The main window (SPEC 7): the canvas, the colour panel, the route panel, the regions panel (amendment 28),
menus and the tool bar."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QThreadPool, Qt
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QKeySequence
from shiboken6 import isValid
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDockWidget,
    QFileDialog,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QScrollArea,
    QSplitter,
    QWidget,
)

from stitchroute import __version__
from stitchroute.core import serialization
from stitchroute.core.errors import ModelError, ProjectFormatError
from stitchroute.core.model import Project
from stitchroute.core.route import Route
from stitchroute.core.samples import demo_project
from stitchroute.editing import EditSession, SymmetryBrush, crop_box, pattern_extent
from stitchroute.export.stats import RouteStats, route_stats
from stitchroute.picture_import import import_picture_file
from stitchroute.pictures import PictureError
from stitchroute.replay import Replay, Side
from stitchroute.routing.regions import selection_project
from stitchroute.selection import MAX_GAP, next_region_name, split_regions

from .canvas import LAYERS, PatternCanvas, Tool
from .dialogs import ColourDialog, CropDialog, ExportPdfDialog, KeptRepeatsDialog, NewProjectDialog, PropertiesDialog
from .open_repeat_dialog import OpenRepeatDialog
from .repeat_dialog import RepeatDialog
from .palette_panel import PalettePanel
from .region_panel import RegionPanel
from .replay_panel import ReplayPanel, ReplayView
from .route_panel import RouteJob, RoutePanel, RouteSignals

FILE_FILTER = "stitchroute project (*.stitchroute.json *.json)"
PDF_FILTER = "PDF (*.pdf)"
ROUTE_FILTER = "stitchroute route (*.route.json *.json)"
PICTURE_FILTER = "Chart pictures, one pixel a cross (*.gif *.png *.bmp);;All files (*)"
PROJECT_SUFFIX = ".stitchroute.json"
#: Characters some file system refuses in a file name.
NOT_IN_FILE_NAMES = frozenset('<>:"/\\|?*')


def file_stem(name: str) -> str:
    """A file name, without its suffix, for a project called ``name``: each character a file system may refuse
    becomes "_", and spaces and dots at the ends go; "Untitled" if nothing is left."""
    stem = "".join("_" if c in NOT_IN_FILE_NAMES or ord(c) < 32 else c for c in name)
    return stem.strip(" .") or "Untitled"


def project_stem(path: Path) -> str:
    """A project file's name without its suffix: ``.stitchroute.json``, ``.json`` or any other."""
    name = path.name
    for suffix in (PROJECT_SUFFIX, ".json"):
        if name.lower().endswith(suffix) and len(name) > len(suffix):
            return name[: -len(suffix)]
    return path.stem

TOOL_KEYS = {
    Tool.PAINT: "P",
    Tool.SLASH: "/",
    Tool.BACKSLASH: "\\",
    Tool.EDGE_HORIZONTAL: "H",
    Tool.EDGE_VERTICAL: "V",
    Tool.ERASE: "E",
    Tool.RECTANGLE: "R",
    Tool.LINE: "L",
    Tool.FLOOD: "F",
    Tool.SELECT_RECTANGLE: "M",
    Tool.SELECT_LASSO: "Q",
    Tool.SELECT_BRUSH: "B",
    Tool.SELECT_SHAPE: "W",
}
LAYER_NAMES = {
    "crosses": "Full crosses",
    "ornaments": "Ornaments",
    "route": "Route overlay",
    "backside": "Backside overlay",
    "repeats": "Kept repeats",
    "regions": "Regions",
}


class MainWindow(QMainWindow):
    def __init__(self, project: Project | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._path: Path | None = None
        self.session = EditSession(project if project is not None else demo_project())
        self.session.listeners.append(self._project_changed)
        self._route: Route | None = None
        self._route_state: int | None = None
        #: The part of the pattern the route is of, when it is the route of a selection (amendment 28).
        self._route_part: Project | None = None
        self._job_part = False  # whether the route being computed is a selection's
        self._stats: RouteStats | None = None
        self._job = 0
        self._job_state: int | None = None
        self._grid_size: tuple[int, int] | None = None
        self._crop_padding = (0, 0, 0, 0)
        self._deleted_note: str | None = None  # why there is no route, when a crop deleted it
        self.repeat_dialog: RepeatDialog | None = None
        self.open_repeat_dialog: OpenRepeatDialog | None = None
        self._signals = RouteSignals(self)
        self._signals.finished.connect(self._route_finished)
        self._signals.failed.connect(self._route_failed)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)

        self.canvas = PatternCanvas(self.session)
        #: The back in the replay's side-by-side view: it only shows, never edits.
        self.back_canvas = PatternCanvas(self.session)
        self.back_canvas.read_only = True
        self.back_canvas.hide()
        self.views = QSplitter(Qt.Orientation.Horizontal)
        self.views.addWidget(self.canvas)
        self.views.addWidget(self.back_canvas)
        self.views.setChildrenCollapsible(False)
        self.setCentralWidget(self.views)
        self._replay: Replay | None = None
        self._syncing_views = False
        self.palette_panel = PalettePanel()
        self.route_panel = RoutePanel()
        self.region_panel = RegionPanel()
        self.replay_panel = ReplayPanel()
        left = self._dock("Colours", self.palette_panel, Qt.DockWidgetArea.LeftDockWidgetArea)
        self.region_dock = self._dock("Regions", self.region_panel, Qt.DockWidgetArea.LeftDockWidgetArea)
        right = self._dock("Route", self.route_panel, Qt.DockWidgetArea.RightDockWidgetArea)
        self.resizeDocks([left, right], [360, 400], Qt.Orientation.Horizontal)
        self.replay_dock = QDockWidget("Replay", self)
        self.replay_dock.setObjectName("Replay")
        self.replay_dock.setWidget(self.replay_panel)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.replay_dock)
        self.replay_dock.hide()
        self.replay_dock.visibilityChanged.connect(self._replay_dock_toggled)
        self.replay_panel.changed.connect(self._replay_moved)
        self.replay_panel.followChanged.connect(self._follow_changed)
        for canvas in (self.canvas, self.back_canvas):
            canvas.replayPicked.connect(self.replay_panel.set_position)
            canvas.replayKey.connect(self.replay_panel.key)
        self.canvas.zoomChanged.connect(lambda _: self._sync_views(self.canvas, self.back_canvas))
        self.back_canvas.zoomChanged.connect(lambda _: self._sync_views(self.back_canvas, self.canvas))
        for source, target in ((self.canvas, self.back_canvas), (self.back_canvas, self.canvas)):
            for bar in (source.horizontalScrollBar(), source.verticalScrollBar()):
                bar.valueChanged.connect(lambda _, s=source, t=target: self._sync_views(s, t))

        self.palette_panel.colourSelected.connect(self._colour_selected)
        self.palette_panel.addRequested.connect(self.add_colour_dialog)
        self.palette_panel.editRequested.connect(self.edit_colour_dialog)
        self.palette_panel.removeRequested.connect(self.remove_colour)
        self.palette_panel.moveRequested.connect(self._move_colour)
        self.route_panel.settingsEdited.connect(self._settings_edited)
        self.route_panel.computeRequested.connect(self.compute_route)
        self.route_panel.selectionRequested.connect(self.compute_selection_route)
        self.canvas.selectionChanged.connect(self._selection_changed)
        self.region_panel.newRequested.connect(self.new_region_dialog)
        self.region_panel.addRequested.connect(self.add_to_region)
        self.region_panel.removeRequested.connect(self.remove_from_regions)
        self.region_panel.splitRequested.connect(self.split_regions_dialog)
        self.region_panel.renameRequested.connect(self.rename_region_dialog)
        self.region_panel.moveRequested.connect(self.move_region)
        self.region_panel.deleteRequested.connect(self.delete_region)
        self.region_panel.selectRequested.connect(self.select_region)
        self.region_panel.regionChosen.connect(self._region_chosen)
        self.route_panel.threadSelected.connect(self._thread_selected)
        self.route_panel.locationSelected.connect(self.canvas.show_location)
        self.canvas.message.connect(lambda text: self.statusBar().showMessage(text, 6000))
        self.canvas.hovered.connect(self._hovered)
        self.back_canvas.hovered.connect(self._hovered)
        self.canvas.zoomChanged.connect(self._zoomed)

        self.hover_label = QLabel()
        self.zoom_label = QLabel()
        self.statusBar().addPermanentWidget(self.hover_label, 1)
        self.statusBar().addPermanentWidget(self.zoom_label)
        self._build_actions()
        self.resize(1280, 820)
        self._project_replaced()

    def _dock(self, title: str, widget: QWidget, area: Qt.DockWidgetArea) -> QDockWidget:
        scroll = QScrollArea()
        scroll.setWidget(widget)
        scroll.setWidgetResizable(True)
        dock = QDockWidget(title, self)
        dock.setObjectName(title)
        dock.setWidget(scroll)
        self.addDockWidget(area, dock)
        return dock

    # -- actions ------------------------------------------------------------------

    def _action(self, text: str, slot, shortcut=None, *, checkable: bool = False) -> QAction:
        action = QAction(text, self)
        if shortcut is not None:
            action.setShortcut(shortcut)
        action.setCheckable(checkable)
        action.triggered.connect(slot)
        return action

    def _build_actions(self) -> None:
        bar = self.menuBar()
        file_menu = bar.addMenu("&File")
        self.save_action = self._action("&Save", self.save, QKeySequence.StandardKey.Save)
        self.export_pdf_action = self._action("Export &PDF…", self.export_pdf_dialog, "Ctrl+E")
        self.export_route_action = self._action("Export &route JSON…", self.export_route_dialog)
        for action in (
            self._action("&New…", self.new_dialog, QKeySequence.StandardKey.New),
            self._action("&Open…", self.open_dialog, QKeySequence.StandardKey.Open),
            self._action("&Import picture…", self.import_picture_dialog, "Ctrl+I"),
            self._action("&Demo pattern", self.show_demo),
            None,
            self.save_action,
            self._action("Save &As…", self.save_as_dialog, QKeySequence.StandardKey.SaveAs),
            None,
            self.export_pdf_action,
            self.export_route_action,
            None,
            self._action("&Quit", self.close, QKeySequence.StandardKey.Quit),
        ):
            file_menu.addSeparator() if action is None else file_menu.addAction(action)

        edit_menu = bar.addMenu("&Edit")
        self.undo_action = self._action("&Undo", self.undo, QKeySequence.StandardKey.Undo)
        self.redo_action = self._action("&Redo", self.redo, QKeySequence.StandardKey.Redo)
        edit_menu.addAction(self.undo_action)
        edit_menu.addAction(self.redo_action)
        edit_menu.addSeparator()
        self.select_all_action = self._action("Select &all", self.canvas.select_all, QKeySequence.StandardKey.SelectAll)
        self.select_none_action = self._action("Select &none", lambda: self.canvas.set_selection(frozenset()),
                                               "Ctrl+Shift+A")
        self.select_none_action.setToolTip("Clear the selection (Esc on the canvas)")
        edit_menu.addAction(self.select_all_action)
        edit_menu.addAction(self.select_none_action)
        edit_menu.addSeparator()
        edit_menu.addAction(self._action("&Crop to pattern…", self.crop_dialog))
        self.repeat_action = self._action("R&epeat…", self.show_repeat_dialog)
        edit_menu.addAction(self.repeat_action)
        edit_menu.addAction(self._action("&Kept repeats…", self.kept_repeats_dialog))
        self.open_repeat_action = self._action("&Open repeat…", self.show_open_repeat_dialog)
        edit_menu.addAction(self.open_repeat_action)
        edit_menu.addAction(self._action("Project &properties…", self.properties_dialog))

        view_menu = bar.addMenu("&View")
        view_menu.addAction(self._action("Zoom &in", self.canvas.zoom_in, QKeySequence.StandardKey.ZoomIn))
        view_menu.addAction(self._action("Zoom &out", self.canvas.zoom_out, QKeySequence.StandardKey.ZoomOut))
        view_menu.addAction(self._action("Zoom to &fit", self.canvas.zoom_to_fit, "Ctrl+0"))
        view_menu.addSeparator()
        self.symbols_action = self._action("Chart &symbols", self._symbols_toggled, "Ctrl+M", checkable=True)
        view_menu.addAction(self.symbols_action)
        view_menu.addSeparator()
        self.layer_actions: dict[str, QAction] = {}
        for number, name in enumerate(LAYERS, start=1):
            action = self._action(LAYER_NAMES[name], lambda checked, n=name: self.canvas.set_layer(n, checked),
                                  f"Ctrl+{number}", checkable=True)
            action.setChecked(True)
            self.layer_actions[name] = action
            view_menu.addAction(action)
        view_menu.addSeparator()
        self.replay_action = self.replay_dock.toggleViewAction()
        self.replay_action.setText("&Replay")
        self.replay_action.setShortcut("Ctrl+R")
        self.replay_action.setToolTip("Replay the route one needle step at a time")
        view_menu.addAction(self.replay_action)

        tools = self.addToolBar("Tools")
        tools.setObjectName("Tools")
        group = QActionGroup(self)
        self.tool_actions: dict[Tool, QAction] = {}
        tools_menu = bar.addMenu("&Tools")
        for tool in Tool:
            if tool is Tool.SELECT_RECTANGLE:
                tools.addSeparator()
                tools_menu.addSeparator()
            action = self._action(tool.label, lambda checked, t=tool: self.set_tool(t), TOOL_KEYS[tool], checkable=True)
            how = ("Shift adds to the selection, Alt or the right button takes away" if tool.is_select
                   else "the right button erases with it")
            action.setToolTip(f"{tool.label} ({TOOL_KEYS[tool]}); {how}")
            group.addAction(action)
            tools.addAction(action)
            tools_menu.addAction(action)
            self.tool_actions[tool] = action
        self.tool_actions[Tool.PAINT].setChecked(True)
        tools.addSeparator()
        tools.addWidget(QLabel(" Symmetry brush "))
        self.brush_box = QComboBox()
        for brush in SymmetryBrush:
            self.brush_box.addItem(brush.label, brush)
            if brush.needs_square:
                self.brush_box.setItemData(self.brush_box.count() - 1, "Square grids only", Qt.ItemDataRole.ToolTipRole)
        self.brush_box.currentIndexChanged.connect(self._brush_chosen)
        tools.addWidget(self.brush_box)
        #: The selection brush's size and the shape gap are set in the regions panel.
        self.brush_size_box = self.region_panel.brush_size
        self.gap_box = self.region_panel.gap
        self.brush_size_box.currentIndexChanged.connect(
            lambda: setattr(self.canvas, "brush_size", self.brush_size_box.currentData()))
        self.gap_box.setValue(self.canvas.shape_gap)
        self.gap_box.valueChanged.connect(lambda value: setattr(self.canvas, "shape_gap", value))
        help_menu = bar.addMenu("&Help")
        help_menu.addAction(self._action("&About", self.show_about))

    def set_tool(self, tool: Tool) -> None:
        self.canvas.tool = tool
        self.tool_actions[tool].setChecked(True)

    def set_brush(self, brush: SymmetryBrush) -> None:
        self.brush_box.setCurrentIndex(self.brush_box.findData(brush))

    def _brush_chosen(self) -> None:
        self.canvas.brush = self.brush_box.currentData()
        self.canvas.viewport().update()  # its mirror lines

    def _symbols_toggled(self, checked: bool) -> None:
        self.canvas.show_symbols = checked
        self.canvas.viewport().update()

    # -- project state ------------------------------------------------------------

    @property
    def project(self) -> Project:
        return self.session.project

    @property
    def stitched(self) -> Project:
        """The pattern as it is stitched and routed: the project with its open repeats stretched out (amendment
        17), or the project itself."""
        return self.session.stitched().project

    @property
    def route(self) -> Route | None:
        """The current route: one computed for the pattern and settings as they are now, or ``None``."""
        if self._route is not None and self._route_state == self.session.state:
            return self._route
        return None

    @property
    def routed(self) -> Project:
        """The pattern the route is of: the part in the selection it was computed for (amendment 28), or the
        pattern as stitched."""
        return self._route_part if self._route_part is not None else self.stitched

    def set_project(self, project: Project, path: Path | None = None) -> None:
        """Start editing ``project`` (undo history, route and selection start afresh)."""
        for dialog in (self.repeat_dialog, self.open_repeat_dialog):
            if dialog is not None:
                dialog.reject()
        self._path = path
        self.session = EditSession(project)
        self.session.listeners.append(self._project_changed)
        self._route = self._stats = self._route_part = None
        self._route_state = self._job_state = None
        self._deleted_note = None
        self._job += 1  # a route still being computed is for the old project
        self.canvas.set_session(self.session)
        self.back_canvas.set_session(self.session)
        self._project_replaced()

    def _project_replaced(self) -> None:
        self.route_panel.set_busy(False)
        self._grid_size = None
        self._project_changed()

    def _grid_resized(self) -> None:
        """The grid shown has a new size (another project, a crop, an open repeat, or their undo): brush choices,
        view and marks follow."""
        p, shown = self.project, self.stitched
        self._grid_size = (shown.width, shown.height)
        for brush in SymmetryBrush:
            if brush.needs_square:
                self.brush_box.model().item(self.brush_box.findData(brush)).setEnabled(p.width == p.height)
        if not self.brush_box.currentData().available(p.width, p.height):
            self.set_brush(SymmetryBrush.OFF)
        self.canvas.highlight = None
        self.canvas.set_selection(frozenset())  # its cells were on the grid before
        self.canvas.zoom_to_fit()

    def _project_changed(self) -> None:
        """After every edit, undo and redo: refresh the panels, and show the route only if it is still current."""
        shown = self.stitched
        if self._grid_size != (shown.width, shown.height):
            self._grid_resized()
        if self.project.stretches and self.canvas.selection:
            self.canvas.set_selection(frozenset())  # a pattern with open repeats has no selection
        route = self.route
        if route is None:
            self._stats = None
        elif self._stats is None:
            self._stats = route_stats(self.routed, route)
        self.canvas.set_route(route)
        self.canvas.refresh()
        self.back_canvas.refresh()
        self._show_replay()
        if not self.session.in_step:
            for dialog in (self.repeat_dialog, self.open_repeat_dialog):
                if dialog is not None:
                    dialog.refresh()
            self.palette_panel.refresh(shown, self._stats, self.project.fabric_count)
            self.route_panel.show_settings(self.project.route_settings)
            self.route_panel.show_route(shown, route, self._stats, self._route_status())
            self.region_panel.refresh(self.project, len(self.canvas.selection))
            self.canvas.current_region = self.region_panel.current
        self._refresh_actions()

    def _route_status(self) -> str:
        if self._job_state is not None:
            return "Computing the needle solution…"
        if self.route is not None:
            if self._route_part is not None:
                return ("The route of the selection is current: it routes only the stitches in the cells that were"
                        " selected. Compute needle solution routes the whole pattern.")
            return "The route is current."
        if self._route is not None:
            return "The pattern or the settings changed since the last route: compute it again (undo brings it back)."
        return self._deleted_note or "No route yet: press Compute needle solution."

    def _refresh_actions(self) -> None:
        s = self.session
        self.undo_action.setEnabled(s.can_undo)
        self.redo_action.setEnabled(s.can_redo)
        self.undo_action.setText(f"&Undo {s.undo_label}" if s.undo_label else "&Undo")
        self.redo_action.setText(f"&Redo {s.redo_label}" if s.redo_label else "&Redo")
        current = self.route is not None
        self.export_pdf_action.setEnabled(current)
        self.export_route_action.setEnabled(current)
        tip = "" if current else "Compute the needle solution first."
        self.export_pdf_action.setToolTip(tip)
        p = self.project
        where = f" — {self._path.name}" if self._path else ""
        self.setWindowTitle(f"{'*' if s.dirty else ''}{p.name}{where} — stitchroute")

    def _colour_selected(self, colour_id: str | None) -> None:
        self.canvas.colour_id = colour_id

    def _thread_selected(self, index: int | None) -> None:
        self.canvas.selected_thread = index
        self.canvas.viewport().update()
        if index is not None and self.replaying:
            self.replay_panel.show_thread(index)

    # -- replay -------------------------------------------------------------------

    @property
    def replaying(self) -> bool:
        """Whether the canvas shows the replay: the replay panel is open and the route is current."""
        return not self.replay_dock.isHidden() and self.route is not None

    def open_replay(self) -> ReplayPanel:
        self.replay_dock.show()
        self.replay_dock.raise_()
        return self.replay_panel

    def _replay_dock_toggled(self, _visible: bool) -> None:
        if isValid(self.replay_panel) and isValid(self.replay_panel.model):  # not while the window is torn down
            self._show_replay()

    def _show_replay(self) -> None:
        """Give the replay panel the current route, and show the replay on the canvas while the panel is open."""
        route = self.route
        if route is None or self.replay_dock.isHidden():
            note = self._route_status() if self._route is not None or self._job_state is not None else (
                "No route yet: compute the needle solution to replay it.")
            self.replay_panel.set_replay(None, self.project, note)
        else:
            if self._replay is None or self._replay.route is not route:
                self._replay = Replay(route)
            self.replay_panel.set_replay(self._replay, self.project)
        self._replay_moved()

    def _replay_moved(self) -> None:
        on = self.replaying and self.replay_panel.replay is not None
        view, position, turn = self.replay_panel.view, self.replay_panel.position, self.replay_panel.back_turn
        replay = self.replay_panel.replay if on else None
        front = Side.BACK if view is ReplayView.BACK else Side.FRONT
        self.canvas.set_replay(replay, position, front, turn)
        split = on and view is ReplayView.SPLIT
        self.back_canvas.set_replay(replay if split else None, position, Side.BACK, turn)
        if split != self.back_canvas.isVisible():
            self.back_canvas.setVisible(split)
            if split:
                self.views.setSizes([1, 1])
                self._sync_views(self.canvas, self.back_canvas)

    def _follow_changed(self) -> None:
        """Keep the last stitch in the middle of both sides of the replay, or not; while playing, the view stays
        with it (amendment 24)."""
        follow, playing = self.replay_panel.follow, self.replay_panel.playing
        for canvas in (self.canvas, self.back_canvas):
            canvas.set_follow(follow, playing)

    def _sync_views(self, source: PatternCanvas, target: PatternCanvas) -> None:
        """Keep the back in the side-by-side replay view at the front's zoom and scroll, and the other way."""
        if self._syncing_views or not target.isVisible():
            return
        self._syncing_views = True
        try:
            target.follow(source)
        finally:
            self._syncing_views = False

    def _hovered(self, text: str) -> None:
        self.hover_label.setText(text)

    def _zoomed(self, cell_px: float) -> None:
        self.zoom_label.setText(f"{cell_px:.0f} px a cell")

    def _edit(self, action, *args, **kwargs) -> bool:
        """Run an edit; show why if the model refuses it."""
        try:
            action(*args, **kwargs)
        except ModelError as exc:
            QMessageBox.warning(self, "Not changed", str(exc))
            return False
        return True

    def undo(self) -> None:
        self.session.undo()

    def redo(self) -> None:
        self.session.redo()

    # -- palette and settings -------------------------------------------------------

    def add_colour_dialog(self) -> None:
        dialog = ColourDialog(self.project, None, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                colour = dialog.colour()
            except ModelError as exc:
                QMessageBox.warning(self, "Not added", str(exc))
                return
            if self._edit(self.session.add_colour, colour):
                self.palette_panel.select(colour.id)
                self._colour_selected(colour.id)

    def edit_colour_dialog(self, colour_id: str) -> None:
        dialog = ColourDialog(self.project, self.project.colour(colour_id), self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                colour = dialog.colour()
            except ModelError as exc:
                QMessageBox.warning(self, "Not changed", str(exc))
                return
            self._edit(self.session.update_colour, colour)

    def remove_colour(self, colour_id: str) -> None:
        used = self.project.colour_usage(colour_id)
        with_stitches = False
        if used:
            answer = QMessageBox.question(
                self,
                "Remove colour",
                f"{self.project.colour(colour_id).name} is used by {used} stitch(es). Remove them as well?",
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            with_stitches = True
        self._edit(self.session.remove_colour, colour_id, with_stitches=with_stitches)

    def _move_colour(self, colour_id: str, offset: int) -> None:
        self._edit(self.session.move_colour, colour_id, offset)

    def _settings_edited(self, settings) -> None:
        self._edit(self.session.set_route_settings, settings)

    def crop_dialog(self) -> None:
        if pattern_extent(self.project) is None:
            QMessageBox.information(self, "Crop to pattern", "The pattern has no stitches to crop to.")
            return
        dialog = CropDialog(self.project, self._crop_padding, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._crop_padding = dialog.padding()
            self.crop(*self._crop_padding)

    def crop(self, top: int, bottom: int, left: int, right: int) -> bool:
        """Crop the grid to the pattern with this padding (cells); a computed solution is deleted, after a warning."""
        try:
            box = crop_box(self.project, top, bottom, left, right)
        except ModelError as exc:
            QMessageBox.warning(self, "Crop to pattern", str(exc))
            return False
        if box == (0, 0, self.project.width, self.project.height):
            self.statusBar().showMessage("The grid already has that size: nothing to crop.", 6000)
            return False
        if self._route is not None or self._job_state is not None:
            answer = QMessageBox.warning(
                self,
                "Crop to pattern",
                "Cropping deletes the needle solution that has been computed: you will need to compute it again"
                " afterwards. Undo brings back the pattern, not the solution.\n\nCrop and delete the solution?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return False
        had_route = self._route is not None or self._job_state is not None
        self._route = self._stats = self._route_part = None
        self._route_state = self._job_state = None
        self._job += 1  # a route still being computed is for the grid before the crop
        self.route_panel.set_busy(False)
        if had_route:
            self._deleted_note = "The crop deleted the needle solution: compute it again."
        if not self._edit(self.session.crop, top, bottom, left, right):
            return False
        p = self.project
        self.statusBar().showMessage(f"Cropped to {p.width} x {p.height} cells.", 6000)
        return True

    def show_repeat_dialog(self) -> RepeatDialog:
        """Open the repeat dialog beside the window (or bring it forward); the canvas previews the repeat."""
        if self.open_repeat_dialog is not None:
            self.open_repeat_dialog.reject()
        if self.repeat_dialog is None:
            self.repeat_dialog = RepeatDialog(self)
            self.repeat_dialog.finished.connect(self._repeat_dialog_closed)
            self.repeat_dialog.show()
        self.repeat_dialog.raise_()
        self.repeat_dialog.activateWindow()
        return self.repeat_dialog

    def _repeat_dialog_closed(self) -> None:
        dialog, self.repeat_dialog = self.repeat_dialog, None
        if dialog is not None:
            dialog.deleteLater()
        self.canvas.viewport().update()

    def repeat(self, spec) -> bool:
        """Make a repeat as one undo step; true if it was made."""
        if self.session.in_step:
            return False
        try:
            changed = self.session.repeat(spec)
        except ModelError as exc:
            QMessageBox.warning(self, "Repeat", str(exc))
            return False
        self.statusBar().showMessage(
            f"Repeated: {changed} cells and stitch places changed." if changed else "The repeat changed nothing.", 6000
        )
        return True

    def show_open_repeat_dialog(self) -> OpenRepeatDialog:
        """Open the open repeat dialog beside the window (or bring it forward); the canvas marks the part."""
        if self.repeat_dialog is not None:
            self.repeat_dialog.reject()
        if self.open_repeat_dialog is None:
            self.open_repeat_dialog = OpenRepeatDialog(self)
            self.open_repeat_dialog.finished.connect(self._open_repeat_dialog_closed)
            self.open_repeat_dialog.show()
        self.open_repeat_dialog.raise_()
        self.open_repeat_dialog.activateWindow()
        return self.open_repeat_dialog

    def _open_repeat_dialog_closed(self) -> None:
        dialog, self.open_repeat_dialog = self.open_repeat_dialog, None
        if dialog is not None:
            dialog.deleteLater()
        self.canvas.refresh()

    def set_open_repeat(self, axis, stretch) -> bool:
        """Keep ``stretch`` as the open repeat along ``axis``, or forget it (``None``), as one undo step."""
        if self.session.in_step or not self._edit(self.session.set_stretch, axis, stretch):
            return False
        where = "left and right" if axis.value == "across" else "up and down"
        if stretch is None:
            self.statusBar().showMessage(f"The open repeat {where} is forgotten; the part stays as drawn.", 6000)
        else:
            self._report_open_repeat(stretch)
        return True

    def set_open_repeats(self, stretches, forgotten=None) -> bool:
        """Keep ``stretches`` as all the open repeats, as one undo step (amendment 26: one for each of several
        bands); ``forgotten`` is the one this forgets, if that is what it does."""
        stretches = tuple(stretches)
        before = self.project.stretches
        label = "Forget open repeat" if forgotten is not None else "Open repeat"
        if self.session.in_step or not self._edit(self.session.set_stretches, stretches, label):
            return False
        if forgotten is not None:
            what = "The open repeat" if forgotten.band is None else (
                f"The open repeat of {'rows' if forgotten.axis.value == 'across' else 'columns'}"
                f" {forgotten.band[0] + 1} to {forgotten.band[1] + 1}")
            self.statusBar().showMessage(f"{what} is forgotten; the part stays as drawn.", 6000)
        else:
            new = [s for s in stretches if s not in before]
            if new:
                self._report_open_repeat(new[-1])
        return True

    def _report_open_repeat(self, stretch) -> None:
        where = "left and right" if stretch.axis.value == "across" else "up and down"
        shown = self.stitched
        if stretch.band is not None:
            where += f", {'rows' if stretch.axis.value == 'across' else 'columns'} {stretch.band[0] + 1} to"
            where += f" {stretch.band[1] + 1}"
        how = f"the part appears {stretch.copies} times" if stretch.copies is not None else "cut where the length falls"
        self.statusBar().showMessage(
            f"Open repeat {where}: {how}; {shown.width} x {shown.height} cells as stitched.", 6000)

    def kept_repeats_dialog(self) -> None:
        KeptRepeatsDialog(self).exec()

    def forget_repeat(self, index: int) -> bool:
        """Stop keeping repeat ``index`` for routing, as one undo step; its stitches stay."""
        if self.session.in_step or not self._edit(self.session.remove_repeat, index):
            return False
        self.statusBar().showMessage(f"Repeat {index + 1} is no longer kept for routing; its stitches stay.", 6000)
        return True

    def properties_dialog(self) -> None:
        dialog = PropertiesDialog(self.project, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            with self.session.step("Project properties"):
                name = dialog.name.text().strip() or "Untitled"
                if name != self.project.name:
                    self.session.set_name(name)
                if dialog.fabric.value() != self.project.fabric_count:
                    self.session.set_fabric_count(dialog.fabric.value())

    # -- routing ------------------------------------------------------------------

    def compute_route(self) -> None:
        """Route the project as it is now, in the background; the result shows when it is done."""
        self._start_route(None)

    def compute_selection_route(self) -> bool:
        """Route the stitches in the selected cells alone (amendment 28), in the background; true if it started."""
        cells = self.canvas.selection
        if not cells or self.project.stretches:
            return False
        part = selection_project(self.project, cells)
        if not part.cells and not part.ornaments:
            self.statusBar().showMessage("The selection holds no stitches: nothing to route.", 6000)
            return False
        return self._start_route(cells)

    def _start_route(self, cells) -> bool:
        if self._job_state is not None or self.session.in_step:
            return False
        self._job += 1
        self._job_state = self.session.state
        self._job_part = cells is not None
        self._deleted_note = None
        self.route_panel.set_busy(True)
        self.pool.start(RouteJob(self._job, self.project, self._signals, cells))
        return True

    def wait_for_route(self, msecs: int = 60000) -> bool:
        """Wait for the background route (for tests and scripts)."""
        return self.pool.waitForDone(msecs)

    def _route_finished(self, number: int, route: Route, part: Project | None = None) -> None:
        if number != self._job:
            return
        state, self._job_state = self._job_state, None
        self.route_panel.set_busy(False)
        if state != self.session.state:
            self.statusBar().showMessage("The pattern changed while the route was computed; compute it again.", 8000)
        else:
            self._route, self._route_state, self._stats, self._route_part = route, state, None, part
        self._project_changed()

    def _route_failed(self, number: int, message: str) -> None:
        if number != self._job:
            return
        self._job_state = None
        self.route_panel.set_busy(False)
        self._project_changed()
        self.route_panel.status.setText(message)
        QMessageBox.warning(self, "No route", message)

    # -- the selection and regions (amendment 28) -------------------------------------

    def _selection_changed(self) -> None:
        count = len(self.canvas.selection)
        self.route_panel.set_selected(0 if self.project.stretches else count)
        self.region_panel.set_selected(count)

    def _region_chosen(self, index: int | None) -> None:
        self.canvas.current_region = index
        self.canvas.viewport().update()

    def _region_edit(self, action, *args) -> tuple[bool, object]:
        """Run a region edit; show why if it is refused. Returns whether it was made, and what it returned."""
        if self.session.in_step:
            return False, None
        try:
            result = action(*args)
        except ModelError as exc:
            QMessageBox.warning(self, "Regions", str(exc))
            return False, None
        return True, result

    def _report_gone(self, gone) -> None:
        if gone:
            names = ", ".join(gone)
            self.statusBar().showMessage(f"Left with no cells, so gone: region(s) {names}.", 8000)

    def new_region(self, name: str) -> bool:
        """Make a region of the selected cells, called ``name``, as one undo step."""
        ok, gone = self._region_edit(self.session.make_region, self.canvas.selection, name)
        if ok:
            self.region_panel.choose(len(self.project.regions) - 1)
            self._report_gone(gone)
        return ok

    def new_region_dialog(self) -> None:
        if not self.canvas.selection:
            return
        suggested = next_region_name([r.name for r in self.project.regions])
        name, ok = QInputDialog.getText(self, "New region", "Name of the region (a letter, say):", text=suggested)
        if ok and name.strip():
            self.new_region(name)

    def add_to_region(self, index: int) -> bool:
        """The selected cells join region ``index``, as one undo step."""
        ok, gone = self._region_edit(self.session.add_to_region, index, self.canvas.selection)
        if ok:
            self._report_gone(gone)
        return ok

    def remove_from_regions(self) -> bool:
        """The selected cells leave every region, as one undo step."""
        ok, gone = self._region_edit(self.session.remove_from_regions, self.canvas.selection)
        if ok:
            self._report_gone(gone)
        return ok

    def split_into_regions(self, gap: int) -> bool:
        """Put one region for each shape the stitches make, in place of the regions, as one undo step."""
        regions = split_regions(self.project, gap)
        if not regions:
            self.statusBar().showMessage("The pattern has no stitches to split.", 6000)
            return False
        ok, _ = self._region_edit(self.session.set_regions, regions, "Split into regions")
        if ok:
            self.statusBar().showMessage(f"Split into {len(regions)} regions, numbered line by line.", 6000)
        return ok

    def split_regions_dialog(self) -> None:
        if self.project.regions:
            answer = QMessageBox.question(
                self, "Split into regions",
                f"The pattern has {len(self.project.regions)} region(s). Splitting puts new ones in their place"
                " (undo brings them back). Split?")
            if answer != QMessageBox.StandardButton.Yes:
                return
        gap, ok = QInputDialog.getInt(
            self, "Split into regions", "Stitches this many empty cells apart, or nearer, stay in one region:",
            self.canvas.shape_gap, 0, MAX_GAP)
        if ok:
            self.split_into_regions(gap)

    def rename_region(self, index: int, name: str) -> bool:
        ok, _ = self._region_edit(self.session.rename_region, index, name)
        return ok

    def rename_region_dialog(self, index: int) -> None:
        region = self.project.regions[index]
        name, ok = QInputDialog.getText(self, "Rename region", "Name of the region:", text=region.name)
        if ok and name.strip() and name.strip() != region.name:
            self.rename_region(index, name)

    def move_region(self, index: int, offset: int) -> bool:
        """Move region ``index`` up or down the order the regions are routed in, as one undo step."""
        ok, moved = self._region_edit(self.session.move_region, index, offset)
        if ok and moved:
            self.region_panel.choose(index + offset)
        return bool(ok and moved)

    def delete_region(self, index: int) -> bool:
        ok, _ = self._region_edit(self.session.delete_region, index)
        return ok

    def select_region(self, index: int) -> None:
        """Select region ``index``'s cells."""
        self.canvas.set_selection(self.project.regions[index].cells)

    # -- files --------------------------------------------------------------------

    def confirm_discard(self) -> bool:
        """True if there are no unsaved changes, or the user saves or drops them."""
        if not self.session.dirty:
            return True
        answer = QMessageBox.question(
            self,
            "Unsaved changes",
            f"Save the changes to {self.project.name}?",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
        )
        if answer == QMessageBox.StandardButton.Save:
            return self.save()
        return answer == QMessageBox.StandardButton.Discard

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        if self.confirm_discard():
            self._job += 1
            self.pool.waitForDone()
            event.accept()
        else:
            event.ignore()

    def new_dialog(self) -> None:
        if not self.confirm_discard():
            return
        dialog = NewProjectDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.set_project(dialog.project())

    def show_demo(self) -> None:
        if self.confirm_discard():
            self.set_project(demo_project())

    def open_path(self, path: Path) -> bool:
        try:
            project = serialization.load(path)
        except (OSError, ProjectFormatError) as exc:
            QMessageBox.critical(self, "Cannot open project", str(exc))
            return False
        self.set_project(project, Path(path))
        return True

    def open_dialog(self) -> None:
        if not self.confirm_discard():
            return
        name, _ = QFileDialog.getOpenFileName(self, "Open project", "", FILE_FILTER)
        if name:
            self.open_path(Path(name))

    def import_picture_path(self, path: Path) -> bool:
        """Start a new, unsaved project from a chart drawn one pixel a cross (amendment 23), named after the file."""
        try:
            result = import_picture_file(path)
        except OSError as exc:
            QMessageBox.critical(self, "Cannot import picture", f"{path}: {exc.strerror or exc}")
            return False
        except (PictureError, ModelError) as exc:
            QMessageBox.critical(self, "Cannot import picture", f"{Path(path).name}: {exc}")
            return False
        self.set_project(result.project)
        self.statusBar().showMessage(f"Imported {Path(path).name}: {result.summary()}", 15000)
        return True

    def import_picture_dialog(self) -> None:
        if not self.confirm_discard():
            return
        name, _ = QFileDialog.getOpenFileName(self, "Import picture", "", PICTURE_FILTER)
        if name:
            self.import_picture_path(Path(name))

    def save_to(self, path: Path) -> bool:
        try:
            serialization.save(self.project, path)
        except OSError as exc:
            QMessageBox.critical(self, "Cannot save project", str(exc))
            return False
        self._path = Path(path)
        self.session.mark_saved()
        self._refresh_actions()
        self.statusBar().showMessage(f"Saved {self._path}", 4000)
        return True

    def save(self) -> bool:
        if self._path is None:
            return self.save_as_dialog()
        return self.save_to(self._path)

    def suggested_path(self, suffix: str) -> Path:
        """Where a file of this project is first offered to go: beside the project's file, named after it, once it
        has one; else named after the project (Edit > Project properties)."""
        if self._path is not None:
            return self._path.with_name(project_stem(self._path) + suffix)
        return Path(file_stem(self.project.name) + suffix)

    def save_as_dialog(self) -> bool:
        suggested = self._path or self.suggested_path(PROJECT_SUFFIX)
        name, _ = QFileDialog.getSaveFileName(self, "Save project", str(suggested), FILE_FILTER)
        return bool(name) and self.save_to(Path(name))

    def export_pdf(self, path: Path, *, step_table: bool = False, enlarged: bool = False, tint: bool = True) -> bool:
        """Write the chart and the current route as PDF (SPEC 8)."""
        route = self.route
        if route is None:
            QMessageBox.information(self, "Export PDF", "Compute the needle solution first.")
            return False
        try:
            from stitchroute.export.layout import plan_document
            from stitchroute.export.pdf import render_pdf
        except ImportError as exc:
            QMessageBox.critical(self, "Export PDF", f"PDF export needs ReportLab ({exc}): pip install 'stitchroute[pdf]'")
            return False
        routed = self.routed
        plan = plan_document(routed, route, step_table=step_table, enlarged=enlarged)
        data = render_pdf(routed, route, tint=tint, plan=plan)
        temporary = Path(f"{path}.tmp")
        try:
            temporary.write_bytes(data)
            os.replace(temporary, path)
        except OSError as exc:
            if temporary.is_file():
                temporary.unlink()  # leave nothing behind
            QMessageBox.critical(self, "Export PDF", f"Cannot write {path}: {exc}")
            return False
        self.statusBar().showMessage(f"Wrote {path}: {len(plan.pages)} pages", 6000)
        return True

    def export_pdf_dialog(self) -> None:
        if self.route is None:
            return
        options = ExportPdfDialog(self)
        if options.exec() != QDialog.DialogCode.Accepted:
            return
        name, _ = QFileDialog.getSaveFileName(self, "Export PDF", str(self.suggested_path(".pdf")), PDF_FILTER)
        if name:
            self.export_pdf(
                Path(name),
                step_table=options.step_table.isChecked(),
                enlarged=options.enlarged.isChecked(),
                tint=options.tint.isChecked(),
            )

    def export_route_dialog(self) -> None:
        route = self.route
        if route is None:
            return
        suggested = self.suggested_path(".route.json")
        name, _ = QFileDialog.getSaveFileName(self, "Export route", str(suggested), ROUTE_FILTER)
        if not name:
            return
        try:
            serialization.save_route(route, name)
        except OSError as exc:
            QMessageBox.critical(self, "Export route", f"Cannot write {name}: {exc}")

    def show_about(self) -> None:
        QMessageBox.about(
            self,
            "About stitchroute",
            f"stitchroute {__version__}\nDeterministic needle routes for cross-stitch patterns.",
        )
