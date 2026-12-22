"""A list of a brand's flosses to choose a palette colour from (amendment 15).

DMC or Anchor; searchable by number or name, sorted by either; up to 32 favourites, marked with a star, come first.
A click on the star column, or the button below, makes the current floss a favourite or no longer one. A colour
typed in the search box (``#bd1136``, ``189 17 54``, ``hsv 345 91 74``), or given with :meth:`FlossPicker.set_near`,
puts the four flosses nearest to it by CIEDE2000 above everything else, with their difference in the ΔE column.
The last column lists the other brand's equivalents from the conversion table.
"""

from __future__ import annotations

from collections.abc import Mapping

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

from stitchroute.colour_match import difference, parse_colour
from stitchroute.core.errors import ModelError
from stitchroute.flosses import (
    MAX_FAVOURITES,
    NEAREST,
    Brand,
    Favourites,
    FavouritesFull,
    Floss,
    Order,
    equivalents,
    ordered,
)

from .settings import load_favourites, save_favourites

STAR, NO_STAR = "★", "☆"
STAR_COLUMN, NUMBER_COLUMN, NAME_COLUMN, DISTANCE_COLUMN, OTHER_COLUMN = range(5)
SEARCH_HINT = "Search by number or name, or type a colour: #bd1136, 189 17 54, hsv 345 91 74"

Index = QModelIndex | QPersistentModelIndex


def swatch(rgb: str, size: int = 16) -> QIcon:
    pixmap = QPixmap(size, size)
    pixmap.fill(QColor(rgb))
    return QIcon(pixmap)


def other_brand(brand: Brand) -> Brand:
    return Brand.ANCHOR if brand is Brand.DMC else Brand.DMC


