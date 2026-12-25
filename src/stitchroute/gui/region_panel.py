"""The regions panel (SPEC amendment 28): the parts of the pattern routed each on its own, and the selection.

It sets the selection brush's size and the shape gap the shape tool and the split use. It lists the regions in the
order they are routed, each with its stitches, and makes them from the selection: a new region, cells added to the
chosen one or taken out of every region. It splits the pattern into one region for each shape its stitches make,
renames, moves and deletes regions, and selects a region's cells. The window makes every change, as one undo step
each.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGridLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from stitchroute.core.model import Project
from stitchroute.routing.regions import Parts
from stitchroute.selection import BRUSH_SIZES, MAX_GAP

INDEX = Qt.ItemDataRole.UserRole


class RegionPanel(QWidget):
    newRequested = Signal()
    addRequested = Signal(int)  # the region the selection joins
    removeRequested = Signal()  # the selection leaves every region
    splitRequested = Signal()
    renameRequested = Signal(int)
    moveRequested = Signal(int, int)  # region, -1 up or +1 down
    deleteRequested = Signal(int)
    selectRequested = Signal(int)  # select the region's cells
    regionChosen = Signal(object)  # the region chosen in the list, or None

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.brush_size = QComboBox()
        for size in BRUSH_SIZES:
            self.brush_size.addItem(f"{size} x {size}", size)
        self.brush_size.setToolTip("The selection brush's size")
        self.gap = QSpinBox()
        self.gap.setRange(0, MAX_GAP)
        self.gap.setToolTip("Stitches this many empty cells apart, or nearer, are one shape (the shape tool and Split"
                            " into regions): 1 keeps the dots of Ё or Й with their letter")
        settings = QFormLayout()
        settings.addRow("Selection brush (cells)", self.brush_size)
        settings.addRow("Shape gap (empty cells)", self.gap)
        self.selection_note = QLabel()
        self.selection_note.setWordWrap(True)
        self.list = QListWidget()
        self.list.setMinimumHeight(140)
        self.list.currentRowChanged.connect(self._chosen)
        self.list.itemDoubleClicked.connect(lambda item: self.renameRequested.emit(item.data(INDEX)))
        self.new_button = QPushButton("New from selection")
        self.add_button = QPushButton("Add selection")
        self.remove_button = QPushButton("Take selection out")
        self.split_button = QPushButton("Split into regions…")
        self.select_button = QPushButton("Select its cells")
        self.rename_button = QPushButton("Rename…")
        self.up_button = QPushButton("Up")
        self.down_button = QPushButton("Down")
        self.delete_button = QPushButton("Delete")
        self.new_button.setToolTip("Make a region of the selected cells; they leave the regions they were in")
        self.add_button.setToolTip("The selected cells join the chosen region, leaving any other")
        self.remove_button.setToolTip("The selected cells leave every region")
        self.split_button.setToolTip("One region for each shape the stitches make, numbered line by line")
        self.delete_button.setToolTip("Forget the chosen region; its stitches stay, in no region")
        self.new_button.clicked.connect(self.newRequested.emit)
        self.add_button.clicked.connect(lambda: self._with_current(self.addRequested))
        self.remove_button.clicked.connect(self.removeRequested.emit)
        self.split_button.clicked.connect(self.splitRequested.emit)
        self.select_button.clicked.connect(lambda: self._with_current(self.selectRequested))
        self.rename_button.clicked.connect(lambda: self._with_current(self.renameRequested))
        self.up_button.clicked.connect(lambda: self._move(-1))
        self.down_button.clicked.connect(lambda: self._move(1))
        self.delete_button.clicked.connect(lambda: self._with_current(self.deleteRequested))
        self.note = QLabel()
        self.note.setWordWrap(True)
        buttons = QGridLayout()
        for i, button in enumerate((self.new_button, self.add_button, self.remove_button, self.split_button,
                                    self.select_button, self.rename_button, self.up_button, self.down_button,
                                    self.delete_button)):
            buttons.addWidget(button, i // 2, i % 2)
        layout = QVBoxLayout(self)
        layout.addLayout(settings)
        layout.addWidget(self.selection_note)
        layout.addWidget(self.list, 1)
        layout.addLayout(buttons)
        layout.addWidget(self.note)
        self._selected = 0
        self._usable = True
        self._loading = False

    @property
    def current(self) -> int | None:
        item = self.list.currentItem()
        return None if item is None else item.data(INDEX)

    def choose(self, index: int | None) -> None:
        self.list.setCurrentRow(-1 if index is None else index)

    def refresh(self, project: Project, selected: int) -> None:
        """Show ``project``'s regions, and what can be done with ``selected`` cells."""
        self._selected = selected
        self._usable = not project.stretches
        keep = self.current
        self._loading = True
        self.list.clear()
        parts = Parts(project) if project.regions else None
        for index, region in enumerate(project.regions):
            assert parts is not None
            crosses = sum(1 for c in project.cells if parts.owner.get(c.position) == index)
            ornaments = len(parts.ornaments.get(index, []))
            text = f"{region.name}: {crosses} crosses"
            if ornaments:
                text += f", {ornaments} ornament(s)"
            item = QListWidgetItem(text)
            item.setData(INDEX, index)
            item.setToolTip(f"Routed {_ordinal(index + 1)}; {len(region.cells)} cells; double-click to rename")
            self.list.addItem(item)
        if keep is not None and keep < len(project.regions):
            self.list.setCurrentRow(keep)
        self._loading = False
        if not self._usable:
            self.selection_note.setText("A pattern with open repeats has no regions or selection.")
        rest = 0
        if parts is not None:
            rest = sum(1 for c in project.cells if c.position not in parts.owner) + len(parts.ornaments.get(None, []))
        self.note.setText(
            "Each region is routed on its own, in this order, then the stitches in none."
            + (f" {rest} stitch(es) are in no region." if parts is not None and rest else "")
            if project.regions else "No regions: the whole pattern is routed together."
        )
        self.set_selected(selected)

    def set_selected(self, selected: int) -> None:
        """How many cells are selected, as the selection changes."""
        self._selected = selected
        if self._usable:
            self.selection_note.setText(f"{selected} cell(s) selected." if selected else
                                        "Nothing selected: pick a selection tool (rectangle, lasso, brush or shape)"
                                        " and mark cells.")
        self._enable()

    def _enable(self) -> None:
        has = self.current is not None
        count = self.list.count()
        self.new_button.setEnabled(self._usable and self._selected > 0)
        self.add_button.setEnabled(self._usable and self._selected > 0 and has)
        self.remove_button.setEnabled(self._usable and self._selected > 0 and count > 0)
        self.split_button.setEnabled(self._usable)
        for button in (self.select_button, self.rename_button, self.delete_button):
            button.setEnabled(has)
        self.up_button.setEnabled(has and self.current > 0)
        self.down_button.setEnabled(has and self.current < count - 1)

    def _chosen(self, _row: int) -> None:
        self._enable()
        if not self._loading:
            self.regionChosen.emit(self.current)

    def _with_current(self, signal) -> None:
        if self.current is not None:
            signal.emit(self.current)

    def _move(self, offset: int) -> None:
        if self.current is not None:
            self.moveRequested.emit(self.current, offset)


def _ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


__all__ = ["RegionPanel"]
