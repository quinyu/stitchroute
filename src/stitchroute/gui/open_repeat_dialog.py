"""The open repeat dialog (SPEC amendments 17 and 26): keep a band's or frame's repeating part once, and how often
it appears or how long the stitched pattern is.

The dialog stays open beside the window. While it is open the canvas shows the pattern as drawn, with the part
marked, and a drag along the pattern sets the part's two ends; when it is kept, the canvas shows the copies again,
diluted with white, between the part and the end piece after it, or across the whole band.

An open repeat may cover every row (column) or a band of them (amendment 26), each band with its own part; the
bands of one direction are stretched to one length, which keeping one band sets for all.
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
from stitchroute.core.model import MAX_GRID_SIZE, MAX_STRETCH_COPIES, Stretch, StretchAlign
from stitchroute.editing import RepeatAxis, RepeatKind, pattern_extent, repeat_position_text

from .repeat_dialog import _row

if TYPE_CHECKING:
    from .main_window import MainWindow

AXES = ((RepeatAxis.ACROSS, "Left and right"), (RepeatAxis.DOWN, "Up and down"))
KINDS = (
    (RepeatKind.CLEAN, "Clean: every copy as drawn"),
    (RepeatKind.FLIPPED, "Flipped: a mirrored copy between each two"),
)
ALIGNS = (
    (StretchAlign.START, "At the far end: the part stays where it is drawn"),
    (StretchAlign.CENTRE, "Centred: as much off at both ends"),
    (StretchAlign.END, "At the near end: the far end stays as drawn"),
)
#: How the size is given: times the part appears, or the stitched length in cells or in centimetres.
SIZES = (("copies", "Times the part appears"), ("cells", "Stitched length in cells"), ("cm", "Stitched length in cm"))
CM_PER_INCH = 2.54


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
        self.cover_box = QComboBox()
        self.first_spin, self.last_spin = QSpinBox(), QSpinBox()
        self.band_to = QLabel("to")
        for spin in (self.first_spin, self.last_spin):
            spin.setKeyboardTracking(False)
            spin.valueChanged.connect(self._band_edited)
        form.addRow("Covers", _row(self.cover_box, self.first_spin, self.band_to, self.last_spin))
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
        self.fill_box = QComboBox()
        self.fill_box.currentIndexChanged.connect(self.refresh)
        form.addRow("Copies fill", self.fill_box)
        self.align_box = QComboBox()
        for align, label in ALIGNS:
            self.align_box.addItem(label, align)
        self.align_box.currentIndexChanged.connect(self.refresh)
        form.addRow("Copies are cut", self.align_box)
        self.size_box = QComboBox()
        for key, label in SIZES:
            self.size_box.addItem(label, key)
        self.size_box.currentIndexChanged.connect(self._size_changed)
        self.copies_spin = QSpinBox()
        self.copies_spin.setRange(1, MAX_STRETCH_COPIES)
        self.copies_spin.setValue(3)
        self.copies_spin.setKeyboardTracking(False)
        self.copies_spin.valueChanged.connect(self.refresh)
        self.length_spin = QSpinBox()
        self.length_spin.setRange(1, MAX_GRID_SIZE)
        self.length_spin.setSuffix(" cells")
        self.length_spin.setKeyboardTracking(False)
        self.length_spin.valueChanged.connect(self.refresh)
        self.cm_spin = QDoubleSpinBox()
        self.cm_spin.setDecimals(1)
        self.cm_spin.setRange(0.1, 10000.0)
        self.cm_spin.setSuffix(" cm")
        self.cm_spin.setKeyboardTracking(False)
        self.cm_spin.valueChanged.connect(self._cm_edited)
        self.size_text = QLabel()
        form.addRow(self.size_box, _row(self.copies_spin, self.length_spin, self.cm_spin, self.size_text))

        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.summary.setMinimumWidth(380)
        form.addRow(self.summary)
        hint = QLabel(
            "Drag along the pattern to set the part's two ends. What comes before and after the part are its end"
            " (or corner) pieces; the copies go between the part and the piece after it, or fill the whole band"
            " with no end pieces. A flipped part can end in the middle of a cell. Bands of rows (or columns) side by"
            " side can each have their own part; they are all stretched to one length."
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
        self.cover_box.currentIndexChanged.connect(self._cover_changed)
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

    @property
    def band(self) -> tuple[int, int] | None:
        """The rows (columns) chosen, from 0, or ``None`` for every one."""
        if not self.cover_box.currentData():
            return None
        return (self.first_spin.value() - 1, self.last_spin.value() - 1)

    def kept(self) -> Stretch | None:
        """The open repeat the project keeps along the chosen axis for the rows (columns) chosen."""
        band = self.band
        return next((s for s in self._window.project.stretches if s.axis is self.axis and s.band == band), None)

    def _length(self) -> int:
        p = self._window.project
        return p.width if self.axis is RepeatAxis.ACROSS else p.height

    def _other(self) -> int:
        p = self._window.project
        return p.height if self.axis is RepeatAxis.ACROSS else p.width

    def _cells_for_cm(self, cm: float) -> int:
        return round(cm * self._window.project.fabric_count / CM_PER_INCH)

    def _cm_for_cells(self, cells: int) -> float:
        return cells * CM_PER_INCH / self._window.project.fabric_count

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
        """A new axis: the open repeat kept along it (the first, of several bands), or the stitches' extent."""
        across = self.axis is RepeatAxis.ACROSS
        self.start_label.setText("Part starts, from the left" if across else "Part starts, from the top")
        self.end_label.setText("Part ends, from the left" if across else "Part ends, from the top")
        rows = "row" if across else "column"
        for box, items in (
            (self.cover_box, ((f"Every {rows}", False), (f"A band: {rows}s", True))),
            (self.fill_box, (("Only the part: the end pieces stay", False),
                             (f"The whole {'width' if across else 'height'}, end to end", True))),
        ):
            box.blockSignals(True)
            index = max(box.currentIndex(), 0)
            box.clear()
            for label, data in items:
                box.addItem(label, data)
            box.setCurrentIndex(index)
            box.blockSignals(False)
        other = self._other()
        for spin in (self.first_spin, self.last_spin):
            spin.blockSignals(True)
            spin.setRange(1, other)
            spin.blockSignals(False)
        first = next((s for s in self._window.project.stretches if s.axis is self.axis), None)
        self.cover_box.blockSignals(True)
        self.cover_box.setCurrentIndex(1 if first is not None and first.band is not None else 0)
        self.cover_box.blockSignals(False)
        if first is not None and first.band is not None:
            self._set_band(first.band)
        else:
            self._set_band((0, other - 1))
        self._load()

    def _set_band(self, band: tuple[int, int]) -> None:
        for spin, value in ((self.first_spin, band[0] + 1), (self.last_spin, band[1] + 1)):
            spin.blockSignals(True)
            spin.setValue(value)
            spin.blockSignals(False)

    def _cover_changed(self) -> None:
        self._load()

    def _band_edited(self) -> None:
        if self.first_spin.value() > self.last_spin.value():
            sender = self.sender()
            other = self.last_spin if sender is self.first_spin else self.first_spin
            other.blockSignals(True)
            other.setValue(sender.value())
            other.blockSignals(False)
        if self.kept() is not None:
            self._load()
        else:
            self.refresh()

    def _load(self) -> None:
        """Show the open repeat kept for the rows chosen, or keep what is set, around the stitches if nothing is."""
        across = self.axis is RepeatAxis.ACROSS
        banded = self.cover_box.currentData()
        for widget in (self.first_spin, self.band_to, self.last_spin):
            widget.setVisible(bool(banded))
        kept = self.kept()
        if kept is not None:
            start, end, kind, copies = kept.start, kept.end, kept.kind, kept.copies
            self._set_box(self.fill_box, kept.extent is not None)
            self._set_box(self.align_box, kept.align)
            length = kept.stitched_length(self._length())
            if kept.copies is not None:
                self._set_box(self.size_box, "copies")
            elif self.size_box.currentData() == "copies":
                self._set_box(self.size_box, "cells")
            self._set_spin(self.length_spin, length)
            self._set_spin(self.cm_spin, round(self._cm_for_cells(length), 1))
            if copies is None:
                copies = self.copies_spin.value()
        else:
            length = self._length()
            extent = pattern_extent(self._window.project)
            if extent is None:
                start, end = 0, 2 * min(length, 10)
            else:
                x0, y0, x1, y1 = extent
                start, end = (2 * x0, 2 * x1) if across else (2 * y0, 2 * y1)
            kind, copies = self.kind, self.copies_spin.value()
            along = [s for s in self._window.project.stretches if s.axis is self.axis]
            if along:  # the length the open repeats that way already stretch to
                self._set_spin(self.length_spin, along[0].stitched_length(self._length()))
            else:
                self._set_spin(self.length_spin, max(self.length_spin.value(), self._length()))
        self._set_box(self.kind_box, kind)
        self._set_spin(self.copies_spin, copies)
        self._update_ranges()
        self._set_halves(self.start_spin, start)
        self._set_halves(self.end_spin, end)
        self._size_changed()

    @staticmethod
    def _set_box(box: QComboBox, data: object) -> None:
        box.blockSignals(True)
        box.setCurrentIndex(box.findData(data))
        box.blockSignals(False)

    @staticmethod
    def _set_spin(spin: QSpinBox | QDoubleSpinBox, value: float) -> None:
        spin.blockSignals(True)
        spin.setValue(value)
        spin.blockSignals(False)

    def _size_changed(self) -> None:
        mode = self.size_box.currentData()
        self.copies_spin.setVisible(mode == "copies")
        self.length_spin.setVisible(mode == "cells")
        self.cm_spin.setVisible(mode == "cm")
        if mode == "cm":
            self._set_spin(self.cm_spin, round(self._cm_for_cells(self.length_spin.value()), 1))
        self.refresh()

    def _cm_edited(self) -> None:
        self._set_spin(self.length_spin, max(1, self._cells_for_cm(self.cm_spin.value())))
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
            band = self.band
            canvas.set_part_marks((self.axis, start, end) if band is None else (self.axis, start, end, band))
            self.start_text.setText(repeat_position_text(self.axis, start, length))
            self.end_text.setText(repeat_position_text(self.axis, end, length))
            kept = self.kept()
            self.forget_button.setEnabled(kept is not None)
            by_copies = self.size_box.currentData() == "copies"
            if self.size_box.currentData() == "cm":
                self.size_text.setText(f"= {self.length_spin.value()} cells on {p.fabric_count}-count fabric")
            elif self.size_box.currentData() == "cells":
                cm = self._cm_for_cells(self.length_spin.value())
                self.size_text.setText(f"= {cm:.1f} cm on {p.fabric_count}-count fabric")
            else:
                self.size_text.setText("")
            try:
                stretch = Stretch(
                    self.axis, self.kind, start, end,
                    self.copies_spin.value() if by_copies else None,
                    band=self.band,
                    extent=(0, 2 * length) if self.fill_box.currentData() else None,
                    align=self.align_box.currentData(),
                    length=None if by_copies else self.length_spin.value(),
                )
                if not stretch.fits(p.width, p.height):
                    raise ModelError(f"the part does not fit the {p.width}x{p.height} grid")
                size = stretch.stitched_length(length)
                if size > MAX_GRID_SIZE:
                    raise ModelError(f"the pattern would be {size} cells long; at most {MAX_GRID_SIZE}")
                if size < length:
                    raise ModelError(f"the pattern is drawn {length} cells long; it cannot be stitched shorter")
                after = p.checked_stretches(self.open_repeats(stretch))
            except ModelError as exc:
                self.stretch = None
                self.summary.setText(f"{str(exc)[0].upper()}{str(exc)[1:]}.")
                self.keep_button.setEnabled(False)
                return
            self.stretch = stretch
            text = self._describe(stretch, size)
            others = [s for s in after if s is not stretch and s not in p.stretches]
            if others:
                text += f" The other bands {'across' if self.axis is RepeatAxis.ACROSS else 'down'} are stretched to"
                text += f" {size} cells too."
            self.summary.setText(text)
            self.keep_button.setEnabled(tuple(after) != p.stretches)
        finally:
            self._updating = False

    def open_repeats(self, stretch: Stretch) -> tuple[Stretch, ...]:
        """The project's open repeats with ``stretch`` kept: it replaces those it overlaps along its axis, and the
        other bands along its axis take its stitched length."""
        p = self._window.project
        length = self._length()
        size = stretch.stitched_length(length)
        kept = []
        for s in p.stretches:
            if s.axis is not stretch.axis:
                kept.append(s)
                continue
            apart = s.band is not None and stretch.band is not None and (
                s.band[1] < stretch.band[0] or stretch.band[1] < s.band[0]
            )
            if not apart:
                continue  # replaced
            kept.append(s if s.stitched_length(length) == size else s.with_length(size))
        return tuple(kept) + (stretch,)

    def _describe(self, stretch: Stretch, size: int) -> str:
        part = stretch.span / 2
        part_text = f"{part:g} cell" + ("" if part == 1 else "s")
        across = stretch.axis is RepeatAxis.ACROSS
        times = stretch.copies
        if times is None:
            room = (stretch.room[1] - stretch.room[0] + 2 * (size - self._length())) / 2
            period = stretch.period / 2
            whole, rest = divmod(room, period)
            appears = (f"Repeated, it takes {room:g} cells: {whole:g} period{'' if whole == 1 else 's'} of"
                       f" {period:g} cells" + (f" and {rest:g} more" if rest else ""))
        elif stretch.kind is RepeatKind.FLIPPED and times > 1:
            mirrored = times - 1
            appears = (f"It appears {times} times as drawn, with {mirrored} mirrored "
                       f"cop{'y' if mirrored == 1 else 'ies'} between")
        else:
            appears = f"It appears {times} time{'' if times == 1 else 's'}"
        band = ""
        if stretch.band is not None:
            band = f" ({'rows' if across else 'columns'} {stretch.band[0] + 1} to {stretch.band[1] + 1})"
        return (f"The part{band} is {part_text} long. {appears}; the pattern is {size} cells "
                f"{'wide' if across else 'high'} as stitched.")

    def apply(self) -> None:
        if self.stretch is not None and self._window.set_open_repeats(self.open_repeats(self.stretch)):
            self.accept()

    def forget(self) -> None:
        kept = self.kept()
        if kept is not None:
            after = tuple(s for s in self._window.project.stretches if s is not kept)
            if self._window.set_open_repeats(after, forgotten=kept):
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
