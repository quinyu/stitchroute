"""The replay panel (SPEC 7): a route one atomic needle step at a time.

Play and pause, the previous or next step, thread or colour change, a slider over every step, the speed, the view
(front, back, or both side by side), whether the canvas keeps the last stitch in the middle (amendment 24) and the
step table. The panel holds the position; the window shows it on the
canvas. Positions are those of :class:`stitchroute.replay.Replay`: position ``p`` has done the first ``p`` steps.
"""

from __future__ import annotations

from enum import Enum

from PySide6.QtCore import QItemSelectionModel, QModelIndex, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSlider,
    QStyle,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from stitchroute.core.model import Project
from stitchroute.replay import BackTurn, Replay

from .replay_model import StepTableModel

#: Steps a second the speed box offers.
SPEEDS = (1, 2, 5, 10, 20, 50, 100, 200, 500)
DEFAULT_SPEED = 10
#: The shortest time between two redraws while playing; faster speeds do several steps a tick.
MIN_TICK_MS = 20


class ReplayView(Enum):
    FRONT = "front"
    BACK = "back"
    SPLIT = "split"

    @property
    def label(self) -> str:
        return {"front": "Front", "back": "Back", "split": "Front and back"}[self.value]


class ReplayPanel(QWidget):
    changed = Signal()  # the position or the view changed
    followChanged = Signal()  # following the last stitch turned on or off, or playing started or stopped

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.replay: Replay | None = None
        self.position = 0
        self._names: dict[str, str] = {}
        self._note = ""
        self._kept: tuple[Replay, int] | None = None  # the last replay shown, and its position
        self._syncing = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)

        style = self.style()

        def button(text: str, tip: str, slot, icon: QStyle.StandardPixmap | None = None) -> QPushButton:
            b = QPushButton(text)
            if icon is not None:
                b.setIcon(style.standardIcon(icon))
            b.setToolTip(tip)
            b.clicked.connect(slot)
            return b

        P = QStyle.StandardPixmap
        self.first_button = button("", "Back to the start, before the first step (Home on the canvas)", self.first,
                                   P.SP_MediaSkipBackward)
        self.previous_colour_button = button("◀ Colour", "Back to the start of this colour, or of the one before",
                                             self.previous_colour)
        self.previous_thread_button = button("◀ Thread", "Back to the start of this thread, or of the one before",
                                             self.previous_thread)
        self.previous_button = button("", "The previous step (Left on the canvas)", self.previous, P.SP_MediaSeekBackward)
        self.play_button = button("", "Play or pause", self.toggle_play, P.SP_MediaPlay)
        self.next_button = button("", "The next step (Right on the canvas)", self.next, P.SP_MediaSeekForward)
        self.next_thread_button = button("Thread ▶", "On to the next thread", self.next_thread)
        self.next_colour_button = button("Colour ▶", "On to the next colour change", self.next_colour)
        self.last_button = button("", "On to the last step (End on the canvas)", self.last, P.SP_MediaSkipForward)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 0)
        self.slider.valueChanged.connect(self._slider_moved)
        self.counter = QLabel()
        self.speed_box = QComboBox()
        for speed in SPEEDS:
            self.speed_box.addItem(f"{speed} steps/s", speed)
        self.speed_box.setCurrentIndex(SPEEDS.index(DEFAULT_SPEED))
        self.speed_box.currentIndexChanged.connect(self._speed_changed)
        self.view_box = QComboBox()
        for view in ReplayView:
            self.view_box.addItem(view.label, view)
        self.view_box.currentIndexChanged.connect(lambda _: self.changed.emit())
        self.turn_box = QComboBox()
        for turn in BackTurn:
            self.turn_box.addItem(turn.label, turn)
        self.turn_box.setToolTip(
            "How the back is shown: as if seen through the fabric from the front, every hole where the chart has"
            " it, or turned over as you turn the work, left to right or top to bottom"
        )
        self.turn_box.currentIndexChanged.connect(lambda _: self.changed.emit())
        self.follow_box = QCheckBox("Last stitch in the middle")
        self.follow_box.setToolTip(
            "Keep the stitch just done in the middle of the view, at any zoom, as near as the edges allow. While"
            " playing, the view stays with it; paused, it can be dragged, and the next step brings it back."
        )
        self.follow_box.toggled.connect(lambda _: self.followChanged.emit())

        controls = QHBoxLayout()
        for widget in (self.first_button, self.previous_colour_button, self.previous_thread_button,
                       self.previous_button, self.play_button, self.next_button, self.next_thread_button,
                       self.next_colour_button, self.last_button):
            controls.addWidget(widget)
        controls.addWidget(self.slider, 1)
        controls.addWidget(self.counter)
        options = QHBoxLayout()
        for text, box in (("Speed", self.speed_box), ("View", self.view_box), ("Back", self.turn_box)):
            label = QLabel(text)
            label.setBuddy(box)
            options.addWidget(label)
            options.addWidget(box)
            options.addSpacing(12)
        options.addWidget(self.follow_box)
        options.addStretch(1)

        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.model = StepTableModel(self)
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(self.fontMetrics().height() + 6)
        header = self.table.horizontalHeader()
        header.setStretchLastSection(True)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        for column, width in enumerate((60, 52, 52, 150, 110, 70, 70, 44)):
            self.table.setColumnWidth(column, width)
        self.table.selectionModel().currentRowChanged.connect(self._row_chosen)

        layout = QVBoxLayout(self)
        layout.addLayout(controls)
        layout.addLayout(options)
        layout.addWidget(self.status)
        layout.addWidget(self.table, 1)
        self._enable()

    # -- the replay ---------------------------------------------------------------

    @property
    def view(self) -> ReplayView:
        return self.view_box.currentData()

    def set_view(self, view: ReplayView) -> None:
        self.view_box.setCurrentIndex(self.view_box.findData(view))

    @property
    def back_turn(self) -> BackTurn:
        """How the back view, and the back in the split view, are shown."""
        return self.turn_box.currentData()

    def set_back_turn(self, turn: BackTurn) -> None:
        self.turn_box.setCurrentIndex(self.turn_box.findData(turn))

    @property
    def follow(self) -> bool:
        """Whether the canvas keeps the last stitch in the middle of the view (amendment 24)."""
        return self.follow_box.isChecked()

    def set_follow(self, follow: bool) -> None:
        self.follow_box.setChecked(follow)

    @property
    def playing(self) -> bool:
        return self.timer.isActive()

    def set_replay(self, replay: Replay | None, project: Project | None, note: str = "") -> None:
        """Replay ``replay``, or nothing, with ``note`` saying why.

        A new replay starts before its first step. The last one shown comes back at the step it was left at: after
        an edit is undone, or when the panel is closed and opened again.
        """
        if replay is not self.replay:
            self.pause()
            if self.replay is not None:
                self._kept = (self.replay, self.position)
            back = replay is not None and self._kept is not None and self._kept[0] is replay
            self.replay = replay
            self.position = self._kept[1] if back else 0
            self.model.set_replay(replay, project)
            self._syncing = True
            self.slider.setRange(0, len(replay) if replay is not None else 0)
            self.slider.setValue(self.position)
            self._syncing = False
        self._names = {c.id: c.name for c in project.colours} if project is not None else {}
        self._note = note
        self._enable()
        self._show()

    def set_position(self, position: int) -> None:
        if self.replay is None:
            return
        position = self.replay.clamp(position)
        if position == self.position:
            return
        self.position = position
        self._show()
        self.changed.emit()

    def _enable(self) -> None:
        on = self.replay is not None and len(self.replay) > 0
        for widget in (self.first_button, self.previous_colour_button, self.previous_thread_button,
                       self.previous_button, self.play_button, self.next_button, self.next_thread_button,
                       self.next_colour_button, self.last_button, self.slider, self.speed_box, self.table):
            widget.setEnabled(on)

    def _show(self) -> None:
        replay, position = self.replay, self.position
        if replay is None:
            self.counter.setText("")
            self.status.setText(self._note or "Compute the needle solution to replay it.")
            return
        self.counter.setText(f"{position} / {len(replay)}")
        self.status.setText(replay.describe(position, self._names))
        self._syncing = True
        try:
            self.slider.setValue(position)
            selection = self.table.selectionModel()
            if position == 0:
                selection.clearSelection()
                selection.setCurrentIndex(QModelIndex(), QItemSelectionModel.SelectionFlag.NoUpdate)
            else:
                index = self.model.index(position - 1, 0)
                selection.setCurrentIndex(
                    index, QItemSelectionModel.SelectionFlag.ClearAndSelect | QItemSelectionModel.SelectionFlag.Rows
                )
                self.table.scrollTo(index, QAbstractItemView.ScrollHint.EnsureVisible)
        finally:
            self._syncing = False

    def _slider_moved(self, value: int) -> None:
        if not self._syncing:
            self.set_position(value)

    def _row_chosen(self, current, _previous) -> None:
        if not self._syncing and current.isValid():
            self.set_position(current.row() + 1)

    # -- moving -------------------------------------------------------------------

    def first(self) -> None:
        self.set_position(0)

    def last(self) -> None:
        if self.replay is not None:
            self.set_position(len(self.replay))

    def previous(self) -> None:
        self.set_position(self.position - 1)

    def next(self) -> None:
        self.set_position(self.position + 1)

    def previous_colour(self) -> None:
        if self.replay is not None:
            self.set_position(self.replay.previous_colour(self.position))

    def next_colour(self) -> None:
        if self.replay is not None:
            target = self.replay.next_colour(self.position)
            self.set_position(len(self.replay) if target is None else target)

    def previous_thread(self) -> None:
        if self.replay is not None:
            self.set_position(self.replay.previous_thread(self.position))

    def next_thread(self) -> None:
        if self.replay is not None:
            target = self.replay.next_thread(self.position)
            self.set_position(len(self.replay) if target is None else target)

    def show_thread(self, thread: int) -> None:
        """Jump to the start of thread ``thread`` (0-based)."""
        if self.replay is not None and 0 <= thread < len(self.replay.thread_starts):
            self.set_position(self.replay.thread_position(thread))

    def key(self, name: str) -> None:
        """A key pressed on the canvas while replaying."""
        {"previous": self.previous, "next": self.next, "first": self.first, "last": self.last}[name]()

    # -- playing ------------------------------------------------------------------

    @property
    def speed(self) -> int:
        return self.speed_box.currentData()

    def set_speed(self, speed: int) -> None:
        self.speed_box.setCurrentIndex(SPEEDS.index(speed))

    def _tick_ms(self) -> int:
        return max(MIN_TICK_MS, 1000 // self.speed)

    def _speed_changed(self) -> None:
        if self.playing:
            self.timer.start(self._tick_ms())

    def play(self) -> None:
        if self.replay is None or not len(self.replay):
            return
        if self.position >= len(self.replay):
            self.set_position(0)  # play again from the start
        was = self.playing
        self.timer.start(self._tick_ms())
        self.play_button.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPause))
        if not was:
            self.followChanged.emit()

    def pause(self) -> None:
        was = self.playing
        self.timer.stop()
        self.play_button.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPlay))
        if was:
            self.followChanged.emit()

    def toggle_play(self) -> None:
        self.pause() if self.playing else self.play()

    def _tick(self) -> None:
        if self.replay is None:
            self.pause()
            return
        steps = max(1, round(self.speed * self._tick_ms() / 1000))
        self.set_position(self.position + steps)
        if self.position >= len(self.replay):
            self.pause()


__all__ = ["DEFAULT_SPEED", "SPEEDS", "ReplayPanel", "ReplayView"]
