"""The replay's step table (SPEC 7, replay panel): one row per needle step, the columns of the PDF's step table."""

from __future__ import annotations

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QObject, QPersistentModelIndex, Qt
from PySide6.QtGui import QIcon

from stitchroute.core.model import Project
from stitchroute.replay import Replay, flags_text, hole_text, step_kind_text

from .symbols import colour_icon

COLUMNS = ("Step", "Stitch", "Thread", "Kind", "Colour", "From", "To", "Cost", "Flags")
NUMERIC = {0, 1, 2, 7}

Index = QModelIndex | QPersistentModelIndex


class StepTableModel(QAbstractTableModel):
    """The steps of a :class:`Replay`, computed row by row as the view asks, so long routes stay quick."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.replay: Replay | None = None
        self._names: dict[str, str] = {}
        self._icons: dict[str, QIcon] = {}

    def set_replay(self, replay: Replay | None, project: Project | None) -> None:
        self.beginResetModel()
        self.replay = replay
        colours = project.colours if project is not None else ()
        self._names = {c.id: c.name for c in colours}
        self._icons = {c.id: colour_icon(c) for c in colours}
        self.endResetModel()

    def rowCount(self, parent: Index = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() or self.replay is None else len(self.replay)

    def columnCount(self, parent: Index = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(COLUMNS)

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole):  # noqa: N802
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return COLUMNS[section]
        return None

    def text(self, row: int, column: int) -> str:
        """The cell's text: as the PDF's step table writes it."""
        replay = self.replay
        assert replay is not None
        step = replay.steps[row]
        if column == 0:
            return str(row + 1)
        if column == 1:
            return str(replay.stitch_of.get(row, ""))
        if column == 2:
            return str(replay.thread_of[row] + 1)
        if column == 3:
            return step_kind_text(step)
        if column == 4:
            return self._names.get(step.colour_id or "", step.colour_id or "")
        if column == 5:
            return hole_text(step.p1)
        if column == 6:
            return hole_text(step.p2)
        if column == 7:
            return str(step.cost) if step.cost else ""
        return flags_text(step)

    def data(self, index: Index, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or self.replay is None:
            return None
        row, column = index.row(), index.column()
        if role == Qt.ItemDataRole.DisplayRole:
            return self.text(row, column)
        if role == Qt.ItemDataRole.TextAlignmentRole and column in NUMERIC:
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if role == Qt.ItemDataRole.DecorationRole and column == 4:
            return self._icons.get(self.replay.steps[row].colour_id or "")
        if role == Qt.ItemDataRole.ToolTipRole:
            return self.replay.describe(row + 1, self._names)
        return None


__all__ = ["COLUMNS", "StepTableModel"]
