"""Dialogs: a new project, a palette colour, the project's properties, the PDF export options, cropping and the
repeats kept for routing."""

from __future__ import annotations

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QLabel,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QListWidget,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from stitchroute.core.errors import ModelError
from stitchroute.core.model import DEFAULT_FABRIC_COUNT, MAX_GRID_SIZE, SYMBOL_SHAPES, Colour, Project, Repeat, RepeatAxis
from stitchroute.editing import colour_id_for, crop_box, pattern_extent, repeat_position_text
from stitchroute.flosses import Brand, Floss, catalogue, equivalents, find

from .floss_picker import FlossPicker
from .symbols import colour_icon


def _buttons(dialog: QDialog) -> QDialogButtonBox:
    box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    box.accepted.connect(dialog.accept)
    box.rejected.connect(dialog.reject)
    return box


def _spin(low: int, high: int, value: int, suffix: str = "") -> QSpinBox:
    spin = QSpinBox()
    spin.setRange(low, high)
    spin.setValue(value)
    if suffix:
        spin.setSuffix(suffix)
    return spin


#: The colour a new project starts with, so there is something to paint with.
FIRST_COLOUR = Colour("black", "Black", "#1a1a1a", "circle", "310", "403")


class NewProjectDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("New project")
        form = QFormLayout(self)
        self.name = QLineEdit("Untitled")
        self.width_spin = _spin(1, MAX_GRID_SIZE, 50, " cells")
        self.height_spin = _spin(1, MAX_GRID_SIZE, 50, " cells")
        self.fabric = _spin(1, 60, DEFAULT_FABRIC_COUNT, " stitches per inch")
        form.addRow("Name", self.name)
        form.addRow("Width", self.width_spin)
        form.addRow("Height", self.height_spin)
        form.addRow("Fabric count", self.fabric)
        form.addRow(_buttons(self))

    def project(self) -> Project:
        return Project(
            self.width_spin.value(),
            self.height_spin.value(),
            name=self.name.text().strip() or "Untitled",
            fabric_count=self.fabric.value(),
            colours=[FIRST_COLOUR],
        )


