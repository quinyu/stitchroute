"""The side panel of colours (SPEC 7): the palette with its chart symbols, and the thread key.

The table lists each colour in palette order, which is the order colours are stitched in, with its symbol, DMC
and Anchor codes, how many full crosses and ornaments use it, and, while a route is current, its threads and their
length.
The selected row is the colour the tools paint with.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from stitchroute.core.model import SYMBOL_SHAPES, Project
from stitchroute.export.stats import RouteStats

from .symbols import colour_icon

COLUMNS = ("Colour", "DMC", "Anchor", "Crosses", "Orn.", "Threads", "m")
TIPS = (None, "DMC code", "Anchor code", "Full crosses", "Ornaments", "Threads in the current route",
        "Thread length in metres")


class PalettePanel(QWidget):
    colourSelected = Signal(object)  # a colour id, or None when the palette is empty
    addRequested = Signal()
    editRequested = Signal(str)
    removeRequested = Signal(str)
    moveRequested = Signal(str, int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        for column, tip in enumerate(TIPS):
            if tip:
                self.table.horizontalHeaderItem(column).setToolTip(tip)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in range(1, len(COLUMNS)):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._selection_changed)
        self.table.cellDoubleClicked.connect(lambda row, _column: self._request(self.editRequested))
        self.add_button = QPushButton("Add…")
        self.edit_button = QPushButton("Edit…")
        self.remove_button = QPushButton("Remove")
        self.up_button = QPushButton("↑")
        self.down_button = QPushButton("↓")
        self.up_button.setToolTip("Stitch this colour earlier")
        self.down_button.setToolTip("Stitch this colour later")
        for button in (self.up_button, self.down_button):
            button.setFixedWidth(36)
        self.add_button.clicked.connect(self.addRequested.emit)
        self.edit_button.clicked.connect(lambda: self._request(self.editRequested))
        self.remove_button.clicked.connect(lambda: self._request(self.removeRequested))
        self.up_button.clicked.connect(lambda: self._move(-1))
        self.down_button.clicked.connect(lambda: self._move(1))
        buttons = QHBoxLayout()
        for button in (self.add_button, self.edit_button, self.remove_button, self.up_button, self.down_button):
            buttons.addWidget(button)
        self.note = QLabel()
        self.note.setWordWrap(True)
        layout = QVBoxLayout(self)
        layout.addWidget(self.table)
        layout.addLayout(buttons)
        layout.addWidget(self.note)
        self._ids: list[str] = []
        self._current: str | None = None

    @property
    def current(self) -> str | None:
        return self._current

    def refresh(self, project: Project, stats: RouteStats | None, fabric_count: int) -> None:
        """Show ``project``'s palette; thread figures come from ``stats`` when a route is current."""
        self._ids = [c.id for c in project.colours]
        by_colour = {c.colour_id: c for c in stats.colours} if stats is not None else {}
        self.table.blockSignals(True)
        self.table.setRowCount(len(self._ids))
        for row, colour in enumerate(project.colours):
            name = QTableWidgetItem(colour_icon(colour), colour.name)
            name.setToolTip(f"{colour.id}: {colour.rgb}, symbol {colour.symbol.replace('_', ' ')}")
            crosses = sum(c.colour_id == colour.id for c in project.cells)
            ornaments = sum(o.colour_id == colour.id for o in project.ornaments)
            figures = by_colour.get(colour.id)
            values = [
                colour.dmc_code or "",
                colour.anchor_code or "",
                str(crosses),
                str(ornaments),
                str(figures.threads) if figures else "",
                f"{figures.length.metres(fabric_count):.2f}" if figures else "",
            ]
            self.table.setItem(row, 0, name)
            for column, value in enumerate(values, start=1):
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table.setItem(row, column, item)
        if self._current not in self._ids:
            self._current = self._ids[0] if self._ids else None
        if self._current is not None:
            self.table.selectRow(self._ids.index(self._current))
        else:
            self.table.clearSelection()
        self.table.blockSignals(False)
        full = len(self._ids) >= len(SYMBOL_SHAPES)
        self.add_button.setEnabled(not full)
        for button in (self.edit_button, self.remove_button, self.up_button, self.down_button):
            button.setEnabled(self._current is not None)
        self.note.setText(
            "Colours are stitched in this order. " + ("The palette is full: one colour per chart symbol." if full else "")
        )
        self.colourSelected.emit(self._current)

    def select(self, colour_id: str) -> None:
        if colour_id in self._ids:
            self._current = colour_id
            self.table.selectRow(self._ids.index(colour_id))

    def _selection_changed(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if rows:
            self._current = self._ids[rows[0].row()]
            self.colourSelected.emit(self._current)

    def _request(self, signal) -> None:
        if self._current is not None:
            signal.emit(self._current)

    def _move(self, offset: int) -> None:
        if self._current is not None:
            self.moveRequested.emit(self._current, offset)


__all__ = ["PalettePanel"]
