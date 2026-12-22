# ArchXQ IT — Copyright (C) 2026 Orlando Souza · XQ (www.xq.com.br)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Modal editors (QDialog.exec): robust in Qt, used to EDIT structured data.
The permanent regions (top / left / right / bottom) stay the home of the
interface; a dialog opens only to change a set of values and closes."""
from __future__ import annotations

from .i18n import raw_text, tr

import copy
import re

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import compat, edition, model
from .help import help_button
from .phases import SYSTEMS
from .style import BLUE

# a level's kind: «Ground floor» / «Upper floor», never the bare «Ground» /
# «Floor» — those words mean the terrain and a floor elsewhere, and a
# translation can only have one of them (pt «Térreo» was read as «Stands on ▸
# Ground», 2026-11-27)
KIND_LABEL = {"basement": "Basement", "ground": "Ground floor",
              "floor": "Upper floor"}

#: In every editing table: what can be typed in LOOKS like a field
#: (outline, a lighter fill, blue when typing); what is only information,
#: or worked out, does not.
FIELD_TABLE_CSS = (
    "QTableWidget QDoubleSpinBox, QTableWidget QComboBox { "
    "background: #2c3238; border: 1px solid #56606b; border-radius: 3px; "
    "padding: 1px 6px; margin: 3px 6px; }"
    "QTableWidget QDoubleSpinBox:hover, QTableWidget QComboBox:hover { "
    "border-color: #7a8591; }"
    f"QTableWidget QDoubleSpinBox:focus, QTableWidget QComboBox:focus {{ "
    f"border: 1px solid {BLUE}; background: #333b44; }}"
    "QTableWidget QDoubleSpinBox:disabled { background: transparent; "
    "border: 1px solid transparent; color: #7c848e; }"
    "QTableWidget QRadioButton::indicator { width: 12px; "
    "height: 12px; border-radius: 7px; border: 1px solid #7a8591; "
    "background: #2c3238; }"
    f"QTableWidget QRadioButton::indicator:checked {{ border: 1px "
    f"solid {BLUE}; background: qradialgradient(cx:0.5, cy:0.5, "
    f"radius:0.5, fx:0.5, fy:0.5, stop:0 {BLUE}, stop:0.55 {BLUE}, "
    "stop:0.6 #2c3238, stop:1 #2c3238); }")


def _rule() -> QWidget:
    """A thin horizontal line that sets a section apart."""
    from PySide6.QtWidgets import QFrame
    line = QFrame()
    line.setFrameShape(QFrame.HLine)
    line.setStyleSheet("color: #4a525b;")
    return line


def _ic_named(name: str):
    """A window's header icon (look.Header): gold on the brown tile."""
    def draw(p, r, _on):
        import math
        from PySide6.QtGui import QColor
        from . import look as L
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#3a2f1c"))
        p.drawRoundedRect(r, 8, 8)
        g = L.GOLD
        if name == "plot":
            L.poly(p, [(7, 28), (14, 9), (33, 13), (31, 31)], g, 2.2,
                   close=True)
        elif name == "setbacks":
            L.poly(p, [(6, 6), (34, 6), (34, 34), (6, 34)], g, 1.6,
                   close=True)
            p.setPen(L.pen(g, 1.4, dash=True))
            p.drawRect(QRectF(12, 12, 16, 16))
        elif name in ("dig", "fill"):
            L.poly(p, [(5, 14), (12, 14), (16, 28), (24, 28), (28, 14),
                       (35, 14)], g, 2.2)
        elif name == "rooms":
            L.poly(p, [(6, 8), (34, 8), (34, 32), (6, 32)], g, 2.0,
                   close=True)
            p.setPen(L.pen(g, 1.8))
            p.drawLine(QPointF(20, 8), QPointF(20, 24))
            p.drawLine(QPointF(6, 20), QPointF(20, 20))
        elif name == "project":
            L.poly(p, [(8, 6), (27, 6), (32, 11), (32, 34), (8, 34)], g, 2.0,
                   close=True)
            p.setPen(L.pen(g, 1.4))
            for y in (16, 22, 28):
                p.drawLine(QPointF(13, y), QPointF(27, y))
        elif name == "settings":
            p.setPen(L.pen(g, 2.2))
            p.drawEllipse(QPointF(20, 20), 6, 6)
            for k in range(8):
                a = k * math.pi / 4
                p.drawLine(QPointF(20 + 9 * math.cos(a), 20 + 9 * math.sin(a)),
                           QPointF(20 + 13 * math.cos(a), 20 + 13 * math.sin(a)))
        elif name == "survey":
            p.setPen(L.pen(g, 2.0))
            for x, y in ((10, 28), (20, 12), (31, 24)):
                p.drawEllipse(QPointF(x, y), 3, 3)
            p.setPen(L.pen(g, 1.2, dash=True))
            p.drawLine(QPointF(10, 28), QPointF(20, 12))
            p.drawLine(QPointF(20, 12), QPointF(31, 24))
        else:                                   # import: a sheet, an arrow
            L.poly(p, [(8, 8), (24, 8), (24, 32), (8, 32)], g, 1.8,
                   close=True)
            p.setPen(L.pen(g, 2.2))
            p.drawLine(QPointF(18, 20), QPointF(34, 20))
            p.drawLine(QPointF(29, 15), QPointF(34, 20))
            p.drawLine(QPointF(29, 25), QPointF(34, 20))
    return draw


def look_head(dlg, lay, icon: str, title: str, topic, sub: str = ""):
    """The new windows' header (look.Header) on a window built the old way:
    the window dressed, its header added to ``lay`` — the tables / forms
    under it keep their own logic. Returns the header."""
    from . import look as L
    L.dress(dlg)
    h = L.Header(_ic_named(icon), title, topic)
    if sub:
        h.set_summary([sub])
    lay.addWidget(h)
    return h


def _with_help(widget: QWidget, topic: str) -> QWidget:
    box = QWidget()
    lay = QHBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.addWidget(widget, 1)
    lay.addWidget(help_button(topic))
    return box


def _show_row(view, items) -> QWidget | None:
    """«Show on the model: ☑ … ☑ …» — what an element's window shows,
    applied at once and ruling over the Settings. ``view`` = (get(name)
    → bool, set(name, on)); items = [(name, label, tip)]."""
    if view is None:
        return None
    from PySide6.QtWidgets import QCheckBox
    get, put = view
    box = QWidget()
    lay = QHBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    cap = QLabel("Show on the model:")
    cap.setEnabled(False)
    lay.addWidget(cap)
    for name, label, tip in items:
        c = QCheckBox(label)
        c.setChecked(bool(get(name)))
        c.setToolTip(tip)
        c.toggled.connect(lambda on, n=name: put(n, on))
        lay.addWidget(c)
    lay.addStretch()
    return box


#: windows put back where they were when «Apply» opens them again
_REOPEN: dict[str, object] = {}


def _stay_done(self, r: int) -> None:
    """QDialog.done for a window whose «Apply» works in place: the accept
    that Apply's press of OK makes (after the window's own checks) runs
    ``_apply_now`` and the window STAYS — no close, no reopen."""
    if getattr(self, "_axq_stay", False) and r == QDialog.Accepted:
        self._axq_stay = False
        self._apply_now()
        return
    QDialog.done(self, r)


def ok_apply(dlg: QDialog, bb: QDialogButtonBox, ok: str = "OK") -> None:
    """«OK» applies and closes; «Apply» applies and keeps the window (his
    ask, 2026-10-05: «Apply» used to close it, so every change meant
    opening it again). Apply presses OK itself, so whatever OK runs (a
    window's own checks) runs for both.

    When the caller gives the window ``_apply_now`` (ui._in_place), Apply
    applies with the window OPEN — in its place, on its tab, the model
    changing behind it (his ask, 2026-10-14: the close-and-reopen blinked
    and the window came back centred). Otherwise it is opened again at
    once: the caller sees ``dlg.again`` and opens it again."""
    from PySide6.QtCore import QTimer
    okb = bb.button(QDialogButtonBox.Ok)
    okb.setText(ok)
    okb.setObjectName("axqOk")        # orange in a window of look.py's
    b = bb.addButton("Apply", QDialogButtonBox.ApplyRole)
    b.setToolTip("Apply the changes and keep this window open")
    dlg.again = False
    dlg._apply_btn = b                   # (materials.with_tab takes it over)
    if type(dlg).done is not _stay_done:     # its class, once (C++ calls it)
        type(dlg).done = _stay_done

    def go() -> None:
        if callable(getattr(dlg, "_apply_now", None)):
            dlg._axq_stay = True
            try:
                okb.click()
            finally:
                dlg._axq_stay = False    # a check said no: nothing applied
            return
        dlg.again = True
        _REOPEN[type(dlg).__name__] = dlg.geometry()
        okb.click()
        if dlg.isVisible():              # a check said no: nothing applied
            dlg.again = False
            _REOPEN.pop(type(dlg).__name__, None)
    b.clicked.connect(go)
    b._axq_go = go
    geo = _REOPEN.pop(type(dlg).__name__, None)
    if geo is not None:                  # once shown (its own sizing first)
        QTimer.singleShot(0, lambda: dlg.isVisible() and dlg.setGeometry(geo))


def hide_button(dlg: QDialog) -> QPushButton:
    """«Hide»: the element out of sight (its changes in the window kept),
    a view change — its eye in the outliner shows it again (his ask,
    2026-10-05). The window closes with action "hide"."""
    b = QPushButton("Hide")
    b.setToolTip("Hide it (a view change, not an undo step) — its eye in "
                 "the outliner shows it again")

    def go() -> None:
        dlg.action = "hide"
        dlg.accept()
    b.clicked.connect(go)
    return b


def _metres(value: float, lo: float, hi: float, step: float = 0.05):
    from .look import LengthBox          # feet / inches in such a document
    w = LengthBox()
    w.setDecimals(3)                     # a millimetre (audit #7)
    w.setRange(lo, hi)
    w.setSingleStep(step)
    w.setSuffix(" m")
    w.setValue(value)
    return w


class ProjectDialog(QDialog):
    """New project / Edit project. ``result_data()`` after ``exec()``
    returns (project, levels, system)."""

    def __init__(self, doc: dict, parent=None, tab: str = "project") -> None:
        super().__init__(parent)
        self.is_new = not model.has_project(doc)
        self.project = (copy.deepcopy(doc["project"]) if not self.is_new
                        else model.new_project())
        self.levels = copy.deepcopy(doc["levels"])
        self.system = doc["system"]
        self.setWindowTitle("Start a new project" if self.is_new
                            else "Edit project")
        self.setMinimumSize(640, 540)
        from . import look as L

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 12)
        look_head(self, lay, "project",
                  "New project" if self.is_new else "Project", "project",
                  "Fill in what you know — everything can be changed later. "
                  "Nothing is drawn in the model." if self.is_new
                  else self.project.get("name") or "")
        # the window of 0.10.0 (look.py): tabs at the top, each a fold
        self.tabs = L.Tabs()
        lay.addWidget(self.tabs.bar)
        lay.addWidget(L.rule())

        def page(widget, title, key, more=()):
            pg, pl = L.page()
            fold = L.Fold(title, f"project.{key}")
            fold.box.addWidget(widget)
            pl.addWidget(fold)
            for t, k, wd in more:        # (its other folds, one under one)
                f2 = L.Fold(t, f"project.{k}")
                f2.box.addWidget(wd)
                pl.addWidget(f2)
            pl.addStretch(1)
            return pg
        proj = self._project_tab()
        levels_tab = self._levels_tab()
        more = ()
        if not self.is_new:
            self.proj_form.addRow("Ground floor level",
                                  _with_help(self.f_ground, "ground_level"))
            # a RAISED FLOOR (#32, Sept — the Pro): its foundation
            more = (("Raised floor", "raised", self._raised_box(doc)),)
        self.tabs.addTab(page(proj, "The project", "about", more), "Project",
                         "geometry")
        if self.is_new:
            # levels are set up here once; after that they live in the
            # levels strip (N) and each level's own window
            self.tabs.addTab(page(levels_tab, "Storeys", "levels"), "Levels",
                             "build")
        else:
            levels_tab.setParent(self)
            levels_tab.hide()
        docs_tab = self._docs_tab()
        if edition.lite():                 # the sheets are the Pro's: their
            docs_tab.setParent(self)       # fields stay, for _accept
            docs_tab.hide()
        else:
            self.tabs.addTab(page(docs_tab, "Sheets", "docs"),
                             "Documentation", "material")
        order = (["project", "levels", "documentation"] if self.is_new
                 else ["project", "documentation"])
        self.tabs.setCurrentIndex(order.index(tab) if tab in order else 0)
        lay.addWidget(self.tabs.stack, 1)

        lay.addWidget(L.rule())
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        if self.is_new:
            bb.button(QDialogButtonBox.Ok).setText("Start project")
            L.ok_button(bb)
            self.again = False
        else:
            ok_apply(self, bb)
        bb.accepted.connect(self._accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    # ---- tabs ------------------------------------------------------------------------
    def _project_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        self.proj_form = form
        p = self.project
        self.f_name = QLineEdit(p["name"])
        self.f_name.setPlaceholderText("e.g. Silva House")
        form.addRow("Name", self.f_name)
        self.f_client = QLineEdit(p["client"])
        form.addRow("Client", self.f_client)
        self.f_location = QLineEdit(p["location"])
        self.f_location.setPlaceholderText("Address or city")
        form.addRow("Location", self.f_location)
        self.f_author = QLineEdit(p["author"])
        form.addRow("Author", self.f_author)
        self.f_date = QLineEdit(p["date"])
        self.f_date.setPlaceholderText("empty = the day a sheet is exported")
        form.addRow("Date", self.f_date)

        self.f_system = QComboBox()
        for k, label in SYSTEMS.items():
            self.f_system.addItem(label, k)
        self.f_system.setCurrentIndex(self.f_system.findData(self.system))
        form.addRow("Structural system", _with_help(self.f_system, "system"))

        # the DOCUMENT's units (IngeTrazo asks them for every new document)
        # — shown, not chosen here (feet / inches: 2026-10-16)
        self.f_units = QComboBox()
        self.f_units.addItems(list(model.UNITS))
        self.f_units.setCurrentIndex(1 if compat.imperial() else 0)
        self.f_units.setEnabled(False)
        self.f_units.setToolTip("The document's units — IngeTrazo asks them "
                                "for every new document. ArchXQ shows and "
                                "reads every measure in them.")
        form.addRow("Units", self.f_units)

        from .look import DecimalBox            # «12.5» or «12,5»
        self.f_north = DecimalBox()
        self.f_north.setRange(-360.0, 360.0)
        self.f_north.setDecimals(1)
        self.f_north.setSuffix("°")
        self.f_north.setValue(float(p["north_deg"]))
        form.addRow("North", _with_help(self.f_north, "north"))
        return w

    def _raised_box(self, doc: dict) -> QWidget:
        """«Raised floor» (#32, PLANO_PISO_ELEVADO.md D4): how high the
        ground floor stands over the ground, read live from «Ground floor
        level»; the foundation under the outside walls going down to the
        ground by itself (Auto) or not; how far into it. The Pro's — the
        Lite shows it, greyed."""
        from . import look as L
        w = QWidget()
        form = QFormLayout(w)
        p = self.project
        self._span = None
        try:
            from . import raised as RZ
            self._span = RZ.ground_span(doc)
        except Exception:  # noqa: BLE001 — a Lite, a bad plot: no reading
            self._span = None
        self.f_over = QLabel()
        form.addRow("Ground floor", self.f_over)
        self.f_fd = L.chips((("auto", "Auto — down to the ground"),
                             ("off", "Off")),
                            p.get("foundation", "auto") or "auto")
        form.addRow("Foundation under the outside walls",
                    _with_help(self.f_fd, "raised_floor"))
        self.f_sink = _metres(float(p.get("fd_sink", 0.10) or 0.0),
                              0.0, 1.5, 0.05)
        self.f_sink.setToolTip("How far the foundation goes into the ground "
                               "(0.10: as a low wall standing on it)")
        form.addRow("Into the ground", self.f_sink)
        self.f_fd.currentIndexChanged.connect(
            lambda _i: self.f_sink.setEnabled(self.f_fd.currentData()
                                              != "off"))
        self.f_sink.setEnabled(self.f_fd.currentData() != "off")
        self.f_ground.valueChanged.connect(lambda _v: self._show_over())
        self._show_over()
        if edition.lite():
            for x in (self.f_fd, self.f_sink):
                x.setEnabled(False)
            form.addRow("", L.hint("ArchXQ IT Pro: the foundation goes "
                                   "down to the ground by itself"))
        return w

    def _show_over(self) -> None:
        """«0.50 over the ground» — the ground floor's finished floor over
        the ground under its outside walls (lowest and highest)."""
        span = getattr(self, "_span", None)
        if span is None:
            self.f_over.setText(tr("No outside walls on it yet"))
            return
        g = float(self.f_ground.value())
        lo, hi = g - span[1], g - span[0]
        if hi <= 0.001:
            self.f_over.setText(tr("On the ground"))
        elif hi - lo < 0.005:
            self.f_over.setText(tr("{h} over the ground",
                                   h=compat.fmt_len(hi)))
        else:
            self.f_over.setText(tr("{lo} to {hi} over the ground",
                                   lo=compat.fmt_len(max(lo, 0.0)),
                                   hi=compat.fmt_len(hi)))

    def _levels_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        top = QFormLayout()
        self.f_ground = _metres(float(self.project["ground_level"]),
                                -50.0, 50.0, 0.05)
        self.f_ground.valueChanged.connect(self._refresh_elevations)
        top.addRow("Ground floor level", _with_help(self.f_ground,
                                                    "ground_level"))
        lay.addLayout(top)

        head = QHBoxLayout()
        head.addWidget(QLabel("Storeys, top to bottom"))
        head.addStretch()
        head.addWidget(help_button("levels"))
        lay.addLayout(head)
        # «Clear height» and «Floor slab» (support #93, 07/11/2026): a
        # storey typed as on site — 2.00 clear + 0.27 slab = 2.27
        self.table = QTableWidget(0, 6)
        self.table.setMinimumHeight(230)       # in a fold: never squeezed
        self.table.setHorizontalHeaderLabels(
            ["Name", "Height", "Clear height", "Floor slab", "Elevation",
             "Type"])
        hi = self.table.horizontalHeaderItem
        hi(1).setToolTip("Floor to floor: from this level's finished floor "
                         "to the next one's")
        hi(2).setToolTip("From the finished floor to the underside of the "
                         "slab above. Typed: the height is worked out")
        hi(3).setToolTip("The slab this level stands on (its top is the "
                         "finished floor): its slabs are born this thick")
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        for c in (1, 2, 3, 4, 5):
            hh.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        if edition.lite():                 # no slabs in the Lite
            self.table.setColumnHidden(2, True)
            self.table.setColumnHidden(3, True)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.itemChanged.connect(self._on_name_edited)
        self.table.itemSelectionChanged.connect(self._sync_buttons)
        lay.addWidget(self.table, 1)

        row = QHBoxLayout()
        b_up = QPushButton("+ Floor above")
        b_up.clicked.connect(self._add_floor)
        row.addWidget(b_up)
        b_down = QPushButton("+ Basement")
        b_down.clicked.connect(self._add_basement)
        row.addWidget(b_down)
        row.addStretch()
        self.b_remove = QPushButton("Remove")
        self.b_remove.clicked.connect(self._remove)
        row.addWidget(self.b_remove)
        lay.addLayout(row)
        self._fill_table()
        return w

    def _docs_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        p = self.project
        self.f_paper = QComboBox()
        if edition.lite():
            # no docs.py in the Lite (support #94: importing it here kept
            # the window from opening, so no project could be started): the
            # project's paper is only carried along
            self.f_paper.addItem(p["paper"])
            self.f_paper.setCurrentText(p["paper"])
        else:
            from . import docs
            # only what the sheets draw (IngeTrazo: the A sizes — Letter /
            # Tabloid offered here came out A3)
            self.f_paper.addItems(list(docs.PAPERS))
            self.f_paper.setCurrentText(docs.host_paper(p["paper"]))
        form.addRow("Paper", _with_help(self.f_paper, "documentation"))
        self.f_orient = QComboBox()
        self.f_orient.addItems(["Landscape", "Portrait"])
        self.f_orient.setCurrentText(p["orientation"])
        form.addRow("Orientation", self.f_orient)
        self.f_scale = QComboBox()
        self.f_scale.addItems(list(model.SCALES))
        self.f_scale.setCurrentText(p["scale"])
        form.addRow("Scale", self.f_scale)
        return w

    # ---- levels table ---------------------------------------------------------------
    def _fill_table(self, select: int | None = None) -> None:
        """Rows show top → bottom; self.levels is bottom → top."""
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.levels))
        elev = model.elevations(self.levels, self.f_ground.value())
        n = len(self.levels)
        for row in range(n):
            i = n - 1 - row
            lv = self.levels[i]
            name = QTableWidgetItem(lv["name"])
            name.setData(Qt.UserRole, i)
            self.table.setItem(row, 0, name)
            spin = _metres(lv["height"], model.MIN_HEIGHT, model.MAX_HEIGHT)
            spin.valueChanged.connect(
                lambda v, i=i: self._on_height(i, v))
            self.table.setCellWidget(row, 1, spin)
            if i + 1 < n:                 # the top one has no slab above
                c = _metres(lv["height"] - model.slab_t(self.levels[i + 1]),
                            0.5, model.MAX_HEIGHT, 0.01)
                c.valueChanged.connect(lambda v, i=i: self._on_clear(i, v))
                self.table.setCellWidget(row, 2, c)
            else:
                c = QTableWidgetItem("—")
                c.setFlags(c.flags() & ~Qt.ItemIsEditable)
                c.setTextAlignment(Qt.AlignCenter)
                c.setToolTip("The top level: no slab above it")
                self.table.setItem(row, 2, c)
            s = _metres(model.slab_t(lv), model.MIN_SLAB_T, model.MAX_SLAB_T,
                        0.01)
            s.valueChanged.connect(lambda v, i=i: self._on_slab(i, v))
            self.table.setCellWidget(row, 3, s)
            e = QTableWidgetItem(compat.fmt_level(elev[i]))
            e.setFlags(e.flags() & ~Qt.ItemIsEditable)
            e.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(row, 4, e)
            k = QTableWidgetItem(KIND_LABEL[lv["kind"]])
            k.setFlags(k.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row, 5, k)
        self.table.blockSignals(False)
        if select is not None:
            self.table.selectRow(n - 1 - select)
        self._sync_buttons()

    def _refresh_elevations(self) -> None:
        elev = model.elevations(self.levels, self.f_ground.value())
        n = len(self.levels)
        self.table.blockSignals(True)
        for row in range(n):
            self.table.item(row, 4).setText(
                compat.fmt_level(elev[n - 1 - row]))
        self.table.blockSignals(False)
        self._refresh_clear()

    def _refresh_clear(self) -> None:
        """Each clear height again (height − the slab above), quietly."""
        n = len(self.levels)
        for row in range(n):
            i = n - 1 - row
            w = self.table.cellWidget(row, 2)
            if w is None or i + 1 >= n:
                continue
            w.blockSignals(True)
            w.setValue(round(self.levels[i]["height"]
                             - model.slab_t(self.levels[i + 1]), 3))
            w.blockSignals(False)

    def _on_clear(self, i: int, value: float) -> None:
        """A clear height typed: the height is clear + the slab above."""
        h = round(value + model.slab_t(self.levels[i + 1]), 3)
        h = min(max(h, model.MIN_HEIGHT), model.MAX_HEIGHT)
        self.levels[i]["height"] = h
        w = self.table.cellWidget(len(self.levels) - 1 - i, 1)
        if w is not None:
            w.blockSignals(True)
            w.setValue(h)
            w.blockSignals(False)
        self._refresh_elevations()

    def _on_slab(self, i: int, value: float) -> None:
        """A level's floor slab typed: kept; the height stays (floor to
        floor), the clear height under it changes."""
        self.levels[i]["slab_t"] = round(value, 3)
        self._refresh_clear()

    def _selected_index(self) -> int | None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return None
        return len(self.levels) - 1 - rows[0].row()

    def _sync_buttons(self) -> None:
        i = self._selected_index()
        self.b_remove.setEnabled(
            i is not None and self.levels[i]["kind"] != "ground")
        self.b_remove.setToolTip("The ground floor cannot be removed"
                                 if i is not None
                                 and self.levels[i]["kind"] == "ground"
                                 else "Remove the selected storey")

    def _on_name_edited(self, item) -> None:
        if item.column() != 0:
            return
        i = item.data(Qt.UserRole)
        self.levels[i]["name"] = item.text().strip()
        fixed = model.fix_levels(self.levels)        # empty / duplicate
        if [r["name"] for r in fixed] != [r["name"] for r in self.levels]:
            self.levels = fixed
            self._fill_table(select=i)
        else:
            self.levels = fixed

    def _on_height(self, i: int, value: float) -> None:
        self.levels[i]["height"] = round(value, 3)
        self._refresh_elevations()

    def _add_floor(self) -> None:
        from . import prefs
        self.levels = model.add_floor(self.levels, prefs.get("floor_height"))
        self._fill_table(select=len(self.levels) - 1)

    def _add_basement(self) -> None:
        from . import prefs
        self.levels = model.add_basement(self.levels,
                                         prefs.get("floor_height"))
        self._fill_table(select=0)

    def _remove(self) -> None:
        i = self._selected_index()
        if i is None or self.levels[i]["kind"] == "ground":
            return
        del self.levels[i]
        # auto-named storeys renumber themselves
        for r in self.levels:
            if re.fullmatch(r"(Floor|Basement) \d+", r["name"]):
                r["name"] = ""
        self.levels = model.fix_levels(self.levels)
        self._fill_table(select=min(i, len(self.levels) - 1))

    # ---- result ----------------------------------------------------------------------
    def _accept(self) -> None:
        p = self.project
        p["name"] = self.f_name.text().strip() or "Untitled project"
        p["client"] = self.f_client.text().strip()
        p["location"] = self.f_location.text().strip()
        p["author"] = self.f_author.text().strip()
        p["date"] = self.f_date.text().strip()
        p["units"] = raw_text(self.f_units)
        p["north_deg"] = round(self.f_north.value(), 1)
        p["ground_level"] = round(self.f_ground.value(), 3)
        if hasattr(self, "f_fd"):               # (#32: an edit's)
            p["foundation"] = self.f_fd.currentData() or "auto"
            p["fd_sink"] = round(self.f_sink.value(), 3)
        p["paper"] = raw_text(self.f_paper)
        p["orientation"] = raw_text(self.f_orient)
        p["scale"] = raw_text(self.f_scale)
        self.system = self.f_system.currentData()
        self.levels = model.fix_levels(self.levels)
        self.accept()

    def result_data(self) -> tuple[dict, list[dict], str]:
        return self.project, self.levels, self.system


class SettingsDialog(QDialog):
    """ArchXQ preferences (the user's, for every project).

    The window of 0.10.0 (look.py): tabs Display · Defaults, the ticks
    grouped in folds (the plan, drawing, on screen, warnings)."""

    def __init__(self, parent=None, placement: str = "viewport") -> None:
        from PySide6.QtWidgets import QCheckBox
        from . import look as L
        from . import prefs
        super().__init__(parent)
        self.placement = placement
        self.setWindowTitle(tr("ArchXQ settings"))
        self.setMinimumSize(640, 560)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 12)
        look_head(self, lay, "settings", tr("Settings"), "settings",
                  tr("Yours, for every project — not saved in the file."))
        tabs = L.Tabs()
        lay.addWidget(tabs.bar)
        lay.addWidget(L.rule())

        def tick(text, key):
            c = QCheckBox(text)
            c.setChecked(prefs.get(key))
            return c

        # ---- Display -------------------------------------------------------------
        pg, dl = L.page()
        # the LANGUAGE (i18n.py, 0.14.0): Auto = IngeTrazo's own
        from . import i18n
        fold = L.Fold(tr("Language"), "settings.language")
        form = fold.form()
        self.f_lang = QComboBox()
        self.f_lang.addItem(tr("Auto — as IngeTrazo ({language})",
                               language=i18n.LANGUAGES[i18n.host_language()]),
                            "auto")
        for code, name in i18n.LANGUAGES.items():
            self.f_lang.addItem(name, code)
        self._lang_was = prefs.get("language")
        k = self.f_lang.findData(self._lang_was)
        self.f_lang.setCurrentIndex(k if k >= 0 else 0)
        form.addRow(tr("ArchXQ in"), self.f_lang)
        form.addRow("", L.hint(tr("Takes effect when IngeTrazo is restarted.")))
        # the SHEETS' words (titles, title block, area schedule): as ArchXQ,
        # or English (an office delivering in English)
        self.f_sheets_lang = QComboBox()
        self.f_sheets_lang.addItem(tr("The same as ArchXQ"), "interface")
        self.f_sheets_lang.addItem("English", "en")
        k = self.f_sheets_lang.findData(prefs.get("sheets_lang"))
        self.f_sheets_lang.setCurrentIndex(k if k >= 0 else 0)
        form.addRow(tr("Sheets in"), self.f_sheets_lang)
        dl.addWidget(fold)

        # the UNITS — the document's own, the same setting as IngeTrazo's
        # Preferences ▸ Units (his ask, 2026-10-20: people look for it here)
        self.f_unit = None
        choices = compat.length_units()
        if choices:
            fold = L.Fold(tr("Units"), "settings.units")
            form = fold.form()
            self.f_unit = QComboBox()
            for code, label in choices:
                self.f_unit.addItem(label, code)
            self._unit_was = compat.doc_length_unit()
            k = self.f_unit.findData(self._unit_was)
            self.f_unit.setCurrentIndex(k if k >= 0 else 0)
            form.addRow(tr("Lengths in"), self.f_unit)
            self.f_unit_new = tick(tr("New documents too"), "units_for_new")
            form.addRow("", self.f_unit_new)
            form.addRow("", L.hint(tr(
                "This document's units, saved in the file — the same setting "
                "as IngeTrazo's Preferences ▸ Units, where the areas, angles "
                "and decimals are.")))
            dl.addWidget(fold)

        fold = L.Fold(tr("Plan"), "settings.plan")
        form = fold.form()
        self.f_plan = tick(tr("Switch to plan view when a drawing tool starts"),
                           "plan_on_tool")
        form.addRow("", self.f_plan)
        self.f_plan_hl = tick(tr("Show the plan in Hidden Line"),
                              "plan_hidden_line")
        form.addRow("", self.f_plan_hl)
        self.f_grid = tick(tr("A grid and the red / green axes in the plan"),
                           "plan_grid")
        form.addRow("", self.f_grid)
        self.f_pdims = tick(tr("Dimensions round the walls in the plan "
                            "(through the openings, and overall)"),
                            "plan_dims")
        form.addRow("", self.f_pdims)
        self.f_tint = tick(tr("Rooms' floors tinted in the plan"), "room_tint")
        form.addRow("", self.f_tint)
        dl.addWidget(fold)

        fold = L.Fold(tr("Drawing"), "settings.drawing")
        form = fold.form()
        # (where ArchXQ's bars sit is no longer a choice: over the 3D view)
        self.f_dims = QComboBox()
        for k, label in prefs.PLOT_DIMS.items():
            self.f_dims.addItem(tr(label), k)
        self.f_dims.setCurrentIndex(self.f_dims.findData(prefs.get("plot_dims")))
        form.addRow(tr("Plot dimensions"), _with_help(self.f_dims, "plot_dims"))
        self.f_live = tick(tr("Show lengths while drawing"), "live_dims")
        form.addRow("", self.f_live)
        self.f_diag = tick(tr("Pull the cursor onto 45°"), "diag_pull")
        form.addRow("", self.f_diag)
        dl.addWidget(fold)

        fold = L.Fold(tr("On screen"), "settings.screen")
        form = fold.form()
        self.f_radial = tick(tr("A ring of actions at the mouse when a column, "
                             "beam, slab, stair… is clicked (F9)"),
                             "radial_menu")
        form.addRow(tr("Radial menu"), self.f_radial)
        self.f_grips = tick(tr("Grips on the element selected — drag them to "
                            "change it"), "grips")
        grips_row = QHBoxLayout()
        grips_row.setContentsMargins(0, 0, 0, 0)
        grips_row.addWidget(self.f_grips)
        grips_row.addWidget(help_button("grips"))
        grips_row.addStretch(1)
        form.addRow(tr("Grips"), grips_row)
        # the QUICK HELP cards (quickhelp.py): all on / off — F1 too — and
        # the ones hidden one by one, back
        self.f_quick = tick(tr("A card with the tool's clicks and keys, "
                            "bottom-left (F1)"), "quick_help")
        quick_row = QHBoxLayout()
        quick_row.setContentsMargins(0, 0, 0, 0)
        quick_row.addWidget(self.f_quick)
        from .quickhelp import hidden_topics, set_hidden_topics
        b_all = QPushButton(tr("Show all again"))
        b_all.setObjectName("axqChip")
        b_all.setToolTip(tr("The cards you hid one by one («Don't show this one "
                         "again») come back"))
        b_all.setEnabled(bool(hidden_topics()))

        def _all_again() -> None:
            set_hidden_topics(set())
            self.f_quick.setChecked(True)
            b_all.setEnabled(False)
        b_all.clicked.connect(_all_again)
        quick_row.addWidget(b_all)
        quick_row.addStretch(1)
        form.addRow(tr("Quick help"), quick_row)
        dl.addWidget(fold)

        fold = L.Fold(tr("Warnings"), "settings.warn")
        form = fold.form()
        self.f_warn_sb = tick(tr("When an excavation enters the setbacks"),
                              "warn_setbacks")
        form.addRow(tr("Warn me"), self.f_warn_sb)
        dl.addWidget(fold)
        dl.addStretch(1)
        tabs.addTab(pg, tr("Display"), "material")

        # ---- Defaults ------------------------------------------------------------
        pg, fl = L.page()
        fold = L.Fold(tr("New projects and levels"), "settings.defaults")
        form = fold.form()
        self.f_ground = L.metres(prefs.get("ground_thickness"), 0.05, 5.0)
        self.f_ground.field.setMaximum(20.0)
        self.f_ground.setValue(prefs.get("ground_thickness"))
        form.addRow(tr("Ground thickness"), _with_help(self.f_ground,
                                                   "ground_thickness"))
        self.f_floor = L.metres(prefs.get("floor_height"), model.MIN_HEIGHT,
                                min(model.MAX_HEIGHT, 10.0))
        self.f_floor.field.setMaximum(model.MAX_HEIGHT)
        self.f_floor.setValue(prefs.get("floor_height"))
        form.addRow(tr("New floor height"), self.f_floor)
        fl.addWidget(fold)
        fl.addStretch(1)
        tabs.addTab(pg, tr("Defaults"), "geometry")
        lay.addWidget(tabs.stack, 1)

        lay.addWidget(L.rule())
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel
                              | QDialogButtonBox.RestoreDefaults)
        L.ok_button(bb)
        bb.accepted.connect(self._accept)
        bb.rejected.connect(self.reject)
        bb.button(QDialogButtonBox.RestoreDefaults).clicked.connect(
            self._defaults)
        lay.addWidget(bb)

    def _defaults(self) -> None:
        from . import prefs
        d = {k: v[0] for k, v in prefs.DEFAULTS.items()}
        self.f_dims.setCurrentIndex(self.f_dims.findData(d["plot_dims"]))
        self.f_live.setChecked(d["live_dims"])
        self.f_diag.setChecked(d["diag_pull"])
        self.f_plan.setChecked(d["plan_on_tool"])
        self.f_plan_hl.setChecked(d["plan_hidden_line"])
        self.f_grid.setChecked(d["plan_grid"])
        self.f_pdims.setChecked(d["plan_dims"])
        self.f_tint.setChecked(d["room_tint"])
        self.f_warn_sb.setChecked(d["warn_setbacks"])
        self.f_radial.setChecked(d["radial_menu"])
        self.f_grips.setChecked(d["grips"])
        self.f_quick.setChecked(d["quick_help"])
        self.f_ground.setValue(d["ground_thickness"])
        self.f_floor.setValue(d["floor_height"])

    def _accept(self) -> None:
        from . import prefs
        prefs.put("plot_dims", self.f_dims.currentData())
        prefs.put("live_dims", self.f_live.isChecked())
        prefs.put("diag_pull", self.f_diag.isChecked())
        prefs.put("plan_on_tool", self.f_plan.isChecked())
        prefs.put("plan_hidden_line", self.f_plan_hl.isChecked())
        prefs.put("plan_grid", self.f_grid.isChecked())
        prefs.put("plan_dims", self.f_pdims.isChecked())
        prefs.put("room_tint", self.f_tint.isChecked())
        prefs.put("warn_setbacks", self.f_warn_sb.isChecked())
        prefs.put("radial_menu", self.f_radial.isChecked())
        prefs.put("grips", self.f_grips.isChecked())
        prefs.put("quick_help", self.f_quick.isChecked())
        prefs.put("ground_thickness", round(self.f_ground.value(), 3))
        prefs.put("floor_height", round(self.f_floor.value(), 3))
        prefs.put("sheets_lang", self.f_sheets_lang.currentData())
        if self.f_unit is not None:
            prefs.put("units_for_new", self.f_unit_new.isChecked())
            viewport = getattr(self.parent(), "viewport", None)
            if viewport is not None and self.f_unit.currentData() != self._unit_was:
                compat.set_doc_length_unit(viewport, self.f_unit.currentData(),
                                           self.f_unit_new.isChecked())
        lang = self.f_lang.currentData()
        prefs.put("language", lang)
        if lang != self._lang_was:
            from PySide6.QtWidgets import QMessageBox
            from . import i18n
            QMessageBox.information(
                self, tr("Language"),
                tr("ArchXQ will be in {language} the next time IngeTrazo "
                   "starts.", language=i18n.LANGUAGES[i18n.resolve(lang)]))
        self.accept()


class PlotDialog(QDialog):
    """The plot by its sides — the surveyor's table. One row per corner:
    its height and inside angle, then the side leaving it and that side's
    length. Typing each side's length once gives the exact outline: the
    CLOSING side (dashed on the model) and the side before it swing on
    their shared corner to close. ``preview((corners, heights, closing))``
    is called on every change; ``result_data()`` after ``exec()``."""

    COLS = ("Corner", "Height", "Angle", "Side", "Length", "Closing")

    def __init__(self, plot: dict, parent=None, preview=None,
                 view=None) -> None:
        from PySide6.QtWidgets import QButtonGroup
        super().__init__(parent)
        self.pts = [list(p) for p in plot["corners"]]
        self.heights = list(plot["heights"])
        self.closing = int(plot["closing"])
        self.preview = preview or (lambda _p: None)
        self.setWindowTitle("Edit plot")
        self.setMinimumSize(620, 420)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 12)
        look_head(self, lay, "plot", "Plot — sides and heights", "plot_table",
                  "Type the length of each side, in order — the closing "
                  "side (dashed) adjusts to close the plot. Angles come from "
                  "your drawing; set one only if the deed gives it.")
        show = _show_row(view, [
            ("plot_dims", "Plot dimensions",
             "The length of every side of the plot — chosen here, it "
             "rules over the Settings"),
            ("plot_elev_dims", "Plot elevations",
             "The ground's elevation at every corner (the heights you "
             "type here)"),
            ("survey_dims", "Survey points",
             "The measured ground points inside the plot, with their "
             "elevations"),
            ("contour_dims", "Contours",
             "The ground's contour lines (their step: Survey points › "
             "Points & import…)"),
            # here too: he looked for it in THIS window (2026-10-16)
            ("setbacks", "Setback outline",
             "The dashed outline of where you may build (the buildable "
             "area) — off by default")])
        if show is not None:
            lay.addWidget(show)

        n = len(self.pts)
        self.table = QTableWidget(n, len(self.COLS))
        self.table.setHorizontalHeaderLabels(list(self.COLS))
        hh = self.table.horizontalHeader()
        for c in range(len(self.COLS)):
            hh.setSectionResizeMode(c, QHeaderView.Stretch if c in (1, 2, 4)
                                    else QHeaderView.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(32)
        # what can be typed in LOOKS like a field (outline, lighter);
        # what is only information (and the worked-out angles) does not
        self.table.setStyleSheet(FIELD_TABLE_CSS)
        # no row painting: the field's blue outline + the model are enough
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.setFocusPolicy(Qt.NoFocus)
        self.active: int | None = None   # the row lit on the model
        self.table.currentCellChanged.connect(
            lambda row, *_: self._set_active(row))
        self.group = QButtonGroup(self)
        self.f_h, self.f_a, self.f_l = [], [], []
        for i in range(n):
            self.table.setItem(i, 0, self._fixed(str(i + 1)))
            h = self._spin(-100.0, 100.0, 0.05, " m", 2)
            h.valueChanged.connect(lambda v, i=i: self._on_height(i, v))
            self.f_h.append(h)
            self.table.setCellWidget(i, 1, h)
            a = self._spin(1.0, 359.0, 1.0, "°", 2)
            a.valueChanged.connect(lambda v, i=i: self._on_angle(i, v))
            self.f_a.append(a)
            self.table.setCellWidget(i, 2, a)
            self.table.setItem(i, 3, self._fixed(f"{i + 1} → {(i + 1) % n + 1}"))
            ln = self._spin(0.01, 100000.0, 0.05, " m", 2)
            ln.valueChanged.connect(lambda v, i=i: self._on_length(i, v))
            self.f_l.append(ln)
            self.table.setCellWidget(i, 4, ln)
            from PySide6.QtWidgets import QRadioButton
            rb = QRadioButton()
            rb.setToolTip("This side adjusts to close the plot")
            # entering a field lights its row; a click selects the whole
            # value, so typing replaces it (no deleting digit by digit)
            for w in (h, a, ln, ln.lineEdit(), h.lineEdit(), a.lineEdit(),
                      rb):
                w.setProperty("axq_row", i)
                w.installEventFilter(self)
            self.group.addButton(rb, i)
            cell = QWidget()
            cl = QHBoxLayout(cell)
            cl.setContentsMargins(0, 0, 0, 0)
            cl.setAlignment(Qt.AlignCenter)
            cl.addWidget(rb)
            self.table.setCellWidget(i, 5, cell)
        self.group.button(self.closing).setChecked(True)
        self.group.idClicked.connect(self._on_closing)
        lay.addWidget(self.table, 1)

        self.status = QLabel()
        self.status.setWordWrap(True)
        lay.addWidget(self.status)

        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        ok_apply(self, bb)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        # where the hand looks for it (his ask, 2026-10-05) — ui asks first
        self.action = "apply"
        dele = bb.addButton("Delete plot", QDialogButtonBox.ResetRole)
        dele.setToolTip("Delete the plot (and its excavations and fills) — "
                        "it asks first; Ctrl+Z brings it back")
        dele.clicked.connect(self._delete)
        lay.addWidget(bb)
        self.gap = 0.0
        self._fill()

    # ---- widgets ---------------------------------------------------------------
    @staticmethod
    def _fixed(text: str) -> QTableWidgetItem:
        it = QTableWidgetItem(text)
        it.setFlags(it.flags() & ~Qt.ItemIsEditable)
        it.setTextAlignment(Qt.AlignCenter)
        return it

    @staticmethod
    def _spin(lo, hi, step, suffix, decimals):
        from .look import LengthBox      # « m»: feet / inches if so
        w = LengthBox()
        w.setDecimals(decimals)
        w.setRange(lo, hi)
        w.setSingleStep(step)
        w.setSuffix(suffix)
        w.setKeyboardTracking(False)   # changes on Enter / leaving / wheel
        w.setFrame(False)
        w.setButtonSymbols(QDoubleSpinBox.NoButtons)
        return w

    def _fill(self) -> None:
        from . import plotgeo
        L = plotgeo.side_lengths(self.pts)
        A = plotgeo.interior_angles(self.pts)
        free = plotgeo.free_angles(len(self.pts), self.closing)
        for i in range(len(self.pts)):
            for w, v in ((self.f_h[i], self.heights[i]), (self.f_a[i], A[i]),
                         (self.f_l[i], L[i])):
                w.blockSignals(True)
                w.setValue(v)
                w.blockSignals(False)
            self.f_a[i].setEnabled(i in free)
            self.f_a[i].setToolTip("" if i in free else
                                   "Worked out to close the plot")
        area = plotgeo.area(self.pts)
        text = (f"Area {compat.fmt_area(area, group=True)}   ·   perimeter "
                f"{compat.fmt_len(plotgeo.perimeter(self.pts), group=True)}")
        if self.gap > 0.005:
            text += (f"<br><span style='color:#e5484d'>These lengths cannot "
                     f"close: the closing side is {compat.fmt_len(self.gap)} "
                     "off. Check "
                     "the lengths (or set an angle).</span>")
        self.status.setText(text)
        self._send_preview()

    def _send_preview(self) -> None:
        self.preview((self.pts, self.heights, self.closing, self.active))

    def _set_active(self, row) -> None:
        row = row if row is not None and 0 <= row < len(self.pts) else None
        if row == self.active:
            return
        self.active = row
        self._send_preview()

    def eventFilter(self, obj, event) -> bool:
        from PySide6.QtCore import QEvent, QTimer
        from PySide6.QtWidgets import QLineEdit
        kind = event.type()
        if kind in (QEvent.FocusIn, QEvent.MouseButtonPress,
                    QEvent.MouseButtonRelease):
            row = obj.property("axq_row")
            if row is not None:
                self._set_active(int(row))
            # after Qt has placed the cursor for the click, select it all
            spin = obj.parent() if isinstance(obj, QLineEdit) else obj
            if isinstance(spin, QDoubleSpinBox) and kind != \
                    QEvent.MouseButtonPress:
                QTimer.singleShot(0, spin.selectAll)
        return False

    # ---- edits ---------------------------------------------------------------------
    def _apply(self, pts, gap) -> None:
        from . import plotgeo
        reason = plotgeo.why_not(pts)
        if reason:
            self.status.setText(f"<span style='color:#e5484d'>{reason} — "
                                "change not made.</span>")
            self._fill_values_only()
            return
        self.pts, self.gap = pts, gap
        self._fill()

    def _fill_values_only(self) -> None:
        """Put the spins back to the current outline (a refused change)."""
        msg = self.status.text()
        self._fill()
        self.status.setText(msg)

    def _on_length(self, side: int, value: float) -> None:
        from . import plotgeo
        self._apply(*plotgeo.set_length(self.pts, side, value, self.closing))

    def _on_angle(self, corner: int, value: float) -> None:
        from . import plotgeo
        self._apply(*plotgeo.set_angle(self.pts, corner, value, self.closing))

    def _on_height(self, corner: int, value: float) -> None:
        self.heights[corner] = round(value, 3)
        self._fill()

    def _on_closing(self, side: int) -> None:
        self.closing = side
        self.gap = 0.0
        self._fill()

    def result_data(self):
        return self.pts, self.heights, self.closing

    def _delete(self) -> None:
        """Closes with «delete»: ui asks, then takes the plot away."""
        self.action = "delete"
        self.accept()


def _ic_level(p, r, _on):
    from PySide6.QtGui import QColor
    from . import look as L
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#3a2f1c"))
    p.drawRoundedRect(r, 8, 8)
    p.setPen(L.pen(L.GOLD, 2.4))
    for y in (11, 20, 29):
        p.drawLine(QPointF(8, y), QPointF(32, y))
    p.setPen(L.pen(L.GOLD, 1.4))
    p.drawLine(QPointF(12, 11), QPointF(12, 29))
    p.drawLine(QPointF(28, 11), QPointF(28, 29))


class _LevelStack(QWidget):
    """The building in section, live: its levels stacked, this one lit,
    each with its elevation; the ground line."""

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(260, 240)
        self.rows = []                     # (name, z, height, kind)
        self.cur = 0

    def set(self, rows, cur) -> None:
        self.rows, self.cur = rows, cur
        self.update()

    def paintEvent(self, _e) -> None:  # noqa: N802
        from PySide6.QtGui import QColor, QPainter
        from . import look as L
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(L.FIELD))
        try:
            self._paint(p, L)
        except Exception:  # noqa: BLE001 — a preview never breaks the window
            import traceback
            traceback.print_exc()
        finally:
            p.end()

    def _paint(self, p, L) -> None:
        if not self.rows:
            return
        z0 = min(z for _n, z, _h, _k in self.rows)
        z1 = max(z + h for _n, z, h, _k in self.rows)
        rr = QRectF(self.rect()).adjusted(16, 14, -16, -14)
        k = rr.height() / max(z1 - z0, 0.5)
        x0, x1 = rr.left() + 70, rr.right() - 20

        def y(z):
            return rr.bottom() - (z - z0) * k
        for i, (name, z, h, kind) in enumerate(self.rows):
            on = i == self.cur
            L.poly(p, [(x0, y(z + h)), (x1, y(z + h)), (x1, y(z)), (x0, y(z))],
                   L.ACCENT if on else L.LINE, 2.0 if on else 1.0,
                   close=True, fill=L.ACCENT + "33" if on else
                   ("#2e313599" if kind != "basement" else "#26282c"))
            L.text(p, x0 + 8, (y(z) + y(z + h)) / 2 + 4, name,
                   L.TEXT if on else L.MUTED, 8, on)
            from .plottools import elev_text      # ±0.00 / +3.20 / +10'6"
            L.text(p, x0 - 6, y(z) + 4, elev_text(z).replace("−", "-"),
                   L.GOLD if on else L.BLUE, 7,
                   align=Qt.AlignRight)
        g = next((z for _n, z, _h, kd in self.rows if kd == "ground"), None)
        if g is not None:
            p.setPen(L.pen("#5cc472", 1.6, dash=True))
            p.drawLine(QPointF(x0 - 4, y(g)), QPointF(x1 + 10, y(g)))


def _esc(text: str) -> str:
    """A file's name in a rich-text label: as written (no tags)."""
    import html
    return html.escape(str(text))


class LevelDialog(QDialog):
    """One level's own window: its name and height (elevation worked out),
    what it shows, a level above / below it, repeating or copying it, and
    deleting it — never the ground floor, never a level with anything on
    it. ``result_data()`` after ``exec()`` → (action, name, height);
    action: "apply" | "top" | "basement" | "repeat" | "copy" | "delete"
    ("above" / "below", next to this one, still read — no button now).

    The window of 0.10.0 (look.py): tabs Level · Show · Repeat & copy, the
    height on a bar, the building's levels stacked beside (this one lit)."""

    def __init__(self, doc: dict, index: int, content: int,
                 parent=None, on_show=None, on_add=None, refs=None,
                 tab: str | None = None) -> None:
        from PySide6.QtWidgets import QSpinBox
        from . import look as L
        super().__init__(parent)
        self.levels = copy.deepcopy(doc["levels"])
        self.index = index
        self.ground_level = (doc["project"]["ground_level"]
                             if model.has_project(doc) else 0.0)
        self.action = "apply"
        lv = self.levels[index]
        self.setWindowTitle("Level")
        self.setMinimumWidth(820)
        L.dress(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 12)
        lay.setSpacing(6)
        self.head = L.Header(_ic_level, lv["name"], "level", editable=True)
        self.f_name = self.head.name
        lay.addWidget(self.head)
        self.tabs = L.Tabs()
        lay.addWidget(self.tabs.bar)
        lay.addWidget(L.rule())

        # ---- Level ---------------------------------------------------------------
        pg, gl = L.page()
        # a NEW level, first (his call, 2026-11-03): only two there are —
        # one more on top of the highest, or a basement under the lowest —
        # whichever level's window this is (it was relative to this one,
        # and on the «Repeat & copy» tab, where nobody looked for it)
        # ``on_add(kind)`` (ui): the level made at once and stored — the
        # window STAYS open for the next one (his ask, 2026-11-03: 30
        # storeys were 30 windows); without it, the window closes with it
        self.key = lv["id"]
        self._on_add = on_add
        fold = L.Fold("New level", "level.add")
        row = QHBoxLayout()
        self.b_top = QPushButton("＋ Level on top")
        self.b_top.setObjectName("axqChip")
        self.b_top.clicked.connect(lambda: self._new_level("top"))
        row.addWidget(self.b_top)
        self.b_base = QPushButton("＋ Basement")
        self.b_base.setObjectName("axqChip")
        self.b_base.clicked.connect(lambda: self._new_level("basement"))
        row.addWidget(self.b_base)
        row.addStretch(1)
        fold.box.addLayout(row)
        self.l_new = L.hint("")
        fold.box.addWidget(self.l_new)
        gl.addWidget(fold)
        self._new_hint()
        self.fold_h = L.Fold("Height", "level.height")
        form = self.fold_h.form()
        self.f_height = L.metres(lv["height"], model.MIN_HEIGHT,
                                 min(model.MAX_HEIGHT, 10.0))
        self.f_height.field.setMaximum(model.MAX_HEIGHT)
        self.f_height.setValue(lv["height"])
        self.f_height.valueChanged.connect(self._refresh)
        form.addRow("Height", _with_help(self.f_height, "level_height"))
        self.l_elev = QLabel()
        form.addRow("Elevation", self.l_elev)
        self._slab_rows(doc, form)
        gl.addWidget(self.fold_h)
        gl.addWidget(L.hint(
            KIND_LABEL[lv["kind"]] + " · contains "
            + ("nothing yet" if content == 0 else
               f"{content} object" + ("s" if content > 1 else ""))))
        gl.addStretch(1)
        self.tabs.addTab(pg, "Level", "geometry")

        # ---- Show ----------------------------------------------------------------
        if on_show is not None:
            pg, sl = L.page()
            fold = L.Fold("Show on this level", "level.show")
            fold.box.addWidget(L.hint("Changes the view right away (no "
                                      "undo, Cancel keeps it — like the "
                                      "levels' eye)."))
            fold.box.addLayout(self._show_grid(
                set((doc.get("hidden_parts") or {}).get(lv["id"], ())),
                on_show))
            sl.addWidget(fold)
            sl.addStretch(1)
            self.tabs.addTab(pg, "Show", "material")

        # ---- Repeat & copy -------------------------------------------------------
        pg, rl_ = L.page()
        # REPEAT it upwards (repeatlevel.py — his ask, 2026-10-11): one
        # floor drawn, the tower made
        fold = L.Fold("Repeat above", "level.repeat")
        row = QHBoxLayout()
        self.f_times = QSpinBox()
        self.f_times.setRange(1, 60)
        self.f_times.setValue(1)
        self.f_times.setSuffix(" ×")
        self.f_times.setToolTip("How many copies of this level, one above "
                                "the other")
        b_rep = QPushButton("Repeat above")
        b_rep.setObjectName("axqChip")
        b_rep.setToolTip("New levels right above this one, as high as it, "
                         "each with a copy of its walls, doors, windows, "
                         "columns, beams and slabs (stairs and ramps "
                         "stay). One Ctrl+Z")
        b_rep.setEnabled(content > 0)
        if not content:
            b_rep.setToolTip("Nothing on this level to repeat yet")
        b_rep.clicked.connect(lambda: self._done("repeat"))
        row.addWidget(QLabel("Copies"))
        row.addWidget(self.f_times)
        row.addWidget(b_rep)
        row.addStretch(1)
        fold.box.addLayout(row)
        rl_.addWidget(fold)
        # …or COPY it onto a level you pick (his ask, 2026-10-12: alternate
        # floors — the architect chooses, one at a time)
        fold = L.Fold("Copy to a level", "level.copy")
        row = QHBoxLayout()
        self.f_target = QComboBox()
        for r in reversed(self.levels):               # top first, as listed
            if r["id"] != lv["id"]:
                self.f_target.addItem(r["name"], r["id"])
        # it opens on the level right ABOVE this one (below it, at the top)
        near = self.levels[index + 1]["id"] if index + 1 < len(self.levels) \
            else (self.levels[index - 1]["id"] if index > 0 else None)
        k = self.f_target.findData(near)
        if k >= 0:
            self.f_target.setCurrentIndex(k)
        b_cp = QPushButton("Copy")
        b_cp.setObjectName("axqChip")
        b_cp.setToolTip("Its walls, doors, windows, columns, beams and slabs "
                        "copied onto that level — added to what is there "
                        "(a stair up from it goes up from there). One Ctrl+Z")
        b_cp.setEnabled(content > 0 and self.f_target.count() > 0)
        b_cp.clicked.connect(lambda: self._done("copy"))
        row.addWidget(QLabel("Level"))
        row.addWidget(self.f_target, 1)
        row.addWidget(b_cp)
        fold.box.addLayout(row)
        rl_.addWidget(fold)
        rl_.addStretch(1)
        self._rep_tab = self.tabs.addTab(pg, "Repeat & copy", "build")

        # ---- References: the images / PDF pages lying on it (refs.py) ----------
        self.ref_changes: dict = {}
        self._ref_rows: dict = {}          # name: its row's widgets
        self._ref_tab = None
        if refs is not None:
            self._ref_tab = self.tabs.addTab(self._refs_page(refs),
                                             "References", "reference")
        # what the user touched last on that tab — the orange OK there
        # then does it (his trap, 2026-10-18: a level picked, OK pressed,
        # nothing copied — only the «Copy» chip copied)
        self._rep_intent = "copy"
        self._rep_ok = content > 0
        self.f_times.valueChanged.connect(
            lambda _v: setattr(self, "_rep_intent", "repeat"))
        self.f_target.currentIndexChanged.connect(
            lambda _i: setattr(self, "_rep_intent", "copy"))

        # ---- the pages + the stack beside them -----------------------------------
        body = QHBoxLayout()
        body.setSpacing(14)
        body.addWidget(self.tabs.stack, 5)
        card = L.Card("The building's levels")
        self.stack = _LevelStack()
        card.box.addWidget(self.stack, 1)
        self.stats = L.Stats(2)
        card.box.addWidget(self.stats)
        body.addWidget(card, 4)
        lay.addLayout(body, 1)

        # ---- the buttons ---------------------------------------------------------
        lay.addWidget(L.rule())
        acts = QHBoxLayout()
        self.b_del = QPushButton("Delete level")
        self.b_del.setObjectName("axqDanger")
        if lv["kind"] == "ground":
            self.b_del.setEnabled(False)
            self.b_del.setToolTip("The ground floor always stays")
        elif content:
            self.b_del.setEnabled(False)
            self.b_del.setToolTip("This level has objects on it — move or "
                                  "delete them first")
        self.b_del.clicked.connect(self._delete)
        acts.addWidget(self.b_del)
        acts.addStretch(1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        ok_apply(self, bb)
        L.ok_button(bb)
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        acts.addWidget(bb)
        lay.addLayout(acts)
        self._refresh()
        if tab == "references" and self._ref_tab is not None:
            self.tabs.setCurrentIndex(self._ref_tab)

    def tab_key(self) -> str | None:
        """The tab shown (the window opened again on it)."""
        if self._ref_tab is not None \
                and self.tabs.currentIndex() == self._ref_tab:
            return "references"
        return None

    # ---- the «References» tab (PLANO_REFERENCIAS_NIVEL.md) -----------------------
    def _refs_page(self, refs: dict):
        """Each reference of the level: its name, what it is and its size,
        its opacity, a PDF's paper scale, «Remove» — seen in the model as
        they change, stored by OK / Apply (one Ctrl+Z), put back by Cancel.
        «Show» is the level's view (as the «Show» tab: at once). Load /
        Measure / Place: the window closes (as OK) and the tool comes out
        in the view — they are clicks in the model."""
        from PySide6.QtWidgets import QCheckBox, QSpinBox
        from . import look as L
        from . import refimage as R
        pg, rl = L.page()
        items = refs.get("items") or []
        preview = refs.get("preview")
        fold = L.Fold("References on this level", "level.refs")
        if not items:
            fold.box.addWidget(L.hint(
                "No reference on this level yet — load an image (PNG, JPG) "
                "or a PDF page to draw over. It lies on the level's floor and "
                "shows only while you work on this level."))
        else:
            fold.set_pick(tr("{k} on it", k=len(items)))
            # «Show» FIRST (his ask, 18/11: it has to be seen) — the same
            # switch as the picture icon on the level's row
            self.f_ref_show = QCheckBox(
                "Show this level's references (only while you work on it)")
            self.f_ref_show.setChecked(not refs.get("off"))
            self.f_ref_show.setToolTip(
                "The same as the picture icon on the level's row: changes "
                "the view right away (no undo, Cancel keeps it — like the "
                "levels' eye)")
            on_show = refs.get("on_show")
            if on_show is not None:
                self.f_ref_show.toggled.connect(on_show)
            fold.box.addWidget(self.f_ref_show)
            fold.box.addWidget(L.rule())
            # each one: its name and what it is, then its controls under
            # it (side by side they did not fit — «Remove» cut, 18/11)
            for n_it, it in enumerate(items):
                name = it["name"]
                if n_it:
                    fold.box.addWidget(L.rule())
                text = QLabel(f"<b>{_esc(it['label'])}</b><br>"
                              f"<span style='color:#8a8f96'>"
                              f"{_esc(it['info'])}</span>")
                text.setToolTip(name)
                text.setWordWrap(True)
                fold.box.addWidget(text)
                line = QHBoxLayout()
                line.setContentsMargins(0, 2, 0, 6)
                line.setSpacing(8)
                line.addWidget(QLabel("Opacity"))
                op = QSpinBox()
                op.setRange(10, 100)
                op.setSingleStep(5)
                op.setSuffix(" %")
                op.setValue(int(round(it["opacity"] * 100)))
                op.setToolTip("How strong the picture is (%). It always "
                              "covers the floor under it, and what you draw "
                              "stands over it; under 100 % it is lighter, so "
                              "your lines read clearly over it")
                op.valueChanged.connect(
                    lambda v, n=name: self._ref_set(n, "opacity", v / 100.0,
                                                    preview))
                line.addWidget(op)
                if it.get("scale"):
                    sc = QComboBox()
                    now = float(it["scale"])
                    near = min(R.SCALES, key=lambda n: abs(n - now))
                    if abs(near - now) > 1e-3 * near:
                        sc.addItem(f"1:{now:.4g} (measured)", now)
                    for n in R.SCALES:
                        sc.addItem(f"1:{n}", float(n))
                    k = sc.findData(float(near) if abs(near - now)
                                    <= 1e-3 * near else now)
                    sc.setCurrentIndex(max(k, 0))
                    sc.setToolTip("The scale the PDF was drawn at: its page "
                                  "laid at its real size (its lower-left "
                                  "corner stays)")
                    sc.currentIndexChanged.connect(
                        lambda _i, n=name, w=sc: self._ref_set(
                            n, "scale", float(w.currentData()), preview))
                    line.addSpacing(6)
                    line.addWidget(QLabel("Paper scale"))
                    line.addWidget(sc)
                rm = QPushButton("Remove")
                rm.setObjectName("axqChip")
                rm.setCheckable(True)
                rm.setToolTip("Off this level on OK (with a PDF's lines) — "
                              "one Ctrl+Z brings it back")
                rm.toggled.connect(
                    lambda on, n=name, b=rm, t=text: self._ref_remove(
                        n, on, b, t, preview))
                self._ref_rows[name] = [text, op, rm] + (
                    [sc] if it.get("scale") else [])
                line.addStretch(1)
                line.addWidget(rm)
                fold.box.addLayout(line)
        rl.addWidget(fold)
        fold = L.Fold("In the model", "level.refs.tools")
        row = QHBoxLayout()
        for act, label, tip, need in (
                ("ref_load", "Load image or PDF…",
                 "An image (PNG, JPG) or a PDF page onto this level", False),
                ("ref_measure", "Measure",
                 "Click two points of something whose length you know, type "
                 "its real length: the picture takes its scale", True),
                ("ref_place", "Place",
                 "Click a point of the picture, then where it goes", True),
                # the Reference Generator (IMG · PDF): a clean plan of this
                # level made into a PDF or an image (his ask, 26/11)
                ("gen_ref", "Generate…",
                 "The Reference Generator: a clean plan of this level — "
                 "walls, openings, dimensions, your colour — as a PDF or "
                 "an image", False)):
            b = QPushButton(label)
            b.setObjectName("axqChip")
            b.setToolTip(tip)
            b.setEnabled(bool(items) or not need)
            b.clicked.connect(lambda _=False, a=act: self._done(a))
            row.addWidget(b)
        row.addStretch(1)
        fold.box.addLayout(row)
        fold.box.addWidget(L.hint(
            "The window closes (what you changed here is kept, as with OK) "
            "and the tool comes out in the view."))
        rl.addWidget(fold)
        rl.addStretch(1)
        return pg

    def applied(self) -> None:
        """«Apply» stored what the window had (ui.edit_level, 19/11/2026 —
        the window stays open): that is its starting point now. A picture
        removed is gone: its row greyed out."""
        for name, ch in self.ref_changes.items():
            if ch.get("remove"):
                for w in self._ref_rows.get(name, ()):
                    w.setEnabled(False)
        self.ref_changes = {}
        lv = self.levels[self.index]
        _a, lv["name"], lv["height"] = self.result_data()
        for lid, v in self.slabs().items():
            self._slab0[lid] = v

    def _ref_set(self, name: str, key: str, value, preview) -> None:
        self.ref_changes.setdefault(name, {})[key] = value
        if preview is not None:
            preview(name, self.ref_changes[name])

    def _ref_remove(self, name, on, button, label, preview) -> None:
        button.setText("Keep" if on else "Remove")
        f = label.font()
        f.setStrikeOut(bool(on))
        label.setFont(f)
        self._ref_set(name, "remove", bool(on), preview)

    def _ok(self) -> None:
        """OK. On the «Repeat & copy» tab it asks whether to do what is
        set up there — never a silent «only the name and height»."""
        if self.tabs.currentIndex() != self._rep_tab or not self._rep_ok:
            self._done("apply")
            return
        from PySide6.QtWidgets import QMessageBox
        if self._rep_intent == "repeat":
            n = self.times()
            what, act = (f"Repeat this level {n}× above?", "repeat")
            label = "Repeat"
        else:
            if self.target() is None:
                self._done("apply")
                return
            what, act = (f"Copy this level onto «{self.f_target.currentText()}»?",
                         "copy")
            label = "Copy"
        box = QMessageBox(self)
        box.setWindowTitle("Level")
        box.setText(what)
        box.setInformativeText("Its walls, doors, windows, columns, beams and "
                               "slabs. One Ctrl+Z.")
        b_do = box.addButton(label, QMessageBox.AcceptRole)
        b_keep = box.addButton("Only save name and height",
                               QMessageBox.DestructiveRole)
        box.addButton(QMessageBox.Cancel)
        box.setDefaultButton(b_do)
        box.exec()
        if box.clickedButton() is b_do:
            self._done(act)
        elif box.clickedButton() is b_keep:
            self._done("apply")

    def _show_grid(self, off: set, on_show):
        """Two rows of three ticks; each change goes out at once."""
        from PySide6.QtWidgets import QCheckBox, QGridLayout
        grid = QGridLayout()
        grid.setContentsMargins(0, 2, 0, 4)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(8)
        self.f_show = {}
        for n, (key, label, _kinds) in enumerate(model.LEVEL_PARTS):
            c = QCheckBox(label.replace("&", "&&"))   # «&»: not a shortcut
            c.setChecked(key not in off)
            c.toggled.connect(lambda _on: on_show(
                {k for k, box in self.f_show.items() if not box.isChecked()}))
            self.f_show[key] = c
            grid.addWidget(c, n // 3, n % 3)
        grid.setColumnStretch(3, 1)
        return grid

    def _refresh(self, *_a) -> None:
        levels = copy.deepcopy(self.levels)
        levels[self.index]["height"] = self.f_height.value()
        zs = model.elevations(levels, self.ground_level)
        z = zs[self.index]
        el = ("±0.00 m" if compat.doc_length_unit() == "m" else "±0") \
            if abs(z) < 0.005 else compat.fmt_level(z)
        self.l_elev.setText(el)
        h = self.f_height.value()
        self.head.set_summary(["{" + compat.fmt_len(h) + "} high",
                               "at " + el])
        self.fold_h.set_pick(compat.fmt_len(h))
        self.stack.set([(r["name"], zs[i], float(r["height"]), r["kind"])
                        for i, r in enumerate(levels)], self.index)
        self.stats.set([(compat.fmt_len(h), "height"), (el, "elevation")])

    def _delete(self) -> None:
        from PySide6.QtWidgets import QMessageBox
        name = self.levels[self.index]["name"]
        if QMessageBox.question(
                self, "Delete level?",
                f"Delete «{name}»? The levels above and below close the gap "
                "(Ctrl+Z brings it back).",
                QMessageBox.Yes | QMessageBox.Cancel,
                QMessageBox.Cancel) == QMessageBox.Yes:
            self._done("delete")

    def _done(self, action: str) -> None:
        self.action = action
        self.accept()

    # ---- clear height and slabs (support #93, 07/11/2026) ------------------------
    def _slab_rows(self, doc: dict, form) -> None:
        """«Clear height», «Slab above» and «Floor slab»: what a storey is
        reckoned by on site (2.00 clear + 0.27 slab = 2.27 floor to floor).
        The height stays floor to floor; these only read / set the slabs."""
        self._slab0 = {}
        self.f_clear = self.f_above = self.f_floor = None
        if edition.lite():                 # no slabs in the Lite
            return
        from . import look as L
        from . import structure as S
        info = S.levels_info(doc, model.elevations) \
            if model.has_project(doc) else {}
        i = self.index

        def real(k: int) -> float:
            """Level k's floor slab: the slabs on it, or its own «slab_t»."""
            lv = self.levels[k]
            t = (info.get(lv["id"]) or {}).get("slab", 0.0)
            return round(t, 3) if t > 1e-6 else model.slab_t(lv)
        self._slab0 = {}                   # level id → thickness shown first
        self.f_clear = self.f_above = None
        if i + 1 < len(self.levels):
            up = self.levels[i + 1]
            self._slab0[up["id"]] = real(i + 1)
            self.f_above = L.metres(self._slab0[up["id"]], model.MIN_SLAB_T,
                                    0.60, 0.01)
            self.f_above.field.setMaximum(model.MAX_SLAB_T)
            self.f_above.setValue(self._slab0[up["id"]])
            self.f_above.setToolTip(tr(
                "The slab between this level and «{n}»: its top is «{n}»'s "
                "finished floor", n=up["name"]))
            form.addRow("Slab above", self.f_above)
            self.f_clear = L.metres(
                max(self.f_height.value() - self._slab0[up["id"]], 0.5),
                0.5, min(model.MAX_HEIGHT, 10.0), 0.01)
            self.f_clear.field.setMaximum(model.MAX_HEIGHT)
            self.f_clear.setToolTip("From this level's finished floor to the "
                                    "underside of the slab above. Typed: the "
                                    "height is worked out (clear + slab above)")
            form.addRow("Clear height", self.f_clear)
            self.f_clear.setValue(self.f_height.value()
                                  - self._slab0[up["id"]])
        own = self.levels[i]
        self._slab0[own["id"]] = real(i)
        self.f_floor = L.metres(self._slab0[own["id"]], model.MIN_SLAB_T,
                                0.60, 0.01)
        self.f_floor.field.setMaximum(model.MAX_SLAB_T)
        self.f_floor.setValue(self._slab0[own["id"]])
        self.f_floor.setToolTip("The slab this level stands on: its top is "
                                "this level's finished floor, it grows down")
        form.addRow("Floor slab", self.f_floor)
        form.addRow(L.hint(
            "Height is floor to floor (finished floors). A slab changed here "
            "changes that level's slabs, except those of a slab type (the "
            "type sets them)."))
        self._busy = False
        if self.f_clear is not None:
            self.f_clear.valueChanged.connect(self._on_clear)
            self.f_above.valueChanged.connect(self._on_slab_above)
            self.f_height.valueChanged.connect(self._clear_from_height)

    def _on_clear(self, v: float) -> None:
        if self._busy:
            return
        self._busy = True
        self.f_height.setValue(round(v + self.f_above.value(), 3))
        self._busy = False

    def _on_slab_above(self, _v: float) -> None:
        self._clear_from_height()

    def _clear_from_height(self, *_a) -> None:
        if self._busy or self.f_clear is None:
            return
        self._busy = True
        self.f_clear.setValue(round(self.f_height.value()
                                    - self.f_above.value(), 3))
        self._busy = False

    def slabs(self) -> dict:
        """{level id: thickness} — only the slabs changed in the window."""
        out = {}
        # (by the ids they were made for: a level added meanwhile from this
        # window — «＋ Level on top» — never shifts them)
        pairs = [(lid, self.f_floor if lid == self.key else self.f_above)
                 for lid in self._slab0]
        for lid, w in pairs:
            if w is None:
                continue
            v = round(w.value(), 3)
            if abs(v - self._slab0.get(lid, v)) > 1e-4:
                out[lid] = v
        return out

    def _new_hint(self) -> None:
        """Where the next «on top» / «basement» would go (tooltips too)."""
        from .plottools import elev_text
        zs = model.elevations(self.levels, self.ground_level)
        top = elev_text(zs[-1] + float(self.levels[-1]["height"]))
        low = elev_text(zs[0] - float(self.levels[0]["height"]))
        self.l_new.setText(f"On top: at {top}  ·  Basement: at {low}")
        self.b_top.setToolTip(f"A new level over the highest one, at {top}, "
                              "as high as it")
        self.b_base.setToolTip(f"A new basement under the lowest level, at "
                               f"{low}, as high as it")

    def _new_level(self, kind: str) -> None:
        """«＋ Level on top» / «＋ Basement»: made now by ui (one Ctrl+Z
        each), the window kept open, its stack and lists redrawn."""
        if self._on_add is None:
            self._done(kind)
            return
        levels = self._on_add(kind)
        if not levels:
            return
        own = self.levels[self.index]
        self.levels = copy.deepcopy(levels)
        ids = [r["id"] for r in self.levels]
        self.index = ids.index(self.key) if self.key in ids else self.index
        # what is typed here (name, height) is kept until OK / Apply
        self.levels[self.index]["name"] = own["name"]
        cur = self.f_target.currentData()
        self.f_target.blockSignals(True)
        self.f_target.clear()
        for r in reversed(self.levels):
            if r["id"] != self.key:
                self.f_target.addItem(r["name"], r["id"])
        k = self.f_target.findData(cur)
        if k >= 0:
            self.f_target.setCurrentIndex(k)
        self.f_target.blockSignals(False)
        self._new_hint()
        self._refresh()

    def result_data(self):
        name = self.f_name.text().strip() or self.levels[self.index]["name"]
        return self.action, name, round(self.f_height.value(), 3)

    def times(self) -> int:
        """How many copies «Repeat above» makes."""
        return int(self.f_times.value())

    def target(self) -> str | None:
        """The level «Copy» copies onto."""
        return self.f_target.currentData()


def _ic_wall(p, r, _on):
    from PySide6.QtGui import QColor
    from . import look as L
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#3a2f1c"))
    p.drawRoundedRect(r, 8, 8)
    L.poly(p, [(7, 12), (33, 12), (33, 30), (7, 30)], L.GOLD, 2.2,
           close=True)
    p.setPen(L.pen(L.GOLD, 1.4))
    for y in (18, 24):
        p.drawLine(QPointF(7, y), QPointF(33, y))
    for x, y0, y1 in ((16, 12, 18), (24, 18, 24), (16, 24, 30)):
        p.drawLine(QPointF(x, y0), QPointF(x, y1))


def _pic_align(a):
    """Where the wall stands on the line drawn (dashed): its band in plan,
    the inside (the building) up."""
    def draw(p, r, _on):
        from . import look as L
        y0 = {"outside": 12, "centre": 18, "inside": 24,
              "core_out": 12}.get(a, 18)
        L.poly(p, [(8, y0), (52, y0), (52, y0 + 12), (8, y0 + 12)], L.INK,
               1.6, fill="#8a8f9655")
        if a == "core_out":                  # the outer finish, out of the line
            L.poly(p, [(8, y0 + 12), (52, y0 + 12), (52, y0 + 15),
                       (8, y0 + 15)], L.INK, 1.0, fill="#d9d4c7aa")
        p.setPen(L.pen(L.ACCENT, 2.0, dash=True))
        p.drawLine(QPointF(4, 24), QPointF(56, 24))
        L.text(p, 30, 9, "in", L.MUTED, 6, False, align=Qt.AlignHCenter)
    return draw


def _draw_wall_size(p, r, hot, d):
    """The wall cut across: its thickness on the line drawn, its height,
    its base."""
    from . import look as L
    a = d.get("align", "centre")
    floor = 100
    off = {"outside": 0, "centre": -9, "inside": -18, "core_out": 3}.get(a, -9)
    x0 = 66 + off
    top = 18
    base = d.get("base", 0.0)
    yb = floor - max(-14, min(14, base * 20))
    L.poly(p, [(x0, top), (x0 + 18, top), (x0 + 18, yb), (x0, yb)], L.INK,
           1.8, fill="#8a8f9655")
    p.setPen(L.pen(L.DIM, 1.6))
    p.drawLine(QPointF(10, floor), QPointF(140, floor))
    p.setPen(L.pen(L.ACCENT, 1.6, dash=True))
    p.drawLine(QPointF(66, 8), QPointF(66, 112))
    L.dim(p, (x0, top - 8), (x0 + 18, top - 8), "t", hot == "t",
          at=(x0 + 22, top - 5))
    L.dim(p, (118, top), (118, yb), "H", hot == "h",
          at=(123, (top + yb) / 2 + 4))
    if abs(base) > 1e-6 or hot == "base":
        L.dim(p, (34, floor), (34, yb), "", hot == "base", ticks=False)
        L.text(p, 12, (floor + yb) / 2 + 4, "base",
               L.GOLD if hot == "base" else L.BLUE, 7)
    L.text(p, 12, floor - 4, tr("floor"), L.MUTED, 7, False)


def _draw_cw_plan(p, r, hot, d):
    """A curtain wall in plan, cut through: the end post (left) and a
    mullion, their widths and depths from the outer face (below), the
    glass where it sits."""
    from . import look as L
    if not d:
        return
    t = float(d.get("t", 0.15))
    k = 70.0 / max(t, 0.15)                    # px per metre: the wall's depth
    k = min(k, 400.0)
    yo = 96.0                                  # the outer face
    yi = yo - t * k                            # the inner face
    # the wall's band, light
    L.poly(p, [(8, yi), (142, yi), (142, yo), (8, yo)], L.MUTED, 0.8,
           fill="#8a8f9622")
    p.setPen(L.pen(L.ACCENT, 1.2, dash=True))
    p.drawLine(QPointF(8, yo), QPointF(142, yo))
    L.text(p, 104, yo + 14, "outside", L.MUTED, 7, False)
    # the glass
    gm = d.get("md", t) / 2 if d.get("glass") == "centre" else 0.026
    yg = yo - gm * k
    p.setPen(L.pen("#7fb3c8", 2.2))
    p.drawLine(QPointF(8, yg), QPointF(142, yg))
    # the end post (left) and a mullion (middle)
    pw, pd = d.get("pw", 0.05) * k, d.get("pd", t) * k
    mw, md = d.get("mw", 0.05) * k, d.get("md", t) * k
    x_m = 92.0
    L.poly(p, [(8, yo - pd), (8 + pw, yo - pd), (8 + pw, yo), (8, yo)],
           L.INK, 1.4, fill="#30343a")
    L.poly(p, [(x_m - mw / 2, yo - md), (x_m + mw / 2, yo - md),
               (x_m + mw / 2, yo), (x_m - mw / 2, yo)], L.INK, 1.4,
           fill="#30343a")
    # their sizes
    L.dim(p, (8, yo + 6), (8 + pw, yo + 6), "", hot == "pw")
    L.dim(p, (8 + pw + 6, yo - pd), (8 + pw + 6, yo), "", hot == "pd")
    L.dim(p, (x_m - mw / 2, yo + 6), (x_m + mw / 2, yo + 6), "", hot == "mw")
    L.dim(p, (x_m + mw / 2 + 6, yo - md), (x_m + mw / 2 + 6, yo), "",
          hot == "md")
    L.text(p, 8, yi - 6, "post", L.GOLD if hot in ("pw", "pd") else L.BLUE, 7)
    L.text(p, x_m - 14, yi - 6, "mullion",
           L.GOLD if hot in ("mw", "md", "s") else L.BLUE, 7)


def _draw_cw_elev(p, r, hot, d):
    """A curtain wall seen from outside, one floor: the band over the
    floor, the transom on it, the rows of panes."""
    from . import look as L
    if not d:
        return
    h = max(float(d.get("h", 3.0)), 0.5)
    k = 96.0 / h
    floor, top = 108.0, 108.0 - h * k
    x0, x1 = 30.0, 120.0
    p.setPen(L.pen(L.DIM, 1.6))
    p.drawLine(QPointF(10, floor), QPointF(140, floor))
    L.text(p, 8, floor - 4, tr("floor"), L.MUTED, 7, False)
    L.poly(p, [(x0, top), (x1, top), (x1, floor), (x0, floor)], L.INK, 1.4,
           fill="#7fb3c833")
    p.setPen(L.pen(L.INK, 1.4))
    p.drawLine(QPointF((x0 + x1) / 2, top), QPointF((x0 + x1) / 2, floor))
    tw = max(d.get("tw", 0.05) * k, 1.5)
    lo = floor
    if d.get("band"):
        bh = d.get("band_h", 0.10) * k
        L.poly(p, [(x0, floor - bh), (x1, floor - bh), (x1, floor + 6),
                   (x0, floor + 6)], L.INK, 1.0, fill="#16181b")
        L.poly(p, [(x0, floor - bh - tw), (x1, floor - bh - tw),
                   (x1, floor - bh), (x0, floor - bh)], L.INK, 1.0,
               fill="#30343a")
        L.dim(p, (x1 + 8, floor), (x1 + 8, floor - bh), "", hot == "band")
        lo = floor - bh - tw
    rows = int(d.get("rows", 0) or 0)
    for i in range(1, rows + 1):
        y = lo + (top - lo) * i / (rows + 1)
        L.poly(p, [(x0, y - tw / 2), (x1, y - tw / 2), (x1, y + tw / 2),
                   (x0, y + tw / 2)], L.INK, 1.0, fill="#30343a")
        if i == 1:
            L.dim(p, (x0 - 8, y - tw / 2), (x0 - 8, y + tw / 2), "",
                  hot in ("tw", "td"))


class _WallPlan(QWidget):
    """The wall in plan, live: the line drawn (dashed), its band as the
    alignment puts it, the inside marked."""

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(280, 200)
        self.w = None

    def set(self, w: dict) -> None:
        self.w = w
        self.update()

    def paintEvent(self, _e) -> None:  # noqa: N802
        from PySide6.QtGui import QColor, QPainter
        from . import look as L
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(L.FIELD))
        try:
            if self.w is not None:
                self._paint(p, L)
        except Exception:  # noqa: BLE001 — a preview never breaks the window
            import traceback
            traceback.print_exc()
        finally:
            p.end()

    def _paint(self, p, L) -> None:
        from . import walls as W
        w = self.w
        pcs = W.plan([w]).get(w["id"]) or []
        pts = [tuple(q) for pc in pcs for q in pc["outer"]]
        if w.get("kind", "line") == "line":
            pts += [tuple(w["a"]), tuple(w["b"])]
        if not pts:
            return
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        rr = QRectF(self.rect()).adjusted(24, 24, -24, -24)
        k = min(rr.width() / max(x1 - x0, 0.5), rr.height() / max(y1 - y0,
                                                                   0.5))
        ox = rr.center().x() - (x1 - x0) * k / 2
        oy = rr.center().y() + (y1 - y0) * k / 2

        def q(x, y):
            return (ox + (x - x0) * k, oy - (y - y0) * k)
        bands = W.plan_layers([w]).get(w["id"]) or []
        if len(W.layers_of(w)) > 1:          # its layers: core and finishes
            roles = [la["role"] for la in W.layers_of(w)]
            for i, pc in bands:
                core = roles[i] == "core" if i < len(roles) else True
                L.poly(p, [q(*c) for c in pc["outer"]], L.INK, 0.8,
                       close=True, fill="#b5654a99" if core else "#d9d4c7aa")
            for pc in pcs:
                L.poly(p, [q(*c) for c in pc["outer"]], L.INK, 1.6,
                       close=True)
        else:
            for pc in pcs:
                L.poly(p, [q(*c) for c in pc["outer"]], L.INK, 1.6,
                       close=True, fill="#8a8f9655")
        if w.get("kind", "line") == "line":
            a, b = q(*w["a"]), q(*w["b"])
            p.setPen(L.pen(L.ACCENT, 1.8, dash=True))
            p.drawLine(QPointF(*a), QPointF(*b))
            p.setPen(Qt.NoPen)
            p.setBrush(L.colour(L.ACCENT))
            p.drawEllipse(QPointF(*a), 4, 4)
            p.setBrush(Qt.NoBrush)


class WallDialog(QDialog):
    """One wall's own window: name, thickness, alignment, which side its
    inside is, height (the level's, or its own), base; the length of a
    straight wall (stretched from its end); delete. ``result_data()``
    after ``exec()`` → (action, wall) — action "apply" | "delete" | "hide".

    The window of 0.10.0 (look.py): tabs Geometry · Position (+ Material);
    alignment as pictures, bars for the sizes, a live plan of the wall and
    its numbers. The record is the old window's."""

    ALIGNS = (("outside", "Outside"), ("centre", "Centre"),
              ("inside", "Inside"))
    #: the Layers tab's words — a slab's window says them its own way
    #: (``ElementDialog.LW``: top / underneath)
    LW = {"sides": ("OUTSIDE", "INSIDE"),
          "add": (("+ Finish outside",
                   "A layer on the outer face (cladding, render)", "Plaster"),
                  ("+ Finish inside",
                   "A layer on the inner face (plaster, board)", "Plaster")),
          "move": ("Move it out", "Move it in"),
          "detach": "Detach — this wall only",
          "save_tip": "These layers become one of YOUR types, in the "
                      "library: pick it before drawing, and edit it once "
                      "for every wall of it",
          "hint": "Outside at the top, inside at the bottom. The core is the "
                  "wall's structure; a thickness changed on the Geometry tab "
                  "goes to it. Each finish's material: the Material tab.",
          "total": "Total {t} = the wall's thickness",
          "new_type": "OK saves these layers as your type «{n}» — in the "
                      "library, for the next walls",
          "example": "The type's name (for example «Exterior 25»):",
          "all": "Every «{n}» wall changes with it",
          "typed": "Its layers are its type's — the library edits them for "
                   "every wall of it",
          "gate_title": "Wall type", "gate": "This wall is a «{n}». Change…",
          "only": "Only this wall", "every": "Every «{n}» wall",
          "fold": "wall.layers"}
    #: where its type's id is kept in the record
    TYPE_KEY = "type"

    def _layers_of(self, rec: dict) -> list:
        from . import walls as W
        return W.layers_of(rec)

    def _t_box(self):
        return self.f_t

    def _layers_refresh(self) -> None:
        if hasattr(self, "plan"):            # (not while the window is made)
            self._refresh()
        self._cut_refresh()

    def __init__(self, wall: dict, level: dict, parent=None,
                 types=None, openings=(), joined=(), tab=None) -> None:
        from PySide6.QtWidgets import QCheckBox
        from . import look as L
        from . import walls as W
        super().__init__(parent)
        #: the Shape tab (wallshapetab.py, F2) — none on other walls
        self.shape = None
        #: YOUR wall types (the document's), id → type
        self.types = {t["id"]: t for t in types or ()}
        self.wall = copy.deepcopy(wall)
        self.level = level
        self.action = "apply"
        kind = wall.get("kind", "line")
        self.kind = kind
        self.setWindowTitle("Wall")
        self.setMinimumWidth(840)
        L.dress(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 12)
        lay.setSpacing(6)
        self.head = L.Header(_ic_wall, wall["name"], "wall", editable=True)
        self.f_name = self.head.name
        lay.addWidget(self.head)
        self.tabs = L.Tabs()
        self._axq_tabs = self.tabs
        lay.addWidget(self.tabs.bar)
        lay.addWidget(L.rule())

        # ---- Geometry ------------------------------------------------------------
        pg, gl = L.page()
        self.fold_t = L.Fold("Thickness & alignment", "wall.thickness")
        self.d_size = L.Drawing(_draw_wall_size, 150, 120)
        self.f_align = L.Chips(width=86)
        for v, text in self.ALIGNS:
            self.f_align.addItem(text, v, pic=_pic_align(v))
        # a wall with layers: the line drawn on its CORE's outer face (the
        # structure's line; the finishes grow outside it) — 0.15.0
        self.f_align.addItem("Core face", "core_out", pic=_pic_align(
            "core_out"), tip="The line drawn is the core's outer face: the "
            "finishes outside grow out of it (walls with layers)")
        self.f_align.setCurrentIndex(max(0, self.f_align.findData(
            wall["align"])))
        self.f_align.setToolTip("Where the wall stands on the line drawn: "
                                "its outer face, its centre or its inner "
                                "face on it")
        self.fold_t.box.addWidget(self.f_align)
        form = self.fold_t.form(self.d_size)
        self.f_t = L.metres(wall["t"], 0.05, 0.60, 0.01)
        self.f_t.field.setMaximum(3.0)
        self.f_t.setValue(wall["t"])
        form.addRow("Thickness", self.f_t)
        self.d_size.link(self.f_t, "t")
        self.f_flip = QCheckBox("Inside on the other side of the line")
        self.f_flip.setToolTip("Which side of the line drawn is the "
                               "building's inside — it decides where "
                               "«Outside» / «Inside» put the wall")
        if kind == "circle":
            self.f_flip.setEnabled(False)
            self.f_flip.setToolTip("A round wall's inside is its centre")
        form.addRow("Side", self.f_flip)
        gl.addWidget(self.fold_t)

        self.fold_h = L.Fold("Height", "wall.height")
        form = self.fold_h.form()
        self.f_hmode = L.Chips()
        # (built here with its value: translated whole — «Level height
        # (4.00 m)» stayed English, his PT screen, 2026-10-20)
        self.f_hmode.addItem(tr("Level height ({h})",
                                h=compat.fmt_len(level['height'])), "level")
        self.f_hmode.addItem("Its own height", "own")
        top0 = W.top_of(wall)
        # a wall with its own top: these show the height it had before it
        # (Flat gives it back)
        was = wall.get("height", "level") if top0 is None else top0["was"]
        own = was != "level"
        self.f_hmode.setCurrentIndex(1 if own else 0)
        form.addRow("Height", self.f_hmode)
        h0 = float(was) if own else float(level["height"])
        self.f_h = L.metres(h0, 0.10, 10.0)
        self.f_h.field.setMaximum(30.0)
        self.f_h.setValue(h0)
        self.f_h.setEnabled(own)
        form.addRow("Its own", self.f_h)
        self.d_size.link(self.f_h, "h")
        self.f_base = L.metres(float(wall.get("base", 0.0)), -2.0, 2.0)
        self.f_base.field.setRange(-10.0, 10.0)
        self.f_base.setValue(float(wall.get("base", 0.0)))
        self.f_base.setToolTip("Up or down from the level's floor")
        form.addRow("Base offset", self.f_base)
        self.d_size.link(self.f_base, "base")
        # its TOP: flat, sloped, a gable (2026-10-31, PLANO_PAREDE_TOPO.md)
        # — straight walls; the arrows on its ends in 3D do it too
        self.f_top = None
        self.f_top_rows = []
        if kind == "line" and not wall.get("cw"):
            self.f_top = L.Chips(width=86)
            # «Flat top»: «Flat» alone is the flat ROOF's (de «Flachdach»)
            for v, text in (("flat", "Flat top"), ("slope", "Sloped"),
                            ("gable", "Gable")):
                self.f_top.addItem(text, v)
            self.f_top.setCurrentIndex(
                {"slope": 1, "gable": 2}.get((top0 or {}).get("kind"), 0))
            self.f_top.setToolTip("Its top: flat, sloped from end to end, "
                                  "or a gable — heights from the level's "
                                  "floor")
            form.addRow("Top", self.f_top)
            t0 = top0 or {}

            def bar(label, v, tip):
                m = L.metres(v, 0.10, 10.0)
                m.field.setMaximum(50.0)
                m.setValue(v)
                m.setToolTip(tip)
                lab = QLabel(label)
                form.addRow(lab, m)
                self.f_top_rows.append((lab, m))
                m.valueChanged.connect(self._refresh)
                return m
            self.f_th0 = bar("Height at start", t0.get("h0", h0),
                             "How high it stands at its start")
            self.f_th1 = bar("Height at end", t0.get("h1", h0),
                             "How high it stands at its end")
            self.f_thp = bar("Ridge height", t0.get("hp", h0 + 1.2),
                             "How high its ridge is")
            self.f_tat = L.Measure(round(t0.get("at", 0.5) * 100), 5, 95, 1,
                                   " %")
            self.f_tat.setToolTip("Where its ridge is, along it from its "
                                  "start")
            lab = QLabel("Ridge at")
            form.addRow(lab, self.f_tat)
            self.f_top_rows.append((lab, self.f_tat))
            self.f_tat.valueChanged.connect(self._refresh)
            self._top_fresh = top0 is None   # its sizes not set yet
            self.f_top.currentIndexChanged.connect(self._on_top_kind)
        gl.addWidget(self.fold_h)
        gl.addWidget(L.hint(tr("Level: {name}", name=level['name']) + " · "
                            + tr({"line": "Straight wall", "arc": "Curved wall",
                                  "circle": "Round wall"}[kind])))
        gl.addStretch(1)
        self.tabs.addTab(pg, "Geometry", "geometry")

        # ---- Position ------------------------------------------------------------
        pg, pl = L.page()
        self.fold_pos = L.Fold("Length & ends", "wall.ends")
        form = self.fold_pos.form()
        self.length0 = W.drawn(wall).L if kind != "circle" else 0.0
        self.f_ends = None
        if kind == "line":
            self.f_len = L.metres(self.length0, 0.05, 50.0)
            self.f_len.field.setMaximum(1000.0)
            self.f_len.setValue(self.length0)
            self.f_len.setToolTip("Stretched or shortened from its end "
                                  "point (the start stays)")
            self.f_len.valueChanged.connect(self._on_length)
            form.addRow("Length", self.f_len)
            # where it starts and ends, typed (a customer's ask, 2026-10-05:
            # «I can only change its properties, not where it starts or
            # ends») — kept in step with Length
            self.f_ends = {}
            for end, label in (("a", "Start"), ("b", "End")):
                row = QWidget()
                rl = QHBoxLayout(row)
                rl.setContentsMargins(0, 0, 0, 0)
                for k, axis in enumerate(("X", "Y")):
                    s = _metres(float(wall[end][k]), -100000.0, 100000.0,
                                0.05)
                    s.valueChanged.connect(self._on_ends)
                    rl.addWidget(QLabel(axis))
                    rl.addWidget(s, 1)
                    self.f_ends[(end, k)] = s
                form.addRow(label, row)
        else:
            self.f_len = None
            form.addRow("Length" if kind == "arc" else "Radius",
                        QLabel(compat.fmt_len(self.length0) if kind == "arc"
                               else compat.fmt_len(wall['r'])))
        pl.addWidget(self.fold_pos)
        pl.addStretch(1)
        self.tabs.addTab(pg, "Position", "position")
        self.layers = None
        # (a GRID wall — gridwall.py: no layers, no type, no stud frame;
        # its own tabs instead — «no dead control», his rule, 12/11/2026)
        grid = bool(wall.get("gw")) and not wall.get("cw") \
            and kind == "line"
        if not wall.get("cw") and not grid:
            self._layers_tab(wall)
        # its SHAPE from the front (F2) — a grid wall's too, its top only
        # (the shape editor, phase 3, 17/11/2026)
        if not wall.get("cw"):
            if kind == "line":
                from . import wallshapetab
                wallshapetab.add_tab(self, wall, level, openings, joined)
                if tab == "shape":
                    self.tabs.setCurrentIndex(self.shape_tab)
                if self.shape.why_kind is None and wall.get("profile"):
                    # its height and top are its shape's (that tab)
                    why = "Set by its shape — the Shape tab"
                    for f in (self.f_top, self.f_hmode, self.f_h):
                        if f is not None:
                            f.setEnabled(False)
                            f.setToolTip(why)
        self.cw = None
        self.gw = None
        cw_tab = None
        if grid:
            try:
                from . import gridwin
                gridwin.add_tabs(self, wall)
                cw_tab = self.gw_tab
                self.setWindowTitle("Grid wall")
            except ImportError:              # (the Lite: no grid walls)
                self.gw = None
        if wall.get("cw"):
            self._curtain_tab(wall)
            cw_tab = self.tabs.count() - 1
            # a curtain wall's window is ITS window (his ask, 2026-10-14:
            # a double-click opened it as a masonry wall's, on Geometry)
            self.setWindowTitle("Curtain wall")
        if self.layers is None:
            # no layers (a grid wall, a curtain wall): no «Core face» to
            # align to — the Layers tab is what shows / hides it
            b = self.f_align.button(self.f_align.findData("core_out"))
            if b is not None:
                b.setVisible(False)
        self._own = self.tabs.count()

        # ---- the pages + the plan beside them ------------------------------------
        body = QHBoxLayout()
        body.setSpacing(14)
        body.addWidget(self.tabs.stack, 5)
        card = L.Card("Plan")
        self.plan = _WallPlan()
        card.box.addWidget(self.plan, 1)
        self.stats = L.Stats(4)
        card.box.addWidget(self.stats)
        self.side = card
        body.addWidget(card, 4)
        lay.addLayout(body, 1)
        self.tabs.currentChanged.connect(
            lambda i: self.side.setVisible(i < self._own))
        self._cut_side(card, self.plan)

        # ---- the buttons ---------------------------------------------------------
        lay.addWidget(L.rule())
        acts = QHBoxLayout()
        acts.addWidget(hide_button(self))
        b_del = QPushButton("Delete wall")
        b_del.setObjectName("axqDanger")
        b_del.clicked.connect(self._delete)
        acts.addWidget(b_del)
        acts.addStretch(1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        ok_apply(self, bb)
        L.ok_button(bb)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        acts.addWidget(bb)
        lay.addLayout(acts)

        self.f_t.valueChanged.connect(self._t_to_core)
        self.f_t.valueChanged.connect(self._refresh)
        self.f_h.valueChanged.connect(self._refresh)
        self.f_base.valueChanged.connect(self._refresh)
        self.f_hmode.currentIndexChanged.connect(self._refresh)
        self.f_align.currentIndexChanged.connect(self._refresh)
        self.f_flip.toggled.connect(self._refresh)
        self._refresh()
        if cw_tab is not None and not (tab == "shape" and grid):
            self.tabs.setCurrentIndex(cw_tab)   # it opens on its own tab

    # ---- Layers (0.15.0 — MAQUETAS/parede_camadas_tipos_v1.html) ------------------
    def _layers_tab(self, wall: dict) -> None:
        """Its LAYERS, outside → inside: one core, finishes on either side
        (plaster, cladding, insulation, board), each with a name and a
        thickness; their sum IS the wall's thickness. The plan beside it
        shows them; each finish's material is on the Material tab."""
        import copy as _copy
        from . import look as L
        lw = self.LW
        self.layers = _copy.deepcopy(self._layers_of(wall))
        for k, la in enumerate(self.layers):
            if la["role"] == "core" and not la.get("name"):
                la["name"] = "Core"
            la.setdefault("id", f"l{k}")
        pg, ll = L.page()
        # its TYPE (0.15.0, A2): one of yours — or its own layers
        tk = self.TYPE_KEY
        self.type_id = wall.get(tk) if wall.get(tk) in self.types else None
        self.type_scope = None           # "one" | "all", asked once
        self.new_type = None             # «Save as type…»: its name
        bar = QFrame()
        bar.setObjectName("axqTypeBar")
        bar.setStyleSheet("#axqTypeBar{background:#2a2620;border:1px solid "
                          "#5a4630;border-radius:6px;}")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(10, 6, 10, 6)
        lab = QLabel("Type")
        lab.setStyleSheet(f"color:{L.GOLD};font-weight:600;")
        bl.addWidget(lab)
        self.f_type = QComboBox()
        self.f_type.addItem("— Its own layers —", None)
        for t in self.types.values():
            self.f_type.addItem(t["name"], t["id"])
        self.f_type.setCurrentIndex(max(0, self.f_type.findData(self.type_id)))
        self.f_type.setMinimumWidth(200)
        self.f_type.currentIndexChanged.connect(self._type_picked)
        bl.addWidget(self.f_type)
        self.b_detach = QPushButton(lw["detach"])
        self.b_detach.setObjectName("axqChip")
        self.b_detach.setToolTip("It keeps these layers as its own: changing "
                                 "the type later no longer changes it")
        self.b_detach.clicked.connect(
            lambda: self.f_type.setCurrentIndex(0))
        bl.addWidget(self.b_detach)
        b_save = QPushButton("Save as type…")
        b_save.setObjectName("axqChip")
        b_save.setToolTip(lw["save_tip"])
        b_save.clicked.connect(self._save_type)
        bl.addWidget(b_save)
        bl.addStretch(1)
        ll.addWidget(bar)
        self.l_type = L.hint("")
        ll.addWidget(self.l_type)
        if getattr(self, "_no_types", False):   # (a roof: no types yet)
            bar.hide()
            self.l_type.hide()
        self.fold_layers = L.Fold("Layers", lw["fold"])
        self._rows_host = QWidget()
        self._rows = QVBoxLayout(self._rows_host)
        self._rows.setContentsMargins(0, 0, 0, 0)
        self._rows.setSpacing(4)
        self.fold_layers.box.addWidget(self._rows_host)
        add = QHBoxLayout()
        for (text, tip, _n), at in zip(lw["add"], (0, -1)):
            b = QPushButton(text)
            b.setObjectName("axqChip")
            b.setToolTip(tip)
            b.clicked.connect(lambda _c=False, at=at: self._add_layer(at))
            add.addWidget(b)
        add.addStretch(1)
        self.l_total = QLabel()
        add.addWidget(self.l_total)
        self.fold_layers.box.addLayout(add)
        ll.addWidget(self.fold_layers)
        # a wall's core: solid or LIGHT-FRAMED (framing.py, 2026-11-02)
        self.frame_box = None
        if self.TYPE_KEY == "type" and not wall.get("cw"):
            from .framebox import FrameBox
            self.frame_box = FrameBox(
                wall.get("frame"),
                lambda: (self._type_gate(), self._cut_refresh(),
                         # (its studs' / insulation's eyes follow)
                         self._eye_owner() and self._build_rows()),
                curved=False)   # (a full circle framed too — 4c)
            ll.addWidget(self.frame_box)
        elif self.TYPE_KEY == "rtype":
            # a ROOF's core: rafters (PLANO_TELHADO_CAMADAS 2b) — the
            # wall's box, its words; «solid for now» on the other roofs
            from . import structure as S
            from .framebox import FrameBox
            self.frame_box = FrameBox(
                wall.get("frame"),
                lambda: (self._cut_refresh(), self._layers_refresh(),
                         self._eye_owner() and self._build_rows()),
                # (a TOWER's: radial rafters — rooftower)
                curved=not (S.layered_roof(dict(wall, frame={"kind": "wood"}))
                            or wall.get("kind") == "tower"),
                roof=True,
                trusses_ok=wall.get("kind") in ("gable", "shed"))
            ll.addWidget(self.frame_box)
        elif self.TYPE_KEY == "stype":
            # a FLOOR's core: joists (PLANO_PISOS_BARROTES 4b) — the
            # wall's box, its words, their direction and the span warning
            from .framebox import FrameBox
            self.frame_box = FrameBox(
                wall.get("frame"),
                lambda: (self._type_gate(), self._cut_refresh(),
                         self._eye_owner() and self._build_rows()),
                floor=True, turn=wall.get("jdir") == "turn",
                span=self._joist_span)
            ll.addWidget(self.frame_box)
        ll.addWidget(L.hint(lw["hint"]))
        ll.addStretch(1)
        self._build_rows()
        self.tabs.addTab(pg, "Layers", "geometry")
        self._layers_pg = pg

    def _cut_side(self, card, main) -> None:
        """On the Layers tab the side card shows its layers in SECTION,
        large (``L.draw_layers_cut``) in place of ``main`` (the plan) — at a
        wall's real 20 cm they could not be seen (his, 2026-10-28)."""
        from . import look as L
        if getattr(self, "_layers_pg", None) is None:
            return
        self.cut = L.Drawing(L.draw_layers_cut, 200, 200)
        self.cut.setMinimumSize(200, 200)
        self.cut.setMaximumSize(16777215, 16777215)
        self.cut.set(sides=self.LW["sides"])
        self.cut.hide()
        card.box.insertWidget(card.box.indexOf(main), self.cut, 1)
        word = card.title.text()

        def shown(_i=None):
            on = self.tabs.stack.currentWidget() is self._layers_pg
            self.cut.setVisible(on)
            main.setVisible(not on)
            card.title.setText("Section" if on else word)
        self.tabs.currentChanged.connect(shown)
        self._cut_refresh()
        shown()

    def _cut_refresh(self) -> None:
        if getattr(self, "cut", None) is not None:
            fb = getattr(self, "frame_box", None)
            self.cut.set(layers=[dict(la) for la in self.layers],
                         frame=fb.value() if fb is not None else None)
        self._mat_follow()

    def _mat_follow(self) -> None:
        """The Material tab's parts follow the layers (and the frame) being
        edited, before any Apply (his test, 20/12/2026: two finishes added,
        Material still showed «Wall» alone)."""
        tab = getattr(self, "_mat_tab", None)
        if tab is None or self.layers is None \
                or not hasattr(tab, "follow"):
            return
        fb = getattr(self, "frame_box", None)
        try:
            if fb is not None:
                tab.follow(self.layers, fb.value())
            else:
                tab.follow(self.layers)
        except Exception:  # noqa: BLE001 — the tab as it was
            compat.log_error("material tab follows the layers")

    def _build_rows(self) -> None:
        from PySide6.QtWidgets import QLineEdit, QToolButton
        from . import look as L
        while self._rows.count():
            it = self._rows.takeAt(0)
            if it.widget() is not None:
                it.widget().deleteLater()
        self._row_t = []
        many = len(self.layers) > 1

        def side_word(text):
            lab = QLabel(text)
            lab.setStyleSheet(f"color:{L.MUTED};font-size:10px;")
            self._rows.addWidget(lab)
        side_word(self.LW["sides"][0])
        for i, la in enumerate(self.layers):
            row = QWidget()
            rl = QHBoxLayout(row)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.setSpacing(6)
            core = la["role"] == "core"
            self._eye_buttons(rl, la, core)     # (the eye — layerview.py)
            role = QLabel("Core" if core else "Finish")
            # (room for «Acabamento», «Tragschicht» — 52 px cut it to «Acabar»)
            role.setFixedWidth(92)
            role.setStyleSheet("padding:1px 6px;border-radius:3px;"
                               + ("background:#2f4b63;color:#cfe8ff;"
                                  if core else "background:#34373c;"))
            rl.addWidget(role)
            # (its words shown in the window's language — «Plaster» is
            # «Reboco»; the record keeps them until the user types)
            name = QLineEdit(tr(la.get("name") or "") if la.get("name")
                             else "")
            name.setPlaceholderText("Core" if core else "Finish")
            name.textEdited.connect(
                lambda s, la=la: self._layer_name(la, s))
            rl.addWidget(name, 1)
            t = L.LengthBox()
            t.setDecimals(3)
            t.setSuffix(" m")
            t.setRange(0.01 if core else 0.005, 2.0)
            t.setSingleStep(0.005)
            t.setValue(float(la["t"]))
            t.setFixedWidth(104)
            t.setKeyboardTracking(False)
            t.valueChanged.connect(
                lambda v, la=la: self._layer_t(la, v))
            rl.addWidget(t)
            self._row_t.append(t)
            for glyph, tip, fn, on in (
                    ("▲", self.LW["move"][0],
                     lambda _c=False, i=i: self._move(i, -1), i > 0),
                    ("▼", self.LW["move"][1],
                     lambda _c=False, i=i: self._move(i, +1),
                     i < len(self.layers) - 1),
                    ("✕", "Remove this finish",
                     lambda _c=False, i=i: self._remove(i), not core)):
                b = QToolButton()
                b.setText(glyph)
                b.setToolTip(tip)
                b.setAutoRaise(True)
                b.setEnabled(on and many)
                b.clicked.connect(fn)
                rl.addWidget(b)
            self._rows.addWidget(row)
        side_word(self.LW["sides"][1])
        self._eye_show_all()
        self._layers_changed(rebuild=False)

    # -- the eye: a layer hidden in the 3D (layerview.py, 2026-11-02) -----------
    def _eye_owner(self):
        """Whose eyes the rows show: its type's (every element of it) —
        else its own. None: no eyes (ui gives ``layer_eye``)."""
        ctl = getattr(self, "layer_eye", None)
        if ctl is None:
            return None
        return getattr(self, "type_id", None) or ctl.el_id

    def _eye_keys(self, la: dict, core: bool) -> list:
        """[(key, tip)] of a row: a layer; a framed core: its studs and its
        insulation, each on its own. None for a one-layer solid wall (its
        «Hide» hides it whole)."""
        fb = getattr(self, "frame_box", None)
        fr = fb.value() if fb is not None else None
        if core and fr:
            out = [("studs", tr("Studs — shown / hidden in the 3D"))]
            if fr.get("fill") != "empty":
                out.append(("fill",
                            tr("Insulation — shown / hidden in the 3D")))
            return out
        if len(self.layers) < 2:
            return []
        return [(la.get("id"), tr("This layer — shown / hidden in the 3D "
                                  "(plans, sheets and quantities keep it)"))]

    def _eye_buttons(self, rl, la: dict, core: bool) -> None:
        from PySide6.QtWidgets import QToolButton
        from . import icons
        who = self._eye_owner()
        if who is None:
            return
        off = self.layer_eye.hidden(who)
        for key, tip in self._eye_keys(la, core):
            b = QToolButton()
            b.setAutoRaise(True)
            hid = key in off
            b.setIcon(icons.icon("eye_off" if hid else "eye"))
            b.setToolTip(tip)
            b.clicked.connect(lambda _c=False, key=key, hid=hid:
                              self._eye_click(key, not hid))
            rl.addWidget(b)

    def _eye_click(self, key: str, off: bool) -> None:
        who = self._eye_owner()
        if who is None:
            return
        self.layer_eye.set(who, key, off)
        self._build_rows()

    def _eye_show_all(self) -> None:
        """«Show all layers» under the rows while one is hidden — so none
        stays forgotten."""
        who = self._eye_owner()
        if who is None or not self.layer_eye.hidden(who):
            return
        b = QPushButton(tr("Show all layers"))
        b.setObjectName("axqChip")
        b.setToolTip(tr("Every layer of it seen again in the 3D"))
        b.clicked.connect(lambda: (self.layer_eye.show_all(who),
                                   self._build_rows()))
        self._rows.addWidget(b)

    # -- its type ----------------------------------------------------------------
    def _type_picked(self, _i: int) -> None:
        """Another type picked: its layers; «Its own»: detached, the layers
        it has stay its own."""
        import copy as _copy
        tid = self.f_type.currentData()
        self.type_id = tid
        self.type_scope = None
        if tid in self.types:
            self.layers = _copy.deepcopy(self.types[tid]["layers"])
            for la in self.layers:
                if la["role"] == "core" and not la.get("name"):
                    la["name"] = "Core"
            if getattr(self, "frame_box", None) is not None:
                self.frame_box.set(self.types[tid].get("frame"))
            self._layers_changed()
        else:
            self._show_type()

    def _save_type(self) -> None:
        from PySide6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(
            self, tr("Save as type"),
            tr(self.LW["example"]))
        name = (name or "").strip()
        if ok and name:
            import uuid
            # its id made here: Apply, then OK, is the same type (not two)
            self.new_type = {"id": uuid.uuid4().hex[:8], "name": name[:40]}
            self.type_id = None
            self.type_scope = None
            self.f_type.blockSignals(True)
            self.f_type.setCurrentIndex(0)
            self.f_type.blockSignals(False)
            self._show_type()

    def _show_type(self) -> None:
        if not hasattr(self, "l_type"):
            return
        self.b_detach.setEnabled(self.type_id is not None)
        if self.new_type:
            self.l_type.setText(tr(self.LW["new_type"],
                                   n=self.new_type["name"]))
        elif self.type_id and self.type_scope == "all":
            self.l_type.setText(tr(self.LW["all"],
                                   n=self.types[self.type_id]["name"]))
        elif self.type_id:
            self.l_type.setText(tr(self.LW["typed"]))
        else:
            self.l_type.setText("")

    def _type_gate(self) -> None:
        """The first change to a wall OF A TYPE asks: this wall only (it
        leaves the type) or every wall of the type."""
        if self.type_id is None or self.type_scope is not None:
            return
        from PySide6.QtWidgets import QMessageBox
        name = self.types[self.type_id]["name"]
        box = QMessageBox(self)
        box.setWindowTitle(tr(self.LW["gate_title"]))
        box.setText(tr(self.LW["gate"], n=name))
        one = box.addButton(tr(self.LW["only"]), QMessageBox.AcceptRole)
        every = box.addButton(tr(self.LW["every"], n=name),
                              QMessageBox.AcceptRole)
        box.setDefaultButton(one)
        box.exec()
        if box.clickedButton() is every:
            self.type_scope = "all"
        else:
            self.type_scope = "one"
            self.type_id = None
            self.f_type.blockSignals(True)
            self.f_type.setCurrentIndex(0)
            self.f_type.blockSignals(False)
        self._show_type()

    def _add_layer(self, at: int) -> None:
        import uuid
        self._type_gate()
        la = {"id": uuid.uuid4().hex[:6],
              "name": self.LW["add"][0 if at == 0 else 1][2], "t": 0.02,
              "role": "finish"}
        if at == 0:
            self.layers.insert(0, la)
        else:
            self.layers.append(la)
        self._layers_changed()

    def _move(self, i: int, d: int) -> None:
        j = i + d
        if 0 <= j < len(self.layers):
            self._type_gate()
            self.layers[i], self.layers[j] = self.layers[j], self.layers[i]
            self._layers_changed()

    def _remove(self, i: int) -> None:
        if self.layers[i]["role"] != "core":
            self._type_gate()
            self.layers.pop(i)
            self._layers_changed()

    def _layer_name(self, la: dict, s: str) -> None:
        self._type_gate()
        la["name"] = s.strip()
        self._mat_follow()                 # (its name on the Material tab)

    def _layer_t(self, la: dict, v: float) -> None:
        self._type_gate()
        la["t"] = round(v, 4)
        self._layers_changed(rebuild=False)

    def _layers_changed(self, rebuild: bool = True) -> None:
        """The layers changed: the rows (if their order / number did), the
        wall's thickness = their sum, «Core face» only for walls with
        layers."""
        if rebuild:
            self._build_rows()
            return
        tot = sum(float(la["t"]) for la in self.layers)
        many = len(self.layers) > 1
        self.l_total.setText(tr(self.LW["total"], t=compat.fmt_cm(tot, 1)))
        self.fold_layers.set_pick(
            (tr("{n} layers", n=len(self.layers)) if many
             else tr("1 layer")) + " · " + compat.fmt_cm(tot, 1))
        align = getattr(self, "f_align", None)        # (a wall's)
        b = align.button(align.findData("core_out")) if align else None
        if b is not None:
            b.setVisible(many)
            if not many and align.currentData() == "core_out":
                align.setCurrentIndex(align.findData("outside"))
        box = self._t_box()
        if abs(box.value() - tot) > 1e-6:
            self._busy_t = True
            try:
                box.setValue(tot)
            finally:
                self._busy_t = False
        self._show_type()
        self._layers_refresh()

    def _t_to_core(self, v: float) -> None:
        """The thickness typed on Geometry: the core takes the change (the
        finishes keep theirs)."""
        if getattr(self, "_busy_t", False) or not self.layers:
            return
        self._type_gate()
        fin = sum(float(la["t"]) for la in self.layers if la["role"] != "core")
        core = next((i for i, la in enumerate(self.layers)
                     if la["role"] == "core"), None)
        if core is None or v - fin < 0.01:
            return
        self.layers[core]["t"] = round(v - fin, 4)
        if core < len(getattr(self, "_row_t", [])):
            box = self._row_t[core]
            box.blockSignals(True)
            box.setValue(self.layers[core]["t"])
            box.blockSignals(False)
        tot = sum(float(la["t"]) for la in self.layers)
        self.l_total.setText(tr(self.LW["total"], t=compat.fmt_cm(tot, 1)))

    def _curtain_tab(self, wall: dict) -> None:
        """A CURTAIN wall's own tab (his ask, 2026-10-14 — the corporate
        building's glass floor): the width and depth of the mullions, the
        transoms and the corner / end posts (depths from the OUTER face),
        the band at each floor and its height, where the glass sits, the
        colours (Pro)."""
        from . import curtain as CW
        from . import edition
        from . import look as L
        c = CW.clean(wall)
        t = float(wall["t"])
        sz = CW.sizes(wall)
        f = {}
        pg, cl = L.page()

        def measure(form, key, label, v, lo, hi, step, tip, drawing, hot):
            m = L.metres(v, lo, hi, step)
            m.setToolTip(tip)
            form.addRow(label, m)
            drawing.link(m, hot)
            m.valueChanged.connect(self._refresh)
            f[key] = m
            return m

        def chips(form, key, items, cur, label=None, box=None):
            ch = L.Chips()
            for v, text in items:
                ch.addItem(text, v)
            ch.setCurrentIndex(max(0, ch.findData(cur)))
            ch.currentIndexChanged.connect(self._refresh)
            if box is not None:
                box.addWidget(ch)
            else:
                form.addRow(label, ch)
            f[key] = ch
            return ch

        self.d_cw_plan = L.Drawing(_draw_cw_plan, 150, 120)
        self.d_cw_elev = L.Drawing(_draw_cw_elev, 150, 120)
        depth_tip = ("From the wall's OUTER face inwards — the frame stays "
                     f"flush with a wall below (up to its "
                     f"{compat.fmt_cm(t, 0)})")
        fold = L.Fold("Mullions", "cw.mullions")
        form = fold.form(self.d_cw_plan)
        measure(form, "cw_s", "Every", c["cw_s"], 0.30, 3.00, 0.05,
                "Their spacing, about (evened out along the wall)",
                self.d_cw_plan, "s")
        measure(form, "cw_mw", "Width", sz["mw"], 0.02, 0.30, 0.005,
                "Seen from outside", self.d_cw_plan, "mw")
        measure(form, "cw_md", "Depth", sz["md"], 0.02, 0.60, 0.005,
                depth_tip, self.d_cw_plan, "md")
        cl.addWidget(fold)
        self.fold_cw_m = fold

        fold = L.Fold("Corner & end posts", "cw.posts")
        form = fold.form()
        measure(form, "cw_pw", "Width", sz["pw"], 0.02, 0.30, 0.005,
                "The posts at its ends and corners (a corner's is cut on "
                "the mitre)", self.d_cw_plan, "pw")
        measure(form, "cw_pd", "Depth", sz["pd"], 0.02, 0.60, 0.005,
                depth_tip, self.d_cw_plan, "pd")
        cl.addWidget(fold)
        self.fold_cw_p = fold

        fold = L.Fold("Transoms & band", "cw.transoms")
        form = fold.form(self.d_cw_elev)
        chips(form, "cw_rows", ((0, "1"), (1, "2"), (2, "3"), (3, "4"),
                                (4, "5"), (5, "6")), c["cw_rows"],
              "Rows of panes")
        measure(form, "cw_tw", "Height", sz["tw"], 0.02, 0.30, 0.005,
                "The transoms' height, seen from outside", self.d_cw_elev,
                "tw")
        measure(form, "cw_td", "Depth", sz["td"], 0.02, 0.60, 0.005,
                "From 1 cm in from the outer face inwards",
                self.d_cw_elev, "td")
        chips(form, "cw_band", ((True, "Yes"), (False, "No")), c["cw_band"],
              "Band at each floor")
        measure(form, "cw_band_h", "Band over the floor", c["cw_band_h"],
                0.0, 1.50, 0.01,
                "How high the dark band rises over the floor (it covers the "
                "slab's edge under it) — 1.10 makes a parapet",
                self.d_cw_elev, "band")
        cl.addWidget(fold)
        self.fold_cw_t = fold

        fold = L.Fold("Glass", "cw.glass")
        form = fold.form()
        chips(form, "cw_glass", (("centre", "In the middle"),
                                 ("outside", "Near the outside")),
              c["cw_glass"], "Glass")
        # its transparency, in % (his ask, 2026-10-14)
        f_seen = L.Measure(round(c["cw_glass_tr"] * 100), 0, 95, 1, " %")
        f_seen.field.setDecimals(0)
        # (IngeTrazo draws the LINES behind a see-through face over it, so
        # any transparency still shows them; 0 % = a plain face that hides
        # everything behind — his test, 2026-10-14)
        f_seen.setToolTip("How much you see through it. 0 % = opaque glass "
                          "that hides everything behind it, the lines too "
                          "(IngeTrazo shows the lines behind any see-through "
                          "glass)")
        f_seen.valueChanged.connect(self._refresh)
        form.addRow("Transparency", f_seen)
        f["cw_glass_tr"] = f_seen
        if not edition.lite():
            chips(form, "cw_frame", (("dark", "Dark grey"),
                                     ("black", "Black"),
                                     ("silver", "Silver"),
                                     ("white", "White"),
                                     ("bronze", "Bronze")),
                  c["cw_frame"], "Frame")
            chips(form, "cw_glass_c", (("blue", "Blue"), ("clear", "Clear"),
                                       ("green", "Green"), ("grey", "Grey"),
                                       ("bronze", "Bronze"),
                                       ("frosted", "Frosted")),
                  c["cw_glass_c"], "Tint")
            chips(form, "cw_band_c", (("dark", "Dark"), ("black", "Black"),
                                      ("grey", "Grey"), ("white", "White"),
                                      ("frame", "As the frame")),
                  c["cw_band_c"], "Band")
        cl.addWidget(fold)
        self.fold_cw_g = fold
        cl.addStretch(1)
        self.cw = f
        self.tabs.addTab(pg, "Curtain wall", "build")

    def _cw_values(self) -> dict:
        """The Curtain wall tab's values, as the record keeps them (a
        depth equal to the wall's thickness = 0: it follows the wall)."""
        if not self.cw:
            return {}
        t = round(self.f_t.value(), 3)
        out = {}
        for k, wdg in self.cw.items():
            if hasattr(wdg, "currentData"):
                out[k] = wdg.currentData()
            else:
                v = round(wdg.value(), 3)
                if k in ("cw_md", "cw_pd") and abs(v - t) < 1e-4:
                    v = 0.0
                if k == "cw_td" and abs(v - (t - 0.02)) < 1e-4:
                    v = 0.0
                if k == "cw_glass_tr":       # shown in %
                    v = round(wdg.value() / 100.0, 3)
                out[k] = v
        return out

    def _height(self) -> float:
        return self.f_h.value() if self.f_hmode.currentIndex() == 1 \
            else float(self.level["height"])

    def _end_pt(self, end: str) -> list[float]:
        return [self.f_ends[(end, 0)].value(), self.f_ends[(end, 1)].value()]

    def _on_ends(self, *_a) -> None:
        """Start / End typed: the Length follows."""
        import math
        L = math.dist(self._end_pt("a"), self._end_pt("b"))
        self.f_len.blockSignals(True)
        self.f_len.setValue(max(L, 0.05))
        self.f_len.blockSignals(False)
        self._refresh()

    def _on_length(self, *_a) -> None:
        """Length typed: the End moves along the wall (the Start stays)."""
        import math
        if self.f_ends:
            a, b = self._end_pt("a"), self._end_pt("b")
            L0 = math.dist(a, b)
            if L0 > 1e-9:
                k = self.f_len.value() / L0
                for i in (0, 1):
                    s = self.f_ends[("b", i)]
                    s.blockSignals(True)
                    s.setValue(a[i] + (b[i] - a[i]) * k)
                    s.blockSignals(False)
        self._refresh()

    def _refresh(self, *_a) -> None:
        import math
        kind = self.wall.get("kind", "line")
        if kind == "circle":
            L = 2 * math.pi * float(self.wall["r"])
        elif self.f_len is not None:
            L = self.f_len.value()
        else:
            L = self.length0
        h = self._height()
        own = self.f_hmode.currentIndex() == 1
        self.f_h.setEnabled(own)
        tk = self.f_top.currentData() if self.f_top is not None else "flat"
        for i, (lab, m) in enumerate(self.f_top_rows):
            on = tk == "gable" or (tk == "slope" and i < 2)
            lab.setVisible(on)
            m.setVisible(on)
        # its own top: the heights are its own (the chips: Flat gives back)
        self.f_hmode.setEnabled(tk == "flat")
        self.f_h.setEnabled(own and tk == "flat")
        _a, w = self.result_data()
        from . import walls as W
        if W.top_of(w) is not None:
            own, h = True, W.top_peak(w["top"])
        al = self.f_align.currentText()
        # (a half centimetre shown: 39.5 cm of layers is not «40 cm»)
        t_ = compat.fmt_cm(w['t'], 0 if abs(w['t'] * 100 - round(w['t'] * 100))
                           < 1e-6 else 1)
        self.head.set_summary(["{" + t_ + "}", al,
                               "{" + compat.fmt_len(L) + "} long",
                               "{" + compat.fmt_len(h) + "} high"])
        self.fold_t.set_pick(f"{t_} · {al}")
        tops = {"slope": tr("sloped"), "gable": tr("gable")}
        self.fold_h.set_pick((tr("level height") if not own
                              else compat.fmt_len(h))
                             + (" · " + tops[tk] if tk in tops else "")
                             + (" · base "
                                + compat.fmt_level(w['base'], unit=False)
                                if abs(w["base"]) > 1e-6 else ""))
        self.fold_pos.set_pick(compat.fmt_len(L))
        self.d_size.set(align=w["align"], base=w["base"])
        self.plan.set(w)
        area = L * (W.top_mean(w) - w["base"] if W.top_of(w) is not None
                    else h)
        st = getattr(self, "shape", None)
        if st is not None and st.why_kind is None and not st.rect and (
                st.changed or self.wall.get("profile")):
            # its SHAPE (F2): the exact area of its front, its height its peak
            from . import wallshape as WS
            area = WS.area_exact(st.prof)
            h = WS.peak(st.prof)
        self.stats.set([(compat.fmt_len(L), "length"),
                        (compat.fmt_len(h), "height"),
                        (t_, "thickness"),
                        (compat.fmt_area(area), "face area")])
        self._cw_refresh(w, h)

    def _on_top_kind(self, *_a) -> None:
        """Flat → Sloped / Gable on a wall with no top yet: the sizes
        start from its height — a slope 60 cm up to its end, a ridge
        1.20 m over its ends in its middle."""
        if self._top_fresh:
            h = self._height() if self.f_hmode.currentIndex() == 1 \
                else float(self.level.get("_under", self._height()))
            for m, v in ((self.f_th0, h), (self.f_th1, h + 0.6
                         if self.f_top.currentData() == "slope" else h),
                         (self.f_thp, h + 1.2)):
                m.blockSignals(True)
                m.setValue(v)
                m.blockSignals(False)
        self._refresh()

    def _cw_refresh(self, w: dict, h: float) -> None:
        """The Curtain wall tab's drawings and fold lines, live."""
        if self.cw:
            from . import curtain as CW
            c, sz = CW.clean(w), CW.sizes(w)
            data = dict(sz, t=w["t"], s=c["cw_s"], glass=c["cw_glass"],
                        band=c["cw_band"], band_h=c["cw_band_h"],
                        rows=c["cw_rows"], h=h)
            self.d_cw_plan.set(**data)
            self.d_cw_elev.set(**data)
            self.fold_cw_m.set_pick(f"{compat.fmt_len(c['cw_s'])} · "
                                    + compat.fmt_cm2(sz['mw'], sz['md']))
            self.fold_cw_p.set_pick(compat.fmt_cm2(sz['pw'], sz['pd']))
            self.fold_cw_t.set_pick(
                f"{c['cw_rows'] + 1} row" + ("s" if c["cw_rows"] else "")
                + (f" · band {compat.fmt_num(c['cw_band_h'])}"
                   if c["cw_band"] else " · no band"))
            self.fold_cw_g.set_pick(("middle" if c["cw_glass"] == "centre"
                                     else "outside")
                                    + f" · {c['cw_glass_tr'] * 100:.0f} %")

    def _delete(self) -> None:
        from PySide6.QtWidgets import QMessageBox
        if QMessageBox.question(
                self, "Delete wall?",
                f"Delete «{self.wall['name']}»? The walls it met join again "
                "without it (Ctrl+Z brings it back).",
                QMessageBox.Yes | QMessageBox.Cancel,
                QMessageBox.Cancel) == QMessageBox.Yes:
            self.action = "delete"
            self.accept()

    def result_data(self):
        w = dict(self.wall)
        w["name"] = self.f_name.text().strip() or self.wall["name"]
        w["t"] = round(self.f_t.value(), 4)
        w["align"] = self.f_align.currentData()
        if self.f_flip.isEnabled() and self.f_flip.isChecked():
            w["side"] = -int(self.wall.get("side", 1))
        w["height"] = "level" if self.f_hmode.currentIndex() == 0 \
            else round(self.f_h.value(), 4)
        w["base"] = round(self.f_base.value(), 4)
        w.pop("top", None)
        tk = self.f_top.currentData() if self.f_top is not None else "flat"
        if tk != "flat":                 # its own top: height = its peak
            from . import walls as W
            top = W.clean_top({"kind": tk, "h0": self.f_th0.value(),
                               "h1": self.f_th1.value(),
                               "hp": self.f_thp.value(),
                               "at": self.f_tat.value() / 100.0},
                              w["height"])
            if top is not None:
                w["top"] = top
                w["height"] = W.top_peak(top)
        if self.shape is not None:   # its shape (the Shape tab, F2)
            from . import wallshapetab
            if self.shape.why_kind is None and w.get("profile")                     and not self.shape.changed:
                # (untouched: the shape stays — its height its peak)
                from . import wallshape as WS
                w.pop("top", None)
                w["height"] = round(max(w["base"] + WS.peak(
                    w["profile"]), 0.05), 4)
            wallshapetab.values(self, w)
        if self.layers is not None:  # its layers (0.15.0): t = their sum
            if len(self.layers) > 1:
                w["layers"] = [dict(la) for la in self.layers]
                w["t"] = round(sum(float(la["t"]) for la in self.layers), 4)
            else:
                w.pop("layers", None)
                if w["align"] == "core_out":
                    w["align"] = "outside"
            fb = getattr(self, "frame_box", None)
            if fb is not None:            # its core: solid / a frame
                fr = fb.value()
                if fr is not None:
                    w["frame"] = fr
                else:
                    w.pop("frame", None)
            # its type (A2): kept, left — or every wall of it changed /
            # these layers saved as a new one (ui.apply_wall reads the marks)
            if self.type_id:
                w["type"] = self.type_id
                if self.type_scope == "all":
                    w["_type_all"] = True
            else:
                w.pop("type", None)
            if self.new_type:
                w["_new_type"] = dict(self.new_type)
        w.update(self._cw_values())  # a curtain wall's own (its tab)
        if self.gw:                  # a grid wall's own (its tabs)
            from . import gridwin
            w["gw"] = gridwin.values(self)
        if self.f_ends:              # Start / End (Length is kept in step)
            # a coordinate counts as changed only if it differs from the
            # model's or from what the field SHOWED (3 decimals): opening
            # and pressing OK must never move a wall by the rounding
            for end in ("a", "b"):
                w[end] = [o if abs(v - o) <= 1e-9
                          or abs(v - round(o, 3)) <= 1e-9 else round(v, 4)
                          for v, o in zip(self._end_pt(end), self.wall[end])]
        elif self.f_len is not None and \
                abs(self.f_len.value() - self.length0) > 1e-4:
            a, b = w["a"], w["b"]
            k = self.f_len.value() / max(self.length0, 1e-9)
            w["b"] = [round(a[0] + (b[0] - a[0]) * k, 4),
                      round(a[1] + (b[1] - a[1]) * k, 4)]
        return self.action, w


class CurtainDialog(QDialog):
    """«More…» of a curtain wall with none selected (his ask, 2026-10-14):
    the same «Curtain wall» tab as a wall's own window, for the NEXT ones
    drawn. ``values()`` after ``exec()`` → the curtain keys (curtain.KEYS)."""

    _curtain_tab = WallDialog._curtain_tab
    _cw_values = WallDialog._cw_values
    _cw_refresh = WallDialog._cw_refresh

    class _T:                               # the wall's thickness, fixed here
        def __init__(self, t):
            self.t = t

        def value(self):
            return self.t

    def __init__(self, opts: dict, parent=None, count: int = 0) -> None:
        from . import look as L
        super().__init__(parent)
        self.opts = dict(opts)
        self.f_t = self._T(float(opts.get("t", 0.15)))
        self.cw = None
        self.setWindowTitle("Curtain wall")
        self.setMinimumWidth(560)
        L.dress(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 12)
        lay.setSpacing(6)
        self.head = L.Header(_ic_wall, f"{count} curtain walls" if count > 1
                             else "Curtain wall", "wall")
        lay.addWidget(self.head)
        if count > 1:
            # several selected (his ask, 2026-10-14): the last edit's values;
            # OK = only what you change goes to all of them
            text = (f"Opened with the last curtain wall you edited. What you "
                    f"CHANGE here goes to all {count} selected — the rest of "
                    "each stays as it is. Depths are measured from the outer "
                    "face.")
        else:
            text = ("The details of the NEXT curtain walls you draw (a wall "
                    "drawn: double-click it — the same tab). Depths are "
                    "measured from the outer face.")
        lay.addWidget(L.hint(text))
        self.tabs = L.Tabs()
        lay.addWidget(self.tabs.bar)
        lay.addWidget(L.rule())
        self._curtain_tab(dict(self.opts, cw=True, side=1))
        lay.addWidget(self.tabs.stack, 1)
        lay.addWidget(L.rule())
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        L.ok_button(bb)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self._refresh()

    def values(self) -> dict:
        return self._cw_values()

    def _refresh(self, *_a) -> None:
        if not self.cw:
            return
        w = dict(self.opts, cw=True, side=1, **self._cw_values())
        h = 3.0
        self._cw_refresh(w, h)
        from . import curtain as CW
        c = CW.clean(w)
        self.head.set_summary([f"mullions every {compat.fmt_len(c['cw_s'])}",
                               "band " + (compat.fmt_len(c['cw_band_h'])
                                          if c["cw_band"] else "off"),
                               f"glass {c['cw_glass_tr'] * 100:.0f} %"])


def _ic_struct(t):
    def draw(p, r, _on):
        from PySide6.QtGui import QColor
        from . import look as L
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#3a2f1c"))
        p.drawRoundedRect(r, 8, 8)
        if t == "column":
            L.poly(p, [(15, 7), (25, 7), (25, 33), (15, 33)], L.GOLD, 2.2,
                   close=True)
        elif t == "beam":
            L.poly(p, [(5, 13), (35, 13), (35, 22), (5, 22)], L.GOLD, 2.2,
                   close=True)
            p.setPen(L.pen(L.GOLD, 2.0))
            p.drawLine(QPointF(9, 22), QPointF(9, 33))
            p.drawLine(QPointF(31, 22), QPointF(31, 33))
        elif t == "slab":
            L.poly(p, [(5, 17), (35, 17), (35, 24), (5, 24)], L.GOLD, 2.2,
                   close=True)
        elif t == "roof":
            L.poly(p, [(4, 28), (20, 10), (36, 28)], L.GOLD, 2.4)
            L.poly(p, [(9, 28), (9, 34), (31, 34), (31, 28)], L.GOLD, 1.8)
        else:
            L.poly(p, [(13, 6), (27, 6), (27, 22), (13, 22)], L.GOLD, 2.0,
                   close=True)
            L.poly(p, [(6, 22), (34, 22), (34, 32), (6, 32)], L.GOLD, 2.2,
                   close=True)
    return draw


def hole_text(h) -> str:
    """A slab opening in a few words: «1.20 × 2.40 m · 2.88 m²», «round
    Ø 0.80 m · 0.50 m²», «6 corners · 3.10 m²»."""
    import math
    from . import grips as G
    from . import structure as S
    pts = [tuple(p) for p in h]
    area = abs(S._area(pts))
    rnd = G.round_hole(pts)
    if rnd:
        return (f"round Ø {compat.fmt_len(rnd[2] * 2)} · "
                f"{compat.fmt_area(area)}")
    if len(pts) == 4:
        a, b = math.dist(pts[0], pts[1]), math.dist(pts[1], pts[2])
        return f"{compat.fmt_wh(a, b)} · {compat.fmt_area(area)}"
    return f"{len(pts)} corners · {compat.fmt_area(area)}"


def _pic_section(shape):
    def draw(p, r, _on):
        from . import look as L
        if shape == "round":
            p.setPen(L.pen(L.INK, 2.0))
            p.setBrush(L.colour("#8a8f9655"))
            p.drawEllipse(QPointF(30, 22), 15, 15)
            p.setBrush(Qt.NoBrush)
        elif shape == "poly":                       # its own outline
            L.poly(p, [(14, 36), (30, 8), (46, 8), (46, 36)], L.INK, 2.0,
                   fill="#8a8f9655")
        else:
            L.poly(p, [(16, 8), (44, 8), (44, 36), (16, 36)], L.INK, 2.0,
                   fill="#8a8f9655")
    return draw


def _pic_roof(kind):
    def draw(p, r, _on):
        from . import look as L
        ink, acc = L.INK, L.ACCENT
        p.setPen(L.pen(L.DIM, 1.4))
        p.drawLine(QPointF(10, 38), QPointF(50, 38))
        if kind == "gable":
            L.poly(p, [(8, 26), (30, 8), (52, 26)], acc, 2.2)
            L.poly(p, [(12, 26), (12, 38), (48, 38), (48, 26)], ink, 1.6)
        elif kind == "hip":
            L.poly(p, [(8, 26), (22, 12), (38, 12), (52, 26)], acc, 2.2)
            L.poly(p, [(12, 26), (12, 38), (48, 38), (48, 26)], ink, 1.6)
        elif kind == "flat":
            L.poly(p, [(8, 22), (52, 22), (52, 26), (8, 26)], acc, 2.0,
                   close=True)
            L.poly(p, [(12, 26), (12, 38), (48, 38), (48, 26)], ink, 1.6)
        elif kind == "shed":
            L.poly(p, [(8, 26), (52, 12)], acc, 2.2)
            L.poly(p, [(12, 24), (12, 38), (48, 38), (48, 14)], ink, 1.6)
        elif kind == "profile":                     # (R3) a sawtooth
            L.poly(p, [(8, 26), (20, 12), (20, 26), (36, 12), (36, 26),
                       (52, 12)], acc, 2.0)
            L.poly(p, [(12, 26), (12, 38), (48, 38), (48, 26)], ink, 1.6)
        elif kind == "tower":                       # (T) a spire
            L.poly(p, [(14, 26), (30, 4), (46, 26)], acc, 2.2)
            L.poly(p, [(18, 26), (18, 38), (42, 38), (42, 26)], ink, 1.6)
        else:                                       # hidden: a parapet
            L.poly(p, [(12, 14), (12, 38), (48, 38), (48, 14)], ink, 1.6)
            L.poly(p, [(14, 24), (30, 19), (46, 24)], acc, 2.0)
    return draw


def _draw_el_size(p, r, hot, d):
    """The element's section / thickness, its sizes hot."""
    from . import look as L
    t = d.get("t")
    if t == "column":
        if d.get("round"):
            p.setPen(L.pen(L.INK, 1.8))
            p.setBrush(L.colour("#8a8f9640"))
            p.drawEllipse(QPointF(70, 58), 34, 34)
            p.setBrush(Qt.NoBrush)
            L.dim(p, (36, 104), (104, 104), "Ø", hot == "w", at=(66, 118))
        else:
            L.poly(p, [(36, 24), (104, 24), (104, 92), (36, 92)], L.INK, 1.8,
                   fill="#8a8f9640")
            L.dim(p, (36, 104), (104, 104), "W", hot == "w", at=(66, 118))
            L.dim(p, (116, 24), (116, 92), "D", hot == "d", at=(121, 62))
    elif t == "beam":
        p.setPen(L.pen(L.DIM, 1.4))
        p.drawLine(QPointF(10, 26), QPointF(140, 26))
        L.poly(p, [(48, 26), (96, 26), (96, 94), (48, 94)], L.INK, 1.8,
               fill="#8a8f9640")
        L.dim(p, (48, 106), (96, 106), "W", hot == "w", at=(66, 120))
        L.dim(p, (108, 26), (108, 94), "H", hot == "h", at=(113, 64))
        L.text(p, 12, 20, "slab", L.MUTED, 7, False)
    elif t in ("slab", "roof"):
        L.poly(p, [(14, 48), (136, 48), (136, 66), (14, 66)], L.INK, 1.8,
               fill="#8a8f9640")
        L.dim(p, (124, 48), (124, 66), "t", hot == "t", at=(110, 61))
        p.setPen(L.pen(L.DIM, 1.2, dash=True))
        p.drawLine(QPointF(8, 84), QPointF(142, 84))
        L.text(p, 10, 98, tr("floor"), L.MUTED, 7, False)
        if t == "slab":
            L.dim(p, (30, 48), (30, 84), "", hot == "offset")
            L.text(p, 34, 80, "top", L.GOLD if hot == "offset" else L.BLUE)
    else:                                            # footing
        L.poly(p, [(58, 14), (82, 14), (82, 46), (58, 46)], L.INK, 1.4)
        L.poly(p, [(26, 46), (114, 46), (114, 88), (26, 88)], L.INK, 1.8,
               fill="#8a8f9640")
        L.dim(p, (26, 100), (114, 100), "W", hot == "w", at=(66, 114))
        L.dim(p, (126, 46), (126, 88), "D", hot == "d", at=(131, 70))


class _ElView(QWidget):
    """The element at a glance, live: a column's section, a beam's cut, a
    slab's / roof's outline (its openings), a footing's plan."""

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(280, 220)
        self.e = None

    def set(self, e: dict) -> None:
        self.e = e
        self.update()

    def paintEvent(self, _e) -> None:  # noqa: N802
        from PySide6.QtGui import QColor, QPainter
        from . import look as L
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(L.FIELD))
        try:
            if self.e is not None:
                self._paint(p, L)
        except Exception:  # noqa: BLE001 — a preview never breaks the window
            import traceback
            traceback.print_exc()
        finally:
            p.end()

    def _fit(self, pts):
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        rr = QRectF(self.rect()).adjusted(24, 20, -24, -20)
        k = min(rr.width() / max(x1 - x0, 1e-3), rr.height() / max(y1 - y0,
                                                                   1e-3))
        ox = rr.center().x() - (x1 - x0) * k / 2
        oy = rr.center().y() + (y1 - y0) * k / 2
        return lambda x, y: (ox + (x - x0) * k, oy - (y - y0) * k)

    @staticmethod
    def _rect_roof(p, L, S, e, q) -> None:
        """A rectangular gable / hip in plan, in the frame its 3D is built
        in (``structure._roof_faces``): the ridge where it really stands —
        a gable's off the middle with slope2 / eave2 — and its two sides
        named, «Other side» on its eave (Marec, 2026-11-02: which one is
        it?). A hip: the ridge and its four hips."""
        (cx, cy), u0, ha, v0, hb = S.rect_frame(e["corners"])
        along = ha >= hb
        gable = e["kind"] == "gable"
        if gable and e.get("ridge", "long") == "short":
            along = not along
        ux, A, B = (u0, ha, hb) if along else (v0, hb, ha)
        uy = (-ux[1], ux[0])

        def Q(x, y):
            return q(cx + ux[0] * x + uy[0] * y, cy + ux[1] * x + uy[1] * y)
        if not gable:
            r = max(A - B, 0.0)
            p.setPen(L.pen(L.ACCENT, 1.4, dash=True))
            for a, b in (((-r, 0), (r, 0)), ((-r, 0), (-A, -B)),
                         ((-r, 0), (-A, B)), ((r, 0), (A, -B)),
                         ((r, 0), (A, B))):
                p.drawLine(QPointF(*Q(*a)), QPointF(*Q(*b)))
            return
        _t1, _t2, ym = S.gable_ridge(e, B)
        p.setPen(L.pen(L.ACCENT, 1.8))
        p.drawLine(QPointF(*Q(-A, ym)), QPointF(*Q(A, ym)))
        # the other side's eave, drawn over the outline
        p.setPen(L.pen(L.ACCENT, 3.0))
        p.drawLine(QPointF(*Q(-A, B)), QPointF(*Q(A, B)))
        s1 = float(e.get("slope", 30.0))
        s2 = float(e.get("slope2", s1))
        dh = float(e.get("eave2") or 0.0)
        two = f"{tr('Other side')} · {s2:.0f}°" + (
            f" · {'+' if dh > 0 else '−'}{compat.fmt_len(abs(dh))}"
            if abs(dh) > 1e-6 else "")
        for y, s, c in (((ym - B) / 2, f"{s1:.0f}°", L.BLUE),
                        ((ym + B) / 2, two, L.ACCENT)):
            x, yy = Q(0, y)
            L.text(p, x, yy + 4, s, c, 8, True, align=Qt.AlignHCenter)

    def _paint(self, p, L) -> None:
        import math

        from . import structure as S
        e, t = self.e, self.e["type"]
        if t in ("slab", "roof"):
            outer = [tuple(c) for c in e["corners"]]
            holes = [[tuple(c) for c in h] for h in e.get("holes") or []] \
                if t == "slab" else []
            q = self._fit(outer)
            L.poly(p, [q(*c) for c in outer], L.INK, 1.8, close=True,
                   fill="#8a8f9640" if t == "slab" else "#e8742c26")
            for h in holes:
                L.poly(p, [q(*c) for c in h], L.ACCENT, 1.6, close=True,
                       fill="#1f2124")
            if t == "roof" and e.get("kind") in ("gable", "hip") \
                    and S.pitched_plan(e) != "rect":
                # an L / any plan: its hips / valleys / ridges
                p.setPen(L.pen(L.ACCENT, 1.4, dash=True))
                for a, b in S.roof_plan_lines(e):
                    p.drawLine(QPointF(*q(*a)), QPointF(*q(*b)))
            elif t == "roof" and e.get("kind") in ("gable", "hip"):
                self._rect_roof(p, L, S, e, q)
            return
        if t == "beam":
            a, b = e["a"], e["b"]
            ln = math.dist(a, b)
            hw = float(e["w"]) / 2
            from . import beamshape as BS
            if e.get("m") and ln > 1e-9 and BS.why_curve(e) is None:
                # CURVED (phase 2): along its arc, a → b left to right
                ux, uy = (b[0] - a[0]) / ln, (b[1] - a[1]) / ln
                seg = BS.centre(e)

                def loc(pt):
                    dx, dy = pt[0] - a[0], pt[1] - a[1]
                    return (dx * ux + dy * uy, ux * dy - uy * dx)
                fs = [i / 32 for i in range(33)]
                ring = [loc(seg.offset(hw).at(f)) for f in fs] + \
                    [loc(seg.offset(-hw).at(f)) for f in reversed(fs)]
                ys = [y for _x, y in ring]
                q = self._fit([(0, min(ys) - 0.3), (ln, max(ys) + 0.3)])
                L.poly(p, [q(x, y) for x, y in ring], L.INK, 1.8,
                       close=True, fill="#8a8f9640")
            else:
                q = self._fit([(0, -0.6), (ln, 0.6)])
                L.poly(p, [q(0, -hw), q(ln, -hw), q(ln, hw), q(0, hw)],
                       L.INK, 1.8, close=True, fill="#8a8f9640")
            ln = BS.length3d(e)            # (along its curve, its slope)
            L.text(p, self.width() / 2, self.height() - 10,
                   compat.fmt_len(ln),
                   L.BLUE, 9, True, align=Qt.AlignHCenter)
            return
        w = float(e.get("w", 0.3))
        d = w if t == "column" and e.get("shape") == "round" \
            else float(e.get("d", 0.3))
        q = self._fit([(-0.75, -0.75), (0.75, 0.75)] if max(w, d) < 1.5
                      else [(-w / 2 - 0.2, -d / 2 - 0.2), (w / 2 + 0.2,
                                                           d / 2 + 0.2)])
        if t == "column" and e.get("shape") == "round":
            c = q(0, 0)
            rad = abs(q(w / 2, 0)[0] - c[0])
            p.setPen(L.pen(L.INK, 1.8))
            p.setBrush(L.colour("#8a8f9640"))
            p.drawEllipse(QPointF(*c), rad, rad)
            p.setBrush(Qt.NoBrush)
            return
        ang = math.radians(float(e.get("angle", 0.0) or 0.0)) \
            if t == "column" or e.get("shape") == "poly" else 0.0
        if e.get("shape") == "poly" and len(e.get("pts") or ()) >= 3:
            # its own outline (C1), round its box's middle
            loc = S.poly_local(e)         # (its curves in fine steps)
            mx = (max(a[0] for a in loc) + min(a[0] for a in loc)) / 2
            my = (max(a[1] for a in loc) + min(a[1] for a in loc)) / 2
            corners = [(a[0] - mx, a[1] - my) for a in loc]
        else:
            corners = ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2),
                       (-w / 2, d / 2))
        pts = []
        for x, y in corners:
            pts.append(q(x * math.cos(ang) - y * math.sin(ang),
                         x * math.sin(ang) + y * math.cos(ang)))
        L.poly(p, pts, L.INK, 1.8, close=True, fill="#8a8f9640")


#: the roof's types in its chips
ROOF_KINDS = (("gable", "Gable"), ("hip", "Hip"), ("flat", "Flat"),
              ("shed", "Shed"), ("hidden", "Hidden"),
              ("butterfly", "Butterfly"), ("mansard", "Mansard"),
              ("profile", "Profile"), ("tower", "Tower"))


class ElementDialog(QDialog):
    """A structural element's own window — a column, a beam, a slab, a
    footing, a roof: its sizes (the fields its type has), what it is and
    where; delete. ``result_data()`` after ``exec()`` → (action, element)
    — action "apply" | "delete" | "hide" | "pick:<i>".

    The window of 0.10.0 (look.py, as the stair's): a Geometry tab with
    folds and drawings (+ Selection, + Material), bars for the sizes, a live
    view of the element and its numbers. The record is the old window's."""

    #: a floor slab's Layers tab (slab layers, 2026-10-23 — the wall's tab,
    #: its words: top → underneath)
    LW = dict(WallDialog.LW, **{
        "sides": ("TOP — THE FINISHED FLOOR", "UNDERNEATH"),
        "add": (("+ Finish on top",
                 "A layer on the slab: the floor finish, a mortar bed, a "
                 "screed, insulation", "Screed"),
                ("+ Finish underneath",
                 "A layer under the slab (plaster, board)", "Plaster")),
        "move": ("Move it up", "Move it down"),
        "detach": "Detach — this slab only",
        "save_tip": "These layers become one of YOUR slab types, in the "
                    "library: pick it before drawing, and edit it once for "
                    "every slab of it",
        "hint": "Top first. Its top is the finished floor (the level); the "
                "core under the finishes, and the walls stand on the core. "
                "The finishes on top are laid room by room, between the "
                "walls. Each layer's material: the Material tab.",
        "total": "Total {t} = the slab's thickness",
        "new_type": "OK saves these layers as your slab type «{n}» — in the "
                    "library, for the next slabs",
        "example": "The type's name (for example «Office floor 20»):",
        "all": "Every «{n}» slab changes with it",
        "typed": "Its layers are its type's — the library edits them for "
                 "every slab of it",
        "gate_title": "Slab type", "gate": "This slab is a «{n}». Change…",
        "only": "Only this slab", "every": "Every «{n}» slab",
        "fold": "slab.layers"})
    #: a ROOF's Layers tab (PLANO_TELHADO_CAMADAS, his OK 2026-11-02): the
    #: slab's, its words — top (the covering) → underneath (the ceiling)
    ROOF_LW = dict(LW, **{
        "sides": ("TOP — THE COVERING", "UNDERNEATH"),
        "add": (("+ Layer on top",
                 "A layer over the roof's core: battens, a membrane, "
                 "sheathing, the tiles", "Battens"),
                ("+ Layer underneath",
                 "A layer under the core: a ceiling board, a lining",
                 "Plasterboard")),
        "hint": "Top first: the covering, then what lies under it down to "
                "the ceiling. Built in layers on gable, hip, shed and "
                "butterfly roofs (a gable or a hip on a rectangle); the "
                "others solid for now. "
                "Each layer's material: the Material tab.",
        "total": "Total {t} = the roof's thickness",
        "fold": "roof.layers"})
    TYPE_KEY = "stype"

    def _layers_of(self, rec: dict) -> list:
        from . import structure as S
        return S.slab_layers(rec)

    def _t_box(self):
        return self.fields["t"]

    def _layers_refresh(self) -> None:
        if hasattr(self, "view"):            # (not while the window is made)
            self._sync()
        self._cut_refresh()
        fb = getattr(self, "frame_box", None)
        if fb is not None and fb._floor:     # its depth: the span warning
            fb.recheck()

    def _joist_span(self, fr: dict, turn: bool) -> tuple:
        """(its longest joist, their depth — the core's thickness): the
        Structure box's span warning (PLANO_PISOS_BARROTES D4)."""
        from . import structure as S
        ls = self.layers or []
        core = next((la for la in ls if la.get("role") == "core"), None)
        depth = float(core["t"]) if core is not None and len(ls) > 1 \
            else float(self.fields["t"].value())
        s = {"type": "slab", "corners": self.el["corners"],
             "holes": self.el.get("holes") or [], "frame": fr}
        return S.joist_span(s, turn), depth

    def __init__(self, el: dict, level: dict, parent=None,
                 picks=(), types=None, row=None, roofed: bool = False) -> None:
        """``picks``: «Select its row (5 columns)», «Select all … on this
        level» — a button each; it closes with action "pick:<i>".
        ``types``: YOUR slab types (a floor slab's Layers tab). ``row``: a
        column of a «Column row» (colrows.py) — {"name", "n", "closed",
        "opts"}: its «Row» part, and what is changed goes to the row.
        ``roofed``: a column under one of its level's roofs — «Stands on:
        The roof» offered (R5, 07/12/2026)."""
        import math
        from . import look as L
        from . import structure as S
        super().__init__(parent)
        self.types = {x["id"]: x for x in types or ()}
        self.layers = None
        self.el = el = copy.deepcopy(el)     # defaults filled in: its own
        self.action = "apply"
        t = el["type"]
        self.t = t
        label = S.LABEL[t]
        self.setWindowTitle(label)
        self.setMinimumWidth(820)
        L.dress(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 12)
        lay.setSpacing(6)
        self.head = L.Header(_ic_struct(t), el["name"], t, editable=True)
        self.f_name = self.head.name
        lay.addWidget(self.head)
        self.tabs = L.Tabs()
        self._axq_tabs = self.tabs
        lay.addWidget(self.tabs.bar)
        lay.addWidget(L.rule())
        self.fields: dict = {}
        self.rows: dict = {}

        pg, gl = L.page()
        self.d_size = L.Drawing(_draw_el_size, 150, 124)
        self.d_size.set(t=t, round=el.get("shape") == "round")

        def measure(form, key, label_, lo, hi, step=0.05, suffix=" m",
                    hot=None, fmax=None):
            """A bar over the usual sizes; the field takes up to ``fmax``
            (the old window's limit)."""
            w = L.Measure(float(el[key]), lo, hi, step, suffix)
            if fmax is not None:
                w.field.setMaximum(fmax)
                w.field.setValue(float(el[key]))
            self.fields[key] = w
            lab = QLabel(label_)
            form.addRow(lab, w)
            self.rows[key] = lab
            if hot:
                self.d_size.link(w, hot)
            w.valueChanged.connect(self._sync)
            return w

        if t == "column":
            fold = L.Fold("Section", "column.section")
            self.f_section = L.Chips(width=92)
            self.f_section.addItem("Rectangle", "rect", pic=_pic_section("rect"))
            self.f_section.addItem("Round", "round", pic=_pic_section("round"))
            from . import structure as S
            self._poly = S.is_poly(el)
            if self._poly:
                # its own outline (PLANO_CONTORNO_JUNTAS C1, 12/11/2026)
                self.f_section.addItem("Outline", "poly",
                                       pic=_pic_section("poly"))
                self.f_section.setCurrentIndex(2)
            else:
                self.f_section.setCurrentIndex(
                    1 if el["shape"] == "round" else 0)
            fold.box.addWidget(self.f_section)
            form = fold.form(self.d_size)
            measure(form, "w", "Width / Ø", 0.05, 2.0, hot="w", fmax=5.0)
            measure(form, "d", "Depth", 0.05, 2.0, hot="d", fmax=5.0)
            self._outline_note(fold, form, "Back to rectangle")
            gl.addWidget(fold)
            self.fold_main = fold
            fold = L.Fold("Height", "column.height")
            form = fold.form()
            self.f_hmode = L.Chips()
            self.f_hmode.addItem("To the slab above", "level")
            self.f_hmode.addItem("Its own height", "own")
            own = el.get("height", "level") != "level"
            self.f_hmode.setCurrentIndex(1 if own else 0)
            form.addRow("Height", self.f_hmode)
            self.f_h = L.metres(float(el["height"]) if own else 3.0, 0.2,
                                20.0)
            self.f_h.field.setMaximum(50.0)
            self.f_h.setValue(float(el["height"]) if own else 3.0)
            form.addRow("Its own", self.f_h)
            self.f_h.setEnabled(own)
            # STANDING ON ITS LEVEL'S ROOF (R5, 07/12/2026): offered only
            # with a roof over it (never a dead choice)
            self.f_on = None
            if roofed or el.get("on") == "roof":
                self.f_on = L.Chips()
                self.f_on.addItem("The level's floor", "floor",
                                  tip="On the floor of its level, as ever")
                self.f_on.addItem("The roof", "roof",
                                  tip="On top of its level's roof — its "
                                      "foot follows the slope, 1 mm over "
                                      "it; its own height from the roof's "
                                      "top at its centre")
                self.f_on.setCurrentIndex(1 if el.get("on") == "roof"
                                          else 0)
                form.addRow("Stands on", self.f_on)
                self.f_on.currentIndexChanged.connect(self._on_roof)
                self._on_roof()
            self.f_hmode.currentIndexChanged.connect(self._sync)
            self.f_h.valueChanged.connect(self._sync)
            self.f_section.currentIndexChanged.connect(self._sync)
            gl.addWidget(fold)
            self.fold_h = fold
            fold = L.Fold("Placement", "column.place")
            self.d_dial = L.Drawing(L.draw_dial, 150, 104)
            form = fold.form(self.d_dial)
            w = L.Measure(float(el["angle"]), -180.0, 180.0, 15.0, "°")
            w.setDecimals(1)
            self.fields["angle"] = w
            form.addRow("Angle", w)
            self.d_dial.link(w, "a")
            w.valueChanged.connect(self._sync)
            gl.addWidget(fold)
            self.fold_place = fold
            from . import edition
            from . import library as LB
            if not edition.lite():
                # its base and capital (column_orders.py, Pro — 06/11/2026)
                fold = L.Fold("Base & capital", "column.orders")
                form = fold.form()
                self._column_order_rows(form, el, LB.CATALOG["column"])
                # (none on its own outline: they exist for the rectangle
                # and the round one only — said, never a dead list)
                self.n_orders = L.hint(tr("A base and a capital go on a "
                                          "rectangular or a round column — "
                                          "back to rectangle to give it "
                                          "one."))
                form.addRow(self.n_orders)
                gl.addWidget(fold)
            if row:
                self._row_fold(gl, row)
                from . import edition
                if not edition.lite():
                    self._row_beams_fold(gl, row)
                    self._row_foots_fold(gl, row)
        elif t == "beam":
            fold = L.Fold("Size", "beam.size")
            form = fold.form(self.d_size)
            measure(form, "w", "Width", 0.05, 1.5, hot="w", fmax=3.0)
            measure(form, "h", "Height", 0.05, 2.5, hot="h", fmax=5.0)
            # (along its curve, along its slope — the shape editor, phase
            # 2, 17/11/2026: its curve, section, side in the Shape tab)
            from . import beamshape as BS
            self.l_blen = QLabel(compat.fmt_len(BS.length3d(el)))
            form.addRow("Length", self.l_blen)
            gl.addWidget(fold)
            self.fold_main = fold
            # its TOP (Badis, 2026-10-18: a lean-to's beams on 2.50 m
            # posts): under the slab above, or at a height of its own
            fold = L.Fold("Top", "beam.top")
            form = fold.form()
            self.f_zmode = L.Chips()
            self.f_zmode.addItem("Under the slab", "level",
                                 tip="Its top in the slab above, under the "
                                     "next floor (as before)")
            self.f_zmode.addItem("Its own height", "own",
                                 tip="Its top at the height you give, over "
                                     "the level's floor — a lean-to's beams "
                                     "on posts, a pergola")
            self.f_zmode.setCurrentIndex(1 if S.beam_own(el) else 0)
            form.addRow("Top", self.f_zmode)
            el.setdefault("zt", 2.50)
            measure(form, "zt", "Top at", 0.2, 6.0, fmax=50.0)
            # INCLINED (phase 2): end B's top of its own — a rafter, a
            # stringer, a lean-to's beam on posts of two heights
            el.setdefault("ztb", el["zt"])
            zb = measure(form, "ztb", "Top at end B", 0.2, 6.0, fmax=50.0)
            zb.field.setMinimum(-20.0)
            self.fields["zt"].field.setMinimum(-20.0)
            zb.setToolTip(tr("Its top at its end B — the top runs straight "
                             "from end A's to it (the same as «Top at»: "
                             "level)"))
            self.f_zmode.currentIndexChanged.connect(self._sync)
            gl.addWidget(fold)
            self.fold_top = fold
        elif t == "slab":
            fold = L.Fold("Size", "slab.size")
            form = fold.form(self.d_size)
            measure(form, "t", "Thickness", 0.02, 1.0, 0.01, hot="t",
                    fmax=3.0)
            # up to 10 m: a slab as a CEILING (a plenum over it — a
            # customer's ask, 2026-10-13); the bar over the usual -2…4
            measure(form, "offset", "Top (from the floor)", -2.0, 4.0, 0.01,
                    hot="offset")
            self.fields["offset"].field.setRange(-5.0, 10.0)
            self.fields["offset"].setValue(float(el.get("offset", 0.0)))
            gl.addWidget(fold)
            self.fold_main = fold
            auto = (el.get("auto") or {}).get("dig")
            if auto:                    # made by ArchXQ (autoslabs)
                gl.addWidget(L.hint("Automatic — it follows its "
                                    "excavation's outline. Delete it and it "
                                    "stays away (Ctrl+Z brings it back)."))
            holes = el.get("holes") or []
            n = len(holes)
            self.f_clear = None
            self.f_holes = []
            if n:
                from PySide6.QtWidgets import QCheckBox
                fold = L.Fold("Openings", "slab.openings")
                form = fold.form()
                # each one on its own row: close just that one (his ask,
                # 2026-10-15 — before, only all of them at once)
                from . import curved as CV
                for i, h in enumerate(holes):
                    cb = QCheckBox("Close it")
                    cb.toggled.connect(self._sync)
                    txt = (f"{tr('curved')} · "
                           f"{compat.fmt_area(CV.hole_area(el, i))}"
                           if CV.hole_entry(el, i) is not None
                           else hole_text(h))
                    form.addRow(f"{i + 1}  ·  {txt}", cb)
                    self.f_holes.append(cb)
                if n > 1:
                    self.f_clear = QCheckBox(f"Close all {n}")
                    self.f_clear.toggled.connect(
                        lambda on: [cb.setChecked(on) for cb in self.f_holes])
                    form.addRow("", self.f_clear)
                form.addRow(L.hint(
                    "Select the slab: each opening has grips — its corners, "
                    "sides and middle."))
                fold.set_pick(f"{n}")
                gl.addWidget(fold)
            # its CURVES (rounded corners, bent sides — F1, 13/11/2026):
            # how many, and all of them back to straight in one tick (Pro)
            from . import curved as CV
            from . import edition    # (a local name in this method)
            self.f_straight = None
            nr, na = CV.curve_count(el)
            if nr or na:
                from PySide6.QtWidgets import QCheckBox
                fold = L.Fold("Curves", "slab.curves")
                form = fold.form()
                bits = []
                if nr:
                    bits.append(f"{nr} " + (tr("rounded corners") if nr > 1
                                            else tr("rounded corner")))
                if na:
                    bits.append(f"{na} " + (tr("bent sides") if na > 1
                                            else tr("bent side")))
                form.addRow(QLabel(" · ".join(bits)))
                if not edition.lite():
                    self.f_straight = QCheckBox("Straighten all")
                    self.f_straight.setToolTip(
                        "Every arc back to a straight side, every rounded "
                        "corner back to sharp — the corners you clicked "
                        "stay where they are.")
                    self.f_straight.toggled.connect(self._sync)
                    form.addRow("", self.f_straight)
                    form.addRow(L.hint(
                        "Select the slab: the grips on each curve change it "
                        "one by one."))
                fold.set_pick(" · ".join(bits))
                gl.addWidget(fold)
        elif t == "roof":
            from PySide6.QtWidgets import QCheckBox
            fold = L.Fold("Type", "roof.type")
            # seven: four to a row, never wider than the window's column
            self.f_kind = L.Chips(width=86, wrap=4)
            for k, text in ROOF_KINDS:
                self.f_kind.addItem(text, k, pic=_pic_roof(k))
            self.f_kind.setCurrentIndex(max(0, self.f_kind.findData(
                el["kind"])))
            fold.box.addWidget(self.f_kind)
            gl.addWidget(fold)
            self.fold_kind = fold
            self._tower_fold(gl, el)
            self._profile_fold(gl, el)
            self._cover_fold(gl, el, measure)
            self._cuts_fold(gl, el, measure)
            self._chim_fold(gl, el)
            self._dorm_fold(gl, el)
            self._sol_fold(gl, el)
            self._drain_fold(gl, el, measure)
            fold = L.Fold("Slope & overhangs", "roof.size")
            form = fold.form(self.d_size)
            measure(form, "slope", "Slope", 5.0, 75.0, 5.0, "°")
            self.fields["slope"].setSingleStep(5.0)
            # a gable's OTHER side at a slope of its own (Marec, 2026-11-02):
            # the ridge moves off the middle; it follows «Slope» while the
            # two are the same
            el.setdefault("slope2", el["slope"])
            measure(form, "slope2", "Other side", 5.0, 75.0, 5.0, "°")
            self.fields["slope2"].setSingleStep(5.0)
            self.rows["slope2"].setToolTip(
                "The slope on the other side of the ridge — the same as "
                "Slope for a symmetric roof. Swap the two values to turn it "
                "round")
            self._slope_was = float(el["slope"])

            def follow(v: float) -> None:
                s2 = self.fields["slope2"]
                if abs(s2.value() - self._slope_was) < 1e-6:
                    s2.setValue(v)
                self._slope_was = float(v)
            self.fields["slope"].valueChanged.connect(follow)
            measure(form, "overhang", "Eaves overhang", 0.0, 3.0)
            el.setdefault("go", el.get("overhang", 0.5))
            measure(form, "go", "Gable ends' overhang", 0.0, 3.0)
            measure(form, "t", "Thickness", 0.02, 1.0, 0.01, hot="t")
            gl.addWidget(fold)
            self.fold_main = fold
            # HEIGHT (Badis, 2026-10-18: a lean-to lower than the house):
            # on the walls' top, or its eaves at a height of their own
            fold = L.Fold("Height", "roof.height")
            form = fold.form()
            self.f_zmode = L.Chips()
            self.f_zmode.addItem("On the walls", "walls",
                                 tip="It rests on the top of its level's "
                                     "walls (and fills the wall up to it)")
            self.f_zmode.addItem("Its own height", "own",
                                 tip="Its eaves at the height you give, over "
                                     "the level's floor — a lean-to on "
                                     "columns, a porch lower than the house. "
                                     "No wall is filled up to it")
            # ON THE BEAMS (roofbeams — his ask, 09/12/2026: a porch, a
            # veranda): their top under its eaves, followed as they change
            self.f_zmode.addItem("On the beams", "beams",
                                 tip="It rests on the top of the beams under "
                                     "its eaves — a porch, a veranda — and "
                                     "follows them when they change")
            self.f_zmode.setCurrentIndex(
                {"own": 1, "beams": 2}.get(el.get("zmode"), 0))
            form.addRow("Height", self.f_zmode)
            # …and its ends where no wall stands under them
            self.f_bend = L.Chips()
            self.f_bend.addItem("Open", "open",
                                tip="Nothing under the roof at its ends: the "
                                    "roof seen from below")
            self.f_bend.addItem("Boarded", "boarded",
                                tip="Timber boards on the end beam, up to the "
                                    "roof")
            self.f_bend.addItem("Glass", "glass",
                                tip="Glass in a thin frame on the end beam, "
                                    "up to the roof")
            self.f_bend.setCurrentIndex(
                {"boarded": 1, "glass": 2}.get(el.get("gend"), 0))
            self.rows["bend"] = QLabel("Ends")
            form.addRow(self.rows["bend"], self.f_bend)
            el.setdefault("zh", 2.50)
            measure(form, "zh", "Eaves at", 0.5, 12.0, fmax=50.0)
            self.rows["zh"].setToolTip(
                "The height of its eaves (the low edge, for a Shed) over the "
                "level's floor — where its underside meets the walls' / "
                "beams' outer line")
            # a gable's OTHER eave higher / lower (Marec, 2026-11-02: a
            # French house's section, its eaves 0.45 apart) — the ridge
            # moves off the middle, the slopes stay
            el.setdefault("eave2", 0.0)
            measure(form, "eave2", "Other side's eave", -3.0, 3.0)
            self.rows["eave2"].setToolTip(
                "How much higher (+) or lower (−) the eave on the other side "
                "of the ridge is — 0: both eaves at the same height. The "
                "wall under the higher one is filled up to the roof")
            self.zh_note = L.hint("")
            form.addRow("", self.zh_note)
            self.f_zmode.currentIndexChanged.connect(self._sync)
            self.f_bend.currentIndexChanged.connect(self._sync)
            gl.addWidget(fold)
            self.fold_height = fold
            fold = L.Fold("Ridge & fall", "roof.ridge")
            form = fold.form()
            self.f_ridge = L.Chips()
            self.f_ridge.addItem("Along the long side", "long")
            self.f_ridge.addItem("Along the short side", "short")
            self.f_ridge.setCurrentIndex(0 if el["ridge"] == "long" else 1)
            self.rows["ridge"] = QLabel("Ridge")
            form.addRow(self.rows["ridge"], self.f_ridge)
            # an L (roof_l.py — Badis's permit, 2026-10-16): which wing
            # keeps its gable at the corner; the other runs into it
            from . import roof_l
            self._is_l = roof_l.is_l(el["corners"])
            self.f_main = L.Chips()
            self.f_main.addItem("The long one", "long",
                                tip="The longer wing keeps its gable at the "
                                    "corner; the other one runs into it")
            self.f_main.addItem("The other one", "other",
                                tip="The shorter wing keeps its gable at the "
                                    "corner")
            self.f_main.setCurrentIndex(1 if el.get("main") == "other" else 0)
            self.rows["main"] = QLabel("Main wing")
            form.addRow(self.rows["main"], self.f_main)
            from . import roof_any
            if self._is_l or (len(el["corners"]) >= 3 and not
                              roof_any.is_rect(el["corners"])):
                # an L / any plan: hip or gable (or flat)
                for i in range(self.f_kind.count()):
                    if self.f_kind.itemData(i) in ("shed", "hidden"):
                        self.f_kind.setItemEnabled(i, False)
            self.f_fall = L.Chips()
            self.f_fall.addItem("This side", "right")
            self.f_fall.addItem("The other side", "left")
            self.f_fall.setCurrentIndex(1 if el.get("fall") == "left" else 0)
            self.rows["fall"] = QLabel("Falls to")
            form.addRow(self.rows["fall"], self.f_fall)
            self.f_slopes = L.Chips(width=60)
            self.f_slopes.addItem("Two", 2)
            self.f_slopes.addItem("One", 1)
            self.f_slopes.setCurrentIndex(1 if el.get("slopes") == 1 else 0)
            self.rows["slopes"] = QLabel("Slopes")
            form.addRow(self.rows["slopes"], self.f_slopes)
            gl.addWidget(fold)
            self.fold_ridge = fold
            fold = L.Fold("Parapet & gutter", "roof.hidden")
            form = fold.form()
            el.setdefault("gutter", 0.30)
            measure(form, "gutter", "Gutter", 0.10, 1.0)
            self.f_pauto = QCheckBox("Auto — just hides the roof")
            self.f_pauto.setChecked(bool(el.get("pauto", True)))
            self.rows["pauto"] = QLabel("")
            form.addRow(self.rows["pauto"], self.f_pauto)
            if el["kind"] == "hidden" and el.get("pauto", True):
                el["parapet"] = S.hidden_height(el)  # what it is now
            measure(form, "parapet", "Parapet", 0.0, 3.0)
            gl.addWidget(fold)
            self.fold_hidden = fold
            for c in (self.f_kind, self.f_ridge, self.f_fall, self.f_slopes,
                      self.f_main):
                c.currentIndexChanged.connect(self._sync)
            self.f_pauto.toggled.connect(self._sync)
        else:                                     # footing
            fold = L.Fold("Size", "footing.size")
            form = fold.form(self.d_size)
            from . import structure as S
            self._poly = S.is_poly(el)
            measure(form, "w", "Width", 0.1, 5.0, hot="w", fmax=10.0)
            measure(form, "d", "Depth", 0.05, 3.0, hot="d", fmax=5.0)
            self._outline_note(fold, form, "Back to square")
            if row:            # one of a «Footing row»: no wall, no column
                kind = (tr("Pad (along «{r}»)", r=row.get("name", ""))
                        if el.get("kind") == "pad" else
                        tr("Strip (along «{r}»)", r=row.get("name", "")))
            else:
                kind = ("Pad (under a column)" if el.get("kind") == "pad"
                        else "Strip (under a wall)")
            form.addRow("Kind", QLabel(kind))
            gl.addWidget(fold)
            self.fold_main = fold
            if row:            # one of a «Footing row» (colrows, PLANO D)
                self._row_fold(gl, row)
        gl.addWidget(L.hint(tr("Level: {name}", name=level['name'])))
        gl.addStretch(1)
        self.tabs.addTab(pg, "Geometry", "geometry")
        if t == "column" or (t == "footing" and el.get("kind") == "pad"):
            # its section's SHAPE (the shape editor, phase 1, 17/11/2026):
            # rounded corners, chamfers, notches, bent sides
            from . import sectionshapetab
            sectionshapetab.add_tab(self, el, row)
            self.tabs.currentChanged.connect(self._shape_tab_shown)
        elif t == "beam":
            # its SHAPE (the shape editor, phase 2, 17/11/2026): section,
            # seen from the side, its curve in plan
            from . import beamshapetab
            beamshapetab.add_tab(self, el, row)
        elif t == "roof":
            # a PROFILE roof's section (R3 lot 2, 06/12/2026): its Shape
            # tab — shown while the roof is one
            from . import roofprofiletab
            roofprofiletab.add_tab(self, el)
        if t == "slab" and not el.get("ceiling") and not el.get("block"):
            # its LAYERS (slab layers, 2026-10-23): the wall's tab
            self._layers_tab(el)
            self.fields["t"].valueChanged.connect(self._t_to_core)
        elif t == "roof" and el.get("kind") not in ("flat", "hidden"):
            # its LAYERS (PLANO_TELHADO_CAMADAS, his OK 2026-11-02): the
            # slab's tab, its own words — no roof types yet
            self.LW = self.ROOF_LW
            self.TYPE_KEY = "rtype"
            self._no_types = True
            self._layers_tab(el)
            self.fields["t"].valueChanged.connect(self._t_to_core)

        if picks:          # select the others, then change them all at once
            pg, sl = L.page()
            fold = L.Fold("Select others", f"{t}.picks")
            for i, text in enumerate(picks):
                b = QPushButton(text)
                b.setObjectName("axqChip")
                b.setToolTip("Closes this window with them selected: the "
                             "options bar and the library change them all "
                             "(one Ctrl+Z)")
                b.clicked.connect(lambda _c=False, i=i: self._pick(i))
                fold.box.addWidget(b)
            sl.addWidget(fold)
            sl.addStretch(1)
            self.tabs.addTab(pg, "Selection", "position")
        self._own = self.tabs.count()

        # ---- the pages + the view beside them ------------------------------------
        body = QHBoxLayout()
        body.setSpacing(14)
        body.addWidget(self.tabs.stack, 5)
        card = L.Card("Plan" if t in ("slab", "roof") else
                      "Section" if t in ("column", "beam") else "Plan")
        self.view = _ElView()
        card.box.addWidget(self.view, 1)
        self.stats = L.Stats(4)
        card.box.addWidget(self.stats)
        self.side = card
        body.addWidget(card, 4)
        lay.addLayout(body, 1)
        self.tabs.currentChanged.connect(
            lambda i: self.side.setVisible(i < self._own))
        self._cut_side(card, self.view)

        # ---- the buttons ---------------------------------------------------------
        lay.addWidget(L.rule())
        acts = QHBoxLayout()
        acts.addWidget(hide_button(self))
        b_del = QPushButton(tr(f"Delete {label.lower()}"))
        b_del.setObjectName("axqDanger")
        b_del.clicked.connect(self._delete)
        acts.addWidget(b_del)
        acts.addStretch(1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        ok_apply(self, bb)
        L.ok_button(bb)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        acts.addWidget(bb)
        lay.addLayout(acts)
        self._sync()

    def _row_fold(self, gl, row: dict) -> None:
        """A column of a «Column row» (PLANO_LINHA_COLUNAS B, 07/11/2026):
        how many / how far apart, its ends — and the note that this window
        changes EVERY column of the row."""
        from PySide6.QtWidgets import QSpinBox
        from . import look as L
        o = row.get("opts") or {}
        foots = row.get("what") == "footings"
        fold = L.Fold(tr("Row"), "footing.row" if foots else "column.row")
        form = fold.form()
        if foots:
            note = QLabel(tr("One of «{r}» ({n} footings): what you change "
                             "here goes to every footing of it (one "
                             "Ctrl+Z).", r=row.get("name", ""),
                             n=row.get("n", 0)))
        else:
            note = QLabel(tr("One of «{r}» ({n} columns): what you change "
                             "here goes to every column of it (one Ctrl+Z).",
                             r=row.get("name", ""), n=row.get("n", 0)))
        note.setWordWrap(True)
        form.addRow(note)
        self.f_rftype = None
        if foots:
            # what it has: pads, a strip, both (PLANO D)
            self.f_rftype = L.Chips()
            for val, text in (("pads", "Pads"), ("strip", "Strip"),
                              ("both", "Pads + strip")):
                self.f_rftype.addItem(tr(text), val)
            self.f_rftype.setCurrentIndex(max(0, self.f_rftype.findData(
                (o.get("foots") or {}).get("type", "pads"))))
            form.addRow(tr("Footings"), self.f_rftype)
        self.f_rby = L.Chips()
        self.f_rby.addItem(tr("By count"), "count",
                           tip=tr("So many on each stretch, its two ends "
                                  "counted"))
        self.f_rby.addItem(tr("By spacing"), "spacing",
                           tip=tr("At most that far apart, in equal bays "
                                  "on each stretch"))
        self.f_rby.setCurrentIndex(1 if o.get("by") == "spacing" else 0)
        form.addRow(tr("Pads") if foots else tr("Columns"), self.f_rby)
        self.f_rcount = QSpinBox()
        self.f_rcount.setRange(1, 200)
        self.f_rcount.setValue(int(o.get("count", 4)))
        self.r_count = QLabel(tr("Count (each stretch)"))
        form.addRow(self.r_count, self.f_rcount)
        self.f_rspace = L.metres(float(o.get("spacing", 5.0)), 0.2, 20.0)
        self.f_rspace.field.setMaximum(100.0)
        self.f_rspace.setValue(float(o.get("spacing", 5.0)))
        self.r_space = QLabel(tr("Every"))
        form.addRow(self.r_space, self.f_rspace)
        self.f_rends = L.Chips()
        for val, text in (("both", "First + last"), ("first", "First only"),
                          ("last", "Last only"), ("none", "Between only")):
            self.f_rends.addItem(tr(text), val)
        self.f_rends.setCurrentIndex(max(0, self.f_rends.findData(
            o.get("ends", "both"))))
        # how it stands on its line (his ask, 08/11/2026)
        self.f_ralign = L.Chips()
        for val, text, tip in (
                ("inside", "Inside", "Its faces flush with the line, on the "
                 "inside (in an excavation: against its sides)"),
                ("centre", "Centre", "Centred on the line"),
                ("outside", "Outside", "Its faces flush with the line, on "
                 "the outside")):
            self.f_ralign.addItem(tr(text), val, tip=tr(tip))
        self.f_ralign.setCurrentIndex(max(0, self.f_ralign.findData(
            row.get("align_now", "centre"))))
        form.addRow(tr("On the line"), self.f_ralign)
        if row.get("closed"):
            self.f_rends.setEnabled(False)
            self.f_rends.setToolTip(tr("A closed row has no ends"))
        form.addRow(tr("Ends"), self.f_rends)

        def by(_i=0) -> None:
            sp = self.f_rby.currentData() == "spacing"
            for w in (self.f_rcount, self.r_count):
                w.setVisible(not sp)
            for w in (self.f_rspace, self.r_space):
                w.setVisible(sp)
        self.f_rby.currentIndexChanged.connect(by)
        by()
        gl.addWidget(fold)

    def _row_beams_fold(self, gl, row: dict) -> None:
        """The row's BEAMS (PLANO_LINHA_COLUNAS C, his OK 08/11/2026): on
        top, at the foot (a grade beam), in the middle — each on / off, its
        width (the columns' own across the row, until you change it) and
        its height. One per stretch, along the columns' centres."""
        from PySide6.QtWidgets import QCheckBox
        from . import look as L
        b = (row.get("opts") or {}).get("beams") or {}
        auto = float(row.get("bw_auto", 0.20))
        fold = L.Fold(tr("Beams"), "column.row.beams")
        form = fold.form()
        note = QLabel(tr("Along the row, one on each stretch, from column to "
                         "column — they follow the row."))
        note.setWordWrap(True)
        form.addRow(note)
        self.f_rbeams = {}
        for part, text, tip, h0 in (
                ("top", "Top", "Under the slab above, as every beam", 0.50),
                ("mid", "Middle", "Centred in the free space, between the "
                 "floor and the top beam",
                 0.30),
                ("foot", "Foot", "A grade beam: its top where the columns "
                 "start, under the floor (an excavation's floor too)",
                 0.40)):
            p = b.get(part) or {}
            on = QCheckBox(tr(text))
            on.setToolTip(tr(tip))
            on.setChecked(bool(p.get("on")))
            w = L.metres(float(p.get("w") or auto), 0.05, 3.0)
            w.setValue(float(p.get("w") or auto))
            h = L.metres(float(p.get("h") or h0), 0.05, 5.0)
            h.setValue(float(p.get("h") or h0))
            form.addRow(on)
            lw, lh = QLabel(tr("Width")), QLabel(tr("Height"))
            form.addRow(lw, w)
            form.addRow(lh, h)

            def show(_s=0, _on=on, _ws=(w, h, lw, lh)) -> None:
                for x in _ws:
                    x.setVisible(_on.isChecked())
            on.toggled.connect(show)
            show()
            self.f_rbeams[part] = (on, w, h, auto)
        gl.addWidget(fold)

    def _row_foots_fold(self, gl, row: dict) -> None:
        """The row's FOOTINGS (PLANO_LINHA_COLUNAS D, his OK 07/11/2026):
        none, pads (one under each column), a strip along the row, or both
        — their sizes. Under the grade beam when the row has one."""
        from . import look as L
        f = (row.get("opts") or {}).get("foots") or {}
        fold = L.Fold(tr("Footings"), "column.row.footings")
        form = fold.form()
        note = QLabel(tr("Under the row's columns — they follow the row (with "
                         "a grade beam: under it)."))
        note.setWordWrap(True)
        form.addRow(note)
        self.f_rfoots = L.Chips()
        for val, text in (("none", "None"), ("pads", "Pads"),
                          ("strip", "Strip"), ("both", "Pads + strip")):
            self.f_rfoots.addItem(tr(text), val)
        self.f_rfoots.setCurrentIndex(max(0, self.f_rfoots.findData(
            f.get("type", "none"))))
        form.addRow(tr("Footings"), self.f_rfoots)
        self.f_rfpw = L.metres(float(f.get("pw") or 1.20), 0.2, 10.0)
        self.f_rfpw.setValue(float(f.get("pw") or 1.20))
        self.f_rfpw.setToolTip(tr("A pad's side (never less than its column "
                                  "+ 0.20)"))
        self.f_rfsw = L.metres(float(f.get("sw") or 0.60), 0.2, 5.0)
        self.f_rfsw.setValue(float(f.get("sw") or 0.60))
        self.f_rfd = L.metres(float(f.get("d") or 0.50), 0.1, 5.0)
        self.f_rfd.setValue(float(f.get("d") or 0.50))
        # with a strip, the pads' own depth — deeper (his OK, 07/11/2026)
        self.f_rfpd = L.metres(float(f.get("pd") or 0.80), 0.1, 5.0)
        self.f_rfpd.setValue(float(f.get("pd") or 0.80))
        self.f_rfpd.setToolTip(tr("The pads go deeper than the strip — they "
                                  "carry the load"))
        lp, ls, ld = QLabel(tr("Pad")), QLabel(tr("Strip")), \
            QLabel(tr("Depth"))
        lpd = QLabel(tr("Pad depth"))
        form.addRow(lp, self.f_rfpw)
        form.addRow(ls, self.f_rfsw)
        form.addRow(ld, self.f_rfd)
        form.addRow(lpd, self.f_rfpd)

        def show(_i=0) -> None:
            t = self.f_rfoots.currentData()
            for x in (lp, self.f_rfpw):
                x.setVisible(t in ("pads", "both"))
            for x in (ls, self.f_rfsw):
                x.setVisible(t in ("strip", "both"))
            for x in (ld, self.f_rfd):
                x.setVisible(t != "none")
            for x in (lpd, self.f_rfpd):
                x.setVisible(t == "both")
            ld.setText(tr("Strip depth") if t == "both" else tr("Depth"))
        self.f_rfoots.currentIndexChanged.connect(show)
        show()
        gl.addWidget(fold)

    def _column_order_rows(self, form, el: dict, shelf) -> None:
        """A column's base and capital: a list each, as in the library."""
        for key, attr in (("cbase", "f_cbase"), ("ccap", "f_ccap")):
            part = next(p for p in shelf.parts if p.key == key)
            w = QComboBox()
            for val, text in part.choices:
                w.addItem(tr(text), val)
            w.setCurrentIndex(max(0, w.findData(el.get(key, "none"))))
            w.currentIndexChanged.connect(self._sync)
            setattr(self, attr, w)
            form.addRow(tr(part.label), w)

    # -- live ------------------------------------------------------------------------
    def _on_roof(self, *_a) -> None:
        """«Stands on: The roof» (R5): its height is its own, from the roof
        — «To the slab above» means nothing there (shown, not offered)."""
        f_on = getattr(self, "f_on", None)
        if f_on is None:
            return
        roof = f_on.currentData() == "roof"
        if roof and self.f_hmode.currentIndex() == 0:
            self.f_hmode.setCurrentIndex(1)
        self.f_hmode.setEnabled(not roof)
        self._sync()

    def _sync(self, *_a) -> None:
        import math
        from . import structure as S
        if not hasattr(self, "view"):        # (while the window is made)
            return
        st = getattr(self, "sshape", None)
        if st is not None and self._shape_held() and not st._busy \
                and self.t == "column" \
                and self.f_section.currentData() != "poly":
            self._shape_bake()             # (Rectangle / Round chosen again)
        e = self._record()
        t = e["type"]
        self.view.set(e)
        if t == "column":
            rnd = e["shape"] == "round"
            self.d_size.set(round=rnd)
            self.fields["d"].setVisible(not rnd)
            self.rows["d"].setVisible(not rnd)
            self.f_h.setEnabled(e["height"] != "level")
            metric = compat.doc_length_unit() == "m"
            h = "to the slab" if e["height"] == "level" \
                else compat.fmt_len(e['height'])
            if metric:
                sec = (f"Ø {e['w']:.2f}" if rnd
                       else f"{e['w']:.2f} × {e['d']:.2f}")
                sec_m = sec + " m"
            else:                       # feet / inches: the marks say it
                sec = sec_m = (f"Ø {compat.fmt_len(e['w'])}" if rnd
                               else compat.fmt_wh(e['w'], e['d']))
            self.head.set_summary(["{" + sec_m + "}", h,
                                   f"{e['angle'] % 360:.0f}°"])
            self.fold_main.set_pick(sec)
            self.fold_h.set_pick(h)
            self.fold_place.set_pick(f"{e['angle'] % 360:.0f}°")
            self.d_dial.set(a=e["angle"])
            area = math.pi * e["w"] ** 2 / 4 if rnd else e["w"] * e["d"]
            poly = S.is_poly(e)
            if poly:                      # its own outline: its true area
                area = S.poly_area(e)     # (exact: its arcs too)
            from . import sectionlib as SL
            if SL.hollow(e) > 0:          # a tube: less its inside (ph. 4)
                area = SL.section_area(
                    e, area, S.poly_local(e) if poly else None)
            self._outline_sync(poly, e)
            if hasattr(self, "f_cbase"):  # (no base / capital on an outline)
                self.f_cbase.setEnabled(not poly)
                self.f_ccap.setEnabled(not poly)
                self.n_orders.setVisible(poly)
            self.stats.set([(sec_m, "section"),
                            (compat.fmt_area(area, 3), "area"),
                            (h, "height")])
        elif t == "beam":
            from . import beamshape as BS   # along its curve / its slope
            ln = BS.length3d(e)
            bt = getattr(self, "bshape", None)
            if bt is not None and hasattr(bt, "status"):
                bt.show(e)
            self.l_blen.setText(compat.fmt_len(ln) + (
                f"  ({BS.slope_deg(e):+.1f}°)" if BS.is_sloped(e) else ""))
            self.head.set_summary(["{" + compat.fmt_wh(e['w'], e['h']) + "}",
                                   "{" + compat.fmt_len(ln) + "} long"])
            self.fold_main.set_pick(
                f"{e['w']:.2f} × {e['h']:.2f}"
                if compat.doc_length_unit() == "m"
                else compat.fmt_wh(e['w'], e['h']))
            self.stats.set([(compat.fmt_len(e['w']), "width"),
                            (compat.fmt_len(e['h']), "height"),
                            (compat.fmt_len(ln), "length"),
                            (compat.fmt_volume(
                                BS.volume(e) if BS.why_shape(e) is None
                                else e['w'] * e['h'] * ln, 2,
                                group=False), "concrete")])
            own = e.get("zmode") == "own"
            self.fields["zt"].setEnabled(own)
            self.fields["ztb"].setEnabled(own)
            self.fold_top.set_pick(
                (compat.fmt_len(e["zt"]) + (" → " + compat.fmt_len(e["ztb"])
                                            if BS.is_sloped(e) else ""))
                if own else "Under the slab")
        elif t == "slab":
            from . import curved          # exact with arcs (F1, 13/11)
            area = curved.slab_area(e) - curved.holes_area(e)
            n = len(e.get("holes") or [])
            self.head.set_summary(["{" + compat.fmt_area(area) + "}",
                                   f"{compat.fmt_cm(e['t'], 0)} thick",
                                   f"{n} opening" + ("" if n == 1 else "s")])
            self.fold_main.set_pick(compat.fmt_cm(e['t'], 0))
            core = (compat.fmt_volume(area * S.slab_core_t(e), 2,
                                      group=False), "concrete")
            if S.slab_frame(e) is not None:  # its joists (4b): not concrete
                try:
                    core = (f"{S.slab_count(e).get('joists', 0)}", "joists")
                except Exception:  # noqa: BLE001 — the volume then
                    pass
            self.stats.set([(compat.fmt_area(area), "area"),
                            (compat.fmt_len(e['t']), "thickness"),
                            core, (f"{n}", "openings")])
        elif t == "roof":
            k = e["kind"]
            self.fold_kind.set_pick(self.f_kind.currentText())
            self._tower_sync(e)
            self._profile_sync(e)
            self._cover_sync(e)
            self._cuts_sync(e)
            self._chim_sync(e)
            self._dorm_sync(e)
            self._sol_sync(e)
            self._drain_sync(e)
            sloped = k in ("gable", "hip", "shed", "tower")
            is_l = getattr(self, "_is_l", False)
            from . import roof_any
            rect_gable = k == "gable" and roof_any.is_rect(e["corners"])
            for key, on in (("slope", sloped or k == "hidden"),
                            ("slope2", rect_gable),
                            ("eave2", rect_gable),
                            ("overhang", k != "hidden"),
                            ("go", k in ("gable", "profile")),
                            ("ridge", k == "gable" and not is_l),
                            ("main", k == "gable" and is_l),
                            ("fall", k in ("shed", "hidden")),
                            ("slopes", k == "hidden")):
                (self.fields.get(key) or getattr(self, f"f_{key}")
                 ).setVisible(on)
                self.rows[key].setVisible(on)
            self.fold_ridge.setVisible(k in ("gable", "shed", "hidden"))
            self.fold_hidden.setVisible(k in ("flat", "hidden"))
            own = self.f_zmode.currentData() == "own"
            on_beams = self.f_zmode.currentData() == "beams"
            self.fields["zh"].setEnabled(own)
            self.fold_height.set_pick(compat.fmt_len(e["zh"]) if own
                                      else tr("On the beams") if on_beams
                                      else "On the walls")
            # (its ends on beams: a gable's, a shed's, a butterfly's — a
            # glass roof has its own «End walls»)
            ends = on_beams and k in ("gable", "shed", "butterfly") \
                and self.f_cover.currentData() != "glass"
            self.f_bend.setVisible(ends)
            self.rows["bend"].setVisible(ends)
            dh = float(e.get("eave2") or 0.0) if rect_gable else 0.0
            if own:
                note = self._roof_heights(e)
            elif on_beams:
                note = tr("Its eaves on the top of the beams under them — "
                          "{h} over the floor.",
                          h=compat.fmt_len(float(self.el.get(
                              "zb", e.get("zh", 2.5))))) \
                    if self.el.get("zmode") == "beams" else \
                    tr("Its eaves on the top of the beams under them.")
            elif abs(dh) > 1e-6:          # a lifted eave (eave2)
                note = tr("Its eaves at the top of the level's walls — the "
                          "other side's {d} higher." if dh > 0 else
                          "Its eaves at the top of the level's walls — the "
                          "first side's {d} higher.",
                          d=compat.fmt_len(abs(dh)))
            else:
                note = "Its eaves at the top of the level's walls."
            self.zh_note.setText(note)
            hid = k == "hidden"
            for key in ("gutter",):
                self.fields[key].setVisible(hid)
                self.rows[key].setVisible(hid)
            self.f_pauto.setVisible(hid)
            self.fields["parapet"].setEnabled(
                not (hid and self.f_pauto.isChecked()))
            area = abs(S._area(e["corners"]))
            two = e.get("slope2") is not None \
                and abs(e["slope2"] - e["slope"]) > 1e-6
            deg = f"{e['slope']:.0f}°" + (f" / {e['slope2']:.0f}°" if two
                                          else "")
            if k == "profile":                 # (R3) its slopes' pitches
                from . import roofprofile as RPF
                angs = [a for a in RPF.angles(e) if a > 0.5] or [0.0]
                lo, hi = min(angs), max(angs)
                deg = f"{lo:.0f}°" + (f"–{hi:.0f}°" if hi - lo > 0.5
                                      else "")
                sloped = True
            self.head.set_summary([self.f_kind.currentText(),
                                   "{" + deg + "}"
                                   if sloped else "", compat.fmt_area(area)])
            self.fold_main.set_pick(f"{deg} · "
                                    f"{compat.fmt_len(e['overhang'])}")
            self.stats.set([(compat.fmt_area(area), "covers (no eaves)"),
                            (deg, "slope"),
                            (compat.fmt_len(e['overhang']), "eaves")])
        else:
            self.head.set_summary(["{" + compat.fmt_wh(e['w'], e['d']) + "}",
                                   "pad" if e.get("kind") == "pad"
                                   else "strip"])
            self.fold_main.set_pick(
                f"{e['w']:.2f} × {e['d']:.2f}"
                if compat.doc_length_unit() == "m"
                else compat.fmt_wh(e['w'], e['d']))
            self.stats.set([(compat.fmt_len(e['w']), "width"),
                            (compat.fmt_len(e['d']), "depth")])
            self._outline_sync(S.is_poly(e), e)

    # -- its own outline (PLANO_CONTORNO_JUNTAS C1, 12/11/2026) -----------------------
    def _outline_note(self, fold, form, back: str) -> None:
        """A column / a pad with its own outline: its width and depth read
        only (the box round it), a word on how to change it (its corner
        grips) and the way back to the rectangle / the square."""
        from . import look as L
        self.n_outline = self.b_rect = None
        if not getattr(self, "_poly", False):
            return
        from . import edition        # (D2: the grips are the Pro's)
        self.n_outline = L.hint(
            tr("Its outline fits where the walls meet. Width and depth: the "
               "box round it.") if edition.lite() else
            tr("Its own outline — drag its corners and sides in the 3D view. "
               "Width and depth: the box round it."))
        form.addRow(self.n_outline)
        self.b_rect = QPushButton(tr(back))
        self.b_rect.setObjectName("axqChip")
        self.b_rect.setToolTip(tr("The box round its outline, where it is "
                                  "(OK keeps it; Ctrl+Z undoes it)"))
        self.b_rect.clicked.connect(self._outline_back)
        form.addRow(self.b_rect)

    def _outline_back(self) -> None:
        if self.el["type"] == "column":
            self.f_section.setCurrentIndex(0)      # (its _sync follows)
            return
        from . import structure as S
        if self._shape_held():                     # (what the tab made first)
            self._shape_bake()
        self._to_rect = True
        self.fields["w"].setValue(S.poly_to_rect(self.el)["w"])
        self._sync()

    def _outline_sync(self, poly: bool, e: dict | None = None) -> None:
        held = self._shape_held()
        col = self.el["type"] == "column"
        if not getattr(self, "_poly", False) and not held:
            self.fields["w"].setEnabled(True)      # (its sizes its own)
            if col:
                self.fields["d"].setEnabled(True)
            return
        self.fields["w"].setEnabled(not (poly or held))
        if col:
            self.fields["d"].setEnabled(not (poly or held))
        if held and e is not None:      # the Shape tab's: its box, read only
            for k in ("w", "d") if col else ("w",):
                f = self.fields[k]
                f.blockSignals(True)
                f.setValue(float(e[k]))
                f.blockSignals(False)
        if getattr(self, "n_outline", None) is not None:
            self.n_outline.setVisible(poly)
            self.b_rect.setVisible(poly)

    # -- the Shape tab (sectionshapetab.py, the shape editor 17/11/2026) ----------------
    def _shape_held(self) -> bool:
        """The Shape tab holds a shape made there (it rules the section)."""
        st = getattr(self, "sshape", None)
        return st is not None and st.changed and st.editable

    def _shape_edited(self, st) -> None:
        """A shape made in the tab: the section chip says «Outline» while
        the tab holds it; its sizes show its box; the view follows."""
        if self.t == "column":
            i = self.f_section.findData("poly")
            if i < 0:
                self.f_section.addItem("Outline", "poly",
                                       pic=_pic_section("poly"))
                i = self.f_section.count() - 1
            self.f_section.blockSignals(True)
            self.f_section.setCurrentIndex(i)
            self.f_section.blockSignals(False)
        self._sync()

    def _shape_tab_shown(self, i: int) -> None:
        st = getattr(self, "sshape", None)
        if st is not None and i == getattr(self, "sshape_tab", -1):
            st.follow(self._record())

    def _shape_bake(self) -> None:
        """The window's own section chosen again while the tab holds a
        shape: what it made becomes the starting point — as if it had been
        there when the window opened —, then the chosen section's rule
        (its box, where it was)."""
        from . import structure as S
        st = self.sshape
        e = self._record()                         # (with what it made)
        el = {k: v for k, v in self.el.items() if k not in ("pts", "curves")}
        for k in ("x", "y", "anchor", "shape", "w", "d", "pts", "curves"):
            if k in e:
                el[k] = e[k]
        if el.get("type") == "footing" and e.get("shape") != "poly":
            el.pop("shape", None)
        self.el = el
        self._poly = S.is_poly(el)
        st.changed = False
        st.follow(el)

    # ── a roof's COVERING: solid or glass (R2, 05/12/2026) ───────────────
    def _cover_fold(self, gl, el: dict, measure) -> None:
        """«Covering»: Solid / Glass — with glass, its grid (or the pattern
        put in by Tools ▸ Patterns), bars, colours, opaque panels and end
        walls (roofglass.py)."""
        from PySide6.QtWidgets import QComboBox, QPushButton
        from . import curtain as CW
        from . import look as L
        from . import roofglass as RG
        fold = L.Fold("Covering", "roof.cover")
        form = fold.form()
        self.f_cover = L.Chips()
        self.f_cover.addItem("Solid", "solid",
                             tip="The roof's slab — tiles, sheets, concrete "
                                 "(its layers, its rafters)")
        self.f_cover.addItem("Glass", "glass",
                             tip="A frame of glazing bars with glass between "
                                 "on every slope — a skylight roof, a "
                                 "greenhouse, an atrium")
        # METAL SHEETS (R3 lot 4, 06/12/2026 — roofmetal.py): every slope;
        # «Mixed» only while some slopes are (a right-click made them)
        self.f_cover.addItem("Metal sheet", "metal",
                             tip="Corrugated metal sheets on every slope — "
                                 "a right-click on a slope: that one only")
        self.f_cover.addItem("Mixed", "mixed",
                             tip="Some slopes metal sheets, the others "
                                 "solid — a right-click on a slope changes "
                                 "it")
        self.f_cover.setCurrentIndex(max(0, self.f_cover.findData(
            "mixed" if el.get("mslopes") and el.get("cover") != "glass"
            else el.get("cover") or "solid")))
        form.addRow("Covering", self.f_cover)
        self.f_mribs = L.Chips()
        self.f_mribs.addItem("Texture", False,
                             tip="Their look only: light, any size of roof")
        self.f_mribs.addItem("Corrugated", "corrugated",
                             tip="The sheets' ribs built: 76 mm waves, "
                                 "18 mm deep — for a close-up")
        self.f_mribs.addItem("Trapezoidal", "trapezoid",
                             tip="The sheets' ribs built: a 40 mm rib every "
                                 "250 mm — for a close-up")
        self.f_mribs.setCurrentIndex(max(0, self.f_mribs.findData(
            el.get("msheet", "corrugated") if el.get("mribs") else False)))
        self.f_mribs.currentIndexChanged.connect(self._sync)
        form.addRow("Ribs", self.f_mribs)
        self.rows["mribs"] = form.labelForField(self.f_mribs)
        self.cover_form = form
        self.cover_why = L.hint("")
        form.addRow("", self.cover_why)
        for k, v in RG.DEFAULTS.items():
            el.setdefault(k, v)
        measure(form, "ga", "Panes along the eaves", 0.3, 3.0, 0.05)
        self.rows["ga"].setToolTip(
            "About how wide each pane is, along the eaves — the bars spaced "
            "so the panes come out whole and equal")
        measure(form, "gu", "Panes up the slope", 0.3, 3.0, 0.05)
        self.rows["gu"].setToolTip(
            "About how long each pane is, up the slope — whole and equal")
        measure(form, "gw", "Bar width", 0.02, 0.20, 0.005)
        measure(form, "gd", "Bar depth", 0.03, 0.30, 0.01)

        def combo(key, label_, items, tip=""):
            c = QComboBox()
            for value, text in items:
                c.addItem(tr(text), value)
            c.setCurrentIndex(max(0, c.findData(el.get(key))))
            c.currentIndexChanged.connect(self._sync)
            if tip:
                c.setToolTip(tip)
            lab = QLabel(label_)
            form.addRow(lab, c)
            self.rows[key] = lab
            setattr(self, f"f_{key}", c)
            return c
        names = {"dark": "Dark grey", "black": "Black", "silver": "Silver",
                 "white": "White", "bronze": "Bronze", "blue": "Blue",
                 "clear": "Clear", "green": "Green", "grey": "Grey",
                 "frosted": "Frosted"}
        combo("gfc", "Frame", [(k, names.get(k, k)) for k in CW.FRAMES])
        combo("ggc", "Glass", [(k, names.get(k, k)) for k in CW.GLASSES])
        combo("gon", "Glass on", [("all", "Every slope"),
                                  ("a", "One side"),
                                  ("b", "The other side")],
              "On a roof of two slopes: glass on one side only, opaque "
              "panels on the other (a north light, a workshop's roof)")
        combo("gop", "Opaque panels", [("none", "None"),
                                       ("eaves", "A band at the eaves"),
                                       ("ridge", "A band at the ridge"),
                                       ("rows", "Every other row")],
              "Some panes opaque panels instead of glass")
        measure(form, "gob", "Band", 0.2, 6.0, 0.05)
        combo("gopc", "Panels", [(k, names.get(k, k)) for k in CW.BANDS
                                 if CW.BANDS[k] is not None])
        combo("gend", "End walls", [("wall", "Wall"), ("glass", "Glass"),
                                    ("open", "Open")],
              "A gable's triangles, a shed's ends and high wall, a "
              "butterfly's V: wall, glass with the same grid, or open")
        # the grid a PATTERN (Tools ▸ Patterns with the roof selected)
        self.pat_note = L.hint("")
        form.addRow(QLabel(""), self.pat_note)
        self.f_nopat = QPushButton("Rectangular grid again")
        self.f_nopat.setObjectName("axqChip")
        self.f_nopat.setCheckable(True)
        self.f_nopat.setToolTip("Takes the pattern away: the bars a "
                                "rectangular grid again")
        self.f_nopat.toggled.connect(self._sync)
        form.addRow("", self.f_nopat)
        self.f_cover.currentIndexChanged.connect(self._sync)
        gl.addWidget(fold)
        self.fold_cover = fold
        self.GLASS_ROWS = ("ga", "gu", "gw", "gd", "gfc", "ggc", "gon",
                           "gop", "gob", "gopc", "gend")

    # ---- a TOWER's (T, 09/12/2026 — rooftower.py) -------------------------
    def _tower_fold(self, gl, el: dict) -> None:
        """«Tower»: its form (cone, bell, dome), smooth or faceted, its
        finial."""
        from . import look as L
        from . import rooftower as RT
        fold = L.Fold("Tower", "roof.tower")
        form = fold.form()
        self.f_tform = L.Chips()
        for v, text in (("cone", "Cone"), ("bell", "Bell"), ("dome", "Dome")):
            self.f_tform.addItem(text, v)
        self.f_tform.setCurrentIndex(max(0, self.f_tform.findData(
            RT.form(el))))
        self.f_tform.setToolTip(tr(
            "Cone: straight to its tip. Bell: its sides curved in, flaring "
            "out at the eaves. Dome: round over the top"))
        self.f_tform.currentIndexChanged.connect(self._sync)
        form.addRow(tr("Form"), self.f_tform)
        self.rows["tform"] = form.labelForField(self.f_tform)
        self.f_tsides = L.Chips()
        for v, text in ((0, "Smooth"), (6, "6"), (8, "8"), (12, "12"),
                        (16, "16")):
            self.f_tsides.addItem(text, v)
        self.f_tsides.setCurrentIndex(max(0, self.f_tsides.findData(
            RT.sides(el) if el.get("kind") == RT.KIND
            else int(el.get("tsides", 0) or 0))))
        self.f_tsides.setToolTip(tr(
            "Smooth: round, one surface. 6 to 16: faceted, its hips drawn "
            "— standing round the round wall"))
        self.f_tsides.currentIndexChanged.connect(self._sync)
        form.addRow(tr("Sides"), self.f_tsides)
        self.rows["tsides"] = form.labelForField(self.f_tsides)
        self.f_tip = L.Chips()
        for v, text in (("none", "None"), ("ball", "Ball"),
                        ("spike", "Spike")):
            self.f_tip.addItem(text, v)
        self.f_tip.setCurrentIndex(max(0, self.f_tip.findData(RT.tip(el))))
        self.f_tip.setToolTip(tr("What stands on its tip"))
        self.f_tip.currentIndexChanged.connect(self._sync)
        form.addRow(tr("Finial"), self.f_tip)
        gl.addWidget(fold)
        self.fold_tower = fold

    def _tower_sync(self, e: dict) -> None:
        on = e["kind"] == "tower"
        self.fold_tower.setVisible(on)
        if not on:
            return
        dome = self.f_tform.currentData() == "dome"
        self.f_tsides.setVisible(not dome)
        if self.rows.get("tsides") is not None:
            self.rows["tsides"].setVisible(not dome)
        n = int(self.f_tsides.currentData() or 0)
        self.fold_tower.set_pick(" · ".join(
            [tr(self.f_tform.currentText())]
            + ([] if dome else [tr("Smooth") if not n
                                else tr("{n} sides", n=n)])))

    # ---- a PROFILE roof's section (R3, 06/12/2026 — roofprofile.py) -------
    def _profile_fold(self, gl, el: dict) -> None:
        """«Profile»: its bays, its end walls and each slope's covering —
        the section itself is drawn by its grips."""
        from PySide6.QtWidgets import QSpinBox, QWidget
        from . import look as L
        from . import roofprofile as RPF
        fold = L.Fold("Profile", "roof.profile")
        # on its title, not a line in it (06/12: every line has its price)
        fold.arrow.parentWidget().setToolTip(tr(
            "Its section: drag the round grips at its end. A right-click on "
            "a slope splits it, merges it, glazes it"))
        form = fold.form()
        self.f_rep = QSpinBox()
        self.f_rep.setRange(1, RPF.MAX_REP)
        self.f_rep.setValue(int(el.get("rep", 1) or 1))
        self.f_rep.setToolTip(tr("The section side by side this many times, "
                                 "across the roof — each as wide"))
        self.f_rep.valueChanged.connect(self._sync)
        form.addRow(tr("Bays"), self.f_rep)
        self.f_pend = L.Chips()
        for v, text in (("wall", "Wall"), ("glass", "Glass"),
                        ("open", "Open")):
            self.f_pend.addItem(text, v)
        self.f_pend.setCurrentIndex(max(0, self.f_pend.findData(
            el.get("pend", "wall"))))
        self.f_pend.setToolTip(tr("Under the section at both ends: wall, "
                                  "glass with the same grid, or open"))
        self.f_pend.currentIndexChanged.connect(self._sync)
        form.addRow(tr("End walls"), self.f_pend)
        # each slope of a bay: Solid / Glass / Panels (as many as it has)
        from PySide6.QtWidgets import QFormLayout
        self.pcov_box = QWidget()
        self.pcov_form = QFormLayout(self.pcov_box)
        self.pcov_form.setContentsMargins(0, 0, 0, 0)
        form.addRow(self.pcov_box)
        self.f_pcov = []
        self._pcov_n = -1
        gl.addWidget(fold)
        self.fold_prof = fold

    def _profile_now(self, e: dict, was: str | None = None) -> dict:
        """Its profile as this window has it: a roof turned «Profile» here
        takes the section it had."""
        from . import roofprofile as RPF
        was = self.el["kind"] if was is None else was
        if e["kind"] == RPF.KIND and was != RPF.KIND and self.el.get(
                "corners"):
            e.update(RPF.from_roof(dict(self.el)))
        return e

    def _profile_sync(self, e: dict) -> None:
        from PySide6.QtWidgets import QComboBox
        from . import roofprofile as RPF
        on = e["kind"] == RPF.KIND
        self.fold_prof.setVisible(on)
        pt = getattr(self, "pshape", None)
        if pt is not None:
            self.tabs.bar.setTabVisible(self.pshape_tab, on)
            if on:
                pt.follow(e)
        if not on:
            return
        n = len(e.get("prof") or RPF.DEFAULT) - 1
        cov = list(e.get("pcov") or []) + ["solid"] * n
        if n != self._pcov_n:                   # its slopes: one row each
            while self.pcov_form.rowCount():
                self.pcov_form.removeRow(0)
            self.f_pcov = []
            for s in range(n):
                c = QComboBox()
                for v, text in (("solid", "Solid"), ("glass", "Glass"),
                                ("panel", "Opaque panels")):
                    c.addItem(tr(text), v)
                c.setCurrentIndex(max(0, c.findData(cov[s])))
                c.currentIndexChanged.connect(self._sync)
                self.pcov_form.addRow(tr("Slope {n}", n=s + 1), c)
                self.f_pcov.append(c)
            self._pcov_n = n
            for w in (self.f_rep, self.f_pend):
                w.blockSignals(True)
            self.f_rep.setValue(int(e.get("rep", 1) or 1))
            self.f_pend.setCurrentIndex(max(0, self.f_pend.findData(
                e.get("pend", "wall"))))
            for w in (self.f_rep, self.f_pend):
                w.blockSignals(False)
        glass = sum(1 for c in cov[:n] if c == "glass")
        self.fold_prof.set_pick(
            tr("{n} slopes", n=n) + (f" × {int(e.get('rep', 1))}"
                                     if int(e.get("rep", 1)) > 1 else "")
            + (" · " + tr("{n} glass", n=glass) if glass else ""))

    def _profile_record(self, e: dict, was: str) -> None:
        from . import roofprofile as RPF
        if e["kind"] != RPF.KIND:
            for key in ("prof", "rep", "pcov", "pend", "pax", "pbend"):
                e.pop(key, None)
            return
        self._profile_now(e, was)
        pt = getattr(self, "pshape", None)
        if pt is not None:                 # its Shape tab's section
            got = dict(pt.apply(e))       # (a copy: it may be ``e`` itself)
            e.clear()
            e.update(got)
        if self._pcov_n < 0:
            return              # (its rows not made yet: as it came)
        # (its rows made from this very section: what they say)
        e["rep"] = int(self.f_rep.value())
        pend = self.f_pend.currentData()
        if pend in ("glass", "open"):
            e["pend"] = pend
        else:
            e.pop("pend", None)
        n = len(e.get("prof") or RPF.DEFAULT) - 1
        if len(self.f_pcov) == n:
            cov = [c.currentData() for c in self.f_pcov]
            if any(c != "solid" for c in cov):
                e["pcov"] = cov
            else:
                e.pop("pcov", None)

    # ---- its OPENINGS and ROOF WINDOWS (R1, 05/12/2026 — roofcut.py) -------
    CUT_NAMES = {"dark": "Dark grey", "black": "Black", "silver": "Silver",
                 "white": "White", "bronze": "Bronze", "blue": "Blue",
                 "clear": "Clear", "green": "Green", "grey": "Grey",
                 "frosted": "Frosted"}

    def _cuts_fold(self, gl, el: dict, measure) -> None:
        """«Openings & roof windows» — only on a roof that has some (they
        are drawn with the roof bar's «Opening» / «Roof window»): what
        fills the openings and their curb, each roof window's size and
        colours, and taking them away."""
        from PySide6.QtWidgets import QComboBox, QPushButton, QWidget
        from . import curtain as CW
        from . import look as L
        from . import roofcut as RC
        self.fold_cuts = None
        holes, wins = el.get("holes") or [], el.get("rwin") or []
        if not holes and not wins:
            return
        fold = L.Fold("Openings & roof windows", "roof.cuts")
        form = fold.form()
        # on its title, not a line in it (06/12: every line has its price)
        fold.arrow.parentWidget().setToolTip(tr(
            "Draw more with the roof bar's «Opening» or «Roof window»"))
        names = self.CUT_NAMES

        def combo(items, value, tip=""):
            c = QComboBox()
            for v, text in items:
                c.addItem(tr(text), v)
            c.setCurrentIndex(max(0, c.findData(value)))
            c.currentIndexChanged.connect(self._sync)
            if tip:
                c.setToolTip(tr(tip))
            return c
        if holes:
            for k, v in RC.DEFAULTS.items():
                el.setdefault(k, v)
            self.f_hfill = combo((("open", "Open"), ("flat", "Flat glass"),
                                  ("dome", "Glass dome"),
                                  ("pyramid", "Glass pyramid")),
                                 el.get("hfill"),
                                 "What closes the openings: nothing (a light "
                                 "well, a chimney's way), a flat glass, a "
                                 "dome or a pyramid of glass")
            lab = QLabel(tr("Openings ({n})", n=len(holes)))
            form.addRow(lab, self.f_hfill)
            measure(form, "hcurb", "Upstand", 0.0, 1.0, 0.05)
            self.rows["hcurb"].setToolTip(tr(
                "An upstand round each opening, over the roof (0 = none) — "
                "a flat roof's skylight sits on one"))
            self.f_hfc = combo([(k, names.get(k, k)) for k in CW.FRAMES],
                               el.get("hfc"))
            self.rows["hfc"] = QLabel(tr("Frame"))
            form.addRow(self.rows["hfc"], self.f_hfc)
            self.f_hgc = combo([(k, names.get(k, k)) for k in CW.GLASSES],
                               el.get("hgc"))
            self.rows["hgc"] = QLabel(tr("Glass"))
            form.addRow(self.rows["hgc"], self.f_hgc)
            self.f_hdel = QPushButton(tr("Close the openings"))
            self.f_hdel.setObjectName("axqChip")
            self.f_hdel.setCheckable(True)
            self.f_hdel.setToolTip(tr("Takes every opening of this roof "
                                      "away: the roof whole again"))
            self.f_hdel.toggled.connect(self._sync)
            form.addRow("", self.f_hdel)
        self.f_win = []
        if wins:
            from PySide6.QtWidgets import QHBoxLayout
            sizes = [((w, ln), f"{round(w * 100)} × {round(ln * 100)} cm")
                     for w, ln in RC.WINDOW_SIZES]
            for i, w in enumerate(wins):
                here = (w["w"], w["l"])
                known = any(abs(here[0] - s[0][0]) < 1e-4
                            and abs(here[1] - s[0][1]) < 1e-4 for s in sizes)
                its = sizes if known else [
                    (here, f"{round(here[0] * 100)} × "
                           f"{round(here[1] * 100)} cm")] + sizes
                c_size = QComboBox()
                for v, text in its:
                    c_size.addItem(text, v)
                c_size.setCurrentIndex(next(
                    (j for j, (v, _t) in enumerate(its)
                     if abs(v[0] - here[0]) < 1e-4
                     and abs(v[1] - here[1]) < 1e-4), 0))
                c_size.setToolTip(tr("Width along the eaves × length up the "
                                     "slope — the market's sizes"))
                c_size.currentIndexChanged.connect(self._sync)
                rm = QPushButton(tr("Remove"))
                rm.setObjectName("axqChip")
                rm.setCheckable(True)
                rm.toggled.connect(self._sync)
                row = QWidget()
                hb = QHBoxLayout(row)
                hb.setContentsMargins(0, 0, 0, 0)
                # (the column is wider than it shows — the type cards: a
                # combo stretched to it pushed «Remove» out of sight)
                c_size.setMinimumWidth(150)
                c_size.setMaximumWidth(220)
                hb.addWidget(c_size)
                hb.addWidget(rm)
                hb.addStretch(1)
                form.addRow(QLabel(tr("Roof window {n}", n=i + 1)), row)
                self.f_win.append((c_size, rm))
            # their colours: one for all of them (as the openings')
            self.f_wfc = combo([(k, names.get(k, k)) for k in CW.FRAMES],
                               wins[0].get("fc"), "The roof windows' frame")
            self.rows["wfc"] = QLabel(tr("Windows' frame"))
            form.addRow(self.rows["wfc"], self.f_wfc)
            self.f_wgc = combo([(k, names.get(k, k)) for k in CW.GLASSES],
                               wins[0].get("gc"), "The roof windows' glass")
            self.rows["wgc"] = QLabel(tr("Windows' glass"))
            form.addRow(self.rows["wgc"], self.f_wgc)
        gl.addWidget(fold)
        self.fold_cuts = fold

    def _cuts_sync(self, e: dict) -> None:
        if getattr(self, "fold_cuts", None) is None:
            return
        bits = []
        if hasattr(self, "f_hdel"):
            gone = self.f_hdel.isChecked()
            for key in ("hcurb",):
                self.fields[key].setEnabled(not gone)
            for w in (self.f_hfill, self.f_hfc, self.f_hgc):
                w.setEnabled(not gone)
            glass = self.f_hfill.currentData() != "open" and not gone
            for key, w in (("hfc", self.f_hfc), ("hgc", self.f_hgc)):
                w.setVisible(glass)
                self.rows[key].setVisible(glass)
            if not gone:
                bits.append(tr("{n} openings", n=len(e.get("holes") or [])))
        n = sum(1 for _c, rm in self.f_win if not rm.isChecked())
        for c_size, rm in self.f_win:
            c_size.setEnabled(not rm.isChecked())
        if self.f_win:
            for key in ("wfc", "wgc"):
                getattr(self, f"f_{key}").setEnabled(n > 0)
        if n:
            bits.append(tr("{n} roof windows", n=n))
        self.fold_cuts.set_pick(" · ".join(bits) or tr("none"))

    def _cuts_record(self, e: dict) -> None:
        """The openings' and roof windows' keys as the fold says."""
        from . import roofcut as RC
        if getattr(self, "fold_cuts", None) is None:
            return
        if hasattr(self, "f_hdel"):
            if self.f_hdel.isChecked():
                for k in ("holes", "hfill", "hcurb", "hfc", "hgc"):
                    e.pop(k, None)
            else:
                e["hfill"] = self.f_hfill.currentData()
                e["hfc"] = self.f_hfc.currentData()
                e["hgc"] = self.f_hgc.currentData()
        wins = []
        for w, (c_size, rm) in zip(self.el.get("rwin") or [], self.f_win):
            if rm.isChecked():
                continue
            ww, ll = c_size.currentData()
            wins.append(dict(w, w=ww, l=ll, fc=self.f_wfc.currentData(),
                             gc=self.f_wgc.currentData()))
        if wins:
            e["rwin"] = wins
        else:
            e.pop("rwin", None)
        e.update({k: v for k, v in RC.clean(e).items()})

    # ---- its CHIMNEYS (R5 lot 2, 07/12/2026 — roofchim.py) -----------------
    def _chim_fold(self, gl, el: dict) -> None:
        """«Chimneys» — only on a roof that has some (clicked on its slopes
        with the roof bar's «Chimney»): each one's kind and size and
        «Remove»; their cap, their top (Auto: the market's rule) and how
        far down they go, one for all of them."""
        from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QPushButton,
                                       QWidget)
        from . import look as L
        from . import roofchim as CH
        self.fold_chim = None
        chims = el.get("chim") or []
        if not chims:
            return
        fold = L.Fold("Chimneys", "roof.chim")
        form = fold.form()
        fold.arrow.parentWidget().setToolTip(tr(
            "Put more with the roof bar's «Chimney»"))

        def combo(items, value, tip=""):
            c = QComboBox()
            for v, text in items:
                c.addItem(tr(text), v)
            c.setCurrentIndex(max(0, c.findData(value)))
            c.currentIndexChanged.connect(self._sync)
            if tip:
                c.setToolTip(tr(tip))
            return c
        sizes = [(("masonry", w, d), tr("Masonry {s} cm", s=f"{round(w * 100)}"
                                        f" × {round(d * 100)}"))
                 for w, d in CH.MASONRY_SIZES] + \
                [(("metal", v, v), tr("Metal flue {s} cm",
                                      s=f"⌀{round(v * 100)}"))
                 for v in CH.FLUE_SIZES]
        self.f_chim = []
        for i, c in enumerate(chims):
            here = (c.get("k", "masonry"), float(c["w"]), float(c["d"]))
            known = any(v[0] == here[0] and abs(v[1] - here[1]) < 1e-4
                        and abs(v[2] - here[2]) < 1e-4 for v, _t in sizes)
            its = sizes if known else [(here, tr(
                "Metal flue {s} cm" if here[0] == "metal"
                else "Masonry {s} cm", s=CH.label(c)))] + sizes
            c_size = QComboBox()
            for v, text in its:
                c_size.addItem(text, v)
            c_size.setCurrentIndex(next(
                (j for j, (v, _t) in enumerate(its) if v[0] == here[0]
                 and abs(v[1] - here[1]) < 1e-4
                 and abs(v[2] - here[2]) < 1e-4), 0))
            c_size.setToolTip(tr("A masonry shaft (width along the eaves × "
                                 "depth) or a steel flue (⌀)"))
            c_size.currentIndexChanged.connect(self._sync)
            rm = QPushButton(tr("Remove"))
            rm.setObjectName("axqChip")
            rm.setCheckable(True)
            rm.toggled.connect(self._sync)
            row = QWidget()
            hb = QHBoxLayout(row)
            hb.setContentsMargins(0, 0, 0, 0)
            c_size.setMinimumWidth(150)
            c_size.setMaximumWidth(220)
            hb.addWidget(c_size)
            hb.addWidget(rm)
            hb.addStretch(1)
            form.addRow(QLabel(tr("Chimney {n}", n=i + 1)), row)
            self.f_chim.append((c_size, rm))
        first = chims[0]
        self.f_chcap = combo((("none", "None"), ("slab", "Slab"),
                              ("hood", "Hood")), first.get("cap", "slab"),
                             "Over a masonry one's flue: nothing, a concrete "
                             "slab on four piers, or a little hood of two "
                             "slopes — a metal flue has its cone")
        self.rows["chcap"] = QLabel(tr("Cap"))
        form.addRow(self.rows["chcap"], self.f_chcap)
        self.f_chtop = combo((("auto", "Auto"), ("typed", "Typed")),
                             "auto" if first.get("top") is None else "typed",
                             "Auto: 60 cm over the highest point of the "
                             "roof within 3 m of it (the market's rule). "
                             "Typed: that high over where it comes out")
        form.addRow(QLabel(tr("Top")), self.f_chtop)
        self.f_chup = L.Measure(float(first.get("top") or 1.0),
                                *CH.TOP_RANGE, 0.05, " m")
        self.f_chup.valueChanged.connect(self._sync)
        self.rows["chup"] = QLabel(tr("Over the roof"))
        form.addRow(self.rows["chup"], self.f_chup)
        self.f_chdown = combo((("floor", "The level's floor"),
                               ("roof", "The roof")),
                              first.get("down", "floor"),
                              "Its foot: on the level's floor (from its "
                              "fireplace up), or just under the roof (a "
                              "stack only)")
        form.addRow(QLabel(tr("Down to")), self.f_chdown)
        self._chim_was = self._chim_shared()
        gl.addWidget(fold)
        self.fold_chim = fold

    def _chim_shared(self) -> tuple:
        """The fold's shared fields: (cap, Auto / Typed, over the roof,
        down to)."""
        return (self.f_chcap.currentData(), self.f_chtop.currentData(),
                round(self.f_chup.value(), 4), self.f_chdown.currentData())

    def _chim_sync(self, e: dict) -> None:
        if getattr(self, "fold_chim", None) is None:
            return
        n = sum(1 for _c, rm in self.f_chim if not rm.isChecked())
        for c_size, rm in self.f_chim:
            c_size.setEnabled(not rm.isChecked())
        masonry = any(not rm.isChecked() and c_size.currentData()[0]
                      == "masonry" for c_size, rm in self.f_chim)
        self.f_chcap.setVisible(masonry)
        self.rows["chcap"].setVisible(masonry)
        typed = self.f_chtop.currentData() == "typed"
        self.f_chup.setVisible(typed)
        self.rows["chup"].setVisible(typed)
        for w in (self.f_chcap, self.f_chtop, self.f_chup, self.f_chdown):
            w.setEnabled(n > 0)
        self.fold_chim.set_pick(tr("{n} chimneys", n=n) if n else tr("none"))

    def _chim_record(self, e: dict) -> None:
        """The chimneys as the fold says (each one's kind and size; their
        cap, top and foot one for all)."""
        from . import roofchim as CH
        if getattr(self, "fold_chim", None) is None:
            return
        top = round(self.f_chup.value(), 4) \
            if self.f_chtop.currentData() == "typed" else None
        # (one for all of them, shown as the first's: each one keeps its
        # own until it is changed here — an OK alone changes none)
        now, was = self._chim_shared(), self._chim_was
        out = []
        for c, (c_size, rm) in zip(self.el.get("chim") or [], self.f_chim):
            if rm.isChecked():
                continue
            k, w, d = c_size.currentData()
            got = dict(c, k=k, w=w, d=d)
            if now[0] != was[0]:
                got["cap"] = now[0]
            if now[3] != was[3]:
                got["down"] = now[3]
            if now[1:3] != was[1:3]:
                got.pop("top", None)
                if top is not None:
                    got["top"] = top
            out.append(got)
        out = CH.clean(out)
        if out:
            e["chim"] = out
        else:
            e.pop("chim", None)

    # ---- its DORMERS (R5 lot 3, 07/12/2026 — roofdormer.py) -----------------
    def _dorm_fold(self, gl, el: dict) -> None:
        """«Dormers» — only on a roof that has some (clicked on its slopes
        with the roof bar's «Dormer»): each one's roof, its width and
        «Remove»; their front over the roof, one for all of them (its
        window: the library's — clicked again with «Dormer»)."""
        from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QPushButton,
                                       QWidget)
        from . import look as L
        from . import roofdormer as DM
        self.fold_dorm = None
        dorms = el.get("dorm") or []
        if not dorms:
            return
        fold = L.Fold("Dormers", "roof.dorm")
        form = fold.form()
        fold.arrow.parentWidget().setToolTip(tr(
            "Put more with the roof bar's «Dormer» — clicked on a dormer, it "
            "takes the bar's roof and width and the library's window"))
        self.f_dorm = []
        for i, d in enumerate(dorms):
            c_kind = QComboBox()
            for v, text in (("gable", "Gable"), ("shed", "Shed"),
                            ("flat", "Flat")):
                c_kind.addItem(tr(text), v)
            c_kind.setCurrentIndex(max(0, c_kind.findData(d.get("k"))))
            c_kind.setToolTip(tr("Its own roof: two slopes as the roof's, "
                                 "one falling to its front, or flat"))
            c_kind.currentIndexChanged.connect(self._sync)
            c_w = QComboBox()
            ws = list(DM.WIDTHS)
            if not any(abs(v - float(d["w"])) < 1e-4 for v in ws):
                ws = sorted(ws + [float(d["w"])])
            for v in ws:
                c_w.addItem(f"{round(v * 100)} cm", v)
            c_w.setCurrentIndex(next((j for j, v in enumerate(ws)
                                      if abs(v - float(d["w"])) < 1e-4), 0))
            c_w.setToolTip(tr("Its width over its walls — never narrower "
                              "than its window wants"))
            c_w.currentIndexChanged.connect(self._sync)
            rm = QPushButton(tr("Remove"))
            rm.setObjectName("axqChip")
            rm.setCheckable(True)
            rm.toggled.connect(self._sync)
            row = QWidget()
            hb = QHBoxLayout(row)
            hb.setContentsMargins(0, 0, 0, 0)
            hb.addWidget(c_kind)
            hb.addWidget(c_w)
            hb.addWidget(rm)
            hb.addStretch(1)
            form.addRow(QLabel(tr("Dormer {n}", n=i + 1)), row)
            self.f_dorm.append((c_kind, c_w, rm))
        self.f_dmh = L.Measure(float(dorms[0]["h"]), *DM.H_RANGE, 0.05, " m")
        self.f_dmh.setToolTip(tr(
            "Its front, from the roof up to its eaves — its window keeps "
            "its sill 20 cm over the roof and gets shorter if it must"))
        self.f_dmh.valueChanged.connect(self._sync)
        form.addRow(QLabel(tr("Front")), self.f_dmh)
        self._dorm_was = round(self.f_dmh.value(), 4)
        gl.addWidget(fold)
        self.fold_dorm = fold

    def _dorm_sync(self, e: dict) -> None:
        if getattr(self, "fold_dorm", None) is None:
            return
        n = 0
        for c_kind, c_w, rm in self.f_dorm:
            c_kind.setEnabled(not rm.isChecked())
            c_w.setEnabled(not rm.isChecked())
            n += not rm.isChecked()
        self.f_dmh.setEnabled(n > 0)
        self.fold_dorm.set_pick(tr("{n} dormers", n=n) if n else tr("none"))

    def _dorm_record(self, e: dict) -> None:
        """The dormers as the fold says (each one's roof and width; their
        front one for all — only when changed here)."""
        from . import roofdormer as DM
        if getattr(self, "fold_dorm", None) is None:
            return
        h = round(self.f_dmh.value(), 4)
        out = []
        for d, (c_kind, c_w, rm) in zip(self.el.get("dorm") or [],
                                        self.f_dorm):
            if rm.isChecked():
                continue
            got = dict(d, k=c_kind.currentData(),
                       w=DM.auto_w(d.get("win") or {}, c_w.currentData()))
            if h != self._dorm_was:
                got["h"] = h
            out.append(got)
        out = DM.clean(out)
        if out:
            e["dorm"] = out
        else:
            e.pop("dorm", None)

    # ---- its SOLAR PANELS (R7 lot 1, 08/12/2026 — roofsolar.py) -----------
    def _sol_fold(self, gl, el: dict) -> None:
        """«Solar panels» — only on a roof that has some (clicked on its
        slopes with the roof bar's «Solar»): each slope's number of panels
        (Auto: as many as fit) and «Remove»; their watts, one for all
        (only when changed here)."""
        from PySide6.QtWidgets import QHBoxLayout, QPushButton, QSpinBox
        from . import roofsolar as SO
        from . import look as L
        self.fold_sol = None
        sols = el.get("sol") or []
        if not sols:
            return
        fold = L.Fold("Solar panels", "roof.sol")
        form = fold.form()
        fold.arrow.parentWidget().setToolTip(tr(
            "Put more with the roof bar's «Solar» — clicked on a slope that "
            "has panels, they take the bar's size and mounting"))
        self.f_sol = []
        for i, it in enumerate(sols):
            sp = QSpinBox()
            sp.setRange(0, SO.N_RANGE[1])
            sp.setSpecialValueText(tr("Auto"))
            sp.setValue(int(it.get("n") or 0))
            sp.setToolTip(tr("How many — Auto: as many as fit, 30 cm off "
                             "the slope's edges; fewer: the ones nearest "
                             "its middle"))
            sp.valueChanged.connect(self._sync)
            rm = QPushButton(tr("Remove"))
            rm.setObjectName("axqChip")
            rm.setCheckable(True)
            rm.toggled.connect(self._sync)
            row = QWidget()
            hb = QHBoxLayout(row)
            hb.setContentsMargins(0, 0, 0, 0)
            hb.addWidget(sp)
            hb.addWidget(rm)
            hb.addStretch(1)
            form.addRow(QLabel(tr("Slope {n} · {s} cm", n=i + 1,
                                  s=SO.label(it))), row)
            self.f_sol.append((sp, rm))
        self.f_solw = QSpinBox()
        self.f_solw.setRange(*SO.W_RANGE)
        self.f_solw.setSingleStep(5)
        self.f_solw.setSuffix(" W")
        self.f_solw.setValue(int(sols[0].get("W", 0) or 0))
        self.f_solw.setToolTip(tr("Each panel's peak power, from its data "
                                  "sheet — the quantities give the kWp"))
        self.f_solw.valueChanged.connect(self._sync)
        form.addRow(QLabel(tr("Watts")), self.f_solw)
        self._sol_was = self.f_solw.value()
        # a FLAT roof's rows (R7 lot 2): their tilt on their frames — only
        # there (a pitched slope's lie in it)
        self.f_solt = None
        tilted = [it for it in sols if "tilt" in it]
        if tilted:
            from .look import DecimalBox
            self.f_solt = DecimalBox()
            self.f_solt.setRange(*SO.TILT_RANGE)
            self.f_solt.setDecimals(0)
            self.f_solt.setSuffix("°")
            self.f_solt.setValue(float(tilted[0]["tilt"]))
            self.f_solt.setToolTip(tr(
                "The rows' slope on their frames — steeper: more sun in "
                "winter, and the rows further apart (twice their height)"))
            self.f_solt.valueChanged.connect(self._sync)
            form.addRow(QLabel(tr("Tilt")), self.f_solt)
            self._solt_was = round(self.f_solt.value(), 1)
        gl.addWidget(fold)
        self.fold_sol = fold

    def _sol_sync(self, e: dict) -> None:
        if getattr(self, "fold_sol", None) is None:
            return
        n = 0
        for sp, rm in self.f_sol:
            sp.setEnabled(not rm.isChecked())
            n += not rm.isChecked()
        self.f_solw.setEnabled(n > 0)
        if self.f_solt is not None:
            self.f_solt.setEnabled(n > 0)
        self.fold_sol.set_pick(tr("{n} slopes", n=n) if n else tr("none"))

    def _sol_record(self, e: dict) -> None:
        """The solar panels as the fold says (each slope's number; their
        watts one for all — only when changed here)."""
        from . import roofsolar as SO
        if getattr(self, "fold_sol", None) is None:
            return
        w = self.f_solw.value()
        tilt = None if self.f_solt is None else round(self.f_solt.value(),
                                                      1)
        out = []
        for it, (sp, rm) in zip(self.el.get("sol") or [], self.f_sol):
            if rm.isChecked():
                continue
            got = {k: v for k, v in it.items() if k != "n"}
            if sp.value() > 0:
                got["n"] = sp.value()
            if w != self._sol_was:
                got["W"] = w
            if tilt is not None and "tilt" in got and \
                    tilt != self._solt_was:
                got["tilt"] = tilt
            out.append(got)
        out = SO.clean(out)
        if out:
            e["sol"] = out
        else:
            e.pop("sol", None)

    def _drain_fold(self, gl, el: dict, measure) -> None:
        """«Gutters & downpipes» (PLANO_TELHADOS_2 R6, 05/12/2026 — Pro):
        a gutter along the eaves (none, half-round, box), its width and
        fall; the downpipes (Auto, by hand, none) and their diameter. A
        hidden roof, a flat one behind a parapet and a butterfly: their
        downpipes only (they drain their own way)."""
        from PySide6.QtWidgets import QComboBox
        from . import edition
        from . import look as L
        from . import roofdrain as RD
        self.fold_drain = None
        if edition.lite():
            return
        fold = L.Fold("Gutters & downpipes", "roof.drain")
        form = fold.form()

        def combo(items, value, tip=""):
            c = QComboBox()
            for v, text in items:
                c.addItem(tr(text), v)
            c.setCurrentIndex(max(0, c.findData(value)))
            c.currentIndexChanged.connect(self._sync)
            if tip:
                c.setToolTip(tr(tip))
            return c
        self.f_gtr = combo((("none", "None"), ("half", "Half-round"),
                            ("box", "Box")), el.get("gtr", "none"),
                           "Along every eave, mitred at the corners, its "
                           "ends stopped")
        self.rows["gtr"] = QLabel(tr("Gutter"))
        form.addRow(self.rows["gtr"], self.f_gtr)
        el.setdefault("gtw", RD.DEFAULTS["gtw"])
        measure(form, "gtw", "Gutter width", *RD.GTW_RANGE, 0.005)
        self.f_gtl = combo(((False, "Falls to the downpipes"),
                            (True, "Level")), bool(el.get("gtl")),
                           "0.5 % down to its downpipes — or level, if you "
                           "would rather not see the fall")
        self.rows["gtl"] = QLabel(tr("Fall"))
        form.addRow(self.rows["gtl"], self.f_gtl)
        hand = el.get("dpa") == "hand"
        items = [("auto", "Auto")]
        if hand:
            items.append(("hand", tr("By hand ({n})",
                                     n=len(el.get("dps") or []))))
        items.append(("none", "None"))
        # its tooltip says how this roof drains (_drain_sync): no line on
        # the panel for it (06/12: every line there has its price)
        self.f_dpa = combo(items, RD.dp_mode(el))
        self.rows["dpa"] = QLabel(tr("Downpipes"))
        form.addRow(self.rows["dpa"], self.f_dpa)
        el.setdefault("dpd", RD.DEFAULTS["dpd"])
        measure(form, "dpd", "Downpipe ⌀", *RD.DPD_RANGE, 0.005)
        gl.addWidget(fold)
        self.fold_drain = fold

    def _drain_sync(self, e: dict) -> None:
        from . import roofdrain as RD
        if getattr(self, "fold_drain", None) is None:
            return
        dk = RD.drain_kind(e)
        eave = dk == "eave"
        self.f_dpa.setToolTip(tr({
            "eave": "Auto: one every 10 m of gutter, at its ends and "
                    "corners, down the wall to the ground (or onto a roof "
                    "below)",
            "hidden": "Its gutter is built in: downpipes through the "
                      "parapet",
            "parapet": "Behind its parapet: downpipes through it",
            "valley": "It drains at its valley's ends: a downpipe "
                      "there"}[dk]) + "\n" + tr(
            "One more, or one less: the roof bar's «Gutters» — a click on "
            "the gutter, or on a downpipe"))
        gut = eave and self.f_gtr.currentData() != "none"
        for key, w, on in (("gtr", self.f_gtr, eave),
                           ("gtw", self.fields["gtw"], gut),
                           ("gtl", self.f_gtl, gut)):
            w.setVisible(on)
            self.rows[key].setVisible(on)
        pipes = gut or not eave
        on = pipes and self.f_dpa.currentData() != "none"
        for key, w, vis in (("dpa", self.f_dpa, pipes),
                            ("dpd", self.fields["dpd"], on)):
            w.setVisible(vis)
            self.rows[key].setVisible(vis)
        bits = []
        if gut:
            bits.append(self.f_gtr.currentText())
        if on:
            bits.append(tr("downpipes {m}", m=self.f_dpa.currentText()))
        self.fold_drain.set_pick(" · ".join(bits) or tr("none"))

    def _drain_record(self, e: dict) -> None:
        """The gutters' and downpipes' keys as the fold says."""
        from . import roofdrain as RD
        if getattr(self, "fold_drain", None) is None:
            return
        d = {"gtw": e.get("gtw"), "dpd": e.get("dpd"),
             "dps": self.el.get("dps") or []}
        if RD.drain_kind(e) == "eave" and self.f_gtr.currentData() != "none":
            d["gtr"] = self.f_gtr.currentData()
            d["gtl"] = bool(self.f_gtl.currentData())
        mode = self.f_dpa.currentData()
        if d.get("gtr") or RD.drain_kind(e) != "eave":
            if (mode != "none" or RD.drain_kind(e) == "eave"
                    or "dpa" in self.el):
                d["dpa"] = mode
        for k in RD.KEYS:
            e.pop(k, None)
        e.update(RD.clean(d))

    def _cover_sync(self, e: dict) -> None:
        """The «Covering» fold's rows as the roof is now."""
        from . import roof_any
        from . import roofglass as RG
        from . import roofprofile as RPF
        k = e["kind"]
        prof = k == RPF.KIND
        # a profile roof: each slope's own covering is in «Profile» — here
        # only the glass's settings, when a slope (or an end) is glass
        lab = self.cover_form.labelForField(self.f_cover)
        for w in (self.f_cover, lab):
            if w is not None:
                w.setVisible(not prof)
        from . import roofmetal as RM
        # each kind its own chips: glass where it can be glass, sheets
        # where they go, «Mixed» only on a mixed roof (R3 lot 4)
        can_glass = RG.why_not(e) is None
        can_metal = k in RM.KINDS or k == "tower"    # (T: its seams)
        mixed_now = bool(self.el.get("mslopes")) and k in RM.MIXED
        for data, on in (("glass", can_glass), ("metal", can_metal),
                         ("mixed", mixed_now)):
            b = self.f_cover.button(self.f_cover.findData(data))
            b.setVisible(on)
            if not on and self.f_cover.currentData() == data:
                self.f_cover.setCurrentIndex(0)
        why = None if prof or can_glass or can_metal else RG.why_not(e)
        if why:
            self.f_cover.setCurrentIndex(0)
        self.f_cover.setEnabled(why is None)
        self.cover_why.setText(tr(why) if why else "")
        self.cover_why.setVisible(bool(why))
        glass = RPF.uses_glass(e) if prof else (
            self.f_cover.currentData() == "glass" and can_glass)
        metal = ("metal" in (e.get("pcov") or [])) if prof else (
            self.f_cover.currentData() in ("metal", "mixed"))
        ribs = metal and k != "tower"     # (a tower: its standing seams)
        self.f_mribs.setVisible(ribs)
        self.rows["mribs"].setVisible(ribs)
        self.fold_cover.setVisible(glass or metal or not prof)
        pat = RG._pattern(e) if glass and not self.f_nopat.isChecked() \
            else None
        rect = len(e["corners"]) == 4 and roof_any.is_rect(e["corners"])
        two = k in ("gable", "butterfly") and rect
        for key in self.GLASS_ROWS:
            on = glass
            if key in ("ga", "gu", "gop", "gob", "gopc"):
                on = glass and pat is None
            if key == "gon":
                on = glass and two and not prof
            if key == "gob":
                on = on and self.f_gop.currentData() in ("eaves", "ridge")
            if key == "gopc":
                on = glass and (self.f_gop.currentData() != "none"
                                or (two and self.f_gon.currentData() != "all"))
            if key == "gend":
                on = glass and rect and k in ("gable", "shed", "butterfly")
            if key == "gopc" and prof:
                on = glass and (self.f_gop.currentData() != "none"
                                or "panel" in (e.get("pcov") or []))
            w = self.fields.get(key) or getattr(self, f"f_{key}")
            w.setVisible(on)
            self.rows[key].setVisible(on)
        if glass and pat is not None:
            try:
                from . import patterns as PT
                name = (PT.get(pat["id"]) or {}).get("name", pat["id"])
            except ImportError:
                name = pat["id"]
            self.pat_note.setText(tr("The grid: the pattern «{p}».", p=name))
        elif glass:
            self.pat_note.setText(tr(
                "A pattern for the grid: Tools ▸ Patterns with this roof "
                "selected, then a pattern's card."))
        self.pat_note.setVisible(glass)
        self.f_nopat.setVisible(glass and RG._pattern(self.el) is not None)
        self.fold_cover.set_pick(
            tr("Glass") if glass else
            tr(self.f_cover.currentText()) if metal and not prof else
            tr("Metal sheet") if metal else tr("Solid"))

    @staticmethod
    def _roof_heights(e: dict) -> str:
        """Where its top lands, at its own height: a Shed's high edge, a
        gable / hip's ridge (over the level's floor, to the underside)."""
        import math
        from . import structure as S
        zh, k = float(e["zh"]), e["kind"]
        if k not in ("shed", "gable", "hip") or len(e["corners"]) != 4:
            return f"Its underside at {compat.fmt_len(zh)} over the floor."
        _c, _u, ha, _v, hb = S.rect_frame(e["corners"])
        along = ha >= hb
        if k == "gable" and e.get("ridge", "long") == "short":
            along = not along
        across = 2 * (hb if along else ha)          # the span between eaves
        tan = math.tan(math.radians(float(e["slope"])))
        if k == "shed":
            return (f"Low edge {compat.fmt_len(zh)} → high edge "
                    f"{compat.fmt_len(zh + across * tan)} (over the floor, "
                    "at the walls' line).")
        if k == "gable":                  # each side its slope (slope2)
            t1, _t2, ym = S.gable_ridge(e, across / 2)
            h1, h2 = S.gable_eaves(e, across / 2)    # …and its eave (eave2)
            eaves = compat.fmt_len(zh + h1) if abs(h2 - h1) < 1e-6 else \
                f"{compat.fmt_len(zh + h1)} / {compat.fmt_len(zh + h2)}"
            return (f"Eaves {eaves} → ridge "
                    f"{compat.fmt_len(zh + h1 + (across / 2 + ym) * t1)} "
                    "(over the floor).")
        return (f"Eaves {compat.fmt_len(zh)} → ridge "
                f"{compat.fmt_len(zh + across / 2 * tan)} (over the floor).")

    def _pick(self, i: int) -> None:
        self.action = f"pick:{i}"
        self.accept()

    def _delete(self) -> None:
        from PySide6.QtWidgets import QMessageBox
        if QMessageBox.question(
                self, "Delete?", f"Delete «{self.el['name']}»? (Ctrl+Z "
                "brings it back)", QMessageBox.Yes | QMessageBox.Cancel,
                QMessageBox.Cancel) == QMessageBox.Yes:
            self.action = "delete"
            self.accept()

    def _record(self) -> dict:
        from . import structure as S
        e = dict(self.el)
        e["name"] = self.f_name.text().strip() or self.el["name"]
        poly = getattr(self, "_poly", False)
        to_rect = poly and (self.f_section.currentData() != "poly"
                            if e["type"] == "column"
                            else getattr(self, "_to_rect", False))
        for key, w in self.fields.items():
            if poly and not to_rect and key == "w" or (
                    poly and not to_rect and key == "d"
                    and e["type"] == "column"):
                continue                  # (its outline's box: read only)
            e[key] = round(w.value(), 4)    # (as it was, untouched)
        if e["type"] == "slab" and e.get("block") and "offset" in e \
                and abs(float(e["offset"])
                        - float(self.el.get("offset", 0.0))) > 1e-6:
            # a BLOCK's top is its base + its height: the «Top» typed moves
            # its base (his file, 20/11/2026: Top 0 typed, it went back to
            # 0.20 — base 0 + 20 cm — without a word)
            e["base"] = round(float(e["offset"]) - float(e["t"]), 3)
        if to_rect:
            # «Back to rectangle / square»: the box round its outline, where
            # the outline was — its sizes from the fields from now on
            box = S.poly_to_rect(self.el)
            e = dict(e, x=box["x"], y=box["y"], anchor="centre")
            e.pop("pts", None)
            e.pop("curves", None)
            if e["type"] == "footing":
                e.pop("shape", None)
        if e["type"] == "column":
            e["shape"] = self.f_section.currentData()
            e["height"] = "level" if self.f_hmode.currentIndex() == 0 \
                else round(self.f_h.value(), 3)
            f_on = getattr(self, "f_on", None)
            if f_on is not None:            # (R5: on its level's roof)
                if f_on.currentData() == "roof":
                    e["on"] = "roof"
                else:
                    e.pop("on", None)
            if hasattr(self, "f_cbase"):
                e["cbase"] = self.f_cbase.currentData()
                e["ccap"] = self.f_ccap.currentData()
        st = getattr(self, "sshape", None)
        if st is not None:               # the Shape tab's, when it made one
            e = st.apply(e)
        if e["type"] == "beam":
            e["zmode"] = self.f_zmode.currentData()
            # (phase 2: the Shape tab's section, side, curve; end B's top
            # kept only at its own height and not level)
            bt = getattr(self, "bshape", None)
            if bt is not None and hasattr(bt, "f_bulge"):
                e = bt.apply(e)
            if e["zmode"] != "own" or e.get("ztb") is None or \
                    abs(float(e["ztb"]) - float(e.get("zt", 2.5))) < 1e-4:
                e.pop("ztb", None)
        if e["type"] == "roof":
            was = self.el["kind"]
            e["kind"] = self.f_kind.currentData()
            if e["kind"] == "tower":            # (T — rooftower)
                e["tform"] = self.f_tform.currentData()
                e["tsides"] = int(self.f_tsides.currentData() or 0)
                e["tip"] = self.f_tip.currentData()
                if was != "tower":
                    from . import structure as S
                    e["corners"] = S.roof_corners(e["corners"], "tower")
            e["ridge"] = self.f_ridge.currentData()
            if getattr(self, "_is_l", False):
                e["main"] = self.f_main.currentData()
            e["fall"] = self.f_fall.currentData()
            e["slopes"] = int(self.f_slopes.currentData())
            e["pauto"] = self.f_pauto.isChecked()
            e["zmode"] = self.f_zmode.currentData()
            # its COVERING (R2, 05/12/2026): glass keeps its settings,
            # solid none of them (roofglass.clean then gives {})
            from . import roofglass as RG
            self._profile_record(e, was)
            from . import roofprofile as RPF
            if e["kind"] == RPF.KIND:
                # its glass settings with a slope / an end of glass
                if RPF.uses_glass(e):
                    e["cover"] = "glass"
                    for key in ("gfc", "ggc", "gop", "gopc"):
                        e[key] = getattr(self, f"f_{key}").currentData()
                    if self.f_nopat.isChecked():
                        e.pop("pattern", None)
                else:
                    e.pop("cover", None)
                    for key in RG.KEYS:
                        e.pop(key, None)
                    e.pop("pattern", None)
            elif self.f_cover.currentData() == "glass" \
                    and RG.why_not(e) is None:
                e["cover"] = "glass"
                for key in ("gfc", "ggc", "gon", "gop", "gopc", "gend"):
                    e[key] = getattr(self, f"f_{key}").currentData()
                if self.f_nopat.isChecked():
                    e.pop("pattern", None)
            else:
                e.pop("cover", None)
                for key in RG.KEYS:
                    e.pop(key, None)
                e.pop("pattern", None)
            # ON THE BEAMS (roofbeams, 09/12/2026): its ends where no wall
            # stands — a glass roof's are its «End walls» above
            if e["zmode"] == "beams":
                if e.get("cover") != "glass":
                    e["gend"] = self.f_bend.currentData()
            else:
                for key in ("zb", "bw", "ow"):
                    e.pop(key, None)
                if e.get("cover") != "glass":
                    e.pop("gend", None)
            # its METAL SHEETS (R3 lot 4): every slope, some (mixed — as
            # the right-click left them), their real ribs
            from . import roofmetal as RM
            cd = self.f_cover.currentData()
            if e["kind"] != RPF.KIND:
                if cd == "metal" and e["kind"] in RM.KINDS:
                    e["cover"] = "metal"
                    e.pop("mslopes", None)
                elif cd != "mixed" or e["kind"] not in RM.MIXED:
                    e.pop("mslopes", None)
            rb = self.f_mribs.currentData()
            if RM.any_metal(e) and rb:
                e["mribs"], e["msheet"] = True, rb
            else:
                e.pop("mribs", None)
                e.pop("msheet", None)
            self._cuts_record(e)
            self._chim_record(e)
            self._dorm_record(e)
            self._sol_record(e)
            self._drain_record(e)
            from . import roof_any
            rect_gable = e["kind"] == "gable" \
                and roof_any.is_rect(e["corners"])
            if not rect_gable \
                    or abs(e.get("slope2", e["slope"]) - e["slope"]) < 1e-6:
                e.pop("slope2", None)          # both sides at «slope»
            if not rect_gable or abs(e.get("eave2", 0.0)) < 1e-6:
                e.pop("eave2", None)           # both eaves on the walls
            # turned hidden: sheets' 10° / back from hidden: tiles' 30° —
            # unless the slope was changed here too
            if e["kind"] != was and abs(e["slope"] - self.el["slope"]) < 1e-6:
                if e["kind"] == "hidden":
                    e["slope"] = 10.0
                elif was == "hidden" and e["kind"] != "flat":
                    e["slope"] = 30.0
        if e["type"] == "slab" and getattr(self, "f_holes", None):
            from . import curved as CV     # (their curves kept in step)
            e = CV.keep_open(e, [not cb.isChecked() for cb in self.f_holes])
        if e["type"] == "slab" and getattr(self, "f_straight", None)                 and self.f_straight.isChecked():
            from . import curved as CV
            before = e
            e = CV.straight(e, lambda r: S.holes_fit(r, before) is None)
        if getattr(self, "frame_box", None) is not None:
            fr = self.frame_box.value()  # a roof's rafters (2b), a floor's
            if fr is not None:           # joists (4b)
                e["frame"] = fr
            else:
                e.pop("frame", None)
            if fr is not None and self.frame_box.turn():
                e["jdir"] = "turn"
            else:
                e.pop("jdir", None)
        if getattr(self, "f_rby", None) is not None:   # a row's column
            e["_row"] = {"by": self.f_rby.currentData(),
                         "count": int(self.f_rcount.value()),
                         "spacing": round(float(self.f_rspace.value()), 4),
                         "ends": self.f_rends.currentData(),
                         "align": self.f_ralign.currentData()}
            if getattr(self, "f_rbeams", None):    # its beams (Pro)
                bs = {}
                for part, (on, w, h, auto) in self.f_rbeams.items():
                    wv = round(float(w.value()), 4)
                    bs[part] = {"on": on.isChecked(),
                                "w": None if abs(wv - auto) < 1e-3 else wv,
                                "h": round(float(h.value()), 4)}
                e["_row"]["beams"] = bs
            if getattr(self, "f_rfoots", None) is not None:  # its footings
                e["_row"]["foots"] = {
                    "type": self.f_rfoots.currentData(),
                    "pw": round(float(self.f_rfpw.value()), 4),
                    "sw": round(float(self.f_rfsw.value()), 4),
                    "d": round(float(self.f_rfd.value()), 4),
                    "pd": round(float(self.f_rfpd.value()), 4)}
            if getattr(self, "f_rftype", None) is not None:  # a footing row
                e["_row"]["ftype"] = self.f_rftype.currentData()
        if self.layers is not None:      # a floor slab's layers: t = their sum
            if len(self.layers) > 1:
                e["layers"] = [dict(la) for la in self.layers]
                e["t"] = round(sum(float(la["t"]) for la in self.layers), 4)
            else:
                e.pop("layers", None)
            # its type: kept, left — or every slab of it changed / these
            # layers saved as a new one (ui.apply_element reads the marks)
            e.pop("_type_all", None)
            e.pop("_new_type", None)
            if self.type_id:
                e["stype"] = self.type_id
                if self.type_scope == "all":
                    e["_type_all"] = True
            else:
                e.pop("stype", None)
            if self.new_type:
                e["_new_type"] = dict(self.new_type)
        return e

    def result_data(self):
        return self.action, self._record()


# a floor slab's Layers tab IS the wall's (slab layers, 2026-10-23): the
# same rows, type bar and «only this / every one» question — its words and
# its record's keys are its own (``LW``, ``TYPE_KEY``, ``_layers_of``…)
for _name in ("_layers_tab", "_build_rows", "_type_picked", "_save_type",
              "_show_type", "_type_gate", "_add_layer", "_move", "_remove",
              "_layer_name", "_layer_t", "_layers_changed", "_t_to_core",
              "_cut_side", "_cut_refresh", "_mat_follow", "_eye_owner",
              "_eye_keys",
              "_eye_buttons", "_eye_click", "_eye_show_all"):
    setattr(ElementDialog, _name, getattr(WallDialog, _name))
del _name


class RoomsDialog(QDialog):
    """The rooms of a level, found from its walls: a name for each (the
    area and perimeter are read). ``result_data()`` → ([(room, name)…],
    same_on_others: bool)."""

    def __init__(self, rooms: list[dict], level: dict, gross: float,
                 parent=None) -> None:
        from PySide6.QtWidgets import QCheckBox
        super().__init__(parent)
        self.rooms = rooms
        self.setWindowTitle("Rooms")
        self.setMinimumSize(460, 420)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 12)
        look_head(self, lay, "rooms", f"Rooms — {level['name']}", "rooms",
                  "Found from the walls: a name for each one.")
        self.table = QTableWidget(len(rooms), 3)
        self.table.setHorizontalHeaderLabels(["Name", "Area", "Perimeter"])
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.Stretch)
        for i, r in enumerate(rooms):
            self.table.setItem(i, 0, QTableWidgetItem(r["name"]))
            for j, v in ((1, compat.fmt_area(r['area'])),
                         (2, compat.fmt_len(r['perimeter']))):
                it = QTableWidgetItem(v)
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(i, j, it)
        lay.addWidget(self.table, 1)
        net = sum(r["area"] for r in rooms)
        lay.addWidget(QLabel(f"Net {compat.fmt_area(net)}   ·   Gross "
                             f"{compat.fmt_area(gross)} "
                             "(to the walls' outer faces)"))
        self.f_same = QCheckBox("The same names on the other levels where "
                                "these rooms are")
        self.f_same.setChecked(True)
        self.f_same.setToolTip("Typical floors: a room of another level that "
                               "holds this room's label point takes its name "
                               "(if it has none of its own yet)")
        lay.addWidget(self.f_same)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        ok_apply(self, bb)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def result_data(self):
        """[(room, name)…]: a room with no name given whose row was left
        as it came («Room 2») stays unnamed — the automatic name is not
        his (Sept's #141, 21/12/2026: one renamed, the rest were saved as
        named and the studio's «Name the rooms…» went away)."""
        names = []
        for i, r in enumerate(self.rooms):
            t = (self.table.item(i, 0).text() or "").strip()
            if r.get("rec") is None and t == r["name"]:
                t = ""
            names.append((r, t))
        return names, self.f_same.isChecked()


class FloorDialog(QDialog):
    """A ROOM's floor on a layered slab (floor per room, 2026-10-23): what
    it is (the room, its area, the slab's finishes on the core) — its
    material in the «Material» tab (ui adds it). The layers and thickness
    are the slab's: its window."""

    def __init__(self, room: dict, slab: dict, parent=None) -> None:
        from . import structure as S
        super().__init__(parent)
        self.setWindowTitle("Floor")
        self.setMinimumSize(560, 420)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 12)
        ls = S.slab_layers(slab)
        core = next((i for i, L in enumerate(ls) if L["role"] == "core"), 0)
        on = ls[:core]
        look_head(self, lay, "slab", f"Floor · {room['name']}", "rooms",
                  f"{compat.fmt_area(room['area'])} · "
                  + tr("on «{s}»", s=slab.get("name") or ""))
        info = QLabel(
            "<br>".join(f"{L.get('name') or tr('Finish')} — "
                        f"{compat.fmt_cm(float(L['t']))}" for L in on)
            + "<br><br>" + tr("This room's floor: its material here. Its "
                              "layers and thickness are the slab's — the "
                              "slab's window, «Layers»."))
        info.setWordWrap(True)
        lay.addWidget(info)
        lay.addStretch(1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        ok_apply(self, bb)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def show_material(self) -> None:
        """Open on the «Material» tab — what this window is for."""
        from PySide6.QtWidgets import QTabWidget
        tabs = self.findChild(QTabWidget)
        if tabs is not None and tabs.count() > 1:
            tabs.setCurrentIndex(tabs.count() - 1)

    def slab_bar(self, slab_name: str) -> QPushButton:
        """On top, over the tabs: what this floor lies ON, and the way to
        its slab's window (his ask, 18/11/2026: a room's floor finish looks
        like the slab — months later nobody remembers which is which; the
        word «Slab» at the top is where the hand goes). Closes the window
        (its changes kept, as OK) with action "slab"."""
        from . import library as LB
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(2, 0, 2, 4)
        note = QLabel(tr("This room's floor finish lies on:"))
        note.setEnabled(False)
        b = QPushButton(tr("Slab «{s}»…", s=slab_name))
        b.setStyleSheet(LB.ACTION_CSS)
        b.setToolTip(tr("The slab's own window: its sizes, layers, "
                        "material — Hide, Delete"))

        def go() -> None:
            self.action = "slab"
            self.accept()
        b.clicked.connect(go)
        lay.addWidget(note)
        lay.addWidget(b)
        lay.addStretch(1)
        self.layout().insertWidget(0, row)
        return b


def _shape_pic(s):
    """A shape's chip picture: its outline in a square box (look.Chips)."""
    def draw(p, r, on):
        from . import shapes as SH
        from . import look as L
        o = {"kind": "window", "shape": s, "pos": 0.5,
             "w": 0.7 if s == "oval" else 1.0, "h": 1.0, "sill": 0.0}
        o.update(SH.clean(o))
        if s == "pentagon":
            o["rise"] = 0.35
        loop = SH.outline(o, 0.0, steps=16) or [(0, 0), (1, 0), (1, 1),
                                                (0, 1)]
        k = min(r.width(), r.height()) - 6
        x0 = r.center().x() - k / 2
        y0 = r.center().y() + k / 2
        L.poly(p, [(x0 + x * k, y0 - z * k) for x, z in loop],
               L.ACCENT if on else L.INK, 1.6, close=True)
    return draw


def _lib_pic(fn):
    """A library card's picture (drawn in 96×96) as a chip's (look.Chips)."""
    def draw(p, r, _on):
        s = min(r.width(), r.height()) / 96.0
        p.translate(r.center().x() - 48 * s, r.center().y() - 48 * s)
        p.scale(s, s)
        fn(p)
    return draw


def _ic_opening(kind):
    def draw(p, r, _on):
        from PySide6.QtGui import QColor
        from . import look as L
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#3a2f1c"))
        p.drawRoundedRect(r, 8, 8)
        if kind == "door":
            L.poly(p, [(12, 33), (12, 8), (28, 8), (28, 33)], L.GOLD, 2.4)
            p.setPen(L.pen(L.GOLD, 2.0))
            p.drawLine(QPointF(24, 20), QPointF(24, 23))
        else:
            L.poly(p, [(8, 9), (32, 9), (32, 31), (8, 31)], L.GOLD, 2.4,
                   close=True)
            p.setPen(L.pen(L.GOLD, 1.8))
            p.drawLine(QPointF(20, 9), QPointF(20, 31))
    return draw


def _draw_size(p, r, hot, d):
    """The opening from the front: its width, height and sill."""
    from . import look as L
    door = d.get("door", False)
    floor = 104
    x0, x1 = 34, 116
    top, bot = (22, floor) if door else (20, 66)
    p.setPen(L.pen(L.DIM, 2.0))
    p.drawLine(QPointF(8, floor), QPointF(142, floor))
    L.poly(p, [(x0, top), (x1, top), (x1, bot), (x0, bot)], L.INK, 1.6,
           fill="#5bc8e826")
    L.dim(p, (x0, 12), (x1, 12), "W", hot == "w", at=(70, 9))
    L.dim(p, (128, top), (128, bot), "H", hot == "h", at=(132, (top + bot) / 2 + 4))
    if not door:
        L.dim(p, (20, bot), (20, floor), "", hot == "sill")
        L.text(p, 4, (bot + floor) / 2 + 4, "sill",
               L.GOLD if hot == "sill" else L.BLUE, 7)


def _draw_on_wall(p, r, hot, d):
    """The wall from the front, the opening on it: where along it."""
    from . import look as L
    L.poly(p, [(8, 30), (142, 30), (142, 92), (8, 92)], L.INK, 1.4,
           fill="#8a8f9626")
    f = max(0.0, min(1.0, float(d.get("f", 0.5))))
    w = max(10.0, min(60.0, float(d.get("wf", 0.2)) * 134))
    cx = 8 + f * 134
    L.poly(p, [(cx - w / 2, 46), (cx + w / 2, 46), (cx + w / 2, 92),
               (cx - w / 2, 92)], L.ACCENT, 1.8, fill=L.ACCENT + "33")
    L.dim(p, (8, 104), (cx, 104), "", hot == "pos")
    L.text(p, (8 + cx) / 2, 118, "along", L.GOLD if hot == "pos" else L.BLUE,
           7, align=Qt.AlignHCenter)
    p.setPen(L.pen(L.GOLD if hot == "pos" else L.BLUE, 1.0, dash=True))
    p.drawLine(QPointF(cx, 40), QPointF(cx, 104))


class _Front(QWidget):
    """The opening seen from the front, live: its frame, its leaves (how
    they open), a shopfront's door, transom, base, sign and shutter."""

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(280, 230)
        self.o = None

    def set(self, o: dict) -> None:
        self.o = o
        self.update()

    def paintEvent(self, _e) -> None:  # noqa: N802
        from PySide6.QtGui import QColor, QPainter
        from . import look as L
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(L.FIELD))
        try:
            if self.o is not None:
                self._paint(p, L)
        except Exception:  # noqa: BLE001 — a preview never breaks the window
            import traceback
            traceback.print_exc()
        finally:
            p.end()

    def _paint(self, p, L) -> None:
        from PySide6.QtGui import QColor
        o = self.o
        w, h = float(o["w"]), float(o["h"])
        sill = 0.0 if o["kind"] == "door" else float(o.get("sill", 0.0))
        shop = o.get("op") == "shop"
        sign = shop and bool(o.get("sign"))
        top = sill + h + (0.45 if sign else 0.0) + (0.25 if shop and
                                                    o.get("shutter") else 0)
        rr = QRectF(self.rect()).adjusted(22, 16, -22, -24)
        k = min(rr.width() / max(w, 0.3), rr.height() / max(top, 0.3)) * 0.92
        ox = rr.center().x() - w * k / 2
        oy = rr.bottom()

        def q(x, z):
            return QPointF(ox + x * k, oy - z * k)

        def box(x0, z0, x1, z1, col=L.INK, fill=None, width=1.6):
            L.poly(p, [(q(x0, z0).x(), q(x0, z0).y()), (q(x1, z0).x(), q(x1, z0).y()),
                       (q(x1, z1).x(), q(x1, z1).y()), (q(x0, z1).x(), q(x0, z1).y())],
                   col, width, close=True, fill=fill)
        glass = "#5bc8e830"
        p.setPen(L.pen(L.DIM, 2.0))
        p.drawLine(QPointF(rr.left() - 10, oy), QPointF(rr.right() + 10, oy))
        z0, z1 = sill, sill + h
        if shop:
            base = float(o.get("base", 0.0) or 0.0)
            dh = float(o.get("dh", 2.2) or 2.2)
            # from its sill: a shop window may start above the floor (his
            # screen, 2026-10-13: drawn from the floor at sill 0.65)
            if base > 0.01:
                box(0, z0, w, z0 + base, L.INK, "#8a8f9655")
            box(0, z0 + base, w, z1, L.INK, glass)
            dh = min(z0 + dh, z1)
            if o["kind"] == "door":
                dw = min(1.8 if o.get("shop_door", "double") != "single"
                         else 1.0, w * 0.8)
                at = o.get("door_at", "centre")
                dx = {"left": 0.15, "right": w - dw - 0.15}.get(
                    at, (w - dw) / 2)
                dx = max(0.0, min(dx, w - dw))
                box(dx, z0, dx + dw, dh, L.ACCENT, None, 2.2)
                if o.get("shop_door", "double") == "double":
                    p.setPen(L.pen(L.ACCENT, 1.6))
                    p.drawLine(q(dx + dw / 2, z0), q(dx + dw / 2, dh))
                if o.get("transom", True):
                    p.setPen(L.pen(L.INK, 1.4))
                    p.drawLine(q(0, dh), q(w, dh))
            elif o.get("transom", True):
                p.setPen(L.pen(L.ACCENT, 2.0))
                p.drawLine(q(0, dh), q(w, dh))
            if sign:
                box(0, z1, w, z1 + 0.45, L.INK, "#c9cdd240")
            if o.get("shutter"):
                zt = z1 + (0.45 if sign else 0.0)
                box(0, zt, w, zt + 0.25, L.INK, "#6b707866")
            return
        op = o.get("op") or ("swing" if o["kind"] == "door" else "fixed")
        from . import shapes as SH
        loop = SH.outline(dict(o, pos=w / 2), 0.0, steps=32)
        if loop:
            # a SHAPE (2026-10-31): its outline; the leaves only in the
            # rectangle under an arch / a gable, a fixed light over it
            pts = [(q(x, z).x(), q(x, z).y()) for x, z in loop]
            L.poly(p, pts, L.INK, 1.6, close=True,
                   fill=glass if o["kind"] == "window" else "#8a8f9633")
            zp = SH.spring(o, 0.0)
            if zp is None or o["kind"] != "window" or op not in (
                    "sliding", "casement", "awning", "pivot", "hung") \
                    or zp - z0 < SH.MIN_RECT:
                return
            p.setPen(L.pen(L.INK, 1.6))
            p.drawLine(q(0, zp), q(w, zp))
            z1 = zp
        else:
            box(0, z0, w, z1, L.INK, glass if o["kind"] == "window"
                or o.get("leaf") == "glass" else "#8a8f9633")
            # a top light: the bar across, the leaves under it (04/11/2026)
            from .openfinish import top_light
            th = top_light(o)
            if th:
                z1 -= th
                p.setPen(L.pen(L.INK, 1.6))
                p.drawLine(q(0, z1), q(w, z1))
        n = int(o.get("leaves", 1) or 1)
        if o["kind"] == "door" and op == "garage":
            # its panels / slats across, as the front shows them
            gk = o.get("garage", "sectional")      # (k is the drawing's scale)
            rows = 1 if gk == "tilt" else (12 if gk == "rollup" else 4)
            p.setPen(L.pen(L.INK, 1.0 if gk == "rollup" else 1.4))
            for i in range(1, rows):
                z = z0 + (z1 - z0) * i / rows
                p.drawLine(q(0, z), q(w, z))
            if gk == "tilt":
                for i in range(1, 4):
                    p.drawLine(q(w * i / 4, z0), q(w * i / 4, z1))
            if o.get("gwin") and gk != "rollup":       # its row of windows
                k_ = max(3, round(w / 0.62))
                hh = min(0.36, (z1 - z0) * 0.17)
                for i in range(k_):
                    cx = w * (i + 0.5) / k_
                    hw = w / k_ * 0.34
                    box(cx - hw, z1 - 0.10 - hh, cx + hw, z1 - 0.10, L.INK,
                        glass)
            self._arrow(p, L, q(w * 0.5, z0 + (z1 - z0) * 0.25),
                        q(w * 0.5, z0 + (z1 - z0) * 0.75))
            return
        if o["kind"] == "door":
            if op == "sliding":
                n = max(n, 1)
                for i in range(n + 1):
                    x = w * i / max(n, 1)
                    p.setPen(L.pen(L.INK, 1.4))
                    p.drawLine(q(x, z0), q(x, z1))
                self._arrow(p, L, q(w * 0.3, (z0 + z1) / 2), q(w * 0.7, (z0 + z1) / 2))
            else:
                hinge_r = o.get("swing") == "right"
                for i in range(n):
                    a, b = w * i / n, w * (i + 1) / n
                    if n == 2:
                        hinge_r = i == 1
                    hx, fx = (b, a) if hinge_r else (a, b)
                    p.setPen(L.pen(L.BLUE, 1.2, dash=True))
                    p.drawLine(q(fx, z0), q(hx, (z0 + z1) / 2))
                    p.drawLine(q(fx, z1), q(hx, (z0 + z1) / 2))
                    p.setPen(L.pen(L.INK, 1.4))
                    p.drawLine(q(b, z0), q(b, z1))
            return
        if op == "sliding":
            for i in range(1, n):
                p.setPen(L.pen(L.INK, 1.6))
                p.drawLine(q(w * i / n, z0), q(w * i / n, z1))
            self._arrow(p, L, q(w * 0.35, (z0 + z1) / 2), q(w * 0.65, (z0 + z1) / 2))
        elif op == "casement":
            # each leaf by its role (2026-10-31): the dashed triangle's tip
            # on its hinge side; a fixed one has none (the drawings' rule)
            from .openfinish import leaf_shares
            from .structure import casement_layout, casement_roles
            roles = casement_roles(o)
            n = len(roles)
            lay, _m = casement_layout(roles, 0.0, w, mullion=0.0, gap=0.0,
                                      shares=leaf_shares(o, n))
            for i, r in enumerate(roles):
                a, b = lay[i][0], lay[i][1]
                if r != "F":
                    hx, fx = (b, a) if r == "R" else (a, b)
                    p.setPen(L.pen(L.BLUE, 1.2, dash=True))
                    p.drawLine(q(fx, z0), q(hx, (z0 + z1) / 2))
                    p.drawLine(q(fx, z1), q(hx, (z0 + z1) / 2))
                p.setPen(L.pen(L.INK, 1.4))
                p.drawLine(q(b, z0), q(b, z1))
        elif op == "awning":
            p.setPen(L.pen(L.BLUE, 1.2, dash=True))
            p.drawLine(q(0, z0), q(w / 2, z1))
            p.drawLine(q(w, z0), q(w / 2, z1))
        elif op == "hung":                    # a sash: its two leaves
            zm = (z0 + z1) / 2
            p.setPen(L.pen(L.INK, 1.6))
            p.drawLine(q(0, zm), q(w, zm))
            self._arrow(p, L, q(w / 2, z0 + (zm - z0) * 0.2),
                        q(w / 2, z0 + (zm - z0) * 0.8))
        elif op == "pivot":                   # its panes, each on its axis
            from .openfinish import pivot_count
            k = pivot_count(o) or min(max(round((z1 - z0) / 0.28), 2), 8)
            for i in range(k):
                za, zb = z0 + (z1 - z0) * i / k, z0 + (z1 - z0) * (i + 1) / k
                if i:
                    p.setPen(L.pen(L.INK, 1.4))
                    p.drawLine(q(0, za), q(w, za))
                p.setPen(L.pen(L.BLUE, 1.0, dash=True))
                p.drawLine(q(0, (za + zb) / 2), q(w, (za + zb) / 2))

    @staticmethod
    def _arrow(p, L, a, b) -> None:
        import math
        p.setPen(L.pen(L.ACCENT, 2.2))
        p.drawLine(a, b)
        ang = math.atan2(b.y() - a.y(), b.x() - a.x())
        for s in (-1, 1):
            p.drawLine(b, QPointF(b.x() - 9 * math.cos(ang + s * 0.5),
                                  b.y() - 9 * math.sin(ang + s * 0.5)))


#: the types in the window's chips: (value, label, library picture)
DOOR_TYPES = ((("swing", "solid"), "Swing", "_door_swing"),
              (("sliding", "solid"), "Sliding", "_door_sliding"),
              (("pocket", "solid"), "Pocket", "_door_pocket"),
              (("sliding", "glass"), "Glass sliding", "_door_glass"),
              (("shop", "glass"), "Shopfront", "_door_shop"),
              (("garage", "solid"), "Garage door", "_door_garage"))
WINDOW_TYPES = (("fixed", "Fixed", "_win_fixed"),
                ("sliding", "Sliding", "_win_sliding"),
                ("casement", "Casement", "_win_casement"),
                ("awning", "Awning", "_win_awning"),
                ("pivot", "Pivot", "_win_pivot"),
                ("hung", "Sash", "_win_hung"),
                ("shop", "Shop window", "_win_shop"))


class OpeningDialog(QDialog):
    """A door's / window's / void's own window. ``result_data()`` →
    (action, opening) — "apply" | "delete".

    The window of 0.10.0 (look.py, as the stair's): tabs Type · Size ·
    Position; the types as the library's pictures, the leaves and how they
    open, a shopfront's / shop window's own options (the library's parts),
    sizes and place beside drawings, a live front view with its numbers and
    — a door — NBR 9050's free width. The record is the old window's (+ the
    library's keys it now edits too: open, the shopfront's)."""

    def __init__(self, op: dict, wall: dict, parent=None,
                 corners: dict | None = None) -> None:
        """``corners``: ``cornerwin.ends_info`` of its wall — a window's
        «Round the corner» (none: not offered)."""
        from . import library as LB
        from . import look as L
        from . import structure as S
        from . import walls as W
        super().__init__(parent)
        self.op = copy.deepcopy(op)
        self.wall = wall
        self.action = "apply"
        self.kind = op["kind"]
        label = S.OPENING_LABEL[op["kind"]]
        self.label = label
        self.setWindowTitle(label)
        self.setMinimumWidth(860)
        L.dress(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 12)
        lay.setSpacing(6)
        self.head = L.Header(_ic_opening("door" if self.kind == "door"
                                         else "window"),
                             op["name"], op["kind"], editable=True)
        self.f_name = self.head.name
        lay.addWidget(self.head)
        self.tabs = L.Tabs()
        self._axq_tabs = self.tabs
        lay.addWidget(self.tabs.bar)
        lay.addWidget(L.rule())

        # ---- Type ----------------------------------------------------------------
        self.f_type = None
        self.parts = []                       # (Part, label, Chips)
        self.sizes = {}                       # a shop's dh / base
        if self.kind in ("door", "window"):
            pg, tl = L.page()
            self.fold_type = L.Fold("Type", f"{self.kind}.type")
            self.f_type = L.Chips(width=96)
            types = DOOR_TYPES if self.kind == "door" else WINDOW_TYPES
            for val, text, pic in types:
                self.f_type.addItem(text, val, pic=_lib_pic(getattr(LB, pic)))
            if self.kind == "door":
                from .structure import door_pocket
                cur = ("shop", "glass") if op.get("op") == "shop" else (
                    ("garage", "solid")) if op.get("op") == "garage" else (
                    ("pocket", "solid")) if door_pocket(op) else (
                    ("sliding", "glass" if op.get("leaf") == "glass"
                     else "solid") if op.get("op") == "sliding"
                    else ("swing", "solid"))
            else:
                cur = op.get("op") or "fixed"
            self.f_type.setCurrentIndex(max(0, self.f_type.findData(cur)))
            self.fold_type.box.addWidget(self.f_type)
            tl.addWidget(self.fold_type)
            # the leaves and how they open
            self.fold_leaves = L.Fold("Leaves & opening", f"{self.kind}.leaves")
            form = self.fold_leaves.form()
            self.f_leaves = L.Chips(width=48)
            for k in (1, 2, 3, 4, 5, 6):          # a casement 1–6; 6: a
                self.f_leaves.addItem(str(k), k)  # louvred one's too
            from .structure import door_leaves, window_leaves
            n = window_leaves(op) if self.kind == "window" else \
                door_leaves(op)
            self.f_leaves.setCurrentIndex(self.f_leaves.findData(n))
            self.r_leaves = QLabel("Leaves")
            form.addRow(self.r_leaves, self.f_leaves)
            self.f_swing = L.Chips(width=70)
            self.f_swing.addItem("Left", "left")
            self.f_swing.addItem("Right", "right")
            self.f_swing.setCurrentIndex(1 if op.get("swing") == "right" else 0)
            self.r_swing = QLabel("Hinge")
            form.addRow(self.r_swing, self.f_swing)
            # a casement's leaves, each fixed or hinged, left to right seen
            # from inside (2026-10-31, PLANO_JANELAS_FOLHAS.md)
            self.f_roles = []
            self.f_lw = []
            for i in range(1, 7):
                c = L.Chips(width=70)
                for v, text in (("F", "Fixed"), ("L", "Left"),
                                ("R", "Right")):
                    c.addItem(text, v)
                c.setToolTip("Fixed, or hinged on its left / right — seen "
                             "from inside")
                lab = QLabel(f"Leaf {i}")
                form.addRow(lab, c)
                self.f_roles.append((lab, c))
                # its width, a share of the window (Hugo #83, 04/11/2026)
                sp = QDoubleSpinBox()
                sp.setRange(0.0, 90.0)
                sp.setDecimals(0)
                sp.setSingleStep(5.0)
                sp.setSuffix(" %")
                sp.setSpecialValueText("Auto")
                sp.setValue(float(op.get(f"lw{i}") or 0.0))
                sp.setToolTip("Its share of the window's width; Auto shares "
                              "what the others leave")
                lab2 = QLabel(f"Leaf {i} width")
                form.addRow(lab2, sp)
                self.f_lw.append((lab2, sp))
            self._roles_n = None
            if self.kind == "window" and op.get("op") == "casement" and n > 1:
                from .structure import casement_roles
                self._lay_roles(casement_roles(op))
            self.f_out = L.Chips(width=70)
            self.f_out.addItem("In", False)
            self.f_out.addItem("Out", True)
            self.f_out.setCurrentIndex(1 if op.get("out") else 0)
            self.f_out.setToolTip("The side it opens to: the wall's inside "
                                  "or its outside — a sliding door: the side "
                                  "its leaf runs on")
            self.r_out = QLabel("Opens")
            form.addRow(self.r_out, self.f_out)
            # a garage door's kind (Badis, 2026-10-18)
            from .structure import garage_kind
            self.f_garage = L.Chips(width=96)
            for k, text in (("sectional", "Sectional"), ("rollup", "Roll-up"),
                            ("tilt", "Up-and-over")):
                self.f_garage.addItem(text, k)
            self.f_garage.setCurrentIndex(max(0, self.f_garage.findData(
                garage_kind(op))))
            self.r_garage = QLabel("Kind")
            form.addRow(self.r_garage, self.f_garage)
            from .structure import garage_finish
            self.f_gfinish = L.Chips(width=96)
            for k, text in (("steel", "Steel"), ("white", "White"),
                            ("anthracite", "Anthracite"), ("wood", "Wood")):
                self.f_gfinish.addItem(text, k)
            self.f_gfinish.setCurrentIndex(max(0, self.f_gfinish.findData(
                garage_finish(op))))
            self.r_gfinish = QLabel("Finish")
            form.addRow(self.r_gfinish, self.f_gfinish)
            self.f_gwin = L.Chips(width=96)
            self.f_gwin.addItem("None", False)
            self.f_gwin.addItem("A row on top", True)
            self.f_gwin.setCurrentIndex(1 if op.get("gwin") else 0)
            self.r_gwin = QLabel("Windows")
            form.addRow(self.r_gwin, self.f_gwin)
            from PySide6.QtWidgets import QSpinBox
            self.f_open = QSpinBox()
            self.f_open.setRange(0, 100)
            self.f_open.setSuffix(" %")
            self.f_open.setValue(int(round(float(op.get("open", 0.0) or 0.0)
                                           * 100)))
            self.f_open.setToolTip("How far it is shown open (0: closed)")
            self.r_open = QLabel("Open")
            form.addRow(self.r_open, self.f_open)
            tl.addWidget(self.fold_leaves)
            # a shopfront's / shop window's own (the library's parts)
            self.fold_shop = L.Fold("Shopfront" if self.kind == "door"
                                    else "Shop window", f"{self.kind}.shop")
            form = self.fold_shop.form()
            shop_parts = LB.SHOP_PARTS if self.kind == "door" \
                else LB.SHOP_WINDOW_PARTS
            for part in shop_parts:
                if part.kind == "chips":
                    c = L.Chips()
                    for ch in part.choices:
                        c.addItem(ch[1], ch[0])
                    c.setCurrentIndex(max(0, c.findData(op.get(
                        part.key, part.choices[0][0]))))
                    lab = QLabel(part.label)
                    form.addRow(lab, c)
                    c.currentIndexChanged.connect(self._sync)
                    self.parts.append((part, lab, c))
                elif part.kind == "size" and part.key in ("dh", "base"):
                    lo, hi, step, dflt = part.size
                    f = L.metres(float(op.get(part.key, dflt)), lo, hi, step)
                    lab = QLabel(part.label)
                    form.addRow(lab, f)
                    f.valueChanged.connect(self._sync)
                    self.sizes[part.key] = (part, lab, f)
            tl.addWidget(self.fold_shop)
            tl.addStretch(1)
            self.tabs.addTab(pg, "Type", "build")

        # ---- Size ----------------------------------------------------------------
        pg, sl = L.page()
        # its SHAPE (shapes.py, PLANO_ABERTURAS_FORMA.md — 2026-10-31): the
        # outline in the size's box; a rise / a top width where it has one
        self.f_shape = None
        if self.kind in ("window", "void"):
            from . import shapes as SH
            self.fold_shape = L.Fold("Shape", f"{self.kind}.shape")
            self.f_shape = L.Chips(wrap=5, width=84, pic=(40, 30))
            for v, text in LB.SHAPE_CHOICES:
                self.f_shape.addItem(text, v, pic=_shape_pic(v))
            self.f_shape.setCurrentIndex(max(0, self.f_shape.findData(
                SH.shape_of(op))))
            self.fold_shape.box.addWidget(self.f_shape)
            form = self.fold_shape.form()
            s0 = SH.shape_of(op)
            self.f_rise = L.metres(SH.rise(op) if s0 in SH.RISE else
                                   0.30, 0.05, 2.0, 0.01)
            self.f_rise.setToolTip("How high its top rises over its sides")
            self.r_rise = QLabel("Rise")
            form.addRow(self.r_rise, self.f_rise)
            self.f_top_w = L.metres(float(op.get("top_w", op["w"] / 2)),
                                    0.05, 4.0, 0.01)
            self.f_top_w.setToolTip("Its top's width, centred")
            self.r_top_w = QLabel("Top width")
            form.addRow(self.r_top_w, self.f_top_w)
            sl.addWidget(self.fold_shape)
        self.fold_size = L.Fold("Size", f"{self.kind}.size")
        self.d_size = L.Drawing(_draw_size, 150, 112)
        self.d_size.set(door=self.kind == "door")
        form = self.fold_size.form(self.d_size)
        # the bars run over the usual sizes (the field still takes 20 m)
        # (the value set again once the field takes it: before, it was cut
        # to the bar's end)
        self.f_w = L.metres(op["w"], 0.2, 12.0)
        self.f_w.field.setMaximum(20.0)
        self.f_w.setValue(op["w"])
        form.addRow("Width", self.f_w)
        self.f_h = L.metres(op["h"], 0.2, 5.0)
        self.f_h.field.setMaximum(20.0)
        self.f_h.setValue(op["h"])
        form.addRow("Height", self.f_h)
        self.f_sill = None
        if self.kind != "door":
            self.f_sill = L.metres(op.get("sill", 0.0), 0.0, 3.0)
            self.f_sill.field.setMaximum(20.0)
            self.f_sill.setValue(op.get("sill", 0.0))
            form.addRow("Sill (from the floor)", self.f_sill)
            self.d_size.link(self.f_sill, "sill")
        self.d_size.link(self.f_w, "w")
        self.d_size.link(self.f_h, "h")
        sl.addWidget(self.fold_size)
        sl.addStretch(1)
        self.tabs.addTab(pg, "Size", "geometry")

        # ---- Trim & sill (trim.py, his ask 2026-10-19) ---------------------------
        from . import trim as TR
        k = dict(TR.DEFAULTS, **TR.keys_of(op, self.kind))
        pg, tl2 = L.page()
        self.fold_trim = L.Fold("Trim", f"{self.kind}.trim")
        form = self.fold_trim.form()
        self.f_trim = L.Chips(wrap=2, width=120)   # (four: two to a row)
        self.f_trim.lay.setColumnStretch(2, 1)
        for val, text in (("none", "None"), ("out", "Outside"),
                          ("in", "Inside"), ("both", "Both sides")):
            self.f_trim.addItem(text, val)
        self.f_trim.setCurrentIndex(max(0, self.f_trim.findData(k["trim"])))
        self.f_trim.setToolTip("A moulding round the opening, standing out of "
                               "the wall")
        form.addRow("Trim", self.f_trim)
        lo, hi = TR.LIMITS["trim_w"]
        self.f_trim_w = L.metres(k["trim_w"], lo, hi, 0.01)
        form.addRow("Width", self.f_trim_w)
        lo, hi = TR.LIMITS["trim_d"]
        self.f_trim_d = L.metres(k["trim_d"], lo, hi, 0.005)
        self.f_trim_d.setToolTip("How far it stands out of the wall's face")
        form.addRow("Projection", self.f_trim_d)
        tl2.addWidget(self.fold_trim)
        self.f_sill_k = None
        if self.kind in ("window", "void"):   # (a void: off the floor only)
            self.fold_sill = L.Fold("Stone sill", "window.sill_k")
            form = self.fold_sill.form()
            self.f_sill_k = L.Chips(width=96)
            self.f_sill_k.addItem("None", "none")
            self.f_sill_k.addItem("Stone", "stone")
            self.f_sill_k.setCurrentIndex(
                1 if k["sill_k"] == "stone" else 0)
            self.f_sill_k.setToolTip("The stone under the window, outside")
            form.addRow("Sill", self.f_sill_k)
            # its side (his ask, 24/11/2026: «no way to turn it»)
            self.f_sill_side = L.Chips(width=96)
            self.f_sill_side.addItem("Outside", "out")
            self.f_sill_side.addItem("Inside", "in")
            self.f_sill_side.setCurrentIndex(
                1 if k.get("sill_side") == "in" else 0)
            self.f_sill_side.setToolTip(LB.SIDE_TIP)
            form.addRow("Sill side", self.f_sill_side)
            self.f_sill_sz = {}
            # (not «label»: it names the delete button further down)
            for key, row, tip in (
                    ("sill_d", "Projection", "How far it stands out past the "
                                             "wall's face (or the trim's)"),
                    ("sill_t", "Thickness", ""),
                    ("sill_x", "Past the sides", "How far it runs past the "
                                                 "opening (or the trim) on "
                                                 "each side")):
                lo, hi = TR.LIMITS[key]
                f = L.metres(k[key], lo, hi, 0.005)
                if tip:
                    f.setToolTip(tip)
                form.addRow(row, f)
                self.f_sill_sz[key] = f
            tl2.addWidget(self.fold_sill)
        tl2.addWidget(L.hint("Each part takes a material of its own: the "
                             "«Material» tab (frame, leaf, trim, sill)."))
        tl2.addStretch(1)
        self.tabs.addTab(pg, "Trim & sill", "material")

        # ---- Position ------------------------------------------------------------
        pg, pl = L.page()
        self.wall_L = W.drawn(wall).L
        self.fold_pos = L.Fold("On the wall", f"{self.kind}.pos")
        self.d_pos = L.Drawing(_draw_on_wall, 150, 124)
        form = self.fold_pos.form(self.d_pos)
        self.f_pos = L.metres(op["pos"], 0.0, max(self.wall_L, 0.1))
        self.f_pos.setToolTip("Its centre, from the start of the wall")
        form.addRow("Along the wall", self.f_pos)
        form.addRow("Wall", QLabel(f"{wall['name']}  "
                                   f"({compat.fmt_len(self.wall_L)})"))
        self.d_pos.link(self.f_pos, "pos")
        pl.addWidget(self.fold_pos)
        # its corner (cornerwin.py, F2 — 20/11/2026): a window that turns it
        self.f_corner = None
        self.corners = corners or {}
        if self.kind == "window" and self.corners:
            self._corner_section(pl, op)
        pl.addStretch(1)
        self.tabs.addTab(pg, "Position", "position")
        self._own = self.tabs.count()

        # ---- the pages + the front view beside them ------------------------------
        body = QHBoxLayout()
        body.setSpacing(14)
        body.addWidget(self.tabs.stack, 5)
        card = L.Card("Front view")
        self.front = _Front()
        card.box.addWidget(self.front, 1)
        self.stats = L.Stats(4)
        card.box.addWidget(self.stats)
        self.badge = L.Badge()
        card.box.addWidget(self.badge)
        self.side = card
        body.addWidget(card, 4)
        lay.addLayout(body, 1)
        self.tabs.currentChanged.connect(
            lambda i: self.side.setVisible(i < self._own))

        # ---- the buttons ---------------------------------------------------------
        lay.addWidget(L.rule())
        acts = QHBoxLayout()
        b_del = QPushButton(tr(f"Delete {label.lower()}"))
        b_del.setObjectName("axqDanger")
        b_del.clicked.connect(self._delete)
        acts.addWidget(b_del)
        acts.addStretch(1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        ok_apply(self, bb)
        L.ok_button(bb)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        acts.addWidget(bb)
        lay.addLayout(acts)

        for w_ in (self.f_w, self.f_h, self.f_pos) + (
                (self.f_sill,) if self.f_sill is not None else ()):
            w_.valueChanged.connect(self._sync)
        if self.f_corner is not None:
            self.f_corner.currentIndexChanged.connect(self._on_corner)
            self.f_w2.valueChanged.connect(self._sync)
            self.f_join.currentIndexChanged.connect(self._sync)
        # the trim / sill fields
        self.f_trim.currentIndexChanged.connect(self._sync)
        for w_ in (self.f_trim_w, self.f_trim_d):
            w_.valueChanged.connect(self._sync)
        if self.f_sill_k is not None:
            self.f_sill_k.currentIndexChanged.connect(self._sync)
            self.f_sill_side.currentIndexChanged.connect(self._sync)
            for w_ in self.f_sill_sz.values():
                w_.valueChanged.connect(self._sync)
        if self.f_type is not None:
            for c in (self.f_type, self.f_leaves, self.f_swing, self.f_out,
                      self.f_garage, self.f_gfinish, self.f_gwin,
                      *(c for _l, c in self.f_roles)):
                c.currentIndexChanged.connect(self._sync)
            self.f_open.valueChanged.connect(self._sync)
            for _l, sp in self.f_lw:
                sp.valueChanged.connect(self._sync)
        if self.f_shape is not None:
            self.f_shape.currentIndexChanged.connect(self._on_shape)
            for w_ in (self.f_rise, self.f_top_w):
                w_.valueChanged.connect(self._sync)
        self._sync()

    def _on_shape(self, *_a) -> None:
        """Another shape: ITS rise / top width for this width (not the
        last shape's)."""
        from . import shapes as SH
        s = self.f_shape.currentData()
        w = self.f_w.value()
        for f, v in ((self.f_rise, SH.RISE.get(s, 0.0) * w),
                     (self.f_top_w, w / 2 if s == "trapezoid" else None)):
            if v:
                f.blockSignals(True)
                f.setValue(round(v, 2))
                f.blockSignals(False)
        self._sync()

    def _with_shape(self, o: dict) -> dict:
        """The record with the shape picked (none: the rectangle)."""
        if self.f_shape is None:
            return o
        from . import shapes as SH
        for key in ("shape", "rise", "top_w"):
            o.pop(key, None)
        s = self.f_shape.currentData()
        if s != "rect" and o.get("op") != "shop":
            o.update(SH.clean(dict(o, shape=s, rise=self.f_rise.value(),
                                   top_w=self.f_top_w.value())))
            if s == "circle":                    # as high as wide
                o["h"] = o["w"]
        return o

    # -- the record ------------------------------------------------------------------
    def _record(self) -> dict:
        o = dict(self.op)
        o["name"] = self.f_name.text().strip() or self.op["name"]
        o["w"] = round(self.f_w.value(), 4)
        o["h"] = round(self.f_h.value(), 4)
        o["pos"] = round(self.f_pos.value(), 4)
        if self.f_sill is not None:
            o["sill"] = round(self.f_sill.value(), 4)
        # its trim and stone sill (trim.py) — none: the keys go
        from . import trim as TR
        for key in TR.DEFAULTS:
            o.pop(key, None)
        o["trim"] = self.f_trim.currentData()
        o["trim_w"] = round(self.f_trim_w.value(), 4)
        o["trim_d"] = round(self.f_trim_d.value(), 4)
        if self.f_sill_k is not None:
            o["sill_k"] = self.f_sill_k.currentData()
            o["sill_side"] = self.f_sill_side.currentData()
            for key, f in self.f_sill_sz.items():
                o[key] = round(f.value(), 4)
        if self.f_type is None:
            kept = TR.keys_of(o, self.kind)
            for key in TR.DEFAULTS:
                o.pop(key, None)
            o.update(kept)
            return self._with_shape(o)
        t = self.f_type.currentData()
        if self.kind == "door":
            o["op"], o["leaf"] = t
            # a pocket door: one sliding leaf into the wall (#114)
            o["pocket"] = o["op"] == "pocket"
            if o["pocket"]:
                o["op"] = "sliding"
            elif "pocket" not in self.op:
                o.pop("pocket", None)
            # its leaf style (the library's: panels, half glass, a french
            # door's glass) stays while it stays a hinged / sliding door
            was = self.op.get("leaf")
            if o["op"] == self.op.get("op") and (
                    (o["leaf"] == "solid" and was in ("panels", "half", "six",
                                                      "planks", "dutch",
                                                      "pattern"))
                    or (o["op"] == "swing" and was == "glass")):
                o["leaf"] = was
            from .structure import door_leaves
            o["leaves"] = door_leaves(dict(o, leaves=self.f_leaves
                                           .currentData()))
            if o.get("pocket"):
                o["leaves"] = 1              # (two: Sliding double)
            if o["op"] == "garage":
                o["garage"] = self.f_garage.currentData()
                o["gfinish"] = self.f_gfinish.currentData()
                o["gwin"] = bool(self.f_gwin.currentData())
                o["leaves"] = 1
        else:
            o["op"] = t
            o["leaves"] = int(self.f_leaves.currentData())
            from .structure import window_leaves
            o["leaves"] = window_leaves(o)        # within its type's range
            # each leaf's role — the ones shown, made for this count; another
            # count: the usual ones (``_shown`` lays them on the chips)
            for i in range(1, 7):
                o.pop(f"role{i}", None)
                o.pop(f"lw{i}", None)
            if o["op"] == "casement" and o["leaves"] > 1 \
                    and self._roles_n == o["leaves"]:
                for i, (_l, c) in enumerate(self.f_roles[:o["leaves"]]):
                    o[f"role{i + 1}"] = c.currentData()
                for i, (_l, sp) in enumerate(self.f_lw[:o["leaves"]]):
                    if sp.value() > 0.0:
                        o[f"lw{i + 1}"] = sp.value()
        o["swing"] = self.f_swing.currentData()
        o["out"] = bool(self.f_out.currentData())
        o["open"] = round(self.f_open.value() / 100.0, 3)
        if o["op"] == "shop":
            for part, _l, c in self.parts:
                o[part.key] = c.currentData()
            for key, (_p, _l, f) in self.sizes.items():
                o[key] = round(f.value(), 3)
        kept = TR.keys_of(o, self.kind)          # (a shop window: no sill)
        for key in TR.DEFAULTS:
            o.pop(key, None)
        o.update(kept)
        return self._with_corner(self._with_shape(o))

    # -- its corner (cornerwin.py) ---------------------------------------------------
    def _corner_section(self, pl, op: dict) -> None:
        """«Round the corner»: No / at its start / at its end (the ends
        joined to another straight wall), how far on the other wall, and
        what stands at the corner. Measured to the corner's OUTSIDE."""
        from . import cornerwin as CW
        from . import look as L
        self.fold_corner = L.Fold("Round the corner", "window.corner")
        form = self.fold_corner.form()
        c = L.Chips()
        c.addItem("No", "none", tip="A window on this wall only")
        for end, say in (("a", "At its start"), ("b", "At its end")):
            info = self.corners.get(end) or {}
            other = info.get("other")
            c.addItem(f"{tr(say)} — «{other['name']}»" if other else say,
                      end,
                      tip=tr("On round the corner, into «{w}»",
                             w=other["name"]) if other
                      else tr(info.get("why") or "No wall joined there"))
            c.setItemEnabled(c.findData(end), other is not None)
        cur = op.get("corner") if op.get("corner") in CW.ENDS else "none"
        c.button(c.findData(cur)).setChecked(True)
        if cur != "none" and not (self.corners.get(cur) or {}).get("other"):
            # not joined now (built straight): kept as it is
            c.setItemEnabled(c.findData(cur), True)
        form.addRow("Turns the corner", c)
        self.f_corner = c
        info = self.corners.get(cur) or {}
        eh, eo = info.get("eh", 0.0), info.get("eo", 0.0)
        w2 = float(op.get("w2", op["w"])) + eo if cur != "none" \
            else float(op["w"])
        self.f_w2 = L.metres(w2, 0.3, 5.0)
        self.f_w2.field.setMaximum(20.0)
        self.f_w2.setValue(w2)
        self.f_w2.setToolTip(tr("Its width on the other wall, to the "
                                "corner's outside"))
        form.addRow("On the other wall", self.f_w2)
        self.f_join = L.chips((("post", "A post"),
                               ("glass", "Glass to glass")),
                              CW.join_of(op))
        self.f_join.button(1).setToolTip(tr(
            "Glass to glass: a fixed window only (a leaf closes on a post)"))
        form.addRow("At the corner", self.f_join)
        form.addRow(L.hint("Its width (Size) and this one are measured to "
                           "the corner's outside."))
        if cur != "none":                  # shown to the outside corner
            self.f_w.setValue(float(op["w"]) + eh)
        self._corner_was = cur
        pl.addWidget(self.fold_corner)

    def _corner_end(self) -> str:
        return self.f_corner.currentData() if self.f_corner is not None \
            else "none"

    def _on_corner(self, *_a) -> None:
        """Its corner changed — back to a plain window: as wide, 5 cm off
        that end (its centre field free again); turning: as far on the
        other wall as on this one."""
        from . import structure as S
        end, was = self._corner_end(), getattr(self, "_corner_was", "none")
        self._corner_was = end
        if end == "none" and was != "none":
            w = min(self.f_w.value(), max(self.wall_L - 2 * S.END_GAP, 0.2))
            pos = (self.wall_L - S.END_GAP - w / 2 if was == "b"
                   else S.END_GAP + w / 2)
            for f, v in ((self.f_w, w), (self.f_pos, pos)):
                f.blockSignals(True)
                f.setValue(v)
                f.blockSignals(False)
        elif end != "none" and was == "none":
            self.f_w2.blockSignals(True)
            self.f_w2.setValue(self.f_w.value())
            self.f_w2.blockSignals(False)
        self._sync()

    def _with_corner(self, o: dict) -> dict:
        """The record with its corner: its width and the other's to the
        outside corner, kept to the lines drawn (``cornerwin.stored``)."""
        if self.f_corner is None:
            return o
        from . import cornerwin as CW
        for key in ("corner", "w2", "corner_join"):
            o.pop(key, None)
        end = self._corner_end()
        if end not in CW.ENDS or CW.why_not_window(o) is not None:
            return o
        info = self.corners.get(end) or {}
        if not info.get("other"):          # not joined now: as kept
            info = {"eh": 0.0, "eo": 0.0}
        o = CW.stored(o, self.wall, end, info, self.f_w.value(),
                      self.f_w2.value())
        if self.f_join.currentData() == "post":
            o["corner_join"] = "post"
        return o

    def _corner_sync(self, o: dict) -> None:
        """Its corner's fields: its centre set by it; glass to glass only
        for a fixed window; one that can't turn (a shape, a shop): «No»."""
        from . import cornerwin as CW
        from . import structure as S
        end = self._corner_end()
        why = CW.why_not_window(o)
        for i in range(1, self.f_corner.count()):
            info = self.corners.get(self.f_corner.itemData(i)) or {}
            b = self.f_corner.button(i)
            b.setEnabled(why is None and (
                bool(info.get("other"))
                or self.f_corner.itemData(i) == self.op.get("corner")))
            if why is not None:
                b.setToolTip(tr(why))
        on = end in CW.ENDS and why is None
        free = self.f_name.isEnabled()     # (several selected: one at a time)
        self.f_pos.setEnabled(free and not on)
        self.f_pos.setToolTip(tr(
            "A corner window: its width from the corner sets where it is")
            if on else tr("Its centre, from the start of the wall"))
        if on:
            self.f_pos.blockSignals(True)
            self.f_pos.setValue(o["pos"])
            self.f_pos.blockSignals(False)
        self.f_w2.setEnabled(on)
        fixed = o.get("op") not in S.WIN_KINDS
        self.f_join.button(1).setEnabled(on and fixed)
        self.f_join.button(0).setEnabled(on)
        if not fixed and self.f_join.currentData() == "glass":
            self.f_join.button(0).setChecked(True)
        self.f_w.setToolTip(tr("On this wall, to the corner's outside")
                            if on else "")
        other = (self.corners.get(end) or {}).get("other")
        if not on:
            pick = tr("no")
        elif other is not None:
            pick = f"{compat.fmt_len(self.f_w2.value())} " + tr(
                "on «{w}»", w=other["name"])
        else:
            pick = tr("not joined now: built straight")
        self.fold_corner.set_pick(pick)

    def _sync(self, *_a) -> None:
        o = self._record()
        if self.f_type is not None:
            self._shown(o)
        if self.f_corner is not None:
            self._corner_sync(o)
        # the trim's / sill's sizes: only with one
        on = self.f_trim.currentData() != "none"
        self.f_trim_w.setEnabled(on)
        self.f_trim_d.setEnabled(on)
        self.fold_trim.set_pick({"none": "none", "out": "outside",
                                 "in": "inside", "both": "both sides"}[
                                     self.f_trim.currentData()])
        if self.f_sill_k is not None:
            from . import trim as TR
            can = TR.sill_ok(o, self.kind)
            stone = self.f_sill_k.currentData() == "stone" and can
            self.f_sill_k.setEnabled(can)
            self.f_sill_side.setEnabled(stone)
            for f in self.f_sill_sz.values():
                f.setEnabled(stone)
            self.fold_sill.set_pick("stone" if stone else "none")
        if self.f_shape is not None:
            s = self.f_shape.currentData()
            self.fold_shape.setVisible(o.get("op") != "shop")
            for lab, f, on in ((self.r_rise, self.f_rise,
                                s in ("seg_arch", "pointed", "pentagon")),
                               (self.r_top_w, self.f_top_w, s == "trapezoid")):
                lab.setVisible(on)
                f.setVisible(on)
            self.f_h.setEnabled(s != "circle")   # a round: its width
            self.fold_shape.set_pick(self.f_shape.currentText().lower())
        self.front.set(o)
        # the header, the folds' choices, the drawings, the numbers
        name = self.f_type.currentText() if self.f_type is not None \
            else self.label
        parts = [name, "{" + compat.fmt_wh(o['w'], o['h']) + "}"]
        if o.get("corner") and self.f_corner is not None:
            # a corner window: both its parts, to the corner's outside
            parts[1] = "{" + compat.fmt_len(self.f_w.value()) + " + " + \
                compat.fmt_wh(self.f_w2.value(), o['h']) + "}"
        if self.kind != "door":
            parts.append("sill {" + compat.fmt_len(o.get('sill', 0.0)) + "}")
        if self.f_type is not None and o.get("op") not in ("shop", "fixed"):
            parts.append(f"{o['leaves']} leaf" + ("" if o["leaves"] == 1
                                                   else "s"))
        self.head.set_summary(parts)
        if self.f_type is not None:
            self.fold_type.set_pick(name)
            self.fold_leaves.set_pick(f"{o['leaves']} · "
                                      f"{'out' if o['out'] else 'in'}")
        self.fold_size.set_pick(f"{o['w']:.2f} × {o['h']:.2f}"
                                if compat.doc_length_unit() == "m"
                                else compat.fmt_wh(o['w'], o['h']))
        self.fold_pos.set_pick(f"{compat.fmt_len(o['pos'])} along")
        self.d_pos.set(f=o["pos"] / max(self.wall_L, 0.1),
                       wf=o["w"] / max(self.wall_L, 0.1))
        sill = 0.0 if self.kind == "door" else float(o.get("sill", 0.0))
        from . import shapes as SH
        loop = SH.outline(o, 0.0)
        area = SH.area(loop) if loop else o['w'] * o['h']
        self.stats.set([(compat.fmt_len(o['w']), "width"),
                        (compat.fmt_len(o['h']), "height"),
                        (compat.fmt_area(area), "area"),
                        (compat.fmt_len(sill + o['h']), "head (top)")])
        if self.kind == "door" and o.get("op") != "shop" \
                and compat.imperial():
            # an American document: ADA's 32" clear ≈ a 34" door at least
            ok = o["w"] >= 0.8636 - 1e-4
            self.badge.set(ok, "Wide enough for ADA (32\" clear: a 34\" "
                               "door or more)" if ok else
                           "Narrower than ADA asks (32\" clear: a 34\" "
                           "door or more)")
            self.badge.show()
        elif self.kind == "door" and o.get("op") != "shop":
            ok = o["w"] >= 0.80 - 1e-6
            self.badge.set(ok, "Free width: NBR 9050 asks 0.80 m at least"
                           if ok else "Narrower than NBR 9050's 0.80 m "
                           "(accessible doors)")
            self.badge.show()
        else:
            self.badge.hide()

    def _lay_roles(self, roles: str) -> None:
        """The leaves' chips set to ``roles`` (one letter each), quietly."""
        for (_l, c), r in zip(self.f_roles, roles):
            c.blockSignals(True)
            c.setCurrentIndex(max(0, c.findData(r)))
            c.blockSignals(False)
        self._roles_n = len(roles)

    def _shown(self, o: dict) -> None:
        """Which rows show, for the type picked."""
        t = o.get("op")
        shop = t == "shop"
        garage = t == "garage"
        if self.kind == "door":
            leaves = not shop and not garage
            from .structure import GLASS_DOOR_LEAVES, door_leaves
            # a glazed sliding one: up to 6 panes (21/11/2026)
            ok_n = GLASS_DOOR_LEAVES if (t == "sliding" and o.get("leaf")
                                         == "glass") else (1, 2)
            from .structure import door_pocket
            if door_pocket(o):
                ok_n = (1,)                  # two: Sliding double (#114)
            swing = not shop and not garage and (
                (t == "sliding" and door_leaves(o) <= 2)
                or (t != "sliding" and o["leaves"] == 1))
            # a sliding one with ONE leaf too (support #113, 19/11/2026):
            # its leaf (a barn's, a glass one's moving pane) on the wall's
            # inside or outside — two leaves run inside the wall: no side
            from .structure import door_opens_sides
            out = door_opens_sides(o)
            opn = t in ("swing", "sliding", "garage")
            self.r_swing.setText("Slides to" if t == "sliding" else "Hinge")
        else:
            leaves = t in ("sliding", "casement")
            ok_n = ((3, 6) if o.get("louvred") is True else (2, 3, 4)) \
                if t == "sliding" else (1, 2, 3, 4, 5, 6)
            swing = t == "casement" and o["leaves"] == 1
            out = t == "casement"
            opn = t in ("sliding", "casement", "awning", "pivot", "hung")
        for i in range(self.f_leaves.count()):
            self.f_leaves.setItemEnabled(
                i, self.f_leaves.itemData(i) in ok_n)
        many = self.kind == "window" and t == "casement" \
            and int(o.get("leaves", 1)) > 1
        if many and self._roles_n != o["leaves"]:
            from .structure import casement_roles
            self._lay_roles(casement_roles(o))
        for i, (lab, c) in enumerate(self.f_roles + self.f_lw):
            k = i % 6
            lab.setVisible(many and k < o["leaves"])
            c.setVisible(many and k < o["leaves"])
        for lab, w_, on in ((self.r_leaves, self.f_leaves, leaves),
                            (self.r_swing, self.f_swing, swing),
                            (self.r_out, self.f_out, out),
                            (self.r_open, self.f_open, opn)):
            lab.setVisible(on)
            w_.setVisible(on)
        g_on = self.kind == "door" and t == "garage"
        w_on = g_on and o.get("garage") != "rollup"
        for lab, w_, on in ((self.r_garage, self.f_garage, g_on),
                            (self.r_gfinish, self.f_gfinish, g_on),
                            (self.r_gwin, self.f_gwin, w_on)):
            lab.setVisible(on)
            w_.setVisible(on)
        self.fold_leaves.setVisible(leaves or swing or out or opn)
        self.fold_shop.setVisible(shop)
        for part, lab, c in self.parts:
            on = part.show is None or bool(part.show(o))
            lab.setVisible(on)
            c.setVisible(on)
        for key, (part, lab, f) in self.sizes.items():
            on = part.show is None or bool(part.show(o))
            lab.setVisible(on)
            f.setVisible(on)

    def _delete(self) -> None:
        from PySide6.QtWidgets import QMessageBox
        if QMessageBox.question(
                self, "Delete?", f"Delete «{self.op['name']}»? The wall "
                "closes (Ctrl+Z opens it again)",
                QMessageBox.Yes | QMessageBox.Cancel,
                QMessageBox.Cancel) == QMessageBox.Yes:
            self.action = "delete"
            self.accept()

    def result_data(self):
        return self.action, self._record()


class SetbacksDialog(QDialog):
    """The plot's setbacks in detail. On top, the distance of each role
    (front / back / sides); a row per side: its length, its ROLE (a front
    is marked here or by clicking the side; back / side are worked out,
    or chosen by hand) and its SETBACK (typed = that side's own; ↺ gives it
    back its role's). The buildable area below, live; the model previews
    every change, the row you are on lit. ``result_data()`` →
    (sb_front, sb_custom, sb_role, sb_dist)."""

    ROLES = ("—", "Front", "Back", "Side")

    def __init__(self, plot: dict, parent=None, preview=None,
                 view=None) -> None:
        super().__init__(parent)
        self.plot = copy.deepcopy(plot)
        self.preview = preview or (lambda _p: None)
        self.active: int | None = None
        self.setWindowTitle("Setbacks")
        self.setMinimumSize(560, 440)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 12)
        look_head(self, lay, "setbacks", "Setbacks", "setbacks",
                  "How far from each edge of the plot you may build. Mark "
                  "the front (the side on the street); the back and the "
                  "sides follow — change any of them here.")
        show = _show_row(view, [
            ("plot_dims", "Plot dimensions",
             "The length of every side of the plot — chosen here, it "
             "rules over the Settings"),
            ("plot_elev_dims", "Plot elevations",
             "The ground's elevation at every corner of the plot"),
            ("setbacks", "Setback outline",
             "The dashed outline of where you may build (the buildable "
             "area) — off by default"),
            ("setback_dims", "Setback dimensions",
             "The setback figures — chosen here, it rules over the "
             "Settings")])
        if show is not None:
            lay.addWidget(show)

        top = QHBoxLayout()
        self.f_dist = {}
        for key, label in (("front", "Front"), ("back", "Back"),
                           ("sides", "Sides")):
            top.addWidget(QLabel(label))
            w = _metres(self.plot["sb_dist"][key], 0.0, 100.0, 0.5)
            w.setKeyboardTracking(False)
            w.valueChanged.connect(lambda v, k=key: self._on_dist(k, v))
            self.f_dist[key] = w
            top.addWidget(w)
            top.addSpacing(8)
        top.addStretch()
        lay.addLayout(top)

        n = len(self.plot["corners"])
        self.table = QTableWidget(n, 5)
        self.table.setHorizontalHeaderLabels(
            ["Side", "Length", "Role", "Setback", ""])
        hh = self.table.horizontalHeader()
        for c, mode in enumerate((QHeaderView.ResizeToContents,
                                  QHeaderView.ResizeToContents,
                                  QHeaderView.Stretch, QHeaderView.Stretch,
                                  QHeaderView.ResizeToContents)):
            hh.setSectionResizeMode(c, mode)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(32)
        self.table.setStyleSheet(FIELD_TABLE_CSS)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.setFocusPolicy(Qt.NoFocus)
        self.f_role, self.f_sb, self.b_reset = [], [], []
        from . import plotgeo
        L = plotgeo.side_lengths(self.plot["corners"])
        for i in range(n):
            self.table.setItem(i, 0, PlotDialog._fixed(f"{i + 1} → "
                                                       f"{(i + 1) % n + 1}"))
            self.table.setItem(i, 1, PlotDialog._fixed(compat.fmt_len(L[i])))
            role = QComboBox()
            role.addItems(list(self.ROLES))
            role.currentIndexChanged.connect(
                lambda k, i=i: self._on_role(i, k))
            self.f_role.append(role)
            self.table.setCellWidget(i, 2, role)
            sb = PlotDialog._spin(0.0, 100.0, 0.5, " m", 2)
            sb.valueChanged.connect(lambda v, i=i: self._on_setback(i, v))
            self.f_sb.append(sb)
            self.table.setCellWidget(i, 3, sb)
            reset = QPushButton("↺")
            reset.setFlat(True)
            reset.setToolTip("Back to its role's setback")
            reset.clicked.connect(lambda _=False, i=i: self._on_reset(i))
            self.b_reset.append(reset)
            self.table.setCellWidget(i, 4, reset)
            for w in (role, sb, sb.lineEdit()):
                w.setProperty("axq_row", i)
                w.installEventFilter(self)
        lay.addWidget(self.table, 1)

        self.status = QLabel()
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        ok_apply(self, bb)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self._fill()

    # ---- showing ----------------------------------------------------------------
    def _fill(self) -> None:
        from . import plotgeo
        p = self.plot
        roles, dists, area = plotgeo.setbacks_of(p)
        for i in range(len(roles)):
            k = self.ROLES.index(roles[i].capitalize()) if roles[i] else 0
            for w, v in ((self.f_role[i], k),):
                w.blockSignals(True)
                w.setCurrentIndex(v)
                w.blockSignals(False)
            sb = self.f_sb[i]
            sb.blockSignals(True)
            sb.setValue(dists[i] or 0.0)
            sb.blockSignals(False)
            sb.setEnabled(roles[i] is not None)
            own = p["sb_custom"][i] is not None
            # (a table re-shows the widgets in its cells: empty, not hidden)
            self.b_reset[i].setText("↺" if own else "")
            self.b_reset[i].setEnabled(own)
            sb.setToolTip("This side's own setback" if own
                          else "The setback of its role")
        if not any(roles):
            text = "Mark a side as <b>Front</b> to start."
        elif area:
            text = (f"Buildable area <b>"
                    f"{compat.fmt_area(plotgeo.area(area), group=True)}</b> "
                    f"of {compat.fmt_area(plotgeo.area(p['corners']), group=True)}"
                    " — dashed on the "
                    "model.")
        else:
            text = ("<span style='color:#e5484d'>These setbacks leave no "
                    "buildable area.</span>")
        self.status.setText(text)
        self.preview((p, self.active))

    # ---- edits ----------------------------------------------------------------------
    def _on_dist(self, key: str, v: float) -> None:
        self.plot["sb_dist"][key] = round(v, 3)
        self._fill()

    def _on_role(self, i: int, k: int) -> None:
        p = self.plot
        role = self.ROLES[k].lower()
        p["sb_front"][i] = role == "front"
        p["sb_role"][i] = role if role in ("back", "side") else None
        self._fill()

    def _on_setback(self, i: int, v: float) -> None:
        self.plot["sb_custom"][i] = round(v, 3)
        self._fill()

    def _on_reset(self, i: int) -> None:
        self.plot["sb_custom"][i] = None
        self._fill()

    def eventFilter(self, obj, event) -> bool:
        from PySide6.QtCore import QEvent, QTimer
        from PySide6.QtWidgets import QLineEdit
        kind = event.type()
        if kind in (QEvent.FocusIn, QEvent.MouseButtonPress,
                    QEvent.MouseButtonRelease):
            row = obj.property("axq_row")
            if row is not None and int(row) != self.active:
                self.active = int(row)
                self.preview((self.plot, self.active))
            spin = obj.parent() if isinstance(obj, QLineEdit) else obj
            if isinstance(spin, QDoubleSpinBox) and kind != \
                    QEvent.MouseButtonPress:
                QTimer.singleShot(0, spin.selectAll)
        return False

    def result_data(self):
        p = self.plot
        return (p["sb_front"], p["sb_custom"], p["sb_role"], p["sb_dist"])


class DigDialog(QDialog):
    """One excavation's own window: its name; its BOTTOM — a depth under
    the ground, under a level's floor, at an elevation, or PER CORNER (a
    ramp, a sloped pit: then every corner's bottom is typed in the table);
    a row per corner with the natural ground, the bottom, how deep, and
    the side leaving it; the area and the earth taken out, live. The model
    previews the outline, the row you are on lit. ``result_data()`` →
    (action "apply" | "delete", dig)."""

    MODES = (("depth", "Depth below ground"), ("level", "Under a level"),
             ("elev", "At an elevation"), ("corners", "Per corner (ramps)"))
    FILL_MODES = (("height", "Height above ground"),
                  ("level", "Under a level"), ("elev", "At an elevation"),
                  ("corners", "Per corner (slopes)"))

    def __init__(self, dig: dict, doc: dict, parent=None, preview=None,
                 view=None) -> None:
        super().__init__(parent)
        from . import terrain
        self.doc = doc
        self.dig = copy.deepcopy(dig)
        self.fill = terrain.is_fill(self.dig)
        self.noun = "fill" if self.fill else "excavation"
        self.preview = preview or (lambda _p: None)
        self.active: int | None = None
        self.action = "apply"
        self.ground = [terrain.ground_at(doc["plot"], q)
                       for q in self.dig["corners"]]
        self.setWindowTitle("Fill" if self.fill else "Excavation")
        self.setMinimumSize(600, 480)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 12)
        from . import look as L
        L.dress(self)
        head = L.Header(_ic_named("fill" if self.fill else "dig"),
                        self.dig["name"],
                        "fill" if self.fill else "excavation", editable=True)
        head.set_summary(["Fill" if self.fill else "Excavation"])
        self.f_name = head.name
        self.f_name.setToolTip(f"The {self.noun}'s name")
        lay.addWidget(head)
        show = _show_row(view, [
            ("plot_dims", "Plot dimensions",
             "The length of every side of the plot"),
            ("plot_elev_dims", "Plot elevations",
             "The ground's elevation at every corner of the plot"),
            ("dig_dims", "Excavation / fill dimensions",
             "Each excavation's and fill's sides and depth / height — "
             "chosen here, it rules over the Settings"),
            ("dig_elev_dims", "Excavation / fill elevations",
             "Each floor's or platform's elevation (a ramp: start and "
             "end)")])
        if show is not None:
            lay.addWidget(show)

        # the bottom (a fill: the top): how it is set
        self.modes = self.FILL_MODES if self.fill else self.MODES
        row = QHBoxLayout()
        # («Excavation bottom»: in German «Baugrubensohle» — the bare
        # «Sohle» read as the floor slab, support #93)
        row.addWidget(QLabel("Top" if self.fill else "Excavation bottom"))
        self.f_mode = QComboBox()
        for key, text in self.modes:
            self.f_mode.addItem(text, key)
        row.addWidget(self.f_mode)
        # a pit's depth, or a fill's height (same field)
        # (a fill from 1 cm: a path, a patio — his ask, 21/11/2026)
        self.f_d = _metres(1.0 if self.fill else 3.0,
                           0.01 if self.fill else 0.05, 100.0, 0.10)
        self.f_level = QComboBox()
        for r in reversed(doc["levels"]):
            if r["kind"] in ("ground", "basement"):
                self.f_level.addItem(r["name"], r["id"])
        self.f_off = _metres(0.30, 0.0, 5.0, 0.05)
        self.f_z = _metres(-3.0, -100.0, 50.0, 0.10)
        self.l_off = QLabel("below its floor")
        for w in (self.f_d, self.f_level, self.f_off, self.l_off, self.f_z):
            row.addWidget(w)
        row.addStretch()
        lay.addLayout(row)
        b = self.dig["bottom"]
        self.f_mode.setCurrentIndex(max(0, self.f_mode.findData(b["mode"])))
        # «Under a level» picked here later starts under the LOWEST
        # basement (the list's last), as the tool does (support #93,
        # 07/11/2026: it was the ground floor — the list's first — and the
        # pit came out over the ground, 0 m³); a saved one keeps its level.
        # (A fill's top stays the ground floor's, as before.)
        if not self.fill:
            self.f_level.setCurrentIndex(max(0, self.f_level.count() - 1))
        if b["mode"] == "depth":
            self.f_d.setValue(b.get("d", 3.0))
        elif b["mode"] == "height":
            self.f_d.setValue(b.get("h", 1.0))
        elif b["mode"] == "level":
            self.f_level.setCurrentIndex(max(0, self.f_level.findData(
                b.get("level"))))
            self.f_off.setValue(-b.get("offset", -0.30))
        elif b["mode"] == "elev":
            self.f_z.setValue(b.get("z", -3.0))
        for w in (self.f_d, self.f_off, self.f_z):
            w.setKeyboardTracking(False)
            w.valueChanged.connect(self._on_bottom)
        self.f_mode.currentIndexChanged.connect(self._on_mode)
        self.f_level.currentIndexChanged.connect(self._on_bottom)

        # WATER in it (a pool — his ask, 20/11/2026): a surface this far
        # under the edge, exact on its walls; its look on the Material tab
        # (20/11, his test: a bare row up here was too discreet — a titled
        # section of its own, under the corners' table)
        self.f_water = self._water_fold = None
        if not self.fill:
            from PySide6.QtWidgets import QCheckBox
            from . import look as L
            self._water_fold = L.Fold(tr("Water"), opened=True)
            form = self._water_fold.form()
            self.f_water = QCheckBox(tr("Fill with water"))
            self.f_water.setToolTip(tr(
                "A pool: a water surface in it, its edge exact on the walls. "
                "Its look: «Water» on the Material tab"))
            w = self.dig.get("water") or {}
            self.f_below = _metres(float(w.get("below", model.WATER_BELOW)),
                                   0.01, 10.0, 0.05)
            self.f_below.setToolTip(tr("How far the water is under the "
                                       "excavation's edge"))
            self.f_below.setKeyboardTracking(False)
            self.l_below = QLabel(tr("Below the edge"))
            # (his ask, 20/11: its transparency — 0 % opaque, as the glass)
            self.f_seen = L.Measure(round(float(w.get(
                "seen", model.WATER_SEEN)) * 100), 0, 100, 5, " %")
            self.f_seen.field.setDecimals(0)
            self.f_seen.setToolTip(tr(
                "How much you see through the water. 0 % = opaque: it hides "
                "the pool's floor and walls"))
            self.l_seen = QLabel(tr("Transparency"))
            form.addRow("", self.f_water)
            form.addRow(self.l_below, self.f_below)
            form.addRow(self.l_seen, self.f_seen)
            self.f_water.setChecked(bool(w))
            self.f_water.toggled.connect(self._on_water)
            self.f_below.valueChanged.connect(self._on_water)
            self.f_seen.valueChanged.connect(self._on_water)
            self._water_shown()

        n = len(self.dig["corners"])
        self.table = QTableWidget(n, 7)
        self.table.setHorizontalHeaderLabels(
            ["Corner", "Ground", "Top" if self.fill else "Bottom",
             "Height" if self.fill else "Depth", "Side", "Length",
             "Edge" if self.fill else "Wall"])
        hh = self.table.horizontalHeader()
        for c in range(7):
            hh.setSectionResizeMode(c, QHeaderView.Stretch if c in (1, 2, 3, 6)
                                    else QHeaderView.ResizeToContents)
        self.table.horizontalHeaderItem(6).setToolTip(
            "The side's edge: 90° = vertical, less = a slope (45° usual)")
        from . import terrain
        self.dig["angles"] = terrain.side_angles(self.dig)
        self.f_wall = []
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(32)
        self.table.setStyleSheet(FIELD_TABLE_CSS)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.setFocusPolicy(Qt.NoFocus)
        from . import plotgeo
        L = plotgeo.side_lengths(self.dig["corners"])
        self.f_bot = []
        for i in range(n):
            self.table.setItem(i, 0, PlotDialog._fixed(str(i + 1)))
            self.table.setItem(i, 1, PlotDialog._fixed(
                compat.fmt_level(self.ground[i], unit=False)))
            sb = PlotDialog._spin(-100.0, 50.0, 0.05, " m", 2)
            sb.valueChanged.connect(lambda v, i=i: self._on_corner(i, v))
            sb.setProperty("axq_row", i)
            sb.installEventFilter(self)
            sb.lineEdit().setProperty("axq_row", i)
            sb.lineEdit().installEventFilter(self)
            self.f_bot.append(sb)
            self.table.setCellWidget(i, 2, sb)
            # how deep (a fill: how high) — typed here too, POSITIVE: a «1»
            # typed as the Bottom (an elevation) put the floor above the
            # ground and the ramp came out flat (his test, 2026-10-03)
            dp = PlotDialog._spin(0.0, 100.0, 0.05, " m", 2)
            dp.valueChanged.connect(lambda v, i=i: self._on_depth(i, v))
            dp.setToolTip("How high, above the ground here" if self.fill
                          else "How deep, below the ground here")
            for w in (dp, dp.lineEdit()):
                w.setProperty("axq_row", i)
                w.installEventFilter(self)
            self.f_depth = getattr(self, "f_depth", [])
            self.f_depth.append(dp)
            self.table.setCellWidget(i, 3, dp)
            self.table.setItem(i, 4, PlotDialog._fixed(f"{i + 1} → "
                                                       f"{(i + 1) % n + 1}"))
            self.table.setItem(i, 5, PlotDialog._fixed(compat.fmt_len(L[i])))
            wall = PlotDialog._spin(5.0, 90.0, 5.0, "°", 0)
            wall.setValue(self.dig["angles"][i])
            wall.valueChanged.connect(lambda v, i=i: self._on_wall(i, v))
            wall.setToolTip("This side's edge: 90° vertical, less = a slope")
            for w in (wall, wall.lineEdit()):
                w.setProperty("axq_row", i)
                w.installEventFilter(self)
            self.f_wall.append(wall)
            self.table.setCellWidget(i, 6, wall)
        lay.addWidget(self.table, 1)
        if self._water_fold is not None:
            lay.addWidget(self._water_fold)

        self.status = QLabel()
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        ok_apply(self, bb)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        dele = bb.addButton(f"Delete {self.noun}", QDialogButtonBox.ResetRole)
        dele.clicked.connect(self._delete)
        lay.addWidget(bb)
        self._on_mode()

    # ---- the bottom ---------------------------------------------------------------
    def _on_mode(self, *_a) -> None:
        mode = self.f_mode.currentData()
        self.f_d.setVisible(mode in ("depth", "height"))
        for w in (self.f_level, self.f_off, self.l_off):
            w.setVisible(mode == "level")
        self.f_level.setEnabled(self.f_level.count() > 0)
        self.f_z.setVisible(mode == "elev")
        if mode == "corners" and self.dig["bottom"]["mode"] != "corners":
            # start the ramp from what the bottom is now
            from . import terrain
            self.dig["bottoms"] = [round(z, 3) for z in
                                   terrain.dig_bottoms(self.dig, self.doc)]
        self._on_bottom()

    def _on_bottom(self, *_a) -> None:
        mode = self.f_mode.currentData()
        if mode == "depth":
            self.dig["bottom"] = {"mode": "depth",
                                  "d": round(self.f_d.value(), 3)}
        elif mode == "height":
            self.dig["bottom"] = {"mode": "height",
                                  "h": round(self.f_d.value(), 3)}
        elif mode == "level" and self.f_level.count():
            self.dig["bottom"] = {"mode": "level",
                                  "level": self.f_level.currentData(),
                                  "offset": -round(self.f_off.value(), 3)}
        elif mode == "elev":
            self.dig["bottom"] = {"mode": "elev",
                                  "z": round(self.f_z.value(), 3)}
        else:
            self.dig["bottom"] = {"mode": "corners"}
        self._fill()

    def _water_shown(self) -> None:
        on = self.f_water.isChecked()
        for x in (self.f_below, self.l_below, self.f_seen, self.l_seen):
            x.setEnabled(on)
        seen = round(self.f_seen.value())
        self._water_fold.set_pick(
            (tr("{d} below the edge", d=compat.fmt_len(self.f_below.value()))
             + " · " + (tr("opaque") if seen == 0 else f"{seen} %"))
            if on else tr("No water"))

    def _on_water(self, *_a) -> None:
        if self.f_water.isChecked():
            self.dig["water"] = {"below": round(self.f_below.value(), 3),
                                 "seen": round(self.f_seen.value() / 100, 2)}
        else:
            self.dig.pop("water", None)
        self._water_shown()
        if hasattr(self, "f_depth"):          # (built: say it)
            self._fill()

    def _on_wall(self, i: int, v: float) -> None:
        self.dig["angles"][i] = round(v, 1)
        self._fill()

    def _on_corner(self, i: int, v: float) -> None:
        """A corner's bottom typed: the excavation becomes «Per corner»
        (the others keep what they were) — no need to switch first."""
        if self.dig["bottom"]["mode"] != "corners":
            from . import terrain
            self.dig["bottoms"] = [round(z, 3) for z in
                                   terrain.dig_bottoms(self.dig, self.doc)]
            self.dig["bottom"] = {"mode": "corners"}
            self.f_mode.blockSignals(True)
            self.f_mode.setCurrentIndex(self.f_mode.findData("corners"))
            self.f_mode.blockSignals(False)
            for w in (self.f_d, self.f_level, self.f_off, self.l_off,
                      self.f_z):
                w.setVisible(False)
        # an excavation's floor never above the ground (a fill's top never
        # under it): held there, and said
        g = self.ground[i]
        self._held = None
        if not self.fill and v > g + 1e-6:
            v, self._held = g, i
        elif self.fill and v < g - 1e-6:
            v, self._held = g, i
        self.dig["bottoms"][i] = round(v, 3)
        self._fill()

    def _on_depth(self, i: int, v: float) -> None:
        """A depth (a fill: a height) typed: the corner's bottom follows."""
        g = self.ground[i]
        self._on_corner(i, g + v if self.fill else g - v)

    # ---- showing ----------------------------------------------------------------------
    def _fill(self) -> None:
        from . import plotgeo, terrain
        bots = terrain.dig_bottoms(self.dig, self.doc)
        per = self.dig["bottom"]["mode"] == "corners"
        for i, sb in enumerate(self.f_bot):
            sb.blockSignals(True)
            sb.setValue(bots[i])
            sb.blockSignals(False)
            word = "top" if self.fill else "bottom"
            sb.setToolTip(f"This corner's {word} (elevation)" if per else
                          f"Type a {word} here and the {self.noun} becomes "
                          "«Per corner» (a slope)")
            rise = (bots[i] - self.ground[i] if self.fill
                    else self.ground[i] - bots[i])
            dp = self.f_depth[i]
            dp.blockSignals(True)
            dp.setValue(max(0.0, rise))
            dp.blockSignals(False)
        from . import compat
        area = plotgeo.area(self.dig["corners"])
        trial = dict(self.doc, digs=[self.dig if d["id"] == self.dig["id"]
                                     else d for d in self.doc["digs"]])
        fits = self.dig["id"] in {d["id"] for d in terrain.opened(trial)}
        vol = compat.dig_volumes(trial).get(self.dig["id"], 0.0)
        top = terrain.top_of(self.dig, trial)
        foot = (f" · {'foot' if self.fill else 'open at the ground'} "
                f"{compat.fmt_area(plotgeo.area(top), group=True)}"
                if top is not self.dig["corners"] else "")
        if self.fill:
            high = max(z - g for g, z in zip(self.ground, bots))
            text = (f"Platform <b>{compat.fmt_area(area, group=True)}</b>"
                    f"{foot}  ·  highest {compat.fmt_len(high)}  ·  earth "
                    f"brought in <b>{compat.fmt_volume(abs(vol))}</b>")
        else:
            deep = max(g - z for g, z in zip(self.ground, bots))
            text = (f"Floor <b>{compat.fmt_area(area, group=True)}</b>{foot}"
                    f"  ·  deepest {compat.fmt_len(deep)}  ·  earth taken out "
                    f"<b>{compat.fmt_volume(vol)}</b>")
            if self.dig.get("water"):
                zw = terrain.water_level(self.dig, trial)
                text += "<br>" + (
                    tr("Water at {z}", z=compat.fmt_level(zw))
                    if zw is not None else
                    "<span style='color:#d97706'>" + tr(
                        "No water: its level is under the floor — less "
                        "«below the edge», or a deeper floor") + "</span>")
        held = getattr(self, "_held", None)
        if held is not None:
            text += (f"<br><span style='color:#d97706'>Corner {held + 1}: "
                     + ("a fill's top can't go under the ground" if self.fill
                        else "an excavation's floor can't go above the ground")
                     + " — held at the ground. Type how "
                     + ("high" if self.fill else "deep")
                     + " in «" + ("Height" if self.fill else "Depth")
                     + "» (positive).</span>")
        if terrain.above_ground(self.dig, self.doc):
            text += ("<br><span style='color:#d97706'>"
                     + tr(terrain.ABOVE_GROUND) + "</span>")
        if not fits:
            text += (f"<br><span style='color:#e5484d'>Its slopes reach past "
                     f"the plot — it won't be built until it fits (steeper "
                     f"edges, or a smaller {'platform' if self.fill else 'floor'}"
                     f").</span>")
        self.status.setText(text)
        self.bots = bots
        self.preview((self.dig["corners"], self.ground, self.active, bots,
                      self.fill))

    def eventFilter(self, obj, event) -> bool:
        from PySide6.QtCore import QEvent, QTimer
        from PySide6.QtWidgets import QLineEdit
        kind = event.type()
        if kind in (QEvent.FocusIn, QEvent.MouseButtonPress,
                    QEvent.MouseButtonRelease):
            row = obj.property("axq_row")
            if row is not None and int(row) != self.active:
                self.active = int(row)
                self.preview((self.dig["corners"], self.ground, self.active,
                              getattr(self, "bots", None), self.fill))
            spin = obj.parent() if isinstance(obj, QLineEdit) else obj
            if isinstance(spin, QDoubleSpinBox) and kind != \
                    QEvent.MouseButtonPress:
                QTimer.singleShot(0, spin.selectAll)
        return False

    def _delete(self) -> None:
        from PySide6.QtWidgets import QMessageBox
        if QMessageBox.question(
                self, f"Delete {self.noun}?",
                (f"Take «{self.dig['name']}» away, back to the natural "
                 "ground?" if self.fill else
                 f"Fill «{self.dig['name']}» back in?")
                + " (Ctrl+Z brings it back)",
                QMessageBox.Yes | QMessageBox.Cancel,
                QMessageBox.Cancel) == QMessageBox.Yes:
            self.action = "delete"
            self.accept()

    def result_data(self):
        self.dig["name"] = self.f_name.text().strip() or self.dig["name"]
        return self.action, self.dig


# ---- «Round the corner» (PLANO_CURVAS F2b, 13/11/2026) ---------------------------------
class RoundCornerDialog(QDialog):
    """The radius of the curve two walls' corner becomes — on the line
    drawn, at most ``r_max``. ``check(r)``: why not (None = it can) — said
    in the window, which stays open."""

    def __init__(self, names: str, r: float, r_max: float, check,
                 parent=None) -> None:
        from PySide6.QtWidgets import QDialogButtonBox, QLabel, QVBoxLayout
        from . import look as L
        super().__init__(parent)
        self.check = check
        self.setWindowTitle(tr("Round the corner"))
        self.setMinimumWidth(400)
        L.dress(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)
        lay.addWidget(QLabel(names))
        fold = L.Fold(tr("Curve"), "round.corner")
        form = fold.form()
        self.f_r = L.metres(min(r, r_max), 0.01, r_max, 0.05)
        self.f_r.setToolTip(tr("On the line you drew the walls on — the "
                               "curve is tangent to both"))
        form.addRow(tr("Radius"), self.f_r)
        lay.addWidget(fold)
        lay.addWidget(L.hint(tr(
            "At most {r} for these walls. Each is shortened to where the "
            "curve leaves it; the curve is a wall like them. Ctrl+Z puts "
            "the corner back.", r=compat.fmt_len(r_max))))
        self.info = QLabel("")
        self.info.setWordWrap(True)
        self.info.setStyleSheet("color: #e0a030;")
        lay.addWidget(self.info)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        okb = bb.button(QDialogButtonBox.Ok)
        okb.setText(tr("Round"))
        okb.setObjectName("axqOk")
        L.ok_button(bb)
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def radius(self) -> float:
        return round(float(self.f_r.value()), 4)

    def _ok(self) -> None:
        why = self.check(self.radius())
        if why:
            self.info.setText("⚠ " + tr(why))
            return
        self.accept()