class ColourDialog(QDialog):
    """Edit one palette colour; for a new one, ``colour`` is ``None`` and the id is made from the name."""

    def __init__(self, project: Project, colour: Colour | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._project = project
        self._colour = colour
        self.setWindowTitle("Edit colour" if colour else "Add colour")
        layout = QVBoxLayout(self)
        catalogues = {}
        for brand in Brand:
            try:
                catalogues[brand] = catalogue(brand)
            except (OSError, ModelError) as exc:  # a broken install: the dialog still works without the list
                layout.addWidget(QLabel(f"The {brand.value} colour list could not be read: {exc}"))
        self.picker = FlossPicker(catalogues) if catalogues else None
        if self.picker is not None:
            hint = QLabel(
                "Pick a thread; or type a colour in the search box, or set one with the Colour button, to see the "
                "four nearest threads first."
            )
            hint.setWordWrap(True)
            layout.addWidget(hint)
            layout.addWidget(self.picker, 1)
            self.resize(640, 680)
        form = QFormLayout()
        layout.addLayout(form)
        self.name = QLineEdit(colour.name if colour else "")
        self.rgb = colour.rgb if colour else "#c62828"
        self.rgb_button = QPushButton()
        self.rgb_button.clicked.connect(self._pick)
        self.symbol = QComboBox()
        used = {c.symbol for c in project.colours if colour is None or c.id != colour.id}
        for shape in SYMBOL_SHAPES:
            if shape not in used:
                self.symbol.addItem(shape.replace("_", " "), shape)
        if colour is not None:
            self.symbol.setCurrentIndex(self.symbol.findData(colour.symbol))
        self.dmc = QLineEdit(colour.dmc_code or "" if colour else "")
        self.dmc.setPlaceholderText("optional")
        self.anchor = QLineEdit(colour.anchor_code or "" if colour else "")
        self.anchor.setPlaceholderText("optional")
        form.addRow("Name", self.name)
        form.addRow("Colour", self.rgb_button)
        form.addRow("Chart symbol", self.symbol)
        form.addRow("DMC code", self.dmc)
        form.addRow("Anchor code", self.anchor)
        layout.addWidget(_buttons(self))
        self.symbol.currentIndexChanged.connect(self._show)
        known = None
        if colour is not None:
            known = (find(colour.dmc_code) if Brand.DMC in catalogues else None) or (
                find(colour.anchor_code, Brand.ANCHOR) if Brand.ANCHOR in catalogues else None
            )
        #: The name a picked floss gave the colour: picking another renames it only while it still has that name.
        self._floss_name = known.name if known else ""
        if self.picker is not None:
            if known is not None:
                self.picker.select(known)
            elif colour is not None:  # a colour of no known thread: the threads nearest to it come first
                self.picker.set_near(colour.rgb)
            self.picker.chosen.connect(self.use_floss)
            self.dmc.textEdited.connect(lambda text: self.picker.select(find(text)))
            self.anchor.textEdited.connect(lambda text: self.picker.select(find(text, Brand.ANCHOR)))
        self._show()

    def use_floss(self, floss: Floss) -> None:
        """Take the floss's colour, its name unless the colour was given a name of its own, its number as the code
        of its brand, and as the other brand's code its equivalent nearest in colour, if the conversion table has
        one (else that code is cleared)."""
        self.rgb = floss.rgb
        own, other = (self.dmc, self.anchor) if floss.brand is Brand.DMC else (self.anchor, self.dmc)
        own.setText(floss.number)
        other.setText(self._equivalent(floss))
        if self.name.text().strip() in ("", self._floss_name):
            self.name.setText(floss.name)
        self._floss_name = floss.name
        self._show()

    @staticmethod
    def _equivalent(floss: Floss) -> str:
        try:
            found = equivalents(floss)
        except (OSError, ModelError):
            return ""
        return found[0].number if found else ""

    def _pick(self) -> None:
        chosen = QColorDialog.getColor(QColor(self.rgb), self, "Thread colour")
        if chosen.isValid():
            self.set_rgb(chosen.name())

    def set_rgb(self, rgb: str) -> None:
        """A colour set by hand: it is the colour now, and the threads nearest to it come first in the list."""
        self.rgb = rgb.lower()
        if self.picker is not None:
            self.picker.set_near(self.rgb)
        self._show()

    def _show(self) -> None:
        self.rgb_button.setText(self.rgb)
        shape = self.symbol.currentData() or SYMBOL_SHAPES[0]
        self.rgb_button.setIcon(colour_icon(Colour("x", "x", self.rgb, shape)))

    def colour(self) -> Colour:
        """The edited colour; raises :class:`ModelError` if a field is not valid."""
        name = self.name.text().strip()
        if not name:
            raise ModelError("a colour needs a name")
        dmc = self.dmc.text().strip() or None
        anchor = self.anchor.text().strip() or None
        colour_id = self._colour.id if self._colour else colour_id_for(name, [c.id for c in self._project.colours])
        return Colour(colour_id, name, self.rgb, self.symbol.currentData(), dmc, anchor)


class PropertiesDialog(QDialog):
    def __init__(self, project: Project, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Project properties")
        form = QFormLayout(self)
        self.name = QLineEdit(project.name)
        self.fabric = _spin(1, 60, project.fabric_count, " stitches per inch")
        form.addRow("Name", self.name)
        form.addRow("Fabric count", self.fabric)
        form.addRow(_buttons(self))


class ExportPdfDialog(QDialog):
    """The PDF options of SPEC 8: the step-table appendix, enlarged route pages, tinted symbols."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Export PDF")
        form = QFormLayout(self)
        self.step_table = QCheckBox("Add the full step table as an appendix")
        self.enlarged = QCheckBox("Add 12 mm route pages for each thread, every stitch numbered")
        self.tint = QCheckBox("Tint chart symbols with their colour")
        self.tint.setChecked(True)
        for box in (self.step_table, self.enlarged, self.tint):
            form.addRow(box)
        form.addRow(_buttons(self))


class CropDialog(QDialog):
    """Crop to the pattern's extent with padding on each side; the new size shows as the padding changes."""

    def __init__(self, project: Project, padding: tuple[int, int, int, int] = (0, 0, 0, 0),
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._project = project
        self.setWindowTitle("Crop to pattern")
        extent = pattern_extent(project)
        assert extent is not None, "a pattern with no stitches has nothing to crop to"
        x0, y0, x1, y1 = extent
        form = QFormLayout(self)
        found = QLabel(
            f"The stitches cover columns {x0 + 1} to {x1} and rows {y0 + 1} to {y1}: {x1 - x0} x {y1 - y0} cells."
        )
        found.setWordWrap(True)
        form.addRow(found)
        self.spins = {}
        for name, value in zip(("Top", "Bottom", "Left", "Right"), padding):
            spin = _spin(0, MAX_GRID_SIZE - max(x1 - x0, y1 - y0), value, " cells")
            spin.valueChanged.connect(self._show)
            self.spins[name] = spin
            form.addRow(f"{name} padding", spin)
        self.result_label = QLabel()
        self.result_label.setWordWrap(True)
        form.addRow(self.result_label)
        buttons = _buttons(self)
        self.ok = buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.ok.setText("Crop")
        form.addRow(buttons)
        self._show()

    def padding(self) -> tuple[int, int, int, int]:
        """``(top, bottom, left, right)`` in cells."""
        return tuple(self.spins[name].value() for name in ("Top", "Bottom", "Left", "Right"))

    def _show(self) -> None:
        p = self._project
        try:
            _, _, width, height = crop_box(p, *self.padding())
        except ModelError as exc:
            self.result_label.setText(str(exc))
            self.ok.setEnabled(False)
            return
        same = (width, height) == (p.width, p.height) and crop_box(p, *self.padding())[:2] == (0, 0)
        self.ok.setEnabled(not same)
        self.result_label.setText(
            f"New size: {width} x {height} cells (now {p.width} x {p.height})."
            + (" That is the grid as it is." if same else " Only empty cells are dropped.")
        )


def describe_repeat(repeat: Repeat, length: int) -> str:
    """Three lines for a kept repeat on a grid ``length`` columns (rows) long: kind and rows, the part, the copies."""
    across = repeat.axis is RepeatAxis.ACROSS
    other = "rows" if across else "columns"

    def at(t: int) -> str:
        return repeat_position_text(repeat.axis, t, length)

    return (
        f"{repeat.kind.value.capitalize()} {'across' if across else 'down'}, every {repeat.span / 2:g}"
        f" {'columns' if across else 'rows'}, in {other} {repeat.band[0] + 1} to {repeat.band[1] + 1}\n"
        f"The part repeated: from {at(repeat.start)} to {at(repeat.end)}\n"
        f"Copies: from {at(repeat.extent[0])} to {at(repeat.extent[1])}"
    )


class KeptRepeatsDialog(QDialog):
    """The repeats kept for routing; one can be forgotten (an undo step), which leaves its stitches as they are."""

    def __init__(self, window, parent: QWidget | None = None) -> None:
        super().__init__(parent or window)
        self._window = window
        self.setWindowTitle("Kept repeats")
        form = QFormLayout(self)
        note = QLabel(
            "The router copies needle routes along these repeats where the stitches still follow them."
            " Forgetting one keeps its stitches."
        )
        note.setWordWrap(True)
        form.addRow(note)
        self.list = QListWidget()
        self.list.setMinimumWidth(560)
        self.list.setSpacing(3)
        form.addRow(self.list)
        self.forget = QPushButton("Forget")
        self.forget.clicked.connect(self._forget)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(self.reject)
        close.addButton(self.forget, QDialogButtonBox.ButtonRole.ActionRole)
        form.addRow(close)
        self.list.currentRowChanged.connect(lambda _: self._buttons())
        self.refresh()

    def refresh(self) -> None:
        row = self.list.currentRow()
        self.list.clear()
        p = self._window.project
        for number, repeat in enumerate(p.repeats, start=1):
            length = p.width if repeat.axis is RepeatAxis.ACROSS else p.height
            self.list.addItem(f"{number}. {describe_repeat(repeat, length)}")
        if not p.repeats:
            self.list.addItem("No repeats are kept. Edit > Repeat… keeps each repeat it makes.")
        else:
            self.list.setCurrentRow(min(max(row, 0), len(p.repeats) - 1))
        self._buttons()

    def _buttons(self) -> None:
        self.forget.setEnabled(bool(self._window.project.repeats) and self.list.currentRow() >= 0)

    def _forget(self) -> None:
        row = self.list.currentRow()
        if 0 <= row < len(self._window.project.repeats):
            self._window.forget_repeat(row)
            self.refresh()


__all__ = [
    "FIRST_COLOUR",
    "ColourDialog",
    "CropDialog",
    "ExportPdfDialog",
    "KeptRepeatsDialog",
    "NewProjectDialog",
    "PropertiesDialog",
    "describe_repeat",
]
