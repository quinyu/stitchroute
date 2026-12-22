"""The repeat dialog (SPEC amendment 12): repeat part of the pattern to its sides, clean or flipped.

The dialog stays open beside the window. While it is open the canvas previews the repeat (the copies faded) and a
drag along the pattern sets the two positions; editing tools wait until it closes.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QSpinBox,
    QWidget,
)

from stitchroute.core.errors import ModelError
from stitchroute.editing import (
    RepeatAxis,
    RepeatKind,
    RepeatPlan,
    RepeatSides,
    RepeatSpec,
    pattern_extent,
    plan_repeat,
    repeat_position_text,
    repeated,
)

if TYPE_CHECKING:
    from .main_window import MainWindow

AXES = ((RepeatAxis.ACROSS, "Left and right"), (RepeatAxis.DOWN, "Up and down"))
KINDS = (
    (RepeatKind.CLEAN, "Clean: every copy as drawn"),
    (RepeatKind.FLIPPED, "Flipped: every other copy mirrored"),
)
SIDES = {
    RepeatAxis.ACROSS: ("Both sides", "Left only", "Right only"),
    RepeatAxis.DOWN: ("Both sides", "Above only", "Below only"),
}


def _row(*widgets: QWidget) -> QWidget:
    box = QWidget()
    layout = QHBoxLayout(box)
    layout.setContentsMargins(0, 0, 0, 0)
    for widget in widgets:
        layout.addWidget(widget)
    layout.addStretch(1)
    return box


class RepeatDialog(QDialog):
    """Set up a repeat; the window's canvas previews it until the dialog closes."""

    def __init__(self, window: MainWindow) -> None:
        super().__init__(window)
        self._window = window
        self._updating = False
        self.plan: RepeatPlan | None = None
        self.setWindowTitle("Repeat")
        self.setModal(False)
        form = QFormLayout(self)

        self.axis_box = QComboBox()
        for axis, label in AXES:
            self.axis_box.addItem(label, axis)
        form.addRow("Copies go", self.axis_box)
        self.kind_box = QComboBox()
        for kind, label in KINDS:
            self.kind_box.addItem(label, kind)
        form.addRow("Kind", self.kind_box)

        self.start_spin, self.end_spin = QDoubleSpinBox(), QDoubleSpinBox()
        self.start_text, self.end_text = QLabel(), QLabel()
        self.start_label, self.end_label = QLabel(), QLabel()
        for spin in (self.start_spin, self.end_spin):
            spin.setDecimals(1)
            spin.setSuffix(" cells")
            spin.setKeyboardTracking(False)
            spin.valueChanged.connect(self._positions_edited)
        form.addRow(self.start_label, _row(self.start_spin, self.start_text))
        form.addRow(self.end_label, _row(self.end_spin, self.end_text))

        self.band_first, self.band_last = QSpinBox(), QSpinBox()
        for spin in (self.band_first, self.band_last):
            spin.setKeyboardTracking(False)
            spin.valueChanged.connect(self.refresh)
        self.band_label = QLabel()
        form.addRow(self.band_label, _row(self.band_first, QLabel("to"), self.band_last))
        self.sides_box = QComboBox()
        for sides in RepeatSides:
            self.sides_box.addItem("", sides)
        self.sides_box.currentIndexChanged.connect(self.refresh)
        form.addRow("Copies", self.sides_box)
        self.whole_box = QCheckBox("Whole copies only")
        self.whole_box.toggled.connect(self.refresh)
        form.addRow(self.whole_box)

        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.summary.setMinimumWidth(380)
        form.addRow(self.summary)
        hint = QLabel(
            "Drag along the pattern to set the start and end. A flipped repeat can turn in the middle of a cell;"
            " that cell stays part of what is repeated."
        )
        hint.setWordWrap(True)
        hint.setEnabled(False)
        form.addRow(hint)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.apply_button = buttons.addButton("Repeat", QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.accepted.connect(self.apply)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

        self.axis_box.currentIndexChanged.connect(self._axis_changed)
        self.kind_box.currentIndexChanged.connect(self._kind_changed)
        window.canvas.repeatPicked.connect(self.set_positions)
        self._axis_changed()

    # -- the controls -----------------------------------------------------------

    @property
    def axis(self) -> RepeatAxis:
        return self.axis_box.currentData()

    @property
    def kind(self) -> RepeatKind:
        return self.kind_box.currentData()

    def _lengths(self) -> tuple[int, int]:
        """The grid's cells along the axis and across it."""
        p = self._window.project
        return (p.width, p.height) if self.axis is RepeatAxis.ACROSS else (p.height, p.width)

    def _step(self) -> int:
        """Positions in half cells: any for a flipped repeat, grid lines (every 2) for a clean one."""
        return 2 if self.kind is RepeatKind.CLEAN else 1

    def _halves(self, spin: QDoubleSpinBox) -> int:
        step = self._step()
        return round(spin.value() * 2 / step) * step

    def _set_halves(self, spin: QDoubleSpinBox, t: int) -> None:
        spin.blockSignals(True)
        spin.setValue(t / 2)
        spin.blockSignals(False)

    def _axis_changed(self) -> None:
        """A new axis: positions around the stitches along it, every row (column), labels to match."""
        across = self.axis is RepeatAxis.ACROSS
        self.start_label.setText("Start, from the left" if across else "Start, from the top")
        self.end_label.setText("End, from the left" if across else "End, from the top")
        self.band_label.setText("Rows" if across else "Columns")
        for index, label in enumerate(SIDES[self.axis]):
            self.sides_box.setItemText(index, label)
        self._update_ranges()
        length, other = self._lengths()
        extent = pattern_extent(self._window.project)
        if extent is None:
            start, end = 0, 2 * min(length, 10)
        else:
            x0, y0, x1, y1 = extent
            start, end = (2 * x0, 2 * x1) if across else (2 * y0, 2 * y1)
        self._set_halves(self.start_spin, start)
        self._set_halves(self.end_spin, end)
        for spin, value in ((self.band_first, 1), (self.band_last, other)):
            spin.blockSignals(True)
            spin.setValue(value)
            spin.blockSignals(False)
        self.refresh()

    def _kind_changed(self) -> None:
        """A clean repeat starts and ends on grid lines: positions in the middle of a cell move to one."""
        step = self._step()
        for spin in (self.start_spin, self.end_spin):
            spin.setSingleStep(step / 2)
        start, end = self._halves(self.start_spin), self._halves(self.end_spin)
        if start == end:
            end = start + step if start + step <= 2 * self._lengths()[0] else start - step
        self._set_halves(self.start_spin, start)
        self._set_halves(self.end_spin, end)
        self.refresh()

    def _update_ranges(self) -> None:
        length, other = self._lengths()
        for spin in (self.start_spin, self.end_spin):
            spin.blockSignals(True)
            spin.setRange(0, length)
            spin.setSingleStep(self._step() / 2)
            spin.blockSignals(False)
        for spin in (self.band_first, self.band_last):
            spin.blockSignals(True)
            spin.setRange(1, other)
            spin.blockSignals(False)

    def _positions_edited(self) -> None:
        """Snap typed positions to grid lines, and for a flipped repeat to the middles of cells too."""
        for spin in (self.start_spin, self.end_spin):
            self._set_halves(spin, self._halves(spin))
        self.refresh()

    def set_positions(self, start: int, end: int) -> None:
        """Positions dragged out on the canvas, in half cells."""
        self._set_halves(self.start_spin, start)
        self._set_halves(self.end_spin, end)
        self.refresh()

    def spec(self) -> RepeatSpec:
        first, last = sorted((self.band_first.value(), self.band_last.value()))
        return RepeatSpec(
            self.axis,
            self.kind,
            self._halves(self.start_spin),
            self._halves(self.end_spin),
            band=(first - 1, last - 1),
            sides=self.sides_box.currentData(),
            whole_copies=self.whole_box.isChecked(),
        )

    # -- the preview -------------------------------------------------------------

    def refresh(self) -> None:
        """Work the repeat out again (after a change here or to the pattern) and preview it on the canvas."""
        if self._updating:
            return
        self._updating = True
        try:
            self._update_ranges()
            canvas = self._window.canvas
            canvas.repeat_pick = (self.axis, self._step())
            length = self._lengths()[0]
            spec = self.spec()
            self.start_text.setText(repeat_position_text(self.axis, spec.start, length))
            self.end_text.setText(repeat_position_text(self.axis, spec.end, length))
            try:
                plan = plan_repeat(self._window.project, spec)
            except ModelError as exc:
                self.plan = None
                canvas.set_repeat_preview(None)
                self.summary.setText(f"{str(exc)[0].upper()}{str(exc)[1:]}.")
                self.apply_button.setEnabled(False)
                return
            self.plan = plan
            canvas.set_repeat_preview(plan, repeated(self._window.project, plan))
            self.summary.setText(self._describe(plan))
            self.apply_button.setEnabled(plan.has_copies)
        finally:
            self._updating = False

    def _describe(self, plan: RepeatPlan) -> str:
        size = plan.span / 2
        size_text = f"{size:g} cell" + ("" if size == 1 else "s")
        lines = [
            f"Each copy is {size_text} long"
            + (", every other one mirrored." if plan.kind is RepeatKind.FLIPPED else ", as drawn.")
        ]
        before, after = ("to the left", "to the right") if plan.axis is RepeatAxis.ACROSS else ("above", "below")
        parts = []
        for count, partial, where in (
            (plan.copies_before, plan.partial_before, before),
            (plan.copies_after, plan.partial_after, after),
        ):
            if count:
                parts.append(f"{count} {where}" + (f" ({partial} cut off at the edge)" if partial else ""))
        if parts:
            lines.append("Copies: " + " and ".join(parts) + ". They replace what is there.")
        lines += plan.notes
        return "\n".join(lines)

    def apply(self) -> None:
        if self.plan is not None and self._window.repeat(self.spec()):
            self.accept()

    def done(self, result: int) -> None:  # noqa: D401 - Qt's name
        canvas = self._window.canvas
        canvas.repeat_pick = None
        canvas.set_repeat_preview(None)
        try:
            canvas.repeatPicked.disconnect(self.set_positions)
        except (RuntimeError, TypeError):
            pass
        super().done(result)


__all__ = ["RepeatDialog"]
