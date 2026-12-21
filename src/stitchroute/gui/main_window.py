"""Main window (placeholder): view a project, open and save project files."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QFileDialog, QMainWindow, QMessageBox, QScrollArea, QWidget

from stitchroute import __version__
from stitchroute.core import serialization
from stitchroute.core.errors import ProjectFormatError
from stitchroute.core.model import Project
from stitchroute.core.samples import demo_project

from .chart_view import ChartView

FILE_FILTER = "stitchroute project (*.stitchroute.json *.json)"


class MainWindow(QMainWindow):
    def __init__(self, project: Project | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._path: Path | None = None
        self.chart = ChartView(project if project is not None else demo_project())
        scroll = QScrollArea()
        scroll.setWidget(self.chart)
        scroll.setWidgetResizable(False)
        self.setCentralWidget(scroll)
        self._build_menus()
        self._refresh()
        self.resize(640, 560)

    def _build_menus(self) -> None:
        file_menu = self.menuBar().addMenu("&File")
        for text, shortcut, slot in (
            ("&Demo pattern", None, self.show_demo),
            ("&Open…", QKeySequence.StandardKey.Open, self.open_dialog),
            ("Save &As…", QKeySequence.StandardKey.SaveAs, self.save_as_dialog),
            ("&Quit", QKeySequence.StandardKey.Quit, self.close),
        ):
            action = QAction(text, self)
            if shortcut is not None:
                action.setShortcut(shortcut)
            action.triggered.connect(slot)
            file_menu.addAction(action)
        help_menu = self.menuBar().addMenu("&Help")
        about = QAction("&About", self)
        about.triggered.connect(self.show_about)
        help_menu.addAction(about)

    def _refresh(self) -> None:
        project = self.chart.project
        where = f" — {self._path.name}" if self._path else ""
        self.setWindowTitle(f"stitchroute — {project.name}{where}")
        self.statusBar().showMessage(
            f"{project.width}×{project.height}, {len(project.colours)} colours,"
            f" {len(project.cells)} crosses, {len(project.ornaments)} ornaments,"
            f" over-diagonal {project.route_settings.over_diagonal.glyph}."
            "  Placeholder GUI: viewing only."
        )

    def set_project(self, project: Project, path: Path | None = None) -> None:
        self._path = path
        self.chart.set_project(project)
        self._refresh()

    def show_demo(self) -> None:
        self.set_project(demo_project())

    def open_path(self, path: Path) -> bool:
        try:
            project = serialization.load(path)
        except (OSError, ProjectFormatError) as exc:
            QMessageBox.critical(self, "Cannot open project", str(exc))
            return False
        self.set_project(project, path)
        return True

    def open_dialog(self) -> None:
        name, _ = QFileDialog.getOpenFileName(self, "Open project", "", FILE_FILTER)
        if name:
            self.open_path(Path(name))

    def save_as_dialog(self) -> None:
        name, _ = QFileDialog.getSaveFileName(self, "Save project", "", FILE_FILTER)
        if not name:
            return
        try:
            serialization.save(self.chart.project, name)
        except OSError as exc:
            QMessageBox.critical(self, "Cannot save project", str(exc))
            return
        self._path = Path(name)
        self._refresh()

    def show_about(self) -> None:
        QMessageBox.about(
            self,
            "About stitchroute",
            f"stitchroute {__version__}\nDeterministic needle routes for cross-stitch patterns.\n"
            "Editing, routing, replay and PDF export come in later milestones.",
        )
