"""The route panel (SPEC 7): routing settings, "Compute needle solution", and what the route came to.

The settings are the project's (saved with it, undone like any edit). Routing runs in a background thread on a
copy of the project, so the window stays usable; a route is shown only while the pattern and settings are those it
was computed for. "Route selection" routes the stitches in the selected cells alone (amendment 28); a route by
regions lists its threads region by region.
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QObject, QRunnable, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHeaderView,
    QLabel,
    QPushButton,
    QSpinBox,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from stitchroute.core import serialization
from stitchroute.core.errors import RoutingError
from stitchroute.core.geometry import Diagonal, Hole
from stitchroute.core.invariants import validate_route
from stitchroute.core.model import OpenRepeatRouting, Project, RouteSettings, RoutingMode
from stitchroute.core.route import BacksideMove, CostBreakdown, Route, Severity
from stitchroute.export.stats import Length, RouteStats, move_class
from stitchroute.routing import route_project
from stitchroute.routing.regions import REST, route_cells
from stitchroute.stretch import stretched
from stitchroute.routing.compile import check_compiled

from .symbols import colour_icon

LOCATION = Qt.ItemDataRole.UserRole  # a Hole to show on the canvas
THREAD = Qt.ItemDataRole.UserRole + 1  # a thread's index

START_TEXT = {"first": "first", "thread_break": "after a break", "colour_change": "new colour"}


# -- routing in the background ------------------------------------------------------


class RouteSignals(QObject):
    finished = Signal(int, object, object)  # job number, Route, the part of the pattern routed (or None: all of it)
    failed = Signal(int, str)  # job number, message


class RouteJob(QRunnable):
    """Route a copy of a project, its open repeats stretched out, or only the stitches in ``cells``; report through
    ``signals`` (delivered in the GUI thread)."""

    def __init__(self, number: int, project: Project, signals: RouteSignals, cells=None) -> None:
        super().__init__()
        self.number = number
        self.project = serialization.project_from_dict(serialization.project_to_dict(project))
        self.signals = signals
        self.cells = None if cells is None else frozenset(cells)

    def run(self) -> None:
        part = None
        try:
            if self.cells is not None:
                route, part = route_cells(self.project, self.cells)
                project = part
            else:
                if self.project.stretches:
                    view = stretched(self.project)
                    project, bands = view.project, view.bands
                else:
                    project, bands = self.project, ()
                route = route_project(project, bands=bands)
            issues = validate_route(project, route) + check_compiled(route)
        except RoutingError as exc:
            self.signals.failed.emit(self.number, f"Cannot route: {exc.message} [{exc.code}]")
            return
        except Exception as exc:  # a bug in the router must not take the window down
            self.signals.failed.emit(self.number, f"Routing failed: {type(exc).__name__}: {exc}")
            return
        if issues:
            listed = "; ".join(f"[{i.code.value}] {i.message}" for i in issues[:3])
            self.signals.failed.emit(self.number, f"The route breaks {len(issues)} route invariant(s): {listed}")
            return
        self.signals.finished.emit(self.number, route, part)


# -- the panel ----------------------------------------------------------------------


@dataclass(frozen=True)
class _Spin:
    name: str
    label: str
    low: int
    high: int


SPINS = (
    _Spin("diagonal_penalty", "Diagonal penalty", 1, 99),
    _Spin("long_jump_penalty", "Long-jump penalty", 0, 99),
    _Spin("empty_cell_penalty", "Empty-cell penalty", 0, 99),
    _Spin("thread_break_cost", "Thread-break cost", 0, 999),
    _Spin("colour_change_cost", "Colour-change cost", 0, 999),
)


class RoutePanel(QWidget):
    settingsEdited = Signal(object)  # RouteSettings
    computeRequested = Signal()
    selectionRequested = Signal()  # route the selection alone
    threadSelected = Signal(object)  # a thread index, or None
    locationSelected = Signal(object)  # a Hole

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        settings = QGroupBox("Settings")
        form = QFormLayout(settings)
        self.over = QComboBox()
        self.over.addItem("\\  backslash on top", Diagonal.BACKSLASH)
        self.over.addItem("/  slash on top", Diagonal.SLASH)
        self.mode = QComboBox()
        self.mode.addItem("perfect", RoutingMode.PERFECT)
        self.mode.addItem("cross first (later)", RoutingMode.CROSS_FIRST)
        self.mode.model().item(1).setEnabled(False)
        self.open_repeats = QComboBox()
        self.open_repeats.addItem("unit by unit", OpenRepeatRouting.UNIT_BY_UNIT)
        self.open_repeats.addItem("out and back", OpenRepeatRouting.OUT_AND_BACK)
        self.open_repeats.addItem("stencil by stencil", OpenRepeatRouting.STENCIL_BY_STENCIL)
        self.open_repeats.setToolTip(
            "How an open repeat's copies are worked: the same route in every unit, each unit's end joined to the"
            " next one's start, so the band can go on for as long as you like (a mirrored repeat half a unit at a"
            " time where that costs least); or out along the band and back, often cheaper, with the length decided"
            " first; or a mirrored repeat always half a unit at a time, from mirror line to mirror line, each half"
            " the one before it mirrored and worked backwards"
        )
        form.addRow("Over-diagonal", self.over)
        form.addRow("Routing mode", self.mode)
        form.addRow("Open repeats", self.open_repeats)
        self.spins: dict[str, QSpinBox] = {}
        for spec in SPINS:
            spin = QSpinBox()
            spin.setRange(spec.low, spec.high)
            self.spins[spec.name] = spin
            form.addRow(spec.label, spin)
        self.max_travel = QSpinBox()
        self.max_travel.setRange(0, 9999)
        self.max_travel.setSpecialValueText("no limit")
        form.addRow("Longest travel", self.max_travel)
        self.over.currentIndexChanged.connect(self._edited)
        self.open_repeats.currentIndexChanged.connect(self._edited)
        for spin in (*self.spins.values(), self.max_travel):
            spin.valueChanged.connect(self._edited)
        self.compute = QPushButton("Compute needle solution")
        self.compute.clicked.connect(self.computeRequested.emit)
        self.compute_selection = QPushButton("Route selection")
        self.compute_selection.setToolTip("Route the stitches in the selected cells alone, as a pattern of their own")
        self.compute_selection.clicked.connect(self.selectionRequested.emit)
        self.compute_selection.setEnabled(False)
        self._selected = 0
        self._busy = False
        self.status = QLabel("No route yet.")
        self.status.setWordWrap(True)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.summary.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.threads = QTreeWidget()
        self.threads.setHeaderLabels(["Threads", "Stitches", "Cost", "m"])
        self.threads.setMinimumHeight(200)
        header = self.threads.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in range(1, 4):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        self.threads.itemSelectionChanged.connect(self._thread_clicked)
        self.warnings = QTreeWidget()
        self.warnings.setHeaderLabels(["Warnings"])
        self.warnings.setMinimumHeight(160)
        self.warnings.itemClicked.connect(self._warning_clicked)
        layout = QVBoxLayout(self)
        layout.addWidget(settings)
        layout.addWidget(self.compute)
        layout.addWidget(self.compute_selection)
        layout.addWidget(self.status)
        layout.addWidget(self.summary)
        layout.addWidget(self.threads, 3)
        layout.addWidget(self.warnings, 2)
        self._loading = False

    # -- settings ---------------------------------------------------------------

    def show_settings(self, settings: RouteSettings) -> None:
        self._loading = True
        self.over.setCurrentIndex(self.over.findData(settings.over_diagonal))
        self.mode.setCurrentIndex(self.mode.findData(settings.routing_mode))
        self.open_repeats.setCurrentIndex(self.open_repeats.findData(settings.open_repeats))
        for name, spin in self.spins.items():
            spin.setValue(getattr(settings, name))
        self.max_travel.setValue(settings.max_travel_length or 0)
        self._loading = False

    def settings(self) -> RouteSettings:
        values = {name: spin.value() for name, spin in self.spins.items()}
        return RouteSettings(
            over_diagonal=self.over.currentData(),
            routing_mode=self.mode.currentData(),
            max_travel_length=self.max_travel.value() or None,
            open_repeats=self.open_repeats.currentData(),
            **values,
        )

    def _edited(self) -> None:
        if not self._loading:
            self.settingsEdited.emit(self.settings())

    # -- results ----------------------------------------------------------------

    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.compute.setEnabled(not busy)
        self.compute_selection.setEnabled(not busy and self._selected > 0)
        if busy:
            self.status.setText("Computing the needle solution…")

    def set_selected(self, count: int) -> None:
        """How many cells are selected: "Route selection" needs some."""
        self._selected = count
        self.compute_selection.setEnabled(not self._busy and count > 0)
        self.compute_selection.setText(f"Route selection ({count} cells)" if count else "Route selection")

    def show_route(self, project: Project, route: Route | None, stats: RouteStats | None, status: str) -> None:
        """Show ``route`` and its ``stats``, or clear the results when ``route`` is ``None``."""
        self.status.setText(status)
        self.threads.clear()
        self.warnings.clear()
        if route is None or stats is None:
            self.summary.setText("")
            return
        fabric = project.fabric_count
        cost = sum((t.cost for t in stats.threads), CostBreakdown())
        moves = stats.moves
        lines = [
            f"{len(route.threads)} thread(s), {route.colour_changes} colour change(s)",
            f"{route.segment_count} front stitches, {sum(t.travel_steps for t in stats.threads)} travel steps,"
            f" {len(route.steps)} needle steps",
            f"Thread length {stats.length.metres(fabric):.2f} m",
            f"Backside moves: {moves.orthogonal} orthogonal, {moves.diagonal} diagonal, {moves.long_jump} long jump(s)",
        ]
        lines.append(
            f"Backside cost {cost.total}: steps {cost.step_cost}, diagonal {cost.diagonal_penalty},"
            f" long jump {cost.long_jump_penalty}, empty cells {cost.empty_cell_penalty}"
        )
        lines.append(f"Colour changes cost {route.colour_change_cost_total}")
        self.summary.setText("\n".join(lines))
        self._fill_threads(project, route, stats)
        self._fill_warnings(route, stats)

    def _fill_threads(self, project: Project, route: Route, stats: RouteStats) -> None:
        """The threads by colour; in a route by regions, by region and in each region by colour."""
        fabric = project.fabric_count
        by_region = any(t.region is not None for t in route.threads)
        if not by_region:
            self._fill_colours(project, route, stats.threads, None)
            return
        regions: dict[str | None, list] = {}
        for t in stats.threads:
            regions.setdefault(route.threads[t.number - 1].region, []).append(t)
        for region, threads in regions.items():
            length = sum((t.length for t in threads), Length()).metres(fabric)
            title = f"Region {region}" if region is not None else REST[0].upper() + REST[1:]
            top = QTreeWidgetItem([f"{title} ({len(threads)})", "", "", f"{length:.2f}"])
            how = "routed on its own" if region is not None else "routed together, after the regions"
            top.setToolTip(0, f"{title}: {len(threads)} thread(s), {how}")
            top.setFlags(top.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            self.threads.addTopLevelItem(top)
            self._fill_colours(project, route, threads, top)
            top.setExpanded(True)

    def _fill_colours(self, project: Project, route: Route, threads: list, parent: QTreeWidgetItem | None) -> None:
        fabric = project.fabric_count
        for colour in project.colours:
            mine = [t for t in threads if t.colour_id == colour.id]
            if not mine:
                continue
            length = sum((t.length for t in mine), Length()).metres(fabric)
            group = QTreeWidgetItem([f"{colour.name} ({len(mine)})", "", "", f"{length:.2f}"])
            group.setToolTip(0, f"{colour.name}: {len(mine)} thread(s)")
            group.setIcon(0, colour_icon(colour))
            group.setFlags(group.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            if parent is None:
                self.threads.addTopLevelItem(group)
            else:
                parent.addChild(group)
            for t in mine:
                start = route.threads[t.number - 1].start_hole
                item = QTreeWidgetItem(
                    [
                        f"{t.number}: {START_TEXT[t.start]}",
                        f"{t.first_stitch}-{t.last_stitch}",
                        str(t.cost.total),
                        f"{t.length.metres(fabric):.2f}",
                    ]
                )
                item.setToolTip(0, f"starts at hole ({start.x}, {start.y})" if start else "")
                item.setData(0, THREAD, t.number - 1)
                item.setData(0, LOCATION, start)
                group.addChild(item)
            group.setExpanded(True)

    def _fill_warnings(self, route: Route, stats: RouteStats) -> None:
        def group(title: str, entries: list[tuple[str, Hole | None]]) -> None:
            if not entries:
                return
            top = QTreeWidgetItem([f"{title} ({len(entries)})"])
            self.warnings.addTopLevelItem(top)
            for text, hole in entries:
                child = QTreeWidgetItem([text])
                child.setToolTip(0, text)
                child.setData(0, LOCATION, hole)
                top.addChild(child)

        warnings = [d for d in route.diagnostics if d.severity is Severity.WARNING]
        group("Warnings", [(f"[{d.code}] {d.message}", None) for d in warnings])
        breaks = [t for t in stats.threads if t.start == "thread_break"]
        starts = [route.threads[t.number - 1].start_hole for t in breaks]
        group("Thread breaks", list(zip(stats.thread_breaks, starts)))
        for kind, title in (("diagonal", "Diagonal backside moves"), ("long_jump", "Long jumps")):
            entries = []
            for number, thread in enumerate(route.threads, start=1):
                for item in thread.items:
                    if isinstance(item, BacksideMove) and move_class(item) == kind:
                        a, b = item.p1, item.p2
                        entries.append((f"thread {number}: ({a.x}, {a.y}) to ({b.x}, {b.y}), {item.length} step(s)", a))
            group(title, entries)
        if not self.warnings.topLevelItemCount():
            self.warnings.addTopLevelItem(QTreeWidgetItem(["No warnings."]))

    def _thread_clicked(self) -> None:
        items = self.threads.selectedItems()
        index = items[0].data(0, THREAD) if items else None
        self.threadSelected.emit(index)
        if items and items[0].data(0, LOCATION) is not None:
            self.locationSelected.emit(items[0].data(0, LOCATION))

    def _warning_clicked(self, item: QTreeWidgetItem) -> None:
        hole = item.data(0, LOCATION)
        if hole is not None:
            self.locationSelected.emit(hole)


__all__ = ["RouteJob", "RoutePanel", "RouteSignals"]
