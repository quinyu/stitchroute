"""Dialogs: a new project, a palette colour, the project's properties, and the PDF export options."""

from __future__ import annotations

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QWidget,
)

from stitchroute.core.errors import ModelError
from stitchroute.core.model import DEFAULT_FABRIC_COUNT, MAX_GRID_SIZE, SYMBOL_SHAPES, Colour, Project
from stitchroute.editing import colour_id_for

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
FIRST_COLOUR = Colour("black", "Black", "#1a1a1a", "circle", "310")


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
        form = QFormLayout(self)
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
        form.addRow("Name", self.name)
        form.addRow("Colour", self.rgb_button)
        form.addRow("Chart symbol", self.symbol)
        form.addRow("DMC code", self.dmc)
        form.addRow(_buttons(self))
        self.symbol.currentIndexChanged.connect(self._show)
        self._show()

    def _pick(self) -> None:
        chosen = QColorDialog.getColor(QColor(self.rgb), self, "Thread colour")
        if chosen.isValid():
            self.rgb = chosen.name()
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
        colour_id = self._colour.id if self._colour else colour_id_for(name, [c.id for c in self._project.colours])
        return Colour(colour_id, name, self.rgb, self.symbol.currentData(), dmc)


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


__all__ = ["FIRST_COLOUR", "ColourDialog", "ExportPdfDialog", "NewProjectDialog", "PropertiesDialog"]
