"""A list of a brand's flosses to choose a palette colour from (amendment 15).

Searchable by number or name, sorted by either; up to 32 favourites, marked with a star, come first. A click on
the star column, or the button below, makes the current floss a favourite or no longer one.
"""

from __future__ import annotations

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QPersistentModelIndex, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from stitchroute.flosses import MAX_FAVOURITES, Favourites, FavouritesFull, Floss, Order, ordered

from .settings import load_favourites, save_favourites

STAR, NO_STAR = "★", "☆"
COLUMNS = ("", "Number", "Name")

Index = QModelIndex | QPersistentModelIndex


def swatch(rgb: str, size: int = 16) -> QIcon:
    pixmap = QPixmap(size, size)
    pixmap.fill(QColor(rgb))
    return QIcon(pixmap)


class FlossModel(QAbstractTableModel):
    """The flosses shown: those the search finds, favourites first, in the chosen order."""

    def __init__(self, flosses: tuple[Floss, ...], favourites: Favourites, parent=None) -> None:
        super().__init__(parent)
        self.flosses = flosses
        self.favourites = favourites
        self.order = Order.NUMBER
        self.search = ""
        self.shown: list[Floss] = []
        self._icons: dict[str, QIcon] = {}
        self.refresh()

    def refresh(self) -> None:
        self.beginResetModel()
        self.shown = ordered(self.flosses, self.order, self.favourites, self.search)
        self.endResetModel()

    def row_of(self, floss: Floss | None) -> int | None:
        return next((i for i, f in enumerate(self.shown) if f == floss), None)

    def rowCount(self, parent: Index = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self.shown)

    def columnCount(self, parent: Index = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(COLUMNS)

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole):  # noqa: N802
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return COLUMNS[section]
        if role == Qt.ItemDataRole.ToolTipRole and section == 0:
            return f"Favourites, shown first (at most {MAX_FAVOURITES})"
        return None

    def data(self, index: Index, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        floss, column = self.shown[index.row()], index.column()
        favourite = floss in self.favourites
        if role == Qt.ItemDataRole.DisplayRole:
            return (STAR if favourite else NO_STAR, floss.number, floss.name)[column]
        if role == Qt.ItemDataRole.DecorationRole and column == 1:
            if floss.rgb not in self._icons:
                self._icons[floss.rgb] = swatch(floss.rgb)
            return self._icons[floss.rgb]
        if role == Qt.ItemDataRole.ToolTipRole:
            what = "a favourite: click the star to take it off" if favourite else "click the star to make it a favourite"
            return f"{floss.key} {floss.name}, {floss.rgb}; {what}"
        if role == Qt.ItemDataRole.FontRole and favourite:
            font = QFont()
            font.setBold(True)
            return font
        if role == Qt.ItemDataRole.TextAlignmentRole and column == 0:
            return int(Qt.AlignmentFlag.AlignCenter)
        return None


class FlossPicker(QWidget):
    chosen = Signal(object)  # the Floss picked

    def __init__(self, flosses: tuple[Floss, ...], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._quiet = False  # while the list moves to a floss without the user picking it
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search by number or name")
        self.search.setClearButtonEnabled(True)
        self.order_box = QComboBox()
        for order in Order:
            self.order_box.addItem(order.label, order)
        self.model = FlossModel(flosses, load_favourites(), self)
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(self.fontMetrics().height() + 6)
        header = self.table.horizontalHeader()
        header.setStretchLastSection(True)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(0, 28)
        self.table.setColumnWidth(1, 92)
        self.favourite_button = QPushButton()
        self.count = QLabel()

        top = QHBoxLayout()
        top.addWidget(self.search, 1)
        top.addWidget(QLabel("Sort by"))
        top.addWidget(self.order_box)
        bottom = QHBoxLayout()
        bottom.addWidget(self.favourite_button)
        bottom.addWidget(self.count, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(top)
        layout.addWidget(self.table, 1)
        layout.addLayout(bottom)

        self.search.textChanged.connect(self._refilter)
        self.order_box.currentIndexChanged.connect(self._refilter)
        self.table.selectionModel().currentRowChanged.connect(self._row_changed)
        self.table.clicked.connect(self._clicked)
        self.favourite_button.clicked.connect(lambda: self.toggle_favourite(self.current()))
        self._show_favourites()

    @property
    def favourites(self) -> Favourites:
        return self.model.favourites

    def current(self) -> Floss | None:
        index = self.table.currentIndex()
        return self.model.shown[index.row()] if index.isValid() else None

    def select(self, floss: Floss | None, emit: bool = False) -> None:
        """Make ``floss`` the current row (clearing the search if it hides it), and scroll to it."""
        if floss is None:
            return
        if self.model.row_of(floss) is None:
            self.search.clear()
        row = self.model.row_of(floss)
        if row is None:
            return
        self._quiet = not emit
        try:
            index = self.model.index(row, 1)
            self.table.setCurrentIndex(index)
            self.table.scrollTo(index, QAbstractItemView.ScrollHint.PositionAtCenter)
        finally:
            self._quiet = False
        self._show_favourites()

    def set_order(self, order: Order) -> None:
        self.order_box.setCurrentIndex(self.order_box.findData(order))

    def _refilter(self) -> None:
        current = self.current()
        self.model.search = self.search.text()
        self.model.order = self.order_box.currentData()
        self.model.refresh()
        self._reselect(current)

    def _reselect(self, floss: Floss | None) -> None:
        row = self.model.row_of(floss)
        if row is not None:
            self._quiet = True
            try:
                index = self.model.index(row, 1)
                self.table.setCurrentIndex(index)
                self.table.scrollTo(index)
            finally:
                self._quiet = False
        self._show_favourites()

    def _row_changed(self, current: QModelIndex, _previous: QModelIndex) -> None:
        self._show_favourites()
        if current.isValid() and not self._quiet:
            self.chosen.emit(self.model.shown[current.row()])

    def _clicked(self, index: QModelIndex) -> None:
        if index.isValid() and index.column() == 0:
            self.toggle_favourite(self.model.shown[index.row()])

    def toggle_favourite(self, floss: Floss | None) -> None:
        """Make ``floss`` a favourite, or no longer one; a full list says so and changes nothing."""
        if floss is None:
            return
        try:
            self.favourites.toggle(floss)
        except FavouritesFull as exc:
            self.count.setText(f"{str(exc).capitalize()}.")
            return
        save_favourites(self.favourites)
        self.model.refresh()
        self._reselect(floss)

    def _show_favourites(self) -> None:
        floss = self.current()
        favourite = floss is not None and floss in self.favourites
        self.favourite_button.setText(f"{NO_STAR} Take off favourites" if favourite else f"{STAR} Add to favourites")
        self.favourite_button.setEnabled(floss is not None and (favourite or not self.favourites.full))
        self.count.setText(f"Favourites: {len(self.favourites)} of {MAX_FAVOURITES}, shown first.")


__all__ = ["FlossModel", "FlossPicker", "STAR", "NO_STAR", "swatch"]
