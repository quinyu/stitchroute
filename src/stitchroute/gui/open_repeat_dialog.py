"""The open repeat dialog (SPEC amendment 17): keep a band's or frame's repeating part once, and how often it appears.

The dialog stays open beside the window. While it is open the canvas shows the pattern as drawn, with the part
marked, and a drag along the pattern sets the part's two ends; when it is kept, the canvas shows the copies again,
diluted with white, between the part and the end piece after it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QSpinBox,
)

from stitchroute.core.errors import ModelError
from stitchroute.core.model import MAX_GRID_SIZE, MAX_STRETCH_COPIES, Stretch
from stitchroute.editing import RepeatAxis, RepeatKind, pattern_extent, repeat_position_text

from .repeat_dialog import _row

if TYPE_CHECKING:
    from .main_window import MainWindow

AXES = ((RepeatAxis.ACROSS, "Left and right"), (RepeatAxis.DOWN, "Up and down"))
KINDS = (
    (RepeatKind.CLEAN, "Clean: every copy as drawn"),
    (RepeatKind.FLIPPED, "Flipped: a mirrored copy between each two"),
)


class OpenRepeatDialog(QDialog):
    """Keep, change or forget the open repeat along one axis; the window's canvas marks the part meanwhile."""

    def __init__(self, window: MainWindow) -> None:
        super().__init__(window)
        self._window = window
        self._updating = False
        self.stretch: Stretch | None = None
        self.setWindowTitle("Open repeat")
        self.setModal(False)
        form = QFormLayout(self)

        self.axis_box = QComboBox()
        for axis, label in AXES:
            self.axis_box.addItem(label, axis)
        form.addRow("Repeats go", self.axis_box)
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
        self.copies_spin = QSpinBox()
        self.copies_spin.setRange(1, MAX_STRETCH_COPIES)
        self.copies_spin.setValue(3)
        self.copies_spin.setKeyboardTracking(False)
        self.copies_spin.valueChanged.connect(self.refresh)
        form.addRow("Times the part appears", _row(self.copies_spin))

        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.summary.setMinimumWidth(380)
        form.addRow(self.summary)
        hint = QLabel(
            "Drag along the pattern to set the part's two ends. What comes before and after the part are its end"
            " (or corner) pieces; the copies go between the part and the piece after it. A flipped part can end in"
            " the middle of a cell."
        )
        hint.setWordWrap(True)
        hint.setEnabled(False)
        form.addRow(hint)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.keep_button = buttons.addButton("Keep", QDialogButtonBox.ButtonRole.AcceptRole)
        self.forget_button = buttons.addButton("Forget", QDialogButtonBox.ButtonRole.DestructiveRole)
        buttons.accepted.connect(self.apply)
        buttons.rejected.connect(self.reject)
        self.forget_button.clicked.connect(self.forget)
        form.addRow(buttons)

        self.axis_box.currentIndexChanged.connect(self._axis_changed)
        self.kind_box.currentIndexChanged.connect(self._kind_changed)
        window.canvas.repeatPicked.connect(self.set_positions)
        kept = window.project.stretches
        if kept:
            self.axis_box.setCurrentIndex([axis for axis, _ in AXES].index(kept[0].axis))
        self._axis_changed()

    # -- the controls -----------------------------------------------------------

    @property
    def axis(self) -> RepeatAxis:
        return self.axis_box.currentData()

    @property
    def kind(self) -> RepeatKind:
        return self.kind_box.currentData()

    def kept(self) -> Stretch | None:
        """The open repeat the project keeps along the chosen axis."""
        return next((s for s in self._window.project.stretches if s.axis is self.axis), None)

    def _length(self) -> int:
        p = self._window.project
        return p.width if self.axis is RepeatAxis.ACROSS else p.height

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
        """A new axis: the open repeat kept along it, or the stitches' extent along it."""
        across = self.axis is RepeatAxis.ACROSS
        self.start_label.setText("Part starts, from the left" if across else "Part starts, from the top")
        self.end_label.setText("Part ends, from the left" if across else "Part ends, from the top")
        kept = self.kept()
        if kept is not None:
            start, end, kind, copies = kept.start, kept.end, kept.kind, kept.copies
        else:
            length = self._length()
            extent = pattern_extent(self._window.project)
            if extent is None:
                start, end = 0, 2 * min(length, 10)
            else:
                x0, y0, x1, y1 = extent
                start, end = (2 * x0, 2 * x1) if across else (2 * y0, 2 * y1)
            kind, copies = self.kind, self.copies_spin.value()
        for box, value in ((self.kind_box, kind),):
            box.blockSignals(True)
            box.setCurrentIndex([k for k, _ in KINDS].index(value))
            box.blockSignals(False)
        self.copies_spin.blockSignals(True)
        self.copies_spin.setValue(copies)
        self.copies_spin.blockSignals(False)
        self._update_ranges()
        self._set_halves(self.start_spin, start)
        self._set_halves(self.end_spin, end)
        self.refresh()

    def _kind_changed(self) -> None:
        """A clean part starts and ends on grid lines: positions in the middle of a cell move to one."""
        step = self._step()
        start, end = self._halves(self.start_spin), self._halves(self.end_spin)
        if start == end:
            end = start + step if start + step <= 2 * self._length() else start - step
        self._update_ranges()
        self._set_halves(self.start_spin, start)
        self._set_halves(self.end_spin, end)
        self.refresh()

    def _update_ranges(self) -> None:
        for spin in (self.start_spin, self.end_spin):
            spin.blockSignals(True)
            spin.setRange(0, self._length())
            spin.setSingleStep(self._step() / 2)
            spin.blockSignals(False)

    def _positions_edited(self) -> None:
        for spin in (self.start_spin, self.end_spin):
            self._set_halves(spin, self._halves(spin))
        self.refresh()

    def set_positions(self, start: int, end: int) -> None:
        """The part's ends dragged out on the canvas, in half cells."""
        self._set_halves(self.start_spin, start)
        self._set_halves(self.end_spin, end)
        self.refresh()

    # -- the open repeat ----------------------------------------------------------

    def refresh(self) -> None:
        """Check the open repeat again (after a change here or to the pattern) and mark its part on the canvas."""
        if self._updating:
            return
        self._updating = True
        try:
            self._update_ranges()
            p = self._window.project
            length = self._length()
            start, end = self._halves(self.start_spin), self._halves(self.end_spin)
            canvas = self._window.canvas
            canvas.set_repeat_pick((self.axis, self._step()))
            canvas.set_part_marks((self.axis, start, end))
            self.start_text.setText(repeat_position_text(self.axis, start, length))
            self.end_text.setText(repeat_position_text(self.axis, end, length))
            kept = self.kept()
            self.forget_button.setEnabled(kept is not None)
            try:
                stretch = Stretch(self.axis, self.kind, start, end, self.copies_spin.value())
                if not stretch.fits(p.width, p.height):
                    raise ModelError(f"the part does not fit the {p.width}x{p.height} grid")
                size = length + (stretch.copies - 1) * stretch.period // 2
                if size > MAX_GRID_SIZE:
                    raise ModelError(f"the pattern would be {size} cells long; at most {MAX_GRID_SIZE}")
            except ModelError as exc:
                self.stretch = None
                self.summary.setText(f"{str(exc)[0].upper()}{str(exc)[1:]}.")
                self.keep_button.setEnabled(False)
                return
            self.stretch = stretch
            self.summary.setText(self._describe(stretch, size))
            self.keep_button.setEnabled(stretch != kept)
        finally:
            self._updating = False

    def _describe(self, stretch: Stretch, size: int) -> str:
        part = stretch.span / 2
        part_text = f"{part:g} cell" + ("" if part == 1 else "s")
        times = stretch.copies
        if stretch.kind is RepeatKind.FLIPPED and times > 1:
            mirrored = times - 1
            appears = (f"It appears {times} times as drawn, with {mirrored} mirrored "
                       f"cop{'y' if mirrored == 1 else 'ies'} between")
        else:
            appears = f"It appears {times} time{'' if times == 1 else 's'}"
        across = stretch.axis is RepeatAxis.ACROSS
        return (f"The part is {part_text} long. {appears}; the pattern is {size} cells "
                f"{'wide' if across else 'high'} as stitched.")

    def apply(self) -> None:
        if self.stretch is not None and self._window.set_open_repeat(self.axis, self.stretch):
            self.accept()

    def forget(self) -> None:
        if self.kept() is not None and self._window.set_open_repeat(self.axis, None):
            self.accept()

    def done(self, result: int) -> None:  # noqa: D401 - Qt's name
        canvas = self._window.canvas
        canvas.set_repeat_pick(None)
        canvas.set_part_marks(None)
        try:
            canvas.repeatPicked.disconnect(self.set_positions)
        except (RuntimeError, TypeError):
            pass
        super().done(result)


__all__ = ["OpenRepeatDialog"]