class FlossModel(QAbstractTableModel):
    """The flosses shown: with a colour to match, the nearest four first; then those the search finds, favourites
    first, in the chosen order."""

    def __init__(self, flosses: tuple[Floss, ...], favourites: Favourites, parent=None) -> None:
        super().__init__(parent)
        self.flosses = flosses
        self.favourites = favourites
        self.order = Order.NUMBER
        self.search = ""
        #: A colour set from outside (dialled in the colour dialog), matched while the search is not a colour.
        self.near: str | None = None
        #: The colour matched now: the search's, if it reads as one, else :attr:`near`.
        self.target: str | None = None
        self.shown: list[Floss] = []
        self.distances: dict[str, float] = {}
        self._icons: dict[str, QIcon] = {}
        self._others: dict[str, str] = {}
        self.refresh()

    @property
    def brand(self) -> Brand:
        return self.flosses[0].brand if self.flosses else Brand.DMC

    def refresh(self) -> None:
        self.beginResetModel()
        typed = parse_colour(self.search)
        self.target = typed or self.near
        self.shown = ordered(self.flosses, self.order, self.favourites, "" if typed else self.search, self.target)
        target = self.target
        self.distances = {f.key: difference(target, f.rgb) for f in self.shown[:NEAREST]} if target else {}
        self.endResetModel()

    def row_of(self, floss: Floss | None) -> int | None:
        return next((i for i, f in enumerate(self.shown) if f == floss), None)

    def others(self, floss: Floss) -> str:
        """The other brand's equivalents of ``floss``, nearest in colour first, as ``"47, 9046"``."""
        if floss.key not in self._others:
            try:
                found = equivalents(floss)
            except (OSError, ModelError):  # no conversion table: the column stays empty
                found = ()
            self._others[floss.key] = ", ".join(f.number for f in found)
        return self._others[floss.key]

    def rowCount(self, parent: Index = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self.shown)

    def columnCount(self, parent: Index = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else 5

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole):  # noqa: N802
        if orientation != Qt.Orientation.Horizontal:
            return None
        if role == Qt.ItemDataRole.DisplayRole:
            return ("", "Number", "Name", "ΔE", f"≈ {other_brand(self.brand).value}")[section]
        if role == Qt.ItemDataRole.ToolTipRole:
            return {
                STAR_COLUMN: f"Favourites, shown first (at most {MAX_FAVOURITES})",
                DISTANCE_COLUMN: f"CIEDE2000 difference from {self.target}: smaller is closer",
                OTHER_COLUMN: f"{other_brand(self.brand).value} equivalents from the conversion chart",
            }.get(section)
        return None

    def data(self, index: Index, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        floss, column = self.shown[index.row()], index.column()
        favourite = floss in self.favourites
        distance = self.distances.get(floss.key)
        if role == Qt.ItemDataRole.DisplayRole:
            if column == DISTANCE_COLUMN:
                return "" if distance is None else f"{distance:.1f}"
            if column == OTHER_COLUMN:
                return self.others(floss)
            return (STAR if favourite else NO_STAR, floss.number, floss.name)[column]
        if role == Qt.ItemDataRole.DecorationRole and column == NUMBER_COLUMN:
            if floss.rgb not in self._icons:
                self._icons[floss.rgb] = swatch(floss.rgb)
            return self._icons[floss.rgb]
        if role == Qt.ItemDataRole.ToolTipRole:
            what = "a favourite: click the star to take it off" if favourite else "click the star to make it a favourite"
            near = "" if distance is None else f"; CIEDE2000 difference from {self.target}: {distance:.2f}"
            return f"{floss.key} {floss.name}, {floss.rgb}{near}; {what}"
        if role == Qt.ItemDataRole.FontRole and (favourite or distance is not None):
            font = QFont()
            font.setBold(favourite)
            font.setItalic(distance is not None)
            return font
        if role == Qt.ItemDataRole.TextAlignmentRole and column in (STAR_COLUMN, DISTANCE_COLUMN):
            return int(Qt.AlignmentFlag.AlignCenter)
        return None


class FlossPicker(QWidget):
    chosen = Signal(object)  # the Floss picked

    def __init__(self, catalogues: Mapping[Brand, tuple[Floss, ...]] | tuple[Floss, ...],
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        if not isinstance(catalogues, Mapping):
            catalogues = {catalogues[0].brand: catalogues} if catalogues else {}
        self.catalogues = {brand: flosses for brand, flosses in catalogues.items() if flosses}
        self._quiet = False  # while the list moves to a floss without the user picking it
        self.brand_box = QComboBox()
        for brand in self.catalogues:
            self.brand_box.addItem(brand.value, brand)
        self.brand_box.setVisible(len(self.catalogues) > 1)
        self.search = QLineEdit()
        self.search.setPlaceholderText(SEARCH_HINT)
        self.search.setToolTip(SEARCH_HINT)
        self.search.setClearButtonEnabled(True)
        self.order_box = QComboBox()
        for order in Order:
            self.order_box.addItem(order.label, order)
        first = next(iter(self.catalogues.values()), ())
        self.model = FlossModel(first, load_favourites(), self)
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(self.fontMetrics().height() + 6)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(STAR_COLUMN, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(NAME_COLUMN, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(STAR_COLUMN, 28)
        self.table.setColumnWidth(NUMBER_COLUMN, 92)
        self.table.setColumnWidth(DISTANCE_COLUMN, 44)
        self.table.setColumnWidth(OTHER_COLUMN, 92)
        self.favourite_button = QPushButton()
        self.count = QLabel()
        self.count.setWordWrap(True)

        top = QHBoxLayout()
        top.addWidget(self.brand_box)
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

        self.brand_box.currentIndexChanged.connect(self._brand_changed)
        self.search.textChanged.connect(self._refilter)
        self.order_box.currentIndexChanged.connect(self._refilter)
        self.table.selectionModel().currentRowChanged.connect(self._row_changed)
        self.table.clicked.connect(self._clicked)
        self.favourite_button.clicked.connect(lambda: self.toggle_favourite(self.current()))
        self._show_columns()
        self._show_favourites()

    @property
    def favourites(self) -> Favourites:
        return self.model.favourites

    @property
    def brand(self) -> Brand:
        return self.model.brand

    def current(self) -> Floss | None:
        index = self.table.currentIndex()
        return self.model.shown[index.row()] if index.isValid() else None

    def set_brand(self, brand: Brand) -> None:
        if brand in self.catalogues:
            self.brand_box.setCurrentIndex(self.brand_box.findData(brand))

    def set_near(self, rgb: str | None) -> None:
        """Show the four flosses nearest to ``rgb`` by CIEDE2000 first (while the search is not a colour); ``None``
        to stop."""
        self.model.near = rgb
        self._refilter()

    def select(self, floss: Floss | None, emit: bool = False) -> None:
        """Make ``floss`` the current row (showing its brand, and clearing the search if it hides it), and scroll
        to it."""
        if floss is None or floss.brand not in self.catalogues:
            return
        self.set_brand(floss.brand)
        if self.model.row_of(floss) is None:
            self.search.clear()
        row = self.model.row_of(floss)
        if row is None:
            return
        self._quiet = not emit
        try:
            index = self.model.index(row, NUMBER_COLUMN)
            self.table.setCurrentIndex(index)
            self.table.scrollTo(index, QAbstractItemView.ScrollHint.PositionAtCenter)
        finally:
            self._quiet = False
        self._show_favourites()

    def set_order(self, order: Order) -> None:
        self.order_box.setCurrentIndex(self.order_box.findData(order))

    def _brand_changed(self) -> None:
        brand = self.brand_box.currentData()
        if brand is None or brand == self.model.brand:
            return
        self.model.flosses = self.catalogues[brand]
        self._refilter()
        self.table.scrollToTop()

    def _refilter(self) -> None:
        current = self.current()
        self.model.search = self.search.text()
        self.model.order = self.order_box.currentData()
        self.model.refresh()
        self._show_columns()
        self._reselect(current)

    def _show_columns(self) -> None:
        self.table.setColumnHidden(DISTANCE_COLUMN, self.model.target is None)

    def _reselect(self, floss: Floss | None) -> None:
        row = self.model.row_of(floss)
        if row is not None:
            self._quiet = True
            try:
                index = self.model.index(row, NUMBER_COLUMN)
                self.table.setCurrentIndex(index)
                self.table.scrollTo(index)
            finally:
                self._quiet = False
        elif self.model.target is not None:
            self.table.scrollToTop()
        self._show_favourites()

    def _row_changed(self, current: QModelIndex, _previous: QModelIndex) -> None:
        self._show_favourites()
        if current.isValid() and not self._quiet:
            self.chosen.emit(self.model.shown[current.row()])

    def _clicked(self, index: QModelIndex) -> None:
        if index.isValid() and index.column() == STAR_COLUMN:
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
        text = f"Favourites: {len(self.favourites)} of {MAX_FAVOURITES}, shown first."
        if self.model.target is not None:
            text = f"Nearest to {self.model.target} first (CIEDE2000). " + text
        self.count.setText(text)


__all__ = ["NO_STAR", "SEARCH_HINT", "STAR", "FlossModel", "FlossPicker", "other_brand", "swatch"]
